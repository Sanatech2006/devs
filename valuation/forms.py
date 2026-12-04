from django import forms
from django.contrib.auth import get_user_model
from academics.models import Course, Examination, Student
from core.forms import CHECKBOX_CLASS, INPUT_CLASS, SELECT_CLASS, BaseSpreadsheetUploadForm
from .models import Question, ScriptAssignment

User = get_user_model()


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['question_number', 'category', 'maximum_marks', 'display_order', 'is_compulsory']
        widgets = {
            'question_number': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'e.g. Q1, Q2a, 28',
            }),
            'category': forms.Select(attrs={
                'class': SELECT_CLASS,
            }),
            'maximum_marks': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'step': '0.5', 'min': '0.5',
            }),
            'display_order': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'min': '1',
            }),
            'is_compulsory': forms.CheckboxInput(attrs={
                'class': CHECKBOX_CLASS,
            }),
        }


class BatchQuestionGenerateForm(forms.Form):
    category = forms.ChoiceField(
        choices=Question.Category.choices,
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
        })
    )
    prefix = forms.CharField(
        max_length=10,
        initial='Q',
        required=False,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'e.g. Q',
        })
    )
    start_number = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': '1',
        })
    )
    end_number = forms.IntegerField(
        min_value=1,
        initial=20,
        widget=forms.NumberInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': '20',
        })
    )
    maximum_marks_each = forms.DecimalField(
        min_value=0.5,
        max_digits=5,
        decimal_places=2,
        initial=1.00,
        widget=forms.NumberInput(attrs={
            'class': INPUT_CLASS,
            'step': '0.5',
            'placeholder': '1.0',
        })
    )
    is_compulsory = forms.BooleanField(
        initial=True,
        required=False,
        widget=forms.CheckboxInput(attrs={
            'class': CHECKBOX_CLASS,
        })
    )

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_number')
        end = cleaned_data.get('end_number')
        if start and end and end < start:
            raise forms.ValidationError("End question number cannot be less than start number.")
        if start and end and (end - start + 1) > 100:
            raise forms.ValidationError("Cannot generate more than 100 questions in a single batch.")
        return cleaned_data


class QuestionBulkUploadForm(BaseSpreadsheetUploadForm):
    file = forms.FileField(
        label="Question Pattern Excel File (.xlsx)",
        widget=forms.FileInput(attrs={
            'accept': '.xlsx,.xls,.csv',
            'class': INPUT_CLASS,
            'id': 'question_file_input',
        }),
        help_text="Select a Microsoft Excel (.xlsx, .xls) or .csv file containing question pattern configuration records (Max 10MB)."
    )


class ScriptAssignmentForm(forms.Form):
    examination = forms.ModelChoiceField(
        queryset=Examination.objects.filter(status__in=[Examination.Status.ACTIVE, Examination.Status.DRAFT]),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_examination',
        })
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_course',
        })
    )
    examiner = forms.ModelChoiceField(
        queryset=User.objects.filter(role=User.Role.EXAMINER, is_active=True).select_related('staff_profile'),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_examiner',
        })
    )
    students = forms.ModelMultipleChoiceField(
        queryset=Student.objects.all(),
        widget=forms.CheckboxSelectMultiple(attrs={
            'class': CHECKBOX_CLASS,
        }),
        help_text="Select one or multiple students to assign answer scripts."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['examiner'].label_from_instance = lambda obj: (
            f"{obj.staff_profile.staff_name} ({obj.staff_profile.staff_id} - {obj.staff_profile.department})"
            if hasattr(obj, 'staff_profile') else f"{obj.get_full_name() or obj.username}"
        )


class ReopenEvaluationForm(forms.Form):
    remarks = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': INPUT_CLASS,
            'rows': '3',
            'placeholder': 'State the reason for reopening this evaluation (e.g. Scrutiny committee re-check requested, mark discrepancy in Q24)...',
        }),
        required=True,
        help_text="Provide a clear justification for audit tracking."
    )


