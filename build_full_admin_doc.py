import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def add_heading_styled(doc, text, level):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.keep_with_next = True
    h.paragraph_format.space_before = Pt(14)
    h.paragraph_format.space_after = Pt(4)
    run = h.runs[0]
    run.font.name = "Arial"
    if level == 1:
        run.font.size = Pt(16)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D) # Deep Navy
    elif level == 2:
        run.font.size = Pt(13)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0x25, 0x63, 0xEB) # Royal Blue
    elif level == 3:
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A) # Slate Dark
    return h

def add_p(doc, text, bold_prefix=None, space_after=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.bold = True
        r_pre.font.name = "Arial"
        r_pre.font.size = Pt(10)
        r_pre.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    r = p.add_run(text)
    r.font.name = "Arial"
    r.font.size = Pt(10)
    r.font.color.rgb = RGBColor(0x33, 0x41, 0x55)
    return p

def add_bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.bold = True
        r_pre.font.name = "Arial"
        r_pre.font.size = Pt(9.5)
        r_pre.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    r = p.add_run(text)
    r.font.name = "Arial"
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGBColor(0x33, 0x41, 0x55)
    return p

def add_callout(doc, text, title="IMPORTANT NOTICE", callout_type="info"):
    border_color = "2563EB" if callout_type == "info" else ("EA580C" if callout_type == "warning" else "059669")
    bg_color = "EFF6FF" if callout_type == "info" else ("FFF7ED" if callout_type == "warning" else "ECFDF5")
    title_color = RGBColor(0x1E, 0x3A, 0x8A) if callout_type == "info" else (RGBColor(0x9A, 0x34, 0x12) if callout_type == "warning" else RGBColor(0x06, 0x5F, 0x46))

    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    
    cell = table.cell(0, 0)
    cell.width = Inches(6.5)
    set_cell_background(cell, bg_color)
    set_cell_margins(cell, top=120, bottom=120, left=180, right=180)
    
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    run_title = p.add_run(f"[{title}] ")
    run_title.bold = True
    run_title.font.name = "Arial"
    run_title.font.size = Pt(9.5)
    run_title.font.color.rgb = title_color
    
    run_text = p.add_run(text)
    run_text.font.name = "Arial"
    run_text.font.size = Pt(9.5)
    run_text.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)
    
    p_after = doc.add_paragraph()
    p_after.paragraph_format.space_after = Pt(4)

def format_table(table, col_widths, header_bg="1B365D", alt_bg="F8FAFC"):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        if i == 0:
            trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
            for col_idx, cell in enumerate(row.cells):
                cell.width = Inches(col_widths[col_idx])
                set_cell_background(cell, header_bg)
                set_cell_margins(cell, top=140, bottom=140, left=140, right=140)
                for p in cell.paragraphs:
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)
                    for r in p.runs:
                        r.font.bold = True
                        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        r.font.size = Pt(9)
                        r.font.name = "Arial"
        else:
            bg = alt_bg if i % 2 == 1 else "FFFFFF"
            for col_idx, cell in enumerate(row.cells):
                cell.width = Inches(col_widths[col_idx])
                set_cell_background(cell, bg)
                set_cell_margins(cell, top=100, bottom=100, left=140, right=140)
                for p in cell.paragraphs:
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)
                    for r in p.runs:
                        r.font.size = Pt(8.5)
                        r.font.name = "Arial"
                        r.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)
    p_after = doc.add_paragraph()
    p_after.paragraph_format.space_after = Pt(4)


doc = docx.Document()

# Set standard 1 inch margins
sections = doc.sections
for s in sections:
    s.top_margin = Inches(1.0)
    s.bottom_margin = Inches(1.0)
    s.left_margin = Inches(1.0)
    s.right_margin = Inches(1.0)
    s.different_first_page_header_footer = True
    
    # Header / Footer
    header = s.header
    hp = header.paragraphs[0]
    hp.text = "DEVS - Digital Examination Valuation System | Administrator Operational Manual"
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.runs[0].font.size = Pt(8.5)
    hp.runs[0].font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)
    
    footer = s.footer
    fp = footer.paragraphs[0]
    fp.text = "Cambridge Education | Confidential - Examination Administration Use Only"
    fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fp.runs[0].font.size = Pt(8.5)
    fp.runs[0].font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)


# ------------------------------------------------------------------------------
# COVER PAGE / TITLE BLOCK
# ------------------------------------------------------------------------------
title_p = doc.add_paragraph()
title_p.paragraph_format.space_before = Pt(36)
title_p.paragraph_format.space_after = Pt(6)
r_badge = title_p.add_run("INSTITUTIONAL STANDARD OPERATING PROCEDURE (SOP)\n")
r_badge.font.name = "Arial"
r_badge.font.size = Pt(11)
r_badge.font.bold = True
r_badge.font.color.rgb = RGBColor(0xEA, 0x58, 0x0C) # Warm Orange

r_main = title_p.add_run("DEVS: Digital Examination Valuation System\n")
r_main.font.name = "Arial"
r_main.font.size = Pt(24)
r_main.font.bold = True
r_main.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D) # Navy

r_sub = title_p.add_run("Complete Administrative Workflow & Operational Manual")
r_sub.font.name = "Arial"
r_sub.font.size = Pt(14)
r_sub.font.bold = True
r_sub.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

# Metadata Table
meta_table = doc.add_table(rows=6, cols=2)
meta_widths = [2.2, 4.3]
meta_data = [
    ("Application Version", "DEVS Enterprise v2.4.0 (Production Ready)"),
    ("Target Audience", "College Administrators, Controller of Examinations (CoE), Evaluation Superintendents"),
    ("Document Classification", "Official Institutional Operational Guide & Training Manual"),
    ("Technology Framework", "Django 5.1 / PostgreSQL 18 / Tailwind CSS Academic Portal"),
    ("Security & Permissions", "Strict Role-Based Access Control (Admin Privileges Required)"),
    ("Document Purpose", "Step-by-step guidance for student roster ingestion, examiner provisioning, question pattern generation, answer script assignment, and valuation scrutiny."),
]
for row_idx, (k, v) in enumerate(meta_data):
    meta_table.cell(row_idx, 0).paragraphs[0].add_run(k).bold = True
    meta_table.cell(row_idx, 1).paragraphs[0].add_run(v)
