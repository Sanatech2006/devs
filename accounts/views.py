import logging

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from academics.excel_utils import generate_excel_workbook, read_spreadsheet_rows, workbook_to_http_response
from .decorators import admin_required
from .forms import LoginForm, StaffBulkUploadForm, StaffCreationForm, StaffUpdateForm
from .models import StaffProfile
from .services.staff_import import commit_staff_import, validate_staff_spreadsheet

logger = logging.getLogger(__name__)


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


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect('accounts:login')


@login_required
def dashboard_redirect(request):
    if request.user.is_admin:
        return redirect('reports:admin_dashboard')
    if request.user.is_examiner:
        return redirect('valuation:examiner_dashboard')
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
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'accounts/staff_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'departments': departments,
        'total_count': page_obj.paginator.count,
    })


@admin_required
def staff_create(request):
    if request.method == 'POST':
        form = StaffCreationForm(request.POST)
        if form.is_valid():
            _, profile = form.save()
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

    if user == request.user:
        messages.error(request, "You cannot delete your own administrator account.")
        return redirect('accounts:staff_list')

    assigned_count = user.assigned_scripts.count()
    if assigned_count > 0:
        messages.error(
            request,
            f"Cannot delete staff '{profile.staff_name}'. They are assigned to {assigned_count} answer scripts. "
            "Deactivate the account or reassign scripts first."
        )
        return redirect('accounts:staff_list')

    if request.method == 'POST':
        name = profile.staff_name
        user.delete()
        messages.success(request, f"Staff member '{name}' deleted successfully.")
        return redirect('accounts:staff_list')

    return render(request, 'accounts/staff_confirm_delete.html', {'profile': profile})


@admin_required
@require_POST
def staff_toggle_status(request, pk):
    profile = get_object_or_404(StaffProfile.objects.select_related('user'), pk=pk)
    user = profile.user

    if user == request.user:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect('accounts:staff_list')

    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])
    status = "activated" if user.is_active else "deactivated"
    messages.success(request, f"Staff account for '{profile.staff_name}' has been {status}.")
    return redirect('accounts:staff_list')


@admin_required
def staff_download_template(request):
    """
    Serves a standardized Microsoft Excel (.xlsx) template for bulk faculty ingestion.
    Includes all mandatory credentials and departmental fields.
    """
    headers = ['Staff ID', 'Staff Name', 'Department', 'Designation', 'Username', 'Email', 'Phone Number', 'Initial Password']
    sample_rows = [
        ['STF-CSE-101', 'Faculty Member 1', 'Computer Science and Engineering', 'Professor', 'faculty.cse101', 'faculty.cse101@college.edu', '+91 9000000001', 'Faculty@Devs2026'],
        ['STF-IT-102', 'Faculty Member 2', 'Information Technology', 'Associate Professor', 'faculty.it102', 'faculty.it102@college.edu', '+91 9000000002', 'Faculty@Devs2026'],
        ['STF-ECE-103', 'Faculty Member 3', 'Electronics and Communication Engineering', 'Assistant Professor', 'faculty.ece103', 'faculty.ece103@college.edu', '+91 9000000003', 'Faculty@Devs2026'],
    ]
    wb = generate_excel_workbook(
        sheet_title="Faculty Roster",
        headers=headers,
        sample_rows=sample_rows,
    )
    return workbook_to_http_response(wb, "devs_staff_upload_template.xlsx")


@admin_required
def staff_bulk_upload(request):
    """
    Step 1: Upload and pre-validate faculty staff records from an Excel or CSV file.
    Renders an interactive preview table; saving is blocked if errors exist.
    """
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = StaffBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as exc:
                logger.warning("Failed reading staff spreadsheet '%s': %s", uploaded_file.name, exc)
                messages.error(request, f"Error reading file '{uploaded_file.name}'. Please upload a valid Excel or CSV file.")
                return render(request, 'accounts/staff_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'accounts/staff_bulk_upload.html', {'form': form})

            preview_rows, summary, can_confirm, missing_cols = validate_staff_spreadsheet(rows_data)
            if missing_cols:
                messages.error(
                    request,
                    f"Uploaded file is missing required columns: {', '.join(missing_cols)}. All fields are strictly mandatory."
                )
                return render(request, 'accounts/staff_bulk_upload.html', {
                    'form': form,
                    'preview_rows': None,
                    'summary': None,
                    'can_confirm': False,
                })

            if can_confirm:
                request.session['staff_preview_data'] = [
                    {
                        'staff_id': r['staff_id'],
                        'staff_name': r['staff_name'],
                        'department': r['department'],
                        'designation': r['designation'],
                        'username': r['username'],
                        'email': r['email'],
                        'phone_number': r['phone_number'],
                        'initial_password': r['initial_password'],
                    }
                    for r in preview_rows
                ]
                messages.success(
                    request,
                    f"Spreadsheet validated successfully! All {summary['total_count']} faculty records are valid. "
                    "Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('staff_preview_data', None)
                if summary['total_count'] == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {summary['error_count']} of {summary['total_count']} rows contain errors. "
                        "No staff accounts were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
                    )
    else:
        request.session.pop('staff_preview_data', None)
        form = StaffBulkUploadForm()

    return render(request, 'accounts/staff_bulk_upload.html', {
        'form': form,
        'preview_rows': preview_rows,
        'summary': summary,
        'can_confirm': can_confirm,
    })


@admin_required
def staff_bulk_confirm(request):
    """
    Step 2: Commit verified faculty staff and examiner accounts to the database atomically.
    """
    if request.method != 'POST':
        return redirect('accounts:staff_bulk_upload')

    records = request.session.pop('staff_preview_data', None)
    if not records:
        messages.error(
            request,
            "No pending preview data found to confirm, or the verification session expired. Please re-upload your Excel file."
        )
        return redirect('accounts:staff_bulk_upload')

    try:
        created_count = commit_staff_import(records)
        messages.success(
            request,
            f"Bulk Upload Successful: {created_count} faculty members and login accounts have been permanently created in the institutional database."
        )
        return redirect('accounts:staff_list')
    except Exception:
        logger.exception("Unexpected error during staff bulk import")
        messages.error(request, "An unexpected database error occurred while importing faculty records. No records were saved.")
        return redirect('accounts:staff_bulk_upload')
