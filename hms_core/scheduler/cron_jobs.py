import datetime
import logging
from decimal import Decimal
from django.utils import timezone
from django.db import transaction

from hms_core.models import (
    InpatientAdmission, Bed, DrugBatch, BedsideEMAR,
    ClinicalSafetyAlert, AuditLog
)
from hms_core.services import BillingService

logger = logging.getLogger(__name__)


def cron_daily_inpatient_bed_charges():
    """
    CRON JOB: Runs daily to auto-accrue room charges for active inpatients.
    Prevents revenue leakage by posting room fees directly into patient ledgers.
    """
    logger.info("[CRON] Executing Inpatient Daily Bed Charge Accrual...")
    active_admissions = InpatientAdmission.objects.filter(status='ADMITTED', bed__isnull=False)
    count = 0

    for adm in active_admissions:
        try:
            bed = adm.bed
            daily_rate = bed.ward.daily_rate
            charge_desc = f"Inpatient Daily Bed Accommodation - {bed.ward.name} (Bed {bed.bed_number})"
            
            # Post room charge
            BillingService.post_charge(
                patient=adm.patient,
                module='BED_STAY',
                description=charge_desc,
                unit_price=daily_rate,
                quantity=1
            )
            BillingService.generate_or_update_patient_invoice(adm.patient)
            count += 1
        except Exception as e:
            logger.error(f"[CRON ERROR] Failed bed charge for Admission {adm.admission_number}: {e}")

    logger.info(f"[CRON SUCCESS] Accrued daily bed charges for {count} active inpatients.")
    return count


def cron_fefo_expiry_scanner():
    """
    CRON JOB: Scans drug batches for near-expiry (FEFO) and expired medications.
    Generates automated alerts to pharmacists to prioritize stock usage.
    """
    logger.info("[CRON] Executing FEFO Drug Batch Expiry Scanner...")
    today = datetime.date.today()
    threshold_date = today + datetime.timedelta(days=60) # 60 days near-expiry warning

    # 1. Check near-expiry batches
    near_expiry_batches = DrugBatch.objects.filter(
        quantity_available__gt=0,
        expiry_date__gte=today,
        expiry_date__lte=threshold_date
    )

    for b in near_expiry_batches:
        alert_msg = f"FEFO Near-Expiry Alert: Batch {b.batch_number} of {b.drug.brand_name} ({b.quantity_available} units left) expires on {b.expiry_date}. Prioritize dispensing."
        # Create alert if not already logged recently
        logger.warning(f"[FEFO ALERT] {alert_msg}")

    # 2. Check expired batches
    expired_batches = DrugBatch.objects.filter(
        quantity_available__gt=0,
        expiry_date__lt=today
    )

    for b in expired_batches:
        alert_msg = f"EXPIRED STOCK CONTRAINDICATION: Batch {b.batch_number} of {b.drug.brand_name} has expired on {b.expiry_date}. Quarantine immediately."
        logger.error(f"[EXPIRED STOCK] {alert_msg}")

    logger.info(f"[CRON SUCCESS] FEFO scanner finished: {near_expiry_batches.count()} near-expiry, {expired_batches.count()} expired batches found.")
    return near_expiry_batches.count()


def cron_overdue_emar_scanner():
    """
    CRON JOB: Detects scheduled bedside medication doses that have passed scheduled time without nurse sign-off.
    """
    logger.info("[CRON] Executing Bedside eMAR Overdue Dose Scanner...")
    one_hour_ago = timezone.now() - datetime.timedelta(hours=1)
    overdue_doses = BedsideEMAR.objects.filter(
        status='SCHEDULED',
        scheduled_time__lte=one_hour_ago
    )

    count = overdue_doses.count()
    if count > 0:
        logger.warning(f"[eMAR AUDIT] {count} scheduled medication doses are past due by >1 hour without nurse sign-off.")

    return count
