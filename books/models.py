from decimal import Decimal

from django.core.validators import MinValueValidator
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Category(models.Model):
    """Модель категории книг."""

    name = models.CharField(_("Name"), max_length=100)
    slug = models.SlugField(_("Slug"), max_length=100, unique=True)

    class Meta:
        """Названия в административной панели."""

        verbose_name = _("Category")
        verbose_name_plural = _("Categories")

    def __str__(self) -> str:
        """Возвращает название категории."""
        return self.name


class Book(models.Model):
    """Модель книги в магазине."""

    title = models.CharField(_("Title"), max_length=100)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Author"),
        on_delete=models.CASCADE,
        related_name="books",
    )
    price = models.DecimalField(
        _("Price"),
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    description = models.TextField(_("Description"))
    stock = models.PositiveIntegerField(_("Stock"))
    category = models.ForeignKey(
        Category,
        verbose_name=_("Category"),
        on_delete=models.CASCADE,
        related_name="books",
    )

    class Meta:
        """Названия в административной панели."""

        verbose_name = _("Book")
        verbose_name_plural = _("Books")

    def __str__(self) -> str:
        """Возвращает название книги."""
        return self.title
