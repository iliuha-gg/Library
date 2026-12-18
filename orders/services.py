"""Оформление заказа и оплата через Stripe Sandbox."""

from datetime import timedelta

import stripe
from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _, get_language

from books.models import Book

from .models import Order, OrderItem
from .tasks import send_order_confirmation


class CheckoutError(ValueError):
    """Ошибка заказа, которую можно показать покупателю."""


def change_stock(quantities, reserve=True):
    """Блокирует книги в одном порядке внутри транзакции заказа."""
    books = list(
        Book.objects.select_for_update().filter(pk__in=quantities).order_by("pk")
    )
    if not quantities or len(books) != len(quantities):
        raise CheckoutError(_("Some books are unavailable."))

    for book in books:
        quantity = quantities[book.pk]
        if reserve and (quantity < 1 or book.stock < quantity or book.price <= 0):
            raise CheckoutError(_("%(title)s is unavailable.") % {"title": book.title})
        book.stock += -quantity if reserve else quantity
        book.save(update_fields=["stock"])
    return books


@transaction.atomic
def create_order(request, cart, data):
    """Проверяет остатки и сохраняет цены на момент заказа."""
    quantities = {int(pk): count for pk, count in cart.cart.items()}
    books = change_stock(quantities)
    user = request.user if request.user.is_authenticated else None
    order = Order.objects.create(
        user=user, stock_reserved=True, payment_started=timezone.now(), **data
    )
    OrderItem.objects.bulk_create(
        [
            OrderItem(
                order=order, book=book, price=book.price, quantity=quantities[book.pk]
            )
            for book in books
        ]
    )

    if user is None:

        def remember_order():
            request.session["guest_orders"] = [
                *request.session.get("guest_orders", []),
                order.pk,
            ]

        transaction.on_commit(remember_order)
    transaction.on_commit(cart.clear)
    language = get_language()
    transaction.on_commit(
        lambda: send_order_confirmation.delay(order.pk, language), robust=True
    )
    return order


def owned_orders(request):
    """Возвращает заказы владельца или текущей гостевой сессии."""
    if request.user.is_authenticated:
        return Order.objects.filter(user=request.user)
    return Order.objects.filter(
        user=None, pk__in=request.session.get("guest_orders", [])
    )


def order_quantities(order):
    """Собирает позиции старых и новых заказов по книгам."""
    quantities = {}
    for item in order.items.all():
        quantities[item.book_id] = quantities.get(item.book_id, 0) + item.quantity
    return quantities


def release_stock(order):
    """Снимает резерв у заблокированного неоплаченного заказа."""
    if order.paid:
        return
    if order.stock_reserved:
        change_stock(order_quantities(order), reserve=False)
    order.stock_reserved = False
    order.payment_started = None
    order.stripe_session_id = None
    order.save(update_fields=["stock_reserved", "payment_started", "stripe_session_id"])


def stripe_sessions():
    """Разрешает только тестовый ключ Stripe."""
    if not settings.STRIPE_SECRET_KEY.startswith("sk_test_") or (
        settings.FREE_DEMO and not settings.STRIPE_WEBHOOK_SECRET
    ):
        raise CheckoutError(_("Payment is temporarily unavailable."))
    client = stripe.StripeClient(
        settings.STRIPE_SECRET_KEY,
        http_client=stripe.RequestsClient(timeout=5),
        max_network_retries=0 if settings.FREE_DEMO else 2,
    )
    return client.v1.checkout.sessions


