from django.db import models
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError
from decimal import Decimal
import datetime


# ==============================================================================
# 1. CUSTOM BASE USER MODEL & RBAC (GROUP-BASED PERMISSIONS)
# ==============================================================================

class CustomUser(AbstractUser):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    employee_id = models.CharField(max_length=30, unique=True, null=True, blank=True)
    phone_number = models.CharField(max_length=25, blank=True, null=True, help_text="Primary phone number")
    date_of_birth = models.DateField(blank=True, null=True, help_text="Date of Birth (Optional)")
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True, null=True)
    national_id = models.CharField(max_length=40, blank=True, null=True, help_text="National ID / Passport Number")
    
    # Professional & Clinical Attributes
    department = models.CharField(max_length=100, default='General Practice', blank=True)
    designation = models.CharField(max_length=100, blank=True, null=True, help_text="e.g. Senior Consultant, Lead Triage Nurse, Chief Pharmacist")
    license_number = models.CharField(max_length=60, blank=True, null=True, help_text="Medical Council License / Reg Number")
    emergency_contact_phone = models.CharField(max_length=25, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    is_staff_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['username']

    @property
    def full_name(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name if name else self.username

    @property
    def primary_role(self):
        """Returns the primary assigned Group name or Superuser status"""
        if self.is_superuser:
            return "System Administrator"
        group = self.groups.first()
        return group.name if group else (self.designation or "Staff")

    def has_role(self, role_name):
        return self.is_superuser or self.groups.filter(name__iexact=role_name).exists()

    @property
    def is_physician(self):
        return self.has_role("Physician / Specialist") or self.groups.filter(name__icontains="Physician").exists()

    @property
    def is_nurse(self):
        return self.has_role("Triage & Ward Nurse") or self.groups.filter(name__icontains="Nurse").exists()

    @property
    def is_pharmacist(self):
        return self.has_role("Pharmacist") or self.groups.filter(name__icontains="Pharmacist").exists()

    @property
    def is_lab_tech(self):
        return self.has_role("Laboratory Specialist") or self.groups.filter(name__icontains="Lab").exists()

    @property
    def is_cashier(self):
        return self.has_role("Billing & Cashier") or self.groups.filter(name__icontains="Billing").exists()

    def __str__(self):
        return f"{self.full_name} ({self.primary_role})"


class DisasterModeState(models.Model):
    """
    Singleton for Emergency Disaster Response Mode.
    Bypasses billing gatekeeping & enables anonymous surge MRN generation.
    """
    is_active = models.BooleanField(default=False)
    activated_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    reason = models.TextField(default="Standard Operational Mode")

    @classmethod
    def get_state(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj

    def __str__(self):
        return f"Disaster Mode: {'ACTIVE (SURGE OVERRIDE)' if self.is_active else 'STANDBY'}"


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=100)
    resource_type = models.CharField(max_length=50)
    resource_id = models.CharField(max_length=50, blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M')}] {self.user} - {self.action} on {self.resource_type}"


# ==============================================================================
# 2. PATIENT REGISTRY & MASTER PATIENT INDEX (EMPI)
# ==============================================================================

class Patient(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    BLOOD_GROUPS = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
        ('UNKNOWN', 'Unknown'),
    ]

    mrn = models.CharField(max_length=32, unique=True, db_index=True)
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, default='M')
    national_id = models.CharField(max_length=40, blank=True, null=True, db_index=True)
    phone = models.CharField(max_length=25, db_index=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    blood_group = models.CharField(max_length=10, choices=BLOOD_GROUPS, default='UNKNOWN')

    # Emergency Contacts
    emergency_contact_name = models.CharField(max_length=100, blank=True, null=True)
    emergency_contact_phone = models.CharField(max_length=25, blank=True, null=True)
    emergency_contact_relation = models.CharField(max_length=50, blank=True, null=True)

    # Insurance / Payer Details
    insurance_provider = models.CharField(max_length=100, default='Self-Pay / Cash')
    insurance_policy_number = models.CharField(max_length=60, blank=True, null=True)
    insurance_scheme = models.CharField(max_length=60, default='Standard Cash Tariff')
    copay_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Flags
    is_emergency_surge = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self):
        if not self.dob:
            return "N/A"
        today = datetime.date.today()
        return today.year - self.dob.year - ((today.month, today.day) < (self.dob.month, self.dob.day))

    def __str__(self):
        return f"{self.full_name} [{self.mrn}]"


class PatientAllergy(models.Model):
    SEVERITY_CHOICES = [
        ('MILD', 'Mild'),
        ('MODERATE', 'Moderate'),
        ('SEVERE', 'Severe / Anaphylaxis Risk'),
    ]
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='allergies')
    allergen = models.CharField(max_length=100)
    reaction = models.CharField(max_length=200, blank=True, null=True)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='MODERATE')
    logged_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient.full_name} - Allergy: {self.allergen} ({self.severity})"


