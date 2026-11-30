from decimal import Decimal
from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.models import CustomUser
from .models import Doctor


DEPARTMENT_CHOICES = [
    ('', 'Select Department'),
    ('Cardiology', 'Cardiology'),
    ('Neurology', 'Neurology'),
    ('Pediatrics', 'Pediatrics'),
    ('Orthopedics', 'Orthopedics'),
    ('Dermatology', 'Dermatology'),
    ('General Medicine', 'General Medicine'),
    ('Gynecology', 'Gynecology'),
    ('Oncology', 'Oncology'),
    ('Ophthalmology', 'Ophthalmology'),
    ('ENT', 'ENT (Ear, Nose, Throat)'),
    ('Psychiatry', 'Psychiatry'),
    ('Radiology', 'Radiology'),
    ('Emergency Medicine', 'Emergency Medicine'),
]


class DoctorCreationForm(forms.Form):
    """
    Form used by Administrators to register a new Doctor account and clinical profile.
    """
    first_name = forms.CharField(
        label="First Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. John'})
    )
    last_name = forms.CharField(
        label="Last Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Smith'})
    )
    username = forms.CharField(
        label="Username",
        max_length=150,
        help_text="Login username. Letters, numbers and @/./+/-/_ only.",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'dr_jsmith'})
    )
    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'doctor@lifecare.com'})
    )
    password = forms.CharField(
        label="Account Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Temporary login password'})
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Repeat password'})
    )

    # Doctor Profile Fields
    doctor_id = forms.CharField(
        label="Doctor ID",
        max_length=20,
        help_text="Unique Doctor Code (e.g. DOC-101)",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'DOC-101'})
    )
    specialization = forms.CharField(
        label="Specialization",
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Interventional Cardiologist'})
    )
    qualification = forms.CharField(
        label="Qualifications",
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. MBBS, MD (Cardiology)'})
    )
    experience = forms.IntegerField(
        label="Experience (Years)",
        min_value=0,
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    consultation_fee = forms.DecimalField(
        label="Consultation Fee (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        initial=Decimal('500.00'),
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    department = forms.ChoiceField(
        label="Department",
        choices=DEPARTMENT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    phone_number = forms.CharField(
        label="Phone Number",
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1 234 567 8900'})
    )
    availability_status = forms.BooleanField(
        label="Available for Consultations",
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    profile_image = forms.ImageField(
        label="Doctor Profile Photo",
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control'})
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if CustomUser.objects.filter(username__iexact=username).exists():
            raise ValidationError("A user with this username already exists. Please choose a different username.")
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise ValidationError("A user account with this email address already exists.")
        return email

    def clean_doctor_id(self):
        doctor_id = self.cleaned_data['doctor_id'].strip().upper()
        if Doctor.objects.filter(doctor_id__iexact=doctor_id).exists():
            raise ValidationError(f"Doctor ID '{doctor_id}' is already assigned to another doctor.")
        return doctor_id

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm_password = cleaned.get('confirm_password')

        if password and confirm_password:
            if password != confirm_password:
                self.add_error('confirm_password', "Passwords do not match. Please re-enter.")
            else:
                try:
                    validate_password(password)
                except ValidationError as error:
                    self.add_error('password', error)

        return cleaned

    @transaction.atomic
    def save(self):
        cleaned = self.cleaned_data

        # 1. Create CustomUser with DOCTOR role
        user = CustomUser(
            username=cleaned['username'],
            email=cleaned['email'],
            first_name=cleaned['first_name'],
            last_name=cleaned['last_name'],
            role='DOCTOR',
            is_staff=False,
            is_active=True,
        )
        user.set_password(cleaned['password'])
        user.save()

        # 2. Create linked Doctor profile
        doctor = Doctor.objects.create(
            user=user,
            doctor_id=cleaned['doctor_id'],
            specialization=cleaned['specialization'],
            qualification=cleaned['qualification'],
            experience=cleaned['experience'],
            consultation_fee=cleaned['consultation_fee'],
            department=cleaned['department'],
            phone_number=cleaned['phone_number'],
            availability_status=cleaned.get('availability_status', True),
            profile_image=cleaned.get('profile_image'),
        )
        return doctor


class DoctorEditForm(forms.ModelForm):
    """
    Form used by Administrators to edit existing Doctor details and associated user profile.
    """
    first_name = forms.CharField(
        label="First Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        label="Last Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Doctor
        fields = [
            'doctor_id',
            'specialization',
            'qualification',
            'experience',
            'consultation_fee',
            'department',
            'phone_number',
            'availability_status',
            'profile_image',
        ]
        widgets = {
            'doctor_id': forms.TextInput(attrs={'class': 'form-control'}),
            'specialization': forms.TextInput(attrs={'class': 'form-control'}),
            'qualification': forms.TextInput(attrs={'class': 'form-control'}),
            'experience': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'consultation_fee': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'department': forms.Select(choices=DEPARTMENT_CHOICES, attrs={'class': 'form-select'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'availability_status': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'profile_image': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email

    def clean_doctor_id(self):
        doctor_id = self.cleaned_data['doctor_id'].strip().upper()
        # Verify unique across all other doctors
        if Doctor.objects.filter(doctor_id__iexact=doctor_id).exclude(pk=self.instance.pk).exists():
            raise ValidationError(f"Doctor ID '{doctor_id}' is already assigned to another doctor.")
        return doctor_id

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exclude(pk=self.instance.user.pk).exists():
            raise ValidationError("This email address is already in use by another user.")
        return email

    @transaction.atomic
    def save(self, commit=True):
        doctor = super().save(commit=False)
        user = doctor.user
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        user.save()

        if commit:
            doctor.save()
        return doctor
