from django.core.management.base import BaseCommand
from hms_core.models import CustomUser, Patient
from hms_core.services import PatientService


class Command(BaseCommand):
    help = "Syncs all existing CustomUser accounts to have an attached Patient EMPI profile with unique lifelong MRN"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE(">>> Auditing and linking all CustomUsers as Patients..."))
        synced_count = 0

        for user in CustomUser.objects.all():
            patient = getattr(user, 'patient_record', None)
            if not patient:
                # Check if patient exists by national_id or phone
                if user.national_id:
                    patient = Patient.objects.filter(national_id=user.national_id, user__isnull=True).first()
                if not patient and user.phone_number:
                    patient = Patient.objects.filter(phone=user.phone_number, user__isnull=True).first()

                if patient:
                    patient.user = user
                    patient.save(update_fields=['user'])
                    self.stdout.write(f"  [+] Linked user '{user.username}' to existing patient MRN: {patient.mrn}")
                else:
                    mrn = PatientService.generate_mrn()
                    patient = Patient.objects.create(
                        user=user,
                        mrn=mrn,
                        first_name=user.first_name if user.first_name else user.username,
                        last_name=user.last_name if user.last_name else 'User',
                        dob=user.date_of_birth,
                        gender=user.gender if user.gender else 'M',
                        national_id=user.national_id,
                        phone=user.phone_number if user.phone_number else '0700000000',
                        email=user.email if user.email else None,
                        address=user.address if user.address else '',
                        blood_group='UNKNOWN',
                        insurance_provider='Self-Pay / Cash',
                    )
                    self.stdout.write(f"  [+] Generated new Patient profile for user '{user.username}' with MRN: {mrn}")
                synced_count += 1
            else:
                self.stdout.write(f"  [*] User '{user.username}' already has patient profile MRN: {patient.mrn}")

        self.stdout.write(self.style.SUCCESS(f"\n========================================================"))
        self.stdout.write(self.style.SUCCESS(f" Successfully verified/synced {synced_count} users as Patients!"))
        self.stdout.write(self.style.SUCCESS(f"========================================================"))