# ==============================================================================
# 3. CLINICAL TRIAGE & EARLY WARNING SCORING (NEWS2 / EWS)
# ==============================================================================

class AcuityLevel(models.TextChoices):
    RED = 'RED', 'Red (Immediate / Resuscitation)'
    YELLOW = 'YELLOW', 'Yellow (Urgent / High Risk)'
    GREEN = 'GREEN', 'Green (Standard / Non-Urgent)'


class TriageSession(models.Model):
    STATUS_CHOICES = [
        ('WAITING', 'Waiting for Doctor'),
        ('IN_CONSULTATION', 'In Doctor Consultation'),
        ('ADMITTED', 'Admitted to Inpatient Ward'),
        ('DISCHARGED', 'Discharged / Completed'),
    ]

    AVPU_CHOICES = [
        ('ALERT', 'Alert (Normal)'),
        ('VOICE', 'Responds to Voice'),
        ('PAIN', 'Responds to Pain'),
        ('UNRESPONSIVE', 'Unresponsive'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='triage_sessions')
    triaged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    chief_complaint = models.TextField()

    # Vitals
    systolic_bp = models.PositiveIntegerField(help_text="mmHg")
    diastolic_bp = models.PositiveIntegerField(help_text="mmHg")
    heart_rate = models.PositiveIntegerField(help_text="bpm")
    respiratory_rate = models.PositiveIntegerField(help_text="breaths/min")
    temperature = models.DecimalField(max_digits=4, decimal_places=1, help_text="°C")
    oxygen_saturation = models.PositiveIntegerField(help_text="SpO2 %")
    consciousness_level = models.CharField(max_length=15, choices=AVPU_CHOICES, default='ALERT')
    pain_score = models.PositiveIntegerField(default=0, help_text="0-10 scale")

    # Automated Clinical Scores
    news2_score = models.PositiveIntegerField(default=0)
    acuity = models.CharField(max_length=10, choices=AcuityLevel.choices, default=AcuityLevel.GREEN)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='WAITING')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def compute_news2(self):
        score = 0
        if self.respiratory_rate <= 8:
            score += 3
        elif 9 <= self.respiratory_rate <= 11:
            score += 1
        elif 12 <= self.respiratory_rate <= 20:
            score += 0
        elif 21 <= self.respiratory_rate <= 24:
            score += 2
        else:
            score += 3

        if self.oxygen_saturation <= 91:
            score += 3
        elif 92 <= self.oxygen_saturation <= 93:
            score += 2
        elif 94 <= self.oxygen_saturation <= 95:
            score += 1
        else:
            score += 0

        if self.systolic_bp <= 90:
            score += 3
        elif 91 <= self.systolic_bp <= 100:
            score += 2
        elif 101 <= self.systolic_bp <= 110:
            score += 1
        elif 111 <= self.systolic_bp <= 219:
            score += 0
        else:
            score += 3

        if self.heart_rate <= 40:
            score += 3
        elif 41 <= self.heart_rate <= 50:
            score += 1
        elif 51 <= self.heart_rate <= 90:
            score += 0
        elif 91 <= self.heart_rate <= 110:
            score += 1
        elif 111 <= self.heart_rate <= 130:
            score += 2
        else:
            score += 3

        if self.consciousness_level != 'ALERT':
            score += 3

        temp = float(self.temperature)
        if temp <= 35.0:
            score += 3
        elif 35.1 <= temp <= 36.0:
            score += 1
        elif 36.1 <= temp <= 38.0:
            score += 0
        elif 38.1 <= temp <= 39.0:
            score += 1
        else:
            score += 2

        self.news2_score = score
        if score >= 7 or self.consciousness_level == 'UNRESPONSIVE' or self.systolic_bp < 80:
            self.acuity = AcuityLevel.RED
        elif score >= 4:
            self.acuity = AcuityLevel.YELLOW
        else:
            self.acuity = AcuityLevel.GREEN
        return self.news2_score

    def save(self, *args, **kwargs):
        self.compute_news2()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Triage for {self.patient.full_name} [{self.get_acuity_display()}] Score: {self.news2_score}"


# ==============================================================================
# 4. EMR CONSULTATION & ICD-10 DIAGNOSIS CODING
# ==============================================================================

