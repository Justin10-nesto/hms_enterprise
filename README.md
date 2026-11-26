# Enterprise Hospital Management System (HMS)

A production-grade, service-oriented Django healthcare enterprise system built according to the **Hospital Management System (HMS) Enterprise Functional Specification**. Both frontend and backend are rendered entirely in Django with responsive, modern templates (Bootstrap 5, Chart.js, Bootstrap Icons).

---

## 1. Core Architecture & Custom Base User

### Custom Base User Model (`hms_core.CustomUser`)
Inherits from Django's `AbstractUser` and integrates the following enterprise healthcare attributes:
- **Phone Number** (`phone_number`)
- **Date of Birth** (`date_of_birth` - optional)
- **Gender** (`gender` - Male / Female / Other)
- **National ID / Passport** (`national_id`)
- **Employee ID** (`employee_id` - unique)
- **Department** (`department` - e.g., Internal Medicine, Trauma, Pharmacy, LIS)
- **Designation** (`designation` - e.g., Senior Consultant, Head Nurse, Chief Pharmacist)
- **Medical License Number** (`license_number` - Medical Council registration)
- **Emergency Contact Phone** (`emergency_contact_phone`)
- **Residential Address** (`address`)
- **Staff Status Flag** (`is_staff_active`)

### Model-Linked RBAC Role Groups
Roles are mapped to Django's native `Group` and `Permission` infrastructure. Permissions are linked at the model level:
1. **Hospital Executive / Administrator**: Comprehensive platform governance, user administration, and compliance audit logs.
2. **Physician / Specialist**: Clinical SOAP charting, ICD-10 diagnosis coding, CPOE lab/imaging ordering, e-prescribing, inpatient admission orders, and safety alert reviews.
3. **Triage & Ward Nurse**: Patient vital intake, automated Early Warning Scoring (NEWS2/EWS), bed status tracking, and bedside electronic Medication Administration Record (eMAR) dose execution.
4. **Laboratory Specialist**: Sample barcoding, LIS analyzer worklist management, specimen range threshold validation, critical lab escalation.
5. **Pharmacist**: E-prescription queue validation, First-Expired First-Out (FEFO) batch pick execution, drug-allergy contraindication checks, stock deduction.
6. **Billing & Cashier**: Charge aggregation, insurance split-billing engine (copay vs covered), multi-modal payment collection (Cash, Card, M-Pesa, Insurance NHIF/SHA), financial clearance gatekeeping.
7. **Store & Procurement Manager**: Drug formulary catalog, multi-batch expiry tracking, cold chain and FEFO parameters.

---

## 2. Sequential Patient Journey & Implemented Modules

1. **Patient Registry & Master Patient Index (EMPI)**:
   - Unique lifelong Medical Record Number (MRN) format: `MRN-YYYY-XXXXXX`.
   - Algorithmic deduplication prevents duplicate registration by National ID.
   - Comprehensive demographic, next of kin, and insurance policy tracking.
2. **Clinical Intake Triage & Early Warning Scoring (NEWS2)**:
   - Captures Systolic/Diastolic BP, Heart Rate, Respiratory Rate, Body Temp, SpO2, Consciousness (AVPU), and Pain Score.
   - Calculates NEWS2 score dynamically:
     - **RED (Score >= 7 or Unresponsive)**: Immediate resuscitation priority.
     - **YELLOW (Score 4 - 6)**: Urgent review.
     - **GREEN (Score 0 - 3)**: Non-urgent standard consultation queue.
3. **Doctor Consultation & Longitudinal EMR**:
   - Structured SOAP clinical charting (Subjective, Objective, Assessment, Plan).
   - Mandatory primary ICD-10 diagnosis coding with optional secondary co-morbidities.
   - Clinical Decision Support System (CDSS) allergy cross-checking.
   - Auto-posts physician consultation fees to the patient's billing ledger.
4. **Diagnostics (LIS & RIS - CPOE)**:
   - Digital test ordering with automated specimen barcode generation.
   - Reference range threshold validation and Pathologist sign-off.
   - Automated critical value escalation alerts to attending doctors.
5. **Pharmacy Operations & FEFO Inventory Engine**:
   - Financial clearance gatekeeping prevents dispensing until invoices are settled or waived.
   - Enforces **First-Expired, First-Out (FEFO)** batch picking to prevent medication expiration and stock shrinkage.
6. **Inpatient Ward Management & Bedside eMAR**:
   - Interactive visual Bed Map color-coded by status (Vacant, Occupied, Cleaning/Sanitizing, Maintenance).
   - Inpatient admission workflow with automated room rate billing.
   - Bedside eMAR dose scheduling and nurse administration sign-offs.
   - Discharge workflow with bed sanitization triggers.
7. **Financial & Revenue Cycle Management (RCM)**:
   - Auto-aggregates charges across consultations, labs, radiology, ward stays, and pharmacy.
   - Split-Billing engine splits invoices into Insurance Covered and Patient Co-pay balances based on insurance policy parameters.
   - Multi-modal payment receipts (Cash, Card, Mobile Money, Insurance).
8. **Emergency Disaster / Mass Casualty Response Mode**:
   - One-click disaster surge override toggle.
   - Anonymous rapid-fire surge MRN generation (`SURGE-YYYY-XXXXXX`).
   - Bypasses billing gatekeeping for immediate clinical care during mass casualty incidents.
9. **Executive BI & HMIS Disease Surveillance (DHIS2)**:
   - Bed Occupancy Rate (BOR) calculation.
   - Department revenue split charts.
   - Morbidity surveillance grouped by ICD-10 for Ministry of Health / DHIS2 indicator 105 auto-export.

