from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from appointments.models import Appointment, Prescription
from billing.models import Bill, Payment
from .forms import PatientEditForm, PatientCreationForm
from .models import Patient


@login_required
@admin_required
def patient_list_view(request):
    """
    Admin Patient Directory with search, filters (gender, blood group, active status), and pagination.
    """
    patients = Patient.objects.select_related('user').order_by('-registration_date')

    # 1. Search Query
    query = request.GET.get('q', '').strip()
    if query:
        patients = patients.filter(
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(user__username__icontains=query) |
            Q(patient_id__icontains=query) |
            Q(phone_number__icontains=query) |
            Q(user__email__icontains=query)
        )

    # 2. Gender Filter
    gender = request.GET.get('gender', '').strip()
    if gender:
        patients = patients.filter(gender=gender)

    # 3. Blood Group Filter
    blood_group = request.GET.get('blood_group', '').strip()
    if blood_group:
        patients = patients.filter(blood_group=blood_group)

    # 4. Status Filter
    status = request.GET.get('status', '').strip()
    if status == 'active':
        patients = patients.filter(user__is_active=True)
    elif status == 'inactive':
        patients = patients.filter(user__is_active=False)

    # 5. Pagination
    paginator = Paginator(patients, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'patients': page_obj.object_list,
        'query': query,
        'selected_gender': gender,
        'selected_blood_group': blood_group,
        'selected_status': status,
        'gender_choices': Patient.GENDER_CHOICES,
        'blood_group_choices': Patient.BLOOD_GROUP_CHOICES,
        'total_count': paginator.count,
    }
    return render(request, 'patients/patient_list.html', context)


@login_required
@admin_required
def patient_create_view(request):
    """
    Admin-only view to register a new Patient login account and medical profile.
    """
    if request.method == 'POST':
        form = PatientCreationForm(request.POST, request.FILES)
        if form.is_valid():
            user, patient = form.save()
            messages.success(
                request,
                f"Patient '{user.get_full_name() or user.username}' ({patient.patient_id}) registered successfully."
            )
            return redirect('patient_detail', pk=patient.pk)
    else:
        form = PatientCreationForm()

    return render(request, 'patients/patient_form.html', {
        'form': form,
        'action_title': 'Register New Patient',
        'is_create': True,
    })


@login_required
@admin_required
def patient_detail_view(request, pk):
    """
    Admin view to inspect a patient's complete clinical dossier: medical history,
    appointments, prescriptions, and billing ledger.
    """
    patient = get_object_or_404(Patient.objects.select_related('user'), pk=pk)

    # Patient appointments
    appointments = (
        Appointment.objects.filter(patient=patient)
        .select_related('doctor__user')
        .order_by('-appointment_date', '-appointment_time')
    )

    # Patient prescriptions
    prescriptions = (
        Prescription.objects.filter(patient=patient)
        .select_related('doctor__user')
        .prefetch_related('items__medicine')
        .order_by('-prescription_date')
    )

    # Patient billing
    bills = Bill.objects.filter(patient=patient).order_by('-created_at')
    total_billed = bills.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    total_paid = Payment.objects.filter(bill__patient=patient, payment_status='SUCCESSFUL').aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    outstanding = total_billed - total_paid
    if outstanding < Decimal('0.00'):
        outstanding = Decimal('0.00')

    context = {
        'patient': patient,
        'appointments': appointments[:8],
        'total_appointments': appointments.count(),
        'prescriptions': prescriptions[:8],
        'total_prescriptions': prescriptions.count(),
        'bills': bills[:8],
        'total_billed': total_billed,
        'total_paid': total_paid,
        'outstanding_balance': outstanding,
    }
    return render(request, 'patients/patient_detail.html', context)


@login_required
@admin_required
def patient_edit_view(request, pk):
    """
    Admin view to edit existing patient demographic and contact details.
    """
    patient = get_object_or_404(Patient.objects.select_related('user'), pk=pk)

    if request.method == 'POST':
        form = PatientEditForm(request.POST, request.FILES, instance=patient)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Patient {patient.user.get_full_name()} ({patient.patient_id}) record updated successfully."
            )
            return redirect('patient_detail', pk=patient.pk)
    else:
        form = PatientEditForm(instance=patient)

    return render(request, 'patients/patient_form.html', {
        'form': form,
        'patient': patient,
        'action_title': f'Edit Patient - {patient.user.get_full_name()} ({patient.patient_id})',
        'is_create': False,
    })


@login_required
@admin_required
@require_POST
def patient_toggle_status_view(request, pk):
    """
    Toggle patient account status between Active and Deactivated.
    """
    patient = get_object_or_404(Patient.objects.select_related('user'), pk=pk)
    user = patient.user
    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])

    status_str = "Active" if user.is_active else "Deactivated"
    messages.info(request, f"Patient {user.get_full_name()} account status is now {status_str}.")
    return redirect(request.META.get('HTTP_REFERER') or 'patient_list')


@login_required
@admin_required
def patient_delete_view(request, pk):
    """
    Safely deactivate or delete patient record.
    If clinical history (appointments, prescriptions, bills) exists, prevents destructive deletion and offers safe deactivation.
    """
    patient = get_object_or_404(Patient.objects.select_related('user'), pk=pk)
    has_appointments = patient.appointments.exists()
    has_prescriptions = patient.prescriptions.exists()
    has_bills = patient.bills.exists()
    has_history = has_appointments or has_prescriptions or has_bills

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'deactivate' or has_history:
            # Safe Deactivation
            patient.user.is_active = False
            patient.user.save(update_fields=['is_active'])
            messages.warning(
                request,
                f"Patient {patient.user.get_full_name()} account has been safely deactivated. Medical history, prescriptions, and bills preserved."
            )
            return redirect('patient_list')
        else:
            # Permanent delete permitted only when no related records exist
            patient_name = patient.user.get_full_name()
            user = patient.user
            patient.delete()
            user.delete()
            messages.success(request, f"Patient {patient_name} record has been permanently deleted.")
            return redirect('patient_list')

    return render(request, 'patients/patient_confirm_delete.html', {
        'patient': patient,
        'has_history': has_history,
        'appointments_count': patient.appointments.count(),
        'prescriptions_count': patient.prescriptions.count(),
        'bills_count': patient.bills.count(),
    })