class ICD10Code(models.Model):
    code = models.CharField(max_length=15, unique=True, db_index=True)
    description = models.CharField(max_length=255)
    category = models.CharField(max_length=100, default='General Clinical')

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.description}"


class ConsultationNote(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='consultations')
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='doctor_consultations')
    triage = models.ForeignKey(TriageSession, on_delete=models.SET_NULL, null=True, blank=True, related_name='consultations')

    subjective = models.TextField(help_text="Chief complaint, HPI, review of systems")
    objective = models.TextField(help_text="Physical exam, vital sign interpretation")
    assessment = models.TextField(help_text="Clinical synthesis & diagnostic formulation")
    plan = models.TextField(help_text="Therapeutic interventions, orders, patient education")

    primary_icd10 = models.ForeignKey(ICD10Code, on_delete=models.PROTECT, related_name='primary_consultations')
    secondary_icd10 = models.ManyToManyField(ICD10Code, blank=True, related_name='secondary_consultations')

    follow_up_date = models.DateField(null=True, blank=True)
    is_finalized = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Consultation: {self.patient.full_name} by Dr. {self.doctor.last_name} ({self.created_at.strftime('%Y-%m-%d')})"


# ==============================================================================
# 5. DIAGNOSTICS: LABORATORY INFORMATION SYSTEM (LIS) & RIS/PACS
# ==============================================================================

class ServiceCategory(models.TextChoices):
    LABORATORY = 'LAB', 'Laboratory Test'
    RADIOLOGY = 'RAD', 'Radiology / Imaging Modality'
    PROCEDURE = 'PROC', 'Clinical Bedside Procedure'


class DiagnosticCatalog(models.Model):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30, unique=True)
    category = models.CharField(max_length=10, choices=ServiceCategory.choices, default=ServiceCategory.LABORATORY)
    standard_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('50.00'))

    normal_min = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    normal_max = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    unit_of_measure = models.CharField(max_length=30, blank=True, null=True)
    critical_alert_threshold = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return f"[{self.get_category_display()}] {self.name} ({self.code}) - ${self.standard_fee}"


class DiagnosticOrder(models.Model):
    STATUS_CHOICES = [
        ('PENDING_SAMPLE', 'Pending Sample Collection'),
        ('IN_ANALYSIS', 'Under Processing / Analyzer Running'),
        ('VERIFIED', 'Result Verified & Released'),
        ('CANCELLED', 'Order Cancelled'),
    ]

    order_number = models.CharField(max_length=32, unique=True, db_index=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='diagnostic_orders')
    consultation = models.ForeignKey(ConsultationNote, on_delete=models.SET_NULL, null=True, blank=True)
    service = models.ForeignKey(DiagnosticCatalog, on_delete=models.CASCADE)
    ordered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='ordered_diagnostics')
    clinical_indication = models.CharField(max_length=255, blank=True, null=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING_SAMPLE')
    sample_barcode = models.CharField(max_length=40, blank=True, null=True)
    result_value = models.CharField(max_length=255, blank=True, null=True)
    result_interpretation = models.TextField(blank=True, null=True)
    is_critical_value = models.BooleanField(default=False)

    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_diagnostics')
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order #{self.order_number}: {self.service.name} for {self.patient.full_name}"


# ==============================================================================
# 6. PHARMACY OPERATIONS & FEFO INVENTORY CONTROL
# ==============================================================================

class DrugFormulary(models.Model):
    brand_name = models.CharField(max_length=100)
    generic_name = models.CharField(max_length=100, db_index=True)
    dosage_form = models.CharField(max_length=50, default='Tablet')
    strength = models.CharField(max_length=50, default='500mg')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('5.00'))
    is_antibiotic = models.BooleanField(default=False)
    known_contraindications = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.brand_name} ({self.generic_name} {self.strength})"


class DrugBatch(models.Model):
    drug = models.ForeignKey(DrugFormulary, on_delete=models.CASCADE, related_name='batches')
    batch_number = models.CharField(max_length=50)
    quantity_available = models.PositiveIntegerField(default=100)
    expiry_date = models.DateField(help_text="Enforces First-Expired, First-Out (FEFO)")
    received_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['expiry_date']

    @property
    def is_expired(self):
        return self.expiry_date < datetime.date.today()

    def __str__(self):
        return f"{self.drug.brand_name} - Batch {self.batch_number} (Exp: {self.expiry_date}) [Qty: {self.quantity_available}]"


