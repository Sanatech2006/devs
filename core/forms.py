from django import forms

INPUT_CLASS = (
    'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 '
    'hover:bg-white text-sm font-medium text-slate-800 placeholder-slate-400 '
    'focus:bg-white focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 '
    'outline-none transition shadow-xs'
)
SELECT_CLASS = (
    'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 '
    'hover:bg-white text-sm font-semibold text-slate-800 focus:bg-white '
    'focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 outline-none '
    'transition shadow-xs'
)
CHECKBOX_CLASS = 'w-4 h-4 text-brand-600 rounded border-stone-300 focus:ring-brand-500'


class BaseSpreadsheetUploadForm(forms.Form):
    """Reusable base form validating Excel (.xlsx, .xls) and CSV uploads up to 10MB."""

    MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024
    ALLOWED_EXTENSIONS = ('xlsx', 'xls', 'csv')

    def clean_file(self):
        uploaded_file = self.cleaned_data.get('file')
        if not uploaded_file:
            return uploaded_file
        ext = uploaded_file.name.lower().rsplit('.', 1)[-1] if '.' in uploaded_file.name else ''
        if ext not in self.ALLOWED_EXTENSIONS:
            raise forms.ValidationError(
                "Invalid file format. Only Excel (.xlsx, .xls) and CSV (.csv) files are accepted."
            )
        if uploaded_file.size > self.MAX_FILE_SIZE_BYTES:
            raise forms.ValidationError("File size exceeds 10MB limit.")
        return uploaded_file
