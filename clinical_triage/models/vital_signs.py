from django.db import models
from django.conf import settings
from django.utils import timezone
from decimal import Decimal
from .triage_session import TriageSession


class ConsciousnessLevel(models.TextChoices):
    ALERT = 'A', 'Alert (A)'
    VOICE = 'V', 'Responds to Voice (V)'
    PAIN = 'P', 'Responds to Pain (P)'
    UNRESPONSIVE = 'U', 'Unresponsive (U)'


class VitalSignSet(models.Model):
    """
    Timestamped clinical vital sign measurements. Allows serial monitoring and re-triage over time.
    """
    triage_session = models.ForeignKey(
        TriageSession,
        on_delete=models.CASCADE,
        related_name='vital_sign_sets'
    )
    systolic_bp = models.PositiveIntegerField(help_text="Systolic Blood Pressure (mmHg)")
    diastolic_bp = models.PositiveIntegerField(help_text="Diastolic Blood Pressure (mmHg)")
    heart_rate = models.PositiveIntegerField(help_text="Heart Rate (bpm)")
    respiratory_rate = models.PositiveIntegerField(help_text="Respiratory Rate (breaths/min)")
    temperature = models.DecimalField(max_digits=4, decimal_places=1, help_text="Body Temperature (°C)")
    oxygen_saturation = models.PositiveIntegerField(help_text="SpO2 Blood Oxygen Saturation (%)")
    supplemental_oxygen = models.BooleanField(
        default=False,
        help_text="Patient receiving supplemental O2 via mask/cannula"
    )
    consciousness_level = models.CharField(
        max_length=2,
        choices=ConsciousnessLevel.choices,
        default=ConsciousnessLevel.ALERT
    )
    pain_score = models.PositiveIntegerField(
        default=0,
        help_text="Visual Analog Pain Scale 0-10"
    )
    blood_glucose = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Capillary Blood Glucose (mmol/L)"
    )

    # Anthropometric Measurements
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    bmi = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-recorded_at']
        verbose_name = "Vital Sign Set"
        verbose_name_plural = "Vital Sign Sets"

    def save(self, *args, **kwargs):
        if self.weight_kg and self.height_cm and self.height_cm > 0:
            height_m = self.height_cm / Decimal('100.0')
            self.bmi = (self.weight_kg / (height_m * height_m)).quantize(Decimal('0.1'))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Vitals @ {self.recorded_at.strftime('%H:%M')} | BP {self.systolic_bp}/{self.diastolic_bp}, HR {self.heart_rate}, SpO2 {self.oxygen_saturation}%"
