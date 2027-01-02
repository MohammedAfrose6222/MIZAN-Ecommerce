"""Views for MIZAN storefront pages, search, filtering, and wishlist."""
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .context_processors import SESSION_WISHLIST_KEY
from .forms import ContactForm, NewsletterForm
from .models import Category, NewsletterSubscriber, Product, WishlistItem

SORT_OPTIONS = {
    "featured": ("-is_featured", "-is_bestseller", "-created_at"),
    "newest": ("-created_at",),
    "price_asc": ("price", "name"),
    "price_desc": ("-price", "name"),
    "rating": ("-rating", "-rating_count"),
    "name": ("name",),
}


def _apply_filters_and_sorting(request, queryset):
    """Apply optional category, price range, stock, and sorting filters."""
    selected_category = request.GET.get("category", "").strip()
    if selected_category:
        queryset = queryset.filter(category__slug=selected_category)

    min_price = request.GET.get("min_price", "").strip()
    if min_price:
        try:
            val = Decimal(min_price)
            if val >= 0:
                queryset = queryset.filter(price__gte=val)
        except InvalidOperation:
            pass

    max_price = request.GET.get("max_price", "").strip()
    if max_price:
        try:
            val = Decimal(max_price)
            if val >= 0:
                queryset = queryset.filter(price__lte=val)
        except InvalidOperation:
            pass

    if request.GET.get("in_stock") == "1":
        queryset = queryset.filter(stock_quantity__gt=0)

    sort_key = request.GET.get("sort", "featured").strip()
    order_fields = SORT_OPTIONS.get(sort_key, SORT_OPTIONS["featured"])
    if sort_key not in SORT_OPTIONS:
        sort_key = "featured"
    queryset = queryset.order_by(*order_fields)

    return queryset, {
        "selected_category": selected_category,
        "min_price": min_price,
        "max_price": max_price,
        "in_stock": request.GET.get("in_stock") == "1",
        "sort": sort_key,
    }


def home(request):
    """Clean Indian e-commerce homepage with category sections and product rows."""
    active_products = Product.objects.filter(is_active=True).select_related("category")

    categories = (
        Category.objects.annotate(
            num_products=Count("products", filter=Q(products__is_active=True))
        )
        .order_by("display_order", "name")
    )

    featured_products = active_products.filter(is_featured=True).order_by("-created_at")[:8]
    if not featured_products:
        featured_products = active_products.order_by("-created_at")[:8]

    bestsellers = active_products.filter(is_bestseller=True).order_by("-rating", "-created_at")[:8]
    if not bestsellers:
        bestsellers = active_products.order_by("-rating")[:8]

    new_arrivals = active_products.filter(is_new_arrival=True).order_by("-created_at")[:4]
    if not new_arrivals:
        new_arrivals = active_products.order_by("-created_at")[:4]

    # Category-wise product showcase sections
    showcase_slugs = [
        "mens-clothing",
        "womens-clothing",
        "mobile-phones",
        "shoes",
        "watches",
        "laptops",
    ]
    category_sections = []
    for slug in showcase_slugs:
        cat = Category.objects.filter(slug=slug).first()
        if cat:
            items = list(active_products.filter(category=cat).order_by("-is_featured", "-rating")[:4])
            if items:
                category_sections.append({"category": cat, "products": items})

    context = {
        "categories": categories,
        "total_product_count": active_products.count(),
        "featured_products": featured_products,
        "bestsellers": bestsellers,
        "new_arrivals": new_arrivals,
        "category_sections": category_sections,
        "newsletter_form": NewsletterForm(),
    }
    return render(request, "store/home.html", context)


def product_list(request):
    """All products catalog with category filter, price range, stock toggle, and sorting."""
    queryset = Product.objects.filter(is_active=True).select_related("category")
    queryset, filter_state = _apply_filters_and_sorting(request, queryset)

    paginator = Paginator(queryset, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    categories = Category.objects.annotate(
        num_products=Count("products", filter=Q(products__is_active=True))
    ).order_by("display_order", "name")

    all_products_count = Product.objects.filter(is_active=True).count()
    context = {
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "categories": categories,
        "total_results": paginator.count,
        "all_products_count": all_products_count,
        **filter_state,
    }
    return render(request, "store/product_list.html", context)


def category_detail(request, slug: str):
    """Dedicated category storefront page with sorting and price filtering."""
    category = get_object_or_404(Category, slug=slug)
    child_ids = list(category.subcategories.values_list("id", flat=True))
    category_ids = [category.id, *child_ids]

    queryset = Product.objects.filter(
        is_active=True, category_id__in=category_ids
    ).select_related("category")
    queryset, filter_state = _apply_filters_and_sorting(request, queryset)

    paginator = Paginator(queryset, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    categories = Category.objects.annotate(
        num_products=Count("products", filter=Q(products__is_active=True))
    ).order_by("display_order", "name")

    context = {
        "category": category,
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "categories": categories,
        "total_results": paginator.count,
        **filter_state,
    }
    return render(request, "store/category_detail.html", context)


def product_detail(request, slug: str):
    """Detailed product page with image gallery, variants, quantity, wishlist, and related items."""
    product = get_object_or_404(
        Product.objects.select_related("category").prefetch_related("images"),
        slug=slug,
        is_active=True,
    )
    related_products = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)
        .order_by("-is_featured", "-rating")[:4]
    )
    if len(related_products) < 4:
        existing_ids = [product.pk, *[p.pk for p in related_products]]
        extra = (
            Product.objects.filter(is_active=True)
            .exclude(pk__in=existing_ids)
            .order_by("-is_bestseller", "-rating")[: 4 - len(related_products)]
        )
        related_products = list(related_products) + list(extra)

    context = {
        "product": product,
        "gallery_images": product.gallery_images,
        "related_products": related_products,
    }
    return render(request, "store/product_detail.html", context)


