import uuid
import datetime
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from django.db.models import Sum, Count, Q
from .models import (
    Patient, TriageSession, ConsultationNote, DiagnosticOrder,
    Prescription, PrescriptionItem, DrugBatch, Bed, InpatientAdmission,
    ChargeItem, Invoice, PaymentReceipt, ClinicalSafetyAlert, DisasterModeState,
    AuditLog, PatientAllergy
)


class PatientService:
    @staticmethod
    def generate_mrn(is_surge=False):
        year = datetime.date.today().year
        unique_suffix = uuid.uuid4().hex[:6].upper()
        if is_surge:
            return f"SURGE-{year}-{unique_suffix}"
        return f"MRN-{year}-{unique_suffix}"

    @staticmethod
    def register_patient(data, user=None, is_surge=False):
        # Algorithmic deduplication
        national_id = data.get('national_id', '').strip() or None
        phone = data.get('phone', '').strip()

        if not is_surge and national_id:
            existing = Patient.objects.filter(national_id=national_id).first()
            if existing:
                raise ValueError(f"Patient with National ID '{national_id}' already registered with MRN: {existing.mrn}")

        mrn = PatientService.generate_mrn(is_surge=is_surge)
        patient = Patient.objects.create(
            mrn=mrn,
            first_name=data.get('first_name', 'Anonymous' if is_surge else 'Unknown'),
            last_name=data.get('last_name', f'Patient-{mrn[-4:]}' if is_surge else 'Unknown'),
            dob=data.get('dob') or None,
            gender=data.get('gender', 'M'),
            national_id=national_id,
            phone=phone or ('0000000000' if is_surge else ''),
            email=data.get('email', '') or None,
            address=data.get('address', ''),
            blood_group=data.get('blood_group', 'UNKNOWN'),
            emergency_contact_name=data.get('emergency_contact_name', ''),
            emergency_contact_phone=data.get('emergency_contact_phone', ''),
            emergency_contact_relation=data.get('emergency_contact_relation', ''),
            insurance_provider=data.get('insurance_provider', 'Self-Pay / Cash'),
            insurance_policy_number=data.get('insurance_policy_number', ''),
            insurance_scheme=data.get('insurance_scheme', 'Standard Cash Tariff'),
            copay_percentage=Decimal(str(data.get('copay_percentage', 0))),
            is_emergency_surge=is_surge,
        )

        AuditLog.objects.create(
            user=user,
            action="PATIENT_REGISTRATION",
            resource_type="Patient",
            resource_id=patient.mrn,
            details=f"Registered patient {patient.full_name} ({'SURGE' if is_surge else 'STANDARD'})"
        )
        return patient


class ClinicalSafetyService:
    @staticmethod
    def check_and_alert_triage(triage_session):
        if triage_session.news2_score >= 7 or triage_session.acuity == 'RED':
            ClinicalSafetyAlert.objects.create(
                patient=triage_session.patient,
                alert_type='HIGH_RISK_EWS',
                severity='CRITICAL',
                message=f"Critical Deterioration Risk: Early Warning Score (NEWS2) is {triage_session.news2_score}. Immediate clinician evaluation required."
            )

    @staticmethod
    def check_drug_allergies(patient, drug_formulary):
        """
        Cross-checks documented allergies against prescribed drugs.
        """
        allergies = patient.allergies.all()
        conflicts = []
        for allergy in allergies:
            allergen_clean = allergy.allergen.lower()
            if (allergen_clean in drug_formulary.generic_name.lower() or 
                allergen_clean in drug_formulary.brand_name.lower() or
                (drug_formulary.known_contraindications and allergen_clean in drug_formulary.known_contraindications.lower())):
                conflicts.append(allergy)

        if conflicts:
            alert = ClinicalSafetyAlert.objects.create(
                patient=patient,
                alert_type='ALLERGY_CONFLICT',
                severity='CRITICAL',
                message=f"Contraindication Warning: Patient has documented allergy to '{conflicts[0].allergen}'. Prescribing {drug_formulary.brand_name} ({drug_formulary.generic_name}) carries high anaphylaxis/adverse reaction risk."
            )
            return alert
        return None

    @staticmethod
    def flag_critical_lab_value(diagnostic_order, test_name, value, threshold):
        diagnostic_order.is_critical_value = True
        diagnostic_order.save(update_fields=['is_critical_value'])
        return ClinicalSafetyAlert.objects.create(
            patient=diagnostic_order.patient,
            alert_type='CRITICAL_LAB',
            severity='CRITICAL',
            message=f"Life-Threatening Lab Alert: {test_name} result ({value}) exceeded critical threshold ({threshold}). Attending clinician notified."
        )


