"""Unified cart service supporting both persistent authenticated carts and guest sessions."""
from decimal import Decimal

from django.conf import settings

from store.models import Product

from .models import Cart, CartItem

SESSION_CART_KEY = "mizan_cart"
SESSION_META_KEY = "mizan_cart_meta"


def calculate_shipping(subtotal: Decimal) -> Decimal:
    if subtotal <= 0:
        return Decimal("0.00")
    threshold = Decimal(str(settings.MIZAN_FREE_SHIPPING_THRESHOLD))
    flat_rate = Decimal(str(settings.MIZAN_FLAT_SHIPPING_COST))
    return Decimal("0.00") if subtotal >= threshold else flat_rate


def _get_session_cart_dict(request) -> dict[str, int]:
    data = request.session.get(SESSION_CART_KEY, {})
    return data if isinstance(data, dict) else {}


def _save_session_cart_dict(request, data: dict[str, int]) -> None:
    request.session[SESSION_CART_KEY] = data
    request.session.modified = True


def _get_session_meta_dict(request) -> dict[str, dict]:
    data = request.session.get(SESSION_META_KEY, {})
    return data if isinstance(data, dict) else {}


def _save_session_meta_dict(request, data: dict[str, dict]) -> None:
    request.session[SESSION_META_KEY] = data
    request.session.modified = True


def get_or_create_user_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def merge_session_cart_into_user(request, user) -> None:
    """Merge guest session cart items into the user's persistent DB cart upon login."""
    session_cart = _get_session_cart_dict(request)
    session_meta = _get_session_meta_dict(request)
    if not session_cart:
        return

    user_cart = get_or_create_user_cart(user)
    for prod_id_str, qty in session_cart.items():
        try:
            product_id = int(prod_id_str)
            quantity = int(qty)
        except (ValueError, TypeError):
            continue
        if quantity < 1:
            continue
        product = Product.objects.filter(pk=product_id, is_active=True).first()
        if not product or product.stock_quantity < 1:
            continue

        meta = session_meta.get(prod_id_str, {}) if isinstance(session_meta.get(prod_id_str), dict) else {}
        size = str(meta.get("size", ""))[:40]
        color = str(meta.get("color", ""))[:40]

        item, created = CartItem.objects.get_or_create(
            cart=user_cart,
            product=product,
            defaults={
                "quantity": min(quantity, product.stock_quantity),
                "selected_size": size,
                "selected_color": color,
            },
        )
        if not created:
            item.quantity = min(item.quantity + quantity, product.stock_quantity)
            if size:
                item.selected_size = size
            if color:
                item.selected_color = color
            item.save(update_fields=["quantity", "selected_size", "selected_color"])

    request.session.pop(SESSION_CART_KEY, None)
    request.session.pop(SESSION_META_KEY, None)
    request.session.modified = True


def add_to_cart(
    request,
    product: Product,
    quantity: int,
    selected_size: str = "",
    selected_color: str = "",
) -> tuple[bool, str]:
    """Add product quantity to cart with strict stock validation."""
    if not product.is_active:
        return False, "This product is currently unavailable."
    if product.stock_quantity < 1:
        return False, f"{product.name} is currently out of stock."
    if quantity < 1:
        return False, "Please select a valid quantity (at least 1)."

    size = (selected_size or "").strip()[:40]
    color = (selected_color or "").strip()[:40]

    if request.user.is_authenticated:
        cart = get_or_create_user_cart(request.user)
        item = CartItem.objects.filter(cart=cart, product=product).first()
        current_qty = item.quantity if item else 0
        new_qty = current_qty + quantity
        if new_qty > product.stock_quantity:
            available_more = max(0, product.stock_quantity - current_qty)
            if available_more == 0:
                return False, f"You already have the maximum available stock ({product.stock_quantity}) in your cart."
            return False, f"Only {available_more} more unit(s) of {product.name} can be added (stock: {product.stock_quantity})."
        if item:
            item.quantity = new_qty
            if size:
                item.selected_size = size
            if color:
                item.selected_color = color
            item.save(update_fields=["quantity", "selected_size", "selected_color"])
        else:
            CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=new_qty,
                selected_size=size,
                selected_color=color,
            )
    else:
        data = _get_session_cart_dict(request)
        meta = _get_session_meta_dict(request)
        key = str(product.pk)
        current_qty = int(data.get(key, 0))
        new_qty = current_qty + quantity
        if new_qty > product.stock_quantity:
            available_more = max(0, product.stock_quantity - current_qty)
            if available_more == 0:
                return False, f"You already have the maximum available stock ({product.stock_quantity}) in your cart."
            return False, f"Only {available_more} more unit(s) of {product.name} can be added (stock: {product.stock_quantity})."
        data[key] = new_qty
        if size or color:
            existing_meta = meta.get(key, {}) if isinstance(meta.get(key), dict) else {}
            if size:
                existing_meta["size"] = size
            if color:
                existing_meta["color"] = color
            meta[key] = existing_meta
            _save_session_meta_dict(request, meta)
        _save_session_cart_dict(request, data)

    return True, f"Added {quantity} × {product.name} to your cart."


