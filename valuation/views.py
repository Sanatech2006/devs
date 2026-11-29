from decimal import Decimal, InvalidOperation
import io
import os
import re
import zipfile
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from academics.excel_utils import generate_excel_workbook, read_spreadsheet_rows, workbook_to_http_response
from academics.models import Examination, Student, Subject
from accounts.decorators import admin_required, examiner_required
from accounts.models import User
from .forms import (
    BatchQuestionGenerateForm,
    BulkScriptUploadForm,
    QuestionBulkUploadForm,
    QuestionForm,
    ReopenEvaluationForm,
    ScriptAssignmentForm,
    SingleScriptUploadForm,
)
from .models import EvaluationAuditLog, EvaluationSummary, Question, ScriptAssignment, StudentMark


# ==============================================================================
# QUESTION PATTERN CONFIGURATION (ADMIN)
# ==============================================================================

@admin_required
def question_hub(request):
    subjects = Subject.objects.annotate(
        total_questions=Count('questions'),
        lot_count=Count('questions', filter=Q(questions__category='LOT')),
        mot_count=Count('questions', filter=Q(questions__category='MOT')),
        hot_count=Count('questions', filter=Q(questions__category='HOT')),
        total_configured_marks=Sum('questions__maximum_marks')
    ).order_by('subject_code')

    return render(request, 'valuation/question_hub.html', {
        'subjects': subjects,
    })


@admin_required
def question_subject_manage(request, subject_id):
    subject = get_object_or_404(Subject, pk=subject_id)
    questions = subject.questions.all().order_by('display_order', 'id')

    lot_questions = [q for q in questions if q.category == Question.Category.LOT]
    mot_questions = [q for q in questions if q.category == Question.Category.MOT]
    hot_questions = [q for q in questions if q.category == Question.Category.HOT]

    lot_marks = sum(q.maximum_marks for q in lot_questions)
    mot_marks = sum(q.maximum_marks for q in mot_questions)
    hot_marks = sum(q.maximum_marks for q in hot_questions)
    total_configured_marks = lot_marks + mot_marks + hot_marks

    # Check if any assignment has already recorded marks for this subject
    has_active_evaluations = StudentMark.objects.filter(question__subject=subject).exists()

    return render(request, 'valuation/question_subject_manage.html', {
        'subject': subject,
        'questions': questions,
        'lot_questions': lot_questions,
        'mot_questions': mot_questions,
        'hot_questions': hot_questions,
        'lot_marks': lot_marks,
        'mot_marks': mot_marks,
        'hot_marks': hot_marks,
        'total_configured_marks': total_configured_marks,
        'has_active_evaluations': has_active_evaluations,
    })


@admin_required
def question_add(request, subject_id):
    subject = get_object_or_404(Subject, pk=subject_id)

    # Next display order
    last_order = subject.questions.order_by('-display_order').values_list('display_order', flat=True).first() or 0
    initial_order = last_order + 1

    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.subject = subject
            try:
                question.save()
                messages.success(request, f"Question '{question.question_number}' added successfully to {subject.subject_code}.")
                return redirect('valuation:question_subject_manage', subject_id=subject.pk)
            except IntegrityError:
                form.add_error('question_number', f"Question '{question.question_number}' already exists for subject {subject.subject_code}.")
    else:
        form = QuestionForm(initial={'display_order': initial_order})

    return render(request, 'valuation/question_form.html', {
        'form': form,
        'subject': subject,
        'title': f'Add Question to {subject.subject_code}',
        'is_edit': False,
    })


@admin_required
def question_batch_generate(request, subject_id):
    subject = get_object_or_404(Subject, pk=subject_id)

    if request.method == 'POST':
        form = BatchQuestionGenerateForm(request.POST)
        if form.is_valid():
            category = form.cleaned_data['category']
            prefix = form.cleaned_data['prefix'].strip()
            start = form.cleaned_data['start_number']
            end = form.cleaned_data['end_number']
            max_marks = form.cleaned_data['maximum_marks_each']
            is_compulsory = form.cleaned_data['is_compulsory']

            # Get starting display order
            last_order = subject.questions.order_by('-display_order').values_list('display_order', flat=True).first() or 0

            created_count = 0
            skipped = []

            for i in range(start, end + 1):
                q_num = f"{prefix}{i}" if prefix else str(i)
                last_order += 1
                try:
                    Question.objects.create(
                        subject=subject,
                        question_number=q_num,
                        category=category,
                        maximum_marks=max_marks,
                        display_order=last_order,
                        is_compulsory=is_compulsory
                    )
                    created_count += 1
                except IntegrityError:
                    skipped.append(q_num)

            msg = f"Generated {created_count} questions for category {category}."
            if skipped:
                msg += f" Skipped existing questions: {', '.join(skipped)}."
            messages.success(request, msg)
            return redirect('valuation:question_subject_manage', subject_id=subject.pk)
    else:
        form = BatchQuestionGenerateForm()

    return render(request, 'valuation/question_batch_generate.html', {
        'form': form,
        'subject': subject,
    })


@admin_required
def question_edit(request, pk):
    question = get_object_or_404(Question.objects.select_related('subject'), pk=pk)
    subject = question.subject

    if request.method == 'POST':
        form = QuestionForm(request.POST, instance=question)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, f"Question '{question.question_number}' updated successfully.")
                return redirect('valuation:question_subject_manage', subject_id=subject.pk)
            except IntegrityError:
                form.add_error('question_number', f"Question '{question.question_number}' already exists in this subject.")
    else:
        form = QuestionForm(instance=question)

    return render(request, 'valuation/question_form.html', {
        'form': form,
        'subject': subject,
        'question': question,
        'title': f'Edit Question: {question.question_number}',
        'is_edit': True,
    })


