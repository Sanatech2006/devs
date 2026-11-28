import csv
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, F, Q, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from academics.models import Examination, Student, Subject
from accounts.decorators import admin_required
from valuation.models import EvaluationAuditLog, EvaluationSummary, ScriptAssignment

User = get_user_model()


@admin_required
def admin_dashboard(request):
    total_staff = User.objects.filter(role=User.Role.EXAMINER).count()
    total_students = Student.objects.count()
    total_examinations = Examination.objects.count()
    total_subjects = Subject.objects.count()

    total_assignments = ScriptAssignment.objects.count()
    pending_count = ScriptAssignment.objects.filter(evaluation_status=ScriptAssignment.Status.PENDING).count()
    in_progress_count = ScriptAssignment.objects.filter(evaluation_status=ScriptAssignment.Status.IN_PROGRESS).count()
    submitted_count = ScriptAssignment.objects.filter(evaluation_status=ScriptAssignment.Status.SUBMITTED).count()

    completion_percentage = round((submitted_count / total_assignments * 100), 1) if total_assignments > 0 else 0

    # Recent activity logs
    recent_logs = EvaluationAuditLog.objects.select_related(
        'script_assignment__student',
        'script_assignment__subject',
        'performed_by'
    ).order_by('-timestamp')[:8]

    # Active examinations summary
    active_exams = Examination.objects.filter(status=Examination.Status.ACTIVE).annotate(
        assigned_scripts=Count('script_assignments'),
        completed_scripts=Count('script_assignments', filter=Q(script_assignments__evaluation_status='SUBMITTED'))
    )[:5]

    return render(request, 'reports/admin_dashboard.html', {
        'total_staff': total_staff,
        'total_students': total_students,
        'total_examinations': total_examinations,
        'total_subjects': total_subjects,
        'total_assignments': total_assignments,
        'pending_count': pending_count,
        'in_progress_count': in_progress_count,
        'submitted_count': submitted_count,
        'completion_percentage': completion_percentage,
        'recent_logs': recent_logs,
        'active_exams': active_exams,
    })


@admin_required
def progress_report(request):
    exam_id = request.GET.get('exam', '').strip()
    examinations = Examination.objects.all()

    # Base querysets
    assignments_qs = ScriptAssignment.objects.all()
    if exam_id:
        assignments_qs = assignments_qs.filter(examination_id=exam_id)

    # 1. Examination-wise Progress
    exam_progress = Examination.objects.annotate(
        total=Count('script_assignments'),
        submitted=Count('script_assignments', filter=Q(script_assignments__evaluation_status='SUBMITTED')),
        in_progress=Count('script_assignments', filter=Q(script_assignments__evaluation_status='IN_PROGRESS')),
        pending=Count('script_assignments', filter=Q(script_assignments__evaluation_status='PENDING')),
    ).order_by('-start_date')

    exam_stats = []
    for ep in exam_progress:
        pct = round((ep.submitted / ep.total * 100), 1) if ep.total > 0 else 0
        exam_stats.append({
            'name': ep.examination_name,
            'academic_year': ep.academic_year,
            'status': ep.get_status_display(),
            'total': ep.total,
            'submitted': ep.submitted,
            'in_progress': ep.in_progress,
            'pending': ep.pending,
            'percentage': pct,
        })

    # 2. Subject-wise Progress
    subject_qs = Subject.objects.all()
    if exam_id:
        subject_qs = subject_qs.filter(script_assignments__examination_id=exam_id).distinct()

    subject_progress = subject_qs.annotate(
        total=Count('script_assignments', filter=Q(script_assignments__examination_id=exam_id) if exam_id else Q()),
        submitted=Count('script_assignments', filter=Q(script_assignments__evaluation_status='SUBMITTED', script_assignments__examination_id=exam_id) if exam_id else Q(script_assignments__evaluation_status='SUBMITTED')),
        in_progress=Count('script_assignments', filter=Q(script_assignments__evaluation_status='IN_PROGRESS', script_assignments__examination_id=exam_id) if exam_id else Q(script_assignments__evaluation_status='IN_PROGRESS')),
        pending=Count('script_assignments', filter=Q(script_assignments__evaluation_status='PENDING', script_assignments__examination_id=exam_id) if exam_id else Q(script_assignments__evaluation_status='PENDING')),
    ).filter(total__gt=0).order_by('subject_code')

    subject_stats = []
    for sp in subject_progress:
        pct = round((sp.submitted / sp.total * 100), 1) if sp.total > 0 else 0
        subject_stats.append({
            'code': sp.subject_code,
            'name': sp.subject_name,
            'department': sp.department,
            'total': sp.total,
            'submitted': sp.submitted,
            'in_progress': sp.in_progress,
            'pending': sp.pending,
            'percentage': pct,
        })

    # 3. Examiner-wise Progress
    examiner_qs = User.objects.filter(role=User.Role.EXAMINER).select_related('staff_profile')
    if exam_id:
        examiner_qs = examiner_qs.filter(assigned_scripts__examination_id=exam_id).distinct()

    examiner_progress = examiner_qs.annotate(
        total=Count('assigned_scripts', filter=Q(assigned_scripts__examination_id=exam_id) if exam_id else Q()),
        submitted=Count('assigned_scripts', filter=Q(assigned_scripts__evaluation_status='SUBMITTED', assigned_scripts__examination_id=exam_id) if exam_id else Q(assigned_scripts__evaluation_status='SUBMITTED')),
        in_progress=Count('assigned_scripts', filter=Q(assigned_scripts__evaluation_status='IN_PROGRESS', assigned_scripts__examination_id=exam_id) if exam_id else Q(assigned_scripts__evaluation_status='IN_PROGRESS')),
        pending=Count('assigned_scripts', filter=Q(assigned_scripts__evaluation_status='PENDING', assigned_scripts__examination_id=exam_id) if exam_id else Q(assigned_scripts__evaluation_status='PENDING')),
    ).filter(total__gt=0).order_by('first_name', 'username')

    examiner_stats = []
    for exp in examiner_progress:
        pct = round((exp.submitted / exp.total * 100), 1) if exp.total > 0 else 0
        staff_info = exp.staff_profile if hasattr(exp, 'staff_profile') else None
        examiner_stats.append({
            'name': staff_info.staff_name if staff_info else (exp.get_full_name() or exp.username),
            'staff_id': staff_info.staff_id if staff_info else 'N/A',
            'department': staff_info.department if staff_info else 'N/A',
            'total': exp.total,
            'submitted': exp.submitted,
            'in_progress': exp.in_progress,
            'pending': exp.pending,
            'percentage': pct,
        })

    return render(request, 'reports/progress_report.html', {
        'examinations': examinations,
        'selected_exam': exam_id,
        'exam_stats': exam_stats,
        'subject_stats': subject_stats,
        'examiner_stats': examiner_stats,
    })