---

## 3. Package-Style Architecture (Preventing Monolithic Files)

To enforce clean modularity, maintainability, and domain boundaries, the codebase is decomposed into Python packages rather than massive single files:

```text
hms_core/
├── models/                     # Modular model package
│   ├── __init__.py             # Re-exports all models cleanly
│   ├── user.py                 # CustomUser, DisasterModeState, AuditLog
│   ├── patient.py              # Patient, PatientAllergy
│   ├── triage.py               # TriageSession, AcuityLevel (NEWS2)
│   ├── emr.py                  # ICD10Code, ConsultationNote (SOAP)
│   ├── diagnostics.py          # DiagnosticCatalog, DiagnosticOrder (LIS/RIS)
│   ├── pharmacy.py             # DrugFormulary, DrugBatch, Prescription, Items
│   ├── inpatient.py            # Ward, Bed, InpatientAdmission, BedsideEMAR
│   ├── billing.py              # ChargeItem, Invoice, PaymentReceipt
│   └── alerts.py               # ClinicalSafetyAlert
├── views/                      # Modular view package
│   ├── __init__.py             # Unified view exports
│   ├── auth_views.py           # Login, logout & session switcher
│   ├── dashboard_views.py      # Executive dashboard, BI & disaster toggle
│   ├── patient_views.py        # EMPI registry, 360 chart & surge intake
│   ├── triage_views.py         # Intake vitals & NEWS2 scoring
│   ├── consultation_views.py   # Clinician SOAP charting & ICD-10 coding
│   ├── diagnostics_views.py    # CPOE orders, sample barcodes & LIS sign-off
│   ├── pharmacy_views.py       # E-prescriptions, FEFO dispensing & stock
│   ├── inpatient_views.py      # Visual bed map, eMAR sign-offs & discharge
│   ├── billing_views.py        # Ledger charges, split-billing & cashier
│   └── alert_views.py          # Urgent clinical safety escalations
├── scheduler/                  # APScheduler background cron engine
│   ├── __init__.py
│   ├── cron_jobs.py            # Automated periodic background tasks
│   └── scheduler.py            # BackgroundScheduler daemon configuration
├── services.py                 # Core clinical algorithms & calculation engines
├── forms.py                    # Form definitions
├── admin.py                    # Django admin model registrations
└── tests.py                    # Comprehensive test suite (10 test cases)
```

---

## 4. APScheduler Background Cron Jobs

The enterprise HMS integrates `APScheduler` (`BackgroundScheduler`) to automate critical clinical and financial workflows:

1. **Daily Inpatient Bed Charge Accrual** (`cron_daily_inpatient_bed_charges`):
   - **Trigger**: Midnight cron (`hour=0, minute=0`).
   - Automatically posts accommodation fees to active inpatients, preventing unbilled bed days and revenue loss.
2. **FEFO Medication Expiry Scanner** (`cron_fefo_expiry_scanner`):
   - **Trigger**: Daily at 06:00 AM (`hour=6, minute=0`).
   - Scans batches and generates proactive warnings for medications expiring within 60 days, enforcing First-Expired First-Out dispensing and preventing inventory shrinkage.
3. **Bedside eMAR Overdue Dose Audit** (`cron_overdue_emar_scanner`):
   - **Trigger**: Every 30 minutes (`interval=30m`).
   - Flags delayed inpatient drug administrations when scheduled doses pass by more than 1 hour without nurse sign-off.

### Manual / System Cron Execution:
You can also run all scheduled cron jobs on-demand:
```bash
python3 manage.py run_cron_jobs
```

---

## 5. Pre-Configured Demo Credentials

The project comes pre-seeded with accounts for all roles:

| Role | Username | Password | Full Name | Department / Designation |
| :--- | :--- | :--- | :--- | :--- |
| **Hospital Administrator / CMO** | `admin` | `admin123` | Dr. Eleanor Vance | Directorate / Chief Medical Officer |
| **Physician / Specialist** | `dr.adams` | `doctor123` | Dr. Marcus Adams | Internal Medicine / Senior Consultant |
| **Trauma Surgeon** | `dr.smith` | `doctor123` | Dr. Sophia Smith | Trauma & Emergency / Specialist |
| **Triage & Ward Nurse** | `nurse.sarah` | `nurse123` | Sarah Jenkins | Triage & Outpatient / Head Nurse |
| **Laboratory Specialist** | `tech.alex` | `lab123` | Alexander Rios | Diagnostic Pathology / Senior Tech |
| **Pharmacist** | `pharm.linda` | `pharm123` | Linda Ochieng | Central Pharmacy / Chief Pharmacist |
| **Billing Cashier** | `cashier.david` | `cash123` | David Mwangi | Revenue Cycle / Cashier Officer |

> **Tip:** The login page at `/login/` includes a 1-click credential switcher for rapid role testing.

---

## 4. Running the Development Server

1. Open your terminal:
   ```bash
   cd /Users/user/Desktop/hms_enterprise
   ```
2. Start the Django server:
   ```bash
   python3 manage.py runserver
   ```
3. Open your web browser to:
   ```
   http://127.0.0.1:8000/
   ```
4. Access the Django Admin:
   ```
   http://127.0.0.1:8000/admin/
   ```

---

## 5. Running the Automated Test Suite

To verify all clinical algorithms, safety checks, FEFO logic, and split-billing engines:
```bash
python3 manage.py test hms_core
```