@admin_required
def question_delete(request, pk):
    question = get_object_or_404(Question.objects.select_related('subject'), pk=pk)
    subject = question.subject

    # Check if marks entered
    marks_count = question.student_marks.count()
    if marks_count > 0:
        messages.error(
            request,
            f"Cannot delete question '{question.question_number}'. It has {marks_count} student marks recorded."
        )
        return redirect('valuation:question_subject_manage', subject_id=subject.pk)

    if request.method == 'POST':
        q_num = question.question_number
        question.delete()
        messages.success(request, f"Question '{q_num}' deleted successfully.")
        return redirect('valuation:question_subject_manage', subject_id=subject.pk)

    return render(request, 'valuation/question_confirm_delete.html', {
        'question': question,
        'subject': subject,
    })


@admin_required
def question_download_template(request):
    """
    Serves a standardized Microsoft Excel (.xlsx) template for bulk question pattern ingestion.
    Includes exact columns: Subject Code, Question, Max Marks, Category.
    """
    headers = ['Subject Code', 'Question', 'Max Marks', 'Category']
    sample_rows = [
        ['CS301', 'Q1', 2.0, 'LOT'],
        ['CS301', 'Q2', 2.0, 'LOT'],
        ['CS301', 'Q3', 5.0, 'MOT'],
        ['CS301', 'Q4', 10.0, 'HOT'],
        ['CS302', 'Q1', 2.0, 'LOT'],
        ['CS302', 'Q2', 5.0, 'MOT'],
        ['CS302', 'Q3', 10.0, 'HOT'],
    ]
    wb = generate_excel_workbook(
        sheet_title="Question Patterns",
        headers=headers,
        sample_rows=sample_rows
    )
    return workbook_to_http_response(wb, "devs_question_pattern_template.xlsx")


