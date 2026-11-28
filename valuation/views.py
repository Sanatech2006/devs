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
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from academics.models import Examination, Student, Subject
from accounts.decorators import admin_required, examiner_required
from accounts.models import User
from .forms import (
    BatchQuestionGenerateForm,
    BulkScriptUploadForm,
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


@admin_required
def assignment_upload_pdf(request, pk):
    assignment = get_object_or_404(
        ScriptAssignment.objects.select_related('student', 'subject', 'examination'),
        pk=pk
    )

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
            messages.success(
                request,
                f"Successfully uploaded scanned answer script for {assignment.student.register_number} ({assignment.student.student_name})."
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

    assignments = ScriptAssignment.objects.filter(examiner=examiner).select_related(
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

                    if action == 'save_draft':
                        assignment.evaluation_status = ScriptAssignment.Status.IN_PROGRESS
                        assignment.save()

                        EvaluationAuditLog.objects.create(
                            script_assignment=assignment,
                            performed_by=request.user,
                            action=EvaluationAuditLog.Action.DRAFT_SAVED,
                            remarks=f"Draft saved. Current Grand Total: {grand_total}"
                        )
                        messages.success(request, f"Draft saved successfully at {timezone.now().strftime('%H:%M:%S')}. Current Grand Total: {grand_total}")
                        return redirect('valuation:marks_entry', assignment_id=assignment.id)

                    elif action == 'submit_final':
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
                        return redirect('valuation:marks_view', assignment_id=assignment.id)

            except Exception as e:
                messages.error(request, f"An error occurred while saving marks: {str(e)}")
        else:
            messages.error(request, "Please correct the highlighted errors in the marks entry form.")

    # Calculate current display totals
    current_lot = sum(existing_marks.get(q.id, Decimal('0')) for q in lot_questions)
    current_mot = sum(existing_marks.get(q.id, Decimal('0')) for q in mot_questions)
    current_hot = sum(existing_marks.get(q.id, Decimal('0')) for q in hot_questions)
    current_grand = current_lot + current_mot + current_hot

    return render(request, 'valuation/marks_entry.html', {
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
    })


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
