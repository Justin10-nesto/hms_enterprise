from django.db import models
from django.conf import settings
from django.utils import timezone


class TokenPriority(models.TextChoices):
    NORMAL = 'NORMAL', 'Standard Outpatient (Green)'
    URGENT = 'URGENT', 'Urgent / Elevated Triage (Yellow)'
    VIP = 'VIP', 'Special Needs / Fast-Track'
    EMERGENCY = 'EMERGENCY', 'Emergency Clinical Priority (Red)'


class TokenStatus(models.TextChoices):
    ISSUED = 'ISSUED', 'Waiting in Reception / Lobby'
    CALLED = 'CALLED', 'Called to Examination Room'
    IN_CONSULTATION = 'IN_CONSULTATION', 'Under Active Doctor Consultation'
    COMPLETED = 'COMPLETED', 'Session Concluded'
    NO_SHOW = 'NO_SHOW', 'Patient Did Not Report'
    CANCELLED = 'CANCELLED', 'Token Voided'


class QueueToken(models.Model):
    """
    Real-time waiting room digital queue token for live lobby TV screens,
    digital signage, and audio chime calling systems.
    """
    token_number = models.CharField(
        max_length=20,
        db_index=True,
        help_text="Token alphanumeric sequence e.g. A-001, B-012"
    )
    date = models.DateField(default=timezone.now, db_index=True)
    department = models.CharField(max_length=100, default="Outpatient Department")
    room_number = models.CharField(max_length=50, default="Room 1")
    patient = models.ForeignKey(
        'hms_core.Patient',
        on_delete=models.CASCADE,
        related_name='queue_tokens'
    )
    booking = models.ForeignKey(
        'scheduling_queues.Booking',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tokens'
    )
    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='served_tokens'
    )
    priority = models.CharField(
        max_length=15,
        choices=TokenPriority.choices,
        default=TokenPriority.NORMAL,
        db_index=True
    )
    status = models.CharField(
        max_length=20,
        choices=TokenStatus.choices,
        default=TokenStatus.ISSUED,
        db_index=True
    )

    issued_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True, blank=True)
    consultation_start_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    wait_time_minutes = models.PositiveIntegerField(default=0)
    service_time_minutes = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = [
            models.Case(
                models.When(priority=TokenPriority.EMERGENCY, then=1),
                models.When(priority=TokenPriority.URGENT, then=2),
                models.When(priority=TokenPriority.VIP, then=3),
                default=4,
                output_field=models.IntegerField()
            ),
            'issued_at'
        ]
        verbose_name = "Queue Token"
        verbose_name_plural = "Queue Tokens"

    def mark_called(self, room_number=None, user=None):
        self.status = TokenStatus.CALLED
        self.called_at = timezone.now()
        if room_number:
            self.room_number = room_number
        if user and not self.practitioner:
            self.practitioner = user
        if self.issued_at:
            delta = (self.called_at - self.issued_at).total_seconds() / 60.0
            self.wait_time_minutes = int(max(0, round(delta)))
        self.save()

    def mark_in_consultation(self):
        self.status = TokenStatus.IN_CONSULTATION
        self.consultation_start_at = timezone.now()
        self.save()

    def mark_completed(self):
        self.status = TokenStatus.COMPLETED
        self.completed_at = timezone.now()
        start = self.consultation_start_at or self.called_at or self.issued_at
        if start:
            delta = (self.completed_at - start).total_seconds() / 60.0
            self.service_time_minutes = int(max(0, round(delta)))
        self.save()

    def __str__(self):
        return f"Token [{self.token_number}] - {self.patient.full_name} ({self.get_priority_display()}) [{self.get_status_display()}]"
