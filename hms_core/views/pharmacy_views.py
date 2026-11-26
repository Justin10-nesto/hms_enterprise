import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from hms_core.models import (
    Patient, Prescription, PrescriptionItem, DrugFormulary,
    DrugBatch, DisasterModeState
)
from hms_core.forms import PrescriptionItemForm, DrugFormularyForm, DrugBatchForm
from hms_core.services import ClinicalSafetyService, BillingService, PharmacyFEFOService


@login_required
def prescription_create(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = PrescriptionItemForm(request.POST)
        if form.is_valid():
            drug = form.cleaned_data['drug']
            dosage = form.cleaned_data['dosage']
            duration = form.cleaned_data['duration_days']
            qty = form.cleaned_data['quantity_prescribed']

            allergy_alert = ClinicalSafetyService.check_drug_allergies(patient, drug)
            if allergy_alert:
                messages.error(
                    request,
                    f"CDSS SAFETY ALERT: Patient has documented allergy to '{allergy_alert.message}'. Prescription recorded with critical warning."
                )

            rx_number = f"RX-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
            prescription = Prescription.objects.create(
                prescription_number=rx_number,
                patient=patient,
                doctor=request.user,
                status='PENDING_PAYMENT'
            )

            PrescriptionItem.objects.create(
                prescription=prescription,
                drug=drug,
                dosage=dosage,
                duration_days=duration,
                quantity_prescribed=qty
            )

            BillingService.post_charge(
                patient=patient,
                module='PHARMACY',
                description=f"Pharmacy Rx: {drug.brand_name} ({drug.strength}) x {qty}",
                unit_price=drug.unit_price,
                quantity=qty
            )
            BillingService.generate_or_update_patient_invoice(patient)

            messages.success(request, f"Prescription #{rx_number} issued. Sent to billing gatekeeping.")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = PrescriptionItemForm()
    return render(request, 'hms/prescription_create.html', {'form': form, 'patient': patient})


@login_required
def pharmacy_queue(request):
    pending_rx = Prescription.objects.filter(status='PENDING_PAYMENT').order_by('-created_at')
    cleared_rx = Prescription.objects.filter(status='CLEARED').order_by('-created_at')
    dispensed_rx = Prescription.objects.filter(status='DISPENSED').order_by('-created_at')[:10]
    return render(request, 'hms/pharmacy_queue.html', {
        'pending_rx': pending_rx,
        'cleared_rx': cleared_rx,
        'dispensed_rx': dispensed_rx,
    })


@login_required
def pharmacy_dispense_item(request, item_id):
    item = get_object_or_404(PrescriptionItem, id=item_id)
    prescription = item.prescription

    disaster_mode = DisasterModeState.get_state()
    if prescription.status not in ['CLEARED', 'DISPENSED'] and not disaster_mode.is_active:
        messages.error(request, "CLEARANCE GATEKEEPING: Prescription has not received financial settlement clearance.")
        return redirect('pharmacy_queue')

    try:
        batch = PharmacyFEFOService.dispense_prescription_item(item, user=request.user)
        messages.success(
            request,
            f"FEFO DISPENSE SUCCESS: {item.quantity_prescribed} units of {item.drug.brand_name} deducted from Batch {batch.batch_number} (Exp: {batch.expiry_date}). Label printed."
        )
    except ValueError as e:
        messages.error(request, str(e))

    return redirect('pharmacy_queue')


@login_required
def drug_inventory(request):
    drugs = DrugFormulary.objects.all().prefetch_related('batches')
    batches = DrugBatch.objects.all().order_by('expiry_date')
    drug_form = DrugFormularyForm()
    batch_form = DrugBatchForm()
    return render(request, 'hms/drug_inventory.html', {
        'drugs': drugs,
        'batches': batches,
        'drug_form': drug_form,
        'batch_form': batch_form,
    })


@login_required
def drug_create(request):
    if request.method == 'POST':
        form = DrugFormularyForm(request.POST)
        if form.is_valid():
            drug = form.save()
            messages.success(request, f"New drug '{drug.brand_name}' ({drug.generic_name}) added to hospital formulary.")
    return redirect('drug_inventory')


@login_required
def batch_create(request):
    if request.method == 'POST':
        form = DrugBatchForm(request.POST)
        if form.is_valid():
            batch = form.save()
            messages.success(request, f"Batch {batch.batch_number} for {batch.drug.brand_name} with {batch.quantity_available} units added (Exp: {batch.expiry_date}).")
    return redirect('drug_inventory')


@login_required
def prescription_cancel(request, prescription_id):
    rx = get_object_or_404(Prescription, id=prescription_id)
    if rx.status == 'DISPENSED':
        messages.error(request, "Cannot cancel a prescription that has already been dispensed to the patient.")
        return redirect('pharmacy_queue')

    rx.status = 'CANCELLED'
    rx.save(update_fields=['status'])
    messages.warning(request, f"Prescription #{rx.prescription_number} has been cancelled.")
    return redirect('pharmacy_queue')
