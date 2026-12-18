"""Проверки REST API и JWT через APIClient."""

import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from books.models import Book, Category
from orders.models import Order
from conftest import BookFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def buyer(api, reader):
    api.force_login(reader)
    return api


@pytest.fixture
def tokens(api, reader):
    result = api.post(
        "/api/token/", {"username": reader.username, "password": "Library-test-82!"}
    )
    assert result.status_code == 200
    return result.json()


def test_jwt_auth(api, tokens):
    api.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
    assert api.get("/api/orders/").status_code == 200


def test_jwt_rejected(api):
    api.credentials(HTTP_AUTHORIZATION="Bearer invalid")
    assert api.get("/api/orders/").status_code == 401


def test_bad_password(api, reader):
    assert (
        api.post(
            "/api/token/", {"username": reader.username, "password": "bad"}
        ).status_code
        == 401
    )


def test_verify(api, tokens):
    assert (
        api.post("/api/token/verify/", {"token": tokens["access"]}).status_code == 200
    )
    assert api.post("/api/token/verify/", {"token": "invalid"}).status_code == 401


def test_refresh(api, tokens):
    response = api.post("/api/token/refresh/", {"refresh": tokens["refresh"]})
    assert "access" in response.json()


def test_cart_requires_auth(api):
    assert api.get("/api/cart/").status_code == 401


def test_orders_require_auth(api):
    assert api.get("/api/orders/").status_code == 401


def test_category_nested(api, book):
    result = api.get(f"/api/books/{book.pk}/").json()
    assert result["category"]["name"] == book.category.name
    assert result["author"] == book.author.username


def test_page_size(api, book):
    BookFactory.create_batch(20, author=book.author, category=book.category)
    page = api.get("/api/books/").json()
    assert page["count"] == 21 and len(page["results"]) == 20 and page["next"]


def test_search(api, book):
    BookFactory(title="Elsewhere")
    assert api.get("/api/books/?search=Elsewhere").json()["count"] == 1


def test_category_filter(api, book):
    BookFactory()
    result = api.get("/api/books/", {"category": book.category.pk}).json()
    assert [row["id"] for row in result["results"]] == [book.pk]


def test_price_range(api, book):
    BookFactory(price=2)
    BookFactory(price=15)
    page = api.get("/api/books/?min_price=10&max_price=14").json()
    assert [row["id"] for row in page["results"]] == [book.pk]


def test_availability(api, book):
    sold = BookFactory(stock=0)
    assert api.get("/api/books/?in_stock=false").json()["results"][0]["id"] == sold.pk
    assert api.get("/api/books/?in_stock=true").json()["count"] == 1


def test_ordering(api, book):
    costly = BookFactory(price=25)
    assert (
        api.get("/api/books/?ordering=-price").json()["results"][0]["id"] == costly.pk
    )


def test_regular_user_cannot_create_books(buyer):
    assert buyer.post("/api/books/", {}).status_code == 403


def test_owner_permission(api, book):
    book.author.groups.add(Group.objects.get(name="Authors"))
    api.force_login(book.author)
    response = api.patch(f"/api/books/{book.pk}/", {"title": "New title"})
    assert response.json()["title"] == "New title"


def test_non_owner_denied(buyer, reader, book):
    reader.groups.add(Group.objects.get(name="Authors"))
    assert buyer.delete(f"/api/books/{book.pk}/").status_code == 403
    assert Book.objects.filter(pk=book.pk).exists()


def test_staff_book_create(buyer, reader, book):
    reader.is_staff = True
    reader.save()
    data = dict(
        title="New",
        author=book.author.pk,
        category_id=book.category_id,
        price="12.00",
        stock=4,
        description="A book",
    )
    response = buyer.post("/api/books/", data)
    assert response.status_code == 201 and response.json()["author"] == reader.username


def test_category_public(api, book):
    assert (
        api.get("/api/categories/").json()["results"][0]["slug"] == book.category.slug
    )


def test_category_staff_only(buyer):
    assert (
        buyer.post("/api/categories/", {"name": "Art", "slug": "art"}).status_code
        == 403
    )


def test_category_admin(buyer, reader):
    reader.is_staff = True
    reader.save()
    assert (
        buyer.post("/api/categories/", {"name": "Art", "slug": "art"}).status_code
        == 201
    )
    assert (
        buyer.delete(f"/api/categories/{Category.objects.get().pk}/").status_code == 204
    )


def test_cart_shares_html_session(buyer, book):
    buyer.post(f"/cart/add/{book.pk}/")
    result = buyer.post(
        "/api/cart/", {"book": book.pk, "quantity": 2, "price": "0.01"}
    ).json()
    assert result["total"] == "37.02" and buyer.session["cart"][str(book.pk)] == 3


def test_jwt_cart_isolation(api, book, tokens):
    api.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
    api.post("/api/cart/", {"book": book.pk})
    assert api.get("/api/cart/").json()["total"] == "12.34"
    other = api.post(
        "/api/token/",
        {"username": book.author.username, "password": "Library-test-82!"},
    ).json()
    api.credentials(HTTP_AUTHORIZATION="Bearer " + other["access"])
    assert api.get("/api/cart/").json()["items"] == []


def test_cart_remove(buyer, book):
    buyer.post("/api/cart/", {"book": book.pk, "quantity": 2})
    assert buyer.delete(f"/api/cart/{book.pk}/").json()["items"] == []


