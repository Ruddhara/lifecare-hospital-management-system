from datetime import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from accounts.decorators import admin_required, doctor_required, patient_required
from appointments.models import Appointment, Prescription, PrescriptionItem
from pharmacy.models import Medicine
from .prescription_forms import (
    PrescriptionForm,
    validate_and_extract_medicine_items,
    COMMON_FREQUENCIES,
    COMMON_DURATIONS
)
from .prescription_pdf import generate_prescription_pdf


# ==============================================================================
# 1. SMART PRESCRIPTION ROUTER
# ==============================================================================

@login_required
def prescription_router_view(request):
    """
    Intelligent role-aware router directing authenticated users to their
    respective prescription management view.
    """
    user = request.user
    if user.role == 'ADMIN':
        return redirect('admin_prescription_list')
    elif user.role == 'DOCTOR':
        return redirect('doctor_prescription_list')
    elif user.role == 'PATIENT':
        return redirect('patient_prescription_list')
    return redirect('access_denied')


# ==============================================================================
# 2. DOCTOR – PRESCRIPTION CREATION & SELECTION
# ==============================================================================

@login_required
@doctor_required
def prescription_select_appointment_view(request):
    """
    Allows a doctor to select one of their completed or approved consultations
    to write an electronic prescription.
    """
    if not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Doctor profile not configured. Please contact administrator.")
        return redirect('access_denied')

    doctor = request.user.doctor_profile

    # Fetch doctor's consultations that are eligible for prescription
    appointments = (
        Appointment.objects.filter(doctor=doctor)
        .select_related('patient__user')
        .order_by('-appointment_date', '-appointment_time')
    )

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        appointments = appointments.filter(
            Q(patient__user__first_name__icontains=q) |
            Q(patient__user__last_name__icontains=q) |
            Q(patient__patient_id__icontains=q) |
            Q(reason_for_visit__icontains=q) |
            Q(id__iexact=q)
        )

    paginator = Paginator(appointments, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'appointments': page_obj.object_list,
        'query': q,
        'doctor': doctor,
    }
    return render(request, 'appointments/prescriptions/prescription_select_appointment.html', context)


@login_required
@doctor_required
def prescription_create_view(request, appointment_id):
    """
    Doctor view to generate an electronic prescription with dynamic medicine rows
    for an assigned completed/approved consultation.
    """
    if not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Doctor profile not found.")
        return redirect('access_denied')

    doctor = request.user.doctor_profile
    appointment = get_object_or_404(
        Appointment.objects.select_related('patient__user', 'doctor__user'),
        pk=appointment_id
    )

    # Security: Only assigned doctor can create prescription
    if appointment.doctor_id != doctor.id:
        messages.error(request, "Access Denied: Only the doctor assigned to this appointment can create its prescription.")
        return redirect('access_denied')

    # Duplicate Prevention: If prescription exists, redirect to it
    if hasattr(appointment, 'prescription'):
        messages.info(
            request,
            f"Prescription #RX-{appointment.prescription.id:05d} has already been issued for this appointment."
        )
        return redirect('prescription_detail', pk=appointment.prescription.pk)

    # Validate status (must be APPROVED or COMPLETED)
    if appointment.status not in ['APPROVED', 'COMPLETED']:
        messages.warning(
            request,
            f"Cannot issue a prescription for an appointment with status '{appointment.status}'. Please approve or conduct the consultation first."
        )
        return redirect('appointment_detail', pk=appointment.pk)

    available_medicines = Medicine.objects.all().order_by('name')

    if request.method == 'POST':
        form = PrescriptionForm(request.POST)
        cleaned_items, item_errors = validate_and_extract_medicine_items(request.POST)

        if form.is_valid() and not item_errors:
            with transaction.atomic():
                prescription = form.save(commit=False)
                prescription.patient = appointment.patient
                prescription.doctor = doctor
                prescription.appointment = appointment
                prescription.save()

                for item in cleaned_items:
                    PrescriptionItem.objects.create(
                        prescription=prescription,
                        medicine=item['medicine'],
                        dosage=item['dosage'],
                        frequency=item['frequency'],
                        duration=item['duration'],
                        special_instructions=item['special_instructions']
                    )

                # Ensure consultation status is marked completed
                if appointment.status != 'COMPLETED':
                    appointment.status = 'COMPLETED'
                    appointment.save(update_fields=['status', 'updated_at'])

            messages.success(
                request,
                f"Prescription #RX-{prescription.id:05d} has been successfully created for patient {appointment.patient.user.get_full_name() or appointment.patient.user.username}."
            )
            return redirect('prescription_detail', pk=prescription.pk)
        else:
            if item_errors:
                for err in item_errors:
                    messages.error(request, err)
    else:
        initial_data = {
            'symptoms': appointment.symptoms,
            'prescription_date': timezone.now().date(),
        }
        form = PrescriptionForm(initial=initial_data)
        cleaned_items = []

    context = {
        'appointment': appointment,
        'patient': appointment.patient,
        'doctor': doctor,
        'form': form,
        'medicines': available_medicines,
        'common_frequencies': COMMON_FREQUENCIES,
        'common_durations': COMMON_DURATIONS,
    }
    return render(request, 'appointments/prescriptions/prescription_form.html', context)