format_table(meta_table, meta_widths, header_bg="2563EB", alt_bg="F1F5F9")

doc.add_page_break()


# ------------------------------------------------------------------------------
# EXECUTIVE SUMMARY & SYSTEM ARCHITECTURE
# ------------------------------------------------------------------------------
add_heading_styled(doc, "Executive Summary & System Architecture", level=1)

add_p(doc, 
    "The Digital Examination Valuation System (DEVS) is an enterprise-grade academic portal built specifically for "
    "colleges, autonomous universities, and polytechnic institutions to digitize, accelerate, and secure the "
    "post-examination answer paper evaluation process. The application replaces error-prone physical dummy numbering, "
    "manual tabulation sheets, and paper routing with an automated, tamper-evident digital workflow."
)

add_p(doc, 
    "In DEVS, student answer booklets are scanned and stored securely on the server. College administrators set up "
    "examination sessions, configure curriculum-specific question blueprints structured under Bloom's Taxonomy "
    "(LOT, MOT, HOT), assign student scripts to designated faculty examiners, and monitor live progress in real-time. "
    "Examiners evaluate assigned scripts using a specialized dual-pane split view, while the system automatically calculates "
    "subtotals and grand totals, prevents arithmetic errors, and locks submitted marks permanently to safeguard academic integrity."
)

add_heading_styled(doc, "Role-Based Security Model", level=2)
add_p(doc, "The application enforces strict separation of responsibilities between two primary roles:")

add_bullet(doc, 
    "Has unrestricted access to staff creation, student records, examination sessions, subject curriculum, "
    "Bloom's taxonomy question pattern configuration, script assignments, batch scanned script ingestion, live valuation "
    "monitoring, official mark sheet reports, CSV data exports, and the administrative authority to reopen finalized "
    "evaluations with mandatory audit logs.",
    bold_prefix="1. Administrator (ADMIN): "
)

add_bullet(doc, 
    "Has access strictly limited to their own assigned answer scripts through a personalized workspace. Examiners cannot "
    "view or alter marks of scripts assigned to other faculty members, cannot alter subject configurations, and are locked "
    "out of editing once an evaluation is finalized and submitted.",
    bold_prefix="2. Examiner / Teaching Faculty (EXAMINER): "
)

add_callout(doc, 
    "Administrative privileges are restricted to authorized personnel. Never share administrator credentials. All administrative "
    "actions—including reopening finalized evaluations and reassigning scripts—are permanently recorded in the institutional audit log.",
    title="ADMINISTRATIVE SECURITY PROTOCOL",
    callout_type="warning"
)


# ------------------------------------------------------------------------------
# SECTION 1: ADMINISTRATOR PORTAL ACCESS & DASHBOARD NAVIGATION
# ------------------------------------------------------------------------------
add_heading_styled(doc, "Section 1: Administrator Login & Dashboard Navigation", level=1)

add_heading_styled(doc, "1.1 How to Log Into the Application", level=2)
add_p(doc, "To access the DEVS administration console, follow these steps:")

add_bullet(doc, "Open a modern, standards-compliant web browser (Google Chrome, Microsoft Edge, Mozilla Firefox, or Safari).", bold_prefix="Step 1: ")
add_bullet(doc, "Enter the institutional portal URL in your address bar: http://127.0.0.1:8000/ or your designated college domain (e.g. https://devs.college.edu/).", bold_prefix="Step 2: ")
add_bullet(doc, "The Cambridge Education landing page will load. Click the blue 'Sign In' button at the top-right header, or scroll down to the Faculty & Administrator Sign In card.", bold_prefix="Step 3: ")
add_bullet(doc, "Enter your administrator username and password in the credentials input fields.", bold_prefix="Step 4: ")
add_bullet(doc, "Click the blue 'Sign In to Portal' button. The authentication engine will verify your role and automatically redirect you to the Administrator Dashboard.", bold_prefix="Step 5: ")

# Credentials Table
cred_table = doc.add_table(rows=3, cols=3)
cred_widths = [1.8, 1.8, 2.9]
cred_data = [
    ("Default Role", "Username", "Initial Password & Notes"),
    ("System Administrator", "admin", "admin123 (Full control across all academic modules)"),
    ("Faculty Examiner", "examiner1 / examiner2", "exam123 (Restricted to assigned student answer scripts)"),
]
for r_idx, (c1, c2, c3) in enumerate(cred_data):
    cred_table.cell(r_idx, 0).paragraphs[0].add_run(c1)
    cred_table.cell(r_idx, 1).paragraphs[0].add_run(c2)
    cred_table.cell(r_idx, 2).paragraphs[0].add_run(c3)
format_table(cred_table, cred_widths, header_bg="1B365D", alt_bg="F8FAFC")

add_heading_styled(doc, "1.2 Post-Login Administrator Dashboard Overview", level=2)
add_p(doc, 
    "Upon successful authentication, the administrator is greeted with the Executive Evaluation Monitoring Dashboard "
    "(Menu path: Management -> Dashboard). This interface provides immediate operational intelligence regarding institutional valuation progress:"
)

add_bullet(doc, 
    "Located at the top of the dashboard, displaying the active academic year (e.g. 'Academic Session 2025-2026') "
    "and quick action shortcut buttons '+ Assign Scripts' and 'Mark Sheets ->'.",
    bold_prefix="A. Welcome Banner: "
)

