from django.urls import path
from . import views

urlpatterns = [
    path('', views.billing_router_view, name='billing_router'),
    path('dashboard/', views.admin_billing_dashboard_view, name='admin_billing_dashboard'),
    path('create/', views.bill_create_view, name='bill_create'),
    path('<int:pk>/', views.bill_detail_view, name='bill_detail'),
    path('<int:pk>/edit/', views.bill_edit_view, name='bill_edit'),
    path('<int:bill_id>/payment/', views.payment_create_view, name='payment_create'),
    path('my-bills/', views.patient_bill_list_view, name='patient_bill_list'),
    path('receipt/<int:pk>/', views.payment_receipt_view, name='payment_receipt'),
]
