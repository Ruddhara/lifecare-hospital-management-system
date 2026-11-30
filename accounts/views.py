from decimal import Decimal
from datetime import date, timedelta
import json

from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, F, Q
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import LoginForm, PatientRegistrationForm
from .decorators import admin_required, doctor_required, patient_required
from .models import CustomUser
from doctors.models import Doctor
from patients.models import Patient
from appointments.models import Appointment, Prescription, PrescriptionItem
from pharmacy.models import Medicine
from billing.models import Bill, Payment


def redirect_by_role(user):
    """
    Helper function to determine the target dashboard URL according to user role.
    """
    role = getattr(user, 'role', '').upper()
    if role == 'ADMIN':
        return redirect('admin_dashboard')
    elif role == 'DOCTOR':
        return redirect('doctor_dashboard')
    elif role == 'PATIENT':
        return redirect('patient_dashboard')
    return redirect('home')


def login_view(request):
    """
    Professional login view accepting username or email and password.
    Redirects authenticated users directly to their respective role dashboards.
    """
    if request.user.is_authenticated:
        return redirect_by_role(request.user)

    if request.method == 'POST':
        form = LoginForm(request=request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            display_name = user.get_full_name() or user.username
            messages.success(request, f"Welcome back, {display_name}!")

            # Honor 'next' parameter if present and safe
            next_url = request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)

            return redirect_by_role(user)
    else:
        form = LoginForm(request=request)

    return render(request, 'accounts/login.html', {'form': form})


def register_patient_view(request):
    """
    Public registration view for patients only.
    Automatically assigns role='PATIENT' and creates both user and patient profile.
    """
    if request.user.is_authenticated:
        return redirect_by_role(request.user)

    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            user, patient = form.save()
            auth_login(request, user, backend='accounts.backends.EmailOrUsernameModelBackend')
            messages.success(
                request,
                f"Registration successful! Welcome, {user.first_name}. Your Patient ID is {patient.patient_id}."
            )
            return redirect('patient_dashboard')
    else:
        form = PatientRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def logout_view(request):
    """
    Secure logout view that invalidates session and redirects to login with confirmation.
    """
    if request.user.is_authenticated:
        auth_logout(request)
        messages.info(request, "You have been logged out successfully. Have a healthy day!")
    return redirect('login')


@login_required
def dashboard_redirect_view(request):
    """
    Central router that redirects any logged-in user to their role-specific dashboard.
    """
    return redirect_by_role(request.user)


@login_required
@admin_required
def admin_dashboard_view(request):
    """
    Admin control dashboard with real-time PostgreSQL metrics, chart data, and quick links.
    """
    today = timezone.now().date()

    # Core system counts
    total_doctors = Doctor.objects.count()
    total_patients = Patient.objects.count()
    total_appointments = Appointment.objects.count()
    today_appointments = Appointment.objects.filter(appointment_date=today).count()
    pending_appointments = Appointment.objects.filter(status='PENDING').count()

    # Total successful revenue
    revenue_agg = Payment.objects.filter(payment_status='SUCCESSFUL').aggregate(total=Sum('amount_paid'))
    total_revenue = revenue_agg['total'] or Decimal('0.00')

    # Low-stock medicine count (active batches strictly below threshold and not expired or depleted)
    low_stock_medicines = Medicine.objects.filter(
        quantity__lte=F('minimum_stock_level'),
        quantity__gt=0,
        expiry_date__gte=today
    ).count()

    # Recent appointments
    recent_appointments = (
        Appointment.objects.select_related('patient__user', 'doctor__user')
        .order_by('-appointment_date', '-appointment_time')[:8]
    )
    recent_users = CustomUser.objects.order_by('-date_joined')[:5]

    # Historical 6-month data for interactive Chart.js graphs
    months_labels = []
    appointments_series = []
    revenue_series = []

    for i in range(5, -1, -1):
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1

        first_day = date(year, month, 1)
        if month == 12:
            last_day = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            last_day = date(year, month + 1, 1) - timedelta(days=1)

        label = first_day.strftime('%b %Y')
        months_labels.append(label)

        # Monthly appointments
        month_appts = Appointment.objects.filter(
            appointment_date__gte=first_day,
            appointment_date__lte=last_day
        ).count()
        appointments_series.append(month_appts)

        # Monthly revenue
        month_rev = Payment.objects.filter(
            payment_status='SUCCESSFUL',
            payment_date__date__gte=first_day,
            payment_date__date__lte=last_day
        ).aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
        revenue_series.append(float(month_rev))

    context = {
        'total_doctors': total_doctors,
        'total_patients': total_patients,
        'total_appointments': total_appointments,
        'today_appointments': today_appointments,
        'pending_appointments': pending_appointments,
        'total_revenue': total_revenue,
        'low_stock_medicines': low_stock_medicines,
        'recent_appointments': recent_appointments,
        'recent_users': recent_users,
        'chart_labels_json': json.dumps(months_labels),
        'appointments_data_json': json.dumps(appointments_series),
        'revenue_data_json': json.dumps(revenue_series),
    }
    return render(request, 'accounts/dashboard_admin.html', context)


