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
            username='staff_test_01',
            email='staff01@test.edu',
            password='initialpassword123',
            role=User.Role.EXAMINER
        )
        self.profile = StaffProfile.objects.create(
            user=self.examiner,
            staff_id='STF-TEST-01',
            staff_name='Test Faculty One',
            department='Computer Science',
            designation='Associate Professor'
        )
        self.client = Client()
        self.client.login(username='admin_staff_test', password='adminpassword123')

    def test_staff_update_form_valid_data(self):
        """Staff profile can be updated with valid email and details."""
        form = StaffUpdateForm(
            data={
                'staff_name': 'Test Faculty Updated',
                'department': 'Information Technology',
                'designation': 'Professor',
                'phone_number': '9876543210',
                'email': 'staff.updated@test.edu',
                'is_active': True,
                'new_password': '',
            },
            instance=self.profile
        )
        self.assertTrue(form.is_valid())
        updated_profile = form.save()
        self.assertEqual(updated_profile.staff_name, 'Test Faculty Updated')
        self.assertEqual(updated_profile.department, 'Information Technology')
        self.assertEqual(updated_profile.user.email, 'staff.updated@test.edu')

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
                'staff_name': 'Test Faculty One',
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
                'staff_name': 'Test Faculty One',
                'department': 'Computer Science',
                'designation': 'Associate Professor',
                'phone_number': '',
                'email': 'staff01@test.edu',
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
        ws.append(["STF-TEST-201", "Faculty Test 201", "Biotechnology", "Assistant Professor", "faculty.test201", "faculty201@college.edu", "+91 9123456789", "Faculty@Devs2026"])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        file = SimpleUploadedFile("staff.xlsx", out.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Step 1: Upload and preview
        res_upload = self.client.post(reverse('accounts:staff_bulk_upload'), {'file': file})
        self.assertEqual(res_upload.status_code, 200)
        self.assertTrue(res_upload.context['can_confirm'])
        self.assertEqual(res_upload.context['summary']['valid_count'], 1)
        self.assertFalse(User.objects.filter(username='faculty.test201').exists())

        # Step 2: Confirm
        res_confirm = self.client.post(reverse('accounts:staff_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertTrue(User.objects.filter(username='faculty.test201').exists())
        user = User.objects.get(username='faculty.test201')
        self.assertEqual(user.role, User.Role.EXAMINER)
        self.assertTrue(StaffProfile.objects.filter(user=user, staff_id='STF-TEST-201').exists())

    def test_staff_bulk_upload_duplicate_and_short_password_errors(self):
        """Duplicate staff ID/username or passwords under 6 characters are blocked."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Staff ID", "Staff Name", "Department", "Designation", "Username", "Email", "Phone Number", "Initial Password"])
        # Duplicate Staff ID with self.profile (STF-TEST-01)
        ws.append(["STF-TEST-01", "Duplicate Faculty", "CSE", "Prof", "dup_user", "dup@college.edu", "9999999999", "Pass123"])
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
    def test_seed_users_command_idempotent_and_credentials(self):
        """seed_users creates exactly admin/jmc and examiner/jmc idempotently with hashed passwords and login support."""
        out = io.StringIO()
        call_command('seed_users', stdout=out)
        output1 = out.getvalue()
        self.assertIn('DEVS User Management seeder completed successfully', output1)

        self.assertEqual(User.objects.count(), 2)
        admin_user = User.objects.get(username='admin')
        examiner_user = User.objects.get(username='examiner')

        self.assertEqual(admin_user.role, User.Role.ADMIN)
        self.assertTrue(admin_user.is_admin)
        self.assertTrue(admin_user.is_superuser)
        self.assertNotEqual(admin_user.password, 'jmc')
        self.assertTrue(admin_user.check_password('jmc'))

        self.assertEqual(examiner_user.role, User.Role.EXAMINER)
        self.assertTrue(examiner_user.is_examiner)
        self.assertFalse(examiner_user.is_admin)
        self.assertNotEqual(examiner_user.password, 'jmc')
        self.assertTrue(examiner_user.check_password('jmc'))

        # Verify both accounts can log in through the login view and have expected permissions
        admin_client = Client()
        res_admin_login = admin_client.post(
            reverse('accounts:login'),
            {'username': 'admin', 'password': 'jmc'},
            follow=True,
        )
        self.assertEqual(res_admin_login.status_code, 200)
        self.assertRedirects(res_admin_login, reverse('reports:admin_dashboard'))

        examiner_client = Client()
        res_examiner_login = examiner_client.post(
            reverse('accounts:login'),
            {'username': 'examiner', 'password': 'jmc'},
            follow=True,
        )
        self.assertEqual(res_examiner_login.status_code, 200)
        self.assertRedirects(res_examiner_login, reverse('valuation:examiner_dashboard'))

        # Examiner is blocked from admin-only views
        res_examiner_admin = examiner_client.get(reverse('reports:admin_dashboard'))
        self.assertRedirects(res_examiner_admin, reverse('valuation:examiner_dashboard'))

        # Run second time to confirm no duplicates are created
        out2 = io.StringIO()
        call_command('seed_users', stdout=out2)
        output2 = out2.getvalue()
        self.assertIn('DEVS User Management seeder completed successfully without duplicates', output2)
        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(User.objects.filter(username='admin').count(), 1)
        self.assertEqual(User.objects.filter(username='examiner').count(), 1)

    def test_seed_devs_command_idempotent(self):
        """seed_devs seeds academic data idempotently using only admin and examiner."""
        out = io.StringIO()
        call_command('seed_devs', stdout=out)
        self.assertIn('Successfully seeded DEVS database', out.getvalue())
        self.assertEqual(User.objects.count(), 2)

        # Second run does not create duplicate users
        out2 = io.StringIO()
        call_command('seed_devs', stdout=out2)
        self.assertEqual(User.objects.count(), 2)


class AccountSecurityTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='sec_admin',
            email='sec_admin@test.edu',
            password='StrongAdminPass@123',
            role=User.Role.ADMIN,
        )
        self.examiner = User.objects.create_user(
            username='sec_examiner',
            email='sec_examiner@test.edu',
            password='StrongExaminerPass@123',
            role=User.Role.EXAMINER,
        )
        self.profile = StaffProfile.objects.create(
            user=self.examiner,
            staff_id='STF-SEC-01',
            staff_name='Dr. Security Test',
            department='CSE',
            designation='Professor',
        )
        self.client = Client()

    def test_is_staff_property_matches_admin_privileges(self):
        self.assertTrue(self.admin.is_staff)
        self.assertFalse(self.examiner.is_staff)

    def test_logout_and_toggle_status_require_post(self):
        self.client.login(username='sec_admin', password='StrongAdminPass@123')

        res_get_toggle = self.client.get(reverse('accounts:staff_toggle_status', args=[self.profile.pk]))
        self.assertEqual(res_get_toggle.status_code, 405)
        self.examiner.refresh_from_db()
        self.assertTrue(self.examiner.is_active)

        res_post_toggle = self.client.post(reverse('accounts:staff_toggle_status', args=[self.profile.pk]))
        self.assertEqual(res_post_toggle.status_code, 302)
        self.examiner.refresh_from_db()
        self.assertFalse(self.examiner.is_active)

        res_get_logout = self.client.get(reverse('accounts:logout'))
        self.assertEqual(res_get_logout.status_code, 405)

        res_post_logout = self.client.post(reverse('accounts:logout'))
        self.assertEqual(res_post_logout.status_code, 302)

