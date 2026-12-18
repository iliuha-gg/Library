# Library

[![CI](https://github.com/iliuha-gg/Library/actions/workflows/library-ci.yml/badge.svg?branch=main)](https://github.com/iliuha-gg/Library/actions/workflows/library-ci.yml)
[![CodeQL](https://github.com/iliuha-gg/Library/actions/workflows/library-codeql.yml/badge.svg?branch=main)](https://github.com/iliuha-gg/Library/actions/workflows/library-codeql.yml)

A Django book catalogue with category filters, stock availability and user
accounts. Visitors can browse in-stock titles and open book details. Users
with the appropriate Django permissions can add, edit and delete books.

## Local development

The development stack uses Python 3.14, Django 6.1 and PostgreSQL 17. Docker
Compose also starts Redis. The web container runs migrations, collects static
files and starts the Django development server.

With Docker Compose and OpenSSL installed, run the following from a fresh clone.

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
docker compose up --build -d --wait
docker compose exec web python manage.py createsuperuser
```

Open [the catalogue](http://127.0.0.1:8000/books/) or
[Django admin](http://127.0.0.1:8000/admin/) to manage categories and books.
The catalogue starts empty. Add a category and a book with positive stock to
see the first listing. Keep `.env` private. To stop the local stack while
retaining its data, run `docker compose down`.

## Tests

Run these commands against the local Compose stack. The Django test runner
creates and removes its own PostgreSQL test database.

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test --noinput
```

[CI](.github/workflows/library-ci.yml) checks migrations and exercises the
catalogue, authentication pages and HTTP error templates. It also scans
dependencies, Git history and the local container image. [CodeQL](.github/workflows/library-codeql.yml)
analyses Python changes on pull requests and pushes to main.

## Project layout

| Directory | Responsibilities |
| --- | --- |
| [books](books/) | Catalogue views, forms, permissions, templates and tests |
| [accounts](accounts/) | Custom user model and django-allauth integration |
| [config](config/) | Django settings, URL routing and application entry points |
