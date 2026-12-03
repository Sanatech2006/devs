from decimal import Decimal, InvalidOperation
from django.db import transaction

from academics.models import Subject
from core.utils import build_preview_summary, extract_row_values, map_spreadsheet_headers
from valuation.models import Question

QUESTION_REQUIRED_COLS = ['subject_code', 'question', 'max_marks', 'category']


def _normalize_question_header(header):
    if header is None:
        return ''
    s = str(header).strip().lower().replace('_', ' ').replace('-', ' ')
    if any(x in s for x in ['subject code', 'code', 'sub code', 'course code']):
        return 'subject_code'
    if any(x in s for x in ['question', 'question number', 'qno', 'q no']):
        return 'question'
    if any(x in s for x in ['max marks', 'maximum marks', 'marks']):
        return 'max_marks'
    if any(x in s for x in ['category', 'cat', 'bloom', 'blooms']):
        return 'category'
    return s


def validate_question_spreadsheet(rows_data):
    """Validate uploaded question pattern spreadsheet rows."""
    header_map, missing_cols = map_spreadsheet_headers(
        rows_data[0], _normalize_question_header, QUESTION_REQUIRED_COLS
    )
    if missing_cols:
        return None, None, False, missing_cols

    existing_subjects = {s.subject_code.upper(): s for s in Subject.objects.all()}
    existing_questions_set = {
        (sub_code.upper(), q_num.strip().upper())
        for sub_code, q_num in Question.objects.values_list('subject__subject_code', 'question_number')
    }

    preview_rows = []
    seen_in_file = set()

    for row_idx, row in enumerate(rows_data[1:], start=2):
        if not row or all(v is None or str(v).strip() == '' for v in row):
            continue

        vals = extract_row_values(row, header_map, QUESTION_REQUIRED_COLS)
        raw_subject_code = vals['subject_code']
        raw_question = vals['question']
        raw_max_marks = vals['max_marks']
        raw_category = vals['category']

        row_errors = []
        subject_obj = None

        if not raw_subject_code:
            row_errors.append("Subject Code is mandatory.")
        else:
            subject_obj = existing_subjects.get(raw_subject_code.upper())
            if not subject_obj:
                row_errors.append(f"Subject with code '{raw_subject_code}' does not exist in the database.")

        if not raw_question:
            row_errors.append("Question is mandatory.")
        else:
            if len(raw_question) > 20:
                row_errors.append(f"Question '{raw_question}' exceeds maximum length of 20 characters.")

            if raw_subject_code:
                file_pair = (raw_subject_code.upper(), raw_question.upper())
                if file_pair in seen_in_file:
                    row_errors.append(
                        f"Duplicate question '{raw_question}' for subject '{raw_subject_code}' within this uploaded file."
                    )
                else:
                    seen_in_file.add(file_pair)

                if subject_obj and (subject_obj.subject_code.upper(), raw_question.upper()) in existing_questions_set:
                    row_errors.append(
                        f"Question '{raw_question}' already exists in database for subject '{subject_obj.subject_code}'."
                    )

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

        cat_val = None
        if not raw_category:
            row_errors.append("Category is mandatory.")
        else:
            cat_upper = raw_category.strip().upper()
            if cat_upper not in ('LOT', 'MOT', 'HOT'):
                row_errors.append(f"Category must be LOT, MOT, or HOT (got '{raw_category}').")
            else:
                cat_val = cat_upper

        preview_rows.append({
            'row_num': row_idx,
            'subject_code': subject_obj.subject_code if subject_obj else raw_subject_code.upper(),
            'subject_name': subject_obj.subject_name if subject_obj else None,
            'question': raw_question,
            'max_marks': str(max_marks_val) if max_marks_val is not None else raw_max_marks,
            'category': cat_val if cat_val else raw_category,
            'is_valid': len(row_errors) == 0,
            'errors': row_errors,
        })

    summary, can_confirm = build_preview_summary(preview_rows)
    return preview_rows, summary, can_confirm, []


def commit_question_import(records):
    """Persist validated question pattern records atomically with case-insensitive subject lookup."""
    with transaction.atomic():
        subjects_by_code = {s.subject_code.upper(): s for s in Subject.objects.all()}
        subject_order_map = {}
        questions_to_create = []

        for r in records:
            sub = subjects_by_code[r['subject_code'].upper()]
            if sub.id not in subject_order_map:
                last_order = (
                    sub.questions.order_by('-display_order')
                    .values_list('display_order', flat=True)
                    .first()
                    or 0
                )
                subject_order_map[sub.id] = last_order
            subject_order_map[sub.id] += 1

            questions_to_create.append(
                Question(
                    subject=sub,
                    question_number=r['question'],
                    category=r['category'],
                    maximum_marks=Decimal(r['max_marks']),
                    display_order=subject_order_map[sub.id],
                    is_compulsory=True,
                )
            )

        Question.objects.bulk_create(questions_to_create)
    return len(questions_to_create), len(subject_order_map)
