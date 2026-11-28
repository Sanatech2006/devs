from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import Examination, Student, Subject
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

        # 4. Create Subjects
        self.sub_cs301 = Subject.objects.create(
            subject_code='CS301',
            subject_name='Database Management Systems',
            department='Computer Science',
            semester=5,
            maximum_total_marks=Decimal('100.00')
        )

        self.sub_cs302 = Subject.objects.create(
            subject_code='CS302',
            subject_name='Operating Systems',
            department='Computer Science',
            semester=5,
            maximum_total_marks=Decimal('100.00')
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

    def test_admin_can_create_examinations_and_subjects(self):
        """Admin can create examinations and subjects."""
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

        # Test Subject Creation
        res_sub = self.client.post(reverse('academics:subject_create'), {
            'subject_code': 'CS999',
            'subject_name': 'Artificial Intelligence',
            'department': 'Computer Science',
            'semester': 6,
            'maximum_total_marks': 100.0
        })
        self.assertEqual(res_sub.status_code, 302)
        self.assertTrue(Subject.objects.filter(subject_code='CS999').exists())

    def test_different_subjects_have_different_question_patterns(self):
        """Different subjects can have different question patterns and question counts."""
        # CS301 Pattern: 20 LOT (1 mark), 7 MOT (10 marks), 1 HOT (10 marks) = 28 questions
        for i in range(1, 21):
            Question.objects.create(
                subject=self.sub_cs301,
                question_number=f"Q{i}",
                category=Question.Category.LOT,
                maximum_marks=Decimal('1.00'),
                display_order=i
            )
        for i in range(21, 28):
            Question.objects.create(
                subject=self.sub_cs301,
                question_number=f"Q{i}",
                category=Question.Category.MOT,
                maximum_marks=Decimal('10.00'),
                display_order=i
            )
        Question.objects.create(
            subject=self.sub_cs301,
            question_number="Q28",
            category=Question.Category.HOT,
            maximum_marks=Decimal('10.00'),
            display_order=28
        )

        # CS302 Pattern: 10 LOT (2 marks), 5 MOT (10 marks), 3 HOT (10 marks) = 18 questions
        for i in range(1, 11):
            Question.objects.create(
                subject=self.sub_cs302,
                question_number=f"Q{i}",
                category=Question.Category.LOT,
                maximum_marks=Decimal('2.00'),
                display_order=i
            )
        for i in range(11, 16):
            Question.objects.create(
                subject=self.sub_cs302,
                question_number=f"Q{i}",
                category=Question.Category.MOT,
                maximum_marks=Decimal('10.00'),
                display_order=i
            )
        for i in range(16, 19):
            Question.objects.create(
                subject=self.sub_cs302,
                question_number=f"Q{i}",
                category=Question.Category.HOT,
                maximum_marks=Decimal('10.00'),
                display_order=i
            )

        self.assertEqual(self.sub_cs301.questions.count(), 28)
        self.assertEqual(self.sub_cs302.questions.count(), 18)
        self.assertEqual(self.sub_cs301.questions.filter(category='LOT').count(), 20)
        self.assertEqual(self.sub_cs302.questions.filter(category='LOT').count(), 10)

    def test_admin_can_assign_scripts_and_prevent_duplicates(self):
        """Admin can assign scripts to examiners and duplicate assignments are prevented."""
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
            student=self.student1,
            examiner=self.examiner1,
            assigned_by=self.admin
        )
        self.assertEqual(assignment.evaluation_status, ScriptAssignment.Status.PENDING)

        # Duplicate assignment attempt for same exam, subject, and student must raise IntegrityError
        with self.assertRaises(IntegrityError):
            ScriptAssignment.objects.create(
                examination=self.exam,
                subject=self.sub_cs301,
                student=self.student1,
                examiner=self.examiner2,
                assigned_by=self.admin
            )

    def test_examiners_only_see_their_own_assignments(self):
        """Examiners only see their own assignments and cannot access other examiners' assignments."""
        assignment1 = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
            student=self.student1,
            examiner=self.examiner1
        )
        assignment2 = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
            student=self.student2,
            examiner=self.examiner2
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
            subject=self.sub_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('5.00'),
            display_order=1
        )
        q_mot = Question.objects.create(
            subject=self.sub_cs301,
            question_number='Q2',
            category=Question.Category.MOT,
            maximum_marks=Decimal('15.00'),
            display_order=2
        )
        q_hot = Question.objects.create(
            subject=self.sub_cs301,
            question_number='Q3',
            category=Question.Category.HOT,
            maximum_marks=Decimal('20.00'),
            display_order=3
        )

        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
            student=self.student1,
            examiner=self.examiner1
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
            subject=self.sub_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )

        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
            student=self.student1,
            examiner=self.examiner1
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
            subject=self.sub_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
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
            subject=self.sub_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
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
            subject=self.sub_cs301,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1
        )
        assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            subject=self.sub_cs301,
            student=self.student1,
            examiner=self.examiner1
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
            subject=self.sub_cs301,
            student=self.student1,
            examiner=self.examiner1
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
