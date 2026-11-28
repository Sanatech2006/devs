from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('progress/', views.progress_report, name='progress_report'),
    path('marksheet/', views.marksheet_report, name='marksheet_report'),
    path('marksheet/export/', views.marksheet_export_csv, name='marksheet_export_csv'),
]