@login_required
@doctor_required
def prescription_edit_view(request, pk):
    """
    Allows the issuing doctor to edit clinical notes or prescribed medicines
    of an existing prescription.
    """
    if not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Doctor profile required.")
        return redirect('access_denied')

    doctor = request.user.doctor_profile
    prescription = get_object_or_404(
        Prescription.objects.select_related('patient__user', 'doctor__user', 'appointment'),
        pk=pk
    )

    # Security: Only the issuing doctor can modify
    if prescription.doctor_id != doctor.id:
        messages.error(request, "Access Denied: You cannot modify a prescription written by another doctor.")
        return redirect('access_denied')

    available_medicines = Medicine.objects.all().order_by('name')

    if request.method == 'POST':
        form = PrescriptionForm(request.POST, instance=prescription)
        cleaned_items, item_errors = validate_and_extract_medicine_items(request.POST)

        if form.is_valid() and not item_errors:
            with transaction.atomic():
                form.save()
                # Replace items
                prescription.items.all().delete()
                for item in cleaned_items:
                    PrescriptionItem.objects.create(
                        prescription=prescription,
                        medicine=item['medicine'],
                        dosage=item['dosage'],
                        frequency=item['frequency'],
                        duration=item['duration'],
                        special_instructions=item['special_instructions']
                    )

            messages.success(request, f"Prescription #RX-{prescription.id:05d} has been successfully updated.")
            return redirect('prescription_detail', pk=prescription.pk)
        else:
            if item_errors:
                for err in item_errors:
                    messages.error(request, err)
    else:
        form = PrescriptionForm(instance=prescription)

    context = {
        'prescription': prescription,
        'appointment': prescription.appointment,
        'patient': prescription.patient,
        'doctor': doctor,
        'form': form,
        'medicines': available_medicines,
        'common_frequencies': COMMON_FREQUENCIES,
        'common_durations': COMMON_DURATIONS,
        'is_edit': True,
        'existing_items': prescription.items.select_related('medicine').all(),
    }
    return render(request, 'appointments/prescriptions/prescription_form.html', context)


# ==============================================================================
# 3. PRESCRIPTION DIRECTORIES & LISTS (Role-Segregated)
# ==============================================================================

@login_required
@doctor_required
def doctor_prescription_list_view(request):
    """
    Prescription history log for the logged-in doctor.
    """
    if not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Doctor profile missing.")
        return redirect('access_denied')

    doctor = request.user.doctor_profile
    prescriptions = (
        Prescription.objects.filter(doctor=doctor)
        .select_related('patient__user', 'appointment')
        .prefetch_related('items__medicine')
        .order_by('-prescription_date', '-created_at')
    )

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        prescriptions = prescriptions.filter(
            Q(patient__user__first_name__icontains=q) |
            Q(patient__user__last_name__icontains=q) |
            Q(patient__patient_id__icontains=q) |
            Q(diagnosis__icontains=q) |
            Q(id__iexact=q)
        )

    # Date filter
    date_filter = request.GET.get('date', '').strip()
    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            prescriptions = prescriptions.filter(prescription_date=parsed_date)
        except ValueError:
            pass

    paginator = Paginator(prescriptions, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'prescriptions': page_obj.object_list,
        'query': q,
        'selected_date': date_filter,
        'total_count': paginator.count,
    }
    return render(request, 'appointments/prescriptions/doctor_prescription_list.html', context)


@login_required
@patient_required
def patient_prescription_list_view(request):
    """
    Electronic prescription repository for the logged-in patient.
    Strictly isolated: patients cannot view any other patient's records.
    """
    patient = getattr(request.user, 'patient_profile', None)
    if not patient:
        from patients.utils import ensure_patient_profile
        patient = ensure_patient_profile(request.user)
    prescriptions = (
        Prescription.objects.filter(patient=patient)
        .select_related('doctor__user', 'appointment')
        .prefetch_related('items__medicine')
        .order_by('-prescription_date', '-created_at')
    )

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        prescriptions = prescriptions.filter(
            Q(doctor__user__first_name__icontains=q) |
            Q(doctor__user__last_name__icontains=q) |
            Q(diagnosis__icontains=q) |
            Q(items__medicine__name__icontains=q) |
            Q(id__iexact=q)
        ).distinct()

    # Date filter
    date_filter = request.GET.get('date', '').strip()
    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            prescriptions = prescriptions.filter(prescription_date=parsed_date)
        except ValueError:
            pass

    paginator = Paginator(prescriptions, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'prescriptions': page_obj.object_list,
        'query': q,
        'selected_date': date_filter,
        'total_count': paginator.count,
    }
    return render(request, 'appointments/prescriptions/patient_prescription_list.html', context)


