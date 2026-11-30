from datetime import date, time, timedelta
from decimal import Decimal
from django.db import IntegrityError
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from doctors.models import Doctor
from patients.models import Patient
from appointments.models import Appointment


class AppointmentManagementSystemTests(TestCase):
    """
    Automated integration and unit test suite covering all 12 Phase 6 requirements:
    1. Patient successfully books an appointment.
    2. Appointment is linked to correct patient and doctor.
    3. Past appointment booking is rejected.
    4. Duplicate time-slot booking is prevented.
    5. Doctor can view assigned appointments.
    6. Doctor cannot view another doctor's appointments.
    7. Doctor can approve or reject an appointment.
    8. Patient cannot access another patient's appointment.
    9. Admin can view all appointments.
    10. Unauthorized users are blocked.
    11. Cancellation and rescheduling work correctly.
    12. Existing records remain intact and deactivated doctors cannot be booked.
    """

    def setUp(self):
        self.client = Client()

        # 1. Administrator User
        self.admin_user = CustomUser.objects.create_user(
            username='admin_test',
            email='admin@lifecare.test',
            password='AdminPassword@123',
            role='ADMIN',
            is_staff=True
        )

        # 2. Doctor 1 (Cardiology)
        self.doc_user_1 = CustomUser.objects.create_user(
            username='doc_carter',
            first_name='John',
            last_name='Carter',
            email='carter@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor_1 = Doctor.objects.create(
            user=self.doc_user_1,
            doctor_id='DOC-001',
            specialization='Cardiology',
            qualification='MBBS, MD',
            experience=12,
            consultation_fee=Decimal('500.00'),
            department='Cardiology',
            phone_number='1234567890',
            availability_status=True
        )

        # 3. Doctor 2 (Neurology)
        self.doc_user_2 = CustomUser.objects.create_user(
            username='doc_house',
            first_name='Gregory',
            last_name='House',
            email='house@lifecare.test',
            password='DoctorPassword@123',
            role='DOCTOR'
        )
        self.doctor_2 = Doctor.objects.create(
            user=self.doc_user_2,
            doctor_id='DOC-002',
            specialization='Neurology',
            qualification='MBBS, DM',
            experience=18,
            consultation_fee=Decimal('750.00'),
            department='Neurology',
            phone_number='9876543210',
            availability_status=True
        )

        # 4. Patient 1
        self.pat_user_1 = CustomUser.objects.create_user(
            username='pat_alice',
            first_name='Alice',
            last_name='Smith',
            email='alice@patient.test',
            password='PatientPassword@123',
            role='PATIENT'
        )
        self.patient_1 = Patient.objects.create(
            user=self.pat_user_1,
            patient_id='PAT-001',
            date_of_birth=date(1990, 5, 15),
            gender='F',
            blood_group='A+',
            phone_number='5551234567',
            emergency_contact='5559876543',
            address='123 Baker Street'
        )

        # 5. Patient 2
        self.pat_user_2 = CustomUser.objects.create_user(
            username='pat_bob',
            first_name='Bob',
            last_name='Jones',
            email='bob@patient.test',
            password='PatientPassword@123',
            role='PATIENT'
        )
        self.patient_2 = Patient.objects.create(
            user=self.pat_user_2,
            patient_id='PAT-002',
            date_of_birth=date(1985, 8, 20),
            gender='M',
            blood_group='O+',
            phone_number='5557654321',
            emergency_contact='5551122334',
            address='456 Elm Avenue'
        )

        # Standard booking target date (tomorrow)
        self.tomorrow = timezone.now().date() + timedelta(days=1)
        self.target_time = time(10, 0, 0)
        self.target_time_str = '10:00:00'

    # --------------------------------------------------------------------------
    # Scenario 1: Patient successfully books an appointment
    # --------------------------------------------------------------------------
    def test_01_patient_successfully_books_appointment(self):
        self.client.force_login(self.pat_user_1)
        booking_data = {
            'doctor': self.doctor_1.pk,
            'appointment_date': self.tomorrow.isoformat(),
            'appointment_time': self.target_time_str,
            'reason_for_visit': 'Routine cardiovascular checkup',
            'symptoms': 'Mild shortness of breath during exertion'
        }
        response = self.client.post(reverse('appointment_book'), data=booking_data)
        
        # Should redirect to appointment detail or list
        self.assertEqual(response.status_code, 302)
        
        # Verify Appointment was created in DB
        appointment = Appointment.objects.filter(patient=self.patient_1, doctor=self.doctor_1).first()
        self.assertIsNotNone(appointment)
        self.assertEqual(appointment.status, 'PENDING')
        self.assertEqual(appointment.reason_for_visit, 'Routine cardiovascular checkup')
        self.assertEqual(appointment.appointment_date, self.tomorrow)
        self.assertEqual(appointment.appointment_time, self.target_time)

    # --------------------------------------------------------------------------
    # Scenario 2: Appointment is linked to correct patient and doctor
    # --------------------------------------------------------------------------
    def test_02_appointment_linked_to_correct_patient_and_doctor(self):
        self.client.force_login(self.pat_user_2)
        booking_data = {
            'doctor': self.doctor_2.pk,
            'appointment_date': self.tomorrow.isoformat(),
            'appointment_time': '11:30:00',
            'reason_for_visit': 'Neurological migraine consultation',
            'symptoms': 'Severe throbbing headache'
        }
        response = self.client.post(reverse('appointment_book'), data=booking_data)
        self.assertEqual(response.status_code, 302)

        appointment = Appointment.objects.get(patient=self.patient_2)
        self.assertEqual(appointment.patient, self.patient_2)
        self.assertEqual(appointment.patient.user.username, 'pat_bob')
        self.assertEqual(appointment.doctor, self.doctor_2)
        self.assertEqual(appointment.doctor.user.username, 'doc_house')

    # --------------------------------------------------------------------------
    # Scenario 3: Past appointment booking is rejected
    # --------------------------------------------------------------------------
    def test_03_past_appointment_booking_rejected(self):
        self.client.force_login(self.pat_user_1)
        yesterday = timezone.now().date() - timedelta(days=1)
        booking_data = {
            'doctor': self.doctor_1.pk,
            'appointment_date': yesterday.isoformat(),
            'appointment_time': '10:00:00',
            'reason_for_visit': 'Attempt past booking',
            'symptoms': 'None'
        }
        response = self.client.post(reverse('appointment_book'), data=booking_data)
        
        # Form should be redisplayed with errors (200 status)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'appointment_date',
            'Appointments cannot be booked for past dates. Please select today or a future date.'
        )
        
        # Verify no appointment was created
        self.assertFalse(Appointment.objects.filter(appointment_date=yesterday).exists())

    # --------------------------------------------------------------------------
    # Scenario 4: Duplicate time-slot booking is prevented
    # --------------------------------------------------------------------------
    def test_04_duplicate_time_slot_booking_prevented(self):
        # Existing active appointment with Doctor 1 at tomorrow 10:00 AM
        Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=self.target_time,
            reason_for_visit='First patient booking',
            status='PENDING'
        )

        # Patient 2 attempts to book same doctor at exact same slot
        self.client.force_login(self.pat_user_2)
        duplicate_data = {
            'doctor': self.doctor_1.pk,
            'appointment_date': self.tomorrow.isoformat(),
            'appointment_time': self.target_time_str,
            'reason_for_visit': 'Conflicting slot booking attempt',
            'symptoms': 'None'
        }
        response = self.client.post(reverse('appointment_book'), data=duplicate_data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue('appointment_time' in response.context['form'].errors)

        # Verify DB UniqueConstraint prevents forced duplicate insertion
        with self.assertRaises(IntegrityError):
            Appointment.objects.create(
                patient=self.patient_2,
                doctor=self.doctor_1,
                appointment_date=self.tomorrow,
                appointment_time=self.target_time,
                reason_for_visit='Bypassing form validation',
                status='APPROVED'
            )

    # --------------------------------------------------------------------------
    # Scenario 5: Doctor can view assigned appointments
    # --------------------------------------------------------------------------
    def test_05_doctor_can_view_assigned_appointments(self):
        today = timezone.now().date()
        appt_today = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=today,
            appointment_time=self.target_time,
            reason_for_visit='Cardio check today',
            status='PENDING'
        )
        appt_upcoming = Appointment.objects.create(
            patient=self.patient_2,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=time(14, 0, 0),
            reason_for_visit='Cardio check tomorrow',
            status='PENDING'
        )

        self.client.force_login(self.doc_user_1)
        # Default view (today)
        response_today = self.client.get(reverse('doctor_appointment_list'))
        self.assertEqual(response_today.status_code, 200)
        self.assertContains(response_today, 'Alice Smith')
        self.assertContains(response_today, 'Cardio check today')
        self.assertContains(response_today, f'#APT-{appt_today.id:05d}')

        # Upcoming tab
        response_upcoming = self.client.get(reverse('doctor_appointment_list') + '?tab=upcoming')
        self.assertEqual(response_upcoming.status_code, 200)
        self.assertContains(response_upcoming, 'Bob Jones')
        self.assertContains(response_upcoming, 'Cardio check tomorrow')
        self.assertContains(response_upcoming, f'#APT-{appt_upcoming.id:05d}')

    # --------------------------------------------------------------------------
    # Scenario 6: Doctor cannot view another doctor's appointments
    # --------------------------------------------------------------------------
    def test_06_doctor_cannot_view_another_doctor_appointments(self):
        # Appointment assigned specifically to Doctor 1
        appt_doc_1 = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=self.target_time,
            reason_for_visit='Private cardio consultation',
            status='PENDING'
        )

        # Doctor 2 logs in
        self.client.force_login(self.doc_user_2)

        # 1. Doctor 2 schedule must NOT list Doctor 1's appointment
        schedule_resp = self.client.get(reverse('doctor_appointment_list'))
        self.assertEqual(schedule_resp.status_code, 200)
        self.assertNotContains(schedule_resp, 'Private cardio consultation')

        # 2. Doctor 2 direct detail URL access must be blocked
        detail_resp = self.client.get(reverse('appointment_detail', kwargs={'pk': appt_doc_1.pk}))
        self.assertEqual(detail_resp.status_code, 302)
        self.assertEqual(detail_resp.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # Scenario 7: Doctor can approve or reject an appointment
    # --------------------------------------------------------------------------
    def test_07_doctor_can_approve_or_reject_appointment(self):
        appt = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=self.target_time,
            reason_for_visit='Evaluation needed',
            status='PENDING'
        )

        self.client.force_login(self.doc_user_1)

        # Test Approve
        approve_resp = self.client.post(reverse('appointment_approve', kwargs={'pk': appt.pk}))
        self.assertEqual(approve_resp.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'APPROVED')

        # Test Reject
        reject_resp = self.client.post(
            reverse('appointment_reject', kwargs={'pk': appt.pk}),
            data={'rejection_reason': 'Doctor will be attending an emergency surgical conference.'}
        )
        self.assertEqual(reject_resp.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'REJECTED')
        self.assertEqual(appt.rejection_reason, 'Doctor will be attending an emergency surgical conference.')

    # --------------------------------------------------------------------------
    # Scenario 8: Patient cannot access another patient's appointment
    # --------------------------------------------------------------------------
    def test_08_patient_cannot_access_another_patient_appointment(self):
        appt_alice = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=self.target_time,
            reason_for_visit='Confidential checkup',
            status='APPROVED'
        )

        # Patient Bob logs in
        self.client.force_login(self.pat_user_2)

        # Bob attempts to view Alice's appointment chart
        response = self.client.get(reverse('appointment_detail', kwargs={'pk': appt_alice.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('access_denied'))

        # Bob's appointment list must not contain Alice's details
        list_resp = self.client.get(reverse('patient_appointment_list'))
        self.assertEqual(list_resp.status_code, 200)
        self.assertNotContains(list_resp, 'Confidential checkup')

    # --------------------------------------------------------------------------
    # Scenario 9: Admin can view all appointments
    # --------------------------------------------------------------------------
    def test_09_admin_can_view_all_appointments(self):
        appt1 = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=self.target_time,
            reason_for_visit='Cardio checkup Alice',
            status='PENDING'
        )
        appt2 = Appointment.objects.create(
            patient=self.patient_2,
            doctor=self.doctor_2,
            appointment_date=self.tomorrow,
            appointment_time=time(14, 0, 0),
            reason_for_visit='Neuro checkup Bob',
            status='APPROVED'
        )

        self.client.force_login(self.admin_user)

        # 1. Admin Master Directory
        dir_resp = self.client.get(reverse('admin_appointment_list'))
        self.assertEqual(dir_resp.status_code, 200)
        self.assertContains(dir_resp, 'Cardio checkup Alice')
        self.assertContains(dir_resp, 'Neuro checkup Bob')

        # 2. Admin Detail Views for both
        detail_1 = self.client.get(reverse('appointment_detail', kwargs={'pk': appt1.pk}))
        self.assertEqual(detail_1.status_code, 200)
        detail_2 = self.client.get(reverse('appointment_detail', kwargs={'pk': appt2.pk}))
        self.assertEqual(detail_2.status_code, 200)

    # --------------------------------------------------------------------------
    # Scenario 10: Unauthorized users are blocked
    # --------------------------------------------------------------------------
    def test_10_unauthorized_users_blocked(self):
        # 1. Anonymous visitor redirected to login
        anon_resp = self.client.get(reverse('appointment_book'))
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn('/login/', anon_resp.url)

        # 2. Patient attempting admin directory -> Access Denied
        self.client.force_login(self.pat_user_1)
        pat_admin_resp = self.client.get(reverse('admin_appointment_list'))
        self.assertEqual(pat_admin_resp.status_code, 302)
        self.assertEqual(pat_admin_resp.url, reverse('access_denied'))

        # 3. Patient attempting doctor schedule -> Access Denied
        pat_doc_resp = self.client.get(reverse('doctor_appointment_list'))
        self.assertEqual(pat_doc_resp.status_code, 302)
        self.assertEqual(pat_doc_resp.url, reverse('access_denied'))

        # 4. Doctor attempting booking page -> Access Denied
        self.client.force_login(self.doc_user_1)
        doc_book_resp = self.client.get(reverse('appointment_book'))
        self.assertEqual(doc_book_resp.status_code, 302)
        self.assertEqual(doc_book_resp.url, reverse('access_denied'))

        # 5. Doctor attempting admin directory -> Access Denied
        doc_admin_resp = self.client.get(reverse('admin_appointment_list'))
        self.assertEqual(doc_admin_resp.status_code, 302)
        self.assertEqual(doc_admin_resp.url, reverse('access_denied'))

    # --------------------------------------------------------------------------
    # Scenario 11: Cancellation and rescheduling work correctly
    # --------------------------------------------------------------------------
    def test_11_cancellation_and_rescheduling_work_correctly(self):
        appt = Appointment.objects.create(
            patient=self.patient_1,
            doctor=self.doctor_1,
            appointment_date=self.tomorrow,
            appointment_time=self.target_time,
            reason_for_visit='Initial booking to test modification',
            status='APPROVED'
        )

        # 1. Rescheduling by Admin
        self.client.force_login(self.admin_user)
        new_date = self.tomorrow + timedelta(days=2)
        new_time_str = '14:30:00'
        reschedule_resp = self.client.post(
            reverse('appointment_reschedule', kwargs={'pk': appt.pk}),
            data={
                'appointment_date': new_date.isoformat(),
                'appointment_time': new_time_str
            }
        )
        self.assertEqual(reschedule_resp.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.appointment_date, new_date)
        self.assertEqual(appt.appointment_time, time(14, 30, 0))
        self.assertEqual(appt.status, 'APPROVED')

        # 2. Cancellation by Patient
        self.client.force_login(self.pat_user_1)
        cancel_resp = self.client.post(
            reverse('appointment_cancel', kwargs={'pk': appt.pk}),
            data={'rejection_reason': 'Patient recovered early.'}
        )
        self.assertEqual(cancel_resp.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'CANCELLED')
        self.assertEqual(appt.rejection_reason, 'Patient recovered early.')

        # 3. Once cancelled, slot becomes open again for new booking
        self.client.force_login(self.pat_user_2)
        rebook_data = {
            'doctor': self.doctor_1.pk,
            'appointment_date': new_date.isoformat(),
            'appointment_time': new_time_str,
            'reason_for_visit': 'Booking now available freed slot',
            'symptoms': 'None'
        }
        rebook_resp = self.client.post(reverse('appointment_book'), data=rebook_data)
        self.assertEqual(rebook_resp.status_code, 302)
        new_appt = Appointment.objects.filter(
            doctor=self.doctor_1,
            appointment_date=new_date,
            appointment_time=time(14, 30, 0),
            status='PENDING'
        ).first()
        self.assertIsNotNone(new_appt)

    # --------------------------------------------------------------------------
    # Scenario 12: Existing records remain intact and deactivated doctors cannot be booked
    # --------------------------------------------------------------------------
    def test_12_existing_records_remain_intact(self):
        # Baseline counts
        baseline_doctors = Doctor.objects.count()
        baseline_patients = Patient.objects.count()
        baseline_users = CustomUser.objects.count()

        # Deactivate Doctor 2
        self.doctor_2.availability_status = False
        self.doctor_2.save(update_fields=['availability_status'])

        # Attempt to book deactivated doctor
        self.client.force_login(self.pat_user_1)
        inactive_book_data = {
            'doctor': self.doctor_2.pk,
            'appointment_date': self.tomorrow.isoformat(),
            'appointment_time': '10:00:00',
            'reason_for_visit': 'Attempt booking unavailable doctor',
            'symptoms': 'None'
        }
        response = self.client.post(reverse('appointment_book'), data=inactive_book_data)
        # Doctor 2 is filtered out of active choices in the form queryset
        self.assertEqual(response.status_code, 200)
        self.assertTrue('doctor' in response.context['form'].errors)

        # Confirm baseline entities were unaffected
        self.assertEqual(Doctor.objects.count(), baseline_doctors)
        self.assertEqual(Patient.objects.count(), baseline_patients)
        self.assertEqual(CustomUser.objects.count(), baseline_users)
