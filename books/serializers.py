"""Сериализаторы каталога."""

from rest_framework import serializers

from .models import Book, Category


class CategorySerializer(serializers.ModelSerializer):
    """Категория для списка и карточки книги."""

    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class BookSerializer(serializers.ModelSerializer):
    """Показывает категорию и принимает её идентификатор."""

    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        source="category", queryset=Category.objects.all(), write_only=True
    )
    author = serializers.CharField(source="display_author", read_only=True)

    def validate_isbn(self, value):
        """Разрешает несколько книг без ISBN."""
        return value or None

    class Meta:
        model = Book
        fields = (
            "id",
            "title",
            "author",
            "writer",
            "isbn",
            "cover_url",
            "category",
            "category_id",
            "price",
            "stock",
            "description",
        )
