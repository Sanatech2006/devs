from django.contrib import admin
from .models import Course, Examination, Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['register_number', 'student_name', 'department', 'course', 'year', 'semester']
    search_fields = ['register_number', 'student_name', 'department', 'course']
    list_filter = ['department', 'year', 'semester']


@admin.register(Examination)
class ExaminationAdmin(admin.ModelAdmin):
    list_display = ['examination_name', 'academic_year', 'semester', 'examination_type', 'status', 'start_date', 'end_date']
    search_fields = ['examination_name', 'academic_year']
    list_filter = ['status', 'academic_year', 'examination_type']


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = [
        'packet_number', 'course_code', 'course_name', 'year', 'semester',
        'number_of_answer_scripts', 'department', 'maximum_total_marks',
    ]
    search_fields = ['course_code', 'course_name', 'department']
    list_filter = ['year', 'semester', 'department']

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            from valuation.services.default_pattern import apply_default_question_pattern

            apply_default_question_pattern(obj)
