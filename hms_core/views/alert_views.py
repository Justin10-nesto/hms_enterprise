from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from hms_core.models import ClinicalSafetyAlert
from hms_core.forms import ClinicalAlertCreateForm


@login_required
def clinical_alerts(request):
    alerts = ClinicalSafetyAlert.objects.all().order_by('-created_at')
    return render(request, 'hms/clinical_alerts.html', {'alerts': alerts})


@login_required
def acknowledge_alert(request, alert_id):
    alert = get_object_or_404(ClinicalSafetyAlert, id=alert_id)
    alert.is_acknowledged = True
    alert.acknowledged_by = request.user
    alert.save()
    messages.info(request, f"Alert acknowledged by Dr. {request.user.last_name or request.user.username}.")
    return redirect('clinical_alerts')


@login_required
def clinical_alert_create(request):
    if request.method == 'POST':
        form = ClinicalAlertCreateForm(request.POST)
        if form.is_valid():
            patient = form.cleaned_data['patient']
            alert_type = form.cleaned_data['alert_type']
            severity = form.cleaned_data['severity']
            msg = form.cleaned_data['message']

            ClinicalSafetyAlert.objects.create(
                patient=patient,
                alert_type=alert_type,
                severity=severity,
                message=msg
            )
            messages.warning(request, f"CLINICAL SAFETY ALERT BROADCAST: Alert dispatched for {patient.full_name}.")
            return redirect('clinical_alerts')
    else:
        form = ClinicalAlertCreateForm()

    return render(request, 'hms/clinical_alert_create.html', {'form': form})

