from django.db import models
from django.conf import settings
from decimal import Decimal
import datetime
from .patient import Patient
from .emr import ConsultationNote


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
