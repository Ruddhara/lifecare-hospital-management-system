from datetime import date
from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import CustomUser
from patients.models import Patient
from patients.utils import ensure_patient_profile


class PatientManagementTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin_user = CustomUser.objects.create_user(
            username='admin_patient_tester',
            email='admin@test.com',
            password='Password@123',
            role='ADMIN',
            is_staff=True
        )
        self.patient_user = CustomUser.objects.create_user(
            username='patient_test_user',
            email='patient@test.com',
            password='Password@123',
            role='PATIENT'
        )
        self.patient = Patient.objects.create(
            user=self.patient_user,
            patient_id='PAT-001',
            date_of_birth='1995-05-15',
            gender='MALE',
            blood_group='O+',
            phone_number='9876543210',
            address='123 Healthcare Ave',
            emergency_contact='9988776655',
            medical_history='Asthma'
        )

    def test_admin_can_access_patient_list(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('patient_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'PAT-001')
        # Verify Register New Patient button links to admin patient_create
        self.assertContains(response, reverse('patient_create'))

    def test_patient_user_blocked_from_patient_list(self):
        self.client.force_login(self.patient_user)
        response = self.client.get(reverse('patient_list'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('access_denied'))

    def test_admin_can_edit_patient(self):
        self.client.force_login(self.admin_user)
        edit_data = {
            'first_name': 'John',
            'last_name': 'Doe-Updated',
            'email': 'john.updated@test.com',
            'patient_id': 'PAT-001',
            'date_of_birth': '1995-05-15',
            'gender': 'MALE',
            'blood_group': 'B+',
            'phone_number': '5551234567',
            'emergency_contact': '5559876543',
            'address': 'New Address 456',
            'medical_history': 'Asthma, Penicillin Allergy',
        }
        response = self.client.post(reverse('patient_edit', kwargs={'pk': self.patient.pk}), edit_data)
        self.assertEqual(response.status_code, 302)
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.blood_group, 'B+')
        self.assertEqual(self.patient.phone_number, '5551234567')
        self.assertIn('Penicillin Allergy', self.patient.medical_history)

    def test_admin_can_toggle_patient_status(self):
        self.client.force_login(self.admin_user)
        self.assertTrue(self.patient.user.is_active)
        response = self.client.post(reverse('patient_toggle_status', kwargs={'pk': self.patient.pk}))
        self.assertEqual(response.status_code, 302)
        self.patient.user.refresh_from_db()
        self.assertFalse(self.patient.user.is_active)

    # --------------------------------------------------------------------------
    # Issue 1 Tests: Missing Patient Profile Linking
    # --------------------------------------------------------------------------
    def test_issue1_unlinked_patient_user_auto_linked_on_dashboard_access(self):
        """
        Tests that an existing CustomUser with role='PATIENT' but no Patient profile
        is safely linked with a unique patient_id on dashboard access without errors.
        """
        unlinked_user = CustomUser.objects.create_user(
            username='unlinked_patient',
            email='unlinked@patient.test',
            password='Password@123',
            role='PATIENT'
        )
        self.assertFalse(hasattr(unlinked_user, 'patient_profile'))

        # Log in as unlinked patient and visit patient dashboard
        self.client.force_login(unlinked_user)
        response = self.client.get(reverse('patient_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Profile is created and linked
        unlinked_user.refresh_from_db()
        self.assertTrue(hasattr(unlinked_user, 'patient_profile'))
        self.assertIsNotNone(unlinked_user.patient_profile.patient_id)
        self.assertTrue(unlinked_user.patient_profile.patient_id.startswith('PAT-'))

        # Verify patient directory now counts this record
        self.client.force_login(self.admin_user)
        dir_response = self.client.get(reverse('patient_list'))
        self.assertContains(dir_response, unlinked_user.patient_profile.patient_id)

    def test_issue1_ensure_patient_profile_utility(self):
        """
        Directly test the ensure_patient_profile utility to confirm idempotent linking.
        """
        raw_user = CustomUser.objects.create_user(
            username='raw_user_patient',
            email='raw@patient.test',
            password='Password@123',
            role='PATIENT'
        )
        profile_1 = ensure_patient_profile(raw_user, {'gender': 'FEMALE', 'blood_group': 'AB+'})
        self.assertIsNotNone(profile_1.id)
        self.assertEqual(profile_1.gender, 'FEMALE')
        self.assertEqual(profile_1.blood_group, 'AB+')

        # Calling again returns same profile without creating duplicates
        profile_2 = ensure_patient_profile(raw_user)
        self.assertEqual(profile_1.id, profile_2.id)
        self.assertEqual(Patient.objects.filter(user=raw_user).count(), 1)

    # --------------------------------------------------------------------------
    # Issue 2 Tests: Admin-Only Patient Registration
    # --------------------------------------------------------------------------
    def test_issue2_admin_can_access_patient_create_page(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('patient_create'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Register New Patient')
        self.assertContains(response, 'patient_id')
        self.assertContains(response, 'username')

    def test_issue2_non_admin_blocked_from_patient_create(self):
        self.client.force_login(self.patient_user)
        response = self.client.get(reverse('patient_create'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('access_denied'))

    def test_issue2_admin_successfully_registers_new_patient(self):
        self.client.force_login(self.admin_user)
        post_data = {
            'first_name': 'Eleanor',
            'last_name': 'Vance',
            'username': 'eleanor_vance',
            'email': 'eleanor@hospital.test',
            'password': 'StrongPassword@123',
            'confirm_password': 'StrongPassword@123',
            'patient_id': 'PAT-99001',
            'date_of_birth': '1998-03-25',
            'gender': 'FEMALE',
            'blood_group': 'A-',
            'phone_number': '5551122334',
            'emergency_contact': '5554433221',
            'address': '99 Hill House Rd',
            'medical_history': 'No allergies.',
        }
        response = self.client.post(reverse('patient_create'), data=post_data)
        # Should redirect to patient detail view
        self.assertEqual(response.status_code, 302)

        # Check CustomUser created
        new_user = CustomUser.objects.filter(username='eleanor_vance').first()
        self.assertIsNotNone(new_user)
        self.assertEqual(new_user.role, 'PATIENT')
        self.assertEqual(new_user.email, 'eleanor@hospital.test')
        self.assertTrue(new_user.check_password('StrongPassword@123'))

        # Check Patient profile created and linked
        new_patient = Patient.objects.filter(patient_id='PAT-99001').first()
        self.assertIsNotNone(new_patient)
        self.assertEqual(new_patient.user, new_user)
        self.assertEqual(new_patient.blood_group, 'A-')
        self.assertEqual(new_patient.gender, 'FEMALE')

    def test_issue2_duplicate_username_or_email_rejected(self):
        self.client.force_login(self.admin_user)
        post_data = {
            'first_name': 'Duplicate',
            'last_name': 'Tester',
            'username': 'patient_test_user',  # existing username
            'email': 'different_email@test.com',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
            'patient_id': 'PAT-99002',
            'date_of_birth': '2000-01-01',
            'gender': 'OTHER',
            'blood_group': 'UNKNOWN',
            'phone_number': '1234567890',
            'emergency_contact': '0987654321',
            'address': 'Test Address',
        }
        response = self.client.post(reverse('patient_create'), data=post_data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'username',
            'A user account with this username already exists. Please choose a different one.'
        )
