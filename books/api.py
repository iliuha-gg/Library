"""REST API каталога."""

from django.db.models import Value
from django.db.models.functions import Coalesce, NullIf
from django.db.models.deletion import ProtectedError
from django.utils.translation import gettext as _
from django_filters import rest_framework as filters
from rest_framework import permissions, viewsets
from rest_framework.exceptions import ValidationError

from .models import Book, Category
from .serializers import BookSerializer, CategorySerializer


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Разрешает запись сотрудникам и авторам с нужными правами."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS or request.user.is_staff:
            return True
        action = {"POST": "add", "PUT": "change", "PATCH": "change", "DELETE": "delete"}
        return request.user.has_perm(f"books.{action.get(request.method)}_book")

    def has_object_permission(self, request, view, obj):
        return (
            request.method in permissions.SAFE_METHODS
            or request.user.is_staff
            or obj.author_id == request.user.pk
        )


class BookFilter(filters.FilterSet):
    """Фильтры по цене, категории и наличию."""

    min_price = filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price", lookup_expr="lte")
    in_stock = filters.BooleanFilter(method="by_stock")

    def by_stock(self, queryset, name, value):
        """Отбирает доступные или закончившиеся книги."""
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock=0)

    class Meta:
        model = Book
        fields = ("category", "price")


class BookViewSet(viewsets.ModelViewSet):
    """Каталог книг с поиском и управлением записями."""

    queryset = (
        Book.objects.select_related("category", "author")
        .alias(public_author=Coalesce(NullIf("writer", Value("")), "author__username"))
        .order_by("pk")
    )
    serializer_class = BookSerializer
    permission_classes = [IsOwnerOrReadOnly]
    filterset_class = BookFilter
    search_fields = ["title", "public_author", "isbn", "description"]
    ordering_fields = ["title", "price", "stock", "id"]

    def perform_create(self, serializer):
        """Назначает автора на сервере."""
        serializer.save(author=self.request.user)

    def perform_destroy(self, instance):
        """Не удаляет книгу из истории заказов."""
        try:
            instance.delete()
        except ProtectedError as error:
            raise ValidationError(_("Books in orders cannot be deleted.")) from error


class CategoryViewSet(viewsets.ModelViewSet):
    """Просмотр категорий и управление ими сотрудниками."""

    queryset = Category.objects.order_by("name", "pk")
    serializer_class = CategorySerializer
    search_fields = ["name", "slug"]
    ordering_fields = ["name", "id"]

    def get_permissions(self):
        """Ограничивает изменения администраторами."""
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [permissions.IsAdminUser()]

    def perform_destroy(self, instance):
        """Защищает связанные книги от каскадного удаления."""
        if instance.books.exists():
            raise ValidationError(_("Category is not empty."))
        instance.delete()
