from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from scheduling_queues.models import (
    QueueToken, TokenStatus, TokenPriority, Booking
)
from scheduling_queues.forms import TokenCheckInForm
from scheduling_queues.services import QueueService


@login_required
def queue_dashboard(request):
    """
    Waiting Room Queuing Overview with active counters and quick calling console.
    """
    today = timezone.now().date()
    tokens = QueueToken.objects.filter(date=today).order_by('-issued_at')
    waiting_tokens = tokens.filter(status=TokenStatus.ISSUED)
    active_tokens = tokens.filter(status__in=[TokenStatus.CALLED, TokenStatus.IN_CONSULTATION])
    completed_tokens = tokens.filter(status=TokenStatus.COMPLETED)[:10]

    return render(request, 'scheduling/queue_dashboard.html', {
        'tokens': tokens,
        'waiting_tokens': waiting_tokens,
        'active_tokens': active_tokens,
        'completed_tokens': completed_tokens,
        'waiting_count': waiting_tokens.count(),
        'called_count': active_tokens.count(),
        'completed_count': tokens.filter(status=TokenStatus.COMPLETED).count(),
    })


@login_required
def token_issue(request):
    """
    Check-in patient from booking or walk-in, issuing printed sequential ticket (A-001).
    """
    if request.method == 'POST':
        form = TokenCheckInForm(request.POST)
        if form.is_valid():
            patient = form.cleaned_data['patient']
            booking = form.cleaned_data.get('booking')
            dept = form.cleaned_data['department']
            room = form.cleaned_data['room_number']
            priority = form.cleaned_data['priority']

            token = QueueService.issue_token(
                patient=patient,
                booking=booking,
                practitioner=booking.practitioner if booking else None,
                department=dept,
                room_number=room,
                priority=priority
            )
            messages.success(request, f"Token Ticket #{token.token_number} issued for {patient.full_name} ({dept}).")
            return redirect('token_ticket_print', token_id=token.id)
    else:
        initial_booking_id = request.GET.get('booking')
        initial = {}
        if initial_booking_id:
            try:
                b = Booking.objects.get(id=initial_booking_id)
                initial['booking'] = b.id
                initial['patient'] = b.patient.id
                initial['room_number'] = b.slot.clinic_room or "Room 1"
            except Booking.DoesNotExist:
                pass
        form = TokenCheckInForm(initial=initial)

    return render(request, 'scheduling/token_issue.html', {'form': form})


@login_required
def token_ticket_print(request, token_id):
    """
    Printable thermal ticket receipt for patient waiting room queue.
    """
    token = get_object_or_404(QueueToken, id=token_id)
    return render(request, 'scheduling/token_ticket_print.html', {'token': token})


@login_required
def token_workstation(request):
    """
    Interactive Doctor / Nurse Queuing Workstation:
    Buttons to Call Next Patient, Recall, Begin Consultation, Complete, or Mark No-Show.
    """
    user = request.user
    today = timezone.now().date()
    my_tokens = QueueToken.objects.filter(
        date=today,
        practitioner=user
    ).order_by('-issued_at')

    current_token = QueueToken.objects.filter(
        date=today,
        practitioner=user,
        status__in=[TokenStatus.CALLED, TokenStatus.IN_CONSULTATION]
    ).first()

    waiting_count = QueueToken.objects.filter(
        date=today,
        status=TokenStatus.ISSUED
    ).count()

    return render(request, 'scheduling/token_workstation.html', {
        'current_token': current_token,
        'my_tokens': my_tokens,
        'waiting_count': waiting_count,
    })


@login_required
def token_call_next(request):
    """
    Calls the next queued patient according to triage urgency and wait time.
    """
    user = request.user
    room = request.POST.get('room_number', 'Consultation Room')
    token = QueueService.call_next_token(
        practitioner=user if user.is_physician else None,
        room_number=room,
        user=user
    )
    if token:
        messages.success(request, f"Calling Token #{token.token_number}: {token.patient.full_name} to {token.room_number}.")
    else:
        messages.info(request, "Waiting room queue is currently empty.")
    return redirect('token_workstation')


@login_required
def token_action(request, token_id, action):
    """
    Action dispatcher for token status transitions (in_consultation, complete, no_show, recall).
    """
    token = get_object_or_404(QueueToken, id=token_id)
    if action == 'in_consultation':
        token.mark_in_consultation()
        messages.info(request, f"Token #{token.token_number} is now in consultation.")
    elif action == 'complete':
        token.mark_completed()
        messages.success(request, f"Token #{token.token_number} consultation concluded.")
    elif action == 'no_show':
        token.status = TokenStatus.NO_SHOW
        token.save(update_fields=['status'])
        messages.warning(request, f"Token #{token.token_number} marked as No-Show.")
    elif action == 'recall':
        token.mark_called(room_number=token.room_number, user=request.user)
        from scheduling_queues.signals import token_called
        token_called.send(sender=QueueToken, token=token, user=request.user)
        messages.info(request, f"Re-called Token #{token.token_number} to {token.room_number}.")

    return redirect('token_workstation')