@admin_required
def question_bulk_upload(request):
    """
    Step 1: Upload and pre-validate Question Pattern records from an Excel or CSV file.
    Validates columns: Subject Code, Question, Max Marks, Category (LOT/MOT/HOT).
    Renders an interactive preview table. If errors are present, saving is blocked.
    If 100% valid, stores validated rows in the session for explicit admin confirmation.
    """
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = QuestionBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as e:
                messages.error(request, f"Error reading file '{uploaded_file.name}': {str(e)}")
                return render(request, 'valuation/question_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'valuation/question_bulk_upload.html', {'form': form})

            # Normalize headers
            def normalize_header(h):
                if h is None:
                    return ''
                s = str(h).strip().lower().replace('_', ' ').replace('-', ' ')
                if any(x in s for x in ['subject code', 'code', 'sub code', 'course code']):
                    return 'subject_code'
                if any(x in s for x in ['question', 'question number', 'qno', 'q_no', 'q no']):
                    return 'question'
                if any(x in s for x in ['max marks', 'maximum marks', 'marks', 'max_marks', 'maximum_marks']):
                    return 'max_marks'
                if any(x in s for x in ['category', 'cat', 'bloom', 'blooms']):
                    return 'category'
                return s

            raw_headers = rows_data[0]
            header_map = {}
            for col_idx, col_name in enumerate(raw_headers):
                norm = normalize_header(col_name)
                if norm in ['subject_code', 'question', 'max_marks', 'category'] and norm not in header_map:
                    header_map[norm] = col_idx

            required_cols = ['subject_code', 'question', 'max_marks', 'category']
            missing_cols = [c for c in required_cols if c not in header_map]
            if missing_cols:
                friendly_names = {
                    'subject_code': 'Subject Code',
                    'question': 'Question',
                    'max_marks': 'Max Marks',
                    'category': 'Category'
                }
                missing_str = ', '.join([friendly_names.get(c, c) for c in missing_cols])
                messages.error(
                    request,
                    f"Uploaded file is missing required columns: {missing_str}. All 4 columns (Subject Code, Question, Max Marks, Category) are strictly mandatory."
                )
                return render(request, 'valuation/question_bulk_upload.html', {
                    'form': form,
                    'preview_rows': None,
                    'summary': None,
                    'can_confirm': False,
                })

            preview_rows = []
            seen_in_file = set()

            # Pre-fetch existing subjects into dictionary for fast lookup
            existing_subjects = {s.subject_code.upper(): s for s in Subject.objects.all()}
            # Pre-fetch existing questions for quick collision check
            existing_questions = set(
                Question.objects.values_list('subject__subject_code', 'question_number')
            )
            existing_questions_set = {
                (sub_code.upper(), q_num.strip().upper())
                for sub_code, q_num in existing_questions
            }

            for row_idx, row in enumerate(rows_data[1:], start=2):
                if not row or all(v is None or str(v).strip() == '' for v in row):
                    continue

                def get_val(col_key):
                    idx = header_map.get(col_key)
                    if idx is not None and idx < len(row) and row[idx] is not None:
                        return str(row[idx]).strip()
                    return ''

                raw_subject_code = get_val('subject_code')
                raw_question = get_val('question')
                raw_max_marks = get_val('max_marks')
                raw_category = get_val('category')

                row_errors = []
                subject_obj = None

                # 1. Subject Code validation
                if not raw_subject_code:
                    row_errors.append("Subject Code is mandatory.")
                else:
                    sub_key = raw_subject_code.upper()
                    subject_obj = existing_subjects.get(sub_key)
                    if not subject_obj:
                        row_errors.append(f"Subject with code '{raw_subject_code}' does not exist in the database.")

                # 2. Question validation
                if not raw_question:
                    row_errors.append("Question is mandatory.")
                else:
                    if len(raw_question) > 20:
                        row_errors.append(f"Question '{raw_question}' exceeds maximum length of 20 characters.")

                    if raw_subject_code:
                        file_pair = (raw_subject_code.upper(), raw_question.upper())
                        if file_pair in seen_in_file:
                            row_errors.append(f"Duplicate question '{raw_question}' for subject '{raw_subject_code}' within this uploaded file.")
                        else:
                            seen_in_file.add(file_pair)

                        if subject_obj and (subject_obj.subject_code.upper(), raw_question.upper()) in existing_questions_set:
                            row_errors.append(f"Question '{raw_question}' already exists in database for subject '{subject_obj.subject_code}'.")

                # 3. Max Marks validation
                max_marks_val = None
                if not raw_max_marks:
                    row_errors.append("Max Marks is mandatory.")
                else:
                    try:
                        max_marks_val = Decimal(str(raw_max_marks))
                        if max_marks_val < Decimal('0.5'):
                            row_errors.append(f"Max Marks must be at least 0.5 (got '{raw_max_marks}').")
                    except (InvalidOperation, ValueError, TypeError):
                        row_errors.append(f"Max Marks must be a valid number (got '{raw_max_marks}').")

                # 4. Category validation (must accept only LOT, MOT, or HOT - case-insensitive)
                cat_val = None
                if not raw_category:
                    row_errors.append("Category is mandatory.")
                else:
                    cat_upper = raw_category.strip().upper()
                    if cat_upper not in ['LOT', 'MOT', 'HOT']:
                        row_errors.append(f"Category must be LOT, MOT, or HOT (got '{raw_category}').")
                    else:
                        cat_val = cat_upper

                is_valid = (len(row_errors) == 0)
                preview_rows.append({
                    'row_num': row_idx,
                    'subject_code': subject_obj.subject_code if subject_obj else raw_subject_code.upper(),
                    'subject_name': subject_obj.subject_name if subject_obj else None,
                    'question': raw_question,
                    'max_marks': str(max_marks_val) if max_marks_val is not None else raw_max_marks,
                    'category': cat_val if cat_val else raw_category,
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
                request.session['question_preview_data'] = [
                    {
                        'subject_code': r['subject_code'],
                        'question': r['question'],
                        'max_marks': str(r['max_marks']),
                        'category': r['category'],
                    }
                    for r in preview_rows
                ]
                messages.success(
                    request,
                    f"Spreadsheet validated successfully! All {total_count} question records are valid. Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('question_preview_data', None)
                if total_count == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {error_count} of {total_count} rows contain errors. No questions were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
                    )
    else:
        request.session.pop('question_preview_data', None)
        form = QuestionBulkUploadForm()

    return render(request, 'valuation/question_bulk_upload.html', {
        'form': form,
        'preview_rows': preview_rows,
        'summary': summary,
        'can_confirm': can_confirm,
    })


@admin_required
def question_bulk_confirm(request):
    """
    Step 2: Commit verified question pattern records from session to the database.
    Wrapped in an atomic transaction to guarantee zero partial insertions.
    """
    if request.method != 'POST':
        return redirect('valuation:question_bulk_upload')

    records = request.session.pop('question_preview_data', None)
    if not records:
        messages.error(
            request,
            "No pending preview data found to confirm, or the verification session expired. Please re-upload your Excel file."
        )
        return redirect('valuation:question_bulk_upload')

    try:
        with transaction.atomic():
            subjects_by_code = {
                s.subject_code.upper(): s
                for s in Subject.objects.filter(
                    subject_code__in=[r['subject_code'] for r in records]
                )
            }

            subject_order_map = {}
            questions_to_create = []

            for r in records:
                sub = subjects_by_code[r['subject_code'].upper()]
                if sub.id not in subject_order_map:
                    last_order = sub.questions.order_by('-display_order').values_list('display_order', flat=True).first() or 0
                    subject_order_map[sub.id] = last_order
                subject_order_map[sub.id] += 1

                questions_to_create.append(Question(
                    subject=sub,
                    question_number=r['question'],
                    category=r['category'],
                    maximum_marks=Decimal(r['max_marks']),
                    display_order=subject_order_map[sub.id],
                    is_compulsory=True
                ))

            Question.objects.bulk_create(questions_to_create)

        messages.success(
            request,
            f"Bulk Upload Successful: {len(questions_to_create)} question pattern record(s) have been permanently saved across {len(subject_order_map)} subject(s)."
        )
        return redirect('valuation:question_hub')
    except Exception as e:
        messages.error(request, f"An unexpected database error occurred during import: {str(e)}")
        return redirect('valuation:question_bulk_upload')


# ==============================================================================
# SCRIPT ASSIGNMENT MANAGEMENT (ADMIN)
# ==============================================================================

@admin_required
def assignment_list(request):
    exam_id = request.GET.get('exam', '').strip()
    subject_id = request.GET.get('subject', '').strip()
    examiner_id = request.GET.get('examiner', '').strip()
    status = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    assignments = ScriptAssignment.objects.select_related(
        'examination', 'subject', 'student', 'examiner', 'examiner__staff_profile', 'summary'
    ).all()

    if exam_id:
        assignments = assignments.filter(examination_id=exam_id)
    if subject_id:
        assignments = assignments.filter(subject_id=subject_id)
    if examiner_id:
        assignments = assignments.filter(examiner_id=examiner_id)
    if status:
        assignments = assignments.filter(evaluation_status=status)
    if query:
        assignments = assignments.filter(
            Q(student__register_number__icontains=query) |
            Q(student__student_name__icontains=query) |
            Q(examiner__staff_profile__staff_name__icontains=query) |
            Q(subject__subject_code__icontains=query)
        )

    examinations = Examination.objects.all()
    subjects = Subject.objects.all()
    examiners = User.objects.filter(role=User.Role.EXAMINER).select_related('staff_profile')

    paginator = Paginator(assignments, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'valuation/assignment_list.html', {
        'page_obj': page_obj,
        'examinations': examinations,
        'subjects': subjects,
        'examiners': examiners,
        'selected_exam': exam_id,
        'selected_subject': subject_id,
        'selected_examiner': examiner_id,
        'selected_status': status,
        'query': query,
        'total_count': assignments.count(),
        'statuses': ScriptAssignment.Status.choices,
    })


@admin_required
def assignment_create(request):
    if request.method == 'POST':
        form = ScriptAssignmentForm(request.POST)
        if form.is_valid():
            exam = form.cleaned_data['examination']
            subject = form.cleaned_data['subject']
            examiner = form.cleaned_data['examiner']
            students = form.cleaned_data['students']

            assigned_count = 0
            already_assigned = []

            for student in students:
                # Check for existing assignment
                exists = ScriptAssignment.objects.filter(
                    examination=exam,
                    subject=subject,
                    student=student
                ).exists()

                if exists:
                    already_assigned.append(student.register_number)
                else:
                    ScriptAssignment.objects.create(
                        examination=exam,
                        subject=subject,
                        student=student,
                        examiner=examiner,
                        assigned_by=request.user,
                        evaluation_status=ScriptAssignment.Status.PENDING
                    )
                    assigned_count += 1

            if assigned_count > 0:
                messages.success(
                    request,
                    f"Successfully assigned {assigned_count} answer scripts to {examiner.staff_profile.staff_name if hasattr(examiner, 'staff_profile') else examiner.username}."
                )
            if already_assigned:
                messages.warning(
                    request,
                    f"Skipped {len(already_assigned)} students already assigned for {subject.subject_code} in this exam: {', '.join(already_assigned[:5])}{'...' if len(already_assigned) > 5 else ''}."
                )

            return redirect('valuation:assignment_list')
    else:
        form = ScriptAssignmentForm()

    # Pre-fetch students with department / semester info for the template
    all_students = Student.objects.all().order_by('department', 'register_number')

    return render(request, 'valuation/assignment_form.html', {
        'form': form,
        'students': all_students,
    })


@admin_required
def assignment_delete(request, pk):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related('student', 'subject', 'examination'),
        pk=pk
    )

    if assignment.evaluation_status == ScriptAssignment.Status.SUBMITTED:
        messages.error(request, "Cannot delete an evaluation that has already been submitted.")
        return redirect('valuation:assignment_list')

    if request.method == 'POST':
        reg = assignment.student.register_number
        sub = assignment.subject.subject_code
        assignment.delete()
        messages.success(request, f"Assignment for student {reg} ({sub}) removed.")
        return redirect('valuation:assignment_list')

    return render(request, 'valuation/assignment_confirm_delete.html', {
        'assignment': assignment,
    })


def extract_pdf_pages_to_images(pdf_path, register_number):
    """
    Automatically rasterize pages of an uploaded answer script PDF into high-res
    150 DPI JPEG images so the booklet swiper can display the student's exact pages.
    """
    try:
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
        from django.conf import settings
        out_dir = os.path.join(settings.MEDIA_ROOT, 'scanned_scripts', str(register_number).strip().upper())
        os.makedirs(out_dir, exist_ok=True)
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        for i in range(page_count):
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=150)
            target_file = os.path.join(out_dir, f"page_{i+1}.jpg")
            pix.save(target_file)
        doc.close()
        return page_count
    except Exception as e:
        print(f"Notice: Page extraction skipped ({e})")
        return 0


@admin_required
def assignment_upload_pdf(request, pk):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related('student', 'subject', 'examination'),
        pk=pk
    )

    if assignment.evaluation_status == ScriptAssignment.Status.SUBMITTED:
        messages.error(
            request,
            f"Cannot upload or replace scanned script for student '{assignment.student.register_number}'. The evaluation has already been submitted and locked. Reopen the evaluation first if script replacement is authorized."
        )
        return redirect('valuation:assignment_list')

    if request.method == 'POST':
        pdf_file = request.FILES.get('answer_script_pdf')
        if not pdf_file:
            messages.error(request, "Please select a valid PDF file to upload.")
        elif not pdf_file.name.lower().endswith('.pdf'):
            messages.error(request, "Only PDF documents (.pdf) are allowed.")
        elif pdf_file.size > 50 * 1024 * 1024:
            messages.error(request, "Uploaded file exceeds the maximum 50MB limit.")
        else:
            assignment.answer_script_pdf.save(pdf_file.name, pdf_file, save=True)
            page_count = extract_pdf_pages_to_images(assignment.answer_script_pdf.path, assignment.student.register_number)
            page_msg = f" with {page_count} page(s) ready for swiper evaluation" if page_count > 0 else ""
            messages.success(
                request,
                f"Successfully uploaded scanned answer script for {assignment.student.register_number} ({assignment.student.student_name}){page_msg}."
            )
    return redirect('valuation:assignment_list')


