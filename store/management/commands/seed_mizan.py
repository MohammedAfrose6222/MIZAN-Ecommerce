"""Idempotent seed command populating MIZAN with exactly 12 categories and 252 products (21 per category)."""
from decimal import Decimal
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from store.models import Category, Product, ProductImage

CATALOG_PATH = Path(__file__).resolve().parent / "catalog_252.json"

LEGACY_CATEGORY_RENAMES = {
    "smartphones": ("mobile-phones", "Mobile Phones"),
    "fashion": ("kids", "Kids"),
}


class Command(BaseCommand):
    help = "Seeds MIZAN with 12 categories and exactly 252 products (21 per category) idempotently."

    def handle(self, *args, **options):
        if not CATALOG_PATH.is_file():
            raise FileNotFoundError(f"Catalog definition not found: {CATALOG_PATH}")

        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        categories_data = data["categories"]
        products_data = data["products"]

        # Safely rename legacy slugs when upgrading from earlier builds
        for old_slug, (new_slug, new_name) in LEGACY_CATEGORY_RENAMES.items():
            old_cat = Category.objects.filter(slug=old_slug).first()
            if old_cat and not Category.objects.filter(slug=new_slug).exists():
                old_cat.slug = new_slug
                old_cat.name = new_name
                old_cat.save(update_fields=["slug", "name"])

        cat_map = {}
        cat_created = 0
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

        static_root = Path(settings.BASE_DIR) / "static"
        prod_created = 0
        gallery_linked = 0

        for p in products_data:
            sku = p["sku"]
            sku_key = sku.lower()
            primary_img = f"images/products/{sku_key}.jpg"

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

            # Sync additional local gallery images (-2.jpg, -3.jpg) idempotently
            product.images.all().delete()
            for idx in (2, 3):
                rel_path = f"images/products/{sku_key}-{idx}.jpg"
                if (static_root / rel_path).is_file():
                    ProductImage.objects.create(
                        product=product,
                        image_static_path=rel_path,
                        alt_text=f"{p['name']} - View {idx}",
                        display_order=idx - 1,
                    )
                    gallery_linked += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"MIZAN seed complete: {len(cat_map)} categories ({cat_created} new), "
                f"{len(products_data)} active products ({prod_created} new), "
                f"{gallery_linked} gallery images linked."
            )
        )