class Prescription(models.Model):
    STATUS_CHOICES = [
        ('PENDING_PAYMENT', 'Pending Financial Clearance'),
        ('CLEARED', 'Financial Clearance Approved'),
        ('DISPENSED', 'Medication Dispensed to Patient'),
        ('CANCELLED', 'Prescription Voided'),
    ]

    prescription_number = models.CharField(max_length=32, unique=True, db_index=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='prescriptions')
    consultation = models.ForeignKey(ConsultationNote, on_delete=models.SET_NULL, null=True, blank=True)
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING_PAYMENT')
    clinical_instructions = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Prescription #{self.prescription_number} for {self.patient.full_name} ({self.get_status_display()})"


class PrescriptionItem(models.Model):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='items')
    drug = models.ForeignKey(DrugFormulary, on_delete=models.CASCADE)
    dosage = models.CharField(max_length=100, default='1 tablet orally 3 times daily')
    duration_days = models.PositiveIntegerField(default=5)
    quantity_prescribed = models.PositiveIntegerField(default=15)
    allocated_batch = models.ForeignKey(DrugBatch, on_delete=models.SET_NULL, null=True, blank=True)
    is_dispensed = models.BooleanField(default=False)
    dispensed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    dispensed_at = models.DateTimeField(null=True, blank=True)

    @property
    def total_price(self):
        return Decimal(self.quantity_prescribed) * self.drug.unit_price

    def __str__(self):
        return f"{self.drug.brand_name} x {self.quantity_prescribed} for Rx #{self.prescription.prescription_number}"


# ==============================================================================
# 7. INPATIENT WARD, BED MANAGEMENT & BEDSIDE eMAR
# ==============================================================================

class Ward(models.Model):
    WARD_TYPES = [
        ('GENERAL', 'General Medical/Surgical Ward'),
        ('ICU', 'Intensive Care Unit (ICU/CCU)'),
        ('PEDIATRIC', 'Pediatric Ward'),
        ('MATERNITY', 'Maternal & Neonatal Wing'),
        ('EMERGENCY', 'Emergency Observation Bay'),
    ]
    name = models.CharField(max_length=100)
    ward_type = models.CharField(max_length=20, choices=WARD_TYPES, default='GENERAL')
    floor = models.CharField(max_length=20, default='1st Floor')
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('150.00'))

    def __str__(self):
        return f"{self.name} ({self.get_ward_type_display()}) - Rate: ${self.daily_rate}/day"


class BedStatus(models.TextChoices):
    VACANT = 'VACANT', 'Vacant / Ready'
    OCCUPIED = 'OCCUPIED', 'Occupied'
    CLEANING = 'CLEANING', 'Housekeeping / Sanitization'
    MAINTENANCE = 'MAINTENANCE', 'Out of Service'


class Bed(models.Model):
    ward = models.ForeignKey(Ward, on_delete=models.CASCADE, related_name='beds')
    bed_number = models.CharField(max_length=20)
    status = models.CharField(max_length=15, choices=BedStatus.choices, default=BedStatus.VACANT)

    class Meta:
        unique_together = ('ward', 'bed_number')
        ordering = ['ward', 'bed_number']

    def __str__(self):
        return f"{self.ward.name} - Bed {self.bed_number} [{self.get_status_display()}]"


class InpatientAdmission(models.Model):
    ADMIT_STATUS = [
        ('ADMITTED', 'Currently Inpatient'),
        ('DISCHARGED', 'Discharged'),
    ]

    admission_number = models.CharField(max_length=32, unique=True, db_index=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='admissions')
    bed = models.ForeignKey(Bed, on_delete=models.SET_NULL, null=True, related_name='admissions')
    admitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    admission_reason = models.TextField()
    admission_date = models.DateTimeField(default=timezone.now)
    discharge_date = models.DateTimeField(null=True, blank=True)
    discharge_summary = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=15, choices=ADMIT_STATUS, default='ADMITTED')

    class Meta:
        ordering = ['-admission_date']

    def __str__(self):
        return f"Admission #{self.admission_number} - {self.patient.full_name} ({self.bed})"


class BedsideEMAR(models.Model):
    DOSE_STATUS = [
        ('SCHEDULED', 'Scheduled'),
        ('ADMINISTERED', 'Administered / Signed Off'),
        ('MISSED', 'Missed'),
        ('HELD', 'Clinically Held / Contraindicated'),
    ]

    admission = models.ForeignKey(InpatientAdmission, on_delete=models.CASCADE, related_name='emar_records')
    medication_name = models.CharField(max_length=100)
    dosage = models.CharField(max_length=100)
    route = models.CharField(max_length=30, default='Oral (PO)')
    scheduled_time = models.DateTimeField()
    administered_time = models.DateTimeField(null=True, blank=True)
    administered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=DOSE_STATUS, default='SCHEDULED')
    nurse_notes = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        ordering = ['scheduled_time']

    def __str__(self):
        return f"eMAR: {self.medication_name} for {self.admission.patient.full_name} ({self.get_status_display()})"


