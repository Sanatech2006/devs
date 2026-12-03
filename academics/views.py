import logging

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import admin_required
from .excel_utils import generate_excel_workbook, read_spreadsheet_rows, workbook_to_http_response
from .forms import ExaminationForm, StudentBulkUploadForm, StudentForm, SubjectBulkUploadForm, SubjectForm
from .models import Examination, Student, Subject
from .services.bulk_import import (
    commit_student_import,
    commit_subject_import,
    validate_student_spreadsheet,
    validate_subject_spreadsheet,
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
# Subject Management
# ---------------------
@admin_required
def subject_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()

    subjects = Subject.objects.annotate(
        question_count=Count('questions', distinct=True),
        assignment_count=Count('script_assignments', distinct=True),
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
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'academics/subject_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'departments': departments,
        'total_count': page_obj.paginator.count,
    })


@admin_required
def subject_create(request):
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            from valuation.services.default_pattern import apply_default_question_pattern

            subject = form.save()
            created_qs = apply_default_question_pattern(subject)
            messages.success(
                request,
                f"Subject '{subject.subject_code} - {subject.subject_name}' created with {created_qs} default questions. "
                "You can customize the pattern anytime via Excel upload."
            )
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
    """Serves a standardized Microsoft Excel (.xlsx) template for bulk subject curriculum ingestion."""
    headers = ['Subject Code', 'Subject Name', 'Department', 'Semester', 'Maximum Total Marks', 'Packet Number']
    sample_rows = [
        ['CS301', 'Database Management Systems', 'Computer Science and Engineering', 5, 75, 101],
        ['CS302', 'Operating Systems', 'Computer Science and Engineering', 5, 75, 102],
        ['IT303', 'Cloud Computing & Virtualization', 'Information Technology', 5, 75, 103],
    ]
    wb = generate_excel_workbook(
        sheet_title="Subject Curriculum",
        headers=headers,
        sample_rows=sample_rows,
    )
    return workbook_to_http_response(wb, "devs_subject_upload_template.xlsx")


@admin_required
def subject_bulk_upload(request):
    """Step 1: Upload and pre-validate subject curriculum records from an Excel or CSV file."""
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = SubjectBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as exc:
                logger.warning("Failed reading subject spreadsheet '%s': %s", uploaded_file.name, exc)
                messages.error(request, f"Error reading file '{uploaded_file.name}'. Please upload a valid Excel or CSV file.")
                return render(request, 'academics/subject_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'academics/subject_bulk_upload.html', {'form': form})

            preview_rows, summary, can_confirm, missing_cols = validate_subject_spreadsheet(rows_data)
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
                    f"Spreadsheet validated successfully! All {summary['total_count']} subject records are valid. "
                    "Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('subject_preview_data', None)
                if summary['total_count'] == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {summary['error_count']} of {summary['total_count']} rows contain errors. "
                        "No subjects were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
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
    """Step 2: Commit verified subject records from session to the database atomically."""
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
        created_count = commit_subject_import(records)
        messages.success(
            request,
            f"Bulk Upload Successful: {created_count} subject curriculum record(s) have been permanently saved to the institutional database."
        )
        return redirect('academics:subject_list')
    except Exception:
        logger.exception("Unexpected error during subject bulk import")
        messages.error(request, "An unexpected database error occurred while importing subject records. No records were saved.")
        return redirect('academics:subject_bulk_upload')
