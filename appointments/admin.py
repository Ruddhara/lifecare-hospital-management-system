from django.contrib import admin
from .models import Appointment, Prescription, PrescriptionItem


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 1
    autocomplete_fields = ()


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'patient',
        'doctor',
        'appointment_date',
        'appointment_time',
        'status',
        'created_at',
    )
    list_filter = ('status', 'appointment_date')
    search_fields = (
        'patient__user__username',
        'patient__user__first_name',
        'patient__user__last_name',
        'patient__patient_id',
        'doctor__user__username',
        'doctor__doctor_id',
        'reason_for_visit',
    )
    ordering = ('-appointment_date', '-appointment_time')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'patient',
        'doctor',
        'appointment',
        'prescription_date',
        'created_at',
    )
    list_filter = ('prescription_date',)
    search_fields = (
        'patient__user__username',
        'patient__patient_id',
        'doctor__user__username',
        'doctor__doctor_id',
        'diagnosis',
    )
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [PrescriptionItemInline]


@admin.register(PrescriptionItem)
class PrescriptionItemAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'prescription',
        'medicine',
        'dosage',
        'frequency',
        'duration',
    )
    search_fields = ('medicine__name', 'prescription__id')
