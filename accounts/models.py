from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):

    ROLE_CHOICES = [
        ('ADMIN', 'Admin'),
        ('DOCTOR', 'Doctor'),
        ('PATIENT', 'Patient'),
    ]

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='PATIENT'
    )

    def __str__(self):
        return f"{self.username} - {self.role}"

    @property
    def is_admin_role(self):
        """Return True if user has the ADMIN role."""
        return self.role == 'ADMIN'

    @property
    def is_doctor(self):
        """Return True if user has the DOCTOR role."""
        return self.role == 'DOCTOR'

    @property
    def is_patient(self):
        """Return True if user has the PATIENT role."""
        return self.role == 'PATIENT'

    def has_role(self, role_name):
        """Check whether user has a specific role (case-insensitive)."""
        return self.role == str(role_name).upper()
