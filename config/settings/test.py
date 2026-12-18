"""Тесты с отдельной базой PostgreSQL и локальной почтой."""

from uuid import uuid4

from .base import CACHES
from .base import *  # noqa: F401,F403

DEBUG = False
CACHES["default"]["KEY_PREFIX"] = f"library-tests-{uuid4().hex}"
STRIPE_SECRET_KEY = "sk_test_mock"
STRIPE_WEBHOOK_SECRET = "whsec_mock"
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
