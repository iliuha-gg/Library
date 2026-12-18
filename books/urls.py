"""URL-маршруты приложения книжного магазина."""

from django.urls import path

from .views import (
    available_books,
    book_stock,
    available_categories,
    BookCreateView,
    BookDeleteView,
    BookDetailView,
    BookListView,
    BookUpdateView,
)

urlpatterns = [
    path("available/books/", available_books, name="available_books"),
    path("available/books/<int:pk>/", book_stock, name="book_stock"),
    path("available/categories/", available_categories, name="available_categories"),
    path(
        "",
        BookListView.as_view(),
        name="home",
    ),
    path(
        "books/",
        BookListView.as_view(),
        name="book_list",
    ),
    path(
        "books/create/",
        BookCreateView.as_view(),
        name="book_create",
    ),
    path(
        "books/<int:pk>/",
        BookDetailView.as_view(),
        name="book_detail",
    ),
    path(
        "books/<int:pk>/update/",
        BookUpdateView.as_view(),
        name="book_update",
    ),
    path(
        "books/<int:pk>/delete/",
        BookDeleteView.as_view(),
        name="book_delete",
    ),
]
