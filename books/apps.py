from django.apps import AppConfig


class BooksConfig(AppConfig):
    """Подключает обработчики каталога."""

    name = "books"

    def ready(self):
        """Регистрирует сигналы."""
        from . import signals  # noqa: F401
