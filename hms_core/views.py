import uuid
import datetime
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone
from django.db import models, transaction
from django.db.models import Sum, Count, Q, Avg

from .models import (
    CustomUser, Patient, PatientAllergy, TriageSession, ConsultationNote, ICD10Code,
    DiagnosticCatalog, DiagnosticOrder, DrugFormulary, DrugBatch,
    Prescription, PrescriptionItem, Ward, Bed, InpatientAdmission,
    BedsideEMAR, ChargeItem, Invoice, PaymentReceipt, ClinicalSafetyAlert,
    DisasterModeState, AuditLog
)
from .forms import (
    PatientRegistrationForm, TriageForm, ConsultationForm, DiagnosticOrderForm,
    DiagnosticResultForm, PrescriptionItemForm, InpatientAdmissionForm,
    BedsideEMARForm, PaymentCollectionForm, DischargeForm, PatientAllergyForm
)
from .services import (
    PatientService, ClinicalSafetyService, BillingService,
    PharmacyFEFOService, InpatientService
)


# ==============================================================================
# AUTHENTICATION & SESSION MANAGEMENT
# ==============================================================================

def hms_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    return render(request, 'hms/login.html', {'form': form})


def hms_logout(request):
    logout(request)
    messages.info(request, "You have been logged out of the Enterprise HMS session.")
    return redirect('login')


# ==============================================================================
# 1. EXECUTIVE OPERATIONS & CLINICAL OVERVIEW DASHBOARD
# ==============================================================================

@login_required
def dashboard(request):
    total_patients = Patient.objects.count()
    today = datetime.date.today()
    today_triage = TriageSession.objects.filter(created_at__date=today).count()
    critical_alerts = ClinicalSafetyAlert.objects.filter(is_acknowledged=False).count()

    # Bed Occupancy Rate (BOR)
    total_beds = Bed.objects.count()
    occupied_beds = Bed.objects.filter(status='OCCUPIED').count()
    bor = round((occupied_beds / total_beds * 100), 1) if total_beds > 0 else 0

    # Financial collections today
    today_revenue = PaymentReceipt.objects.filter(timestamp__date=today).aggregate(
        total=Sum('amount_paid')
    )['total'] or Decimal('0.00')

    # Pending Queues
    triage_waiting = TriageSession.objects.filter(status='WAITING').order_by(
        # RED acuity first, then YELLOW, then GREEN
        models.Case(
            models.When(acuity='RED', then=1),
            models.When(acuity='YELLOW', then=2),
            models.When(acuity='GREEN', then=3),
            default=4,
            output_field=models.IntegerField()
        ),
        'created_at'
    )[:6]

    pending_labs = DiagnosticOrder.objects.filter(status__in=['PENDING_SAMPLE', 'IN_ANALYSIS']).count()
    pending_rx = Prescription.objects.filter(status='PENDING_PAYMENT').count()
    ready_rx = Prescription.objects.filter(status='CLEARED').count()

    # Acuity distribution
    red_count = TriageSession.objects.filter(acuity='RED').count()
    yellow_count = TriageSession.objects.filter(acuity='YELLOW').count()
    green_count = TriageSession.objects.filter(acuity='GREEN').count()

    # Top ICD-10 diagnoses for disease surveillance
    top_diagnoses = ConsultationNote.objects.values(
        'primary_icd10__code', 'primary_icd10__description'
    ).annotate(total=Count('id')).order_by('-total')[:5]

    context = {
        'total_patients': total_patients,
        'today_triage': today_triage,
        'critical_alerts': critical_alerts,
        'bor': bor,
        'total_beds': total_beds,
        'occupied_beds': occupied_beds,
        'today_revenue': today_revenue,
        'triage_waiting': triage_waiting,
        'pending_labs': pending_labs,
        'pending_rx': pending_rx,
        'ready_rx': ready_rx,
        'red_count': red_count,
        'yellow_count': yellow_count,
        'green_count': green_count,
        'top_diagnoses': top_diagnoses,
    }
    return render(request, 'hms/dashboard.html', context)


# ==============================================================================
# 2. PATIENT REGISTRY & EMPI DEDUPLICATION
# ==============================================================================

