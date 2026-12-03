from datetime import date, timedelta, time
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from appointments.models import Appointment
from billing.models import Bill, Payment
from doctors.models import Doctor
from patients.models import Patient
from pharmacy.models import Medicine


class ReportsAndAnalyticsTests(TestCase):
    """
    Comprehensive test suite for Phase 9: Reports & Analytics Dashboard
    1. Admin access to reports dashboard and all sub-reports.
    2. Doctor access denial.
    3. Patient access denial.
    4. Main dashboard KPI calculations.
    5. Appointment report calculations.
    6. Patient report calculations and demographic distributions.
    7. Doctor performance calculations.
    8. Revenue and financial calculations (preventing double counting).
    9. Payment status distribution.
    10. Pharmacy stock and expiry calculations.
    11. Date range filtering (preset ranges and custom dates).
    12. Invalid date range handling (start_date > end_date).
    13. CSV exports (valid headers, content-type, row data).
    14. Export permission checks.
    15. Empty database handling (graceful zero-counts without errors).
    """

    def setUp(self):
        self.client = Client()

        # 1. Administrator User
        self.admin_user = CustomUser.objects.create_user(
            username='admin_reports_tester',
            email='admin_rep@lifecare.test',
            password='AdminPassword@123',
            role='ADMIN',
            is_staff=True
        )

        # 2. Doctor User & Profile
        self.doc_user = CustomUser.objects.create_user(
            username='dr_reports_tester',
            email='doctor_rep@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor = Doctor.objects.create(
            user=self.doc_user,
            doctor_id='DOC-REP-01',
            specialization='Cardiology',
            department='Cardiology',
            qualification='MBBS, MD',
            experience=10,
            phone_number='9876543210',
            consultation_fee=Decimal('500.00'),
            availability_status=True
        )

        # 3. Patient User & Profile
        self.patient_user = CustomUser.objects.create_user(
            username='patient_reports_tester',
            email='pat_rep@lifecare.test',
            password='PatientPassword@123',
            role='PATIENT',
            first_name='John',
            last_name='Doe'
        )
        self.patient = Patient.objects.create(
            user=self.patient_user,
            patient_id='PAT-REP-01',
            date_of_birth=date(1990, 1, 1),
            gender='MALE',
            blood_group='O+',
            phone_number='9876543210',
            address='123 Test Hospital Way'
        )

        # 4. Clinical Appointments
        today = timezone.now().date()
        self.appt_completed = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=today,
            appointment_time=time(10, 0),
            status='COMPLETED',
            reason_for_visit='Chest pain evaluation'
        )
        self.appt_pending = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=today + timedelta(days=1),
            appointment_time=time(11, 0),
            status='PENDING',
            reason_for_visit='Follow-up check'
        )
        self.appt_cancelled = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=today + timedelta(days=2),
            appointment_time=time(14, 0),
            status='CANCELLED',
            reason_for_visit='Routine screening'
        )

        # 5. Billing & Payments (Testing accurate revenue without double counting)
        self.bill = Bill.objects.create(
            bill_number='INV-REP-001',
            patient=self.patient,
            appointment=self.appt_completed,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('300.00'),
            other_charges=Decimal('200.00'),
            total_amount=Decimal('1000.00')
        )
        # Two partial payments against one bill: 400 + 300 = 700
        self.payment1 = Payment.objects.create(
            bill=self.bill,
            amount_paid=Decimal('400.00'),
            payment_method='CASH',
            transaction_reference='RCPT-REP-01',
            payment_status='SUCCESSFUL'
        )
        self.payment2 = Payment.objects.create(
            bill=self.bill,
            amount_paid=Decimal('300.00'),
            payment_method='UPI',
            transaction_reference='RCPT-REP-02',
            payment_status='SUCCESSFUL'
        )
        self.bill.update_payment_status()

        # 6. Pharmacy Medicines (Valid, Low Stock, Depleted, Expired)
        self.med_normal = Medicine.objects.create(
            name='Paracetamol 500mg',
            category='Analgesics',
            manufacturer='Cipla',
            batch_number='BATCH-N-01',
            quantity=100,
            minimum_stock_level=20,
            unit_price=Decimal('5.00'),
            expiry_date=today + timedelta(days=180)
        )
        self.med_low = Medicine.objects.create(
            name='Amoxicillin 250mg',
            category='Antibiotics',
            manufacturer='Sun Pharma',
            batch_number='BATCH-L-01',
            quantity=10,
            minimum_stock_level=15,
            unit_price=Decimal('25.00'),
            expiry_date=today + timedelta(days=90)
        )
        self.med_out = Medicine.objects.create(
            name='Ibuprofen 400mg',
            category='Analgesics',
            manufacturer='Abbott',
            batch_number='BATCH-O-01',
            quantity=0,
            minimum_stock_level=10,
            unit_price=Decimal('12.00'),
            expiry_date=today + timedelta(days=120)
        )
        self.med_expired = Medicine.objects.create(
            name='Expired Cough Syrup',
            category='Respiratory',
            manufacturer='Pfizer',
            batch_number='BATCH-E-01',
            quantity=50,
            minimum_stock_level=5,
            unit_price=Decimal('50.00'),
            expiry_date=today - timedelta(days=10)
        )

    # --------------------------------------------------------------------------
    # 1. ADMIN ACCESS
    # --------------------------------------------------------------------------
    def test_admin_access_to_all_report_views(self):
        """Administrator can access the main dashboard and all sub-reports."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')

        urls = [
            reverse('reports_dashboard'),
            reverse('appointment_reports'),
            reverse('patient_reports'),
            reverse('doctor_reports'),
            reverse('revenue_reports'),
            reverse('pharmacy_reports'),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Admin could not access {url}")

    # --------------------------------------------------------------------------
    # 2. DOCTOR ACCESS DENIAL
    # --------------------------------------------------------------------------
    def test_doctor_access_denied(self):
        """Doctors are blocked from accessing hospital analytics."""
        self.client.login(username='dr_reports_tester', password='DoctorPassword@123')

        urls = [
            reverse('reports_dashboard'),
            reverse('appointment_reports'),
            reverse('patient_reports'),
            reverse('doctor_reports'),
            reverse('revenue_reports'),
            reverse('pharmacy_reports'),
            reverse('export_appointments_csv'),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # 3. PATIENT ACCESS DENIAL
    # --------------------------------------------------------------------------
    def test_patient_access_denied(self):
        """Patients are blocked from accessing hospital analytics."""
        self.client.login(username='patient_reports_tester', password='PatientPassword@123')

        urls = [
            reverse('reports_dashboard'),
            reverse('appointment_reports'),
            reverse('patient_reports'),
            reverse('doctor_reports'),
            reverse('revenue_reports'),
            reverse('pharmacy_reports'),
            reverse('export_revenue_csv'),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # 4. MAIN DASHBOARD KPI CALCULATIONS
    # --------------------------------------------------------------------------
    def test_main_dashboard_kpi_calculations(self):
        """Global KPIs on main dashboard match actual database values."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('reports_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_patients'], 1)
        self.assertEqual(response.context['total_doctors'], 1)
        self.assertEqual(response.context['total_appointments'], 3)
        self.assertEqual(response.context['completed_appointments'], 1)
        self.assertEqual(response.context['pending_appointments'], 1)
        self.assertEqual(response.context['total_revenue'], Decimal('700.00'))  # 400 + 300
        self.assertEqual(response.context['outstanding_balance'], Decimal('300.00'))  # 1000 - 700
        self.assertEqual(response.context['total_medicines'], 4)
        self.assertEqual(response.context['low_stock_medicines'], 1)
        self.assertEqual(response.context['out_of_stock_medicines'], 1)
        self.assertEqual(response.context['expired_medicines'], 1)

    # --------------------------------------------------------------------------
    # 5. APPOINTMENT REPORT CALCULATIONS
    # --------------------------------------------------------------------------
    def test_appointment_report_calculations(self):
        """Appointment reports compute correct status breakdowns and volume."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('appointment_reports'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_count'], 3)
        self.assertEqual(response.context['completed_count'], 1)
        self.assertEqual(response.context['pending_count'], 1)
        self.assertEqual(response.context['cancelled_count'], 1)

        # Check doctor stats
        doctor_stats = response.context['doctor_stats']
        self.assertEqual(len(doctor_stats), 1)
        self.assertEqual(doctor_stats[0]['total_appts'], 3)
        self.assertEqual(doctor_stats[0]['completed'], 1)

    # --------------------------------------------------------------------------
    # 6. PATIENT REPORT CALCULATIONS
    # --------------------------------------------------------------------------
    def test_patient_report_calculations(self):
        """Patient demographic analytics correctly compute counts and gender/blood distributions."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('patient_reports'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_registered_overall'], 1)
        self.assertIn('MALE', response.context['gender_labels_json'])
        self.assertIn('O+', response.context['blood_labels_json'])

    # --------------------------------------------------------------------------
    # 7. DOCTOR PERFORMANCE CALCULATIONS
    # --------------------------------------------------------------------------
    def test_doctor_performance_calculations(self):
        """Doctor performance accurately reports completion rate and estimated revenue."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('doctor_reports'))

        self.assertEqual(response.status_code, 200)
        report_data = response.context['doctor_report_data']
        self.assertEqual(len(report_data), 1)
        doc_metric = report_data[0]
        self.assertEqual(doc_metric['total'], 3)
        self.assertEqual(doc_metric['completed'], 1)
        self.assertEqual(doc_metric['pending'], 1)
        self.assertEqual(doc_metric['cancelled'], 1)
        # 1 completed / 3 total = 33.3%
        self.assertAlmostEqual(doc_metric['completion_rate'], 33.3, places=1)
        # 1 completed * 500 fee = 500.00
        self.assertEqual(doc_metric['revenue'], Decimal('500.00'))

    # --------------------------------------------------------------------------
    # 8. REVENUE CALCULATIONS & DOUBLE-COUNTING PREVENTION
    # --------------------------------------------------------------------------
    def test_revenue_calculations_without_double_counting(self):
        """Revenue calculates sum of actual payments, not invoice totals alone."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('revenue_reports'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_billed'], Decimal('1000.00'))
        self.assertEqual(response.context['total_collected'], Decimal('700.00'))  # 400 + 300
        self.assertEqual(response.context['outstanding_balance'], Decimal('300.00'))
        self.assertEqual(response.context['total_transactions_count'], 2)

    # --------------------------------------------------------------------------
    # 9. PAYMENT STATUS DISTRIBUTION
    # --------------------------------------------------------------------------
    def test_payment_status_distribution(self):
        """Invoice settlement counts match payment status on bills."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('revenue_reports'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['partial_invoices_count'], 1)
        self.assertEqual(response.context['paid_invoices_count'], 0)
        self.assertEqual(response.context['pending_invoices_count'], 0)

    # --------------------------------------------------------------------------
    # 10. PHARMACY INVENTORY & STOCK REPORTS
    # --------------------------------------------------------------------------
    def test_pharmacy_inventory_stock_reports(self):
        """Pharmacy reports correctly compute low-stock, out-of-stock, and expired items."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        response = self.client.get(reverse('pharmacy_reports'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_batches'], 4)
        self.assertEqual(response.context['total_stock_quantity'], 160)  # 100 + 10 + 0 + 50
        self.assertEqual(response.context['low_stock_count'], 1)
        self.assertEqual(response.context['out_of_stock_count'], 1)
        self.assertEqual(response.context['expired_count'], 1)

    # --------------------------------------------------------------------------
    # 11. DATE RANGE FILTERING
    # --------------------------------------------------------------------------
    def test_date_range_filtering(self):
        """Reports filter data accurately according to selected date preset and custom dates."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')

        # Filter appointments by 'today' -> should include only appt_completed
        res_today = self.client.get(reverse('appointment_reports'), {'preset': 'today'})
        self.assertEqual(res_today.status_code, 200)
        self.assertEqual(res_today.context['total_count'], 1)

        # Custom date range
        today = timezone.now().date()
        res_custom = self.client.get(reverse('appointment_reports'), {
            'start_date': today.strftime('%Y-%m-%d'),
            'end_date': (today + timedelta(days=1)).strftime('%Y-%m-%d')
        })
        self.assertEqual(res_custom.status_code, 200)
        self.assertEqual(res_custom.context['total_count'], 2)  # today and tomorrow

    # --------------------------------------------------------------------------
    # 12. INVALID DATE RANGE HANDLING
    # --------------------------------------------------------------------------
    def test_invalid_date_range_handling(self):
        """When start_date > end_date, a clean error message is set and no crash occurs."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')
        today = timezone.now().date()

        response = self.client.get(reverse('appointment_reports'), {
            'start_date': (today + timedelta(days=10)).strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d')
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['date_filter']['error'], "Start date cannot be after end date.")

    # --------------------------------------------------------------------------
    # 13. CSV EXPORTS
    # --------------------------------------------------------------------------
    def test_csv_exports_functionality(self):
        """Admin can download CSV exports with valid content-type, attachment header, and rows."""
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')

        export_urls = [
            (reverse('export_appointments_csv'), 'appointments_report'),
            (reverse('export_patients_csv'), 'patient_registry_report'),
            (reverse('export_doctors_csv'), 'doctor_performance_report'),
            (reverse('export_revenue_csv'), 'revenue_ledger_report'),
            (reverse('export_pharmacy_csv'), 'pharmacy_inventory_report'),
        ]

        for url, file_prefix in export_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
            self.assertIn(f'attachment; filename="{file_prefix}', response['Content-Disposition'])
            content = response.content.decode('utf-8')
            self.assertTrue(len(content.splitlines()) >= 2)  # Header + at least 1 row

    # --------------------------------------------------------------------------
    # 14. EXPORT PERMISSION CHECKS
    # --------------------------------------------------------------------------
    def test_export_endpoints_require_admin(self):
        """Unauthenticated and non-admin users cannot trigger CSV exports."""
        # Unauthenticated
        res_anon = self.client.get(reverse('export_appointments_csv'))
        self.assertEqual(res_anon.status_code, 302)
        self.assertIn('/accounts/login/', res_anon.url)

        # Doctor blocked
        self.client.login(username='dr_reports_tester', password='DoctorPassword@123')
        res_doc = self.client.get(reverse('export_appointments_csv'))
        self.assertEqual(res_doc.status_code, 302)
        self.assertEqual(res_doc.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # 15. EMPTY DATABASE HANDLING
    # --------------------------------------------------------------------------
    def test_empty_database_handling(self):
        """Reports handle empty database tables gracefully without crashing."""
        # Clear test records
        Payment.objects.all().delete()
        Bill.objects.all().delete()
        Appointment.objects.all().delete()
        Medicine.objects.all().delete()
        Patient.objects.all().delete()
        Doctor.objects.all().delete()

        self.client.login(username='admin_reports_tester', password='AdminPassword@123')

        urls = [
            reverse('reports_dashboard'),
            reverse('appointment_reports'),
            reverse('patient_reports'),
            reverse('doctor_reports'),
            reverse('revenue_reports'),
            reverse('pharmacy_reports'),
            reverse('export_appointments_csv'),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Empty database crashed on {url}")

    # --------------------------------------------------------------------------
    # 16. APPROVED APPOINTMENT CLASSIFICATION CONSISTENCY
    # --------------------------------------------------------------------------
    def test_approved_appointment_classification(self):
        """Approved appointments are surfaced in dashboard, appointment reports, doctor reports, and CSV exports."""
        today = timezone.now().date()
        Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=today + timedelta(days=3),
            appointment_time=time(15, 30),
            status='APPROVED',
            reason_for_visit='Approved specialist follow-up'
        )
        self.client.login(username='admin_reports_tester', password='AdminPassword@123')

        dash_resp = self.client.get(reverse('reports_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context['total_appointments'], 4)
        self.assertEqual(dash_resp.context['approved_appointments'], 1)
        self.assertContains(dash_resp, '1 approved')

        appt_resp = self.client.get(reverse('appointment_reports'))
        self.assertEqual(appt_resp.status_code, 200)
        self.assertEqual(appt_resp.context['approved_count'], 1)
        self.assertEqual(appt_resp.context['doctor_stats'][0]['approved'], 1)

        doc_resp = self.client.get(reverse('doctor_reports'))
        self.assertEqual(doc_resp.status_code, 200)
        doc_metric = doc_resp.context['doctor_report_data'][0]
        self.assertEqual(doc_metric['total'], 4)
        self.assertEqual(doc_metric['approved'], 1)
        self.assertIn('Approved', doc_resp.content.decode('utf-8'))

        csv_resp = self.client.get(reverse('export_doctors_csv'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('Approved Consultations', csv_resp.content.decode('utf-8'))

    # --------------------------------------------------------------------------
    # 17. JSON SCRIPT HARDENING FOR SPECIAL CHARACTERS & APOSTROPHES
    # --------------------------------------------------------------------------
    def test_json_script_handles_apostrophes_and_special_characters(self):
        """Doctor names and categories with apostrophes/special chars embed safely via json_script."""
        import json
        import re

        special_doc_user = CustomUser.objects.create_user(
            username='dr_oconnor',
            email='oconnor@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR',
            first_name="Sarah O'Connor",
            last_name='<Chief>'
        )
        Doctor.objects.create(
            user=special_doc_user,
            doctor_id='DOC-SPEC-01',
            specialization='Neurology',
            department='Neurology',
            qualification='MBBS, DM',
            experience=8,
            phone_number='9876500001',
            consultation_fee=Decimal('750.00'),
            availability_status=True
        )
        Medicine.objects.create(
            name="Children's Syrup",
            category="Pediatric & <ENT>'s Care",
            manufacturer='Cipla',
            batch_number='BATCH-SPEC-01',
            quantity=40,
            minimum_stock_level=10,
            unit_price=Decimal('45.00'),
            expiry_date=timezone.now().date() + timedelta(days=120)
        )

        self.client.login(username='admin_reports_tester', password='AdminPassword@123')

        doc_resp = self.client.get(reverse('doctor_reports'))
        self.assertEqual(doc_resp.status_code, 200)
        doc_html = doc_resp.content.decode('utf-8')
        self.assertNotIn("data-names='", doc_html)
        match = re.search(
            r'<script id="doctor-chart-names" type="application/json">(.*?)</script>',
            doc_html,
            re.DOTALL
        )
        self.assertIsNotNone(match)
        parsed_names = json.loads(match.group(1))
        self.assertIn("Dr. Sarah O'Connor <Chief>", parsed_names)

        pharm_resp = self.client.get(reverse('pharmacy_reports'))
        self.assertEqual(pharm_resp.status_code, 200)
        pharm_html = pharm_resp.content.decode('utf-8')
        pharm_match = re.search(
            r'<script id="pharm-cat-labels" type="application/json">(.*?)</script>',
            pharm_html,
            re.DOTALL
        )
        self.assertIsNotNone(pharm_match)
        parsed_cats = json.loads(pharm_match.group(1))
        self.assertIn("Pediatric & <ENT>'s Care", parsed_cats)