class SingleScriptUploadForm(forms.Form):
    answer_script_pdf = forms.FileField(
        label="Scanned Answer Script (PDF)",
        widget=forms.FileInput(attrs={
            'accept': '.pdf,application/pdf',
            'class': INPUT_CLASS,
        }),
        help_text="Select a scanned PDF file (max 50MB)."
    )

    def clean_answer_script_pdf(self):
        pdf = self.cleaned_data.get('answer_script_pdf')
        if pdf:
            if not pdf.name.lower().endswith('.pdf'):
                raise forms.ValidationError("Only PDF files (.pdf) are allowed.")
            if pdf.size > 50 * 1024 * 1024:
                raise forms.ValidationError("File size must not exceed 50MB.")
        return pdf


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_file_clean(d, initial) for d in data]
        else:
            result = [single_file_clean(data, initial)]
        return result


class BulkScriptUploadForm(forms.Form):
    packet_number = forms.TypedChoiceField(
        label="Packet Number",
        coerce=int,
        empty_value=None,
        required=True,
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_packet_number',
        }),
    )
    examination = forms.ModelChoiceField(
        queryset=Examination.objects.all(),
        required=False,
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_bulk_examination',
        }),
        help_text="Examination session for these answer scripts (defaults to active examination).",
    )
    examiner = forms.ModelChoiceField(
        queryset=User.objects.filter(role=User.Role.EXAMINER, is_active=True).select_related('staff_profile'),
        required=False,
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_bulk_examiner',
        }),
        help_text="Optional: If scripts are not yet assigned, automatically assign them to this examiner.",
    )
    pdf_files = MultipleFileField(
        required=False,
        widget=MultipleFileInput(attrs={
            'accept': '.pdf,application/pdf',
            'class': INPUT_CLASS,
            'multiple': True,
            'id': 'id_pdf_files',
        }),
        help_text="Select PDF files strictly named by student Register Number (e.g. 123456001.pdf)."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        courses = Course.objects.order_by('packet_number')
        self.fields['packet_number'].choices = [('', '-- Select Packet Number --')] + [
            (c.packet_number, f"Packet #{c.packet_number} — {c.course_code} ({c.course_name})")
            for c in courses
        ]
        if not self.is_bound and not self.initial.get('examination'):
            active_exam = (
                Examination.objects.filter(status=Examination.Status.ACTIVE).order_by('-start_date').first()
                or Examination.objects.order_by('-start_date').first()
            )
            if active_exam:
                self.fields['examination'].initial = active_exam.pk

        self.fields['examiner'].label_from_instance = lambda obj: (
            f"{obj.staff_profile.staff_name} ({obj.staff_profile.staff_id} - {obj.staff_profile.department})"
            if hasattr(obj, 'staff_profile') else f"{obj.get_full_name() or obj.username}"
        )

    def clean(self):
        cleaned_data = super().clean()
        packet_num = cleaned_data.get('packet_number')
        if packet_num is not None:
            course = Course.objects.filter(packet_number=packet_num).first()
            if not course:
                raise forms.ValidationError(f"Packet Number '{packet_num}' does not exist in Course Management.")
            cleaned_data['course'] = course

        exam = cleaned_data.get('examination')
        if not exam:
            exam = (
                Examination.objects.filter(status=Examination.Status.ACTIVE).order_by('-start_date').first()
                or Examination.objects.order_by('-start_date').first()
            )
            if not exam:
                raise forms.ValidationError("No examination session found. Please create or select an examination session.")
            cleaned_data['examination'] = exam

        pdf_files = cleaned_data.get('pdf_files')
        valid_pdfs = [f for f in pdf_files if f] if pdf_files else []
        if not valid_pdfs:
            raise forms.ValidationError("Please upload the answer script PDF files for the selected packet.")
        cleaned_data['valid_pdfs'] = valid_pdfs

        return cleaned_data
