# Library

[![Django CI](https://github.com/iliuha-gg/Library/actions/workflows/django.yml/badge.svg?branch=main)](https://github.com/iliuha-gg/Library/actions/workflows/django.yml)
[![CodeQL](https://github.com/iliuha-gg/Library/actions/workflows/library-codeql.yml/badge.svg?branch=main)](https://github.com/iliuha-gg/Library/actions/workflows/library-codeql.yml)
[![Coverage snapshot](https://img.shields.io/badge/coverage%20snapshot-95.59%25-brightgreen)](COVERAGE.md)

Library is a Django book store with a Bootstrap 5.3 interface in English and Ukrainian.
Visitors can search by title or author, filter books by category, use a session cart and check out as guests or registered users.
Orders keep their purchase prices. The store reserves stock before sending the buyer to Stripe Sandbox.

## Local architecture

```mermaid
flowchart LR
    Browser[Browser or API client] --> NGINX
    NGINX --> Static[Static files]
    NGINX --> Web[Gunicorn / Uvicorn / Django ASGI]
    Web --> DB[(PostgreSQL 17)]
    Web --> Redis[(Redis cache and broker)]
    Web -->|Checkout| Stripe[Stripe Sandbox]
    Stripe -->|Signed webhook| Web
    Beat[Celery Beat] --> Redis
    Redis --> Worker[Celery worker]
    Worker --> DB
    Worker --> Stripe
    Worker --> Mail[Console or SMTP]
    Web -.-> Sentry
```

| Directory | Responsibilities |
| --- | --- |
| [books](books/) | Catalogue, author permissions, filters, shared templates and cache invalidation |
| [accounts](accounts/) | Custom user, django-allauth login and signup |
| [orders](orders/) | Session cart, orders, Stripe, Celery tasks and customer API |
| [config](config/) | Django settings, routing, health check and process entry points |
| [locale](locale/) | Ukrainian translation source and compiled messages |
| [tests](tests/) | pytest, factory-boy, PostgreSQL integration and APIClient tests |

## Run locally

Install Docker with Compose v2 or later and OpenSSL. The containers use Python 3.14,
Django 6.1, PostgreSQL 17 and Redis 7. Run commands in the directory containing
`manage.py`. For a fresh clone, create a private `.env` once.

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
```

Keep existing database credentials when reusing a volume. See [.env.example](.env.example)
for optional settings. The database host defaults to `db` and Redis to `redis`.
Add both Stripe variables before testing payments. Never commit the local file.

```bash
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
docker compose exec web python manage.py createsuperuser
```

Open the [catalogue](http://127.0.0.1:8080/books/), [cart](http://127.0.0.1:8080/cart/),
[orders](http://127.0.0.1:8080/orders/), [admin](http://127.0.0.1:8080/admin/)
or [health check](http://127.0.0.1:8080/health/). A new database is empty.
Create categories and books with positive stock in admin or run the optional
`docker compose exec web python manage.py seed_books` command for sample data.

The Compose project is `library-dev`. Only NGINX listens on the host, at
`127.0.0.1:8080`. The web entrypoint runs migrations and collects static files.
Development mounts the source directory so migrations and translations stay on the host.
Restart Python processes after editing code. Recreate services after changing `.env`.

```bash
docker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate
docker compose restart web celery celery-beat
docker compose up -d --wait
```

Use `docker compose stop` to stop the stack and retain its data.
Debug Toolbar is available to staff in development when `DJANGO_DEBUG=True`.

## Accounts and access

- Sign up at [/accounts/signup/](http://127.0.0.1:8080/accounts/signup/).
  A customer only sees their own orders. Guests need the original browser session.
- Migrations create the **Authors** and **Order support** groups. Assign membership in admin.
  Authors can create books and change or delete their own entries. Order support grants
  view permissions on orders and items. Django admin also requires staff status.
- Staff can manage the catalogue through the API. Grant staff status only to trusted users.
  Orders are read-only in admin. Books referenced by orders are protected from deletion.

## Stripe Sandbox

Set `STRIPE_SECRET_KEY` to a sandbox secret key. The application rejects live keys.
Install the [Stripe CLI](https://docs.stripe.com/stripe-cli) and sign in to the same sandbox.
Keep the listener running while testing.

```bash
stripe login
stripe listen --events checkout.session.completed,checkout.session.expired,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed --forward-to http://127.0.0.1:8080/payment/webhook/
```

Save the listener's signing secret privately as `STRIPE_WEBHOOK_SECRET` in `.env`.
Run `docker compose up -d --wait`. Add an in-stock book and submit checkout.
Use [Stripe test payment details](https://docs.stripe.com/testing) only.
Inspect the order in admin. Success and cancel pages only display information.

Checkout locks rows in PostgreSQL and saves prices in GBP. After commit it clears the
cart and queues a confirmation. The Stripe call happens outside the database transaction.
The webhook checks the signature, session ID, order metadata, amount in pence and currency.
A completed payment consumes the existing reservation. Expiration releases it once.
**Pay now** reuses an open session. A rejected creation releases the stock. An uncertain
network response blocks another attempt until the one-hour expiry and periodic check.
See [Stripe idempotency](https://docs.stripe.com/api/idempotent_requests).

## REST API

Open [Swagger UI](http://127.0.0.1:8080/api/docs/) or the
[OpenAPI schema](http://127.0.0.1:8080/api/schema/). Collection pages contain 20 items.
The default limits are 60 requests per minute for anonymous clients and 180 for users.
Set `CORS_ALLOWED_ORIGINS` to comma-separated trusted origins if needed.

| Method and path | Purpose |
| --- | --- |
| GET, POST `/api/books/` | List or create books. Filter by `category` ID, `price`, `min_price`, `max_price`, `in_stock`, `search`, `ordering` |
| GET, POST `/api/categories/` | List or create categories |
| GET, PUT, PATCH, DELETE `/api/books/{id}/` and `/api/categories/{id}/` | Read or manage one entry |
| GET, POST `/api/cart/` | View or add an item with `book` and `quantity` |
| DELETE `/api/cart/{id}/`, POST `/api/cart/clear/` | Remove a book by ID or clear the cart |
| GET, POST `/api/orders/` | List owned orders or check out with `first_name`, `last_name`, `email`, `address` |
| GET `/api/orders/{id}/`, POST `/api/orders/{id}/pay/` | Read an order or retry payment |
| POST `/api/token/` | Exchange username and password for access and refresh JWTs |
| POST `/api/token/refresh/`, `/api/token/verify/` | Supply the `refresh` or `token` field respectively |

Send `Authorization: Bearer <access>` or use a Django login with CSRF protection.
**Keep the session cookie between cart and checkout requests**, including JWT calls.
A browser logged in as the same user shares the HTML cart. JWT-only clients use a
separate cart key for each user in the session. Submit checkout once and open
`checkout_url`. A 409 with `order_id` means the order exists and payment needs a retry.
Never submit prices, ownership or payment status.

Three async ORM views serve public JSON at `/available/books/`,
`/available/books/{id}/` and `/available/categories/`.

## Redis, Celery and translations

Redis holds public catalogue data, language-specific card fragments and book details.
Signals change the cache version after commit. Use model saves for catalogue changes
because bulk SQL updates bypass Django signals. Page navigation, CSRF forms and carts stay private.

Beat schedules reservation checks every minute, the previous day's paid order summary
at 00:05 UTC and expired session cleanup at 03:00 UTC. Reports are grouped by order creation
date and stored under `sales:YYYY-MM-DD` for seven days. The worker also sends order
confirmations. Development uses console mail. Tests use in-memory mail.

```bash
docker compose exec redis redis-cli ping
docker compose exec celery celery -A config inspect ping
docker compose logs --tail 30 celery celery-beat
docker compose exec web python manage.py makemessages -l uk -i .venv -i staticfiles -i .git --no-wrap
# Edit locale/uk/LC_MESSAGES/django.po before compiling.
docker compose exec web python manage.py compilemessages -i .venv
docker compose restart web celery
```

## Checks and coverage

Run checks in the local stack. pytest creates its own PostgreSQL test database and
uses a separate Redis key prefix. External Stripe requests are mocked.

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py spectacular --validate --fail-on-warn --file /tmp/schema.yml
docker compose exec web flake8 .
docker compose exec web black --check .
docker compose exec web pytest --cov --cov-report=term-missing --cov-report=xml --cov-fail-under=70
```

[Coverage report](COVERAGE.md) contains a measured local snapshot. The CI summary
shows the coverage of each run. The build badge tracks the workflow on `main`.

## Production and CI/CD

[GitHub Actions](.github/workflows/django.yml) runs checks on pull requests, pushes
to main and manual runs. It scans dependencies, Git history and the production image.
[CodeQL](.github/workflows/library-codeql.yml) analyses Python in public repositories.
See the [security policy](SECURITY.md) to report an issue privately.

The default image uses `config.settings.production`, Gunicorn with a Uvicorn worker,
secure cookies, HTTPS redirects and WhiteNoise. Only run behind a trusted HTTPS proxy
that replaces `X-Forwarded-Proto`. Use a dedicated host suitable for HSTS.
Build a Linux AMD64 image with `docker build --platform linux/amd64 -t library:production .`.

### Free demo

[render.yaml](render.yaml) defines one free web service and one private, in-memory
[Render Key Value](https://render.com/docs/free) cache in Frankfurt. Use a separate
free workspace without a payment method. Stop if a card, trial or upgrade is required.
Render terminates HTTPS and deploys `main` [after CI passes](https://render.com/docs/deploys).
Docker Hub publishing is optional and disabled unless `PUBLISH_IMAGE=true` and both
`DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` secrets are set.

1. Create an empty [Neon Free](https://neon.com/pricing) PostgreSQL database in the same
   region. Use its direct TLS connection string as `DATABASE_URL`. Keep local data separate.
2. Connect this repository as a Render Blueprint. Set a unique `DJANGO_SECRET_KEY`
   of at least 50 random characters, a sandbox `STRIPE_SECRET_KEY`, Brevo Free SMTP
   credentials (`SMTP_USER`, `SMTP_PASSWORD`) and a verified `DEFAULT_FROM_EMAIL`.
   The demo uses STARTTLS on port 2525. Only use an existing free Developer project
   for optional `SENTRY_DSN`. Render supplies the hostname, HTTPS origin and Redis URL.
3. Register `https://<assigned-host>/payment/webhook/` in Stripe Sandbox for the four
   Checkout events listed above. Set that endpoint's own `STRIPE_WEBHOOK_SECRET` on
   the web service. Keep the CLI secret local. Checkout stays disabled until configured.
4. Check `/health/` for PostgreSQL and Redis, then visit `/books/` and `/api/docs/`.
   Render probes `/live/` without querying Neon. The demo seeds an empty catalogue on
   startup. Use a private shell with the demo database settings for `createsuperuser`.

With `FREE_DEMO=true`, order confirmations run inline after commit. Stripe webhooks
update reservations. At most once per minute, a storefront GET checks one overdue
reservation in rotation. The first visit of the day also clears expired sessions and
calculates yesterday's sales. No traffic means no scheduled maintenance. The service
sleeps after 15 idle minutes, so a webhook or first request can be delayed. Use Docker
Compose to demonstrate NGINX, the Celery worker, Beat and scheduled jobs.

## AI Usage

AI assisted with code review, implementation, model and API tests, docstrings,
translations, infrastructure and README updates. The request included “Проведи содержательный code review.”
and “Создай, проверь и доработай тесты для 2–3 моделей.”
See [prompt excerpts](AI_PROMPTS.md), the [three reviews](AI_REVIEW.md) and
[measured coverage](COVERAGE.md). The selected model tests cover Order and OrderItem.
