from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError

from appointments.models import Appointment
from patients.models import Patient
from .models import Bill, Payment
from .utils import generate_unique_bill_number, generate_unique_receipt_number


class BillForm(forms.ModelForm):
    """
    Form used by Administrators to generate hospital bills for patient consultations.
    """
    bill_number = forms.CharField(
        label="Bill / Invoice Number",
        max_length=30,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Auto-generated if left blank'
        }),
        help_text="Unique invoice reference number."
    )
    patient = forms.ModelChoiceField(
        label="Select Patient",
        queryset=Patient.objects.select_related('user').all().order_by('user__first_name'),
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Patient receiving hospital services."
    )
    appointment = forms.ModelChoiceField(
        label="Associated Consultation (Optional)",
        queryset=Appointment.objects.select_related('patient__user', 'doctor__user').all().order_by('-appointment_date'),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Link this bill to a consultation session."
    )
    consultation_fee = forms.DecimalField(
        label="Consultation Fee (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        initial=Decimal('0.00'),
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    medicine_charges = forms.DecimalField(
        label="Pharmacy / Medicine Charges (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        initial=Decimal('0.00'),
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    other_charges = forms.DecimalField(
        label="Diagnostic, Lab & Other Charges (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        initial=Decimal('0.00'),
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )

    class Meta:
        model = Bill
        fields = [
            'bill_number',
            'patient',
            'appointment',
            'consultation_fee',
            'medicine_charges',
            'other_charges',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.initial.get('bill_number'):
            self.initial['bill_number'] = generate_unique_bill_number()

    def clean_bill_number(self):
        num = self.cleaned_data.get('bill_number')
        if not num or not num.strip():
            num = generate_unique_bill_number()
        else:
            num = num.strip().upper()
            qs = Bill.objects.filter(bill_number__iexact=num)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError(f"Bill number '{num}' is already assigned. Please use another reference.")
        return num

    def clean(self):
        cleaned_data = super().clean()
        patient = cleaned_data.get('patient')
        appointment = cleaned_data.get('appointment')

        if appointment and patient:
            # 1. Verify appointment patient matches selected patient
            if appointment.patient_id != patient.id:
                self.add_error(
                    'appointment',
                    f"Selected appointment #{appointment.id} belongs to patient "
                    f"'{appointment.patient.user.get_full_name() or appointment.patient.user.username}' ({appointment.patient.patient_id}), "
                    f"not '{patient.user.get_full_name() or patient.user.username}'."
                )

            # 2. Prevent duplicate billing for the same appointment
            conflict = Bill.objects.filter(appointment=appointment)
            if self.instance and self.instance.pk:
                conflict = conflict.exclude(pk=self.instance.pk)
            if conflict.exists():
                existing_bill = conflict.first()
                self.add_error(
                    'appointment',
                    f"Appointment #{appointment.id} already has Bill #{existing_bill.bill_number} associated with it."
                )

        return cleaned_data


class BillEditForm(forms.ModelForm):
    """
    Form allowing Administrators to update itemized charge components of an existing bill.
    """
    consultation_fee = forms.DecimalField(
        label="Consultation Fee (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    medicine_charges = forms.DecimalField(
        label="Pharmacy / Medicine Charges (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    other_charges = forms.DecimalField(
        label="Diagnostic, Lab & Other Charges (₹)",
        min_value=Decimal('0.00'),
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )

    class Meta:
        model = Bill
        fields = [
            'consultation_fee',
            'medicine_charges',
            'other_charges',
        ]

    def clean(self):
        cleaned_data = super().clean()
        fee = cleaned_data.get('consultation_fee') or Decimal('0.00')
        meds = cleaned_data.get('medicine_charges') or Decimal('0.00')
        other = cleaned_data.get('other_charges') or Decimal('0.00')
        new_total = fee + meds + other

        # Check that new total cannot be reduced below already settled payments
        if self.instance and self.instance.pk:
            total_paid = self.instance.total_paid
            if new_total < total_paid:
                self.add_error(
                    'other_charges',
                    f"New total amount (₹{new_total}) cannot be less than total amount already paid (₹{total_paid})."
                )

        return cleaned_data


class PaymentForm(forms.ModelForm):
    """
    Form allowing Administrators to record full or partial payments towards a bill.
    """
    amount_paid = forms.DecimalField(
        label="Payment Amount (₹)",
        min_value=Decimal('0.01'),
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.01',
            'placeholder': 'Enter payment amount'
        }),
        help_text="Amount received in this transaction."
    )
    payment_method = forms.ChoiceField(
        label="Payment Channel / Method",
        choices=Payment.METHOD_CHOICES,
        initial='CASH',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    transaction_reference = forms.CharField(
        label="Transaction Reference / Receipt #",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Auto-generated receipt number if blank'
        }),
        help_text="UPI ref, Cheque number, Card auth code, or leave blank for auto receipt."
    )
    notes = forms.CharField(
        label="Payment Remarks / Notes",
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 2,
            'placeholder': 'Optional cashier notes or remarks...'
        })
    )

    class Meta:
        model = Payment
        fields = [
            'amount_paid',
            'payment_method',
            'transaction_reference',
            'notes',
        ]

    def __init__(self, *args, bill=None, **kwargs):
        self.bill = bill
        super().__init__(*args, **kwargs)
        if self.bill:
            # Pre-fill amount with remaining balance due
            self.fields['amount_paid'].initial = self.bill.balance_due
            self.fields['amount_paid'].help_text = f"Remaining balance due on this bill is ₹{self.bill.balance_due}."

    def clean_amount_paid(self):
        amount = self.cleaned_data.get('amount_paid')
        if amount is None or amount <= Decimal('0.00'):
            raise ValidationError("Payment amount must be greater than zero.")

        if self.bill:
            balance = self.bill.balance_due
            if amount > balance:
                raise ValidationError(
                    f"Payment amount (₹{amount}) cannot exceed the remaining balance due of ₹{balance}."
                )
        return amount

    def clean_transaction_reference(self):
        ref = self.cleaned_data.get('transaction_reference')
        if not ref or not ref.strip():
            ref = generate_unique_receipt_number()
        else:
            ref = ref.strip().upper()
        return ref
