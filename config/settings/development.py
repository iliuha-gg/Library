"""Локальная разработка."""

from .base import DEBUG, INSTALLED_APPS, MIDDLEWARE
from .base import *  # noqa: F401,F403

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}

if DEBUG:
    INSTALLED_APPS.append("debug_toolbar")
    MIDDLEWARE.append("debug_toolbar.middleware.DebugToolbarMiddleware")


def show_toolbar(request):
    """Показывает панель сотруднику за локальным NGINX."""
    return DEBUG and request.user.is_staff and not request.path.startswith("/api/")


DEBUG_TOOLBAR_CONFIG = {
    "SHOW_COLLAPSED": True,
    "SHOW_TOOLBAR_CALLBACK": "config.settings.development.show_toolbar",
}
