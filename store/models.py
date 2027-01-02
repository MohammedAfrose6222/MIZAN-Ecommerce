"""Models for the MIZAN product catalog, gallery images, wishlist, newsletter, and contact."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.templatetags.static import static
from django.urls import reverse
from django.utils.text import slugify


def resolve_image_url(image_field, image_static_path: str) -> str:
    """Resolve a persistent image URL for local dev and Render production.

    Priority:
    1. External HTTPS/HTTP URL stored in image_static_path.
    2. Uploaded MEDIA file (only when DEBUG=True and the file exists on disk,
       because Render Free does not persist or serve local MEDIA_ROOT).
    3. Local static/ image served reliably by WhiteNoise (with safe fallback).
    """
    static_path = (image_static_path or "").strip().replace("\\", "/")

    # External stable URL in image_static_path
    if static_path.startswith(("http://", "https://")):
        return static_path

    # Uploaded media file (local dev or when explicitly served)
    if image_field and getattr(settings, "DEBUG", False):
        try:
            if image_field.storage.exists(image_field.name):
                return image_field.url
        except (ValueError, OSError):
            pass

    # Local static/ asset served by WhiteNoise (persists across Render deploys)
    if static_path:
        if static_path.startswith("/"):
            return static_path
        try:
            return static(static_path)
        except ValueError:
            pass

    return static("images/placeholder.svg")


class Category(models.Model):
    """Product category supporting optional parent-child hierarchy."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subcategories",
        help_text="Optional parent category for hierarchical grouping.",
    )
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="categories/", blank=True, null=True)
    image_static_path = models.CharField(
        max_length=255,
        blank=True,
        help_text="Fallback path inside static/ (e.g. images/products/watches-1.jpg).",
    )
    is_featured = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["is_featured", "display_order"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("store:category_detail", kwargs={"slug": self.slug})

    @property
    def display_image_url(self) -> str:
        return resolve_image_url(self.image, self.image_static_path)

    @property
    def active_product_count(self) -> int:
        return self.products.filter(is_active=True).count()

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    """Store product with inventory tracking, pricing, variants, and ratings."""

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    sku = models.CharField(max_length=60, unique=True)
    short_description = models.CharField(max_length=280, blank=True)
    description = models.TextField()
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    compare_at_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Original MRP price used to calculate discount percentage.",
    )
    rating = models.DecimalField(
        max_digits=2,
        decimal_places=1,
        default=Decimal("4.2"),
        validators=[MinValueValidator(Decimal("0.0")), MaxValueValidator(Decimal("5.0"))],
    )
    rating_count = models.PositiveIntegerField(default=0)
    available_sizes = models.CharField(
        max_length=200,
        blank=True,
        help_text="Comma-separated sizes (e.g. S, M, L, XL or UK 7, UK 8, UK 9).",
    )
    available_colors = models.CharField(
        max_length=200,
        blank=True,
        help_text="Comma-separated colours (e.g. Black, Navy Blue, Maroon).",
    )
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    image_static_path = models.CharField(
        max_length=255,
        blank=True,
        help_text="Local static image path inside static/ (used for seeded catalog items).",
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    is_bestseller = models.BooleanField(default=False)
    is_new_arrival = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    highlights = models.TextField(
        blank=True,
        help_text="One specification bullet per line, displayed on the product detail page.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="product_price_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["is_featured", "is_active"]),
            models.Index(fields=["is_bestseller", "is_active"]),
            models.Index(fields=["price"]),
            models.Index(fields=["-created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Product.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("store:product_detail", kwargs={"slug": self.slug})

    @property
    def display_image_url(self) -> str:
        return resolve_image_url(self.image, self.image_static_path)

    @property
    def gallery_images(self) -> list[dict]:
        """Return primary image plus additional ProductImage records for the gallery."""
        imgs = [{"url": self.display_image_url, "alt": self.name}]
        seen = {self.display_image_url}
        for extra in self.images.all():
            url = extra.display_image_url
            if url not in seen:
                imgs.append({"url": url, "alt": extra.alt_text or self.name})
                seen.add(url)
        return imgs

    @property
    def in_stock(self) -> bool:
        return self.stock_quantity > 0

    @property
    def is_low_stock(self) -> bool:
        return 0 < self.stock_quantity <= 5

    @property
    def discount_percent(self) -> int:
        if self.compare_at_price and self.compare_at_price > self.price:
            pct = ((self.compare_at_price - self.price) / self.compare_at_price) * 100
            return int(round(pct))
        return 0

    @property
    def size_list(self) -> list[str]:
        return [s.strip() for s in self.available_sizes.split(",") if s.strip()]

    @property
    def color_list(self) -> list[str]:
        return [c.strip() for c in self.available_colors.split(",") if c.strip()]

    @property
    def highlight_list(self) -> list[str]:
        return [line.strip() for line in self.highlights.splitlines() if line.strip()]

    def __str__(self) -> str:
        return f"{self.name} ({self.sku})"


class ProductImage(models.Model):
    """Additional photographs for a product's detail-page gallery."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/gallery/", blank=True, null=True)
    image_static_path = models.CharField(max_length=255, blank=True)
    alt_text = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]
        verbose_name = "Product Image"
        verbose_name_plural = "Product Images"

    @property
    def display_image_url(self) -> str:
        return resolve_image_url(self.image, self.image_static_path)

    def __str__(self) -> str:
        return f"{self.product.name} — Image {self.display_order + 1}"


class WishlistItem(models.Model):
    """Saved wishlist item for an authenticated customer."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wishlist_items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="wishlisted_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="unique_user_wishlist_product",
            ),
        ]
        verbose_name = "Wishlist Item"
        verbose_name_plural = "Wishlist Items"

    def __str__(self) -> str:
        return f"{self.user.username} — {self.product.name}"


class NewsletterSubscriber(models.Model):
    """Stores email subscriptions from the storefront newsletter form."""

    email = models.EmailField(unique=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-subscribed_at"]
        verbose_name = "Newsletter Subscriber"
        verbose_name_plural = "Newsletter Subscribers"

    def __str__(self) -> str:
        return self.email


class ContactMessage(models.Model):
    """Stores customer inquiries submitted through the Contact Us page."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Contact Message"
        verbose_name_plural = "Contact Messages"

    def __str__(self) -> str:
        return f"{self.subject} — {self.name}"
