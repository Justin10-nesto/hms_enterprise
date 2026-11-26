from django.db import models
from hms_core.models import ICD10Code
from .consultation_note import ConsultationNote


class DiagnosisType(models.TextChoices):
    PRIMARY = 'PRIMARY', 'Primary Diagnosis'
    SECONDARY = 'SECONDARY', 'Secondary / Comorbidity'
    DIFFERENTIAL = 'DIFFERENTIAL', 'Differential Diagnosis'
    PROVISIONAL = 'PROVISIONAL', 'Provisional / Suspected'


class DiagnosisCertainty(models.TextChoices):
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    SUSPECTED = 'SUSPECTED', 'Suspected'
    RULED_OUT = 'RULED_OUT', 'Ruled Out'


class DiagnosisCoding(models.Model):
    """
    Granular ICD-10 clinical diagnosis assignment linked to a consultation encounter.
    """
    consultation = models.ForeignKey(
        ConsultationNote,
        on_delete=models.CASCADE,
        related_name='diagnoses'
    )
    icd10 = models.ForeignKey(
        ICD10Code,
        on_delete=models.PROTECT,
        related_name='clinical_diagnoses'
    )
    diagnosis_type = models.CharField(
        max_length=20,
        choices=DiagnosisType.choices,
        default=DiagnosisType.SECONDARY
    )
    certainty = models.CharField(
        max_length=20,
        choices=DiagnosisCertainty.choices,
        default=DiagnosisCertainty.CONFIRMED
    )
    clinical_notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['diagnosis_type', '-created_at']
        unique_together = ('consultation', 'icd10')

    def __str__(self):
        return f"{self.get_diagnosis_type_display()}: {self.icd10.code} - {self.icd10.description}"
