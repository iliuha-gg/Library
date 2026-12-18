"""Интеграционные проверки заказов, блокировок и подписей Stripe."""

import hashlib
import hmac
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import stripe
from django.conf import settings
from django.db import connection, connections, transaction
from django.test import Client
from django.utils import timezone

from books.models import Book
from orders.models import Order
from orders.tasks import check_reservations, send_order_confirmation


def webhook(client, order, event="completed", **changes):
    """Создаёт подписанное тестовое событие для настоящего Stripe SDK."""
    session = dict(
        id=order.stripe_session_id,
        object="checkout.session",
        metadata={"order_id": str(order.pk)},
        currency="gbp",
        amount_total=2468,
        payment_status="paid",
        status="complete",
    )
    session.update(changes)
    body = json.dumps(
        {
            "type": "checkout.session." + event,
            "object": "event",
            "data": {"object": session},
            "livemode": False,
        }
    )
    stamp = int(time.time())
    signature = hmac.new(
        settings.STRIPE_WEBHOOK_SECRET.encode(),
        f"{stamp}.{body}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return client.post(
        "/payment/webhook/",
        body,
        content_type="application/json",
        HTTP_STRIPE_SIGNATURE=f"t={stamp},v1={signature}",
    )


def test_invalid_signature(client, order):
    assert (
        client.post(
            "/payment/webhook/",
            "{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=bad",
        ).status_code
        == 400
    )
    order.refresh_from_db()
    assert not order.paid


@pytest.mark.parametrize(
    "changes",
    [{"amount_total": 1}, {"currency": "usd"}, {"metadata": {"order_id": "0"}}],
)
def test_wrong_details(client, order, changes):
    assert webhook(client, order, **changes).status_code == 400
    order.refresh_from_db()
    assert not order.paid and order.stock_reserved


def test_unknown_session(client, order):
    assert webhook(client, order, id="cs_test_other").status_code == 200
    order.refresh_from_db()
    assert not order.paid


def test_paid_twice(client, order, book):
    for _ in range(2):
        assert webhook(client, order).status_code == 200
    order.refresh_from_db()
    book.refresh_from_db()
    assert order.paid and not order.stock_reserved and book.stock == 3


def test_pending_then_paid(client, order):
    webhook(client, order, payment_status="unpaid")
    order.refresh_from_db()
    assert order.stock_reserved and not order.paid
    webhook(client, order, event="async_payment_succeeded")
    order.refresh_from_db()
    assert order.paid


def test_expiry_twice(client, order, book):
    for _ in range(2):
        assert (
            webhook(
                client, order, "expired", status="expired", payment_status="unpaid"
            ).status_code
            == 200
        )
    book.refresh_from_db()
    order.refresh_from_db()
    assert book.stock == 5 and not order.stock_reserved and not order.stripe_session_id


def test_return_pages_have_no_side_effects(client, order):
    for page in ("cancel", "success"):
        assert client.get(f"/payment/{page}/").status_code == 200
    order.refresh_from_db()
    assert order.stock_reserved and not order.paid


def test_active_payment_reused(client, reader, order, sandbox):
    client.force_login(reader)
    sandbox.retrieve.return_value = SimpleNamespace(
        id=order.stripe_session_id,
        metadata=SimpleNamespace(order_id=str(order.pk)),
        amount_total=2468,
        currency="gbp",
        status="open",
        payment_status="unpaid",
        url="https://checkout.stripe.test/active",
    )
    assert client.post(f"/orders/{order.pk}/pay/").url.endswith("/active")
    sandbox.create.assert_not_called()


def test_retry_after_expiry(client, order, reader, sandbox, book):
    client.force_login(reader)
    webhook(client, order, "expired", status="expired", payment_status="unpaid")
    assert client.post(f"/orders/{order.pk}/pay/").url.endswith("/pay")
    order.refresh_from_db()
    book.refresh_from_db()
    assert order.stripe_session_id == "cs_test_new" and book.stock == 3


def test_no_payment_for_other_user(client, order, book, sandbox):
    client.force_login(book.author)
    assert client.post(f"/orders/{order.pk}/pay/").status_code == 404
    sandbox.retrieve.assert_not_called()


