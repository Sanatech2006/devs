from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from academics.excel_utils import generate_excel_workbook, read_spreadsheet_rows, workbook_to_http_response
from .decorators import admin_required
from .forms import LoginForm, StaffBulkUploadForm, StaffCreationForm, StaffUpdateForm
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


@admin_required
def staff_download_template(request):
    """
    Serves a standardized Microsoft Excel (.xlsx) template for bulk faculty ingestion.
    Includes all mandatory credentials and departmental fields.
    """
    headers = ['Staff ID', 'Staff Name', 'Department', 'Designation', 'Username', 'Email', 'Phone Number', 'Initial Password']
    sample_rows = [
        ['STF-CSE-101', 'Dr. Rajesh Kumar', 'Computer Science and Engineering', 'Professor', 'rajesh.kumar', 'rajesh.kumar@college.edu', '+91 9876543210', 'Faculty@Devs2026'],
        ['STF-IT-102', 'Dr. Priya Sharma', 'Information Technology', 'Associate Professor', 'priya.sharma', 'priya.sharma@college.edu', '+91 9876543211', 'Faculty@Devs2026'],
        ['STF-ECE-103', 'Prof. Anand Verma', 'Electronics and Communication Engineering', 'Assistant Professor', 'anand.verma', 'anand.verma@college.edu', '+91 9876543212', 'Faculty@Devs2026'],
    ]
    wb = generate_excel_workbook(
        sheet_title="Faculty Roster",
        headers=headers,
        sample_rows=sample_rows
    )
    return workbook_to_http_response(wb, "devs_staff_upload_template.xlsx")


