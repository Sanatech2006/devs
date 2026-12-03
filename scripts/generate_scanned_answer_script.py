import os
import random
import math
from PIL import Image, ImageDraw, ImageFont

def create_scanned_booklet(output_pdf_path, images_out_dir=None):
    os.makedirs(os.path.dirname(os.path.abspath(output_pdf_path)), exist_ok=True)
    if images_out_dir:
        os.makedirs(images_out_dir, exist_ok=True)

    width, height = 1240, 1754 # Standard A4 at 150 DPI
    
    # Fonts
    inkfree_path = r'C:\Windows\Fonts\Inkfree.ttf'
    segoe_path = r'C:\Windows\Fonts\segoepr.ttf'
    arial_path = r'C:\Windows\Fonts\arial.ttf'
    arialbd_path = r'C:\Windows\Fonts\arialbd.ttf'
    courier_path = r'C:\Windows\Fonts\cour.ttf'

    font_hand = ImageFont.truetype(inkfree_path, 23)
    font_hand_bold = ImageFont.truetype(segoe_path, 21)
    font_hand_lg = ImageFont.truetype(inkfree_path, 28)
    font_hand_sm = ImageFont.truetype(inkfree_path, 19)
    font_hand_title = ImageFont.truetype(inkfree_path, 34)

    font_print = ImageFont.truetype(arial_path, 16)
    font_print_bold = ImageFont.truetype(arialbd_path, 17)
    font_print_lg = ImageFont.truetype(arialbd_path, 24)
    font_print_univ = ImageFont.truetype(arialbd_path, 26)
    font_print_sm = ImageFont.truetype(arial_path, 13)

    # Colors
    c_paper = '#faf8f2'
    c_ink_blue = '#153c6d'        # Authentic blue gel pen ink
    c_ink_dark = '#0d274c'        # Dark blue ink for emphasis
    c_ruled = '#d2e4ee'           # Soft blue notebook lines
    c_margin_red = '#db707a'      # Soft red margin line
    c_margin_hdr = '#7b95a8'      # Top header line
    c_stamp_purple = '#581c87'    # Official stamping pad ink
    c_invigilator_red = '#dc2626' # Red ballpoint for checking

    def draw_punch_holes(draw):
        # Two binder punch holes on the left margin
        for py in [380, 1380]:
            draw.ellipse([(30, py-16), (62, py+16)], fill='#ece7da', outline='#d5cebe', width=2)
            draw.arc([(30, py-16), (62, py+16)], start=120, end=300, fill='#baa892', width=2)

    def draw_checkmark(draw, x, y):
        # Realistic red ink checkmark by invigilator
        draw.line([(x, y + 2), (x + 6, y + 10), (x + 18, y - 6)], fill=c_invigilator_red, width=2)

    def draw_stamp(draw, x, y, text_main, text_sub):
        # Circular official examination stamp
        r = 60
        draw.ellipse([(x-r, y-r), (x+r, y+r)], outline=c_stamp_purple, width=3)
        draw.ellipse([(x-r+6, y-r+6), (x+r-6, y+r-6)], outline=c_stamp_purple, width=1)
        font_st = ImageFont.truetype(arialbd_path, 11)
        draw.text((x, y-28), "OFFICE OF COE", font=font_st, fill=c_stamp_purple, anchor="mm")
        draw.text((x, y-10), text_main, font=font_st, fill=c_stamp_purple, anchor="mm")
        draw.text((x, y+8), "METROPOLITAN UNIV", font=font_st, fill=c_stamp_purple, anchor="mm")
        draw.text((x, y+24), text_sub, font=font_st, fill=c_stamp_purple, anchor="mm")

    pages = []

    # ==============================================================
    # PAGE 1: AUTHENTIC UNIVERSITY EXAMINATION BOOKLET COVER PAGE
    # ==============================================================
    p1 = Image.new('RGB', (width, height), color='#f7f4ea')
    d1 = ImageDraw.Draw(p1)

    # Outer booklet border
    d1.rectangle([(35, 35), (width - 35, height - 35)], outline='#1e293b', width=3)
    d1.rectangle([(40, 40), (width - 40, height - 40)], outline='#1e293b', width=1)

    # University Printed Header
    d1.text((width/2, 75), "METROPOLITAN INSTITUTE OF TECHNOLOGY & HIGHER SCIENCES", font=font_print_univ, fill='#0f172a', anchor='mm')
    d1.text((width/2, 105), "(AN AUTONOMOUS INSTITUTION AFFILIATED TO STATE TECHNICAL UNIVERSITY)", font=font_print_sm, fill='#334155', anchor='mm')
    d1.text((width/2, 130), "OFFICE OF THE CONTROLLER OF EXAMINATIONS", font=font_print_bold, fill='#0f172a', anchor='mm')
    d1.text((width/2, 160), "END SEMESTER THEORY EXAMINATIONS - NOVEMBER / DECEMBER 2026", font=font_print_lg, fill='#1e3a8a', anchor='mm')

    # Barcode
    bx = width - 280
    by = 200
    d1.rectangle([(bx-10, by-10), (bx+230, by+65)], outline='#94a3b8', fill='#ffffff')
    b_x = bx
    random.seed(104001)
    for _ in range(40):
        bw = random.choice([2, 3, 4])
        d1.rectangle([(b_x, by), (b_x + bw, by + 45)], fill='#0f172a')
        b_x += bw + random.choice([2, 3])
    d1.text((bx + 110, by + 56), "* 7 1 4 0 2 1 1 0 4 0 0 1 *", font=ImageFont.truetype(courier_path, 12), fill='#0f172a', anchor='mm')

    # Answer Booklet Title Banner
    d1.rectangle([(55, 205), (width - 320, 265)], fill='#0f172a')
    d1.text(((width - 265)/2, 235), "MAIN ANSWER BOOKLET (PART I & PART II)", font=ImageFont.truetype(arialbd_path, 19), fill='#ffffff', anchor='mm')

    # Candidate Fill-in Section (Grid)
    d1.rectangle([(55, 290), (width - 55, 600)], outline='#334155', fill='#ffffff', width=2)
    d1.line([(55, 345), (width - 55, 345)], fill='#94a3b8', width=1)
    d1.line([(55, 400), (width - 55, 400)], fill='#94a3b8', width=1)
    d1.line([(55, 455), (width - 55, 455)], fill='#94a3b8', width=1)
    d1.line([(55, 510), (width - 55, 510)], fill='#94a3b8', width=1)
    d1.line([(55, 555), (width - 55, 555)], fill='#94a3b8', width=1)

    # Vertical Column Dividers in Student Details Box
    d1.line([(260, 290), (260, 555)], fill='#94a3b8', width=1)
    d1.line([(680, 290), (680, 455)], fill='#94a3b8', width=1)
    d1.line([(880, 290), (880, 455)], fill='#94a3b8', width=1)

    # Printed Labels
    d1.text((70, 318), "1. Register Number :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((70, 373), "2. Candidate Name :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((70, 428), "3. Degree & Branch :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((70, 483), "4. Subject Code & Title :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((70, 533), "5. Total Pages Written :", font=font_print_bold, fill='#0f172a', anchor='lm')

    d1.text((695, 318), "Date of Exam :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((695, 373), "Session (FN/AN) :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((695, 428), "Semester :", font=font_print_bold, fill='#0f172a', anchor='lm')

    d1.text((70, 578), "Signature of Candidate :", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((695, 578), "Invigilator Initial :", font=font_print_bold, fill='#0f172a', anchor='lm')

    # Candidate HANDWRITTEN Entries
    reg_no = "714021104001"
    for i, ch in enumerate(reg_no):
        rx = 280 + i * 31
        d1.rectangle([(rx, 303), (rx + 27, 333)], outline='#475569', fill='#f8fafc')
        d1.text((rx + 14, 318), ch, font=font_hand_bold, fill=c_ink_blue, anchor='mm')

    d1.text((280, 373), "Aravind S.", font=font_hand_lg, fill=c_ink_blue, anchor='lm')
    d1.text((280, 428), "B.E. Computer Science and Engineering", font=font_hand, fill=c_ink_blue, anchor='lm')
    d1.text((280, 483), "CS301 - Database Management Systems & Distributed Data", font=font_hand, fill=c_ink_blue, anchor='lm')
    d1.text((280, 533), "6 (Six Pages)", font=font_hand_bold, fill=c_ink_blue, anchor='lm')

    d1.text((895, 318), "28 / 11 / 2026", font=font_hand, fill=c_ink_blue, anchor='lm')
    d1.text((895, 373), "FN (Forenoon)", font=font_hand, fill=c_ink_blue, anchor='lm')
    d1.text((895, 428), "V (Fifth Semester)", font=font_hand, fill=c_ink_blue, anchor='lm')

    d1.text((280, 578), "Aravind.S", font=font_hand_title, fill=c_ink_blue, anchor='lm')
    d1.text((880, 578), "K. Ramanathan (28/11)", font=font_hand, fill='#b91c1c', anchor='lm')

    # Candidate Instructions Box
    d1.rectangle([(55, 620), (width - 55, 750)], outline='#cbd5e1', fill='#fefce8')
    d1.text((width/2, 642), "INSTRUCTIONS TO CANDIDATES", font=font_print_bold, fill='#b45309', anchor='mm')
    instructions = [
        "1. Verify that the Question Paper code matches your hall ticket registration before writing answers.",
        "2. Do not write your register number or name anywhere inside the internal answer pages.",
        "3. Write question numbers clearly in the left margin column provided on each page.",
        "4. Strike out any blank unwritten pages before handing over the booklet to the hall invigilator."
    ]
    for idx, inst in enumerate(instructions):
        d1.text((75, 670 + idx * 19), inst, font=font_print_sm, fill='#334155')

    # Valuation Office Summary Table
    d1.rectangle([(55, 775), (width - 55, 1580)], outline='#1e3a8a', fill='#ffffff', width=2)
    d1.rectangle([(55, 775), (width - 55, 825)], fill='#f1f5f9')
    d1.text((width/2, 800), "FOR OFFICE / EXAMINER EVALUATION RECORD ONLY", font=font_print_bold, fill='#0f172a', anchor='mm')

    # Marks Sub-grid
    col_w = (width - 110) / 4
    headers = ["Category", "Question Range", "Maximum Marks", "Marks Awarded"]
    for i, h in enumerate(headers):
        d1.text((55 + i * col_w + col_w/2, 845), h, font=font_print_bold, fill='#1e293b', anchor='mm')
    d1.line([(55, 865), (width - 55, 865)], fill='#64748b', width=2)

    rows = [
        ("Part A: Lower Order (LOT)", "Q1 to Q20", "20.00"),
        ("Part B: Middle Order (MOT)", "Q21 to Q27", "70.00"),
        ("Part C: Higher Order (HOT)", "Q28", "10.00"),
    ]
    cur_y = 865
    for cat, q_rng, mm in rows:
        d1.line([(55, cur_y + 60), (width - 55, cur_y + 60)], fill='#cbd5e1', width=1)
        d1.text((70, cur_y + 30), cat, font=font_print_bold, fill='#0f172a', anchor='lm')
        d1.text((55 + col_w + col_w/2, cur_y + 30), q_rng, font=font_print, fill='#1e293b', anchor='mm')
        d1.text((55 + col_w*2 + col_w/2, cur_y + 30), mm, font=font_print_bold, fill='#1e293b', anchor='mm')
        d1.rectangle([(55 + col_w*3 + 30, cur_y + 10), (width - 85, cur_y + 50)], outline='#94a3b8', fill='#f8fafc')
        cur_y += 60

    # Grand Total Row
    d1.rectangle([(55, cur_y), (width - 55, cur_y + 65)], fill='#e2e8f0')
    d1.text((70, cur_y + 32), "GRAND TOTAL MARKS", font=font_print_bold, fill='#0f172a', anchor='lm')
    d1.text((55 + col_w + col_w/2, cur_y + 32), "Q1 to Q28", font=font_print_bold, fill='#0f172a', anchor='mm')
    d1.text((55 + col_w*2 + col_w/2, cur_y + 32), "100.00", font=font_print_bold, fill='#0f172a', anchor='mm')
    d1.rectangle([(55 + col_w*3 + 30, cur_y + 10), (width - 85, cur_y + 55)], outline='#0f172a', fill='#ffffff', width=2)
    cur_y += 65

    # Question Breakdown Grid
    d1.text((70, cur_y + 35), "DETAILED QUESTION VALUATION TICK-BOX:", font=font_print_bold, fill='#334155', anchor='lm')
    cur_y += 55

    q_box_w = (width - 140) / 14
    for row_idx in range(2):
        for col_idx in range(14):
            q_num = row_idx * 14 + col_idx + 1
            bx = 70 + col_idx * q_box_w
            by = cur_y + row_idx * 55
            d1.rectangle([(bx, by), (bx + q_box_w - 4, by + 48)], outline='#94a3b8', fill='#f8fafc')
            d1.text((bx + (q_box_w-4)/2, by + 14), f"Q{q_num}", font=ImageFont.truetype(arialbd_path, 11), fill='#475569', anchor='mm')
    cur_y += 125

    # Valuator Signatures
    d1.line([(55, cur_y), (width - 55, cur_y)], fill='#94a3b8', width=1)
    d1.text((80, cur_y + 40), "Signature of Examiner: _______________________", font=font_print_bold, fill='#334155', anchor='lm')
    d1.text((width - 380, cur_y + 40), "Date of Valuation: ___________________", font=font_print_bold, fill='#334155', anchor='lm')

    draw_stamp(d1, width - 180, 1660, "DIGITALLY SCANNED", "SESSION 2026")
    draw_punch_holes(d1)
    pages.append(p1)

    # ==============================================================
    # HELPER: CREATE REALISTIC RULED PAGE WITH SCANNER MARGINS
    # ==============================================================
    def make_ruled_page(page_no):
        img = Image.new('RGB', (width, height), color=c_paper)
        draw = ImageDraw.Draw(img)

        top_hdr_y = 120
        margin_x = 135

        # Top header text
        draw.text((width/2, 50), "COLLEGE OF ENGINEERING & TECHNOLOGY (AUTONOMOUS)", font=font_print_bold, fill='#94a3b8', anchor='mm')
        draw.text((55, 80), "Reg No: 714021104001", font=font_print_sm, fill='#64748b')
        draw.text((width/2, 80), "Subject: CS301 - DBMS", font=font_print_sm, fill='#64748b', anchor='mm')
        draw.text((width - 150, 80), f"Page No: [ {page_no} ]", font=font_print_bold, fill='#0f172a')

        # Header horizontal line
        draw.line([(45, top_hdr_y), (width - 45, top_hdr_y)], fill=c_margin_hdr, width=2)
        # Margin double vertical red lines
        draw.line([(margin_x, top_hdr_y), (margin_x, height - 70)], fill=c_margin_red, width=2)
        draw.line([(margin_x + 4, top_hdr_y), (margin_x + 4, height - 70)], fill=c_margin_red, width=1)

        # "Q.No." in margin header
        draw.text((margin_x / 2 + 10, top_hdr_y - 12), "Q.No.", font=font_print_bold, fill='#64748b', anchor='mm')

        # Ruled horizontal lines
        line_spacing = 38
        y = top_hdr_y + line_spacing
        lines = []
        while y < height - 70:
            draw.line([(45, y), (width - 45, y)], fill=c_ruled, width=1)
            lines.append(y)
            y += line_spacing

        draw_punch_holes(draw)
        return img, draw, lines, margin_x

    # ==============================================================
    # PAGE 2: PART A (LOT ANSWERS Q1 - Q10)
    # ==============================================================
    p2, d2, lines2, mx2 = make_ruled_page(2)

    d2.text((mx2 + 25, lines2[0] - 8), "PART - A : LOWER ORDER THINKING (LOT)", font=font_hand_bold, fill=c_ink_dark)
    d2.line([(mx2 + 25, lines2[0]), (mx2 + 480, lines2[0])], fill=c_ink_dark, width=2)

    answers_p2 = [
        ("Q1", [
            "Primary Key: A column or set of attributes that uniquely identifies each tuple",
            "in a relation. It cannot contain NULL values and enforces entity integrity.",
            "Difference from Unique Key: Unique key allows at most one NULL value, whereas",
            "primary key strictly prohibits any NULL values."
        ]),
        ("Q2", [
            "Data Definition Language (DDL): Commands that define database schema structure.",
            "Commands: (1) CREATE  (2) ALTER  (3) DROP  (4) TRUNCATE."
        ]),
        ("Q3", [
            "First Normal Form (1NF): A relation is in 1NF if and only if all underlying",
            "attribute domains contain only atomic (indivisible) values and no repeating groups."
        ]),
        ("Q4", [
            "ACID Properties: (1) Atomicity: All or nothing execution of a transaction.",
            "(2) Consistency: Preserves DB integrity constraints. (3) Isolation: Concurrent",
            "transactions do not interfere. (4) Durability: Committed updates persist permanently."
        ]),
        ("Q5", [
            "TRUNCATE vs DROP: TRUNCATE deallocates data pages quickly while preserving the",
            "table schema structure. DROP removes both data and table structure from the catalog."
        ]),
        ("Q6", [
            "Foreign Key: An attribute in a child table that references the Primary Key of a parent",
            "table, enforcing referential integrity (preventing orphaned records)."
        ]),
        ("Q7", [
            "Functional Dependency: X -> Y means the value of X uniquely determines Y in R.",
            "It is trivial if Y is a subset of X (e.g. {A, B} -> A)."
        ]),
        ("Q8", [
            "Index in DBMS: A secondary access path structure improving retrieval speed.",
            "Dense Index has an index record for every search key value in data file; Sparse",
            "Index has records only for some values (usually one per disk block)."
        ]),
        ("Q9", [
            "ANSI SQL Inner Join Syntax:",
            "SELECT E.emp_name, D.dept_name FROM Employee E",
            "INNER JOIN Department D ON E.dept_id = D.dept_id;"
        ]),
        ("Q10", [
            "Database Transaction: A logical unit of database work (reads/writes).",
            "A transaction enters Committed state when all its updates are successfully written",
            "to WAL log and disk (COMMIT statement executes)."
        ])
    ]

    line_idx = 1
    for q_no, ans_lines in answers_p2:
        if line_idx >= len(lines2): break
        d2.text((mx2 - 68, lines2[line_idx] - 6), q_no, font=font_hand_bold, fill=c_ink_dark)
        draw_checkmark(d2, mx2 - 24, lines2[line_idx] - 14)

        for l in ans_lines:
            if line_idx < len(lines2):
                d2.text((mx2 + 20, lines2[line_idx] - 7), l, font=font_hand, fill=c_ink_blue)
                line_idx += 1
        line_idx += 1

    pages.append(p2)

    # ==============================================================
    # PAGE 3: PART A (LOT ANSWERS Q11 - Q20)
    # ==============================================================
    p3, d3, lines3, mx3 = make_ruled_page(3)

    d3.text((mx3 + 25, lines3[0] - 8), "PART - A (Continued) : LOWER ORDER THINKING (LOT)", font=font_hand_bold, fill=c_ink_dark)
    d3.line([(mx3 + 25, lines3[0]), (mx3 + 570, lines3[0])], fill=c_ink_dark, width=2)

    answers_p3 = [
        ("Q11", [
            "Entity Integrity vs Referential Integrity: Entity integrity requires that no primary key",
            "value can be NULL. Referential integrity ensures foreign key matches parent PK or is NULL."
        ]),
        ("Q12", [
            "Armstrong's Axioms: (1) Reflexivity: If Y subset X, then X -> Y.",
            "(2) Augmentation: If X -> Y, then XZ -> YZ. (3) Transitivity: If X -> Y and Y -> Z, then X -> Z."
        ]),
        ("Q13", [
            "SQL View: A virtual table defined by a stored query. Advantages: (1) Enhanced data security",
            "by hiding sensitive columns. (2) Simplifies complex queries for reporting applications."
        ]),
        ("Q14", [
            "Clustered vs Non-Clustered Index: Clustered index dictates the physical disk storage order",
            "of table data rows (only 1 per table). Non-clustered index stores pointers to rows (multiple allowed)."
        ]),
        ("Q15", [
            "Checkpoint in WAL: A periodic synchronization point where dirty buffer pages are flushed to disk.",
            "Benefit: Dramatically shortens crash recovery time by avoiding rescanning log before checkpoint."
        ]),
        ("Q16", [
            "Conflict Serializability: A schedule is conflict serializable if it is conflict-equivalent to a serial",
            "schedule. Operations conflict if they belong to different transactions, access same item, and at least 1 is WRITE."
        ]),
        ("Q17", [
            "Phantom Read: When a transaction executes a range query twice, but concurrent inserts cause new rows",
            "to appear in the second read. Eliminated by SERIALIZABLE isolation level."
        ]),
        ("Q18", [
            "Natural Join vs Theta Join: Theta Join joins tables based on an arbitrary boolean condition (R ⋈_θ S).",
            "Natural Join automatically equijoins on all attributes having identical names and eliminates duplicates."
        ]),
        ("Q19", [
            "CAP Theorem: A distributed data store can simultaneously guarantee at most two of: Consistency (C),",
            "Availability (A), and Partition Tolerance (P). Network partitions (P) are inevitable across cloud sites."
        ]),
        ("Q20", [
            "Database Sharding: Horizontal partitioning where rows of a table are separated across distinct server nodes.",
            "Horizontal divides rows; Vertical divides columns into separate schema partitions."
        ])
    ]

    line_idx = 1
    for q_no, ans_lines in answers_p3:
        if line_idx >= len(lines3): break
        d3.text((mx3 - 68, lines3[line_idx] - 6), q_no, font=font_hand_bold, fill=c_ink_dark)
        draw_checkmark(d3, mx3 - 24, lines3[line_idx] - 14)
        for l in ans_lines:
            if line_idx < len(lines3):
                d3.text((mx3 + 20, lines3[line_idx] - 7), l, font=font_hand, fill=c_ink_blue)
                line_idx += 1
        line_idx += 1

    pages.append(p3)

    # ==============================================================
    # PAGE 4: PART B (MOT ANSWERS Q21 & Q22)
    # ==============================================================
    p4, d4, lines4, mx4 = make_ruled_page(4)

    d4.text((mx4 + 25, lines4[0] - 8), "PART - B : MIDDLE ORDER THINKING (MOT) - 10 MARKS EACH", font=font_hand_bold, fill=c_ink_dark)
    d4.line([(mx4 + 25, lines4[0]), (mx4 + 680, lines4[0])], fill=c_ink_dark, width=2)

    # Q21: Schema Normalization & Attribute Closure
    d4.text((mx4 - 68, lines4[1] - 6), "Q21", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d4, mx4 - 24, lines4[1] - 14)

    q21_text = [
        "Given Relation R(A, B, C, D, E, F) and FDs: F = { A -> BCD,  BC -> E,  E -> F,  D -> A }",
        "(a) Candidate Keys Identification:",
        "    - A+ = {A, B, C, D, E, F} -> A is a candidate key.",
        "    - D+ = {D, A, B, C, E, F} -> D is a candidate key.",
        "    - Since no other attribute can derive A or D without containing them, Candidate Keys = {A}, {D}.",
        "(b) Highest Normal Form Analysis:",
        "    - Prime attributes = {A, D}. Non-prime attributes = {B, C, E, F}.",
        "    - In FD: BC -> E, determinant BC is NOT a superkey and E is not prime -> Violates 2NF / 3NF.",
        "    - Therefore, highest normal form satisfied by R is 1NF.",
        "(c) 3NF Decomposition (Synthesis Algorithm):",
        "    R1 = (A, B, C, D)  with FD: A -> BCD",
        "    R2 = (B, C, E)     with FD: BC -> E",
        "    R3 = (E, F)        with FD: E -> F",
        "    R4 = (D, A)        with FD: D -> A  (Candidate key preservation)",
        "    Verification: Lossless-join guaranteed because R1 contains Candidate Key {A}.",
        "    Dependency Preserving: All original FDs in F are directly represented in R1, R2, R3, R4."
    ]
    cur_l = 1
    for t in q21_text:
        if cur_l < len(lines4):
            d4.text((mx4 + 20, lines4[cur_l] - 7), t, font=font_hand, fill=c_ink_blue)
            cur_l += 1

    cur_l += 1

    # Q22: Concurrency Control & Serialization Graph
    d4.text((mx4 - 68, lines4[cur_l] - 6), "Q22", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d4, mx4 - 24, lines4[cur_l] - 14)

    d4.text((mx4 + 20, lines4[cur_l] - 7), "Schedule S: R1(X), R2(Y), W1(X), R3(X), W2(Y), W3(X), R2(X), W2(X)", font=font_hand_bold, fill=c_ink_blue)
    cur_l += 1
    d4.text((mx4 + 20, lines4[cur_l] - 7), "(a) Precedence (Serialization) Graph Construction:", font=font_hand, fill=c_ink_blue)
    cur_l += 1

    diag_y = lines4[cur_l] + 25
    for name, nx, ny in [("T1", mx4 + 120, diag_y), ("T3", mx4 + 320, diag_y), ("T2", mx4 + 520, diag_y)]:
        d4.ellipse([(nx-26, ny-26), (nx+26, ny+26)], outline=c_ink_dark, width=2)
        d4.text((nx, ny), name, font=font_hand_bold, fill=c_ink_dark, anchor='mm')

    # T1 -> T3: W1(X) before R3(X)
    d4.line([(mx4 + 148, diag_y), (mx4 + 292, diag_y)], fill=c_ink_dark, width=2)
    d4.polygon([(mx4 + 292, diag_y), (mx4 + 280, diag_y - 6), (mx4 + 280, diag_y + 6)], fill=c_ink_dark)
    d4.text((mx4 + 220, diag_y - 16), "W1(X)->R3(X)", font=font_hand_sm, fill=c_ink_blue, anchor='mm')

    # T3 -> T2: W3(X) before R2(X)
    d4.line([(mx4 + 348, diag_y), (mx4 + 492, diag_y)], fill=c_ink_dark, width=2)
    d4.polygon([(mx4 + 492, diag_y), (mx4 + 480, diag_y - 6), (mx4 + 480, diag_y + 6)], fill=c_ink_dark)
    d4.text((mx4 + 420, diag_y - 16), "W3(X)->R2(X)", font=font_hand_sm, fill=c_ink_blue, anchor='mm')

    cur_l += 4

    d4.text((mx4 + 20, lines4[cur_l] - 7), "Graph Analysis: The graph contains NO CYCLES! Path is: T1 -> T3 -> T2.", font=font_hand_bold, fill=c_ink_dark)
    cur_l += 1
    d4.text((mx4 + 20, lines4[cur_l] - 7), "Hence, Schedule S is Conflict Serializable! Equivalent Serial Order: T1 -> T3 -> T2.", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d4.text((mx4 + 20, lines4[cur_l] - 7), "(b) Two-Phase Locking Protocols Comparison:", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d4.text((mx4 + 40, lines4[cur_l] - 7), "- Basic 2PL: Growing phase (locks acquired) & Shrinking phase (locks released).", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d4.text((mx4 + 40, lines4[cur_l] - 7), "- Strict 2PL: All Exclusive (X) locks held until COMMIT. Eliminates cascading rollbacks.", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d4.text((mx4 + 40, lines4[cur_l] - 7), "- Rigorous 2PL: Both Shared (S) and Exclusive (X) locks held until COMMIT.", font=font_hand, fill=c_ink_blue)

    pages.append(p4)

    # ==============================================================
    # PAGE 5: PART B CONTINUED (MOT Q23, Q24, Q25)
    # ==============================================================
    p5, d5, lines5, mx5 = make_ruled_page(5)

    # Q23: SQL Queries & Relational Algebra
    d5.text((mx5 - 68, lines5[0] - 6), "Q23", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d5, mx5 - 24, lines5[0] - 14)

    q23_text = [
        "Advanced SQL Queries on ERP Schema:",
        "(a) Employees earning higher than their Department Average Salary:",
        "    SELECT E.emp_name, D.dept_name, E.salary FROM Employee E",
        "    JOIN Department D ON E.dept_id = D.dept_id",
        "    WHERE E.salary > (SELECT AVG(salary) FROM Employee WHERE dept_id = E.dept_id);",
        "(b) Department with Highest Total Project Allocated Hours:",
        "    SELECT D.dept_name, SUM(W.hours_assigned) AS total_hours",
        "    FROM Department D JOIN Project P ON D.dept_id = P.dept_id",
        "    JOIN WorksOn W ON P.proj_id = W.proj_id",
        "    GROUP BY D.dept_id, D.dept_name ORDER BY total_hours DESC LIMIT 1;",
        "(c) Employees working on EVERY project of 'R&D' (Relational Division):",
        "    SELECT E.emp_name FROM Employee E WHERE NOT EXISTS (",
        "        SELECT P.proj_id FROM Project P WHERE P.dept_id = ",
        "           (SELECT dept_id FROM Department WHERE dept_name = 'R&D')",
        "        EXCEPT SELECT W.proj_id FROM WorksOn W WHERE W.emp_id = E.emp_id );"
    ]
    cur_l = 0
    for t in q23_text:
        if cur_l < len(lines5):
            d5.text((mx5 + 20, lines5[cur_l] - 7), t, font=font_hand, fill=c_ink_blue)
            cur_l += 1

    cur_l += 1

    # Q24: B+ Tree Construction (Order p = 4)
    d5.text((mx5 - 68, lines5[cur_l] - 6), "Q24", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d5, mx5 - 24, lines5[cur_l] - 14)

    d5.text((mx5 + 20, lines5[cur_l] - 7), "B+ Tree (Order p = 4, max 3 keys/node). Inserting: [12, 24, 8, 35, 40, 18, 5, 29, 50, 15]", font=font_hand, fill=c_ink_blue)
    cur_l += 1

    tree_y = lines5[cur_l] + 25
    rx = mx5 + 320
    d5.rectangle([(rx, tree_y), (rx + 140, tree_y + 35)], outline=c_ink_dark, fill='#fdfefe', width=2)
    d5.line([(rx + 70, tree_y), (rx + 70, tree_y + 35)], fill=c_ink_dark, width=2)
    d5.text((rx + 35, tree_y + 18), "18", font=font_hand_bold, fill=c_ink_dark, anchor='mm')
    d5.text((rx + 105, tree_y + 18), "35", font=font_hand_bold, fill=c_ink_dark, anchor='mm')

    leaf_y = tree_y + 60
    leaves = [
        (mx5 + 60, "[5 | 8 | 12 | 15]"),
        (mx5 + 300, "[18 | 24 | 29]"),
        (mx5 + 540, "[35 | 40 | 50]")
    ]
    for lx, l_text in leaves:
        d5.rectangle([(lx, leaf_y), (lx + 160, leaf_y + 35)], outline=c_ink_dark, fill='#fdfefe', width=2)
        d5.text((lx + 80, leaf_y + 18), l_text, font=font_hand_bold, fill=c_ink_blue, anchor='mm')

    d5.line([(rx + 20, tree_y + 35), (mx5 + 140, leaf_y)], fill=c_ink_dark, width=2)
    d5.line([(rx + 70, tree_y + 35), (mx5 + 380, leaf_y)], fill=c_ink_dark, width=2)
    d5.line([(rx + 120, tree_y + 35), (mx5 + 620, leaf_y)], fill=c_ink_dark, width=2)
    d5.line([(mx5 + 220, leaf_y + 18), (mx5 + 300, leaf_y + 18)], fill='#dc2626', width=2)
    d5.polygon([(mx5 + 300, leaf_y + 18), (mx5 + 290, leaf_y + 13), (mx5 + 290, leaf_y + 23)], fill='#dc2626')
    d5.line([(mx5 + 460, leaf_y + 18), (mx5 + 540, leaf_y + 18)], fill='#dc2626', width=2)
    d5.polygon([(mx5 + 540, leaf_y + 18), (mx5 + 530, leaf_y + 13), (mx5 + 530, leaf_y + 23)], fill='#dc2626')

    cur_l += 4
    d5.text((mx5 + 20, lines5[cur_l] - 7), "Deletion of 24 & 8: Leaf borrows from sibling; when underflow occurs, node merges.", font=font_hand, fill=c_ink_blue)
    cur_l += 2

    # Q25: Deadlock WFG & ARIES Recovery
    d5.text((mx5 - 68, lines5[cur_l] - 6), "Q25", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d5, mx5 - 24, lines5[cur_l] - 14)

    d5.text((mx5 + 20, lines5[cur_l] - 7), "(a) Wait-For Graph (WFG) & Deadlock Detection:", font=font_hand_bold, fill=c_ink_dark)
    cur_l += 1

    wfg_y = lines5[cur_l] + 25
    t_nodes = [("T1", mx5 + 140, wfg_y), ("T2", mx5 + 340, wfg_y), ("T3", mx5 + 340, wfg_y + 60), ("T4", mx5 + 140, wfg_y + 60)]
    for tn, tx, ty in t_nodes:
        d5.ellipse([(tx-22, ty-22), (tx+22, ty+22)], outline=c_ink_dark, width=2)
        d5.text((tx, ty), tn, font=font_hand_bold, fill=c_ink_dark, anchor='mm')

    d5.line([(mx5 + 162, wfg_y), (mx5 + 318, wfg_y)], fill='#dc2626', width=2)
    d5.line([(mx5 + 340, wfg_y + 22), (mx5 + 340, wfg_y + 38)], fill='#dc2626', width=2)
    d5.line([(mx5 + 318, wfg_y + 60), (mx5 + 162, wfg_y + 60)], fill='#dc2626', width=2)
    d5.line([(mx5 + 140, wfg_y + 38), (mx5 + 140, wfg_y + 22)], fill='#dc2626', width=2)

    d5.text((mx5 + 460, wfg_y + 20), "Cycle Detected:", font=font_hand_bold, fill='#dc2626')
    d5.text((mx5 + 460, wfg_y + 45), "T1 -> T2 -> T3 -> T4 -> T1 => DEADLOCK!", font=font_hand_bold, fill='#dc2626')

    cur_l += 4
    d5.text((mx5 + 20, lines5[cur_l] - 7), "Wait-Die vs Wound-Wait: Wait-Die (older waits, younger dies). Wound-Wait (older wounds younger).", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d5.text((mx5 + 20, lines5[cur_l] - 7), "(b) ARIES Recovery Algorithm 3 Phases:", font=font_hand_bold, fill=c_ink_dark)
    cur_l += 1
    d5.text((mx5 + 40, lines5[cur_l] - 7), "1. Analysis Phase: Scan WAL from checkpoint to reconstruct Active Transaction & Dirty Page Tables.", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d5.text((mx5 + 40, lines5[cur_l] - 7), "2. Redo Phase (Repeating History): Replays all actions forward to restore exact crash state.", font=font_hand, fill=c_ink_blue)
    cur_l += 1
    d5.text((mx5 + 40, lines5[cur_l] - 7), "3. Undo Phase: Reverses uncommitted active transactions backwards using Compensation Log Records (CLRs).", font=font_hand, fill=c_ink_blue)

    pages.append(p5)

    # ==============================================================
    # PAGE 6: PART B (Q26, Q27) & PART C (HOT Q28 CASE STUDY)
    # ==============================================================
    p6, d6, lines6, mx6 = make_ruled_page(6)

    # Q26: Query Optimization & Join Cost
    d6.text((mx6 - 68, lines6[0] - 6), "Q26", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d6, mx6 - 24, lines6[0] - 14)

    d6.text((mx6 + 20, lines6[0] - 7), "Heuristic Query Optimization & Block Nested Loop Join Cost:", font=font_hand_bold, fill=c_ink_dark)
    d6.text((mx6 + 20, lines6[1] - 7), "- Heuristic Pushdown: Push selection (salary > 75000) into Employee, dept_name='AI' into Dept.", font=font_hand, fill=c_ink_blue)
    d6.text((mx6 + 20, lines6[2] - 7), "- Cost Computation: |R| = 10,000 pages, |S| = 2,000 pages (outer), M = 52 buffer frames (B = 50).", font=font_hand, fill=c_ink_blue)
    d6.text((mx6 + 20, lines6[3] - 7), "  Cost = |S| + ceil(|S| / (M-2)) * |R| = 2000 + ceil(2000 / 50) * 10000 = 402,000 disk I/Os.", font=font_hand_bold, fill=c_ink_dark)

    # Q27: RAID & Distributed Concurrency
    d6.text((mx6 - 68, lines6[4] - 6), "Q27", font=font_hand_bold, fill=c_ink_dark)
    draw_checkmark(d6, mx6 - 24, lines6[4] - 14)
    d6.text((mx6 + 20, lines6[4] - 7), "RAID Levels: RAID 0 (Striping, 100% capacity, no fault tol); RAID 1 (Mirroring, 50% cap, high fault tol);", font=font_hand, fill=c_ink_blue)
    d6.text((mx6 + 20, lines6[5] - 7), "RAID 5 (Block striping with parity, (N-1)/N capacity, write penalty); RAID 10 (Striped mirrors).", font=font_hand, fill=c_ink_blue)
    d6.text((mx6 + 20, lines6[6] - 7), "Distributed 2PL: Centralized 2PL (single site bottleneck); Distributed 2PL (site autonomy, global deadlocks).", font=font_hand, fill=c_ink_blue)

    # Q28: PART C (HOT) Comprehensive System Architecture Case Study
    d6.text((mx6 + 25, lines6[7] - 8), "PART - C : HIGHER ORDER THINKING (HOT) - 10 MARKS", font=font_hand_bold, fill=c_stamp_purple)
    d6.line([(mx6 + 25, lines6[7]), (mx6 + 580, lines6[7])], fill=c_stamp_purple, width=2)

    d6.text((mx6 - 68, lines6[8] - 6), "Q28", font=font_hand_bold, fill=c_stamp_purple)
    draw_checkmark(d6, mx6 - 24, lines6[8] - 14)

    q28_text = [
        "Case Study: ApexPay Distributed Transaction Processing Tier (50,000 TPS across 3 Regions):",
        "(a) Atomic Commit vs Consensus Architecture:",
        "    - Problem with 2PC: Coordinator failure causes blocking; sites hold locks indefinitely during partition.",
        "    - Proposed Solution: Raft Consensus Sharding. Each shard is a 3-replica Raft group (US-East, EU, AP).",
        "    - Cross-shard transactions use 2-Phase Commit on top of Raft groups as participants -> Non-blocking!",
        "(b) MVCC & Snapshot Isolation Implementation:",
        "    - High-frequency account balance updates use Multi-Version Concurrency Control (MVCC).",
        "    - Reads see consistent snapshot as of transaction start timestamp (zero blocking read locks).",
        "    - Write Skew Prevention: Explicit SELECT ... FOR UPDATE or Serializable Snapshot Isolation (SSI).",
        "(c) Sharding Topology & Compensation Log:",
        "    - Consistent Hashing Ring with 256 virtual nodes per physical host distributes 64 shards uniformly.",
        "    - Cross-Shard Transfer (Node 12 -> Node 47): SAGA Pattern with Compensating Transaction Log.",
        "    - Step 1: Debit Account X on Shard 12 (status: PENDING_TRANSFER).",
        "    - Step 2: Credit Account Y on Shard 47. If Shard 47 times out, coordinator initiates COMPENSATE_REFUND."
    ]
    cur_l = 8
    for t in q28_text:
        if cur_l < len(lines6):
            d6.text((mx6 + 20, lines6[cur_l] - 7), t, font=font_hand, fill=c_ink_blue)
            cur_l += 1

    # End of Script Marker & Sign-off
    cur_l += 2
    d6.rectangle([(mx6 + 120, lines6[cur_l] - 15), (width - 150, lines6[cur_l] + 25)], outline='#64748b', fill='#f1f5f9')
    d6.text((width/2, lines6[cur_l] + 5), "--- END OF ANSWER SCRIPT • TOTAL 6 PAGES WRITTEN ---", font=font_print_bold, fill='#334155', anchor='mm')
    cur_l += 2
    d6.text((mx6 + 40, lines6[cur_l] - 7), "Candidate Signature: Aravind S.", font=font_hand_title, fill=c_ink_blue)
    d6.text((width - 400, lines6[cur_l] - 7), "Verified Invigilator: K. Ramanathan", font=font_hand_bold, fill='#b91c1c')
    draw_checkmark(d6, width - 40, lines6[cur_l] - 12)

    pages.append(p6)

    # ==============================================================
    # POST-PROCESSING: REALISTIC SCANNER SKEW & PAPER TEXTURE GRAIN
    # ==============================================================
    final_processed_pages = []
    skew_angles = [0.0, 0.22, -0.18, 0.25, -0.20, 0.15]

    for i, page_img in enumerate(pages):
        angle = skew_angles[i % len(skew_angles)]
        if abs(angle) > 0.01:
            rotated = page_img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor='#ebe7dd')
        else:
            rotated = page_img

        if images_out_dir:
            img_filename = f"page_{i+1}.jpg"
            img_filepath = os.path.join(images_out_dir, img_filename)
            rotated.save(img_filepath, "JPEG", quality=90)

        final_processed_pages.append(rotated)

    # Save as multi-page PDF
    final_processed_pages[0].save(
        output_pdf_path,
        "PDF",
        resolution=150.0,
        save_all=True,
        append_images=final_processed_pages[1:]
    )
    print(f"Realistic Scanned Answer Booklet PDF generated successfully at: {output_pdf_path}")
    return final_processed_pages

if __name__ == "__main__":
    pdf_path = os.path.abspath("CS301_Handwritten_Scanned_Answer_Script.pdf")
    img_dir = os.path.abspath("media/scanned_scripts/714021104001")
    create_scanned_booklet(pdf_path, img_dir)
    
    # Also copy to media/answer_scripts/ for immediate integration with student 1
    media_dest = os.path.abspath("media/answer_scripts/script_714021104001_CS301_1.pdf")
    import shutil
    shutil.copyfile(pdf_path, media_dest)
    print(f"Linked PDF to student assignment: {media_dest}")
    
    # Also copy as standalone media PDF
    shutil.copyfile(pdf_path, os.path.abspath("media/CS301_Handwritten_Scanned_Answer_Script.pdf"))
