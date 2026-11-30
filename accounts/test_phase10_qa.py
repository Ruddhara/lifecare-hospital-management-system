from datetime import date, timedelta, time
from decimal import Decimal
import json

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.db.models import F

from accounts.models import CustomUser
from doctors.models import Doctor
from patients.models import Patient
from appointments.models import Appointment, Prescription, PrescriptionItem
from pharmacy.models import Medicine
from billing.models import Bill, Payment


class Phase10SystemQATestCase(TestCase):
    """
    Phase 10: Complete System Quality Assurance and End-to-End Workflow Verification.
    Validates cross-role authorization, appointment lifecycle, prescription issuance,
    pharmacy stock consistency, billing settlement, and reports data integrity.
    """

    def setUp(self):
        self.client = Client()
        self.today = timezone.now().date()
        self.tomorrow = self.today + timedelta(days=1)
        self.yesterday = self.today - timedelta(days=1)
        self.future_expiry = self.today + timedelta(days=365)
        self.past_expiry = self.today - timedelta(days=30)

        # 1. Admin User
        self.admin_user = CustomUser.objects.create_superuser(
            username='qa_admin',
            email='qa_admin@lifecare.test',
            password='AdminPassword@123',
            role='ADMIN'
        )

        # 2. Doctor 1 (Dr. Sharma - Cardiology)
        self.doc_user1 = CustomUser.objects.create_user(
            username='qa_doctor_sharma',
            email='sharma@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR',
            first_name='Anil',
            last_name='Sharma'
        )
        self.doctor1 = Doctor.objects.create(
            user=self.doc_user1,
            doctor_id='DOC-QA-001',
            specialization='Cardiologist',
            qualification='MBBS, MD (Cardiology)',
            experience=12,
            consultation_fee=Decimal('600.00'),
            department='Cardiology',
            phone_number='9876543210',
            availability_status=True
        )

        # 3. Doctor 2 (Dr. Verma - General Medicine, Unavailable)
        self.doc_user2 = CustomUser.objects.create_user(
            username='qa_doctor_verma',
            email='verma@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR',
            first_name='Sunita',
            last_name='Verma'
        )
        self.doctor2 = Doctor.objects.create(
            user=self.doc_user2,
            doctor_id='DOC-QA-002',
            specialization='General Physician',
            qualification='MBBS',
            experience=6,
            consultation_fee=Decimal('400.00'),
            department='General Medicine',
            phone_number='9876543211',
            availability_status=False
        )

        # 4. Patient 1 (Ruddhara)
        self.patient_user1 = CustomUser.objects.create_user(
            username='ruddhara_qa',
            email='ruddhara@lifecare.test',
            password='PatientPassword@123',
            role='PATIENT',
            first_name='Ruddhara',
            last_name='Verma'
        )
        self.patient1 = Patient.objects.create(
            user=self.patient_user1,
            patient_id='PAT-QA-001',
            date_of_birth=date(1992, 4, 15),
            gender='MALE',
            blood_group='O+',
            phone_number='9123456780',
            emergency_contact='9123456789',
            address='123 Marine Drive, South Block'
        )

        # 5. Patient 2 (Pooja - for Isolation Tests)
        self.patient_user2 = CustomUser.objects.create_user(
            username='pooja_qa',
            email='pooja@lifecare.test',
            password='PatientPassword@123',
            role='PATIENT',
            first_name='Pooja',
            last_name='Nair'
        )
        self.patient2 = Patient.objects.create(
            user=self.patient_user2,
            patient_id='PAT-QA-002',
            date_of_birth=date(1995, 8, 22),
            gender='FEMALE',
            blood_group='B+',
            phone_number='9123456781',
            emergency_contact='9123456788',
            address='45 Lake View Residency'
        )

        # 6. Medicines for Pharmacy & Dispensing Tests
        # Batch 1: Healthy Stock
        self.med_healthy = Medicine.objects.create(
            name='Amoxicillin 500mg',
            category='Antibiotic',
            manufacturer='Pfizer Labs',
            batch_number='AMX-QA-001',
            quantity=200,
            unit_price=Decimal('18.00'),
            minimum_stock_level=20,
            expiry_date=self.future_expiry
        )

        # Batch 2: Low Stock (active)
        self.med_low = Medicine.objects.create(
            name='Atorvastatin 20mg',
            category='Cardiovascular / Statin',
            manufacturer='Cipla Healthcare',
            batch_number='ATV-QA-002',
            quantity=12,
            unit_price=Decimal('25.50'),
            minimum_stock_level=25,
            expiry_date=self.future_expiry
        )

        # Batch 3: Depleted / Out of Stock
        self.med_out = Medicine.objects.create(
            name='Paracetamol 650mg',
            category='Analgesic / Antipyretic',
            manufacturer='GSK',
            batch_number='PCM-QA-003',
            quantity=0,
            unit_price=Decimal('6.00'),
            minimum_stock_level=50,
            expiry_date=self.future_expiry
        )

        # Batch 4: Expired Batch
        self.med_expired = Medicine.objects.create(
            name='Cetirizine 10mg',
            category='Antihistamine',
            manufacturer='Sun Pharma',
            batch_number='CTZ-QA-004',
            quantity=50,
            unit_price=Decimal('8.00'),
            minimum_stock_level=10,
            expiry_date=self.past_expiry
        )

    # ==========================================================================
    # 1. AUTHENTICATION & ROLE-BASED ACCESS CONTROL TESTS
    # ==========================================================================

    def test_admin_dashboard_and_privileges(self):
        """Admin can access all hospital management directories."""
        self.client.force_login(self.admin_user)
        routes = [
            'admin_dashboard',
            'doctor_list',
            'patient_list',
            'admin_appointment_list',
            'admin_prescription_list',
            'medicine_list',
            'admin_billing_dashboard',
            'reports_dashboard',
        ]
        for route_name in routes:
            response = self.client.get(reverse(route_name))
            self.assertEqual(
                response.status_code, 200,
                f"Admin must have HTTP 200 access to '{route_name}', got {response.status_code}"
            )

    def test_non_admin_blocked_from_admin_modules(self):
        """Doctor and Patient users must be strictly blocked from admin-only modules."""
        protected_routes = [
            'doctor_list',
            'patient_list',
            'medicine_list',
            'admin_billing_dashboard',
            'reports_dashboard',
        ]
        # Doctor blocked
        self.client.force_login(self.doc_user1)
        for route_name in protected_routes:
            resp = self.client.get(reverse(route_name))
            self.assertEqual(resp.status_code, 302, f"Doctor should be redirected from {route_name}")
            self.assertEqual(resp.url, reverse('access_denied'))

        # Patient blocked
        self.client.force_login(self.patient_user1)
        for route_name in protected_routes:
            resp = self.client.get(reverse(route_name))
            self.assertEqual(resp.status_code, 302, f"Patient should be redirected from {route_name}")
            self.assertEqual(resp.url, reverse('access_denied'))

    def test_anonymous_user_redirected_to_login(self):
        """Unauthenticated requests must be redirected to the login page."""
        self.client.logout()
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp.url)

    def test_patient_data_isolation(self):
        """Patient 1 must not be able to view Patient 2's appointments, prescriptions, or bills."""
        # Create appointment and bill for Patient 2
        appt_p2 = Appointment.objects.create(
            patient=self.patient2,
            doctor=self.doctor1,
            appointment_date=self.tomorrow,
            appointment_time=time(10, 0),
            status='CONFIRMED' if hasattr(Appointment, 'CONFIRMED') else 'APPROVED',
            reason_for_visit='Confidential checkup'
        )
        bill_p2 = Bill.objects.create(
            bill_number='INV-QA-P2-001',
            patient=self.patient2,
            appointment=appt_p2,
            consultation_fee=Decimal('600.00'),
            medicine_charges=Decimal('0.00'),
            other_charges=Decimal('0.00')
        )

        # Login as Patient 1 and attempt to inspect Patient 2's data
        self.client.force_login(self.patient_user1)

        # Attempt to inspect appointment detail of Patient 2
        resp_appt = self.client.get(reverse('appointment_detail', kwargs={'pk': appt_p2.pk}))
        self.assertEqual(resp_appt.status_code, 302)
        self.assertEqual(resp_appt.url, reverse('access_denied'))

        # Attempt to inspect billing statement of Patient 2
        resp_bill = self.client.get(reverse('bill_detail', kwargs={'pk': bill_p2.pk}))
        self.assertEqual(resp_bill.status_code, 302)
        self.assertEqual(resp_bill.url, reverse('access_denied'))

    # ==========================================================================
    # 2. APPOINTMENT WORKFLOW & VALIDATION TESTS
    # ==========================================================================

    def test_patient_appointment_booking_workflow(self):
        """Test full booking lifecycle: Booking -> Approval -> Completion."""
        self.client.force_login(self.patient_user1)

        # 1. Patient Books appointment for tomorrow 11:00 AM
        post_data = {
            'doctor': self.doctor1.pk,
            'appointment_date': self.tomorrow.strftime('%Y-%m-%d'),
            'appointment_time': '11:00:00',
            'reason_for_visit': 'Heart palpitations and fatigue',
            'symptoms': 'Occasional shortness of breath',
        }
        resp = self.client.post(reverse('appointment_book'), post_data)
        self.assertEqual(resp.status_code, 302)

        # Verify created in DB
        appt = Appointment.objects.get(patient=self.patient1, appointment_date=self.tomorrow, appointment_time=time(11, 0))
        self.assertEqual(appt.status, 'PENDING')
        self.assertEqual(appt.doctor, self.doctor1)

        # 2. Doctor approves the appointment
        self.client.force_login(self.doc_user1)
        resp_approve = self.client.post(reverse('appointment_approve', kwargs={'pk': appt.pk}))
        self.assertEqual(resp_approve.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'APPROVED')

        # 3. Doctor completes the appointment
        resp_complete = self.client.post(reverse('appointment_complete', kwargs={'pk': appt.pk}))
        self.assertEqual(resp_complete.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'COMPLETED')

    def test_past_date_appointment_booking_prevented(self):
        """Booking an appointment in the past must be rejected."""
        self.client.force_login(self.patient_user1)
        post_data = {
            'doctor': self.doctor1.pk,
            'appointment_date': self.yesterday.strftime('%Y-%m-%d'),
            'appointment_time': '10:00:00',
            'reason_for_visit': 'Routine past test',
        }
        resp = self.client.post(reverse('appointment_book'), post_data)
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(resp.context['form'], 'appointment_date', 'Appointments cannot be booked for past dates. Please select today or a future date.')

    def test_unavailable_doctor_booking_prevented(self):
        """Booking an appointment with an unavailable doctor must be rejected."""
        self.client.force_login(self.patient_user1)
        post_data = {
            'doctor': self.doctor2.pk,
            'appointment_date': self.tomorrow.strftime('%Y-%m-%d'),
            'appointment_time': '10:00:00',
            'reason_for_visit': 'Consultation with off-duty doctor',
        }
        resp = self.client.post(reverse('appointment_book'), post_data)
        self.assertEqual(resp.status_code, 200)
        # Form field doctor queryset excludes unavailable doctors or raises validation error
        form = resp.context['form']
        self.assertTrue('doctor' in form.errors)

    def test_duplicate_appointment_slot_prevented(self):
        """Attempting to book the exact same doctor and slot twice must be rejected."""
        # Existing appointment
        Appointment.objects.create(
            patient=self.patient2,
            doctor=self.doctor1,
            appointment_date=self.tomorrow,
            appointment_time=time(14, 0),
            status='APPROVED',
            reason_for_visit='Initial booking'
        )

        self.client.force_login(self.patient_user1)
        post_data = {
            'doctor': self.doctor1.pk,
            'appointment_date': self.tomorrow.strftime('%Y-%m-%d'),
            'appointment_time': '14:00:00',
            'reason_for_visit': 'Attempt duplicate slot',
        }
        resp = self.client.post(reverse('appointment_book'), post_data)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue('appointment_time' in resp.context['form'].errors)
        self.assertIn('already booked', resp.context['form'].errors['appointment_time'][0])

    # ==========================================================================
    # 3. PRESCRIPTION & PHARMACY WORKFLOW TESTS
    # ==========================================================================

    def test_doctor_can_create_prescription_for_completed_appointment(self):
        """Doctor creates an electronic prescription with dynamic medicine rows."""
        appt = Appointment.objects.create(
            patient=self.patient1,
            doctor=self.doctor1,
            appointment_date=self.today,
            appointment_time=time(9, 30),
            status='COMPLETED',
            reason_for_visit='Severe chest discomfort'
        )

        self.client.force_login(self.doc_user1)
        post_data = {
            'prescription_date': self.today.strftime('%Y-%m-%d'),
            'diagnosis': 'Acute Angina Pectoris and Hypertension',
            'symptoms': 'Chest tightness radiating to left arm',
            'instructions': 'Strict bed rest for 3 days; low sodium diet.',
            'medicine_id[]': [str(self.med_healthy.id), str(self.med_low.id)],
            'dosage[]': ['500mg (1 capsule)', '20mg (1 tablet)'],
            'frequency[]': ['Thrice daily', 'Once daily at night'],
            'duration[]': ['7 Days', '30 Days'],
            'special_instructions[]': ['After meals with warm water', 'Bedtime after dinner'],
        }
        resp = self.client.post(reverse('prescription_create', kwargs={'appointment_id': appt.pk}), post_data)
        self.assertEqual(resp.status_code, 302)

        rx = Prescription.objects.get(appointment=appt)
        self.assertEqual(rx.doctor, self.doctor1)
        self.assertEqual(rx.patient, self.patient1)
        self.assertEqual(rx.items.count(), 2)

    def test_expired_or_out_of_stock_medicine_prescription_prevented(self):
        """Prescribing expired or out-of-stock medicine must be safely rejected with clear guidance."""
        appt = Appointment.objects.create(
            patient=self.patient1,
            doctor=self.doctor1,
            appointment_date=self.today,
            appointment_time=time(10, 30),
            status='COMPLETED',
            reason_for_visit='Skin allergy examination'
        )

        self.client.force_login(self.doc_user1)

        # Attempt to prescribe the expired medicine (Cetirizine)
        post_data_expired = {
            'prescription_date': self.today.strftime('%Y-%m-%d'),
            'diagnosis': 'Allergic Dermatitis',
            'medicine_id[]': [str(self.med_expired.id)],
            'dosage[]': ['10mg'],
            'frequency[]': ['Once daily'],
            'duration[]': ['5 Days'],
            'special_instructions[]': ['Night'],
        }
        resp_exp = self.client.post(reverse('prescription_create', kwargs={'appointment_id': appt.pk}), post_data_expired)
        self.assertEqual(resp_exp.status_code, 200)
        # Should remain uncreated due to validation error
        self.assertFalse(Prescription.objects.filter(appointment=appt).exists())

        # Attempt to prescribe the out-of-stock medicine (Paracetamol)
        post_data_out = {
            'prescription_date': self.today.strftime('%Y-%m-%d'),
            'diagnosis': 'Viral Fever',
            'medicine_id[]': [str(self.med_out.id)],
            'dosage[]': ['650mg'],
            'frequency[]': ['Thrice daily'],
            'duration[]': ['3 Days'],
            'special_instructions[]': ['After meals'],
        }
        resp_out = self.client.post(reverse('prescription_create', kwargs={'appointment_id': appt.pk}), post_data_out)
        self.assertEqual(resp_out.status_code, 200)
        self.assertFalse(Prescription.objects.filter(appointment=appt).exists())

    def test_pharmacy_stock_consistency_and_status(self):
        """Verify stock properties and status consistency across models, views, and dashboards."""
        # 1. Properties
        self.assertTrue(self.med_healthy.is_in_stock)
        self.assertFalse(self.med_healthy.is_low_stock)
        self.assertFalse(self.med_healthy.is_expired)
        self.assertEqual(self.med_healthy.stock_status, 'NORMAL')

        self.assertTrue(self.med_low.is_in_stock)
        self.assertTrue(self.med_low.is_low_stock)
        self.assertFalse(self.med_low.is_expired)
        self.assertEqual(self.med_low.stock_status, 'LOW_STOCK')

        self.assertFalse(self.med_out.is_in_stock)
        self.assertFalse(self.med_out.is_low_stock)
        self.assertEqual(self.med_out.stock_status, 'OUT_OF_STOCK')

        self.assertTrue(self.med_expired.is_expired)
        self.assertEqual(self.med_expired.stock_status, 'EXPIRED')

        # 2. Check Admin Main Dashboard vs Pharmacy Dashboard vs Reports
        self.client.force_login(self.admin_user)

        resp_admin = self.client.get(reverse('admin_dashboard'))
        resp_pharm = self.client.get(reverse('medicine_list'))
        resp_repo = self.client.get(reverse('pharmacy_reports'))

        # Low stock count must be exactly 1 (Atorvastatin) across all 3 interfaces
        self.assertEqual(resp_admin.context['low_stock_medicines'], 1)
        self.assertEqual(resp_pharm.context['low_stock_count'], 1)
        self.assertEqual(resp_repo.context['low_stock_count'], 1)

    # ==========================================================================
    # 4. BILLING & PAYMENT SETTLEMENT TESTS
    # ==========================================================================

    def test_billing_and_payment_settlement_lifecycle(self):
        """
        Test entire financial lifecycle:
        - Invoice generation with charges
        - Total auto-calculation
        - Partial payment handling and remaining balance
        - Final balance settlement to PAID
        - Payment receipt rendering with all required attributes
        """
        # 1. Admin creates bill
        bill = Bill.objects.create(
            bill_number='INV-QA-TEST-001',
            patient=self.patient1,
            consultation_fee=Decimal('600.00'),
            medicine_charges=Decimal('250.00'),
            other_charges=Decimal('150.00')
        )
        # Expected Total: 600 + 250 + 150 = 1000.00
        self.assertEqual(bill.total_amount, Decimal('1000.00'))
        self.assertEqual(bill.total_paid, Decimal('0.00'))
        self.assertEqual(bill.balance_due, Decimal('1000.00'))
        self.assertEqual(bill.payment_status, 'PENDING')

        # 2. Record Partial Payment (₹400.00 via UPI)
        self.client.force_login(self.admin_user)
        payment_data1 = {
            'amount_paid': '400.00',
            'payment_method': 'UPI',
            'transaction_reference': 'UPI-REF-00123',
            'notes': 'Partial advance payment via GPay'
        }
        resp_pay1 = self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), payment_data1)
        self.assertEqual(resp_pay1.status_code, 302)

        bill.refresh_from_db()
        self.assertEqual(bill.total_paid, Decimal('400.00'))
        self.assertEqual(bill.balance_due, Decimal('600.00'))
        self.assertEqual(bill.payment_status, 'PARTIAL')

        # 3. Record Second Payment Settle Remaining Balance (₹600.00 via CASH)
        payment_data2 = {
            'amount_paid': '600.00',
            'payment_method': 'CASH',
            'transaction_reference': 'CASH-REC-00456',
            'notes': 'Settlement of final balance at counter'
        }
        resp_pay2 = self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), payment_data2)
        self.assertEqual(resp_pay2.status_code, 302)

        bill.refresh_from_db()
        self.assertEqual(bill.total_paid, Decimal('1000.00'))
        self.assertEqual(bill.balance_due, Decimal('0.00'))
        self.assertEqual(bill.payment_status, 'PAID')

        # 4. Payment Receipt Verification
        payment2 = Payment.objects.get(transaction_reference='CASH-REC-00456')
        resp_receipt = self.client.get(reverse('payment_receipt', kwargs={'pk': payment2.pk}))
        self.assertEqual(resp_receipt.status_code, 200)

        # Confirm all required receipt metadata fields are present
        self.assertContains(resp_receipt, 'CASH-REC-00456')  # Receipt number
        self.assertContains(resp_receipt, self.patient1.patient_id)  # Patient ID
        self.assertContains(resp_receipt, 'INV-QA-TEST-001')  # Invoice number
        self.assertContains(resp_receipt, '600.00')  # Payment amount
        self.assertContains(resp_receipt, 'Cash')  # Payment method
        self.assertContains(resp_receipt, '1000.00')  # Cumulative paid
        self.assertContains(resp_receipt, '0.00')  # Outstanding balance

    # ==========================================================================
    # 5. REPORTS & CSV EXPORT VERIFICATION
    # ==========================================================================

    def test_executive_reports_dashboard_metrics(self):
        """Executive intelligence report reflects accurate PostgreSQL database counts."""
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('reports_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Context metrics verification
        self.assertEqual(response.context['total_patients'], Patient.objects.count())
        self.assertEqual(response.context['total_doctors'], Doctor.objects.count())
        self.assertEqual(response.context['total_medicines'], Medicine.objects.count())
        self.assertEqual(response.context['low_stock_medicines'], 1)
        self.assertEqual(response.context['out_of_stock_medicines'], 1)
        self.assertEqual(response.context['expired_medicines'], 1)

    def test_reports_csv_exports_contain_headers_and_data(self):
        """Verify CSV export endpoints for all modules stream proper formatted spreadsheets."""
        self.client.force_login(self.admin_user)
        export_endpoints = [
            'export_appointments_csv',
            'export_patients_csv',
            'export_doctors_csv',
            'export_revenue_csv',
            'export_pharmacy_csv',
        ]
        for ep in export_endpoints:
            resp = self.client.get(reverse(ep))
            self.assertEqual(resp.status_code, 200, f"CSV export '{ep}' failed")
            self.assertIn('text/csv', resp['Content-Type'])
            self.assertIn('attachment;', resp['Content-Disposition'])
            content = resp.content.decode('utf-8')
            self.assertTrue(len(content.splitlines()) >= 1)
