"""Automated tests for MIZAN catalog, unique real images, wishlist, search, and admin."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Category, ContactMessage, NewsletterSubscriber, Product, WishlistItem

User = get_user_model()


class StorefrontTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_mizan")

    def test_seed_creates_12_categories_and_252_products(self):
        self.assertEqual(Category.objects.count(), 12)
        self.assertEqual(Product.objects.filter(is_active=True).count(), 252)
        for cat in Category.objects.all():
            self.assertEqual(
                cat.products.filter(is_active=True).count(),
                21,
                f"Category {cat.name} should have exactly 21 products",
            )

    def test_seed_command_is_idempotent(self):
        call_command("seed_mizan")
        self.assertEqual(Category.objects.count(), 12)
        self.assertEqual(Product.objects.filter(is_active=True).count(), 252)
        names = [p.name.lower() for p in Product.objects.filter(is_active=True)]
        self.assertEqual(len(names), len(set(names)))

    def test_every_product_has_unique_existing_photograph(self):
        active = Product.objects.filter(is_active=True)
        paths = [p.image_static_path for p in active]
        self.assertEqual(len(paths), len(set(paths)), "Products must not share duplicate primary photos!")
        for path in paths:
            self.assertTrue(finders.find(path), f"Missing product photo: {path}")
        for banner in [
            "images/banners/hero-banner.jpg",
            "images/banners/promo-electronics.jpg",
            "images/banners/about-store.jpg",
            "images/placeholder.svg",
        ]:
            self.assertTrue(finders.find(banner), f"Missing static banner: {banner}")

    def test_homepage_has_no_arabic_logo_text_or_fake_testimonials(self):
        resp = self.client.get(reverse("store:home"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertNotIn("ميزان", html)
        self.assertNotIn("Voices of MIZAN", html)
        self.assertIn("MIZAN", html)

    def test_static_pages_load_successfully(self):
        routes = [
            reverse("store:home"),
            reverse("store:product_list"),
            reverse("store:wishlist"),
            reverse("store:about"),
            reverse("store:contact"),
            reverse("store:privacy"),
            reverse("store:terms"),
            reverse("store:search"),
        ]
        for url in routes:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Failed for {url}")

    def test_category_and_product_detail_gallery(self):
        category = Category.objects.first()
        response = self.client.get(category.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, category.name)

        from django.utils.html import escape
        product = Product.objects.filter(is_active=True, sku="MZN-MNC-001").first()
        response = self.client.get(product.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, escape(product.name))
        self.assertGreaterEqual(len(response.context["gallery_images"]), 2)

    def test_search_and_price_sorting(self):
        response = self.client.get(reverse("store:search"), {"q": "Check Casual Shirt"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Blue &amp; Black Check Casual Shirt")

        asc_resp = self.client.get(reverse("store:product_list"), {"sort": "price_asc"})
        self.assertEqual(asc_resp.status_code, 200)
        products = list(asc_resp.context["products"])
        self.assertLessEqual(products[0].price, products[-1].price)

        filter_resp = self.client.get(
            reverse("store:product_list"), {"min_price": "1000", "max_price": "5000"}
        )
        self.assertEqual(filter_resp.status_code, 200)
        for p in filter_resp.context["products"]:
            self.assertGreaterEqual(p.price, Decimal("1000"))
            self.assertLessEqual(p.price, Decimal("5000"))

    def test_wishlist_toggle_guest_and_authenticated(self):
        product = Product.objects.filter(is_active=True).first()
        from django.utils.html import escape
        # Guest adds then views wishlist
        self.client.post(reverse("store:wishlist_toggle", args=[product.pk]))
        wl_resp = self.client.get(reverse("store:wishlist"))
        self.assertContains(wl_resp, escape(product.name))

        # Login merges guest wishlist into DB, so toggling removes then re-adds it
        user = User.objects.create_user(username="wl_user", password="Password#123")
        self.client.force_login(user)
        self.assertTrue(WishlistItem.objects.filter(user=user, product=product).exists())
        self.client.post(reverse("store:wishlist_toggle", args=[product.pk]))
        self.assertFalse(WishlistItem.objects.filter(user=user, product=product).exists())
        self.client.post(reverse("store:wishlist_toggle", args=[product.pk]))
        self.assertTrue(WishlistItem.objects.filter(user=user, product=product).exists())

    def test_newsletter_and_contact_forms(self):
        response = self.client.post(
            reverse("store:newsletter_subscribe"),
            {"email": "shopper@example.com"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(NewsletterSubscriber.objects.filter(email="shopper@example.com").exists())

        contact_resp = self.client.post(
            reverse("store:contact"),
            {
                "name": "Priya Nair",
                "email": "priya@example.com",
                "subject": "Order Support",
                "message": "Please confirm delivery timelines for Pune pin code 411001.",
            },
            follow=True,
        )
        self.assertEqual(contact_resp.status_code, 200)
        self.assertTrue(ContactMessage.objects.filter(email="priya@example.com").exists())

    def test_custom_404_page(self):
        response = self.client.get("/non-existent-page-xyz/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")

    def test_admin_dashboard_loads_for_superuser(self):
        admin_user = User.objects.create_superuser(
            username="mizan_admin",
            email="admin@mizanstore.com",
            password="AdminPassword#2026",
        )
        self.client.force_login(admin_user)
        for url_name in [
            "admin:index",
            "admin:store_category_changelist",
            "admin:store_product_changelist",
            "admin:store_productimage_changelist",
            "admin:store_wishlistitem_changelist",
            "admin:orders_order_changelist",
            "admin:auth_user_changelist",
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"Admin page failed: {url_name}")
