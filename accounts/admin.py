from django.contrib import admin
from .models import StaffProfile, User


@admin.register(User)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ['username', 'email', 'role', 'is_active', 'date_joined']
    list_filter = ['role', 'is_active']
    search_fields = ['username', 'email']


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ['staff_id', 'staff_name', 'department', 'designation', 'user', 'phone_number']
    search_fields = ['staff_id', 'staff_name', 'department', 'user__username']
    list_filter = ['department', 'designation']