def update_cart_quantity(request, product: Product, quantity: int) -> tuple[bool, str]:
    """Set exact quantity for a product in cart; removes item if quantity <= 0."""
    if quantity <= 0:
        remove_from_cart(request, product)
        return True, f"Removed {product.name} from your cart."

    if product.stock_quantity < 1:
        remove_from_cart(request, product)
        return False, f"{product.name} is now out of stock and was removed from your cart."

    if quantity > product.stock_quantity:
        return False, f"Only {product.stock_quantity} unit(s) of {product.name} are available."

    if request.user.is_authenticated:
        cart = get_or_create_user_cart(request.user)
        item = CartItem.objects.filter(cart=cart, product=product).first()
        if item:
            item.quantity = quantity
            item.save(update_fields=["quantity"])
        else:
            CartItem.objects.create(cart=cart, product=product, quantity=quantity)
    else:
        data = _get_session_cart_dict(request)
        data[str(product.pk)] = quantity
        _save_session_cart_dict(request, data)

    return True, f"Updated quantity for {product.name}."


def remove_from_cart(request, product: Product) -> None:
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if cart:
            CartItem.objects.filter(cart=cart, product=product).delete()
    else:
        data = _get_session_cart_dict(request)
        meta = _get_session_meta_dict(request)
        key = str(product.pk)
        if key in data:
            del data[key]
            _save_session_cart_dict(request, data)
        if key in meta:
            del meta[key]
            _save_session_meta_dict(request, meta)


def clear_cart(request) -> None:
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if cart:
            cart.items.all().delete()
    else:
        request.session.pop(SESSION_CART_KEY, None)
        request.session.pop(SESSION_META_KEY, None)
        request.session.modified = True


def get_cart_snapshot(request) -> dict:
    """Return structured cart items, subtotal, shipping, total, and warnings."""
    items = []
    subtotal = Decimal("0.00")
    total_count = 0
    stock_warnings = []

    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if cart:
            for item in cart.items.select_related("product", "product__category"):
                product = item.product
                if not product.is_active:
                    continue
                if product.stock_quantity < item.quantity:
                    stock_warnings.append(
                        f"Only {product.stock_quantity} unit(s) of {product.name} remain in stock."
                    )
                line_total = product.price * item.quantity
                subtotal += line_total
                total_count += item.quantity
                items.append(
                    {
                        "product": product,
                        "quantity": item.quantity,
                        "selected_size": item.selected_size,
                        "selected_color": item.selected_color,
                        "unit_price": product.price,
                        "line_total": line_total,
                    }
                )
    else:
        data = _get_session_cart_dict(request)
        meta = _get_session_meta_dict(request)
        if data:
            product_ids = []
            for k in data.keys():
                try:
                    product_ids.append(int(k))
                except (ValueError, TypeError):
                    continue
            products = {
                p.pk: p
                for p in Product.objects.filter(pk__in=product_ids, is_active=True).select_related("category")
            }
            for k, qty in data.items():
                try:
                    pid = int(k)
                    quantity = int(qty)
                except (ValueError, TypeError):
                    continue
                product = products.get(pid)
                if not product or quantity < 1:
                    continue
                if product.stock_quantity < quantity:
                    stock_warnings.append(
                        f"Only {product.stock_quantity} unit(s) of {product.name} remain in stock."
                    )
                m = meta.get(k, {}) if isinstance(meta.get(k), dict) else {}
                line_total = product.price * quantity
                subtotal += line_total
                total_count += quantity
                items.append(
                    {
                        "product": product,
                        "quantity": quantity,
                        "selected_size": m.get("size", ""),
                        "selected_color": m.get("color", ""),
                        "unit_price": product.price,
                        "line_total": line_total,
                    }
                )

    shipping = calculate_shipping(subtotal)
    total = subtotal + shipping
    threshold = Decimal(str(settings.MIZAN_FREE_SHIPPING_THRESHOLD))
    free_shipping_remaining = max(Decimal("0.00"), threshold - subtotal)

    return {
        "items": items,
        "item_count": total_count,
        "subtotal": subtotal,
        "shipping_cost": shipping,
        "total": total,
        "free_shipping_remaining": free_shipping_remaining,
        "stock_warnings": stock_warnings,
    }


def get_cart_count(request) -> int:
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if not cart:
            return 0
        return sum(
            item.quantity
            for item in cart.items.select_related("product")
            if item.product.is_active
        )
    data = _get_session_cart_dict(request)
    total = 0
    for qty in data.values():
        try:
            q = int(qty)
            if q > 0:
                total += q
        except (ValueError, TypeError):
            continue
    return total
