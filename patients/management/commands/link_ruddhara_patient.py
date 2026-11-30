from datetime import date
from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import CustomUser
from patients.models import Patient
from patients.utils import generate_unique_patient_id


class Command(BaseCommand):
    help = "Safely creates and links a Patient profile to the existing Ruddhara account"

    def handle(self, *args, **options):
        user = CustomUser.objects.filter(username__iexact='Ruddhara').first()

        if not user:
            self.stdout.write(self.style.ERROR("Error: User 'Ruddhara' was not found in the database."))
            return

        if user.role != 'PATIENT':
            self.stdout.write(self.style.WARNING(f"User '{user.username}' currently has role '{user.role}'. Updating role to 'PATIENT'."))
            user.role = 'PATIENT'

        # Ensure first name and last name are filled
        if not user.first_name:
            user.first_name = 'Ruddhara'
        if not user.last_name:
            user.last_name = 'Devi'
        user.save(update_fields=['role', 'first_name', 'last_name'])

        # Check if patient profile already exists
        if hasattr(user, 'patient_profile') and user.patient_profile is not None:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Patient profile already exists for '{user.username}': Patient ID: {user.patient_profile.patient_id}."
                )
            )
            return

        # Double check directly in database
        existing_patient = Patient.objects.filter(user=user).first()
        if existing_patient:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Patient profile already found in DB for '{user.username}': Patient ID: {existing_patient.patient_id}."
                )
            )
            return

        # Generate collision-free patient ID
        patient_id = 'PAT-00001'
        if Patient.objects.filter(patient_id=patient_id).exists():
            patient_id = generate_unique_patient_id()

        with transaction.atomic():
            patient = Patient.objects.create(
                user=user,
                patient_id=patient_id,
                date_of_birth=date(1995, 7, 5),
                gender='FEMALE',
                blood_group='O+',
                phone_number='9876543210',
                emergency_contact='9876543211',
                address='12 Lotus Enclave, Metro City',
                medical_history='No chronic conditions reported. General checkup patient.'
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully created and linked Patient profile to '{user.username}'! "
                f"Patient ID: {patient.patient_id}, Name: {user.get_full_name()}."
            )
        )
