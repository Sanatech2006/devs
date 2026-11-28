from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import StaffProfile, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_active', 'is_staff']
    list_filter = ['role', 'is_active', 'is_staff']
    fieldsets = UserAdmin.fieldsets + (
        ('DEVS Role', {'fields': ('role',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('DEVS Role', {'fields': ('role',)}),
    )


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ['staff_id', 'staff_name', 'department', 'designation', 'user', 'phone_number']
    search_fields = ['staff_id', 'staff_name', 'department', 'user__username']
    list_filter = ['department', 'designation']