@admin_required
def staff_bulk_upload(request):
    """
    Step 1: Upload and pre-validate faculty staff records from an Excel or CSV file.
    Validates unique IDs, emails, usernames, and minimum password lengths.
    Renders an interactive preview table. Saving is blocked if errors exist.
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
            except Exception as e:
                messages.error(request, f"Error reading file '{uploaded_file.name}': {str(e)}")
                return render(request, 'accounts/staff_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'accounts/staff_bulk_upload.html', {'form': form})

            def normalize_header(h):
                if h is None:
                    return ''
                s = str(h).strip().lower().replace('_', ' ').replace('-', ' ')
                if s in ['staff id', 'staffid', 'employee id', 'faculty id', 'staff code', 'id']:
                    return 'staff_id'
                if s in ['staff name', 'faculty name', 'examiner name', 'name', 'full name']:
                    return 'staff_name'
                if s in ['dept', 'department', 'branch']:
                    return 'department'
                if s in ['designation', 'desig', 'post', 'title', 'role']:
                    return 'designation'
                if s in ['username', 'user name', 'login', 'user']:
                    return 'username'
                if s in ['email', 'email id', 'mail', 'e mail']:
                    return 'email'
                if s in ['phone', 'phone number', 'phonenumber', 'mobile', 'mobile number', 'contact']:
                    return 'phone_number'
                if s in ['password', 'initial password', 'pass']:
                    return 'initial_password'
                return s

            raw_headers = rows_data[0]
            header_map = {}
            for col_idx, col_name in enumerate(raw_headers):
                norm = normalize_header(col_name)
                if norm in ['staff_id', 'staff_name', 'department', 'designation', 'username', 'email', 'phone_number', 'initial_password'] and norm not in header_map:
                    header_map[norm] = col_idx

            required_cols = ['staff_id', 'staff_name', 'department', 'designation', 'username', 'email', 'phone_number', 'initial_password']
            missing_cols = [c for c in required_cols if c not in header_map]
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

            preview_rows = []
            seen_ids = set()
            seen_usernames = set()
            seen_emails = set()

            for row_idx, row in enumerate(rows_data[1:], start=2):
                if not row or all(v is None or str(v).strip() == '' for v in row):
                    continue

                def get_val(col_key):
                    idx = header_map.get(col_key)
                    if idx is not None and idx < len(row) and row[idx] is not None:
                        return str(row[idx]).strip()
                    return ''

                staff_id = get_val('staff_id')
                name = get_val('staff_name')
                dept = get_val('department')
                desig = get_val('designation')
                username = get_val('username')
                email = get_val('email')
                phone = get_val('phone_number')
                raw_password = get_val('initial_password')

                row_errors = []

                # Staff ID validation
                if not staff_id:
                    row_errors.append("Staff ID is mandatory.")
                else:
                    id_upper = staff_id.upper()
                    if id_upper in seen_ids:
                        row_errors.append("Duplicate Staff ID within this uploaded file.")
                    else:
                        seen_ids.add(id_upper)

                    if StaffProfile.objects.filter(staff_id__iexact=staff_id).exists():
                        row_errors.append(f"Staff profile with ID '{staff_id}' already exists in the database.")

                # Staff Name validation
                if not name:
                    row_errors.append("Staff Name is mandatory.")

                # Department validation
                if not dept:
                    row_errors.append("Department is mandatory.")

                # Designation validation
                if not desig:
                    row_errors.append("Designation is mandatory.")

                # Username validation
                if not username:
                    row_errors.append("Username is mandatory.")
                else:
                    u_lower = username.lower()
                    if ' ' in username:
                        row_errors.append("Username cannot contain spaces.")
                    if u_lower in seen_usernames:
                        row_errors.append("Duplicate Username within this uploaded file.")
                    else:
                        seen_usernames.add(u_lower)

                    if User.objects.filter(username__iexact=username).exists():
                        row_errors.append(f"User with username '{username}' already exists in the database.")

                # Email validation
                if not email:
                    row_errors.append("Email is mandatory.")
                else:
                    e_lower = email.lower()
                    try:
                        validate_email(email)
                    except ValidationError:
                        row_errors.append(f"Invalid email address format (got '{email}').")

                    if e_lower in seen_emails:
                        row_errors.append("Duplicate Email address within this uploaded file.")
                    else:
                        seen_emails.add(e_lower)

                    if User.objects.filter(email__iexact=email).exists():
                        row_errors.append(f"User with email '{email}' already exists in the database.")

                # Phone Number validation
                if not phone:
                    row_errors.append("Phone Number is mandatory.")

                # Initial Password validation (min 6 chars)
                if not raw_password:
                    row_errors.append("Initial Password is mandatory.")
                elif len(raw_password) < 6:
                    row_errors.append("Initial Password must be at least 6 characters.")

                is_valid = (len(row_errors) == 0)
                preview_rows.append({
                    'row_num': row_idx,
                    'staff_id': staff_id,
                    'staff_name': name,
                    'department': dept,
                    'designation': desig,
                    'username': username,
                    'email': email,
                    'phone_number': phone,
                    'initial_password': raw_password,
                    'is_valid': is_valid,
                    'errors': row_errors,
                })

            total_count = len(preview_rows)
            valid_count = sum(1 for r in preview_rows if r['is_valid'])
            error_count = total_count - valid_count
            has_errors = (error_count > 0)
            can_confirm = (not has_errors and total_count > 0)

            summary = {
                'total_count': total_count,
                'valid_count': valid_count,
                'error_count': error_count,
                'has_errors': has_errors,
            }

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
                    f"Spreadsheet validated successfully! All {total_count} faculty records are valid. Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('staff_preview_data', None)
                if total_count == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {error_count} of {total_count} rows contain errors. No staff accounts were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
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
    Step 2: Commit verified faculty staff and examiner accounts to the database.
    Wrapped in an atomic transaction to guarantee zero partial insertions.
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
        with transaction.atomic():
            created_count = 0
            for r in records:
                user = User.objects.create_user(
                    username=r['username'],
                    email=r['email'],
                    password=r['initial_password'],
                    role=User.Role.EXAMINER
                )
                StaffProfile.objects.create(
                    user=user,
                    staff_id=r['staff_id'],
                    staff_name=r['staff_name'],
                    department=r['department'],
                    designation=r['designation'],
                    phone_number=r['phone_number']
                )
                created_count += 1

        messages.success(
            request,
            f"Bulk Upload Successful: {created_count} faculty members and login accounts have been permanently created in the institutional database."
        )
        return redirect('accounts:staff_list')
    except Exception as e:
        messages.error(request, f"An unexpected database error occurred during import: {str(e)}")
        return redirect('accounts:staff_bulk_upload')

