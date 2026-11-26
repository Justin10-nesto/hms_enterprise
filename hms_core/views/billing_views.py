from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from hms_core.models import Invoice, ChargeItem, Patient
from hms_core.forms import PaymentCollectionForm, ManualChargeForm
from hms_core.services import BillingService


@login_required
def billing_cashier(request):
    pending_invoices = Invoice.objects.filter(status='PENDING').order_by('-created_at')
    paid_invoices = Invoice.objects.filter(status='PAID').order_by('-created_at')[:15]
    waived_invoices = Invoice.objects.filter(status='DISASTER_WAIVED')
    return render(request, 'hms/billing_cashier.html', {
        'pending_invoices': pending_invoices,
        'paid_invoices': paid_invoices,
        'waived_invoices': waived_invoices,
    })


@login_required
def invoice_detail(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id)
    charges = ChargeItem.objects.filter(patient=invoice.patient)
    receipts = invoice.receipts.all()

    if request.method == 'POST':
        form = PaymentCollectionForm(request.POST)
        if form.is_valid():
            amount = form.cleaned_data['amount_paid']
            method = form.cleaned_data['payment_method']
            ref = form.cleaned_data['reference_code']
            receipt = BillingService.process_payment(
                invoice=invoice,
                amount_paid=amount,
                payment_method=method,
                cashier=request.user,
                reference_code=ref
            )
            messages.success(
                request,
                f"PAYMENT RECORDED: Receipt #{receipt.receipt_number} issued for ${amount}. Clearance flag updated."
            )
            return redirect('invoice_detail', invoice_id=invoice.id)
    else:
        form = PaymentCollectionForm(initial={'amount_paid': invoice.balance_due})

    return render(request, 'hms/invoice_detail.html', {
        'invoice': invoice,
        'charges': charges,
        'receipts': receipts,
        'form': form,
    })


@login_required
def charge_create(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    if request.method == 'POST':
        form = ManualChargeForm(request.POST)
        if form.is_valid():
            module = form.cleaned_data['module']
            desc = form.cleaned_data['description']
            unit_price = form.cleaned_data['unit_price']
            qty = form.cleaned_data['quantity']

            BillingService.post_charge(
                patient=patient,
                module=module,
                description=desc,
                unit_price=unit_price,
                quantity=qty
            )
            BillingService.generate_or_update_patient_invoice(patient)
            messages.success(request, f"Charge '{desc}' (${unit_price * qty}) posted to {patient.full_name}'s account.")
            return redirect('patient_detail', mrn=patient.mrn)
    else:
        form = ManualChargeForm()

    return render(request, 'hms/charge_create.html', {'form': form, 'patient': patient})


@login_required
def invoice_void(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id)
    if invoice.status == 'PAID':
        messages.error(request, "Cannot void a settled/paid invoice with active financial receipts.")
        return redirect('invoice_detail', invoice_id=invoice.id)

    invoice.delete()
    messages.warning(request, f"Invoice #{invoice.invoice_number} has been voided.")
    return redirect('billing_cashier')


@login_required
def generate_patient_invoice(request, mrn):
    patient = get_object_or_404(Patient, mrn=mrn)
    invoice = BillingService.generate_or_update_patient_invoice(patient)
    if invoice:
        messages.success(request, f"Consolidated invoice #{invoice.invoice_number} generated for {patient.full_name}.")
        return redirect('invoice_detail', invoice_id=invoice.id)
    else:
        messages.info(request, f"No unbilled charges found for {patient.full_name}.")
        return redirect('patient_detail', mrn=patient.mrn)

