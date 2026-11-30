from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Doctor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='doctor_profile',
        help_text="Login account associated with this doctor"
    )
    doctor_id = models.CharField(
        max_length=20,
        unique=True,
        help_text="Unique Doctor Identification Code (e.g. DOC-001)"
    )
    specialization = models.CharField(
        max_length=100,
        help_text="Doctor's primary medical specialization (e.g. Cardiology, Neurology)"
    )
    qualification = models.CharField(
        max_length=150,
        help_text="Educational qualifications (e.g. MBBS, MD)"
    )
    experience = models.PositiveIntegerField(
        default=0,
        help_text="Years of professional clinical experience"
    )
    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Standard consultation fee per appointment"
    )
    department = models.CharField(
        max_length=100,
        help_text="Hospital department (e.g. Outpatient, Surgery, Pediatrics)"
    )
    phone_number = models.CharField(
        max_length=20,
        help_text="Contact telephone number"
    )
    availability_status = models.BooleanField(
        default=True,
        verbose_name="Available for Appointments"
    )
    profile_image = models.ImageField(
        upload_to='doctors/profiles/',
        blank=True,
        null=True,
        help_text="Doctor profile photograph"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Created Date"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Last Updated Date"
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['doctor_id']),
            models.Index(fields=['department']),
            models.Index(fields=['availability_status']),
        ]

    def __str__(self):
        full_name = self.user.get_full_name() or self.user.username
        return f"Dr. {full_name} ({self.specialization}) - {self.doctor_id}"