@admin_required
def bulk_upload_scripts(request):
    upload_results = None

    if request.method == 'POST':
        form = BulkScriptUploadForm(request.POST, request.FILES)
        if form.is_valid():
            exam = form.cleaned_data['examination']
            subject = form.cleaned_data['subject']
            examiner = form.cleaned_data.get('examiner')
            zip_archive = request.FILES.get('zip_archive')
            pdf_files = request.FILES.getlist('pdf_files')

            files_to_process = []

            # 1. Process ZIP archive if uploaded
            if zip_archive:
                try:
                    with zipfile.ZipFile(zip_archive, 'r') as zf:
                        for zip_info in zf.infolist():
                            if zip_info.is_dir():
                                continue
                            filename = os.path.basename(zip_info.filename)
                            if not filename.lower().endswith('.pdf') or filename.startswith('.'):
                                continue
                            file_bytes = zf.read(zip_info.filename)
                            files_to_process.append((filename, ContentFile(file_bytes, name=filename)))
                except zipfile.BadZipFile:
                    messages.error(request, "The uploaded archive is not a valid ZIP file.")
                    return render(request, 'valuation/script_bulk_upload.html', {'form': form})

            # 2. Process individual multi-uploaded PDFs
            for f in pdf_files:
                if f and f.name.lower().endswith('.pdf'):
                    files_to_process.append((f.name, f))

            if not files_to_process:
                messages.warning(request, "No valid PDF files were found to process.")
                return render(request, 'valuation/script_bulk_upload.html', {'form': form})

            all_students = list(Student.objects.all())
            students_by_reg = {s.register_number.strip().upper(): s for s in all_students}

            existing_assignments = {
                a.student.register_number.strip().upper(): a
                for a in ScriptAssignment.objects.filter(examination=exam, subject=subject).select_related('student')
            }

            matched_success = []
            unmatched_files = []
            skipped_no_examiner = []

            for filename, file_obj in files_to_process:
                name_without_ext = os.path.splitext(filename)[0].upper()

                matched_student = None
                if name_without_ext in students_by_reg:
                    matched_student = students_by_reg[name_without_ext]
                else:
                    for reg, s in students_by_reg.items():
                        if reg in name_without_ext:
                            matched_student = s
                            break

                if not matched_student:
                    unmatched_files.append({
                        'filename': filename,
                        'reason': 'Could not match filename to any registered student register number.'
                    })
                    continue

                reg_key = matched_student.register_number.strip().upper()

                if reg_key in existing_assignments:
                    assignment = existing_assignments[reg_key]
                    assignment.answer_script_pdf.save(filename, file_obj, save=True)
                    extract_pdf_pages_to_images(assignment.answer_script_pdf.path, matched_student.register_number)
                    matched_success.append({
                        'student': matched_student,
                        'filename': filename,
                        'action': 'Updated existing assignment script'
                    })
                elif examiner:
                    new_assignment = ScriptAssignment.objects.create(
                        examination=exam,
                        subject=subject,
                        student=matched_student,
                        examiner=examiner,
                        assigned_by=request.user,
                        evaluation_status=ScriptAssignment.Status.PENDING
                    )
                    new_assignment.answer_script_pdf.save(filename, file_obj, save=True)
                    extract_pdf_pages_to_images(new_assignment.answer_script_pdf.path, matched_student.register_number)
                    existing_assignments[reg_key] = new_assignment
                    matched_success.append({
                        'student': matched_student,
                        'filename': filename,
                        'action': f"Created assignment for {examiner.staff_profile.staff_name if hasattr(examiner, 'staff_profile') else examiner.username}"
                    })
                else:
                    skipped_no_examiner.append({
                        'student': matched_student,
                        'filename': filename,
                        'reason': 'No existing assignment found and no faculty examiner was selected to assign.'
                    })

            upload_results = {
                'total_processed': len(files_to_process),
                'success_count': len(matched_success),
                'unmatched_count': len(unmatched_files),
                'skipped_count': len(skipped_no_examiner),
                'matched_success': matched_success,
                'unmatched_files': unmatched_files,
                'skipped_no_examiner': skipped_no_examiner,
            }

            if matched_success:
                messages.success(
                    request,
                    f"Successfully processed {len(matched_success)} answer script(s) for {subject.subject_code}."
                )
            if unmatched_files or skipped_no_examiner:
                messages.warning(
                    request,
                    f"Notice: {len(unmatched_files) + len(skipped_no_examiner)} file(s) could not be linked. Review the details below."
                )

    else:
        form = BulkScriptUploadForm()

    return render(request, 'valuation/script_bulk_upload.html', {
        'form': form,
        'results': upload_results,
    })


