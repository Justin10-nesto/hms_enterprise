from django.core.management.base import BaseCommand
from hms_core.scheduler.cron_jobs import (
    cron_daily_inpatient_bed_charges,
    cron_fefo_expiry_scanner,
    cron_overdue_emar_scanner
)


class Command(BaseCommand):
    help = "Manually executes all APScheduler enterprise cron jobs (Bed charges, FEFO expiry, eMAR audit)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE(">>> Triggering Inpatient Daily Bed Stay Charges Cron..."))
        bed_count = cron_daily_inpatient_bed_charges()
        self.stdout.write(self.style.SUCCESS(f"  [+] Accrued room charges for {bed_count} active inpatient bed stays."))

        self.stdout.write(self.style.NOTICE("\n>>> Triggering FEFO Inventory Expiry Scanner Cron..."))
        fefo_count = cron_fefo_expiry_scanner()
        self.stdout.write(self.style.SUCCESS(f"  [+] Scanned pharmaceutical batches for FEFO early-warning compliance."))

        self.stdout.write(self.style.NOTICE("\n>>> Triggering Bedside eMAR Overdue Dose Audit Cron..."))
        emar_count = cron_overdue_emar_scanner()
        self.stdout.write(self.style.SUCCESS(f"  [+] Audited bedside medication schedules."))

        self.stdout.write(self.style.SUCCESS("\n========================================================"))
        self.stdout.write(self.style.SUCCESS(" All Enterprise APScheduler Cron Jobs Executed Successfully!"))
        self.stdout.write(self.style.SUCCESS("========================================================"))
