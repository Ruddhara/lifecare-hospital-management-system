from django.urls import path
from . import views

urlpatterns = [
    path('', views.patient_list_view, name='patient_list'),
    path('add/', views.patient_create_view, name='patient_create'),
    path('register/', views.patient_create_view, name='admin_patient_register'),
    path('<int:pk>/', views.patient_detail_view, name='patient_detail'),
    path('<int:pk>/edit/', views.patient_edit_view, name='patient_edit'),
    path('<int:pk>/toggle-status/', views.patient_toggle_status_view, name='patient_toggle_status'),
    path('<int:pk>/delete/', views.patient_delete_view, name='patient_delete'),
]
