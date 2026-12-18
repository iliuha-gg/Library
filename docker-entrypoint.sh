#!/bin/sh
set -eu

if [ "$1" = "gunicorn" ]; then
    python manage.py migrate --noinput
    if [ "${FREE_DEMO:-}" = "true" ] && [ "${SEED_CATALOGUE:-}" = "true" ]; then
        python manage.py seed_books --if-empty
    fi
    python manage.py collectstatic --noinput
    set -- "$@" --bind "0.0.0.0:${PORT:-8000}"
fi

exec "$@"