# ==============================================================================
# EXAMINER WORKFLOW & MARKS ENTRY
# ==============================================================================

@examiner_required
def examiner_dashboard(request):
    examiner = request.user

    # Examiners only see answer scripts that have actually been uploaded (PDF attached)
    # and explicitly assigned to them. Scripts without uploaded booklets or unassigned records are excluded.
    assignments = ScriptAssignment.objects.filter(
        examiner=examiner
    ).exclude(
        Q(answer_script_pdf__isnull=True) | Q(answer_script_pdf='')
    ).select_related(
        'examination', 'subject', 'student', 'summary'
    )

    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    total_assigned = assignments.count()
    pending_count = assignments.filter(evaluation_status=ScriptAssignment.Status.PENDING).count()
    in_progress_count = assignments.filter(evaluation_status=ScriptAssignment.Status.IN_PROGRESS).count()
    submitted_count = assignments.filter(evaluation_status=ScriptAssignment.Status.SUBMITTED).count()

    filtered_assignments = assignments
    if status_filter:
        filtered_assignments = filtered_assignments.filter(evaluation_status=status_filter)
    if query:
        filtered_assignments = filtered_assignments.filter(
            Q(student__register_number__icontains=query) |
            Q(student__student_name__icontains=query) |
            Q(subject__subject_code__icontains=query) |
            Q(subject__subject_name__icontains=query)
        )

    paginator = Paginator(filtered_assignments, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'valuation/examiner_dashboard.html', {
        'page_obj': page_obj,
        'total_assigned': total_assigned,
        'pending_count': pending_count,
        'in_progress_count': in_progress_count,
        'submitted_count': submitted_count,
        'selected_status': status_filter,
        'query': query,
    })


