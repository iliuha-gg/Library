"""Главные URL-маршруты проекта."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from .views import health, live

urlpatterns = [
    path("live/", live, name="live"),
    path("health/", health, name="health"),
    path("api/", include("config.api")),
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
    path("", include("books.urls")),
    path("accounts/", include("allauth.urls")),
    path("", include("orders.urls")),
]

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()

handler404 = "books.views.custom_page_not_found_view"
handler500 = "books.views.custom_server_error_view"
