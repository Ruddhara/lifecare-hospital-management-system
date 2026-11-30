from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from appointments.models import Appointment
from .forms import DoctorCreationForm, DoctorEditForm, DEPARTMENT_CHOICES
from .models import Doctor


@login_required
@admin_required
def doctor_list_view(request):
    """
    Admin Doctor Directory with search, department filtering, availability filtering, and pagination.
    """
    doctors = Doctor.objects.select_related('user').order_by('-created_at')

    # 1. Search Query (name, doctor_id, specialization)
    query = request.GET.get('q', '').strip()
    if query:
        doctors = doctors.filter(
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(user__username__icontains=query) |
            Q(doctor_id__icontains=query) |
            Q(specialization__icontains=query) |
            Q(department__icontains=query)
        )

    # 2. Department Filter
    department = request.GET.get('department', '').strip()
    if department:
        doctors = doctors.filter(department=department)

    # 3. Availability Filter
    availability = request.GET.get('availability', '').strip()
    if availability == 'available':
        doctors = doctors.filter(availability_status=True)
    elif availability == 'unavailable':
        doctors = doctors.filter(availability_status=False)

    # 4. Pagination (10 per page)
    paginator = Paginator(doctors, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Distinct departments for filter dropdown
    departments_list = [dept[0] for dept in DEPARTMENT_CHOICES if dept[0]]

    context = {
        'page_obj': page_obj,
        'doctors': page_obj.object_list,
        'query': query,
        'selected_department': department,
        'selected_availability': availability,
        'departments_list': departments_list,
        'total_count': paginator.count,
    }
    return render(request, 'doctors/doctor_list.html', context)


@login_required
@admin_required
def doctor_create_view(request):
    """
    Admin View to register a new Doctor user and clinical profile.
    """
    if request.method == 'POST':
        form = DoctorCreationForm(request.POST, request.FILES)
        if form.is_valid():
            doctor = form.save()
            messages.success(
                request,
                f"Doctor Dr. {doctor.user.get_full_name()} ({doctor.doctor_id}) has been successfully created."
            )
            return redirect('doctor_detail', pk=doctor.pk)
    else:
        form = DoctorCreationForm()

    return render(request, 'doctors/doctor_form.html', {
        'form': form,
        'action_title': 'Add New Doctor',
        'is_create': True
    })


@login_required
@admin_required
def doctor_detail_view(request, pk):
    """
    View complete Doctor profile, credentials, and associated appointments.
    """
    doctor = get_object_or_404(Doctor.objects.select_related('user'), pk=pk)

    # Clinical statistics
    appointments = Appointment.objects.filter(doctor=doctor).select_related('patient__user').order_by('-appointment_date', '-appointment_time')
    total_appts = appointments.count()
    completed_appts = appointments.filter(status='COMPLETED').count()
    pending_appts = appointments.filter(status='PENDING').count()

    context = {
        'doctor': doctor,
        'total_appointments': total_appts,
        'completed_appointments': completed_appts,
        'pending_appointments': pending_appts,
        'recent_appointments': appointments[:8],
    }
    return render(request, 'doctors/doctor_detail.html', context)


@login_required
@admin_required
def doctor_edit_view(request, pk):
    """
    Admin View to edit an existing doctor's profile and user details.
    """
    doctor = get_object_or_404(Doctor.objects.select_related('user'), pk=pk)

    if request.method == 'POST':
        form = DoctorEditForm(request.POST, request.FILES, instance=doctor)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Doctor Dr. {doctor.user.get_full_name()} profile has been updated successfully."
            )
            return redirect('doctor_detail', pk=doctor.pk)
    else:
        form = DoctorEditForm(instance=doctor)

    return render(request, 'doctors/doctor_form.html', {
        'form': form,
        'doctor': doctor,
        'action_title': f'Edit Profile - Dr. {doctor.user.get_full_name()}',
        'is_create': False
    })


@login_required
@admin_required
@require_POST
def doctor_toggle_status_view(request, pk):
    """
    Toggle doctor availability status between Available and Unavailable.
    """
    doctor = get_object_or_404(Doctor, pk=pk)
    doctor.availability_status = not doctor.availability_status
    doctor.save(update_fields=['availability_status', 'updated_at'])

    status_str = "Available" if doctor.availability_status else "Unavailable / Off Duty"
    messages.info(request, f"Dr. {doctor.user.get_full_name()} is now marked as {status_str}.")
    return redirect(request.META.get('HTTP_REFERER') or 'doctor_list')


@login_required
@admin_required
def doctor_delete_view(request, pk):
    """
    Safely deactivate or delete doctor.
    If doctor has appointments or clinical history, prevents destructive deletion and offers safe deactivation.
    """
    doctor = get_object_or_404(Doctor.objects.select_related('user'), pk=pk)
    has_history = doctor.appointments.exists() or doctor.prescriptions.exists()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'deactivate' or has_history:
            # Safe Deactivation
            doctor.availability_status = False
            doctor.user.is_active = False
            doctor.user.save(update_fields=['is_active'])
            doctor.save(update_fields=['availability_status', 'updated_at'])
            messages.warning(
                request,
                f"Dr. {doctor.user.get_full_name()} has been safely deactivated. Clinical history and appointments preserved."
            )
            return redirect('doctor_list')
        else:
            # Hard delete permitted only when no related records exist
            doctor_name = doctor.user.get_full_name()
            user = doctor.user
            doctor.delete()
            user.delete()
            messages.success(request, f"Doctor Dr. {doctor_name} record has been permanently removed.")
            return redirect('doctor_list')

    return render(request, 'doctors/doctor_confirm_delete.html', {
        'doctor': doctor,
        'has_history': has_history,
        'appointments_count': doctor.appointments.count(),
        'prescriptions_count': doctor.prescriptions.count(),
    })
