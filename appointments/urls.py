from django.urls import path
from . import views

urlpatterns = [
    path('', views.appointment_router_view, name='appointment_router'),
    path('book/', views.appointment_book_view, name='appointment_book'),
    path('my-appointments/', views.patient_appointment_list_view, name='patient_appointment_list'),
    path('doctor-schedule/', views.doctor_appointment_list_view, name='doctor_appointment_list'),
    path('directory/', views.admin_appointment_list_view, name='admin_appointment_list'),
    path('<int:pk>/', views.appointment_detail_view, name='appointment_detail'),
    path('<int:pk>/approve/', views.appointment_approve_view, name='appointment_approve'),
    path('<int:pk>/reject/', views.appointment_reject_view, name='appointment_reject'),
    path('<int:pk>/complete/', views.appointment_complete_view, name='appointment_complete'),
    path('<int:pk>/cancel/', views.appointment_cancel_view, name='appointment_cancel'),
    path('<int:pk>/reschedule/', views.appointment_reschedule_view, name='appointment_reschedule'),
]
