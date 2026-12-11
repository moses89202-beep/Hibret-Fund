from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib.auth.models import User
from .models import Campaign, Donation, Comment, CampaignUpdate, CampaignMedia


class CampaignForm(forms.ModelForm):
    class Meta:
        model = Campaign
        fields = ["title", "story", "goal_amount", "end_date"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control form-control-lg", "placeholder": "Help Abebe get heart surgery"}),
            "story": forms.Textarea(attrs={"class": "form-control form-control-lg", "rows": 6, "placeholder": "Tell your story..."}),
            "goal_amount": forms.NumberInput(attrs={"class": "form-control form-control-lg", "min": "100", "step": "100"}),
            "end_date": forms.DateInput(attrs={"class": "form-control form-control-lg", "type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = True

class CampaignMediaForm(forms.ModelForm):
    class Meta:
        model = CampaignMedia
        fields = ["file", "title"]
        widgets = {
            "file": forms.ClearableFileInput(attrs={
                "class": "form-control form-control-lg",
                "accept": "image/*,video/*,audio/*,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.rar"
            }),
            "title": forms.TextInput(attrs={"class": "form-control form-control-lg", "placeholder": "e.g. Medical Report, Intro Video"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["file"].required = True
        self.fields["title"].required = False 

class DonationForm(forms.ModelForm):
    class Meta:
        model = Donation
        fields = ["amount", "donor_name", "message", "is_anonymous"]
        widgets = {
            "amount": forms.NumberInput(attrs={
                "class": "form-control form-control-lg", 
                "min": "10", "step": "10", "placeholder": "500",
            }),
            "donor_name": forms.TextInput(attrs={"class": "form-control form-control-lg", "placeholder": "Your name (optional)"}),
            "message": forms.Textarea(attrs={
                "class": "form-control form-control-lg", "rows": 3,
                "placeholder": "Leave a message of support (optional)",
            }),
            "is_anonymous": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.fields["message"].required = False

        if user and user.is_authenticated:
            self.fields["donor_name"].initial = user.get_username()
            self.fields["donor_name"].widget = forms.HiddenInput()
            self.fields["donor_name"].required = False 
        else:
            self.fields["donor_name"].required = False

    def clean(self):
        cleaned_data = super().clean()
        donor_name = cleaned_data.get("donor_name")
        is_anonymous = cleaned_data.get("is_anonymous")

        if not donor_name or str(donor_name).strip() == "":
            cleaned_data["is_anonymous"] = True

        return cleaned_data

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount < 10:
            raise forms.ValidationError("Minimum donation is 10 ETB.")
        return amount

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(attrs={
                "class": "form-control form-control-lg", "rows": 2,
                "placeholder": "Write a comment...",
            }),
        }
        labels = {"body": ""}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["body"].required = True


class CampaignUpdateForm(forms.ModelForm):
    class Meta:
        model = CampaignUpdate
        fields = ["title", "body"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control form-control-lg"}),
            "body": forms.Textarea(attrs={"class": "form-control form-control-lg", "rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = True


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={"class": "form-control form-control-lg"}))
    first_name = forms.CharField(required=True, widget=forms.TextInput(attrs={"class": "form-control form-control-lg"}))
    last_name = forms.CharField(required=True, widget=forms.TextInput(attrs={"class": "form-control form-control-lg"}))

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control form-control-lg")
            field.required = True


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control form-control-lg"}),
            "last_name": forms.TextInput(attrs={"class": "form-control form-control-lg"}),
            "email": forms.EmailInput(attrs={"class": "form-control form-control-lg"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = True


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"class": "d-none", "multiple": True, "accept": "image/*,video/*,audio/*,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.rar,.7z"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_file_clean(d, initial) for d in data]
        return [single_file_clean(data, initial)] if data else []

class CampaignMediaForm(forms.Form):
    media_files = MultipleFileField(required=False, label="Campaign Media")