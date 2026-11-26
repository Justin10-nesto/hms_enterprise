from django.db import models
from django.conf import settings
from .patient import Patient


class AcuityLevel(models.TextChoices):
    RED = 'RED', 'Red (Immediate / Resuscitation)'
    YELLOW = 'YELLOW', 'Yellow (Urgent / High Risk)'
    GREEN = 'GREEN', 'Green (Standard / Non-Urgent)'


class TriageSession(models.Model):
    STATUS_CHOICES = [
        ('WAITING', 'Waiting for Doctor'),
        ('IN_CONSULTATION', 'In Doctor Consultation'),
        ('ADMITTED', 'Admitted to Inpatient Ward'),
        ('DISCHARGED', 'Discharged / Completed'),
    ]

    AVPU_CHOICES = [
        ('ALERT', 'Alert (Normal)'),
        ('VOICE', 'Responds to Voice'),
        ('PAIN', 'Responds to Pain'),
        ('UNRESPONSIVE', 'Unresponsive'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='triage_sessions')
    triaged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    chief_complaint = models.TextField()

    # Vitals
    systolic_bp = models.PositiveIntegerField(help_text="mmHg")
    diastolic_bp = models.PositiveIntegerField(help_text="mmHg")
    heart_rate = models.PositiveIntegerField(help_text="bpm")
    respiratory_rate = models.PositiveIntegerField(help_text="breaths/min")
    temperature = models.DecimalField(max_digits=4, decimal_places=1, help_text="°C")
    oxygen_saturation = models.PositiveIntegerField(help_text="SpO2 %")
    consciousness_level = models.CharField(max_length=15, choices=AVPU_CHOICES, default='ALERT')
    pain_score = models.PositiveIntegerField(default=0, help_text="0-10 scale")

    news2_score = models.PositiveIntegerField(default=0)
    acuity = models.CharField(max_length=10, choices=AcuityLevel.choices, default=AcuityLevel.GREEN)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='WAITING')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def compute_news2(self):
        score = 0
        if self.respiratory_rate <= 8:
            score += 3
        elif 9 <= self.respiratory_rate <= 11:
            score += 1
        elif 12 <= self.respiratory_rate <= 20:
            score += 0
        elif 21 <= self.respiratory_rate <= 24:
            score += 2
        else:
            score += 3

        if self.oxygen_saturation <= 91:
            score += 3
        elif 92 <= self.oxygen_saturation <= 93:
            score += 2
        elif 94 <= self.oxygen_saturation <= 95:
            score += 1
        else:
            score += 0

        if self.systolic_bp <= 90:
            score += 3
        elif 91 <= self.systolic_bp <= 100:
            score += 2
        elif 101 <= self.systolic_bp <= 110:
            score += 1
        elif 111 <= self.systolic_bp <= 219:
            score += 0
        else:
            score += 3

        if self.heart_rate <= 40:
            score += 3
        elif 41 <= self.heart_rate <= 50:
            score += 1
        elif 51 <= self.heart_rate <= 90:
            score += 0
        elif 91 <= self.heart_rate <= 110:
            score += 1
        elif 111 <= self.heart_rate <= 130:
            score += 2
        else:
            score += 3

        if self.consciousness_level != 'ALERT':
            score += 3

        temp = float(self.temperature)
        if temp <= 35.0:
            score += 3
        elif 35.1 <= temp <= 36.0:
            score += 1
        elif 36.1 <= temp <= 38.0:
            score += 0
        elif 38.1 <= temp <= 39.0:
            score += 1
        else:
            score += 2

        self.news2_score = score
        if score >= 7 or self.consciousness_level == 'UNRESPONSIVE' or self.systolic_bp < 80:
            self.acuity = AcuityLevel.RED
        elif score >= 4:
            self.acuity = AcuityLevel.YELLOW
        else:
            self.acuity = AcuityLevel.GREEN
        return self.news2_score

    def save(self, *args, **kwargs):
        self.compute_news2()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Triage for {self.patient.full_name} [{self.get_acuity_display()}] Score: {self.news2_score}"
