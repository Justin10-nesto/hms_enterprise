import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from hms_core.models import Patient, DiagnosticOrder, DiagnosticCatalog
from hms_core.forms import DiagnosticOrderForm, DiagnosticResultForm, DiagnosticCatalogForm
from hms_core.services import BillingService, ClinicalSafetyService


@login_required
def diagnostic_order_create(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = DiagnosticOrderForm(request.POST)
        if form.is_valid():
            service = form.cleaned_data['service']
            indication = form.cleaned_data['clinical_indication']

            order_num = f"ORD-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}"
            sample_barcode = f"BAR-{uuid.uuid4().hex[:8].upper()}"

            diag_order = DiagnosticOrder.objects.create(
                order_number=order_num,
                patient=patient,
                service=service,
                ordered_by=request.user,
                clinical_indication=indication,
                sample_barcode=sample_barcode,
                status='PENDING_SAMPLE'
            )

            BillingService.post_charge(
                patient=patient,
                module='LABORATORY' if service.category == 'LAB' else 'RADIOLOGY',
                description=f"{service.get_category_display()}: {service.name}",
                unit_price=service.standard_fee,
                quantity=1
            )
            BillingService.generate_or_update_patient_invoice(patient)

            messages.success(request, f"Diagnostic order created for {service.name} (Barcode: {sample_barcode})")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = DiagnosticOrderForm()
    return render(request, 'hms/diagnostic_order_create.html', {'form': form, 'patient': patient})


@login_required
def lab_worklist(request):
    pending_orders = DiagnosticOrder.objects.filter(
        status__in=['PENDING_SAMPLE', 'IN_ANALYSIS']
    ).order_by('-created_at')
    verified_orders = DiagnosticOrder.objects.filter(
        status='VERIFIED'
    ).order_by('-verified_at')[:15]
    return render(request, 'hms/lab_worklist.html', {
        'pending_orders': pending_orders,
        'verified_orders': verified_orders,
    })


@login_required
def lab_collect_sample(request, order_id):
    order = get_object_or_404(DiagnosticOrder, id=order_id)
    order.status = 'IN_ANALYSIS'
    order.save(update_fields=['status'])
    messages.info(request, f"Sample collected for {order.service.name}. Analyzer processing initiated.")
    return redirect('lab_worklist')


@login_required
def lab_result_verify(request, order_id):
    order = get_object_or_404(DiagnosticOrder, id=order_id)
    if request.method == 'POST':
        form = DiagnosticResultForm(request.POST, instance=order)
        if form.is_valid():
            diag = form.save(commit=False)
            diag.status = 'VERIFIED'
            diag.verified_by = request.user
            diag.verified_at = timezone.now()
            diag.save()

            if diag.is_critical_value:
                ClinicalSafetyService.flag_critical_lab_value(
                    diag, diag.service.name, diag.result_value, diag.service.critical_alert_threshold or 'Pathological Range'
                )
                messages.warning(request, f"CRITICAL RESULT ESCALATED: Emergency alert sent to attending physician!")
            else:
                messages.success(request, f"Test result verified and released into patient EMR.")
            return redirect('lab_worklist')
    else:
        form = DiagnosticResultForm(instance=order)
    return render(request, 'hms/lab_result_verify.html', {'form': form, 'order': order})


@login_required
def diagnostic_order_cancel(request, order_id):
    order = get_object_or_404(DiagnosticOrder, id=order_id)
    if order.status == 'VERIFIED':
        messages.error(request, "Cannot cancel a test order that has already been verified and released.")
        return redirect('lab_worklist')

    order.status = 'CANCELLED'
    order.save(update_fields=['status'])
    messages.warning(request, f"Diagnostic order {order.order_number} ({order.service.name}) has been cancelled.")
    return redirect('lab_worklist')


@login_required
def diagnostic_catalog_manage(request):
    """View and add new diagnostic lab/radiology tests to the catalog"""
    services = DiagnosticCatalog.objects.all().order_by('category', 'name')
    if request.method == 'POST':
        form = DiagnosticCatalogForm(request.POST)
        if form.is_valid():
            service = form.save()
            messages.success(request, f"New diagnostic test '{service.name}' ({service.code}) added to hospital catalog.")
            return redirect('diagnostic_catalog_manage')
    else:
        form = DiagnosticCatalogForm()

    return render(request, 'hms/diagnostic_catalog_manage.html', {
        'services': services,
        'form': form,
    })

