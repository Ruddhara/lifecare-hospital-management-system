from datetime import date
from django.conf import settings
from django.db import models


class Patient(models.Model):
    GENDER_CHOICES = [
        ('MALE', 'Male'),
        ('FEMALE', 'Female'),
        ('OTHER', 'Other'),
    ]

    BLOOD_GROUP_CHOICES = [
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
        ('UNKNOWN', 'Unknown'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='patient_profile',
        help_text="Login account associated with this patient"
    )
    patient_id = models.CharField(
        max_length=20,
        unique=True,
        help_text="Unique Patient Identification Code (e.g. PAT-001)"
    )
    date_of_birth = models.DateField(
        help_text="Patient's date of birth"
    )
    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        default='OTHER'
    )
    blood_group = models.CharField(
        max_length=10,
        choices=BLOOD_GROUP_CHOICES,
        default='UNKNOWN'
    )
    phone_number = models.CharField(
        max_length=20,
        help_text="Primary contact telephone number"
    )
    address = models.TextField(
        help_text="Current residential address"
    )
    emergency_contact = models.CharField(
        max_length=20,
        help_text="Emergency contact person phone number"
    )
    medical_history = models.TextField(
        blank=True,
        help_text="Past medical conditions, chronic illnesses, allergies, or past surgeries"
    )
    profile_image = models.ImageField(
        upload_to='patients/profiles/',
        blank=True,
        null=True,
        help_text="Patient identification photograph"
    )
    registration_date = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Registration Date"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Last Updated Date"
    )

    class Meta:
        ordering = ['-registration_date']
        indexes = [
            models.Index(fields=['patient_id']),
            models.Index(fields=['phone_number']),
            models.Index(fields=['blood_group']),
        ]

    def __str__(self):
        full_name = self.user.get_full_name() or self.user.username
        return f"{full_name} ({self.patient_id})"

    @property
    def age(self):
        """Calculate the patient's current age in full years."""
        if not self.date_of_birth:
            return None
        today = date.today()
        return (
            today.year
            - self.date_of_birth.year
            - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))
        )
