"""Проверка доступности зависимостей."""

from django.core.cache import cache
from django.db import DatabaseError, connection
from django.http import JsonResponse
from redis.exceptions import RedisError


def live(request):
    """Позволяет платформе проверить процесс без пробуждения PostgreSQL."""
    return JsonResponse({"status": "ok"})


def health(request):
    """Проверяет PostgreSQL и Redis без вывода деталей подключения."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        cache.get("health")
    except (DatabaseError, RedisError):
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
