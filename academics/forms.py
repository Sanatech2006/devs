from django import forms
from .models import Examination, Student, Subject

INPUT_CLASS = 'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 hover:bg-white text-sm font-medium text-slate-800 placeholder-slate-400 focus:bg-white focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 outline-none transition shadow-xs'
SELECT_CLASS = 'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 hover:bg-white text-sm font-semibold text-slate-800 focus:bg-white focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 outline-none transition shadow-xs'


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ['register_number', 'student_name', 'department', 'course', 'year', 'semester']
        widgets = {
            'register_number': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. 714021104001',
            }),
            'student_name': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'Full name of the student',
            }),
            'department': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Computer Science and Engineering',
            }),
            'course': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. B.E. Computer Science and Engineering',
            }),
            'year': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1', 'max': '5',
            }),
            'semester': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1', 'max': '10',
            }),
        }


class ExaminationForm(forms.ModelForm):
    class Meta:
        model = Examination
        fields = ['examination_name', 'academic_year', 'semester', 'examination_type', 'start_date', 'end_date', 'status']
        widgets = {
            'examination_name': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. End Semester Theory Examination - Nov/Dec 2026',
            }),
            'academic_year': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. 2025-2026',
            }),
            'semester': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Semester 5 (Odd)',
            }),
            'examination_type': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Regular / Arrear',
            }),
            'start_date': forms.DateInput(attrs={
                'class': INPUT_CLASS,
                'type': 'date',
            }),
            'end_date': forms.DateInput(attrs={
                'class': INPUT_CLASS,
                'type': 'date',
            }),
            'status': forms.Select(attrs={
                'class': SELECT_CLASS,
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_date')
        end = cleaned_data.get('end_date')
        if start and end and end < start:
            raise forms.ValidationError("End date cannot be earlier than start date.")
        return cleaned_data


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['subject_code', 'subject_name', 'department', 'semester', 'maximum_total_marks']
        widgets = {
            'subject_code': forms.TextInput(attrs={
                'class': INPUT_CLASS + ' uppercase',
                'placeholder': 'e.g. CS301',
            }),
            'subject_name': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Database Management Systems',
            }),
            'department': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Computer Science and Engineering',
            }),
            'semester': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1', 'max': '10',
            }),
            'maximum_total_marks': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'step': '0.5', 'min': '1',
            }),
        }
