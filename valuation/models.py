from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Question(models.Model):
    class Category(models.TextChoices):
        LOT = 'LOT', 'Lower Order Thinking (LOT)'
        MOT = 'MOT', 'Middle Order Thinking (MOT)'
        HOT = 'HOT', 'Higher Order Thinking (HOT)'

    subject = models.ForeignKey(
        'academics.Subject',
        on_delete=models.CASCADE,
        related_name='questions'
    )
    question_number = models.CharField(max_length=20, help_text="e.g. Q1, Q2a, 1, 28")
    category = models.CharField(max_length=10, choices=Category.choices)
    maximum_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.5)]
    )
    display_order = models.PositiveIntegerField(default=1)
    is_compulsory = models.BooleanField(default=True, help_text="Is answering this question compulsory?")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'question'
        ordering = ['display_order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['subject', 'question_number'],
                name='unique_subject_question_number'
            )
        ]
        verbose_name = 'Question'
        verbose_name_plural = 'Questions'

    def __str__(self):
        return f"{self.subject.subject_code} - {self.question_number} ({self.get_category_display()}, Max: {self.maximum_marks})"


class ScriptAssignment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        SUBMITTED = 'SUBMITTED', 'Submitted'

    examination = models.ForeignKey(
        'academics.Examination',
        on_delete=models.CASCADE,
        related_name='script_assignments'
    )
    subject = models.ForeignKey(
        'academics.Subject',
        on_delete=models.CASCADE,
        related_name='script_assignments'
    )
    student = models.ForeignKey(
        'academics.Student',
        on_delete=models.CASCADE,
        related_name='script_assignments'
    )
    examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='assigned_scripts'
    )
    assigned_date = models.DateField(default=timezone.now)
    evaluation_status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='assignments_created'
    )
    answer_script_pdf = models.FileField(
        upload_to='answer_scripts/%Y/%m/',
        null=True,
        blank=True,
        help_text="Scanned PDF of student answer script"
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'script_assignment'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['examination', 'subject', 'student'],
                name='unique_exam_subject_student_assignment'
            )
        ]
        verbose_name = 'Script Assignment'
        verbose_name_plural = 'Script Assignments'

    def __str__(self):
        return f"{self.student.register_number} - {self.subject.subject_code} ({self.examiner.username}) [{self.get_evaluation_status_display()}]"

    @property
    def is_locked(self):
        return self.evaluation_status == self.Status.SUBMITTED


class StudentMark(models.Model):
    script_assignment = models.ForeignKey(
        ScriptAssignment,
        on_delete=models.CASCADE,
        related_name='marks'
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='student_marks'
    )
    marks_obtained = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.00)]
    )
    entered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'student_mark'
        ordering = ['question__display_order', 'question__id']
        constraints = [
            models.UniqueConstraint(
                fields=['script_assignment', 'question'],
                name='unique_script_question_mark'
            )
        ]
        verbose_name = 'Student Mark'
        verbose_name_plural = 'Student Marks'

    def clean(self):
        super().clean()
        if self.marks_obtained is not None:
            if self.marks_obtained < 0:
                raise ValidationError({'marks_obtained': 'Marks cannot be negative.'})
            if self.question and self.marks_obtained > self.question.maximum_marks:
                raise ValidationError({
                    'marks_obtained': f"Marks cannot exceed question's maximum marks of {self.question.maximum_marks}."
                })
            if self.question and self.script_assignment and self.question.subject_id != self.script_assignment.subject_id:
                raise ValidationError({
                    'question': 'Question does not belong to the assigned script subject.'
                })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.script_assignment.student.register_number} - {self.question.question_number}: {self.marks_obtained}"


class EvaluationSummary(models.Model):
    script_assignment = models.OneToOneField(
        ScriptAssignment,
        on_delete=models.CASCADE,
        related_name='summary'
    )
    lot_total = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    mot_total = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    hot_total = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    grand_total = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    submitted_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'evaluation_summary'
        verbose_name = 'Evaluation Summary'
        verbose_name_plural = 'Evaluation Summaries'

    def __str__(self):
        return f"Summary for {self.script_assignment.student.register_number}: Grand Total = {self.grand_total}"


class EvaluationAuditLog(models.Model):
    class Action(models.TextChoices):
        DRAFT_SAVED = 'DRAFT_SAVED', 'Draft Saved'
        SUBMITTED = 'SUBMITTED', 'Final Evaluation Submitted'
        REOPENED = 'REOPENED', 'Evaluation Reopened by Admin'
        MARKS_UPDATED = 'MARKS_UPDATED', 'Marks Updated'

    script_assignment = models.ForeignKey(
        ScriptAssignment,
        on_delete=models.CASCADE,
        related_name='audit_logs'
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='evaluation_audit_actions'
    )
    action = models.CharField(max_length=50, choices=Action.choices)
    remarks = models.TextField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'audit_log'
        ordering = ['-timestamp']
        verbose_name = 'Evaluation Audit Log'
        verbose_name_plural = 'Evaluation Audit Logs'

    def __str__(self):
        return f"{self.get_action_display()} on {self.script_assignment} by {self.performed_by} at {self.timestamp}"
