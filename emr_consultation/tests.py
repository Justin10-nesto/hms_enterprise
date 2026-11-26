from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.core.exceptions import ValidationError

from hms_core.models import CustomUser, Patient, ICD10Code, Invoice
from clinical_triage.models import TriageSession, TriageCategory
from clinical_triage.services import TriageService
from emr_consultation.models import (
    ConsultationNote, ConsultationStatus, PatientDisposition,
    DiagnosisCoding, DiagnosisType, DiagnosisCertainty,
    ClinicalOrder, OrderType, OrderPriority, FulfillmentStatus,
    ProblemList, ProblemStatus,
    AnatomicalMapping, BodyRegion, FindingType, FindingSeverity, BodyView
)
from emr_consultation.services import ConsultationService


class EMRConsultationTestCase(TestCase):
    def setUp(self):
        self.doctor = CustomUser.objects.create_user(
            username='dr_adams',
            password='Password123!',
            first_name='Arthur',
            last_name='Adams',
            designation='Physician',
            department='Internal Medicine'
        )
        self.patient = Patient.objects.create(
            mrn='MRN-2026-CONS01',
            first_name='Clara',
            last_name='Oswald',
            national_id='NAT-CON-001',
            phone='+254700112233',
            gender='F',
            dob='1992-11-23'
        )
        self.icd_pneumonia = ICD10Code.objects.create(
            code='J18.9',
            description='Pneumonia, unspecified organism',
            category='Respiratory'
        )
        self.icd_asthma = ICD10Code.objects.create(
            code='J45.909',
            description='Unspecified asthma, uncomplicated',
            category='Respiratory'
        )
        self.client = Client()
        self.client.force_login(self.doctor)

    def test_start_encounter_and_update_soap(self):
        """Tests starting a clinical encounter and updating structured SOAP."""
        consult = ConsultationService.start_or_resume_encounter(
            patient=self.patient,
            doctor=self.doctor
        )
        self.assertIsNotNone(consult.id)
        self.assertTrue(consult.consultation_number.startswith("CON-"))
        self.assertEqual(consult.status, ConsultationStatus.DRAFT)

        # Update SOAP
        ConsultationService.update_soap(
            consultation=consult,
            subjective="Patient complains of productive cough with yellow sputum x 4 days.",
            objective="Bilateral basal crackles on auscultation. No cyanosis.",
            assessment="Community-acquired pneumonia, moderate severity.",
            plan="Oral amoxicillin/clavulanic acid, chest radiograph, rest.",
            primary_icd10=self.icd_pneumonia,
            disposition=PatientDisposition.DISCHARGED
        )
        consult.refresh_from_db()
        self.assertEqual(consult.primary_icd10, self.icd_pneumonia)
        self.assertEqual(consult.disposition, PatientDisposition.DISCHARGED)

    def test_cpoe_order_creation_and_billing_signal(self):
        """Tests CPOE provider order entry, event signal, and automated invoice charge."""
        consult = ConsultationService.start_or_resume_encounter(
            patient=self.patient,
            doctor=self.doctor
        )

        # Place a radiology order via CPOE
        order = ConsultationService.add_cpoe_order(
            consultation=consult,
            order_type=OrderType.RADIOLOGY,
            description="Chest X-Ray PA View",
            clinical_priority=OrderPriority.ROUTINE,
            instructions="Evaluate for consolidation or infiltrate in right lower lobe",
            user=self.doctor
        )

        self.assertIsNotNone(order.id)
        self.assertTrue(order.order_number.startswith("ORD-"))
        self.assertEqual(order.fulfillment_status, FulfillmentStatus.PENDING)

        # Verify automated billing fee posted via signal
        invoice = Invoice.objects.filter(patient=self.patient).first()
        self.assertIsNotNone(invoice)
        self.assertGreater(invoice.total_amount, Decimal('0.00'))

    def test_diagnosis_coding_and_problem_list_sync(self):
        """Tests coding secondary ICD-10 diagnosis and its automatic sync to patient problem list."""
        consult = ConsultationService.start_or_resume_encounter(
            patient=self.patient,
            doctor=self.doctor
        )

        diag = ConsultationService.add_diagnosis(
            consultation=consult,
            icd10=self.icd_asthma,
            diagnosis_type=DiagnosisType.SECONDARY,
            certainty=DiagnosisCertainty.CONFIRMED,
            clinical_notes="Pre-existing chronic condition",
            user=self.doctor
        )
        self.assertEqual(diag.icd10, self.icd_asthma)

        # Verify ProblemList entry was auto-created via signal
        prob = ProblemList.objects.filter(patient=self.patient, icd10=self.icd_asthma).first()
        self.assertIsNotNone(prob)
        self.assertEqual(prob.status, ProblemStatus.ACTIVE)

    def test_anatomical_mapping_marker(self):
        """Tests 2D anatomical body diagram point-mapping."""
        consult = ConsultationService.start_or_resume_encounter(
            patient=self.patient,
            doctor=self.doctor
        )

        mapping = ConsultationService.add_anatomical_finding(
            consultation=consult,
            body_region=BodyRegion.CHEST_THORAX,
            finding_type=FindingType.PAIN_TENDERNESS,
            coordinates_x=52.5,
            coordinates_y=32.0,
            clinical_description="Pleuritic chest wall tenderness right anterior 4th intercostal space",
            severity=FindingSeverity.MODERATE,
            body_view=BodyView.ANTERIOR
        )

        self.assertIsNotNone(mapping.id)
        self.assertEqual(consult.anatomical_findings.count(), 1)
        self.assertEqual(mapping.body_region, BodyRegion.CHEST_THORAX)

    def test_finalize_consultation_mandates_icd10(self):
        """Tests that finalizing an encounter strictly enforces primary ICD-10 diagnostic coding."""
        consult = ConsultationService.start_or_resume_encounter(
            patient=self.patient,
            doctor=self.doctor
        )
        consult.primary_icd10 = None
        consult.save()

        # Without ICD-10 code, finalization must fail
        with self.assertRaises(ValidationError):
            ConsultationService.finalize_consultation(consult, user=self.doctor)

        # Once ICD-10 is coded, finalization succeeds
        consult.primary_icd10 = self.icd_pneumonia
        consult.save()
        finalized = ConsultationService.finalize_consultation(consult, user=self.doctor)
        self.assertEqual(finalized.status, ConsultationStatus.FINALIZED)
        self.assertIsNotNone(finalized.finalized_at)

    def test_encounter_view(self):
        """Tests physician clinical encounter charting workstation GET view."""
        consult = ConsultationService.start_or_resume_encounter(
            patient=self.patient,
            doctor=self.doctor
        )
        url = reverse('consultation_encounter', kwargs={'consultation_id': consult.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'consultation/consultation_encounter.html')
