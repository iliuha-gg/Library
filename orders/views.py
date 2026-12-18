import stripe
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import FormView, TemplateView

from books.models import Book

from .cart import Cart
from .forms import OrderForm
from .services import (
    create_checkout_session,
    CheckoutError,
    create_order,
    owned_orders,
    process_session,
    retry_payment,
)


class CartDetailView(TemplateView):
    """Отображает корзину пользователя."""

    template_name = "orders/cart_detail.html"


class CartAddView(View):
    """Добавляет книгу в корзину."""

    def post(self, request, pk):
        """Обрабатывает добавление книги."""
        cart = Cart(request)
        book = get_object_or_404(Book, pk=pk)

        try:
            cart.add(book)
        except ValueError as error:
            messages.error(request, str(error))

        return redirect("cart_detail")


class CartRemoveView(View):
    """Удаляет книгу из корзины."""

    def post(self, request, pk):
        """Обрабатывает удаление книги."""
        cart = Cart(request)
        book = get_object_or_404(Book, pk=pk)

        cart.remove(book)

        return redirect("cart_detail")


class CartClearView(View):
    """Очищает корзину пользователя."""

    def post(self, request):
        """Удаляет все книги из корзины."""
        cart = Cart(request)
        cart.clear()

        return redirect("cart_detail")


class CheckoutView(FormView):
    """Оформляет заказ пользователя."""

    template_name = "orders/checkout.html"
    form_class = OrderForm

    def form_valid(self, form):
        """Резервирует книги и перенаправляет к оплате."""
        cart = Cart(self.request)
        if not cart:
            return redirect("cart_detail")
        try:
            order = create_order(self.request, cart, form.cleaned_data)
        except CheckoutError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        try:
            return redirect(create_checkout_session(order, self.request))
        except CheckoutError as error:
            messages.error(self.request, str(error))
            return redirect("order_list")


class OrderListView(TemplateView):
    """Показывает заказы владельца и ссылки на повторную оплату."""

    template_name = "orders/order_list.html"

    def get_context_data(self, **kwargs):
        """Загружает позиции одним дополнительным запросом."""
        context = super().get_context_data(**kwargs)
        context["orders"] = (
            owned_orders(self.request).prefetch_related("items").order_by("-pk")
        )
        return context


class RetryPaymentView(View):
    """Повторяет оплату только для владельца."""

    def post(self, request, pk):
        """Возвращает ссылку на оплату."""
        order = get_object_or_404(owned_orders(request), pk=pk)
        try:
            return redirect(retry_payment(order, request))
        except CheckoutError as error:
            messages.error(request, str(error))
            return redirect("order_list")


class PaymentSuccessView(TemplateView):
    """Отображает страницу после завершения оплаты."""

    template_name = "orders/payment_success.html"


class PaymentCancelView(TemplateView):
    """Отображает страницу отмены оплаты."""

    template_name = "orders/payment_cancel.html"


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    """Обрабатывает уведомления об оплате от Stripe."""

    def post(self, request):
        """Проверяет подпись и подтверждает оплату заказа."""
        if not settings.STRIPE_WEBHOOK_SECRET.startswith("whsec_"):
            return HttpResponse(status=503)
        try:
            event = stripe.Webhook.construct_event(
                request.body,
                request.headers.get("Stripe-Signature", ""),
                settings.STRIPE_WEBHOOK_SECRET,
            )
            if event.livemode:
                return HttpResponse(status=400)
            if event.type in (
                "checkout.session.completed",
                "checkout.session.async_payment_succeeded",
                "checkout.session.expired",
                "checkout.session.async_payment_failed",
            ):
                process_session(
                    event.data.object,
                    failed=event.type == "checkout.session.async_payment_failed",
                )
        except (ValueError, AttributeError, stripe.SignatureVerificationError):
            return HttpResponse(status=400)
        return HttpResponse(status=200)
