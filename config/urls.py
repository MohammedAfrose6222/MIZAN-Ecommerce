"""Root URL configuration for MIZAN E-Commerce."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "MIZAN Admin Panel"
admin.site.site_title = "MIZAN Admin"
admin.site.index_title = "Store Management Dashboard"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls", namespace="accounts")),
    path("", include("orders.urls", namespace="orders")),
    path("", include("store.urls", namespace="store")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "store.views.custom_404"
handler500 = "store.views.custom_500"
