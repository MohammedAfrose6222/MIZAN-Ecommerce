"""Automated tests for cart management, stock validation, and transactional checkout."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from store.models import Product

from .models import Cart, Order

User = get_user_model()


class CartAndOrderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_mizan")

    def setUp(self):
        self.product = Product.objects.filter(is_active=True, stock_quantity__gte=5).first()
        self.user = User.objects.create_user(
            username="buyer1",
            email="buyer1@example.com",
            password="SecurePassword#99",
            first_name="Rohan",
            last_name="Patel",
        )
        self.other_user = User.objects.create_user(
            username="buyer2",
            email="buyer2@example.com",
            password="SecurePassword#99",
        )

    def test_guest_cart_add_update_merge_on_login(self):
        # Guest adds 2 units
        self.client.post(
            reverse("orders:cart_add", args=[self.product.pk]),
            {"quantity": 2, "size": "L", "color": "Blue/Black"},
        )
        cart_resp = self.client.get(reverse("orders:cart_detail"))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertEqual(cart_resp.context["cart"]["item_count"], 2)

        # Increment to 3
        self.client.post(reverse("orders:cart_update", args=[self.product.pk]), {"action": "increment"})
        cart_resp = self.client.get(reverse("orders:cart_detail"))
        self.assertEqual(cart_resp.context["cart"]["item_count"], 3)

        # Login merges guest cart into DB cart
        self.client.post(
            reverse("accounts:login"),
            {"username": "buyer1", "password": "SecurePassword#99"},
        )
        db_cart = Cart.objects.get(user=self.user)
        self.assertEqual(db_cart.total_items, 3)

    def test_cart_blocks_excess_stock_quantity(self):
        excess = self.product.stock_quantity + 5
        self.client.post(reverse("orders:cart_add", args=[self.product.pk]), {"quantity": excess})
        cart_resp = self.client.get(reverse("orders:cart_detail"))
        self.assertEqual(cart_resp.context["cart"]["item_count"], 0)

    def test_checkout_creates_order_decrements_stock_and_protects_access(self):
        initial_stock = self.product.stock_quantity
        self.client.force_login(self.user)
        self.client.post(
            reverse("orders:cart_add", args=[self.product.pk]),
            {"quantity": 2, "size": "L", "color": "Blue/Black"},
        )

        checkout_resp = self.client.post(
            reverse("orders:checkout"),
            {
                "full_name": "Rohan Patel",
                "phone_number": "+91 9876543210",
                "email": "buyer1@example.com",
                "address_line1": "24 Heritage Lane",
                "address_line2": "Near Clock Tower",
                "city": "Pune",
                "state": "Maharashtra",
                "postal_code": "411001",
                "notes": "Call before arrival.",
                "payment_method": "COD",
                "save_address": True,
            },
            follow=True,
        )
        self.assertEqual(checkout_resp.status_code, 200)

        order = Order.objects.get(user=self.user)
        self.assertTrue(order.order_number.startswith("MZN-"))
        self.assertEqual(order.payment_method, "COD")
        self.assertEqual(order.status, Order.STATUS_PENDING)
        self.assertGreater(order.total_amount, Decimal("0.00"))
        self.assertEqual(order.items.count(), 1)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, initial_stock - 2)

        # Cart cleared after checkout
        cart_resp = self.client.get(reverse("orders:cart_detail"))
        self.assertEqual(cart_resp.context["cart"]["item_count"], 0)

        # Other user cannot inspect order details
        self.client.force_login(self.other_user)
        denied_resp = self.client.get(order.get_absolute_url())
        self.assertEqual(denied_resp.status_code, 404)

    def test_order_list_requires_login(self):
        resp = self.client.get(reverse("orders:order_list"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)
