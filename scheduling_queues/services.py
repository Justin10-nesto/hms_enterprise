import datetime
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import (
    ResourceSchedule, AppointmentSlot, SlotStatus,
    Booking, BookingStatus, BookingChannel, AppointmentType,
    QueueToken, TokenPriority, TokenStatus,
    WaitlistEntry, WaitlistStatus
)
from .signals import appointment_booked, token_called, appointment_canceled


class SchedulingService:
    """
    High-concurrency appointment scheduling service enforcing database row-level locking
    (select_for_update) to eliminate race conditions and double bookings.
    """

    @classmethod
    def generate_slots_for_schedule(cls, schedule: ResourceSchedule, start_date: datetime.date, end_date: datetime.date):
        """
        Generates individual AppointmentSlot entities from a recurring ResourceSchedule template
        for a date range matching schedule.day_of_week.
        """
        generated_count = 0
        curr = start_date
        while curr <= end_date:
            if curr.weekday() == schedule.day_of_week:
                # Generate slots for this day
                slot_delta = datetime.timedelta(minutes=schedule.slot_duration_minutes)
                start_dt = datetime.datetime.combine(curr, schedule.start_time)
                end_dt = datetime.datetime.combine(curr, schedule.end_time)

                t = start_dt
                while t + slot_delta <= end_dt:
                    slot_start = t.time()
                    slot_end = (t + slot_delta).time()

                    # Avoid duplicate slots
                    slot, created = AppointmentSlot.objects.get_or_create(
                        practitioner=schedule.practitioner,
                        date=curr,
                        start_time=slot_start,
                        defaults={
                            'end_time': slot_end,
                            'schedule': schedule,
                            'clinic_room': schedule.clinic_room,
                            'max_capacity': schedule.max_patients_per_slot,
                            'booked_count': 0,
                            'status': SlotStatus.AVAILABLE
                        }
                    )
                    if created:
                        generated_count += 1
                    t += slot_delta
            curr += datetime.timedelta(days=1)
        return generated_count

    @classmethod
    def book_appointment(
        cls,
        patient,
        slot_id: int,
        appointment_type: str = AppointmentType.IN_PERSON,
        channel: str = BookingChannel.ONLINE_PORTAL,
        chief_complaint: str = "",
        user=None
    ) -> Booking:
        """
        Atomically locks the slot and registers a confirmed booking.
        """
        with transaction.atomic():
            # Row-level lock to prevent concurrent slot exhaustion
            try:
                slot = AppointmentSlot.objects.select_for_update().get(id=slot_id)
            except AppointmentSlot.DoesNotExist:
                raise ValidationError("Requested appointment slot does not exist.")

            if not slot.is_available:
                raise ValidationError("Slot is fully booked or unavailable. Please choose another time.")

            # Create booking
            booking = Booking.objects.create(
                booking_reference=Booking.generate_booking_ref(),
                patient=patient,
                practitioner=slot.practitioner,
                slot=slot,
                appointment_date=slot.date,
                appointment_type=appointment_type,
                channel=channel,
                status=BookingStatus.CONFIRMED,
                chief_complaint=chief_complaint,
                booked_by=user if (user and user.is_authenticated) else None
            )

            # Update slot occupancy
            slot.booked_count += 1
            if slot.booked_count >= slot.max_capacity and not slot.is_overbooked_allowed:
                slot.status = SlotStatus.BOOKED
            slot.save(update_fields=['booked_count', 'status'])

        # Dispatch Inter-App Signal
        appointment_booked.send(sender=Booking, booking=booking, user=user)
        return booking

    @classmethod
    def cancel_appointment(cls, booking: Booking, user=None, reason: str = "") -> Booking:
        """
        Cancels an appointment booking and triggers waitlist promotion signal.
        """
        with transaction.atomic():
            booking.status = BookingStatus.CANCELLED
            booking.cancellation_reason = reason
            booking.save(update_fields=['status', 'cancellation_reason', 'updated_at'])

        # Dispatch Inter-App Signal (releases slot & checks waitlist)
        appointment_canceled.send(sender=Booking, booking=booking, user=user, reason=reason)
        return booking

    @classmethod
    def reschedule_appointment(cls, booking: Booking, new_slot_id: int, user=None) -> Booking:
        """
        Atomically relocates an appointment to another available slot.
        """
        with transaction.atomic():
            old_slot = booking.slot

            # Lock new slot
            new_slot = AppointmentSlot.objects.select_for_update().get(id=new_slot_id)
            if not new_slot.is_available:
                raise ValidationError("Target slot is unavailable for rescheduling.")

            # Decrement old slot
            if old_slot and old_slot.booked_count > 0:
                old_slot.booked_count -= 1
                if old_slot.status == SlotStatus.BOOKED and old_slot.booked_count < old_slot.max_capacity:
                    old_slot.status = SlotStatus.AVAILABLE
                old_slot.save(update_fields=['booked_count', 'status'])

            # Increment new slot
            new_slot.booked_count += 1
            if new_slot.booked_count >= new_slot.max_capacity and not new_slot.is_overbooked_allowed:
                new_slot.status = SlotStatus.BOOKED
            new_slot.save(update_fields=['booked_count', 'status'])

            booking.slot = new_slot
            booking.appointment_date = new_slot.date
            booking.practitioner = new_slot.practitioner
            booking.status = BookingStatus.CONFIRMED
            booking.save()

        appointment_booked.send(sender=Booking, booking=booking, user=user)
        return booking


