from datetime import date
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from appointments.models import Prescription, PrescriptionItem
from pharmacy.models import Medicine


COMMON_FREQUENCIES = [
    ('', '-- Select Frequency --'),
    ('Once daily (1-0-0)', 'Once daily (Morning)'),
    ('Once daily (0-0-1)', 'Once daily (Night)'),
    ('Twice daily (1-0-1)', 'Twice daily (Morning & Night)'),
    ('Thrice daily (1-1-1)', 'Thrice daily (Morning, Afternoon & Night)'),
    ('Four times daily (1-1-1-1)', 'Four times daily'),
    ('Every 4 hours', 'Every 4 hours'),
    ('Every 6 hours', 'Every 6 hours'),
    ('Every 8 hours', 'Every 8 hours'),
    ('Every 12 hours', 'Every 12 hours'),
    ('As needed (SOS / PRN)', 'As needed (SOS / PRN)'),
    ('Before meals', 'Before meals'),
    ('After meals', 'After meals'),
]

COMMON_DURATIONS = [
    ('', '-- Select Duration --'),
    ('3 Days', '3 Days'),
    ('5 Days', '5 Days'),
    ('7 Days', '7 Days (1 Week)'),
    ('10 Days', '10 Days'),
    ('14 Days', '14 Days (2 Weeks)'),
    ('30 Days', '30 Days (1 Month)'),
    ('60 Days', '60 Days (2 Months)'),
    ('90 Days', '90 Days (3 Months)'),
    ('Continuous / Ongoing', 'Continuous / Ongoing'),
]


class PrescriptionForm(forms.ModelForm):
    """
    Primary clinical diagnosis and instructions form for doctor prescription creation.
    """
    prescription_date = forms.DateField(
        label="Prescription Issue Date",
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
        }),
        initial=date.today
    )
    diagnosis = forms.CharField(
        label="Primary Clinical Diagnosis",
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Enter comprehensive diagnosis and clinical observations...'
        }),
        help_text="Detailed medical diagnosis for the consultation"
    )
    symptoms = forms.CharField(
        label="Patient Symptoms Observed",
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 2,
            'placeholder': 'Symptoms reported by patient or observed during evaluation...'
        }),
        help_text="Optional documented clinical symptoms"
    )
    instructions = forms.CharField(
        label="General & Dietary Instructions",
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'General instructions, dietary advice, rest, exercise, or follow-up schedule...'
        }),
        help_text="Doctor's advice regarding lifestyle, food precautions, and next checkup"
    )

    class Meta:
        model = Prescription
        fields = ['diagnosis', 'symptoms', 'instructions', 'prescription_date']

    def clean_prescription_date(self):
        p_date = self.cleaned_data.get('prescription_date')
        if not p_date:
            p_date = timezone.now().date()
        return p_date


def validate_and_extract_medicine_items(post_data):
    """
    Server-side extraction and validation of dynamic medicine rows submitted by doctor.
    Expects lists from request.POST:
    - medicine_id[] or item_medicine
    - dosage[]
    - frequency[]
    - duration[]
    - special_instructions[]

    Returns:
        tuple (cleaned_items, errors_list)
        where cleaned_items is a list of dicts:
        [{'medicine': MedicineInstance, 'dosage': str, 'frequency': str, 'duration': str, 'special_instructions': str}, ...]
    """
    medicine_ids = post_data.getlist('medicine_id[]') or post_data.getlist('medicine_id')
    dosages = post_data.getlist('dosage[]') or post_data.getlist('dosage')
    frequencies = post_data.getlist('frequency[]') or post_data.getlist('frequency')
    durations = post_data.getlist('duration[]') or post_data.getlist('duration')
    instructions = post_data.getlist('special_instructions[]') or post_data.getlist('special_instructions')

    cleaned_items = []
    errors = []

    total_rows = len(medicine_ids)
    if total_rows == 0:
        errors.append("At least one prescribed medicine item must be added to the prescription.")
        return cleaned_items, errors

    # Cache all medicines to avoid N queries
    valid_medicine_ids = [int(mid) for mid in medicine_ids if mid and mid.isdigit()]
    medicines_dict = {
        m.id: m for m in Medicine.objects.filter(id__in=valid_medicine_ids)
    }

    for idx in range(total_rows):
        row_num = idx + 1
        m_id_str = medicine_ids[idx].strip() if idx < len(medicine_ids) else ''
        dosage = dosages[idx].strip() if idx < len(dosages) else ''
        frequency = frequencies[idx].strip() if idx < len(frequencies) else ''
        duration = durations[idx].strip() if idx < len(durations) else ''
        inst = instructions[idx].strip() if idx < len(instructions) else ''

        # Skip completely empty rows if any
        if not m_id_str and not dosage and not frequency and not duration:
            continue

        row_errors = []
        medicine_obj = None

        if not m_id_str:
            row_errors.append(f"Row {row_num}: Please select a medicine.")
        else:
            try:
                m_id = int(m_id_str)
                medicine_obj = medicines_dict.get(m_id)
                if not medicine_obj:
                    row_errors.append(f"Row {row_num}: Selected medicine is not recognized in pharmacy inventory.")
                elif medicine_obj.is_expired:
                    row_errors.append(f"Row {row_num}: Medicine '{medicine_obj.name}' (Batch: {medicine_obj.batch_number}) expired on {medicine_obj.expiry_date} and cannot be prescribed.")
                elif medicine_obj.quantity <= 0:
                    row_errors.append(f"Row {row_num}: Medicine '{medicine_obj.name}' (Batch: {medicine_obj.batch_number}) is currently out of stock.")
            except (ValueError, TypeError):
                row_errors.append(f"Row {row_num}: Invalid medicine identifier.")

        if not dosage:
            row_errors.append(f"Row {row_num}: Dosage is required (e.g. 500mg, 1 tablet).")
        if not frequency:
            row_errors.append(f"Row {row_num}: Frequency is required (e.g. Twice daily).")
        if not duration:
            row_errors.append(f"Row {row_num}: Duration is required (e.g. 5 Days).")

        if row_errors:
            errors.extend(row_errors)
        else:
            cleaned_items.append({
                'medicine': medicine_obj,
                'dosage': dosage,
                'frequency': frequency,
                'duration': duration,
                'special_instructions': inst
            })

    if not cleaned_items and not errors:
        errors.append("At least one valid medicine item must be specified.")

    return cleaned_items, errors
