from django.db import models
from django.utils import timezone


class Appointment(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]

    patient = models.ForeignKey(
        'patients.Patient',
        on_delete=models.CASCADE,
        related_name='appointments',
        help_text="Patient booking this appointment"
    )
    doctor = models.ForeignKey(
        'doctors.Doctor',
        on_delete=models.CASCADE,
        related_name='appointments',
        help_text="Consulting doctor"
    )
    appointment_date = models.DateField(
        help_text="Scheduled appointment date"
    )
    appointment_time = models.TimeField(
        help_text="Scheduled appointment start time"
    )
    reason_for_visit = models.CharField(
        max_length=255,
        help_text="Chief complaint or reason for booking"
    )
    symptoms = models.TextField(
        blank=True,
        help_text="Detailed symptoms described by patient"
    )
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='PENDING',
        help_text="Current appointment processing status"
    )
    rejection_reason = models.TextField(
        blank=True,
        default='',
        help_text="Clinical justification for rejecting or cancelling the consultation"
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
        ordering = ['-appointment_date', '-appointment_time']
        indexes = [
            models.Index(fields=['appointment_date']),
            models.Index(fields=['status']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'appointment_date', 'appointment_time'],
                condition=~models.Q(status__in=['REJECTED', 'CANCELLED']),
                name='unique_active_doctor_appointment_slot'
            )
        ]

    def __str__(self):
        return f"Appt #{self.id}: {self.patient} with {self.doctor} on {self.appointment_date} ({self.status})"


class Prescription(models.Model):
    patient = models.ForeignKey(
        'patients.Patient',
        on_delete=models.CASCADE,
        related_name='prescriptions',
        help_text="Patient receiving this prescription"
    )
    doctor = models.ForeignKey(
        'doctors.Doctor',
        on_delete=models.CASCADE,
        related_name='prescriptions',
        help_text="Doctor issuing this prescription"
    )
    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name='prescription',
        help_text="Clinical appointment during which prescription was written"
    )
    diagnosis = models.TextField(
        help_text="Doctor's primary clinical diagnosis"
    )
    symptoms = models.TextField(
        blank=True,
        help_text="Symptoms documented during clinical evaluation"
    )
    instructions = models.TextField(
        blank=True,
        help_text="General dietary, rest, or follow-up instructions"
    )
    prescription_date = models.DateField(
        default=timezone.now,
        help_text="Date the prescription was issued"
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

    def __str__(self):
        return f"Prescription #{self.id} for {self.patient} by {self.doctor}"


class PrescriptionItem(models.Model):
    prescription = models.ForeignKey(
        Prescription,
        on_delete=models.CASCADE,
        related_name='items',
        help_text="Parent prescription"
    )
    medicine = models.ForeignKey(
        'pharmacy.Medicine',
        on_delete=models.PROTECT,
        related_name='prescription_items',
        help_text="Medicine from pharmacy inventory"
    )
    dosage = models.CharField(
        max_length=100,
        help_text="Prescribed dosage (e.g. 500mg, 1 tablet, 10ml)"
    )
    frequency = models.CharField(
        max_length=100,
        help_text="How often to administer (e.g. 1-0-1, Once daily, Every 8 hours)"
    )
    duration = models.CharField(
        max_length=100,
        help_text="Course duration (e.g. 5 days, 2 weeks)"
    )
    special_instructions = models.CharField(
        max_length=255,
        blank=True,
        help_text="Specific advice (e.g. Take after food, do not crush)"
    )

    class Meta:
        verbose_name = "Prescription Item"
        verbose_name_plural = "Prescription Items"

    def __str__(self):
        return f"{self.medicine.name} - {self.dosage} ({self.frequency}) for {self.duration}"
