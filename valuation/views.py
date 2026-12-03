from decimal import Decimal
import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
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
)
from .models import EvaluationAuditLog, Question, ScriptAssignment, StudentMark
from .services.grading import (
    MarksExceedSubjectMaxError,
    get_available_script_pages,
    parse_and_validate_marks,
    save_marks_evaluation,
)
from .services.question_import import commit_question_import, validate_question_spreadsheet
from .services.script_ingestion import (
    MAX_PDF_SIZE_BYTES,
    extract_pdf_pages_to_images,
    extract_pdfs_from_zip,
    is_valid_pdf_upload,
    process_bulk_script_uploads,
)

logger = logging.getLogger(__name__)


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
        total_configured_marks=Sum('questions__maximum_marks'),
    ).order_by('subject_code')

    return render(request, 'valuation/question_hub.html', {
        'subjects': subjects,
    })


@admin_required
def question_subject_manage(request, subject_id):
    subject = get_object_or_404(Subject, pk=subject_id)
    questions = list(subject.questions.all().order_by('display_order', 'id'))

    lot_questions = [q for q in questions if q.category == Question.Category.LOT]
    mot_questions = [q for q in questions if q.category == Question.Category.MOT]
    hot_questions = [q for q in questions if q.category == Question.Category.HOT]

    lot_marks = sum(q.maximum_marks for q in lot_questions)
    mot_marks = sum(q.maximum_marks for q in mot_questions)
    hot_marks = sum(q.maximum_marks for q in hot_questions)
    total_configured_marks = lot_marks + mot_marks + hot_marks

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

            last_order = subject.questions.order_by('-display_order').values_list('display_order', flat=True).first() or 0
            existing_nums = set(subject.questions.values_list('question_number', flat=True))

            to_create = []
            skipped = []
            for i in range(start, end + 1):
                q_num = f"{prefix}{i}" if prefix else str(i)
                if q_num in existing_nums:
                    skipped.append(q_num)
                    continue
                last_order += 1
                to_create.append(
                    Question(
                        subject=subject,
                        question_number=q_num,
                        category=category,
                        maximum_marks=max_marks,
                        display_order=last_order,
                        is_compulsory=is_compulsory,
                    )
                )

            if to_create:
                Question.objects.bulk_create(to_create)

            msg = f"Generated {len(to_create)} questions for category {category}."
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
    """Serves a standardized Microsoft Excel (.xlsx) template with the default 28-question pattern."""
    from .services.default_pattern import get_default_question_specs

    headers = ['Subject Code', 'Question', 'Max Marks', 'Category']
    subject_id = request.GET.get('subject', '').strip()
    subject = Subject.objects.filter(pk=subject_id).first() if subject_id.isdigit() else None

    if subject and subject.questions.exists():
        sample_rows = [
            [subject.subject_code, q.question_number, float(q.maximum_marks), q.category]
            for q in subject.questions.order_by('display_order', 'id')
        ]
    else:
        target_code = subject.subject_code if subject else (
            Subject.objects.order_by('subject_code').values_list('subject_code', flat=True).first() or 'COURSE_CODE'
        )
        sample_rows = [
            [target_code, q_num, float(max_marks), category]
            for q_num, category, max_marks, _ in get_default_question_specs()
        ]

    wb = generate_excel_workbook(
        sheet_title="Question Patterns",
        headers=headers,
        sample_rows=sample_rows,
    )
    filename = (
        f"devs_question_pattern_{subject.subject_code.lower()}.xlsx"
        if subject else "devs_question_pattern_template.xlsx"
    )
    return workbook_to_http_response(wb, filename)


