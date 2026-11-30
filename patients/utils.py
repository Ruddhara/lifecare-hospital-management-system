import uuid
from datetime import date
from django.db import transaction


def generate_unique_patient_id():
    """
    Generates a unique, standardized patient identification code (e.g. PAT-A1B2C3).
    Ensures collision-free uniqueness against existing records in PostgreSQL.
    """
    from .models import Patient
    while True:
        candidate_id = f"PAT-{uuid.uuid4().hex[:6].upper()}"
        if not Patient.objects.filter(patient_id=candidate_id).exists():
            return candidate_id


@transaction.atomic
def ensure_patient_profile(user, defaults=None):
    """
    Safe profile-linking utility.
    Guarantees that a CustomUser with role='PATIENT' has an associated Patient profile.
    If the profile is missing, creates and links one atomically without creating duplicate users.
    """
    from .models import Patient

    if hasattr(user, 'patient_profile') and user.patient_profile is not None:
        return user.patient_profile

    # Double check in DB
    existing = Patient.objects.filter(user=user).first()
    if existing:
        return existing

    profile_data = {
        'patient_id': generate_unique_patient_id(),
        'date_of_birth': date(1995, 1, 1),
        'gender': 'OTHER',
        'blood_group': 'UNKNOWN',
        'phone_number': '0000000000',
        'address': 'To be updated by patient or hospital staff',
        'emergency_contact': '0000000000',
        'medical_history': 'No prior medical conditions registered.',
    }

    if defaults:
        profile_data.update(defaults)

    patient = Patient.objects.create(
        user=user,
        **profile_data
    )
    return patient
