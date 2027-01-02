"""Idempotent seed command populating MIZAN with exactly 12 categories and 252 products (21 per category)."""
from decimal import Decimal
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from store.models import Category, Product, ProductImage

CATALOG_PATH = Path(__file__).resolve().parent / "catalog_252.json"

LEGACY_CATEGORY_RENAMES = {
    "smartphones": ("mobile-phones", "Mobile Phones"),
    "fashion": ("kids", "Kids"),
}


class Command(BaseCommand):
    help = "Seeds MIZAN with 12 categories and exactly 252 products (21 per category) idempotently."

    def add_arguments(self, parser):
        parser.add_argument(
            "--verify-only",
            action="store_true",
            help="Only verify database category and active product counts without modifying data.",
        )

    def _print_and_verify_counts(self, expected_categories: int, expected_per_category: int) -> None:
        categories = Category.objects.order_by("display_order", "name")
        total_active = Product.objects.filter(is_active=True).count()
        total_cats = categories.count()

        self.stdout.write(f"Database engine: {connection.vendor} ({connection.settings_dict.get('NAME')})")
        self.stdout.write(f"Categories: {total_cats} | Active products: {total_active}")

        mismatches = []
        for cat in categories:
            count = cat.products.filter(is_active=True).count()
            self.stdout.write(f"  - {cat.name}: {count} active products")
            if count != expected_per_category:
                mismatches.append((cat.name, count))

        expected_total = expected_categories * expected_per_category
        if total_cats != expected_categories or total_active != expected_total or mismatches:
            raise CommandError(
                f"Catalog count check failed! Expected {expected_categories} categories x "
                f"{expected_per_category} products ({expected_total} total). "
                f"Got {total_cats} categories, {total_active} active products. Mismatches: {mismatches}"
            )

    def handle(self, *args, **options):
        if options.get("verify_only"):
            self._print_and_verify_counts(expected_categories=12, expected_per_category=21)
            self.stdout.write(self.style.SUCCESS("Verification passed: 12 categories x 21 products = 252 active products."))
            return

        if not CATALOG_PATH.is_file():
            raise CommandError(f"Catalog definition not found: {CATALOG_PATH}")

        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        categories_data = data.get("categories", [])
        products_data = data.get("products", [])

        if len(categories_data) != 12 or len(products_data) != 252:
            raise CommandError(
                f"Invalid catalog_252.json: expected 12 categories and 252 products, "
                f"found {len(categories_data)} categories and {len(products_data)} products."
            )

        static_root = Path(settings.BASE_DIR) / "static"
        cat_created = 0
        prod_created = 0
        gallery_linked = 0

        with transaction.atomic():
            # Safely rename legacy category slugs when upgrading from earlier builds
            for old_slug, (new_slug, new_name) in LEGACY_CATEGORY_RENAMES.items():
                old_cat = Category.objects.filter(slug=old_slug).first()
                if old_cat and not Category.objects.filter(slug=new_slug).exists():
                    old_cat.slug = new_slug
                    old_cat.name = new_name
                    old_cat.save(update_fields=["slug", "name"])

            cat_map = {}
            for c in categories_data:
                category, created = Category.objects.update_or_create(
                    slug=c["slug"],
                    defaults={
                        "name": c["name"],
                        "description": c["description"],
                        "image_static_path": c["image_static_path"],
                        "is_featured": c["is_featured"],
                        "display_order": c["display_order"],
                    },
                )
                cat_map[c["slug"]] = category
                if created:
                    cat_created += 1

            # Deactivate any legacy SKUs not in the current 252-product catalog
            active_skus = {p["sku"] for p in products_data}
            Product.objects.exclude(sku__in=active_skus).update(is_active=False)

            for p in products_data:
                sku = p["sku"]
                sku_key = sku.lower()
                primary_img = f"images/products/{sku_key}.jpg"
                if not (static_root / primary_img).is_file():
                    self.stdout.write(
                        self.style.WARNING(f"Warning: static image missing on disk: static/{primary_img}")
                    )

                product, created = Product.objects.update_or_create(
                    sku=sku,
                    defaults={
                        "category": cat_map[p["category"]],
                        "name": p["name"],
                        "short_description": p["short_description"],
                        "description": p["description"],
                        "price": Decimal(p["price"]),
                        "compare_at_price": Decimal(p["compare_at_price"]) if p.get("compare_at_price") else None,
                        "stock_quantity": int(p["stock_quantity"]),
                        "rating": Decimal(p["rating"]),
                        "rating_count": int(p["rating_count"]),
                        "available_sizes": p.get("available_sizes", ""),
                        "available_colors": p.get("available_colors", ""),
                        "is_featured": bool(p.get("is_featured", False)),
                        "is_bestseller": bool(p.get("is_bestseller", False)),
                        "is_new_arrival": bool(p.get("is_new_arrival", False)),
                        "is_active": True,
                        "image_static_path": primary_img,
                        "highlights": p.get("highlights", ""),
                    },
                )
                if created:
                    prod_created += 1

                # Sync additional local gallery images (-2.jpg, -3.jpg) idempotently without churn
                expected_orders = []
                for idx in (2, 3):
                    rel_path = f"images/products/{sku_key}-{idx}.jpg"
                    if (static_root / rel_path).is_file():
                        order = idx - 1
                        ProductImage.objects.update_or_create(
                            product=product,
                            display_order=order,
                            defaults={
                                "image_static_path": rel_path,
                                "alt_text": f"{p['name']} - View {idx}",
                            },
                        )
                        expected_orders.append(order)
                        gallery_linked += 1
                product.images.exclude(display_order__in=expected_orders).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"MIZAN seed complete: {len(categories_data)} categories ({cat_created} new), "
                f"{len(products_data)} active products ({prod_created} new), "
                f"{gallery_linked} gallery images synced."
            )
        )
        self._print_and_verify_counts(expected_categories=12, expected_per_category=21)
