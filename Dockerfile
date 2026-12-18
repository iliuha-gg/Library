FROM python:3.14-alpine
RUN apk --no-cache upgrade \
    && apk --no-cache add tzdata \
    # Приложение работает только с PostgreSQL. Оставляем остальные зависимости CPython.
    && apk add --no-cache --virtual .app-rundeps \
        $(apk info --depends .python-rundeps | grep '^so:' | grep -v '^so:libsqlite3\.') \
    && apk del .python-rundeps \
    && rm -rf /usr/local/lib/python3.14/sqlite3 /usr/local/lib/python3.14/lib-dynload/_sqlite3*.so
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.14/ensurepip
COPY . .
RUN chmod +x /app/docker-entrypoint.sh
EXPOSE 8000
ENTRYPOINT ["/bin/sh", "/app/docker-entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
