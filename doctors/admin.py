from django.contrib import admin
from .models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = (
        'doctor_id',
        'get_full_name',
        'specialization',
        'department',
        'experience',
        'consultation_fee',
        'phone_number',
        'availability_status',
        'created_at',
    )
    list_filter = ('availability_status', 'specialization', 'department')
    search_fields = (
        'doctor_id',
        'user__username',
        'user__first_name',
        'user__last_name',
        'user__email',
        'specialization',
        'department',
        'phone_number',
    )
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')

    @admin.display(description='Doctor Name', ordering='user__first_name')
    def get_full_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
