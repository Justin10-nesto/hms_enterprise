from django import forms
from django.utils import timezone
from .models import (
    Patient, TriageSession, ConsultationNote, DiagnosticOrder, DiagnosticCatalog,
    Prescription, PrescriptionItem, DrugFormulary, Bed, InpatientAdmission,
    BedsideEMAR, PaymentReceipt, ICD10Code, PatientAllergy
)


class PatientRegistrationForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = [
            'first_name', 'last_name', 'dob', 'gender', 'national_id',
            'phone', 'email', 'address', 'blood_group',
            'emergency_contact_name', 'emergency_contact_phone', 'emergency_contact_relation',
            'insurance_provider', 'insurance_policy_number', 'insurance_scheme', 'copay_percentage'
        ]
        widgets = {
            'dob': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'}),
            'gender': forms.Select(attrs={'class': 'form-select'}),
            'national_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. National ID / Passport'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+2547XXXXXXXX or 07XXXXXXXX'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'email@example.com'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Residential Address'}),
            'blood_group': forms.Select(attrs={'class': 'form-select'}),
            'emergency_contact_name': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact_relation': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Spouse, Parent'}),
            'insurance_provider': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. NHIF / SHA, Jubilee, Aetna'}),
            'insurance_policy_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Policy / Member ID'}),
            'insurance_scheme': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Comprehensive, Corporate, etc.'}),
            'copay_percentage': forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0', 'max': '100'}),
        }


class TriageForm(forms.ModelForm):
    class Meta:
        model = TriageSession
        fields = [
            'systolic_bp', 'diastolic_bp', 'heart_rate', 'respiratory_rate',
            'temperature', 'oxygen_saturation', 'consciousness_level', 'pain_score',
            'chief_complaint'
        ]
        widgets = {
            'systolic_bp': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'mmHg (e.g. 120)'}),
            'diastolic_bp': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'mmHg (e.g. 80)'}),
            'heart_rate': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'bpm (e.g. 72)'}),
            'respiratory_rate': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'breaths/min (e.g. 16)'}),
            'temperature': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '°C (e.g. 36.8)'}),
            'oxygen_saturation': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '% (e.g. 98)'}),
            'consciousness_level': forms.Select(attrs={'class': 'form-select'}),
            'pain_score': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '10', 'placeholder': '0-10'}),
            'chief_complaint': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe primary symptoms and onset...'}),
        }


class ConsultationForm(forms.ModelForm):
    class Meta:
        model = ConsultationNote
        fields = [
            'subjective', 'objective', 'assessment', 'plan',
            'primary_icd10', 'secondary_icd10', 'follow_up_date'
        ]
        widgets = {
            'subjective': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Subjective: Chief complaint, history of presenting illness, system review'}),
            'objective': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Objective: Physical examination findings, system checks'}),
            'assessment': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Assessment: Clinical impression and differential diagnosis'}),
            'plan': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Plan: Therapeutic orders, diet/activity, patient education'}),
            'primary_icd10': forms.Select(attrs={'class': 'form-select select2-basic'}),
            'secondary_icd10': forms.SelectMultiple(attrs={'class': 'form-select select2-multi', 'size': '4'}),
            'follow_up_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }


class DiagnosticOrderForm(forms.Form):
    service = forms.ModelChoiceField(
        queryset=DiagnosticCatalog.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    clinical_indication = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Clinical indication / reason for order'})
    )


class DiagnosticResultForm(forms.ModelForm):
    class Meta:
        model = DiagnosticOrder
        fields = ['result_value', 'result_interpretation', 'is_critical_value']
        widgets = {
            'result_value': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 14.2 g/dL, 110 mg/dL'}),
            'result_interpretation': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Pathologist / Radiologist clinical impression'}),
            'is_critical_value': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class PrescriptionItemForm(forms.Form):
    drug = forms.ModelChoiceField(
        queryset=DrugFormulary.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    dosage = forms.CharField(
        initial="1 tablet orally 3 times daily",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    duration_days = forms.IntegerField(
        initial=5, min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    quantity_prescribed = forms.IntegerField(
        initial=15, min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )


class InpatientAdmissionForm(forms.Form):
    bed = forms.ModelChoiceField(
        queryset=Bed.objects.filter(status='VACANT'),
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Only available VACANT beds shown"
    )
    admission_reason = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Admitting clinical diagnosis and purpose'})
    )


class BedsideEMARForm(forms.ModelForm):
    class Meta:
        model = BedsideEMAR
        fields = ['medication_name', 'dosage', 'route', 'scheduled_time', 'nurse_notes']
        widgets = {
            'medication_name': forms.TextInput(attrs={'class': 'form-control'}),
            'dosage': forms.TextInput(attrs={'class': 'form-control'}),
            'route': forms.TextInput(attrs={'class': 'form-control'}),
            'scheduled_time': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'nurse_notes': forms.TextInput(attrs={'class': 'form-control'}),
        }


class PaymentCollectionForm(forms.Form):
    amount_paid = forms.DecimalField(
        max_digits=10, decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    payment_method = forms.ChoiceField(
        choices=PaymentReceipt.PAYMENT_METHODS,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    reference_code = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. M-Pesa Code / Card Auth Code'})
    )


class DischargeForm(forms.Form):
    discharge_summary = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Comprehensive discharge summary, medications, home instructions'})
    )


class PatientAllergyForm(forms.ModelForm):
    class Meta:
        model = PatientAllergy
        fields = ['allergen', 'reaction', 'severity']
        widgets = {
            'allergen': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Penicillin, Sulfa, NSAIDs'}),
            'reaction': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Anaphylaxis, Rash, Bronchospasm'}),
            'severity': forms.Select(attrs={'class': 'form-select'}),
        }
