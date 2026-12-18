"""Интеграционные проверки каталога, авторизации и фоновых задач."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command, CommandError
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import DatabaseError
from django.test import Client
from django.utils import timezone
from redis.exceptions import RedisError

from accounts.models import CustomUser
from books.models import Book, Category
from orders.tasks import clear_sessions, sales_report


def test_signup(client, db):
    password = "A-test-password-123!"
    result = client.post(
        "/accounts/signup/",
        dict(
            username="new_reader",
            email="new@example.org",
            password1=password,
            password2=password,
        ),
    )
    assert result.status_code == 302 and "_auth_user_id" in client.session


def test_login(client, reader):
    result = client.post(
        "/accounts/login/", dict(login=reader.username, password="Library-test-82!")
    )
    assert result.status_code == 302 and client.session["_auth_user_id"] == str(
        reader.pk
    )


def test_anonymous_create_redirect(client, db):
    assert client.get("/books/create/").url.startswith("/accounts/login/")


def test_no_permissions(client, reader):
    client.force_login(reader)
    assert client.get("/books/create/").status_code == 403


def test_author_cannot_delete_other_book(client, reader, book):
    reader.groups.add(Group.objects.get(name="Authors"))
    client.force_login(reader)
    assert client.post(f"/books/{book.pk}/delete/").status_code == 403
    assert Book.objects.exists()


def test_author_crud(client, book):
    book.author.groups.add(Group.objects.get(name="Authors"))
    client.force_login(book.author)
    data = dict(
        title="Updated",
        price="10.00",
        stock=3,
        category=book.category_id,
        description="Novel",
    )
    assert client.post("/books/create/", data).status_code == 302
    created = Book.objects.get(title="Updated")
    assert created.author == book.author
    assert (
        client.post(f"/books/{created.pk}/update/", dict(data, stock=2)).status_code
        == 302
    )
    created.refresh_from_db()
    assert created.stock == 2
    client.post(f"/books/{created.pk}/delete/")
    assert not Book.objects.filter(pk=created.pk).exists()


def test_filters_and_stock(client, book):
    assert (
        book.title
        in client.get("/books/", {"category": book.category.slug}).content.decode()
    )
    assert book.title not in client.get("/books/?category=unknown").content.decode()
    book.stock = 0
    book.save()
    assert book.title not in client.get("/books/").content.decode()


def test_language_switch(client, book):
    assert b"All categories" in client.get("/").content
    response = client.post(
        "/i18n/setlang/", {"language": "uk", "next": "/"}, follow=True
    )
    text = response.content.decode()
    assert "Усі категорії" in text and "Ціна" in text and 'lang="uk"' in text
    client.post(f"/cart/add/{book.pk}/")
    assert "Ім’я" in client.get("/checkout/").content.decode()
    assert (
        b"All categories"
        in client.post(
            "/i18n/setlang/", {"language": "en", "next": "/"}, follow=True
        ).content
    )


def test_cached_pages_are_private(client, book, reader):
    client.force_login(reader)
    client.post(f"/cart/add/{book.pk}/")
    for url in ["/", f"/books/{book.pk}/"]:
        first = client.get(url).content.decode()
        second = Client().get(url).content.decode()
        assert reader.username in first and reader.username not in second
        assert "Cart (1)" in first and "Cart (0)" in second
        assert first.split('csrfmiddlewaretoken" value="')[1][:64] not in second


@pytest.mark.django_db(transaction=True)
def test_cache_changes_after_commit(client, book):
    detail = f"/books/{book.pk}/"
    for url in [detail, "/", "/available/books/"]:
        assert book.title in client.get(url).content.decode()
    book.title = "Revised"
    book.price = "4.99"
    book.stock = 2
    book.save()
    book.category.name = "Poetry"
    book.category.save()
    for url in [detail, "/"]:
        text = client.get(url).content.decode()
        assert all(v in text for v in ["Revised", "4.99", "Poetry", "Stock: 2"])
    assert client.get("/available/books/").json()["books"][0]["title"] == "Revised"
    book.delete()
    assert client.get(detail).status_code == 404
    assert client.get("/available/books/").json()["count"] == 0


@pytest.mark.django_db(transaction=True)
async def test_available_books(async_client, book, async_db):
    response = await async_client.get("/available/books/")
    assert (
        response.json()["count"] == 1 and response.json()["books"][0]["id"] == book.pk
    )


@pytest.mark.django_db(transaction=True)
async def test_stock(async_client, book, async_db):
    assert (await async_client.get(f"/available/books/{book.pk}/")).json()[
        "stock"
    ] == book.stock
    assert (await async_client.get("/available/books/0/")).status_code == 404


@pytest.mark.django_db(transaction=True)
async def test_available_categories(async_client, book, async_db):
    response = await async_client.get("/available/categories/")
    assert response.json()["categories"] == [
        {"name": book.category.name, "slug": book.category.slug}
    ]


def test_report(order):
    yesterday = timezone.localdate() - timedelta(days=1)
    order.created_at = timezone.now() - timedelta(days=1)
    order.save()
    assert sales_report()["books"] == 0
    order.paid = True
    order.save()
    sales_report()
    assert cache.get(f"sales:{yesterday}")["revenue"] == order.get_total_cost()


def test_session_cleanup(client, reader):
    client.force_login(reader)
    Session.objects.create(
        session_key="expired",
        session_data="",
        expire_date=timezone.now() - timedelta(hours=1),
    )
    clear_sessions()
    assert list(Session.objects.values_list("session_key", flat=True)) == [
        client.session.session_key
    ]


def test_cart_remove_and_clear(client, book):
    client.post(f"/cart/add/{book.pk}/")
    client.post(f"/cart/remove/{book.pk}/")
    assert client.session["cart"] == {}
    client.post(f"/cart/add/{book.pk}/")
    client.post("/cart/clear/")
    assert client.session["cart"] == {}


def test_catalogue_query_count(client, book, django_assert_num_queries):
    from conftest import BookFactory

    BookFactory.create_batch(8, category=book.category, author=book.author)
    # Категории, число книг и книги вместе с авторами и категориями.
    with django_assert_num_queries(3):
        response = client.get("/books/")
    assert response.status_code == 200


def test_health(client, db):
    assert client.get("/health/").json() == {"status": "ok"}


def test_guest_cannot_repay_someone_elses_order(client, order):
    assert client.post(f"/orders/{order.pk}/pay/").status_code == 404


def test_too_many_copies(client, book):
    book.stock = 0
    book.save()
    response = client.post(f"/cart/add/{book.pk}/", follow=True)
    assert b"insufficient stock" in response.content


def test_delete_protected_book(client, book, order):
    book.author.groups.add(Group.objects.get(name="Authors"))
    client.force_login(book.author)
    response = client.post(f"/books/{book.pk}/delete/", follow=True)
    assert b"cannot be deleted" in response.content
    assert order.items.count() == 1


def test_search_with_category(client, book):
    response = client.get(
        "/books/", {"search": "sToRy", "category": book.category.slug}
    )
    assert book.title in response.content.decode()
    assert (
        book.title in client.get("/", {"search": book.author.username}).content.decode()
    )
    assert book.title not in client.get("/", {"search": "absent"}).content.decode()
    assert (
        book.title
        not in client.get(
            "/", {"search": "story", "category": "other"}
        ).content.decode()
    )


@pytest.mark.parametrize(
    "target, error",
    [
        ("config.views.connection.cursor", DatabaseError),
        ("config.views.cache.get", RedisError),
    ],
)
def test_unavailable_dependency(client, db, target, error):
    with patch(target, side_effect=error("private details")):
        response = client.get("/health/")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}
        assert client.get("/live/").status_code == 200


def test_demo_maintenance(client, settings, order, book):
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE,
        "orders.middleware.DemoMaintenanceMiddleware",
    ]
    order.stripe_session_id = None
    order.payment_started = timezone.now() - timedelta(hours=2)
    order.save()
    client.get("/live/")
    client.get("/health/")
    assert not cache.get("demo:maintenance")
    assert client.get("/").status_code == 200
    order.refresh_from_db()
    book.refresh_from_db()
    assert not order.stock_reserved and book.stock == 5
    yesterday = timezone.localdate() - timedelta(days=1)
    assert cache.get(f"sales:{yesterday}")["books"] == 0
    with patch("orders.middleware.check_reservations") as check:
        client.get("/books/")
        check.assert_not_called()


def test_demo_seed_once(db):
    call_command("seed_books", "--if-empty")
    assert Book.objects.count() == 100
    book = Book.objects.first()
    book.title = "Revised"
    book.save()
    call_command("seed_books", "--if-empty")
    assert Book.objects.count() == 100
    assert Book.objects.get(pk=book.pk).title == "Revised"
    assert not book.author.is_active and not book.author.has_usable_password()
    call_command("seed_categories")
    assert Category.objects.count() == 10
    books = list(Book.objects.all())
    assert set(Counter(b.category_id for b in books).values()) == {10}
    assert (
        len({b.description for b in books}) == len({b.cover_url for b in books}) == 100
    )
    assert any(b.stock == 0 for b in books) and any(0 < b.stock <= 3 for b in books)
    for entry in books:
        entry.full_clean()
        assert entry.writer and entry.isbn and entry.cover_url
        assert 50 <= len(entry.description.split()) <= 100


@pytest.mark.parametrize("paid", [True, False])
def test_seed_keeps_order_and_stock(book, order, paid):
    book.isbn = "9780525559474"
    book.stock = 1
    book.save()
    order.paid = paid
    order.stock_reserved = not paid
    order.save()
    book.author.is_superuser = True
    book.author.save()
    users = list(CustomUser.objects.order_by("pk").values())
    call_command("seed_books")
    call_command("seed_books")
    assert Book.objects.count() == 100
    assert list(CustomUser.objects.order_by("pk").values()) == users
    assert Book.objects.filter(
        pk=book.pk, stock=1, price=Decimal("12.34"), title=book.title
    ).exists()
    order.refresh_from_db()
    assert order.paid == paid and order.stock_reserved != paid
    assert order.items.get().book == book and order.get_total_cost() == Decimal("24.68")


def test_seed_keeps_legacy_title(book):
    book.title = "dune"
    book.save()
    call_command("seed_books")
    assert Book.objects.count() == 100
    assert Book.objects.get(title__iexact="Dune").pk == book.pk


def test_seed_rejects_occupied_username(reader):
    reader.username = "demo_user"
    reader.save()
    with pytest.raises(CommandError):
        call_command("seed_books")
    assert not Book.objects.exists() and not Category.objects.exists()


def test_writer_search(client, book):
    book.writer = "Ursula K. Le Guin"
    book.save()
    query = {"search": "le guin"}
    page = client.get("/books/", query).content.decode()
    assert book.writer in page and book.author.username not in page
    detail = client.get(f"/books/{book.pk}/").content.decode()
    assert book.writer in detail and "Cover unavailable" in detail
    row = client.get("/api/books/", query).json()["results"][0]
    assert row["author"] == row["writer"] == book.writer
    owner_search = client.get("/api/books/", {"search": book.author.username})
    assert owner_search.json()["count"] == 0


def test_card_cart_csrf(client, book):
    client.get("/books/")
    guest = Client(enforce_csrf_checks=True)
    page = guest.get("/books/").content.decode()
    token = page.split('csrfmiddlewaretoken" value="')[-1].split('"')[0]
    result = guest.post(f"/cart/add/{book.pk}/", {"csrfmiddlewaretoken": token})
    assert result.status_code == 302 and str(book.pk) in guest.session["cart"]


def test_demo_signup_without_smtp(client, db, settings, mailoutbox):
    from allauth.account.models import EmailAddress

    settings.ACCOUNT_ADAPTER = "accounts.adapter.DemoAccountAdapter"
    response = client.post(
        "/accounts/signup/",
        dict(
            username="demo_reader",
            email="demo_reader@example.org",
            password1="Demo-reader-test-82!",
            password2="Demo-reader-test-82!",
        ),
    )
    assert response.status_code == 302 and "_auth_user_id" in client.session
    assert not EmailAddress.objects.get(email="demo_reader@example.org").verified
    assert not mailoutbox
