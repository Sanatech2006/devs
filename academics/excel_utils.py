import csv
import io
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from django.http import HttpResponse


def read_spreadsheet_rows(uploaded_file):
    """
    Reads rows from an uploaded CSV or Excel file (.xlsx, .xls).
    Returns a list of rows, where each row is a list of cleaned string values.
    """
    filename = uploaded_file.name.lower() if hasattr(uploaded_file, 'name') else str(uploaded_file).lower()
    rows = []

    if filename.endswith('.csv'):
        # Seek back if already read
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        file_bytes = uploaded_file.read()
        try:
            text = file_bytes.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = file_bytes.decode('latin-1', errors='replace')
        reader = csv.reader(io.StringIO(text))
        for r in reader:
            rows.append([str(c).strip() if c is not None else '' for c in r])

    elif filename.endswith(('.xlsx', '.xls')):
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        wb = openpyxl.load_workbook(uploaded_file, data_only=True)
        sheet = wb.active
        for row_tuple in sheet.iter_rows(values_only=True):
            rows.append([str(c).strip() if c is not None else '' for c in row_tuple])
    else:
        raise ValueError("Unsupported file format. Please upload an Excel (.xlsx, .xls) or CSV (.csv) file.")

    return rows


def generate_excel_workbook(sheet_title, headers, sample_rows=None):
    """
    Generates a professionally styled Excel workbook template.
    Uses Cambridge DEVS deep navy branding and clean data styling.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]  # Excel 31 character title limit

    # Header Row
    ws.append(headers)
    ws.row_dimensions[1].height = 28

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = thin_border

    # Sample Data Rows
    if sample_rows:
        data_font = Font(name="Segoe UI", size=10, color="1E293B")
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        left_align = Alignment(horizontal="left", vertical="center")

        for r_idx, row in enumerate(sample_rows, start=2):
            ws.append(row)
            ws.row_dimensions[r_idx].height = 22
            is_zebra = (r_idx % 2 == 0)
            for cell in ws[r_idx]:
                cell.font = data_font
                cell.border = thin_border
                cell.alignment = left_align
                if is_zebra:
                    cell.fill = zebra_fill

    # Auto-fit column widths
    for col in ws.columns:
        max_len = 0
        for cell in col:
            val_str = str(cell.value or '')
            if len(val_str) > max_len:
                max_len = len(val_str)
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 5, 16)

    return wb


def workbook_to_http_response(workbook, filename):
    """
    Wraps an openpyxl workbook in an HttpResponse with standard Excel MIME type.
    """
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    workbook.save(response)
    return response
