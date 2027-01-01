"""URL routes for cart, checkout, and customer orders."""
from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:product_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("orders/", views.order_list, name="order_list"),
    path("orders/<str:order_number>/confirmation/", views.order_confirmation, name="order_confirmation"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
]
