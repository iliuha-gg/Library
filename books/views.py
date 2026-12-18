from asgiref.sync import sync_to_async
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.cache import cache
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.translation import get_language, gettext as _
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .forms import BookForm
from .mixins import (
    ActionLogMixin,
    AuthorMixin,
    AuthorRequiredMixin,
    InStockOnlyMixin,
)
from .models import Book, Category
from .signals import catalogue_version


def custom_page_not_found_view(request, exception):
    """Отображает пользовательскую страницу ошибки 404."""
    return render(request, "error/404.html", status=404)


def custom_server_error_view(request):
    """Отображает пользовательскую страницу ошибки 500."""
    return render(request, "error/500.html", status=500)


class BookListView(ActionLogMixin, InStockOnlyMixin, ListView):
    """Отображает список книг с фильтрацией по категории."""

    model = Book
    template_name = "books/book_list.html"
    context_object_name = "books"
    paginate_by = 12

    def get_queryset(self):
        """Возвращает книги с учётом выбранной категории."""
        queryset = super().get_queryset().select_related("author", "category")

        category = self.request.GET.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)

        search = self.request.GET.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(writer__icontains=search)
                | Q(writer="", author__username__icontains=search)
            )

        return queryset.order_by("pk")

    def get_context_data(self, **kwargs):
        """Добавляет категории в контекст шаблона."""
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.order_by("name")
        context["catalogue_version"] = catalogue_version()
        return context


class BookDetailView(ActionLogMixin, DetailView):
    """Отображает подробную информацию о книге."""

    model = Book
    template_name = "books/book_detail.html"
    context_object_name = "book"

    def get_object(self, queryset=None):
        """Кэширует только публичные поля книги и автора."""
        key = f"book:{catalogue_version()}:{get_language()}:{self.kwargs['pk']}"
        book = cache.get(key)
        if book is None:
            queryset = (
                self.get_queryset()
                .select_related("author", "category")
                .only(
                    "title",
                    "writer",
                    "isbn",
                    "cover_url",
                    "author__username",
                    "price",
                    "description",
                    "stock",
                    "category__name",
                )
            )
            book = super().get_object(queryset)
            cache.set(key, book, 300)
        return book


class BookCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, ActionLogMixin, AuthorMixin, CreateView
):
    """Создаёт новую книгу для авторизованного пользователя."""

    model = Book
    form_class = BookForm
    template_name = "books/book_form.html"
    success_url = reverse_lazy("book_list")
    permission_required = "books.add_book"


class BookUpdateView(
    LoginRequiredMixin,
    PermissionRequiredMixin,
    AuthorRequiredMixin,
    ActionLogMixin,
    UpdateView,
):
    """Позволяет автору редактировать свою книгу."""

    model = Book
    form_class = BookForm
    template_name = "books/book_form.html"
    success_url = reverse_lazy("book_list")
    permission_required = "books.change_book"


class BookDeleteView(
    LoginRequiredMixin,
    PermissionRequiredMixin,
    AuthorRequiredMixin,
    ActionLogMixin,
    DeleteView,
):
    """Позволяет автору удалить свою книгу."""

    model = Book
    template_name = "books/book_confirm_delete.html"
    context_object_name = "book"
    success_url = reverse_lazy("book_list")
    permission_required = "books.delete_book"

    def form_valid(self, form):
        """Сохраняет книги из истории заказов."""
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, _("Books in orders cannot be deleted."))
            return redirect("book_detail", pk=self.kwargs["pk"])


async def available_books(request):
    """Возвращает первые двадцать доступных книг и их общее число."""
    version = await sync_to_async(catalogue_version)()
    key = f"available:{version}:{get_language()}"
    result = await cache.aget(key)
    if result is None:
        books = Book.objects.filter(stock__gt=0, price__gt=0).order_by("pk")
        result = {
            "count": await books.acount(),
            "books": [row async for row in books.values("id", "title", "price")[:20]],
        }
        await cache.aset(key, result, 120)
    return JsonResponse(result)


async def book_stock(request, pk):
    """Показывает текущий остаток и цену книги."""
    try:
        book = await Book.objects.values("id", "title", "stock", "price").aget(pk=pk)
    except Book.DoesNotExist:
        return JsonResponse({"detail": _("Book not found.")}, status=404)
    return JsonResponse(book)


async def available_categories(request):
    """Возвращает категории с доступными книгами."""
    categories = (
        Category.objects.filter(books__stock__gt=0, books__price__gt=0)
        .distinct()
        .order_by("name")
    )
    return JsonResponse(
        {"categories": [row async for row in categories.values("name", "slug")]}
    )
