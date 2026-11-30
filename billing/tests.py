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


class BillingManagementSystemTests(TestCase):
    """
    Comprehensive test suite for Phase 8: Billing & Payment Management
    1. Bill creation with auto-calculated total (consultation + medicine + other).
    2. Duplicate billing prevention for the same appointment.
    3. Admin records partial payment -> status becomes PARTIAL, balance due reduced.
    4. Admin records full payment -> status becomes PAID, balance due becomes 0.00.
    5. Balance due accurately computed across multiple sequential payments.
    6. Invalid payment amounts rejected (zero, negative, or exceeding balance due).
    7. Patient can view their own bills and payment receipts in patient portal.
    8. Patient isolation: patient cannot access another patient's bill or receipt.
    9. Role-based access control: Admin allowed, Doctor blocked, unauthenticated redirected.
    10. Printable receipt renders hospital branding, receipt ref, amounts, and patient details.
    11. Bill charges edit recalculates total and updates payment status.
    12. Smart billing router redirects Admin and Patient to their appropriate dashboards.
    """

    def setUp(self):
        self.client = Client()

        # 1. Admin User
        self.admin_user = CustomUser.objects.create_user(
            username='admin_billing_tester',
            email='admin_billing@lifecare.test',
            password='AdminPassword@123',
            role='ADMIN',
            is_staff=True
        )

        # 2. Doctor User & Profile
        self.doc_user = CustomUser.objects.create_user(
            username='dr_billing_tester',
            email='doctor_billing@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor = Doctor.objects.create(
            user=self.doc_user,
            doctor_id='DOC-BILL-01',
            specialization='Cardiology',
            qualification='MBBS, MD',
            experience=10,
            consultation_fee=Decimal('500.00'),
            department='Cardiology',
            phone_number='9876543210',
            availability_status=True
        )

        # 3. Patient 1 User & Profile
        self.patient1_user = CustomUser.objects.create_user(
            username='patient1_billing',
            email='patient1@lifecare.test',
            password='PatientPassword@123',
            role='PATIENT',
            first_name='Alice',
            last_name='Smith'
        )
        self.patient1 = Patient.objects.create(
            user=self.patient1_user,
            patient_id='PAT-BILL-01',
            date_of_birth=date(1990, 5, 15),
            gender='FEMALE',
            blood_group='O+',
            phone_number='9123456780',
            address='123 Maple Street'
        )

        # 4. Patient 2 User & Profile (for cross-patient authorization tests)
        self.patient2_user = CustomUser.objects.create_user(
            username='patient2_billing',
            email='patient2@lifecare.test',
            password='PatientPassword@123',
            role='PATIENT',
            first_name='Bob',
            last_name='Jones'
        )
        self.patient2 = Patient.objects.create(
            user=self.patient2_user,
            patient_id='PAT-BILL-02',
            date_of_birth=date(1985, 8, 20),
            gender='MALE',
            blood_group='A+',
            phone_number='9123456781',
            address='456 Oak Avenue'
        )

        # 5. Completed Appointment for Patient 1
        self.appointment1 = Appointment.objects.create(
            patient=self.patient1,
            doctor=self.doctor,
            appointment_date=date.today(),
            appointment_time=time(10, 0),
            status='COMPLETED',
            reason_for_visit='Cardiac checkup'
        )

        # 6. Another Appointment for Patient 1
        self.appointment2 = Appointment.objects.create(
            patient=self.patient1,
            doctor=self.doctor,
            appointment_date=date.today() + timedelta(days=1),
            appointment_time=time(11, 0),
            status='CONFIRMED',
            reason_for_visit='Routine follow-up'
        )

    # --------------------------------------------------------------------------
    # 1. BILL CREATION & AUTO-CALCULATION
    # --------------------------------------------------------------------------
    def test_bill_creation_and_auto_calculation(self):
        """Admin can create a bill; total is auto-calculated as consultation + meds + other."""
        self.client.login(username='admin_billing_tester', password='AdminPassword@123')

        response = self.client.post(reverse('bill_create'), {
            'bill_number': 'INV-TEST-0001',
            'patient': self.patient1.pk,
            'appointment': self.appointment1.pk,
            'consultation_fee': '500.00',
            'medicine_charges': '250.00',
            'other_charges': '150.00',
        })

        self.assertEqual(response.status_code, 302)
        bill = Bill.objects.get(bill_number='INV-TEST-0001')
        self.assertEqual(bill.patient, self.patient1)
        self.assertEqual(bill.appointment, self.appointment1)
        self.assertEqual(bill.consultation_fee, Decimal('500.00'))
        self.assertEqual(bill.medicine_charges, Decimal('250.00'))
        self.assertEqual(bill.other_charges, Decimal('150.00'))
        self.assertEqual(bill.total_amount, Decimal('900.00'))
        self.assertEqual(bill.payment_status, 'PENDING')
        self.assertEqual(bill.total_paid, Decimal('0.00'))
        self.assertEqual(bill.balance_due, Decimal('900.00'))

    # --------------------------------------------------------------------------
    # 2. DUPLICATE BILLING PREVENTION
    # --------------------------------------------------------------------------
    def test_duplicate_billing_prevention_for_appointment(self):
        """Cannot generate two separate bills for the same appointment."""
        # Create first bill
        Bill.objects.create(
            bill_number='INV-ORIGINAL-01',
            patient=self.patient1,
            appointment=self.appointment1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('0.00'),
            other_charges=Decimal('0.00'),
            total_amount=Decimal('500.00')
        )

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')
        # Attempt to create duplicate bill for appointment1
        response = self.client.post(reverse('bill_create'), {
            'bill_number': 'INV-DUPLICATE-01',
            'patient': self.patient1.pk,
            'appointment': self.appointment1.pk,
            'consultation_fee': '500.00',
            'medicine_charges': '0.00',
            'other_charges': '0.00',
        })

        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'appointment',
            f"Appointment #{self.appointment1.id} already has Bill #INV-ORIGINAL-01 associated with it."
        )
        self.assertEqual(Bill.objects.filter(appointment=self.appointment1).count(), 1)

    # --------------------------------------------------------------------------
    # 3. PARTIAL PAYMENT RECORDING
    # --------------------------------------------------------------------------
    def test_partial_payment_recording(self):
        """Admin records partial payment; status transitions to PARTIAL and balance reduces."""
        bill = Bill.objects.create(
            bill_number='INV-PARTIAL-01',
            patient=self.patient1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('300.00'),
            other_charges=Decimal('200.00'),
            total_amount=Decimal('1000.00')
        )

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')
        response = self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), {
            'amount_paid': '400.00',
            'payment_method': 'UPI',
            'transaction_reference': 'UPI-REF-001',
            'notes': 'First partial installment via GPay',
        })

        self.assertEqual(response.status_code, 302)
        bill.refresh_from_db()
        self.assertEqual(bill.total_paid, Decimal('400.00'))
        self.assertEqual(bill.balance_due, Decimal('600.00'))
        self.assertEqual(bill.payment_status, 'PARTIAL')

        payment = Payment.objects.get(transaction_reference='UPI-REF-001')
        self.assertEqual(payment.bill, bill)
        self.assertEqual(payment.amount_paid, Decimal('400.00'))
        self.assertEqual(payment.payment_method, 'UPI')
        self.assertEqual(payment.payment_status, 'SUCCESSFUL')

    # --------------------------------------------------------------------------
    # 4. FULL PAYMENT RECORDING
    # --------------------------------------------------------------------------
    def test_full_payment_recording(self):
        """Admin records full payment; status transitions to PAID and balance becomes 0.00."""
        bill = Bill.objects.create(
            bill_number='INV-FULL-01',
            patient=self.patient1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('100.00'),
            other_charges=Decimal('0.00'),
            total_amount=Decimal('600.00')
        )

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')
        response = self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), {
            'amount_paid': '600.00',
            'payment_method': 'CASH',
            'transaction_reference': 'CASH-REC-001',
            'notes': 'Cash counter payment in full',
        })

        self.assertEqual(response.status_code, 302)
        bill.refresh_from_db()
        self.assertEqual(bill.total_paid, Decimal('600.00'))
        self.assertEqual(bill.balance_due, Decimal('0.00'))
        self.assertEqual(bill.payment_status, 'PAID')

    # --------------------------------------------------------------------------
    # 5. MULTIPLE SEQUENTIAL PAYMENTS
    # --------------------------------------------------------------------------
    def test_multiple_sequential_payments_settlement(self):
        """Multiple sequential payments gradually clear the balance to zero and update status."""
        bill = Bill.objects.create(
            bill_number='INV-SEQ-01',
            patient=self.patient1,
            consultation_fee=Decimal('1000.00'),
            medicine_charges=Decimal('0.00'),
            other_charges=Decimal('0.00'),
            total_amount=Decimal('1000.00')
        )

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')

        # Payment 1: 300 -> balance 700, status PARTIAL
        self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), {
            'amount_paid': '300.00',
            'payment_method': 'CARD',
            'transaction_reference': 'CARD-TXN-1',
        })
        bill.refresh_from_db()
        self.assertEqual(bill.total_paid, Decimal('300.00'))
        self.assertEqual(bill.balance_due, Decimal('700.00'))
        self.assertEqual(bill.payment_status, 'PARTIAL')

        # Payment 2: 700 -> balance 0, status PAID
        self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), {
            'amount_paid': '700.00',
            'payment_method': 'NET_BANKING',
            'transaction_reference': 'NET-TXN-2',
        })
        bill.refresh_from_db()
        self.assertEqual(bill.total_paid, Decimal('1000.00'))
        self.assertEqual(bill.balance_due, Decimal('0.00'))
        self.assertEqual(bill.payment_status, 'PAID')
        self.assertEqual(bill.payments.count(), 2)

    # --------------------------------------------------------------------------
    # 6. INVALID PAYMENT AMOUNT REJECTIONS
    # --------------------------------------------------------------------------
    def test_invalid_payment_amounts_rejected(self):
        """Payment cannot exceed remaining balance due or be zero/negative."""
        bill = Bill.objects.create(
            bill_number='INV-VAL-01',
            patient=self.patient1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('0.00'),
            other_charges=Decimal('0.00'),
            total_amount=Decimal('500.00')
        )

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')

        # 1. Amount exceeding balance due (600 > 500)
        res_excess = self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), {
            'amount_paid': '600.00',
            'payment_method': 'CASH',
        })
        self.assertEqual(res_excess.status_code, 200)
        self.assertFormError(
            res_excess.context['form'],
            'amount_paid',
            "Payment amount (₹600.00) cannot exceed the remaining balance due of ₹500.00."
        )

        # 2. Zero payment
        res_zero = self.client.post(reverse('payment_create', kwargs={'bill_id': bill.pk}), {
            'amount_paid': '0.00',
            'payment_method': 'CASH',
        })
        self.assertEqual(res_zero.status_code, 200)
        self.assertTrue(res_zero.context['form'].errors)

    # --------------------------------------------------------------------------
    # 7. PATIENT PORTAL ACCESS
    # --------------------------------------------------------------------------
    def test_patient_can_view_own_bills_and_receipts(self):
        """Logged-in patient can view their own billing statements and receipts."""
        bill = Bill.objects.create(
            bill_number='INV-PAT-OWN',
            patient=self.patient1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('150.00'),
            other_charges=Decimal('50.00'),
            total_amount=Decimal('700.00')
        )
        payment = Payment.objects.create(
            bill=bill,
            amount_paid=Decimal('700.00'),
            payment_method='UPI',
            transaction_reference='UPI-PAT-OWN',
            payment_status='SUCCESSFUL'
        )
        bill.update_payment_status()

        self.client.login(username='patient1_billing', password='PatientPassword@123')

        # Patient billing list
        res_list = self.client.get(reverse('patient_bill_list'))
        self.assertEqual(res_list.status_code, 200)
        self.assertContains(res_list, 'INV-PAT-OWN')
        self.assertContains(res_list, '₹700.00')

        # Patient bill detail
        res_detail = self.client.get(reverse('bill_detail', kwargs={'pk': bill.pk}))
        self.assertEqual(res_detail.status_code, 200)
        self.assertContains(res_detail, 'INV-PAT-OWN')
        self.assertContains(res_detail, 'UPI-PAT-OWN')

        # Patient receipt view
        res_receipt = self.client.get(reverse('payment_receipt', kwargs={'pk': payment.pk}))
        self.assertEqual(res_receipt.status_code, 200)
        self.assertContains(res_receipt, 'UPI-PAT-OWN')
        self.assertContains(res_receipt, 'Alice Smith')

    # --------------------------------------------------------------------------
    # 8. PATIENT ISOLATION (CROSS-PATIENT DENIAL)
    # --------------------------------------------------------------------------
    def test_patient_cannot_access_another_patients_bill_or_receipt(self):
        """Patient 2 cannot access Patient 1's bill or payment receipt."""
        bill1 = Bill.objects.create(
            bill_number='INV-PAT1-SECRET',
            patient=self.patient1,
            consultation_fee=Decimal('800.00'),
            total_amount=Decimal('800.00')
        )
        payment1 = Payment.objects.create(
            bill=bill1,
            amount_paid=Decimal('800.00'),
            payment_method='CASH',
            transaction_reference='REC-PAT1-SECRET',
            payment_status='SUCCESSFUL'
        )

        self.client.login(username='patient2_billing', password='PatientPassword@123')

        # Attempt to access Patient 1's bill
        res_bill = self.client.get(reverse('bill_detail', kwargs={'pk': bill1.pk}))
        self.assertEqual(res_bill.status_code, 302)
        self.assertEqual(res_bill.url, reverse('access_denied'))

        # Attempt to access Patient 1's payment receipt
        res_receipt = self.client.get(reverse('payment_receipt', kwargs={'pk': payment1.pk}))
        self.assertEqual(res_receipt.status_code, 302)
        self.assertEqual(res_receipt.url, reverse('access_denied'))

        # Patient 2 list does not contain Patient 1's bill
        res_list = self.client.get(reverse('patient_bill_list'))
        self.assertNotContains(res_list, 'INV-PAT1-SECRET')

    # --------------------------------------------------------------------------
    # 9. ROLE-BASED ACCESS CONTROL
    # --------------------------------------------------------------------------
    def test_role_based_access_control_for_billing(self):
        """Admin can access admin billing views; Doctor and Patient are blocked."""
        # 1. Unauthenticated -> redirects to login
        res_anon = self.client.get(reverse('admin_billing_dashboard'))
        self.assertEqual(res_anon.status_code, 302)
        self.assertIn('/accounts/login/', res_anon.url)

        # 2. Doctor blocked from admin billing dashboard & bill creation
        self.client.login(username='dr_billing_tester', password='DoctorPassword@123')
        res_doc_dash = self.client.get(reverse('admin_billing_dashboard'))
        self.assertEqual(res_doc_dash.status_code, 302)
        self.assertEqual(res_doc_dash.url, reverse('access_denied'))

        res_doc_create = self.client.get(reverse('bill_create'))
        self.assertEqual(res_doc_create.status_code, 302)
        self.assertEqual(res_doc_create.url, reverse('access_denied'))

        # 3. Patient blocked from admin billing dashboard & bill creation
        self.client.login(username='patient1_billing', password='PatientPassword@123')
        res_pat_dash = self.client.get(reverse('admin_billing_dashboard'))
        self.assertEqual(res_pat_dash.status_code, 302)
        self.assertEqual(res_pat_dash.url, reverse('access_denied'))

        res_pat_create = self.client.get(reverse('bill_create'))
        self.assertEqual(res_pat_create.status_code, 302)
        self.assertEqual(res_pat_create.url, reverse('access_denied'))

        # 4. Admin permitted
        self.client.login(username='admin_billing_tester', password='AdminPassword@123')
        res_admin = self.client.get(reverse('admin_billing_dashboard'))
        self.assertEqual(res_admin.status_code, 200)

    # --------------------------------------------------------------------------
    # 10. PRINTABLE RECEIPT RENDERING & VERIFICATION
    # --------------------------------------------------------------------------
    def test_printable_receipt_rendering(self):
        """Receipt renders hospital name, receipt reference, bill details, and patient info."""
        bill = Bill.objects.create(
            bill_number='INV-PRINT-01',
            patient=self.patient1,
            appointment=self.appointment1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('350.00'),
            other_charges=Decimal('150.00'),
            total_amount=Decimal('1000.00')
        )
        payment = Payment.objects.create(
            bill=bill,
            amount_paid=Decimal('1000.00'),
            payment_method='CARD',
            transaction_reference='RCPT-CARD-999',
            notes='Visa settlement',
            payment_status='SUCCESSFUL'
        )
        bill.update_payment_status()

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')
        response = self.client.get(reverse('payment_receipt', kwargs={'pk': payment.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'LIFECARE HOSPITAL')
        self.assertContains(response, 'RCPT-CARD-999')
        self.assertContains(response, 'INV-PRINT-01')
        self.assertContains(response, 'Alice Smith')
        self.assertContains(response, 'PAT-BILL-01')
        self.assertContains(response, '₹1000.00')
        self.assertContains(response, 'Card')
        self.assertContains(response, 'window.print()')

    # --------------------------------------------------------------------------
    # 11. BILL CHARGES EDIT & SYNCHRONIZATION
    # --------------------------------------------------------------------------
    def test_bill_charges_edit_and_recalculation(self):
        """Admin can edit bill charges; total recalculates and payment status synchronizes."""
        bill = Bill.objects.create(
            bill_number='INV-EDIT-01',
            patient=self.patient1,
            consultation_fee=Decimal('500.00'),
            medicine_charges=Decimal('200.00'),
            other_charges=Decimal('100.00'),
            total_amount=Decimal('800.00')
        )
        Payment.objects.create(
            bill=bill,
            amount_paid=Decimal('500.00'),
            payment_method='CASH',
            transaction_reference='CASH-EDIT-01',
            payment_status='SUCCESSFUL'
        )
        bill.update_payment_status()
        self.assertEqual(bill.payment_status, 'PARTIAL')

        self.client.login(username='admin_billing_tester', password='AdminPassword@123')

        # Edit charges: increase other_charges by 200 -> new total 1000
        response = self.client.post(reverse('bill_edit', kwargs={'pk': bill.pk}), {
            'consultation_fee': '500.00',
            'medicine_charges': '200.00',
            'other_charges': '300.00',
        })
        self.assertEqual(response.status_code, 302)
        bill.refresh_from_db()
        self.assertEqual(bill.total_amount, Decimal('1000.00'))
        self.assertEqual(bill.total_paid, Decimal('500.00'))
        self.assertEqual(bill.balance_due, Decimal('500.00'))
        self.assertEqual(bill.payment_status, 'PARTIAL')

        # Cannot reduce total below already paid amount (500)
        res_invalid = self.client.post(reverse('bill_edit', kwargs={'pk': bill.pk}), {
            'consultation_fee': '100.00',
            'medicine_charges': '100.00',
            'other_charges': '100.00',  # sum = 300 < 500 paid
        })
        self.assertEqual(res_invalid.status_code, 200)
        self.assertFormError(
            res_invalid.context['form'],
            'other_charges',
            "New total amount (₹300.00) cannot be less than total amount already paid (₹500.00)."
        )

    # --------------------------------------------------------------------------
    # 12. SMART ROUTER NAVIGATION
    # --------------------------------------------------------------------------
    def test_smart_billing_router(self):
        """Billing router routes Admin to Admin Billing Dashboard and Patient to My Bills."""
        # 1. Admin router
        self.client.login(username='admin_billing_tester', password='AdminPassword@123')
        res_admin = self.client.get(reverse('billing_router'))
        self.assertEqual(res_admin.status_code, 302)
        self.assertEqual(res_admin.url, reverse('admin_billing_dashboard'))

        # 2. Patient router
        self.client.login(username='patient1_billing', password='PatientPassword@123')
        res_pat = self.client.get(reverse('billing_router'))
        self.assertEqual(res_pat.status_code, 302)
        self.assertEqual(res_pat.url, reverse('patient_bill_list'))

        # 3. Doctor router -> access denied
        self.client.login(username='dr_billing_tester', password='DoctorPassword@123')
        res_doc = self.client.get(reverse('billing_router'))
        self.assertEqual(res_doc.status_code, 302)
        self.assertEqual(res_doc.url, reverse('access_denied'))
