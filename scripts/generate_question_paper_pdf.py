import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas
from reportlab.graphics.shapes import Drawing, Rect, Circle, String, Group, Polygon, Line

class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute and draw total page numbers,
    running headers, and running footers with no text overlap.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_decorations(self, num_pages):
        self.saveState()
        width, height = self._pagesize

        # Running Header on pages 2, 3, 4, ...
        if self._pageNumber > 1:
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(colors.HexColor('#1e293b'))
            self.drawString(36, height - 24, "CS301: DATABASE MANAGEMENT SYSTEMS & DISTRIBUTED DATA ARCHITECTURE")
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor('#64748b'))
            self.drawRightString(width - 36, height - 24, "QP CODE: CS301-2026-REG | SET: A")
            self.setStrokeColor(colors.HexColor('#94a3b8'))
            self.setLineWidth(0.75)
            self.line(36, height - 28, width - 36, height - 28)

        # Running Footer on all pages (carefully positioned to prevent text overlap)
        self.setStrokeColor(colors.HexColor('#94a3b8'))
        self.setLineWidth(0.75)
        self.line(36, 32, width - 36, 32)

        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor('#64748b'))
        self.drawString(36, 20, "Metropolitan Inst. of Tech. – CoE")
        self.drawCentredString(width / 2, 20, "CONFIDENTIAL · OFFICIAL EVALUATION TEST QUESTION PAPER")
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor('#0f172a'))
        self.drawRightString(width - 36, 20, f"Page {self._pageNumber} of {num_pages}")

        self.restoreState()


