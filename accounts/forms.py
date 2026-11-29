from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import User, StaffProfile


INPUT_CLASS = 'w-full px-4 py-2.5 rounded-2xl border border-stone-200 bg-stone-50/50 hover:bg-white text-sm font-medium text-slate-800 placeholder-slate-400 focus:bg-white focus:border-brand-600 focus:ring-4 focus:ring-brand-500/10 outline-none transition shadow-xs'
CHECKBOX_CLASS = 'w-4 h-4 text-brand-600 rounded border-stone-300 focus:ring-brand-500'


class LoginForm(forms.Form):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'Enter your username',
            'autocomplete': 'username',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': '••••••••',
            'autocomplete': 'current-password',
        })
    )

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        password = cleaned_data.get('password')

        if username and password:
            self.user = authenticate(username=username, password=password)
            if self.user is None:
                raise ValidationError("Invalid username or password. Please verify your credentials.")
            if not self.user.is_active:
                raise ValidationError("This account is currently deactivated. Please contact the administrator.")
        return cleaned_data

    def get_user(self):
        return getattr(self, 'user', None)


class StaffBulkUploadForm(forms.Form):
    file = forms.FileField(
        label="Faculty Roster Excel File (.xlsx)",
        widget=forms.FileInput(attrs={
            'accept': '.xlsx,.xls,.csv',
            'class': INPUT_CLASS,
            'id': 'staff_file_input',
        }),
        help_text="Select a Microsoft Excel (.xlsx, .xls) or .csv file containing faculty registration records (Max 10MB)."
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


class StaffCreationForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'e.g. jsmith',
        })
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'jsmith@college.edu',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'Minimum 6 characters',
        })
    )
    staff_id = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'e.g. STF-2024-001',
        })
    )
    staff_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'e.g. Dr. John Smith',
        })
    )
    department = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'e.g. Computer Science and Engineering',
        })
    )
    designation = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'e.g. Associate Professor',
        })
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': '+91 9876543210',
        })
    )

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("A user with this username already exists.")
        return username

    def clean_staff_id(self):
        staff_id = self.cleaned_data['staff_id']
        if StaffProfile.objects.filter(staff_id__iexact=staff_id).exists():
            raise ValidationError("A staff profile with this Staff ID already exists.")
        return staff_id

    def clean_password(self):
        password = self.cleaned_data['password']
        validate_password(password)
        return password

    def save(self):
        cd = self.cleaned_data
        user = User.objects.create_user(
            username=cd['username'],
            email=cd['email'],
            password=cd['password'],
            role=User.Role.EXAMINER
        )
        profile = StaffProfile.objects.create(
            user=user,
            staff_id=cd['staff_id'],
            staff_name=cd['staff_name'],
            department=cd['department'],
            designation=cd['designation'],
            phone_number=cd.get('phone_number') or None
        )
        return user, profile


class StaffUpdateForm(forms.ModelForm):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': INPUT_CLASS,
        })
    )
    is_active = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={
            'class': CHECKBOX_CLASS,
        })
    )
    new_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'Leave blank to keep unchanged',
        })
    )

    class Meta:
        model = StaffProfile
        fields = ['staff_name', 'department', 'designation', 'phone_number']
        widgets = {
            'staff_name': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'department': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'designation': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'phone_number': forms.TextInput(attrs={'class': INPUT_CLASS}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['email'].initial = self.instance.user.email
            self.fields['is_active'].initial = self.instance.user.is_active

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if email:
            qs = User.objects.filter(email__iexact=email)
            if self.instance and self.instance.user_id:
                qs = qs.exclude(pk=self.instance.user_id)
            if qs.exists():
                raise ValidationError("A user with this email address already exists.")
        return email

    def clean_new_password(self):
        new_pw = self.cleaned_data.get('new_password')
        if new_pw:
            validate_password(new_pw)
        return new_pw

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.email = self.cleaned_data['email']
        user.is_active = self.cleaned_data['is_active']
        new_pw = self.cleaned_data.get('new_password')
        if new_pw:
            user.set_password(new_pw)
        if commit:
            user.save()
            profile.save()
        return profile
