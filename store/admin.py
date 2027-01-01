"""Admin configuration for MIZAN catalog models, images, and wishlist."""
from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Category,
    ContactMessage,
    NewsletterSubscriber,
    Product,
    ProductImage,
    WishlistItem,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = (
        "thumbnail",
        "name",
        "slug",
        "parent",
        "product_count",
        "is_featured",
        "display_order",
    )
    list_display_links = ("thumbnail", "name")
    list_editable = ("is_featured", "display_order")
    list_filter = ("is_featured", "parent")
    search_fields = ("name", "description", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "name")

    @admin.display(description="Image")
    def thumbnail(self, obj):
        return format_html(
            '<img src="{}" alt="{}" style="width:44px;height:44px;object-fit:cover;border-radius:4px;border:1px solid #e5e5e5;" />',
            obj.display_image_url,
            obj.name,
        )

    @admin.display(description="Active Products")
    def product_count(self, obj):
        return obj.active_product_count


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("image", "image_static_path", "alt_text", "display_order", "preview")
    readonly_fields = ("preview",)

    @admin.display(description="Preview")
    def preview(self, obj):
        if obj.pk:
            return format_html(
                '<img src="{}" alt="{}" style="width:48px;height:48px;object-fit:cover;border-radius:4px;border:1px solid #e5e5e5;" />',
                obj.display_image_url,
                obj.alt_text or obj.product.name,
            )
        return "—"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    inlines = (ProductImageInline,)
    list_display = (
        "thumbnail",
        "name",
        "sku",
        "category",
        "price",
        "compare_at_price",
        "rating",
        "stock_quantity",
        "stock_status",
        "is_featured",
        "is_bestseller",
        "is_new_arrival",
        "is_active",
    )
    list_display_links = ("thumbnail", "name")
    list_editable = (
        "price",
        "stock_quantity",
        "is_featured",
        "is_bestseller",
        "is_new_arrival",
        "is_active",
    )
    list_filter = (
        "category",
        "is_active",
        "is_featured",
        "is_bestseller",
        "is_new_arrival",
        "created_at",
    )
    search_fields = ("name", "sku", "short_description", "description", "category__name")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("preview_image", "created_at", "updated_at")
    list_per_page = 25

    fieldsets = (
        (
            "Product Information",
            {
                "fields": (
                    "name",
                    "slug",
                    "sku",
                    "category",
                    "short_description",
                    "description",
                    "highlights",
                )
            },
        ),
        (
            "Pricing, Rating & Inventory",
            {
                "fields": (
                    "price",
                    "compare_at_price",
                    "rating",
                    "rating_count",
                    "stock_quantity",
                )
            },
        ),
        (
            "Variants (Optional)",
            {"fields": ("available_sizes", "available_colors")},
        ),
        (
            "Primary Image",
            {"fields": ("image", "image_static_path", "preview_image")},
        ),
        (
            "Visibility & Labels",
            {
                "fields": (
                    "is_active",
                    "is_featured",
                    "is_bestseller",
                    "is_new_arrival",
                )
            },
        ),
        (
            "Timestamps",
            {"fields": ("created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )

    @admin.display(description="Image")
    def thumbnail(self, obj):
        return format_html(
            '<img src="{}" alt="{}" style="width:48px;height:48px;object-fit:cover;border-radius:4px;border:1px solid #e5e5e5;" />',
            obj.display_image_url,
            obj.name,
        )

    @admin.display(description="Preview")
    def preview_image(self, obj):
        return format_html(
            '<img src="{}" alt="{}" style="max-width:220px;border-radius:6px;border:1px solid #e5e5e5;" />',
            obj.display_image_url,
            obj.name,
        )

    @admin.display(description="Status")
    def stock_status(self, obj):
        if obj.stock_quantity == 0:
            return format_html('<span style="color:#b91c1c;font-weight:600;">Out of Stock</span>')
        if obj.stock_quantity <= 5:
            return format_html(
                '<span style="color:#b45309;font-weight:600;">Low ({})</span>',
                obj.stock_quantity,
            )
        return format_html('<span style="color:#15803d;font-weight:600;">In Stock</span>')


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "alt_text", "display_order", "image_static_path")
    list_filter = ("product__category",)
    search_fields = ("product__name", "alt_text")


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__username", "product__name")
    readonly_fields = ("created_at",)


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "is_active", "subscribed_at")
    list_filter = ("is_active", "subscribed_at")
    search_fields = ("email",)
    readonly_fields = ("subscribed_at",)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "is_resolved", "created_at")
    list_editable = ("is_resolved",)
    list_filter = ("is_resolved", "created_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("created_at",)