@examiner_required
def marks_entry(request, assignment_id):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related(
            'examination', 'subject', 'student', 'examiner', 'summary'
        ),
        pk=assignment_id
    )

    # STRICT ACCESS CONTROL: Examiner can only evaluate their own assigned scripts!
    if not request.user.is_admin and assignment.examiner != request.user:
        raise PermissionDenied("You are not authorized to evaluate this answer script.")

    # If already submitted and locked, redirect to read-only view
    if assignment.is_locked:
        messages.info(request, "This evaluation has been finalized and submitted. Displaying in read-only mode.")
        return redirect('valuation:marks_view', assignment_id=assignment.id)

    # Guard: Scanned answer script PDF must be uploaded before valuation begins
    if not assignment.answer_script_pdf:
        messages.warning(
            request,
            f"No scanned answer script has been uploaded yet for student {assignment.student.register_number}. Valuation cannot begin until the physical booklet is uploaded."
        )
        return redirect('valuation:examiner_dashboard')

    subject = assignment.subject
    questions = subject.questions.all().order_by('display_order', 'id')

    if not questions.exists():
        messages.error(
            request,
            f"No questions have been configured for subject {subject.subject_code}. Please contact the administrator."
        )
        return redirect('valuation:examiner_dashboard')

    # Load existing saved marks
    existing_marks = {
        m.question_id: m.marks_obtained
        for m in assignment.marks.all()
    }

    # Group questions by category
    lot_questions = [q for q in questions if q.category == Question.Category.LOT]
    mot_questions = [q for q in questions if q.category == Question.Category.MOT]
    hot_questions = [q for q in questions if q.category == Question.Category.HOT]

    errors = {}

    if request.method == 'POST':
        action = request.POST.get('action')  # 'save_draft' or 'submit_final'
        entered_marks = {}
        has_validation_error = False

        # Parse and validate each question input
        for question in questions:
            field_name = f"marks_{question.id}"
            raw_value = request.POST.get(field_name, '').strip()

            if raw_value == '':
                # If compulsory and final submission, require a mark
                if action == 'submit_final' and question.is_compulsory:
                    errors[question.id] = f"Question {question.question_number} is compulsory."
                    has_validation_error = True
                continue

            try:
                val = Decimal(raw_value)
                if val < Decimal('0'):
                    errors[question.id] = "Marks cannot be negative."
                    has_validation_error = True
                elif val > question.maximum_marks:
                    errors[question.id] = f"Marks cannot exceed {question.maximum_marks}."
                    has_validation_error = True
                else:
                    entered_marks[question.id] = val
            except (InvalidOperation, ValueError):
                errors[question.id] = "Please enter a valid numeric mark."
                has_validation_error = True

        if not has_validation_error:
            try:
                with transaction.atomic():
                    # 1. Save / Update StudentMark records
                    for question in questions:
                        val = entered_marks.get(question.id)
                        if val is not None:
                            StudentMark.objects.update_or_create(
                                script_assignment=assignment,
                                question=question,
                                defaults={'marks_obtained': val}
                            )
                        elif action == 'save_draft':
                            # If cleared during draft, remove existing mark if any
                            StudentMark.objects.filter(
                                script_assignment=assignment,
                                question=question
                            ).delete()

                    # 2. Server-side totals calculation
                    lot_total = Decimal('0.00')
                    mot_total = Decimal('0.00')
                    hot_total = Decimal('0.00')

                    all_saved_marks = assignment.marks.select_related('question').all()
                    for mark in all_saved_marks:
                        cat = mark.question.category
                        if cat == Question.Category.LOT:
                            lot_total += mark.marks_obtained
                        elif cat == Question.Category.MOT:
                            mot_total += mark.marks_obtained
                        elif cat == Question.Category.HOT:
                            hot_total += mark.marks_obtained

                    grand_total = lot_total + mot_total + hot_total

                    is_minimal = (request.POST.get('mode') in ['minimal', 'standalone'] or request.GET.get('mode') in ['minimal', 'standalone'] or 'minimal' in request.path)

                    if action == 'save_draft':
                        assignment.evaluation_status = ScriptAssignment.Status.IN_PROGRESS
                        assignment.save()

                        EvaluationAuditLog.objects.create(
                            script_assignment=assignment,
                            performed_by=request.user,
                            action=EvaluationAuditLog.Action.DRAFT_SAVED,
                            remarks=f"Draft saved. Current Grand Total: {grand_total}"
                        )

                        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                            return JsonResponse({
                                'success': True,
                                'message': f"Draft saved successfully at {timezone.now().strftime('%H:%M:%S')}.",
                                'grand_total': str(grand_total),
                                'lot_total': str(lot_total),
                                'mot_total': str(mot_total),
                                'hot_total': str(hot_total),
                                'saved_at': timezone.now().strftime('%H:%M:%S'),
                            })

                        messages.success(request, f"Draft saved successfully at {timezone.now().strftime('%H:%M:%S')}. Current Grand Total: {grand_total}")
                        if is_minimal:
                            redirect_url = reverse('valuation:marks_entry_minimal', kwargs={'assignment_id': assignment.id})
                        else:
                            redirect_url = reverse('valuation:marks_entry', kwargs={'assignment_id': assignment.id})
                        return redirect(redirect_url)

                    elif action == 'submit_final':
                        # Academic rule: Grand total cannot exceed subject maximum total marks
                        if grand_total > subject.maximum_total_marks:
                            msg = f"Calculated Grand Total ({grand_total}) exceeds the subject's maximum configured marks ({subject.maximum_total_marks}). Please adjust entered marks before submitting."
                            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                                return JsonResponse({'success': False, 'message': msg}, status=400)
                            messages.error(request, msg)
                            if is_minimal:
                                redirect_url = reverse('valuation:marks_entry_minimal', kwargs={'assignment_id': assignment.id})
                            else:
                                redirect_url = reverse('valuation:marks_entry', kwargs={'assignment_id': assignment.id})
                            return redirect(redirect_url)

                        # Final submission
                        now = timezone.now()
                        assignment.evaluation_status = ScriptAssignment.Status.SUBMITTED
                        assignment.submitted_at = now
                        assignment.save()

                        EvaluationSummary.objects.update_or_create(
                            script_assignment=assignment,
                            defaults={
                                'lot_total': lot_total,
                                'mot_total': mot_total,
                                'hot_total': hot_total,
                                'grand_total': grand_total,
                                'submitted_at': now,
                            }
                        )

                        EvaluationAuditLog.objects.create(
                            script_assignment=assignment,
                            performed_by=request.user,
                            action=EvaluationAuditLog.Action.SUBMITTED,
                            remarks=f"Final evaluation submitted. LOT: {lot_total}, MOT: {mot_total}, HOT: {hot_total}, Grand Total: {grand_total}"
                        )

                        messages.success(
                            request,
                            f"Evaluation for student {assignment.student.register_number} successfully submitted! Grand Total: {grand_total}. Marks are now locked."
                        )
                        redirect_url = reverse('valuation:marks_view', kwargs={'assignment_id': assignment.id})
                        return redirect(redirect_url)

            except Exception as e:
                if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'message': str(e)}, status=500)
                messages.error(request, f"An error occurred while saving marks: {str(e)}")
        else:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': "Please correct the highlighted errors.",
                    'errors': {str(k): str(v) for k, v in errors.items()}
                }, status=400)
            messages.error(request, "Please correct the highlighted errors in the marks entry form.")

    # Calculate current display totals
    current_lot = sum(existing_marks.get(q.id, Decimal('0')) for q in lot_questions)
    current_mot = sum(existing_marks.get(q.id, Decimal('0')) for q in mot_questions)
    current_hot = sum(existing_marks.get(q.id, Decimal('0')) for q in hot_questions)
    current_grand = current_lot + current_mot + current_hot

    # Detect available pages for this student
    student_reg = assignment.student.register_number.strip().upper()
    from django.conf import settings
    scanned_dir = os.path.join(settings.MEDIA_ROOT, 'scanned_scripts', student_reg)
    available_pages = []
    if os.path.exists(scanned_dir):
        for f in sorted(os.listdir(scanned_dir)):
            if f.startswith('page_') and f.endswith('.jpg'):
                try:
                    num = int(f.replace('page_', '').replace('.jpg', ''))
                    available_pages.append(num)
                except ValueError:
                    pass
    if not available_pages and assignment.answer_script_pdf:
        try:
            if os.path.exists(assignment.answer_script_pdf.path):
                cnt = extract_pdf_pages_to_images(assignment.answer_script_pdf.path, student_reg)
                if cnt > 0:
                    available_pages = list(range(1, cnt + 1))
        except Exception:
            pass
    if not available_pages:
        available_pages = []
    else:
        available_pages = sorted(list(set(available_pages)))

    is_minimal_view = (request.GET.get('mode') in ['minimal', 'standalone'] or 'minimal' in request.path)
    template_name = 'valuation/marks_entry_minimal.html' if is_minimal_view else 'valuation/marks_entry.html'

    return render(request, template_name, {
        'assignment': assignment,
        'subject': subject,
        'student': assignment.student,
        'examination': assignment.examination,
        'lot_questions': lot_questions,
        'mot_questions': mot_questions,
        'hot_questions': hot_questions,
        'existing_marks': existing_marks,
        'errors': errors,
        'current_lot': current_lot,
        'current_mot': current_mot,
        'current_hot': current_hot,
        'current_grand': current_grand,
        'is_locked': False,
        'is_minimal': is_minimal_view,
        'available_pages': available_pages,
        'total_pages': len(available_pages),
    })


