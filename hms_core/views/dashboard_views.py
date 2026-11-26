import datetime
from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models
from django.db.models import Sum, Count, Q
from django.utils import timezone

from hms_core.models import (
    Patient, TriageSession, ClinicalSafetyAlert, Bed, PaymentReceipt,
    DiagnosticOrder, Prescription, ConsultationNote, DisasterModeState,
    AuditLog, Ward, ChargeItem, Invoice, CustomUser
)


@login_required
def dashboard(request):
    user = request.user
    patient = getattr(user, 'patient_record', None)

    # Determine if user is a pure patient portal user (has no staff roles / permissions)
    is_staff_user = (
        user.is_staff or 
        user.is_superuser or 
        user.is_physician or 
        user.is_nurse or 
        user.is_pharmacist or 
        user.is_lab_tech or 
        user.is_cashier or 
        user.is_admin_or_executive
    )

    # 1. PURE PATIENT PORTAL FLOW
    if not is_staff_user:
        if not patient:
            # Auto-link or auto-create if missing
            patient = Patient.objects.filter(
                Q(national_id=user.national_id) | Q(email=user.email)
            ).first() if user.national_id or user.email else None
            if patient:
                patient.user = user
                patient.save(update_fields=['user'])

        if not patient:
            messages.warning(request, "Your account is being initialized in the Master Patient Index. Please contact reception if not linked within a few minutes.")
            return render(request, 'hms/dashboard_patient.html', {'patient': None})

        return render(request, 'hms/dashboard_patient.html', {
            'patient': patient,
            'my_triages': patient.triage_sessions.all()[:5],
            'my_consultations': patient.consultations.all()[:5],
            'my_diagnostic_orders': patient.diagnostic_orders.all()[:10],
            'my_prescriptions': patient.prescriptions.all()[:10],
            'my_admissions': patient.admissions.all()[:5],
            'my_invoices': patient.invoices.all()[:5],
            'my_allergies': patient.allergies.all(),
        })

    # 2. STAFF MULTI-ROLE FLOW: Data aggregation based on all roles held by user
    today = datetime.date.today()
    context = {
        'is_staff_user': True,
        'my_patient_record': patient,
        'my_patient_rx': patient.prescriptions.all()[:3] if patient else None,
        'my_patient_labs': patient.diagnostic_orders.all()[:3] if patient else None,
    }

    # Data for Executive / Admin
    if user.is_admin_or_executive or user.is_superuser:
        total_beds = Bed.objects.count()
        occupied_beds = Bed.objects.filter(status='OCCUPIED').count()
        bor = round((occupied_beds / total_beds * 100), 1) if total_beds > 0 else 0
        today_revenue = PaymentReceipt.objects.filter(timestamp__date=today).aggregate(
            total=Sum('amount_paid')
        )['total'] or Decimal('0.00')

        context.update({
            'total_patients': Patient.objects.count(),
            'today_triage': TriageSession.objects.filter(created_at__date=today).count(),
            'critical_alerts': ClinicalSafetyAlert.objects.filter(is_acknowledged=False).count(),
            'bor': bor,
            'total_beds': total_beds,
            'occupied_beds': occupied_beds,
            'today_revenue': today_revenue,
            'total_staff': CustomUser.objects.filter(is_staff=True).count(),
            'red_count': TriageSession.objects.filter(acuity='RED').count(),
            'yellow_count': TriageSession.objects.filter(acuity='YELLOW').count(),
            'green_count': TriageSession.objects.filter(acuity='GREEN').count(),
            'top_diagnoses': ConsultationNote.objects.values(
                'primary_icd10__code', 'primary_icd10__description'
            ).annotate(total=Count('id')).order_by('-total')[:5],
        })

    # Data for Physician / Doctor
    if user.is_physician or user.is_superuser or user.is_admin_or_executive:
        triage_waiting = TriageSession.objects.filter(status='WAITING').order_by(
            models.Case(
                models.When(acuity='RED', then=1),
                models.When(acuity='YELLOW', then=2),
                models.When(acuity='GREEN', then=3),
                default=4,
                output_field=models.IntegerField()
            ),
            'created_at'
        )[:6]
        my_doctor_consults = ConsultationNote.objects.filter(doctor=user).order_by('-created_at')[:5]
        context.update({
            'triage_waiting': triage_waiting,
            'my_doctor_consults': my_doctor_consults,
        })

    # Data for Nurse
    if user.is_nurse or user.is_superuser or user.is_admin_or_executive:
        pending_triage_count = TriageSession.objects.filter(status='WAITING').count()
        active_wards = Ward.objects.prefetch_related('beds').all()[:3]
        context.update({
            'pending_triage_count': pending_triage_count,
            'active_wards': active_wards,
        })

    # Data for Pharmacist
    if user.is_pharmacist or user.is_superuser or user.is_admin_or_executive:
        cleared_rx = Prescription.objects.filter(status='CLEARED').order_by('-created_at')[:5]
        pending_rx_count = Prescription.objects.filter(status='PENDING_PAYMENT').count()
        context.update({
            'cleared_rx': cleared_rx,
            'pending_rx_count': pending_rx_count,
        })

    # Data for Lab Tech
    if user.is_lab_tech or user.is_superuser or user.is_admin_or_executive:
        pending_labs = DiagnosticOrder.objects.filter(status__in=['PENDING_SAMPLE', 'IN_ANALYSIS']).order_by('-created_at')[:5]
        context.update({
            'pending_labs': pending_labs,
            'pending_labs_count': DiagnosticOrder.objects.filter(status__in=['PENDING_SAMPLE', 'IN_ANALYSIS']).count(),
        })

    # Data for Cashier
    if user.is_cashier or user.is_superuser or user.is_admin_or_executive:
        pending_invoices = Invoice.objects.filter(status='PENDING').order_by('-created_at')[:5]
        context.update({
            'pending_invoices': pending_invoices,
            'pending_invoices_count': Invoice.objects.filter(status='PENDING').count(),
        })

    return render(request, 'hms/dashboard.html', context)


