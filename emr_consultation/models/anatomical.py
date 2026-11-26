from django.db import models
from hms_core.models import Patient
from .consultation_note import ConsultationNote


class BodyRegion(models.TextChoices):
    HEAD_NECK = 'HEAD_NECK', 'Head & Neck'
    CHEST_THORAX = 'CHEST_THORAX', 'Chest & Thorax'
    ABDOMEN = 'ABDOMEN', 'Abdomen'
    PELVIS_GROIN = 'PELVIS_GROIN', 'Pelvis & Inguinal'
    UPPER_EXTREMITY_RIGHT = 'UPPER_EXTREMITY_RIGHT', 'Right Arm / Hand'
    UPPER_EXTREMITY_LEFT = 'UPPER_EXTREMITY_LEFT', 'Left Arm / Hand'
    LOWER_EXTREMITY_RIGHT = 'LOWER_EXTREMITY_RIGHT', 'Right Leg / Foot'
    LOWER_EXTREMITY_LEFT = 'LOWER_EXTREMITY_LEFT', 'Left Leg / Foot'
    SPINE_BACK = 'SPINE_BACK', 'Spine & Posterior Trunk'
    GENERAL_SYSTEMIC = 'GENERAL_SYSTEMIC', 'General / Systemic'


class FindingType(models.TextChoices):
    PAIN_TENDERNESS = 'PAIN_TENDERNESS', 'Pain / Focal Tenderness'
    WOUND_LACERATION = 'WOUND_LACERATION', 'Wound / Laceration / Burn'
    LESION_RASH = 'LESION_RASH', 'Skin Lesion / Rash'
    SWELLING_EDEMA = 'SWELLING_EDEMA', 'Mass / Swelling / Edema'
    SURGICAL_SCAR = 'SURGICAL_SCAR', 'Surgical Scar'
    FRACTURE_DEFORMITY = 'FRACTURE_DEFORMITY', 'Suspected Fracture / Deformity'
    OTHER = 'OTHER', 'Other Clinical Finding'


class FindingSeverity(models.TextChoices):
    MILD = 'MILD', 'Mild'
    MODERATE = 'MODERATE', 'Moderate'
    SEVERE = 'SEVERE', 'Severe'


class BodyView(models.TextChoices):
    ANTERIOR = 'ANTERIOR', 'Anterior (Front)'
    POSTERIOR = 'POSTERIOR', 'Posterior (Back)'


class AnatomicalMapping(models.Model):
    """
    2D interactive anatomical body diagram point-mapping for trauma,
    dermatology, surgical markings, and physical examination findings.
    """
    consultation = models.ForeignKey(
        ConsultationNote,
        on_delete=models.CASCADE,
        related_name='anatomical_findings'
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name='anatomical_mappings'
    )
    body_view = models.CharField(
        max_length=15,
        choices=BodyView.choices,
        default=BodyView.ANTERIOR
    )
    body_region = models.CharField(
        max_length=30,
        choices=BodyRegion.choices
    )
    finding_type = models.CharField(
        max_length=30,
        choices=FindingType.choices
    )
    severity = models.CharField(
        max_length=15,
        choices=FindingSeverity.choices,
        default=FindingSeverity.MODERATE
    )
    coordinates_x = models.FloatField(
        help_text="X-coordinate relative percentage (0.0 to 100.0)"
    )
    coordinates_y = models.FloatField(
        help_text="Y-coordinate relative percentage (0.0 to 100.0)"
    )
    clinical_description = models.TextField(
        help_text="Detailed physical exam description of the focal finding"
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f"{self.get_finding_type_display()} on {self.get_body_region_display()} ({self.severity})"