add_bullet(doc, 
    "Four high-contrast pastel cards summarizing institutional scale:\n"
    "• Staff / Examiners (Yellow Card): Total registered faculty accounts.\n"
    "• Total Students (Purple Card): Total enrolled student registry count.\n"
    "• Examinations (Emerald Card): Total configured examination cycles.\n"
    "• Subjects (Blue Card): Total academic courses/subjects configured.",
    bold_prefix="B. Primary Metric Cards: "
)

add_bullet(doc, 
    "A visual progress bar indicating overall valuation completion rate across the institution, displaying the exact "
    "count of Submitted (Locked), In Progress (Draft), and Pending answer scripts alongside the overall percentage.",
    bold_prefix="C. Institutional Valuation Completion Bar: "
)

add_bullet(doc, 
    "A real-time surveillance feed listing the latest actions taken by examiners and administrators, including "
    "draft saves, final submissions, evaluation reopenings, and mark updates with exact timestamps and staff names.",
    bold_prefix="D. Real-Time Evaluation Audit Log: "
)

add_bullet(doc, 
    "A summary table listing currently running examination cycles with live script assignment counts and completed totals.",
    bold_prefix="E. Active Examination Cycles: "
)

add_heading_styled(doc, "1.3 Complete Sidebar Navigation Menu Breakdown", level=2)
add_p(doc, "The left-hand sidebar navigation bar is organized into three distinct operational groups:")

nav_table = doc.add_table(rows=12, cols=3)
nav_widths = [1.8, 1.8, 2.9]
nav_data = [
    ("Group / Header", "Menu Item Name", "Operational Purpose & Workflow Destination"),
    ("Management", "Dashboard", "Central executive overview, key metrics, and audit log."),
    ("Management", "Staff & Examiners", "Register, edit, deactivate, or delete teaching faculty accounts."),
    ("Management", "Student Records", "Student directory, search, manual entry, and Bulk CSV/Excel upload."),
    ("Management", "Examinations", "Configure examination cycles (Regular, Arrear, Supplementary) and dates."),
    ("Management", "Subjects List", "Manage academic courses, subject codes, and maximum total marks."),
    ("Valuation Workflow", "Question Patterns", "Configure Bloom's taxonomy questions (LOT, MOT, HOT) for each subject."),
    ("Valuation Workflow", "Script Assignments", "Assign examination scripts to examiners, view assignments, upload PDFs."),
    ("Valuation Workflow", "Upload Answer Scripts", "Batch ingest scanned answer booklets (ZIP archives or multi-PDFs)."),
    ("Valuation Workflow", "Valuation Monitoring", "Monitor evaluation statuses in real-time and reopen submitted scripts."),
    ("Reports & Analytics", "Progress Reports", "Examination-wise, subject-wise, and examiner-wise completion charts."),
    ("Reports & Analytics", "Valuation Mark Sheets", "Student marks breakdown (LOT, MOT, HOT, Grand Total) and CSV export."),
]
for r_idx, (c1, c2, c3) in enumerate(nav_data):
    nav_table.cell(r_idx, 0).paragraphs[0].add_run(c1)
    nav_table.cell(r_idx, 1).paragraphs[0].add_run(c2)
    nav_table.cell(r_idx, 2).paragraphs[0].add_run(c3)
format_table(nav_table, nav_widths, header_bg="1B365D", alt_bg="F8FAFC")


# ------------------------------------------------------------------------------
# SECTION 2: STUDENT DATA UPLOAD & INGESTION
# ------------------------------------------------------------------------------
doc.add_page_break()
add_heading_styled(doc, "Section 2: Student Data Upload & Ingestion", level=1)

add_heading_styled(doc, "2.1 Where to Navigate in the Application", level=2)
add_p(doc, "To upload student academic enrollment records into DEVS:")
add_bullet(doc, "In the left-hand navigation sidebar, click 'Student Records' under the Management group.", bold_prefix="Step 1: ")
add_bullet(doc, "The Student Academic Records list view will open. In the top action toolbar on the right, click the button labeled 'Bulk Upload (CSV/Excel)'.", bold_prefix="Step 2: ")
add_bullet(doc, "The system will navigate to the dedicated Student Roster Bulk Ingestion page (URL: /academics/students/upload/).", bold_prefix="Step 3: ")

add_heading_styled(doc, "2.2 What Student Data Needs to be Prepared", level=2)
add_p(doc, 
    "Before performing the upload, the administrator must prepare an enrollment spreadsheet exported from the college "
    "ERP, Student Information System (SIS), or Admission Registry. The spreadsheet can be in either Comma-Separated Values (.csv) "
    "or Microsoft Excel (.xlsx / .xls) format."
)

add_p(doc, "The file must contain a header row at the top followed by student data rows. The required data fields are:")

field_table = doc.add_table(rows=7, cols=4)
field_widths = [1.5, 1.1, 1.9, 2.0]
field_data = [
    ("Field Name", "Required?", "Accepted Header Variations", "Format Rules & Examples"),
    ("Register Number", "MANDATORY", "register_number, reg_no, roll_no, admission_no", "Unique alphanumeric student identifier (e.g. 714021104001). Cannot be blank."),
    ("Student Name", "MANDATORY", "student_name, name, candidate_name", "Full name of the student (e.g. Aarav Sharma). Max 150 characters."),
    ("Department", "MANDATORY", "department, dept, branch", "College department name (e.g. Computer Science and Engineering)."),
    ("Course", "MANDATORY", "course, degree, program, programme", "Degree program (e.g. B.E. Computer Science and Engineering)."),
    ("Year", "OPTIONAL", "year, study_year", "Numeric year of study: 1, 2, 3, 4, or 5. Defaults to 1 if omitted."),
    ("Semester", "OPTIONAL", "semester, sem", "Current semester: 1 through 10. Defaults to 1 if omitted."),
]
for r_idx, (c1, c2, c3, c4) in enumerate(field_data):
    field_table.cell(r_idx, 0).paragraphs[0].add_run(c1)
    field_table.cell(r_idx, 1).paragraphs[0].add_run(c2)
    field_table.cell(r_idx, 2).paragraphs[0].add_run(c3)
    field_table.cell(r_idx, 3).paragraphs[0].add_run(c4)
