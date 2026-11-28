from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import StaffProfile, User
from academics.models import Examination, Student, Subject
from valuation.models import EvaluationAuditLog, EvaluationSummary, Question, ScriptAssignment, StudentMark
from valuation.pdf_generator import generate_answer_script_pdf


class Command(BaseCommand):
    help = 'Seeds initial realistic academic data for DEVS demonstration'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Starting DEVS database seeding...'))

        # 1. Create Administrator
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@college.edu',
                'first_name': 'System',
                'last_name': 'Administrator',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS('Admin user created (admin / admin123)'))
        else:
            self.stdout.write('Admin user already exists.')

        # 2. Create Examiners
        examiner_data = [
            {
                'username': 'examiner1',
                'name': 'Dr. Rajesh Kumar',
                'id': 'STF-CSE-101',
                'dept': 'Computer Science and Engineering',
                'desig': 'Professor',
                'email': 'rajesh.kumar@college.edu',
            },
            {
                'username': 'examiner2',
                'name': 'Dr. Priya Sharma',
                'id': 'STF-IT-102',
                'dept': 'Information Technology',
                'desig': 'Associate Professor',
                'email': 'priya.sharma@college.edu',
            },
            {
                'username': 'examiner3',
                'name': 'Prof. Anand Verma',
                'id': 'STF-ECE-103',
                'dept': 'Electronics and Communication Engineering',
                'desig': 'Assistant Professor',
                'email': 'anand.verma@college.edu',
            },
        ]

        examiners = {}
        for ed in examiner_data:
            user, u_created = User.objects.get_or_create(
                username=ed['username'],
                defaults={
                    'email': ed['email'],
                    'first_name': ed['name'].split()[0],
                    'last_name': " ".join(ed['name'].split()[1:]),
                    'role': User.Role.EXAMINER,
                }
            )
            if u_created:
                user.set_password('exam123')
                user.save()

            profile, _ = StaffProfile.objects.get_or_create(
                user=user,
                defaults={
                    'staff_id': ed['id'],
                    'staff_name': ed['name'],
                    'department': ed['dept'],
                    'designation': ed['desig'],
                    'phone_number': '+91 9876543210'
                }
            )
            examiners[ed['username']] = user
            self.stdout.write(f"Examiner configured: {ed['username']} ({ed['name']})")

        # 3. Create Examination
        exam, _ = Examination.objects.get_or_create(
            examination_name='End Semester Theory Examinations - Nov/Dec 2026',
            defaults={
                'academic_year': '2025-2026',
                'semester': 'Semester 5 (Odd)',
                'examination_type': 'Regular / Arrear',
                'start_date': date(2026, 11, 1),
                'end_date': date(2026, 11, 30),
                'status': Examination.Status.ACTIVE,
            }
        )
        self.stdout.write(f"Examination configured: {exam.examination_name}")

        # 4. Create Subjects
        sub_cs301, _ = Subject.objects.get_or_create(
            subject_code='CS301',
            defaults={
                'subject_name': 'Database Management Systems',
                'department': 'Computer Science and Engineering',
                'semester': 5,
                'maximum_total_marks': Decimal('100.00'),
            }
        )

        sub_cs302, _ = Subject.objects.get_or_create(
            subject_code='CS302',
            defaults={
                'subject_name': 'Operating Systems',
                'department': 'Computer Science and Engineering',
                'semester': 5,
                'maximum_total_marks': Decimal('100.00'),
            }
        )

        sub_it303, _ = Subject.objects.get_or_create(
            subject_code='IT303',
            defaults={
                'subject_name': 'Computer Networks',
                'department': 'Information Technology',
                'semester': 5,
                'maximum_total_marks': Decimal('100.00'),
            }
        )
        self.stdout.write('Subjects configured: CS301, CS302, IT303')

        # 5. Dynamic Question Configuration
        # CS301 Pattern:
        # LOT: Q1 to Q20 (1 mark each = 20)
        # MOT: Q21 to Q27 (10 marks each = 70)
        # HOT: Q28 (10 marks = 10)
        # Total = 100 marks
        if not Question.objects.filter(subject=sub_cs301).exists():
            order = 1
            for i in range(1, 21):
                Question.objects.create(
                    subject=sub_cs301,
                    question_number=f"Q{i}",
                    category=Question.Category.LOT,
                    maximum_marks=Decimal('1.00'),
                    display_order=order,
                    is_compulsory=True
                )
                order += 1
            for i in range(21, 28):
                Question.objects.create(
                    subject=sub_cs301,
                    question_number=f"Q{i}",
                    category=Question.Category.MOT,
                    maximum_marks=Decimal('10.00'),
                    display_order=order,
                    is_compulsory=True
                )
                order += 1
            Question.objects.create(
                subject=sub_cs301,
                question_number="Q28",
                category=Question.Category.HOT,
                maximum_marks=Decimal('10.00'),
                display_order=order,
                is_compulsory=True
            )
            self.stdout.write("Configured CS301 Question Pattern: 20 LOT, 7 MOT, 1 HOT (Total 100 marks)")

        # CS302 Pattern:
        # LOT: Q1 to Q10 (2 marks each = 20)
        # MOT: Q11 to Q15 (10 marks each = 50)
        # HOT: Q16 to Q18 (10 marks each = 30)
        # Total = 100 marks
        if not Question.objects.filter(subject=sub_cs302).exists():
            order = 1
            for i in range(1, 11):
                Question.objects.create(
                    subject=sub_cs302,
                    question_number=f"Q{i}",
                    category=Question.Category.LOT,
                    maximum_marks=Decimal('2.00'),
                    display_order=order,
                    is_compulsory=True
                )
                order += 1
            for i in range(11, 16):
                Question.objects.create(
                    subject=sub_cs302,
                    question_number=f"Q{i}",
                    category=Question.Category.MOT,
                    maximum_marks=Decimal('10.00'),
                    display_order=order,
                    is_compulsory=True
                )
                order += 1
            for i in range(16, 19):
                Question.objects.create(
                    subject=sub_cs302,
                    question_number=f"Q{i}",
                    category=Question.Category.HOT,
                    maximum_marks=Decimal('10.00'),
                    display_order=order,
                    is_compulsory=True
                )
                order += 1
            self.stdout.write("Configured CS302 Question Pattern: 10 LOT, 5 MOT, 3 HOT (Total 100 marks)")

        # 6. Create Students
        student_names = [
            ("714021104001", "Aarav Sharma", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104002", "Ananya Iyer", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104003", "Bhavik Patel", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104004", "Deepika Reddy", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104005", "Gautam Menon", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104006", "Harini Venkat", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104007", "Kavya Nair", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104008", "Manish Joshi", "Computer Science and Engineering", "B.E. CSE", 3, 5),
            ("714021104009", "Neha Saxena", "Information Technology", "B.Tech IT", 3, 5),
            ("714021104010", "Pranav Rao", "Information Technology", "B.Tech IT", 3, 5),
            ("714021104011", "Rohan Kulkarni", "Information Technology", "B.Tech IT", 3, 5),
            ("714021104012", "Sneha Pillai", "Information Technology", "B.Tech IT", 3, 5),
        ]

        students = []
        for reg, name, dept, course, yr, sem in student_names:
            s, _ = Student.objects.get_or_create(
                register_number=reg,
                defaults={
                    'student_name': name,
                    'department': dept,
                    'course': course,
                    'year': yr,
                    'semester': sem
                }
            )
            students.append(s)
        self.stdout.write(f"Configured {len(students)} students.")

        # 7. Create Script Assignments & Sample Evaluations
        # Assign CS301 students to examiner1 and examiner2
        for i, student in enumerate(students[:8]):
            examiner = examiners['examiner1'] if i < 5 else examiners['examiner2']
            assignment, a_created = ScriptAssignment.objects.get_or_create(
                examination=exam,
                subject=sub_cs301,
                student=student,
                defaults={
                    'examiner': examiner,
                    'assigned_by': admin_user,
                    'evaluation_status': ScriptAssignment.Status.PENDING,
                }
            )

            if a_created or not assignment.answer_script_pdf:
                rel_path = generate_answer_script_pdf(assignment)
                assignment.answer_script_pdf = rel_path
                assignment.save()

            # Let's populate Student 1 as SUBMITTED (completed)
            if i == 0 and assignment.evaluation_status != ScriptAssignment.Status.SUBMITTED:
                lot_total = Decimal('0.00')
                mot_total = Decimal('0.00')
                hot_total = Decimal('0.00')

                cs301_questions = sub_cs301.questions.all()
                for q in cs301_questions:
                    # Give realistic marks
                    if q.category == Question.Category.LOT:
                        mark = Decimal('1.00')
                        lot_total += mark
                    elif q.category == Question.Category.MOT:
                        mark = Decimal('8.50')
                        mot_total += mark
                    else:
                        mark = Decimal('9.00')
                        hot_total += mark

                    StudentMark.objects.update_or_create(
                        script_assignment=assignment,
                        question=q,
                        defaults={'marks_obtained': mark}
                    )

                grand_total = lot_total + mot_total + hot_total
                assignment.evaluation_status = ScriptAssignment.Status.SUBMITTED
                assignment.submitted_at = timezone.now()
                assignment.save()

                EvaluationSummary.objects.update_or_create(
                    script_assignment=assignment,
                    defaults={
                        'lot_total': lot_total,
                        'mot_total': mot_total,
                        'hot_total': hot_total,
                        'grand_total': grand_total,
                        'submitted_at': timezone.now(),
                    }
                )

                EvaluationAuditLog.objects.create(
                    script_assignment=assignment,
                    performed_by=examiner,
                    action=EvaluationAuditLog.Action.SUBMITTED,
                    remarks=f"Valuation completed. LOT: {lot_total}, MOT: {mot_total}, HOT: {hot_total}, Grand: {grand_total}"
                )

            # Let's populate Student 2 as IN_PROGRESS (draft saved)
            elif i == 1 and assignment.evaluation_status == ScriptAssignment.Status.PENDING:
                lot_total = Decimal('0.00')
                for q in sub_cs301.questions.filter(category=Question.Category.LOT)[:10]:
                    StudentMark.objects.update_or_create(
                        script_assignment=assignment,
                        question=q,
                        defaults={'marks_obtained': Decimal('1.00')}
                    )
                    lot_total += Decimal('1.00')

                assignment.evaluation_status = ScriptAssignment.Status.IN_PROGRESS
                assignment.save()

                EvaluationAuditLog.objects.create(
                    script_assignment=assignment,
                    performed_by=examiner,
                    action=EvaluationAuditLog.Action.DRAFT_SAVED,
                    remarks=f"Partial draft evaluation saved. LOT so far: {lot_total}"
                )

        # Assign CS302 scripts to examiner2
        for student in students[8:]:
            assignment, a_created = ScriptAssignment.objects.get_or_create(
                examination=exam,
                subject=sub_cs302,
                student=student,
                defaults={
                    'examiner': examiners['examiner2'],
                    'assigned_by': admin_user,
                    'evaluation_status': ScriptAssignment.Status.PENDING,
                }
            )
            if a_created or not assignment.answer_script_pdf:
                rel_path = generate_answer_script_pdf(assignment)
                assignment.answer_script_pdf = rel_path
                assignment.save()

        self.stdout.write(self.style.SUCCESS('Successfully seeded DEVS database with all academic & valuation records!'))
