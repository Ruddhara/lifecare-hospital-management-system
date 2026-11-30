from django.urls import path
from . import views

urlpatterns = [
    # 1. Main Dashboard
    path('', views.reports_dashboard_view, name='reports_dashboard'),

    # 2. Appointments
    path('appointments/', views.appointment_reports_view, name='appointment_reports'),
    path('appointments/export/', views.export_appointments_csv, name='export_appointments_csv'),

    # 3. Patients
    path('patients/', views.patient_reports_view, name='patient_reports'),
    path('patients/export/', views.export_patients_csv, name='export_patients_csv'),

    # 4. Doctors
    path('doctors/', views.doctor_reports_view, name='doctor_reports'),
    path('doctors/export/', views.export_doctors_csv, name='export_doctors_csv'),

    # 5. Revenue & Billing
    path('revenue/', views.revenue_reports_view, name='revenue_reports'),
    path('revenue/export/', views.export_revenue_csv, name='export_revenue_csv'),

    # 6. Pharmacy & Inventory
    path('pharmacy/', views.pharmacy_reports_view, name='pharmacy_reports'),
    path('pharmacy/export/', views.export_pharmacy_csv, name='export_pharmacy_csv'),
]
