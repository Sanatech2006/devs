from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import Course, Examination, Student
from accounts.models import StaffProfile, User
from valuation.models import EvaluationAuditLog, EvaluationSummary, Question, ScriptAssignment, StudentMark


class DEVSSystemTests(TestCase):
    def setUp(self):
        # 1. Create Admin
        self.admin = User.objects.create_superuser(
            username='admin_test',
            email='admin@test.edu',
            password='adminpassword',
            role=User.Role.ADMIN
        )

        # 2. Create Examiners
        self.examiner1 = User.objects.create_user(
            username='examiner_one',
            email='ex1@test.edu',
            password='testpassword',
            role=User.Role.EXAMINER
        )
        self.profile1 = StaffProfile.objects.create(
            user=self.examiner1,
            staff_id='STF-001',
            staff_name='Dr. Examiner One',
            department='Computer Science',
            designation='Professor'
        )

        self.examiner2 = User.objects.create_user(
            username='examiner_two',
            email='ex2@test.edu',
            password='testpassword',
            role=User.Role.EXAMINER
        )
        self.profile2 = StaffProfile.objects.create(
            user=self.examiner2,
            staff_id='STF-002',
            staff_name='Dr. Examiner Two',
            department='Information Technology',
            designation='Associate Professor'
        )

        # 3. Create Examination
        self.exam = Examination.objects.create(
            examination_name='Fall 2026 Regular Exams',
            academic_year='2026-2027',
            semester='Sem 5',
            examination_type='Regular',
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timezone.timedelta(days=30),
            status=Examination.Status.ACTIVE
        )

        # 4. Create Courses
        self.course_cs301 = Course.objects.create(
            packet_number=301,
            course_code='CS301',
            course_name='Database Management Systems',
            department='Computer Science',
            year=3,
            semester=5,
            maximum_total_marks=Decimal('100.00'),
            number_of_answer_scripts=2,
        )

        self.course_cs302 = Course.objects.create(
            packet_number=302,
            course_code='CS302',
            course_name='Operating Systems',
            department='Computer Science',
            year=3,
            semester=5,
            maximum_total_marks=Decimal('100.00'),
            number_of_answer_scripts=2,
        )

        # 5. Create Students
        self.student1 = Student.objects.create(
            register_number='REG1001',
            student_name='Student Alice',
            department='Computer Science',
            course='B.E. CSE',
            year=3,
            semester=5
        )

        self.student2 = Student.objects.create(
            register_number='REG1002',
            student_name='Student Bob',
            department='Computer Science',
            course='B.E. CSE',
            year=3,
            semester=5
        )

        self.client = Client()

    def test_admin_can_create_and_manage_staff(self):
        """Admin can create and manage staff accounts."""
        self.client.login(username='admin_test', password='adminpassword')
        response = self.client.post(reverse('accounts:staff_create'), {
            'username': 'newstaff',
            'email': 'newstaff@test.edu',
            'password': 'strongpassword123',
            'staff_id': 'STF-NEW-99',
            'staff_name': 'Dr. New Staff',
            'department': 'Mechanical',
            'designation': 'Assistant Professor',
            'phone_number': '1234567890'
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='newstaff').exists())
        self.assertTrue(StaffProfile.objects.filter(staff_id='STF-NEW-99').exists())

    def test_admin_can_add_students(self):
        """Admin can add students."""
        self.client.login(username='admin_test', password='adminpassword')
        response = self.client.post(reverse('academics:student_create'), {
            'register_number': 'REG9999',
            'student_name': 'Test New Student',
            'department': 'Computer Science',
            'course': 'B.E. CSE',
            'year': 2,
            'semester': 4
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Student.objects.filter(register_number='REG9999').exists())

    def test_admin_can_create_examinations_and_courses(self):
        """Admin can create examinations and courses."""
        self.client.login(username='admin_test', password='adminpassword')
        
        # Test Exam Creation
        res_exam = self.client.post(reverse('academics:examination_create'), {
            'examination_name': 'Mid-Term Nov 2026',
            'academic_year': '2026-2027',
            'semester': 'Odd',
            'examination_type': 'Mid-Term',
            'start_date': '2026-11-10',
            'end_date': '2026-11-20',
            'status': 'ACTIVE'
        })
        self.assertEqual(res_exam.status_code, 302)
        self.assertTrue(Examination.objects.filter(examination_name='Mid-Term Nov 2026').exists())

        # Test Course Creation
        res_course = self.client.post(reverse('academics:course_create'), {
            'packet_number': 105,
            'course_code': 'CS999',
            'course_name': 'Artificial Intelligence',
            'department': 'Computer Science',
            'year': 3,
            'semester': 6,
            'maximum_total_marks': 100.0,
            'number_of_answer_scripts': 45,
        })
        self.assertEqual(res_course.status_code, 302)
        course_cs999 = Course.objects.get(course_code='CS999')
        self.assertEqual(course_cs999.number_of_answer_scripts, 45)
        self.assertEqual(course_cs999.questions.count(), 28)
        self.assertEqual(course_cs999.questions.filter(category=Question.Category.LOT, maximum_marks=Decimal('1.00')).count(), 15)
        self.assertEqual(course_cs999.questions.filter(category=Question.Category.LOT, maximum_marks=Decimal('2.00')).count(), 5)
        self.assertEqual(course_cs999.questions.filter(category=Question.Category.MOT, maximum_marks=Decimal('4.00')).count(), 5)
        self.assertEqual(course_cs999.questions.filter(category=Question.Category.MOT, maximum_marks=Decimal('10.00')).count(), 2)
        self.assertEqual(course_cs999.questions.filter(category=Question.Category.HOT, maximum_marks=Decimal('10.00')).count(), 1)
        self.assertEqual(sum(q.maximum_marks for q in course_cs999.questions.all()), Decimal('75.00'))

    def test_different_courses_have_different_question_patterns(self):
        """Different courses can have different question patterns and question counts."""
        # CS301 Pattern: 20 LOT (1 mark), 7 MOT (10 marks), 1 HOT (10 marks) = 28 questions
        for i in range(1, 21):
            Question.objects.create(
                course=self.course_cs301,
                question_number=f"Q{i}",
                category=Question.Category.LOT,
                maximum_marks=Decimal('1.00'),
                display_order=i
            )
        for i in range(21, 28):
            Question.objects.create(
                course=self.course_cs301,
                question_number=f"Q{i}",
                category=Question.Category.MOT,
                maximum_marks=Decimal('10.00'),
                display_order=i
            )
        Question.objects.create(
            course=self.course_cs301,
            question_number="Q28",
            category=Question.Category.HOT,
            maximum_marks=Decimal('10.00'),
            display_order=28
        )

        # CS302 Pattern: 10 LOT (2 marks), 5 MOT (10 marks), 3 HOT (10 marks) = 18 questions
        for i in range(1, 11):
            Question.objects.create(
                course=self.course_cs302,
                question_number=f"Q{i}",
                category=Question.Category.LOT,
                maximum_marks=Decimal('2.00'),
                display_order=i
            )
        for i in range(11, 16):
            Question.objects.create(
                course=self.course_cs302,
                question_number=f"Q{i}",
                category=Question.Category.MOT,
                maximum_marks=Decimal('10.00'),
                display_order=i
            )
        for i in range(16, 19):
            Question.objects.create(
                course=self.course_cs302,
                question_number=f"Q{i}",
                category=Question.Category.HOT,
                maximum_marks=Decimal('10.00'),
                display_order=i
            )

        self.assertEqual(self.course_cs301.questions.count(), 28)
        self.assertEqual(self.course_cs302.questions.count(), 18)
        self.assertEqual(self.course_cs301.questions.filter(category='LOT').count(), 20)
        self.assertEqual(self.course_cs302.questions.filter(category='LOT').count(), 10)

    def test_admin_can_assign_scripts_and_prevent_duplicates(self):
        """Admin can assign scripts to examiners and duplicate assignments are prevented."""
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            assigned_by=self.admin
        )
        self.assertEqual(assignment.evaluation_status, ScriptAssignment.Status.PENDING)

        # Duplicate assignment attempt for same exam, course, and student must raise IntegrityError
        with self.assertRaises(IntegrityError):
            ScriptAssignment.objects.create(
                examination=self.exam,
                course=self.course_cs301,
                student=self.student1,
                examiner=self.examiner2,
                assigned_by=self.admin
            )

    def test_examiners_only_see_their_own_assignments(self):
        """Examiners only see their own assignments and cannot access other examiners' assignments."""
        assignment1 = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf'
        )
        assignment2 = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student2,
            examiner=self.examiner2,
            answer_script_pdf='answer_scripts/2026/11/test2.pdf'
        )

        # Examiner 1 views dashboard
        self.client.login(username='examiner_one', password='testpassword')
        res1 = self.client.get(reverse('valuation:examiner_dashboard'))
        self.assertEqual(res1.status_code, 200)
        self.assertContains(res1, self.student1.register_number)
        self.assertNotContains(res1, self.student2.register_number)

        # Examiner 1 attempts to evaluate Examiner 2's script -> PermissionDenied (403)
        res_forbidden = self.client.get(reverse('valuation:marks_entry', args=[assignment2.id]))
        self.assertEqual(res_forbidden.status_code, 403)

    def test_marks_validation_and_calculations(self):
        """Test LOT, MOT, HOT totals, grand total, and invalid marks rejection."""
        # Setup questions for CS301
        q_lot = Question.objects.create(
            course=self.course_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('5.00'),
            display_order=1
        )
        q_mot = Question.objects.create(
            course=self.course_cs301,
            question_number='Q2',
            category=Question.Category.MOT,
            maximum_marks=Decimal('15.00'),
            display_order=2
        )
        q_hot = Question.objects.create(
            course=self.course_cs301,
            question_number='Q3',
            category=Question.Category.HOT,
            maximum_marks=Decimal('20.00'),
            display_order=3
        )

        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf'
        )

        # Test invalid marks at model level
        with self.assertRaises(ValidationError):
            mark = StudentMark(script_assignment=assignment, question=q_lot, marks_obtained=Decimal('-2.00'))
            mark.full_clean()

        with self.assertRaises(ValidationError):
            # Exceeding maximum marks of 5.00
            mark = StudentMark(script_assignment=assignment, question=q_lot, marks_obtained=Decimal('6.00'))
            mark.full_clean()

        # Login examiner1 and submit valid evaluation via HTTP POST
        self.client.login(username='examiner_one', password='testpassword')
        response = self.client.post(reverse('valuation:marks_entry', args=[assignment.id]), {
            'action': 'submit_final',
            f'marks_{q_lot.id}': '4.50',
            f'marks_{q_mot.id}': '12.00',
            f'marks_{q_hot.id}': '18.00',
        })
        self.assertEqual(response.status_code, 302)

        # Refresh assignment
        assignment.refresh_from_db()
        self.assertEqual(assignment.evaluation_status, ScriptAssignment.Status.SUBMITTED)
        self.assertTrue(assignment.is_locked)

        # Verify Summary and Calculations
        summary = assignment.summary
        self.assertEqual(summary.lot_total, Decimal('4.50'))
        self.assertEqual(summary.mot_total, Decimal('12.00'))
        self.assertEqual(summary.hot_total, Decimal('18.00'))
        self.assertEqual(summary.grand_total, Decimal('34.50'))

    def test_draft_saving_and_editing(self):
        """Draft evaluations can be saved, edited, and don't lock the assignment."""
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )

        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf'
        )

        self.client.login(username='examiner_one', password='testpassword')
        
        # Save Draft 1
        res1 = self.client.post(reverse('valuation:marks_entry', args=[assignment.id]), {
            'action': 'save_draft',
            f'marks_{q1.id}': '7.00',
        })
        self.assertEqual(res1.status_code, 302)
        assignment.refresh_from_db()
        self.assertEqual(assignment.evaluation_status, ScriptAssignment.Status.IN_PROGRESS)
        self.assertFalse(assignment.is_locked)
        self.assertEqual(StudentMark.objects.get(script_assignment=assignment, question=q1).marks_obtained, Decimal('7.00'))

        # Edit Draft 2
        res2 = self.client.post(reverse('valuation:marks_entry', args=[assignment.id]), {
            'action': 'save_draft',
            f'marks_{q1.id}': '8.50',
        })
        self.assertEqual(res2.status_code, 302)
        self.assertEqual(StudentMark.objects.get(script_assignment=assignment, question=q1).marks_obtained, Decimal('8.50'))

    def test_submitted_evaluation_locked_from_examiner_modification(self):
        """Submitted evaluations cannot be modified by the examiner."""
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            evaluation_status=ScriptAssignment.Status.SUBMITTED,
            submitted_at=timezone.now()
        )
        StudentMark.objects.create(
            script_assignment=assignment,
            question=q1,
            marks_obtained=Decimal('9.00')
        )

        self.client.login(username='examiner_one', password='testpassword')
        
        # Accessing marks_entry redirects to read-only marks_view
        res = self.client.get(reverse('valuation:marks_entry', args=[assignment.id]))
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse('valuation:marks_view', args=[assignment.id]), res.url)

    def test_admin_can_reopen_evaluation(self):
        """Admin can reopen a submitted evaluation with audit log remarks."""
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            evaluation_status=ScriptAssignment.Status.SUBMITTED,
            submitted_at=timezone.now()
        )

        # Admin reopens
        self.client.login(username='admin_test', password='adminpassword')
        res = self.client.post(reverse('valuation:evaluation_reopen', args=[assignment.id]), {
            'remarks': 'Marks re-check requested by scrutiny committee.'
        })
        self.assertEqual(res.status_code, 302)

        assignment.refresh_from_db()
        self.assertEqual(assignment.evaluation_status, ScriptAssignment.Status.IN_PROGRESS)
        self.assertFalse(assignment.is_locked)

        # Verify audit log
        audit = EvaluationAuditLog.objects.filter(
            script_assignment=assignment,
            action=EvaluationAuditLog.Action.REOPENED
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.remarks, 'Marks re-check requested by scrutiny committee.')
        self.assertEqual(audit.performed_by, self.admin)

    def test_duplicate_question_marks_prevented(self):
        """Duplicate question marks records for the same assignment and question are prevented."""
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf'
        )
        StudentMark.objects.create(
            script_assignment=assignment,
            question=q1,
            marks_obtained=Decimal('8.00')
        )

        with self.assertRaises((ValidationError, IntegrityError)):
            StudentMark.objects.create(
                script_assignment=assignment,
                question=q1,
                marks_obtained=Decimal('9.00')
            )

    def test_marksheet_csv_export(self):
        """Admin can export marksheet report to CSV."""
        self.client.login(username='admin_test', password='adminpassword')
        response = self.client.get(reverse('reports:marksheet_export_csv'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('attachment; filename=', response['Content-Disposition'])

    def test_single_script_pdf_upload(self):
        """Admin can upload a scanned answer script PDF for an assignment."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.login(username='admin_test', password='adminpassword')

        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf'
        )
        dummy_pdf = SimpleUploadedFile("test_script.pdf", b"%PDF-1.4 dummy pdf content", content_type="application/pdf")
        response = self.client.post(
            reverse('valuation:assignment_upload_pdf', kwargs={'pk': assignment.pk}),
            {'answer_script_pdf': dummy_pdf},
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        assignment.refresh_from_db()
        self.assertTrue(bool(assignment.answer_script_pdf))
        self.assertTrue(assignment.answer_script_pdf.name.endswith('.pdf'))

    def test_bulk_script_upload_get(self):
        """Admin can access the bulk script upload page."""
        self.client.login(username='admin_test', password='adminpassword')
        response = self.client.get(reverse('valuation:bulk_upload_scripts'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Upload Scanned Student Answer Sheets')

    def test_cannot_upload_pdf_to_submitted_assignment(self):
        """Admin cannot upload or overwrite a script for an assignment that is already submitted."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.login(username='admin_test', password='adminpassword')
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            evaluation_status=ScriptAssignment.Status.SUBMITTED,
            submitted_at=timezone.now()
        )
        dummy_pdf = SimpleUploadedFile("new_script.pdf", b"%PDF-1.4 dummy", content_type="application/pdf")
        response = self.client.post(
            reverse('valuation:assignment_upload_pdf', kwargs={'pk': assignment.pk}),
            {'answer_script_pdf': dummy_pdf},
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already been submitted and locked")
        assignment.refresh_from_db()
        self.assertFalse(bool(assignment.answer_script_pdf))

    def test_cannot_submit_marks_exceeding_course_maximum(self):
        """Examiner cannot submit final marks where grand total exceeds course maximum total marks."""
        # CS301 has maximum_total_marks = 100.00
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q1',
            category=Question.Category.HOT,
            maximum_marks=Decimal('120.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf'
        )
        self.client.login(username='examiner_one', password='testpassword')
        response = self.client.post(
            reverse('valuation:marks_entry', args=[assignment.id]),
            {
                'action': 'submit_final',
                f'marks_{q1.id}': '110.00',  # Exceeds CS301 maximum total of 100.00
            },
            follow=True
        )
        self.assertEqual(response.status_code, 200)
        messages_list = [str(m) for m in response.context['messages']]
        self.assertTrue(any("exceeds the course's maximum configured marks" in m for m in messages_list))
        assignment.refresh_from_db()
        self.assertNotEqual(assignment.evaluation_status, ScriptAssignment.Status.SUBMITTED)

    def test_examiner_dashboard_excludes_unuploaded_scripts(self):
        """Assignments without uploaded PDF scripts are excluded from examiner dashboard and marks entry."""
        unuploaded_assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf=None
        )
        self.client.login(username='examiner_one', password='testpassword')
        res = self.client.get(reverse('valuation:examiner_dashboard'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context['total_assigned'], 0)
        self.assertNotContains(res, self.student1.register_number)

        # Attempt to access marks entry for unuploaded script redirects to dashboard with warning
        marks_res = self.client.get(reverse('valuation:marks_entry', args=[unuploaded_assignment.id]), follow=True)
        self.assertEqual(marks_res.status_code, 200)
        self.assertRedirects(marks_res, reverse('valuation:examiner_dashboard'))
        messages_list = [str(m) for m in marks_res.context['messages']]
        self.assertTrue(any("No scanned answer script has been uploaded yet" in m for m in messages_list))

    def test_examiner_dashboard_empty_state_rendered(self):
        """Examiner dashboard displays a dedicated empty state container when 0 scripts are assigned."""
        self.client.login(username='examiner_one', password='testpassword')
        res = self.client.get(reverse('valuation:examiner_dashboard'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context['total_assigned'], 0)
        self.assertContains(res, "No Answer Scripts Assigned Yet")
        self.assertContains(res, "Examiner Account Active")
        self.assertContains(res, "Refresh Queue")

    def test_question_download_template(self):
        """Admin can download the standardized Excel template pre-filled with the 28-question default pattern."""
        import io
        import openpyxl

        self.client.login(username='admin_test', password='adminpassword')
        response = self.client.get(reverse('valuation:question_download_template'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        self.assertIn('devs_question_pattern_template.xlsx', response['Content-Disposition'])

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        self.assertEqual(len(rows), 28)
        self.assertEqual(rows[0][1:], ('Q1', 1.0, 'LOT'))
        self.assertEqual(rows[14][1:], ('Q15', 1.0, 'LOT'))
        self.assertEqual(rows[15][1:], ('Q16', 2.0, 'LOT'))
        self.assertEqual(rows[19][1:], ('Q20', 2.0, 'LOT'))
        self.assertEqual(rows[20][1:], ('Q21', 4.0, 'MOT'))
        self.assertEqual(rows[24][1:], ('Q25', 4.0, 'MOT'))
        self.assertEqual(rows[25][1:], ('Q26', 10.0, 'MOT'))
        self.assertEqual(rows[26][1:], ('Q27', 10.0, 'MOT'))
        self.assertEqual(rows[27][1:], ('Q28', 10.0, 'HOT'))

    def test_question_bulk_upload_valid_preview_and_confirm(self):
        """Admin can upload an Excel file with question patterns, preview it, and confirm insertion."""
        import io
        import openpyxl
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.login(username='admin_test', password='adminpassword')

        # 1. Create a valid test Excel workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Course Code', 'Question', 'Max Marks', 'Category'])
        ws.append(['CS301', 'Q1', 2.0, 'lot'])  # case-insensitive test
        ws.append(['CS301', 'Q2', 5.0, 'MOT'])
        ws.append(['CS302', 'Q1', 10.0, 'Hot']) # case-insensitive test
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        excel_file = SimpleUploadedFile(
            "questions.xlsx",
            buf.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        # 2. Upload file to preview view
        preview_res = self.client.post(
            reverse('valuation:question_bulk_upload'),
            {'file': excel_file}
        )
        self.assertEqual(preview_res.status_code, 200)
        self.assertTrue(preview_res.context['can_confirm'])
        self.assertEqual(preview_res.context['summary']['valid_count'], 3)
        self.assertEqual(preview_res.context['summary']['error_count'], 0)
        self.assertIn('question_preview_data', self.client.session)
        # Database must NOT have inserted any questions yet
        self.assertEqual(Question.objects.count(), 0)

        # 3. Confirm insertion
        confirm_res = self.client.post(reverse('valuation:question_bulk_confirm'))
        self.assertEqual(confirm_res.status_code, 302)
        self.assertRedirects(confirm_res, reverse('valuation:question_hub'))

        # 4. Verify questions exist in DB with correct values
        self.assertEqual(Question.objects.count(), 3)
        q1_cs301 = Question.objects.get(course=self.course_cs301, question_number='Q1')
        self.assertEqual(q1_cs301.category, Question.Category.LOT)
        self.assertEqual(q1_cs301.maximum_marks, Decimal('2.00'))

        q2_cs301 = Question.objects.get(course=self.course_cs301, question_number='Q2')
        self.assertEqual(q2_cs301.category, Question.Category.MOT)
        self.assertEqual(q2_cs301.maximum_marks, Decimal('5.00'))

        q1_cs302 = Question.objects.get(course=self.course_cs302, question_number='Q1')
        self.assertEqual(q1_cs302.category, Question.Category.HOT)
        self.assertEqual(q1_cs302.maximum_marks, Decimal('10.00'))

    def test_question_bulk_upload_validation_errors_block_insertion(self):
        """Errors in spreadsheet (missing fields, invalid category, non-existent course, duplicates) block database insertion."""
        import io
        import openpyxl
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.login(username='admin_test', password='adminpassword')

        # Existing question in DB to test duplicate check
        Question.objects.create(
            course=self.course_cs301,
            question_number='Q_EXISTS',
            category=Question.Category.LOT,
            maximum_marks=Decimal('2.00')
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Course Code', 'Question', 'Max Marks', 'Category'])
        ws.append(['NONEXISTENT', 'Q1', 2.0, 'LOT'])     # Invalid course
        ws.append(['CS301', 'Q2', 2.0, 'INVALID_CAT'])   # Invalid category
        ws.append(['CS301', 'Q3', 0.1, 'LOT'])           # Max marks < 0.5
        ws.append(['CS301', 'Q_EXISTS', 2.0, 'LOT'])     # Already exists in DB
        ws.append(['CS301', 'Q_DUP', 2.0, 'LOT'])        # Duplicate in file row 1
        ws.append(['CS301', 'Q_DUP', 2.0, 'LOT'])        # Duplicate in file row 2
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        excel_file = SimpleUploadedFile("invalid.xlsx", buf.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        res = self.client.post(
            reverse('valuation:question_bulk_upload'),
            {'file': excel_file}
        )
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.context['can_confirm'])
        self.assertGreater(res.context['summary']['error_count'], 0)
        self.assertNotIn('question_preview_data', self.client.session)

        # Confirm count in DB is still only the initial 1
        self.assertEqual(Question.objects.count(), 1)

        # Attempting to POST confirm directly without session data must fail
        confirm_res = self.client.post(reverse('valuation:question_bulk_confirm'))
        self.assertEqual(confirm_res.status_code, 302)
        self.assertRedirects(confirm_res, reverse('valuation:question_bulk_upload'))
        self.assertEqual(Question.objects.count(), 1)

    def test_question_bulk_upload_missing_columns(self):
        """Spreadsheet missing any of the 4 mandatory columns displays a clear error."""
        import io
        import openpyxl
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.login(username='admin_test', password='adminpassword')

        wb = openpyxl.Workbook()
        ws = wb.active
        # Missing 'Category'
        ws.append(['Course Code', 'Question', 'Max Marks'])
        ws.append(['CS301', 'Q1', 2.0])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        excel_file = SimpleUploadedFile("missing_col.xlsx", buf.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        res = self.client.post(
            reverse('valuation:question_bulk_upload'),
            {'file': excel_file}
        )
        self.assertEqual(res.status_code, 200)
        messages_list = [str(m) for m in res.context['messages']]
        self.assertTrue(any("missing required columns" in m for m in messages_list))
        self.assertIsNone(res.context['preview_rows'])

    def test_excel_upload_replaces_default_pattern_and_blocks_when_marks_exist(self):
        """Admin can replace a course code's default 28-question pattern via Excel unless student marks exist."""
        import io
        import openpyxl
        from django.core.files.uploadedfile import SimpleUploadedFile
        from valuation.services.default_pattern import apply_default_question_pattern

        self.client.login(username='admin_test', password='adminpassword')
        apply_default_question_pattern(self.course_cs301)
        self.assertEqual(self.course_cs301.questions.count(), 28)

        # Upload custom pattern replacing the default 28 questions for CS301
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Course Code', 'Question', 'Max Marks', 'Category'])
        ws.append(['CS301', 'Q1', 5.0, 'LOT'])
        ws.append(['CS301', 'Q2', 15.0, 'MOT'])
        ws.append(['CS301', 'Q3', 20.0, 'HOT'])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        excel_file = SimpleUploadedFile(
            "override.xlsx",
            buf.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        res_preview = self.client.post(reverse('valuation:question_bulk_upload'), {'file': excel_file})
        self.assertEqual(res_preview.status_code, 200)
        self.assertTrue(res_preview.context['can_confirm'])

        res_confirm = self.client.post(reverse('valuation:question_bulk_confirm'))
        self.assertEqual(res_confirm.status_code, 302)
        self.assertEqual(self.course_cs301.questions.count(), 3)
        self.assertEqual(sum(q.maximum_marks for q in self.course_cs301.questions.all()), Decimal('40.00'))

        # Now record a StudentMark against CS301 and confirm Excel replacement is blocked
        q1 = self.course_cs301.questions.get(question_number='Q1')
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            assigned_by=self.admin,
        )
        StudentMark.objects.create(script_assignment=assignment, question=q1, marks_obtained=Decimal('4.00'))

        buf2 = io.BytesIO()
        wb.save(buf2)
        buf2.seek(0)
        excel_file2 = SimpleUploadedFile(
            "blocked.xlsx",
            buf2.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        res_blocked = self.client.post(reverse('valuation:question_bulk_upload'), {'file': excel_file2})
        self.assertEqual(res_blocked.status_code, 200)
        self.assertFalse(res_blocked.context['can_confirm'])

    def test_rejected_final_submit_does_not_commit_marks_atomically(self):
        """If final submission exceeds course maximum_total_marks, zero marks are committed."""
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q_MAX',
            category=Question.Category.HOT,
            maximum_marks=Decimal('120.00'),
            display_order=1,
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf',
        )
        self.client.login(username='examiner_one', password='testpassword')
        response = self.client.post(
            reverse('valuation:marks_entry', args=[assignment.id]),
            {'action': 'submit_final', f'marks_{q1.id}': '110.00'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(StudentMark.objects.filter(script_assignment=assignment).exists())
        assignment.refresh_from_db()
        self.assertEqual(assignment.evaluation_status, ScriptAssignment.Status.PENDING)

    def test_marks_entry_ajax_validation_error_returns_400_json(self):
        """AJAX draft save with invalid negative marks returns structured 400 JSON errors."""
        q1 = Question.objects.create(
            course=self.course_cs301,
            question_number='Q_AJAX',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1,
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course_cs301,
            student=self.student1,
            examiner=self.examiner1,
            answer_script_pdf='answer_scripts/2026/11/test1.pdf',
        )
        self.client.login(username='examiner_one', password='testpassword')
        response = self.client.post(
            reverse('valuation:marks_entry', args=[assignment.id]),
            {'action': 'save_draft', f'marks_{q1.id}': '-5'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertFalse(payload['success'])
        self.assertIn(str(q1.id), payload['errors'])

    def test_packet_details_api_and_upload_page_field_order(self):
        """Packet details API returns exact course metadata and upload page renders the 6 fields in exact order."""
        self.client.login(username='admin_test', password='adminpassword')
        res_page = self.client.get(reverse('valuation:bulk_upload_scripts'))
        self.assertEqual(res_page.status_code, 200)
        html = res_page.content.decode('utf-8')
        ordered_labels = [
            '1. Packet Number *',
            '2. Course Code',
            '3. Course Title',
            '4. Year',
            '5. Semester',
            '6. Number of Answer Scripts',
        ]
        positions = [html.index(label) for label in ordered_labels]
        self.assertEqual(positions, sorted(positions))

        res_api = self.client.get(
            reverse('valuation:packet_details_api'),
            {'packet_number': self.course_cs301.packet_number},
        )
        self.assertEqual(res_api.status_code, 200)
        data = res_api.json()
        self.assertTrue(data['found'])
        self.assertEqual(data['packet_number'], 301)
        self.assertEqual(data['course_code'], 'CS301')
        self.assertEqual(data['course_name'], 'Database Management Systems')
        self.assertEqual(data['year'], 3)
        self.assertEqual(data['semester'], 5)
        self.assertEqual(data['number_of_answer_scripts'], 2)

        res_missing = self.client.get(reverse('valuation:packet_details_api'), {'packet_number': 99999})
        self.assertEqual(res_missing.status_code, 404)

    def test_packet_upload_rejects_mismatched_file_count(self):
        """Uploading fewer or more PDFs than number_of_answer_scripts rejects the entire batch."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.login(username='admin_test', password='adminpassword')
        student3 = Student.objects.create(
            register_number='REG1003',
            student_name='Student Charlie',
            department='Computer Science',
            course='B.E. CSE',
            year=3,
            semester=5,
        )

        # Expected count is 2 -> 1 file rejected
        f1 = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        res_too_few = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [f1],
            },
        )
        self.assertEqual(res_too_few.status_code, 200)
        self.assertFalse(res_too_few.context['results']['success'])
        self.assertEqual(ScriptAssignment.objects.filter(course=self.course_cs301).count(), 0)

        # Expected count is 2 -> 3 files rejected
        f1b = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        f2b = SimpleUploadedFile(f"{self.student2.register_number}.pdf", b"%PDF-1.4 valid 2", content_type="application/pdf")
        f3b = SimpleUploadedFile(f"{student3.register_number}.pdf", b"%PDF-1.4 valid 3", content_type="application/pdf")
        res_too_many = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [f1b, f2b, f3b],
            },
        )
        self.assertEqual(res_too_many.status_code, 200)
        self.assertFalse(res_too_many.context['results']['success'])
        self.assertEqual(ScriptAssignment.objects.filter(course=self.course_cs301).count(), 0)

    def test_packet_upload_rejects_arbitrary_filenames_non_pdf_and_duplicates_atomically(self):
        """Strict validation rejects arbitrary filenames, non-PDFs, and duplicate register numbers without partial saves."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.login(username='admin_test', password='adminpassword')

        # 1. Arbitrary filename (prefix/suffix) rejects whole batch even when paired with valid file
        valid_f1 = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        arbitrary_f2 = SimpleUploadedFile(f"script_{self.student2.register_number}_CS301.pdf", b"%PDF-1.4 valid 2", content_type="application/pdf")
        res_arb = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [valid_f1, arbitrary_f2],
            },
        )
        self.assertEqual(res_arb.status_code, 200)
        self.assertFalse(res_arb.context['results']['success'])
        self.assertEqual(ScriptAssignment.objects.filter(course=self.course_cs301).count(), 0)

        # 2. Invalid PDF payload (bad magic bytes) rejects whole batch
        valid_f1b = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        fake_pdf = SimpleUploadedFile(f"{self.student2.register_number}.pdf", b"NOT_A_PDF_PAYLOAD", content_type="application/pdf")
        res_fake = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [valid_f1b, fake_pdf],
            },
        )
        self.assertEqual(res_fake.status_code, 200)
        self.assertFalse(res_fake.context['results']['success'])
        self.assertEqual(ScriptAssignment.objects.filter(course=self.course_cs301).count(), 0)

        # 3. Duplicate Register Number in same batch rejects whole batch
        dup_a = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        dup_b = SimpleUploadedFile(f"{self.student1.register_number.lower()}.pdf", b"%PDF-1.4 valid 2", content_type="application/pdf")
        res_dup = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [dup_a, dup_b],
            },
        )
        self.assertEqual(res_dup.status_code, 200)
        self.assertFalse(res_dup.context['results']['success'])
        self.assertEqual(ScriptAssignment.objects.filter(course=self.course_cs301).count(), 0)

    def test_packet_upload_success_and_prevents_duplicate_packet_student_upload(self):
        """Valid exact-count batch uploads atomically and subsequent duplicate upload for same student/packet is rejected."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.login(username='admin_test', password='adminpassword')
        f1 = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        f2 = SimpleUploadedFile(f"{self.student2.register_number}.pdf", b"%PDF-1.4 valid 2", content_type="application/pdf")

        res_ok = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [f1, f2],
            },
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertTrue(res_ok.context['results']['success'])
        self.assertEqual(res_ok.context['results']['success_count'], 2)

        a1 = ScriptAssignment.objects.get(examination=self.exam, course=self.course_cs301, student=self.student1)
        a2 = ScriptAssignment.objects.get(examination=self.exam, course=self.course_cs301, student=self.student2)
        self.assertTrue(bool(a1.answer_script_pdf))
        self.assertTrue(bool(a2.answer_script_pdf))

        # Re-uploading for the same student and packet must be rejected
        f1_again = SimpleUploadedFile(f"{self.student1.register_number}.pdf", b"%PDF-1.4 valid 1", content_type="application/pdf")
        f2_again = SimpleUploadedFile(f"{self.student2.register_number}.pdf", b"%PDF-1.4 valid 2", content_type="application/pdf")
        res_dup_packet = self.client.post(
            reverse('valuation:bulk_upload_scripts'),
            {
                'packet_number': self.course_cs301.packet_number,
                'examination': self.exam.id,
                'examiner': self.examiner1.id,
                'pdf_files': [f1_again, f2_again],
            },
        )
        self.assertEqual(res_dup_packet.status_code, 200)
        self.assertFalse(res_dup_packet.context['results']['success'])
        self.assertEqual(len(res_dup_packet.context['results']['file_errors']), 2)


