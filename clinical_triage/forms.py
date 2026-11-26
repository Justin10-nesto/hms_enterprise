from django import forms
from .models import (
    TriageSession, TriageCategory, VitalSignSet,
    ConsciousnessLevel, AcuityColor
)


class TriageIntakeForm(forms.Form):
    # Assessment
    category = forms.ChoiceField(
        choices=TriageCategory.choices,
        initial=TriageCategory.OPD,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    chief_complaint = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe primary symptoms, onset, and clinical presentation...'})
    )
    nursing_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Optional nursing observations, mobility status, skin turgor...'})
    )

    # Core Physiological Vitals for NEWS2
    systolic_bp = forms.IntegerField(
        min_value=40, max_value=300,
        widget=forms.NumberInput(attrs={'class': 'form-control news2-field', 'placeholder': 'mmHg (e.g. 120)', 'id': 'id_sbp'})
    )
    diastolic_bp = forms.IntegerField(
        min_value=20, max_value=200,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'mmHg (e.g. 80)'})
    )
    heart_rate = forms.IntegerField(
        min_value=20, max_value=260,
        widget=forms.NumberInput(attrs={'class': 'form-control news2-field', 'placeholder': 'bpm (e.g. 72)', 'id': 'id_hr'})
    )
    respiratory_rate = forms.IntegerField(
        min_value=4, max_value=60,
        widget=forms.NumberInput(attrs={'class': 'form-control news2-field', 'placeholder': 'breaths/min (e.g. 16)', 'id': 'id_rr'})
    )
    temperature = forms.DecimalField(
        max_digits=4, decimal_places=1,
        min_value=25.0, max_value=45.0,
        widget=forms.NumberInput(attrs={'class': 'form-control news2-field', 'step': '0.1', 'placeholder': '°C (e.g. 36.8)', 'id': 'id_temp'})
    )
    oxygen_saturation = forms.IntegerField(
        min_value=50, max_value=100,
        widget=forms.NumberInput(attrs={'class': 'form-control news2-field', 'placeholder': '% (e.g. 98)', 'id': 'id_spo2'})
    )
    supplemental_oxygen = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input news2-field', 'id': 'id_o2'})
    )
    consciousness_level = forms.ChoiceField(
        choices=ConsciousnessLevel.choices,
        initial=ConsciousnessLevel.ALERT,
        widget=forms.Select(attrs={'class': 'form-select news2-field', 'id': 'id_avpu'})
    )
    pain_score = forms.IntegerField(
        min_value=0, max_value=10, initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0-10'})
    )
    blood_glucose = forms.DecimalField(
        required=False, max_digits=5, decimal_places=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'mmol/L (optional)'})
    )

    # Anthropometrics
    weight_kg = forms.DecimalField(
        required=False, max_digits=5, decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'kg'})
    )
    height_cm = forms.DecimalField(
        required=False, max_digits=5, decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'cm'})
    )


class SerialVitalsForm(forms.ModelForm):
    class Meta:
        model = VitalSignSet
        fields = [
            'systolic_bp', 'diastolic_bp', 'heart_rate', 'respiratory_rate',
            'temperature', 'oxygen_saturation', 'supplemental_oxygen',
            'consciousness_level', 'pain_score', 'blood_glucose'
        ]
        widgets = {
            'systolic_bp': forms.NumberInput(attrs={'class': 'form-control'}),
            'diastolic_bp': forms.NumberInput(attrs={'class': 'form-control'}),
            'heart_rate': forms.NumberInput(attrs={'class': 'form-control'}),
            'respiratory_rate': forms.NumberInput(attrs={'class': 'form-control'}),
            'temperature': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'oxygen_saturation': forms.NumberInput(attrs={'class': 'form-control'}),
            'supplemental_oxygen': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'consciousness_level': forms.Select(attrs={'class': 'form-select'}),
            'pain_score': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '10'}),
            'blood_glucose': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
        }


class AcuityOverrideForm(forms.Form):
    acuity_color = forms.ChoiceField(
        choices=AcuityColor.choices,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    override_reason = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Document clinical justification for manual acuity tag override (e.g. sudden anaphylactic reaction, massive hemorrhage, severe sepsis risk)...'})
    )
