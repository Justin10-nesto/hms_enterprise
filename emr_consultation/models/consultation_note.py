import uuid
from django.db import models
from django.utils import timezone
from hms_core.models import CustomUser, Patient, ICD10Code


class ConsultationStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    FINALIZED = 'FINALIZED', 'Finalized / Signed'
    AMENDED = 'AMENDED', 'Amended'
    CANCELED = 'CANCELED', 'Canceled'


class PatientDisposition(models.TextChoices):
    DISCHARGED = 'DISCHARGED', 'Discharge Home'
    ADMIT_WARD = 'ADMIT_WARD', 'Admit to Inpatient Ward'
    ADMIT_ICU = 'ADMIT_ICU', 'Admit to ICU/HDU'
    REFERRAL = 'REFERRAL', 'Specialist Referral'
    FOLLOW_UP = 'FOLLOW_UP', 'Scheduled Follow-Up'
    EMERGENCY_TRANSFER = 'EMERGENCY_TRANSFER', 'Emergency Transfer'


class ConsultationNote(models.Model):
    """
    Core longitudinal doctor consultation record covering Structured SOAP:
    Subjective, Objective, Assessment, and Plan, with ICD-10 coding and CPOE.
    """
    consultation_number = models.CharField(max_length=64, unique=True, db_index=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='emr_consultations')
    doctor = models.ForeignKey(CustomUser, on_delete=models.PROTECT, related_name='emr_consultations_conducted')
    triage_session = models.ForeignKey(
        'clinical_triage.TriageSession',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='emr_consultations'
    )
    status = models.CharField(
        max_length=20,
        choices=ConsultationStatus.choices,
        default=ConsultationStatus.DRAFT,
        db_index=True
    )
    
    # --- Structured SOAP Documentation ---
    # Subjective: Chief complaint, history of present illness (HPI), past medical history, ROS
    subjective = models.TextField(
        help_text="Chief complaint, History of Present Illness (HPI), Review of Systems"
    )
    # Objective: Physical examination, vital sign reviews, observed signs
    objective = models.TextField(
        help_text="Physical examination findings, general condition, systemic reviews (CVS, RS, PA, CNS)"
    )
    # Assessment: Clinical synthesis, differential diagnoses, progression
    assessment = models.TextField(
        help_text="Clinical synthesis, diagnostic impression, and clinical problem evaluation"
    )
    # Plan: Interventions, therapies, patient education, diet, activity advice
    plan = models.TextField(
        help_text="Therapeutic interventions, orders, patient education, follow-up advice"
    )
    
    primary_icd10 = models.ForeignKey(
        ICD10Code,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='emr_primary_consultations',
        help_text="Mandatory primary ICD-10 coding unlocked before finalization"
    )
    disposition = models.CharField(
        max_length=30,
        choices=PatientDisposition.choices,
        default=PatientDisposition.DISCHARGED
    )
    follow_up_date = models.DateField(null=True, blank=True)
    confidential_clinical_notes = models.TextField(
        blank=True,
        help_text="Privileged clinician-to-clinician notes (hidden from patient portal)"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finalized_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.consultation_number} - {self.patient.full_name} ({self.get_status_display()})"

    @classmethod
    def generate_consultation_number(cls):
        date_str = timezone.now().strftime('%Y%m%d')
        unique_suffix = uuid.uuid4().hex[:6].upper()
        return f"CON-{date_str}-{unique_suffix}"

    @property
    def is_finalized(self):
        return self.status == ConsultationStatus.FINALIZED
