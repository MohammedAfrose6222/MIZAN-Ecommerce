"""Forms for customer registration, login, profile updates, and addresses."""
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Address, CustomerProfile

User = get_user_model()


class CustomerRegistrationForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=80,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "First name"}),
    )
    last_name = forms.CharField(
        max_length=80,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Last name"}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={"class": "form-input", "placeholder": "you@example.com", "autocomplete": "email"}
        ),
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-input", "placeholder": "+91 98765 43210", "autocomplete": "tel"}
        ),
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "phone_number")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "form-input", "placeholder": "Choose a username", "autocomplete": "username"}
        )
        self.fields["password1"].widget.attrs.update(
            {"class": "form-input", "placeholder": "Create a strong password", "autocomplete": "new-password"}
        )
        self.fields["password2"].widget.attrs.update(
            {"class": "form-input", "placeholder": "Confirm your password", "autocomplete": "new-password"}
        )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"].strip().lower()
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data["last_name"].strip()
        if commit:
            user.save()
            profile, _ = CustomerProfile.objects.get_or_create(user=user)
            profile.phone_number = self.cleaned_data.get("phone_number", "").strip()
            profile.save()
        return user


class CustomerLoginForm(AuthenticationForm):
    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "form-input", "placeholder": "Enter your username", "autocomplete": "username"}
        )
        self.fields["password"].widget.attrs.update(
            {"class": "form-input", "placeholder": "Enter your password", "autocomplete": "current-password"}
        )


class UserProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=80,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input"}),
    )
    last_name = forms.CharField(
        max_length=80,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input"}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={"class": "form-input"}),
    )

    class Meta:
        model = CustomerProfile
        fields = ("phone_number", "date_of_birth")
        widgets = {
            "phone_number": forms.TextInput(
                attrs={"class": "form-input", "placeholder": "+91 98765 43210"}
            ),
            "date_of_birth": forms.DateInput(
                attrs={"class": "form-input", "type": "date"}
            ),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        self.fields["first_name"].initial = self.user.first_name
        self.fields["last_name"].initial = self.user.last_name
        self.fields["email"].initial = self.user.email

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError("This email address is already linked to another account.")
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        self.user.first_name = self.cleaned_data["first_name"].strip()
        self.user.last_name = self.cleaned_data["last_name"].strip()
        self.user.email = self.cleaned_data["email"].strip().lower()
        if commit:
            self.user.save(update_fields=["first_name", "last_name", "email"])
            profile.save()
        return profile


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = (
            "label",
            "full_name",
            "phone_number",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "postal_code",
            "is_default",
        )
        widgets = {
            "label": forms.Select(attrs={"class": "form-input"}),
            "full_name": forms.TextInput(attrs={"class": "form-input", "placeholder": "Recipient full name"}),
            "phone_number": forms.TextInput(attrs={"class": "form-input", "placeholder": "+91 98765 43210"}),
            "address_line1": forms.TextInput(attrs={"class": "form-input", "placeholder": "House / Flat no., Street"}),
            "address_line2": forms.TextInput(attrs={"class": "form-input", "placeholder": "Apartment, Landmark (optional)"}),
            "city": forms.TextInput(attrs={"class": "form-input", "placeholder": "City"}),
            "state": forms.TextInput(attrs={"class": "form-input", "placeholder": "State"}),
            "postal_code": forms.TextInput(attrs={"class": "form-input", "placeholder": "PIN / Postal Code"}),
            "is_default": forms.CheckboxInput(attrs={"class": "form-checkbox"}),
        }
