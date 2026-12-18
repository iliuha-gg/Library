"""Инвалидация публичного кэша каталога."""

from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_migrate, post_save
from django.dispatch import receiver

from .models import Book, Category


def catalogue_version():
    """Возвращает общую версию списка, карточек и деталей."""
    return cache.get_or_set("catalogue-version", lambda: uuid4().hex, timeout=None)


@receiver(post_save, sender=Book)
@receiver(post_delete, sender=Book)
@receiver(post_save, sender=Category)
@receiver(post_delete, sender=Category)
@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def invalidate_catalogue(sender, **kwargs):
    """Меняет версию кэша только после фиксации изменений."""
    transaction.on_commit(lambda: cache.set("catalogue-version", uuid4().hex, None))


@receiver(post_migrate)
def create_catalogue_groups(sender, **kwargs):
    """Настраивает права авторов и сотрудников магазина."""
    if sender.name != "orders":
        return
    from django.contrib.auth.models import Group, Permission

    authors, _ = Group.objects.get_or_create(name="Authors")
    authors.permissions.add(
        *Permission.objects.filter(
            content_type__app_label="books",
            codename__in=["add_book", "change_book", "delete_book", "view_book"],
        )
    )
    support, _ = Group.objects.get_or_create(name="Order support")
    support.permissions.add(
        *Permission.objects.filter(
            content_type__app_label="orders",
            codename__in=["view_order", "view_orderitem"],
        )
    )
