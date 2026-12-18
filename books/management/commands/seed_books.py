from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from books.models import Book

from .seed_categories import load_catalogue, seed_categories


def catalogue_owner():
    """Использует администратора или служебную запись без доступа к сайту."""
    users = get_user_model().objects
    admin = users.filter(is_active=True, is_superuser=True).first()
    if admin:
        return admin
    owner, _ = users.get_or_create(
        username="demo_user",
        defaults={"is_active": False, "password": make_password(None)},
    )
    if owner.is_active or owner.has_usable_password():
        raise CommandError("Имя demo_user занято. Сначала создайте администратора.")
    return owner


class Command(BaseCommand):
    """Добавляет демонстрационные книги."""

    help = "Добавляет недостающие книги по ISBN, сохраняя цены и остатки."

    def add_arguments(self, parser):
        """Разрешает заполнить только пустой каталог."""
        parser.add_argument("--if-empty", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        """Сохраняет книги без изменения существующих записей."""
        if options["if_empty"] and Book.objects.exists():
            return

        books = load_catalogue()
        categories, count = seed_categories(books)
        owner = catalogue_owner()
        legacy_titles = {
            title.casefold()
            for title in Book.objects.filter(isbn__isnull=True).values_list(
                "title", flat=True
            )
        }
        added = 0
        for book in books:
            if book["title"].casefold() in legacy_titles:
                continue
            book["category"] = categories[book["category"]]
            book["price"] = Decimal(book["price"])
            _, created = Book.objects.get_or_create(
                isbn=book.pop("isbn"), defaults={**book, "author": owner}
            )
            added += created
        self.stdout.write(
            self.style.SUCCESS(f"Создано категорий: {count}, книг: {added}")
        )
