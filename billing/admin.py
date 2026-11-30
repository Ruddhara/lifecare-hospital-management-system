from django.contrib import admin
from .models import Bill, Payment


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 1
    fields = ('amount_paid', 'payment_method', 'transaction_reference', 'payment_status', 'payment_date')


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = (
        'bill_number',
        'patient',
        'appointment',
        'consultation_fee',
        'medicine_charges',
        'other_charges',
        'total_amount',
        'get_total_paid',
        'get_balance_due',
        'payment_status',
        'created_at',
    )
    list_filter = ('payment_status', 'created_at')
    search_fields = (
        'bill_number',
        'patient__user__username',
        'patient__patient_id',
        'appointment__id',
    )
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'get_total_paid', 'get_balance_due')
    inlines = [PaymentInline]

    @admin.display(description='Total Paid')
    def get_total_paid(self, obj):
        return f"₹{obj.total_paid}"

    @admin.display(description='Balance Due')
    def get_balance_due(self, obj):
        return f"₹{obj.balance_due}"


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'bill',
        'amount_paid',
        'payment_method',
        'transaction_reference',
        'payment_status',
        'payment_date',
    )
    list_filter = ('payment_method', 'payment_status', 'payment_date')
    search_fields = (
        'bill__bill_number',
        'transaction_reference',
        'bill__patient__user__username',
    )
    ordering = ('-payment_date',)
    readonly_fields = ('created_at',)