format_table(field_table, field_widths, header_bg="1B365D", alt_bg="F8FAFC")

add_heading_styled(doc, "2.3 Downloading the Pre-Formatted Official Sample Template", level=2)
add_p(doc, 
    "To eliminate formatting discrepancies, DEVS includes an automated template download tool. On the top-right of the "
    "Student Roster Bulk Ingestion page, click the orange pill button 'Download Sample Template (.CSV)'. The browser will "
    "immediately download a file named devs_student_upload_template.csv containing the exact required headers and valid sample records."
)

add_heading_styled(doc, "2.4 Duplicate Record Handling Strategies", level=2)
add_p(doc, "The upload interface provides two strategic choices for handling existing registration numbers:")

add_bullet(doc, 
    "If a student in the file already exists in the institutional database, their record is preserved exactly as is. "
    "The duplicate row is safely bypassed and reported in the summary counters. Recommended when adding newly enrolled students to an existing database.",
    bold_prefix="Option A – Skip Duplicate Records (Default): "
)

add_bullet(doc, 
    "If a student's register number already exists in the database, the system overwrites their student name, department, "
    "course, year, and semester with the values supplied in the uploaded file. Recommended when performing semester promotions or batch name corrections.",
    bold_prefix="Option B – Update Existing Records: "
)

add_heading_styled(doc, "2.5 Step-by-Step Upload Execution", level=2)
add_bullet(doc, "Navigate to Student Records -> Bulk Upload (CSV/Excel).", bold_prefix="Step 1: ")
add_bullet(doc, "In the 'Upload Student Roster File' card, click 'Choose CSV or Excel Spreadsheet' and select your prepared .csv or .xlsx file.", bold_prefix="Step 2: ")
add_bullet(doc, "Choose your Duplicate Record Handling strategy (Skip Duplicates or Update Existing Records).", bold_prefix="Step 3: ")
add_bullet(doc, "Click the blue 'Upload & Process Students' button.", bold_prefix="Step 4: ")
add_bullet(doc, "The system parses every row inside an atomic database transaction, validates data integrity, and immediately renders the Ingestion Results Summary.", bold_prefix="Step 5: ")

add_heading_styled(doc, "2.6 How the System Validates Uploaded Data", level=2)
add_p(doc, "The DEVS ingestion engine performs rigorous multi-stage validation:")
add_bullet(doc, "Ensures the file is a valid .csv, .xlsx, or .xls document and does not exceed the 10MB maximum limit.", bold_prefix="1. File Format Verification: ")
add_bullet(doc, "Verifies that all four required columns (Register Number, Student Name, Department, Course) are present. If any required header is missing, the upload is rejected with a clear error prompt.", bold_prefix="2. Column Structure Inspection: ")
add_bullet(doc, "Rejects rows where the register number, name, department, or course is blank.", bold_prefix="3. Mandatory Field Checks: ")
add_bullet(doc, "Verifies that Year is an integer between 1 and 5, and Semester is an integer between 1 and 10.", bold_prefix="4. Numeric Range Checks: ")
add_bullet(doc, "Detects duplicate register numbers appearing multiple times within the same uploaded file and skips secondary occurrences.", bold_prefix="5. In-File Duplicate Detection: ")

add_heading_styled(doc, "2.7 Identifying and Correcting Invalid Records", level=2)
add_p(doc, 
    "When processing completes, DEVS displays five color-coded summary cards: Total Rows, New Enrolled, Updated, Duplicates Skipped, "
    "and Errors / Invalid. If any row fails validation, a detailed 'Skipped Rows & Error Reports' table lists the exact row number in your "
    "file, the register number, and the specific failure reason (e.g. 'Semester must be between 1 and 10 (got 14)')."
)

add_callout(doc, 
    "To correct invalid records: Open your spreadsheet, navigate to the specific row numbers listed in the Error Reports table, "
    "correct the highlighted values, save the file, and upload it again with 'Skip Duplicate Records' selected. Only the previously "
    "failing records will be added, while valid records will be preserved without duplicates.",
    title="HOW TO RESOLVE UPLOAD ERRORS",
    callout_type="success"
)

add_heading_styled(doc, "2.8 Verifying Successful Ingestion", level=2)
add_p(doc, "To verify that student records have been saved successfully:")
add_bullet(doc, "Review the 'Processed Student Records (Sample Preview)' table at the bottom of the upload results page.", bold_prefix="Method 1: ")
add_bullet(doc, "Click 'View Full Student Directory ->' or navigate to 'Student Records' in the sidebar. You will see the total student count updated in the top toolbar.", bold_prefix="Method 2: ")
add_bullet(doc, "Use the Search Bar or Department and Semester filter dropdowns to locate specific uploaded students.", bold_prefix="Method 3: ")


# ------------------------------------------------------------------------------
# SECTION 3: STAFF & EXAMINER MANAGEMENT
# ------------------------------------------------------------------------------
doc.add_page_break()
add_heading_styled(doc, "Section 3: Staff & Examiner Management", level=1)

add_heading_styled(doc, "3.1 Overview & Examiner Roster", level=2)
add_p(doc, 
    "Examiners in DEVS are teaching faculty members who evaluate assigned student answer scripts. Administrators have complete "
    "authority to create, update, deactivate, and monitor examiner accounts. To access examiner management, click "
    "'Staff & Examiners' under the Management group in the sidebar (URL: /accounts/staff/)."
)

