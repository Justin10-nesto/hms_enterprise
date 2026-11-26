import logging
from django.dispatch import Signal, receiver
from decimal import Decimal

logger = logging.getLogger(__name__)

# Key Inter-App Signals / Events
cpoe_order_created = Signal()     # args: order, user
diagnosis_logged = Signal()       # args: diagnosis, user
consultation_finalized = Signal() # args: consultation, user


@receiver(cpoe_order_created)
def handle_cpoe_order_created(sender, order, user=None, **kwargs):
    """
    Event handler when a doctor places a CPOE clinical order.
    Dispatches charge posting and diagnostic/pharmacy fulfillment routing.
    """
    try:
        from hms_core.services import BillingService
        from hms_core.models import AuditLog

        # Determine fee by order type
        unit_price = Decimal('50.00')
        module = 'PROCEDURE'
        if order.order_type == 'LABORATORY':
            unit_price = Decimal('40.00')
            module = 'LABORATORY'
        elif order.order_type == 'RADIOLOGY':
            unit_price = Decimal('90.00')
            module = 'RADIOLOGY'
        elif order.order_type == 'MEDICATION':
            unit_price = Decimal('15.00')
            module = 'PHARMACY'

        BillingService.post_charge(
            patient=order.patient,
            module=module,
            description=f"CPOE Order #{order.order_number}: {order.description}",
            unit_price=unit_price,
            quantity=1
        )
        BillingService.generate_or_update_patient_invoice(order.patient)

        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="CPOE_ORDER_DISPATCHED",
            resource_type="ClinicalOrder",
            resource_id=order.order_number,
            details=f"CPOE {order.order_number} ({order.get_order_type_display()}: {order.description}) dispatched for {order.patient.full_name}"
        )
        logger.info(f"[SIGNAL: cpoe_order_created] Dispatched {order.order_number}")
    except Exception as e:
        logger.warning(f"Error handling cpoe_order_created signal: {e}")


@receiver(diagnosis_logged)
def handle_diagnosis_logged(sender, diagnosis, user=None, **kwargs):
    """
    Event handler when an ICD-10 diagnosis is coded during consultation.
    Automatically syncs or adds to the patient's longitudinal Problem List.
    """
    try:
        from emr_consultation.models import ProblemList
        from hms_core.models import AuditLog

        consultation = diagnosis.consultation
        patient = consultation.patient

        # Add to patient's active Problem List if not already active
        prob, created = ProblemList.objects.get_or_create(
            patient=patient,
            icd10=diagnosis.icd10,
            defaults={
                'condition_name': diagnosis.icd10.description,
                'status': 'ACTIVE',
                'recorded_by': user
            }
        )

        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="DIAGNOSIS_CODED",
            resource_type="DiagnosisCoding",
            resource_id=str(diagnosis.id),
            details=f"Coded {diagnosis.icd10.code} ({diagnosis.icd10.description}) as {diagnosis.diagnosis_type} for {patient.full_name}"
        )
        logger.info(f"[SIGNAL: diagnosis_logged] Synced diagnosis {diagnosis.icd10.code} to Problem List")
    except Exception as e:
        logger.warning(f"Error handling diagnosis_logged signal: {e}")


@receiver(consultation_finalized)
def handle_consultation_finalized(sender, consultation, user=None, **kwargs):
    """
    Event handler when a doctor signs off on a consultation note.
    Posts physician consultation fee and updates invoice ledger.
    """
    try:
        from hms_core.services import BillingService
        from hms_core.models import AuditLog

        consultation_fee = Decimal('80.00')
        BillingService.post_charge(
            patient=consultation.patient,
            module='CONSULTATION',
            description=f"Physician Consultation Note #{consultation.consultation_number} - Dr. {consultation.doctor.last_name}",
            unit_price=consultation_fee,
            quantity=1
        )
        BillingService.generate_or_update_patient_invoice(consultation.patient)

        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="CONSULTATION_FINALIZED",
            resource_type="ConsultationNote",
            resource_id=consultation.consultation_number,
            details=f"Consultation {consultation.consultation_number} signed off for {consultation.patient.full_name} by Dr. {consultation.doctor.last_name}"
        )
        logger.info(f"[SIGNAL: consultation_finalized] Finalized {consultation.consultation_number}")
    except Exception as e:
        logger.warning(f"Error handling consultation_finalized signal: {e}")
