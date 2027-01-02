"""Automated tests for authentication, profile updates, and address management."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Address, CustomerProfile

User = get_user_model()


class AccountsTests(TestCase):
    def test_registration_creates_profile_and_logs_in(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "mizan_user",
                "first_name": "Zoya",
                "last_name": "Khan",
                "email": "zoya@example.com",
                "phone_number": "+91 9876543210",
                "password1": "StrongPass#2026",
                "password2": "StrongPass#2026",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username="mizan_user")
        self.assertTrue(CustomerProfile.objects.filter(user=user).exists())
        self.assertEqual(user.profile.phone_number, "+91 9876543210")

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_address_crud_and_isolation(self):
        user1 = User.objects.create_user(username="alice", email="alice@example.com", password="Password#123")
        user2 = User.objects.create_user(username="bob", email="bob@example.com", password="Password#123")

        self.client.force_login(user1)
        resp = self.client.post(
            reverse("accounts:address_add"),
            {
                "label": "Home",
                "full_name": "Alice Sharma",
                "phone_number": "9876543210",
                "address_line1": "12 Marine Drive",
                "address_line2": "Apt 4B",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400001",
                "is_default": True,
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        addr = Address.objects.get(user=user1)
        self.assertTrue(addr.is_default)

        # User 2 cannot edit or delete User 1's address
        self.client.force_login(user2)
        edit_resp = self.client.get(reverse("accounts:address_edit", args=[addr.pk]))
        self.assertEqual(edit_resp.status_code, 404)
        del_resp = self.client.post(reverse("accounts:address_delete", args=[addr.pk]))
        self.assertEqual(del_resp.status_code, 404)
