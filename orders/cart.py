from django.conf import settings
from django.utils.translation import gettext as _

from books.models import Book


class Cart:
    """Корзина пользователя на основе сессии Django."""

    def __init__(self, request):
        """Получает корзину из текущей сессии."""
        self.session = request.session
        self.key = settings.CART_SESSION_ID
        # При входе только по JWT ключ корзины привязан к владельцу токена.
        if getattr(request, "auth", None) and str(request.user.pk) != self.session.get(
            "_auth_user_id"
        ):
            self.key = f"{self.key}_{request.user.pk}"
        self.cart = self.session.get(
            self.key,
            {},
        )

    def save(self):
        """Сохраняет изменения корзины в сессии."""
        self.session[self.key] = self.cart
        self.session.modified = True

    def add(self, book, quantity=1):
        """Добавляет книгу в корзину."""
        book_id = str(book.id)

        current_quantity = self.cart.get(book_id, 0)
        new_quantity = current_quantity + quantity

        if quantity < 1 or new_quantity > book.stock:
            raise ValueError(_("Invalid quantity or insufficient stock."))

        if book.price <= 0:
            raise ValueError(_("This book is unavailable."))

        self.cart[book_id] = new_quantity

        self.save()

    def remove(self, book):
        """Удаляет книгу из корзины."""
        book_id = str(book.id)

        if book_id in self.cart:
            del self.cart[book_id]
            self.save()

    def clear(self):
        """Полностью очищает корзину."""
        self.cart = {}
        self.save()

    def __iter__(self):
        """Возвращает книги, количество и стоимость."""
        books = Book.objects.filter(
            id__in=self.cart.keys(),
        )

        for book in books:
            quantity = self.cart[str(book.id)]

            yield {
                "book": book,
                "quantity": quantity,
                "price": book.price,
                "total_price": book.price * quantity,
            }

    def __len__(self):
        """Возвращает количество книг в корзине."""
        return sum(self.cart.values())

    def get_total_price(self):
        """Возвращает общую стоимость корзины."""
        return sum(item["total_price"] for item in self)
