"""Фоновые задачи магазина."""

import logging
from datetime import timedelta
from smtplib import SMTPException

import stripe
from celery import shared_task
from django.conf import settings
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from .models import Order, OrderItem

logger = logging.getLogger(__name__)


@shared_task(
    autoretry_for=(SMTPException, OSError),
    retry_backoff=True,
    max_retries=0 if settings.FREE_DEMO else 3,
)
def send_order_confirmation(order_id, language):
    """Отправляет одно подтверждение после создания заказа."""
    with transaction.atomic(), translation.override(language):
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.confirmation_sent:
            return
        sent = send_mail(
            subject=_("Order #%(number)s confirmation") % {"number": order.pk},
            message=_(
                "Hello, %(name)s! Your order #%(number)s has been created. Total: £%(total)s"
            )
            % {
                "name": order.first_name,
                "number": order.pk,
                "total": order.get_total_cost(),
            },
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.email],
        )
        if not sent:
            raise SMTPException("Delivery failed")
        order.confirmation_sent = True
        order.save(update_fields=["confirmation_sent"])


@shared_task
def sales_report():
    """Сохраняет сводку оплаченных заказов за вчера в Redis."""
    day = timezone.localdate() - timedelta(days=1)
    items = OrderItem.objects.filter(order__paid=True, order__created_at__date=day)
    report = items.aggregate(
        books=Sum("quantity", default=0),
        revenue=Sum(F("quantity") * F("price"), default=0),
    )
    cache.set(f"sales:{day}", report, 7 * 86400)
    logger.info("Sales %s: %s", day, report)
    return report


@shared_task
def clear_sessions():
    """Удаляет только просроченные сессии Django."""
    SessionStore.clear_expired()


@shared_task(
    autoretry_for=(stripe.APIConnectionError, stripe.RateLimitError),
    retry_backoff=True,
    max_retries=3,
)
def check_reservations(after=None):
    """Проверяет просроченные попытки при пропущенном webhook."""
    from .services import process_session, release_stock, stripe_sessions

    cutoff = timezone.now() - timedelta(hours=1, minutes=1)
    pending = Order.objects.filter(
        stock_reserved=True, paid=False, payment_started__lt=cutoff
    )
    if after is not None:
        # В демо за один запрос проверяем один резерв по кругу.
        order = pending.filter(pk__gt=after).first() or pending.first()
        if not order:
            return
        cache.set("demo:last-order", order.pk, 3600)
        pending = [order]
    for order in pending:
        if order.stripe_session_id:
            try:
                session = stripe_sessions().retrieve(order.stripe_session_id)
            except stripe.InvalidRequestError:
                logger.warning("Unknown Stripe session for order %s", order.pk)
                continue
            process_session(session)
        else:
            with transaction.atomic():
                current = (
                    Order.objects.select_for_update()
                    .filter(
                        pk=order.pk,
                        stripe_session_id=None,
                        paid=False,
                        stock_reserved=True,
                        payment_started__lt=cutoff,
                    )
                    .first()
                )
                if current:
                    release_stock(current)
