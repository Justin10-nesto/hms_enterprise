from django.db import models
from hms_core.models import CustomUser, Patient, ICD10Code


class ProblemStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    CHRONIC = 'CHRONIC', 'Chronic Long-Term'
    INACTIVE = 'INACTIVE', 'Inactive / Dormant'
    RESOLVED = 'RESOLVED', 'Resolved'


class ProblemList(models.Model):
    """
    Longitudinal Problem List capturing patient ongoing chronic conditions,
    diagnoses, and surgical histories across multiple hospital visits.
    """
    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name='problem_list_entries'
    )
    icd10 = models.ForeignKey(
        ICD10Code,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='problem_list_records'
    )
    condition_name = models.CharField(max_length=255)
    onset_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=ProblemStatus.choices,
        default=ProblemStatus.ACTIVE,
        db_index=True
    )
    clinical_notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recorded_problems'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['status', '-updated_at']

    def __str__(self):
        return f"{self.patient.full_name}: {self.condition_name} ({self.get_status_display()})"