def test_already_paid(client, order, reader, sandbox):
    client.force_login(reader)
    webhook(client, order)
    assert client.post(f"/orders/{order.pk}/pay/").url == "/orders/"
    sandbox.create.assert_not_called()


@pytest.mark.django_db(transaction=True)
def test_checkout_last_book(client, book, address, sandbox, mailoutbox):
    book.stock = 1
    book.save()
    client.post(f"/cart/add/{book.pk}/")
    assert Book.objects.get().stock == 1

    def check_transaction(**kwargs):
        assert not connection.in_atomic_block
        assert kwargs["params"]["line_items"][0]["price_data"]["unit_amount"] == 1234
        return SimpleNamespace(
            id="cs_test_checkout", url="https://checkout.stripe.test/pay"
        )

    sandbox.create.side_effect = check_transaction
    assert client.post("/checkout/", address).url.endswith("/pay")
    order = Order.objects.get()
    assert order.stock_reserved and Book.objects.get().stock == 0
    assert client.session["cart"] == {} and order.pk in client.session["guest_orders"]
    send_order_confirmation(order.pk, "en")
    assert len(mailoutbox) == 1 and mailoutbox[0].to == [address["email"]]


def test_failed_create_releases(client, book, address, sandbox):
    client.post(f"/cart/add/{book.pk}/")
    sandbox.create.side_effect = stripe.InvalidRequestError("invalid", "amount")
    assert client.post("/checkout/", address).url == "/orders/"
    assert Book.objects.get().stock == 3 and not Order.objects.get().stock_reserved


def test_network_uncertainty(client, book, address, sandbox, reader):
    client.force_login(reader)
    client.post(f"/cart/add/{book.pk}/")
    sandbox.create.side_effect = stripe.APIConnectionError("timeout")
    client.post("/checkout/", address)
    order = Order.objects.get()
    assert order.stock_reserved
    client.post(f"/orders/{order.pk}/pay/")
    assert sandbox.create.call_count == 1
    Order.objects.update(payment_started=timezone.now() - timedelta(hours=2))
    check_reservations()
    assert Book.objects.get().stock == 3


@pytest.mark.django_db(transaction=True)
def test_outer_rollback(client, book, address, sandbox):
    from orders.cart import Cart
    from orders.services import create_order

    request = client.get("/").wsgi_request
    cart = Cart(request)
    cart.add(book)
    with patch("orders.services.send_order_confirmation.delay") as notify:
        with pytest.raises(RuntimeError), transaction.atomic():
            create_order(request, cart, address)
            raise RuntimeError("rollback")
        notify.assert_not_called()
    assert (
        len(cart) == 1 and not Order.objects.exists() and Book.objects.get().stock == 3
    )


@pytest.mark.django_db(transaction=True)
def test_two_buyers_last_copy(book, address, sandbox):
    """Два независимых соединения PostgreSQL покупают последнюю книгу."""
    assert connection.vendor == "postgresql"
    book.stock = 1
    book.save()
    barrier = Barrier(2)

    def buy():
        try:
            client = Client()
            client.post(f"/cart/add/{book.pk}/")
            barrier.wait(timeout=10)
            return client.post("/checkout/", address).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: buy(), range(2)))
    assert sorted(results) == [200, 302]
    assert Order.objects.count() == 1 and Book.objects.get().stock == 0
    sandbox.create.assert_called_once()


def test_late_expiry_does_not_reverse_payment(client, order, book):
    webhook(client, order)
    webhook(client, order, "expired", status="expired", payment_status="unpaid")
    order.refresh_from_db()
    book.refresh_from_db()
    assert order.paid and book.stock == 3


def test_old_order_without_reservation(client, order, book):
    order.stock_reserved = False
    order.save()
    webhook(client, order)
    webhook(client, order)
    book.refresh_from_db()
    assert book.stock == 1


def test_cancelled_async_payment(client, order, book):
    webhook(client, order, "async_payment_failed", payment_status="unpaid")
    book.refresh_from_db()
    assert book.stock == 5


