from django.db import models
from django.conf import settings
from django.utils import timezone
from decimal import Decimal
from .patient import Patient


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
