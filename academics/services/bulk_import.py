from decimal import Decimal, InvalidOperation
from django.db import transaction

from academics.models import Course, Student
from core.utils import (
    build_preview_summary,
    extract_row_values,
    map_spreadsheet_headers,
    parse_strict_int,
)

STUDENT_REQUIRED_COLS = [
    'register_number',
    'student_name',
    'department',
    'course',
    'year',
    'semester',
]

COURSE_REQUIRED_COLS = [
    'packet_number',
    'course_code',
    'course_name',
    'year',
    'semester',
    'number_of_answer_scripts',
]

COURSE_OPTIONAL_COLS = [
    'department',
    'maximum_total_marks',
]


def _normalize_student_header(header):
    if header is None:
        return ''
    s = str(header).strip().lower().replace('_', ' ').replace('-', ' ')
    if any(x in s for x in ['reg', 'roll', 'admission']):
        return 'register_number'
    if any(x in s for x in ['name', 'student']):
        return 'student_name'
    if any(x in s for x in ['dept', 'department', 'branch']):
        return 'department'
    if any(x in s for x in ['course', 'degree', 'programme', 'program']):
        return 'course'
    if 'year' in s:
        return 'year'
    if any(x in s for x in ['sem', 'semester']):
        return 'semester'
    return s


def _normalize_course_header(header):
    if header is None:
        return ''
    s = str(header).strip().lower().replace('_', ' ').replace('-', ' ')
    if any(x in s for x in ['packet', 'packet number', 'packet no']):
        return 'packet_number'
    if any(x in s for x in ['course code', 'code']):
        return 'course_code'
    if any(x in s for x in ['course title', 'course name', 'title', 'name']):
        return 'course_name'
    if 'year' in s:
        return 'year'
    if any(x in s for x in ['sem', 'semester']):
        return 'semester'
    if any(x in s for x in [
        'number of answer scripts', 'no of answer scripts', 'answer scripts',
        'answer script', 'scripts count', 'script count', 'no of scripts', 'number of scripts',
    ]):
        return 'number_of_answer_scripts'
    if any(x in s for x in ['dept', 'department', 'branch']):
        return 'department'
    if any(x in s for x in ['max marks', 'maximum marks', 'total marks', 'max total', 'maximum total marks']):
        return 'maximum_total_marks'
    return s


def validate_student_spreadsheet(rows_data):
    """Validate student spreadsheet rows with O(1) existing-register-number lookup."""
    header_map, missing_cols = map_spreadsheet_headers(
        rows_data[0], _normalize_student_header, STUDENT_REQUIRED_COLS
    )
    if missing_cols:
        return None, None, False, missing_cols

    existing_regs = {
        reg.upper() for reg in Student.objects.values_list('register_number', flat=True)
    }

    preview_rows = []
    seen_in_file = set()

    for row_idx, row in enumerate(rows_data[1:], start=2):
        if not row or all(v is None or str(v).strip() == '' for v in row):
            continue

        vals = extract_row_values(row, header_map, STUDENT_REQUIRED_COLS)
        reg_no = vals['register_number']
        name = vals['student_name']
        dept = vals['department']
        course = vals['course']
        raw_year = vals['year']
        raw_sem = vals['semester']

        row_errors = []

        if not reg_no:
            row_errors.append("Register Number is mandatory.")
        else:
            reg_upper = reg_no.upper()
            if reg_upper in seen_in_file:
                row_errors.append("Duplicate Register Number within this uploaded file.")
            else:
                seen_in_file.add(reg_upper)
            if reg_upper in existing_regs:
                row_errors.append(f"Student with Register Number '{reg_no}' already exists in the database.")

        if not name:
            row_errors.append("Student Name is mandatory.")
        if not dept:
            row_errors.append("Department is mandatory.")
        if not course:
            row_errors.append("Course is mandatory.")

        year_val = None
        if not raw_year:
            row_errors.append("Year is mandatory and cannot be empty.")
        else:
            try:
                year_val = parse_strict_int(raw_year)
                if year_val < 1 or year_val > 5:
                    row_errors.append(f"Year must be between 1 and 5 (got '{raw_year}').")
            except ValueError:
                row_errors.append(f"Year must be a valid whole number (got '{raw_year}').")

        sem_val = None
        if not raw_sem:
            row_errors.append("Semester is mandatory and cannot be empty.")
        else:
            try:
                sem_val = parse_strict_int(raw_sem)
                if sem_val < 1 or sem_val > 10:
                    row_errors.append(f"Semester must be between 1 and 10 (got '{raw_sem}').")
            except ValueError:
                row_errors.append(f"Semester must be a valid whole number (got '{raw_sem}').")

        preview_rows.append({
            'row_num': row_idx,
            'register_number': reg_no,
            'student_name': name,
            'department': dept,
            'course': course,
            'year': year_val if year_val is not None else raw_year,
            'semester': sem_val if sem_val is not None else raw_sem,
            'is_valid': len(row_errors) == 0,
            'errors': row_errors,
        })

    summary, can_confirm = build_preview_summary(preview_rows)
    return preview_rows, summary, can_confirm, []


def commit_student_import(records):
    """Bulk-create validated student records atomically."""
    with transaction.atomic():
        students_to_create = [
            Student(
                register_number=r['register_number'],
                student_name=r['student_name'],
                department=r['department'],
                course=r['course'],
                year=r['year'],
                semester=r['semester'],
            )
            for r in records
        ]
        Student.objects.bulk_create(students_to_create)
    return len(students_to_create)


