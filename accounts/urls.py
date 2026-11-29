from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_redirect, name='dashboard_redirect'),
    path('staff/', views.staff_list, name='staff_list'),
    path('staff/create/', views.staff_create, name='staff_create'),
    path('staff/upload/', views.staff_bulk_upload, name='staff_bulk_upload'),
    path('staff/upload/confirm/', views.staff_bulk_confirm, name='staff_bulk_confirm'),
    path('staff/download-template/', views.staff_download_template, name='staff_download_template'),
    path('staff/<int:pk>/edit/', views.staff_edit, name='staff_edit'),
    path('staff/<int:pk>/delete/', views.staff_delete, name='staff_delete'),
    path('staff/<int:pk>/toggle/', views.staff_toggle_status, name='staff_toggle_status'),
]
