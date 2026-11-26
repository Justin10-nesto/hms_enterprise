from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from hms_core.models import (
    Patient, Ward, Bed, InpatientAdmission, BedsideEMAR
)
from hms_core.forms import (
    InpatientAdmissionForm, BedsideEMARForm, DischargeForm,
    WardForm, BedForm, BedTransferForm
)
from hms_core.services import InpatientService


@login_required
def ward_bed_map(request):
    wards = Ward.objects.prefetch_related('beds').all()
    active_admissions = InpatientAdmission.objects.filter(status='ADMITTED')
    ward_form = WardForm()
    bed_form = BedForm()
    return render(request, 'hms/ward_bed_map.html', {
        'wards': wards,
        'active_admissions': active_admissions,
        'ward_form': ward_form,
        'bed_form': bed_form,
    })


@login_required
def inpatient_admit(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = InpatientAdmissionForm(request.POST)
        if form.is_valid():
            bed = form.cleaned_data['bed']
            reason = form.cleaned_data['admission_reason']
            try:
                admission = InpatientService.admit_patient(patient, bed, reason, user=request.user)
                messages.success(request, f"Patient {patient.full_name} admitted to {bed.ward.name} (Bed {bed.bed_number}).")
                return redirect('ward_bed_map')
            except ValueError as e:
                messages.error(request, str(e))
    else:
        form = InpatientAdmissionForm()
    return render(request, 'hms/inpatient_admit.html', {'form': form, 'patient': patient})


@login_required
def emar_view(request, admission_id):
    admission = get_object_or_404(InpatientAdmission, id=admission_id)
    records = admission.emar_records.all()
    if request.method == 'POST':
        form = BedsideEMARForm(request.POST)
        if form.is_valid():
            emar = form.save(commit=False)
            emar.admission = admission
            emar.save()
            messages.success(request, f"Scheduled medication dose added to eMAR.")
            return redirect('emar_view', admission_id=admission.id)
    else:
        form = BedsideEMARForm()
    return render(request, 'hms/emar_view.html', {'admission': admission, 'records': records, 'form': form})


@login_required
def emar_sign_dose(request, emar_id):
    emar = get_object_or_404(BedsideEMAR, id=emar_id)
    emar.status = 'ADMINISTERED'
    emar.administered_by = request.user
    emar.administered_time = timezone.now()
    emar.save()
    messages.success(request, f"Dose signed off: {emar.medication_name} administered by {request.user.get_full_name() or request.user.username}.")
    return redirect('emar_view', admission_id=emar.admission.id)


@login_required
def inpatient_discharge(request, admission_id):
    admission = get_object_or_404(InpatientAdmission, id=admission_id)
    if request.method == 'POST':
        form = DischargeForm(request.POST)
        if form.is_valid():
            summary = form.cleaned_data['discharge_summary']
            InpatientService.discharge_patient(admission, summary, user=request.user)
            messages.success(request, f"Inpatient discharge completed. Bed marked for sanitization.")
            return redirect('ward_bed_map')
    else:
        form = DischargeForm()
    return render(request, 'hms/inpatient_discharge.html', {'form': form, 'admission': admission})


@login_required
def mark_bed_clean(request, bed_id):
    bed = get_object_or_404(Bed, id=bed_id)
    bed.status = 'VACANT'
    bed.save(update_fields=['status'])
    messages.success(request, f"Bed {bed.bed_number} ({bed.ward.name}) sanitization verified. Marked VACANT.")
    return redirect('ward_bed_map')


@login_required
def ward_create(request):
    if request.method == 'POST':
        form = WardForm(request.POST)
        if form.is_valid():
            ward = form.save()
            messages.success(request, f"Ward '{ward.name}' ({ward.get_ward_type_display()}) successfully established.")
    return redirect('ward_bed_map')


@login_required
def bed_create(request):
    if request.method == 'POST':
        form = BedForm(request.POST)
        if form.is_valid():
            bed = form.save()
            messages.success(request, f"Bed '{bed.bed_number}' added to {bed.ward.name}.")
    return redirect('ward_bed_map')


@login_required
def bed_transfer(request, admission_id):
    admission = get_object_or_404(InpatientAdmission, id=admission_id, status='ADMITTED')
    if request.method == 'POST':
        form = BedTransferForm(request.POST)
        if form.is_valid():
            new_bed = form.cleaned_data['new_bed']
            reason = form.cleaned_data.get('transfer_reason', 'Bed transfer')

            old_bed = admission.bed
            if old_bed:
                old_bed.status = 'CLEANING'
                old_bed.save(update_fields=['status'])

            new_bed.status = 'OCCUPIED'
            new_bed.save(update_fields=['status'])

            admission.bed = new_bed
            admission.save(update_fields=['bed'])

            messages.success(
                request,
                f"Patient {admission.patient.full_name} transferred from {old_bed.bed_number if old_bed else 'N/A'} to {new_bed.ward.name} - Bed {new_bed.bed_number}. Reason: {reason}"
            )
            return redirect('ward_bed_map')
    else:
        form = BedTransferForm()

    return render(request, 'hms/bed_transfer.html', {'form': form, 'admission': admission})

