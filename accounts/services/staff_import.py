from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from accounts.models import StaffProfile, User
from core.utils import build_preview_summary, extract_row_values, map_spreadsheet_headers

STAFF_REQUIRED_COLS = [
    'staff_id',
    'staff_name',
    'department',
    'designation',
    'username',
    'email',
    'phone_number',
    'initial_password',
]

STAFF_HEADER_ALIASES = {
    'staff id': 'staff_id', 'staffid': 'staff_id', 'employee id': 'staff_id',
    'faculty id': 'staff_id', 'staff code': 'staff_id', 'id': 'staff_id',
    'staff name': 'staff_name', 'faculty name': 'staff_name',
    'examiner name': 'staff_name', 'name': 'staff_name', 'full name': 'staff_name',
    'dept': 'department', 'department': 'department', 'branch': 'department',
    'designation': 'designation', 'desig': 'designation', 'post': 'designation',
    'title': 'designation', 'role': 'designation',
    'username': 'username', 'user name': 'username', 'login': 'username', 'user': 'username',
    'email': 'email', 'email id': 'email', 'mail': 'email', 'e mail': 'email',
    'phone': 'phone_number', 'phone number': 'phone_number', 'phonenumber': 'phone_number',
    'mobile': 'phone_number', 'mobile number': 'phone_number', 'contact': 'phone_number',
    'password': 'initial_password', 'initial password': 'initial_password', 'pass': 'initial_password',
}


def _normalize_staff_header(header):
    if header is None:
        return ''
    cleaned = str(header).strip().lower().replace('_', ' ').replace('-', ' ')
    return STAFF_HEADER_ALIASES.get(cleaned, cleaned)


def validate_staff_spreadsheet(rows_data):
    """
    Validate parsed spreadsheet rows for faculty bulk import.
    Pre-fetches existing Staff IDs, usernames, and emails to avoid N+1 queries.
    """
    header_map, missing_cols = map_spreadsheet_headers(
        rows_data[0], _normalize_staff_header, STAFF_REQUIRED_COLS
    )
    if missing_cols:
        return None, None, False, missing_cols

    existing_staff_ids = {
        sid.upper() for sid in StaffProfile.objects.values_list('staff_id', flat=True)
    }
    existing_usernames = {
        uname.lower() for uname in User.objects.values_list('username', flat=True)
    }
    existing_emails = {
        em.lower() for em in User.objects.values_list('email', flat=True) if em
    }

    preview_rows = []
    seen_ids = set()
    seen_usernames = set()
    seen_emails = set()

    for row_idx, row in enumerate(rows_data[1:], start=2):
        if not row or all(v is None or str(v).strip() == '' for v in row):
            continue

        vals = extract_row_values(row, header_map, STAFF_REQUIRED_COLS)
        staff_id = vals['staff_id']
        name = vals['staff_name']
        dept = vals['department']
        desig = vals['designation']
        username = vals['username']
        email = vals['email']
        phone = vals['phone_number']
        raw_password = vals['initial_password']

        row_errors = []

        if not staff_id:
            row_errors.append("Staff ID is mandatory.")
        else:
            id_upper = staff_id.upper()
            if id_upper in seen_ids:
                row_errors.append("Duplicate Staff ID within this uploaded file.")
            else:
                seen_ids.add(id_upper)
            if id_upper in existing_staff_ids:
                row_errors.append(f"Staff profile with ID '{staff_id}' already exists in the database.")

        if not name:
            row_errors.append("Staff Name is mandatory.")
        if not dept:
            row_errors.append("Department is mandatory.")
        if not desig:
            row_errors.append("Designation is mandatory.")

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
            if u_lower in existing_usernames:
                row_errors.append(f"User with username '{username}' already exists in the database.")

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
            if e_lower in existing_emails:
                row_errors.append(f"User with email '{email}' already exists in the database.")

        if not phone:
            row_errors.append("Phone Number is mandatory.")

        if not raw_password:
            row_errors.append("Initial Password is mandatory.")
        else:
            try:
                validate_password(raw_password)
            except ValidationError as exc:
                row_errors.extend(exc.messages)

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
            'is_valid': len(row_errors) == 0,
            'errors': row_errors,
        })

    summary, can_confirm = build_preview_summary(preview_rows)
    return preview_rows, summary, can_confirm, []


def commit_staff_import(records):
    """Persist validated faculty records inside an atomic transaction."""
    with transaction.atomic():
        created_count = 0
        for rec in records:
            user = User.objects.create_user(
                username=rec['username'],
                email=rec['email'],
                password=rec['initial_password'],
                role=User.Role.EXAMINER,
            )
            StaffProfile.objects.create(
                user=user,
                staff_id=rec['staff_id'],
                staff_name=rec['staff_name'],
                department=rec['department'],
                designation=rec['designation'],
                phone_number=rec['phone_number'],
            )
            created_count += 1
    return created_count
