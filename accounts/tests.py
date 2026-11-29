import io
import os
import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from accounts.forms import StaffUpdateForm
from accounts.models import StaffProfile, User


class StaffManagementTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin_staff_test',
            email='admin_staff@test.edu',
            password='adminpassword123',
            role=User.Role.ADMIN
        )
        self.examiner = User.objects.create_user(
            username='staff_john',
            email='john@test.edu',
            password='initialpassword123',
            role=User.Role.EXAMINER
        )
        self.profile = StaffProfile.objects.create(
            user=self.examiner,
            staff_id='STF-JOHN-01',
            staff_name='Dr. John Doe',
            department='Computer Science',
            designation='Associate Professor'
        )
        self.client = Client()
        self.client.login(username='admin_staff_test', password='adminpassword123')

    def test_staff_update_form_valid_data(self):
        """Staff profile can be updated with valid email and details."""
        form = StaffUpdateForm(
            data={
                'staff_name': 'Dr. Johnathan Doe',
                'department': 'Information Technology',
                'designation': 'Professor',
                'phone_number': '9876543210',
                'email': 'johnathan.doe@test.edu',
                'is_active': True,
                'new_password': '',
            },
            instance=self.profile
        )
        self.assertTrue(form.is_valid())
        updated_profile = form.save()
        self.assertEqual(updated_profile.staff_name, 'Dr. Johnathan Doe')
        self.assertEqual(updated_profile.department, 'Information Technology')
        self.assertEqual(updated_profile.user.email, 'johnathan.doe@test.edu')

    def test_staff_update_form_duplicate_email_rejected(self):
        """Staff update form rejects an email already belonging to another user."""
        User.objects.create_user(
            username='other_user',
            email='existing_email@test.edu',
            password='password123',
            role=User.Role.EXAMINER
        )
        form = StaffUpdateForm(
            data={
                'staff_name': 'Dr. John Doe',
                'department': 'Computer Science',
                'designation': 'Associate Professor',
                'phone_number': '',
                'email': 'existing_email@test.edu',
                'is_active': True,
                'new_password': '',
            },
            instance=self.profile
        )
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)
        self.assertIn('already exists', form.errors['email'][0])

    def test_staff_update_form_weak_password_rejected_gracefully(self):
        """Weak new_password in StaffUpdateForm is rejected in form clean without 500 error."""
        form = StaffUpdateForm(
            data={
                'staff_name': 'Dr. John Doe',
                'department': 'Computer Science',
                'designation': 'Associate Professor',
                'phone_number': '',
                'email': 'john@test.edu',
                'is_active': True,
                'new_password': '123',  # too short / weak
            },
            instance=self.profile
        )
        self.assertFalse(form.is_valid())
        self.assertIn('new_password', form.errors)

    def test_staff_download_template_excel(self):
        """Administrator can download the standardized faculty Excel (.xlsx) template."""
        response = self.client.get(reverse('accounts:staff_download_template'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertIn('attachment; filename="devs_staff_upload_template.xlsx"', response['Content-Disposition'])

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        sheet = wb.active
        headers = [cell.value for cell in sheet[1]]
        self.assertIn('Staff ID', headers)
        self.assertIn('Initial Password', headers)

    def test_staff_bulk_upload_preview_and_confirm(self):
        """Tests uploading staff Excel with pre-validation preview and confirmation commit."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Staff ID", "Staff Name", "Department", "Designation", "Username", "Email", "Phone Number", "Initial Password"])
        ws.append(["STF-TEST-201", "Dr. Meera Patel", "Biotechnology", "Assistant Professor", "meera.patel", "meera@college.edu", "+91 9123456789", "Faculty@Devs2026"])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("staff.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Step 1: Upload and preview
        res_upload = self.client.post(reverse('accounts:staff_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertTrue(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['valid_count'], 1)
        self.assertFalse(User.objects.filter(username='meera.patel').exists())

        # Step 2: Confirm
        res_confirm = self.client.post(reverse('accounts:staff_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertTrue(User.objects.filter(username='meera.patel').exists())
        user = User.objects.get(username='meera.patel')
        self.assertEqual(user.role, User.Role.EXAMINER)
        self.assertTrue(StaffProfile.objects.filter(user=user, staff_id='STF-TEST-201').exists())

    def test_staff_bulk_upload_duplicate_and_short_password_errors(self):
        """Duplicate staff ID/username or passwords under 6 characters are blocked."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Staff ID", "Staff Name", "Department", "Designation", "Username", "Email", "Phone Number", "Initial Password"])
        # Duplicate Staff ID with self.profile (STF-JOHN-01)
        ws.append(["STF-JOHN-01", "Duplicate Faculty", "CSE", "Prof", "dup_user", "dup@college.edu", "9999999999", "Pass123"])
        # Password too short
        ws.append(["STF-SHORT-02", "Short Pass Faculty", "CSE", "Prof", "short_user", "short@college.edu", "9999999999", "123"])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("bad_staff.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res_upload = self.client.post(reverse('accounts:staff_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertFalse(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['error_count'], 2)


class UserSeederTests(TestCase):
    def test_seed_users_command_idempotent(self):
        """seed_users can be executed multiple times safely without producing duplicate users or errors."""
        out = io.StringIO()
        call_command('seed_users', stdout=out)
        output1 = out.getvalue()
        self.assertIn('DEVS User Management seeder completed successfully', output1)

        # Count users
        admin_count1 = User.objects.filter(username='admin').count()
        examiner_count1 = User.objects.filter(role=User.Role.EXAMINER).count()
        self.assertEqual(admin_count1, 1)

        # Run second time
        out2 = io.StringIO()
        call_command('seed_users', stdout=out2)
        output2 = out2.getvalue()
        self.assertIn('DEVS User Management seeder completed successfully without duplicates', output2)

        admin_count2 = User.objects.filter(username='admin').count()
        examiner_count2 = User.objects.filter(role=User.Role.EXAMINER).count()
        self.assertEqual(admin_count1, admin_count2)
        self.assertEqual(examiner_count1, examiner_count2)
