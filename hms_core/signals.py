from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import CustomUser, Patient
from .services import PatientService


@receiver(post_save, sender=CustomUser)
def auto_create_patient_for_user(sender, instance, created, **kwargs):
    """
    UNIVERSAL PATIENT SIGNAL:
    Every user in the hospital system (Doctors, Nurses, Pharmacists, Lab Techs,
    Cashiers, Admins, and Self-Registered users) is also a patient and can
    receive clinical consultations, diagnostic tests, prescriptions, and care.
    """
    try:
        patient = getattr(instance, 'patient_record', None)
        if not patient:
            # Check by national ID or phone if pre-existing in EMPI
            if instance.national_id:
                patient = Patient.objects.filter(national_id=instance.national_id, user__isnull=True).first()
            if not patient and instance.phone_number:
                patient = Patient.objects.filter(phone=instance.phone_number, user__isnull=True).first()

            if patient:
                # Link existing patient record to user
                patient.user = instance
                patient.save(update_fields=['user'])
            else:
                # Auto-generate new Patient in Master Patient Index (EMPI)
                mrn = PatientService.generate_mrn()
                Patient.objects.create(
                    user=instance,
                    mrn=mrn,
                    first_name=instance.first_name if instance.first_name else instance.username,
                    last_name=instance.last_name if instance.last_name else 'User',
                    dob=instance.date_of_birth,
                    gender=instance.gender if instance.gender else 'M',
                    national_id=instance.national_id,
                    phone=instance.phone_number if instance.phone_number else '0700000000',
                    email=instance.email if instance.email else None,
                    address=instance.address if instance.address else '',
                    blood_group='UNKNOWN',
                    insurance_provider='Self-Pay / Cash',
                )
    except Exception as e:
        # Avoid crashing user creation in case of signal anomalies
        import logging
        logging.getLogger(__name__).error(f"[SIGNAL ERROR] Failed to auto-create Patient for user {instance.username}: {e}")
