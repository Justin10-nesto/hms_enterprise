from django.db import models
from django.conf import settings
from decimal import Decimal
from .patient import Patient
from .emr import ConsultationNote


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
