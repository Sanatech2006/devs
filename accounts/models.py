from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, username, email=None, password=None, **extra_fields):
        if not username:
            raise ValueError('The Username field is mandatory.')
        email = self.normalize_email(email) if email else ''
        extra_fields.pop('first_name', None)
        extra_fields.pop('last_name', None)
        extra_fields.pop('is_staff', None)
        user = self.model(username=username, email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', User.Role.ADMIN)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(username, email, password, **extra_fields)


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrator'
        EXAMINER = 'EXAMINER', 'Examiner / Staff'

    username = models.CharField(
        max_length=150,
        unique=True,
        help_text="Required. 150 characters or fewer."
    )
    email = models.EmailField(blank=True, max_length=254)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EXAMINER,
        db_index=True,
        help_text="Designates user role: ADMIN or EXAMINER"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Designates whether this user account is active."
    )
    is_superuser = models.BooleanField(
        default=False,
        help_text="Designates whether this user has administrator privileges."
    )
    date_joined = models.DateTimeField(
        default=timezone.now,
        help_text="Date and time when the user was created."
    )

    objects = UserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    class Meta:
        db_table = 'user_account'
        verbose_name = 'user'
        verbose_name_plural = 'users'

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_staff(self):
        return self.is_admin

    @property
    def is_examiner(self):
        return self.role == self.Role.EXAMINER

    def get_full_name(self):
        if hasattr(self, 'staff_profile') and self.staff_profile.staff_name:
            return self.staff_profile.staff_name
        return self.username

    def get_short_name(self):
        return self.username

    def has_perm(self, perm, obj=None):
        return self.is_admin

    def has_module_perms(self, app_label):
        return self.is_admin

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
        db_table = 'staff_management'
        ordering = ['staff_name']
        verbose_name = 'Staff Profile'
        verbose_name_plural = 'Staff Profiles'

    def __str__(self):
        return f"{self.staff_name} ({self.staff_id}) - {self.department}"