@admin_required
def question_bulk_upload(request):
    """Step 1: Upload and pre-validate Question Pattern records from an Excel or CSV file."""
    preview_rows = None
    summary = None
    can_confirm = False

    if request.method == 'POST':
        form = QuestionBulkUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']
            try:
                rows_data = read_spreadsheet_rows(uploaded_file)
            except Exception as exc:
                logger.warning("Failed reading question spreadsheet '%s': %s", uploaded_file.name, exc)
                messages.error(request, f"Error reading file '{uploaded_file.name}'. Please upload a valid Excel or CSV file.")
                return render(request, 'valuation/question_bulk_upload.html', {'form': form})

            if not rows_data or len(rows_data) < 2:
                messages.error(request, "The uploaded file is empty or missing a header row with data rows.")
                return render(request, 'valuation/question_bulk_upload.html', {'form': form})

            preview_rows, summary, can_confirm, missing_cols = validate_question_spreadsheet(rows_data)
            if missing_cols:
                friendly_names = {
                    'subject_code': 'Subject Code',
                    'question': 'Question',
                    'max_marks': 'Max Marks',
                    'category': 'Category',
                }
                missing_str = ', '.join(friendly_names.get(c, c) for c in missing_cols)
                messages.error(
                    request,
                    f"Uploaded file is missing required columns: {missing_str}. "
                    "All 4 columns (Subject Code, Question, Max Marks, Category) are strictly mandatory."
                )
                return render(request, 'valuation/question_bulk_upload.html', {
                    'form': form,
                    'preview_rows': None,
                    'summary': None,
                    'can_confirm': False,
                })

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
                    f"Spreadsheet validated successfully! All {summary['total_count']} question records are valid. "
                    "Please review the preview table and click 'Confirm & Import to Database' below."
                )
            else:
                request.session.pop('question_preview_data', None)
                if summary['total_count'] == 0:
                    messages.warning(request, "No data rows were found in the uploaded file.")
                else:
                    messages.error(
                        request,
                        f"Validation Failed: {summary['error_count']} of {summary['total_count']} rows contain errors. "
                        "No questions were saved. Please review the highlighted errors below, correct your spreadsheet, and upload again."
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
    """Step 2: Commit verified question pattern records from session to the database atomically."""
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
        created_count, subject_count = commit_question_import(records)
        messages.success(
            request,
            f"Bulk Upload Successful: {created_count} question pattern record(s) have been permanently saved across {subject_count} subject(s)."
        )
        return redirect('valuation:question_hub')
    except Exception:
        logger.exception("Unexpected error during question bulk import")
        messages.error(request, "An unexpected database error occurred during import. No questions were saved.")
        return redirect('valuation:question_bulk_upload')


# ==============================================================================
# SCRIPT ASSIGNMENT MANAGEMENT (ADMIN)
# ==============================================================================

def _filter_assignments(request):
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

    return assignments, {
        'exam_id': exam_id,
        'subject_id': subject_id,
        'examiner_id': examiner_id,
        'status': status,
        'query': query,
    }


@admin_required
def assignment_list(request):
    assignments, filters = _filter_assignments(request)
    paginator = Paginator(assignments, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'valuation/assignment_list.html', {
        'page_obj': page_obj,
        'examinations': Examination.objects.all(),
        'subjects': Subject.objects.all(),
        'examiners': User.objects.filter(role=User.Role.EXAMINER).select_related('staff_profile'),
        'selected_exam': filters['exam_id'],
        'selected_subject': filters['subject_id'],
        'selected_examiner': filters['examiner_id'],
        'selected_status': filters['status'],
        'query': filters['query'],
        'total_count': page_obj.paginator.count,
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
            students = list(form.cleaned_data['students'])

            existing_student_ids = set(
                ScriptAssignment.objects.filter(
                    examination=exam,
                    subject=subject,
                    student__in=students,
                ).values_list('student_id', flat=True)
            )

            to_create = []
            already_assigned = []
            for student in students:
                if student.id in existing_student_ids:
                    already_assigned.append(student.register_number)
                else:
                    to_create.append(
                        ScriptAssignment(
                            examination=exam,
                            subject=subject,
                            student=student,
                            examiner=examiner,
                            assigned_by=request.user,
                            evaluation_status=ScriptAssignment.Status.PENDING,
                        )
                    )

            if to_create:
                ScriptAssignment.objects.bulk_create(to_create)
                examiner_name = examiner.staff_profile.staff_name if hasattr(examiner, 'staff_profile') else examiner.username
                messages.success(
                    request,
                    f"Successfully assigned {len(to_create)} answer scripts to {examiner_name}."
                )
            if already_assigned:
                preview = ', '.join(already_assigned[:5])
                ellipsis = '...' if len(already_assigned) > 5 else ''
                messages.warning(
                    request,
                    f"Skipped {len(already_assigned)} students already assigned for {subject.subject_code} in this exam: {preview}{ellipsis}."
                )

            return redirect('valuation:assignment_list')
    else:
        form = ScriptAssignmentForm()

    all_students = Student.objects.all().order_by('department', 'register_number')

    return render(request, 'valuation/assignment_form.html', {
        'form': form,
        'students': all_students,
    })


@admin_required
def assignment_delete(request, pk):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related('student', 'subject', 'examination'),
        pk=pk,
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


@admin_required
def assignment_upload_pdf(request, pk):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related('student', 'subject', 'examination'),
        pk=pk,
    )

    if assignment.evaluation_status == ScriptAssignment.Status.SUBMITTED:
        messages.error(
            request,
            f"Cannot upload or replace scanned script for student '{assignment.student.register_number}'. "
            "The evaluation has already been submitted and locked. Reopen the evaluation first if script replacement is authorized."
        )
        return redirect('valuation:assignment_list')

    if request.method == 'POST':
        pdf_file = request.FILES.get('answer_script_pdf')
        if not pdf_file:
            messages.error(request, "Please select a valid PDF file to upload.")
        elif not pdf_file.name.lower().endswith('.pdf'):
            messages.error(request, "Only PDF documents (.pdf) are allowed.")
        elif pdf_file.size > MAX_PDF_SIZE_BYTES:
            messages.error(request, "Uploaded file exceeds the maximum 50MB limit.")
        elif not is_valid_pdf_upload(pdf_file):
            messages.error(request, "The uploaded file is not a valid PDF document.")
        else:
            assignment.answer_script_pdf.save(pdf_file.name, pdf_file, save=True)
            page_count = extract_pdf_pages_to_images(assignment.answer_script_pdf.path, assignment.student.register_number)
            page_msg = f" with {page_count} page(s) ready for swiper evaluation" if page_count > 0 else ""
            messages.success(
                request,
                f"Successfully uploaded scanned answer script for {assignment.student.register_number} "
                f"({assignment.student.student_name}){page_msg}."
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

            if zip_archive:
                try:
                    files_to_process.extend(extract_pdfs_from_zip(zip_archive))
                except ValueError as exc:
                    messages.error(request, str(exc))
                    return render(request, 'valuation/script_bulk_upload.html', {'form': form})

            for f in pdf_files:
                if f and is_valid_pdf_upload(f):
                    files_to_process.append((f.name, f))

            if not files_to_process:
                messages.warning(request, "No valid PDF files were found to process.")
                return render(request, 'valuation/script_bulk_upload.html', {'form': form})

            upload_results = process_bulk_script_uploads(
                exam=exam,
                subject=subject,
                examiner=examiner,
                uploaded_by=request.user,
                files_to_process=files_to_process,
            )

            if upload_results['matched_success']:
                messages.success(
                    request,
                    f"Successfully processed {upload_results['success_count']} answer script(s) for {subject.subject_code}."
                )
            if upload_results['unmatched_files'] or upload_results['skipped_no_examiner']:
                total_unlinked = upload_results['unmatched_count'] + upload_results['skipped_count']
                messages.warning(
                    request,
                    f"Notice: {total_unlinked} file(s) could not be linked. Review the details below."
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

    assignments = ScriptAssignment.objects.filter(
        examiner=examiner
    ).exclude(
        Q(answer_script_pdf__isnull=True) | Q(answer_script_pdf='')
    ).select_related(
        'examination', 'subject', 'student', 'summary'
    )

    counts = assignments.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(evaluation_status=ScriptAssignment.Status.PENDING)),
        in_progress=Count('id', filter=Q(evaluation_status=ScriptAssignment.Status.IN_PROGRESS)),
        submitted=Count('id', filter=Q(evaluation_status=ScriptAssignment.Status.SUBMITTED)),
    )

    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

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
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'valuation/examiner_dashboard.html', {
        'page_obj': page_obj,
        'total_assigned': counts['total'] or 0,
        'pending_count': counts['pending'] or 0,
        'in_progress_count': counts['in_progress'] or 0,
        'submitted_count': counts['submitted'] or 0,
        'selected_status': status_filter,
        'query': query,
    })


@examiner_required
def marks_entry(request, assignment_id):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related(
            'examination', 'subject', 'student', 'examiner', 'summary'
        ),
        pk=assignment_id,
    )

    if not request.user.is_admin and assignment.examiner != request.user:
        raise PermissionDenied("You are not authorized to evaluate this answer script.")

    if assignment.is_locked:
        messages.info(request, "This evaluation has been finalized and submitted. Displaying in read-only mode.")
        return redirect('valuation:marks_view', assignment_id=assignment.id)

    if not assignment.answer_script_pdf:
        messages.warning(
            request,
            f"No scanned answer script has been uploaded yet for student {assignment.student.register_number}. "
            "Valuation cannot begin until the physical booklet is uploaded."
        )
        return redirect('valuation:examiner_dashboard')

    subject = assignment.subject
    questions = list(subject.questions.all().order_by('display_order', 'id'))

    if not questions:
        messages.error(
            request,
            f"No questions have been configured for subject {subject.subject_code}. Please contact the administrator."
        )
        return redirect('valuation:examiner_dashboard')

    existing_marks = {
        m.question_id: m.marks_obtained
        for m in assignment.marks.all()
    }

    lot_questions = [q for q in questions if q.category == Question.Category.LOT]
    mot_questions = [q for q in questions if q.category == Question.Category.MOT]
    hot_questions = [q for q in questions if q.category == Question.Category.HOT]

    errors = {}
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'
    is_minimal_view = (
        request.POST.get('mode') in ('minimal', 'standalone')
        or request.GET.get('mode') in ('minimal', 'standalone')
        or 'minimal' in request.path
    )

    if request.method == 'POST':
        action = request.POST.get('action', 'save_draft')
        if action not in ('save_draft', 'submit_final'):
            if is_ajax:
                return JsonResponse({'success': False, 'message': 'Invalid evaluation action.'}, status=400)
            messages.error(request, "Invalid evaluation action.")
            return redirect('valuation:marks_entry', assignment_id=assignment.id)

        entered_marks, errors = parse_and_validate_marks(questions, request.POST, action)

        if not errors:
            try:
                result = save_marks_evaluation(
                    assignment=assignment,
                    user=request.user,
                    questions=questions,
                    entered_marks=entered_marks,
                    existing_marks=existing_marks,
                    action=action,
                )

                if action == 'save_draft':
                    saved_str = result['saved_at'].strftime('%H:%M:%S')
                    if is_ajax:
                        return JsonResponse({
                            'success': True,
                            'message': f"Draft saved successfully at {saved_str}.",
                            'grand_total': str(result['grand_total']),
                            'lot_total': str(result['lot_total']),
                            'mot_total': str(result['mot_total']),
                            'hot_total': str(result['hot_total']),
                            'saved_at': saved_str,
                        })

                    messages.success(
                        request,
                        f"Draft saved successfully at {saved_str}. Current Grand Total: {result['grand_total']}"
                    )
                    target_name = 'valuation:marks_entry_minimal' if is_minimal_view else 'valuation:marks_entry'
                    return redirect(reverse(target_name, kwargs={'assignment_id': assignment.id}))

                messages.success(
                    request,
                    f"Evaluation for student {assignment.student.register_number} successfully submitted! "
                    f"Grand Total: {result['grand_total']}. Marks are now locked."
                )
                return redirect(reverse('valuation:marks_view', kwargs={'assignment_id': assignment.id}))

            except MarksExceedSubjectMaxError as exc:
                msg = str(exc)
                if is_ajax:
                    return JsonResponse({'success': False, 'message': msg}, status=400)
                messages.error(request, msg)
                target_name = 'valuation:marks_entry_minimal' if is_minimal_view else 'valuation:marks_entry'
                return redirect(reverse(target_name, kwargs={'assignment_id': assignment.id}))
            except Exception:
                logger.exception("Unexpected error saving marks for assignment %s", assignment.id)
                err_msg = "An unexpected error occurred while saving marks. Please try again."
                if is_ajax:
                    return JsonResponse({'success': False, 'message': err_msg}, status=500)
                messages.error(request, err_msg)
        else:
            existing_marks.update(entered_marks)
            if is_ajax:
                return JsonResponse({
                    'success': False,
                    'message': "Please correct the highlighted errors.",
                    'errors': {str(k): str(v) for k, v in errors.items()},
                }, status=400)
            messages.error(request, "Please correct the highlighted errors in the marks entry form.")

    current_lot = sum(existing_marks.get(q.id, Decimal('0')) for q in lot_questions)
    current_mot = sum(existing_marks.get(q.id, Decimal('0')) for q in mot_questions)
    current_hot = sum(existing_marks.get(q.id, Decimal('0')) for q in hot_questions)
    current_grand = current_lot + current_mot + current_hot

    available_pages = get_available_script_pages(assignment)
    template_name = 'valuation/marks_entry_minimal.html' if is_minimal_view else 'valuation/marks_entry.html'

    return render(request, template_name, {
        'assignment': assignment,
        'subject': subject,
        'student': assignment.student,
        'examination': assignment.examination,
        'lot_questions': lot_questions,
        'mot_questions': mot_questions,
        'hot_questions': hot_questions,
        'lot_max': sum(q.maximum_marks for q in lot_questions),
        'mot_max': sum(q.maximum_marks for q in mot_questions),
        'hot_max': sum(q.maximum_marks for q in hot_questions),
        'total_questions': len(questions),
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
    """Dedicated distraction-free split view for 'Open PDF in New Tab'."""
    request.GET = request.GET.copy()
    request.GET['mode'] = 'minimal'
    return marks_entry(request, assignment_id)


@examiner_required
def marks_view(request, assignment_id):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related(
            'examination', 'subject', 'student', 'examiner', 'summary'
        ),
        pk=assignment_id,
    )

    if not request.user.is_admin and assignment.examiner != request.user:
        raise PermissionDenied("You are not authorized to view this evaluation.")

    subject = assignment.subject
    questions = list(subject.questions.all().order_by('display_order', 'id'))

    marks_dict = {
        m.question_id: m.marks_obtained
        for m in assignment.marks.all()
    }

    lot_questions = [q for q in questions if q.category == Question.Category.LOT]
    mot_questions = [q for q in questions if q.category == Question.Category.MOT]
    hot_questions = [q for q in questions if q.category == Question.Category.HOT]

    summary = getattr(assignment, 'summary', None)
    audit_logs = assignment.audit_logs.select_related('performed_by').all()
    available_pages = get_available_script_pages(assignment)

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
        'available_pages': available_pages,
        'total_pages': len(available_pages),
    })


