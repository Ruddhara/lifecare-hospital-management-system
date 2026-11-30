from datetime import date, time, timedelta
from decimal import Decimal
from django.db import IntegrityError
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from doctors.models import Doctor
from patients.models import Patient
from pharmacy.models import Medicine
from appointments.models import Appointment, Prescription, PrescriptionItem


class ElectronicPrescriptionSystemTests(TestCase):
    """
    Automated integration and unit test suite covering all 10 Phase 7 requirements:
    1. Doctor creates a prescription.
    2. Multiple medicines can be added.
    3. Prescription is linked to the correct appointment.
    4. Another doctor cannot modify the prescription.
    5. Patient can view their own prescription.
    6. Patient cannot access another patient's prescription.
    7. Admin can view all prescriptions.
    8. PDF generation works.
    9. Invalid prescription data is rejected.
    10. Existing appointments and records remain intact.
    """

    def setUp(self):
        self.client = Client()

        # 1. Administrator User
        self.admin_user = CustomUser.objects.create_user(
            username='admin_rx_test',
            email='admin_rx@lifecare.test',
            password='AdminPassword@123',
            role='ADMIN',
            is_staff=True
        )

        # 2. Doctor 1 (Cardiology)
        self.doc_user_1 = CustomUser.objects.create_user(
            username='doc_watson',
            first_name='John',
            last_name='Watson',
            email='watson@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor_1 = Doctor.objects.create(
            user=self.doc_user_1,
            doctor_id='DOC-011',
            specialization='Cardiology',
            qualification='MBBS, MD',
            experience=10,
            consultation_fee=Decimal('500.00'),
            department='Cardiology',
            phone_number='1112223333',
            availability_status=True
        )

        # 3. Doctor 2 (General Medicine)
        self.doc_user_2 = CustomUser.objects.create_user(
            username='doc_strange',
            first_name='Stephen',
            last_name='Strange',
            email='strange@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor_2 = Doctor.objects.create(
            user=self.doc_user_2,
            doctor_id='DOC-012',
            specialization='General Medicine',
            qualification='MBBS, MD',
            experience=15,
            consultation_fee=Decimal('600.00'),
            department='General Medicine',
            phone_number='4445556666',
            availability_status=True
        )

        # 4. Patient 1 (Alice)
        self.pat_user_1 = CustomUser.objects.create_user(
            username='pat_clara',
            first_name='Clara',
            last_name='Oswald',
            email='clara@patient.test',
            password='PatientPassword@123',
            role='PATIENT'
        )
        self.patient_1 = Patient.objects.create(
            user=self.pat_user_1,
            patient_id='PAT-011',
            date_of_birth=date(1992, 4, 10),
            gender='F',
            blood_group='B+',
            phone_number='7778889999',
            emergency_contact='1110002222',
            address='77 St. John Street'
        )

        # 5. Patient 2 (Bob)
        self.pat_user_2 = CustomUser.objects.create_user(
            username='pat_rory',
            first_name='Rory',
            last_name='Williams',
            email='rory@patient.test',
            password='PatientPassword@123',
            role='PATIENT'
        )
        self.patient_2 = Patient.objects.create(
            user=self.pat_user_2,
            patient_id='PAT-012',
            date_of_birth=date(1989, 2, 14),
            gender='M',
            blood_group='O-',
            phone_number='3334445555',
            emergency_contact='6667778888',
            address='14 Leadworth Lane'
        )

        # 6. Pharmacy Medicines
        self.med_1 = Medicine.objects.create(
            name='Amoxicillin 500mg',
            category='Antibiotic',
            manufacturer='Pfizer Laboratories',
            batch_number='TEST-AMX-001',
            quantity=100,
            unit_price=Decimal('15.00'),
            expiry_date=date.today() + timedelta(days=300),
            minimum_stock_level=10
        )
        self.med_2 = Medicine.objects.create(
            name='Paracetamol 650mg',
            category='Analgesic',
            manufacturer='GSK',
            batch_number='TEST-PCM-002',
            quantity=200,
            unit_price=Decimal('5.00'),
            expiry_date=date.today() + timedelta(days=300),
            minimum_stock_level=20
        )
        self.med_3 = Medicine.objects.create(
            name='Cetirizine 10mg',
            category='Antihistamine',
            manufacturer='Sun Pharma',
            batch_number='TEST-CTZ-003',
            quantity=150,
            unit_price=Decimal('7.00'),
            expiry_date=date.today() + timedelta(days=300),
            minimum_stock_level=15
        )

        # 7. Completed Consultation for Doctor 1 & Patient 1
        self.today = timezone.now().date()
        self.appointment_1 = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.today,
            appointment_time=time(10, 0, 0),
            reason_for_visit='Bacterial pharyngitis symptoms',
            symptoms='Sore throat, fever 101F, difficulty swallowing',
            status='COMPLETED'
        )

        # 8. Approved Consultation for Doctor 2 & Patient 2
        self.appointment_2 = Appointment.objects.create(
            patient=self.patient_2,
            doctor=self.doctor_2,
            appointment_date=self.today,
            appointment_time=time(11, 0, 0),
            reason_for_visit='Seasonal allergic rhinitis',
            symptoms='Sneezing, nasal congestion',
            status='APPROVED'
        )

    # --------------------------------------------------------------------------
    # Scenario 1: Doctor creates a prescription
    # --------------------------------------------------------------------------
    def test_01_doctor_creates_prescription(self):
        self.client.force_login(self.doc_user_1)
        url = reverse('prescription_create', kwargs={'appointment_id': self.appointment_1.pk})

        post_data = {
            'prescription_date': self.today.isoformat(),
            'diagnosis': 'Acute Streptococcal Pharyngitis',
            'symptoms': 'Sore throat, fever, tonsillar exudate',
            'instructions': 'Drink plenty of warm fluids, salt water gargles 3 times daily, complete antibiotic course.',
            'medicine_id[]': [str(self.med_1.id)],
            'dosage[]': ['500mg'],
            'frequency[]': ['Thrice daily (1-1-1)'],
            'duration[]': ['7 Days'],
            'special_instructions[]': ['Take after food with water'],
        }

        response = self.client.post(url, data=post_data)
        self.assertEqual(response.status_code, 302)

        # Verify Prescription created in DB
        rx = Prescription.objects.filter(appointment=self.appointment_1).first()
        self.assertIsNotNone(rx)
        self.assertEqual(rx.doctor, self.doctor_1)
        self.assertEqual(rx.patient, self.patient_1)
        self.assertEqual(rx.diagnosis, 'Acute Streptococcal Pharyngitis')
        self.assertEqual(rx.items.count(), 1)
        self.assertEqual(rx.items.first().medicine, self.med_1)

    # --------------------------------------------------------------------------
    # Scenario 2: Multiple medicines can be added
    # --------------------------------------------------------------------------
    def test_02_multiple_medicines_can_be_added(self):
        self.client.force_login(self.doc_user_1)
        url = reverse('prescription_create', kwargs={'appointment_id': self.appointment_1.pk})

        post_data = {
            'prescription_date': self.today.isoformat(),
            'diagnosis': 'Upper Respiratory Tract Infection with Fever and Allergy',
            'symptoms': 'Fever, cough, runny nose',
            'instructions': 'Adequate bed rest, avoid chilled beverages.',
            'medicine_id[]': [str(self.med_1.id), str(self.med_2.id), str(self.med_3.id)],
            'dosage[]': ['500mg', '650mg', '10mg'],
            'frequency[]': ['Thrice daily (1-1-1)', 'Twice daily (1-0-1)', 'Once daily (0-0-1)'],
            'duration[]': ['5 Days', '3 Days', '5 Days'],
            'special_instructions[]': ['After meals', 'Take if temperature > 100F', 'Take at bedtime'],
        }

        response = self.client.post(url, data=post_data)
        self.assertEqual(response.status_code, 302)

        rx = Prescription.objects.get(appointment=self.appointment_1)
        self.assertEqual(rx.items.count(), 3)
        item_medicines = list(rx.items.values_list('medicine__name', flat=True))
        self.assertIn('Amoxicillin 500mg', item_medicines)
        self.assertIn('Paracetamol 650mg', item_medicines)
        self.assertIn('Cetirizine 10mg', item_medicines)

    # --------------------------------------------------------------------------
    # Scenario 3: Prescription is linked to the correct appointment
    # --------------------------------------------------------------------------
    def test_03_prescription_linked_to_correct_appointment(self):
        rx = Prescription.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment=self.appointment_1,
            diagnosis='Pharyngitis Evaluation',
            prescription_date=self.today
        )
        PrescriptionItem.objects.create(
            prescription=rx,
            medicine=self.med_1,
            dosage='500mg',
            frequency='Twice daily',
            duration='5 Days'
        )

        # Verify OneToOne relationship integrity
        self.assertEqual(self.appointment_1.prescription, rx)
        self.assertEqual(rx.appointment, self.appointment_1)

        # Attempting duplicate creation for same appointment is blocked at view level
        self.client.force_login(self.doc_user_1)
        url = reverse('prescription_create', kwargs={'appointment_id': self.appointment_1.pk})
        response = self.client.get(url)
        # Should redirect to existing prescription detail
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('prescription_detail', kwargs={'pk': rx.pk}))

    # --------------------------------------------------------------------------
    # Scenario 4: Another doctor cannot modify the prescription
    # --------------------------------------------------------------------------
    def test_04_another_doctor_cannot_modify_prescription(self):
        rx = Prescription.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment=self.appointment_1,
            diagnosis='Private Cardiology Plan',
            prescription_date=self.today
        )

        # Doctor 2 logs in
        self.client.force_login(self.doc_user_2)

        # Doctor 2 attempts GET on edit page
        edit_url = reverse('prescription_edit', kwargs={'pk': rx.pk})
        response_get = self.client.get(edit_url)
        self.assertEqual(response_get.status_code, 302)
        self.assertEqual(response_get.url, reverse('access_denied'))

        # Doctor 2 attempts POST to overwrite Doctor 1's prescription
        response_post = self.client.post(edit_url, data={'diagnosis': 'Tampered diagnosis'})
        self.assertEqual(response_post.status_code, 302)
        self.assertEqual(response_post.url, reverse('access_denied'))

        # Verify prescription was not modified
        rx.refresh_from_db()
        self.assertEqual(rx.diagnosis, 'Private Cardiology Plan')

    # --------------------------------------------------------------------------
    # Scenario 5: Patient can view their own prescription
    # --------------------------------------------------------------------------
    def test_05_patient_can_view_their_own_prescription(self):
        rx = Prescription.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment=self.appointment_1,
            diagnosis='Verified Strep Throat',
            prescription_date=self.today
        )
        PrescriptionItem.objects.create(
            prescription=rx,
            medicine=self.med_1,
            dosage='500mg',
            frequency='Twice daily',
            duration='7 Days'
        )

        # Patient Clara logs in
        self.client.force_login(self.pat_user_1)

        # 1. Patient Prescription Repository
        list_resp = self.client.get(reverse('patient_prescription_list'))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, f'#RX-{rx.id:05d}')
        self.assertContains(list_resp, 'Verified Strep Throat')
        self.assertContains(list_resp, 'Amoxicillin 500mg')

        # 2. Patient Detail View
        detail_resp = self.client.get(reverse('prescription_detail', kwargs={'pk': rx.pk}))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'Amoxicillin 500mg')
        self.assertContains(detail_resp, 'Twice daily')

    # --------------------------------------------------------------------------
    # Scenario 6: Patient cannot access another patient's prescription
    # --------------------------------------------------------------------------
    def test_06_patient_cannot_access_another_patient_prescription(self):
        # Clara's prescription
        rx_clara = Prescription.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment=self.appointment_1,
            diagnosis='Clara Confidential Clinical Dossier',
            prescription_date=self.today
        )

        # Patient Rory logs in
        self.client.force_login(self.pat_user_2)

        # Rory's list should NOT contain Clara's prescription
        rory_list = self.client.get(reverse('patient_prescription_list'))
        self.assertEqual(rory_list.status_code, 200)
        self.assertNotContains(rory_list, 'Clara Confidential Clinical Dossier')

        # Rory attempts direct ID URL access to Clara's prescription
        detail_resp = self.client.get(reverse('prescription_detail', kwargs={'pk': rx_clara.pk}))
        self.assertEqual(detail_resp.status_code, 302)
        self.assertEqual(detail_resp.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # Scenario 7: Admin can view all prescriptions
    # --------------------------------------------------------------------------
    def test_07_admin_can_view_all_prescriptions(self):
        rx1 = Prescription.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment=self.appointment_1,
            diagnosis='Clara Cardiac Review',
            prescription_date=self.today
        )
        rx2 = Prescription.objects.create(
            patient=self.patient_2,
            doctor=self.doctor_2,
            appointment=self.appointment_2,
            diagnosis='Rory Allergy Review',
            prescription_date=self.today
        )

        self.client.force_login(self.admin_user)

        # Admin Master Directory
        dir_resp = self.client.get(reverse('admin_prescription_list'))
        self.assertEqual(dir_resp.status_code, 200)
        self.assertContains(dir_resp, 'Clara Cardiac Review')
        self.assertContains(dir_resp, 'Rory Allergy Review')

        # Admin detail chart access
        detail_1 = self.client.get(reverse('prescription_detail', kwargs={'pk': rx1.pk}))
        self.assertEqual(detail_1.status_code, 200)
        detail_2 = self.client.get(reverse('prescription_detail', kwargs={'pk': rx2.pk}))
        self.assertEqual(detail_2.status_code, 200)

    # --------------------------------------------------------------------------
    # Scenario 8: PDF generation works
    # --------------------------------------------------------------------------
    def test_08_pdf_generation_works(self):
        rx = Prescription.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment=self.appointment_1,
            diagnosis='Bronchial Asthma & Cough',
            prescription_date=self.today
        )
        PrescriptionItem.objects.create(
            prescription=rx,
            medicine=self.med_1,
            dosage='500mg',
            frequency='Twice daily',
            duration='5 Days'
        )

        # Patient requests PDF
        self.client.force_login(self.pat_user_1)
        pdf_resp = self.client.get(reverse('prescription_pdf', kwargs={'pk': rx.pk}))

        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        # Check standard PDF binary magic bytes %PDF
        self.assertTrue(pdf_resp.content.startswith(b'%PDF'))
        self.assertGreater(len(pdf_resp.content), 500)

        # Unauthorized Patient 2 is blocked from downloading Clara's PDF
        self.client.force_login(self.pat_user_2)
        unauth_pdf_resp = self.client.get(reverse('prescription_pdf', kwargs={'pk': rx.pk}))
        self.assertEqual(unauth_pdf_resp.status_code, 302)
        self.assertEqual(unauth_pdf_resp.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # Scenario 9: Invalid prescription data is rejected
    # --------------------------------------------------------------------------
    def test_09_invalid_prescription_data_rejected(self):
        self.client.force_login(self.doc_user_1)
        url = reverse('prescription_create', kwargs={'appointment_id': self.appointment_1.pk})

        # 1. Missing diagnosis
        empty_diag_data = {
            'prescription_date': self.today.isoformat(),
            'diagnosis': '',
            'medicine_id[]': [str(self.med_1.id)],
            'dosage[]': ['500mg'],
            'frequency[]': ['Twice daily'],
            'duration[]': ['5 Days'],
        }
        resp1 = self.client.post(url, data=empty_diag_data)
        self.assertEqual(resp1.status_code, 200)
        self.assertTrue('diagnosis' in resp1.context['form'].errors)

        # 2. No medicine rows submitted
        no_med_data = {
            'prescription_date': self.today.isoformat(),
            'diagnosis': 'Valid Diagnosis',
            'medicine_id[]': [],
        }
        resp2 = self.client.post(url, data=no_med_data)
        self.assertEqual(resp2.status_code, 200)
        # Verify no prescription was created
        self.assertFalse(Prescription.objects.filter(appointment=self.appointment_1).exists())

    # --------------------------------------------------------------------------
    # Scenario 10: Existing appointments and records remain intact
    # --------------------------------------------------------------------------
    def test_10_existing_appointments_and_records_remain_intact(self):
        # Baseline counts
        baseline_docs = Doctor.objects.count()
        baseline_pats = Patient.objects.count()
        baseline_appts = Appointment.objects.count()
        baseline_meds = Medicine.objects.count()

        # Doctor 2 issues prescription for Appointment 2
        self.client.force_login(self.doc_user_2)
        url = reverse('prescription_create', kwargs={'appointment_id': self.appointment_2.pk})
        post_data = {
            'prescription_date': self.today.isoformat(),
            'diagnosis': 'Seasonal Rhinitis Management',
            'medicine_id[]': [str(self.med_3.id)],
            'dosage[]': ['10mg'],
            'frequency[]': ['Once daily at bedtime'],
            'duration[]': ['10 Days'],
        }
        resp = self.client.post(url, data=post_data)
        self.assertEqual(resp.status_code, 302)

        # Confirm appointment was safely completed without breaking existing fields
        self.appointment_2.refresh_from_db()
        self.assertEqual(self.appointment_2.status, 'COMPLETED')
        self.assertEqual(self.appointment_2.patient, self.patient_2)
        self.assertEqual(self.appointment_2.doctor, self.doctor_2)

        # Confirm baseline entities were preserved intact
        self.assertEqual(Doctor.objects.count(), baseline_docs)
        self.assertEqual(Patient.objects.count(), baseline_pats)
        self.assertEqual(Appointment.objects.count(), baseline_appts)
        self.assertEqual(Medicine.objects.count(), baseline_meds)
