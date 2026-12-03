from django.core.validators import MinValueValidator
from django.db import models


class Student(models.Model):
    register_number = models.CharField(max_length=50, unique=True, help_text="Unique Student Registration/Roll Number")
    student_name = models.CharField(max_length=150)
    department = models.CharField(max_length=100)
    course = models.CharField(max_length=100, help_text="e.g. B.E. Computer Science, B.Tech IT")
    year = models.PositiveSmallIntegerField(default=1, help_text="Year of Study (1-5)")
    semester = models.PositiveSmallIntegerField(default=1, help_text="Current Semester (1-10)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'student_management'
        ordering = ['register_number']
        verbose_name = 'Student'
        verbose_name_plural = 'Students'

    def __str__(self):
        return f"{self.register_number} - {self.student_name} ({self.department})"


class Examination(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'

    examination_name = models.CharField(max_length=200, help_text="e.g. Semester End Theory Examinations Nov/Dec 2026")
    academic_year = models.CharField(max_length=20, help_text="e.g. 2025-2026")
    semester = models.CharField(max_length=50, help_text="e.g. Odd Semester / Semester 5")
    examination_type = models.CharField(max_length=100, help_text="e.g. Regular, Arrear, Supplementary")
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'examination'
        ordering = ['-start_date', 'examination_name']
        verbose_name = 'Examination'
        verbose_name_plural = 'Examinations'

    def __str__(self):
        return f"{self.examination_name} ({self.academic_year})"


class Subject(models.Model):
    subject_code = models.CharField(max_length=50, unique=True, help_text="e.g. CS301, EC204")
    subject_name = models.CharField(max_length=200)
    department = models.CharField(max_length=100)
    semester = models.PositiveSmallIntegerField(default=1)
    maximum_total_marks = models.DecimalField(max_digits=5, decimal_places=2, default=100.00)
    packet_number = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text="Mandatory examination script packet number (e.g. 101, 102)"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'subject'
        ordering = ['subject_code']
        verbose_name = 'Subject'
        verbose_name_plural = 'Subjects'

    def __str__(self):
        return f"{self.subject_code} - {self.subject_name} (Packet {self.packet_number}, Sem {self.semester})"
