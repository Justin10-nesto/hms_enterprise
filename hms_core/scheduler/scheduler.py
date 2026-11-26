import os
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from .cron_jobs import (
    cron_daily_inpatient_bed_charges,
    cron_fefo_expiry_scanner,
    cron_overdue_emar_scanner
)

logger = logging.getLogger(__name__)
_scheduler = None


def start_hms_scheduler():
    global _scheduler
    # Prevent duplicate scheduler execution when Django autoreload is active
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    # In dev mode, only run in the main child worker process
    if os.environ.get('RUN_MAIN') != 'true' and os.environ.get('DJANGO_SETTINGS_MODULE'):
        return None

    try:
        _scheduler = BackgroundScheduler(daemon=True)

        # 1. Daily Inpatient Bed Charges Accrual (Midnight Cron: 00:00)
        _scheduler.add_job(
            cron_daily_inpatient_bed_charges,
            trigger=CronTrigger(hour=0, minute=0),
            id='daily_inpatient_bed_charges',
            name='Daily Inpatient Bed Stay Charge Accrual',
            replace_existing=True
        )

        # 2. FEFO Expiry & Stock Deterioration Scanner (Daily at 06:00 AM)
        _scheduler.add_job(
            cron_fefo_expiry_scanner,
            trigger=CronTrigger(hour=6, minute=0),
            id='fefo_expiry_scanner',
            name='FEFO Drug Batch Expiry Scanner',
            replace_existing=True
        )

        # 3. Overdue eMAR Medication Dose Check (Every 30 minutes)
        _scheduler.add_job(
            cron_overdue_emar_scanner,
            trigger=IntervalTrigger(minutes=30),
            id='overdue_emar_scanner',
            name='Overdue Inpatient eMAR Dose Scanner',
            replace_existing=True
        )

        _scheduler.start()
        logger.info("[APScheduler] Enterprise HMS Background Cron Scheduler successfully started with 3 active healthcare tasks.")
    except Exception as e:
        logger.error(f"[APScheduler ERROR] Failed to initialize background scheduler: {e}")

    return _scheduler
