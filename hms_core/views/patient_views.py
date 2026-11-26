from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db.models import Q
from decimal import Decimal

from hms_core.models import CustomUser, Patient, PatientAllergy
from hms_core.forms import PatientRegistrationForm, PatientAllergyForm, PatientPortalRegistrationForm, PatientEditForm
from hms_core.services import PatientService


def patient_portal_register(request):
    """
    Public Self-Service Registration for Patients
    Creates CustomUser + Patient EMPI profile with unique lifelong MRN
    """
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = PatientPortalRegistrationForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            username = cd['username']

            if CustomUser.objects.filter(username=username).exists():
                form.add_error('username', f"Username '{username}' is already in use.")
                return render(request, 'hms/patient_portal_register.html', {'form': form})

            # Check deduplication
            national_id = cd.get('national_id', '').strip() or None
            if national_id and Patient.objects.filter(national_id=national_id).exists():
                form.add_error('national_id', f"A patient profile with National ID '{national_id}' is already registered.")
                return render(request, 'hms/patient_portal_register.html', {'form': form})

            # 1. Create User
            user = CustomUser.objects.create_user(
                username=username,
                email=cd['email'],
                password=cd['password'],
                first_name=cd['first_name'],
                last_name=cd['last_name'],
                phone_number=cd['phone'],
                date_of_birth=cd.get('dob'),
                gender=cd['gender'],
                national_id=national_id,
                department="Patient / Outpatient",
                designation="Patient Portal User",
                address=cd.get('address', '')
            )

            # Assign Patient Group
            patient_group, _ = Group.objects.get_or_create(name="Patient / Portal User")
            user.groups.add(patient_group)

            # 2. Create Patient Record in EMPI
            mrn = PatientService.generate_mrn()
            patient = Patient.objects.create(
                user=user,
                mrn=mrn,
                first_name=cd['first_name'],
                last_name=cd['last_name'],
                dob=cd.get('dob'),
                gender=cd['gender'],
                national_id=national_id,
                phone=cd['phone'],
                email=cd['email'],
                address=cd.get('address', ''),
                blood_group=cd['blood_group'],
                insurance_provider=cd['insurance_provider'],
                insurance_policy_number=cd.get('insurance_policy_number', ''),
                copay_percentage=Decimal('0.00')
            )

            # Log user in
            login(request, user)
            messages.success(request, f"Welcome to the Patient Portal! Your unique Medical Record Number is: {patient.mrn}")
            return redirect('dashboard')
    else:
        form = PatientPortalRegistrationForm()

    return render(request, 'hms/patient_portal_register.html', {'form': form})


@login_required
def patient_list(request):
    # Patient privacy check: patients cannot browse other patients
    if request.user.is_patient:
        patient_rec = getattr(request.user, 'patient_record', None)
        if patient_rec:
            return redirect('patient_detail', mrn=patient_rec.mrn)
        return redirect('dashboard')

    q = request.GET.get('q', '').strip()
    patients = Patient.objects.all()
    if q:
        patients = patients.filter(
            Q(mrn__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(phone__icontains=q) |
            Q(national_id__icontains=q)
        )
    return render(request, 'hms/patient_list.html', {'patients': patients, 'q': q})


@login_required
def patient_register(request):
    if request.user.is_patient:
        messages.error(request, "Staff privileges required to register walk-in hospital patients.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            try:
                patient = PatientService.register_patient(form.cleaned_data, user=request.user)
                messages.success(request, f"Patient successfully registered with MRN: {patient.mrn}")
                return redirect('patient_detail', mrn=patient.mrn)
            except ValueError as e:
                messages.error(request, str(e))
    else:
        form = PatientRegistrationForm()
    return render(request, 'hms/patient_register.html', {'form': form})


@login_required
def emergency_surge_register(request):
    if request.user.is_patient:
        messages.error(request, "Disaster intake restricted to ER and clinical intake staff.")
        return redirect('dashboard')

    if request.method == 'POST':
        patient = PatientService.register_patient({}, user=request.user, is_surge=True)
        messages.warning(request, f"SURGE EMERGENCY ADMISSION: Rapid MRN generated: {patient.mrn}")
        return redirect('triage_create', mrn=patient.mrn)
    return render(request, 'hms/emergency_surge_register.html')


@login_required
def patient_detail(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)

    # Patient privacy guard: patient users can only view their own EMR
    if request.user.is_patient:
        patient_rec = getattr(request.user, 'patient_record', None)
        if not patient_rec or patient_rec.id != patient.id:
            messages.error(request, "Access restricted: You may only access your personal medical records.")
            return redirect('dashboard')

    triages = patient.triage_sessions.all()
    consultations = patient.consultations.all()
    diagnostic_orders = patient.diagnostic_orders.all()
    prescriptions = patient.prescriptions.all()
    admissions = patient.admissions.all()
    charges = patient.charges.all()
    invoices = patient.invoices.all()
    alerts = patient.safety_alerts.all()
    allergies = patient.allergies.all()
    allergy_form = PatientAllergyForm()

    context = {
        'patient': patient,
        'triages': triages,
        'consultations': consultations,
        'diagnostic_orders': diagnostic_orders,
        'prescriptions': prescriptions,
        'admissions': admissions,
        'charges': charges,
        'invoices': invoices,
        'alerts': alerts,
        'allergies': allergies,
        'allergy_form': allergy_form,
    }
    return render(request, 'hms/patient_detail.html', context)


@login_required
def add_patient_allergy(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = PatientAllergyForm(request.POST)
        if form.is_valid():
            allergy = form.save(commit=False)
            allergy.patient = patient
            allergy.save()
            messages.success(request, f"Allergy to '{allergy.allergen}' logged for {patient.full_name}.")
    return redirect('patient_detail', mrn=mrn)


@login_required
def delete_patient_allergy(request, mrn, allergy_id):
    patient = get_object_or_404(Patient, mrn=mrn)
    allergy = get_object_or_404(PatientAllergy, id=allergy_id, patient=patient)
    allergen_name = allergy.allergen
    allergy.delete()
    messages.info(request, f"Allergy entry '{allergen_name}' removed from {patient.full_name}'s record.")
    return redirect('patient_detail', mrn=mrn)


@login_required
def patient_edit(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.user.is_patient and patient.user != request.user:
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = PatientEditForm(request.POST, instance=patient)
        if form.is_valid():
            form.save()
            messages.success(request, f"Demographics and insurance details for {patient.full_name} updated successfully.")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = PatientEditForm(instance=patient)

    return render(request, 'hms/patient_edit.html', {'form': form, 'patient': patient})


@login_required
def patient_delete(request, mrn):
    if not (request.user.is_superuser or request.user.is_admin_or_executive):
        messages.error(request, "Restricted action: Only hospital administrators can archive or remove patient records.")
        return redirect('patient_detail', mrn=mrn)

    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        name = patient.full_name
        patient.delete()
        messages.warning(request, f"Patient record for {name} ({mrn}) has been permanently deleted from EMPI.")
        return redirect('patient_list')

    return render(request, 'hms/patient_confirm_delete.html', {'patient': patient})

