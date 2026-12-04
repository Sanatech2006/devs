import csv
import io
from decimal import Decimal
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import Course, Examination, Student
from accounts.models import StaffProfile, User
from valuation.models import EvaluationSummary, Question, ScriptAssignment


class ReportsViewsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='reports_admin',
            email='reports_admin@test.edu',
            password='AdminPassword@123',
            role=User.Role.ADMIN,
        )
        self.examiner = User.objects.create_user(
            username='reports_examiner',
            email='reports_examiner@test.edu',
            password='ExaminerPassword@123',
            role=User.Role.EXAMINER,
        )
        StaffProfile.objects.create(
            user=self.examiner,
            staff_id='STF-REP-01',
            staff_name='Dr. Report Examiner',
            department='CSE',
            designation='Professor',
        )
        self.exam = Examination.objects.create(
            examination_name='End Sem Nov 2026',
            academic_year='2025-2026',
            semester='Sem 5',
            examination_type='Regular',
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timezone.timedelta(days=14),
            status=Examination.Status.ACTIVE,
        )
        self.course = Course.objects.create(
            packet_number=501,
            course_code='CS501',
            course_name='Software Engineering',
            department='CSE',
            year=3,
            semester=5,
            maximum_total_marks=Decimal('100.00'),
            number_of_answer_scripts=45,
        )
        self.student_formula = Student.objects.create(
            register_number='REG_REP_01',
            student_name='=CMD("calc")',
            department='CSE',
            course='B.E. CSE',
            year=3,
            semester=5,
        )
        self.assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course,
            student=self.student_formula,
            examiner=self.examiner,
            assigned_by=self.admin,
            evaluation_status=ScriptAssignment.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )
        EvaluationSummary.objects.create(
            script_assignment=self.assignment,
            lot_total=Decimal('18.00'),
            mot_total=Decimal('55.00'),
            hot_total=Decimal('9.00'),
            grand_total=Decimal('82.00'),
        )
        self.client = Client()
        self.client.login(username='reports_admin', password='AdminPassword@123')

    def test_admin_dashboard_loads_and_aggregates_counts(self):
        response = self.client.get(reverse('reports:admin_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_assignments'], 1)
        self.assertEqual(response.context['submitted_count'], 1)
        self.assertEqual(response.context['completion_percentage'], 100.0)

    def test_progress_report_loads_and_filters_by_exam(self):
        response = self.client.get(reverse('reports:progress_report'), {'exam': self.exam.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['exam_stats']), 1)
        self.assertEqual(len(response.context['course_stats']), 1)
        self.assertEqual(len(response.context['examiner_stats']), 1)

    def test_marksheet_report_pagination_and_search(self):
        response = self.client.get(reverse('reports:marksheet_report'), {'q': 'REG_REP_01'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_count'], 1)
        self.assertEqual(response.context['evaluated_count'], 1)

    def test_marksheet_csv_export_sanitizes_formula_injection_and_respects_query(self):
        response = self.client.get(reverse('reports:marksheet_export_csv'), {'q': 'REG_REP_01'})
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(io.StringIO(response.content.decode('utf-8'))))
        self.assertEqual(len(rows), 2)
        # Leading '=' must be escaped with leading single quote
        self.assertEqual(rows[1][1], '\'=CMD("calc")')

    def test_all_core_pages_render_without_template_errors(self):
        Question.objects.create(
            course=self.course,
            question_number='Q1',
            category=Question.Category.LOT,
            maximum_marks=Decimal('10.00'),
            display_order=1,
        )
        draft_assignment = ScriptAssignment.objects.create(
            examination=self.exam,
            course=self.course,
            student=Student.objects.create(
                register_number='REG_REP_02',
                student_name='Smoke Student',
                department='CSE',
                course='B.E. CSE',
                year=3,
                semester=5,
            ),
            examiner=self.examiner,
            assigned_by=self.admin,
            answer_script_pdf='answer_scripts/2026/11/smoke.pdf',
        )
        admin_urls = [
            reverse('reports:admin_dashboard'),
            reverse('reports:progress_report'),
            reverse('reports:marksheet_report'),
            reverse('accounts:staff_list'),
            reverse('academics:student_list'),
            reverse('academics:examination_list'),
            reverse('academics:course_list'),
            reverse('valuation:question_hub'),
            reverse('valuation:question_course_manage', args=[self.course.id]),
            reverse('valuation:assignment_list'),
            reverse('valuation:monitoring_list'),
            reverse('valuation:marks_view', args=[self.assignment.id]),
            reverse('valuation:marks_entry', args=[draft_assignment.id]),
            reverse('valuation:marks_entry_minimal', args=[draft_assignment.id]),
        ]
        for url in admin_urls:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, msg=f"Failed rendering {url}")

        anon_client = Client()
        login_res = anon_client.get(reverse('accounts:login'))
        self.assertEqual(login_res.status_code, 200)

