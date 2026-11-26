from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from hms_core.models import CustomUser, Patient, ClinicalSafetyAlert
from clinical_triage.models import (
    TriageSession, TriageCategory, TriageStatus,
    VitalSignSet, ConsciousnessLevel,
    EarlyWarningScore, EWSRiskLevel,
    AcuityColor, AcuityTagAssignment
)
from clinical_triage.services import TriageService


class ClinicalTriageTestCase(TestCase):
    def setUp(self):
        self.nurse = CustomUser.objects.create_user(
            username='nurse_sarah',
            password='Password123!',
            first_name='Sarah',
            last_name='Jenkins',
            designation='Triage Nurse',
            department='Emergency & Triage'
        )
        self.patient = Patient.objects.create(
            mrn='MRN-2026-TEST01',
            first_name='Marcus',
            last_name='Wright',
            national_id='NAT-TRG-001',
            phone='+254711999888',
            gender='M',
            dob='1988-06-14'
        )
        self.client = Client()
        self.client.force_login(self.nurse)

    def test_standard_triage_intake_normal_vitals(self):
        """Tests standard normal triage vitals resulting in LOW risk and GREEN acuity."""
        vitals_data = {
            'systolic_bp': 120,
            'diastolic_bp': 80,
            'heart_rate': 72,
            'respiratory_rate': 16,
            'temperature': Decimal('36.8'),
            'oxygen_saturation': 98,
            'supplemental_oxygen': False,
            'consciousness_level': ConsciousnessLevel.ALERT,
            'pain_score': 2,
        }

        session = TriageService.create_triage_encounter(
            patient=self.patient,
            chief_complaint="Mild tension headache for 2 days",
            category=TriageCategory.OPD,
            vitals_data=vitals_data,
            nursing_notes="Patient alert and oriented x3.",
            user=self.nurse
        )

        self.assertIsNotNone(session.id)
        self.assertTrue(session.triage_number.startswith("TRG-"))
        self.assertEqual(session.status, TriageStatus.WAITING)
        
        # Verify NEWS2 score computation
        ews = session.current_ews
        self.assertIsNotNone(ews)
        self.assertEqual(ews.total_score, 0)
        self.assertEqual(ews.risk_level, EWSRiskLevel.LOW)

        # Verify Acuity Tag
        self.assertEqual(session.acuity, AcuityColor.GREEN)

    def test_high_risk_ews_and_emergency_alert_dispatch(self):
        """Tests extreme vitals triggering high-risk EWS and automated safety alert."""
        vitals_data = {
            'systolic_bp': 85,          # Score 3 (<=90)
            'diastolic_bp': 50,
            'heart_rate': 135,          # Score 3 (>=131)
            'respiratory_rate': 28,     # Score 3 (>=25)
            'temperature': Decimal('39.5'), # Score 2 (>=39.1)
            'oxygen_saturation': 88,    # Score 3 (<=91)
            'supplemental_oxygen': True,# Score 2
            'consciousness_level': ConsciousnessLevel.VOICE, # Score 3
            'pain_score': 8,
        }

        session = TriageService.create_triage_encounter(
            patient=self.patient,
            chief_complaint="Severe shortness of breath and lethargy",
            category=TriageCategory.EMERGENCY,
            vitals_data=vitals_data,
            nursing_notes="Patient in respiratory distress.",
            user=self.nurse
        )

        ews = session.current_ews
        self.assertIsNotNone(ews)
        self.assertGreaterEqual(ews.total_score, 7)
        self.assertEqual(ews.risk_level, EWSRiskLevel.HIGH)
        self.assertEqual(session.acuity, AcuityColor.RED)

        # Verify inter-app safety alert was created via signal
        alert = ClinicalSafetyAlert.objects.filter(patient=self.patient).first()
        self.assertIsNotNone(alert)
        self.assertEqual(alert.alert_type, 'HIGH_RISK_EWS')
        self.assertEqual(alert.severity, 'CRITICAL')

    def test_serial_vitals_and_acuity_override(self):
        """Tests logging serial follow-up vitals and manual clinical acuity override."""
        initial_vitals = {
            'systolic_bp': 120,
            'diastolic_bp': 80,
            'heart_rate': 75,
            'respiratory_rate': 16,
            'temperature': Decimal('37.0'),
            'oxygen_saturation': 98,
            'supplemental_oxygen': False,
            'consciousness_level': ConsciousnessLevel.ALERT,
            'pain_score': 1,
        }
        session = TriageService.create_triage_encounter(
            patient=self.patient,
            chief_complaint="Chest tightness",
            category=TriageCategory.EMERGENCY,
            vitals_data=initial_vitals,
            user=self.nurse
        )
        self.assertEqual(session.acuity, AcuityColor.GREEN)

        # Clinician overrides acuity to RED due to acute coronary syndrome concern
        TriageService.override_acuity(
            session=session,
            new_acuity=AcuityColor.RED,
            reason="Suspected acute STEMI despite stable vitals",
            user=self.nurse
        )
        session.refresh_from_db()
        self.assertEqual(session.acuity, AcuityColor.RED)
        self.assertTrue(session.acuity_tag.is_override)

        # Add serial vitals
        updated_vitals = {
            'systolic_bp': 115,
            'diastolic_bp': 75,
            'heart_rate': 82,
            'respiratory_rate': 18,
            'temperature': Decimal('37.1'),
            'oxygen_saturation': 97,
            'supplemental_oxygen': False,
            'consciousness_level': ConsciousnessLevel.ALERT,
            'pain_score': 5,
        }
        v2 = TriageService.record_serial_vitals(
            session=session,
            vitals_data=updated_vitals,
            user=self.nurse
        )
        self.assertEqual(session.vital_sign_sets.count(), 2)

    def test_triage_queue_view(self):
        """Tests the triage queue list view."""
        response = self.client.get(reverse('triage_queue'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'triage/triage_queue.html')
