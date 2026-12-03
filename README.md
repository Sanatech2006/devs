# DEVS – Digital Examination Valuation System

DEVS is a web-based college examination paper valuation system for managing answer script assignments, Bloom's Taxonomy question patterns (LOT, MOT, HOT), digital marks entry, moderation auditing, and mark sheet reporting.

## Technologies Used

- **Backend:** Python 3.13, Django 5.1
- **Database:** PostgreSQL (`psycopg` / `psycopg2-binary`)
- **Frontend:** Django Templates (HTML5), Tailwind CSS, Vanilla JavaScript
- **Utilities & Media:** `openpyxl` (Excel import/export), `PyMuPDF` & `reportlab` (PDF handling), `python-dotenv`, `whitenoise`

## Key Features

- **Role-Based Access Control:** Separate workflows and strict permission isolation for Administrators (`ADMIN`) and Examiners (`EXAMINER`).
- **Academic & Staff Management:** CRUD and Excel/CSV bulk upload for faculty/examiners, students, examinations, and subjects.
- **Dynamic Question Patterns:** Per-subject LOT, MOT, and HOT question configuration with batch generation and Excel import.
- **Script Assignment & PDF Ingestion:** Assign answer scripts to examiners and upload individual PDFs or bulk PDF/ZIP batches.
- **Digital Valuation Workspace:** Dual-pane scanned script viewer and marks entry form with real-time subtotal calculation, draft saving, and submission locking.
- **Monitoring, Moderation & Reports:** Live evaluation tracking, audit-logged reopening of submitted scripts, mark sheets, and CSV export.

## Installation & Setup

### Prerequisites
- Python 3.10+
- PostgreSQL 14+

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and update the settings as needed:
```env
SECRET_KEY=replace-with-a-long-random-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

DB_ENGINE=django.db.backends.postgresql
DB_NAME=devs_db
DB_USER=postgres
DB_PASSWORD=your_postgres_password
DB_HOST=127.0.0.1
DB_PORT=5432

DEVS_ADMIN_USERNAME=admin
DEVS_ADMIN_EMAIL=admin@college.edu
DEVS_ADMIN_PASSWORD=jmc
DEVS_EXAMINER_USERNAME=examiner
DEVS_EXAMINER_EMAIL=examiner@college.edu
DEVS_EXAMINER_PASSWORD=jmc
```

## Database Configuration

Ensure your PostgreSQL server is running and the target database (`DB_NAME`) exists, then run migrations and seed data:

```bash
python manage.py migrate
python manage.py seed_users
```

To populate sample examinations, subjects, question patterns, students, and script assignments in addition to the default users:
```bash
python manage.py seed_devs
```

> If the default accounts already exist and you need to reset their passwords to match `.env`, run `python manage.py seed_users --reset-passwords`.

## Running the Project

Start the development server:
```bash
python manage.py runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/` in your browser.

To run the automated test suite:
```bash
python manage.py test
```

## Default Login Credentials

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `jmc` |
| Examiner | `examiner` | `jmc` |
