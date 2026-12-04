import logging

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import admin_required
from .excel_utils import generate_excel_workbook, read_spreadsheet_rows, workbook_to_http_response
from .forms import CourseBulkUploadForm, CourseForm, ExaminationForm, StudentBulkUploadForm, StudentForm
from .models import Course, Examination, Student
from .services.bulk_import import (
    commit_course_import,
    commit_student_import,
    validate_course_spreadsheet,
    validate_student_spreadsheet,
)

logger = logging.getLogger(__name__)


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
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'academics/student_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'selected_sem': semester,
        'departments': departments,
        'total_count': page_obj.paginator.count,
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
    """Serves a standardized Microsoft Excel (.xlsx) template for bulk student ingestion."""
    headers = ['Register Number', 'Student Name', 'Department', 'Course', 'Year', 'Semester']
    sample_rows = [
        ['714021104001', 'Student Name 1', 'Computer Science and Engineering', 'B.E. Computer Science and Engineering', 3, 5],
        ['714021104002', 'Student Name 2', 'Information Technology', 'B.Tech Information Technology', 2, 3],
        ['714021104003', 'Student Name 3', 'Electronics and Communication Engineering', 'B.E. Electronics and Communication', 4, 7],
    ]
    wb = generate_excel_workbook(
        sheet_title="Student Roster",
        headers=headers,
        sample_rows=sample_rows,
    )
    return workbook_to_http_response(wb, "devs_student_upload_template.xlsx")


@admin_required
def student_bulk_upload(request):
    """Step 1: Upload and pre-validate student records from an Excel or CSV file."""
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = StudentBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as exc:
                logger.warning("Failed reading student spreadsheet '%s': %s", uploaded_file.name, exc)
                messages.error(request, f"Error reading file '{uploaded_file.name}'. Please upload a valid Excel or CSV file.")
                return render(request, 'academics/student_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'academics/student_bulk_upload.html', {'form': form})

            preview_rows, summary, can_confirm, missing_cols = validate_student_spreadsheet(rows_data)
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
                    f"Spreadsheet validated successfully! All {summary['total_count']} records are valid. "
                    "Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('student_preview_data', None)
                if summary['total_count'] == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {summary['error_count']} of {summary['total_count']} rows contain errors. "
                        "No records were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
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
    """Step 2: Commit verified student records from session to the database atomically."""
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
        created_count = commit_student_import(records)
        messages.success(
            request,
            f"Bulk Upload Successful: {created_count} student records have been permanently saved to the institutional database."
        )
        return redirect('academics:student_list')
    except Exception:
        logger.exception("Unexpected error during student bulk import")
        messages.error(request, "An unexpected database error occurred while importing student records. No records were saved.")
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
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'academics/examination_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_status': status,
        'total_count': page_obj.paginator.count,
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
# Course Management
# ---------------------
@admin_required
def course_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()

    courses = Course.objects.annotate(
        question_count=Count('questions', distinct=True),
        assignment_count=Count('script_assignments', distinct=True),
    ).all()

    if query:
        courses = courses.filter(
            Q(course_code__icontains=query) |
            Q(course_name__icontains=query)
        )
    if dept:
        courses = courses.filter(department=dept)

    departments = (
        Course.objects.exclude(department='')
        .values_list('department', flat=True)
        .distinct()
        .order_by('department')
    )

    paginator = Paginator(courses, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'academics/course_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'departments': departments,
        'total_count': page_obj.paginator.count,
    })


@admin_required
def course_create(request):
    if request.method == 'POST':
        form = CourseForm(request.POST)
        if form.is_valid():
            from valuation.services.default_pattern import apply_default_question_pattern

            course = form.save()
            created_qs = apply_default_question_pattern(course)
            messages.success(
                request,
                f"Course '{course.course_code} - {course.course_name}' created with {created_qs} default questions. "
                "You can customize the pattern anytime via Excel upload."
            )
            return redirect('valuation:question_course_manage', course_id=course.pk)
    else:
        form = CourseForm()

    return render(request, 'academics/course_form.html', {
        'form': form,
        'title': 'Add New Course',
        'is_edit': False,
    })


@admin_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        form = CourseForm(request.POST, instance=course)
        if form.is_valid():
            form.save()
            messages.success(request, f"Course '{course.course_code}' updated successfully.")
            return redirect('academics:course_list')
    else:
        form = CourseForm(instance=course)

    return render(request, 'academics/course_form.html', {
        'form': form,
        'course': course,
        'title': f'Edit Course: {course.course_code}',
        'is_edit': True,
    })


