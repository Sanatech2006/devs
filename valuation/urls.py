from django.urls import path
from . import views

app_name = 'valuation'

urlpatterns = [
    # Question Pattern Hub & Management
    path('questions/', views.question_hub, name='question_hub'),
    path('questions/template/', views.question_download_template, name='question_download_template'),
    path('questions/upload/', views.question_bulk_upload, name='question_bulk_upload'),
    path('questions/bulk-confirm/', views.question_bulk_confirm, name='question_bulk_confirm'),
    path('questions/course/<int:course_id>/', views.question_course_manage, name='question_course_manage'),
    path('questions/course/<int:course_id>/add/', views.question_add, name='question_add'),
    path('questions/course/<int:course_id>/batch/', views.question_batch_generate, name='question_batch_generate'),
    path('questions/<int:pk>/edit/', views.question_edit, name='question_edit'),
    path('questions/<int:pk>/delete/', views.question_delete, name='question_delete'),

    # Script Assignments (Admin)
    path('assignments/', views.assignment_list, name='assignment_list'),
    path('assignments/create/', views.assignment_create, name='assignment_create'),
    path('assignments/upload/', views.bulk_upload_scripts, name='bulk_upload_scripts'),
    path('assignments/upload/packet-details/', views.packet_details_api, name='packet_details_api'),
    path('assignments/<int:pk>/upload-pdf/', views.assignment_upload_pdf, name='assignment_upload_pdf'),
    path('assignments/<int:pk>/delete/', views.assignment_delete, name='assignment_delete'),

    # Examiner Dashboard & Marks Entry
    path('examiner/dashboard/', views.examiner_dashboard, name='examiner_dashboard'),
    path('evaluate/<int:assignment_id>/', views.marks_entry, name='marks_entry'),
    path('evaluate/<int:assignment_id>/minimal/', views.marks_entry_minimal, name='marks_entry_minimal'),
    path('view/<int:assignment_id>/', views.marks_view, name='marks_view'),

    # Evaluation Monitoring & Reopening (Admin)
    path('monitoring/', views.monitoring_list, name='monitoring_list'),
    path('monitoring/<int:assignment_id>/reopen/', views.evaluation_reopen, name='evaluation_reopen'),
]
