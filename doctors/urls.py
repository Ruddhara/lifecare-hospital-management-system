from django.urls import path
from . import views

urlpatterns = [
    path('', views.doctor_list_view, name='doctor_list'),
    path('add/', views.doctor_create_view, name='doctor_create'),
    path('<int:pk>/', views.doctor_detail_view, name='doctor_detail'),
    path('<int:pk>/edit/', views.doctor_edit_view, name='doctor_edit'),
    path('<int:pk>/toggle-status/', views.doctor_toggle_status_view, name='doctor_toggle_status'),
    path('<int:pk>/delete/', views.doctor_delete_view, name='doctor_delete'),
]
