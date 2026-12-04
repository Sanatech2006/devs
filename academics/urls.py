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

    # Courses
    path('courses/', views.course_list, name='course_list'),
    path('courses/create/', views.course_create, name='course_create'),
    path('courses/upload/', views.course_bulk_upload, name='course_bulk_upload'),
    path('courses/upload/confirm/', views.course_bulk_confirm, name='course_bulk_confirm'),
    path('courses/download-template/', views.course_download_template, name='course_download_template'),
    path('courses/<int:pk>/edit/', views.course_edit, name='course_edit'),
    path('courses/<int:pk>/delete/', views.course_delete, name='course_delete'),
]
