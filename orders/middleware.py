"""Обслуживание демонстрационного магазина без фоновых процессов."""

import logging

import stripe
from django.core.cache import cache
from django.utils import timezone

from .tasks import check_reservations, clear_sessions, sales_report

logger = logging.getLogger(__name__)


class DemoMaintenanceMiddleware:
    """Проверяет резервы при посещении магазина, в том числе после сна."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "GET" and request.path not in ("/live/", "/health/"):
            self.run_tasks()
        return self.get_response(request)

    def run_tasks(self):
        """Ограничивает частоту проверок для всех посетителей."""
        if not cache.add("demo:maintenance", True, 60):
            return
        if cache.add(f"demo:daily:{timezone.localdate()}", True, 86400):
            clear_sessions()
            sales_report()
        try:
            check_reservations(after=cache.get("demo:last-order", 0))
        except (stripe.StripeError, ValueError):
            logger.warning("Не удалось сверить резерв со Stripe.")
