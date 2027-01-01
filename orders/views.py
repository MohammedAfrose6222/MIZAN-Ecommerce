"""Views for shopping cart, transactional checkout, and order history."""
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Address
from store.models import Product

from .cart import (
    add_to_cart,
    calculate_shipping,
    clear_cart,
    get_cart_snapshot,
    remove_from_cart,
    update_cart_quantity,
)
from .forms import CheckoutForm
from .models import Order, OrderItem


def cart_detail(request):
    """Display the customer's shopping cart with live subtotal and stock checks."""
    cart_data = get_cart_snapshot(request)
    return render(request, "orders/cart.html", {"cart": cart_data})


@require_POST
def cart_add(request, product_id: int):
    """Add a product to the cart with integer quantity and stock validation."""
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    raw_qty = request.POST.get("quantity", "1")
    try:
        quantity = int(raw_qty)
    except (ValueError, TypeError):
        messages.error(request, "Invalid quantity specified.")
        return redirect(request.POST.get("next") or product.get_absolute_url())

    selected_size = request.POST.get("size", "").strip()
    selected_color = request.POST.get("color", "").strip()
    ok, msg = add_to_cart(
        request,
        product,
        quantity,
        selected_size=selected_size,
        selected_color=selected_color,
    )
    if ok:
        messages.success(request, msg)
    else:
        messages.error(request, msg)

    next_url = request.POST.get("next")
    if next_url == "checkout":
        return redirect("orders:checkout")
    if next_url == "cart":
        return redirect("orders:cart_detail")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(request.META.get("HTTP_REFERER") or reverse("orders:cart_detail"))


@require_POST
def cart_update(request, product_id: int):
    """Update exact quantity or increment/decrement an item inside the cart."""
    product = get_object_or_404(Product, pk=product_id)
    action = request.POST.get("action", "").strip()
    snapshot = get_cart_snapshot(request)
    current_qty = 0
    for item in snapshot["items"]:
        if item["product"].pk == product.pk:
            current_qty = item["quantity"]
            break

    if action == "increment":
        new_qty = current_qty + 1
    elif action == "decrement":
        new_qty = current_qty - 1
    else:
        raw_qty = request.POST.get("quantity", "")
        try:
            new_qty = int(raw_qty)
        except (ValueError, TypeError):
            messages.error(request, "Please enter a valid numeric quantity.")
            return redirect("orders:cart_detail")

    ok, msg = update_cart_quantity(request, product, new_qty)
    if ok:
        messages.success(request, msg)
    else:
        messages.error(request, msg)
    return redirect("orders:cart_detail")


@require_POST
def cart_remove(request, product_id: int):
    """Remove an item from the cart."""
    product = get_object_or_404(Product, pk=product_id)
    remove_from_cart(request, product)
    messages.info(request, f"Removed {product.name} from your bag.")
    return redirect("orders:cart_detail")


