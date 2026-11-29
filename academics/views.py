import csv
import io
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from accounts.decorators import admin_required
from .excel_utils import generate_excel_workbook, read_spreadsheet_rows, workbook_to_http_response
from .forms import ExaminationForm, StudentBulkUploadForm, StudentForm, SubjectBulkUploadForm, SubjectForm
from .models import Examination, Student, Subject


# ---------------------
# Student Management
# ---------------------
@admin_required
def student_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()
    semester = request.GET.get('sem', '').strip()

    students = Student.objects.all()

    if query:
        students = students.filter(
            Q(register_number__icontains=query) |
            Q(student_name__icontains=query) |
            Q(course__icontains=query)
        )
    if dept:
        students = students.filter(department=dept)
    if semester:
        students = students.filter(semester=semester)

    departments = Student.objects.values_list('department', flat=True).distinct().order_by('department')

    paginator = Paginator(students, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'academics/student_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'selected_sem': semester,
        'departments': departments,
        'total_count': students.count(),
    })


@admin_required
def student_create(request):
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            student = form.save()
            messages.success(request, f"Student '{student.student_name}' ({student.register_number}) added successfully.")
            return redirect('academics:student_list')
    else:
        form = StudentForm()

    return render(request, 'academics/student_form.html', {
        'form': form,
        'title': 'Add New Student',
        'is_edit': False,
    })


@admin_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, f"Student '{student.register_number}' updated successfully.")
            return redirect('academics:student_list')
    else:
        form = StudentForm(instance=student)

    return render(request, 'academics/student_form.html', {
        'form': form,
        'student': student,
        'title': f'Edit Student: {student.register_number}',
        'is_edit': True,
    })


@admin_required
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    assignments_count = student.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete student '{student.register_number}'. They have {assignments_count} examination scripts assigned or evaluated."
        )
        return redirect('academics:student_list')

    if request.method == 'POST':
        reg = student.register_number
        student.delete()
        messages.success(request, f"Student '{reg}' deleted successfully.")
        return redirect('academics:student_list')

    return render(request, 'academics/student_confirm_delete.html', {'student': student})


@admin_required
def student_download_template(request):
    """
    Serves a standardized Microsoft Excel (.xlsx) template for bulk student ingestion.
    Includes styled headers and realistic sample records.
    """
    headers = ['Register Number', 'Student Name', 'Department', 'Course', 'Year', 'Semester']
    sample_rows = [
        ['714021104001', 'Aarav Sharma', 'Computer Science and Engineering', 'B.E. Computer Science and Engineering', 3, 5],
        ['714021104002', 'Priya Patel', 'Information Technology', 'B.Tech Information Technology', 2, 3],
        ['714021104003', 'Rohan Iyer', 'Electronics and Communication Engineering', 'B.E. Electronics and Communication', 4, 7],
    ]
    wb = generate_excel_workbook(
        sheet_title="Student Roster",
        headers=headers,
        sample_rows=sample_rows
    )
    return workbook_to_http_response(wb, "devs_student_upload_template.xlsx")


