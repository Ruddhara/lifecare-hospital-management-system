import json
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum, F, Avg
from django.shortcuts import render, redirect
from django.utils import timezone

from accounts.decorators import admin_required
from appointments.models import Appointment
from billing.models import Bill, Payment
from doctors.models import Doctor
from patients.models import Patient
from pharmacy.models import Medicine
from .utils import parse_date_range, export_csv


# ==============================================================================
# 1. REPORTS & ANALYTICS MAIN EXECUTIVE DASHBOARD
# ==============================================================================

@login_required
@admin_required
def reports_dashboard_view(request):
    """
    Central Executive Intelligence and Analytics command center for Administrators.
    Computes real-time dynamic KPIs across Clinical, Patient, Financial, and Pharmacy operations.
    """
    today = timezone.now().date()

    # Core Global KPIs (strictly dynamic from PostgreSQL)
    total_patients = Patient.objects.count()
    total_doctors = Doctor.objects.count()
    total_appointments = Appointment.objects.count()
    completed_appointments = Appointment.objects.filter(status='COMPLETED').count()
    pending_appointments = Appointment.objects.filter(status='PENDING').count()
    approved_appointments = Appointment.objects.filter(status='APPROVED').count()
    cancelled_appointments = Appointment.objects.filter(status__in=['CANCELLED', 'REJECTED']).count()

    # Financial KPIs
    all_payments = Payment.objects.filter(payment_status='SUCCESSFUL')
    total_revenue = all_payments.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')

    all_bills = Bill.objects.all()
    total_billed = all_bills.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    outstanding_balance = total_billed - total_revenue
    if outstanding_balance < Decimal('0.00'):
        outstanding_balance = Decimal('0.00')

    # Pharmacy & Stock KPIs
    total_medicines = Medicine.objects.count()
    total_stock_units = Medicine.objects.aggregate(total=Sum('quantity'))['total'] or 0
    low_stock_medicines = Medicine.objects.filter(
        quantity__lte=F('minimum_stock_level'),
        quantity__gt=0,
        expiry_date__gte=today
    ).count()
    out_of_stock_medicines = Medicine.objects.filter(quantity__lte=0).count()
    expired_medicines = Medicine.objects.filter(expiry_date__lt=today).count()
    nearing_expiry_medicines = Medicine.objects.filter(
        expiry_date__gte=today,
        expiry_date__lte=today + timedelta(days=60)
    ).count()

    # Last 6 Months Historical Trends for Overview Charts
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

        # Monthly appointments count
        month_appts = Appointment.objects.filter(
            appointment_date__gte=first_day,
            appointment_date__lte=last_day
        ).count()
        appointments_series.append(month_appts)

        # Monthly collected revenue
        month_rev = Payment.objects.filter(
            payment_status='SUCCESSFUL',
            payment_date__date__gte=first_day,
            payment_date__date__lte=last_day
        ).aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
        revenue_series.append(float(month_rev))

    # Departmental doctor distribution
    dept_distribution = (
        Doctor.objects.values('department')
        .annotate(total=Count('id'))
        .order_by('-total')[:6]
    )

    context = {
        'total_patients': total_patients,
        'total_doctors': total_doctors,
        'total_appointments': total_appointments,
        'completed_appointments': completed_appointments,
        'pending_appointments': pending_appointments,
        'approved_appointments': approved_appointments,
        'cancelled_appointments': cancelled_appointments,
        'total_revenue': total_revenue,
        'total_billed': total_billed,
        'outstanding_balance': outstanding_balance,
        'total_medicines': total_medicines,
        'total_stock_units': total_stock_units,
        'low_stock_medicines': low_stock_medicines,
        'out_of_stock_medicines': out_of_stock_medicines,
        'expired_medicines': expired_medicines,
        'nearing_expiry_medicines': nearing_expiry_medicines,
        'dept_distribution': dept_distribution,
        'months_labels': months_labels,
        'appointments_series': appointments_series,
        'revenue_series': revenue_series,
        'months_labels_json': json.dumps(months_labels),
        'appointments_series_json': json.dumps(appointments_series),
        'revenue_series_json': json.dumps(revenue_series),
    }
    return render(request, 'reports/reports_dashboard.html', context)


