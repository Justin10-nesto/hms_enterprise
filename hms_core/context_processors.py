from .models import DisasterModeState, ClinicalSafetyAlert, TriageSession, InpatientAdmission

def hms_global_context(request):
    context = {}
    try:
        disaster_mode = DisasterModeState.get_state()
        context['disaster_mode'] = disaster_mode
    except Exception:
        context['disaster_mode'] = None

    if request.user.is_authenticated:
        try:
            context['current_user'] = request.user
            context['unacknowledged_alerts_count'] = ClinicalSafetyAlert.objects.filter(is_acknowledged=False).count()
            context['active_triage_count'] = TriageSession.objects.filter(status='WAITING').count()
            context['active_admissions_count'] = InpatientAdmission.objects.filter(status='ADMITTED').count()
        except Exception:
            pass
    return context
