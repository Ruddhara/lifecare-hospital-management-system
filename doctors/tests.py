from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import CustomUser
from doctors.models import Doctor


class DoctorManagementTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin_user = CustomUser.objects.create_user(
            username='admin_test_user',
            email='admin@test.com',
            password='Password@123',
            role='ADMIN',
            is_staff=True
        )
        self.doctor_user = CustomUser.objects.create_user(
            username='doc_test_user',
            email='doctor@test.com',
            password='Password@123',
            role='DOCTOR'
        )
        self.doctor = Doctor.objects.create(
            user=self.doctor_user,
            doctor_id='DOC-001',
            specialization='Cardiology',
            qualification='MBBS, MD',
            experience=10,
            consultation_fee=Decimal('500.00'),
            department='Cardiology',
            phone_number='1234567890',
            availability_status=True
        )

    def test_admin_can_access_doctor_list(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('doctor_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'DOC-001')

    def test_doctor_user_blocked_from_doctor_list(self):
        self.client.force_login(self.doctor_user)
        response = self.client.get(reverse('doctor_list'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('access_denied'))

    def test_admin_can_add_doctor(self):
        self.client.force_login(self.admin_user)
        data = {
            'first_name': 'Robert',
            'last_name': 'Chase',
            'username': 'dr_chase',
            'email': 'chase@hospital.com',
            'password': 'ChasePassword@123',
            'confirm_password': 'ChasePassword@123',
            'doctor_id': 'DOC-002',
            'specialization': 'Surgery',
            'qualification': 'MBBS, MS',
            'experience': 8,
            'consultation_fee': '750.00',
            'department': 'General Medicine',
            'phone_number': '9876543210',
            'availability_status': True,
        }
        response = self.client.post(reverse('doctor_create'), data)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Doctor.objects.filter(doctor_id='DOC-002').exists())
        new_doc = Doctor.objects.get(doctor_id='DOC-002')
        self.assertEqual(new_doc.user.role, 'DOCTOR')

    def test_admin_can_edit_doctor(self):
        self.client.force_login(self.admin_user)
        edit_data = {
            'first_name': 'Doc',
            'last_name': 'Updated',
            'email': 'updated@hospital.com',
            'doctor_id': 'DOC-001',
            'specialization': 'Pediatric Cardiology',
            'qualification': 'MBBS, MD, FACC',
            'experience': 12,
            'consultation_fee': '800.00',
            'department': 'Cardiology',
            'phone_number': '1112223333',
            'availability_status': False,
        }
        response = self.client.post(reverse('doctor_edit', kwargs={'pk': self.doctor.pk}), edit_data)
        self.assertEqual(response.status_code, 302)
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.specialization, 'Pediatric Cardiology')
        self.assertEqual(self.doctor.consultation_fee, Decimal('800.00'))
        self.assertFalse(self.doctor.availability_status)