@admin_required
def marksheet_report(request):
    exam_id = request.GET.get('exam', '').strip()
    subject_id = request.GET.get('subject', '').strip()
    examiner_id = request.GET.get('examiner', '').strip()
    status = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    assignments = ScriptAssignment.objects.select_related(
        'examination', 'subject', 'student', 'examiner', 'examiner__staff_profile', 'summary'
    ).all()

    if exam_id:
        assignments = assignments.filter(examination_id=exam_id)
    if subject_id:
        assignments = assignments.filter(subject_id=subject_id)
    if examiner_id:
        assignments = assignments.filter(examiner_id=examiner_id)
    if status:
        assignments = assignments.filter(evaluation_status=status)
    if query:
        assignments = assignments.filter(
            Q(student__register_number__icontains=query) |
            Q(student__student_name__icontains=query)
        )

    # Calculate aggregate summary stats for evaluated scripts
    evaluated = assignments.filter(summary__isnull=False)
    agg = evaluated.aggregate(
        avg_grand=Avg('summary__grand_total'),
        avg_lot=Avg('summary__lot_total'),
        avg_mot=Avg('summary__mot_total'),
        avg_hot=Avg('summary__hot_total')
    )

    examinations = Examination.objects.all()
    subjects = Subject.objects.all()
    examiners = User.objects.filter(role=User.Role.EXAMINER).select_related('staff_profile')

    return render(request, 'reports/marksheet_report.html', {
        'assignments': assignments,
        'examinations': examinations,
        'subjects': subjects,
        'examiners': examiners,
        'selected_exam': exam_id,
        'selected_subject': subject_id,
        'selected_examiner': examiner_id,
        'selected_status': status,
        'query': query,
        'total_count': assignments.count(),
        'evaluated_count': evaluated.count(),
        'avg_grand': agg.get('avg_grand') or 0,
        'avg_lot': agg.get('avg_lot') or 0,
        'avg_mot': agg.get('avg_mot') or 0,
        'avg_hot': agg.get('avg_hot') or 0,
        'statuses': ScriptAssignment.Status.choices,
    })


@admin_required
def marksheet_export_csv(request):
    exam_id = request.GET.get('exam', '').strip()
    subject_id = request.GET.get('subject', '').strip()
    examiner_id = request.GET.get('examiner', '').strip()
    status = request.GET.get('status', '').strip()

    assignments = ScriptAssignment.objects.select_related(
        'examination', 'subject', 'student', 'examiner', 'examiner__staff_profile', 'summary'
    ).all()

    if exam_id:
        assignments = assignments.filter(examination_id=exam_id)
    if subject_id:
        assignments = assignments.filter(subject_id=subject_id)
    if examiner_id:
        assignments = assignments.filter(examiner_id=examiner_id)
    if status:
        assignments = assignments.filter(evaluation_status=status)

    response = HttpResponse(content_type='text/csv')
    timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
    response['Content-Disposition'] = f'attachment; filename="devs_marksheet_report_{timestamp}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Register Number',
        'Student Name',
        'Department',
        'Examination',
        'Subject Code',
        'Subject Name',
        'Examiner Name',
        'LOT Total',
        'MOT Total',
        'HOT Total',
        'Grand Total',
        'Max Marks',
        'Status',
        'Submitted At'
    ])

    for a in assignments:
        summary = getattr(a, 'summary', None)
        staff_name = a.examiner.staff_profile.staff_name if hasattr(a.examiner, 'staff_profile') else a.examiner.username
        writer.writerow([
            a.student.register_number,
            a.student.student_name,
            a.student.department,
            a.examination.examination_name,
            a.subject.subject_code,
            a.subject.subject_name,
            staff_name,
            summary.lot_total if summary else '',
            summary.mot_total if summary else '',
            summary.hot_total if summary else '',
            summary.grand_total if summary else '',
            a.subject.maximum_total_marks,
            a.get_evaluation_status_display(),
            a.submitted_at.strftime('%Y-%m-%d %H:%M') if a.submitted_at else 'N/A'
        ])

    return response
