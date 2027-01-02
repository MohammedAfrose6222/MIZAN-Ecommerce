"""Signals for automatic customer profile creation and cart merging on login."""
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import CustomerProfile

User = get_user_model()


@receiver(post_save, sender=User)
def ensure_customer_profile(sender, instance, created, **kwargs):
    if created:
        CustomerProfile.objects.get_or_create(user=instance)


@receiver(user_logged_in)
def merge_cart_on_login(sender, request, user, **kwargs):
    """Merge any guest session cart and wishlist items into the authenticated user's account."""
    from orders.cart import merge_session_cart_into_user
    from store.context_processors import SESSION_WISHLIST_KEY
    from store.models import Product, WishlistItem

    merge_session_cart_into_user(request, user)

    raw_wishlist = request.session.pop(SESSION_WISHLIST_KEY, None)
    if isinstance(raw_wishlist, list):
        for val in raw_wishlist:
            try:
                pid = int(val)
            except (ValueError, TypeError):
                continue
            product = Product.objects.filter(pk=pid, is_active=True).first()
            if product:
                WishlistItem.objects.get_or_create(user=user, product=product)