class QueueService:
    """
    Real-time patient waiting room digital queuing and live token calling engine.
    """

    @classmethod
    def generate_token_number(cls, department: str, priority: str = TokenPriority.NORMAL) -> str:
        """
        Generates daily sequential token numbers like A-001 (Normal), E-001 (Emergency), U-001 (Urgent).
        """
        today = timezone.now().date()
        prefix = "A"
        if priority == TokenPriority.EMERGENCY:
            prefix = "E"
        elif priority == TokenPriority.URGENT:
            prefix = "U"
        elif priority == TokenPriority.VIP:
            prefix = "V"
        elif "Cardio" in department:
            prefix = "C"
        elif "Pediatric" in department:
            prefix = "P"

        today_count = QueueToken.objects.filter(
            date=today,
            token_number__startswith=prefix
        ).count()
        next_seq = today_count + 1
        return f"{prefix}-{next_seq:03d}"

    @classmethod
    def issue_token(
        cls,
        patient,
        booking=None,
        practitioner=None,
        department: str = "Outpatient Department",
        room_number: str = "Room 1",
        priority: str = TokenPriority.NORMAL
    ) -> QueueToken:
        """
        Issues a digital waiting token upon patient check-in at reception or self-kiosk.
        """
        token_num = cls.generate_token_number(department, priority)
        token = QueueToken.objects.create(
            token_number=token_num,
            date=timezone.now().date(),
            department=department,
            room_number=room_number,
            patient=patient,
            booking=booking,
            practitioner=practitioner or (booking.practitioner if booking else None),
            priority=priority,
            status=TokenStatus.ISSUED
        )

        if booking:
            booking.status = BookingStatus.CHECKED_IN
            booking.save(update_fields=['status'])

        return token

    @classmethod
    def call_next_token(
        cls,
        practitioner=None,
        room_number: str = None,
        department: str = None,
        user=None
    ) -> QueueToken:
        """
        Calls the next patient in queue based on triage urgency, priority, and wait time.
        """
        qs = QueueToken.objects.filter(
            date=timezone.now().date(),
            status=TokenStatus.ISSUED
        )
        if department:
            qs = qs.filter(department=department)
        if practitioner:
            qs = qs.filter(practitioner=practitioner)

        token = qs.first()
        if not token:
            return None

        target_room = room_number or (token.room_number if token.room_number else "Station 1")
        token.mark_called(room_number=target_room, user=user)

        # Dispatch Inter-App Signal
        token_called.send(sender=QueueToken, token=token, user=user)
        return token

    @classmethod
    def get_live_queue_state(cls, department: str = None):
        """
        Data payload for live TV boards and dynamic AJAX polling.
        """
        today = timezone.now().date()
        base_qs = QueueToken.objects.filter(date=today)
        if department:
            base_qs = base_qs.filter(department=department)

        currently_called = list(base_qs.filter(
            status__in=[TokenStatus.CALLED, TokenStatus.IN_CONSULTATION]
        ).order_by('-called_at')[:5].values(
            'id', 'token_number', 'room_number', 'priority', 'status',
            'patient__first_name', 'patient__last_name',
            'practitioner__last_name', 'department', 'called_at'
        ))

        waiting_tokens = list(base_qs.filter(
            status=TokenStatus.ISSUED
        )[:10].values(
            'id', 'token_number', 'priority', 'department', 'issued_at'
        ))

        waiting_count = base_qs.filter(status=TokenStatus.ISSUED).count()
        completed_today = base_qs.filter(status=TokenStatus.COMPLETED).count()

        return {
            'currently_called': currently_called,
            'waiting_tokens': waiting_tokens,
            'waiting_count': waiting_count,
            'completed_count': completed_today,
            'timestamp': timezone.now().strftime('%H:%M:%S')
        }