# ==============================================================================
# EVALUATION MONITORING & REOPENING (ADMIN)
# ==============================================================================

@admin_required
def monitoring_list(request):
    assignments, filters = _filter_assignments(request)

    counts = assignments.aggregate(
        total=Count('id'),
        submitted=Count('id', filter=Q(evaluation_status=ScriptAssignment.Status.SUBMITTED)),
        in_progress=Count('id', filter=Q(evaluation_status=ScriptAssignment.Status.IN_PROGRESS)),
        pending=Count('id', filter=Q(evaluation_status=ScriptAssignment.Status.PENDING)),
    )

    paginator = Paginator(assignments, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'valuation/monitoring_list.html', {
        'page_obj': page_obj,
        'examinations': Examination.objects.all(),
        'subjects': Subject.objects.all(),
        'examiners': User.objects.filter(role=User.Role.EXAMINER).select_related('staff_profile'),
        'selected_exam': filters['exam_id'],
        'selected_subject': filters['subject_id'],
        'selected_examiner': filters['examiner_id'],
        'selected_status': filters['status'],
        'query': filters['query'],
        'total_count': counts['total'] or 0,
        'submitted_count': counts['submitted'] or 0,
        'in_progress_count': counts['in_progress'] or 0,
        'pending_count': counts['pending'] or 0,
        'statuses': ScriptAssignment.Status.choices,
    })


