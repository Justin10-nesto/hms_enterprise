import logging
from django.dispatch import Signal, receiver
from django.utils import timezone

logger = logging.getLogger(__name__)

# Key Inter-App Signals / Events
appointment_booked = Signal()     # args: booking, user
token_called = Signal()           # args: token, user
appointment_canceled = Signal()   # args: booking, user, reason


@receiver(appointment_booked)
def handle_appointment_booked(sender, booking, user=None, **kwargs):
    """
    Event handler when an appointment is booked across any channel
    """
    try:
        from hms_core.models import AuditLog
        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="APPOINTMENT_BOOKED",
            resource_type="Booking",
            resource_id=booking.booking_reference,
            details=f"Appointment {booking.booking_reference} booked for {booking.patient.full_name} with Dr. {booking.practitioner.last_name} via {booking.get_channel_display()}"
        )
        logger.info(f"[SIGNAL: appointment_booked] Confirmed booking {booking.booking_reference}")
    except Exception as e:
        logger.warning(f"Error handling appointment_booked signal: {e}")


@receiver(token_called)
def handle_token_called(sender, token, user=None, **kwargs):
    """
    Event handler when a waiting room queue token is called by clinician or triage nurse
    """
    try:
        from hms_core.models import AuditLog
        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="QUEUE_TOKEN_CALLED",
            resource_type="QueueToken",
            resource_id=token.token_number,
            details=f"Token {token.token_number} called to {token.room_number or 'Station'} by {user.get_full_name() if user else 'System'}"
        )
        logger.info(f"[SIGNAL: token_called] Token {token.token_number} dispatched to room {token.room_number}")
    except Exception as e:
        logger.warning(f"Error handling token_called signal: {e}")


@receiver(appointment_canceled)
def handle_appointment_canceled(sender, booking, user=None, reason="", **kwargs):
    """
    Event handler when an appointment is cancelled:
    1. Releases slot capacity
    2. Auto-notifies/promotes waitlisted patient if available
    """
    try:
        from scheduling_queues.models import WaitlistEntry
        from hms_core.models import AuditLog

        slot = booking.slot
        if slot:
            if slot.booked_count > 0:
                slot.booked_count -= 1
            if slot.status == 'BOOKED' and slot.booked_count < slot.max_capacity:
                slot.status = 'AVAILABLE'
            slot.save(update_fields=['booked_count', 'status'])

        # Check waitlist for potential backfill
        waitlisted = WaitlistEntry.objects.filter(
            preferred_date=booking.appointment_date,
            practitioner=booking.practitioner,
            status='PENDING'
        ).order_by('created_at').first()

        if waitlisted:
            waitlisted.status = 'OFFERED'
            waitlisted.save(update_fields=['status'])
            logger.info(f"Waitlist slot offered to {waitlisted.patient.full_name} for {waitlisted.preferred_date}")

        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="APPOINTMENT_CANCELED",
            resource_type="Booking",
            resource_id=booking.booking_reference,
            details=f"Booking {booking.booking_reference} cancelled. Reason: {reason or 'Not specified'}. Slot {slot.id if slot else 'N/A'} released."
        )
    except Exception as e:
        logger.warning(f"Error handling appointment_canceled signal: {e}")
