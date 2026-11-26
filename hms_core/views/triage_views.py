import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models

from hms_core.models import Patient, TriageSession
from hms_core.forms import TriageForm
from hms_core.services import ClinicalSafetyService


@login_required
def triage_queue(request):
    waiting_patients = TriageSession.objects.filter(status='WAITING').order_by(
        models.Case(
            models.When(acuity='RED', then=1),
            models.When(acuity='YELLOW', then=2),
            models.When(acuity='GREEN', then=3),
            default=4,
            output_field=models.IntegerField()
        ),
        'created_at'
    )
    completed_today = TriageSession.objects.filter(
        created_at__date=datetime.date.today()
    ).exclude(status='WAITING')
    return render(request, 'hms/triage_queue.html', {
        'waiting_patients': waiting_patients,
        'completed_today': completed_today,
    })


@login_required
def triage_create(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = TriageForm(request.POST)
        if form.is_valid():
            triage = form.save(commit=False)
            triage.patient = patient
            triage.triaged_by = request.user
            triage.save()

            ClinicalSafetyService.check_and_alert_triage(triage)

            messages.success(
                request,
                f"Triage complete for {patient.full_name}! NEWS2: {triage.news2_score} | Acuity Tag: {triage.get_acuity_display()}"
            )
            return redirect('triage_queue')
    else:
        form = TriageForm()
    return render(request, 'hms/triage_create.html', {'form': form, 'patient': patient})