def create_checkout_session(order, request):
    """Создаёт одну сессию на попытку без открытой транзакции."""
    line_items = []
    for item in order.items.select_related("book").order_by("pk"):
        line_items.append(
            {
                "price_data": {
                    "currency": settings.STRIPE_CURRENCY,
                    "product_data": {"name": item.book.title},
                    "unit_amount": int(item.price * 100),
                },
                "quantity": item.quantity,
            }
        )
    try:
        session = stripe_sessions().create(
            params={
                "mode": "payment",
                "customer_email": order.email,
                "line_items": line_items,
                "success_url": request.build_absolute_uri(reverse("payment_success")),
                "cancel_url": request.build_absolute_uri(reverse("payment_cancel")),
                "metadata": {"order_id": str(order.pk)},
                "expires_at": int(
                    (order.payment_started + timedelta(hours=1)).timestamp()
                ),
            },
            options={
                "idempotency_key": f"checkout-{order.pk}-{order.payment_started.isoformat()}"
            },
        )
    except (stripe.StripeError, CheckoutError) as error:
        # При сетевом сбое Stripe мог принять запрос. Ждём окончания попытки.
        if not isinstance(error, (stripe.APIConnectionError, stripe.APIError)):
            with transaction.atomic():
                current = Order.objects.select_for_update().get(pk=order.pk)
                if (
                    current.payment_started == order.payment_started
                    and not current.stripe_session_id
                ):
                    release_stock(current)
        raise CheckoutError(_("Payment is temporarily unavailable.")) from error

    updated = Order.objects.filter(
        pk=order.pk,
        payment_started=order.payment_started,
        stripe_session_id=None,
        paid=False,
        stock_reserved=True,
    ).update(stripe_session_id=session.id)
    if not updated:
        raise CheckoutError(_("Payment attempt has changed."))
    order.stripe_session_id = session.id
    return session.url


def validate_session(order, session):
    """Сверяет идентификаторы и сумму в пенсах."""
    if (
        not session.id
        or session.id != order.stripe_session_id
        or getattr(session.metadata, "order_id", None) != str(order.pk)
        or session.currency != settings.STRIPE_CURRENCY
        or session.amount_total != int(order.get_total_cost() * 100)
    ):
        raise CheckoutError(_("Invalid payment details."))


@transaction.atomic
def process_session(session, failed=False):
    """Применяет проверенное событие не более одного раза."""
    if not session.id:
        raise CheckoutError(_("Invalid payment details."))
    order = (
        Order.objects.select_for_update().filter(stripe_session_id=session.id).first()
    )
    if order is None or order.paid:
        return
    validate_session(order, session)
    if session.payment_status == "paid" and session.status == "complete":
        if not order.stock_reserved:
            # Сессии, созданные до появления резерва.
            change_stock(order_quantities(order))
        order.paid = True
        order.stock_reserved = False
        order.save(update_fields=["paid", "stock_reserved"])
    elif session.payment_status == "unpaid" and (session.status == "expired" or failed):
        release_stock(order)


def retry_payment(order, request):
    """Возвращает действующую ссылку или начинает новую попытку."""
    session = None
    if order.paid:
        raise CheckoutError(_("Order already paid."))
    if order.stripe_session_id:
        try:
            session = stripe_sessions().retrieve(order.stripe_session_id)
        except stripe.StripeError as error:
            raise CheckoutError(_("Payment is temporarily unavailable.")) from error

    with transaction.atomic():
        current = Order.objects.select_for_update().get(pk=order.pk)
        if current.paid or current.stripe_session_id != order.stripe_session_id:
            raise CheckoutError(_("Payment attempt has changed."))
        if session:
            validate_session(current, session)
            if session.payment_status != "unpaid" or session.status not in (
                "open",
                "expired",
            ):
                raise CheckoutError(_("Payment confirmation is pending."))
        elif current.payment_started:
            raise CheckoutError(_("Payment confirmation is pending."))

        if not current.stock_reserved:
            change_stock(order_quantities(current))
            current.stock_reserved = True
        if session and session.status == "open":
            current.save(update_fields=["stock_reserved"])
            return session.url
        current.payment_started = timezone.now()
        current.stripe_session_id = None
        current.save(
            update_fields=["payment_started", "stock_reserved", "stripe_session_id"]
        )
    return create_checkout_session(current, request)
