import datetime
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import Group, Permission
from hms_core.models import (
    CustomUser, Patient, PatientAllergy, TriageSession, ConsultationNote,
    ICD10Code, DiagnosticCatalog, DiagnosticOrder, DrugFormulary,
    DrugBatch, Prescription, PrescriptionItem, Ward, Bed,
    InpatientAdmission, BedsideEMAR, ChargeItem, Invoice,
    PaymentReceipt, ClinicalSafetyAlert, DisasterModeState
)
from hms_core.services import (
    PatientService, ClinicalSafetyService, BillingService,
    PharmacyFEFOService, InpatientService
)


class EnterpriseHMSTestCase(TestCase):
    def setUp(self):
        # 1. Create Role Groups
        self.doc_group = Group.objects.create(name="Physician / Specialist")
        self.nurse_group = Group.objects.create(name="Triage & Ward Nurse")

        # 2. Create Custom Users
        self.doctor = CustomUser.objects.create_user(
            username="test.doctor",
            password="testpassword",
            first_name="Gregory",
            last_name="House",
            employee_id="DOC-999",
            phone_number="+254700999888",
            date_of_birth=datetime.date(1975, 5, 11),
            gender="M",
            national_id="NAT-DOC-7721",
            department="Diagnostic Medicine",
            designation="Chief of Diagnostic Medicine",
            license_number="KMPDC-88124"
        )
        self.doctor.groups.add(self.doc_group)

        self.nurse = CustomUser.objects.create_user(
            username="test.nurse",
            password="testpassword",
            first_name="Florence",
            last_name="Nightingale",
            employee_id="NUR-101",
            phone_number="+254722888777",
            date_of_birth=datetime.date(1990, 3, 12),
            gender="F",
            department="Triage & Emergency",
            designation="Lead Triage Sister",
            license_number="NCK-6612"
        )
        self.nurse.groups.add(self.nurse_group)

        # 3. Create Master Data
        self.icd_pneumonia = ICD10Code.objects.create(
            code="J18.9", description="Pneumonia, unspecified organism", category="Respiratory"
        )
        self.drug_augmentin = DrugFormulary.objects.create(
            brand_name="Augmentin", generic_name="Amoxicillin/Clavulanate",
            strength="625mg", dosage_form="Tablet", unit_price=Decimal('10.00'),
            is_antibiotic=True, known_contraindications="Penicillin allergy"
        )
        self.batch1 = DrugBatch.objects.create(
            drug=self.drug_augmentin, batch_number="B1",
            quantity_available=100,
            expiry_date=datetime.date.today() + datetime.timedelta(days=60)
        )
        self.ward = Ward.objects.create(
            name="General Ward", ward_type="GENERAL", daily_rate=Decimal('100.00')
        )
        self.bed = Bed.objects.create(
            ward=self.ward, bed_number="BED-01", status="VACANT"
        )

        self.client = Client()

    def test_custom_user_attributes_and_roles(self):
        self.assertEqual(self.doctor.phone_number, "+254700999888")
        self.assertEqual(self.doctor.date_of_birth, datetime.date(1975, 5, 11))
        self.assertEqual(self.doctor.license_number, "KMPDC-88124")
        self.assertEqual(self.doctor.full_name, "Gregory House")
        self.assertTrue(self.doctor.is_physician)
        self.assertFalse(self.doctor.is_nurse)

    def test_patient_registration_and_deduplication(self):
        data = {
            'first_name': 'Alice',
            'last_name': 'Smith',
            'phone': '+254712000111',
            'national_id': 'NAT-ID-12345',
            'gender': 'F',
            'dob': datetime.date(1995, 6, 20),
            'insurance_provider': 'NHIF / SHA',
            'copay_percentage': 10
        }
        patient = PatientService.register_patient(data, user=self.nurse)
        self.assertTrue(patient.mrn.startswith("MRN-"))
        self.assertEqual(patient.full_name, "Alice Smith")

        # Attempt duplicate registration with same national ID
        with self.assertRaises(ValueError):
            PatientService.register_patient(data, user=self.nurse)

    def test_triage_news2_calculation(self):
        patient = Patient.objects.create(
            mrn="MRN-TEST-001", first_name="Bob", last_name="Ross", phone="0711111111"
        )
        # Normal vitals -> GREEN acuity
        triage_normal = TriageSession.objects.create(
            patient=patient, triaged_by=self.nurse, chief_complaint="Mild headache",
            systolic_bp=120, diastolic_bp=80, heart_rate=72, respiratory_rate=16,
            temperature=Decimal('36.8'), oxygen_saturation=98, consciousness_level='ALERT'
        )
        self.assertEqual(triage_normal.acuity, 'GREEN')
        self.assertEqual(triage_normal.news2_score, 0)

        # Deteriorated vitals -> RED acuity
        triage_crit = TriageSession.objects.create(
            patient=patient, triaged_by=self.nurse, chief_complaint="Severe hypoxia and hypotension",
            systolic_bp=85, diastolic_bp=50, heart_rate=135, respiratory_rate=29,
            temperature=Decimal('39.5'), oxygen_saturation=86, consciousness_level='VOICE'
        )
        self.assertEqual(triage_crit.acuity, 'RED')
        self.assertGreaterEqual(triage_crit.news2_score, 7)

    def test_allergy_contraindication_and_prescribing(self):
        patient = Patient.objects.create(
            mrn="MRN-TEST-002", first_name="Charlie", last_name="Brown", phone="0722222222"
        )
        # Document Penicillin allergy
        PatientAllergy.objects.create(
            patient=patient, allergen="Penicillin", severity="SEVERE"
        )

        # Safety engine checks drug
        alert = ClinicalSafetyService.check_drug_allergies(patient, self.drug_augmentin)
        self.assertIsNotNone(alert)
        self.assertEqual(alert.alert_type, 'ALLERGY_CONFLICT')

    def test_fefo_pharmacy_dispensing(self):
        patient = Patient.objects.create(
            mrn="MRN-TEST-003", first_name="Diana", last_name="Prince", phone="0733333333"
        )
        rx = Prescription.objects.create(
            prescription_number="RX-TEST-01", patient=patient, doctor=self.doctor, status="CLEARED"
        )
        item = PrescriptionItem.objects.create(
            prescription=rx, drug=self.drug_augmentin, quantity_prescribed=20
        )

        initial_stock = self.batch1.quantity_available
        allocated_batch = PharmacyFEFOService.dispense_prescription_item(item, user=self.doctor)

        self.assertEqual(allocated_batch.batch_number, "B1")
        self.batch1.refresh_from_db()
        self.assertEqual(self.batch1.quantity_available, initial_stock - 20)
        self.assertTrue(item.is_dispensed)

    def test_inpatient_admission_and_bed_turnaround(self):
        patient = Patient.objects.create(
            mrn="MRN-TEST-004", first_name="Edward", last_name="Elric", phone="0744444444"
        )
        admission = InpatientService.admit_patient(patient, self.bed, "Post-op observation", user=self.doctor)
        self.bed.refresh_from_db()
        self.assertEqual(self.bed.status, 'OCCUPIED')

        # Discharge
        InpatientService.discharge_patient(admission, "Fully recovered and stable", user=self.doctor)
        self.bed.refresh_from_db()
        self.assertEqual(self.bed.status, 'CLEANING')

    def test_split_billing_and_payment_gatekeeping(self):
        patient = Patient.objects.create(
            mrn="MRN-TEST-005", first_name="Fiona", last_name="Gallagher", phone="0755555555",
            insurance_provider="Corporate Health", copay_percentage=Decimal('20.00')
        )
        BillingService.post_charge(patient, 'CONSULTATION', "Specialist Consult", Decimal('100.00'))
        invoice = BillingService.generate_or_update_patient_invoice(patient)

        self.assertEqual(invoice.total_amount, Decimal('100.00'))
        self.assertEqual(invoice.insurance_covered, Decimal('80.00'))
        self.assertEqual(invoice.patient_payable, Decimal('20.00'))

        # Pay copay balance
        receipt = BillingService.process_payment(invoice, Decimal('20.00'), 'CASH', cashier=self.doctor)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, 'PAID')

    def test_disaster_mode_surge_override(self):
        state = DisasterModeState.get_state()
        state.is_active = True
        state.save()

        # Rapid surge patient
        patient = PatientService.register_patient({}, user=self.doctor, is_surge=True)
        self.assertTrue(patient.mrn.startswith("SURGE-"))
        self.assertTrue(patient.is_emergency_surge)

    def test_view_rendering_and_dashboard(self):
        """Test authenticated view rendering for dashboard and patient list"""
        self.client.force_login(self.doctor)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Prioritized Clinical Consultation Queue")

        response_patients = self.client.get("/patients/")
        self.assertEqual(response_patients.status_code, 200)
        self.assertContains(response_patients, "Enterprise Master Patient Index")

    def test_apscheduler_cron_jobs(self):
        """Test APScheduler background cron functions execute properly"""
        from hms_core.scheduler.cron_jobs import (
            cron_daily_inpatient_bed_charges,
            cron_fefo_expiry_scanner,
            cron_overdue_emar_scanner
        )
        # 1. Test Bed charge accrual
        patient = Patient.objects.create(
            mrn="MRN-TEST-CRON", first_name="Cron", last_name="Patient", phone="0700000000"
        )
        InpatientService.admit_patient(patient, self.bed, "Observation", user=self.doctor)
        accrued_count = cron_daily_inpatient_bed_charges()
        self.assertGreaterEqual(accrued_count, 1)

        # 2. Test FEFO expiry scanner
        near_expiry_count = cron_fefo_expiry_scanner()
        self.assertGreaterEqual(near_expiry_count, 1)

        # 3. Test overdue eMAR scanner
        overdue_count = cron_overdue_emar_scanner()
        self.assertIsInstance(overdue_count, int)

    def test_signal_auto_creates_patient_for_every_user(self):
        """Test Django post_save signal automatically provisions a Patient profile for any newly created user"""
        new_staff = CustomUser.objects.create_user(
            username="surgeon.jack",
            password="password123",
            first_name="Jack",
            last_name="Shephard",
            phone_number="+254711999000",
            department="Spinal Surgery"
        )
        self.assertTrue(hasattr(new_staff, 'patient_record'))
        self.assertIsNotNone(new_staff.patient_record)
        self.assertTrue(new_staff.patient_record.mrn.startswith("MRN-"))
        self.assertEqual(new_staff.patient_record.first_name, "Jack")

    def test_patient_user_data_isolation(self):
        """Test patients can only access their personal dashboard and cannot view other patients' records"""
        patient_user = CustomUser.objects.create_user(
            username="patient.alice",
            password="password123",
            first_name="Alice",
            last_name="Wonderland",
            phone_number="+254700111222"
        )
        # Login as patient
        self.client.force_login(patient_user)

        # Accessing dashboard should show personal health record
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "My Personal Health Record")

        # Attempting to access another patient's medical details should redirect
        other_patient = Patient.objects.create(
            mrn="MRN-CONFIDENTIAL-001",
            first_name="Secret",
            last_name="Patient",
            phone="0711111111"
        )
        forbidden_resp = self.client.get(f"/patients/{other_patient.mrn}/")
        self.assertEqual(forbidden_resp.status_code, 302)

    def test_admin_staff_privilege_upgrade(self):
        """Test administrator can update staff profile and upgrade role group"""
        admin_group, _ = Group.objects.get_or_create(name="Hospital Executive / Administrator")
        admin_user = CustomUser.objects.create_user(
            username="exec.admin",
            password="password123",
            first_name="Director",
            last_name="Director",
            is_staff=True,
            is_superuser=True
        )
        admin_user.groups.add(admin_group)

        trainee = CustomUser.objects.create_user(
            username="intern.bob",
            password="password123",
            first_name="Bob",
            last_name="Kelso"
        )
        self.client.force_login(admin_user)

        # Edit/Upgrade role
        response = self.client.post(f"/admin-portal/users/{trainee.id}/edit/", {
            'first_name': 'Robert',
            'last_name': 'Kelso',
            'email': 'bob.kelso@sacredheart.org',
            'phone_number': '+254711888999',
            'department': 'Cardiology Specialist Wing',
            'designation': 'Attending Cardiologist',
            'employee_id': 'EMP-CARDIO-09',
            'license_number': 'KMPDC-DOC-900',
            'role_group': self.doc_group.id,
            'is_staff_active': True,
            'is_staff': True,
        })
        self.assertEqual(response.status_code, 302)
        trainee.refresh_from_db()
        self.assertTrue(trainee.is_physician)
        self.assertEqual(trainee.designation, "Attending Cardiologist")

    def test_universal_patient_signal_and_isolation(self):
        """Test that CustomUser creation triggers signal to auto-create Patient and restricts pure patient access"""
        new_user = CustomUser.objects.create_user(
            username="alice.patient",
            password="password123",
            first_name="Alice",
            last_name="Wonderland",
            phone_number="0712345678",
            national_id="NAT-ALICE-123",
            gender="FEMALE"
        )
        # Verify signal created Patient profile in Master Patient Index
        self.assertTrue(hasattr(new_user, 'patient_record'))
        patient_rec = new_user.patient_record
        self.assertIsNotNone(patient_rec)
        self.assertTrue(patient_rec.mrn.startswith("MRN-"))
        self.assertEqual(patient_rec.first_name, "Alice")
        self.assertEqual(patient_rec.phone, "0712345678")
        self.assertTrue(new_user.is_patient)
        self.assertFalse(new_user.is_staff_member)

        # Pure patient logs in and tries to access general patient directory
        self.client.force_login(new_user)
        resp = self.client.get("/patients/")
        # Should redirect to their own patient profile
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, f"/patients/{patient_rec.mrn}/")

        # Patient views their personal dashboard
        dash_resp = self.client.get("/")
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "Verified Patient Portal Session")
        self.assertContains(dash_resp, patient_rec.mrn)

    def test_comprehensive_crud_and_custom_actions(self):
        """Test complete CRUD workflows: Patient edit, direct consult, order cancel, formulary/batch inflow, ward/bed transfer, manual charge, and staff onboarding"""
        from hms_core.models import (
            DrugFormulary, DrugBatch, Ward, Bed, InpatientAdmission,
            DiagnosticCatalog, DiagnosticOrder, Prescription, Invoice, ChargeItem
        )

        admin_group, _ = Group.objects.get_or_create(name="Hospital Executive / Administrator")
        admin = CustomUser.objects.create_user(
            username="super.director", password="password123", is_superuser=True, is_staff=True
        )
        admin.groups.add(admin_group)
        self.client.force_login(admin)

        # 1. Patient Edit
        patient = Patient.objects.create(
            mrn="MRN-TEST-CRUD-01", first_name="Arthur", last_name="Dent",
            phone="0711223344", insurance_provider="Self-Pay / Cash", copay_percentage=Decimal('100.00')
        )
        edit_resp = self.client.post(f"/patients/{patient.mrn}/edit/", {
            'first_name': 'Arthur Updated',
            'last_name': 'Dent',
            'gender': 'M',
            'phone': '0799887766',
            'blood_group': 'O+',
            'insurance_provider': 'NHIF / SHA Comprehensive',
            'copay_percentage': 10
        })
        self.assertEqual(edit_resp.status_code, 302)
        patient.refresh_from_db()
        self.assertEqual(patient.first_name, "Arthur Updated")
        self.assertEqual(patient.phone, "0799887766")
        self.assertEqual(patient.insurance_provider, "NHIF / SHA Comprehensive")

        # 2. Direct Consultation without triage
        direct_resp = self.client.post(f"/consultations/direct/{patient.mrn}/", {
            'subjective': 'Acute chest discomfort',
            'objective': 'BP 130/85, HR 78',
            'assessment': 'Non-cardiac chest discomfort',
            'plan': 'Rest and analgesics',
            'primary_icd10': self.icd_pneumonia.id
        })
        self.assertEqual(direct_resp.status_code, 302)
        self.assertEqual(patient.consultations.count(), 1)
        consult = patient.consultations.first()
        self.assertEqual(consult.primary_icd10, self.icd_pneumonia)

        # 3. Diagnostic Catalog & Cancel Order
        cat_resp = self.client.post("/diagnostics/catalog/", {
            'name': 'Serum Creatinine',
            'code': 'LAB-CREAT-01',
            'category': 'LAB',
            'standard_fee': '35.00',
            'normal_min': '0.70',
            'normal_max': '1.30',
            'unit_of_measure': 'mg/dL'
        })
        self.assertEqual(cat_resp.status_code, 302)
        self.assertTrue(DiagnosticCatalog.objects.filter(code='LAB-CREAT-01').exists())
        creat_cat = DiagnosticCatalog.objects.get(code='LAB-CREAT-01')

        diag_order = DiagnosticOrder.objects.create(
            order_number="ORD-TEST-CANCEL",
            patient=patient,
            service=creat_cat,
            status='PENDING_SAMPLE'
        )
        cancel_diag = self.client.get(f"/diagnostics/cancel/{diag_order.id}/")
        self.assertEqual(cancel_diag.status_code, 302)
        diag_order.refresh_from_db()
        self.assertEqual(diag_order.status, 'CANCELLED')

        # 4. Drug Formulary & FEFO Batch Inflow
        drug_resp = self.client.post("/pharmacy/inventory/drug/add/", {
            'brand_name': 'Paracetamol Extra',
            'generic_name': 'Acetaminophen',
            'dosage_form': 'Tablet',
            'strength': '500mg',
            'unit_price': '1.50',
            'is_antibiotic': False
        })
        self.assertEqual(drug_resp.status_code, 302)
        para = DrugFormulary.objects.get(brand_name='Paracetamol Extra')

        batch_resp = self.client.post("/pharmacy/inventory/batch/add/", {
            'drug': para.id,
            'batch_number': 'PARA-B01',
            'quantity_available': 500,
            'expiry_date': '2028-12-31'
        })
        self.assertEqual(batch_resp.status_code, 302)
        self.assertEqual(para.batches.count(), 1)

        # 5. Ward Creation, Bed Creation & Bed Transfer
        ward_resp = self.client.post("/wards/add/", {
            'name': 'High Dependency Unit (HDU)',
            'ward_type': 'ICU',
            'floor': '3rd Floor',
            'daily_rate': '300.00'
        })
        self.assertEqual(ward_resp.status_code, 302)
        hdu = Ward.objects.get(name='High Dependency Unit (HDU)')

        bed_resp = self.client.post("/wards/bed/add/", {
            'ward': hdu.id,
            'bed_number': 'HDU-01',
            'status': 'VACANT'
        })
        self.assertEqual(bed_resp.status_code, 302)
        hdu_bed = Bed.objects.get(bed_number='HDU-01')

        # Admit patient to initial bed
        InpatientService.admit_patient(patient, self.bed, "Observation", user=admin)
        admission = InpatientAdmission.objects.get(patient=patient, status='ADMITTED')
        # Transfer to HDU bed
        transfer_resp = self.client.post(f"/wards/transfer/{admission.id}/", {
            'new_bed': hdu_bed.id,
            'transfer_reason': 'Escalation to HDU'
        })
        self.assertEqual(transfer_resp.status_code, 302)
        admission.refresh_from_db()
        self.assertEqual(admission.bed, hdu_bed)
        hdu_bed.refresh_from_db()
        self.assertEqual(hdu_bed.status, 'OCCUPIED')
        self.bed.refresh_from_db()
        self.assertEqual(self.bed.status, 'CLEANING')

        # 6. Manual Charge Posting & Invoice Void
        charge_resp = self.client.post(f"/billing/charge/add/{patient.mrn}/", {
            'module': 'PROCEDURE',
            'description': 'Bedside Wound Dressing Sterile Tray',
            'unit_price': '45.00',
            'quantity': 1
        })
        self.assertEqual(charge_resp.status_code, 302)
        self.assertTrue(ChargeItem.objects.filter(patient=patient, description__icontains='Wound Dressing').exists())

        # Generate invoice and test void
        gen_inv = self.client.get(f"/billing/generate/{patient.mrn}/")
        self.assertEqual(gen_inv.status_code, 302)
        inv = Invoice.objects.filter(patient=patient, status='PENDING').first()
        self.assertIsNotNone(inv)
        void_resp = self.client.get(f"/billing/invoice/{inv.id}/void/")
        self.assertEqual(void_resp.status_code, 302)
        self.assertFalse(Invoice.objects.filter(id=inv.id).exists())

        # 7. Staff User Creation & Toggle Active
        staff_create_resp = self.client.post("/admin-portal/users/create/", {
            'username': 'nurse.carol',
            'password': 'password123',
            'first_name': 'Carol',
            'last_name': 'Hathaway',
            'email': 'carol@hospital.org',
            'phone_number': '0722334455',
            'department': 'Emergency / Trauma',
            'designation': 'Triage Nurse Specialist',
            'employee_id': 'EMP-NURSE-88',
            'role_group': self.nurse_group.id,
            'is_staff': True
        })
        self.assertEqual(staff_create_resp.status_code, 302)
        carol = CustomUser.objects.get(username='nurse.carol')
        self.assertTrue(carol.is_nurse)

        # Toggle Active
        toggle_resp = self.client.get(f"/admin-portal/users/{carol.id}/toggle-active/")
        self.assertEqual(toggle_resp.status_code, 302)
        carol.refresh_from_db()
        self.assertFalse(carol.is_staff_active)

        # 8. Patient Delete
        del_resp = self.client.post(f"/patients/{patient.mrn}/delete/")
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(Patient.objects.filter(mrn=patient.mrn).exists())





