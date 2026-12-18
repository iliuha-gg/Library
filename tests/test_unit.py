"""Проверки моделей, форм и корзины."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.core.exceptions import ValidationError

from books.forms import BookForm
from books.models import Book, Category
from orders.cart import Cart
from orders.forms import OrderForm
from orders.models import Order, OrderItem


@pytest.fixture
def cart():
    return Cart(SimpleNamespace(session=SessionStore()))


@pytest.fixture
def title():
    return Book(pk=7, title="Python", stock=3, price=Decimal("1.05"))


def test_category_label():
    assert str(Category(name="History")) == "History"


def test_book_label(title):
    assert str(title) == "Python"


def test_price_precision(title):
    with pytest.raises(ValidationError):
        title._meta.get_field("price").clean(Decimal("0.001"), title)


def test_price_positive(title):
    with pytest.raises(ValidationError):
        title._meta.get_field("price").clean(0, title)


# Generated with AI, reviewed and modified
def test_order_defaults():
    order = Order()
    assert (
        not order.paid and not order.stock_reserved and order.stripe_session_id is None
    )


# Generated with AI, reviewed and modified
def test_order_label():
    assert str(Order(pk=32)) == "Order #32"


# Generated with AI, reviewed and modified
def test_order_total():
    order = Order(pk=5)
    order._prefetched_objects_cache = {
        "items": [
            OrderItem(price=Decimal("2.10"), quantity=2),
            OrderItem(price=Decimal("3.01")),
        ]
    }
    assert order.get_total_cost() == Decimal("7.21")


# Generated with AI, reviewed and modified
def test_item_default_quantity():
    assert OrderItem(price=Decimal("2.09")).get_cost() == Decimal("2.09")


# Generated with AI, reviewed and modified
def test_item_keeps_purchase_price(title):
    item = OrderItem(book=title, quantity=3, price=title.price)
    title.price = Decimal("8.00")
    assert item.get_cost() == Decimal("3.15")
    assert item.price == Decimal("1.05")


# Generated with AI, reviewed and modified
def test_item_label(title):
    assert str(OrderItem(book=title, quantity=2)) == "Python - 2"


def test_form_excludes_service_fields():
    assert list(OrderForm().fields) == ["first_name", "last_name", "email", "address"]


def test_form_whitespace(address):
    assert not OrderForm({**address, "address": "  "}).is_valid()


def test_form_email(address):
    assert "email" in OrderForm({**address, "email": "broken"}).errors


def test_form_valid(address):
    form = OrderForm({**address, "paid": True})
    assert form.is_valid() and not form.save(commit=False).paid


def test_book_form_no_author():
    assert "author" not in BookForm().fields


def test_negative_stock_form():
    assert "stock" in BookForm({"stock": -1}).errors


def test_add_keeps_stock(cart, title):
    cart.add(title, 2)
    assert title.stock == 3 and len(cart) == 2


def test_add_combines_quantities(cart, title):
    cart.add(title)
    cart.add(title, 2)
    assert cart.session["cart"] == {"7": 3}


def test_reject_overflow(cart, title):
    cart.add(title, 2)
    with pytest.raises(ValueError):
        cart.add(title, 2)
    assert len(cart) == 2


def test_reject_zero(cart, title):
    with pytest.raises(ValueError):
        cart.add(title, 0)


def test_reject_unpriced(cart, title):
    title.price = 0
    with pytest.raises(ValueError):
        cart.add(title)


def test_remove_idempotent(cart, title):
    cart.add(title)
    cart.remove(title)
    cart.remove(title)
    assert not cart


def test_clear_session(cart, title):
    cart.add(title)
    cart.clear()
    assert cart.session["cart"] == {}


# Generated with AI, reviewed and modified
def test_empty_order():
    order = Order(pk=8)
    order._prefetched_objects_cache = {"items": []}
    assert order.get_total_cost() == 0


def test_render_settings(monkeypatch):
    import runpy

    monkeypatch.delenv("DJANGO_ALLOWED_HOSTS", raising=False)
    monkeypatch.delenv("CSRF_TRUSTED_ORIGINS", raising=False)
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.setenv("FREE_DEMO", "true")
    monkeypatch.setenv("DJANGO_DEBUG", "true")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "library.example.org")
    monkeypatch.setenv("DEFAULT_FROM_EMAIL", "test@example.org")
    monkeypatch.setenv("SMTP_PORT", "2525")
    for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
        monkeypatch.setenv(key, "test")
    config = runpy.run_module("config.settings.production")
    assert config["DEBUG"] is False and config["CELERY_TASK_ALWAYS_EAGER"]
    assert config["ALLOWED_HOSTS"] == ["library.example.org"]
    assert config["CSRF_TRUSTED_ORIGINS"] == ["https://library.example.org"]
    assert config["SESSION_COOKIE_SECURE"] and config["CSRF_COOKIE_SECURE"]
    assert config["ORDER_EMAIL_ENABLED"]
    assert config["MAILERS"]["default"]["OPTIONS"]["port"] == 2525
    assert "orders.middleware.DemoMaintenanceMiddleware" in config["MIDDLEWARE"]
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "*")
    with pytest.raises(ValueError):
        runpy.run_module("config.settings.production")


def test_demo_without_smtp(monkeypatch):
    import runpy

    monkeypatch.setenv("FREE_DEMO", "true")
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "library.example.org")
    for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "DEFAULT_FROM_EMAIL"):
        monkeypatch.delenv(key, raising=False)
    config = runpy.run_module("config.settings.production")
    assert not config["ORDER_EMAIL_ENABLED"]
    assert "MAILERS" not in config
    assert config["ACCOUNT_ADAPTER"] == "accounts.adapter.DemoAccountAdapter"
    monkeypatch.setenv("FREE_DEMO", "false")
    with pytest.raises(KeyError, match="SMTP_HOST"):
        runpy.run_module("config.settings.production")


def test_local_mail_stays_in_console(monkeypatch):
    import runpy

    monkeypatch.setattr("config.settings.base.DEBUG", False)
    config = runpy.run_module("config.settings.development")
    assert config["ORDER_EMAIL_ENABLED"]
    assert (
        config["MAILERS"]["default"]["BACKEND"]
        == "django.core.mail.backends.console.EmailBackend"
    )