class BillingService:
    @staticmethod
    def post_charge(patient, module, description, unit_price, quantity=1):
        charge = ChargeItem.objects.create(
            patient=patient,
            module=module,
            description=description,
            unit_price=Decimal(str(unit_price)),
            quantity=quantity
        )
        return charge

    @staticmethod
    def generate_or_update_patient_invoice(patient):
        """
        Aggregates all unbilled/unsettled charges into a unified patient invoice.
        """
        unsettled_charges = ChargeItem.objects.filter(patient=patient, is_settled=False)
        if not unsettled_charges.exists():
            return None

        total_amount = unsettled_charges.aggregate(s=Sum('total_amount'))['s'] or Decimal('0.00')
        insurance_portion = unsettled_charges.aggregate(s=Sum('insurance_portion'))['s'] or Decimal('0.00')
        patient_portion = unsettled_charges.aggregate(s=Sum('patient_copay_portion'))['s'] or Decimal('0.00')

        # Check existing pending invoice
        invoice = Invoice.objects.filter(patient=patient, status='PENDING').first()
        if not invoice:
            inv_number = f"INV-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
            invoice = Invoice.objects.create(
                invoice_number=inv_number,
                patient=patient,
                total_amount=total_amount,
                insurance_covered=insurance_portion,
                patient_payable=patient_portion,
                amount_paid=Decimal('0.00'),
                status='PENDING'
            )
        else:
            invoice.total_amount = total_amount
            invoice.insurance_covered = insurance_portion
            invoice.patient_payable = patient_portion
            invoice.save()

        # If disaster mode is active, check if emergency waiver applies
        disaster_mode = DisasterModeState.get_state()
        if disaster_mode.is_active or patient.is_emergency_surge:
            invoice.status = 'DISASTER_WAIVED'
            invoice.save()
            unsettled_charges.update(is_settled=True)
            # Auto-clear prescriptions
            Prescription.objects.filter(patient=patient, status='PENDING_PAYMENT').update(status='CLEARED')

        return invoice

    @staticmethod
    @transaction.atomic
    def process_payment(invoice, amount_paid, payment_method, cashier=None, reference_code=""):
        receipt_num = f"RCP-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
        receipt = PaymentReceipt.objects.create(
            receipt_number=receipt_num,
            invoice=invoice,
            patient=invoice.patient,
            amount_paid=Decimal(str(amount_paid)),
            payment_method=payment_method,
            reference_code=reference_code,
            cashier=cashier
        )

        invoice.amount_paid += Decimal(str(amount_paid))
        if invoice.amount_paid >= invoice.patient_payable:
            invoice.status = 'PAID'
            # Mark all charges as settled
            ChargeItem.objects.filter(patient=invoice.patient, is_settled=False).update(is_settled=True)
            # Unlock prescriptions for dispensing (Clearance Gatekeeping)
            Prescription.objects.filter(patient=invoice.patient, status='PENDING_PAYMENT').update(status='CLEARED')
        invoice.save()

        AuditLog.objects.create(
            user=cashier,
            action="PAYMENT_RECEIVED",
            resource_type="Invoice",
            resource_id=invoice.invoice_number,
            details=f"Received payment of ${amount_paid} via {payment_method} for Invoice {invoice.invoice_number}"
        )
        return receipt


