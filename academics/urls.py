from django.urls import path
from . import views

app_name = 'academics'

urlpatterns = [
    # Students
    path('students/', views.student_list, name='student_list'),
    path('students/create/', views.student_create, name='student_create'),
    path('students/upload/', views.student_bulk_upload, name='student_bulk_upload'),
    path('students/upload/confirm/', views.student_bulk_confirm, name='student_bulk_confirm'),
    path('students/download-template/', views.student_download_template, name='student_download_template'),
    path('students/<int:pk>/edit/', views.student_edit, name='student_edit'),
    path('students/<int:pk>/delete/', views.student_delete, name='student_delete'),

    # Examinations
    path('examinations/', views.examination_list, name='examination_list'),
    path('examinations/create/', views.examination_create, name='examination_create'),
    path('examinations/<int:pk>/edit/', views.examination_edit, name='examination_edit'),
    path('examinations/<int:pk>/delete/', views.examination_delete, name='examination_delete'),

    # Subjects
    path('subjects/', views.subject_list, name='subject_list'),
    path('subjects/create/', views.subject_create, name='subject_create'),
    path('subjects/upload/', views.subject_bulk_upload, name='subject_bulk_upload'),
    path('subjects/upload/confirm/', views.subject_bulk_confirm, name='subject_bulk_confirm'),
    path('subjects/download-template/', views.subject_download_template, name='subject_download_template'),
    path('subjects/<int:pk>/edit/', views.subject_edit, name='subject_edit'),
    path('subjects/<int:pk>/delete/', views.subject_delete, name='subject_delete'),
]
