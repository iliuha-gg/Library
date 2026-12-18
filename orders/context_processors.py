from .cart import Cart


def cart(request):
    """Добавляет корзину пользователя в контекст шаблонов."""
    return {"cart": Cart(request)}
