"""URL-маршруты корзины и заказов."""

from django.urls import path

from .views import (
    CartAddView,
    CartClearView,
    CartDetailView,
    CartRemoveView,
    CheckoutView,
    OrderListView,
    RetryPaymentView,
    PaymentCancelView,
    PaymentSuccessView,
    StripeWebhookView,
)

urlpatterns = [
    path("orders/", OrderListView.as_view(), name="order_list"),
    path("orders/<int:pk>/pay/", RetryPaymentView.as_view(), name="retry_payment"),
    path(
        "cart/",
        CartDetailView.as_view(),
        name="cart_detail",
    ),
    path(
        "cart/add/<int:pk>/",
        CartAddView.as_view(),
        name="cart_add",
    ),
    path(
        "cart/remove/<int:pk>/",
        CartRemoveView.as_view(),
        name="cart_remove",
    ),
    path(
        "cart/clear/",
        CartClearView.as_view(),
        name="cart_clear",
    ),
    path(
        "checkout/",
        CheckoutView.as_view(),
        name="checkout",
    ),
    path(
        "payment/success/",
        PaymentSuccessView.as_view(),
        name="payment_success",
    ),
    path(
        "payment/cancel/",
        PaymentCancelView.as_view(),
        name="payment_cancel",
    ),
    path(
        "payment/webhook/",
        StripeWebhookView.as_view(),
        name="stripe_webhook",
    ),
]