@admin_required
def course_delete(request, pk):
    course = get_object_or_404(Course, pk=pk)
    assignments_count = course.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete course '{course.course_code}'. There are {assignments_count} script assignments associated with it."
        )
        return redirect('academics:course_list')

    if request.method == 'POST':
        code = course.course_code
        course.delete()
        messages.success(request, f"Course '{code}' deleted successfully.")
        return redirect('academics:course_list')

    return render(request, 'academics/course_confirm_delete.html', {'course': course})


@admin_required
def course_download_template(request):
    """Serves a standardized Microsoft Excel (.xlsx) template for bulk course management ingestion."""
    headers = [
        'Packet Number',
        'Course Code',
        'Course Title',
        'Year',
        'Semester',
        'Number of Answer Scripts',
    ]
    sample_rows = [
        [101, 'CS301', 'Database Management Systems', 3, 5, 60],
        [102, 'CS302', 'Operating Systems', 3, 5, 60],
        [103, 'IT303', 'Cloud Computing & Virtualization', 3, 5, 55],
    ]
    wb = generate_excel_workbook(
        sheet_title="Course Management",
        headers=headers,
        sample_rows=sample_rows,
    )
    return workbook_to_http_response(wb, "devs_course_upload_template.xlsx")


@admin_required
def course_bulk_upload(request):
    """Step 1: Upload and pre-validate course curriculum records from an Excel or CSV file."""
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = CourseBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as exc:
                logger.warning("Failed reading course spreadsheet '%s': %s", uploaded_file.name, exc)
                messages.error(request, f"Error reading file '{uploaded_file.name}'. Please upload a valid Excel or CSV file.")
                return render(request, 'academics/course_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'academics/course_bulk_upload.html', {'form': form})

            preview_rows, summary, can_confirm, missing_cols = validate_course_spreadsheet(rows_data)
            if missing_cols:
                friendly_names = {
                    'packet_number': 'Packet Number',
                    'course_code': 'Course Code',
                    'course_name': 'Course Title',
                    'year': 'Year',
                    'semester': 'Semester',
                    'number_of_answer_scripts': 'Number of Answer Scripts',
                }
                missing_str = ', '.join(friendly_names.get(c, c) for c in missing_cols)
                messages.error(
                    request,
                    f"Uploaded file is missing required columns: {missing_str}. "
                    "Required columns in order: Packet Number, Course Code, Course Title, Year, Semester, Number of Answer Scripts."
                )
                return render(request, 'academics/course_bulk_upload.html', {
                    'form': form,
                    'preview_rows': None,
                    'summary': None,
                    'can_confirm': False,
                })

            if can_confirm:
                request.session['course_preview_data'] = [
                    {
                        'packet_number': int(r['packet_number']),
                        'course_code': r['course_code'],
                        'course_name': r['course_name'],
                        'year': int(r['year']),
                        'semester': int(r['semester']),
                        'number_of_answer_scripts': int(r['number_of_answer_scripts']),
                        'department': r.get('department', ''),
                        'maximum_total_marks': str(r.get('maximum_total_marks', '75.00')),
                    }
                    for r in preview_rows
                ]
                messages.success(
                    request,
                    f"Spreadsheet validated successfully! All {summary['total_count']} course records are valid. "
                    "Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('course_preview_data', None)
                if summary['total_count'] == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {summary['error_count']} of {summary['total_count']} rows contain errors. "
                        "No courses were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
                    )
    else:
        request.session.pop('course_preview_data', None)
        form = CourseBulkUploadForm()

    return render(request, 'academics/course_bulk_upload.html', {
        'form': form,
        'preview_rows': preview_rows,
        'summary': summary,
        'can_confirm': can_confirm,
    })


@admin_required
def course_bulk_confirm(request):
    """Step 2: Commit verified course records from session to the database atomically."""
    if request.method != 'POST':
        return redirect('academics:course_bulk_upload')

    records = request.session.pop('course_preview_data', None)
    if not records:
        messages.error(
            request,
            "No pending preview data found to confirm, or the verification session expired. Please re-upload your Excel file."
        )
        return redirect('academics:course_bulk_upload')

    try:
        created_count = commit_course_import(records)
        messages.success(
            request,
            f"Bulk Upload Successful: {created_count} course management record(s) have been permanently saved to the institutional database."
        )
        return redirect('academics:course_list')
    except Exception:
        logger.exception("Unexpected error during course bulk import")
        messages.error(request, "An unexpected database error occurred while importing course records. No records were saved.")
        return redirect('academics:course_bulk_upload')
