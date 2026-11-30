from datetime import date, datetime, time
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from doctors.models import Doctor
from .models import Appointment


# Standard Hospital Consultation Time Slots (09:00 AM to 05:00 PM)
TIME_SLOT_CHOICES = [
    ('', 'Select Consultation Time Slot'),
    ('09:00:00', '09:00 AM - 09:30 AM'),
    ('09:30:00', '09:30 AM - 10:00 AM'),
    ('10:00:00', '10:00 AM - 10:30 AM'),
    ('10:30:00', '10:30 AM - 11:00 AM'),
    ('11:00:00', '11:00 AM - 11:30 AM'),
    ('11:30:00', '11:30 AM - 12:00 PM'),
    ('12:00:00', '12:00 PM - 12:30 PM'),
    ('12:30:00', '12:30 PM - 01:00 PM'),
    ('14:00:00', '02:00 PM - 02:30 PM'),
    ('14:30:00', '02:30 PM - 03:00 PM'),
    ('15:00:00', '03:00 PM - 03:30 PM'),
    ('15:30:00', '03:30 PM - 04:00 PM'),
    ('16:00:00', '04:00 PM - 04:30 PM'),
    ('16:30:00', '04:30 PM - 05:00 PM'),
]


class PatientAppointmentBookingForm(forms.ModelForm):
    """
    Form allowing registered patients to schedule an outpatient consultation.
    """
    doctor = forms.ModelChoiceField(
        queryset=Doctor.objects.filter(availability_status=True, user__is_active=True).select_related('user'),
        label="Select Consulting Specialist",
        empty_label="Choose Doctor / Specialist",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    appointment_date = forms.DateField(
        label="Appointment Date",
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
            'min': date.today().isoformat()
        })
    )
    appointment_time = forms.ChoiceField(
        label="Preferred Time Slot",
        choices=TIME_SLOT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    reason_for_visit = forms.CharField(
        label="Reason for Consultation",
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'e.g. Chronic chest tightness, fever, routine annual checkup'
        })
    )
    symptoms = forms.CharField(
        label="Specific Symptoms (Optional)",
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Describe your symptoms, how long you have experienced them, or past medication taken...'
        })
    )

    class Meta:
        model = Appointment
        fields = ['doctor', 'appointment_date', 'appointment_time', 'reason_for_visit', 'symptoms']

    def __init__(self, *args, patient=None, **kwargs):
        self.patient = patient
        super().__init__(*args, **kwargs)

    def clean_doctor(self):
        doctor = self.cleaned_data['doctor']
        if not doctor.availability_status or not doctor.user.is_active:
            raise ValidationError("This doctor is currently unavailable or off duty. Please select another doctor.")
        return doctor

    def clean_appointment_date(self):
        appt_date = self.cleaned_data['appointment_date']
        today = timezone.now().date()
        if appt_date < today:
            raise ValidationError("Appointments cannot be booked for past dates. Please select today or a future date.")
        return appt_date

    def clean(self):
        cleaned = super().clean()
        doctor = cleaned.get('doctor')
        appt_date = cleaned.get('appointment_date')
        appt_time_str = cleaned.get('appointment_time')

        if doctor and appt_date and appt_time_str:
            # Parse time
            try:
                appt_time = datetime.strptime(str(appt_time_str), '%H:%M:%S').time()
            except ValueError:
                appt_time = appt_time_str

            # Check if booking is in the past for today's date
            now = timezone.now()
            today = now.date()
            if appt_date == today:
                # If slot time has already passed today
                if appt_time < now.time():
                    self.add_error(
                        'appointment_time',
                        "The selected time slot has already passed for today. Please pick a later slot."
                    )

            # Prevent duplicate active bookings for the same doctor at the same slot
            conflicts = Appointment.objects.filter(
                doctor=doctor,
                appointment_date=appt_date,
                appointment_time=appt_time
            ).exclude(status__in=['REJECTED', 'CANCELLED'])

            if self.instance and self.instance.pk:
                conflicts = conflicts.exclude(pk=self.instance.pk)

            if conflicts.exists():
                self.add_error(
                    'appointment_time',
                    f"Dr. {doctor.user.get_full_name()} is already booked at {appt_time.strftime('%I:%M %p')} on {appt_date.strftime('%b %d, %Y')}. Please choose a different time slot or date."
                )

            # Prevent duplicate active bookings for the same patient at the same date and slot
            if self.patient:
                patient_conflicts = Appointment.objects.filter(
                    patient=self.patient,
                    appointment_date=appt_date,
                    appointment_time=appt_time
                ).exclude(status__in=['REJECTED', 'CANCELLED'])

                if self.instance and self.instance.pk:
                    patient_conflicts = patient_conflicts.exclude(pk=self.instance.pk)

                if patient_conflicts.exists():
                    self.add_error(
                        'appointment_time',
                        f"You already have a consultation scheduled at {appt_time.strftime('%I:%M %p')} on {appt_date.strftime('%b %d, %Y')}."
                    )

        return cleaned


class AppointmentRescheduleForm(forms.Form):
    """
    Form allowing Administrators to reschedule an existing appointment to a new date and slot.
    """
    appointment_date = forms.DateField(
        label="New Consultation Date",
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
            'min': date.today().isoformat()
        })
    )
    appointment_time = forms.ChoiceField(
        label="New Time Slot",
        choices=TIME_SLOT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def __init__(self, appointment=None, *args, **kwargs):
        self.appointment = appointment
        super().__init__(*args, **kwargs)
        if self.appointment:
            self.fields['appointment_date'].initial = self.appointment.appointment_date
            time_str = self.appointment.appointment_time.strftime('%H:%M:%S')
            self.fields['appointment_time'].initial = time_str

    def clean_appointment_date(self):
        appt_date = self.cleaned_data['appointment_date']
        today = timezone.now().date()
        if appt_date < today:
            raise ValidationError("Cannot reschedule to a past date.")
        return appt_date

    def clean(self):
        cleaned = super().clean()
        appt_date = cleaned.get('appointment_date')
        appt_time_str = cleaned.get('appointment_time')

        if self.appointment and appt_date and appt_time_str:
            try:
                appt_time = datetime.strptime(str(appt_time_str), '%H:%M:%S').time()
            except ValueError:
                appt_time = appt_time_str

            now = timezone.now()
            if appt_date == now.date() and appt_time < now.time():
                self.add_error('appointment_time', "The selected time slot has already passed for today.")

            # Check conflicts for the doctor
            conflicts = Appointment.objects.filter(
                doctor=self.appointment.doctor,
                appointment_date=appt_date,
                appointment_time=appt_time
            ).exclude(status__in=['REJECTED', 'CANCELLED']).exclude(pk=self.appointment.pk)

            if conflicts.exists():
                self.add_error(
                    'appointment_time',
                    f"Dr. {self.appointment.doctor.user.get_full_name()} is already booked at this slot on {appt_date.strftime('%b %d, %Y')}."
                )

        return cleaned


class AppointmentRejectForm(forms.Form):
    """
    Form allowing Doctor or Administrator to record clinical justification for rejection or cancellation.
    """
    rejection_reason = forms.CharField(
        label="Reason for Rejection / Cancellation",
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Provide a brief explanation for the patient (e.g. Emergency surgery scheduled, outside clinic specialization, doctor unavailable)...'
        })
    )
