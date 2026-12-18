#!/usr/bin/env python
"""Управление проектом Django."""

import os
import sys


def main():
    """Запускает команду Django."""
    module = "test" if sys.argv[1:2] == ["test"] else "development"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"config.settings.{module}")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
