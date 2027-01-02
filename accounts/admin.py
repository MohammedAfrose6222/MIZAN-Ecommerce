"""Admin configuration for customer accounts and addresses."""
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Address, CustomerProfile

User = get_user_model()


class CustomerProfileInline(admin.StackedInline):
    model = CustomerProfile
    can_delete = False
    verbose_name_plural = "Profile Details"


class AddressInline(admin.TabularInline):
    model = Address
    extra = 0
    fields = ("label", "full_name", "phone_number", "city", "state", "postal_code", "is_default")


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class CustomerUserAdmin(BaseUserAdmin):
    inlines = (CustomerProfileInline, AddressInline)
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "get_phone",
        "is_staff",
        "date_joined",
    )
    list_filter = ("is_staff", "is_superuser", "is_active", "date_joined")
    search_fields = ("username", "email", "first_name", "last_name", "profile__phone_number")

    @admin.display(description="Phone")
    def get_phone(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.phone_number if profile and profile.phone_number else "—"


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone_number", "date_of_birth", "created_at")
    search_fields = ("user__username", "user__email", "user__first_name", "phone_number")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("user", "label", "full_name", "phone_number", "city", "state", "postal_code", "is_default")
    list_filter = ("label", "state", "is_default")
    search_fields = ("user__username", "full_name", "phone_number", "city", "state", "postal_code")