@login_required
@doctor_required
def doctor_dashboard_view(request):
    """
    Doctor portal displaying appointments schedule, assigned patients, and prescriptions.
    Handles users without an associated Doctor profile gracefully.
    """
    doctor = getattr(request.user, 'doctor_profile', None)
    today = timezone.now().date()

    if not doctor:
        return render(request, 'accounts/dashboard_doctor.html', {
            'doctor': None,
            'has_profile': False
        })

    # Today's appointments
    today_appointments = (
        Appointment.objects.filter(doctor=doctor, appointment_date=today)
        .select_related('patient__user')
        .order_by('appointment_time')
    )
    today_appointments_count = today_appointments.count()

    # Upcoming appointments (future or today pending)
    upcoming_appointments = (
        Appointment.objects.filter(doctor=doctor, appointment_date__gte=today)
        .exclude(status__in=['COMPLETED', 'CANCELLED'])
        .select_related('patient__user')
        .order_by('appointment_date', 'appointment_time')[:10]
    )
    upcoming_appointments_count = Appointment.objects.filter(
        doctor=doctor, appointment_date__gt=today
    ).exclude(status__in=['COMPLETED', 'CANCELLED']).count()

    # Total assigned distinct patients
    total_assigned_patients = (
        Appointment.objects.filter(doctor=doctor)
        .values('patient')
        .distinct()
        .count()
    )

    # Pending consultations
    pending_consultations = Appointment.objects.filter(
        doctor=doctor, status='PENDING'
    ).count()

    # Recent prescriptions issued
    recent_prescriptions = (
        Prescription.objects.filter(doctor=doctor)
        .select_related('patient__user', 'appointment')
        .prefetch_related('items__medicine')
        .order_by('-prescription_date', '-created_at')[:8]
    )

    # Assigned distinct patient profiles
    assigned_patient_ids = (
        Appointment.objects.filter(doctor=doctor)
        .values_list('patient_id', flat=True)
        .distinct()
    )
    my_patients = (
        Patient.objects.filter(id__in=assigned_patient_ids)
        .select_related('user')
        .order_by('-registration_date')[:15]
    )

    context = {
        'doctor': doctor,
        'has_profile': True,
        'today': today,
        'today_appointments': today_appointments,
        'today_appointments_count': today_appointments_count,
        'upcoming_appointments': upcoming_appointments,
        'upcoming_appointments_count': upcoming_appointments_count,
        'total_assigned_patients': total_assigned_patients,
        'pending_consultations': pending_consultations,
        'recent_prescriptions': recent_prescriptions,
        'my_patients': my_patients,
    }
    return render(request, 'accounts/dashboard_doctor.html', context)


@login_required
@patient_required
def patient_dashboard_view(request):
    """
    Patient portal displaying medical identification, bookings, prescriptions, and billing.
    Handles users without an associated Patient profile gracefully.
    """
    patient = getattr(request.user, 'patient_profile', None)
    if not patient:
        from patients.utils import ensure_patient_profile
        patient = ensure_patient_profile(request.user)

    today = timezone.now().date()

    # Upcoming appointments
    upcoming_appointments = (
        Appointment.objects.filter(patient=patient, appointment_date__gte=today)
        .exclude(status__in=['COMPLETED', 'CANCELLED'])
        .select_related('doctor__user')
        .order_by('appointment_date', 'appointment_time')[:5]
    )
    upcoming_appointments_count = upcoming_appointments.count()

    # Appointment history
    appointment_history = (
        Appointment.objects.filter(patient=patient)
        .select_related('doctor__user')
        .order_by('-appointment_date', '-appointment_time')[:10]
    )
    total_appointments_count = Appointment.objects.filter(patient=patient).count()

    # Recent prescriptions
    recent_prescriptions = (
        Prescription.objects.filter(patient=patient)
        .select_related('doctor__user', 'appointment')
        .prefetch_related('items__medicine')
        .order_by('-prescription_date', '-created_at')[:8]
    )

    # Billing information
    my_bills = (
        Bill.objects.filter(patient=patient)
        .prefetch_related('payments')
        .order_by('-created_at')[:8]
    )
    total_billed = Bill.objects.filter(patient=patient).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0.00')
    total_paid = Payment.objects.filter(bill__patient=patient, payment_status='SUCCESSFUL').aggregate(Sum('amount_paid'))['amount_paid__sum'] or Decimal('0.00')
    outstanding_balance = total_billed - total_paid
    if outstanding_balance < Decimal('0.00'):
        outstanding_balance = Decimal('0.00')

    # Available doctors for booking shortcut
    available_doctors = Doctor.objects.filter(availability_status=True).select_related('user')[:12]

    context = {
        'patient': patient,
        'has_profile': True,
        'upcoming_appointments': upcoming_appointments,
        'upcoming_appointments_count': upcoming_appointments_count,
        'appointment_history': appointment_history,
        'total_appointments_count': total_appointments_count,
        'recent_prescriptions': recent_prescriptions,
        'my_bills': my_bills,
        'total_billed': total_billed,
        'total_paid': total_paid,
        'outstanding_balance': outstanding_balance,
        'available_doctors': available_doctors,
    }
    return render(request, 'accounts/dashboard_patient.html', context)


def access_denied_view(request):
    """
    Friendly access denied error view when a user attempts to access an unauthorized route.
    """
    return render(request, 'accounts/access_denied.html', status=403)
