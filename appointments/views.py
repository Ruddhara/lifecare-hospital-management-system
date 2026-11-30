from datetime import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required, doctor_required, patient_required
from doctors.models import Doctor
from .forms import (
    PatientAppointmentBookingForm,
    AppointmentRescheduleForm,
    AppointmentRejectForm,
)
from .models import Appointment


@login_required
def appointment_router_view(request):
    """
    Central router that navigates users to their role-appropriate appointment view.
    """
    role = getattr(request.user, 'role', '').upper()
    if role == 'ADMIN':
        return redirect('admin_appointment_list')
    elif role == 'DOCTOR':
        return redirect('doctor_appointment_list')
    elif role == 'PATIENT':
        return redirect('patient_appointment_list')
    return redirect('home')


# ==============================================================================
# 1. PATIENT BOOKING & APPOINTMENT LIST
# ==============================================================================

@login_required
@patient_required
def appointment_book_view(request):
    """
    Patient view to schedule a clinical consultation with an available doctor.
    """
    patient = getattr(request.user, 'patient_profile', None)
    if not patient:
        from patients.utils import ensure_patient_profile
        patient = ensure_patient_profile(request.user)

    if request.method == 'POST':
        form = PatientAppointmentBookingForm(request.POST, patient=patient)
        if form.is_valid():
            with transaction.atomic():
                appointment = form.save(commit=False)
                appointment.patient = patient
                appointment.status = 'PENDING'
                appointment.save()

            messages.success(
                request,
                f"Appointment successfully requested! Booking reference #{appointment.id} with Dr. {appointment.doctor.user.get_full_name()} is pending approval."
            )
            return redirect('appointment_detail', pk=appointment.pk)
    else:
        # Pre-select doctor if doctor_id passed in query string
        initial_data = {}
        doctor_id = request.GET.get('doctor')
        if doctor_id:
            try:
                initial_data['doctor'] = Doctor.objects.get(pk=doctor_id, availability_status=True)
            except Doctor.DoesNotExist:
                pass
        form = PatientAppointmentBookingForm(initial=initial_data, patient=patient)

    available_doctors = Doctor.objects.filter(availability_status=True, user__is_active=True).select_related('user')
    return render(request, 'appointments/booking_form.html', {
        'form': form,
        'available_doctors': available_doctors,
        'today': timezone.now().date(),
    })


@login_required
@patient_required
def patient_appointment_list_view(request):
    """
    List of consultations for the currently logged-in patient.
    """
    patient = getattr(request.user, 'patient_profile', None)
    if not patient:
        from patients.utils import ensure_patient_profile
        patient = ensure_patient_profile(request.user)

    today = timezone.now().date()
    all_appointments = (
        Appointment.objects.filter(patient=patient)
        .select_related('doctor__user')
        .order_by('-appointment_date', '-appointment_time')
    )

    filter_tab = request.GET.get('tab', 'upcoming')
    if filter_tab == 'upcoming':
        appointments = all_appointments.filter(appointment_date__gte=today).exclude(status__in=['COMPLETED', 'CANCELLED', 'REJECTED'])
    elif filter_tab == 'past':
        appointments = all_appointments.filter(Q(appointment_date__lt=today) | Q(status__in=['COMPLETED', 'CANCELLED', 'REJECTED']))
    else:
        appointments = all_appointments

    paginator = Paginator(appointments, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'appointments': page_obj.object_list,
        'filter_tab': filter_tab,
        'total_count': all_appointments.count(),
        'upcoming_count': all_appointments.filter(appointment_date__gte=today).exclude(status__in=['COMPLETED', 'CANCELLED', 'REJECTED']).count(),
    }
    return render(request, 'appointments/patient_appointment_list.html', context)


# ==============================================================================
# 2. DOCTOR APPOINTMENT MANAGEMENT
# ==============================================================================

@login_required
@doctor_required
def doctor_appointment_list_view(request):
    """
    Consultation schedule view exclusively for the logged-in doctor.
    """
    doctor = getattr(request.user, 'doctor_profile', None)
    if not doctor:
        return redirect('doctor_dashboard')

    today = timezone.now().date()
    all_appointments = (
        Appointment.objects.filter(doctor=doctor)
        .select_related('patient__user')
        .order_by('-appointment_date', '-appointment_time')
    )

    tab = request.GET.get('tab', 'today')
    if tab == 'today':
        appointments = all_appointments.filter(appointment_date=today)
    elif tab == 'upcoming':
        appointments = all_appointments.filter(appointment_date__gt=today).exclude(status__in=['COMPLETED', 'CANCELLED', 'REJECTED'])
    elif tab == 'pending':
        appointments = all_appointments.filter(status='PENDING')
    elif tab == 'completed':
        appointments = all_appointments.filter(status='COMPLETED')
    else:
        appointments = all_appointments

    paginator = Paginator(appointments, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'appointments': page_obj.object_list,
        'tab': tab,
        'today': today,
        'today_count': all_appointments.filter(appointment_date=today).count(),
        'pending_count': all_appointments.filter(status='PENDING').count(),
        'upcoming_count': all_appointments.filter(appointment_date__gt=today).exclude(status__in=['COMPLETED', 'CANCELLED', 'REJECTED']).count(),
    }
    return render(request, 'appointments/doctor_appointment_list.html', context)


