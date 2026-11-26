from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Count

from scheduling_queues.models import (
    ResourceSchedule, AppointmentSlot, SlotStatus
)
from scheduling_queues.forms import ResourceScheduleForm, SlotGeneratorForm
from scheduling_queues.services import SchedulingService


@login_required
def roster_list(request):
    """
    Clinician and examination room weekly recurring roster directory.
    """
    schedules = ResourceSchedule.objects.select_related('practitioner').all()
    slot_gen_form = SlotGeneratorForm()
    return render(request, 'scheduling/roster_list.html', {
        'schedules': schedules,
        'slot_gen_form': slot_gen_form,
    })


@login_required
def roster_create(request):
    """
    Establishes a new doctor/practitioner weekly shift roster.
    """
    if request.method == 'POST':
        form = ResourceScheduleForm(request.POST)
        if form.is_valid():
            roster = form.save()
            messages.success(request, f"Roster schedule created for Dr. {roster.practitioner.last_name} ({roster.get_day_of_week_display()}).")
            return redirect('roster_list')
    else:
        form = ResourceScheduleForm()

    return render(request, 'scheduling/roster_create.html', {'form': form})


@login_required
def roster_edit(request, schedule_id):
    roster = get_object_or_404(ResourceSchedule, id=schedule_id)
    if request.method == 'POST':
        form = ResourceScheduleForm(request.POST, instance=roster)
        if form.is_valid():
            form.save()
            messages.success(request, f"Roster for Dr. {roster.practitioner.last_name} updated.")
            return redirect('roster_list')
    else:
        form = ResourceScheduleForm(instance=roster)

    return render(request, 'scheduling/roster_edit.html', {'form': form, 'roster': roster})


@login_required
def roster_delete(request, schedule_id):
    roster = get_object_or_404(ResourceSchedule, id=schedule_id)
    if request.method == 'POST':
        name = f"Dr. {roster.practitioner.last_name} ({roster.get_day_of_week_display()})"
        roster.delete()
        messages.warning(request, f"Roster '{name}' has been deleted.")
        return redirect('roster_list')
    return render(request, 'scheduling/roster_confirm_delete.html', {'roster': roster})


@login_required
def slot_generator(request):
    """
    Batch slot generator that expands a ResourceSchedule into bookable AppointmentSlots.
    """
    if request.method == 'POST':
        form = SlotGeneratorForm(request.POST)
        if form.is_valid():
            schedule = form.cleaned_data['schedule']
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']

            if end_date < start_date:
                messages.error(request, "End date cannot precede start date.")
                return redirect('roster_list')

            count = SchedulingService.generate_slots_for_schedule(schedule, start_date, end_date)
            messages.success(request, f"Generated {count} appointment slots for Dr. {schedule.practitioner.last_name} between {start_date} and {end_date}.")
            return redirect('slot_list')
    return redirect('roster_list')


@login_required
def slot_list(request):
    """
    Overview of granular bookable appointment slots.
    """
    date_filter = request.GET.get('date', timezone.now().date().strftime('%Y-%m-%d'))
    practitioner_id = request.GET.get('doctor', '')

    slots = AppointmentSlot.objects.select_related('practitioner').filter(date=date_filter)
    if practitioner_id:
        slots = slots.filter(practitioner_id=practitioner_id)

    from hms_core.models import CustomUser
    doctors = CustomUser.objects.filter(groups__name="Physician / Specialist")

    return render(request, 'scheduling/slot_list.html', {
        'slots': slots,
        'date_filter': date_filter,
        'practitioner_id': practitioner_id,
        'doctors': doctors,
    })


@login_required
def slot_toggle_block(request, slot_id):
    """
    Blocks or unblocks a specific slot (e.g. doctor emergency, room maintenance).
    """
    slot = get_object_or_404(AppointmentSlot, id=slot_id)
    if slot.status == SlotStatus.BLOCKED:
        slot.status = SlotStatus.AVAILABLE if slot.booked_count < slot.max_capacity else SlotStatus.BOOKED
        messages.success(request, f"Slot {slot.start_time.strftime('%H:%M')} unblocked.")
    elif slot.status == SlotStatus.AVAILABLE:
        slot.status = SlotStatus.BLOCKED
        messages.warning(request, f"Slot {slot.start_time.strftime('%H:%M')} blocked from booking.")
    slot.save(update_fields=['status'])
    return redirect(f"/scheduling/slots/?date={slot.date.strftime('%Y-%m-%d')}")
