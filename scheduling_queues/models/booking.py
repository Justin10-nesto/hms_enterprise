from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid
from .roster import AppointmentSlot


class BookingChannel(models.TextChoices):
    ONLINE_PORTAL = 'ONLINE_PORTAL', 'Self-Service Patient Portal'
    RECEPTION_DESK = 'RECEPTION_DESK', 'Front Desk Walk-in / Intake'
    CALL_CENTER = 'CALL_CENTER', 'Hospital Call Center / Telephony'
    MOBILE_APP = 'MOBILE_APP', 'Mobile App Booking'


class AppointmentType(models.TextChoices):
    IN_PERSON = 'IN_PERSON', 'In-Person Consultation'
    TELEMEDICINE = 'TELEMEDICINE', 'Telemedicine Remote Consultation'
    FOLLOW_UP = 'FOLLOW_UP', 'Post-Op / Post-Discharge Follow-Up'
    SPECIALIST = 'SPECIALIST', 'Specialist Referral Clinic'
    PROCEDURE = 'PROCEDURE', 'Elective Outpatient Procedure'


class BookingStatus(models.TextChoices):
    SCHEDULED = 'SCHEDULED', 'Scheduled'
    CONFIRMED = 'CONFIRMED', 'Confirmed & Pre-Authorized'
    CHECKED_IN = 'CHECKED_IN', 'Checked-in (Token Issued)'
    COMPLETED = 'COMPLETED', 'Consultation Completed'
    CANCELLED = 'CANCELLED', 'Cancelled by Patient/Doctor'
    NO_SHOW = 'NO_SHOW', 'Patient No-Show'


class Booking(models.Model):
    """
    Patient multi-channel appointment booking record.
    """
    booking_reference = models.CharField(
        max_length=32,
        unique=True,
        db_index=True,
        help_text="Immutable booking identifier (e.g. BK-2026-ABC123)"
    )
    patient = models.ForeignKey(
        'hms_core.Patient',
        on_delete=models.CASCADE,
        related_name='appointments'
    )
    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='booked_appointments'
    )
    slot = models.ForeignKey(
        AppointmentSlot,
        on_delete=models.CASCADE,
        related_name='bookings'
    )
    appointment_date = models.DateField(db_index=True)
    appointment_type = models.CharField(
        max_length=20,
        choices=AppointmentType.choices,
        default=AppointmentType.IN_PERSON
    )
    channel = models.CharField(
        max_length=20,
        choices=BookingChannel.choices,
        default=BookingChannel.ONLINE_PORTAL
    )
    status = models.CharField(
        max_length=15,
        choices=BookingStatus.choices,
        default=BookingStatus.SCHEDULED,
        db_index=True
    )
    chief_complaint = models.TextField(
        blank=True,
        null=True,
        help_text="Reason for appointment / symptom overview"
    )
    cancellation_reason = models.TextField(blank=True, null=True)
    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='registered_bookings'
    )
    booked_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-appointment_date', 'slot__start_time']
        verbose_name = "Appointment Booking"
        verbose_name_plural = "Appointment Bookings"

    @classmethod
    def generate_booking_ref(cls):
        year = timezone.now().year
        token = uuid.uuid4().hex[:6].upper()
        return f"BK-{year}-{token}"

    def __str__(self):
        return f"Booking #{self.booking_reference}: {self.patient.full_name} with Dr. {self.practitioner.last_name} on {self.appointment_date} ({self.get_status_display()})"


class WaitlistPriority(models.TextChoices):
    NORMAL = 'NORMAL', 'Standard Routine'
    URGENT = 'URGENT', 'Clinically Urgent'
    EMERGENCY = 'EMERGENCY', 'Priority Fast-Track'


class WaitlistStatus(models.TextChoices):
    PENDING = 'PENDING', 'Awaiting Slot'
    OFFERED = 'OFFERED', 'Slot Offered / Notified'
    CONVERTED = 'CONVERTED', 'Converted to Confirmed Booking'
    EXPIRED = 'EXPIRED', 'Date Passed / Expired'
    CANCELLED = 'CANCELLED', 'Cancelled by Patient'


class WaitlistEntry(models.Model):
    """
    Over-capacity patient waiting list. Automatically promoted when slots are cancelled or expanded.
    """
    patient = models.ForeignKey(
        'hms_core.Patient',
        on_delete=models.CASCADE,
        related_name='waitlist_entries'
    )
    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='waitlisted_patients'
    )
    department = models.CharField(max_length=100, default="General Outpatient (OPD)")
    preferred_date = models.DateField(db_index=True)
    priority = models.CharField(
        max_length=15,
        choices=WaitlistPriority.choices,
        default=WaitlistPriority.NORMAL
    )
    status = models.CharField(
        max_length=15,
        choices=WaitlistStatus.choices,
        default=WaitlistStatus.PENDING,
        db_index=True
    )
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-priority', 'created_at']
        verbose_name = "Waitlist Entry"
        verbose_name_plural = "Waitlist Entries"

    def __str__(self):
        return f"Waitlist: {self.patient.full_name} for {self.preferred_date} [{self.get_priority_display()} - {self.get_status_display()}]"
