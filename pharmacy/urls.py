from django.urls import path
from . import views

urlpatterns = [
    path('', views.medicine_list_view, name='medicine_list'),
    path('add/', views.medicine_create_view, name='medicine_create'),
    path('<int:pk>/', views.medicine_detail_view, name='medicine_detail'),
    path('<int:pk>/edit/', views.medicine_edit_view, name='medicine_edit'),
    path('<int:pk>/delete/', views.medicine_delete_view, name='medicine_delete'),
]
