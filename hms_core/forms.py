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


class PatientPortalRegistrationForm(forms.Form):
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Desired Username'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email Address'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'}))
    confirm_password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm Password'}))

    first_name = forms.CharField(max_length=60, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'}))
    last_name = forms.CharField(max_length=60, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'}))
    phone = forms.CharField(max_length=25, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone Number'}))
    dob = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    gender = forms.ChoiceField(choices=[('M', 'Male'), ('F', 'Female'), ('O', 'Other')], widget=forms.Select(attrs={'class': 'form-select'}))
    national_id = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'National ID / Passport Number'}))
    blood_group = forms.ChoiceField(choices=Patient.BLOOD_GROUPS, widget=forms.Select(attrs={'class': 'form-select'}))
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Residential Address'}))
    insurance_provider = forms.CharField(initial="Self-Pay / Cash", widget=forms.TextInput(attrs={'class': 'form-control'}))
    insurance_policy_number = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Policy / Member ID'}))

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password')
        p2 = cleaned_data.get('confirm_password')
        if p1 and p2 and p1 != p2:
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned_data


class StaffUserEditForm(forms.ModelForm):
    from django.contrib.auth.models import Group
    role_group = forms.ModelChoiceField(
        queryset=Group.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Primary RBAC Role Group"
    )

    class Meta:
        from .models import CustomUser
        model = CustomUser
        fields = [
            'first_name', 'last_name', 'email', 'phone_number',
            'department', 'designation', 'employee_id', 'license_number',
            'is_staff_active', 'is_staff', 'is_superuser'
        ]
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'employee_id': forms.TextInput(attrs={'class': 'form-control'}),
            'license_number': forms.TextInput(attrs={'class': 'form-control'}),
            'is_staff_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_staff': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_superuser': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class RoleGroupCreateForm(forms.Form):
    from django.contrib.auth.models import Permission
    name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Senior Trauma Surgeon, Ward Supervisor'}))
    permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.filter(content_type__app_label='hms_core'),
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '8'}),
        required=False
    )


class PatientEditForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ['dob', 'national_id', 'email', 'address', 'emergency_contact_name', 
                      'emergency_contact_phone', 'emergency_contact_relation', 
                      'insurance_policy_number', 'insurance_scheme']:
            if field in self.fields:
                self.fields[field].required = False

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
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'gender': forms.Select(attrs={'class': 'form-select'}),
            'national_id': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'blood_group': forms.Select(attrs={'class': 'form-select'}),
            'emergency_contact_name': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact_relation': forms.TextInput(attrs={'class': 'form-control'}),
            'insurance_provider': forms.TextInput(attrs={'class': 'form-control'}),
            'insurance_policy_number': forms.TextInput(attrs={'class': 'form-control'}),
            'insurance_scheme': forms.TextInput(attrs={'class': 'form-control'}),
            'copay_percentage': forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'min': '0', 'max': '100'}),
        }


class DrugFormularyForm(forms.ModelForm):
    class Meta:
        model = DrugFormulary
        fields = [
            'brand_name', 'generic_name', 'dosage_form', 'strength',
            'unit_price', 'is_antibiotic', 'known_contraindications'
        ]
        widgets = {
            'brand_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Augmentin, Lipitor'}),
            'generic_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Amoxicillin / Clavulanate'}),
            'dosage_form': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tablet, Syrup, Injection, IV Infusion'}),
            'strength': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 625mg, 500mg, 10mg/mL'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'is_antibiotic': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'known_contraindications': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Renal impairment, Pregnancy Category D, etc.'}),
        }


class DrugBatchForm(forms.ModelForm):
    class Meta:
        from .models import DrugBatch
        model = DrugBatch
        fields = ['drug', 'batch_number', 'quantity_available', 'expiry_date']
        widgets = {
            'drug': forms.Select(attrs={'class': 'form-select'}),
            'batch_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. B-2026-X99'}),
            'quantity_available': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'expiry_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }


class WardForm(forms.ModelForm):
    class Meta:
        from .models import Ward
        model = Ward
        fields = ['name', 'ward_type', 'floor', 'daily_rate']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Intensive Care Wing (ICU-A)'}),
            'ward_type': forms.Select(attrs={'class': 'form-select'}),
            'floor': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 2nd Floor West'}),
            'daily_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }


class BedForm(forms.ModelForm):
    class Meta:
        model = Bed
        fields = ['ward', 'bed_number', 'status']
        widgets = {
            'ward': forms.Select(attrs={'class': 'form-select'}),
            'bed_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. ICU-05, B-102'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class BedTransferForm(forms.Form):
    new_bed = forms.ModelChoiceField(
        queryset=Bed.objects.filter(status='VACANT'),
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select a ready VACANT bed for transfer"
    )
    transfer_reason = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Step-down from ICU to General Ward'})
    )


class DiagnosticCatalogForm(forms.ModelForm):
    class Meta:
        model = DiagnosticCatalog
        fields = [
            'name', 'code', 'category', 'standard_fee',
            'normal_min', 'normal_max', 'unit_of_measure', 'critical_alert_threshold'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Full Blood Count (FBC)'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. LAB-FBC-01'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'standard_fee': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'normal_min': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'normal_max': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'unit_of_measure': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. g/dL, mg/dL, /uL'}),
            'critical_alert_threshold': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. < 7.0 g/dL or > 20.0 g/dL'}),
        }


class ManualChargeForm(forms.Form):
    from .models import ChargeItem
    module = forms.ChoiceField(
        choices=ChargeItem.MODULE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    description = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Emergency Nebulization Procedure, Medical Supplies'})
    )
    unit_price = forms.DecimalField(
        max_digits=10, decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    quantity = forms.IntegerField(
        initial=1, min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )


class ClinicalAlertCreateForm(forms.Form):
    from .models import ClinicalSafetyAlert
    patient = forms.ModelChoiceField(
        queryset=Patient.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    alert_type = forms.ChoiceField(
        choices=ClinicalSafetyAlert.ALERT_TYPES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    severity = forms.ChoiceField(
        choices=ClinicalSafetyAlert.ALERT_SEVERITY,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'State urgent clinical risk, containment instructions, and immediate directives...'})
    )


class StaffUserCreateForm(forms.Form):
    from django.contrib.auth.models import Group
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. dr.sarah, nurse.mercy'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Temporary Password'}))
    first_name = forms.CharField(max_length=60, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=60, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    phone_number = forms.CharField(max_length=25, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+254...'}))
    department = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Emergency, Cardiology, LIS, Pharmacy'}))
    designation = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Senior Registrar, Chief Nurse, Lab Technologist'}))
    employee_id = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'EMP-2026-001'}))
    license_number = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Regulatory Board License'}))
    role_group = forms.ModelChoiceField(
        queryset=Group.objects.all(),
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select Primary Healthcare Role Group"
    )
    is_staff = forms.BooleanField(required=False, initial=True, widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))