@admin_required
def evaluation_reopen(request, assignment_id):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related(
            'examination', 'subject', 'student', 'examiner', 'summary'
        ),
        pk=assignment_id,
    )

    if assignment.evaluation_status != ScriptAssignment.Status.SUBMITTED:
        messages.warning(request, "Only evaluations in 'SUBMITTED' status can be reopened.")
        return redirect('valuation:monitoring_list')

    if request.method == 'POST':
        form = ReopenEvaluationForm(request.POST)
        if form.is_valid():
            remarks = form.cleaned_data['remarks']
            with transaction.atomic():
                assignment.evaluation_status = ScriptAssignment.Status.IN_PROGRESS
                assignment.submitted_at = None
                assignment.save()

                EvaluationAuditLog.objects.create(
                    script_assignment=assignment,
                    performed_by=request.user,
                    action=EvaluationAuditLog.Action.REOPENED,
                    remarks=remarks,
                )

            messages.success(
                request,
                f"Evaluation for student '{assignment.student.register_number}' has been reopened. "
                f"Assigned examiner '{assignment.examiner.username}' can now edit the marks."
            )
            return redirect('valuation:monitoring_list')
    else:
        form = ReopenEvaluationForm()

    return render(request, 'valuation/evaluation_reopen.html', {
        'assignment': assignment,
        'form': form,
    })
