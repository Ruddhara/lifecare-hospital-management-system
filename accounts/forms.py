import uuid
from datetime import date
from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import CustomUser
from patients.models import Patient


class LoginForm(forms.Form):
    """
    Form for user authentication accepting either username or email and password.
    """
    username_or_email = forms.CharField(
        label="Username or Email",
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your username or email',
            'autofocus': True,
        })
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your password',
        })
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        username_or_email = cleaned_data.get('username_or_email')
        password = cleaned_data.get('password')

        if username_or_email and password:
            self.user_cache = authenticate(
                self.request,
                username=username_or_email.strip(),
                password=password
            )

            if self.user_cache is None:
                raise ValidationError(
                    "Invalid username/email or password. Please check your credentials and try again.",
                    code='invalid_login'
                )
            elif not self.user_cache.is_active:
                raise ValidationError(
                    "This account is currently inactive. Please contact the hospital administrator.",
                    code='inactive'
                )

        return cleaned_data

    def get_user(self):
        return self.user_cache


class PatientRegistrationForm(forms.Form):
    """
    Public registration form for new patients.
    Automatically assigns role='PATIENT' and creates both CustomUser and Patient profile.
    """
    first_name = forms.CharField(
        label="First Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'})
    )
    last_name = forms.CharField(
        label="Last Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'})
    )
    username = forms.CharField(
        label="Username",
        max_length=150,
        help_text="Letters, numbers and @/./+/-/_ only.",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Choose a username'})
    )
    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com'})
    )
    phone_number = forms.CharField(
        label="Phone Number",
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1 234 567 8900'})
    )
    date_of_birth = forms.DateField(
        label="Date of Birth",
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    gender = forms.ChoiceField(
        label="Gender",
        choices=Patient.GENDER_CHOICES,
        initial='OTHER',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    blood_group = forms.ChoiceField(
        label="Blood Group",
        choices=Patient.BLOOD_GROUP_CHOICES,
        initial='UNKNOWN',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    address = forms.CharField(
        label="Residential Address",
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Your full home address'})
    )
    emergency_contact = forms.CharField(
        label="Emergency Contact Number",
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Contact person phone'})
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Create strong password'})
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Repeat password'})
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if CustomUser.objects.filter(username__iexact=username).exists():
            raise ValidationError("A user with this username already exists. Please choose a different one.")
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email address is already registered.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password:
            if password != confirm_password:
                self.add_error('confirm_password', "Passwords do not match. Please re-enter.")
            else:
                # Apply Django password validation rules
                try:
                    validate_password(password)
                except ValidationError as error:
                    self.add_error('password', error)

        return cleaned_data

    @transaction.atomic
    def save(self):
        """
        Creates CustomUser with role='PATIENT' and associated Patient profile atomically.
        """
        cleaned = self.cleaned_data

        # 1. Create CustomUser (strictly PATIENT role)
        user = CustomUser(
            username=cleaned['username'],
            email=cleaned['email'],
            first_name=cleaned['first_name'],
            last_name=cleaned['last_name'],
            role='PATIENT',
            is_staff=False,
            is_superuser=False,
        )
        user.set_password(cleaned['password'])
        user.save()

        # 2. Generate a unique patient_id (e.g. PAT-2026-XXXX)
        unique_suffix = uuid.uuid4().hex[:6].upper()
        patient_id = f"PAT-{unique_suffix}"

        # 3. Create Patient Profile
        dob = cleaned.get('date_of_birth') or date(2000, 1, 1)
        patient = Patient.objects.create(
            user=user,
            patient_id=patient_id,
            date_of_birth=dob,
            gender=cleaned.get('gender') or 'OTHER',
            blood_group=cleaned.get('blood_group') or 'UNKNOWN',
            phone_number=cleaned['phone_number'],
            address=cleaned.get('address') or 'Not provided',
            emergency_contact=cleaned.get('emergency_contact') or cleaned['phone_number'],
            medical_history=''
        )

        return user, patient