def search_results(request):
    """Search products by name, category, SKU, or description."""
    query = request.GET.get("q", "").strip()
    queryset = Product.objects.filter(is_active=True).select_related("category")

    if query:
        queryset = queryset.filter(
            Q(name__icontains=query)
            | Q(short_description__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
            | Q(sku__icontains=query)
        )
    else:
        queryset = queryset.none()

    queryset, filter_state = _apply_filters_and_sorting(request, queryset)

    paginator = Paginator(queryset, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    categories = Category.objects.all().order_by("display_order", "name")
    context = {
        "query": query,
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "categories": categories,
        "total_results": paginator.count if query else 0,
        **filter_state,
    }
    return render(request, "store/search_results.html", context)


def wishlist_view(request):
    """Display products saved to the customer's wishlist (DB or guest session)."""
    if request.user.is_authenticated:
        product_ids = list(
            WishlistItem.objects.filter(user=request.user)
            .order_by("-created_at")
            .values_list("product_id", flat=True)
        )
    else:
        raw = request.session.get(SESSION_WISHLIST_KEY, [])
        product_ids = [int(x) for x in raw if str(x).isdigit()] if isinstance(raw, list) else []

    products_by_id = {
        p.pk: p
        for p in Product.objects.filter(pk__in=product_ids, is_active=True).select_related("category")
    }
    products = [products_by_id[pid] for pid in product_ids if pid in products_by_id]
    return render(request, "store/wishlist.html", {"products": products})


@require_POST
def wishlist_toggle(request, product_id: int):
    """Add or remove a product from the user's wishlist."""
    product = get_object_or_404(Product, pk=product_id, is_active=True)

    if request.user.is_authenticated:
        existing = WishlistItem.objects.filter(user=request.user, product=product).first()
        if existing:
            existing.delete()
            messages.info(request, f"Removed {product.name} from your wishlist.")
        else:
            WishlistItem.objects.create(user=request.user, product=product)
            messages.success(request, f"Saved {product.name} to your wishlist.")
    else:
        raw = request.session.get(SESSION_WISHLIST_KEY, [])
        wishlist = [int(x) for x in raw if str(x).isdigit()] if isinstance(raw, list) else []
        if product.pk in wishlist:
            wishlist.remove(product.pk)
            messages.info(request, f"Removed {product.name} from your wishlist.")
        else:
            wishlist.insert(0, product.pk)
            messages.success(request, f"Saved {product.name} to your wishlist.")
        request.session[SESSION_WISHLIST_KEY] = wishlist
        request.session.modified = True

    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or reverse("store:wishlist")
    if not next_url.startswith("/") and request.get_host() not in next_url:
        next_url = reverse("store:wishlist")
    return redirect(next_url)


@require_POST
def newsletter_subscribe(request):
    """Handle newsletter subscription form submission safely."""
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or reverse("store:home")
    email = request.POST.get("email", "").strip().lower()
    if email and NewsletterSubscriber.objects.filter(email=email).exists():
        messages.info(request, "This email is already subscribed to MIZAN updates.")
        return redirect(next_url)

    form = NewsletterForm(request.POST)
    if form.is_valid():
        form.save()
        messages.success(request, "Subscribed successfully to MIZAN product updates and offers.")
    else:
        messages.error(request, "Please enter a valid email address to subscribe.")
    return redirect(next_url)


def about(request):
    return render(request, "store/about.html")


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Thank you for contacting MIZAN. Our support team will get back to you within 24 hours.",
            )
            return redirect("store:contact")
        messages.error(request, "Please correct the highlighted fields and try again.")
    else:
        initial = {}
        if request.user.is_authenticated:
            initial["name"] = request.user.get_full_name() or request.user.username
            initial["email"] = request.user.email
        form = ContactForm(initial=initial)

    return render(request, "store/contact.html", {"form": form})


def privacy_policy(request):
    return render(request, "store/privacy.html")


def terms_conditions(request):
    return render(request, "store/terms.html")


def custom_404(request, exception):
    return render(request, "404.html", status=404)


def custom_500(request):
    return render(request, "500.html", status=500)
