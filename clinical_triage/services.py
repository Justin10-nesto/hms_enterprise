import datetime
from django.db import transaction
from django.utils import timezone
from decimal import Decimal

from .models import (
    TriageSession, TriageStatus, TriageCategory,
    VitalSignSet, ConsciousnessLevel,
    EarlyWarningScore, EWSRiskLevel,
    AcuityTagAssignment, AcuityColor
)
from .signals import triage_completed, high_risk_ews_triggered


class TriageService:
    """
    Core intake triage service managing fast-paced nursing assessments,
    vital sign sets, NEWS2 calculation, and acuity tagging.
    """

    @classmethod
    def create_triage_encounter(
        cls,
        patient,
        chief_complaint: str,
        category: str = TriageCategory.OPD,
        vitals_data: dict = None,
        nursing_notes: str = "",
        user=None
    ) -> TriageSession:
        """
        Creates an intake triage encounter, persists initial vital sign set,
        evaluates NEWS2, and assigns prioritized acuity tag.
        """
        with transaction.atomic():
            session = TriageSession.objects.create(
                triage_number=TriageSession.generate_triage_number(),
                patient=patient,
                triaged_by=user,
                category=category,
                status=TriageStatus.WAITING,
                chief_complaint=chief_complaint,
                nursing_notes=nursing_notes
            )

            if vitals_data:
                vitals = VitalSignSet.objects.create(
                    triage_session=session,
                    systolic_bp=vitals_data.get('systolic_bp', 120),
                    diastolic_bp=vitals_data.get('diastolic_bp', 80),
                    heart_rate=vitals_data.get('heart_rate', 72),
                    respiratory_rate=vitals_data.get('respiratory_rate', 16),
                    temperature=Decimal(str(vitals_data.get('temperature', '36.8'))),
                    oxygen_saturation=vitals_data.get('oxygen_saturation', 98),
                    supplemental_oxygen=vitals_data.get('supplemental_oxygen', False),
                    consciousness_level=vitals_data.get('consciousness_level', ConsciousnessLevel.ALERT),
                    pain_score=vitals_data.get('pain_score', 0),
                    blood_glucose=vitals_data.get('blood_glucose'),
                    weight_kg=vitals_data.get('weight_kg'),
                    height_cm=vitals_data.get('height_cm'),
                    recorded_by=user
                )

                # Automated Early Warning Score (NEWS2) Computation
                ews = EarlyWarningScore.calculate_news2(vitals)

                # Automated Acuity Tagging (Red, Orange, Yellow, Green)
                AcuityTagAssignment.assign_from_ews(session, ews.total_score, user=user)

                # High-risk Deterioration Trigger
                if ews.risk_level == EWSRiskLevel.HIGH or ews.total_score >= 7:
                    high_risk_ews_triggered.send(
                        sender=TriageSession,
                        triage_session=session,
                        ews=ews,
                        user=user
                    )

        # Dispatch Inter-App Signal
        triage_completed.send(sender=TriageSession, triage_session=session, user=user)
        return session

    @classmethod
    def record_serial_vitals(cls, session: TriageSession, vitals_data: dict, user=None) -> VitalSignSet:
        """
        Records a follow-up vital sign set for re-triage or inpatient/ER monitoring.
        """
        with transaction.atomic():
            vitals = VitalSignSet.objects.create(
                triage_session=session,
                systolic_bp=vitals_data.get('systolic_bp', 120),
                diastolic_bp=vitals_data.get('diastolic_bp', 80),
                heart_rate=vitals_data.get('heart_rate', 72),
                respiratory_rate=vitals_data.get('respiratory_rate', 16),
                temperature=Decimal(str(vitals_data.get('temperature', '36.8'))),
                oxygen_saturation=vitals_data.get('oxygen_saturation', 98),
                supplemental_oxygen=vitals_data.get('supplemental_oxygen', False),
                consciousness_level=vitals_data.get('consciousness_level', ConsciousnessLevel.ALERT),
                pain_score=vitals_data.get('pain_score', 0),
                blood_glucose=vitals_data.get('blood_glucose'),
                weight_kg=vitals_data.get('weight_kg'),
                height_cm=vitals_data.get('height_cm'),
                recorded_by=user
            )

            ews = EarlyWarningScore.calculate_news2(vitals)
            AcuityTagAssignment.assign_from_ews(session, ews.total_score, user=user)

            if ews.risk_level == EWSRiskLevel.HIGH or ews.total_score >= 7:
                high_risk_ews_triggered.send(
                    sender=TriageSession,
                    triage_session=session,
                    ews=ews,
                    user=user
                )

        return vitals

    @classmethod
    def override_acuity(cls, session: TriageSession, new_acuity: str, reason: str, user=None) -> AcuityTagAssignment:
        """
        Applies a clinical acuity override when presentation warrants clinical escalation
        independent of raw vitals (e.g. severe anaphylaxis, trauma mechanism, sudden acute abdomen).
        """
        with transaction.atomic():
            tag, _ = AcuityTagAssignment.objects.update_or_create(
                triage_session=session,
                defaults={
                    'acuity_color': new_acuity,
                    'is_override': True,
                    'override_reason': reason,
                    'assigned_by': user
                }
            )
        return tag
