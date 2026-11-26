from django.db import models
from .triage_session import TriageSession
from .vital_signs import VitalSignSet, ConsciousnessLevel


class EWSScoreSystem(models.TextChoices):
    NEWS2 = 'NEWS2', 'National Early Warning Score 2 (Adult)'
    PEWS = 'PEWS', 'Pediatric Early Warning Score'
    MEOWS = 'MEOWS', 'Modified Early Obstetric Warning Score'


class EWSRiskLevel(models.TextChoices):
    LOW = 'LOW', 'Low Risk (Score 0-4)'
    MEDIUM = 'MEDIUM', 'Medium Risk / Key Parameter Red Flag (Score 5-6)'
    HIGH = 'HIGH', 'High Clinical Risk / Deterioration (Score >= 7)'


class EarlyWarningScore(models.Model):
    """
    Standardized algorithmic Early Warning Score (NEWS2) computed from a VitalSignSet.
    Enforces the Royal College of Physicians physiological scoring guidelines.
    """
    triage_session = models.ForeignKey(
        TriageSession,
        on_delete=models.CASCADE,
        related_name='ews_calculations'
    )
    vital_signs = models.OneToOneField(
        VitalSignSet,
        on_delete=models.CASCADE,
        related_name='early_warning_score'
    )
    score_system = models.CharField(
        max_length=15,
        choices=EWSScoreSystem.choices,
        default=EWSScoreSystem.NEWS2
    )

    # NEWS2 Component Sub-Scores (0 to 3)
    respiratory_rate_score = models.PositiveSmallIntegerField(default=0)
    spo2_score = models.PositiveSmallIntegerField(default=0)
    supplemental_o2_score = models.PositiveSmallIntegerField(default=0)
    systolic_bp_score = models.PositiveSmallIntegerField(default=0)
    heart_rate_score = models.PositiveSmallIntegerField(default=0)
    consciousness_score = models.PositiveSmallIntegerField(default=0)
    temperature_score = models.PositiveSmallIntegerField(default=0)

    total_score = models.PositiveSmallIntegerField(default=0, db_index=True)
    risk_level = models.CharField(
        max_length=15,
        choices=EWSRiskLevel.choices,
        default=EWSRiskLevel.LOW,
        db_index=True
    )
    escalation_protocol = models.TextField(blank=True, null=True)
    calculated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-calculated_at']
        verbose_name = "Early Warning Score (EWS)"
        verbose_name_plural = "Early Warning Scores (EWS)"

    @classmethod
    def calculate_news2(cls, vitals: VitalSignSet) -> 'EarlyWarningScore':
        """
        Calculates NEWS2 sub-scores and aggregates total according to clinical guidelines.
        """
        # 1. Respiration Rate (breaths/min)
        rr = vitals.respiratory_rate
        if rr <= 8 or rr >= 25:
            rr_score = 3
        elif 21 <= rr <= 24:
            rr_score = 2
        elif 9 <= rr <= 11:
            rr_score = 1
        else:
            rr_score = 0

        # 2. SpO2 Oxygen Saturation Scale 1 (%)
        spo2 = vitals.oxygen_saturation
        if spo2 <= 91:
            spo2_score = 3
        elif 92 <= spo2 <= 93:
            spo2_score = 2
        elif 94 <= spo2 <= 95:
            spo2_score = 1
        else:
            spo2_score = 0

        # 3. Supplemental Oxygen
        o2_score = 2 if vitals.supplemental_oxygen else 0

        # 4. Systolic Blood Pressure (mmHg)
        sbp = vitals.systolic_bp
        if sbp <= 90 or sbp >= 220:
            sbp_score = 3
        elif 91 <= sbp <= 100:
            sbp_score = 2
        elif 101 <= sbp <= 110:
            sbp_score = 1
        else:
            sbp_score = 0

        # 5. Heart Rate (bpm)
        hr = vitals.heart_rate
        if hr <= 40 or hr >= 131:
            hr_score = 3
        elif 111 <= hr <= 130:
            hr_score = 2
        elif 41 <= hr <= 50 or 91 <= hr <= 110:
            hr_score = 1
        else:
            hr_score = 0

        # 6. Consciousness (AVPU)
        c_score = 0 if vitals.consciousness_level == ConsciousnessLevel.ALERT else 3

        # 7. Temperature (°C)
        temp = float(vitals.temperature)
        if temp <= 35.0:
            temp_score = 3
        elif temp >= 39.1:
            temp_score = 2
        elif 35.1 <= temp <= 36.0 or 38.1 <= temp <= 39.0:
            temp_score = 1
        else:
            temp_score = 0

        total = rr_score + spo2_score + o2_score + sbp_score + hr_score + c_score + temp_score

        # Determine clinical risk level & protocol
        single_parameter_extreme = any(s == 3 for s in [rr_score, spo2_score, sbp_score, hr_score, c_score, temp_score])

        if total >= 7:
            risk = EWSRiskLevel.HIGH
            protocol = "HIGH CLINICAL RISK: Immediate emergency physician bedside evaluation. Continuous vital sign monitoring. Prepare for ICU / CCU escalation."
        elif total >= 5 or single_parameter_extreme:
            risk = EWSRiskLevel.MEDIUM
            protocol = "MEDIUM CLINICAL RISK: Urgent review by attending doctor within 30 minutes. Increase nursing monitoring frequency to minimum 1-hourly."
        else:
            risk = EWSRiskLevel.LOW
            protocol = "LOW CLINICAL RISK: Standard outpatient / ward nursing observations every 4-6 hours."

        ews, created = cls.objects.update_or_create(
            vital_signs=vitals,
            defaults={
                'triage_session': vitals.triage_session,
                'score_system': EWSScoreSystem.NEWS2,
                'respiratory_rate_score': rr_score,
                'spo2_score': spo2_score,
                'supplemental_o2_score': o2_score,
                'systolic_bp_score': sbp_score,
                'heart_rate_score': hr_score,
                'consciousness_score': c_score,
                'temperature_score': temp_score,
                'total_score': total,
                'risk_level': risk,
                'escalation_protocol': protocol
            }
        )
        return ews

    def __str__(self):
        return f"{self.score_system} Total: {self.total_score} ({self.get_risk_level_display()})"
