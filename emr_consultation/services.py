import logging
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import (
    ConsultationNote, ConsultationStatus, PatientDisposition,
    DiagnosisCoding, DiagnosisType, DiagnosisCertainty,
    ClinicalOrder, OrderType, OrderPriority, FulfillmentStatus,
    ProblemList, ProblemStatus,
    AnatomicalMapping, BodyRegion, FindingType, FindingSeverity, BodyView
)
from .signals import cpoe_order_created, diagnosis_logged, consultation_finalized

logger = logging.getLogger(__name__)


class ConsultationService:
    """
    Core domain service orchestrating clinical charting encounters,
    structured SOAP documentation, ICD-10 diagnostic coding, and CPOE order dispatch.
    """

    @classmethod
    @transaction.atomic
    def start_or_resume_encounter(cls, patient, doctor, triage_session=None):
        """
        Retrieves existing open draft consultation or creates a fresh encounter.
        """
        draft = ConsultationNote.objects.filter(
            patient=patient,
            doctor=doctor,
            status=ConsultationStatus.DRAFT
        ).first()

        if draft:
            if triage_session and not draft.triage_session:
                draft.triage_session = triage_session
                draft.save(update_fields=['triage_session'])
            return draft

        # Pre-fill subjective with triage chief complaint if present
        initial_subjective = ""
        if triage_session and triage_session.chief_complaint:
            initial_subjective = f"Chief Complaint: {triage_session.chief_complaint}\n"

        consultation = ConsultationNote.objects.create(
            consultation_number=ConsultationNote.generate_consultation_number(),
            patient=patient,
            doctor=doctor,
            triage_session=triage_session,
            subjective=initial_subjective,
            objective="",
            assessment="",
            plan="",
            status=ConsultationStatus.DRAFT
        )
        return consultation

    @classmethod
    @transaction.atomic
    def update_soap(cls, consultation, subjective, objective, assessment, plan,
                    primary_icd10=None, disposition=PatientDisposition.DISCHARGED,
                    follow_up_date=None, confidential_notes=""):
        """
        Updates clinical SOAP notes for an open consultation encounter.
        """
        consultation.subjective = subjective
        consultation.objective = objective
        consultation.assessment = assessment
        consultation.plan = plan
        consultation.primary_icd10 = primary_icd10
        consultation.disposition = disposition
        consultation.follow_up_date = follow_up_date
        consultation.confidential_clinical_notes = confidential_notes
        consultation.save()
        return consultation

    @classmethod
    @transaction.atomic
    def add_diagnosis(cls, consultation, icd10, diagnosis_type=DiagnosisType.SECONDARY,
                      certainty=DiagnosisCertainty.CONFIRMED, clinical_notes="", user=None):
        """
        Codes an ICD-10 diagnosis and emits the diagnosis_logged signal.
        """
        diag, created = DiagnosisCoding.objects.update_or_create(
            consultation=consultation,
            icd10=icd10,
            defaults={
                'diagnosis_type': diagnosis_type,
                'certainty': certainty,
                'clinical_notes': clinical_notes,
            }
        )

        # If primary, also update consultation.primary_icd10
        if diagnosis_type == DiagnosisType.PRIMARY or not consultation.primary_icd10:
            consultation.primary_icd10 = icd10
            consultation.save(update_fields=['primary_icd10'])

        diagnosis_logged.send(sender=cls, diagnosis=diag, user=user)
        return diag

    @classmethod
    @transaction.atomic
    def add_cpoe_order(cls, consultation, order_type, description,
                       clinical_priority=OrderPriority.ROUTINE,
                       dosage_instructions="", instructions="", user=None):
        """
        Places a Computerized Provider Order Entry (CPOE) order and fires cpoe_order_created.
        """
        order = ClinicalOrder.objects.create(
            order_number=ClinicalOrder.generate_order_number(),
            consultation=consultation,
            patient=consultation.patient,
            doctor=consultation.doctor,
            order_type=order_type,
            clinical_priority=clinical_priority,
            description=description,
            dosage_instructions=dosage_instructions,
            instructions=instructions,
            fulfillment_status=FulfillmentStatus.PENDING
        )

        cpoe_order_created.send(sender=cls, order=order, user=user)
        return order

    @classmethod
    @transaction.atomic
    def add_anatomical_finding(cls, consultation, body_region, finding_type,
                               coordinates_x, coordinates_y, clinical_description,
                               severity=FindingSeverity.MODERATE, body_view=BodyView.ANTERIOR):
        """
        Maps a 2D anatomical point finding to the consultation chart.
        """
        mapping = AnatomicalMapping.objects.create(
            consultation=consultation,
            patient=consultation.patient,
            body_view=body_view,
            body_region=body_region,
            finding_type=finding_type,
            severity=severity,
            coordinates_x=coordinates_x,
            coordinates_y=coordinates_y,
            clinical_description=clinical_description
        )
        return mapping

    @classmethod
    @transaction.atomic
    def finalize_consultation(cls, consultation, user=None):
        """
        Finalizes and electronically signs the clinical encounter.
        Enforces mandatory ICD-10 primary diagnosis coding requirement.
        """
        if not consultation.primary_icd10:
            # Check if any primary diagnosis exists in diagnoses table
            primary_diag = consultation.diagnoses.filter(diagnosis_type=DiagnosisType.PRIMARY).first()
            if primary_diag:
                consultation.primary_icd10 = primary_diag.icd10
            else:
                first_diag = consultation.diagnoses.first()
                if first_diag:
                    consultation.primary_icd10 = first_diag.icd10
                else:
                    raise ValidationError(
                        "Clinical Safety Gate: At least one primary ICD-10 diagnosis must be coded before finalization."
                    )

        consultation.status = ConsultationStatus.FINALIZED
        consultation.finalized_at = timezone.now()
        consultation.save()

        # Update linked triage session if present
        if consultation.triage_session:
            consultation.triage_session.status = 'COMPLETED'
            consultation.triage_session.save(update_fields=['status'])

        consultation_finalized.send(sender=cls, consultation=consultation, user=user)
        return consultation
