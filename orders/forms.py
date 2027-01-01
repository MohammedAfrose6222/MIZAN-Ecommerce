"""Checkout form for MIZAN orders."""
from django import forms

from accounts.models import phone_validator


class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Recipient full name", "autocomplete": "name"}),
    )
    phone_number = forms.CharField(
        max_length=20,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "+91 98765 43210", "autocomplete": "tel"}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-input", "placeholder": "you@example.com", "autocomplete": "email"}),
    )
    address_line1 = forms.CharField(
        max_length=255,
        label="Address",
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "House / Flat no., Building, Street", "autocomplete": "street-address"}),
    )
    address_line2 = forms.CharField(
        max_length=255,
        required=False,
        label="Apartment / Landmark (Optional)",
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Area, Landmark, Suite"}),
    )
    city = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "City", "autocomplete": "address-level2"}),
    )
    state = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "State", "autocomplete": "address-level1"}),
    )
    postal_code = forms.CharField(
        max_length=20,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "PIN / Postal code", "autocomplete": "postal-code"}),
    )
    notes = forms.CharField(
        required=False,
        label="Delivery Notes (Optional)",
        widget=forms.Textarea(
            attrs={
                "class": "form-input form-textarea",
                "rows": 3,
                "placeholder": "Any special instructions for our courier...",
            }
        ),
    )
    payment_method = forms.ChoiceField(
        choices=[("COD", "Cash on Delivery")],
        initial="COD",
        widget=forms.RadioSelect(attrs={"class": "payment-radio"}),
    )
    save_address = forms.BooleanField(
        required=False,
        initial=False,
        label="Save this address to my profile for faster checkout",
        widget=forms.CheckboxInput(attrs={"class": "form-checkbox"}),
    )

    def clean_postal_code(self):
        code = self.cleaned_data["postal_code"].strip()
        if len(code) < 4:
            raise forms.ValidationError("Enter a valid postal / PIN code.")
        return code
