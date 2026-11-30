from django.contrib import admin
from .models import Medicine


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'category',
        'manufacturer',
        'batch_number',
        'quantity',
        'unit_price',
        'expiry_date',
        'stock_status',
        'is_expired_status',
    )
    list_filter = ('category', 'expiry_date')
    search_fields = ('name', 'category', 'manufacturer', 'batch_number')
    ordering = ('name',)
    readonly_fields = ('created_at', 'updated_at')

    @admin.display(description='Stock Status', boolean=False)
    def stock_status(self, obj):
        if obj.is_expired:
            return f"Expired ({obj.quantity})"
        if obj.quantity == 0:
            return "Out of Stock"
        elif obj.is_low_stock:
            return f"Low ({obj.quantity})"
        return f"OK ({obj.quantity})"

    @admin.display(description='Expired', boolean=True)
    def is_expired_status(self, obj):
        return obj.is_expired
