import datetime
import uuid
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from hms_core.models import (
    CustomUser, Patient, PatientAllergy, TriageSession, ConsultationNote,
    ICD10Code, DiagnosticCatalog, DiagnosticOrder, DrugFormulary,
    DrugBatch, Prescription, PrescriptionItem, Ward, Bed,
    InpatientAdmission, BedsideEMAR, ChargeItem, Invoice,
    PaymentReceipt, ClinicalSafetyAlert, DisasterModeState
)
from hms_core.services import PatientService, BillingService


class Command(BaseCommand):
    help = "Seeds enterprise HMS Roles (Groups linked to Model Permissions), Staff Users, ICD-10, Formulary & Clinical Data"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE(">>> Initializing Enterprise HMS RBAC Groups & Model Permissions..."))

        # Define Group Roles & their specific model permissions
        ROLE_PERMISSIONS = {
            "Hospital Executive / Administrator": [
                # Full system oversight
                'add_customuser', 'change_customuser', 'view_customuser',
                'add_patient', 'change_patient', 'view_patient', 'delete_patient',
                'add_triagesession', 'change_triagesession', 'view_triagesession',
                'add_consultationnote', 'change_consultationnote', 'view_consultationnote',
                'add_diagnosticorder', 'change_diagnosticorder', 'view_diagnosticorder',
                'add_prescription', 'change_prescription', 'view_prescription',
                'add_drugformulary', 'change_drugformulary', 'view_drugformulary',
                'add_drugbatch', 'change_drugbatch', 'view_drugbatch',
                'add_ward', 'change_ward', 'view_ward',
                'add_bed', 'change_bed', 'view_bed',
                'add_inpatientadmission', 'change_inpatientadmission', 'view_inpatientadmission',
                'add_bedsideemar', 'change_bedsideemar', 'view_bedsideemar',
                'add_invoice', 'change_invoice', 'view_invoice',
                'add_paymentreceipt', 'change_paymentreceipt', 'view_paymentreceipt',
                'add_clinicalsafetyalert', 'change_clinicalsafetyalert', 'view_clinicalsafetyalert',
                'add_disastermodestate', 'change_disastermodestate', 'view_disastermodestate',
            ],
            "Physician / Specialist": [
                'view_patient', 'add_patient', 'change_patient',
                'view_patientallergy', 'add_patientallergy',
                'view_triagesession',
                'add_consultationnote', 'change_consultationnote', 'view_consultationnote',
                'add_diagnosticorder', 'view_diagnosticorder',
                'add_prescription', 'view_prescription', 'add_prescriptionitem',
                'view_drugformulary', 'view_drugbatch',
                'view_ward', 'view_bed', 'add_inpatientadmission', 'change_inpatientadmission', 'view_inpatientadmission',
                'view_bedsideemar',
                'view_clinicalsafetyalert', 'change_clinicalsafetyalert',
            ],
            "Triage & Ward Nurse": [
                'view_patient', 'add_patient',
                'add_triagesession', 'change_triagesession', 'view_triagesession',
                'view_consultationnote',
                'view_diagnosticorder',
                'view_prescription',
                'view_ward', 'view_bed', 'change_bed', 'view_inpatientadmission',
                'add_bedsideemar', 'change_bedsideemar', 'view_bedsideemar',
                'view_clinicalsafetyalert', 'change_clinicalsafetyalert',
            ],
            "Laboratory Specialist": [
                'view_patient',
                'view_diagnosticorder', 'change_diagnosticorder',
                'view_diagnosticcatalog',
                'view_clinicalsafetyalert', 'add_clinicalsafetyalert',
            ],
            "Pharmacist": [
                'view_patient',
                'view_prescription', 'change_prescription',
                'view_drugformulary', 'change_drugformulary',
                'view_drugbatch', 'change_drugbatch', 'add_drugbatch',
                'view_clinicalsafetyalert', 'change_clinicalsafetyalert',
            ],
            "Billing & Cashier": [
                'view_patient',
                'view_chargeitem', 'change_chargeitem',
                'view_invoice', 'change_invoice',
                'add_paymentreceipt', 'view_paymentreceipt',
                'view_prescription',  # Needed for checking financial clearance flag
            ],
            "Store & Procurement Manager": [
                'view_drugformulary', 'add_drugformulary', 'change_drugformulary',
                'view_drugbatch', 'add_drugbatch', 'change_drugbatch',
                'view_ward', 'view_bed',
            ],
            "Patient / Portal User": [
                'view_patient',
                'view_consultationnote',
                'view_diagnosticorder',
                'view_prescription',
                'view_invoice',
            ],
        }

        created_groups = {}
        for group_name, perms in ROLE_PERMISSIONS.items():
            grp, _ = Group.objects.get_or_create(name=group_name)
            # Find and assign permissions
            permission_objs = Permission.objects.filter(codename__in=perms)
            grp.permissions.set(permission_objs)
            created_groups[group_name] = grp
            self.stdout.write(f"  [+] Configured Role Group '{group_name}' with {permission_objs.count()} model permissions.")

        # ======================================================================
        # Create Staff Users with Custom Profile Attributes
        # ======================================================================
        self.stdout.write(self.style.NOTICE("\n>>> Provisioning Enterprise Staff Custom Accounts..."))

        users_data = [
            {
                "username": "admin",
                "email": "cmo@enterprise-hospital.org",
                "password": "admin123",
                "first_name": "Dr. Eleanor",
                "last_name": "Vance",
                "employee_id": "EMP-EXEC-001",
                "phone_number": "+254700100200",
                "date_of_birth": datetime.date(1978, 4, 12),
                "gender": "F",
                "national_id": "ID-90812345",
                "department": "Hospital Executive Board",
                "designation": "Chief Medical Officer (CMO)",
                "license_number": "MED-COUNCIL-0012",
                "role_group": "Hospital Executive / Administrator",
                "is_superuser": True,
                "is_staff": True,
            },
            {
                "username": "dr.adams",
                "email": "dr.adams@enterprise-hospital.org",
                "password": "doctor123",
                "first_name": "Marcus",
                "last_name": "Adams",
                "employee_id": "EMP-DOC-102",
                "phone_number": "+254711200300",
                "date_of_birth": datetime.date(1984, 9, 18),
                "gender": "M",
                "national_id": "ID-31245678",
                "department": "Internal Medicine",
                "designation": "Senior Consultant Physician",
                "license_number": "KMPDC-A-4891",
                "role_group": "Physician / Specialist",
                "is_superuser": False,
                "is_staff": True,
            },
            {
                "username": "dr.smith",
                "email": "dr.smith@enterprise-hospital.org",
                "password": "doctor123",
                "first_name": "Sophia",
                "last_name": "Smith",
                "employee_id": "EMP-DOC-105",
                "phone_number": "+254711400500",
                "date_of_birth": datetime.date(1987, 12, 5),
                "gender": "F",
                "national_id": "ID-32981742",
                "department": "Trauma & Emergency Care",
                "designation": "Emergency Medicine Specialist",
                "license_number": "KMPDC-B-9912",
                "role_group": "Physician / Specialist",
                "is_superuser": False,
                "is_staff": True,
            },
            {
                "username": "nurse.sarah",
                "email": "nurse.sarah@enterprise-hospital.org",
                "password": "nurse123",
                "first_name": "Sarah",
                "last_name": "Jenkins",
                "employee_id": "EMP-NURSE-201",
                "phone_number": "+254722300400",
                "date_of_birth": datetime.date(1992, 3, 22),
                "gender": "F",
                "national_id": "ID-35619283",
                "department": "Triage & Outpatient Clinic",
                "designation": "Head Triage Nurse (RN)",
                "license_number": "NCK-RN-77341",
                "role_group": "Triage & Ward Nurse",
                "is_superuser": False,
                "is_staff": True,
            },
            {
                "username": "tech.alex",
                "email": "tech.alex@enterprise-hospital.org",
                "password": "lab123",
                "first_name": "Alexander",
                "last_name": "Rios",
                "employee_id": "EMP-LAB-301",
                "phone_number": "+254733400500",
                "date_of_birth": datetime.date(1990, 8, 14),
                "gender": "M",
                "national_id": "ID-34019281",
                "department": "Diagnostic Pathology & Hematology",
                "designation": "Senior Medical Technologist",
                "license_number": "KMLTTB-TECH-9014",
                "role_group": "Laboratory Specialist",
                "is_superuser": False,
                "is_staff": True,
            },
            {
                "username": "pharm.linda",
                "email": "pharm.linda@enterprise-hospital.org",
                "password": "pharm123",
                "first_name": "Linda",
                "last_name": "Ochieng",
                "employee_id": "EMP-PHARM-401",
                "phone_number": "+254744500600",
                "date_of_birth": datetime.date(1989, 11, 29),
                "gender": "F",
                "national_id": "ID-33109284",
                "department": "Central Pharmacy Operations",
                "designation": "Chief Clinical Pharmacist",
                "license_number": "PPB-RPH-5519",
                "role_group": "Pharmacist",
                "is_superuser": False,
                "is_staff": True,
            },
            {
                "username": "cashier.david",
                "email": "cashier.david@enterprise-hospital.org",
                "password": "cash123",
                "first_name": "David",
                "last_name": "Mwangi",
                "employee_id": "EMP-FIN-501",
                "phone_number": "+254755600700",
                "date_of_birth": datetime.date(1995, 6, 10),
                "gender": "M",
                "national_id": "ID-38910293",
                "department": "Revenue Cycle Management",
                "designation": "Patient Billing & Cashier Officer",
                "license_number": "FIN-CERT-8812",
                "role_group": "Billing & Cashier",
                "is_superuser": False,
                "is_staff": True,
            },
        ]

        for u in users_data:
            role_group_name = u.pop("role_group")
            user, created = CustomUser.objects.get_or_create(
                username=u["username"],
                defaults={
                    "email": u["email"],
                    "first_name": u["first_name"],
                    "last_name": u["last_name"],
                    "employee_id": u["employee_id"],
                    "phone_number": u["phone_number"],
                    "date_of_birth": u["date_of_birth"],
                    "gender": u["gender"],
                    "national_id": u["national_id"],
                    "department": u["department"],
                    "designation": u["designation"],
                    "license_number": u["license_number"],
                    "is_superuser": u["is_superuser"],
                    "is_staff": u["is_staff"],
                }
            )
            user.set_password(u["password"])
            user.save()
            grp = created_groups.get(role_group_name)
            if grp:
                user.groups.add(grp)
            self.stdout.write(f"  [+] User '{user.username}' ({user.full_name}) -> Role Group: '{role_group_name}'")

        # ======================================================================
        # Seed ICD-10 Diagnosis Directory
        # ======================================================================
        self.stdout.write(self.style.NOTICE("\n>>> Populating Standard ICD-10 Medical Diagnosis Directory..."))
        icd_records = [
            ("J18.9", "Pneumonia, unspecified organism", "Respiratory System"),
            ("I10", "Essential (primary) hypertension", "Circulatory System"),
            ("E11.9", "Type 2 diabetes mellitus without complications", "Endocrine & Metabolic"),
            ("B54", "Unspecified malaria", "Infectious & Parasitic"),
            ("A09", "Infectious gastroenteritis and colitis, unspecified", "Digestive System"),
            ("J06.9", "Acute upper respiratory infection, unspecified", "Respiratory System"),
            ("R07.9", "Chest pain, unspecified", "General Symptoms & Signs"),
            ("R50.9", "Fever, unspecified", "General Symptoms & Signs"),
            ("K35.80", "Unspecified acute appendicitis", "Digestive System"),
            ("I21.9", "Acute myocardial infarction, unspecified", "Circulatory System"),
            ("N39.0", "Urinary tract infection, site not specified", "Genitourinary System"),
            ("M54.5", "Low back pain", "Musculoskeletal System"),
        ]
        for code, desc, cat in icd_records:
            ICD10Code.objects.get_or_create(code=code, defaults={"description": desc, "category": cat})
        self.stdout.write(f"  [+] {len(icd_records)} ICD-10 clinical diagnostic codes registered.")

        # ======================================================================
        # Seed Diagnostic Catalog (LIS & RIS)
        # ======================================================================
        self.stdout.write(self.style.NOTICE("\n>>> Populating Diagnostic Services Catalog (LIS & RIS)..."))
        diagnostics = [
            ("Complete Blood Count (CBC)", "LAB-CBC", "LAB", Decimal('35.00'), Decimal('12.0'), Decimal('16.0'), "g/dL (Hb)", "Hb < 7.0 g/dL or > 20.0 g/dL"),
            ("Comprehensive Metabolic Panel (CMP)", "LAB-CMP", "LAB", Decimal('65.00'), Decimal('70.0'), Decimal('100.0'), "mg/dL (Glucose)", "Glucose < 40 or > 400 mg/dL"),
            ("Serum Potassium (Electrolytes)", "LAB-K", "LAB", Decimal('25.00'), Decimal('3.5'), Decimal('5.1'), "mmol/L", "K+ < 2.8 or > 6.2 mmol/L (Cardiac Arrest Risk)"),
            ("Malaria Rapid Diagnostic Test (mRDT)", "LAB-RDT", "LAB", Decimal('15.00'), None, None, "Qualitative", "Positive Falciparum High Parasitemia"),
            ("Urinalysis Routine Examination", "LAB-UA", "LAB", Decimal('20.00'), None, None, "Dipstick", "Heavy Proteinuria / Hematuria"),
            ("Digital Chest X-Ray (PA View)", "RAD-CXR", "RAD", Decimal('75.00'), None, None, "DICOM 2D", "Tension Pneumothorax / Massive Infiltrate"),
            ("Complete Abdominal Ultrasound", "RAD-USG", "RAD", Decimal('90.00'), None, None, "Ultrasonography", "Internal Hemorrhage / Ruptured Appendix"),
        ]
        for name, code, cat, fee, nmin, nmax, uom, alert in diagnostics:
            DiagnosticCatalog.objects.get_or_create(
                code=code,
                defaults={
                    "name": name, "category": cat, "standard_fee": fee,
                    "normal_min": nmin, "normal_max": nmax, "unit_of_measure": uom,
                    "critical_alert_threshold": alert
                }
            )
        self.stdout.write(f"  [+] {len(diagnostics)} Laboratory & Radiology test profiles loaded.")

        # ======================================================================
        # Seed Pharmacy Formulary & FEFO Batches
        # ======================================================================
        self.stdout.write(self.style.NOTICE("\n>>> Populating Drug Formulary & FEFO Inventory Batches..."))
        drugs = [
            ("Augmentin", "Amoxicillin / Clavulanate", "Tablet", "625mg", Decimal('12.50'), True, "Penicillin allergy, Hepatic cholestasis"),
            ("Panadol Extra", "Paracetamol / Acetaminophen", "Tablet", "500mg", Decimal('2.00'), False, "Severe liver impairment"),
            ("Glucophage", "Metformin Hydrochloride", "Tablet", "500mg", Decimal('4.50'), False, "Severe renal failure (eGFR < 30)"),
            ("Coartem", "Artemether / Lumefantrine", "Tablet", "20/120mg", Decimal('18.00'), False, "Severe cardiac arrhythmias"),
            ("Rocephin", "Ceftriaxone Sodium", "Injection (Vial)", "1g IV/IM", Decimal('28.00'), True, "Cephalosporin hypersensitivity, Neonatal calcium"),
            ("Ventolin Evohaler", "Salbutamol Inhaler", "Inhaler", "100mcg/dose", Decimal('15.00'), False, "Tachycardia, Hypokalemia"),
            ("Losec", "Omeprazole", "Capsule", "20mg", Decimal('6.00'), False, "Known proton pump inhibitor allergy"),
            ("Brufen", "Ibuprofen", "Tablet", "400mg", Decimal('3.50'), False, "NSAID allergy, Active peptic ulcer, Renal failure"),
        ]

        today = datetime.date.today()
        for b_name, g_name, form, strength, price, anti, contra in drugs:
            drug, _ = DrugFormulary.objects.get_or_create(
                brand_name=b_name,
                defaults={
                    "generic_name": g_name, "dosage_form": form, "strength": strength,
                    "unit_price": price, "is_antibiotic": anti, "known_contraindications": contra
                }
            )
            # Create two batches: one near-expiry (FEFO priority) and one long-dated batch
            DrugBatch.objects.get_or_create(
                drug=drug, batch_number=f"BTH-{drug.id}-FEFO1",
                defaults={
                    "quantity_available": 150,
                    "expiry_date": today + datetime.timedelta(days=90),  # Expires in 3 months
                }
            )
            DrugBatch.objects.get_or_create(
                drug=drug, batch_number=f"BTH-{drug.id}-FEFO2",
                defaults={
                    "quantity_available": 500,
                    "expiry_date": today + datetime.timedelta(days=480), # Expires in 16 months
                }
            )
        self.stdout.write(f"  [+] {len(drugs)} Formulary pharmaceuticals & FEFO batches initialized.")

        # ======================================================================
        # Seed Wards & Beds
        # ======================================================================
        self.stdout.write(self.style.NOTICE("\n>>> Populating Inpatient Wards & Bed Map..."))
        wards_data = [
            ("St. Luke General Medical Ward", "GENERAL", "1st Floor West", Decimal('120.00'), 8),
            ("Florence Nightingale Surgical Ward", "GENERAL", "2nd Floor East", Decimal('140.00'), 8),
            ("Critical Care & Trauma ICU", "ICU", "3rd Floor North", Decimal('450.00'), 4),
            ("Maternal & Neonatal Wing", "MATERNITY", "1st Floor South", Decimal('180.00'), 6),
            ("Pediatric Care Pavilion", "PEDIATRIC", "Ground Floor East", Decimal('130.00'), 6),
        ]

        for w_name, w_type, floor, rate, bed_count in wards_data:
            ward, _ = Ward.objects.get_or_create(
                name=w_name,
                defaults={"ward_type": w_type, "floor": floor, "daily_rate": rate}
            )
            for i in range(1, bed_count + 1):
                Bed.objects.get_or_create(
                    ward=ward,
                    bed_number=f"BED-{ward.id:02d}-{i:02d}",
                    defaults={"status": "VACANT"}
                )
        self.stdout.write(f"  [+] Inpatient bed map generated across 5 clinical departments.")

        # ======================================================================
        # Seed Representative Clinical Patient Journeys
        # ======================================================================
        self.stdout.write(self.style.NOTICE("\n>>> Seeding Representative Patient Journeys..."))
        dr_adams = CustomUser.objects.get(username="dr.adams")
        nurse_sarah = CustomUser.objects.get(username="nurse.sarah")
        tech_alex = CustomUser.objects.get(username="tech.alex")
        cashier_david = CustomUser.objects.get(username="cashier.david")

        # Create Dedicated Patient Portal User
        patient_john, _ = CustomUser.objects.get_or_create(
            username="patient.john",
            defaults={
                "email": "johndoe@example.com",
                "first_name": "John",
                "last_name": "Doe",
                "phone_number": "+254712345678",
                "date_of_birth": datetime.date(1972, 8, 14),
                "gender": "M",
                "national_id": "NAT-10029381",
                "department": "Patient Portal",
                "designation": "Outpatient / Inpatient",
                "is_staff": False,
                "is_superuser": False,
            }
        )
        patient_john.set_password("patient123")
        patient_john.save()
        patient_group = created_groups.get("Patient / Portal User")
        if patient_group:
            patient_john.groups.add(patient_group)

        # Patient 1: John Doe (Severe respiratory symptoms -> RED acuity -> ICU Admission)
        p1, _ = Patient.objects.get_or_create(
            national_id="NAT-10029381",
            defaults={
                "user": patient_john,
                "mrn": PatientService.generate_mrn(),
                "first_name": "John",
                "last_name": "Doe",
                "dob": datetime.date(1972, 8, 14),
                "gender": "M",
                "phone": "+254712345678",
                "email": "johndoe@example.com",
                "address": "42 Riverside Drive, Nairobi",
                "blood_group": "O+",
                "emergency_contact_name": "Mary Doe",
                "emergency_contact_phone": "+254712999888",
                "emergency_contact_relation": "Spouse",
                "insurance_provider": "National Hospital Insurance (NHIF/SHA)",
                "insurance_policy_number": "NHIF-9918237",
                "insurance_scheme": "Civil Service Comprehensive",
                "copay_percentage": Decimal('10.00'),
            }
        )
        if not p1.user:
            p1.user = patient_john
            p1.save(update_fields=['user'])
        # Log allergy to Penicillin
        PatientAllergy.objects.create(
            patient=p1,
            allergen="Penicillin",
            reaction="Severe Anaphylaxis / Bronchospasm",
            severity="SEVERE"
        )

        # Triage Session (NEWS2 high risk)
        triage1 = TriageSession.objects.create(
            patient=p1,
            triaged_by=nurse_sarah,
            chief_complaint="Severe shortness of breath, high fever, productive cough with rust-colored sputum for 4 days.",
            systolic_bp=95,
            diastolic_bp=60,
            heart_rate=122,
            respiratory_rate=28,
            temperature=Decimal('39.4'),
            oxygen_saturation=88,
            consciousness_level="ALERT",
            pain_score=7,
            status="ADMITTED"
        )
        # Clinical Consultation
        icd_pneumonia = ICD10Code.objects.get(code="J18.9")
        consult1 = ConsultationNote.objects.create(
            patient=p1,
            doctor=dr_adams,
            triage=triage1,
            subjective="54yo male presents with acute hypoxic respiratory distress and productive cough. Documented allergy to Penicillin.",
            objective="Tachypneic, bilateral coarse crackles in right lower lobe. SpO2 88% on room air.",
            assessment="Severe Community-Acquired Lobar Pneumonia with Type 1 Hypoxemic Respiratory Failure.",
            plan="Initiate high-flow supplemental oxygen. Urgent ICU admission. Order STAT CBC, CXR, and IV Ceftriaxone (cross-check allergy).",
            primary_icd10=icd_pneumonia,
            follow_up_date=today + datetime.timedelta(days=7),
            is_finalized=True
        )
        BillingService.post_charge(p1, 'CONSULTATION', "Emergency Specialist Consultation - Dr. Adams", Decimal('80.00'))

        # LIS CBC Order
        cbc_cat = DiagnosticCatalog.objects.get(code="LAB-CBC")
        lab1 = DiagnosticOrder.objects.create(
            order_number=f"ORD-{today.year}-{uuid.uuid4().hex[:6].upper()}",
            patient=p1,
            consultation=consult1,
            service=cbc_cat,
            ordered_by=dr_adams,
            clinical_indication="Severe pneumonia / Rule out leukocytosis",
            sample_barcode="BAR-CBC-9912",
            status="VERIFIED",
            result_value="WBC: 18.5 x10^9/L (Leukocytosis), Hb: 13.2 g/dL",
            result_interpretation="Marked neutrophilic leukocytosis confirming acute severe bacterial infection.",
            is_critical_value=False,
            verified_by=tech_alex,
            verified_at=timezone.now()
        )
        BillingService.post_charge(p1, 'LABORATORY', "Complete Blood Count (CBC)", cbc_cat.standard_fee)

        # Inpatient Bed Admission (ICU)
        icu_bed = Bed.objects.filter(ward__ward_type="ICU", status="VACANT").first()
        if icu_bed:
            icu_bed.status = "OCCUPIED"
            icu_bed.save()
            adm1 = InpatientAdmission.objects.create(
                admission_number=f"ADM-{today.year}-{uuid.uuid4().hex[:6].upper()}",
                patient=p1,
                bed=icu_bed,
                admitted_by=dr_adams,
                admission_reason="Severe hypoxemic pneumonia requiring continuous BiPAP and vitals telemetry in ICU.",
                status="ADMITTED"
            )
            BillingService.post_charge(p1, 'BED_STAY', f"ICU Day 1 High Acuity Care ({icu_bed.bed_number})", icu_bed.ward.daily_rate)

            # Schedule eMAR dose
            BedsideEMAR.objects.create(
                admission=adm1,
                medication_name="Ceftriaxone Sodium IV",
                dosage="1g IV every 12 hours",
                route="Intravenous (IV)",
                scheduled_time=timezone.now() + datetime.timedelta(hours=2),
                status="SCHEDULED",
                nurse_notes="Verified negative penicillin skin flare test before infusion."
            )

        # Generate & settle invoice partially
        inv1 = BillingService.generate_or_update_patient_invoice(p1)
        if inv1:
            BillingService.process_payment(
                invoice=inv1,
                amount_paid=inv1.patient_payable,
                payment_method="INSURANCE_CLAIM",
                cashier=cashier_david,
                reference_code="NHIF-CLAIM-AUTH-77192"
            )

        # Patient 2: Jane Wanjiru (Outpatient Hypertension & Diabetes follow-up)
        p2 = Patient.objects.create(
            mrn=PatientService.generate_mrn(),
            first_name="Jane",
            last_name="Wanjiru",
            dob=datetime.date(1982, 1, 25),
            gender="F",
            national_id="NAT-20918274",
            phone="+254722111222",
            email="jane.wanjiru@example.com",
            address="Kilimani Court, Nairobi",
            blood_group="B+",
            insurance_provider="Jubilee Insurance Health",
            insurance_policy_number="JUB-MED-8812",
            insurance_scheme="Corporate Gold",
            copay_percentage=Decimal('20.00')
        )
        triage2 = TriageSession.objects.create(
            patient=p2,
            triaged_by=nurse_sarah,
            chief_complaint="Routine 3-month review for essential hypertension and glycemic management.",
            systolic_bp=138,
            diastolic_bp=86,
            heart_rate=76,
            respiratory_rate=16,
            temperature=Decimal('36.7'),
            oxygen_saturation=99,
            consciousness_level="ALERT",
            pain_score=0,
            status="IN_CONSULTATION"
        )
        icd_htn = ICD10Code.objects.get(code="I10")
        consult2 = ConsultationNote.objects.create(
            patient=p2,
            doctor=dr_adams,
            triage=triage2,
            subjective="Patient reports good compliance with lifestyle modifications. No headaches, dizziness, or peripheral edema.",
            objective="Blood pressure well controlled at 138/86 mmHg. Cardiovascular exam normal.",
            assessment="Essential Hypertension, stable control. Type 2 Diabetes Mellitus under maintenance.",
            plan="Refill Metformin and monitor fasting blood sugar twice weekly.",
            primary_icd10=icd_htn,
            follow_up_date=today + datetime.timedelta(days=90),
            is_finalized=True
        )
        BillingService.post_charge(p2, 'CONSULTATION', "Outpatient Medical Follow-Up - Dr. Adams", Decimal('80.00'))

        # Pharmacy e-Prescription
        rx_metformin = DrugFormulary.objects.get(brand_name="Glucophage")
        rx2 = Prescription.objects.create(
            prescription_number=f"RX-{today.year}-{uuid.uuid4().hex[:6].upper()}",
            patient=p2,
            consultation=consult2,
            doctor=dr_adams,
            status="CLEARED",
            clinical_instructions="Take 1 tablet with meals twice daily."
        )
        PrescriptionItem.objects.create(
            prescription=rx2,
            drug=rx_metformin,
            dosage="500mg PO BID with meals",
            duration_days=30,
            quantity_prescribed=60
        )
        BillingService.post_charge(p2, 'PHARMACY', "Pharmacy: Glucophage 500mg x 60", rx_metformin.unit_price, 60)
        inv2 = BillingService.generate_or_update_patient_invoice(p2)
        if inv2:
            BillingService.process_payment(
                invoice=inv2,
                amount_paid=inv2.patient_payable,
                payment_method="MOBILE_MONEY",
                cashier=cashier_david,
                reference_code="MPESA-QGH88219"
            )

        # Patient 3: Triaged patient currently in waiting queue (Yellow Acuity)
        p3 = Patient.objects.create(
            mrn=PatientService.generate_mrn(),
            first_name="Ahmed",
            last_name="Hassan",
            dob=datetime.date(1996, 6, 12),
            gender="M",
            national_id="NAT-44910283",
            phone="+254733999111",
            address="Eastleigh Section 3, Nairobi",
            blood_group="A+",
            insurance_provider="Self-Pay / Cash",
            copay_percentage=Decimal('0.00')
        )
        TriageSession.objects.create(
            patient=p3,
            triaged_by=nurse_sarah,
            chief_complaint="Severe right lower quadrant abdominal pain, nausea, and low-grade fever for 12 hours.",
            systolic_bp=128,
            diastolic_bp=82,
            heart_rate=102,
            respiratory_rate=20,
            temperature=Decimal('38.2'),
            oxygen_saturation=97,
            consciousness_level="ALERT",
            pain_score=8,
            status="WAITING"
        )

        # Initialize Disaster Mode Singleton
        DisasterModeState.get_state()

        self.stdout.write(self.style.SUCCESS("\n========================================================"))
        self.stdout.write(self.style.SUCCESS(" Enterprise HMS RBAC, Roles, Staff & Seed Data Completed!"))
        self.stdout.write(self.style.SUCCESS(" Default Admin Login:  username='admin'  |  password='admin123'"))
        self.stdout.write(self.style.SUCCESS(" Doctor Login:         username='dr.adams' | password='doctor123'"))
        self.stdout.write(self.style.SUCCESS(" Nurse Login:          username='nurse.sarah' | password='nurse123'"))
        self.stdout.write(self.style.SUCCESS(" Pharmacist Login:     username='pharm.linda' | password='pharm123'"))
        self.stdout.write(self.style.SUCCESS(" Lab Tech Login:       username='tech.alex' | password='lab123'"))
        self.stdout.write(self.style.SUCCESS(" Cashier Login:        username='cashier.david' | password='cash123'"))
        self.stdout.write(self.style.SUCCESS("========================================================\n"))
