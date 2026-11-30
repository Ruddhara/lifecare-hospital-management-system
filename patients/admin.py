from django.contrib import admin
from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = (
        'patient_id',
        'get_full_name',
        'gender',
        'blood_group',
        'age',
        'phone_number',
        'emergency_contact',
        'registration_date',
    )
    list_filter = ('gender', 'blood_group', 'registration_date')
    search_fields = (
        'patient_id',
        'user__username',
        'user__first_name',
        'user__last_name',
        'user__email',
        'phone_number',
        'emergency_contact',
    )
    ordering = ('-registration_date',)
    readonly_fields = ('registration_date', 'updated_at', 'age')

    @admin.display(description='Patient Name', ordering='user__first_name')
    def get_full_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