def test_confirmed_expiry_without_webhook(order, sandbox, book):
    order.payment_started = timezone.now() - timedelta(hours=2)
    order.save()
    sandbox.retrieve.return_value = SimpleNamespace(
        id=order.stripe_session_id,
        metadata=SimpleNamespace(order_id=str(order.pk)),
        amount_total=2468,
        currency="gbp",
        status="expired",
        payment_status="unpaid",
    )
    check_reservations()
    check_reservations()
    sandbox.retrieve.assert_called_once()
    book.refresh_from_db()
    assert book.stock == 5


def test_missing_stripe_keys(client, settings, book, address, sandbox):
    settings.STRIPE_SECRET_KEY = ""
    settings.STRIPE_WEBHOOK_SECRET = ""
    client.post(f"/cart/add/{book.pk}/")
    assert client.post("/checkout/", address, follow=True).status_code == 200
    assert client.post("/payment/webhook/").status_code == 503
    sandbox.create.assert_not_called()
    assert Book.objects.get().stock == 3


@pytest.mark.django_db(transaction=True)
def test_simultaneous_retry_creates_one_session(reader, order, sandbox):
    order.stripe_session_id = None
    order.stock_reserved = False
    order.save()
    barrier = Barrier(2)

    def retry():
        try:
            client = Client()
            client.force_login(reader)
            barrier.wait(timeout=10)
            return client.post(f"/orders/{order.pk}/pay/").url
        finally:
            connections.close_all()

    sandbox.retrieve.return_value = SimpleNamespace(
        id="cs_test_new",
        metadata=SimpleNamespace(order_id=str(order.pk)),
        amount_total=2468,
        currency="gbp",
        status="open",
        payment_status="unpaid",
        url="https://checkout.stripe.test/pay",
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        urls = list(executor.map(lambda _: retry(), range(2)))
    assert "https://checkout.stripe.test/pay" in urls
    sandbox.create.assert_called_once()
    assert Book.objects.get().stock == 1


def test_demo_payment_recovery(client, settings, order, sandbox):
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE,
        "orders.middleware.DemoMaintenanceMiddleware",
    ]
    order.payment_started = timezone.now() - timedelta(hours=2)
    order.save()
    sandbox.retrieve.side_effect = stripe.APIConnectionError("timeout")
    assert client.get("/orders/").status_code == 200
    order.refresh_from_db()
    assert order.stock_reserved
    sandbox.retrieve.side_effect = None
    sandbox.retrieve.return_value = SimpleNamespace(
        id=order.stripe_session_id,
        metadata=SimpleNamespace(order_id=str(order.pk)),
        amount_total=2468,
        currency="gbp",
        status="complete",
        payment_status="paid",
    )
    check_reservations(after=order.pk)
    order.refresh_from_db()
    assert order.paid and not order.stock_reserved


def test_live_key_rejected(settings):
    from orders.services import CheckoutError, stripe_sessions

    for key in ("sk_live_disabled", "rk_live_disabled"):
        settings.STRIPE_SECRET_KEY = key
        with pytest.raises(CheckoutError):
            stripe_sessions()


def test_demo_requires_public_webhook(settings, client, book, address, sandbox):
    settings.FREE_DEMO = True
    settings.STRIPE_WEBHOOK_SECRET = "disabled"
    assert client.post("/payment/webhook/").status_code == 503
    client.post(f"/cart/add/{book.pk}/")
    assert client.post("/checkout/", address).url == "/orders/"
    sandbox.create.assert_not_called()
    book.refresh_from_db()
    assert book.stock == 3


@pytest.mark.django_db(transaction=True)
def test_checkout_without_email(client, book, address, settings, sandbox):
    settings.FREE_DEMO = True
    settings.STRIPE_SECRET_KEY = "rk_test_mock"
    settings.ORDER_EMAIL_ENABLED = False
    client.post(f"/cart/add/{book.pk}/")
    with patch("orders.tasks.send_mail") as send:
        assert client.post("/checkout/", address).url.endswith("/pay")
        send.assert_not_called()
    order = Order.objects.get()
    assert order.stock_reserved and not order.confirmation_sent
    assert order.get_total_cost() == book.price
    sandbox.create.assert_called_once()
