from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.models import CustomUser
from .models import Patient
from .utils import generate_unique_patient_id


class PatientCreationForm(forms.Form):
    """
    Form used by Administrators to register a new Patient login account and medical profile.
    """
    # 1. CustomUser Credentials
    first_name = forms.CharField(
        label="First Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Eleanor'})
    )
    last_name = forms.CharField(
        label="Last Name",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Vance'})
    )
    username = forms.CharField(
        label="Username",
        max_length=150,
        help_text="Login username for patient portal. Alphanumeric characters and @/./+/-/_ only.",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'eleanor_vance'})
    )
    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'patient@example.com'})
    )
    password = forms.CharField(
        label="Account Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Create strong password'})
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Repeat password'})
    )

    # 2. Patient Demographics & Profile
    patient_id = forms.CharField(
        label="Patient ID",
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. PAT-00123'}),
        help_text="Unique patient identification code (auto-generated)."
    )
    date_of_birth = forms.DateField(
        label="Date of Birth",
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    gender = forms.ChoiceField(
        label="Gender",
        choices=Patient.GENDER_CHOICES,
        initial='FEMALE',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    blood_group = forms.ChoiceField(
        label="Blood Group",
        choices=Patient.BLOOD_GROUP_CHOICES,
        initial='UNKNOWN',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    phone_number = forms.CharField(
        label="Primary Phone Number",
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1 (555) 000-0000'})
    )
    emergency_contact = forms.CharField(
        label="Emergency Contact Number",
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Next of kin contact'})
    )
    address = forms.CharField(
        label="Residential Address",
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Full residential address'})
    )
    medical_history = forms.CharField(
        label="Past Medical History / Allergies",
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Allergies, chronic conditions, prior surgeries...'})
    )
    profile_image = forms.ImageField(
        label="Profile Photograph",
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.initial.get('patient_id'):
            self.initial['patient_id'] = generate_unique_patient_id()

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if CustomUser.objects.filter(username__iexact=username).exists():
            raise ValidationError("A user account with this username already exists. Please choose a different one.")
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email address is already registered.")
        return email

    def clean_patient_id(self):
        patient_id = self.cleaned_data['patient_id'].strip().upper()
        if Patient.objects.filter(patient_id__iexact=patient_id).exists():
            raise ValidationError(f"Patient ID '{patient_id}' is already assigned. Please use another code.")
        return patient_id

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password:
            if password != confirm_password:
                self.add_error('confirm_password', "Passwords do not match. Please re-enter.")
            else:
                try:
                    validate_password(password)
                except ValidationError as error:
                    self.add_error('password', error)

        return cleaned_data

    @transaction.atomic
    def save(self):
        """
        Creates CustomUser (role='PATIENT') and linked Patient record atomically.
        """
        cleaned = self.cleaned_data

        # 1. Create CustomUser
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

        # 2. Create linked Patient profile
        patient = Patient.objects.create(
            user=user,
            patient_id=cleaned['patient_id'],
            date_of_birth=cleaned['date_of_birth'],
            gender=cleaned['gender'],
            blood_group=cleaned['blood_group'],
            phone_number=cleaned['phone_number'],
            emergency_contact=cleaned['emergency_contact'],
            address=cleaned['address'],
            medical_history=cleaned.get('medical_history') or '',
            profile_image=cleaned.get('profile_image') or None
        )

        return user, patient


class PatientEditForm(forms.ModelForm):
    """
    Form used by Administrators to edit existing Patient records and associated user profile.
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
        model = Patient
        fields = [
            'patient_id',
            'date_of_birth',
            'gender',
            'blood_group',
            'phone_number',
            'emergency_contact',
            'address',
            'medical_history',
            'profile_image',
        ]
        widgets = {
            'patient_id': forms.TextInput(attrs={'class': 'form-control', 'readonly': 'readonly'}),
            'date_of_birth': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'gender': forms.Select(attrs={'class': 'form-select'}),
            'blood_group': forms.Select(attrs={'class': 'form-select'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'medical_history': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'profile_image': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exclude(pk=self.instance.user.pk).exists():
            raise ValidationError("This email address is already in use by another user account.")
        return email

    @transaction.atomic
    def save(self, commit=True):
        patient = super().save(commit=False)
        user = patient.user
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        user.save()

        if commit:
            patient.save()
        return patient
