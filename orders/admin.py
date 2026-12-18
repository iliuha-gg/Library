from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    """Отображает позиции заказа на странице заказа."""

    model = OrderItem
    extra = 0

    readonly_fields = (
        "book",
        "price",
        "quantity",
        "get_cost",
    )

    can_delete = False

    def has_add_permission(self, request, obj=None):
        """Запрещает добавление позиций в оформленный заказ."""
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Настраивает отображение заказов в админ-панели."""

    list_display = (
        "id",
        "user",
        "email",
        "created_at",
        "paid",
        "stock_reserved",
        "get_total_cost",
    )

    list_filter = (
        "paid",
        "stock_reserved",
        "created_at",
    )

    search_fields = (
        "first_name",
        "last_name",
        "email",
    )

    readonly_fields = (
        "created_at",
        "stripe_session_id",
        "paid",
        "stock_reserved",
        "get_total_cost",
    )

    inlines = [OrderItemInline]

    def get_queryset(self, request):
        """Загружает позиции для подсчёта суммы."""
        return super().get_queryset(request).prefetch_related("items")

    def has_add_permission(self, request):
        """Заказы создаются через корзину."""
        return False

    def has_change_permission(self, request, obj=None):
        """Защищает владельца, позиции и статус оплаты."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Сохраняет историю платежей и резервов."""
        return False
