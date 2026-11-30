from datetime import datetime
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from accounts.decorators import admin_required, patient_required
from appointments.models import Appointment
from patients.models import Patient
from patients.utils import ensure_patient_profile
from .forms import BillForm, BillEditForm, PaymentForm
from .models import Bill, Payment


# ==============================================================================
# 1. SMART BILLING ROUTER
# ==============================================================================

@login_required
def billing_router_view(request):
    """
    Intelligent role-aware router directing authenticated users to their
    respective billing management view.
    """
    user = request.user
    if user.role == 'ADMIN':
        return redirect('admin_billing_dashboard')
    elif user.role == 'PATIENT':
        return redirect('patient_bill_list')
    return redirect('access_denied')


# ==============================================================================
# 2. ADMIN BILLING DASHBOARD & DIRECTORY
# ==============================================================================

@login_required
@admin_required
def admin_billing_dashboard_view(request):
    """
    Enterprise billing operations dashboard and master invoices repository for administrators.
    """
    today = timezone.now().date()
    all_bills = Bill.objects.select_related('patient__user', 'appointment__doctor__user').order_by('-created_at')
    all_payments = Payment.objects.filter(payment_status='SUCCESSFUL')

    # Global KPI Calculations
    total_bills_count = all_bills.count()
    total_billed = all_bills.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    total_revenue = all_payments.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    total_outstanding = total_billed - total_revenue
    if total_outstanding < Decimal('0.00'):
        total_outstanding = Decimal('0.00')

    paid_bills_count = all_bills.filter(payment_status='PAID').count()
    partial_bills_count = all_bills.filter(payment_status='PARTIAL').count()
    unpaid_bills_count = all_bills.filter(payment_status='PENDING').count()

    today_payments = all_payments.filter(payment_date__date=today)
    today_payments_total = today_payments.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    today_payments_count = today_payments.count()

    # Query & Filters
    bills = all_bills

    query = request.GET.get('q', '').strip()
    if query:
        bills = bills.filter(
            Q(bill_number__icontains=query) |
            Q(patient__user__first_name__icontains=query) |
            Q(patient__user__last_name__icontains=query) |
            Q(patient__patient_id__icontains=query) |
            Q(appointment__id__iexact=query)
        )

    status_filter = request.GET.get('status', '').strip().upper()
    if status_filter and status_filter in dict(Bill.STATUS_CHOICES):
        bills = bills.filter(payment_status=status_filter)

    date_filter = request.GET.get('date', '').strip()
    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            bills = bills.filter(created_at__date=parsed_date)
        except ValueError:
            pass

    # Pagination (10 per page)
    paginator = Paginator(bills, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Recent Transactions for Quick Audit
    recent_payments = (
        Payment.objects.filter(payment_status='SUCCESSFUL')
        .select_related('bill__patient__user')
        .order_by('-payment_date')[:6]
    )

    context = {
        'page_obj': page_obj,
        'bills': page_obj.object_list,
        'query': query,
        'selected_status': status_filter,
        'selected_date': date_filter,
        'status_choices': Bill.STATUS_CHOICES,
        'total_bills_count': total_bills_count,
        'total_billed': total_billed,
        'total_revenue': total_revenue,
        'total_outstanding': total_outstanding,
        'paid_bills_count': paid_bills_count,
        'partial_bills_count': partial_bills_count,
        'unpaid_bills_count': unpaid_bills_count,
        'today_payments_total': today_payments_total,
        'today_payments_count': today_payments_count,
        'recent_payments': recent_payments,
    }
    return render(request, 'billing/admin_dashboard.html', context)


# ==============================================================================
# 3. BILL CREATION & EDITING
# ==============================================================================

@login_required
@admin_required
def bill_create_view(request):
    """
    Admin view to generate an itemized invoice for a patient, optionally linking
    an approved or completed consultation.
    """
    initial_data = {}

    # Handle appointment pre-fill from query string (e.g. from Appointment Detail chart)
    appointment_id = request.GET.get('appointment')
    if appointment_id:
        try:
            appt = Appointment.objects.select_related('patient', 'doctor').get(pk=appointment_id)
            initial_data['appointment'] = appt
            initial_data['patient'] = appt.patient
            if hasattr(appt.doctor, 'consultation_fee') and appt.doctor.consultation_fee:
                initial_data['consultation_fee'] = appt.doctor.consultation_fee
        except Appointment.DoesNotExist:
            pass

    patient_id = request.GET.get('patient')
    if patient_id and 'patient' not in initial_data:
        try:
            initial_data['patient'] = Patient.objects.get(pk=patient_id)
        except Patient.DoesNotExist:
            pass

    if request.method == 'POST':
        form = BillForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                bill = form.save()
            messages.success(
                request,
                f"Bill #{bill.bill_number} generated successfully for patient "
                f"{bill.patient.user.get_full_name() or bill.patient.user.username} (Total: ₹{bill.total_amount})."
            )
            return redirect('bill_detail', pk=bill.pk)
    else:
        form = BillForm(initial=initial_data)

    context = {
        'form': form,
        'is_create': True,
        'action_title': 'Generate Patient Bill',
    }
    return render(request, 'billing/bill_form.html', context)


@login_required
@admin_required
def bill_edit_view(request, pk):
    """
    Admin view allowing modification of itemized charges on an existing bill.
    Automatically synchronizes total amount and payment status.
    """
    bill = get_object_or_404(
        Bill.objects.select_related('patient__user', 'appointment__doctor__user'),
        pk=pk
    )

    if request.method == 'POST':
        form = BillEditForm(request.POST, instance=bill)
        if form.is_valid():
            with transaction.atomic():
                bill = form.save()
                bill.update_payment_status()
            messages.success(
                request,
                f"Bill #{bill.bill_number} charges successfully updated. New total: ₹{bill.total_amount}."
            )
            return redirect('bill_detail', pk=bill.pk)
    else:
        form = BillEditForm(instance=bill)

    context = {
        'form': form,
        'bill': bill,
        'is_create': False,
        'action_title': f"Edit Charges: Bill #{bill.bill_number}",
    }
    return render(request, 'billing/bill_form.html', context)


# ==============================================================================
# 4. BILL DETAILS & LEDGER
# ==============================================================================

@login_required
def bill_detail_view(request, pk):
    """
    Detailed bill statement and ledger view.
    Object-level security: Permitted strictly for Admin or the billed Patient.
    """
    bill = get_object_or_404(
        Bill.objects.select_related('patient__user', 'appointment__doctor__user')
        .prefetch_related('payments'),
        pk=pk
    )

    user = request.user
    is_admin = (user.role == 'ADMIN')
    is_patient = (
        user.role == 'PATIENT' and
        hasattr(user, 'patient_profile') and
        bill.patient_id == user.patient_profile.id
    )

    if not (is_admin or is_patient):
        messages.error(request, "Access Denied: You are not authorized to view this billing statement.")
        return redirect('access_denied')

    payments = bill.payments.filter(payment_status='SUCCESSFUL').order_by('-payment_date')

    # Visual settlement percentage calculation
    if bill.total_amount > Decimal('0.00'):
        settlement_ratio = (bill.total_paid / bill.total_amount) * 100
        settlement_percentage = min(int(settlement_ratio), 100)
    else:
        settlement_percentage = 100

    context = {
        'bill': bill,
        'payments': payments,
        'is_admin': is_admin,
        'is_patient': is_patient,
        'settlement_percentage': settlement_percentage,
    }
    return render(request, 'billing/bill_detail.html', context)


# ==============================================================================
# 5. PAYMENT RECORDING (ADMIN ONLY)
# ==============================================================================

@login_required
@admin_required
def payment_create_view(request, bill_id):
    """
    Admin view to record full or partial payments received against a bill.
    Automatically updates the bill's payment settlement status.
    """
    bill = get_object_or_404(
        Bill.objects.select_related('patient__user', 'appointment__doctor__user'),
        pk=bill_id
    )

    # Check if bill is already settled
    if bill.balance_due <= Decimal('0.00'):
        messages.info(
            request,
            f"Bill #{bill.bill_number} is already fully settled (Balance: ₹0.00)."
        )
        return redirect('bill_detail', pk=bill.pk)

    if request.method == 'POST':
        form = PaymentForm(request.POST, bill=bill)
        if form.is_valid():
            with transaction.atomic():
                payment = form.save(commit=False)
                payment.bill = bill
                payment.payment_status = 'SUCCESSFUL'
                payment.save()

                # Sync bill status
                bill.update_payment_status()

            messages.success(
                request,
                f"Payment of ₹{payment.amount_paid} recorded successfully. Receipt #{payment.transaction_reference}."
            )
            return redirect('payment_receipt', pk=payment.pk)
    else:
        form = PaymentForm(bill=bill)

    context = {
        'form': form,
        'bill': bill,
    }
    return render(request, 'billing/payment_form.html', context)


# ==============================================================================
# 6. PATIENT PORTAL – MY BILLS
# ==============================================================================

@login_required
@patient_required
def patient_bill_list_view(request):
    """
    Patient portal for viewing personal billing statements, payment receipts,
    and outstanding balances with strict patient isolation.
    """
    patient = ensure_patient_profile(request.user)

    my_bills = (
        Bill.objects.filter(patient=patient)
        .select_related('appointment__doctor__user')
        .prefetch_related('payments')
        .order_by('-created_at')
    )

    # Patient summary metrics
    my_total_billed = my_bills.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    my_payments = Payment.objects.filter(bill__patient=patient, payment_status='SUCCESSFUL')
    my_total_paid = my_payments.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    my_outstanding = my_total_billed - my_total_paid
    if my_outstanding < Decimal('0.00'):
        my_outstanding = Decimal('0.00')

    # Status filter
    status_filter = request.GET.get('status', '').strip().upper()
    if status_filter and status_filter in dict(Bill.STATUS_CHOICES):
        my_bills = my_bills.filter(payment_status=status_filter)

    # Search query
    query = request.GET.get('q', '').strip()
    if query:
        my_bills = my_bills.filter(
            Q(bill_number__icontains=query) |
            Q(appointment__doctor__user__first_name__icontains=query) |
            Q(appointment__doctor__user__last_name__icontains=query)
        )

    paginator = Paginator(my_bills, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'bills': page_obj.object_list,
        'query': query,
        'selected_status': status_filter,
        'status_choices': Bill.STATUS_CHOICES,
        'my_total_billed': my_total_billed,
        'my_total_paid': my_total_paid,
        'my_total_outstanding': my_outstanding,
        'total_count': paginator.count,
    }
    return render(request, 'billing/patient_bill_list.html', context)


# ==============================================================================
# 7. PRINTABLE PAYMENT RECEIPT
# ==============================================================================

@login_required
def payment_receipt_view(request, pk):
    """
    Printable official hospital payment receipt.
    Object-level security: Allowed for Admin or the paying Patient.
    """
    payment = get_object_or_404(
        Payment.objects.select_related(
            'bill__patient__user',
            'bill__appointment__doctor__user'
        ),
        pk=pk
    )

    user = request.user
    is_admin = (user.role == 'ADMIN')
    is_patient = (
        user.role == 'PATIENT' and
        hasattr(user, 'patient_profile') and
        payment.bill.patient_id == user.patient_profile.id
    )

    if not (is_admin or is_patient):
        messages.error(request, "Access Denied: You are not authorized to access this payment receipt.")
        return redirect('access_denied')

    context = {
        'payment': payment,
        'bill': payment.bill,
        'patient': payment.bill.patient,
        'is_admin': is_admin,
        'is_patient': is_patient,
    }
    return render(request, 'billing/receipt.html', context)