def get_institutional_crest():
    d = Drawing(44, 44)
    # Outer circle
    d.add(Circle(22, 22, 21, fillColor=colors.HexColor('#1e3a8a'), strokeColor=colors.HexColor('#0f172a'), strokeWidth=1))
    d.add(Circle(22, 22, 18, fillColor=colors.HexColor('#ffffff'), strokeColor=colors.HexColor('#1e3a8a'), strokeWidth=0.8))
    d.add(Circle(22, 22, 15, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#94a3b8'), strokeWidth=0.5))
    # Shield in center
    d.add(Polygon([15, 27, 29, 27, 29, 19, 22, 14, 15, 19], fillColor=colors.HexColor('#1e3a8a'), strokeColor=None))
    # Crest Text
    d.add(String(22, 18, 'MIT', fontName='Helvetica-Bold', fontSize=6.5, textAnchor='middle', fillColor=colors.HexColor('#ffffff')))
    return d

def get_barcode_drawing():
    d = Drawing(65, 36)
    d.add(Rect(0, 0, 65, 36, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#cbd5e1'), strokeWidth=0.5))
    # Draw barcode bars
    bars = [1, 2, 1, 3, 1, 2, 1, 1, 2, 1, 3, 1, 2, 1, 1, 2, 1, 2, 3, 1]
    x = 4
    for b in bars:
        d.add(Rect(x, 10, b, 20, fillColor=colors.HexColor('#0f172a'), strokeColor=None))
        x += b + 1.5
    d.add(String(32.5, 2, "*CS301-A*", fontName='Courier-Bold', fontSize=5.5, textAnchor='middle', fillColor=colors.HexColor('#0f172a')))
    return d

def create_exam_paper_pdf(output_path):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=38,
        title="CS301_Exam_Question_Paper_Nov2026",
        author="Office of the Controller of Examinations",
        subject="Database Management Systems & Distributed Data Architecture"
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_univ = ParagraphStyle(
        'UnivTitle',
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=13,
        alignment=1,
        textColor=colors.HexColor('#0f172a')
    )
    subtitle_univ = ParagraphStyle(
        'UnivSub',
        fontName='Helvetica',
        fontSize=7.5,
        leading=9.5,
        alignment=1,
        textColor=colors.HexColor('#475569')
    )
    exam_title = ParagraphStyle(
        'ExamTitle',
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=12,
        alignment=1,
        textColor=colors.HexColor('#1e3a8a')
    )
    meta_label = ParagraphStyle(
        'MetaLabel',
        fontName='Helvetica-Bold',
        fontSize=7.8,
        leading=9.8,
        textColor=colors.HexColor('#0f172a')
    )
    meta_val = ParagraphStyle(
        'MetaVal',
        fontName='Helvetica',
        fontSize=7.8,
        leading=9.8,
        textColor=colors.HexColor('#1e293b')
    )
    meta_val_bold = ParagraphStyle(
        'MetaValBold',
        fontName='Helvetica-Bold',
        fontSize=7.8,
        leading=9.8,
        textColor=colors.HexColor('#0f172a')
    )
    section_banner = ParagraphStyle(
        'SectionBanner',
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.HexColor('#ffffff')
    )
    q_num_style = ParagraphStyle(
        'QNum',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor('#0f172a')
    )
    q_text_style = ParagraphStyle(
        'QText',
        fontName='Helvetica',
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor('#1e293b')
    )
    q_text_bold = ParagraphStyle(
        'QTextBold',
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor('#0f172a')
    )
    q_code_style = ParagraphStyle(
        'QCode',
        fontName='Courier',
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#0f172a')
    )
    q_meta_style = ParagraphStyle(
        'QMeta',
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        alignment=2,
        textColor=colors.HexColor('#1e3a8a')
    )
    q_submeta_style = ParagraphStyle(
        'QSubMeta',
        fontName='Helvetica',
        fontSize=6.5,
        leading=8.5,
        alignment=2,
        textColor=colors.HexColor('#64748b')
    )
    inst_item = ParagraphStyle(
        'InstItem',
        fontName='Helvetica',
        fontSize=7.2,
        leading=9.2,
        textColor=colors.HexColor('#334155')
    )
    table_cell = ParagraphStyle(
        'TableCell',
        fontName='Helvetica',
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#1e293b')
    )
    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#0f172a')
    )
    table_cell_center = ParagraphStyle(
        'TableCellCenter',
        fontName='Helvetica',
        fontSize=7.5,
        leading=9.5,
        alignment=1,
        textColor=colors.HexColor('#1e293b')
    )
    table_cell_center_bold = ParagraphStyle(
        'TableCellCenterBold',
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=9.5,
        alignment=1,
        textColor=colors.HexColor('#0f172a')
    )

    story = []

    # ==========================================
    # 1. INSTITUTIONAL HEADER & LOGO
    # ==========================================
    crest = get_institutional_crest()
    barcode = get_barcode_drawing()

    header_text_cells = [
        Paragraph("<b>METROPOLITAN INSTITUTE OF TECHNOLOGY &amp; HIGHER SCIENCES</b>", title_univ),
        Paragraph("<i>(An Autonomous Institution Affiliated to Central Technical University &bull; Approved by AICTE &bull; Accredited 'A++' Grade by NAAC)</i>", subtitle_univ),
        Paragraph("<b>OFFICE OF THE CONTROLLER OF EXAMINATIONS</b>", ParagraphStyle('SubCE', fontName='Helvetica-Bold', fontSize=8, leading=10, alignment=1, textColor=colors.HexColor('#0f172a'))),
        Paragraph("<b>END SEMESTER DEGREE THEORY EXAMINATIONS &ndash; NOVEMBER / DECEMBER 2026</b>", exam_title),
    ]

    header_table_data = [
        [crest, header_text_cells, barcode]
    ]
    t_header = Table(header_table_data, colWidths=[48, 424, 68])
    t_header.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (0,0), 'CENTER'),
        ('ALIGN', (2,0), (2,0), 'CENTER'),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
        ('LEFTPADDING', (0,0), (-1,-1), 1),
        ('RIGHTPADDING', (0,0), (-1,-1), 1),
    ]))
    story.append(t_header)
    story.append(Spacer(1, 4))

    # ==========================================
    # 2. COURSE & EXAMINATION METADATA TABLE
    # ==========================================
    meta_table_data = [
        [
            Paragraph("Degree / Branch:", meta_label),
            Paragraph("B.E. Computer Science and Engineering / B.Tech Information Technology", meta_val),
            Paragraph("Semester / Regulation:", meta_label),
            Paragraph("V Semester / Regulations 2022 (CBCS)", meta_val),
        ],
        [
            Paragraph("Subject Code &amp; Title:", meta_label),
            Paragraph("<b>CS301 &ndash; DATABASE MANAGEMENT SYSTEMS &amp; DISTRIBUTED DATA ARCHITECTURE</b>", meta_val),
            Paragraph("Date &amp; Session:", meta_label),
            Paragraph("28.11.2026 / FN (09:30 AM &ndash; 12:30 PM)", meta_val),
        ],
        [
            Paragraph("Time Allowed:", meta_label),
            Paragraph("<b>3 Hours (180 Minutes)</b>", meta_val_bold),
            Paragraph("Maximum Marks:", meta_label),
            Paragraph("<b>100 Marks</b>", meta_val_bold),
        ],
        [
            Paragraph("Question Paper Code:", meta_label),
            Paragraph("<b>CS301-NOV26-7841</b>", meta_val_bold),
            Paragraph("Question Paper Set:", meta_label),
            Paragraph("<b>SET &ndash; A</b> (Regular / Autonomous)", meta_val_bold),
        ]
    ]
    t_meta = Table(meta_table_data, colWidths=[105, 195, 110, 130])
    t_meta.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#64748b')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor('#f8fafc')),
        ('BACKGROUND', (2,0), (2,-1), colors.HexColor('#f8fafc')),
        ('TOPPADDING', (0,0), (-1,-1), 2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 4))

    # ==========================================
    # 3. CANDIDATE REGISTRATION NUMBER BOX (12 SQUARES)
    # ==========================================
    # Generate 12 distinct square cells for the student's register number
    reg_squares_data = [["" for _ in range(12)]]
    t_reg_squares = Table(reg_squares_data, colWidths=[13]*12, rowHeights=[15])
    t_reg_squares.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.8, colors.HexColor('#0f172a')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#0f172a')),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#ffffff')),
    ]))

    reg_outer_data = [
        [
            Paragraph("<b>REGISTER NUMBER:</b>", meta_label),
            t_reg_squares,
            Paragraph("<b>Seat / Desk No:</b>", meta_label),
            Paragraph("_______________", meta_val),
            Paragraph("<b>Invigilator Sign:</b>", meta_label),
            Paragraph("_______________", meta_val),
        ]
    ]
    t_reg_outer = Table(reg_outer_data, colWidths=[110, 165, 80, 65, 70, 50])
    t_reg_outer.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#0f172a')),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f1f5f9')),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ('LEFTPADDING', (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(t_reg_outer)
    story.append(Spacer(1, 4))

    # ==========================================
    # 4. BLUEPRINT / MARKS MATRIX TABLE
    # ==========================================
    blueprint_data = [
        [
            Paragraph("Part", table_cell_center_bold),
            Paragraph("Cognitive Level / Category", table_cell_bold),
            Paragraph("Bloom's Taxonomy", table_cell_center_bold),
            Paragraph("Questions", table_cell_center_bold),
            Paragraph("Distribution", table_cell_center_bold),
            Paragraph("Max Marks", table_cell_center_bold),
        ],
        [
            Paragraph("<b>Part A</b>", table_cell_center),
            Paragraph("Lower Order Thinking (LOT)", table_cell),
            Paragraph("L1 (Remember), L2 (Understand)", table_cell_center),
            Paragraph("Q1 &ndash; Q20", table_cell_center_bold),
            Paragraph("20 &times; 1 Mark", table_cell_center),
            Paragraph("<b>20.00</b>", table_cell_center_bold),
        ],
        [
            Paragraph("<b>Part B</b>", table_cell_center),
            Paragraph("Middle Order Thinking (MOT)", table_cell),
            Paragraph("L3 (Apply), L4 (Analyze)", table_cell_center),
            Paragraph("Q21 &ndash; Q27", table_cell_center_bold),
            Paragraph("7 &times; 10 Marks", table_cell_center),
            Paragraph("<b>70.00</b>", table_cell_center_bold),
        ],
        [
            Paragraph("<b>Part C</b>", table_cell_center),
            Paragraph("Higher Order Thinking (HOT)", table_cell),
            Paragraph("L5 (Evaluate), L6 (Create)", table_cell_center),
            Paragraph("Q28", table_cell_center_bold),
            Paragraph("1 &times; 10 Marks", table_cell_center),
            Paragraph("<b>10.00</b>", table_cell_center_bold),
        ],
        [
            Paragraph("<b>TOTAL</b>", table_cell_center_bold),
            Paragraph("<b>Comprehensive Subject Valuation Pattern</b>", table_cell_bold),
            Paragraph("<b>All Levels (L1 &ndash; L6)</b>", table_cell_center_bold),
            Paragraph("<b>Q1 &ndash; Q28</b>", table_cell_center_bold),
            Paragraph("<b>28 Questions</b>", table_cell_center_bold),
            Paragraph("<b>100.00</b>", table_cell_center_bold),
        ],
    ]
    t_blueprint = Table(blueprint_data, colWidths=[40, 160, 125, 65, 80, 70])
    t_blueprint.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#1e3a8a')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor('#f1f5f9')),
        ('TOPPADDING', (0,0), (-1,-1), 1.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1.5),
        ('LEFTPADDING', (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_blueprint)
    story.append(Spacer(1, 4))

    # General Instructions Box
    instructions_text = (
        "<b>GENERAL INSTRUCTIONS TO CANDIDATES:</b><br/>"
        "1. Write your 12-digit Register Number in the boxes provided above immediately upon receipt of this question paper.<br/>"
        "2. Answer <b>ALL</b> questions. Part A carries 20 marks, Part B carries 70 marks, and Part C carries 10 marks.<br/>"
        "3. Questions are strictly structured under Bloom's Taxonomy: LOT (Remember/Understand), MOT (Apply/Analyze), and HOT (Evaluate/Create).<br/>"
        "4. Marks allocations and Course Outcome (CO) mappings are explicitly stated against each question for valuation alignment.<br/>"
        "5. State clearly any technical or structural assumptions made in designing schemas, query solutions, and system architectures.<br/>"
        "6. Use of approved non-programmable scientific calculators is permitted. Mobile phones and unauthorized materials are prohibited."
    )
    t_inst = Table([[Paragraph(instructions_text, inst_item)]], colWidths=[540])
    t_inst.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#b91c1c')),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#fffbeb')),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_inst)
    story.append(Spacer(1, 5))

    # Helpers
    def make_banner(title, bg_color):
        t = Table([[Paragraph(f"<b>{title}</b>", section_banner)]], colWidths=[540])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(bg_color)),
            ('TOPPADDING', (0,0), (-1,-1), 2.5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
            ('LEFTPADDING', (0,0), (-1,-1), 6),
            ('RIGHTPADDING', (0,0), (-1,-1), 6),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return t

    def make_q_table(q_rows):
        table_rows = []
        for q_no, q_content, marks, meta in q_rows:
            p_no = Paragraph(f"<b>{q_no}</b>", q_num_style)
            p_marks = Paragraph(f"<b>[{marks}]</b>", q_meta_style)
            p_sub = Paragraph(meta, q_submeta_style)
            right_cell = [p_marks, p_sub]
            table_rows.append([p_no, q_content, right_cell])

        t = Table(table_rows, colWidths=[30, 440, 70])
        style = [
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
            ('LEFTPADDING', (0,0), (-1,-1), 2),
            ('RIGHTPADDING', (0,0), (-1,-1), 2),
            ('LINEBELOW', (0,0), (-1,-1), 0.4, colors.HexColor('#e2e8f0')),
        ]
        t.setStyle(TableStyle(style))
        return t

    # ==========================================
    # 5. PART A: LOWER ORDER THINKING (LOT)
    # Q1 to Q8 on Page 1
    # ==========================================
    story.append(make_banner("PART – A: LOWER ORDER THINKING (LOT) &bull; Q1 to Q20 &bull; (20 &times; 1 = 20 Marks)", "#047857"))
    story.append(Spacer(1, 3))

    part_a_q1_8 = [
        ("Q1", Paragraph("Define <b>Primary Key</b> and distinguish it from a <b>Unique Key</b> constraint in relational database tables.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L1"),
        ("Q2", Paragraph("State the functional role of <b>Data Definition Language (DDL)</b> and list four standard DDL commands.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L1"),
        ("Q3", Paragraph("State the fundamental requirement for a relation to satisfy <b>First Normal Form (1NF)</b> regarding attribute domains.", q_text_style), "1 Mark", "LOT &bull; CO2 &bull; L1"),
        ("Q4", Paragraph("Enumerate the four <b>ACID properties</b> of transaction management and state their core protective functions.", q_text_style), "1 Mark", "LOT &bull; CO3 &bull; L1"),
        ("Q5", Paragraph("Differentiate between <b>TRUNCATE</b> and <b>DROP</b> operations in SQL with respect to table schema and rollback capability.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L2"),
        ("Q6", Paragraph("What is a <b>Foreign Key</b>? Explain how it enforces referential integrity across related parent and child tables.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L2"),
        ("Q7", Paragraph("Define <b>Functional Dependency</b> (X &rarr; Y). Under what formal condition is a dependency considered trivial?", q_text_style), "1 Mark", "LOT &bull; CO2 &bull; L1"),
        ("Q8", Paragraph("What is an <b>Index</b> in DBMS? Distinguish between a <b>Dense Index</b> and a <b>Sparse Index</b>.", q_text_style), "1 Mark", "LOT &bull; CO4 &bull; L2"),
    ]
    story.append(make_q_table(part_a_q1_8))

    # Page Break to Page 2
    story.append(PageBreak())

    # ==========================================
    # PAGE 2: PART A (Q9 - Q20) & PART B (Q21, Q22)
    # ==========================================
    story.append(make_banner("PART – A (Continued): LOWER ORDER THINKING (LOT) &bull; Q9 to Q20", "#047857"))
    story.append(Spacer(1, 3))

    part_a_q9_20 = [
        ("Q9", Paragraph("Write standard ANSI SQL syntax for performing an <b>INNER JOIN</b> between two relations on a common attribute.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L2"),
        ("Q10", Paragraph("Define a <b>Database Transaction</b>. What precise event transitions a transaction into the Committed state?", q_text_style), "1 Mark", "LOT &bull; CO3 &bull; L1"),
        ("Q11", Paragraph("Differentiate between <b>Entity Integrity</b> and <b>Referential Integrity</b> constraints with minimal schema examples.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L2"),
        ("Q12", Paragraph("State <b>Armstrong's Axioms</b> for Reflexivity, Augmentation, and Transitivity governing functional dependencies.", q_text_style), "1 Mark", "LOT &bull; CO2 &bull; L1"),
        ("Q13", Paragraph("What is an <b>SQL View</b>? State two distinct enterprise advantages of deploying database views.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L2"),
        ("Q14", Paragraph("Compare a <b>Clustered Index</b> with a <b>Non-Clustered (Secondary) Index</b> regarding physical disk file arrangement.", q_text_style), "1 Mark", "LOT &bull; CO4 &bull; L2"),
        ("Q15", Paragraph("Explain the purpose and operational benefit of a <b>Checkpoint</b> in Write-Ahead Logging (WAL) recovery.", q_text_style), "1 Mark", "LOT &bull; CO3 &bull; L2"),
        ("Q16", Paragraph("Define <b>Conflict Serializability</b>. Under what exact conditions are two concurrent transaction operations in conflict?", q_text_style), "1 Mark", "LOT &bull; CO3 &bull; L1"),
        ("Q17", Paragraph("Describe the <b>Phantom Read</b> phenomenon and state the ANSI SQL transaction isolation level that eliminates it.", q_text_style), "1 Mark", "LOT &bull; CO3 &bull; L2"),
        ("Q18", Paragraph("Differentiate between <b>Natural Join</b> and <b>Theta Join</b> in formal relational algebra.", q_text_style), "1 Mark", "LOT &bull; CO1 &bull; L2"),
        ("Q19", Paragraph("State the <b>CAP Theorem</b> and explain why distributed networks cannot simultaneously guarantee C, A, and P.", q_text_style), "1 Mark", "LOT &bull; CO5 &bull; L2"),
        ("Q20", Paragraph("Define <b>Database Sharding</b>. Clearly differentiate horizontal partitioning from vertical partitioning.", q_text_style), "1 Mark", "LOT &bull; CO5 &bull; L2"),
    ]
    story.append(make_q_table(part_a_q9_20))
    story.append(Spacer(1, 5))

    # PART B Header
    story.append(make_banner("PART – B: MIDDLE ORDER THINKING (MOT) &bull; Q21 to Q27 &bull; (7 &times; 10 = 70 Marks)", "#b45309"))
    story.append(Spacer(1, 3))

    # Q21
    q21_content = [
        Paragraph("<b>Relational Schema Normalization &amp; Dependency Decomposition:</b>", q_text_bold),
        Paragraph("Given relation <i>R(A, B, C, D, E, F)</i> with set of functional dependencies:<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;<b>F = { A &rarr; BCD, &nbsp; BC &rarr; E, &nbsp; E &rarr; F, &nbsp; D &rarr; A }</b>", q_code_style),
        Paragraph("(a) Compute the attribute closure for each determinant, and identify <b>all candidate keys</b> of <i>R</i>. <i>[3 Marks]</i><br/>"
                  "(b) Determine the <b>highest normal form</b> (1NF, 2NF, 3NF, or BCNF) satisfied by relation <i>R</i>. Justify by identifying all violating dependencies. <i>[3 Marks]</i><br/>"
                  "(c) Decompose <i>R</i> into a collection of <b>3NF relations</b>. Formally verify whether your decomposition is (i) Lossless-Join and (ii) Dependency-Preserving. <i>[4 Marks]</i>", q_text_style)
    ]

    # Q22
    q22_content = [
        Paragraph("<b>Concurrency Control, Conflict Serializability &amp; Locking Protocols:</b>", q_text_bold),
        Paragraph("(a) Consider concurrent schedule <i>S</i> consisting of transactions <i>T<sub>1</sub>, T<sub>2</sub>, T<sub>3</sub></i>:<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;<b>S: R<sub>1</sub>(X), &nbsp; R<sub>2</sub>(Y), &nbsp; W<sub>1</sub>(X), &nbsp; R<sub>3</sub>(X), &nbsp; W<sub>2</sub>(Y), &nbsp; W<sub>3</sub>(X), &nbsp; R<sub>2</sub>(X), &nbsp; W<sub>2</sub>(X)</b><br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(i) Construct the formal <b>Precedence Graph (Serialization Graph)</b> for schedule <i>S</i>. <i>[3 Marks]</i><br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(ii) Prove whether schedule <i>S</i> is conflict serializable. If serializable, deduce the equivalent serial order; if not, identify the conflicting cycle. <i>[3 Marks]</i>", q_text_style),
        Paragraph("(b) Explain the mechanics of <b>Two-Phase Locking (2PL)</b>. Contrast <i>Basic 2PL</i>, <i>Strict 2PL</i>, and <i>Rigorous 2PL</i> in terms of preventing cascading aborts and ensuring strict recoverability. <i>[4 Marks]</i>", q_text_style)
    ]

    part_b_p2 = [
        ("Q21", q21_content, "10 Marks", "MOT &bull; CO2 &bull; L3/L4"),
        ("Q22", q22_content, "10 Marks", "MOT &bull; CO3 &bull; L3/L4"),
    ]
    story.append(make_q_table(part_b_p2))

    # Page Break to Page 3
    story.append(PageBreak())

    # ==========================================
    # PAGE 3: PART B CONTINUED (Q23, Q24, Q25, Q26)
    # ==========================================
    story.append(make_banner("PART – B (Continued): MIDDLE ORDER THINKING (MOT) &bull; Q23 to Q26", "#b45309"))
    story.append(Spacer(1, 3))

    # Q23
    q23_content = [
        Paragraph("<b>Advanced SQL Query Formulation &amp; Relational Algebra:</b>", q_text_bold),
        Paragraph("An enterprise resource planning system maintains the following relational schema (Primary keys underlined):<br/>"
                  "&nbsp;&nbsp;&bull; <b>Employee</b> (<u>emp_id</u>, emp_name, dept_id, salary, hire_date, manager_id)<br/>"
                  "&nbsp;&nbsp;&bull; <b>Department</b> (<u>dept_id</u>, dept_name, location, annual_budget)<br/>"
                  "&nbsp;&nbsp;&bull; <b>Project</b> (<u>proj_id</u>, proj_name, dept_id, budget, deadline)<br/>"
                  "&nbsp;&nbsp;&bull; <b>WorksOn</b> (<u>emp_id</u>, <u>proj_id</u>, hours_assigned, performance_rating)<br/>"
                  "Write robust ANSI SQL queries and corresponding Relational Algebra expressions for:<br/>"
                  "(a) Retrieve employee name, department name, and salary of employees who earn <b>greater than the average salary</b> of their respective department. <i>[3 Marks]</i><br/>"
                  "(b) Find department(s) with the <b>highest cumulative project hours assigned</b> across all projects, reporting department name and total hours. <i>[3 Marks]</i><br/>"
                  "(c) Find the names of all employees who work on <b>every project</b> managed by the 'Research and Development' department (Relational Division operation). <i>[4 Marks]</i>", q_text_style)
    ]

    # Q24
    q24_content = [
        Paragraph("<b>Physical Storage Organization, B+ Tree Index Construction &amp; Dynamic Splitting:</b>", q_text_bold),
        Paragraph("(a) Construct a <b>B+ Tree of order p = 4</b> (where each internal node contains at most 3 search keys and 4 pointers, and leaf nodes contain at most 3 key-pointer pairs). Sequentially insert the following search keys into an initially empty tree:<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;<b>Keys: [ 12, &nbsp; 24, &nbsp; 8, &nbsp; 35, &nbsp; 40, &nbsp; 18, &nbsp; 5, &nbsp; 29, &nbsp; 50, &nbsp; 15 ]</b><br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;Illustrate the intermediate tree structure after each node split, showing leaf sibling pointers. <i>[6 Marks]</i><br/>"
                  "(b) From the resulting B+ Tree constructed in (a), demonstrate the step-by-step deletion of keys <b>24</b> and <b>8</b>. Clearly indicate key borrowing (redistribution) or leaf node merging operations. <i>[4 Marks]</i>", q_text_style)
    ]

    # Q25
    q25_content = [
        Paragraph("<b>Deadlock Detection, Prevention &amp; ARIES Database Recovery Protocol:</b>", q_text_bold),
        Paragraph("(a) In a concurrent DBMS, four transactions <i>T<sub>1</sub>, T<sub>2</sub>, T<sub>3</sub>, T<sub>4</sub></i> request resource locks on items <i>A, B, C, D</i>:<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;&bull; <i>T<sub>1</sub></i> holds exclusive lock on <i>A</i> and requests shared lock on <i>B</i>.<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;&bull; <i>T<sub>2</sub></i> holds exclusive lock on <i>B</i> and requests exclusive lock on <i>C</i>.<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;&bull; <i>T<sub>3</sub></i> holds exclusive lock on <i>C</i> and requests shared lock on <i>D</i>.<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;&bull; <i>T<sub>4</sub></i> holds exclusive lock on <i>D</i> and requests exclusive lock on <i>A</i>.<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(i) Construct the <b>Wait-For Graph (WFG)</b> and verify deadlock occurrence. <i>[2.5 Marks]</i><br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(ii) Contrast the <b>Wait-Die</b> and <b>Wound-Wait</b> non-preemptive deadlock prevention schemes using transaction timestamps. <i>[2.5 Marks]</i><br/>"
                  "(b) Explain the <b>ARIES Recovery Algorithm</b>. Detail the actions performed during the three phases: <b>Analysis</b>, <b>Redo (Repeating History)</b>, and <b>Undo</b> with Compensation Log Records (CLRs). <i>[5 Marks]</i>", q_text_style)
    ]

    # Q26
    q26_content = [
        Paragraph("<b>Relational Query Optimization, Heuristics &amp; Join Cost Estimation:</b>", q_text_bold),
        Paragraph("(a) Given relational algebra query expression:<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;<b>&sigma;<sub>salary &gt; 75000 &and; dept_name = 'AI'</sub> ( Employee |X|<sub>Employee.dept_id = Department.dept_id</sub> Department )</b><br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(i) Draw the initial canonical relational algebra query tree. <i>[2 Marks]</i><br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(ii) Apply heuristic optimization transformation rules (pushing selections down, pushing projections) to draw the optimized final query execution plan. <i>[3 Marks]</i><br/>"
                  "(b) Consider two database relations: <i>R</i> with <i>|R| = 10,000</i> disk pages and <i>S</i> with <i>|S| = 2,000</i> disk pages. The available main memory buffer pool has <i>M = 52</i> frames.<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;Calculate the exact total disk page I/O cost for evaluating the join of <i>R</i> and <i>S</i> using:<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(i) Block Nested Loop Join (with <i>S</i> as outer relation).<br/>"
                  "&nbsp;&nbsp;&nbsp;&nbsp;(ii) Sort-Merge Join (assuming neither table is pre-sorted). <i>[5 Marks]</i>", q_text_style)
    ]

    part_b_p3 = [
        ("Q23", q23_content, "10 Marks", "MOT &bull; CO1 &bull; L3/L4"),
        ("Q24", q24_content, "10 Marks", "MOT &bull; CO4 &bull; L3/L4"),
        ("Q25", q25_content, "10 Marks", "MOT &bull; CO3 &bull; L3/L4"),
        ("Q26", q26_content, "10 Marks", "MOT &bull; CO4 &bull; L3/L4"),
    ]
    story.append(make_q_table(part_b_p3))

    # Page Break to Page 4
    story.append(PageBreak())

    # ==========================================
    # PAGE 4: PART B (Q27) & PART C (Q28) & CO TABLE
    # ==========================================
    story.append(make_banner("PART – B (Continued): MIDDLE ORDER THINKING (MOT) &bull; Q27", "#b45309"))
    story.append(Spacer(1, 3))

    # Q27
    q27_content = [
        Paragraph("<b>Enterprise Storage Architectures &amp; Distributed Concurrency Control:</b>", q_text_bold),
        Paragraph("(a) Compare <b>RAID Levels 0, 1, 5, and 10 (1+0)</b> across four criteria: storage capacity efficiency, data redundancy mechanism, random write penalty, and resilience against multiple drive failures. <i>[5 Marks]</i><br/>"
                  "(b) In distributed database transaction processing, contrast <b>Centralized 2PL</b>, <b>Primary Copy 2PL</b>, and <b>Distributed 2PL</b> protocols with respect to message complexity, central coordinator bottleneck vulnerability, and network site autonomy. <i>[5 Marks]</i>", q_text_style)
    ]

    part_b_p4 = [
        ("Q27", q27_content, "10 Marks", "MOT &bull; CO5 &bull; L3/L4"),
    ]
    story.append(make_q_table(part_b_p4))
    story.append(Spacer(1, 4))

    # PART C Banner
    story.append(make_banner("PART – C: HIGHER ORDER THINKING (HOT) &bull; Q28 &bull; (1 &times; 10 = 10 Marks)", "#6b21a8"))
    story.append(Spacer(1, 3))

    q28_content = [
        Paragraph("<b>Comprehensive System Architecture &amp; Critical Evaluation Case Study:</b>", q_text_bold),
        Paragraph("<b>Mission-Critical Real-World Scenario:</b> You are appointed Lead Distributed Database Architect for <i>ApexPay</i>, a multi-national digital payments platform processing over 50,000 financial transactions per second across 3 geographical regions (US-East, EU-Central, AP-South). The platform guarantees strict ACID linearizability for fund balances, sub-100ms P99 latency, and disaster tolerance against arbitrary cloud zone outages.<br/>"
                  "Architect and evaluate a complete distributed data tier answering each specification:<br/>"
                  "(a) <b>Atomic Commit vs Consensus:</b> Critically evaluate standard Two-Phase Commit (2PC) against a Multi-Paxos / Raft consensus distributed ledger architecture for cross-region financial settlements. Explain how your system eliminates coordinator single-point-of-failure and prevents blocking during region network splits. <i>[3.5 Marks]</i><br/>"
                  "(b) <b>Concurrency &amp; Isolation:</b> Formulate an MVCC (Multi-Version Concurrency Control) snapshot isolation strategy for high-frequency account balance updates. Detail how your design avoids dirty reads and non-repeatable reads during live balance audits while mitigating write-skew anomalies. <i>[3.5 Marks]</i><br/>"
                  "(c) <b>Sharding Topology &amp; Failure Recovery:</b> Propose a consistent hashing sharding scheme using virtual nodes to distribute user accounts evenly across 64 database nodes. Detail the execution trace of a cross-shard payment from Account X (on Node 12) to Account Y (on Node 47), including compensation transaction log mechanics if Node 47 crashes mid-transfer. <i>[3 Marks]</i>", q_text_style)
    ]

    part_c_q28 = [
        ("Q28", q28_content, "10 Marks", "HOT &bull; CO5 &bull; L5/L6"),
    ]
    story.append(make_q_table(part_c_q28))
    story.append(Spacer(1, 4))

    # COURSE OUTCOMES (CO) MATRIX TABLE
    co_data = [
        [
            Paragraph("CO Code", table_cell_center_bold),
            Paragraph("Course Outcome Description (ABET / NBA Compliance Framework)", table_cell_bold),
            Paragraph("Cognitive Level", table_cell_center_bold),
            Paragraph("Mapped Questions", table_cell_center_bold),
            Paragraph("Max Marks", table_cell_center_bold),
        ],
        [
            Paragraph("<b>CO1</b>", table_cell_center),
            Paragraph("Understand relational data model, schema integrity constraints, and formulate complex SQL / Relational Algebra.", table_cell),
            Paragraph("Remember, Understand, Apply", table_cell_center),
            Paragraph("Q1, Q2, Q5, Q6, Q9, Q11, Q13, Q18, Q23", table_cell_center),
            Paragraph("18 Marks", table_cell_center_bold),
        ],
        [
            Paragraph("<b>CO2</b>", table_cell_center),
            Paragraph("Apply functional dependency theory, Armstrong axioms, and schema normalization algorithms (1NF through BCNF).", table_cell),
            Paragraph("Remember, Apply, Analyze", table_cell_center),
            Paragraph("Q3, Q7, Q12, Q21", table_cell_center),
            Paragraph("13 Marks", table_cell_center_bold),
        ],
        [
            Paragraph("<b>CO3</b>", table_cell_center),
            Paragraph("Analyze concurrent transaction execution, serializability graphs, two-phase locking, deadlock detection, and ARIES recovery.", table_cell),
            Paragraph("Understand, Analyze, Evaluate", table_cell_center),
            Paragraph("Q4, Q10, Q15, Q16, Q17, Q22, Q25", table_cell_center),
            Paragraph("25 Marks", table_cell_center_bold),
        ],
        [
            Paragraph("<b>CO4</b>", table_cell_center),
            Paragraph("Evaluate physical storage indexing, B+ Tree dynamic balancing, heuristic query optimization trees, and join I/O costs.", table_cell),
            Paragraph("Understand, Apply, Analyze", table_cell_center),
            Paragraph("Q8, Q14, Q24, Q26", table_cell_center),
            Paragraph("22 Marks", table_cell_center_bold),
        ],
        [
            Paragraph("<b>CO5</b>", table_cell_center),
            Paragraph("Design and synthesize distributed database architectures, CAP trade-offs, sharding, 2PC protocols, and consensus mechanisms.", table_cell),
            Paragraph("Analyze, Evaluate, Create", table_cell_center),
            Paragraph("Q19, Q20, Q27, Q28", table_cell_center),
            Paragraph("22 Marks", table_cell_center_bold),
        ],
    ]
    t_co = Table(co_data, colWidths=[45, 235, 110, 95, 55])
    t_co.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#475569')),
        ('INNERGRID', (0,0), (-1,-1), 0.4, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
        ('TOPPADDING', (0,0), (-1,-1), 1.2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1.2),
        ('LEFTPADDING', (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_co)
    story.append(Spacer(1, 4))

    # End of Question Paper marker
    end_marker_data = [
        [
            Paragraph("<b>&bull;&bull;&bull; END OF QUESTION PAPER &bull;&bull;&bull;</b>", ParagraphStyle('EndQ', fontName='Helvetica-Bold', fontSize=8, leading=10, alignment=1, textColor=colors.HexColor('#64748b'))),
            Paragraph("<b>Verified By Scrutiny Board:</b> ____________________", ParagraphStyle('Scrutiny', fontName='Helvetica', fontSize=7.5, leading=9.5, alignment=2, textColor=colors.HexColor('#475569')))
        ]
    ]
    t_end = Table(end_marker_data, colWidths=[320, 220])
    t_end.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 1),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
    ]))
    story.append(t_end)

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Question Paper PDF generated successfully at: {output_path}")

if __name__ == "__main__":
    out_pdf = os.path.abspath("CS301_Exam_Question_Paper_Nov2026.pdf")
    create_exam_paper_pdf(out_pdf)
