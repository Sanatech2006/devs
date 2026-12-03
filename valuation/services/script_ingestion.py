import logging
import os
import re
import zipfile

from django.conf import settings
from django.core.files.base import ContentFile

from academics.models import Student
from valuation.models import ScriptAssignment

logger = logging.getLogger(__name__)

MAX_PDF_SIZE_BYTES = 50 * 1024 * 1024
MAX_ZIP_ENTRY_SIZE_BYTES = 50 * 1024 * 1024
MAX_ZIP_TOTAL_SIZE_BYTES = 300 * 1024 * 1024
MAX_ZIP_FILE_COUNT = 500


def is_valid_pdf_bytes(data: bytes) -> bool:
    """Verify the payload begins with a PDF signature header."""
    return bool(data and data.lstrip()[:5] == b'%PDF-')


def is_valid_pdf_upload(uploaded_file) -> bool:
    """Validate an uploaded Django file has a .pdf extension, size limit, and PDF header."""
    if not uploaded_file or not uploaded_file.name.lower().endswith('.pdf'):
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


def extract_pdfs_from_zip(zip_archive):
    """
    Safely extract PDF entries from a ZIP archive with decompression size and file-count guards.
    Raises ValueError on malformed or oversized archives.
    """
    extracted = []
    total_uncompressed = 0
    file_count = 0

    try:
        with zipfile.ZipFile(zip_archive, 'r') as zf:
            for zip_info in zf.infolist():
                if zip_info.is_dir():
                    continue
                filename = os.path.basename(zip_info.filename)
                if not filename.lower().endswith('.pdf') or filename.startswith('.'):
                    continue

                file_count += 1
                if file_count > MAX_ZIP_FILE_COUNT:
                    raise ValueError(f"ZIP archive exceeds maximum limit of {MAX_ZIP_FILE_COUNT} PDF files.")
                if zip_info.file_size > MAX_ZIP_ENTRY_SIZE_BYTES:
                    raise ValueError(f"File '{filename}' inside ZIP exceeds 50MB uncompressed size limit.")
                total_uncompressed += zip_info.file_size
                if total_uncompressed > MAX_ZIP_TOTAL_SIZE_BYTES:
                    raise ValueError("ZIP archive total uncompressed size exceeds 300MB limit.")

                file_bytes = zf.read(zip_info.filename)
                if not is_valid_pdf_bytes(file_bytes):
                    continue
                extracted.append((filename, ContentFile(file_bytes, name=filename)))
    except zipfile.BadZipFile as exc:
        raise ValueError("The uploaded archive is not a valid ZIP file.") from exc

    return extracted


def match_student_from_filename(filename, students_by_reg, sorted_regs):
    """
    Match a PDF filename to a student register number using exact stem match first,
    then non-alphanumeric boundary matching (longest register number first).
    """
    stem = os.path.splitext(filename)[0].strip().upper()
    if stem in students_by_reg:
        return students_by_reg[stem]

    tokens = [tok for tok in re.split(r'[^A-Z0-9]+', stem) if tok]
    for tok in tokens:
        if tok in students_by_reg:
            return students_by_reg[tok]

    for reg in sorted_regs:
        if re.search(rf'(?<![A-Z0-9]){re.escape(reg)}(?![A-Z0-9])', stem):
            return students_by_reg[reg]
    return None


def process_bulk_script_uploads(exam, subject, examiner, uploaded_by, files_to_process):
    """Link uploaded PDF answer scripts to matching student assignments and rasterize pages."""
    students_by_reg = {
        s.register_number.strip().upper(): s for s in Student.objects.all()
    }
    sorted_regs = sorted(students_by_reg.keys(), key=len, reverse=True)

    existing_assignments = {
        a.student.register_number.strip().upper(): a
        for a in ScriptAssignment.objects.filter(examination=exam, subject=subject).select_related('student')
    }

    matched_success = []
    unmatched_files = []
    skipped_no_examiner = []

    for filename, file_obj in files_to_process:
        matched_student = match_student_from_filename(filename, students_by_reg, sorted_regs)
        if not matched_student:
            unmatched_files.append({
                'filename': filename,
                'reason': 'Could not match filename to any registered student register number.',
            })
            continue

        reg_key = matched_student.register_number.strip().upper()

        if reg_key in existing_assignments:
            assignment = existing_assignments[reg_key]
            if assignment.is_locked:
                unmatched_files.append({
                    'filename': filename,
                    'reason': f"Script for {matched_student.register_number} is already submitted and locked.",
                })
                continue

            assignment.answer_script_pdf.save(filename, file_obj, save=True)
            extract_pdf_pages_to_images(assignment.answer_script_pdf.path, matched_student.register_number)
            matched_success.append({
                'student': matched_student,
                'filename': filename,
                'action': 'Updated existing assignment script',
            })
        elif examiner:
            new_assignment = ScriptAssignment.objects.create(
                examination=exam,
                subject=subject,
                student=matched_student,
                examiner=examiner,
                assigned_by=uploaded_by,
                evaluation_status=ScriptAssignment.Status.PENDING,
            )
            new_assignment.answer_script_pdf.save(filename, file_obj, save=True)
            extract_pdf_pages_to_images(new_assignment.answer_script_pdf.path, matched_student.register_number)
            existing_assignments[reg_key] = new_assignment
            examiner_name = (
                examiner.staff_profile.staff_name
                if hasattr(examiner, 'staff_profile')
                else examiner.username
            )
            matched_success.append({
                'student': matched_student,
                'filename': filename,
                'action': f"Created assignment for {examiner_name}",
            })
        else:
            skipped_no_examiner.append({
                'student': matched_student,
                'filename': filename,
                'reason': 'No existing assignment found and no faculty examiner was selected to assign.',
            })

    return {
        'total_processed': len(files_to_process),
        'success_count': len(matched_success),
        'unmatched_count': len(unmatched_files),
        'skipped_count': len(skipped_no_examiner),
        'matched_success': matched_success,
        'unmatched_files': unmatched_files,
        'skipped_no_examiner': skipped_no_examiner,
    }
