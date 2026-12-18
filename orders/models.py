from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from books.models import Book


class Order(models.Model):
    """Модель заказа пользователя."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("User"),
        on_delete=models.SET_NULL,
        related_name="orders",
        null=True,
    )
    first_name = models.CharField(_("First name"), max_length=100)
    last_name = models.CharField(_("Last name"), max_length=100)
    email = models.EmailField(_("Email"))
    address = models.CharField(_("Address"), max_length=250)
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    paid = models.BooleanField(_("Paid"), default=False)
    stock_reserved = models.BooleanField(_("Stock reserved"), default=False)
    payment_started = models.DateTimeField(_("Payment started"), null=True, blank=True)
    confirmation_sent = models.BooleanField(_("Confirmation sent"), default=False)
    stripe_session_id = models.CharField(
        _("Stripe session id"),
        max_length=255,
        blank=True,
        null=True,
        unique=True,
    )

    class Meta:
        """Названия в административной панели."""

        verbose_name = _("Order")
        verbose_name_plural = _("Orders")

    def __str__(self) -> str:
        """Возвращает номер заказа."""
        return _("Order #%(number)s") % {"number": self.pk}

    def get_total_cost(self):
        """Возвращает общую стоимость заказа."""
        return sum(item.get_cost() for item in self.items.all())


class OrderItem(models.Model):
    """Модель отдельной позиции заказа."""

    order = models.ForeignKey(
        Order,
        verbose_name=_("Order"),
        on_delete=models.CASCADE,
        related_name="items",
    )
    book = models.ForeignKey(
        Book,
        verbose_name=_("Book"),
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    price = models.DecimalField(
        _("Price"),
        max_digits=5,
        decimal_places=2,
    )
    quantity = models.PositiveIntegerField(_("Quantity"), default=1)

    class Meta:
        """Названия в административной панели."""

        verbose_name = _("Order item")
        verbose_name_plural = _("Order items")

    def __str__(self) -> str:
        """Возвращает название книги и количество."""
        return f"{self.book.title} - {self.quantity}"

    def get_cost(self):
        """Возвращает стоимость позиции заказа."""
        return self.price * self.quantity
