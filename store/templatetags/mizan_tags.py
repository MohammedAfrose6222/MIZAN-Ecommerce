"""Custom template tags and filters for MIZAN storefront."""
from decimal import Decimal, InvalidOperation

from django import template
from django.conf import settings

register = template.Library()


@register.filter(name="currency")
def currency(value) -> str:
    """Format a numeric value with Indian/standard grouping and the store symbol."""
    symbol = getattr(settings, "MIZAN_CURRENCY_SYMBOL", "₹")
    if value is None or value == "":
        return f"{symbol}0"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return f"{symbol}0"

    is_negative = amount < 0
    amount = abs(amount)

    # Show decimals only if non-zero
    if amount == amount.to_integral_value():
        int_str = str(int(amount))
        frac_str = ""
    else:
        formatted = f"{amount:.2f}"
        int_str, frac_str = formatted.split(".")
        frac_str = f".{frac_str}"

    # Indian grouping when symbol is ₹, standard 3-digit grouping otherwise
    if symbol == "₹" and len(int_str) > 3:
        last_three = int_str[-3:]
        rest = int_str[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        grouped = ",".join(groups) + "," + last_three
    else:
        grouped = f"{int(int_str):,}"

    prefix = "-" if is_negative else ""
    return f"{prefix}{symbol}{grouped}{frac_str}"


@register.simple_tag(takes_context=True)
def query_transform(context, **kwargs) -> str:
    """Update current GET query parameters while preserving existing filters."""
    request = context["request"]
    query = request.GET.copy()
    for key, value in kwargs.items():
        if value is None or value == "":
            query.pop(key, None)
        else:
            query[key] = value
    return query.urlencode()