add_heading_styled(doc, "3.2 How to Register a New Examiner", level=2)
add_bullet(doc, "Navigate to Staff & Examiners.", bold_prefix="Step 1: ")
add_bullet(doc, "Click the blue button labeled '+ Add New Faculty' in the top action toolbar.", bold_prefix="Step 2: ")
add_bullet(doc, "Fill in the required faculty registration fields:", bold_prefix="Step 3: ")

staff_field_table = doc.add_table(rows=9, cols=3)
staff_field_widths = [1.8, 1.2, 3.5]
staff_field_data = [
    ("Form Field", "Required?", "Description & Constraints"),
    ("Username", "MANDATORY", "Unique institutional portal sign-in handle (e.g. rkumar). Max 150 chars."),
    ("Email Address", "MANDATORY", "Official institutional email address (e.g. rkumar@college.edu)."),
    ("Password", "MANDATORY", "Sign-in password. Minimum 6 characters (enforces standard Django password security)."),
    ("Staff ID", "MANDATORY", "Unique institutional employee code (e.g. STF-CSE-001). Cannot be duplicated."),
    ("Staff Name", "MANDATORY", "Full academic name with salutation (e.g. Dr. Rajesh Kumar)."),
    ("Department", "MANDATORY", "Faculty department (e.g. Computer Science and Engineering)."),
    ("Designation", "MANDATORY", "Academic rank (e.g. Professor, Associate Professor, Assistant Professor)."),
    ("Phone Number", "OPTIONAL", "Contact mobile number (e.g. +91 9876543210)."),
]
for r_idx, (c1, c2, c3) in enumerate(staff_field_data):
    staff_field_table.cell(r_idx, 0).paragraphs[0].add_run(c1)
    staff_field_table.cell(r_idx, 1).paragraphs[0].add_run(c2)
    staff_field_table.cell(r_idx, 2).paragraphs[0].add_run(c3)
format_table(staff_field_table, staff_field_widths, header_bg="1B365D", alt_bg="F8FAFC")

add_bullet(doc, "Click 'Register Staff Member ->'. The examiner account is immediately provisioned with role EXAMINER.", bold_prefix="Step 4: ")

add_heading_styled(doc, "3.3 Account Status Control (Active vs Deactivated)", level=2)
add_p(doc, 
    "In the Staff & Examiners directory table, each faculty member displays an Account Status badge (Active [Green] or Deactivated [Red]). "
    "Administrators can click the 'Deactivate' or 'Activate' pill button under the Actions column at any time. When an account is deactivated, "
    "the faculty member is immediately blocked from signing into the portal, while their previously evaluated scripts, marks, and audit logs "
    "remain 100% intact."
)

add_heading_styled(doc, "3.4 Examiner Deletion Safeguards & Integrity Constraints", level=2)
add_p(doc, 
    "DEVS enforces strict relational database integrity constraints to protect official academic records:"
)
add_bullet(doc, 
    "The system strictly prohibits an administrator from deleting their own currently logged-in account.",
    bold_prefix="Self-Deletion Prevention: "
)
add_bullet(doc, 
    "If an examiner has any answer scripts assigned to them (whether Pending, In Progress, or Submitted), the system blocks deletion and displays an error message: "
    "'Cannot delete staff. They are assigned to X answer scripts. Deactivate the account or reassign scripts first.' "
    "This prevents accidental orphan records and preserves official evaluation audit histories.",
    bold_prefix="Orphan Assignment Safeguard: "
)


# ------------------------------------------------------------------------------
# SECTION 4: EXAMINATION SESSIONS & DYNAMIC QUESTION PATTERN SETUP
# ------------------------------------------------------------------------------
doc.add_page_break()
add_heading_styled(doc, "Section 4: Examination Cycles & Dynamic Question Pattern Setup", level=1)

add_heading_styled(doc, "4.1 Creating Examination Cycles", level=2)
add_p(doc, "Navigate to Management -> Examinations -> '+ Create Examination'. Configure the examination cycle details:")
add_bullet(doc, "Full descriptive title (e.g. 'Semester End Theory Examinations - Nov/Dec 2026').", bold_prefix="Examination Name: ")
add_bullet(doc, "Format YYYY-YYYY (e.g. '2025-2026').", bold_prefix="Academic Year: ")
add_bullet(doc, "Semester level (e.g. 'Odd Semester / Semester 5').", bold_prefix="Semester: ")
add_bullet(doc, "Regular, Arrear, Supplementary, or Re-valuation.", bold_prefix="Examination Type: ")
add_bullet(doc, "Calendar valuation period. The system enforces that End Date cannot be earlier than Start Date.", bold_prefix="Start & End Date: ")
add_bullet(doc, "DRAFT (planning), ACTIVE (live valuation), or COMPLETED (archived session).", bold_prefix="Status: ")

add_heading_styled(doc, "4.2 Subject Management & Maximum Marks", level=2)
add_p(doc, "Navigate to Management -> Subjects List -> '+ Add Subject'. Enter:")
add_bullet(doc, "Unique institutional subject code (e.g. CS301). Automatically converted to uppercase.", bold_prefix="Subject Code: ")
add_bullet(doc, "Full official subject title (e.g. Database Management Systems).", bold_prefix="Subject Name: ")
add_bullet(doc, "Department owning the curriculum.", bold_prefix="Department: ")
add_bullet(doc, "Total maximum marks possible for the paper (e.g. 100.00).", bold_prefix="Maximum Total Marks: ")

