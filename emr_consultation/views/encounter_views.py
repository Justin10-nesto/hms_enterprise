from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.http import JsonResponse

from hms_core.models import Patient, ICD10Code
from clinical_triage.models import TriageSession
from emr_consultation.models import (
    ConsultationNote, ConsultationStatus, PatientDisposition,
    DiagnosisCoding, ClinicalOrder, ProblemList,
    AnatomicalMapping, OrderType, OrderPriority
)
from emr_consultation.forms import (
    ConsultationNoteForm, DiagnosisCodingForm,
    CPOEOrderForm, AnatomicalMappingForm, ProblemListForm
)
from emr_consultation.services import ConsultationService


@login_required
def consultation_list(request):
    """
    Overview list of doctor consultations, filtered by status and patient search.
    """
    status_filter = request.GET.get('status', '').strip()
    search_q = request.GET.get('q', '').strip()

    qs = ConsultationNote.objects.select_related(
        'patient', 'doctor', 'primary_icd10', 'triage_session'
    ).prefetch_related('diagnoses', 'orders')

    if request.user.has_perm('hms_core.can_access_clinical_records') or request.user.is_superuser:
        pass
    elif hasattr(request.user, 'groups') and request.user.groups.filter(name='Physicians').exists():
        qs = qs.filter(doctor=request.user)
    elif hasattr(request.user, 'patient_profile'):
        qs = qs.filter(patient=request.user.patient_profile)

    if status_filter:
        qs = qs.filter(status=status_filter)
    if search_q:
        qs = qs.filter(
            models.Q(patient__first_name__icontains=search_q) |
            models.Q(patient__last_name__icontains=search_q) |
            models.Q(patient__mrn__icontains=search_q) |
            models.Q(consultation_number__icontains=search_q)
        )

    drafts_count = ConsultationNote.objects.filter(status=ConsultationStatus.DRAFT).count()
    finalized_count = ConsultationNote.objects.filter(status=ConsultationStatus.FINALIZED).count()

    return render(request, 'consultation/consultation_list.html', {
        'consultations': qs[:50],
        'status_filter': status_filter,
        'search_q': search_q,
        'drafts_count': drafts_count,
        'finalized_count': finalized_count,
        'statuses': ConsultationStatus.choices,
    })


@login_required
def consultation_start_from_triage(request, triage_id):
    """
    Initiates clinical consultation directly from a completed nursing triage session.
    """
    triage = get_object_or_404(TriageSession, id=triage_id)
    triage.status = 'IN_CONSULTATION'
    triage.save(update_fields=['status'])

    consultation = ConsultationService.start_or_resume_encounter(
        patient=triage.patient,
        doctor=request.user,
        triage_session=triage
    )
    return redirect('consultation_encounter', consultation_id=consultation.id)


@login_required
def consultation_start_direct(request, mrn):
    """
    Initiates a clinical consultation directly from patient chart or appointment.
    """
    patient = get_object_or_404(Patient, mrn=mrn)
    consultation = ConsultationService.start_or_resume_encounter(
        patient=patient,
        doctor=request.user
    )
    return redirect('consultation_encounter', consultation_id=consultation.id)


