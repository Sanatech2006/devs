from django import forms
from core.forms import INPUT_CLASS, SELECT_CLASS, BaseSpreadsheetUploadForm
from .models import Course, Examination, Student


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


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = [
            'packet_number',
            'course_code',
            'course_name',
            'year',
            'semester',
            'number_of_answer_scripts',
            'department',
            'maximum_total_marks',
        ]
        widgets = {
            'packet_number': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1',
                'placeholder': 'e.g. 101, 102',
            }),
            'course_code': forms.TextInput(attrs={
                'class': INPUT_CLASS + ' uppercase',
                'placeholder': 'e.g. CS301',
            }),
            'course_name': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Database Management Systems',
            }),
            'year': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1', 'max': '5',
            }),
            'semester': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1', 'max': '10',
            }),
            'number_of_answer_scripts': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1',
                'placeholder': 'e.g. 60',
            }),
            'department': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Computer Science and Engineering (optional)',
            }),
            'maximum_total_marks': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'step': '0.5', 'min': '1',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].required = False
        if not self.instance.pk:
            self.fields['maximum_total_marks'].initial = 75

    def clean_packet_number(self):
        val = self.cleaned_data.get('packet_number')
        if val is None or val < 1:
            raise forms.ValidationError("Packet number is mandatory and must be a positive integer (>= 1).")
        return val

    def clean_year(self):
        val = self.cleaned_data.get('year')
        if val is None or val < 1 or val > 5:
            raise forms.ValidationError("Year must be a whole number between 1 and 5.")
        return val

    def clean_number_of_answer_scripts(self):
        val = self.cleaned_data.get('number_of_answer_scripts')
        if val is None or val < 1:
            raise forms.ValidationError("Number of answer scripts is mandatory and must be a positive integer (>= 1).")
        return val


class StudentBulkUploadForm(BaseSpreadsheetUploadForm):
    file = forms.FileField(
        label="Student Roster Excel File (.xlsx)",
        widget=forms.FileInput(attrs={
            'accept': '.xlsx,.xls,.csv',
            'class': INPUT_CLASS,
            'id': 'student_file_input',
        }),
        help_text="Select a Microsoft Excel (.xlsx, .xls) or .csv file containing student registration records (Max 10MB)."
    )


class CourseBulkUploadForm(BaseSpreadsheetUploadForm):
    file = forms.FileField(
        label="Course Curriculum Excel File (.xlsx)",
        widget=forms.FileInput(attrs={
            'accept': '.xlsx,.xls,.csv',
            'class': INPUT_CLASS,
            'id': 'course_file_input',
        }),
        help_text="Select a Microsoft Excel (.xlsx, .xls) or .csv file containing course curriculum records (Max 10MB)."
    )