add_heading_styled(doc, "4.3 Dynamic Question Pattern Configuration (Bloom's Taxonomy)", level=2)
add_p(doc, 
    "DEVS never hardcodes question patterns. Every subject curriculum has an independent question blueprint categorized under "
    "Bloom's Taxonomy cognitive levels:"
)
add_bullet(doc, "Lower Order Thinking (LOT) [Green Badge]: Knowledge recall, definitions, objective questions (e.g. Q1–Q20, 1 mark each).", bold_prefix="1. LOT: ")
add_bullet(doc, "Middle Order Thinking (MOT) [Amber Badge]: Conceptual comprehension, analytical explanations, numerical problems (e.g. Q21–Q27, 10 marks each).", bold_prefix="2. MOT: ")
add_bullet(doc, "Higher Order Thinking (HOT) [Purple Badge]: Synthesis, architectural design, complex problem solving, case studies (e.g. Q28, 10 marks).", bold_prefix="3. HOT: ")

add_heading_styled(doc, "4.4 Sequential 1-Click Batch Question Generator", level=2)
add_p(doc, 
    "Rather than adding 28 questions individually, administrators can use the Batch Question Generator "
    "(Menu: Question Patterns -> Manage Subject -> 'Batch Generate'):"
)
add_bullet(doc, "Select Category (LOT, MOT, or HOT).", bold_prefix="Step 1: ")
add_bullet(doc, "Enter Prefix: 'Q' (or leave blank).", bold_prefix="Step 2: ")
add_bullet(doc, "Enter Start Number and End Number (e.g. Start 1, End 20 generates Q1 through Q20).", bold_prefix="Step 3: ")
add_bullet(doc, "Enter Maximum Marks Each (e.g. 1.00 or 10.00).", bold_prefix="Step 4: ")
add_bullet(doc, "Click 'Generate Question Block ->'. The system instantly creates all 20 questions in order.", bold_prefix="Step 5: ")

add_callout(doc, 
    "The total marks of all configured questions in a subject should match or accommodate the configured Maximum Total Marks of the subject. "
    "DEVS verifies during final evaluation that a student's grand total cannot exceed the subject's maximum total marks.",
    title="QUESTION BLUEPRINT AUDIT RULE",
    callout_type="info"
)


# ------------------------------------------------------------------------------
# SECTION 5: EXAMINER ASSIGNMENT & SCANNED SCRIPT INGESTION
# ------------------------------------------------------------------------------
doc.add_page_break()
add_heading_styled(doc, "Section 5: Examiner Assignment & Scanned Script Ingestion", level=1)

add_heading_styled(doc, "5.1 Overview of Assignment Workflows", level=2)
add_p(doc, 
    "Answer scripts can be routed to examiners using two primary methods, plus a quick single-script upload modal:"
)

add_heading_styled(doc, "5.2 Method 1: Manual Assignment with Student Multi-Selection", level=2)
add_bullet(doc, "Navigate to Valuation Workflow -> Script Assignments.", bold_prefix="Step 1: ")
add_bullet(doc, "In the top toolbar, click '+ Assign Scripts' (URL: /valuation/assignments/create/).", bold_prefix="Step 2: ")
add_bullet(doc, "Select the Examination Session from the dropdown.", bold_prefix="Step 3: ")
add_bullet(doc, "Select the Subject Course from the dropdown.", bold_prefix="Step 4: ")
add_bullet(doc, "Select the Assigned Examiner (displays examiner name, staff ID, and department).", bold_prefix="Step 5: ")
add_bullet(doc, "In the 'Select Students to Assign' container, pick the student answer scripts to route to this faculty member. Use the search input box to filter by register number or department, or click 'Select All' to select all filtered students at once.", bold_prefix="Step 6: ")
add_bullet(doc, "Click 'Assign Selected Scripts ->'.", bold_prefix="Step 7: ")
add_bullet(doc, 
    "The system creates ScriptAssignment records in status PENDING. If any selected student was already assigned for this "
    "subject in this exam, DEVS automatically skips the duplicate and displays a warning notification specifying which register "
    "numbers were bypassed.",
    bold_prefix="Result: "
)

add_heading_styled(doc, "5.3 Method 2: Batch Upload of Scanned Answer Scripts (ADF Scanner)", level=2)
add_p(doc, 
    "For high-volume examinations where scripts are digitized using high-speed Automatic Document Feeder (ADF) scanners, "
    "administrators can ingest all scripts in bulk (Menu: Valuation Workflow -> Upload Answer Scripts):"
)
add_bullet(doc, "Select the Examination Session and Subject Course.", bold_prefix="Step 1: ")
add_bullet(doc, "(Optional) Select an Examiner if you wish to automatically create assignments for any newly ingested scripts.", bold_prefix="Step 2: ")
add_bullet(doc, 
    "Choose your file source:\n"
    "• Option A: Multiple individual PDF booklets selected directly from your desktop.\n"
    "• Option B: A single compressed .ZIP archive containing all scanned PDFs from the scanner.",
    bold_prefix="Step 3: "
)
add_bullet(doc, "Click 'Upload & Ingest Scripts'.", bold_prefix="Step 4: ")
add_bullet(doc, 
    "The automated ingestion engine inspects every filename, extracts the student register number (e.g. from 714021104001.pdf "
    "or script_714021104001_CS301.pdf), links the PDF directly to the student's assignment, and rasterizes pages for the interactive "
    "dual-pane valuation swiper.",
    bold_prefix="Engine Execution: "
)

add_heading_styled(doc, "5.4 Method 3: Quick Single Script PDF Upload & Replacement", level=2)
add_p(doc, 
    "In the Script Assignments table (Menu: Valuation Workflow -> Script Assignments), each row displays the student's script attachment status:\n"
    "• 'No PDF' [Amber Badge]: Click '+ Upload PDF' to open the instant upload modal, select the student's scanned PDF, and submit.\n"
    "• 'PDF Attached' [Green Badge]: Click the link to preview the PDF in a new tab, or click 'Replace' to upload a rescanned copy."
)

