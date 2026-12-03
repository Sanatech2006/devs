import os
from decimal import Decimal
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def generate_answer_script_pdf(assignment):
    """
    Generates a realistic multi-page examination answer script PDF for a student assignment.
    """
    media_dir = os.path.join(settings.MEDIA_ROOT, 'answer_scripts')
    os.makedirs(media_dir, exist_ok=True)

    filename = f"script_{assignment.student.register_number}_{assignment.subject.subject_code}_{assignment.id}.pdf"
    filepath = os.path.join(media_dir, filename)

    c = canvas.Canvas(filepath, pagesize=letter)
    width, height = letter

    student = assignment.student
    subject = assignment.subject
    exam = assignment.examination

    # ==========================================
    # PAGE 1: COVER PAGE
    # ==========================================
    # Header Border
    c.setStrokeColor(colors.HexColor('#1e293b'))
    c.setLineWidth(2)
    c.rect(36, 36, width - 72, height - 72)
    c.rect(40, 40, width - 80, height - 80)

    # University Header
    c.setFillColor(colors.HexColor('#0f172a'))
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2, height - 75, "COLLEGE OF ENGINEERING & TECHNOLOGY")
    c.setFont("Helvetica", 11)
    c.drawCentredString(width / 2, height - 92, "OFFICE OF THE CONTROLLER OF EXAMINATIONS")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(colors.HexColor('#2563eb'))
    c.drawCentredString(width / 2, height - 110, "END SEMESTER DIGITAL THEORY EXAMINATIONS")

    # Barcode Simulation
    c.setFillColor(colors.HexColor('#000000'))
    barcode_x = width - 200
    barcode_y = height - 165
    c.setFont("Courier-Bold", 8)
    c.drawString(barcode_x, barcode_y + 35, f"SCRIPT ID: {assignment.id:06d}")
    # Draw vertical barcode lines
    import random
    rng = random.Random(assignment.id * 17)
    x = barcode_x
    for _ in range(35):
        w = rng.choice([1, 2, 3])
        c.rect(x, barcode_y, w, 30, fill=1, stroke=0)
        x += w + rng.choice([1, 2])
    c.drawString(barcode_x, barcode_y - 10, f"*{student.register_number}*")

    # Candidate & Examination Details Box
    c.setStrokeColor(colors.HexColor('#cbd5e1'))
    c.setFillColor(colors.HexColor('#f8fafc'))
    c.rect(55, height - 280, width - 110, 100, fill=1, stroke=1)

    c.setFillColor(colors.HexColor('#0f172a'))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(70, height - 200, "Register Number:")
    c.setFont("Courier-Bold", 12)
    c.setFillColor(colors.HexColor('#1d4ed8'))
    c.drawString(175, height - 200, student.register_number)

    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor('#0f172a'))
    c.drawString(70, height - 220, "Student Name:")
    c.setFont("Helvetica", 10)
    c.drawString(175, height - 220, student.student_name)

    c.setFont("Helvetica-Bold", 10)
    c.drawString(70, height - 240, "Degree & Branch:")
    c.setFont("Helvetica", 10)
    c.drawString(175, height - 240, f"{student.course} ({student.department})")

    c.setFont("Helvetica-Bold", 10)
    c.drawString(70, height - 260, "Subject:")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(175, height - 260, f"{subject.subject_code} - {subject.subject_name}")

    # Instructions Box
    c.setStrokeColor(colors.HexColor('#94a3b8'))
    c.setFillColor(colors.HexColor('#ffffff'))
    c.rect(55, height - 380, width - 110, 85, fill=1, stroke=1)
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor('#b91c1c'))
    c.drawString(65, height - 305, "IMPORTANT INSTRUCTIONS TO VALUATOR / EXAMINER:")
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor('#334155'))
    c.drawString(65, height - 322, "1. Evaluate question by question strictly according to the approved marking scheme.")
    c.drawString(65, height - 336, "2. Marks must be entered in the corresponding LOT, MOT, and HOT entry sections.")
    c.drawString(65, height - 350, "3. Do not enter fractional marks other than in multiples of 0.5.")
    c.drawString(65, height - 364, "4. Verify totals before final submission. Submissions are cryptographically locked.")

    # Valuation Grid Preview on Cover Page
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor('#0f172a'))
    c.drawString(55, height - 410, "VALUATION SUMMARY RECORD (For Office Use):")

    table_top = height - 425
    col_w = (width - 110) / 4
    c.setStrokeColor(colors.HexColor('#64748b'))
    c.setFillColor(colors.HexColor('#f1f5f9'))
    c.rect(55, table_top - 25, width - 110, 25, fill=1, stroke=1)
    
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor('#0f172a'))
    c.drawString(65, table_top - 17, "Category")
    c.drawString(55 + col_w + 10, table_top - 17, "Questions Range")
    c.drawString(55 + col_w * 2 + 10, table_top - 17, "Max Marks")
    c.drawString(55 + col_w * 3 + 10, table_top - 17, "Marks Awarded")

    # Table rows derived dynamically from subject's configured questions
    questions = list(subject.questions.all().order_by('display_order', 'id'))
    category_meta = [
        ("Part A: Lower Order (LOT)", "LOT"),
        ("Part B: Middle Order (MOT)", "MOT"),
        ("Part C: Higher Order (HOT)", "HOT"),
    ]
    rows = []
    for label, cat_code in category_meta:
        cat_qs = [q for q in questions if q.category == cat_code]
        if cat_qs:
            q_range = (
                f"{cat_qs[0].question_number} - {cat_qs[-1].question_number}"
                if len(cat_qs) > 1
                else cat_qs[0].question_number
            )
            max_m = f"{sum(q.maximum_marks for q in cat_qs):.2f}"
        else:
            q_range = "None"
            max_m = "0.00"
        rows.append((label, q_range, max_m))

    cur_y = table_top - 25
    for cat, q_range, max_m in rows:
        c.rect(55, cur_y - 25, width - 110, 25, fill=0, stroke=1)
        c.setFont("Helvetica", 9)
        c.drawString(65, cur_y - 17, cat)
        c.drawString(55 + col_w + 10, cur_y - 17, q_range)
        c.drawString(55 + col_w * 2 + 10, cur_y - 17, max_m)
        cur_y -= 25

    # Grand Total row
    c.setFillColor(colors.HexColor('#f8fafc'))
    c.rect(55, cur_y - 25, width - 110, 25, fill=1, stroke=1)
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor('#0f172a'))
    c.drawString(65, cur_y - 17, "GRAND TOTAL")
    total_range = f"All Parts ({len(questions)} Qs)" if questions else "All Parts"
    c.drawString(55 + col_w + 10, cur_y - 17, total_range)
    c.drawString(55 + col_w * 2 + 10, cur_y - 17, str(subject.maximum_total_marks))
    cur_y -= 25

    # Valuator Signatures
    c.setFont("Helvetica", 9)
    c.drawString(70, 70, "Signature of Examiner: _______________________")
    c.drawString(width - 270, 70, "Date: _______________________")

    c.showPage()

    # ==========================================
    # PAGE 2: PART A (LOT ANSWERS Q1 - Q20)
    # ==========================================
    c.rect(36, 36, width - 72, height - 72)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, height - 55, f"Reg No: {student.register_number} | Subject: {subject.subject_code}")
    c.drawRightString(width - 50, height - 55, "Page 2 of 4")
    c.line(50, height - 60, width - 50, height - 60)

    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(colors.HexColor('#047857'))
    c.drawString(50, height - 80, "PART - A: LOWER ORDER THINKING (LOT) ANSWERS")
    c.setFillColor(colors.HexColor('#0f172a'))

    lot_answers = [
        ("Q1", "Define primary key.", "A primary key is a column or set of columns that uniquely identifies each row in a database table. It must be unique and cannot contain NULL values."),
        ("Q2", "What is DDL in SQL?", "DDL stands for Data Definition Language. It consists of SQL commands used to define database schema such as CREATE, ALTER, DROP, and TRUNCATE."),
        ("Q3", "State the First Normal Form (1NF).", "A relation is in 1NF if and only if the domain of each attribute contains only atomic (indivisible) values, and there are no repeating groups."),
        ("Q4", "What does ACID stand for?", "ACID stands for Atomicity, Consistency, Isolation, and Durability - properties that guarantee reliable transaction processing."),
        ("Q5", "Differentiate between DROP and TRUNCATE.", "DROP removes the table definition and all its data completely. TRUNCATE removes all rows quickly without removing the table structure."),
        ("Q6", "What is a Foreign Key?", "A foreign key is a field that references the primary key of another table, enforcing referential integrity between the two relations."),
        ("Q7", "Define functional dependency.", "A functional dependency X -> Y means that the value of X uniquely determines the value of Y in relation R."),
        ("Q8", "What is an index in DBMS?", "An index is a data structure (such as B-Tree or Hash) that improves the speed of data retrieval operations on a database table."),
        ("Q9", "Write syntax for inner join.", "SELECT columns FROM TableA INNER JOIN TableB ON TableA.id = TableB.a_id;"),
        ("Q10", "What is a transaction?", "A transaction is a logical unit of database processing that includes one or more database access operations (read or write)."),
    ]

    y_pos = height - 105
    for q_no, q_title, q_ans in lot_answers:
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(colors.HexColor('#1e40af'))
        c.drawString(50, y_pos, f"[{q_no}] {q_title}")
        c.setFont("Times-Roman", 9)
        c.setFillColor(colors.HexColor('#1e293b'))
        c.drawString(70, y_pos - 13, f"Ans: {q_ans[:90]}")
        if len(q_ans) > 90:
            c.drawString(95, y_pos - 24, q_ans[90:])
            y_pos -= 38
        else:
            y_pos -= 27

    # Q11 to Q20 brief list
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor('#047857'))
    c.drawString(50, y_pos, "LOT Continuation (Q11 to Q20):")
    y_pos -= 15

    for i in range(11, 21):
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(colors.HexColor('#1e40af'))
        c.drawString(50, y_pos, f"[Q{i}]")
        c.setFont("Times-Roman", 8)
        c.setFillColor(colors.HexColor('#1e293b'))
        c.drawString(75, y_pos, f"Student answer response discussing concept Q{i} accurately with relational properties and examples.")
        y_pos -= 16

    c.showPage()

    # ==========================================
    # PAGE 3: PART B (MOT ANSWERS Q21 - Q25)
    # ==========================================
    c.rect(36, 36, width - 72, height - 72)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, height - 55, f"Reg No: {student.register_number} | Subject: {subject.subject_code}")
    c.drawRightString(width - 50, height - 55, "Page 3 of 4")
    c.line(50, height - 60, width - 50, height - 60)

    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(colors.HexColor('#b45309'))
    c.drawString(50, height - 80, "PART - B: MIDDLE ORDER THINKING (MOT) ANSWERS")
    c.setFillColor(colors.HexColor('#0f172a'))

    mot_answers = [
        ("Q21", "Explain 2NF, 3NF, and BCNF normalization with suitable examples.", 
         "1. 2NF: Must be in 1NF and have no partial dependency (all non-prime attributes fully functionally dependent on candidate key).\n"
         "2. 3NF: Must be in 2NF and have no transitive dependency (X -> Y where X is superkey or Y is prime attribute).\n"
         "3. BCNF: Stricter than 3NF; for every functional dependency X -> Y, X must be a superkey."),
        ("Q22", "Describe Two-Phase Locking (2PL) Protocol and Strict 2PL.",
         "Two-Phase Locking ensures conflict serializability. It has two phases: Growing Phase (locks acquired, none released) and Shrinking Phase (locks released, none acquired). Strict 2PL requires exclusive locks to be held until transaction commit, preventing cascading aborts."),
        ("Q23", "Write SQL queries for complex joins and subqueries in an Employee-Department database.",
         "SELECT E.emp_name, D.dept_name, E.salary FROM Employee E JOIN Department D ON E.dept_id = D.dept_id WHERE E.salary > (SELECT AVG(salary) FROM Employee);"),
        ("Q24", "Construct a B+ Tree of order 4 inserting keys: 10, 20, 5, 15, 30, 25.",
         "Root splits at degree overflow. Leaves are linked sequentially for rapid range queries: [5, 10] -> [15, 20] -> [25, 30]. Search complexity is O(log N)."),
    ]

    y_pos = height - 105
    for q_no, q_title, q_body in mot_answers:
        c.setFont("Helvetica-Bold", 10)
        c.setFillColor(colors.HexColor('#9a3412'))
        c.drawString(50, y_pos, f"[{q_no}] {q_title}")
        y_pos -= 15
        c.setFont("Times-Roman", 9)
        c.setFillColor(colors.HexColor('#1e293b'))
        for line in q_body.split('\n'):
            c.drawString(65, y_pos, line)
            y_pos -= 14
        y_pos -= 10

    c.showPage()

    # ==========================================
    # PAGE 4: MOT CONTINUATION & PART C (HOT Q28)
    # ==========================================
    c.rect(36, 36, width - 72, height - 72)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, height - 55, f"Reg No: {student.register_number} | Subject: {subject.subject_code}")
    c.drawRightString(width - 50, height - 55, "Page 4 of 4")
    c.line(50, height - 60, width - 50, height - 60)

    # Q25-Q27 MOT
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor('#9a3412'))
    c.drawString(50, height - 80, "[Q25] Explain Deadlock Detection and Wait-For Graph (WFG).")
    c.setFont("Times-Roman", 9)
    c.setFillColor(colors.HexColor('#1e293b'))
    c.drawString(65, height - 95, "Deadlocks are represented by a directed graph G=(V,E). A cycle in WFG indicates deadlock.")
    c.drawString(65, height - 108, "Resolution requires selecting a victim transaction and rolling it back to a safe checkpoint.")

    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor('#9a3412'))
    c.drawString(50, height - 130, "[Q26 & Q27] Query Optimization Algorithms and Heuristics.")
    c.setFont("Times-Roman", 9)
    c.setFillColor(colors.HexColor('#1e293b'))
    c.drawString(65, height - 145, "Heuristic optimization: 1. Push selections down as far as possible. 2. Push projections down.")
    c.drawString(65, height - 158, "Cost-based optimization evaluates catalog statistics: disk page I/O, CPU cycles, and memory footprint.")

    c.line(50, height - 175, width - 50, height - 175)

    # PART C: HOT (Higher Order Thinking)
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(colors.HexColor('#6b21a8'))
    c.drawString(50, height - 195, "PART - C: HIGHER ORDER THINKING (HOT) ANSWERS")

    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor('#581c87'))
    c.drawString(50, height - 215, "[Q28] Design a Fault-Tolerant Distributed Banking Transaction System (10 Marks)")

    c.setFont("Times-Roman", 9)
    c.setFillColor(colors.HexColor('#1e293b'))
    hot_text = [
        "1. Architectural Overview: Multi-tier microservices architecture using Two-Phase Commit (2PC) protocol.",
        "   Coordinator site manages global transaction state; participant sites manage localized ledger shards.",
        "2. Concurrency Control: Multi-Version Concurrency Control (MVCC) + Strict 2PL for write conflicts.",
        "   Prevents dirty reads while allowing non-blocking read replicas for reporting dashboards.",
        "3. Distributed Commit Protocol (2PC):",
        "   - Prepare Phase: Coordinator sends PREPARE to all branch databases. Sites write to WAL and reply READY.",
        "   - Commit Phase: If all sites reply READY, coordinator logs GLOBAL_COMMIT and broadcasts COMMIT.",
        "4. Failure Recovery & Write-Ahead Logging (ARIES):",
        "   - Analysis Phase: Scans log from last checkpoint forward to reconstruct active transactions and dirty pages.",
        "   - Redo Phase: Replays all logged changes to ensure durability.",
        "   - Undo Phase: Rolls back all uncommitted transactions backwards in time to guarantee atomicity.",
        "5. High Availability: Raft Consensus quorum across 3 geographical availability zones with sub-second failover."
    ]

    y_pos = height - 235
    for line in hot_text:
        c.drawString(65, y_pos, line)
        y_pos -= 15

    # End of Script Marker
    c.setStrokeColor(colors.HexColor('#cbd5e1'))
    c.setFillColor(colors.HexColor('#f8fafc'))
    c.rect(width / 2 - 100, y_pos - 35, 200, 24, fill=1, stroke=1)
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor('#64748b'))
    c.drawCentredString(width / 2, y_pos - 20, "--- END OF ANSWER SCRIPT ---")

    c.showPage()
    c.save()

    # Relative path for Django FileField
    rel_path = f"answer_scripts/{filename}"
    return rel_path
