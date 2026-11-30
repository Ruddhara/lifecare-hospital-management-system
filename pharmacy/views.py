from datetime import date
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import models
from django.db.models import F, Q, Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from accounts.decorators import admin_required
from .forms import MedicineForm, COMMON_CATEGORIES
from .models import Medicine


# ==============================================================================
# 1. PHARMACY INVENTORY DASHBOARD & LIST
# ==============================================================================

@login_required
@admin_required
def medicine_list_view(request):
    """
    Dedicated Hospital Pharmacy Dashboard & Medicine Inventory Directory.
    Restricted to authorized hospital administrators.
    """
    today = timezone.now().date()
    all_medicines = Medicine.objects.all().order_by('name')

    # Global inventory KPI summary statistics
    total_medicines = all_medicines.count()
    total_stock_units = all_medicines.aggregate(total=Sum('quantity'))['total'] or 0
    low_stock_count = all_medicines.filter(
        quantity__lte=F('minimum_stock_level'),
        quantity__gt=0,
        expiry_date__gte=today
    ).count()
    out_of_stock_count = all_medicines.filter(quantity=0).count()
    expired_count = all_medicines.filter(expiry_date__lt=today).count()

    medicines = all_medicines

    # 1. Search Query
    query = request.GET.get('q', '').strip()
    if query:
        medicines = medicines.filter(
            Q(name__icontains=query) |
            Q(batch_number__icontains=query) |
            Q(manufacturer__icontains=query) |
            Q(category__icontains=query) |
            Q(description__icontains=query)
        )

    # 2. Category Filter
    selected_category = request.GET.get('category', '').strip()
    if selected_category:
        medicines = medicines.filter(category=selected_category)

    # 3. Stock Status Filter
    selected_status = request.GET.get('status', '').strip().lower()
    if selected_status == 'low':
        medicines = medicines.filter(
            quantity__lte=F('minimum_stock_level'),
            quantity__gt=0,
            expiry_date__gte=today
        )
    elif selected_status == 'out':
        medicines = medicines.filter(quantity=0)
    elif selected_status == 'expired':
        medicines = medicines.filter(expiry_date__lt=today)
    elif selected_status == 'in_stock':
        medicines = medicines.filter(
            quantity__gt=F('minimum_stock_level'),
            expiry_date__gte=today
        )

    # Available categories for filter dropdown
    categories_list = (
        Medicine.objects.values_list('category', flat=True)
        .distinct()
        .order_by('category')
    )

    # Pagination (10 per page)
    paginator = Paginator(medicines, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'medicines': page_obj.object_list,
        'query': query,
        'selected_category': selected_category,
        'selected_status': selected_status,
        'categories_list': categories_list,
        'total_medicines': total_medicines,
        'total_stock_units': total_stock_units,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
        'expired_count': expired_count,
        'today': today,
    }
    return render(request, 'pharmacy/medicine_list.html', context)


# ==============================================================================
# 2. MEDICINE CREATION & EDITING
# ==============================================================================

@login_required
@admin_required
def medicine_create_view(request):
    """
    Admin view to register a new medicine batch into hospital pharmacy inventory.
    """
    if request.method == 'POST':
        form = MedicineForm(request.POST)
        if form.is_valid():
            medicine = form.save()
            messages.success(
                request,
                f"Medicine '{medicine.name}' (Batch: {medicine.batch_number}) has been added to pharmacy inventory."
            )
            return redirect('medicine_detail', pk=medicine.pk)
    else:
        form = MedicineForm()

    context = {
        'form': form,
        'action_title': 'Add New Medicine',
        'is_create': True,
        'common_categories': COMMON_CATEGORIES,
    }
    return render(request, 'pharmacy/medicine_form.html', context)