@login_required
def disaster_mode_toggle(request):
    if not (request.user.is_staff or request.user.is_superuser or request.user.is_admin_or_executive):
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    state = DisasterModeState.get_state()
    state.is_active = not state.is_active
    state.activated_at = timezone.now() if state.is_active else None
    state.activated_by = request.user if state.is_active else None
    state.reason = "Mass casualty disaster surge override activated by executive command." if state.is_active else "Standard hospital operations restored."
    state.save()

    AuditLog.objects.create(
        user=request.user,
        action="DISASTER_MODE_TOGGLED",
        resource_type="DisasterModeState",
        resource_id=str(state.id),
        details=f"Disaster mode is now {'ACTIVE' if state.is_active else 'DEACTIVATED'}"
    )

    if state.is_active:
        messages.error(
            request,
            "CRITICAL PROTOCOL: EMERGENCY DISASTER SURGE MODE ACTIVATED. Standard billing gatekeeping bypassed; rapid anonymous MRN intake enabled."
        )
    else:
        messages.success(request, "Hospital returned to standard operational governance mode.")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def analytics_surveillance(request):
    if not (request.user.is_staff or request.user.is_superuser or request.user.is_admin_or_executive):
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    disease_counts = ConsultationNote.objects.values(
        'primary_icd10__code', 'primary_icd10__description', 'primary_icd10__category'
    ).annotate(case_count=Count('id')).order_by('-case_count')

    revenue_by_module = ChargeItem.objects.values('module').annotate(
        total_billed=Sum('total_amount'),
        total_insurance=Sum('insurance_portion'),
        total_patient=Sum('patient_copay_portion')
    ).order_by('-total_billed')

    ward_stats = Ward.objects.annotate(
        total_beds=Count('beds'),
        occupied_beds=Count('beds', filter=Q(beds__status='OCCUPIED'))
    )

    return render(request, 'hms/analytics_surveillance.html', {
        'disease_counts': disease_counts,
        'revenue_by_module': revenue_by_module,
        'ward_stats': ward_stats,
    })
