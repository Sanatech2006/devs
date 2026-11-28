from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from accounts.decorators import admin_required
from .forms import ExaminationForm, StudentForm, SubjectForm
from .models import Examination, Student, Subject


# ---------------------
# Student Management
# ---------------------
@admin_required
def student_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()
    semester = request.GET.get('sem', '').strip()

    students = Student.objects.all()

    if query:
        students = students.filter(
            Q(register_number__icontains=query) |
            Q(student_name__icontains=query) |
            Q(course__icontains=query)
        )
    if dept:
        students = students.filter(department=dept)
    if semester:
        students = students.filter(semester=semester)

    departments = Student.objects.values_list('department', flat=True).distinct().order_by('department')

    paginator = Paginator(students, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'academics/student_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'selected_sem': semester,
        'departments': departments,
        'total_count': students.count(),
    })


@admin_required
def student_create(request):
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            student = form.save()
            messages.success(request, f"Student '{student.student_name}' ({student.register_number}) added successfully.")
            return redirect('academics:student_list')
    else:
        form = StudentForm()

    return render(request, 'academics/student_form.html', {
        'form': form,
        'title': 'Add New Student',
        'is_edit': False,
    })


@admin_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, f"Student '{student.register_number}' updated successfully.")
            return redirect('academics:student_list')
    else:
        form = StudentForm(instance=student)

    return render(request, 'academics/student_form.html', {
        'form': form,
        'student': student,
        'title': f'Edit Student: {student.register_number}',
        'is_edit': True,
    })


@admin_required
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    assignments_count = student.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete student '{student.register_number}'. They have {assignments_count} examination scripts assigned or evaluated."
        )
        return redirect('academics:student_list')

    if request.method == 'POST':
        reg = student.register_number
        student.delete()
        messages.success(request, f"Student '{reg}' deleted successfully.")
        return redirect('academics:student_list')

    return render(request, 'academics/student_confirm_delete.html', {'student': student})


# ---------------------
# Examination Management
# ---------------------
@admin_required
def examination_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()

    exams = Examination.objects.annotate(
        total_assignments=Count('script_assignments')
    ).all()

    if query:
        exams = exams.filter(
            Q(examination_name__icontains=query) |
            Q(academic_year__icontains=query) |
            Q(examination_type__icontains=query)
        )
    if status:
        exams = exams.filter(status=status)

    paginator = Paginator(exams, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'academics/examination_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_status': status,
        'total_count': exams.count(),
        'statuses': Examination.Status.choices,
    })


@admin_required
def examination_create(request):
    if request.method == 'POST':
        form = ExaminationForm(request.POST)
        if form.is_valid():
            exam = form.save()
            messages.success(request, f"Examination '{exam.examination_name}' created successfully.")
            return redirect('academics:examination_list')
    else:
        form = ExaminationForm()

    return render(request, 'academics/examination_form.html', {
        'form': form,
        'title': 'Create Examination',
        'is_edit': False,
    })


@admin_required
def examination_edit(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    if request.method == 'POST':
        form = ExaminationForm(request.POST, instance=exam)
        if form.is_valid():
            form.save()
            messages.success(request, f"Examination '{exam.examination_name}' updated successfully.")
            return redirect('academics:examination_list')
    else:
        form = ExaminationForm(instance=exam)

    return render(request, 'academics/examination_form.html', {
        'form': form,
        'exam': exam,
        'title': f'Edit Examination: {exam.examination_name}',
        'is_edit': True,
    })


@admin_required
def examination_delete(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    assignments_count = exam.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete examination '{exam.examination_name}'. There are {assignments_count} scripts assigned to it."
        )
        return redirect('academics:examination_list')

    if request.method == 'POST':
        name = exam.examination_name
        exam.delete()
        messages.success(request, f"Examination '{name}' deleted successfully.")
        return redirect('academics:examination_list')

    return render(request, 'academics/examination_confirm_delete.html', {'exam': exam})


# ---------------------
# Subject Management
# ---------------------
@admin_required
def subject_list(request):
    query = request.GET.get('q', '').strip()
    dept = request.GET.get('dept', '').strip()

    subjects = Subject.objects.annotate(
        question_count=Count('questions'),
        assignment_count=Count('script_assignments')
    ).all()

    if query:
        subjects = subjects.filter(
            Q(subject_code__icontains=query) |
            Q(subject_name__icontains=query)
        )
    if dept:
        subjects = subjects.filter(department=dept)

    departments = Subject.objects.values_list('department', flat=True).distinct().order_by('department')

    paginator = Paginator(subjects, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'academics/subject_list.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_dept': dept,
        'departments': departments,
        'total_count': subjects.count(),
    })


@admin_required
def subject_create(request):
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            subject = form.save()
            messages.success(request, f"Subject '{subject.subject_code} - {subject.subject_name}' created successfully. Now configure its question pattern!")
            return redirect('valuation:question_subject_manage', subject_id=subject.pk)
    else:
        form = SubjectForm()

    return render(request, 'academics/subject_form.html', {
        'form': form,
        'title': 'Add New Subject',
        'is_edit': False,
    })


@admin_required
def subject_edit(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    if request.method == 'POST':
        form = SubjectForm(request.POST, instance=subject)
        if form.is_valid():
            form.save()
            messages.success(request, f"Subject '{subject.subject_code}' updated successfully.")
            return redirect('academics:subject_list')
    else:
        form = SubjectForm(instance=subject)

    return render(request, 'academics/subject_form.html', {
        'form': form,
        'subject': subject,
        'title': f'Edit Subject: {subject.subject_code}',
        'is_edit': True,
    })


@admin_required
def subject_delete(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    assignments_count = subject.script_assignments.count()
    if assignments_count > 0:
        messages.error(
            request,
            f"Cannot delete subject '{subject.subject_code}'. There are {assignments_count} script assignments associated with it."
        )
        return redirect('academics:subject_list')

    if request.method == 'POST':
        code = subject.subject_code
        subject.delete()
        messages.success(request, f"Subject '{code}' deleted successfully.")
        return redirect('academics:subject_list')

    return render(request, 'academics/subject_confirm_delete.html', {'subject': subject})