@login_required
def patient_list(request):
    q = request.GET.get('q', '').strip()
    patients = Patient.objects.all()
    if q:
        patients = patients.filter(
            Q(mrn__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(phone__icontains=q) |
            Q(national_id__icontains=q)
        )
    return render(request, 'hms/patient_list.html', {'patients': patients, 'q': q})


@login_required
def patient_register(request):
    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            try:
                patient = PatientService.register_patient(form.cleaned_data, user=request.user)
                messages.success(request, f"Patient successfully registered with MRN: {patient.mrn}")
                return redirect('patient_detail', mrn=patient.mrn)
            except ValueError as e:
                messages.error(request, str(e))
    else:
        form = PatientRegistrationForm()
    return render(request, 'hms/patient_register.html', {'form': form})


@login_required
def emergency_surge_register(request):
    """
    Rapid-fire intake for Mass Casualty / Disaster response.
    Bypasses mandatory national ID / insurance data.
    """
    if request.method == 'POST':
        patient = PatientService.register_patient({}, user=request.user, is_surge=True)
        messages.warning(request, f"SURGE EMERGENCY ADMISSION: Rapid MRN generated: {patient.mrn}")
        return redirect('triage_create', mrn=patient.mrn)
    return render(request, 'hms/emergency_surge_register.html')


@login_required
def patient_detail(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    triages = patient.triage_sessions.all()
    consultations = patient.consultations.all()
    diagnostic_orders = patient.diagnostic_orders.all()
    prescriptions = patient.prescriptions.all()
    admissions = patient.admissions.all()
    charges = patient.charges.all()
    invoices = patient.invoices.all()
    alerts = patient.safety_alerts.all()
    allergies = patient.allergies.all()

    # Forms for quick in-page actions
    allergy_form = PatientAllergyForm()

    context = {
        'patient': patient,
        'triages': triages,
        'consultations': consultations,
        'diagnostic_orders': diagnostic_orders,
        'prescriptions': prescriptions,
        'admissions': admissions,
        'charges': charges,
        'invoices': invoices,
        'alerts': alerts,
        'allergies': allergies,
        'allergy_form': allergy_form,
    }
    return render(request, 'hms/patient_detail.html', context)


@login_required
def add_patient_allergy(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = PatientAllergyForm(request.POST)
        if form.is_valid():
            allergy = form.save(commit=False)
            allergy.patient = patient
            allergy.save()
            messages.success(request, f"Allergy to '{allergy.allergen}' logged for {patient.full_name}.")
    return redirect('patient_detail', mrn=mrn)


# ==============================================================================
# 3. CLINICAL TRIAGE & EARLY WARNING SCORING (NEWS2)
# ==============================================================================

@login_required
def triage_queue(request):
    waiting_patients = TriageSession.objects.filter(status='WAITING').order_by(
        models.Case(
            models.When(acuity='RED', then=1),
            models.When(acuity='YELLOW', then=2),
            models.When(acuity='GREEN', then=3),
            default=4,
            output_field=models.IntegerField()
        ),
        'created_at'
    )
    completed_today = TriageSession.objects.filter(
        created_at__date=datetime.date.today()
    ).exclude(status='WAITING')
    return render(request, 'hms/triage_queue.html', {
        'waiting_patients': waiting_patients,
        'completed_today': completed_today,
    })


@login_required
def triage_create(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = TriageForm(request.POST)
        if form.is_valid():
            triage = form.save(commit=False)
            triage.patient = patient
            triage.triaged_by = request.user
            triage.save()

            # Execute clinical safety algorithm
            ClinicalSafetyService.check_and_alert_triage(triage)

            messages.success(
                request,
                f"Triage complete for {patient.full_name}! NEWS2: {triage.news2_score} | Acuity Tag: {triage.get_acuity_display()}"
            )
            return redirect('triage_queue')
    else:
        form = TriageForm()
    return render(request, 'hms/triage_create.html', {'form': form, 'patient': patient})


# ==============================================================================
# 4. EMR CONSULTATION & CPOE ENGINE
# ==============================================================================

@login_required
def consultation_queue(request):
    """
    Clinician waiting room, prioritized by Acuity (RED, YELLOW, GREEN)
    """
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

            # Mark triage as completed/in-consultation
            triage.status = 'IN_CONSULTATION'
            triage.save(update_fields=['status'])

            # Automatically post standard physician consultation fee to patient billing ledger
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
        # Pre-fill chief complaint in subjective
        form = ConsultationForm(initial={'subjective': f"Chief Complaint: {triage.chief_complaint}\n\nVitals: BP {triage.systolic_bp}/{triage.diastolic_bp} mmHg, HR {triage.heart_rate} bpm, SpO2 {triage.oxygen_saturation}%, Temp {triage.temperature}°C"})

    return render(request, 'hms/consultation_create.html', {
        'form': form,
        'triage': triage,
        'patient': patient,
        'allergies': allergies,
    })


# ==============================================================================
# 5. DIAGNOSTICS: LABORATORY (LIS) & RADIOLOGY (RIS)
# ==============================================================================

@login_required
def diagnostic_order_create(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = DiagnosticOrderForm(request.POST)
        if form.is_valid():
            service = form.cleaned_data['service']
            indication = form.cleaned_data['clinical_indication']

            order_num = f"ORD-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
            sample_barcode = f"BAR-{uuid.uuid4().hex[:8].upper()}"

            diag_order = DiagnosticOrder.objects.create(
                order_number=order_num,
                patient=patient,
                service=service,
                ordered_by=request.user,
                clinical_indication=indication,
                sample_barcode=sample_barcode,
                status='PENDING_SAMPLE'
            )

            # Auto-post charge
            BillingService.post_charge(
                patient=patient,
                module='LABORATORY' if service.category == 'LAB' else 'RADIOLOGY',
                description=f"{service.get_category_display()}: {service.name}",
                unit_price=service.standard_fee,
                quantity=1
            )
            BillingService.generate_or_update_patient_invoice(patient)

            messages.success(request, f"Diagnostic order created for {service.name} (Barcode: {sample_barcode})")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = DiagnosticOrderForm()
    return render(request, 'hms/diagnostic_order_create.html', {'form': form, 'patient': patient})


@login_required
def lab_worklist(request):
    pending_orders = DiagnosticOrder.objects.filter(
        status__in=['PENDING_SAMPLE', 'IN_ANALYSIS']
    ).order_by('-created_at')
    verified_orders = DiagnosticOrder.objects.filter(
        status='VERIFIED'
    ).order_by('-verified_at')[:15]
    return render(request, 'hms/lab_worklist.html', {
        'pending_orders': pending_orders,
        'verified_orders': verified_orders,
    })


@login_required
def lab_collect_sample(request, order_id):
    order = get_object_or_404(DiagnosticOrder, id=order_id)
    order.status = 'IN_ANALYSIS'
    order.save(update_fields=['status'])
    messages.info(request, f"Sample collected for {order.service.name}. Analyzer processing initiated.")
    return redirect('lab_worklist')


@login_required
def lab_result_verify(request, order_id):
    order = get_object_or_404(DiagnosticOrder, id=order_id)
    if request.method == 'POST':
        form = DiagnosticResultForm(request.POST, instance=order)
        if form.is_valid():
            diag = form.save(commit=False)
            diag.status = 'VERIFIED'
            diag.verified_by = request.user
            diag.verified_at = timezone.now()
            diag.save()

            # Check if flagged critical
            if diag.is_critical_value:
                ClinicalSafetyService.flag_critical_lab_value(
                    diag, diag.service.name, diag.result_value, diag.service.critical_alert_threshold or 'Pathological Range'
                )
                messages.warning(request, f"CRITICAL RESULT ESCALATED: Emergency alert sent to attending physician!")
            else:
                messages.success(request, f"Test result verified and released into patient EMR.")
            return redirect('lab_worklist')
    else:
        form = DiagnosticResultForm(instance=order)
    return render(request, 'hms/lab_result_verify.html', {'form': form, 'order': order})


# ==============================================================================
# 6. PHARMACY OPERATIONS & FEFO DISPENSING
# ==============================================================================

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

            # 1. Clinical Decision Support allergy contraindication check
            allergy_alert = ClinicalSafetyService.check_drug_allergies(patient, drug)
            if allergy_alert:
                messages.error(
                    request,
                    f"CDSS SAFETY ALERT: Patient has documented allergy to '{allergy_alert.message}'. Prescription recorded with critical warning."
                )

            # Check active prescription
            rx_number = f"RX-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
            prescription = Prescription.objects.create(
                prescription_number=rx_number,
                patient=patient,
                doctor=request.user,
                status='PENDING_PAYMENT'
            )

            item = PrescriptionItem.objects.create(
                prescription=prescription,
                drug=drug,
                dosage=dosage,
                duration_days=duration,
                quantity_prescribed=qty
            )

            # Auto-post charge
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

    # Gatekeeping check: cannot dispense unless cleared or disaster mode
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
    return render(request, 'hms/drug_inventory.html', {'drugs': drugs, 'batches': batches})


# ==============================================================================
# 7. INPATIENT WARD, BED MAP & BEDSIDE eMAR
# ==============================================================================

@login_required
def ward_bed_map(request):
    wards = Ward.objects.prefetch_related('beds').all()
    active_admissions = InpatientAdmission.objects.filter(status='ADMITTED')
    return render(request, 'hms/ward_bed_map.html', {
        'wards': wards,
        'active_admissions': active_admissions,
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


# ==============================================================================
# 8. BILLING, SPLIT-BILLING & CASHIER SETTLEMENT
# ==============================================================================

@login_required
def billing_cashier(request):
    pending_invoices = Invoice.objects.filter(status='PENDING').order_by('-created_at')
    paid_invoices = Invoice.objects.filter(status='PAID').order_by('-created_at')[:15]
    waived_invoices = Invoice.objects.filter(status='DISASTER_WAIVED')
    return render(request, 'hms/billing_cashier.html', {
        'pending_invoices': pending_invoices,
        'paid_invoices': paid_invoices,
        'waived_invoices': waived_invoices,
    })


@login_required
def invoice_detail(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id)
    charges = ChargeItem.objects.filter(patient=invoice.patient)
    receipts = invoice.receipts.all()

    if request.method == 'POST':
        form = PaymentCollectionForm(request.POST)
        if form.is_valid():
            amount = form.cleaned_data['amount_paid']
            method = form.cleaned_data['payment_method']
            ref = form.cleaned_data['reference_code']
            receipt = BillingService.process_payment(
                invoice=invoice,
                amount_paid=amount,
                payment_method=method,
                cashier=request.user,
                reference_code=ref
            )
            messages.success(
                request,
                f"PAYMENT RECORDED: Receipt #{receipt.receipt_number} issued for ${amount}. Clearance flag updated."
            )
            return redirect('invoice_detail', invoice_id=invoice.id)
    else:
        # Prepopulate with patient balance due
        form = PaymentCollectionForm(initial={'amount_paid': invoice.balance_due})

    return render(request, 'hms/invoice_detail.html', {
        'invoice': invoice,
        'charges': charges,
        'receipts': receipts,
        'form': form,
    })


# ==============================================================================
# 9. CLINICAL SAFETY ALERT CENTER
# ==============================================================================

@login_required
def clinical_alerts(request):
    alerts = ClinicalSafetyAlert.objects.all().order_by('-created_at')
    return render(request, 'hms/clinical_alerts.html', {'alerts': alerts})


@login_required
def acknowledge_alert(request, alert_id):
    alert = get_object_or_404(ClinicalSafetyAlert, id=alert_id)
    alert.is_acknowledged = True
    alert.acknowledged_by = request.user
    alert.save()
    messages.info(request, f"Alert acknowledged by Dr. {request.user.last_name or request.user.username}.")
    return redirect('clinical_alerts')


# ==============================================================================
# 10. DISASTER / MASS CASUALTY SURGE OVERRIDE
# ==============================================================================

@login_required
def disaster_mode_toggle(request):
    state = DisasterModeState.get_state()
    state.is_active = not state.is_active
    state.activated_at = timezone.now() if state.is_active else None
    state.activated_by = request.user if state.is_active else None
    state.reason = "Mass casualty disaster surge override activated by executive command." if state.is_active else "Standard hospital operations restored."
    state.save()

    AuditLog.objects.create(
        user=request.user,
        action="DISASTER_MODE_TOGGLED",
        resource_type="DisasterModeState",
        resource_id=str(state.id),
        details=f"Disaster mode is now {'ACTIVE' if state.is_active else 'DEACTIVATED'}"
    )

    if state.is_active:
        messages.error(
            request,
            "CRITICAL PROTOCOL: EMERGENCY DISASTER SURGE MODE ACTIVATED. Standard billing gatekeeping bypassed; rapid anonymous MRN intake enabled."
        )
    else:
        messages.success(request, "Hospital returned to standard operational governance mode.")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


# ==============================================================================
# 11. EXECUTIVE REPORTING & DHIS2 DISEASE SURVEILLANCE
# ==============================================================================

@login_required
def analytics_surveillance(request):
    # Disease surveillance by ICD-10
    disease_counts = ConsultationNote.objects.values(
        'primary_icd10__code', 'primary_icd10__description', 'primary_icd10__category'
    ).annotate(case_count=Count('id')).order_by('-case_count')

    # Department revenue breakdown
    revenue_by_module = ChargeItem.objects.values('module').annotate(
        total_billed=Sum('total_amount'),
        total_insurance=Sum('insurance_portion'),
        total_patient=Sum('patient_copay_portion')
    ).order_by('-total_billed')

    # Ward occupancy breakdown
    ward_stats = Ward.objects.annotate(
        total_beds=Count('beds'),
        occupied_beds=Count('beds', filter=Q(beds__status='OCCUPIED'))
    )

    return render(request, 'hms/analytics_surveillance.html', {
        'disease_counts': disease_counts,
        'revenue_by_module': revenue_by_module,
        'ward_stats': ward_stats,
    })
