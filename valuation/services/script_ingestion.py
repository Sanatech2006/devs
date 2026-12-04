import logging
import os

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from academics.models import Student
from valuation.models import ScriptAssignment

logger = logging.getLogger(__name__)

MAX_PDF_SIZE_BYTES = 50 * 1024 * 1024


def is_valid_pdf_bytes(data: bytes) -> bool:
    """Verify the payload begins with a PDF signature header."""
    return bool(data and data.lstrip()[:5] == b'%PDF-')


def is_valid_pdf_upload(uploaded_file) -> bool:
    """Validate an uploaded Django file has a .pdf extension, size limit, and PDF header."""
    if not uploaded_file or not os.path.basename(uploaded_file.name).lower().endswith('.pdf'):
        return False
    if uploaded_file.size > MAX_PDF_SIZE_BYTES:
        return False
    pos = uploaded_file.tell() if hasattr(uploaded_file, 'tell') else 0
    try:
        header = uploaded_file.read(16)
        return is_valid_pdf_bytes(header)
    finally:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(pos)


def extract_pdf_pages_to_images(pdf_path, register_number):
    """
    Rasterize pages of an uploaded answer script PDF into 150 DPI JPEG images
    for the booklet swiper UI.
    """
    try:
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz

        out_dir = os.path.join(settings.MEDIA_ROOT, 'scanned_scripts', str(register_number).strip().upper())
        os.makedirs(out_dir, exist_ok=True)
        with fitz.open(pdf_path) as doc:
            page_count = len(doc)
            for idx in range(page_count):
                page = doc.load_page(idx)
                pix = page.get_pixmap(dpi=150)
                target_file = os.path.join(out_dir, f"page_{idx + 1}.jpg")
                pix.save(target_file)
        return page_count
    except Exception as exc:
        logger.warning("PDF page extraction skipped for %s (%s)", register_number, exc)
        return 0


def match_student_from_filename(filename, students_by_reg):
    """
    Match a PDF filename strictly to a student Register Number (<register_number>.pdf).
    Arbitrary prefixes, suffixes, or non-matching stems are rejected.
    """
    basename = os.path.basename(filename)
    stem, ext = os.path.splitext(basename)
    if ext.lower() != '.pdf' or not stem:
        return None
    if stem != stem.strip():
        return None
    return students_by_reg.get(stem.upper())


def _cleanup_saved_files(file_paths):
    """Best-effort removal of newly written files if a batch upload transaction rolls back."""
    for path in file_paths:
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except OSError as exc:
            logger.warning("Failed removing rolled-back script file '%s': %s", path, exc)


def process_bulk_script_uploads(exam, course, examiner, uploaded_by, files_to_process):
    """
    Strictly validate and atomically ingest a complete packet batch of answer script PDFs.
    If any validation fails, zero database records and zero files are saved.
    """
    expected_count = course.number_of_answer_scripts
    uploaded_count = len(files_to_process)

    students_by_reg = {
        s.register_number.strip().upper(): s for s in Student.objects.all()
    }
    existing_assignments = {
        a.student.register_number.strip().upper(): a
        for a in ScriptAssignment.objects.filter(examination=exam, course=course).select_related('student', 'examiner')
    }
    students_with_uploaded_pdf = set(
        ScriptAssignment.objects.filter(course=course)
        .exclude(Q(answer_script_pdf__isnull=True) | Q(answer_script_pdf=''))
        .values_list('student_id', flat=True)
    )

    batch_errors = []
    file_errors = []
    seen_regs_in_batch = {}
    validated_entries = []

    if uploaded_count != expected_count:
        batch_errors.append(
            f"Exact file count mismatch: Packet #{course.packet_number} ({course.course_code}) requires "
            f"exactly {expected_count} PDF file(s), but {uploaded_count} file(s) were uploaded."
        )

    for raw_name, file_obj in files_to_process:
        basename = os.path.basename(raw_name)
        reasons = []

        if not basename.lower().endswith('.pdf'):
            reasons.append("Only PDF (.pdf) files are allowed.")
        elif file_obj.size > MAX_PDF_SIZE_BYTES:
            reasons.append("File exceeds the maximum 50MB size limit.")
        elif not is_valid_pdf_upload(file_obj):
            reasons.append("Invalid or corrupted PDF file (missing PDF signature header).")

        matched_student = match_student_from_filename(basename, students_by_reg)
        if not matched_student:
            stem = os.path.splitext(basename)[0]
            reasons.append(
                f"Filename '{basename}' must strictly match a registered student's Register Number "
                f"(no student found for '{stem}')."
            )
        else:
            reg_key = matched_student.register_number.strip().upper()
            if reg_key in seen_regs_in_batch:
                reasons.append(
                    f"Duplicate Register Number '{matched_student.register_number}' in the same upload batch "
                    f"(already used by '{seen_regs_in_batch[reg_key]}')."
                )
            else:
                seen_regs_in_batch[reg_key] = basename

            existing = existing_assignments.get(reg_key)
            if existing and existing.is_locked:
                reasons.append(
                    f"Answer script for '{matched_student.register_number}' in Packet #{course.packet_number} "
                    "is already submitted and locked."
                )
            elif matched_student.id in students_with_uploaded_pdf:
                reasons.append(
                    f"Duplicate upload rejected: an answer script is already uploaded for student "
                    f"'{matched_student.register_number}' in Packet #{course.packet_number}."
                )
            elif not existing and not examiner:
                reasons.append(
                    f"Student '{matched_student.register_number}' has no existing script assignment for "
                    f"Packet #{course.packet_number}, and no examiner was selected."
                )

        if reasons:
            file_errors.append({
                'filename': basename,
                'reason': ' '.join(reasons),
            })
        else:
            validated_entries.append({
                'filename': basename,
                'file_obj': file_obj,
                'student': matched_student,
                'existing': existing_assignments.get(matched_student.register_number.strip().upper()),
            })

    if batch_errors or file_errors:
        return {
            'success': False,
            'expected_count': expected_count,
            'total_processed': uploaded_count,
            'success_count': 0,
            'batch_errors': batch_errors,
            'file_errors': file_errors,
            'matched_success': [],
        }

    saved_file_paths = []
    matched_success = []

    try:
        with transaction.atomic():
            for entry in validated_entries:
                basename = entry['filename']
                file_obj = entry['file_obj']
                student = entry['student']
                assignment = entry['existing']

                if assignment is not None:
                    action_label = 'Linked to existing script assignment'
                else:
                    assignment = ScriptAssignment.objects.create(
                        examination=exam,
                        course=course,
                        student=student,
                        examiner=examiner,
                        assigned_by=uploaded_by,
                        evaluation_status=ScriptAssignment.Status.PENDING,
                    )
                    examiner_name = (
                        examiner.staff_profile.staff_name
                        if hasattr(examiner, 'staff_profile')
                        else examiner.username
                    )
                    action_label = f"Assigned to {examiner_name}"

                if hasattr(file_obj, 'seek'):
                    file_obj.seek(0)
                assignment.answer_script_pdf.save(basename, file_obj, save=True)
                saved_file_paths.append(assignment.answer_script_pdf.path)
                extract_pdf_pages_to_images(assignment.answer_script_pdf.path, student.register_number)

                matched_success.append({
                    'student': student,
                    'filename': basename,
                    'action': action_label,
                })
    except Exception:
        _cleanup_saved_files(saved_file_paths)
        raise

    return {
        'success': True,
        'expected_count': expected_count,
        'total_processed': uploaded_count,
        'success_count': len(matched_success),
        'batch_errors': [],
        'file_errors': [],
        'matched_success': matched_success,
    }
