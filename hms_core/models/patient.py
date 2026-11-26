from django.db import models
from django.conf import settings
from decimal import Decimal
import datetime


class Patient(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    BLOOD_GROUPS = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
        ('UNKNOWN', 'Unknown'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='patient_record')
    mrn = models.CharField(max_length=32, unique=True, db_index=True)
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, default='M')
    national_id = models.CharField(max_length=40, blank=True, null=True, db_index=True)
    phone = models.CharField(max_length=25, db_index=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    blood_group = models.CharField(max_length=10, choices=BLOOD_GROUPS, default='UNKNOWN')

    # Emergency Contacts
    emergency_contact_name = models.CharField(max_length=100, blank=True, null=True)
    emergency_contact_phone = models.CharField(max_length=25, blank=True, null=True)
    emergency_contact_relation = models.CharField(max_length=50, blank=True, null=True)

    # Insurance / Payer Details
    insurance_provider = models.CharField(max_length=100, default='Self-Pay / Cash')
    insurance_policy_number = models.CharField(max_length=60, blank=True, null=True)
    insurance_scheme = models.CharField(max_length=60, default='Standard Cash Tariff')
    copay_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Flags
    is_emergency_surge = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self):
        if not self.dob:
            return "N/A"
        today = datetime.date.today()
        return today.year - self.dob.year - ((today.month, today.day) < (self.dob.month, self.dob.day))

    @property
    def age_display(self):
        a = self.age
        return f"{a} yrs" if isinstance(a, int) else "N/A"

    @property
    def date_of_birth(self):
        return self.dob

    def __str__(self):
        return f"{self.full_name} [{self.mrn}]"


class PatientAllergy(models.Model):
    SEVERITY_CHOICES = [
        ('MILD', 'Mild'),
        ('MODERATE', 'Moderate'),
        ('SEVERE', 'Severe / Anaphylaxis Risk'),
    ]
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='allergies')
    allergen = models.CharField(max_length=100)
    reaction = models.CharField(max_length=200, blank=True, null=True)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='MODERATE')
    logged_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient.full_name} - Allergy: {self.allergen} ({self.severity})"