@examiner_required
def marks_entry_minimal(request, assignment_id):
    """
    Dedicated view for 'Open PDF in New Tab' displaying ONLY:
    1. The answer-script PDF viewer (clearly readable, uncompressed, full quality)
    2. The question-wise marks input boxes positioned on the right
    All other website elements (sidebar, navigation bar, header, student cards, etc.) are excluded.
    """
    request.GET = request.GET.copy()
    request.GET['mode'] = 'minimal'
    return marks_entry(request, assignment_id)


@examiner_required
def marks_view(request, assignment_id):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related(
            'examination', 'subject', 'student', 'examiner', 'summary'
        ),
        pk=assignment_id
    )

    # Permission check: Examiner can view only their own, Admin can view any
    if not request.user.is_admin and assignment.examiner != request.user:
        raise PermissionDenied("You are not authorized to view this evaluation.")

    subject = assignment.subject
    questions = subject.questions.all().order_by('display_order', 'id')

    marks_dict = {
        m.question_id: m.marks_obtained
        for m in assignment.marks.all()
    }

    lot_questions = [q for q in questions if q.category == Question.Category.LOT]
    mot_questions = [q for q in questions if q.category == Question.Category.MOT]
    hot_questions = [q for q in questions if q.category == Question.Category.HOT]

    summary = getattr(assignment, 'summary', None)
    audit_logs = assignment.audit_logs.select_related('performed_by').all()

    return render(request, 'valuation/marks_view.html', {
        'assignment': assignment,
        'subject': subject,
        'student': assignment.student,
        'examination': assignment.examination,
        'lot_questions': lot_questions,
        'mot_questions': mot_questions,
        'hot_questions': hot_questions,
        'marks_dict': marks_dict,
        'summary': summary,
        'audit_logs': audit_logs,
        'is_locked': assignment.is_locked,
    })