@login_required
@admin_required
def admin_prescription_list_view(request):
    """
    Hospital-wide master prescription directory for administrators.
    Supports auditing, global search, and date filters.
    """
    prescriptions = (
        Prescription.objects.all()
        .select_related('patient__user', 'doctor__user', 'appointment')
        .prefetch_related('items__medicine')
        .order_by('-prescription_date', '-created_at')
    )

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        prescriptions = prescriptions.filter(
            Q(patient__user__first_name__icontains=q) |
            Q(patient__user__last_name__icontains=q) |
            Q(patient__patient_id__icontains=q) |
            Q(doctor__user__first_name__icontains=q) |
            Q(doctor__user__last_name__icontains=q) |
            Q(doctor__doctor_id__icontains=q) |
            Q(appointment__id__iexact=q) |
            Q(diagnosis__icontains=q) |
            Q(id__iexact=q)
        ).distinct()

    # Doctor filter
    doc_id = request.GET.get('doctor', '').strip()
    if doc_id:
        prescriptions = prescriptions.filter(doctor_id=doc_id)

    # Date filter
    date_filter = request.GET.get('date', '').strip()
    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            prescriptions = prescriptions.filter(prescription_date=parsed_date)
        except ValueError:
            pass

    paginator = Paginator(prescriptions, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    from doctors.models import Doctor
    doctors_list = Doctor.objects.select_related('user').order_by('user__first_name')

    context = {
        'page_obj': page_obj,
        'prescriptions': page_obj.object_list,
        'query': q,
        'selected_doctor': doc_id,
        'selected_date': date_filter,
        'doctors_list': doctors_list,
        'total_count': paginator.count,
    }
    return render(request, 'appointments/prescriptions/admin_prescription_list.html', context)


# ==============================================================================
# 4. PRESCRIPTION DETAILS, PDF & PRINTING
# ==============================================================================

@login_required
def prescription_detail_view(request, pk):
    """
    Detailed prescription view with strict object-level security.
    Permitted strictly for:
    - The issuing Doctor
    - The receiving Patient
    - An authorized Administrator
    """
    prescription = get_object_or_404(
        Prescription.objects.select_related('patient__user', 'doctor__user', 'appointment')
        .prefetch_related('items__medicine'),
        pk=pk
    )

    user = request.user
    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and prescription.doctor_id == user.doctor_profile.id)
    is_patient = (user.role == 'PATIENT' and hasattr(user, 'patient_profile') and prescription.patient_id == user.patient_profile.id)

    if not (is_admin or is_doctor or is_patient):
        messages.error(request, "Access Denied: You do not have permission to inspect this medical prescription.")
        return redirect('access_denied')

    context = {
        'prescription': prescription,
        'items': prescription.items.all(),
        'is_admin': is_admin,
        'is_doctor': is_doctor,
        'is_patient': is_patient,
        'can_edit': is_doctor,
    }
    return render(request, 'appointments/prescriptions/prescription_detail.html', context)


@login_required
def prescription_pdf_view(request, pk):
    """
    Generates and streams a professional, branded PDF prescription.
    Secured by the same object-level permissions.
    """
    prescription = get_object_or_404(
        Prescription.objects.select_related('patient__user', 'doctor__user', 'appointment')
        .prefetch_related('items__medicine'),
        pk=pk
    )

    user = request.user
    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and prescription.doctor_id == user.doctor_profile.id)
    is_patient = (user.role == 'PATIENT' and hasattr(user, 'patient_profile') and prescription.patient_id == user.patient_profile.id)

    if not (is_admin or is_doctor or is_patient):
        messages.error(request, "Access Denied: You cannot download this prescription document.")
        return redirect('access_denied')

    pdf_buffer = generate_prescription_pdf(prescription)
    filename = f"Prescription_RX-{prescription.id:05d}_{prescription.patient.patient_id}.pdf"

    response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response


@login_required
def prescription_print_view(request, pk):
    """
    Clean, standalone printable HTML document optimized for paper printing.
    """
    prescription = get_object_or_404(
        Prescription.objects.select_related('patient__user', 'doctor__user', 'appointment')
        .prefetch_related('items__medicine'),
        pk=pk
    )

    user = request.user
    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and prescription.doctor_id == user.doctor_profile.id)
    is_patient = (user.role == 'PATIENT' and hasattr(user, 'patient_profile') and prescription.patient_id == user.patient_profile.id)

    if not (is_admin or is_doctor or is_patient):
        messages.error(request, "Access Denied: You cannot print this prescription.")
        return redirect('access_denied')

    context = {
        'prescription': prescription,
        'items': prescription.items.all(),
        'print_date': timezone.now(),
    }
    return render(request, 'appointments/prescriptions/prescription_print.html', context)