@login_required
def consultation_encounter(request, consultation_id):
    """
    Comprehensive physician clinical charting workstation:
    SOAP documentation, ICD-10 coding, CPOE order placement, and 2D anatomical mapping.
    """
    consultation = get_object_or_404(
        ConsultationNote.objects.select_related('patient', 'doctor', 'triage_session', 'primary_icd10')
        .prefetch_related(
            'diagnoses__icd10',
            'orders',
            'anatomical_findings',
            'patient__allergies',
            'patient__problem_list_entries'
        ),
        id=consultation_id
    )

    soap_form = ConsultationNoteForm(instance=consultation)
    diag_form = DiagnosisCodingForm()
    cpoe_form = CPOEOrderForm()
    anatomical_form = AnatomicalMappingForm()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'save_soap':
            soap_form = ConsultationNoteForm(request.POST, instance=consultation)
            if soap_form.is_valid():
                soap_form.save()
                messages.success(request, "Clinical SOAP notes updated successfully.")
                return redirect('consultation_encounter', consultation_id=consultation.id)

        elif action == 'add_diagnosis':
            diag_form = DiagnosisCodingForm(request.POST)
            if diag_form.is_valid():
                cd = diag_form.cleaned_data
                ConsultationService.add_diagnosis(
                    consultation=consultation,
                    icd10=cd['icd10'],
                    diagnosis_type=cd['diagnosis_type'],
                    certainty=cd['certainty'],
                    clinical_notes=cd.get('clinical_notes', ''),
                    user=request.user
                )
                messages.success(request, f"Diagnosis {cd['icd10'].code} added to encounter.")
                return redirect('consultation_encounter', consultation_id=consultation.id)

        elif action == 'add_cpoe':
            cpoe_form = CPOEOrderForm(request.POST)
            if cpoe_form.is_valid():
                cd = cpoe_form.cleaned_data
                order = ConsultationService.add_cpoe_order(
                    consultation=consultation,
                    order_type=cd['order_type'],
                    description=cd['description'],
                    clinical_priority=cd['clinical_priority'],
                    dosage_instructions=cd.get('dosage_instructions', ''),
                    instructions=cd.get('instructions', ''),
                    user=request.user
                )
                messages.success(request, f"CPOE Order {order.order_number} ({order.get_order_type_display()}) placed successfully.")
                return redirect('consultation_encounter', consultation_id=consultation.id)

        elif action == 'add_anatomical':
            anatomical_form = AnatomicalMappingForm(request.POST)
            if anatomical_form.is_valid():
                cd = anatomical_form.cleaned_data
                ConsultationService.add_anatomical_finding(
                    consultation=consultation,
                    body_region=cd['body_region'],
                    finding_type=cd['finding_type'],
                    coordinates_x=cd['coordinates_x'],
                    coordinates_y=cd['coordinates_y'],
                    clinical_description=cd['clinical_description'],
                    severity=cd['severity'],
                    body_view=cd['body_view']
                )
                messages.success(request, f"Anatomical finding recorded: {cd['body_region']}.")
                return redirect('consultation_encounter', consultation_id=consultation.id)

        elif action == 'finalize_encounter':
            # Save latest SOAP first
            soap_form = ConsultationNoteForm(request.POST, instance=consultation)
            if soap_form.is_valid():
                soap_form.save()
            try:
                ConsultationService.finalize_consultation(consultation=consultation, user=request.user)
                messages.success(request, f"Encounter #{consultation.consultation_number} finalized and signed successfully.")
                return redirect('consultation_detail', consultation_id=consultation.id)
            except ValidationError as e:
                messages.error(request, str(e.message if hasattr(e, 'message') else e))
                return redirect('consultation_encounter', consultation_id=consultation.id)

    # Get latest vitals from triage session if linked
    latest_vitals = None
    latest_ews = None
    if consultation.triage_session:
        latest_vitals = consultation.triage_session.latest_vitals
        latest_ews = consultation.triage_session.current_ews

    active_problems = ProblemList.objects.filter(patient=consultation.patient, status__in=['ACTIVE', 'CHRONIC'])

    return render(request, 'consultation/consultation_encounter.html', {
        'consultation': consultation,
        'soap_form': soap_form,
        'diag_form': diag_form,
        'cpoe_form': cpoe_form,
        'anatomical_form': anatomical_form,
        'latest_vitals': latest_vitals,
        'latest_ews': latest_ews,
        'active_problems': active_problems,
    })


@login_required
def consultation_detail(request, consultation_id):
    """
    Read-only structured clinical consultation summary and signed note.
    """
    consultation = get_object_or_404(
        ConsultationNote.objects.select_related('patient', 'doctor', 'primary_icd10', 'triage_session')
        .prefetch_related('diagnoses__icd10', 'orders', 'anatomical_findings'),
        id=consultation_id
    )
    return render(request, 'consultation/consultation_detail.html', {
        'consultation': consultation,
    })


@login_required
def cpoe_order_delete(request, order_id):
    """
    Removes a draft / pending CPOE order from a consultation.
    """
    order = get_object_or_404(ClinicalOrder, id=order_id)
    consultation_id = order.consultation_id
    if order.fulfillment_status != 'PENDING':
        messages.error(request, "Cannot delete an order that has already been dispatched or completed.")
    else:
        order.delete()
        messages.info(request, f"Order #{order.order_number} canceled.")
    return redirect('consultation_encounter', consultation_id=consultation_id)


@login_required
def diagnosis_delete(request, diag_id):
    """
    Removes a secondary/differential diagnosis from the encounter.
    """
    diag = get_object_or_404(DiagnosisCoding, id=diag_id)
    consultation_id = diag.consultation_id
    diag.delete()
    messages.info(request, f"Diagnosis {diag.icd10.code} removed from consultation.")
    return redirect('consultation_encounter', consultation_id=consultation_id)


@login_required
def anatomical_finding_delete(request, finding_id):
    """
    Removes an anatomical mapping pin from the consultation.
    """
    finding = get_object_or_404(AnatomicalMapping, id=finding_id)
    consultation_id = finding.consultation_id
    finding.delete()
    messages.info(request, "Anatomical mapping marker removed.")
    return redirect('consultation_encounter', consultation_id=consultation_id)


@login_required
def problem_list_manage(request, mrn):
    """
    Longitudinal problem list management for a patient.
    """
    patient = get_object_or_404(Patient, mrn=mrn)
    problems = ProblemList.objects.filter(patient=patient).select_related('icd10', 'recorded_by')
    form = ProblemListForm()

    if request.method == 'POST':
        form = ProblemListForm(request.POST)
        if form.is_valid():
            prob = form.save(commit=False)
            prob.patient = patient
            prob.recorded_by = request.user
            prob.save()
            messages.success(request, f"Added '{prob.condition_name}' to patient problem list.")
            return redirect('problem_list_manage', mrn=patient.mrn)

    return render(request, 'consultation/problem_list.html', {
        'patient': patient,
        'problems': problems,
        'form': form,
    })
