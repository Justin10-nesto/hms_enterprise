from .auth_views import hms_login, hms_logout
from .dashboard_views import dashboard, disaster_mode_toggle, analytics_surveillance
from .patient_views import (
    patient_list, patient_register, emergency_surge_register,
    patient_detail, add_patient_allergy, delete_patient_allergy,
    patient_portal_register, patient_edit, patient_delete
)
from .admin_views import (
    staff_user_list, staff_user_edit, role_group_manage,
    staff_user_create, staff_user_toggle_active, staff_user_delete
)
from .triage_views import triage_queue, triage_create
from .consultation_views import (
    consultation_queue, consultation_create,
    consultation_direct_create, consultation_detail
)
from .diagnostics_views import (
    diagnostic_order_create, lab_worklist, lab_collect_sample,
    lab_result_verify, diagnostic_order_cancel, diagnostic_catalog_manage
)
from .pharmacy_views import (
    prescription_create, pharmacy_queue, pharmacy_dispense_item,
    drug_inventory, drug_create, batch_create, prescription_cancel
)
from .inpatient_views import (
    ward_bed_map, inpatient_admit, emar_view, emar_sign_dose,
    inpatient_discharge, mark_bed_clean, ward_create, bed_create, bed_transfer
)
from .billing_views import (
    billing_cashier, invoice_detail, charge_create,
    invoice_void, generate_patient_invoice
)
from .alert_views import clinical_alerts, acknowledge_alert, clinical_alert_create

__all__ = [
    'hms_login', 'hms_logout',
    'dashboard', 'disaster_mode_toggle', 'analytics_surveillance',
    'patient_list', 'patient_register', 'emergency_surge_register',
    'patient_detail', 'add_patient_allergy', 'delete_patient_allergy',
    'patient_portal_register', 'patient_edit', 'patient_delete',
    'staff_user_list', 'staff_user_edit', 'role_group_manage',
    'staff_user_create', 'staff_user_toggle_active', 'staff_user_delete',
    'triage_queue', 'triage_create',
    'consultation_queue', 'consultation_create',
    'consultation_direct_create', 'consultation_detail',
    'diagnostic_order_create', 'lab_worklist', 'lab_collect_sample',
    'lab_result_verify', 'diagnostic_order_cancel', 'diagnostic_catalog_manage',
    'prescription_create', 'pharmacy_queue', 'pharmacy_dispense_item',
    'drug_inventory', 'drug_create', 'batch_create', 'prescription_cancel',
    'ward_bed_map', 'inpatient_admit', 'emar_view', 'emar_sign_dose',
    'inpatient_discharge', 'mark_bed_clean', 'ward_create', 'bed_create', 'bed_transfer',
    'billing_cashier', 'invoice_detail', 'charge_create',
    'invoice_void', 'generate_patient_invoice',
    'clinical_alerts', 'acknowledge_alert', 'clinical_alert_create',
]