add_callout(doc, 
    "Safeguard on Submitted Scripts: Once an examiner completes and submits an evaluation (status SUBMITTED), DEVS locks the assignment. "
    "The system prevents uploading or replacing scanned PDFs on submitted assignments to guarantee that evidence cannot be tampered with. "
    "If a rescanned script is legally required, an administrator must reopen the evaluation first with audit remarks.",
    title="TAMPER-PROOF SCRIPT LOCKING",
    callout_type="warning"
)


# ------------------------------------------------------------------------------
# SECTION 6: VALUATION MONITORING, SCRUTINY REOPENING & ACADEMIC REPORTS
# ------------------------------------------------------------------------------
doc.add_page_break()
add_heading_styled(doc, "Section 6: Valuation Monitoring, Reopening & Academic Reports", level=1)

add_heading_styled(doc, "6.1 Real-Time Valuation Monitoring Console", level=2)
add_p(doc, 
    "Navigate to Valuation Workflow -> Valuation Monitoring (URL: /valuation/monitoring/). This console provides live oversight of all answer scripts "
    "across the institution. The status counters at the top display Total Assigned, Submitted (Locked), In Progress (Draft), and Pending."
)
add_p(doc, "The monitoring table displays student register number, subject code, assigned examiner, submission timestamp, and current grand total.")

add_heading_styled(doc, "6.2 Understanding the Examiner Marks Entry Interface", level=2)
add_p(doc, 
    "Examiners evaluate scripts via the dynamic marks entry portal (Menu: Examiner Workspace -> My Assigned Scripts -> 'Evaluate'):"
)
add_bullet(doc, "The scanned answer booklet is displayed on the left pane with zoom, page swiper, page-jump chips, and native PDF toggle.", bold_prefix="Dual-Pane View: ")
add_bullet(doc, "The right pane dynamically displays question inputs organized into LOT, MOT, and HOT tabs with maximum marks badges.", bold_prefix="Categorized Questions: ")
add_bullet(doc, "As marks are typed, client-side JavaScript instantly calculates category subtotals and the Grand Total.", bold_prefix="Real-Time Calculation: ")
add_bullet(doc, "Input boxes turn red and show error tooltips if entered marks are negative or exceed the question's maximum marks.", bold_prefix="Boundary Validation: ")
add_bullet(doc, "Examiners can click 'Save Evaluation Draft' at any time. Status transitions to IN_PROGRESS without locking.", bold_prefix="Draft Saving: ")
add_bullet(doc, "Examiners confirm subtotals and commit. Status transitions to SUBMITTED, Summary is saved, and interface permanently locks.", bold_prefix="Final Submission: ")

add_heading_styled(doc, "6.3 How to Reopen a Submitted Evaluation for Scrutiny", level=2)
add_p(doc, 
    "In institutional valuation, scrutiny committees or student revaluation requests may require an evaluation to be unlocked. "
    "Only Administrators have the authority to reopen submitted evaluations:"
)
add_bullet(doc, "Navigate to Valuation Workflow -> Valuation Monitoring.", bold_prefix="Step 1: ")
add_bullet(doc, "Filter by status 'Submitted' or search for the student's register number.", bold_prefix="Step 2: ")
add_bullet(doc, "In the Actions column on the right, click the orange button labeled 'Reopen Evaluation'.", bold_prefix="Step 3: ")
add_bullet(doc, 
    "The Reopen Evaluation justification form will open (URL: /valuation/monitoring/<id>/reopen/). Enter a detailed explanation in the "
    "'Audit Justification Remarks' box (e.g. 'Scrutiny Committee Re-check requested by CoE: discrepancy identified in Q24 mark total').",
    bold_prefix="Step 4: "
)
add_bullet(doc, "Click 'Confirm & Reopen Evaluation'.", bold_prefix="Step 5: ")
add_bullet(doc, 
    "The assignment status is atomically reset from SUBMITTED back to IN_PROGRESS. An immutable record is created in the "
    "EvaluationAuditLog containing the administrator's username, action REOPENED, the justification remarks, and exact timestamp. "
    "The assigned examiner can now edit and re-submit the marks.",
    bold_prefix="Expected Result: "
)

add_heading_styled(doc, "6.4 Generating Academic Progress Reports", level=2)
add_p(doc, "Navigate to Reports & Analytics -> Progress Reports (URL: /reports/progress/). Filter by examination session to view three comprehensive progress tables:")
add_bullet(doc, "Session name, academic year, total scripts, submitted count, in-progress count, pending count, and percentage completion bar.", bold_prefix="1. Examination-Wise Progress: ")
add_bullet(doc, "Subject code, subject name, department, total scripts, and subject-level completion percentage.", bold_prefix="2. Subject-Wise Progress: ")
add_bullet(doc, "Faculty examiner name, staff ID, department, assigned script count, and faculty submission rate.", bold_prefix="3. Examiner-Wise Progress: ")

add_heading_styled(doc, "6.5 Student Valuation Mark Sheets & One-Click CSV Export", level=2)
add_p(doc, 
    "Navigate to Reports & Analytics -> Valuation Mark Sheets (URL: /reports/marksheet/). This table compiles finalized student marks across "
    "the institution, displaying:\n"
    "• Register Number and Student Name\n"
    "• Department and Subject Code\n"
    "• Lower Order Thinking Total (LOT)\n"
    "• Middle Order Thinking Total (MOT)\n"
    "• Higher Order Thinking Total (HOT)\n"
    "• Grand Total and Maximum Marks\n"
    "• Valuation Status and Assigned Examiner"
)

add_p(doc, 
    "Exporting for Official College Records: Click the orange button labeled 'Export to CSV' in the top-right toolbar. The system generates "
    "and downloads a timestamped spreadsheet named devs_marksheet_report_YYYYMMDD_HHMMSS.csv containing official academic grades ready for "
    "college records, result publication, and university submission."
)


