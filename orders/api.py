"""REST API покупателя."""

from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from books.models import Book

from .cart import Cart
from .models import Order
from .serializers import (
    CartAddSerializer,
    CartSerializer,
    CheckoutSerializer,
    OrderSerializer,
    PaymentSerializer,
)
from .services import (
    CheckoutError,
    create_checkout_session,
    create_order,
    owned_orders,
    retry_payment,
)


class CartViewSet(viewsets.GenericViewSet):
    """Сессионная корзина текущего покупателя."""

    permission_classes = [IsAuthenticated]
    serializer_class = CartSerializer
    pagination_class = None
    filter_backends = []
    lookup_value_regex = "[0-9]+"

    def cart_response(self, request):
        """Считает стоимость по данным каталога."""
        items = list(Cart(request))
        total = sum(item["total_price"] for item in items)
        return Response(CartSerializer({"items": items, "total": total}).data)

    @extend_schema(responses=CartSerializer)
    def list(self, request):
        """Возвращает текущую корзину."""
        return self.cart_response(request)

    @extend_schema(request=CartAddSerializer, responses={200: CartSerializer})
    def create(self, request):
        """Добавляет книгу в корзину."""
        serializer = CartAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            Cart(request).add(**serializer.validated_data)
        except ValueError as error:
            raise ValidationError(
                _("Invalid quantity or insufficient stock.")
            ) from error
        return self.cart_response(request)

    @extend_schema(responses={200: CartSerializer})
    def destroy(self, request, pk=None):
        """Удаляет всю позицию."""
        Cart(request).remove(get_object_or_404(Book, pk=pk))
        return self.cart_response(request)

    @extend_schema(request=None, responses=CartSerializer)
    @action(detail=False, methods=["post"])
    def clear(self, request):
        """Очищает корзину."""
        Cart(request).clear()
        return self.cart_response(request)


class OrderViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """Список, оформление и оплата собственных заказов."""

    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer
    filterset_fields = ["paid"]
    ordering_fields = ["id", "created_at"]
    queryset = Order.objects.none()

    def get_queryset(self):
        """Не раскрывает заказы других пользователей."""
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        return (
            owned_orders(self.request).prefetch_related("items__book").order_by("-pk")
        )

    @extend_schema(request=CheckoutSerializer, responses={201: PaymentSerializer})
    def create(self, request):
        """Оформляет заказ по текущей корзине."""
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = create_order(request, Cart(request), serializer.validated_data)
        except CheckoutError as error:
            raise ValidationError(_("Some books are unavailable.")) from error
        try:
            url = create_checkout_session(order, request)
        except CheckoutError:
            return Response(
                {
                    "order_id": order.pk,
                    "detail": _("Payment is temporarily unavailable."),
                },
                status=409,
            )
        return Response({"order_id": order.pk, "checkout_url": url}, status=201)

    @extend_schema(request=None, responses=PaymentSerializer)
    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        """Повторяет оплату без дублирования заказа."""
        order = self.get_object()
        try:
            url = retry_payment(order, request)
        except CheckoutError:
            return Response(
                {"detail": _("Payment is temporarily unavailable.")}, status=409
            )
        return Response({"order_id": order.pk, "checkout_url": url})
