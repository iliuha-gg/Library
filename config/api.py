"""Маршруты REST API и документации."""

from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from books.api import BookViewSet, CategoryViewSet
from orders.api import CartViewSet, OrderViewSet

router = DefaultRouter()
router.register("books", BookViewSet)
router.register("categories", CategoryViewSet)
router.register("orders", OrderViewSet)
router.register("cart", CartViewSet, basename="cart")

urlpatterns = [
    path("token/", TokenObtainPairView.as_view(), name="token"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("token/verify/", TokenVerifyView.as_view(), name="token_verify"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
] + router.urls
