from datetime import date, timedelta, time
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from doctors.models import Doctor
from patients.models import Patient
from appointments.models import Appointment, Prescription, PrescriptionItem
from pharmacy.models import Medicine


class PharmacyManagementSystemTests(TestCase):
    """
    Test suite for Hospital Pharmacy Management & Dispensary Interface:
    1. Admin can access pharmacy inventory dashboard.
    2. Non-admin roles (doctor, patient) and anonymous users are blocked.
    3. All existing medicine records are displayed with details and stock status.
    4. Search functionality filters by name, batch number, manufacturer, or category.
    5. Category and stock-status filters work correctly.
    6. Admin can register a new medicine (with batch uniqueness validation).
    7. Admin can view medicine dossier and edit medicine details.
    8. Safe deletion protection prevents deleting medicines linked to prescriptions.
    9. Unlinked medicines can be safely deleted.
    10. Low stock and expired warnings are accurately computed and displayed.
    11. Main dashboard sidebar link directs to the hospital pharmacy interface.
    """

    def setUp(self):
        self.client = Client()

        # 1. Administrator User
        self.admin_user = CustomUser.objects.create_user(
            username='admin_pharmacy_tester',
            email='admin_pharm@lifecare.test',
            password='AdminPassword@123',
            role='ADMIN',
            is_staff=True
        )

        # 2. Doctor User
        self.doc_user = CustomUser.objects.create_user(
            username='doctor_pharmacy_tester',
            email='doc_pharm@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor = Doctor.objects.create(
            user=self.doc_user,
            doctor_id='DOC-PHARM-01',
            specialization='Pharmacotherapy',
            qualification='MBBS, MD',
            experience=8,
            consultation_fee=Decimal('400.00'),
            department='General Medicine',
            phone_number='1234509876',
            availability_status=True
        )

        # 3. Patient User
        self.patient_user = CustomUser.objects.create_user(
            username='patient_pharmacy_tester',
            email='pat_pharm@lifecare.test',
            password='PatientPassword@123',
            role='PATIENT'
        )
        self.patient = Patient.objects.create(
            user=self.patient_user,
            patient_id='PAT-PHARM-01',
            date_of_birth=date(1996, 6, 20),
            gender='MALE',
            blood_group='A+',
            phone_number='9876012345',
            emergency_contact='9876099999',
            address='74 Green Street'
        )

        # 4. Standard sample medicines with diverse stock & expiry states
        self.future_date = timezone.now().date() + timedelta(days=365)
        self.past_date = timezone.now().date() - timedelta(days=30)

        # In-stock healthy medicine
        self.med_healthy = Medicine.objects.create(
            name='Amoxicillin 500mg',
            category='Antibiotic',
            manufacturer='Pfizer Laboratories',
            batch_number='AMX-TEST-001',
            quantity=250,
            unit_price=Decimal('15.50'),
            minimum_stock_level=20,
            expiry_date=self.future_date,
            description='Broad-spectrum antibiotic.'
        )

        # Low stock medicine (quantity <= minimum_stock_level)
        self.med_low = Medicine.objects.create(
            name='Atorvastatin 20mg',
            category='Cardiovascular / Statin',
            manufacturer='Novartis',
            batch_number='ATV-TEST-002',
            quantity=10,
            unit_price=Decimal('22.00'),
            minimum_stock_level=25,
            expiry_date=self.future_date,
            description='Cholesterol lowering statin.'
        )

        # Out of stock medicine (quantity == 0)
        self.med_out = Medicine.objects.create(
            name='Paracetamol 650mg',
            category='Analgesic / Antipyretic',
            manufacturer='GSK',
            batch_number='PCM-TEST-003',
            quantity=0,
            unit_price=Decimal('5.00'),
            minimum_stock_level=50,
            expiry_date=self.future_date,
            description='Fever and pain reducer.'
        )

        # Expired medicine
        self.med_expired = Medicine.objects.create(
            name='Cetirizine 10mg',
            category='Antihistamine',
            manufacturer='Sun Pharma',
            batch_number='CTZ-TEST-004',
            quantity=100,
            unit_price=Decimal('6.50'),
            minimum_stock_level=15,
            expiry_date=self.past_date,
            description='Allergy relief antihistamine.'
        )

    # --------------------------------------------------------------------------
    # 1. Access Control Tests
    # --------------------------------------------------------------------------
    def test_admin_can_access_pharmacy_dashboard(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('medicine_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Hospital Pharmacy & Medicine Inventory')
        self.assertContains(response, 'Amoxicillin 500mg')
        self.assertContains(response, 'AMX-TEST-001')

    def test_non_admin_blocked_from_pharmacy(self):
        # Patient blocked
        self.client.force_login(self.patient_user)
        response_pat = self.client.get(reverse('medicine_list'))
        self.assertEqual(response_pat.status_code, 302)
        self.assertEqual(response_pat.url, reverse('access_denied'))

        # Doctor blocked
        self.client.force_login(self.doc_user)
        response_doc = self.client.get(reverse('medicine_list'))
        self.assertEqual(response_doc.status_code, 302)
        self.assertEqual(response_doc.url, reverse('access_denied'))

        # Anonymous visitor redirected to login
        self.client.logout()
        response_anon = self.client.get(reverse('medicine_list'))
        self.assertEqual(response_anon.status_code, 302)
        self.assertIn('/login/', response_anon.url)

    # --------------------------------------------------------------------------
    # 2. Inventory Display & Status Warnings
    # --------------------------------------------------------------------------
    def test_pharmacy_dashboard_displays_all_medicines_and_warnings(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('medicine_list'))
        self.assertEqual(response.status_code, 200)

        # Verify all 4 test medicines appear
        self.assertContains(response, 'Amoxicillin 500mg')
        self.assertContains(response, 'Atorvastatin 20mg')
        self.assertContains(response, 'Paracetamol 650mg')
        self.assertContains(response, 'Cetirizine 10mg')

        # Check stock status badges
        self.assertContains(response, 'In Stock')
        self.assertContains(response, 'Low Stock')
        self.assertContains(response, 'Out of Stock')
        self.assertContains(response, 'Expired')

        # Check warning counters in context
        self.assertEqual(response.context['total_medicines'], 4)
        self.assertEqual(response.context['low_stock_count'], 1)
        self.assertEqual(response.context['out_of_stock_count'], 1)
        self.assertEqual(response.context['expired_count'], 1)

    # --------------------------------------------------------------------------
    # 3. Search & Filter Tests
    # --------------------------------------------------------------------------
    def test_search_medicines_by_name_and_batch(self):
        self.client.force_login(self.admin_user)

        # Search by name
        resp_name = self.client.get(reverse('medicine_list') + '?q=Amoxicillin')
        self.assertEqual(resp_name.status_code, 200)
        self.assertContains(resp_name, 'Amoxicillin 500mg')
        self.assertNotContains(resp_name, 'Atorvastatin 20mg')

        # Search by batch number
        resp_batch = self.client.get(reverse('medicine_list') + '?q=ATV-TEST-002')
        self.assertEqual(resp_batch.status_code, 200)
        self.assertContains(resp_batch, 'Atorvastatin 20mg')
        self.assertNotContains(resp_batch, 'Amoxicillin 500mg')

    def test_filter_medicines_by_category_and_stock_status(self):
        self.client.force_login(self.admin_user)

        # Filter by Category
        resp_cat = self.client.get(reverse('medicine_list') + '?category=Antibiotic')
        self.assertEqual(resp_cat.status_code, 200)
        self.assertContains(resp_cat, 'Amoxicillin 500mg')
        self.assertNotContains(resp_cat, 'Paracetamol 650mg')

        # Filter by Low Stock
        resp_low = self.client.get(reverse('medicine_list') + '?status=low')
        self.assertEqual(resp_low.status_code, 200)
        self.assertContains(resp_low, 'Atorvastatin 20mg')
        self.assertNotContains(resp_low, 'Amoxicillin 500mg')

        # Filter by Expired
        resp_exp = self.client.get(reverse('medicine_list') + '?status=expired')
        self.assertEqual(resp_exp.status_code, 200)
        self.assertContains(resp_exp, 'Cetirizine 10mg')
        self.assertNotContains(resp_exp, 'Amoxicillin 500mg')

    # --------------------------------------------------------------------------
    # 4. Add Medicine Tests
    # --------------------------------------------------------------------------
    def test_admin_can_add_new_medicine(self):
        self.client.force_login(self.admin_user)
        post_data = {
            'name': 'Metformin 850mg',
            'category': 'Antidiabetic',
            'manufacturer': 'Merck Healthcare',
            'batch_number': 'MET-TEST-850',
            'quantity': 300,
            'unit_price': '10.50',
            'minimum_stock_level': 40,
            'expiry_date': (timezone.now().date() + timedelta(days=400)).isoformat(),
            'description': 'Oral antihyperglycemic agent.',
        }
        response = self.client.post(reverse('medicine_create'), data=post_data)
        self.assertEqual(response.status_code, 302)

        # Verify record created in database
        med = Medicine.objects.filter(batch_number='MET-TEST-850').first()
        self.assertIsNotNone(med)
        self.assertEqual(med.name, 'Metformin 850mg')
        self.assertEqual(med.quantity, 300)
        self.assertEqual(med.unit_price, Decimal('10.50'))

    def test_duplicate_batch_number_rejected(self):
        self.client.force_login(self.admin_user)
        duplicate_data = {
            'name': 'Duplicate Amoxicillin',
            'category': 'Antibiotic',
            'manufacturer': 'Another Pharma',
            'batch_number': 'AMX-TEST-001',  # already exists
            'quantity': 100,
            'unit_price': '15.00',
            'minimum_stock_level': 20,
            'expiry_date': self.future_date.isoformat(),
            'description': '',
        }
        response = self.client.post(reverse('medicine_create'), data=duplicate_data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue('batch_number' in response.context['form'].errors)

    # --------------------------------------------------------------------------
    # 5. Detail & Edit Medicine Tests
    # --------------------------------------------------------------------------
    def test_admin_can_view_and_edit_medicine(self):
        self.client.force_login(self.admin_user)

        # Detail View
        detail_url = reverse('medicine_detail', kwargs={'pk': self.med_healthy.pk})
        resp_detail = self.client.get(detail_url)
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'Amoxicillin 500mg')
        self.assertContains(resp_detail, 'Pharmaceutical Specifications')

        # Edit View
        edit_url = reverse('medicine_edit', kwargs={'pk': self.med_healthy.pk})
        edit_data = {
            'name': 'Amoxicillin 500mg (Updated)',
            'category': 'Antibiotic',
            'manufacturer': 'Pfizer Laboratories',
            'batch_number': 'AMX-TEST-001',
            'quantity': 500,  # Restocked
            'unit_price': '18.00',
            'minimum_stock_level': 30,
            'expiry_date': self.future_date.isoformat(),
            'description': 'Updated storage advice.',
        }
        resp_edit = self.client.post(edit_url, data=edit_data)
        self.assertEqual(resp_edit.status_code, 302)

        self.med_healthy.refresh_from_db()
        self.assertEqual(self.med_healthy.name, 'Amoxicillin 500mg (Updated)')
        self.assertEqual(self.med_healthy.quantity, 500)
        self.assertEqual(self.med_healthy.unit_price, Decimal('18.00'))

    # --------------------------------------------------------------------------
    # 6. Safe Deletion & Prescription Protection Tests
    # --------------------------------------------------------------------------
    def test_unreferenced_medicine_can_be_deleted(self):
        self.client.force_login(self.admin_user)
        med_to_delete = Medicine.objects.create(
            name='Temporary Medicine',
            category='Other',
            manufacturer='Test Lab',
            batch_number='TMP-TEST-999',
            quantity=50,
            unit_price=Decimal('5.00'),
            minimum_stock_level=10,
            expiry_date=self.future_date
        )

        delete_url = reverse('medicine_delete', kwargs={'pk': med_to_delete.pk})
        response = self.client.post(delete_url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Medicine.objects.filter(pk=med_to_delete.pk).exists())

    def test_medicine_with_prescriptions_cannot_be_deleted(self):
        # Create an appointment and prescription linking to med_healthy
        appt = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=timezone.now().date(),
            appointment_time=time(10, 0, 0),
            reason_for_visit='Infection check',
            status='COMPLETED'
        )
        rx = Prescription.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment=appt,
            diagnosis='Bacterial Infection',
            prescription_date=timezone.now().date()
        )
        PrescriptionItem.objects.create(
            prescription=rx,
            medicine=self.med_healthy,
            dosage='500mg',
            frequency='Twice daily',
            duration='5 Days'
        )

        self.client.force_login(self.admin_user)
        delete_url = reverse('medicine_delete', kwargs={'pk': self.med_healthy.pk})

        # GET confirmation view warns about clinical history
        resp_get = self.client.get(delete_url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, 'Clinical History Protected Record')
        self.assertContains(resp_get, 'Cannot Permanently Delete')

        # Direct POST attempt refuses deletion
        resp_post = self.client.post(delete_url)
        self.assertEqual(resp_post.status_code, 302)
        # Medicine still exists in database
        self.assertTrue(Medicine.objects.filter(pk=self.med_healthy.pk).exists())

    # --------------------------------------------------------------------------
    # 7. Sidebar Navigation Verification
    # --------------------------------------------------------------------------
    def test_sidebar_links_to_hospital_pharmacy_interface(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Confirm sidebar contains hospital pharmacy URL, NOT Django Admin
        pharmacy_url = reverse('medicine_list')
        self.assertContains(response, f'href="{pharmacy_url}"')
        self.assertNotContains(response, 'href="/admin/pharmacy/medicine/"')
