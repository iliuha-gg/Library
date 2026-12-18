"""Проверки публичных страниц и обработчиков ошибок книжного магазина."""

from django.test import TestCase, override_settings
from django.urls import reverse

from .views import custom_server_error_view


@override_settings(DEBUG=False)
class PublicPagesTests(TestCase):
    """Страницы доступны анонимному посетителю в обычном режиме Django."""

    def test_public_pages(self) -> None:
        """Каталог, вход и регистрация возвращают HTML."""
        for name in ("home", "book_list", "account_login", "account_signup"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, "<html")

    def test_missing_page(self) -> None:
        """Неизвестный адрес открывает страницу 404 со ссылкой на каталог."""
        response = self.client.get("/missing-page/")
        self.assertTemplateUsed(response, "error/404.html")
        self.assertContains(response, reverse("book_list"), status_code=404)

    def test_server_error(self) -> None:
        """Обработчик 500 может отобразить шаблон без исходного исключения."""
        response = custom_server_error_view(self.client.get("/").wsgi_request)
        self.assertContains(response, "Server Error", status_code=500)