@admin_required
def student_bulk_upload(request):
    """
    Step 1: Upload and pre-validate student records from an Excel or CSV file.
    Renders an interactive preview table. If errors are present, saving is blocked.
    If 100% valid, stores validated rows in the session for explicit admin confirmation.
    """
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = StudentBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as e:
                messages.error(request, f"Error reading file '{uploaded_file.name}': {str(e)}")
                return render(request, 'academics/student_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'academics/student_bulk_upload.html', {'form': form})

            # Normalize headers
            def normalize_header(h):
                if h is None:
                    return ''
                s = str(h).strip().lower().replace('_', ' ').replace('-', ' ')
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

            raw_headers = rows_data[0]
            header_map = {}
            for col_idx, col_name in enumerate(raw_headers):
                norm = normalize_header(col_name)
                if norm in ['register_number', 'student_name', 'department', 'course', 'year', 'semester'] and norm not in header_map:
                    header_map[norm] = col_idx

            required_cols = ['register_number', 'student_name', 'department', 'course', 'year', 'semester']
            missing_cols = [c for c in required_cols if c not in header_map]
            if missing_cols:
                messages.error(
                    request,
                    f"Uploaded file is missing required columns: {', '.join(missing_cols)}. Year and Semester are strictly mandatory."
                )
                return render(request, 'academics/student_bulk_upload.html', {
                    'form': form,
                    'preview_rows': None,
                    'summary': None,
                    'can_confirm': False,
                })

            preview_rows = []
            seen_in_file = set()

            for row_idx, row in enumerate(rows_data[1:], start=2):
                if not row or all(v is None or str(v).strip() == '' for v in row):
                    continue  # skip completely blank rows

                def get_val(col_key):
                    idx = header_map.get(col_key)
                    if idx is not None and idx < len(row) and row[idx] is not None:
                        return str(row[idx]).strip()
                    return ''

                reg_no = get_val('register_number')
                name = get_val('student_name')
                dept = get_val('department')
                course = get_val('course')
                raw_year = get_val('year')
                raw_sem = get_val('semester')

                row_errors = []

                # Register Number validation
                if not reg_no:
                    row_errors.append("Register Number is mandatory.")
                else:
                    reg_upper = reg_no.upper()
                    if reg_upper in seen_in_file:
                        row_errors.append("Duplicate Register Number within this uploaded file.")
                    else:
                        seen_in_file.add(reg_upper)

                    if Student.objects.filter(register_number__iexact=reg_no).exists():
                        row_errors.append(f"Student with Register Number '{reg_no}' already exists in the database.")

                # Student Name validation
                if not name:
                    row_errors.append("Student Name is mandatory.")

                # Department validation
                if not dept:
                    row_errors.append("Department is mandatory.")

                # Course validation
                if not course:
                    row_errors.append("Course is mandatory.")

                # Year validation (Strictly mandatory)
                year_val = None
                if not raw_year:
                    row_errors.append("Year is mandatory and cannot be empty.")
                else:
                    try:
                        year_val = int(float(raw_year))
                        if year_val < 1 or year_val > 5:
                            row_errors.append(f"Year must be between 1 and 5 (got '{raw_year}').")
                    except (ValueError, TypeError):
                        row_errors.append(f"Year must be a valid whole number (got '{raw_year}').")

                # Semester validation (Strictly mandatory)
                sem_val = None
                if not raw_sem:
                    row_errors.append("Semester is mandatory and cannot be empty.")
                else:
                    try:
                        sem_val = int(float(raw_sem))
                        if sem_val < 1 or sem_val > 10:
                            row_errors.append(f"Semester must be between 1 and 10 (got '{raw_sem}').")
                    except (ValueError, TypeError):
                        row_errors.append(f"Semester must be a valid whole number (got '{raw_sem}').")

                is_valid = (len(row_errors) == 0)
                preview_rows.append({
                    'row_num': row_idx,
                    'register_number': reg_no,
                    'student_name': name,
                    'department': dept,
                    'course': course,
                    'year': year_val if year_val is not None else raw_year,
                    'semester': sem_val if sem_val is not None else raw_sem,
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
                request.session['student_preview_data'] = [
                    {
                        'register_number': r['register_number'],
                        'student_name': r['student_name'],
                        'department': r['department'],
                        'course': r['course'],
                        'year': int(r['year']),
                        'semester': int(r['semester']),
                    }
                    for r in preview_rows
                ]
                messages.success(
                    request,
                    f"Spreadsheet validated successfully! All {total_count} records are valid. Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('student_preview_data', None)
                if total_count == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {error_count} of {total_count} rows contain errors. No records were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
                    )
    else:
        request.session.pop('student_preview_data', None)
        form = StudentBulkUploadForm()

    return render(request, 'academics/student_bulk_upload.html', {
        'form': form,
        'preview_rows': preview_rows,
        'summary': summary,
        'can_confirm': can_confirm,
    })


@admin_required
def student_bulk_confirm(request):
    """
    Step 2: Commit verified student records from session to the database.
    Wrapped in an atomic transaction to guarantee zero partial insertions.
    """
    if request.method != 'POST':
        return redirect('academics:student_bulk_upload')

    records = request.session.pop('student_preview_data', None)
    if not records:
        messages.error(
            request,
            "No pending preview data found to confirm, or the verification session expired. Please re-upload your Excel file."
        )
        return redirect('academics:student_bulk_upload')

    try:
        with transaction.atomic():
            students_to_create = [
                Student(
                    register_number=r['register_number'],
                    student_name=r['student_name'],
                    department=r['department'],
                    course=r['course'],
                    year=r['year'],
                    semester=r['semester']
                )
                for r in records
            ]
            Student.objects.bulk_create(students_to_create)

        messages.success(
            request,
            f"Bulk Upload Successful: {len(students_to_create)} student records have been permanently saved to the institutional database."
        )
        return redirect('academics:student_list')
    except Exception as e:
        messages.error(request, f"An unexpected database error occurred during import: {str(e)}")
        return redirect('academics:student_bulk_upload')


# ---------------------
# Examination Management
# ---------------------
@admin_required
def examination_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()

    exams = Examination.objects.annotate(
        total_assignments=Count('script_assignments')
    ).all()

    if query:
        exams = exams.filter(
            Q(examination_name__icontains=query) |
            Q(academic_year__icontains=query) |
            Q(examination_type__icontains=query)
        )
    if status:
        exams = exams.filter(status=status)

    paginator = Paginator(exams, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'academics/examination_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_status': status,
        'total_count': exams.count(),
        'statuses': Examination.Status.choices,
    })


@admin_required
def examination_create(request):
    if request.method == 'POST':
        form = ExaminationForm(request.POST)
        if form.is_valid():
            exam = form.save()
            messages.success(request, f"Examination '{exam.examination_name}' created successfully.")
            return redirect('academics:examination_list')
    else:
        form = ExaminationForm()

    return render(request, 'academics/examination_form.html', {
        'form': form,
        'title': 'Create Examination',
        'is_edit': False,
    })


@admin_required
def examination_edit(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    if request.method == 'POST':
        form = ExaminationForm(request.POST, instance=exam)
        if form.is_valid():
            form.save()
            messages.success(request, f"Examination '{exam.examination_name}' updated successfully.")
            return redirect('academics:examination_list')
    else:
        form = ExaminationForm(instance=exam)

    return render(request, 'academics/examination_form.html', {
        'form': form,
        'exam': exam,
        'title': f'Edit Examination: {exam.examination_name}',
        'is_edit': True,
    })


@admin_required
def examination_delete(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    assignments_count = exam.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete examination '{exam.examination_name}'. There are {assignments_count} scripts assigned to it."
        )
        return redirect('academics:examination_list')

    if request.method == 'POST':
        name = exam.examination_name
        exam.delete()
        messages.success(request, f"Examination '{name}' deleted successfully.")
        return redirect('academics:examination_list')

    return render(request, 'academics/examination_confirm_delete.html', {'exam': exam})


# ---------------------
# Subject Management
# ---------------------
@admin_required
def subject_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()

    subjects = Subject.objects.annotate(
        question_count=Count('questions'),
        assignment_count=Count('script_assignments')
    ).all()

    if query:
        subjects = subjects.filter(
            Q(subject_code__icontains=query) |
            Q(subject_name__icontains=query)
        )
    if dept:
        subjects = subjects.filter(department=dept)

    departments = Subject.objects.values_list('department', flat=True).distinct().order_by('department')

    paginator = Paginator(subjects, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'academics/subject_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'departments': departments,
        'total_count': subjects.count(),
    })


@admin_required
def subject_create(request):
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            subject = form.save()
            messages.success(request, f"Subject '{subject.subject_code} - {subject.subject_name}' created successfully. Now configure its question pattern!")
            return redirect('valuation:question_subject_manage', subject_id=subject.pk)
    else:
        form = SubjectForm()

    return render(request, 'academics/subject_form.html', {
        'form': form,
        'title': 'Add New Subject',
        'is_edit': False,
    })


@admin_required
def subject_edit(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    if request.method == 'POST':
        form = SubjectForm(request.POST, instance=subject)
        if form.is_valid():
            form.save()
            messages.success(request, f"Subject '{subject.subject_code}' updated successfully.")
            return redirect('academics:subject_list')
    else:
        form = SubjectForm(instance=subject)

    return render(request, 'academics/subject_form.html', {
        'form': form,
        'subject': subject,
        'title': f'Edit Subject: {subject.subject_code}',
        'is_edit': True,
    })


@admin_required
def subject_delete(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    assignments_count = subject.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete subject '{subject.subject_code}'. There are {assignments_count} script assignments associated with it."
        )
        return redirect('academics:subject_list')

    if request.method == 'POST':
        code = subject.subject_code
        subject.delete()
        messages.success(request, f"Subject '{code}' deleted successfully.")
        return redirect('academics:subject_list')

    return render(request, 'academics/subject_confirm_delete.html', {'subject': subject})


@admin_required
def subject_download_template(request):
    """
    Serves a standardized Microsoft Excel (.xlsx) template for bulk subject curriculum ingestion.
    Includes packet_number and all mandatory curriculum parameters.
    """
    headers = ['Subject Code', 'Subject Name', 'Department', 'Semester', 'Maximum Total Marks', 'Packet Number']
    sample_rows = [
        ['CS301', 'Database Management Systems', 'Computer Science and Engineering', 5, 100, 101],
        ['CS302', 'Operating Systems', 'Computer Science and Engineering', 5, 100, 102],
        ['IT303', 'Cloud Computing & Virtualization', 'Information Technology', 5, 100, 103],
    ]
    wb = generate_excel_workbook(
        sheet_title="Subject Curriculum",
        headers=headers,
        sample_rows=sample_rows
    )
    return workbook_to_http_response(wb, "devs_subject_upload_template.xlsx")


@admin_required
def subject_bulk_upload(request):
    """
    Step 1: Upload and pre-validate subject curriculum records from an Excel or CSV file.
    Validates packet_number and curriculum limits. Renders preview table.
    """
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = SubjectBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as e:
                messages.error(request, f"Error reading file '{uploaded_file.name}': {str(e)}")
                return render(request, 'academics/subject_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'academics/subject_bulk_upload.html', {'form': form})

            def normalize_header(h):
                if h is None:
                    return ''
                s = str(h).strip().lower().replace('_', ' ').replace('-', ' ')
                if any(x in s for x in ['subject code', 'code', 'sub code']):
                    return 'subject_code'
                if any(x in s for x in ['subject name', 'name', 'title']):
                    return 'subject_name'
                if any(x in s for x in ['dept', 'department', 'branch']):
                    return 'department'
                if any(x in s for x in ['sem', 'semester']):
                    return 'semester'
                if any(x in s for x in ['max marks', 'maximum marks', 'total marks', 'max total', 'maximum total marks']):
                    return 'maximum_total_marks'
                if any(x in s for x in ['packet', 'packet number', 'packet no']):
                    return 'packet_number'
                return s

            raw_headers = rows_data[0]
            header_map = {}
            for col_idx, col_name in enumerate(raw_headers):
                norm = normalize_header(col_name)
                if norm in ['subject_code', 'subject_name', 'department', 'semester', 'maximum_total_marks', 'packet_number'] and norm not in header_map:
                    header_map[norm] = col_idx

            required_cols = ['subject_code', 'subject_name', 'department', 'semester', 'maximum_total_marks', 'packet_number']
            missing_cols = [c for c in required_cols if c not in header_map]
            if missing_cols:
                messages.error(
                    request,
                    f"Uploaded file is missing required columns: {', '.join(missing_cols)}. Packet Number is strictly mandatory."
                )
                return render(request, 'academics/subject_bulk_upload.html', {
                    'form': form,
                    'preview_rows': None,
                    'summary': None,
                    'can_confirm': False,
                })

            preview_rows = []
            seen_codes = set()

            for row_idx, row in enumerate(rows_data[1:], start=2):
                if not row or all(v is None or str(v).strip() == '' for v in row):
                    continue

                def get_val(col_key):
                    idx = header_map.get(col_key)
                    if idx is not None and idx < len(row) and row[idx] is not None:
                        return str(row[idx]).strip()
                    return ''

                code = get_val('subject_code')
                name = get_val('subject_name')
                dept = get_val('department')
                raw_sem = get_val('semester')
                raw_max = get_val('maximum_total_marks')
                raw_packet = get_val('packet_number')

                row_errors = []

                # Subject Code validation
                if not code:
                    row_errors.append("Subject Code is mandatory.")
                else:
                    code_upper = code.upper()
                    if code_upper in seen_codes:
                        row_errors.append("Duplicate Subject Code within this uploaded file.")
                    else:
                        seen_codes.add(code_upper)

                    if Subject.objects.filter(subject_code__iexact=code).exists():
                        row_errors.append(f"Subject with code '{code}' already exists in the database.")

                # Subject Name validation
                if not name:
                    row_errors.append("Subject Name is mandatory.")

                # Department validation
                if not dept:
                    row_errors.append("Department is mandatory.")

                # Semester validation
                sem_val = None
                if not raw_sem:
                    row_errors.append("Semester is mandatory.")
                else:
                    try:
                        sem_val = int(float(raw_sem))
                        if sem_val < 1 or sem_val > 10:
                            row_errors.append(f"Semester must be between 1 and 10 (got '{raw_sem}').")
                    except (ValueError, TypeError):
                        row_errors.append(f"Semester must be a valid whole number (got '{raw_sem}').")

                # Maximum Total Marks validation
                max_val = None
                if not raw_max:
                    row_errors.append("Maximum Total Marks is mandatory.")
                else:
                    try:
                        max_val = Decimal(str(raw_max))
                        if max_val <= 0:
                            row_errors.append(f"Maximum Total Marks must be greater than 0 (got '{raw_max}').")
                    except (InvalidOperation, ValueError, TypeError):
                        row_errors.append(f"Maximum Total Marks must be a valid number (got '{raw_max}').")

                # Packet Number validation (Mandatory Integer >= 1)
                packet_val = None
                if not raw_packet:
                    row_errors.append("Packet Number is mandatory and cannot be empty.")
                else:
                    try:
                        packet_val = int(float(raw_packet))
                        if packet_val < 1:
                            row_errors.append(f"Packet Number must be a positive integer >= 1 (got '{raw_packet}').")
                    except (ValueError, TypeError):
                        row_errors.append(f"Packet Number must be a valid positive integer (got '{raw_packet}').")

                is_valid = (len(row_errors) == 0)
                preview_rows.append({
                    'row_num': row_idx,
                    'subject_code': code.upper() if code else '',
                    'subject_name': name,
                    'department': dept,
                    'semester': sem_val if sem_val is not None else raw_sem,
                    'maximum_total_marks': str(max_val) if max_val is not None else raw_max,
                    'packet_number': packet_val if packet_val is not None else raw_packet,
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
                request.session['subject_preview_data'] = [
                    {
                        'subject_code': r['subject_code'],
                        'subject_name': r['subject_name'],
                        'department': r['department'],
                        'semester': int(r['semester']),
                        'maximum_total_marks': str(r['maximum_total_marks']),
                        'packet_number': int(r['packet_number']),
                    }
                    for r in preview_rows
                ]
                messages.success(
                    request,
                    f"Spreadsheet validated successfully! All {total_count} subject records are valid. Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('subject_preview_data', None)
                if total_count == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {error_count} of {total_count} rows contain errors. No subjects were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
                    )
    else:
        request.session.pop('subject_preview_data', None)
        form = SubjectBulkUploadForm()

    return render(request, 'academics/subject_bulk_upload.html', {
        'form': form,
        'preview_rows': preview_rows,
        'summary': summary,
        'can_confirm': can_confirm,
    })


@admin_required
def subject_bulk_confirm(request):
    """
    Step 2: Commit verified subject records from session to the database.
    Wrapped in an atomic transaction to guarantee zero partial insertions.
    """
    if request.method != 'POST':
        return redirect('academics:subject_bulk_upload')

    records = request.session.pop('subject_preview_data', None)
    if not records:
        messages.error(
            request,
            "No pending preview data found to confirm, or the verification session expired. Please re-upload your Excel file."
        )
        return redirect('academics:subject_bulk_upload')

    try:
        with transaction.atomic():
            subjects_to_create = [
                Subject(
                    subject_code=r['subject_code'],
                    subject_name=r['subject_name'],
                    department=r['department'],
                    semester=r['semester'],
                    maximum_total_marks=Decimal(r['maximum_total_marks']),
                    packet_number=r['packet_number']
                )
                for r in records
            ]
            Subject.objects.bulk_create(subjects_to_create)

        messages.success(
            request,
            f"Bulk Upload Successful: {len(subjects_to_create)} subject curriculum record(s) have been permanently saved to the institutional database."
        )
        return redirect('academics:subject_list')
    except Exception as e:
        messages.error(request, f"An unexpected database error occurred during import: {str(e)}")
        return redirect('academics:subject_bulk_upload')

