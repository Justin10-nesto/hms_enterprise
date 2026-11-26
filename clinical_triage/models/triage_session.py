from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid


class TriageCategory(models.TextChoices):
    OPD = 'OPD', 'Outpatient Ambulatory Intake'
    EMERGENCY = 'EMERGENCY', 'Emergency & Trauma (ER)'
    PEDIATRIC = 'PEDIATRIC', 'Pediatric Triage'
    SURGE = 'SURGE', 'Rapid Disaster Surge'


class TriageStatus(models.TextChoices):
    WAITING = 'WAITING', 'Waiting for Clinician Consultation'
    IN_CONSULTATION = 'IN_CONSULTATION', 'Active in Doctor Consultation'
    ADMITTED = 'ADMITTED', 'Transferred to Inpatient Ward'
    DISCHARGED = 'DISCHARGED', 'Discharged from Triage'


class TriageSession(models.Model):
    """
    Intake triage encounter linking nursing assessment, multiple vital sign sets,
    NEWS2 scoring, and prioritized queue tags.
    """
    triage_number = models.CharField(
        max_length=32,
        unique=True,
        db_index=True,
        help_text="Immutable triage identifier (e.g. TRG-2026-X99)"
    )
    patient = models.ForeignKey(
        'hms_core.Patient',
        on_delete=models.CASCADE,
        related_name='triage_encounters'
    )
    triaged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conducted_triages'
    )
    category = models.CharField(
        max_length=20,
        choices=TriageCategory.choices,
        default=TriageCategory.OPD
    )
    status = models.CharField(
        max_length=20,
        choices=TriageStatus.choices,
        default=TriageStatus.WAITING,
        db_index=True
    )
    chief_complaint = models.TextField(
        help_text="Presenting symptoms, duration, and patient description"
    )
    nursing_notes = models.TextField(blank=True, null=True)

    arrived_at = models.DateTimeField(default=timezone.now)
    triaged_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-triaged_at']
        verbose_name = "Triage Session"
        verbose_name_plural = "Triage Sessions"

    @classmethod
    def generate_triage_number(cls):
        year = timezone.now().year
        token = uuid.uuid4().hex[:6].upper()
        return f"TRG-{year}-{token}"

    @property
    def latest_vitals(self):
        return self.vital_sign_sets.order_by('-recorded_at').first()

    @property
    def current_ews(self):
        v = self.latest_vitals
        return v.early_warning_score if (v and hasattr(v, 'early_warning_score')) else None

    @property
    def acuity(self):
        if hasattr(self, 'acuity_tag'):
            return self.acuity_tag.acuity_color
        return 'GREEN'

    def __str__(self):
        return f"Triage #{self.triage_number} - {self.patient.full_name} [{self.get_status_display()}]"
