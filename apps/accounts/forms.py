from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class UniqueEmailMixin:
    """Treats Asha@Example.com and asha@example.com as the same address."""

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        same_email = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if same_email.exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class RegistrationForm(UniqueEmailMixin, UserCreationForm):
    """Django's sign-up form (it checks and hashes passwords), plus an email."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "email"]
        widgets = {"email": forms.EmailInput(attrs={"autocomplete": "email"})}


class ProfileForm(UniqueEmailMixin, forms.ModelForm):
    """Only the listed fields can change, whatever else a request contains."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }
