from django.db import models
from django.conf import settings
from django.utils import timezone
import datetime


class DayOfWeek(models.IntegerChoices):
    MONDAY = 0, 'Monday'
    TUESDAY = 1, 'Tuesday'
    WEDNESDAY = 2, 'Wednesday'
    THURSDAY = 3, 'Thursday'
    FRIDAY = 4, 'Friday'
    SATURDAY = 5, 'Saturday'
    SUNDAY = 6, 'Sunday'


class ResourceSchedule(models.Model):
    """
    Doctor / Clinician / Room weekly recurring roster template.
    Defines working shift hours, assigned examination room, and slot granularity.
    """
    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='roster_schedules'
    )
    clinic_room = models.CharField(max_length=80, default="Consultation Room 1")
    department = models.CharField(max_length=100, default="General Outpatient (OPD)")
    day_of_week = models.IntegerField(choices=DayOfWeek.choices, default=DayOfWeek.MONDAY)
    start_time = models.TimeField(default=datetime.time(8, 0))
    end_time = models.TimeField(default=datetime.time(17, 0))
    slot_duration_minutes = models.PositiveIntegerField(
        default=20,
        help_text="Standard appointment slot duration in minutes"
    )
    max_patients_per_slot = models.PositiveIntegerField(
        default=1,
        help_text="Concurrency limit per slot (1 for individual consult, >1 for group/surge)"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['day_of_week', 'start_time']
        verbose_name = "Resource Schedule Roster"
        verbose_name_plural = "Resource Schedule Rosters"

    def __str__(self):
        return f"Dr. {self.practitioner.last_name} ({self.get_day_of_week_display()} {self.start_time.strftime('%H:%M')}-{self.end_time.strftime('%H:%M')}) - {self.clinic_room}"


class SlotStatus(models.TextChoices):
    AVAILABLE = 'AVAILABLE', 'Available for Booking'
    BOOKED = 'BOOKED', 'Fully Booked'
    BLOCKED = 'BLOCKED', 'Blocked / Clinician Unavailable'
    COMPLETED = 'COMPLETED', 'Session Completed'


class AppointmentSlot(models.Model):
    """
    Granular bookable time slot generated from ResourceSchedule or manually staged.
    Used with database-level row locking (select_for_update) to guarantee zero double bookings.
    """
    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='appointment_slots'
    )
    schedule = models.ForeignKey(
        ResourceSchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_slots'
    )
    clinic_room = models.CharField(max_length=80, default="Consultation Room 1")
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_capacity = models.PositiveIntegerField(default=1)
    booked_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=15,
        choices=SlotStatus.choices,
        default=SlotStatus.AVAILABLE,
        db_index=True
    )
    is_overbooked_allowed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'start_time']
        unique_together = ('practitioner', 'date', 'start_time')
        verbose_name = "Appointment Slot"
        verbose_name_plural = "Appointment Slots"

    @property
    def is_available(self):
        if self.status == SlotStatus.BLOCKED or self.status == SlotStatus.COMPLETED:
            return False
        return self.booked_count < self.max_capacity or self.is_overbooked_allowed

    def __str__(self):
        return f"Dr. {self.practitioner.last_name} | {self.date} {self.start_time.strftime('%H:%M')}-{self.end_time.strftime('%H:%M')} [{self.status} - {self.booked_count}/{self.max_capacity}]"
