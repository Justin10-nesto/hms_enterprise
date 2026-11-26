import logging
from django.dispatch import Signal, receiver

logger = logging.getLogger(__name__)

# Key Inter-App Signals / Events
triage_completed = Signal()         # args: triage_session, user
high_risk_ews_triggered = Signal()  # args: triage_session, ews, user


@receiver(triage_completed)
def handle_triage_completed(sender, triage_session, user=None, **kwargs):
    """
    Event handler when an intake triage session is finalized by the triage nurse.
    """
    try:
        from hms_core.models import AuditLog
        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="TRIAGE_COMPLETED",
            resource_type="TriageSession",
            resource_id=triage_session.triage_number,
            details=f"Triage {triage_session.triage_number} finalized for {triage_session.patient.full_name} | Acuity: {triage_session.acuity_assignment.acuity_color if hasattr(triage_session, 'acuity_assignment') else 'N/A'}"
        )
        logger.info(f"[SIGNAL: triage_completed] Triage {triage_session.triage_number} recorded for {triage_session.patient.full_name}")
    except Exception as e:
        logger.warning(f"Error handling triage_completed signal: {e}")


@receiver(high_risk_ews_triggered)
def handle_high_risk_ews_triggered(sender, triage_session, ews, user=None, **kwargs):
    """
    Event handler when patient Early Warning Score (NEWS2 >= 7 or single trigger >= 3)
    escalates to high-risk clinical deterioration.
    """
    try:
        from hms_core.models import ClinicalSafetyAlert, AuditLog

        # Automatically broadcast Clinical Safety Alert to attending medical team
        ClinicalSafetyAlert.objects.create(
            patient=triage_session.patient,
            alert_type='HIGH_RISK_EWS',
            severity='CRITICAL' if ews.total_score >= 7 else 'HIGH',
            message=f"CRITICAL EWS ESCALATION: Patient {triage_session.patient.full_name} ({triage_session.patient.mrn}) triggered a high-risk NEWS2 score of {ews.total_score} ({ews.get_risk_level_display()}). Immediate physician bedside review required! Protocol: {ews.escalation_protocol}"
        )

        AuditLog.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action="HIGH_RISK_EWS_ESCALATION",
            resource_type="EarlyWarningScore",
            resource_id=str(ews.id),
            details=f"NEWS2 {ews.total_score} triggered for patient {triage_session.patient.full_name}. Critical safety alert dispatched."
        )
        logger.warning(f"[SIGNAL: high_risk_ews_triggered] High risk NEWS2 ({ews.total_score}) for {triage_session.patient.full_name}")
    except Exception as e:
        logger.warning(f"Error handling high_risk_ews_triggered signal: {e}")
