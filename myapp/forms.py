from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Campaign, Donation, Comment, CampaignUpdate


class CampaignForm(forms.ModelForm):
    class Meta:
        model = Campaign
        fields = ["title", "story", "goal_amount", "cover_image", "end_date"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "Help Abebe get heart surgery"}),
            "story": forms.Textarea(attrs={"class": "form-control", "rows": 6, "placeholder": "Tell your story..."}),
            "goal_amount": forms.NumberInput(attrs={"class": "form-control", "min": "100", "step": "100"}),
            "cover_image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "end_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
        }

    def clean_goal_amount(self):
        goal = self.cleaned_data["goal_amount"]
        if goal < 100:
            raise forms.ValidationError("Goal must be at least 100 ETB.")
        return goal


class DonationForm(forms.ModelForm):
    class Meta:
        model = Donation
        fields = ["amount", "donor_name", "message", "is_anonymous"]
        widgets = {
            "amount": forms.NumberInput(attrs={
                "class": "form-control form-control-lg",
                "min": "10", "step": "10", "placeholder": "500",
            }),
            "donor_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Your name (optional)"}),
            "message": forms.Textarea(attrs={
                "class": "form-control", "rows": 3,
                "placeholder": "Leave a message of support (optional)",
            }),
            "is_anonymous": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # If the user is logged in, we hide the name field and pre-fill it
        if user and user.is_authenticated:
            self.fields["donor_name"].initial = user.get_username()
            self.fields["donor_name"].widget = forms.HiddenInput()

    def clean(self):
        cleaned_data = super().clean()
        donor_name = cleaned_data.get("donor_name")
        is_anonymous = cleaned_data.get("is_anonymous")

        # LOGIC: If no name is provided, force it to be anonymous
        # (This only affects guests/not-logged-in users since logged-in users have a hidden name)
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
                "class": "form-control", "rows": 2,
                "placeholder": "Write a comment...",
            }),
        }
        labels = {"body": ""}


class CampaignUpdateForm(forms.ModelForm):
    class Meta:
        model = CampaignUpdate
        fields = ["title", "body"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={"class": "form-control"}))
    first_name = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")