# ==============================================================================
# EVALUATION MONITORING & REOPENING (ADMIN)
# ==============================================================================

@admin_required
def monitoring_list(request):
    exam_id = request.GET.get('exam', '').strip()
    subject_id = request.GET.get('subject', '').strip()
    examiner_id = request.GET.get('examiner', '').strip()
    status = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    assignments = ScriptAssignment.objects.select_related(
        'examination', 'subject', 'student', 'examiner', 'examiner__staff_profile', 'summary'
    ).all()

    if exam_id:
        assignments = assignments.filter(examination_id=exam_id)
    if subject_id:
        assignments = assignments.filter(subject_id=subject_id)
    if examiner_id:
        assignments = assignments.filter(examiner_id=examiner_id)
    if status:
        assignments = assignments.filter(evaluation_status=status)
    if query:
        assignments = assignments.filter(
            Q(student__register_number__icontains=query) |
            Q(student__student_name__icontains=query) |
            Q(subject__subject_code__icontains=query) |
            Q(examiner__staff_profile__staff_name__icontains=query)
        )

    examinations = Examination.objects.all()
    subjects = Subject.objects.all()
    examiners = User.objects.filter(role=User.Role.EXAMINER).select_related('staff_profile')

    total_count = assignments.count()
    submitted_count = assignments.filter(evaluation_status=ScriptAssignment.Status.SUBMITTED).count()
    in_progress_count = assignments.filter(evaluation_status=ScriptAssignment.Status.IN_PROGRESS).count()
    pending_count = assignments.filter(evaluation_status=ScriptAssignment.Status.PENDING).count()

    paginator = Paginator(assignments, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'valuation/monitoring_list.html', {
        'page_obj': page_obj,
        'examinations': examinations,
        'subjects': subjects,
        'examiners': examiners,
        'selected_exam': exam_id,
        'selected_subject': subject_id,
        'selected_examiner': examiner_id,
        'selected_status': status,
        'query': query,
        'total_count': total_count,
        'submitted_count': submitted_count,
        'in_progress_count': in_progress_count,
        'pending_count': pending_count,
        'statuses': ScriptAssignment.Status.choices,
    })


@admin_required
def evaluation_reopen(request, assignment_id):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related(
            'examination', 'subject', 'student', 'examiner', 'summary'
        ),
        pk=assignment_id
    )

    if assignment.evaluation_status != ScriptAssignment.Status.SUBMITTED:
        messages.warning(request, "Only evaluations in 'SUBMITTED' status can be reopened.")
        return redirect('valuation:monitoring_list')

    if request.method == 'POST':
        form = ReopenEvaluationForm(request.POST)
        if form.is_valid():
            remarks = form.cleaned_data['remarks']
            with transaction.atomic():
                # Reopen evaluation
                assignment.evaluation_status = ScriptAssignment.Status.IN_PROGRESS
                assignment.submitted_at = None
                assignment.save()

                # Audit log
                EvaluationAuditLog.objects.create(
                    script_assignment=assignment,
                    performed_by=request.user,
                    action=EvaluationAuditLog.Action.REOPENED,
                    remarks=remarks
                )

            messages.success(
                request,
                f"Evaluation for student '{assignment.student.register_number}' has been reopened. Assigned examiner '{assignment.examiner.username}' can now edit the marks."
            )
            return redirect('valuation:monitoring_list')
    else:
        form = ReopenEvaluationForm()

    return render(request, 'valuation/evaluation_reopen.html', {
        'assignment': assignment,
        'form': form,
    })
