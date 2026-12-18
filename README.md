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
docker compose exec web python manage.py seed_books --if-empty
docker compose exec web python manage.py createsuperuser
```

Keep existing database credentials when reusing a volume. See [.env.example](.env.example).
Open the [store](http://127.0.0.1:8080/), [admin](http://127.0.0.1:8080/admin/) or
[health check](http://127.0.0.1:8080/health/). Migrations and static collection run at startup.

For local payments, sign in with the [Stripe CLI](https://docs.stripe.com/stripe-cli) and run

```bash
stripe listen --forward-to http://127.0.0.1:8080/payment/webhook/
```

Set the sandbox `STRIPE_SECRET_KEY` and the listener's `STRIPE_WEBHOOK_SECRET` in `.env`.
Run `docker compose up -d --wait` and use [test payment details](https://docs.stripe.com/testing).

## API

Explore [Swagger UI](http://127.0.0.1:8080/api/docs/) and the [schema](http://127.0.0.1:8080/api/schema/).
Browse `/api/books/` and `/api/categories/`. POST a username and password to `/api/token/`.
Use `Authorization: Bearer <access>` and renew tokens at `/api/token/refresh/`.
Keep the session cookie when adding items at `/api/cart/` and checking out at `/api/orders/`.
Use `POST /api/orders/{id}/pay/` to retry an existing order.

## Testing

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web black --check .
docker compose exec web flake8 .
docker compose exec web pytest --cov --cov-report=term-missing --cov-report=xml
```

Tests use a separate PostgreSQL database, isolated Redis keys, in-memory mail and mocked
Stripe calls. The [local run](COVERAGE.md) passed 120 tests with 95.81% statement coverage.

## Deployment

[GitHub Actions](.github/workflows/django.yml) tests the app and scans the production image.
Docker Hub publishing requires `PUBLISH_IMAGE=true`, `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.

1. Connect [render.yaml](render.yaml) to `main` in a [Render Free](https://render.com/docs/free)
   workspace without a card. Use only the free web and Key Value plans. Deploy after CI passes.
2. Set `DATABASE_URL` to a separate [Neon Free](https://neon.com/pricing) direct TLS URL.
   Set a random `DJANGO_SECRET_KEY` of 50+ characters, a sandbox `STRIPE_SECRET_KEY`,
   Brevo Free `SMTP_USER`, `SMTP_PASSWORD` and a verified `DEFAULT_FROM_EMAIL` (STARTTLS on 2525).
3. Set `STRIPE_WEBHOOK_SECRET` to `disabled` until Render assigns a hostname. Register
   `https://<host>/payment/webhook/` for `checkout.session.completed`, `checkout.session.expired`,
   `checkout.session.async_payment_succeeded` and `checkout.session.async_payment_failed`.
   Replace `disabled` with that endpoint's own signing secret and verify `/health/`.

Render supplies HTTPS, the hostname and Redis URL. WhiteNoise serves static files.
The demo sleeps after 15 idle minutes. With `FREE_DEMO=true`, mail runs inline and visits
trigger daily tasks and at most one overdue reservation check per minute. No visits means
no scheduled work. Use Compose for NGINX, Celery Worker and Beat. Free quotas can suspend service.

## Security

Keep secrets outside Git. Use a trusted proxy that replaces `X-Forwarded-Proto`.
[Report vulnerabilities privately](https://github.com/iliuha-gg/Library/security/advisories/new)
with reproduction steps and impact. Remove credentials, cookies and personal data.

## AI Usage

AI assisted with implementation, review, translations, tests, deployment settings and refactoring.
Requests included “Проведи содержательный code review.” and “Создай, проверь и доработай тесты для 2–3 моделей.”
See [prompt excerpts](AI_PROMPTS.md), [three reviews](AI_REVIEW.md) and
[coverage](COVERAGE.md) for the Order and OrderItem tests.
