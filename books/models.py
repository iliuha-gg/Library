from decimal import Decimal

from django.core.validators import MinValueValidator, RegexValidator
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
    writer = models.CharField(_("Writer"), max_length=150, blank=True)
    isbn = models.CharField(
        "ISBN",
        max_length=13,
        blank=True,
        null=True,
        unique=True,
        validators=[RegexValidator(r"^97[89][0-9]{10}$", _("Enter a 13-digit ISBN."))],
    )
    cover_url = models.URLField(
        _("Cover URL"),
        blank=True,
        validators=[
            RegexValidator(
                r"^https://covers\.openlibrary\.org/b/id/[0-9]+-[SML]\.jpg(\?default=false)?$",
                _("Use an Open Library cover URL."),
            )
        ],
    )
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

    @property
    def display_author(self):
        """Для старых записей показывает имя владельца."""
        return self.writer or self.author.username

    def __str__(self) -> str:
        """Возвращает название книги."""
        return self.title
