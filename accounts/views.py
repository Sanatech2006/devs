from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from .decorators import admin_required
from .forms import LoginForm, StaffCreationForm, StaffUpdateForm
from .models import StaffProfile, User


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard_redirect')

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            return redirect('accounts:dashboard_redirect')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect('accounts:login')


@login_required
def dashboard_redirect(request):
    if request.user.is_admin:
        return redirect('reports:admin_dashboard')
    elif request.user.is_examiner:
        return redirect('valuation:examiner_dashboard')
    else:
        messages.error(request, "Role not recognized. Please contact system administrator.")
        return redirect('accounts:login')


@admin_required
def staff_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()

    profiles = StaffProfile.objects.select_related('user').all()

    if query:
        profiles = profiles.filter(
            Q(staff_name__icontains=query) |
            Q(staff_id__icontains=query) |
            Q(user__username__icontains=query) |
            Q(user__email__icontains=query)
        )
    if dept:
        profiles = profiles.filter(department=dept)

    departments = StaffProfile.objects.values_list('department', flat=True).distinct().order_by('department')

    paginator = Paginator(profiles, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'accounts/staff_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'departments': departments,
        'total_count': profiles.count(),
    })


@admin_required
def staff_create(request):
    if request.method == 'POST':
        form = StaffCreationForm(request.POST)
        if form.is_valid():
            user, profile = form.save()
            messages.success(request, f"Staff member '{profile.staff_name}' ({profile.staff_id}) registered successfully!")
            return redirect('accounts:staff_list')
    else:
        form = StaffCreationForm()

    return render(request, 'accounts/staff_form.html', {
        'form': form,
        'title': 'Add New Staff Member',
        'is_edit': False,
    })


@admin_required
def staff_edit(request, pk):
    profile = get_object_or_404(StaffProfile.objects.select_related('user'), pk=pk)

    if request.method == 'POST':
        form = StaffUpdateForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, f"Staff profile for '{profile.staff_name}' updated successfully.")
            return redirect('accounts:staff_list')
    else:
        form = StaffUpdateForm(instance=profile)

    return render(request, 'accounts/staff_form.html', {
        'form': form,
        'profile': profile,
        'title': f'Edit Staff: {profile.staff_name}',
        'is_edit': True,
    })


@admin_required
def staff_delete(request, pk):
    profile = get_object_or_404(StaffProfile.objects.select_related('user'), pk=pk)
    user = profile.user

    # Prevent deleting self
    if user == request.user:
        messages.error(request, "You cannot delete your own administrator account.")
        return redirect('accounts:staff_list')

    # Check if assigned to scripts
    assigned_count = user.assigned_scripts.count()
    if assigned_count > 0:
        messages.error(
            request,
            f"Cannot delete staff '{profile.staff_name}'. They are assigned to {assigned_count} answer scripts. Deactivate the account or reassign scripts first."
        )
        return redirect('accounts:staff_list')

    if request.method == 'POST':
        name = profile.staff_name
        user.delete()  # Cascade deletes profile
        messages.success(request, f"Staff member '{name}' deleted successfully.")
        return redirect('accounts:staff_list')

    return render(request, 'accounts/staff_confirm_delete.html', {'profile': profile})


@admin_required
def staff_toggle_status(request, pk):
    profile = get_object_or_404(StaffProfile.objects.select_related('user'), pk=pk)
    user = profile.user

    if user == request.user:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect('accounts:staff_list')

    user.is_active = not user.is_active
    user.save()
    status = "activated" if user.is_active else "deactivated"
    messages.success(request, f"Staff account for '{profile.staff_name}' has been {status}.")
    return redirect('accounts:staff_list')