@login_required
def checkout_view(request):
    """Transaction-safe checkout creating an Order, OrderItems, and decrementing stock."""
    cart_data = get_cart_snapshot(request)
    if not cart_data["items"]:
        messages.warning(request, "Your bag is empty. Add curated pieces before checking out.")
        return redirect("store:product_list")

    saved_addresses = request.user.addresses.all()
    default_address = saved_addresses.filter(is_default=True).first() or saved_addresses.first()

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            try:
                with transaction.atomic():
                    product_ids = [item["product"].pk for item in cart_data["items"]]
                    locked_products = {
                        p.pk: p
                        for p in Product.objects.select_for_update().filter(
                            pk__in=product_ids, is_active=True
                        )
                    }

                    verified_items = []
                    subtotal = Decimal("0.00")

                    for item in cart_data["items"]:
                        product = locked_products.get(item["product"].pk)
                        qty = item["quantity"]
                        if not product:
                            raise ValueError(f"{item['product'].name} is no longer available.")
                        if qty < 1:
                            raise ValueError("Invalid item quantity detected.")
                        if product.stock_quantity < qty:
                            raise ValueError(
                                f"Insufficient stock for {product.name}. Only {product.stock_quantity} left."
                            )
                        line_total = product.price * qty
                        subtotal += line_total
                        verified_items.append(
                            (
                                product,
                                qty,
                                product.price,
                                line_total,
                                item.get("selected_size", ""),
                                item.get("selected_color", ""),
                            )
                        )

                    shipping_cost = calculate_shipping(subtotal)
                    total_amount = subtotal + shipping_cost
                    if total_amount <= Decimal("0.00"):
                        raise ValueError("Order total must be greater than zero.")

                    order = Order.objects.create(
                        user=request.user,
                        status=Order.STATUS_PENDING,
                        payment_method=cd["payment_method"],
                        payment_status="Pending",
                        full_name=cd["full_name"].strip(),
                        phone_number=cd["phone_number"].strip(),
                        email=cd["email"].strip().lower(),
                        address_line1=cd["address_line1"].strip(),
                        address_line2=cd.get("address_line2", "").strip(),
                        city=cd["city"].strip(),
                        state=cd["state"].strip(),
                        postal_code=cd["postal_code"].strip(),
                        notes=cd.get("notes", "").strip(),
                        subtotal=subtotal,
                        shipping_cost=shipping_cost,
                        total_amount=total_amount,
                    )

                    for product, qty, unit_price, line_total, sel_size, sel_color in verified_items:
                        OrderItem.objects.create(
                            order=order,
                            product=product,
                            product_name=product.name,
                            product_sku=product.sku,
                            product_image=product.display_image_url,
                            unit_price=unit_price,
                            quantity=qty,
                            selected_size=sel_size,
                            selected_color=sel_color,
                            line_total=line_total,
                        )
                        product.stock_quantity -= qty
                        product.save(update_fields=["stock_quantity"])

                    if cd.get("save_address"):
                        Address.objects.create(
                            user=request.user,
                            label="Home",
                            full_name=cd["full_name"].strip(),
                            phone_number=cd["phone_number"].strip(),
                            address_line1=cd["address_line1"].strip(),
                            address_line2=cd.get("address_line2", "").strip(),
                            city=cd["city"].strip(),
                            state=cd["state"].strip(),
                            postal_code=cd["postal_code"].strip(),
                            is_default=not request.user.addresses.exists(),
                        )

                    clear_cart(request)

                messages.success(
                    request,
                    f"Order {order.order_number} confirmed with Cash on Delivery. Thank you for shopping with MIZAN.",
                )
                return redirect("orders:order_confirmation", order_number=order.order_number)
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("orders:cart_detail")
        else:
            messages.error(request, "Please correct the highlighted fields to complete your order.")
    else:
        profile = getattr(request.user, "profile", None)
        initial = {
            "full_name": request.user.get_full_name() or request.user.username,
            "email": request.user.email,
            "phone_number": profile.phone_number if profile else "",
            "payment_method": "COD",
        }
        if default_address:
            initial.update(
                {
                    "full_name": default_address.full_name,
                    "phone_number": default_address.phone_number,
                    "address_line1": default_address.address_line1,
                    "address_line2": default_address.address_line2,
                    "city": default_address.city,
                    "state": default_address.state,
                    "postal_code": default_address.postal_code,
                }
            )
        form = CheckoutForm(initial=initial)

    return render(
        request,
        "orders/checkout.html",
        {
            "form": form,
            "cart": cart_data,
            "saved_addresses": saved_addresses,
        },
    )


@login_required
def order_confirmation(request, order_number: str):
    """Order confirmation page accessible only to the owning customer."""
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "items__product"),
        order_number=order_number,
        user=request.user,
    )
    return render(request, "orders/order_confirmation.html", {"order": order})


@login_required
def order_list(request):
    """Customer's personal order history."""
    orders = (
        Order.objects.filter(user=request.user)
        .prefetch_related("items")
        .order_by("-created_at")
    )
    return render(request, "orders/order_list.html", {"orders": orders})


@login_required
def order_detail(request, order_number: str):
    """Detailed view of a single customer order."""
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "items__product"),
        order_number=order_number,
        user=request.user,
    )
    return render(request, "orders/order_detail.html", {"order": order})