def validate_course_spreadsheet(rows_data):
    """Validate course management spreadsheet rows with O(1) existing-code and packet lookup."""
    all_supported_cols = COURSE_REQUIRED_COLS + COURSE_OPTIONAL_COLS
    header_map, _ = map_spreadsheet_headers(
        rows_data[0], _normalize_course_header, all_supported_cols
    )
    missing_cols = [key for key in COURSE_REQUIRED_COLS if key not in header_map]
    if missing_cols:
        return None, None, False, missing_cols

    existing_codes = {
        code.upper() for code in Course.objects.values_list('course_code', flat=True)
    }
    existing_packets = set(Course.objects.values_list('packet_number', flat=True))

    preview_rows = []
    seen_codes = set()
    seen_packets = set()

    for row_idx, row in enumerate(rows_data[1:], start=2):
        if not row or all(v is None or str(v).strip() == '' for v in row):
            continue

        vals = extract_row_values(row, header_map, all_supported_cols)
        raw_packet = vals['packet_number']
        code = vals['course_code']
        name = vals['course_name']
        raw_year = vals['year']
        raw_sem = vals['semester']
        raw_scripts = vals['number_of_answer_scripts']
        dept = vals.get('department', '')
        raw_max = vals.get('maximum_total_marks', '')

        row_errors = []

        packet_val = None
        if not raw_packet:
            row_errors.append("Packet Number is mandatory and cannot be empty.")
        else:
            try:
                packet_val = parse_strict_int(raw_packet)
                if packet_val < 1:
                    row_errors.append(f"Packet Number must be a positive integer >= 1 (got '{raw_packet}').")
                else:
                    if packet_val in seen_packets:
                        row_errors.append(f"Duplicate Packet Number '{packet_val}' within this uploaded file.")
                    else:
                        seen_packets.add(packet_val)
                    if packet_val in existing_packets:
                        row_errors.append(f"Packet Number '{packet_val}' already exists in the database.")
            except ValueError:
                row_errors.append(f"Packet Number must be a valid positive integer (got '{raw_packet}').")

        if not code:
            row_errors.append("Course Code is mandatory.")
        else:
            code_upper = code.upper()
            if code_upper in seen_codes:
                row_errors.append("Duplicate Course Code within this uploaded file.")
            else:
                seen_codes.add(code_upper)
            if code_upper in existing_codes:
                row_errors.append(f"Course with code '{code}' already exists in the database.")

        if not name:
            row_errors.append("Course Title is mandatory.")

        year_val = None
        if not raw_year:
            row_errors.append("Year is mandatory and cannot be empty.")
        else:
            try:
                year_val = parse_strict_int(raw_year)
                if year_val < 1 or year_val > 5:
                    row_errors.append(f"Year must be between 1 and 5 (got '{raw_year}').")
            except ValueError:
                row_errors.append(f"Year must be a valid whole number (got '{raw_year}').")

        sem_val = None
        if not raw_sem:
            row_errors.append("Semester is mandatory.")
        else:
            try:
                sem_val = parse_strict_int(raw_sem)
                if sem_val < 1 or sem_val > 10:
                    row_errors.append(f"Semester must be between 1 and 10 (got '{raw_sem}').")
            except ValueError:
                row_errors.append(f"Semester must be a valid whole number (got '{raw_sem}').")

        scripts_val = None
        if not raw_scripts:
            row_errors.append("Number of Answer Scripts is mandatory and cannot be empty.")
        else:
            try:
                scripts_val = parse_strict_int(raw_scripts)
                if scripts_val < 1:
                    row_errors.append(f"Number of Answer Scripts must be a positive integer >= 1 (got '{raw_scripts}').")
            except ValueError:
                row_errors.append(f"Number of Answer Scripts must be a valid positive integer (got '{raw_scripts}').")

        max_val = Decimal('75.00')
        if raw_max:
            try:
                max_val = Decimal(str(raw_max))
                if max_val <= 0:
                    row_errors.append(f"Maximum Total Marks must be greater than 0 (got '{raw_max}').")
            except (InvalidOperation, ValueError, TypeError):
                row_errors.append(f"Maximum Total Marks must be a valid number (got '{raw_max}').")

        preview_rows.append({
            'row_num': row_idx,
            'packet_number': packet_val if packet_val is not None else raw_packet,
            'course_code': code.upper() if code else '',
            'course_name': name,
            'year': year_val if year_val is not None else raw_year,
            'semester': sem_val if sem_val is not None else raw_sem,
            'number_of_answer_scripts': scripts_val if scripts_val is not None else raw_scripts,
            'department': dept,
            'maximum_total_marks': str(max_val),
            'is_valid': len(row_errors) == 0,
            'errors': row_errors,
        })

    summary, can_confirm = build_preview_summary(preview_rows)
    return preview_rows, summary, can_confirm, []


def commit_course_import(records):
    """Bulk-create validated course management records and apply the default question pattern atomically."""
    from valuation.services.default_pattern import apply_default_question_pattern

    with transaction.atomic():
        courses_to_create = [
            Course(
                packet_number=r['packet_number'],
                course_code=r['course_code'],
                course_name=r['course_name'],
                year=r['year'],
                semester=r['semester'],
                number_of_answer_scripts=r['number_of_answer_scripts'],
                department=r.get('department', ''),
                maximum_total_marks=Decimal(r.get('maximum_total_marks', '75.00')),
            )
            for r in records
        ]
        created_courses = Course.objects.bulk_create(courses_to_create)
        for course in created_courses:
            apply_default_question_pattern(course)
    return len(created_courses)
