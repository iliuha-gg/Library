import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from books.models import Category


def load_catalogue():
    """Читает демонстрационный каталог."""
    path = Path(__file__).resolve().parents[2] / "catalogue.json"
    return json.loads(path.read_text(encoding="utf-8"))


def seed_categories(books):
    """Создаёт недостающие категории каталога."""
    categories = {}
    created_count = 0
    for name in sorted({book["category"] for book in books}):
        categories[name], created = Category.objects.get_or_create(
            slug=slugify(name), defaults={"name": name}
        )
        created_count += created
    return categories, created_count


class Command(BaseCommand):
    """Создаёт категории книг."""

    help = "Создаёт категории книг."

    def handle(self, *args, **options):
        """Добавляет категории в базу данных."""
        _, count = seed_categories(load_catalogue())
        self.stdout.write(self.style.SUCCESS(f"Создано категорий: {count}"))
