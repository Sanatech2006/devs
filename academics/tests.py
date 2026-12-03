import io
from decimal import Decimal
import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from academics.models import Student, Subject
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


class SubjectBulkUploadTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            username='admin_subject',
            email='admin_subject@test.edu',
            password='adminpassword123',
            role=User.Role.ADMIN
        )
        self.client.login(username='admin_subject', password='adminpassword123')

    def test_subject_download_template_excel(self):
        """Administrator can download the standardized subject Excel (.xlsx) template with packet_number."""
        response = self.client.get(reverse('academics:subject_download_template'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertIn('attachment; filename="devs_subject_upload_template.xlsx"', response['Content-Disposition'])

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        sheet = wb.active
        headers = [cell.value for cell in sheet[1]]
        self.assertIn('Packet Number', headers)
        self.assertIn('Subject Code', headers)

    def test_subject_bulk_upload_preview_and_confirm_flow(self):
        """Tests uploading subjects with packet_number and verifying preview and atomic confirm."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Subject Code", "Subject Name", "Department", "Semester", "Maximum Total Marks", "Packet Number"])
        ws.append(["CS801", "Compiler Design", "Computer Science", 6, 100, 105])
        ws.append(["CS802", "Network Security", "Computer Science", 6, 100, 106])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("subjects.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Step 1: Upload and preview
        res_upload = self.client.post(reverse('academics:subject_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertTrue(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['valid_count'], 2)
        self.assertFalse(Subject.objects.filter(subject_code='CS801').exists())

        # Step 2: Confirm
        res_confirm = self.client.post(reverse('academics:subject_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertTrue(Subject.objects.filter(subject_code='CS801').exists())
        sub = Subject.objects.get(subject_code='CS801')
        self.assertEqual(sub.packet_number, 105)
        self.assertEqual(sub.maximum_total_marks, Decimal('100.0'))
        self.assertEqual(sub.questions.count(), 28)

    def test_subject_bulk_upload_missing_packet_number_rejected(self):
        """Subject upload missing packet_number is rejected."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Subject Code", "Subject Name", "Department", "Semester", "Maximum Total Marks", "Packet Number"])
        ws.append(["CS803", "Data Mining", "Computer Science", 6, 100, ""])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("sub_invalid.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res_upload = self.client.post(reverse('academics:subject_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['error_count'], 1)
        self.assertFalse(Subject.objects.filter(subject_code='CS803').exists())
