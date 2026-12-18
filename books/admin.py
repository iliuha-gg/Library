from django.contrib import admin

from .models import Book, Category


class BookInline(admin.TabularInline):
    """Позволяет редактировать книги прямо на странице категории."""

    model = Book


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Настраивает отображение категорий в административной панели."""

    inlines = [BookInline]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    """Настраивает отображение, фильтрацию и поиск книг в админ-панели."""

    list_display = ("title", "writer", "author", "price", "stock", "category")

    list_filter = ("category",)

    search_fields = ("title", "writer", "isbn", "author__username")