def test_cart_clear(buyer, book):
    buyer.post("/api/cart/", {"book": book.pk})
    assert buyer.post("/api/cart/clear/").json()["total"] == "0.00"


def test_cart_rejects_overstock(buyer, book):
    assert buyer.post("/api/cart/", {"book": book.pk, "quantity": 4}).status_code == 400


def test_cart_rejects_negative(buyer, book):
    assert (
        buyer.post("/api/cart/", {"book": book.pk, "quantity": -1}).status_code == 400
    )


def test_empty_checkout(buyer, address):
    assert (
        buyer.post("/api/orders/", address).status_code == 400
        and not Order.objects.exists()
    )


def test_checkout_service_fields(buyer, reader, book, address):
    buyer.post("/api/cart/", {"book": book.pk})
    response = buyer.post(
        "/api/orders/",
        dict(
            address,
            paid=True,
            user=book.author.pk,
            total=1,
            stripe_session_id="forged",
            stock_reserved=False,
            items=[],
        ),
        format="json",
    )
    assert response.status_code == 201 and response.json()["checkout_url"].startswith(
        "https:"
    )
    order = Order.objects.get()
    assert order.user == reader and not order.paid and order.stock_reserved
    assert (
        order.get_total_cost() == book.price
        and order.stripe_session_id == "cs_test_new"
    )


def test_order_detail(buyer, order, book):
    data = buyer.get(f"/api/orders/{order.pk}/").json()
    assert data["items"][0]["book"] == book.pk and data["total"] == "24.68"
    assert "stripe_session_id" not in data and "stock_reserved" not in data


def test_order_read_only(buyer, order):
    assert buyer.patch(f"/api/orders/{order.pk}/", {"paid": True}).status_code == 405
    assert buyer.delete(f"/api/orders/{order.pk}/").status_code == 405


def test_other_orders_hidden(api, order, book):
    api.force_login(book.author)
    assert api.get("/api/orders/").json()["count"] == 0
    assert api.get(f"/api/orders/{order.pk}/").status_code == 404
    assert api.post(f"/api/orders/{order.pk}/pay/").status_code == 404


def test_changed_stock(buyer, book, address):
    buyer.post("/api/cart/", {"book": book.pk})
    book.stock = 0
    book.save()
    assert buyer.post("/api/orders/", address).status_code == 400
    assert buyer.session["cart"] and not Order.objects.exists()


def test_swagger(api):
    docs = api.get("/api/docs/")
    assert docs.status_code == 200 and b"SwaggerUIBundle" in docs.content
    schema = api.get("/api/schema/?format=json").json()
    cart = schema["paths"]["/api/cart/"]["get"]["responses"]["200"]
    assert cart["content"]["application/json"]["schema"]["$ref"].endswith("/Cart")


def test_throttling(api, monkeypatch):
    from rest_framework.throttling import AnonRateThrottle

    monkeypatch.setitem(AnonRateThrottle.THROTTLE_RATES, "anon", "1/min")
    assert api.get("/api/books/").status_code == 200
    assert api.get("/api/books/").status_code == 429


def test_cors_allowlist(api, settings):
    settings.CORS_ALLOWED_ORIGINS = ["https://reader.example.org"]
    allowed = api.get("/api/books/", HTTP_ORIGIN="https://reader.example.org")
    assert allowed["Access-Control-Allow-Origin"] == "https://reader.example.org"
    assert "Access-Control-Allow-Origin" not in api.get(
        "/api/books/", HTTP_ORIGIN="https://other.example.org"
    )


def test_order_retry_after_failure(buyer, sandbox, address, book):
    import stripe

    buyer.post("/api/cart/", {"book": book.pk})
    sandbox.create.side_effect = stripe.InvalidRequestError("invalid", "amount")
    result = buyer.post("/api/orders/", address)
    assert result.status_code == 409
    sandbox.create.side_effect = None
    url = f"/api/orders/{result.json()['order_id']}/pay/"
    assert buyer.post(url).json()["checkout_url"] == sandbox.create.return_value.url
    assert Order.objects.count() == 1


def test_protected_catalogue(buyer, reader, book, order):
    reader.is_staff = True
    reader.save()
    assert buyer.delete(f"/api/books/{book.pk}/").status_code == 400
    assert buyer.delete(f"/api/categories/{book.category_id}/").status_code == 400
    assert order.items.get().book == book


def test_payment_error_is_private(buyer, order, monkeypatch):
    from orders.services import CheckoutError

    def failed_payment(order, request):
        raise CheckoutError("internal details")

    monkeypatch.setattr("orders.api.retry_payment", failed_payment)
    response = buyer.post(f"/api/orders/{order.pk}/pay/")
    assert response.status_code == 409
    assert response.json() == {"detail": "Payment is temporarily unavailable."}


def test_book_metadata(buyer, reader, book):
    reader.is_staff = True
    reader.save()
    url = f"/api/books/{book.pk}/"
    assert (
        buyer.patch(url, {"cover_url": "https://example.org/book.jpg"}).status_code
        == 400
    )
    cover = "https://covers.openlibrary.org/b/id/15164860-L.jpg?default=false"
    data = {"writer": "Matt Haig", "isbn": "9780525559474", "cover_url": cover}
    assert buyer.patch(url, data).json()["author"] == "Matt Haig"
    assert buyer.get("/api/books/", {"search": data["isbn"]}).json()["count"] == 1
    assert buyer.patch(url, {"isbn": ""}).json()["isbn"] is None
    book.refresh_from_db()
    assert book.author != reader and book.cover_url == cover
