from django.db import models
from django.conf import settings
from .patient import Patient
from .triage import TriageSession


class ICD10Code(models.Model):
    code = models.CharField(max_length=15, unique=True, db_index=True)
    description = models.CharField(max_length=255)
    category = models.CharField(max_length=100, default='General Clinical')

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.description}"


class ConsultationNote(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='consultations')
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='doctor_consultations')
    triage = models.ForeignKey(TriageSession, on_delete=models.SET_NULL, null=True, blank=True, related_name='consultations')

    subjective = models.TextField(help_text="Chief complaint, HPI, review of systems")
    objective = models.TextField(help_text="Physical exam, vital sign interpretation")
    assessment = models.TextField(help_text="Clinical synthesis & diagnostic formulation")
    plan = models.TextField(help_text="Therapeutic interventions, orders, patient education")

    primary_icd10 = models.ForeignKey(ICD10Code, on_delete=models.PROTECT, related_name='primary_consultations')
    secondary_icd10 = models.ManyToManyField(ICD10Code, blank=True, related_name='secondary_consultations')

    follow_up_date = models.DateField(null=True, blank=True)
    is_finalized = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Consultation: {self.patient.full_name} by Dr. {self.doctor.last_name} ({self.created_at.strftime('%Y-%m-%d')})"
