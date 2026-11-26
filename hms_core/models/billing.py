from django.db import models
from django.conf import settings
from decimal import Decimal
from .patient import Patient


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