# ==============================================================================
# 8. FINANCIAL & REVENUE CYCLE MANAGEMENT (RCM) & BILLING GATEKEEPING
# ==============================================================================

class ChargeItem(models.Model):
    MODULE_CHOICES = [
        ('CONSULTATION', 'Doctor Consultation Fee'),
        ('LABORATORY', 'Laboratory Diagnostic Fee'),
        ('RADIOLOGY', 'Radiology / Imaging Fee'),
        ('PHARMACY', 'Prescription Pharmacy Item'),
        ('BED_STAY', 'Inpatient Room & Bed Charge'),
        ('PROCEDURE', 'Surgical / Bedside Procedure'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='charges')
    module = models.CharField(max_length=20, choices=MODULE_CHOICES)
    description = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)

    insurance_portion = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    patient_copay_portion = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    is_settled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.total_amount = self.unit_price * Decimal(self.quantity)
        if self.patient.insurance_provider and self.patient.insurance_provider != 'Self-Pay / Cash':
            copay_rate = self.patient.copay_percentage / Decimal('100.00')
            self.patient_copay_portion = (self.total_amount * copay_rate).quantize(Decimal('0.01'))
            self.insurance_portion = (self.total_amount - self.patient_copay_portion).quantize(Decimal('0.01'))
        else:
            self.insurance_portion = Decimal('0.00')
            self.patient_copay_portion = self.total_amount
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patient.full_name} - {self.description}: ${self.total_amount}"


class Invoice(models.Model):
    INVOICE_STATUS = [
        ('PENDING', 'Pending Payment'),
        ('PAID', 'Settled & Cleared'),
        ('DISASTER_WAIVED', 'Waived Under Disaster Surge Protocol'),
    ]

    invoice_number = models.CharField(max_length=32, unique=True, db_index=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='invoices')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    insurance_covered = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    patient_payable = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=20, choices=INVOICE_STATUS, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def balance_due(self):
        return max(Decimal('0.00'), self.patient_payable - self.amount_paid)

    def __str__(self):
        return f"Invoice #{self.invoice_number} for {self.patient.full_name} (${self.total_amount}) [{self.get_status_display()}]"


class PaymentReceipt(models.Model):
    PAYMENT_METHODS = [
        ('CASH', 'Cash Counter'),
        ('CARD', 'Credit / Debit Card'),
        ('MOBILE_MONEY', 'M-Pesa / Mobile Payment Gateway'),
        ('INSURANCE_CLAIM', 'Insurance Direct Billing (NHIF/SHA)'),
        ('DISASTER_OVERRIDE', 'Disaster Protocol Emergency Waiver'),
    ]

    receipt_number = models.CharField(max_length=32, unique=True, db_index=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='receipts')
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=25, choices=PAYMENT_METHODS, default='CASH')
    reference_code = models.CharField(max_length=60, blank=True, null=True)
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"Receipt #{self.receipt_number} - ${self.amount_paid} via {self.get_payment_method_display()}"


# ==============================================================================
# 9. CLINICAL DECISION SUPPORT & REAL-TIME SAFETY ALERTS
# ==============================================================================

class ClinicalSafetyAlert(models.Model):
    ALERT_TYPES = [
        ('ALLERGY_CONFLICT', 'Contraindication: Documented Patient Allergy'),
        ('CRITICAL_LAB', 'Urgent Escalation: Critical Laboratory Threshold Hit'),
        ('HIGH_RISK_EWS', 'Deterioration Alert: High Early Warning Score (NEWS2 >= 7)'),
        ('DRUG_INTERACTION', 'Pharmacological Drug-Drug Contraindication'),
    ]

    ALERT_SEVERITY = [
        ('HIGH', 'High Acuity Alert'),
        ('CRITICAL', 'Life-Threatening Emergency'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='safety_alerts')
    alert_type = models.CharField(max_length=25, choices=ALERT_TYPES)
    severity = models.CharField(max_length=10, choices=ALERT_SEVERITY, default='HIGH')
    message = models.TextField()
    is_acknowledged = models.BooleanField(default=False)
    acknowledged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.severity}] {self.get_alert_type_display()} for {self.patient.full_name}"
