from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('login/', views.hms_login, name='login'),
    path('logout/', views.hms_logout, name='logout'),

    # Executive Dashboard
    path('', views.dashboard, name='dashboard'),

    # Patient Registry & EMPI
    path('patients/', views.patient_list, name='patient_list'),
    path('patients/register/', views.patient_register, name='patient_register'),
    path('patients/surge-register/', views.emergency_surge_register, name='emergency_surge_register'),
    path('patients/<str:mrn>/', views.patient_detail, name='patient_detail'),
    path('patients/<str:mrn>/add-allergy/', views.add_patient_allergy, name='add_patient_allergy'),

    # Clinical Triage & NEWS2
    path('triage/', views.triage_queue, name='triage_queue'),
    path('triage/new/<str:mrn>/', views.triage_create, name='triage_create'),

    # EMR & Doctor Consultation
    path('consultations/', views.consultation_queue, name='consultation_queue'),
    path('consultations/new/<int:triage_id>/', views.consultation_create, name='consultation_create'),

    # Diagnostics: LIS & RIS
    path('diagnostics/order/<str:mrn>/', views.diagnostic_order_create, name='diagnostic_order_create'),
    path('diagnostics/lab/', views.lab_worklist, name='lab_worklist'),
    path('diagnostics/lab/collect/<int:order_id>/', views.lab_collect_sample, name='lab_collect_sample'),
    path('diagnostics/lab/verify/<int:order_id>/', views.lab_result_verify, name='lab_result_verify'),

    # Pharmacy & FEFO Dispensing
    path('pharmacy/prescribe/<str:mrn>/', views.prescription_create, name='prescription_create'),
    path('pharmacy/queue/', views.pharmacy_queue, name='pharmacy_queue'),
    path('pharmacy/dispense/<int:item_id>/', views.pharmacy_dispense_item, name='pharmacy_dispense_item'),
    path('pharmacy/inventory/', views.drug_inventory, name='drug_inventory'),

    # Inpatient Ward, Bed Map & Bedside eMAR
    path('wards/', views.ward_bed_map, name='ward_bed_map'),
    path('wards/admit/<str:mrn>/', views.inpatient_admit, name='inpatient_admit'),
    path('wards/emar/<int:admission_id>/', views.emar_view, name='emar_view'),
    path('wards/emar/sign/<int:emar_id>/', views.emar_sign_dose, name='emar_sign_dose'),
    path('wards/discharge/<int:admission_id>/', views.inpatient_discharge, name='inpatient_discharge'),
    path('wards/bed/clean/<int:bed_id>/', views.mark_bed_clean, name='mark_bed_clean'),

    # Billing & Revenue Cycle Management
    path('billing/', views.billing_cashier, name='billing_cashier'),
    path('billing/invoice/<int:invoice_id>/', views.invoice_detail, name='invoice_detail'),

    # Clinical Decision Support & Safety Alerts
    path('alerts/', views.clinical_alerts, name='clinical_alerts'),
    path('alerts/acknowledge/<int:alert_id>/', views.acknowledge_alert, name='acknowledge_alert'),

    # Disaster Emergency Mode Toggle
    path('disaster/toggle/', views.disaster_mode_toggle, name='disaster_mode_toggle'),

    # Analytics & Public Health Surveillance
    path('analytics/', views.analytics_surveillance, name='analytics_surveillance'),
]
