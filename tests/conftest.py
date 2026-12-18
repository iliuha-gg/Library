"""Фабрики и изоляция внешних вызовов."""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import factory
import pytest
from django.core.cache import cache

from accounts.models import CustomUser
from books.models import Book, Category
from orders.models import Order, OrderItem


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CustomUser

    username = factory.Sequence(lambda n: f"reader{n}")
    password = factory.django.Password("Library-test-82!")


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    slug = factory.Sequence(lambda n: f"genre-{n}")
    name = factory.LazyAttribute(lambda obj: obj.slug.title())


class BookFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Book

    title = factory.Sequence(lambda n: f"Story {n}")
    category = factory.SubFactory(CategoryFactory)
    author = factory.SubFactory(UserFactory)
    stock = 3
    description = "A novel"
    price = Decimal("12.34")


@pytest.fixture
def book(db):
    return BookFactory()


@pytest.fixture
def reader(db):
    return UserFactory()


@pytest.fixture
def address():
    return dict(
        first_name="Alex",
        last_name="Smith",
        email="alex@example.org",
        address="10 High St",
    )


@pytest.fixture
def order(book, reader, address):
    order = Order.objects.create(
        user=reader,
        stripe_session_id="cs_test_original",
        stock_reserved=True,
        **address,
    )
    OrderItem.objects.create(order=order, book=book, price=book.price, quantity=2)
    return order


@pytest.fixture(autouse=True)
def sandbox(settings, request):
    # Разделяем ключи тестов, не очищая Redis других процессов.
    cache.key_prefix = settings.CACHES["default"]["KEY_PREFIX"] + request.node.name
    with patch("orders.services.stripe.StripeClient") as client:
        sessions = client.return_value.v1.checkout.sessions
        sessions.create.return_value = SimpleNamespace(
            id="cs_test_new", url="https://checkout.stripe.test/pay"
        )
        yield sessions


@pytest.fixture
async def async_db():
    """Закрывает соединение ORM в потоке асинхронного клиента."""
    from asgiref.sync import sync_to_async
    from django.db import connections

    yield
    await sync_to_async(connections.close_all)()
