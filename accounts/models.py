from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrator'
        EXAMINER = 'EXAMINER', 'Examiner / Staff'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EXAMINER,
        help_text="Designates user role: ADMIN or EXAMINER"
    )

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_examiner(self):
        return self.role == self.Role.EXAMINER

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class StaffProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='staff_profile'
    )
    staff_id = models.CharField(max_length=50, unique=True, help_text="Unique Staff ID / Employee Code")
    staff_name = models.CharField(max_length=150)
    department = models.CharField(max_length=100)
    designation = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['staff_name']
        verbose_name = 'Staff Profile'
        verbose_name_plural = 'Staff Profiles'

    def __str__(self):
        return f"{self.staff_name} ({self.staff_id}) - {self.department}"
