# DEVS – Digital Examination Valuation System

**DEVS (Digital Examination Valuation System)** is a comprehensive, institutional-grade college examination paper valuation web application built using **Python Django**, **PostgreSQL**, **HTML5**, **Tailwind CSS**, and **Vanilla JavaScript**.

The application streamlines the post-examination answer script valuation process, enabling college administrators to dynamically configure subject question patterns (categorized under Bloom's Taxonomy: LOT, MOT, and HOT), assign answer scripts to examiners, monitor valuation progress in real-time, generate academic mark sheets, and securely control the submission and reopening of evaluated scripts.

---

## 1. Key Features

### For Administrators
- **Executive Analytics Dashboard**: Instant visibility into total examiners, enrolled students, active examination sessions, subjects, total script assignments, and live evaluation completion percentages.
- **Staff & Examiner Management**: Complete CRUD operations for teaching staff accounts, linking Django user credentials with institutional `StaffProfile` details (Staff ID, designation, department, contact number).
- **Student Information Management**: Student records registry with Register/Roll Number, department, course, year, and semester.
- **Examination Sessions**: Configure examination cycles (Regular, Arrear, Supplementary) with academic years, date ranges, and statuses (`DRAFT`, `ACTIVE`, `COMPLETED`).
- **Subject Management**: Unique subject codes, department association, semester level, and maximum total marks.
- **Dynamic Question Pattern Configuration**:
  - Independent question pattern for every subject (never hardcoded).
  - Categorization into **LOT** (Lower Order Thinking), **MOT** (Middle Order Thinking), and **HOT** (Higher Order Thinking).
  - Configurable maximum marks, display order, and compulsory/optional indicators.
  - **Batch Question Generator**: 1-click generation of sequential question blocks (e.g. Q1–Q20 LOT 1 mark each; Q21–Q27 MOT 10 marks each; Q28 HOT 10 marks).
- **Manual & Bulk Script Assignment**: Assign examination answer scripts to designated examiners with student multi-selection, real-time filtering, and strict database uniqueness prevention.
- **Scanned Answer Script Ingestion & Uploads**:
  - **Quick Upload Modal**: Upload or replace scanned answer booklet PDFs directly from the Assignment table for individual students with one click.
  - **Batch & ZIP Ingestion**: Bulk upload multiple PDF documents or a `.zip` archive from high-speed ADF scanners with automatic register number extraction and script linking.
  - **Integrated PDF Viewing**: Automatically renders uploaded scripts in a dual-pane split view alongside the marks entry form.
- **Valuation Monitoring & Scrutiny Control**: Live oversight of all evaluation statuses (`PENDING`, `IN_PROGRESS`, `SUBMITTED`), with the administrative authority to reopen submitted evaluations with mandatory audit justification remarks.
- **Academic Reports**:
  - Examination-wise progress bars and completion percentages.
  - Subject-wise valuation progress tracking.
  - Examiner workload and submission rates.
  - Comprehensive student mark sheets with LOT, MOT, HOT breakdown and Grand Total.
  - One-click **Export to CSV** for official college records.

### For Examiners / Teaching Staff
- **Personalized Workspace**: Secure dashboard listing only answer scripts specifically assigned to the logged-in examiner.
- **Strict Role-Based Isolation**: Examiners are strictly prohibited from viewing or modifying answer scripts assigned to other faculty members.
- **Dynamic Marks Entry Interface**:
  - Displays student details (Register Number, Name, Department, Subject, Maximum Marks).
  - Dynamic rendering of questions categorized into LOT, MOT, and HOT.
  - **Real-Time Client-Side Calculation**: Immediate automatic calculation of LOT Subtotal, MOT Subtotal, HOT Subtotal, and Grand Total as marks are typed.
  - **Instant Visual Validation**: Real-time error tooltips and red highlights if marks are negative or exceed the question's configured maximum marks.
- **Draft Saving**: Save entered marks as a draft (`IN_PROGRESS`) and resume valuation at any time without locking the script.
- **Final Submission & Locking**:
  - Confirmation dialog displaying calculated category subtotals and Grand Total before committing.
  - Server-side verification ensuring all compulsory questions are graded and within legal mark boundaries.
  - Transitions assignment status to `SUBMITTED`, saves final `EvaluationSummary`, logs audit action, and permanently locks the marks entry interface to prevent unauthorized tampering.
- **Read-Only Verification**: View finalized mark sheets with question breakdown, timestamps, and audit history.

---

## 2. Technology Stack

| Component | Technology | Description |
|---|---|---|
| **Backend** | Python 3.13 / Django 5.1 | Django MVT Architecture |
| **Database** | PostgreSQL 18.2 | Primary relational database |
| **Database Driver** | `psycopg2-binary` | High-performance PostgreSQL adapter |
| **Authentication** | Django Auth + Custom User | Role-Based Access Control (`ADMIN`, `EXAMINER`) |
| **Frontend Templates** | Django Templates / HTML5 | Modular, accessible, server-rendered views |
| **Styling** | Tailwind CSS (v3.4 CDN) | Clean, responsive academic UI design |
| **Client Scripting** | Vanilla JavaScript | Real-time totals computation and client validation |
| **Configuration** | `python-dotenv` | Twelve-Factor App environment configuration |

---

## 3. Database Architecture & Models

The PostgreSQL database (`devs_db`) contains 10 core entities with constraints and relational integrity:

```mermaid
erDiagram
    User ||--o| StaffProfile : "has"
    User ||--o{ ScriptAssignment : "evaluates (as examiner)"
    User ||--o{ ScriptAssignment : "creates (as admin)"
    User ||--o{ EvaluationAuditLog : "performs"
    
    Student ||--o{ ScriptAssignment : "assigned"
    Examination ||--o{ ScriptAssignment : "conducts"
    Subject ||--o{ ScriptAssignment : "examined in"
    Subject ||--o{ Question : "contains pattern"
    
    ScriptAssignment ||--o{ StudentMark : "contains"
    Question ||--o{ StudentMark : "graded by"
    ScriptAssignment ||--o| EvaluationSummary : "summarized in"
    ScriptAssignment ||--o{ EvaluationAuditLog : "audited by"
```

### Model Specifications

1. **`User` (`accounts_user`)**: Custom user extending `AbstractUser` with role choices `ADMIN` and `EXAMINER`.
2. **`StaffProfile` (`accounts_staffprofile`)**: One-to-one extension with `staff_id` (unique), `staff_name`, `department`, `designation`, and `phone_number`.
3. **`Student` (`academics_student`)**: `register_number` (unique), `student_name`, `department`, `course`, `year`, and `semester`.
4. **`Examination` (`academics_examination`)**: `examination_name`, `academic_year`, `semester`, `examination_type`, `start_date`, `end_date`, and `status` (`DRAFT`, `ACTIVE`, `COMPLETED`).
5. **`Subject` (`academics_subject`)**: `subject_code` (unique), `subject_name`, `department`, `semester`, and `maximum_total_marks`.
6. **`Question` (`valuation_question`)**:
   - `subject` (FK), `question_number`, `category` (`LOT`, `MOT`, `HOT`), `maximum_marks`, `display_order`, `is_compulsory`.
   - **Constraint**: `UniqueConstraint(fields=['subject', 'question_number'])`.
7. **`ScriptAssignment` (`valuation_scriptassignment`)**:
   - `examination` (FK), `subject` (FK), `student` (FK), `examiner` (FK), `assigned_by` (FK), `evaluation_status` (`PENDING`, `IN_PROGRESS`, `SUBMITTED`), `assigned_date`, `submitted_at`.
   - **Constraint**: `UniqueConstraint(fields=['examination', 'subject', 'student'])` prevents duplicate assignments.
8. **`StudentMark` (`valuation_studentmark`)**:
   - `script_assignment` (FK), `question` (FK), `marks_obtained`, `entered_at`, `updated_at`.
   - **Constraint**: `UniqueConstraint(fields=['script_assignment', 'question'])` prevents duplicate marks.
   - **Validation**: Enforces non-negative marks and `marks_obtained <= question.maximum_marks`.
9. **`EvaluationSummary` (`valuation_evaluationsummary`)**:
   - One-to-one with `ScriptAssignment`.
   - Fields: `lot_total`, `mot_total`, `hot_total`, `grand_total`, `submitted_at`.
10. **`EvaluationAuditLog` (`valuation_evaluationauditlog`)**:
    - `script_assignment` (FK), `performed_by` (FK), `action` (`DRAFT_SAVED`, `SUBMITTED`, `REOPENED`, `MARKS_UPDATED`), `remarks`, `timestamp`.

---

## 4. Project Folder Structure

```
DEVS/
├── manage.py
├── .env                          # Environment variables (PostgreSQL connection, secret keys)
├── .env.example                  # Template configuration file
├── .gitignore                    # Git exclusions
├── README.md                     # Comprehensive documentation
├── devs_project/                 # Project core configuration
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py               # Configured for PostgreSQL, Auth & Custom Apps
│   ├── urls.py                   # Master routing
│   └── wsgi.py
├── accounts/                     # App 1: Authentication, Roles, Staff CRUD
│   ├── admin.py
│   ├── apps.py
│   ├── decorators.py             # @admin_required, @examiner_required
│   ├── forms.py                  # LoginForm, StaffCreationForm, StaffUpdateForm
│   ├── models.py                 # User, StaffProfile
│   ├── urls.py
│   ├── views.py
│   └── management/commands/seed_devs.py   # Complete database seeder
├── academics/                    # App 2: Students, Subjects, Examinations
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py                  # StudentForm, ExaminationForm, SubjectForm
│   ├── models.py                 # Student, Examination, Subject
│   ├── urls.py
│   └── views.py
├── valuation/                    # App 3: Questions, Assignments, Marks Entry
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py                  # QuestionForm, BatchGenerator, AssignmentForm, ReopenForm
│   ├── models.py                 # Question, ScriptAssignment, StudentMark, Summary, AuditLog
│   ├── tests.py                  # 12 comprehensive automated test scenarios
│   ├── urls.py
│   └── views.py
├── reports/                      # App 4: Progress analytics & Marksheets
│   ├── apps.py
│   ├── urls.py
│   └── views.py                  # Progress reports, Marksheets, CSV export
└── templates/                    # Reusable responsive Tailwind HTML5 templates
    ├── base.html                 # Master layout with responsive sidebar & top bar
    ├── accounts/
    │   ├── login.html            # Institutional portal sign-in
    │   ├── staff_list.html
    │   ├── staff_form.html
    │   └── staff_confirm_delete.html
    ├── academics/
    │   ├── student_list.html
    │   ├── student_form.html
    │   ├── student_confirm_delete.html
    │   ├── examination_list.html
    │   ├── examination_form.html
    │   ├── examination_confirm_delete.html
    │   ├── subject_list.html
    │   ├── subject_form.html
    │   └── subject_confirm_delete.html
    ├── valuation/
    │   ├── question_hub.html
    │   ├── question_subject_manage.html
    │   ├── question_form.html
    │   ├── question_batch_generate.html
    │   ├── question_confirm_delete.html
    │   ├── assignment_list.html
    │   ├── assignment_form.html
    │   ├── assignment_confirm_delete.html
    │   ├── examiner_dashboard.html
    │   ├── marks_entry.html      # Flagship interface with live JS calculations
    │   ├── marks_view.html       # Locked read-only view with audit history
    │   ├── monitoring_list.html
    │   └── evaluation_reopen.html
    └── reports/
        ├── admin_dashboard.html  # Key metrics, progress bar, active exams, audit log
        ├── progress_report.html  # Exam, subject, examiner progress
        └── marksheet_report.html # Student marks breakdown + CSV export
```

---

## 5. Local Setup and Execution Instructions

### Prerequisites
- Python 3.10+ installed
- PostgreSQL 14+ installed (default port `5432` or custom port `5433`)
- Python packages: `Django`, `psycopg2-binary`, `python-dotenv` (already installed)

### Step 1: Configure Environment Variables
Create or verify `.env` in the project root:

```env
SECRET_KEY=django-insecure-devs-valuation-system-secure-key-2026-production-ready
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database Configuration (PostgreSQL)
DB_ENGINE=django.db.backends.postgresql
DB_NAME=devs_db
DB_USER=postgres
DB_PASSWORD=
DB_HOST=127.0.0.1
DB_PORT=5433
```

### Step 2: Initialize & Start PostgreSQL (if using local instance)
If using the local project cluster:
```powershell
# Start PostgreSQL server daemon
& "C:\Program Files\PostgreSQL\18\bin\postgres.exe" -D "c:\Users\ELCOT\Documents\Projects\DEVS\pgdata"
```

### Step 3: Run Database Migrations
Create and execute all database tables in PostgreSQL:
```bash
python manage.py makemigrations
python manage.py migrate
```

### Step 4: Populate Seed Data
Populate the database with realistic administrative, examiner, examination, question pattern, and student evaluation records:
```bash
python manage.py seed_devs
```

### Step 5: Start Development Server
```bash
python manage.py runserver 127.0.0.1:8000
```
Open your web browser and navigate to:
[http://127.0.0.1:8000/](http://127.0.0.1:8000/)

---

## 6. Default Login Credentials

| Role | Username | Password | Notes |
|---|---|---|---|
| **Administrator** | `admin` | `admin123` | Full administrative control, user/script management, reports, reopening |
| **Examiner 1** | `examiner1` | `exam123` | Dr. Rajesh Kumar (CSE Professor) – Has CS301 assigned scripts |
| **Examiner 2** | `examiner2` | `exam123` | Dr. Priya Sharma (IT Associate Professor) – Has CS301 & CS302 scripts |
| **Examiner 3** | `examiner3` | `exam123` | Prof. Anand Verma (ECE Assistant Professor) |

---

## 7. Automated Test Suite Results

The project includes an automated test suite verifying all 14 required core scenarios:

```bash
python manage.py test
```

### Verification Scenarios Tested:
1. `test_admin_can_create_and_manage_staff`: PASS
2. `test_admin_can_add_students`: PASS
3. `test_admin_can_create_examinations_and_subjects`: PASS
4. `test_different_subjects_have_different_question_patterns`: PASS (CS301 with 28 Qs vs CS302 with 18 Qs)
5. `test_admin_can_assign_scripts_and_prevent_duplicates`: PASS (Database constraint verified)
6. `test_examiners_only_see_their_own_assignments`: PASS (Dashboard isolation + 403 Forbidden check)
7. `test_marks_validation_and_calculations`: PASS (LOT, MOT, HOT totals & Grand Total verified)
8. `test_draft_saving_and_editing`: PASS (In-progress state and editing verified)
9. `test_submitted_evaluation_locked_from_examiner_modification`: PASS (Redirection to read-only view)
10. `test_admin_can_reopen_evaluation`: PASS (Status reset to IN_PROGRESS + audit log entry verified)
11. `test_duplicate_question_marks_prevented`: PASS (Unique constraint on assignment + question verified)
12. `test_marksheet_csv_export`: PASS (CSV content type & disposition verified)

**Result: 12 tests executed in 27.2s, 0 failures, 0 errors.**
