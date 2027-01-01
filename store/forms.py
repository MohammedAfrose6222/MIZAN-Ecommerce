"""Forms for MIZAN storefront (contact inquiries and newsletter)."""
from django import forms

from .models import ContactMessage, NewsletterSubscriber


class NewsletterForm(forms.ModelForm):
    email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={
                "placeholder": "Enter your email address",
                "aria-label": "Email address for newsletter",
                "class": "newsletter-input",
                "autocomplete": "email",
            }
        )
    )

    class Meta:
        model = NewsletterSubscriber
        fields = ("email",)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ("name", "email", "subject", "message")
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "placeholder": "Your full name",
                    "class": "form-input",
                    "autocomplete": "name",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "placeholder": "you@example.com",
                    "class": "form-input",
                    "autocomplete": "email",
                }
            ),
            "subject": forms.TextInput(
                attrs={
                    "placeholder": "How can we assist you?",
                    "class": "form-input",
                }
            ),
            "message": forms.Textarea(
                attrs={
                    "placeholder": "Share details about your inquiry, order, or feedback...",
                    "class": "form-input form-textarea",
                    "rows": 5,
                }
            ),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("Please enter your full name.")
        return name

    def clean_message(self):
        msg = self.cleaned_data["message"].strip()
        if len(msg) < 10:
            raise forms.ValidationError("Please provide at least 10 characters in your message.")
        return msg
