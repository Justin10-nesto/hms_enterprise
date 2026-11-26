from django import forms
from django.utils import timezone
from .models import (
    ResourceSchedule, AppointmentSlot, Booking,
    AppointmentType, BookingChannel, QueueToken,
    TokenPriority, WaitlistEntry, WaitlistPriority
)


class AppointmentBookingForm(forms.Form):
    patient = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={'class': 'form-select select2-patient'}),
        help_text="Select patient from Master Patient Index"
    )
    slot = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select available clinician time slot"
    )
    appointment_type = forms.ChoiceField(
        choices=AppointmentType.choices,
        initial=AppointmentType.IN_PERSON,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    channel = forms.ChoiceField(
        choices=BookingChannel.choices,
        initial=BookingChannel.RECEPTION_DESK,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    chief_complaint = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe primary symptom, referral notes, or purpose of visit...'})
    )

    def __init__(self, *args, **kwargs):
        patient_qs = kwargs.pop('patient_qs', None)
        slot_qs = kwargs.pop('slot_qs', None)
        super().__init__(*args, **kwargs)
        from hms_core.models import Patient
        self.fields['patient'].queryset = patient_qs if patient_qs is not None else Patient.objects.all()
        self.fields['slot'].queryset = slot_qs if slot_qs is not None else AppointmentSlot.objects.filter(
            date__gte=timezone.now().date(),
            status='AVAILABLE'
        ).order_by('date', 'start_time')


class PatientPortalBookingForm(forms.Form):
    """Simplified booking form for self-service patient portal"""
    slot = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Choose an available appointment slot"
    )
    appointment_type = forms.ChoiceField(
        choices=[
            (AppointmentType.IN_PERSON, 'In-Person Consultation'),
            (AppointmentType.TELEMEDICINE, 'Telemedicine Remote Consultation'),
            (AppointmentType.FOLLOW_UP, 'Follow-up Consultation'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    chief_complaint = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Reason for your visit (symptoms, concerns)...'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slot'].queryset = AppointmentSlot.objects.filter(
            date__gte=timezone.now().date(),
            status='AVAILABLE'
        ).order_by('date', 'start_time')


class ResourceScheduleForm(forms.ModelForm):
    class Meta:
        model = ResourceSchedule
        fields = [
            'practitioner', 'clinic_room', 'department', 'day_of_week',
            'start_time', 'end_time', 'slot_duration_minutes',
            'max_patients_per_slot', 'is_active'
        ]
        widgets = {
            'practitioner': forms.Select(attrs={'class': 'form-select'}),
            'clinic_room': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Consultation Suite 4'}),
            'department': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Cardiology Clinic, General OPD'}),
            'day_of_week': forms.Select(attrs={'class': 'form-select'}),
            'start_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'end_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'slot_duration_minutes': forms.NumberInput(attrs={'class': 'form-control', 'step': '5', 'min': '5'}),
            'max_patients_per_slot': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class SlotGeneratorForm(forms.Form):
    schedule = forms.ModelChoiceField(
        queryset=ResourceSchedule.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select clinician schedule template to expand"
    )
    start_date = forms.DateField(
        initial=timezone.now().date,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    end_date = forms.DateField(
        initial=lambda: timezone.now().date() + timezone.timedelta(days=14),
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        help_text="End date for slot generation window (up to 30 days)"
    )


class TokenCheckInForm(forms.Form):
    booking = forms.ModelChoiceField(
        queryset=None,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Optional: link to existing appointment booking"
    )
    patient = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select patient for queue ticket"
    )
    department = forms.CharField(
        initial="Outpatient Department (OPD)",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    room_number = forms.CharField(
        initial="Room 1",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    priority = forms.ChoiceField(
        choices=TokenPriority.choices,
        initial=TokenPriority.NORMAL,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from hms_core.models import Patient
        today = timezone.now().date()
        self.fields['booking'].queryset = Booking.objects.filter(
            appointment_date=today,
            status__in=['SCHEDULED', 'CONFIRMED']
        )
        self.fields['patient'].queryset = Patient.objects.all()


class RescheduleForm(forms.Form):
    new_slot = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select target available slot for rescheduling"
    )

    def __init__(self, *args, **kwargs):
        practitioner = kwargs.pop('practitioner', None)
        super().__init__(*args, **kwargs)
        qs = AppointmentSlot.objects.filter(
            date__gte=timezone.now().date(),
            status='AVAILABLE'
        )
        if practitioner:
            qs = qs.filter(practitioner=practitioner)
        self.fields['new_slot'].queryset = qs.order_by('date', 'start_time')


class WaitlistEntryForm(forms.ModelForm):
    class Meta:
        model = WaitlistEntry
        fields = ['patient', 'practitioner', 'department', 'preferred_date', 'priority', 'notes']
        widgets = {
            'patient': forms.Select(attrs={'class': 'form-select'}),
            'practitioner': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Orthopedics, Pediatrics'}),
            'preferred_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Clinical urgency details, scheduling flexibility...'}),
        }
