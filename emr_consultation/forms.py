from django import forms
from hms_core.models import ICD10Code, Patient
from .models import (
    ConsultationNote, PatientDisposition,
    DiagnosisCoding, DiagnosisType, DiagnosisCertainty,
    ClinicalOrder, OrderType, OrderPriority,
    ProblemList, ProblemStatus,
    AnatomicalMapping, BodyRegion, FindingType, FindingSeverity, BodyView
)


class ConsultationNoteForm(forms.ModelForm):
    """
    Clinical Charting Structured SOAP form.
    """
    class Meta:
        model = ConsultationNote
        fields = [
            'subjective',
            'objective',
            'assessment',
            'plan',
            'primary_icd10',
            'disposition',
            'follow_up_date',
            'confidential_clinical_notes',
        ]
        widgets = {
            'subjective': forms.Textarea(attrs={
                'class': 'form-control font-monospace',
                'rows': 5,
                'placeholder': 'Subjective (S):\n- Chief Complaint\n- History of Present Illness (HPI)\n- Review of Systems (ROS)\n- Past Medical/Surgical History'
            }),
            'objective': forms.Textarea(attrs={
                'class': 'form-control font-monospace',
                'rows': 5,
                'placeholder': 'Objective (O):\n- Physical Examination Findings\n- Vital Signs Review\n- General Condition\n- Systemic Exams: CVS, RS, PA, CNS'
            }),
            'assessment': forms.Textarea(attrs={
                'class': 'form-control font-monospace',
                'rows': 4,
                'placeholder': 'Assessment (A):\n- Clinical Synthesis & Problem Differential\n- Working Impression\n- Disease Severity & Staging'
            }),
            'plan': forms.Textarea(attrs={
                'class': 'form-control font-monospace',
                'rows': 4,
                'placeholder': 'Plan (P):\n- Therapeutics & Pharmacotherapy\n- Diagnostic & Imaging Orders\n- Patient Education & Activity Restrictions'
            }),
            'primary_icd10': forms.Select(attrs={'class': 'form-select select2-enable'}),
            'disposition': forms.Select(attrs={'class': 'form-select'}),
            'follow_up_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'confidential_clinical_notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Optional internal clinician-to-clinician privileged notes'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['primary_icd10'].queryset = ICD10Code.objects.all().order_by('code')
        self.fields['primary_icd10'].required = False
        self.fields['follow_up_date'].required = False
        self.fields['confidential_clinical_notes'].required = False


class DiagnosisCodingForm(forms.ModelForm):
    """
    Form to code additional secondary/differential ICD-10 diagnoses.
    """
    class Meta:
        model = DiagnosisCoding
        fields = ['icd10', 'diagnosis_type', 'certainty', 'clinical_notes']
        widgets = {
            'icd10': forms.Select(attrs={'class': 'form-select'}),
            'diagnosis_type': forms.Select(attrs={'class': 'form-select'}),
            'certainty': forms.Select(attrs={'class': 'form-select'}),
            'clinical_notes': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Clinical qualifier e.g. acute exacerbation, left side'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['icd10'].queryset = ICD10Code.objects.all().order_by('code')
        self.fields['clinical_notes'].required = False


class CPOEOrderForm(forms.ModelForm):
    """
    Computerized Provider Order Entry (CPOE) form for labs, radiology, meds, procedures.
    """
    class Meta:
        model = ClinicalOrder
        fields = [
            'order_type',
            'clinical_priority',
            'description',
            'dosage_instructions',
            'instructions',
        ]
        widgets = {
            'order_type': forms.Select(attrs={'class': 'form-select', 'id': 'cpoe_order_type'}),
            'clinical_priority': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Order item e.g. Full Blood Count, Chest X-Ray, Amoxicillin 500mg'
            }),
            'dosage_instructions': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Dose, route, frequency (e.g. 500mg PO TID x 7 days)'
            }),
            'instructions': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Clinical indication, fasting status, or special nursing directives'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['dosage_instructions'].required = False
        self.fields['instructions'].required = False


class AnatomicalMappingForm(forms.ModelForm):
    """
    Interactive 2D anatomical body diagram point-mapping form.
    """
    class Meta:
        model = AnatomicalMapping
        fields = [
            'body_view',
            'body_region',
            'finding_type',
            'severity',
            'coordinates_x',
            'coordinates_y',
            'clinical_description',
        ]
        widgets = {
            'body_view': forms.Select(attrs={'class': 'form-select', 'id': 'body_view_select'}),
            'body_region': forms.Select(attrs={'class': 'form-select', 'id': 'body_region_select'}),
            'finding_type': forms.Select(attrs={'class': 'form-select'}),
            'severity': forms.Select(attrs={'class': 'form-select'}),
            'coordinates_x': forms.HiddenInput(attrs={'id': 'coord_x_input'}),
            'coordinates_y': forms.HiddenInput(attrs={'id': 'coord_y_input'}),
            'clinical_description': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Describe finding (e.g. 3cm laceration, tenderness on palpation)'
            }),
        }


class ProblemListForm(forms.ModelForm):
    """
    Form to manage long-term chronic condition problem lists.
    """
    class Meta:
        model = ProblemList
        fields = ['condition_name', 'icd10', 'onset_date', 'status', 'clinical_notes']
        widgets = {
            'condition_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Condition or Chronic Disease Name'}),
            'icd10': forms.Select(attrs={'class': 'form-select'}),
            'onset_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'clinical_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Management history or comments'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['icd10'].queryset = ICD10Code.objects.all().order_by('code')
        self.fields['icd10'].required = False
        self.fields['onset_date'].required = False
        self.fields['clinical_notes'].required = False
