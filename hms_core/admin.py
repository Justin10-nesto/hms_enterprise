from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    CustomUser, Patient, PatientAllergy, TriageSession, ConsultationNote,
    ICD10Code, DiagnosticCatalog, DiagnosticOrder, DrugFormulary,
    DrugBatch, Prescription, PrescriptionItem, Ward, Bed,
    InpatientAdmission, BedsideEMAR, ChargeItem, Invoice,
    PaymentReceipt, ClinicalSafetyAlert, DisasterModeState, AuditLog
)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Healthcare Professional Profile', {
            'fields': (
                'employee_id', 'phone_number', 'date_of_birth', 'gender',
                'national_id', 'department', 'designation', 'license_number',
                'emergency_contact_phone', 'address', 'is_staff_active'
            )
        }),
    )
    list_display = ('username', 'full_name', 'primary_role', 'department', 'phone_number', 'is_staff', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'employee_id', 'phone_number', 'license_number')
    list_filter = ('department', 'groups', 'is_staff', 'is_active')


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ('mrn', 'full_name', 'gender', 'age', 'phone', 'national_id', 'insurance_provider', 'is_emergency_surge', 'created_at')
    search_fields = ('mrn', 'first_name', 'last_name', 'national_id', 'phone')
    list_filter = ('gender', 'blood_group', 'insurance_provider', 'is_emergency_surge')


@admin.register(TriageSession)
class TriageSessionAdmin(admin.ModelAdmin):
    list_display = ('patient', 'acuity', 'news2_score', 'systolic_bp', 'heart_rate', 'temperature', 'status', 'created_at')
    list_filter = ('acuity', 'status')


@admin.register(ConsultationNote)
class ConsultationNoteAdmin(admin.ModelAdmin):
    list_display = ('patient', 'doctor', 'primary_icd10', 'created_at')
    search_fields = ('patient__first_name', 'patient__last_name', 'patient__mrn', 'primary_icd10__code')


@admin.register(ICD10Code)
class ICD10CodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'description', 'category')
    search_fields = ('code', 'description', 'category')


@admin.register(DiagnosticCatalog)
class DiagnosticCatalogAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'category', 'standard_fee', 'normal_min', 'normal_max', 'unit_of_measure')
    list_filter = ('category',)


@admin.register(DiagnosticOrder)
class DiagnosticOrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'patient', 'service', 'status', 'sample_barcode', 'is_critical_value', 'created_at')
    list_filter = ('status', 'is_critical_value', 'service__category')


@admin.register(DrugFormulary)
class DrugFormularyAdmin(admin.ModelAdmin):
    list_display = ('brand_name', 'generic_name', 'strength', 'dosage_form', 'unit_price', 'is_antibiotic')
    search_fields = ('brand_name', 'generic_name')


@admin.register(DrugBatch)
class DrugBatchAdmin(admin.ModelAdmin):
    list_display = ('drug', 'batch_number', 'quantity_available', 'expiry_date')
    list_filter = ('expiry_date',)


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ('prescription_number', 'patient', 'doctor', 'status', 'created_at')
    list_filter = ('status',)


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ('name', 'ward_type', 'floor', 'daily_rate')


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ('bed_number', 'ward', 'status')
    list_filter = ('ward', 'status')


@admin.register(InpatientAdmission)
class InpatientAdmissionAdmin(admin.ModelAdmin):
    list_display = ('admission_number', 'patient', 'bed', 'status', 'admission_date', 'discharge_date')
    list_filter = ('status',)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'patient', 'total_amount', 'insurance_covered', 'patient_payable', 'amount_paid', 'status')
    list_filter = ('status',)


@admin.register(PaymentReceipt)
class PaymentReceiptAdmin(admin.ModelAdmin):
    list_display = ('receipt_number', 'invoice', 'patient', 'amount_paid', 'payment_method', 'cashier', 'timestamp')
    list_filter = ('payment_method',)


@admin.register(ClinicalSafetyAlert)
class ClinicalSafetyAlertAdmin(admin.ModelAdmin):
    list_display = ('patient', 'alert_type', 'severity', 'is_acknowledged', 'created_at')
    list_filter = ('alert_type', 'severity', 'is_acknowledged')


@admin.register(DisasterModeState)
class DisasterModeStateAdmin(admin.ModelAdmin):
    list_display = ('id', 'is_active', 'activated_at', 'activated_by')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'resource_type', 'resource_id', 'ip_address')
    list_filter = ('action', 'resource_type')