# ==============================================================================
# 3. ADMIN APPOINTMENT DIRECTORY
# ==============================================================================

@login_required
@admin_required
def admin_appointment_list_view(request):
    """
    Enterprise appointment management directory for administrators.
    """
    appointments = (
        Appointment.objects.select_related('patient__user', 'doctor__user')
        .order_by('-appointment_date', '-appointment_time')
    )

    # 1. Search Query
    query = request.GET.get('q', '').strip()
    if query:
        appointments = appointments.filter(
            Q(patient__user__first_name__icontains=query) |
            Q(patient__user__last_name__icontains=query) |
            Q(patient__patient_id__icontains=query) |
            Q(doctor__user__first_name__icontains=query) |
            Q(doctor__user__last_name__icontains=query) |
            Q(doctor__doctor_id__icontains=query) |
            Q(reason_for_visit__icontains=query) |
            Q(id__iexact=query)
        )

    # 2. Doctor Filter
    doctor_id = request.GET.get('doctor', '').strip()
    if doctor_id:
        appointments = appointments.filter(doctor_id=doctor_id)

    # 3. Status Filter
    status = request.GET.get('status', '').strip().upper()
    if status and status in dict(Appointment.STATUS_CHOICES):
        appointments = appointments.filter(status=status)

    # 4. Date Filter
    date_filter = request.GET.get('date', '').strip()
    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            appointments = appointments.filter(appointment_date=parsed_date)
        except ValueError:
            pass

    # Pagination
    paginator = Paginator(appointments, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    doctors_list = Doctor.objects.select_related('user').order_by('user__first_name')

    context = {
        'page_obj': page_obj,
        'appointments': page_obj.object_list,
        'query': query,
        'selected_doctor': doctor_id,
        'selected_status': status,
        'selected_date': date_filter,
        'doctors_list': doctors_list,
        'status_choices': Appointment.STATUS_CHOICES,
        'total_count': paginator.count,
    }
    return render(request, 'appointments/admin_appointment_list.html', context)


# ==============================================================================
# 4. SHARED DETAILS & STATUS ACTION HANDLERS
# ==============================================================================

@login_required
def appointment_detail_view(request, pk):
    """
    Detailed consultation chart view.
    Enforces strict object-level security: only the consulting Doctor,
    the Patient, or an Administrator can access this record.
    """
    appointment = get_object_or_404(
        Appointment.objects.select_related('patient__user', 'doctor__user'),
        pk=pk
    )

    # Object-level Security Check
    user = request.user
    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and appointment.doctor_id == user.doctor_profile.id)
    is_patient = (user.role == 'PATIENT' and hasattr(user, 'patient_profile') and appointment.patient_id == user.patient_profile.id)

    if not (is_admin or is_doctor or is_patient):
        messages.error(request, "Access Denied: You are not authorized to view this appointment record.")
        return redirect('access_denied')

    reject_form = AppointmentRejectForm()

    context = {
        'appointment': appointment,
        'is_admin': is_admin,
        'is_doctor': is_doctor,
        'is_patient': is_patient,
        'reject_form': reject_form,
    }
    return render(request, 'appointments/appointment_detail.html', context)


@login_required
@require_POST
def appointment_approve_view(request, pk):
    """
    Approve an appointment request. Permitted for consulting Doctor or Admin.
    """
    appointment = get_object_or_404(Appointment, pk=pk)
    user = request.user

    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and appointment.doctor_id == user.doctor_profile.id)

    if not (is_admin or is_doctor):
        messages.error(request, "You are not authorized to approve this appointment.")
        return redirect('access_denied')

    if appointment.status != 'PENDING':
        messages.warning(request, f"Appointment #{appointment.id} cannot be approved because it is already {appointment.status}.")
    else:
        appointment.status = 'APPROVED'
        appointment.save(update_fields=['status', 'updated_at'])
        messages.success(request, f"Appointment #{appointment.id} has been successfully approved.")

    return redirect(request.META.get('HTTP_REFERER') or 'appointment_detail', pk=appointment.pk)


