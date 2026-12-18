"""Настройка очереди задач."""

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("library")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.conf.beat_schedule = {
    "daily-sales": {
        "task": "orders.tasks.sales_report",
        "schedule": crontab(hour=0, minute=5),
    },
    "clear-sessions": {
        "task": "orders.tasks.clear_sessions",
        "schedule": crontab(hour=3, minute=0),
    },
    "check-reservations": {"task": "orders.tasks.check_reservations", "schedule": 60.0},
}
