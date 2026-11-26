from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Q
from django.core.exceptions import ValidationError

from scheduling_queues.models import (
    Booking, BookingStatus, BookingChannel, AppointmentType,
    AppointmentSlot, SlotStatus
)
from scheduling_queues.forms import AppointmentBookingForm, PatientPortalBookingForm, RescheduleForm
from scheduling_queues.services import SchedulingService


@login_required
def booking_list(request):
    """
    Search and filter appointments across channels and clinical departments.
    Patients only see their personal bookings.
    """
    user = request.user
    q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    date_filter = request.GET.get('date', '').strip()

    if user.is_patient:
        patient_rec = getattr(user, 'patient_record', None)
        bookings = Booking.objects.filter(patient=patient_rec) if patient_rec else Booking.objects.none()
    else:
        bookings = Booking.objects.all()

    if q:
        bookings = bookings.filter(
            Q(booking_reference__icontains=q) |
            Q(patient__first_name__icontains=q) |
            Q(patient__last_name__icontains=q) |
            Q(patient__mrn__icontains=q) |
            Q(practitioner__first_name__icontains=q) |
            Q(practitioner__last_name__icontains=q)
        )

    if status_filter:
        bookings = bookings.filter(status=status_filter)

    if date_filter:
        bookings = bookings.filter(appointment_date=date_filter)

    today = timezone.now().date()
    today_count = Booking.objects.filter(appointment_date=today).count()
    upcoming_count = Booking.objects.filter(appointment_date__gte=today, status__in=['SCHEDULED', 'CONFIRMED']).count()

    return render(request, 'scheduling/booking_list.html', {
        'bookings': bookings,
        'q': q,
        'status_filter': status_filter,
        'date_filter': date_filter,
        'today_count': today_count,
        'upcoming_count': upcoming_count,
        'statuses': BookingStatus.choices,
    })


@login_required
def booking_create(request):
    """
    Multi-channel appointment booking by reception, intake desk, or call center.
    """
    if request.user.is_patient:
        return redirect('portal_booking_create')

    if request.method == 'POST':
        form = AppointmentBookingForm(request.POST)
        if form.is_valid():
            patient = form.cleaned_data['patient']
            slot = form.cleaned_data['slot']
            app_type = form.cleaned_data['appointment_type']
            channel = form.cleaned_data['channel']
            complaint = form.cleaned_data['chief_complaint']

            try:
                booking = SchedulingService.book_appointment(
                    patient=patient,
                    slot_id=slot.id,
                    appointment_type=app_type,
                    channel=channel,
                    chief_complaint=complaint,
                    user=request.user
                )
                messages.success(request, f"Appointment confirmed! Booking Reference: {booking.booking_reference}")
                return redirect('booking_detail', booking_id=booking.id)
            except ValidationError as e:
                form.add_error('slot', str(e.message if hasattr(e, 'message') else e))
    else:
        initial_slot = request.GET.get('slot')
        initial_patient = request.GET.get('patient')
        initial = {}
        if initial_slot:
            initial['slot'] = initial_slot
        if initial_patient:
            initial['patient'] = initial_patient
        form = AppointmentBookingForm(initial=initial)

    return render(request, 'scheduling/booking_create.html', {'form': form})


@login_required
def portal_booking_create(request):
    """
    Self-service patient appointment booking from the Patient Portal.
    """
    patient = getattr(request.user, 'patient_record', None)
    if not patient:
        messages.error(request, "Patient profile not found. Please contact hospital reception.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = PatientPortalBookingForm(request.POST)
        if form.is_valid():
            slot = form.cleaned_data['slot']
            app_type = form.cleaned_data['appointment_type']
            complaint = form.cleaned_data['chief_complaint']

            try:
                booking = SchedulingService.book_appointment(
                    patient=patient,
                    slot_id=slot.id,
                    appointment_type=app_type,
                    channel=BookingChannel.ONLINE_PORTAL,
                    chief_complaint=complaint,
                    user=request.user
                )
                messages.success(request, f"Your appointment is confirmed! Reference: {booking.booking_reference}")
                return redirect('booking_detail', booking_id=booking.id)
            except ValidationError as e:
                form.add_error('slot', str(e.message if hasattr(e, 'message') else e))
    else:
        form = PatientPortalBookingForm()

    return render(request, 'scheduling/portal_booking_create.html', {
        'form': form,
        'patient': patient,
    })


@login_required
def booking_detail(request, booking_id):
    """
    Detailed booking confirmation chit with QR/barcode reference, clinician details, and actions.
    """
    booking = get_object_or_404(Booking, id=booking_id)
    if request.user.is_patient and booking.patient.user != request.user:
        messages.error(request, "Access restricted.")
        return redirect('dashboard')

    return render(request, 'scheduling/booking_detail.html', {'booking': booking})


@login_required
def booking_reschedule(request, booking_id):
    """
    Atomically relocates patient to another open slot.
    """
    booking = get_object_or_404(Booking, id=booking_id)
    if request.user.is_patient and booking.patient.user != request.user:
        messages.error(request, "Access restricted.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = RescheduleForm(request.POST, practitioner=booking.practitioner)
        if form.is_valid():
            new_slot = form.cleaned_data['new_slot']
            try:
                SchedulingService.reschedule_appointment(booking, new_slot.id, user=request.user)
                messages.success(request, f"Appointment successfully rescheduled to {new_slot.date} at {new_slot.start_time.strftime('%H:%M')}.")
                return redirect('booking_detail', booking_id=booking.id)
            except ValidationError as e:
                form.add_error('new_slot', str(e.message if hasattr(e, 'message') else e))
    else:
        form = RescheduleForm(practitioner=booking.practitioner)

    return render(request, 'scheduling/booking_reschedule.html', {
        'booking': booking,
        'form': form,
    })


@login_required
def booking_cancel(request, booking_id):
    """
    Cancels an appointment booking and triggers waitlist promotion signal.
    """
    booking = get_object_or_404(Booking, id=booking_id)
    if request.user.is_patient and booking.patient.user != request.user:
        messages.error(request, "Access restricted.")
        return redirect('dashboard')

    if request.method == 'POST':
        reason = request.POST.get('cancellation_reason', 'Cancelled by user').strip()
        SchedulingService.cancel_appointment(booking, user=request.user, reason=reason)
        messages.warning(request, f"Appointment #{booking.booking_reference} has been cancelled.")
        return redirect('booking_list')

    return render(request, 'scheduling/booking_confirm_cancel.html', {'booking': booking})


@login_required
def booking_mark_noshow(request, booking_id):
    """
    Marks a scheduled appointment as NO_SHOW (patient failed to check in).
    """
    if request.user.is_patient:
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    booking = get_object_or_404(Booking, id=booking_id)
    booking.status = BookingStatus.NO_SHOW
    booking.save(update_fields=['status', 'updated_at'])
    messages.info(request, f"Booking #{booking.booking_reference} flagged as NO-SHOW.")
    return redirect('booking_list')