@login_required
def appointment_reject_view(request, pk):
    """
    Reject an appointment request with justification. Permitted for consulting Doctor or Admin.
    """
    appointment = get_object_or_404(Appointment, pk=pk)
    user = request.user

    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and appointment.doctor_id == user.doctor_profile.id)

    if not (is_admin or is_doctor):
        messages.error(request, "You are not authorized to reject this appointment.")
        return redirect('access_denied')

    if request.method == 'POST':
        form = AppointmentRejectForm(request.POST)
        if form.is_valid():
            appointment.status = 'REJECTED'
            appointment.rejection_reason = form.cleaned_data['rejection_reason']
            appointment.save(update_fields=['status', 'rejection_reason', 'updated_at'])
            messages.warning(request, f"Appointment #{appointment.id} has been rejected.")
            return redirect('appointment_detail', pk=appointment.pk)
    else:
        form = AppointmentRejectForm()

    return render(request, 'appointments/appointment_reject.html', {
        'appointment': appointment,
        'form': form,
    })


@login_required
@require_POST
def appointment_complete_view(request, pk):
    """
    Mark an approved appointment as completed. Permitted for consulting Doctor or Admin.
    """
    appointment = get_object_or_404(Appointment, pk=pk)
    user = request.user

    is_admin = (user.role == 'ADMIN')
    is_doctor = (user.role == 'DOCTOR' and hasattr(user, 'doctor_profile') and appointment.doctor_id == user.doctor_profile.id)

    if not (is_admin or is_doctor):
        messages.error(request, "You are not authorized to complete this appointment.")
        return redirect('access_denied')

    if appointment.status != 'APPROVED':
        messages.warning(request, f"Only approved appointments can be marked completed.")
    else:
        appointment.status = 'COMPLETED'
        appointment.save(update_fields=['status', 'updated_at'])
        messages.success(request, f"Appointment #{appointment.id} has been marked completed.")

    return redirect(request.META.get('HTTP_REFERER') or 'appointment_detail', pk=appointment.pk)


@login_required
def appointment_cancel_view(request, pk):
    """
    Cancel an appointment. Permitted for the booking Patient or an Admin.
    """
    appointment = get_object_or_404(Appointment, pk=pk)
    user = request.user

    is_admin = (user.role == 'ADMIN')
    is_patient = (user.role == 'PATIENT' and hasattr(user, 'patient_profile') and appointment.patient_id == user.patient_profile.id)

    if not (is_admin or is_patient):
        messages.error(request, "You are not authorized to cancel this appointment.")
        return redirect('access_denied')

    if appointment.status in ['COMPLETED', 'CANCELLED', 'REJECTED']:
        messages.warning(request, f"Cannot cancel an appointment that is already {appointment.status}.")
        return redirect('appointment_detail', pk=appointment.pk)

    if request.method == 'POST':
        reason = request.POST.get('rejection_reason', 'Cancelled by user.')
        appointment.status = 'CANCELLED'
        appointment.rejection_reason = reason
        appointment.save(update_fields=['status', 'rejection_reason', 'updated_at'])
        messages.info(request, f"Appointment #{appointment.id} has been cancelled.")
        return redirect('appointment_detail', pk=appointment.pk)

    return render(request, 'appointments/appointment_cancel.html', {'appointment': appointment})


@login_required
@admin_required
def appointment_reschedule_view(request, pk):
    """
    Admin view to reschedule an appointment safely to a new available time slot.
    """
    appointment = get_object_or_404(Appointment, pk=pk)

    if appointment.status in ['COMPLETED', 'CANCELLED']:
        messages.error(request, f"Cannot reschedule an appointment that is {appointment.status}.")
        return redirect('appointment_detail', pk=appointment.pk)

    if request.method == 'POST':
        form = AppointmentRescheduleForm(appointment=appointment, data=request.POST)
        if form.is_valid():
            appointment.appointment_date = form.cleaned_data['appointment_date']
            time_val = form.cleaned_data['appointment_time']
            if isinstance(time_val, str):
                time_val = datetime.strptime(time_val, '%H:%M:%S').time()
            appointment.appointment_time = time_val
            appointment.status = 'APPROVED'
            appointment.save(update_fields=['appointment_date', 'appointment_time', 'status', 'updated_at'])
            messages.success(
                request,
                f"Appointment #{appointment.id} successfully rescheduled to {appointment.appointment_date.strftime('%b %d, %Y')} at {appointment.appointment_time.strftime('%I:%M %p')}."
            )
            return redirect('appointment_detail', pk=appointment.pk)
    else:
        form = AppointmentRescheduleForm(appointment=appointment)

    return render(request, 'appointments/appointment_reschedule.html', {
        'appointment': appointment,
        'form': form,
    })
