# Library

A Django book store with a Bootstrap interface in English and Ukrainian.

## Features

- Search by title or author, filter by category and manage books with author permissions.
- Register, sign in or check out as a guest. Keep a session cart and review your orders.
- Reserve stock in PostgreSQL and pay in Stripe Sandbox. Signed webhooks confirm payment
  or release expired reservations. Retrying a payment reuses an open Checkout session.
- Send order confirmations, calculate daily sales and clear expired sessions.

## Tech Stack

Python 3.14, Django 6.1, django-allauth, Django REST Framework, PostgreSQL 17,
Redis, Celery, Gunicorn with Uvicorn, NGINX, WhiteNoise and Docker Compose.

## Architecture

```mermaid
flowchart LR
    Browser --> NGINX --> Web[Django ASGI]
    NGINX --> Static
    Web --> PostgreSQL
    Web --> Redis
    Beat[Celery Beat] --> Redis --> Worker[Celery worker]
    Worker --> PostgreSQL
    Web --> Stripe[Stripe Sandbox]
    Stripe -->|Signed webhook| Web
```

## Installation

Install Docker Compose v2 or later and OpenSSL. For a fresh clone, run

```bash
git clone https://github.com/iliuha-gg/Library.git
cd Library
(
  set -Ce
  umask 077
  {
    echo "DJANGO_SECRET_KEY=$(openssl rand -hex 48)"
    echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)"
    echo "POSTGRES_DB=library_dev"
    echo "POSTGRES_USER=library_dev"
    echo "DJANGO_DEBUG=True"
  } > .env
)
docker compose up -d --build --wait
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_books
```

Open the [local store](http://127.0.0.1:8080/books/) or [admin](http://127.0.0.1:8080/admin/).
The seed command adds 100 books in 10 categories to an empty database. Running it again
preserves existing prices and stock. Covers load from [Open Library](https://openlibrary.org/dev/docs/api/covers).
Keep existing database credentials when reusing a volume. See [.env.example](.env.example).

## API

Explore [local Swagger UI](http://127.0.0.1:8080/api/docs/), `/api/books/` and `/api/categories/`.
POST a username and password to `/api/token/`. Send `Authorization: Bearer <access>` and
renew tokens at `/api/token/refresh/`. Use `/api/cart/` and `/api/orders/` for checkout.

## Testing

```bash
docker compose exec web python manage.py check
docker compose exec web black --check .
docker compose exec web flake8 .
docker compose exec web pytest --cov --cov-report=term-missing
```

The [local test run](COVERAGE.md) passed 127 tests with 95.99% statement coverage.
Tests use a separate PostgreSQL database, isolated Redis keys and mocked Stripe requests.

## Deployment

[GitHub Actions](.github/workflows/django.yml) runs tests and scans the Docker image.
The [Blueprint](render.yaml) uses a [Render Free](https://render.com/docs/free) web service
and Key Value. Use a workspace without a payment method and a separate
[Neon Free](https://neon.com/pricing) PostgreSQL database with TLS.

- Set `DATABASE_URL`, a random `DJANGO_SECRET_KEY` of at least 50 characters, SMTP credentials
  and a verified sender in Render. Render supplies the hostname, HTTPS and Redis URL.
- To populate an empty demo, set `SEED_CATALOGUE=true` for one deploy, then remove it.
- Use a sandbox `STRIPE_SECRET_KEY`. Keep `STRIPE_WEBHOOK_SECRET` set to `disabled` until
  the public HTTPS host is available. Register `/payment/webhook/` for Checkout completion,
  expiration and asynchronous success or failure. Use that endpoint's own signing secret.
- Check `/health/` for database and cache connectivity. WhiteNoise serves static files.

The free web service sleeps after 15 idle minutes and can pause at quota limits.
In demo mode, mail runs inline and visits trigger scheduled work. Use Docker Compose
to run NGINX, Celery Worker and Beat continuously.

## Security

Keep secrets out of Git. Use separate admin credentials and Stripe sandbox keys for the demo.
[Report vulnerabilities privately](https://github.com/iliuha-gg/Library/security/advisories/new).

## AI Usage

AI assisted with implementation, code review, tests, translations and catalogue descriptions.
See [prompt excerpts](AI_PROMPTS.md), [review notes](AI_REVIEW.md) and [coverage](COVERAGE.md).
