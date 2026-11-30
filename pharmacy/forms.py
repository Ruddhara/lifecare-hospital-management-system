from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Medicine


COMMON_CATEGORIES = [
    ('', '-- Select Category --'),
    ('Antibiotic', 'Antibiotic'),
    ('Analgesic / Antipyretic', 'Analgesic / Antipyretic'),
    ('Antihistamine', 'Antihistamine'),
    ('Antidiabetic', 'Antidiabetic'),
    ('Cardiovascular / Statin', 'Cardiovascular / Statin'),
    ('Antihypertensive', 'Antihypertensive'),
    ('Antacid / PPI', 'Antacid / PPI'),
    ('NSAID', 'NSAID (Anti-inflammatory)'),
    ('Corticosteroid', 'Corticosteroid'),
    ('Antifungal', 'Antifungal'),
    ('Antiviral', 'Antiviral'),
    ('Bronchodilator', 'Bronchodilator'),
    ('Multivitamin / Supplement', 'Multivitamin / Supplement'),
    ('Other', 'Other Category'),
]


class MedicineForm(forms.ModelForm):
    """
    Form used by Administrators to add and update hospital pharmacy medicine records.
    """
    category = forms.CharField(
        label="Category",
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'list': 'categoryOptions',
            'placeholder': 'e.g. Antibiotic, Analgesic, Antacid'
        }),
        help_text="Select from common categories or type a custom one."
    )
    expiry_date = forms.DateField(
        label="Batch Expiration Date",
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        }),
        help_text="Expiration date indicated on medicine packaging."
    )

    class Meta:
        model = Medicine
        fields = [
            'name',
            'category',
            'manufacturer',
            'batch_number',
            'quantity',
            'unit_price',
            'minimum_stock_level',
            'expiry_date',
            'description',
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Amoxicillin 500mg'
            }),
            'manufacturer': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Pfizer Laboratories, GSK'
            }),
            'batch_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. AMX-2026-001'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'placeholder': 'Current available units in stock'
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.00',
                'placeholder': '0.00'
            }),
            'minimum_stock_level': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'placeholder': 'e.g. 20'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Indications, active ingredients, dosage notes, or storage precautions...'
            }),
        }

    def clean_batch_number(self):
        batch = self.cleaned_data['batch_number'].strip().upper()
        qs = Medicine.objects.filter(batch_number__iexact=batch)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(f"A medicine with batch number '{batch}' already exists in inventory.")
        return batch

    def clean_quantity(self):
        qty = self.cleaned_data.get('quantity')
        if qty is not None and qty < 0:
            raise ValidationError("Quantity cannot be negative.")
        return qty

    def clean_unit_price(self):
        price = self.cleaned_data.get('unit_price')
        if price is not None and price < Decimal('0.00'):
            raise ValidationError("Unit price cannot be negative.")
        return price