# ==============================================================================
# 2. APPOINTMENT ANALYTICS & REPORTS
# ==============================================================================

@login_required
@admin_required
def appointment_reports_view(request):
    """
    Detailed appointment analytics report covering volume, status breakdowns,
    doctor workloads, monthly trends, and custom date range filtering.
    """
    date_filter = parse_date_range(request)
    if date_filter['error']:
        messages.error(request, date_filter['error'])

    qs = Appointment.objects.select_related('patient__user', 'doctor__user').all()

    # Apply date filters
    if date_filter['start_date']:
        qs = qs.filter(appointment_date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        qs = qs.filter(appointment_date__lte=date_filter['end_date'])

    # Optional doctor filter
    doctor_id = request.GET.get('doctor', '').strip()
    if doctor_id:
        qs = qs.filter(doctor_id=doctor_id)

    # Optional status filter
    status_filter = request.GET.get('status', '').strip().upper()
    if status_filter:
        qs = qs.filter(status=status_filter)

    # Search filter
    search_query = request.GET.get('q', '').strip()
    if search_query:
        qs = qs.filter(
            Q(patient__user__first_name__icontains=search_query) |
            Q(patient__user__last_name__icontains=search_query) |
            Q(patient__patient_id__icontains=search_query) |
            Q(doctor__user__first_name__icontains=search_query) |
            Q(doctor__user__last_name__icontains=search_query) |
            Q(reason_for_visit__icontains=search_query)
        )

    # Appointment KPI aggregations
    total_count = qs.count()
    completed_count = qs.filter(status='COMPLETED').count()
    pending_count = qs.filter(status='PENDING').count()
    approved_count = qs.filter(status='APPROVED').count()
    rejected_count = qs.filter(status='REJECTED').count()
    cancelled_count = qs.filter(status='CANCELLED').count()

    # Status distribution for Doughnut Chart
    status_labels = ['Completed', 'Approved', 'Pending', 'Rejected', 'Cancelled']
    status_values = [completed_count, approved_count, pending_count, rejected_count, cancelled_count]

    # Doctor-wise workload breakdown
    doctor_stats = (
        qs.values('doctor__id', 'doctor__user__first_name', 'doctor__user__last_name', 'doctor__specialization')
        .annotate(
            total_appts=Count('id'),
            completed=Count('id', filter=Q(status='COMPLETED')),
            approved=Count('id', filter=Q(status='APPROVED')),
            pending=Count('id', filter=Q(status='PENDING')),
            cancelled=Count('id', filter=Q(status__in=['CANCELLED', 'REJECTED']))
        )
        .order_by('-total_appts')[:10]
    )

    doc_chart_labels = []
    doc_chart_values = []
    for doc in doctor_stats:
        name = f"Dr. {doc['doctor__user__first_name'] or ''} {doc['doctor__user__last_name'] or ''}".strip()
        doc_chart_labels.append(name)
        doc_chart_values.append(doc['total_appts'])

    # Monthly trends (last 6 months)
    today = timezone.now().date()
    trend_labels = []
    trend_values = []
    for i in range(5, -1, -1):
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1
        first_day = date(year, month, 1)
        last_day = date(year + 1, 1, 1) - timedelta(days=1) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
        trend_labels.append(first_day.strftime('%b %Y'))
        count = Appointment.objects.filter(appointment_date__gte=first_day, appointment_date__lte=last_day).count()
        trend_values.append(count)

    # Pagination for appointment records table
    paginator = Paginator(qs.order_by('-appointment_date', '-appointment_time'), 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    all_doctors = Doctor.objects.select_related('user').all().order_by('user__first_name')

    context = {
        'page_obj': page_obj,
        'appointments': page_obj.object_list,
        'total_count': total_count,
        'completed_count': completed_count,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'cancelled_count': cancelled_count,
        'date_filter': date_filter,
        'selected_doctor': doctor_id,
        'selected_status': status_filter,
        'search_query': search_query,
        'doctor_stats': doctor_stats,
        'all_doctors': all_doctors,
        'status_labels': status_labels,
        'status_values': status_values,
        'doc_chart_labels': doc_chart_labels,
        'doc_chart_values': doc_chart_values,
        'trend_labels': trend_labels,
        'trend_values': trend_values,
        'status_labels_json': json.dumps(status_labels),
        'status_values_json': json.dumps(status_values),
        'doc_chart_labels_json': json.dumps(doc_chart_labels),
        'doc_chart_values_json': json.dumps(doc_chart_values),
        'trend_labels_json': json.dumps(trend_labels),
        'trend_values_json': json.dumps(trend_values),
    }
    return render(request, 'reports/appointment_reports.html', context)


# ==============================================================================
# 3. PATIENT REGISTRATION & DEMOGRAPHIC ANALYTICS
# ==============================================================================

@login_required
@admin_required
def patient_reports_view(request):
    """
    Patient demographics and registration reports.
    Provides registration volume trends, gender split, blood group distribution,
    and a paginated registry table without leaking sensitive medical records.
    """
    date_filter = parse_date_range(request)
    if date_filter['error']:
        messages.error(request, date_filter['error'])

    qs = Patient.objects.select_related('user').all()

    # Filter by registration date
    if date_filter['start_date']:
        qs = qs.filter(registration_date__date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        qs = qs.filter(registration_date__date__lte=date_filter['end_date'])

    # Optional search
    search_query = request.GET.get('q', '').strip()
    if search_query:
        qs = qs.filter(
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(patient_id__icontains=search_query) |
            Q(phone_number__icontains=search_query) |
            Q(user__email__icontains=search_query)
        )

    # Gender filter
    gender_filter = request.GET.get('gender', '').strip().upper()
    if gender_filter:
        qs = qs.filter(gender=gender_filter)

    # Blood group filter
    blood_group_filter = request.GET.get('blood_group', '').strip().upper()
    if blood_group_filter:
        qs = qs.filter(blood_group=blood_group_filter)

    # Key Patient Metrics
    total_registered_overall = Patient.objects.count()
    filtered_patients_count = qs.count()

    # Demographic Breakdowns
    gender_counts = (
        Patient.objects.values('gender')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    gender_labels = [g['gender'] or 'Unspecified' for g in gender_counts]
    gender_values = [g['total'] for g in gender_counts]

    blood_counts = (
        Patient.objects.exclude(blood_group__isnull=True).exclude(blood_group='')
        .values('blood_group')
        .annotate(total=Count('id'))
        .order_by('blood_group')
    )
    blood_labels = [b['blood_group'] for b in blood_counts]
    blood_values = [b['total'] for b in blood_counts]

    # Monthly Registration Trends (last 6 months)
    today = timezone.now().date()
    trend_labels = []
    trend_values = []
    for i in range(5, -1, -1):
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1
        first_day = date(year, month, 1)
        last_day = date(year + 1, 1, 1) - timedelta(days=1) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
        trend_labels.append(first_day.strftime('%b %Y'))
        count = Patient.objects.filter(registration_date__date__gte=first_day, registration_date__date__lte=last_day).count()
        trend_values.append(count)

    # Pagination
    paginator = Paginator(qs.order_by('-registration_date'), 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'patients': page_obj.object_list,
        'total_registered_overall': total_registered_overall,
        'filtered_patients_count': filtered_patients_count,
        'date_filter': date_filter,
        'search_query': search_query,
        'selected_gender': gender_filter,
        'selected_blood_group': blood_group_filter,
        'gender_labels': gender_labels,
        'gender_values': gender_values,
        'blood_labels': blood_labels,
        'blood_values': blood_values,
        'trend_labels': trend_labels,
        'trend_values': trend_values,
        'gender_labels_json': json.dumps(gender_labels),
        'gender_values_json': json.dumps(gender_values),
        'blood_labels_json': json.dumps(blood_labels),
        'blood_values_json': json.dumps(blood_values),
        'trend_labels_json': json.dumps(trend_labels),
        'trend_values_json': json.dumps(trend_values),
    }
    return render(request, 'reports/patient_reports.html', context)


# ==============================================================================
# 4. DOCTOR PERFORMANCE & UTILIZATION REPORTS
# ==============================================================================

@login_required
@admin_required
def doctor_reports_view(request):
    """
    Doctor performance and clinical workload report.
    Presents completed vs pending vs cancelled consultations, completion rates,
    and estimated revenue earned per physician without misleading statistics.
    """
    date_filter = parse_date_range(request)
    if date_filter['error']:
        messages.error(request, date_filter['error'])

    selected_doctor_id = request.GET.get('doctor', '').strip()
    selected_dept = request.GET.get('department', '').strip()

    doctors_qs = Doctor.objects.select_related('user').all()
    if selected_doctor_id:
        doctors_qs = doctors_qs.filter(pk=selected_doctor_id)
    if selected_dept:
        doctors_qs = doctors_qs.filter(department=selected_dept)

    # Build appointment query filter
    appt_filter = Q()
    if date_filter['start_date']:
        appt_filter &= Q(appointment_date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        appt_filter &= Q(appointment_date__lte=date_filter['end_date'])

    # Compile doctor-wise performance metrics
    doctor_report_data = []
    chart_doc_names = []
    chart_completed = []
    chart_approved = []
    chart_pending = []
    chart_cancelled = []

    for doc in doctors_qs.order_by('user__first_name'):
        doc_appts = doc.appointments.filter(appt_filter)
        total = doc_appts.count()
        completed = doc_appts.filter(status='COMPLETED').count()
        approved = doc_appts.filter(status='APPROVED').count()
        pending = doc_appts.filter(status='PENDING').count()
        cancelled = doc_appts.filter(status__in=['CANCELLED', 'REJECTED']).count()

        completion_rate = round((completed / total * 100), 1) if total > 0 else 0.0
        # Estimated Consultation Revenue = completed consultations * consultation fee
        fee = doc.consultation_fee or Decimal('0.00')
        consultation_revenue = completed * fee

        full_name = f"Dr. {doc.user.get_full_name() or doc.user.username}"

        doctor_report_data.append({
            'doctor': doc,
            'full_name': full_name,
            'department': doc.department or 'General Medicine',
            'specialization': doc.specialization or 'General Practice',
            'fee': fee,
            'total': total,
            'completed': completed,
            'approved': approved,
            'pending': pending,
            'cancelled': cancelled,
            'completion_rate': completion_rate,
            'revenue': consultation_revenue,
        })

        chart_doc_names.append(full_name)
        chart_completed.append(completed)
        chart_approved.append(approved)
        chart_pending.append(pending)
        chart_cancelled.append(cancelled)

    all_doctors = Doctor.objects.select_related('user').all().order_by('user__first_name')
    all_departments = Doctor.objects.values_list('department', flat=True).distinct()

    context = {
        'doctor_report_data': doctor_report_data,
        'date_filter': date_filter,
        'selected_doctor': selected_doctor_id,
        'selected_dept': selected_dept,
        'all_doctors': all_doctors,
        'all_departments': [d for d in all_departments if d],
        'chart_doc_names': chart_doc_names,
        'chart_completed': chart_completed,
        'chart_approved': chart_approved,
        'chart_pending': chart_pending,
        'chart_cancelled': chart_cancelled,
        'chart_doc_names_json': json.dumps(chart_doc_names),
        'chart_completed_json': json.dumps(chart_completed),
        'chart_approved_json': json.dumps(chart_approved),
        'chart_pending_json': json.dumps(chart_pending),
        'chart_cancelled_json': json.dumps(chart_cancelled),
    }
    return render(request, 'reports/doctor_reports.html', context)


# ==============================================================================
# 5. REVENUE & FINANCIAL REPORTS
# ==============================================================================

@login_required
@admin_required
def revenue_reports_view(request):
    """
    Hospital Financial Analytics and Revenue Audit report.
    Uses actual settled Payment records (preventing double counting) alongside
    itemized Bill models, categorized by payment channels and settlement statuses.
    """
    date_filter = parse_date_range(request)
    if date_filter['error']:
        messages.error(request, date_filter['error'])

    payments_qs = Payment.objects.filter(payment_status='SUCCESSFUL').select_related('bill__patient__user')
    bills_qs = Bill.objects.select_related('patient__user').all()

    # Apply date filters
    if date_filter['start_date']:
        payments_qs = payments_qs.filter(payment_date__date__gte=date_filter['start_date'])
        bills_qs = bills_qs.filter(created_at__date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        payments_qs = payments_qs.filter(payment_date__date__lte=date_filter['end_date'])
        bills_qs = bills_qs.filter(created_at__date__lte=date_filter['end_date'])

    # Optional payment method filter
    method_filter = request.GET.get('method', '').strip().upper()
    if method_filter:
        payments_qs = payments_qs.filter(payment_method=method_filter)

    # Optional bill status filter
    status_filter = request.GET.get('status', '').strip().upper()
    if status_filter:
        bills_qs = bills_qs.filter(payment_status=status_filter)

    # Financial Aggregations
    total_billed = bills_qs.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    total_collected = payments_qs.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    outstanding_balance = total_billed - total_collected
    if outstanding_balance < Decimal('0.00'):
        outstanding_balance = Decimal('0.00')

    total_transactions_count = payments_qs.count()
    paid_invoices_count = bills_qs.filter(payment_status='PAID').count()
    partial_invoices_count = bills_qs.filter(payment_status='PARTIAL').count()
    pending_invoices_count = bills_qs.filter(payment_status='PENDING').count()

    # Payment Methods Distribution for Chart
    method_counts = (
        payments_qs.values('payment_method')
        .annotate(total=Sum('amount_paid'), count=Count('id'))
        .order_by('-total')
    )
    method_labels = [m['payment_method'] for m in method_counts]
    method_values = [float(m['total'] or 0) for m in method_counts]

    # Payment Status Distribution for Chart
    bill_status_labels = ['Paid', 'Partial', 'Pending']
    bill_status_values = [paid_invoices_count, partial_invoices_count, pending_invoices_count]

    # Monthly revenue series for the last 6 months
    today = timezone.now().date()
    months_labels = []
    revenue_series = []
    for i in range(5, -1, -1):
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1
        first_day = date(year, month, 1)
        last_day = date(year + 1, 1, 1) - timedelta(days=1) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
        months_labels.append(first_day.strftime('%b %Y'))
        m_rev = Payment.objects.filter(
            payment_status='SUCCESSFUL',
            payment_date__date__gte=first_day,
            payment_date__date__lte=last_day
        ).aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
        revenue_series.append(float(m_rev))

    # Pagination for Payment Ledger
    paginator = Paginator(payments_qs.order_by('-payment_date'), 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'payments': page_obj.object_list,
        'total_billed': total_billed,
        'total_collected': total_collected,
        'outstanding_balance': outstanding_balance,
        'total_transactions_count': total_transactions_count,
        'paid_invoices_count': paid_invoices_count,
        'partial_invoices_count': partial_invoices_count,
        'pending_invoices_count': pending_invoices_count,
        'date_filter': date_filter,
        'selected_method': method_filter,
        'selected_status': status_filter,
        'method_choices': Payment.METHOD_CHOICES,
        'months_labels': months_labels,
        'revenue_series': revenue_series,
        'method_labels': method_labels,
        'method_values': method_values,
        'bill_status_labels': bill_status_labels,
        'bill_status_values': bill_status_values,
        'months_labels_json': json.dumps(months_labels),
        'revenue_series_json': json.dumps(revenue_series),
        'method_labels_json': json.dumps(method_labels),
        'method_values_json': json.dumps(method_values),
        'bill_status_labels_json': json.dumps(bill_status_labels),
        'bill_status_values_json': json.dumps(bill_status_values),
    }
    return render(request, 'reports/revenue_reports.html', context)


# ==============================================================================
# 6. PHARMACY & INVENTORY REPORTS
# ==============================================================================

@login_required
@admin_required
def pharmacy_reports_view(request):
    """
    Pharmacy inventory, batch stock level, and drug expiry audit report.
    Provides clear warning alerts for depleted, low-stock, and expired medications.
    """
    today = timezone.now().date()
    qs = Medicine.objects.all()

    # Search filter
    search_query = request.GET.get('q', '').strip()
    if search_query:
        qs = qs.filter(
            Q(name__icontains=search_query) |
            Q(category__icontains=search_query) |
            Q(batch_number__icontains=search_query) |
            Q(manufacturer__icontains=search_query)
        )

    # Category filter
    category_filter = request.GET.get('category', '').strip()
    if category_filter:
        qs = qs.filter(category__iexact=category_filter)

    # Stock status filter
    stock_status_filter = request.GET.get('stock_status', '').strip().lower()
    if stock_status_filter == 'low':
        qs = qs.filter(quantity__lte=F('minimum_stock_level'), quantity__gt=0, expiry_date__gte=today)
    elif stock_status_filter == 'out_of_stock':
        qs = qs.filter(quantity__lte=0)
    elif stock_status_filter == 'normal':
        qs = qs.filter(quantity__gt=F('minimum_stock_level'), expiry_date__gte=today)

    # Expiry status filter
    expiry_status_filter = request.GET.get('expiry_status', '').strip().lower()
    if expiry_status_filter == 'expired':
        qs = qs.filter(expiry_date__lt=today)
    elif expiry_status_filter == 'nearing_expiry':
        qs = qs.filter(expiry_date__gte=today, expiry_date__lte=today + timedelta(days=60))
    elif expiry_status_filter == 'valid':
        qs = qs.filter(expiry_date__gt=today + timedelta(days=60))

    # Pharmacy Inventory Metrics
    total_batches = Medicine.objects.count()
    total_stock_quantity = Medicine.objects.aggregate(total=Sum('quantity'))['total'] or 0
    low_stock_count = Medicine.objects.filter(
        quantity__lte=F('minimum_stock_level'),
        quantity__gt=0,
        expiry_date__gte=today
    ).count()
    out_of_stock_count = Medicine.objects.filter(quantity__lte=0).count()
    expired_count = Medicine.objects.filter(expiry_date__lt=today).count()
    nearing_expiry_count = Medicine.objects.filter(
        expiry_date__gte=today,
        expiry_date__lte=today + timedelta(days=60)
    ).count()

    # Category Breakdown for Chart
    category_data = (
        Medicine.objects.values('category')
        .annotate(batches=Count('id'), total_qty=Sum('quantity'))
        .order_by('-total_qty')[:8]
    )
    cat_labels = [c['category'] for c in category_data]
    cat_quantities = [c['total_qty'] or 0 for c in category_data]

    # Pagination
    paginator = Paginator(qs.order_by('name', 'batch_number'), 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    all_categories = Medicine.objects.values_list('category', flat=True).distinct()

    context = {
        'page_obj': page_obj,
        'medicines': page_obj.object_list,
        'today': today,
        'total_batches': total_batches,
        'total_stock_quantity': total_stock_quantity,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
        'expired_count': expired_count,
        'nearing_expiry_count': nearing_expiry_count,
        'search_query': search_query,
        'selected_category': category_filter,
        'selected_stock_status': stock_status_filter,
        'selected_expiry_status': expiry_status_filter,
        'all_categories': [c for c in all_categories if c],
        'cat_labels': cat_labels,
        'cat_quantities': cat_quantities,
        'cat_labels_json': json.dumps(cat_labels),
        'cat_quantities_json': json.dumps(cat_quantities),
    }
    return render(request, 'reports/pharmacy_reports.html', context)


# ==============================================================================
# 7. REPORT EXPORT HANDLERS (CSV)
# ==============================================================================

@login_required
@admin_required
def export_appointments_csv(request):
    """
    Exports filtered appointment data to a clean CSV spreadsheet with headers.
    """
    date_filter = parse_date_range(request)
    qs = Appointment.objects.select_related('patient__user', 'doctor__user').all()

    if date_filter['start_date']:
        qs = qs.filter(appointment_date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        qs = qs.filter(appointment_date__lte=date_filter['end_date'])

    doctor_id = request.GET.get('doctor', '').strip()
    if doctor_id:
        qs = qs.filter(doctor_id=doctor_id)

    status_filter = request.GET.get('status', '').strip().upper()
    if status_filter:
        qs = qs.filter(status=status_filter)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        qs = qs.filter(
            Q(patient__user__first_name__icontains=search_query) |
            Q(patient__user__last_name__icontains=search_query) |
            Q(patient__patient_id__icontains=search_query) |
            Q(doctor__user__first_name__icontains=search_query) |
            Q(doctor__user__last_name__icontains=search_query)
        )

    headers = [
        'Appointment ID',
        'Patient ID',
        'Patient Name',
        'Doctor Name',
        'Doctor Specialization',
        'Appointment Date',
        'Appointment Time',
        'Status',
        'Reason for Visit',
        'Created At'
    ]

    rows = []
    for a in qs.order_by('-appointment_date', '-appointment_time'):
        rows.append([
            f"APT-{a.id:05d}",
            a.patient.patient_id,
            a.patient.user.get_full_name() or a.patient.user.username,
            f"Dr. {a.doctor.user.get_full_name() or a.doctor.user.username}",
            a.doctor.specialization,
            a.appointment_date.strftime('%Y-%m-%d') if a.appointment_date else '',
            a.appointment_time.strftime('%H:%M') if a.appointment_time else '',
            a.status,
            a.reason_for_visit or '',
            a.created_at.strftime('%Y-%m-%d %H:%M:%S') if hasattr(a, 'created_at') and a.created_at else ''
        ])

    return export_csv('appointments_report', headers, rows)


@login_required
@admin_required
def export_patients_csv(request):
    """
    Exports filtered patient registry data to CSV without sensitive medical histories.
    """
    date_filter = parse_date_range(request)
    qs = Patient.objects.select_related('user').all()

    if date_filter['start_date']:
        qs = qs.filter(registration_date__date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        qs = qs.filter(registration_date__date__lte=date_filter['end_date'])

    gender_filter = request.GET.get('gender', '').strip().upper()
    if gender_filter:
        qs = qs.filter(gender=gender_filter)

    blood_group_filter = request.GET.get('blood_group', '').strip().upper()
    if blood_group_filter:
        qs = qs.filter(blood_group=blood_group_filter)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        qs = qs.filter(
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(patient_id__icontains=search_query) |
            Q(phone_number__icontains=search_query)
        )

    headers = [
        'Patient ID',
        'First Name',
        'Last Name',
        'Email',
        'Phone Number',
        'Gender',
        'Blood Group',
        'Registration Date'
    ]

    rows = []
    for p in qs.order_by('-registration_date'):
        rows.append([
            p.patient_id,
            p.user.first_name,
            p.user.last_name,
            p.user.email or '',
            p.phone_number or '',
            p.gender or '',
            p.blood_group or '',
            p.registration_date.strftime('%Y-%m-%d %H:%M:%S') if p.registration_date else ''
        ])

    return export_csv('patient_registry_report', headers, rows)


@login_required
@admin_required
def export_doctors_csv(request):
    """
    Exports doctor performance and clinical metrics to CSV.
    """
    date_filter = parse_date_range(request)
    doctors_qs = Doctor.objects.select_related('user').all()

    selected_doctor_id = request.GET.get('doctor', '').strip()
    selected_dept = request.GET.get('department', '').strip()

    if selected_doctor_id:
        doctors_qs = doctors_qs.filter(pk=selected_doctor_id)
    if selected_dept:
        doctors_qs = doctors_qs.filter(department=selected_dept)

    appt_filter = Q()
    if date_filter['start_date']:
        appt_filter &= Q(appointment_date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        appt_filter &= Q(appointment_date__lte=date_filter['end_date'])

    headers = [
        'Doctor ID',
        'Doctor Name',
        'Department',
        'Specialization',
        'Consultation Fee (INR)',
        'Total Appointments',
        'Completed Consultations',
        'Approved Consultations',
        'Pending Consultations',
        'Cancelled/Rejected',
        'Completion Rate (%)',
        'Estimated Revenue (INR)'
    ]

    rows = []
    for doc in doctors_qs.order_by('user__first_name'):
        doc_appts = doc.appointments.filter(appt_filter)
        total = doc_appts.count()
        completed = doc_appts.filter(status='COMPLETED').count()
        approved = doc_appts.filter(status='APPROVED').count()
        pending = doc_appts.filter(status='PENDING').count()
        cancelled = doc_appts.filter(status__in=['CANCELLED', 'REJECTED']).count()
        completion_rate = round((completed / total * 100), 1) if total > 0 else 0.0
        fee = doc.consultation_fee or Decimal('0.00')
        revenue = completed * fee

        rows.append([
            doc.doctor_id,
            f"Dr. {doc.user.get_full_name() or doc.user.username}",
            doc.department or 'General Medicine',
            doc.specialization or 'General Practice',
            f"{fee:.2f}",
            total,
            completed,
            approved,
            pending,
            cancelled,
            f"{completion_rate:.1f}%",
            f"{revenue:.2f}"
        ])

    return export_csv('doctor_performance_report', headers, rows)


@login_required
@admin_required
def export_revenue_csv(request):
    """
    Exports settled revenue transactions to CSV.
    """
    date_filter = parse_date_range(request)
    payments_qs = Payment.objects.filter(payment_status='SUCCESSFUL').select_related('bill__patient__user')

    if date_filter['start_date']:
        payments_qs = payments_qs.filter(payment_date__date__gte=date_filter['start_date'])
    if date_filter['end_date']:
        payments_qs = payments_qs.filter(payment_date__date__lte=date_filter['end_date'])

    method_filter = request.GET.get('method', '').strip().upper()
    if method_filter:
        payments_qs = payments_qs.filter(payment_method=method_filter)

    headers = [
        'Receipt Ref',
        'Invoice Number',
        'Patient ID',
        'Patient Name',
        'Payment Date',
        'Payment Method',
        'Amount Paid (INR)',
        'Status',
        'Notes'
    ]

    rows = []
    for pay in payments_qs.order_by('-payment_date'):
        rows.append([
            pay.transaction_reference,
            pay.bill.bill_number,
            pay.bill.patient.patient_id,
            pay.bill.patient.user.get_full_name() or pay.bill.patient.user.username,
            pay.payment_date.strftime('%Y-%m-%d %H:%M:%S'),
            pay.get_payment_method_display(),
            f"{pay.amount_paid:.2f}",
            pay.payment_status,
            pay.notes or ''
        ])

    return export_csv('revenue_ledger_report', headers, rows)


@login_required
@admin_required
def export_pharmacy_csv(request):
    """
    Exports pharmacy inventory stock and batch records to CSV.
    """
    today = timezone.now().date()
    qs = Medicine.objects.all()

    search_query = request.GET.get('q', '').strip()
    if search_query:
        qs = qs.filter(
            Q(name__icontains=search_query) |
            Q(category__icontains=search_query) |
            Q(batch_number__icontains=search_query)
        )

    category_filter = request.GET.get('category', '').strip()
    if category_filter:
        qs = qs.filter(category__iexact=category_filter)

    stock_status_filter = request.GET.get('stock_status', '').strip().lower()
    if stock_status_filter == 'low':
        qs = qs.filter(quantity__lte=F('minimum_stock_level'), quantity__gt=0, expiry_date__gte=today)
    elif stock_status_filter == 'out_of_stock':
        qs = qs.filter(quantity__lte=0)
    elif stock_status_filter == 'normal':
        qs = qs.filter(quantity__gt=F('minimum_stock_level'), expiry_date__gte=today)

    expiry_status_filter = request.GET.get('expiry_status', '').strip().lower()
    if expiry_status_filter == 'expired':
        qs = qs.filter(expiry_date__lt=today)
    elif expiry_status_filter == 'nearing_expiry':
        qs = qs.filter(expiry_date__gte=today, expiry_date__lte=today + timedelta(days=60))
    elif expiry_status_filter == 'valid':
        qs = qs.filter(expiry_date__gt=today + timedelta(days=60))

    headers = [
        'Medicine Name',
        'Category',
        'Batch Number',
        'Manufacturer',
        'Quantity In Stock',
        'Minimum Threshold',
        'Unit Price (INR)',
        'Expiry Date',
        'Stock Status'
    ]

    rows = []
    for m in qs.order_by('name', 'batch_number'):
        stock_status_str = m.stock_status.replace('_', ' ')

        rows.append([
            m.name,
            m.category,
            m.batch_number,
            m.manufacturer,
            m.quantity,
            m.minimum_stock_level,
            f"{m.unit_price:.2f}",
            m.expiry_date.strftime('%Y-%m-%d') if m.expiry_date else '',
            stock_status_str
        ])

    return export_csv('pharmacy_inventory_report', headers, rows)
