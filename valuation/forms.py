from django import forms
from django.contrib.auth import get_user_model
from academics.models import Examination, Student, Subject
from .models import Question, ScriptAssignment

User = get_user_model()

INPUT_CLASS = 'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 hover:bg-white text-sm font-medium text-slate-800 placeholder-slate-400 focus:bg-white focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 outline-none transition shadow-xs'
SELECT_CLASS = 'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 hover:bg-white text-sm font-semibold text-slate-800 focus:bg-white focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 outline-none transition shadow-xs'
CHECKBOX_CLASS = 'w-4 h-4 text-brand-600 rounded border-stone-300 focus:ring-brand-500'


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


class QuestionBulkUploadForm(forms.Form):
    file = forms.FileField(
        label="Question Pattern Excel File (.xlsx)",
        widget=forms.FileInput(attrs={
            'accept': '.xlsx,.xls,.csv',
            'class': INPUT_CLASS,
            'id': 'question_file_input',
        }),
        help_text="Select a Microsoft Excel (.xlsx, .xls) or .csv file containing question pattern configuration records (Max 10MB)."
    )

    def clean_file(self):
        uploaded_file = self.cleaned_data.get('file')
        if uploaded_file:
            ext = uploaded_file.name.lower().split('.')[-1]
            if ext not in ['xlsx', 'xls', 'csv']:
                raise forms.ValidationError("Invalid file format. Only Excel (.xlsx, .xls) and CSV (.csv) files are accepted.")
            if uploaded_file.size > 10 * 1024 * 1024:
                raise forms.ValidationError("File size exceeds 10MB limit.")
        return uploaded_file


class ScriptAssignmentForm(forms.Form):
    examination = forms.ModelChoiceField(
        queryset=Examination.objects.filter(status__in=[Examination.Status.ACTIVE, Examination.Status.DRAFT]),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_examination',
        })
    )
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.all(),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_subject',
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
    examination = forms.ModelChoiceField(
        queryset=Examination.objects.all(),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_bulk_examination',
        })
    )
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.all(),
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_bulk_subject',
        })
    )
    examiner = forms.ModelChoiceField(
        queryset=User.objects.filter(role=User.Role.EXAMINER, is_active=True).select_related('staff_profile'),
        required=False,
        widget=forms.Select(attrs={
            'class': SELECT_CLASS,
            'id': 'id_bulk_examiner',
        }),
        help_text="Optional: If scripts are not yet assigned, automatically assign them to this examiner."
    )
    pdf_files = MultipleFileField(
        required=False,
        widget=MultipleFileInput(attrs={
            'accept': '.pdf,application/pdf',
            'class': INPUT_CLASS,
            'multiple': True,
        }),
        help_text="Select one or multiple PDF files named by register number (e.g. 714021104001.pdf)."
    )
    zip_archive = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={
            'accept': '.zip,application/zip',
            'class': INPUT_CLASS,
        }),
        help_text="Or upload a .ZIP archive containing student scanned PDF booklets."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['examiner'].label_from_instance = lambda obj: (
            f"{obj.staff_profile.staff_name} ({obj.staff_profile.staff_id} - {obj.staff_profile.department})"
            if hasattr(obj, 'staff_profile') else f"{obj.get_full_name() or obj.username}"
        )

    def clean(self):
        cleaned_data = super().clean()
        pdf_files = cleaned_data.get('pdf_files')
        zip_archive = cleaned_data.get('zip_archive')

        valid_pdfs = [f for f in pdf_files if f] if pdf_files else []

        if not valid_pdfs and not zip_archive:
            raise forms.ValidationError("Please provide at least one PDF file or a ZIP archive to upload.")

        return cleaned_data
