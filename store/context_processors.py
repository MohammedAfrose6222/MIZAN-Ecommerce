"""Global template context for MIZAN storefront."""
from pathlib import Path

from django.conf import settings

from .models import Category, WishlistItem

SESSION_WISHLIST_KEY = "mizan_wishlist"


def _css_version() -> str:
    css_path = Path(settings.BASE_DIR) / "static" / "css" / "styles.css"
    try:
        return str(int(css_path.stat().st_mtime))
    except OSError:
        return "1"


def store_globals(request):
    all_categories = Category.objects.all().order_by("display_order", "name")
    featured_categories = Category.objects.filter(is_featured=True).order_by(
        "display_order", "name"
    )[:12]

    if request.user.is_authenticated:
        wishlist_ids = set(
            WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True)
        )
    else:
        raw = request.session.get(SESSION_WISHLIST_KEY, [])
        wishlist_ids = set()
        if isinstance(raw, list):
            for val in raw:
                try:
                    wishlist_ids.add(int(val))
                except (ValueError, TypeError):
                    continue

    return {
        "brand_name": settings.MIZAN_BRAND_NAME,
        "brand_tagline": settings.MIZAN_TAGLINE,
        "currency_symbol": settings.MIZAN_CURRENCY_SYMBOL,
        "free_shipping_threshold": settings.MIZAN_FREE_SHIPPING_THRESHOLD,
        "flat_shipping_cost": settings.MIZAN_FLAT_SHIPPING_COST,
        "support_email": settings.MIZAN_SUPPORT_EMAIL,
        "support_phone": settings.MIZAN_SUPPORT_PHONE,
        "nav_categories": all_categories,
        "featured_nav_categories": featured_categories,
        "wishlist_count": len(wishlist_ids),
        "wishlist_product_ids": wishlist_ids,
        "css_version": _css_version() if settings.DEBUG else "",
    }
