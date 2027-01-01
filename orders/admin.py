"""Admin configuration for carts and customer orders."""
from django.contrib import admin
from django.utils.html import format_html

from .models import Cart, CartItem, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product",
        "product_name",
        "product_sku",
        "unit_price",
        "quantity",
        "line_total",
    )
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "user",
        "full_name",
        "phone_number",
        "city",
        "total_amount",
        "payment_method",
        "payment_status",
        "status",
        "created_at",
    )
    list_editable = ("status", "payment_status")
    list_filter = ("status", "payment_status", "payment_method", "state", "created_at")
    search_fields = (
        "order_number",
        "user__username",
        "full_name",
        "email",
        "phone_number",
        "city",
        "postal_code",
    )
    readonly_fields = (
        "order_number",
        "user",
        "subtotal",
        "shipping_cost",
        "total_amount",
        "created_at",
        "updated_at",
        "status_badge",
    )
    inlines = (OrderItemInline,)
    actions = [
        "mark_confirmed",
        "mark_processing",
        "mark_shipped",
        "mark_delivered",
        "mark_cancelled",
    ]

    fieldsets = (
        (
            "Order Overview",
            {
                "fields": (
                    "order_number",
                    "user",
                    "status",
                    "status_badge",
                    "payment_method",
                    "payment_status",
                )
            },
        ),
        (
            "Customer & Shipping Details",
            {
                "fields": (
                    "full_name",
                    "phone_number",
                    "email",
                    "address_line1",
                    "address_line2",
                    "city",
                    "state",
                    "postal_code",
                    "notes",
                )
            },
        ),
        (
            "Financial Summary",
            {"fields": ("subtotal", "shipping_cost", "total_amount")},
        ),
        (
            "Timestamps",
            {"fields": ("created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )

    @admin.display(description="Current Status")
    def status_badge(self, obj):
        colors = {
            "Pending": "#d4af62",
            "Confirmed": "#3498db",
            "Processing": "#9b59b6",
            "Shipped": "#1abc9c",
            "Delivered": "#27ae60",
            "Cancelled": "#c0392b",
        }
        color = colors.get(obj.status, "#d4af62")
        return format_html(
            '<span style="display:inline-block;padding:3px 10px;border-radius:12px;background:{};color:#fff;font-weight:600;font-size:11px;">{}</span>',
            color,
            obj.status,
        )

    @admin.action(description="Mark selected orders as Confirmed")
    def mark_confirmed(self, request, queryset):
        queryset.update(status=Order.STATUS_CONFIRMED)

    @admin.action(description="Mark selected orders as Processing")
    def mark_processing(self, request, queryset):
        queryset.update(status=Order.STATUS_PROCESSING)

    @admin.action(description="Mark selected orders as Shipped")
    def mark_shipped(self, request, queryset):
        queryset.update(status=Order.STATUS_SHIPPED)

    @admin.action(description="Mark selected orders as Delivered")
    def mark_delivered(self, request, queryset):
        queryset.update(status=Order.STATUS_DELIVERED, payment_status="Paid")

    @admin.action(description="Mark selected orders as Cancelled")
    def mark_cancelled(self, request, queryset):
        queryset.update(status=Order.STATUS_CANCELLED, payment_status="Cancelled")


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product_name", "product_sku", "unit_price", "quantity", "line_total")
    search_fields = ("order__order_number", "product_name", "product_sku")
    readonly_fields = ("order", "product", "product_name", "product_sku", "unit_price", "quantity", "line_total")


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("user", "item_count", "updated_at")
    search_fields = ("user__username", "user__email")
    inlines = (CartItemInline,)

    @admin.display(description="Items")
    def item_count(self, obj):
        return obj.total_items