# ------------------------------------------------------------------------------
# SECTION 7: COMPLETE OPERATIONAL CHECKLIST & ADMINISTRATOR BEST PRACTICES
# ------------------------------------------------------------------------------
doc.add_page_break()
add_heading_styled(doc, "Section 7: Complete End-to-End Operational Checklist", level=1)

add_heading_styled(doc, "7.1 Chronological Master Workflow Checklist", level=2)
add_p(doc, "Follow this ordered sequence for every examination valuation cycle:")

check_table = doc.add_table(rows=8, cols=4)
check_widths = [0.8, 1.8, 2.5, 1.4]
check_data = [
    ("Phase", "Action / Milestone", "Application Navigation & Specific Tools Used", "Success Verification"),
    ("Phase 1", "Configure Examination Cycle", "Management -> Examinations -> + Create Examination", "Exam displays status 'ACTIVE'."),
    ("Phase 2", "Configure Subjects & Max Marks", "Management -> Subjects List -> + Add Subject", "Subject codes created (e.g. CS301)."),
    ("Phase 3", "Setup Question Blueprints", "Question Patterns -> Manage Subject -> Batch Generate", "Questions sum matches paper max marks."),
    ("Phase 4", "Register Faculty Examiners", "Management -> Staff & Examiners -> + Add New Faculty", "Faculty accounts Active with staff IDs."),
    ("Phase 5", "Ingest Student Roster", "Management -> Student Records -> Bulk Upload (CSV/Excel)", "Students enrolled without duplicate errors."),
    ("Phase 6", "Assign Scripts to Examiners", "Valuation Workflow -> Script Assignments -> + Assign Scripts", "Scripts routed to examiners in PENDING state."),
    ("Phase 7", "Upload Scanned PDF Booklets", "Valuation Workflow -> Upload Answer Scripts (ZIP/PDF)", "Booklets linked; 'PDF Attached' displayed."),
]
for r_idx, (c1, c2, c3, c4) in enumerate(check_data):
    check_table.cell(r_idx, 0).paragraphs[0].add_run(c1)
    check_table.cell(r_idx, 1).paragraphs[0].add_run(c2)
    check_table.cell(r_idx, 2).paragraphs[0].add_run(c3)
    check_table.cell(r_idx, 3).paragraphs[0].add_run(c4)
format_table(check_table, check_widths, header_bg="1B365D", alt_bg="F8FAFC")

add_heading_styled(doc, "7.2 Common Mistakes & Troubleshooting Matrix", level=2)

trouble_table = doc.add_table(rows=6, cols=3)
trouble_widths = [1.8, 2.3, 2.4]
trouble_data = [
    ("Identified Problem / Error", "Root Cause in Application", "Recommended Administrator Correction"),
    ("Student CSV upload fails with 'missing required columns'", "Spreadsheet header names do not match expected column names.", "Ensure columns are named: Register Number, Student Name, Department, Course, Year, Semester (or download sample template)."),
    ("Cannot assign script: 'Duplicate assignment skipped'", "Student is already assigned to this subject in this exam cycle.", "Check Script Assignments filter. A student can only have one assignment per subject per examination session."),
    ("Cannot delete faculty examiner", "Examiner currently has assigned answer scripts in the database.", "Deactivate the examiner account instead of deleting, or delete/reassign their scripts first."),
    ("Cannot upload scanned PDF: 'Evaluation already submitted'", "The assignment is finalized and locked (status SUBMITTED).", "If script replacement is legally required by scrutiny, go to Valuation Monitoring -> Reopen Evaluation with audit justification."),
    ("Examiner cannot submit: 'Grand Total exceeds maximum'", "Sum of entered marks exceeds the subject's maximum total marks.", "Instruct examiner to verify entered question marks against the question paper and adjust arithmetic errors."),
]
for r_idx, (c1, c2, c3) in enumerate(trouble_data):
    trouble_table.cell(r_idx, 0).paragraphs[0].add_run(c1)
    trouble_table.cell(r_idx, 1).paragraphs[0].add_run(c2)
    trouble_table.cell(r_idx, 2).paragraphs[0].add_run(c3)
format_table(trouble_table, trouble_widths, header_bg="EA580C", alt_bg="FFF7ED")

add_heading_styled(doc, "7.3 Summary of Expected System Outputs", level=2)
add_bullet(doc, "Enrolled student records appear instantly in Student Records and become available in the Script Assignment picker.", bold_prefix="After Student Upload: ")
add_bullet(doc, "Assigned scripts immediately appear in the examiner's personal dashboard; other examiners cannot see them.", bold_prefix="After Script Assignment: ")
add_bullet(doc, "Scanned PDF is accessible via the dual-pane booklet viewer and swiper tool during evaluation.", bold_prefix="After PDF Upload: ")
add_bullet(doc, "EvaluationSummary record is saved, audit log is written, and marks entry form is permanently locked to read-only.", bold_prefix="After Final Submission: ")
add_bullet(doc, "Status resets to IN_PROGRESS, remarks are logged in audit trail, and examiner can edit and resubmit marks.", bold_prefix="After Administrative Reopening: ")
add_bullet(doc, "Generates formatted .CSV spreadsheet matching all active filters with complete student marks breakdown.", bold_prefix="After Mark Sheet Export: ")

# Save document
workspace_path = r"c:\Users\ELCOT\Documents\Projects\DEVS\DEVS_Administrative_Workflow_Documentation.docx"
artifact_dir = r"C:\Users\ELCOT\.gemini\antigravity\brain\917f4fa2-5a3c-4d05-8353-e5a65766ca06"
artifact_path = os.path.join(artifact_dir, "DEVS_Administrative_Workflow_Documentation.docx")

doc.save(workspace_path)
print(f"Saved to workspace: {workspace_path}")

doc.save(artifact_path)
print(f"Saved to artifact dir: {artifact_path}")
