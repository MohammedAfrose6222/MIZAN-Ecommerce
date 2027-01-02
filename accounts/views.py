"""Authentication, profile, and address management views."""
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import AddressForm, CustomerLoginForm, CustomerRegistrationForm, UserProfileForm
from .models import Address, CustomerProfile


def register_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")

    if request.method == "POST":
        form = CustomerRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome to MIZAN, {user.first_name or user.username}! Your account has been created.",
            )
            next_url = request.POST.get("next", "")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect("store:home")
        messages.error(request, "Please review the highlighted fields and try again.")
    else:
        form = CustomerRegistrationForm()

    return render(request, "accounts/register.html", {"form": form, "next": request.GET.get("next", "")})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")

    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        form = CustomerLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}.")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect("store:home")
        messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = CustomerLoginForm(request)

    return render(request, "accounts/login.html", {"form": form, "next": next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out safely.")
    return redirect("store:home")


@login_required
def profile_view(request):
    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = UserProfileForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
        messages.error(request, "Please fix the errors in your profile form.")
    else:
        form = UserProfileForm(instance=profile, user=request.user)

    addresses = request.user.addresses.all()
    recent_orders = request.user.orders.prefetch_related("items")[:5]
    context = {
        "form": form,
        "profile": profile,
        "addresses": addresses,
        "recent_orders": recent_orders,
        "order_count": request.user.orders.count(),
    }
    return render(request, "accounts/profile.html", context)


@login_required
def address_add(request):
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            if not request.user.addresses.exists():
                address.is_default = True
            address.save()
            messages.success(request, "New shipping address saved.")
            return redirect("accounts:profile")
    else:
        profile = getattr(request.user, "profile", None)
        form = AddressForm(
            initial={
                "full_name": request.user.get_full_name() or request.user.username,
                "phone_number": profile.phone_number if profile else "",
            }
        )
    return render(
        request,
        "accounts/address_form.html",
        {"form": form, "title": "Add New Address", "submit_label": "Save Address"},
    )


@login_required
def address_edit(request, pk: int):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == "POST":
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, "Shipping address updated.")
            return redirect("accounts:profile")
    else:
        form = AddressForm(instance=address)
    return render(
        request,
        "accounts/address_form.html",
        {"form": form, "title": "Edit Address", "submit_label": "Update Address"},
    )


@login_required
@require_POST
def address_delete(request, pk: int):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    was_default = address.is_default
    address.delete()
    if was_default:
        replacement = request.user.addresses.first()
        if replacement:
            replacement.is_default = True
            replacement.save(update_fields=["is_default"])
    messages.info(request, "Address removed from your account.")
    return redirect("accounts:profile")


@login_required
@require_POST
def address_set_default(request, pk: int):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.is_default = True
    address.save()
    messages.success(request, f"{address.label} address set as default.")
    return redirect("accounts:profile")
