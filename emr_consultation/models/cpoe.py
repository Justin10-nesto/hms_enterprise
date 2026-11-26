import uuid
from django.db import models
from django.utils import timezone
from hms_core.models import CustomUser, Patient
from .consultation_note import ConsultationNote


class OrderType(models.TextChoices):
    LABORATORY = 'LABORATORY', 'Laboratory Test'
    RADIOLOGY = 'RADIOLOGY', 'Radiology / Imaging'
    MEDICATION = 'MEDICATION', 'E-Prescription Medication'
    PROCEDURE = 'PROCEDURE', 'Bedside / Minor Procedure'
    NURSING_CARE = 'NURSING_CARE', 'Nursing Care Directive'
    DIETARY = 'DIETARY', 'Dietary & Nutrition Order'


class OrderPriority(models.TextChoices):
    ROUTINE = 'ROUTINE', 'Routine'
    URGENT = 'URGENT', 'Urgent'
    STAT = 'STAT', 'STAT (Immediate Emergency)'


class FulfillmentStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending Dispatch'
    IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
    COMPLETED = 'COMPLETED', 'Fulfilled / Completed'
    CANCELED = 'CANCELED', 'Canceled'


class ClinicalOrder(models.Model):
    """
    Computerized Provider Order Entry (CPOE) digital order placed by clinician.
    Directs to diagnostic labs, radiology PACS, pharmacy, or nursing station.
    """
    order_number = models.CharField(max_length=64, unique=True, db_index=True)
    consultation = models.ForeignKey(
        ConsultationNote,
        on_delete=models.CASCADE,
        related_name='orders'
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name='cpoe_orders'
    )
    doctor = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='cpoe_orders_placed'
    )
    order_type = models.CharField(
        max_length=20,
        choices=OrderType.choices,
        db_index=True
    )
    clinical_priority = models.CharField(
        max_length=15,
        choices=OrderPriority.choices,
        default=OrderPriority.ROUTINE
    )
    description = models.CharField(
        max_length=255,
        help_text="Order title e.g. 'Full Blood Count (FBC)', 'Chest X-Ray PA View'"
    )
    dosage_instructions = models.CharField(
        max_length=255,
        blank=True,
        help_text="Dosage, route, and frequency for medications (e.g. 500mg PO TID x 7d)"
    )
    instructions = models.TextField(
        blank=True,
        help_text="Clinical justification, special prep, or nursing directives"
    )
    fulfillment_status = models.CharField(
        max_length=20,
        choices=FulfillmentStatus.choices,
        default=FulfillmentStatus.PENDING,
        db_index=True
    )

    ordered_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-clinical_priority', '-ordered_at']

    def __str__(self):
        return f"{self.order_number} ({self.get_order_type_display()}): {self.description}"

    @classmethod
    def generate_order_number(cls):
        date_str = timezone.now().strftime('%Y%m%d')
        unique_suffix = uuid.uuid4().hex[:6].upper()
        return f"ORD-{date_str}-{unique_suffix}"