class PharmacyFEFOService:
    @staticmethod
    @transaction.atomic
    def dispense_prescription_item(prescription_item, user=None):
        """
        Enforces First-Expired, First-Out (FEFO) batch allocation.
        """
        drug = prescription_item.drug
        qty_needed = prescription_item.quantity_prescribed

        # Find earliest expiring non-expired batch with available stock
        today = datetime.date.today()
        batches = DrugBatch.objects.filter(
            drug=drug,
            quantity_available__gt=0,
            expiry_date__gte=today
        ).order_by('expiry_date')

        if not batches.exists():
            raise ValueError(f"Stockout Error: No active non-expired batch available for '{drug.brand_name}'.")

        allocated_batch = batches.first()
        if allocated_batch.quantity_available < qty_needed:
            raise ValueError(f"Insufficient Stock: Batch {allocated_batch.batch_number} has only {allocated_batch.quantity_available} units left (needed {qty_needed}).")

        # Deduct stock
        allocated_batch.quantity_available -= qty_needed
        allocated_batch.save(update_fields=['quantity_available'])

        prescription_item.allocated_batch = allocated_batch
        prescription_item.is_dispensed = True
        prescription_item.dispensed_by = user
        prescription_item.dispensed_at = timezone.now()
        prescription_item.save()

        # Check if entire prescription is dispensed
        prescription = prescription_item.prescription
        if not prescription.items.filter(is_dispensed=False).exists():
            prescription.status = 'DISPENSED'
            prescription.save(update_fields=['status'])

        AuditLog.objects.create(
            user=user,
            action="FEFO_MEDICATION_DISPENSED",
            resource_type="Prescription",
            resource_id=prescription.prescription_number,
            details=f"Dispensed {qty_needed} of {drug.brand_name} from Batch {allocated_batch.batch_number} (Exp: {allocated_batch.expiry_date})"
        )
        return allocated_batch


class InpatientService:
    @staticmethod
    @transaction.atomic
    def admit_patient(patient, bed, reason, user=None):
        if bed.status != 'VACANT':
            raise ValueError(f"Bed {bed.bed_number} in {bed.ward.name} is currently '{bed.get_status_display()}'. Only VACANT beds can be assigned.")

        admission_num = f"ADM-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
        admission = InpatientAdmission.objects.create(
            admission_number=admission_num,
            patient=patient,
            bed=bed,
            admitted_by=user,
            admission_reason=reason,
            status='ADMITTED'
        )

        bed.status = 'OCCUPIED'
        bed.save(update_fields=['status'])

        # Post initial room charge
        BillingService.post_charge(
            patient=patient,
            module='BED_STAY',
            description=f"Inpatient Bed Day 1 Admission - {bed.ward.name} (Bed {bed.bed_number})",
            unit_price=bed.ward.daily_rate,
            quantity=1
        )
        BillingService.generate_or_update_patient_invoice(patient)

        AuditLog.objects.create(
            user=user,
            action="INPATIENT_ADMISSION",
            resource_type="InpatientAdmission",
            resource_id=admission.admission_number,
            details=f"Admitted {patient.full_name} to {bed.ward.name} Bed {bed.bed_number}"
        )
        return admission

    @staticmethod
    @transaction.atomic
    def discharge_patient(admission, summary, user=None):
        admission.status = 'DISCHARGED'
        admission.discharge_date = timezone.now()
        admission.discharge_summary = summary
        admission.save()

        # Free the bed and mark it for housekeeping/cleaning
        if admission.bed:
            admission.bed.status = 'CLEANING'
            admission.bed.save(update_fields=['status'])

        BillingService.generate_or_update_patient_invoice(admission.patient)

        AuditLog.objects.create(
            user=user,
            action="INPATIENT_DISCHARGE",
            resource_type="InpatientAdmission",
            resource_id=admission.admission_number,
            details=f"Discharged {admission.patient.full_name}. Bed marked for sanitization."
        )
        return admission
