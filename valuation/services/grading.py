from decimal import Decimal, InvalidOperation
import os

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from valuation.models import EvaluationAuditLog, EvaluationSummary, Question, ScriptAssignment, StudentMark
from valuation.services.script_ingestion import extract_pdf_pages_to_images


class MarksExceedSubjectMaxError(ValueError):
    """Raised when calculated Grand Total exceeds Subject.maximum_total_marks."""


def get_available_script_pages(assignment):
    """Discover extracted JPEG page numbers for an assignment, rasterizing on demand if missing."""
    student_reg = assignment.student.register_number.strip().upper()
    scanned_dir = os.path.join(settings.MEDIA_ROOT, 'scanned_scripts', student_reg)
    available_pages = []

    if os.path.exists(scanned_dir):
        for fname in sorted(os.listdir(scanned_dir)):
            if fname.startswith('page_') and fname.endswith('.jpg'):
                try:
                    num = int(fname.replace('page_', '').replace('.jpg', ''))
                    available_pages.append(num)
                except ValueError:
                    continue

    if not available_pages and assignment.answer_script_pdf:
        try:
            if os.path.exists(assignment.answer_script_pdf.path):
                count = extract_pdf_pages_to_images(assignment.answer_script_pdf.path, student_reg)
                if count > 0:
                    available_pages = list(range(1, count + 1))
        except Exception:
            available_pages = []

    return sorted(set(available_pages))


def parse_and_validate_marks(questions, post_data, action):
    """Parse question mark inputs from POST data and return (entered_marks, errors)."""
    entered_marks = {}
    errors = {}

    for question in questions:
        field_name = f"marks_{question.id}"
        raw_value = post_data.get(field_name, '').strip()

        if raw_value == '':
            if action == 'submit_final' and question.is_compulsory:
                errors[question.id] = f"Question {question.question_number} is compulsory."
            continue

        try:
            val = Decimal(raw_value)
            if val < Decimal('0'):
                errors[question.id] = "Marks cannot be negative."
            elif val > question.maximum_marks:
                errors[question.id] = f"Marks cannot exceed {question.maximum_marks}."
            else:
                entered_marks[question.id] = val
        except (InvalidOperation, ValueError):
            errors[question.id] = "Please enter a valid numeric mark."

    return entered_marks, errors


def _calculate_category_totals(questions, entered_marks, existing_marks, action):
    """Compute LOT, MOT, HOT, and Grand totals from effective mark values."""
    lot_total = Decimal('0.00')
    mot_total = Decimal('0.00')
    hot_total = Decimal('0.00')

    for question in questions:
        if question.id in entered_marks:
            val = entered_marks[question.id]
        elif action == 'save_draft':
            val = None
        else:
            val = existing_marks.get(question.id)

        if val is None:
            continue
        if question.category == Question.Category.LOT:
            lot_total += val
        elif question.category == Question.Category.MOT:
            mot_total += val
        elif question.category == Question.Category.HOT:
            hot_total += val

    grand_total = lot_total + mot_total + hot_total
    return lot_total, mot_total, hot_total, grand_total


def save_marks_evaluation(assignment, user, questions, entered_marks, existing_marks, action):
    """
    Persist draft or finalized evaluation marks atomically.
    Validates subject maximum total BEFORE committing any DB writes on final submission.
    """
    lot_total, mot_total, hot_total, grand_total = _calculate_category_totals(
        questions, entered_marks, existing_marks, action
    )

    if action == 'submit_final' and grand_total > assignment.subject.maximum_total_marks:
        raise MarksExceedSubjectMaxError(
            f"Calculated Grand Total ({grand_total}) exceeds the subject's maximum configured marks "
            f"({assignment.subject.maximum_total_marks}). Please adjust entered marks before submitting."
        )

    now = timezone.now()

    with transaction.atomic():
        for question in questions:
            val = entered_marks.get(question.id)
            if val is not None:
                StudentMark.objects.update_or_create(
                    script_assignment=assignment,
                    question=question,
                    defaults={'marks_obtained': val},
                )
            elif action == 'save_draft':
                StudentMark.objects.filter(
                    script_assignment=assignment,
                    question=question,
                ).delete()

        if action == 'save_draft':
            assignment.evaluation_status = ScriptAssignment.Status.IN_PROGRESS
            assignment.save()

            EvaluationAuditLog.objects.create(
                script_assignment=assignment,
                performed_by=user,
                action=EvaluationAuditLog.Action.DRAFT_SAVED,
                remarks=f"Draft saved. Current Grand Total: {grand_total}",
            )
        elif action == 'submit_final':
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
                },
            )

            EvaluationAuditLog.objects.create(
                script_assignment=assignment,
                performed_by=user,
                action=EvaluationAuditLog.Action.SUBMITTED,
                remarks=(
                    f"Final evaluation submitted. LOT: {lot_total}, "
                    f"MOT: {mot_total}, HOT: {hot_total}, Grand Total: {grand_total}"
                ),
            )

    return {
        'lot_total': lot_total,
        'mot_total': mot_total,
        'hot_total': hot_total,
        'grand_total': grand_total,
        'saved_at': now,
    }
