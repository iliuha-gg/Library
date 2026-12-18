"""Данные корзины и заказов."""

from drf_spectacular.utils import extend_schema_serializer

from rest_framework import serializers

from books.models import Book
from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    """Позиция с зафиксированной ценой."""

    title = serializers.CharField(source="book.title")
    total = serializers.DecimalField(source="get_cost", max_digits=20, decimal_places=2)

    class Meta:
        model = OrderItem
        fields = ("book", "title", "price", "quantity", "total")


class OrderSerializer(serializers.ModelSerializer):
    """Заказ без внутренних данных Stripe."""

    items = OrderItemSerializer(many=True, read_only=True)
    total = serializers.DecimalField(
        source="get_total_cost", max_digits=20, decimal_places=2, read_only=True
    )

    class Meta:
        model = Order
        fields = (
            "id",
            "first_name",
            "last_name",
            "email",
            "address",
            "created_at",
            "paid",
            "items",
            "total",
        )
        read_only_fields = fields


class CheckoutSerializer(serializers.ModelSerializer):
    """Принимает только адрес и контактные данные."""

    class Meta:
        model = Order
        fields = ("first_name", "last_name", "email", "address")


class PaymentSerializer(serializers.Serializer):
    """Результат создания платёжной сессии."""

    order_id = serializers.IntegerField()
    checkout_url = serializers.URLField()


class CartAddSerializer(serializers.Serializer):
    """Проверяет книгу и количество."""

    book = serializers.PrimaryKeyRelatedField(queryset=Book.objects.all())
    quantity = serializers.IntegerField(min_value=1, default=1)


class CartItemSerializer(serializers.Serializer):
    """Позиция текущей корзины."""

    book = serializers.IntegerField(source="book.pk")
    title = serializers.CharField(source="book.title")
    price = serializers.DecimalField(max_digits=5, decimal_places=2)
    quantity = serializers.IntegerField()
    total_price = serializers.DecimalField(max_digits=20, decimal_places=2)


@extend_schema_serializer(many=False)
class CartSerializer(serializers.Serializer):
    """Корзина и итоговая стоимость."""

    items = CartItemSerializer(many=True)
    total = serializers.DecimalField(max_digits=20, decimal_places=2)
