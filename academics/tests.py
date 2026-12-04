import io
from decimal import Decimal
import openpyxl
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse
from academics.models import Course, Student
from accounts.models import User


class StudentBulkUploadTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            username='admin_academic',
            email='admin_academic@test.edu',
            password='adminpassword123',
            role=User.Role.ADMIN
        )
        self.client.login(username='admin_academic', password='adminpassword123')

    def test_student_download_template_excel(self):
        """Administrator can download the standardized student Excel (.xlsx) template."""
        response = self.client.get(reverse('academics:student_download_template'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertIn('attachment; filename="devs_student_upload_template.xlsx"', response['Content-Disposition'])

        # Verify Excel content
        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        sheet = wb.active
        headers = [cell.value for cell in sheet[1]]
        self.assertEqual(headers, ['Register Number', 'Student Name', 'Department', 'Course', 'Year', 'Semester'])

    def test_student_bulk_upload_preview_and_confirm_flow(self):
        """
        Tests the 2-step preview and confirmation workflow:
        1. Upload Excel -> validated preview displayed, zero DB writes.
        2. Explicit Confirm -> permanent atomic write to database.
        """
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Register Number", "Student Name", "Department", "Course", "Year", "Semester"])
        ws.append(["REG_TEST_01", "Test Student 01", "Computer Science", "B.E. CSE", 3, 5])
        ws.append(["REG_TEST_02", "Test Student 02", "Information Technology", "B.Tech IT", 2, 3])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("students.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Step 1: Upload and Preview
        res_upload = self.client.post(reverse('academics:student_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertTrue(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['valid_count'], 2)
        self.assertEqual(res_upload.context['summary']['error_count'], 0)

        # Crucial: No records in DB yet!
        self.assertFalse(Student.objects.filter(register_number='REG_TEST_01').exists())
        self.assertFalse(Student.objects.filter(register_number='REG_TEST_02').exists())

        # Step 2: Confirm
        res_confirm = self.client.post(reverse('academics:student_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertRedirects(res_confirm, reverse('academics:student_list'))

        # Now records are in DB
        self.assertTrue(Student.objects.filter(register_number='REG_TEST_01').exists())
        self.assertTrue(Student.objects.filter(register_number='REG_TEST_02').exists())
        s1 = Student.objects.get(register_number='REG_TEST_01')
        self.assertEqual(s1.year, 3)
        self.assertEqual(s1.semester, 5)

    def test_student_bulk_upload_mandatory_year_and_semester(self):
        """Year and Semester are strictly mandatory. Missing or invalid values block insertion."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Register Number", "Student Name", "Department", "Course", "Year", "Semester"])
        ws.append(["REG_BAD_01", "Invalid Student", "Computer Science", "B.E. CSE", "", 5])  # Missing Year
        ws.append(["REG_BAD_02", "Invalid Student 2", "Computer Science", "B.E. CSE", 2, ""])  # Missing Semester

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("students_missing.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        res_upload = self.client.post(reverse('academics:student_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['error_count'], 2)

        # Attempting confirm fails
        res_confirm = self.client.post(reverse('academics:student_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertEqual(Student.objects.count(), 0)

    def test_student_bulk_upload_duplicate_detection(self):
        """Duplicate register numbers in DB or within file are blocked."""
        Student.objects.create(
            register_number='REG_EXIST_01',
            student_name='Original Student',
            department='CSE',
            course='B.E. CSE',
            year=1,
            semester=1
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Register Number", "Student Name", "Department", "Course", "Year", "Semester"])
        ws.append(["REG_EXIST_01", "Duplicate In DB", "CSE", "B.E. CSE", 1, 1])
        ws.append(["REG_DUP_02", "First Occurrence", "IT", "B.Tech IT", 2, 3])
        ws.append(["REG_DUP_02", "Second Occurrence", "IT", "B.Tech IT", 2, 3])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("duplicates.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res_upload = self.client.post(reverse('academics:student_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertTrue(res_upload.context['summary']['has_errors'])


class CourseBulkUploadTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            username='admin_course',
            email='admin_course@test.edu',
            password='adminpassword123',
            role=User.Role.ADMIN
        )
        self.client.login(username='admin_course', password='adminpassword123')

    def test_course_download_template_excel(self):
        """Administrator can download the standardized course Excel (.xlsx) template with exact 6-column order."""
        response = self.client.get(reverse('academics:course_download_template'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertIn('attachment; filename="devs_course_upload_template.xlsx"', response['Content-Disposition'])

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        sheet = wb.active
        headers = [cell.value for cell in sheet[1]]
        self.assertEqual(
            headers,
            ['Packet Number', 'Course Code', 'Course Title', 'Year', 'Semester', 'Number of Answer Scripts'],
        )

    def test_course_bulk_upload_preview_and_confirm_flow(self):
        """Tests uploading courses with exact 6-column structure and verifying preview and atomic confirm."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Packet Number", "Course Code", "Course Title", "Year", "Semester", "Number of Answer Scripts"])
        ws.append([105, "CS801", "Compiler Design", 3, 6, 65])
        ws.append([106, "CS802", "Network Security", 3, 6, 58])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("courses.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Step 1: Upload and preview
        res_upload = self.client.post(reverse('academics:course_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertTrue(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['valid_count'], 2)
        self.assertFalse(Course.objects.filter(course_code='CS801').exists())

        # Step 2: Confirm
        res_confirm = self.client.post(reverse('academics:course_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertTrue(Course.objects.filter(course_code='CS801').exists())
        course = Course.objects.get(course_code='CS801')
        self.assertEqual(course.packet_number, 105)
        self.assertEqual(course.year, 3)
        self.assertEqual(course.semester, 6)
        self.assertEqual(course.number_of_answer_scripts, 65)
        self.assertEqual(course.maximum_total_marks, Decimal('75.00'))
        self.assertEqual(course.questions.count(), 28)

    def test_course_bulk_upload_missing_packet_number_rejected(self):
        """Course upload missing packet_number is rejected."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Packet Number", "Course Code", "Course Title", "Year", "Semester", "Number of Answer Scripts"])
        ws.append(["", "CS803", "Data Mining", 3, 6, 40])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("course_invalid.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res_upload = self.client.post(reverse('academics:course_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['error_count'], 1)
        self.assertFalse(Course.objects.filter(course_code='CS803').exists())

    def test_course_bulk_upload_duplicate_packet_number_rejected(self):
        """Duplicate packet_number in DB or within the same spreadsheet is rejected."""
        Course.objects.create(
            packet_number=201,
            course_code='CS201',
            course_name='Existing Packet Course',
            year=2,
            semester=3,
            number_of_answer_scripts=30,
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Packet Number", "Course Code", "Course Title", "Year", "Semester", "Number of Answer Scripts"])
        ws.append([201, "CS820", "Duplicate DB Packet", 2, 3, 30])
        ws.append([202, "CS821", "First File Packet", 2, 3, 30])
        ws.append([202, "CS822", "Duplicate File Packet", 2, 3, 30])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("dup_packets.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res_upload = self.client.post(reverse('academics:course_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['error_count'], 2)
        self.assertFalse(Course.objects.filter(course_code__in=['CS820', 'CS821', 'CS822']).exists())

    def test_course_bulk_upload_invalid_number_of_answer_scripts_rejected(self):
        """Course upload with zero, negative, or missing number_of_answer_scripts is rejected."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Packet Number", "Course Code", "Course Title", "Year", "Semester", "Number of Answer Scripts"])
        ws.append([107, "CS804", "Distributed Systems", 3, 6, 0])
        ws.append([108, "CS805", "Cloud Security", 3, 6, -5])
        ws.append([109, "CS806", "Edge Computing", 3, 6, ""])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("course_invalid_scripts.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res_upload = self.client.post(reverse('academics:course_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['error_count'], 3)
        self.assertFalse(Course.objects.filter(course_code__in=['CS804', 'CS805', 'CS806']).exists())

    def test_course_number_of_answer_scripts_validation_and_db_constraint(self):
        """number_of_answer_scripts enforces positive integer >= 1 at form, model, and database levels."""
        # Form rejects 0 and negative values
        res_zero = self.client.post(reverse('academics:course_create'), {
            'packet_number': 110,
            'course_code': 'CS810',
            'course_name': 'Test Zero Scripts',
            'year': 3,
            'semester': 5,
            'maximum_total_marks': 75,
            'number_of_answer_scripts': 0,
        })
        self.assertEqual(res_zero.status_code, 200)
        self.assertFalse(Course.objects.filter(course_code='CS810').exists())

        # Model full_clean rejects 0
        course_zero = Course(
            packet_number=111,
            course_code='CS811',
            course_name='Model Validation Test',
            department='Computer Science',
            year=3,
            semester=5,
            maximum_total_marks=Decimal('75.00'),
            number_of_answer_scripts=0,
        )
        with self.assertRaises(ValidationError):
            course_zero.full_clean()

        # Database CheckConstraint rejects 0 even on direct save
        with self.assertRaises(IntegrityError):
            Course.objects.create(
                packet_number=112,
                course_code='CS812',
                course_name='DB Constraint Test',
                department='Computer Science',
                year=3,
                semester=5,
                maximum_total_marks=Decimal('75.00'),
                number_of_answer_scripts=0,
            )
