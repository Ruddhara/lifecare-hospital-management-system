from django.urls import path
from . import prescription_views as views

urlpatterns = [
    path('', views.prescription_router_view, name='prescription_router'),
    path('select-appointment/', views.prescription_select_appointment_view, name='prescription_select_appointment'),
    path('create/<int:appointment_id>/', views.prescription_create_view, name='prescription_create'),
    path('<int:pk>/edit/', views.prescription_edit_view, name='prescription_edit'),
    path('doctor/', views.doctor_prescription_list_view, name='doctor_prescription_list'),
    path('my-prescriptions/', views.patient_prescription_list_view, name='patient_prescription_list'),
    path('directory/', views.admin_prescription_list_view, name='admin_prescription_list'),
    path('<int:pk>/', views.prescription_detail_view, name='prescription_detail'),
    path('<int:pk>/pdf/', views.prescription_pdf_view, name='prescription_pdf'),
    path('<int:pk>/print/', views.prescription_print_view, name='prescription_print'),
]
