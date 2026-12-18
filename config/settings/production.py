"""Настройки HTTPS за доверенным обратным прокси."""

import os

import sentry_sdk

from .base import MIDDLEWARE
from .base import *  # noqa: F401,F403

DEBUG = False
FREE_DEMO = os.getenv("FREE_DEMO") == "true"
if FREE_DEMO:
    CELERY_TASK_ALWAYS_EAGER = True
    MIDDLEWARE = [*MIDDLEWARE, "orders.middleware.DemoMaintenanceMiddleware"]

hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
ALLOWED_HOSTS = [
    name.strip()
    for name in os.getenv("DJANGO_ALLOWED_HOSTS", hostname).split(",")
    if name.strip()
]
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ValueError("Set DJANGO_ALLOWED_HOSTS to the public hostname.")
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS", f"https://{hostname}" if hostname else ""
    ).split(",")
    if origin.strip()
]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^(health|live)/$"]
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}

if os.getenv("SENTRY_DSN"):
    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], send_default_pii=False)

ORDER_EMAIL_ENABLED = not FREE_DEMO or all(
    os.getenv(key)
    for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "DEFAULT_FROM_EMAIL")
)
if ORDER_EMAIL_ENABLED:
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": os.environ["SMTP_HOST"],
                "port": int(os.getenv("SMTP_PORT", "587")),
                "username": os.environ["SMTP_USER"],
                "password": os.environ["SMTP_PASSWORD"],
                "use_tls": True,
                "timeout": 5 if FREE_DEMO else 10,
            },
        }
    }
else:
    ACCOUNT_ADAPTER = "accounts.adapter.DemoAccountAdapter"
