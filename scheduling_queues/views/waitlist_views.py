from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from scheduling_queues.models import WaitlistEntry, WaitlistStatus
from scheduling_queues.forms import WaitlistEntryForm


@login_required
def waitlist_list(request):
    """
    Directory of waitlisted patients for over-capacity clinics.
    """
    entries = WaitlistEntry.objects.select_related('patient', 'practitioner').all()
    form = WaitlistEntryForm()
    return render(request, 'scheduling/waitlist_list.html', {
        'entries': entries,
        'form': form,
    })


@login_required
def waitlist_create(request):
    if request.method == 'POST':
        form = WaitlistEntryForm(request.POST)
        if form.is_valid():
            entry = form.save()
            messages.success(request, f"Patient {entry.patient.full_name} added to waitlist for {entry.preferred_date}.")
            return redirect('waitlist_list')
    return redirect('waitlist_list')


@login_required
def waitlist_convert(request, entry_id):
    """
    Converts a waitlist entry into an appointment booking.
    """
    entry = get_object_or_404(WaitlistEntry, id=entry_id)
    entry.status = WaitlistStatus.CONVERTED
    entry.save(update_fields=['status'])
    messages.success(request, f"Waitlist entry for {entry.patient.full_name} converted. Proceed to select open slot.")
    return redirect(f"/scheduling/book/?patient={entry.patient.id}")


@login_required
def waitlist_cancel(request, entry_id):
    entry = get_object_or_404(WaitlistEntry, id=entry_id)
    entry.status = WaitlistStatus.CANCELLED
    entry.save(update_fields=['status'])
    messages.info(request, f"Waitlist entry for {entry.patient.full_name} removed.")
    return redirect('waitlist_list')
