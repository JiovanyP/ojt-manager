from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction

from .models import Company, Placement, User


class BootstrapMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            cls = "form-select" if isinstance(f.widget, forms.Select) else "form-control"
            f.widget.attrs.setdefault("class", cls)


class LoginForm(BootstrapMixin, AuthenticationForm):
    pass


class StudentRegisterForm(BootstrapMixin, UserCreationForm):
    advisor = forms.ModelChoiceField(queryset=User.objects.filter(role="advisor"), label="Faculty advisor / mentor")
    company = forms.CharField(max_length=120, label="OJT company")
    required_hours = forms.IntegerField(min_value=40, max_value=2000, initial=240, label="Required OJT hours")
    start_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["advisor"].label_from_instance = lambda u: u.display_name
        for name in ("first_name", "last_name", "email"):
            self.fields[name].required = True

    def clean(self):
        data = super().clean()
        if data.get("start_date") and data.get("end_date") and data["end_date"] <= data["start_date"]:
            self.add_error("end_date", "End date must be after the start date.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.STUDENT  # role is NEVER taken from user input
        user.save()
        company, _ = Company.objects.get_or_create(name=self.cleaned_data["company"].strip())
        Placement.objects.create(
            student=user, advisor=self.cleaned_data["advisor"], company=company,
            required_hours=self.cleaned_data["required_hours"],
            start_date=self.cleaned_data["start_date"], end_date=self.cleaned_data["end_date"],
        )
        return user


class ReportUploadForm(forms.Form):
    """Server-side validation of the weekly PDF upload (extension, MIME, magic bytes, size)."""
    week_number = forms.IntegerField(min_value=1, max_value=52)
    title = forms.CharField(min_length=3, max_length=120)
    file = forms.FileField()

    def clean_file(self):
        f = self.cleaned_data["file"]
        if f.size > settings.MAX_REPORT_BYTES:
            raise forms.ValidationError("File is larger than 5 MB.")
        if not f.name.lower().endswith(".pdf"):
            raise forms.ValidationError("Only .pdf files are allowed.")
        if f.content_type != "application/pdf":
            raise forms.ValidationError("File type must be application/pdf.")
        head = f.read(5)
        f.seek(0)
        if head != b"%PDF-":
            raise forms.ValidationError("File content is not a real PDF.")
        return f