@login_required
@admin_required
def medicine_edit_view(request, pk):
    """
    Admin view to update existing medicine information, stock quantity, or pricing.
    """
    medicine = get_object_or_404(Medicine, pk=pk)

    if request.method == 'POST':
        form = MedicineForm(request.POST, instance=medicine)
        if form.is_valid():
            medicine = form.save()
            messages.success(
                request,
                f"Medicine '{medicine.name}' (Batch: {medicine.batch_number}) record updated successfully."
            )
            return redirect('medicine_detail', pk=medicine.pk)
    else:
        form = MedicineForm(instance=medicine)

    context = {
        'form': form,
        'medicine': medicine,
        'action_title': f"Edit Medicine: {medicine.name}",
        'is_create': False,
        'common_categories': COMMON_CATEGORIES,
    }
    return render(request, 'pharmacy/medicine_form.html', context)


# ==============================================================================
# 3. MEDICINE DETAILS & USAGE HISTORY
# ==============================================================================

@login_required
@admin_required
def medicine_detail_view(request, pk):
    """
    Detailed dossier for a specific medicine batch, including clinical prescription history.
    """
    medicine = get_object_or_404(Medicine, pk=pk)
    today = timezone.now().date()

    # Recent clinical prescription usage
    prescription_items = (
        medicine.prescription_items
        .select_related('prescription__patient__user', 'prescription__doctor__user', 'prescription__appointment')
        .order_by('-prescription__prescription_date', '-prescription__created_at')[:10]
    )

    total_prescribed_count = medicine.prescription_items.count()

    # Aggregated inventory across all batches of this pharmaceutical product
    product_batches = Medicine.objects.filter(name__iexact=medicine.name)
    total_product_stock = product_batches.aggregate(total=Sum('quantity'))['total'] or 0
    total_product_batches = product_batches.count()
    other_batches = product_batches.exclude(pk=medicine.pk).order_by('expiry_date')

    # Calculate stock health percentage for progress bar
    if medicine.minimum_stock_level > 0:
        stock_ratio = (medicine.quantity / (medicine.minimum_stock_level * 3)) * 100
        stock_percentage = min(int(stock_ratio), 100)
    else:
        stock_percentage = 100 if medicine.quantity > 0 else 0

    context = {
        'medicine': medicine,
        'today': today,
        'prescription_items': prescription_items,
        'total_prescribed_count': total_prescribed_count,
        'stock_percentage': stock_percentage,
        'total_product_stock': total_product_stock,
        'total_product_batches': total_product_batches,
        'other_batches': other_batches,
    }
    return render(request, 'pharmacy/medicine_detail.html', context)


# ==============================================================================
# 4. SAFE MEDICINE DELETION
# ==============================================================================

@login_required
@admin_required
def medicine_delete_view(request, pk):
    """
    Safely delete or decommission a medicine record.
    Prevents destructive deletion if clinical prescriptions reference this medicine.
    """
    medicine = get_object_or_404(Medicine, pk=pk)
    has_prescriptions = medicine.prescription_items.exists()
    prescriptions_count = medicine.prescription_items.count()

    if request.method == 'POST':
        action = request.POST.get('action')

        if has_prescriptions:
            # Cannot permanently delete due to PROTECT relationship
            if action == 'zero_stock':
                medicine.quantity = 0
                medicine.save(update_fields=['quantity', 'updated_at'])
                messages.warning(
                    request,
                    f"Stock for '{medicine.name}' has been set to 0. Historical prescriptions preserved."
                )
                return redirect('medicine_detail', pk=medicine.pk)
            else:
                messages.error(
                    request,
                    f"Cannot delete '{medicine.name}': It is referenced in {prescriptions_count} patient prescription(s). You can set its stock to 0 instead."
                )
                return redirect('medicine_detail', pk=medicine.pk)
        else:
            med_name = medicine.name
            batch_num = medicine.batch_number
            medicine.delete()
            messages.success(
                request,
                f"Medicine '{med_name}' (Batch: {batch_num}) has been permanently deleted from inventory."
            )
            return redirect('medicine_list')

    context = {
        'medicine': medicine,
        'has_prescriptions': has_prescriptions,
        'prescriptions_count': prescriptions_count,
    }
    return render(request, 'pharmacy/medicine_confirm_delete.html', context)
