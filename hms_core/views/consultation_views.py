from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models

from hms_core.models import TriageSession, ConsultationNote, Patient
from hms_core.forms import ConsultationForm
from hms_core.services import BillingService


@login_required
def consultation_queue(request):
    queued_triages = TriageSession.objects.filter(status='WAITING').order_by(
        models.Case(
            models.When(acuity='RED', then=1),
            models.When(acuity='YELLOW', then=2),
            models.When(acuity='GREEN', then=3),
            default=4,
            output_field=models.IntegerField()
        ),
        'created_at'
    )
    my_consultations = ConsultationNote.objects.filter(
        doctor=request.user
    ).order_by('-created_at')[:10]

    return render(request, 'hms/consultation_queue.html', {
        'queued_triages': queued_triages,
        'my_consultations': my_consultations,
    })


@login_required
def consultation_create(request, triage_id):
    triage = get_object_or_404(TriageSession, id=triage_id)
    patient = triage.patient
    allergies = patient.allergies.all()

    if request.method == 'POST':
        form = ConsultationForm(request.POST)
        if form.is_valid():
            consultation = form.save(commit=False)
            consultation.patient = patient
            consultation.doctor = request.user
            consultation.triage = triage
            consultation.save()
            form.save_m2m()

            triage.status = 'IN_CONSULTATION'
            triage.save(update_fields=['status'])

            consultation_fee = Decimal('80.00')
            BillingService.post_charge(
                patient=patient,
                module='CONSULTATION',
                description=f"Physician Outpatient Consultation - Dr. {request.user.last_name}",
                unit_price=consultation_fee,
                quantity=1
            )
            BillingService.generate_or_update_patient_invoice(patient)

            messages.success(request, f"Clinical consultation finalized for {patient.full_name}.")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = ConsultationForm(initial={'subjective': f"Chief Complaint: {triage.chief_complaint}\n\nVitals: BP {triage.systolic_bp}/{triage.diastolic_bp} mmHg, HR {triage.heart_rate} bpm, SpO2 {triage.oxygen_saturation}%, Temp {triage.temperature}°C"})

    return render(request, 'hms/consultation_create.html', {
        'form': form,
        'triage': triage,
        'patient': patient,
        'allergies': allergies,
    })


@login_required
def consultation_direct_create(request, mrn):
    """Initiate doctor consultation directly without a waiting triage ticket"""
    patient = get_object_or_404(Patient, mrn=mrn)
    allergies = patient.allergies.all()

    if request.method == 'POST':
        form = ConsultationForm(request.POST)
        if form.is_valid():
            consultation = form.save(commit=False)
            consultation.patient = patient
            consultation.doctor = request.user
            consultation.save()
            form.save_m2m()

            consultation_fee = Decimal('80.00')
            BillingService.post_charge(
                patient=patient,
                module='CONSULTATION',
                description=f"Physician Direct Consultation - Dr. {request.user.last_name}",
                unit_price=consultation_fee,
                quantity=1
            )
            BillingService.generate_or_update_patient_invoice(patient)

            messages.success(request, f"Clinical consultation recorded for {patient.full_name}.")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = ConsultationForm()

    return render(request, 'hms/consultation_create.html', {
        'form': form,
        'patient': patient,
        'triage': None,
        'allergies': allergies,
        'is_direct': True,
    })


@login_required
def consultation_detail(request, consultation_id):
    consultation = get_object_or_404(ConsultationNote, id=consultation_id)
    if request.user.is_patient and consultation.patient.user != request.user:
        messages.error(request, "Access restricted.")
        return redirect('dashboard')
    return render(request, 'hms/consultation_detail.html', {'consultation': consultation})

