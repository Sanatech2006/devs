from django.contrib import admin
from .models import EvaluationAuditLog, EvaluationSummary, Question, ScriptAssignment, StudentMark


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['subject', 'question_number', 'category', 'maximum_marks', 'display_order', 'is_compulsory']
    search_fields = ['question_number', 'subject__subject_code', 'subject__subject_name']
    list_filter = ['category', 'is_compulsory', 'subject']
    ordering = ['subject', 'display_order']


@admin.register(ScriptAssignment)
class ScriptAssignmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'subject', 'examination', 'examiner', 'evaluation_status', 'assigned_date', 'submitted_at']
    search_fields = ['student__register_number', 'student__student_name', 'subject__subject_code', 'examiner__username']
    list_filter = ['evaluation_status', 'examination', 'subject']


@admin.register(StudentMark)
class StudentMarkAdmin(admin.ModelAdmin):
    list_display = ['script_assignment', 'question', 'marks_obtained', 'updated_at']
    search_fields = ['script_assignment__student__register_number', 'question__question_number']


@admin.register(EvaluationSummary)
class EvaluationSummaryAdmin(admin.ModelAdmin):
    list_display = ['script_assignment', 'lot_total', 'mot_total', 'hot_total', 'grand_total', 'submitted_at']
    search_fields = ['script_assignment__student__register_number']


@admin.register(EvaluationAuditLog)
class EvaluationAuditLogAdmin(admin.ModelAdmin):
    list_display = ['script_assignment', 'performed_by', 'action', 'timestamp']
    search_fields = ['script_assignment__student__register_number', 'performed_by__username']
    list_filter = ['action', 'timestamp']
