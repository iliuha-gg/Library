FROM python:3.14-alpine3.25 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apk upgrade --no-cache && apk add --no-cache tzdata gettext
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
ENTRYPOINT ["/bin/sh", "/app/docker-entrypoint.sh"]
CMD ["gunicorn", "config.asgi:application", "-k", "uvicorn_worker.UvicornWorker"]

FROM base AS development
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt && pip check
COPY . .

FROM base AS production
# В рабочем образе не нужны установщик и модуль SQLite.
RUN apk add --no-cache --virtual .app-rundeps \
    $(apk info --depends .python-rundeps | grep '^so:' | grep -v '^so:libsqlite3\.') \
    && apk del .python-rundeps \
    && python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.14/ensurepip /usr/local/lib/python3.14/sqlite3 /usr/local/lib/python3.14/lib-dynload/_sqlite3*.so \
    && adduser -D library && chown library /app
# Для запуска достаточно POSIX-оболочки без утилит BusyBox.
RUN apk add --no-cache oils-for-unix-binsh && apk del busybox
COPY docker-entrypoint.sh manage.py ./
COPY accounts/ accounts/
COPY books/ books/
COPY config/ config/
COPY orders/ orders/
COPY --chown=library locale/ locale/
USER library
RUN django-admin compilemessages
ENV DJANGO_SETTINGS_MODULE=config.settings.production
EXPOSE 8000
