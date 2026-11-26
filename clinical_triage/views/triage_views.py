from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db import models

from clinical_triage.models import (
    TriageSession, TriageStatus, TriageCategory,
    AcuityColor, AcuityTagAssignment, VitalSignSet
)
from clinical_triage.forms import TriageIntakeForm, SerialVitalsForm, AcuityOverrideForm
from clinical_triage.services import TriageService
from hms_core.models import Patient


@login_required
def triage_queue(request):
    """
    Intake triage waiting queue prioritized by Acuity Color tag and NEWS2 score.
    """
    category_filter = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', 'WAITING').strip()

    sessions = TriageSession.objects.select_related(
        'patient', 'triaged_by', 'acuity_tag'
    ).prefetch_related('vital_sign_sets__early_warning_score')

    if status_filter:
        sessions = sessions.filter(status=status_filter)
    if category_filter:
        sessions = sessions.filter(category=category_filter)

    # Sort primarily by Acuity Tag (Red, Orange, Yellow, Green)
    sessions = sessions.order_by(
        models.Case(
            models.When(acuity_tag__acuity_color=AcuityColor.RED, then=1),
            models.When(acuity_tag__acuity_color=AcuityColor.ORANGE, then=2),
            models.When(acuity_tag__acuity_color=AcuityColor.YELLOW, then=3),
            models.When(acuity_tag__acuity_color=AcuityColor.GREEN, then=4),
            default=5,
            output_field=models.IntegerField()
        ),
        '-arrived_at'
    )

    red_count = TriageSession.objects.filter(status='WAITING', acuity_tag__acuity_color=AcuityColor.RED).count()
    yellow_count = TriageSession.objects.filter(status='WAITING', acuity_tag__acuity_color__in=[AcuityColor.ORANGE, AcuityColor.YELLOW]).count()
    green_count = TriageSession.objects.filter(status='WAITING', acuity_tag__acuity_color=AcuityColor.GREEN).count()

    return render(request, 'triage/triage_queue.html', {
        'sessions': sessions,
        'category_filter': category_filter,
        'status_filter': status_filter,
        'red_count': red_count,
        'yellow_count': yellow_count,
        'green_count': green_count,
        'categories': TriageCategory.choices,
    })


@login_required
def triage_intake(request, mrn):
    """
    Nursing vital sign recording and automated early warning scoring intake.
    """
    patient = get_object_or_404(Patient, mrn=mrn)
    allergies = patient.allergies.all()

    if request.method == 'POST':
        form = TriageIntakeForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            vitals_data = {
                'systolic_bp': cd['systolic_bp'],
                'diastolic_bp': cd['diastolic_bp'],
                'heart_rate': cd['heart_rate'],
                'respiratory_rate': cd['respiratory_rate'],
                'temperature': cd['temperature'],
                'oxygen_saturation': cd['oxygen_saturation'],
                'supplemental_oxygen': cd['supplemental_oxygen'],
                'consciousness_level': cd['consciousness_level'],
                'pain_score': cd['pain_score'],
                'blood_glucose': cd.get('blood_glucose'),
                'weight_kg': cd.get('weight_kg'),
                'height_cm': cd.get('height_cm'),
            }

            session = TriageService.create_triage_encounter(
                patient=patient,
                chief_complaint=cd['chief_complaint'],
                category=cd['category'],
                vitals_data=vitals_data,
                nursing_notes=cd.get('nursing_notes', ''),
                user=request.user
            )

            acuity = session.acuity
            ews = session.current_ews
            total = ews.total_score if ews else 0

            messages.success(
                request,
                f"Triage #{session.triage_number} recorded for {patient.full_name} | Acuity Tag: {acuity} (NEWS2 Score: {total}). Routed to consultation queue."
            )
            return redirect('triage_detail', session_id=session.id)
    else:
        form = TriageIntakeForm(initial={
            'systolic_bp': 120,
            'diastolic_bp': 80,
            'heart_rate': 72,
            'respiratory_rate': 16,
            'temperature': '36.8',
            'oxygen_saturation': 98,
        })

    return render(request, 'triage/triage_intake.html', {
        'form': form,
        'patient': patient,
        'allergies': allergies,
    })


@login_required
def triage_detail(request, session_id):
    """
    Longitudinal vital sign timeline, NEWS2 score breakdown, and clinical escalation chart.
    """
    session = get_object_or_404(
        TriageSession.objects.select_related('patient', 'triaged_by', 'acuity_tag'),
        id=session_id
    )
    vital_sets = session.vital_sign_sets.select_related('early_warning_score', 'recorded_by').all()
    override_form = AcuityOverrideForm(initial={'acuity_color': session.acuity})
    vitals_form = SerialVitalsForm()

    return render(request, 'triage/triage_detail.html', {
        'session': session,
        'vital_sets': vital_sets,
        'override_form': override_form,
        'vitals_form': vitals_form,
    })


@login_required
def triage_re_evaluate(request, session_id):
    """
    Records a serial vital sign set to re-evaluate deterioration during ward/ER stay.
    """
    session = get_object_or_404(TriageSession, id=session_id)
    if request.method == 'POST':
        form = SerialVitalsForm(request.POST)
        if form.is_valid():
            vitals = TriageService.record_serial_vitals(session, form.cleaned_data, user=request.user)
            messages.success(request, f"Serial vitals recorded. Updated NEWS2 score: {vitals.early_warning_score.total_score}.")
            return redirect('triage_detail', session_id=session.id)
    return redirect('triage_detail', session_id=session.id)


@login_required
def triage_override(request, session_id):
    """
    Manual clinical override of automated early warning score acuity tag.
    """
    session = get_object_or_404(TriageSession, id=session_id)
    if request.method == 'POST':
        form = AcuityOverrideForm(request.POST)
        if form.is_valid():
            color = form.cleaned_data['acuity_color']
            reason = form.cleaned_data['override_reason']
            TriageService.override_acuity(session, color, reason, user=request.user)
            messages.warning(request, f"Triage #{session.triage_number} acuity overridden to {color}. Reason: {reason}")
    return redirect('triage_detail', session_id=session.id)


@login_required
def triage_discharge(request, session_id):
    """
    Direct discharge from triage for non-urgent patients without admitting.
    """
    session = get_object_or_404(TriageSession, id=session_id)
    session.status = TriageStatus.DISCHARGED
    session.completed_at = timezone.now()
    session.save(update_fields=['status', 'completed_at'])
    messages.info(request, f"Triage #{session.triage_number} for {session.patient.full_name} closed & discharged.")
    return redirect('triage_queue')
