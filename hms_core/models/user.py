from django.db import models
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.conf import settings
import datetime


class CustomUser(AbstractUser):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    employee_id = models.CharField(max_length=30, unique=True, null=True, blank=True)
    phone_number = models.CharField(max_length=25, blank=True, null=True, help_text="Primary phone number")
    date_of_birth = models.DateField(blank=True, null=True, help_text="Date of Birth (Optional)")
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True, null=True)
    national_id = models.CharField(max_length=40, blank=True, null=True, help_text="National ID / Passport Number")
    
    # Professional & Clinical Attributes
    department = models.CharField(max_length=100, default='General Practice', blank=True)
    designation = models.CharField(max_length=100, blank=True, null=True, help_text="e.g. Senior Consultant, Lead Triage Nurse, Chief Pharmacist")
    license_number = models.CharField(max_length=60, blank=True, null=True, help_text="Medical Council License / Reg Number")
    emergency_contact_phone = models.CharField(max_length=25, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    is_staff_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['username']

    @property
    def full_name(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name if name else self.username

    @property
    def primary_role(self):
        if self.is_superuser:
            return "System Administrator"
        group = self.groups.first()
        return group.name if group else (self.designation or "Staff")

    def has_role(self, role_name):
        return self.is_superuser or self.groups.filter(name__iexact=role_name).exists()

    @property
    def is_physician(self):
        return self.has_role("Physician / Specialist") or self.groups.filter(name__icontains="Physician").exists()

    @property
    def is_nurse(self):
        return self.has_role("Triage & Ward Nurse") or self.groups.filter(name__icontains="Nurse").exists()

    @property
    def is_pharmacist(self):
        return self.has_role("Pharmacist") or self.groups.filter(name__icontains="Pharmacist").exists()

    @property
    def is_lab_tech(self):
        return self.has_role("Laboratory Specialist") or self.groups.filter(name__icontains="Lab").exists()

    @property
    def is_cashier(self):
        return self.has_role("Billing & Cashier") or self.groups.filter(name__icontains="Billing").exists()

    @property
    def is_staff_member(self):
        return (
            self.is_staff or 
            self.is_superuser or 
            self.is_physician or 
            self.is_nurse or 
            self.is_pharmacist or 
            self.is_lab_tech or 
            self.is_cashier or 
            self.is_admin_or_executive
        )

    @property
    def is_patient(self):
        """Returns True only if the user is a pure patient portal user without staff privileging"""
        return not self.is_staff_member

    @property
    def is_admin_or_executive(self):
        return (
            self.is_superuser or 
            self.has_role("Hospital Executive / Administrator") or 
            self.groups.filter(name__icontains="Executive").exists() or 
            self.groups.filter(name__icontains="Admin").exists()
        )

    def __str__(self):
        return f"{self.full_name} ({self.primary_role})"


class DisasterModeState(models.Model):
    is_active = models.BooleanField(default=False)
    activated_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    reason = models.TextField(default="Standard Operational Mode")

    @classmethod
    def get_state(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj

    def __str__(self):
        return f"Disaster Mode: {'ACTIVE (SURGE OVERRIDE)' if self.is_active else 'STANDBY'}"


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=100)
    resource_type = models.CharField(max_length=50)
    resource_id = models.CharField(max_length=50, blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M')}] {self.user} - {self.action} on {self.resource_type}"
