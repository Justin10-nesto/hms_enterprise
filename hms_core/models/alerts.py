from django.db import models
from django.conf import settings
from .patient import Patient


class ClinicalSafetyAlert(models.Model):
    ALERT_TYPES = [
        ('ALLERGY_CONFLICT', 'Contraindication: Documented Patient Allergy'),
        ('CRITICAL_LAB', 'Urgent Escalation: Critical Laboratory Threshold Hit'),
        ('HIGH_RISK_EWS', 'Deterioration Alert: High Early Warning Score (NEWS2 >= 7)'),
        ('DRUG_INTERACTION', 'Pharmacological Drug-Drug Contraindication'),
    ]

    ALERT_SEVERITY = [
        ('HIGH', 'High Acuity Alert'),
        ('CRITICAL', 'Life-Threatening Emergency'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='safety_alerts')
    alert_type = models.CharField(max_length=25, choices=ALERT_TYPES)
    severity = models.CharField(max_length=10, choices=ALERT_SEVERITY, default='HIGH')
    message = models.TextField()
    is_acknowledged = models.BooleanField(default=False)
    acknowledged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.severity}] {self.get_alert_type_display()} for {self.patient.full_name}"
