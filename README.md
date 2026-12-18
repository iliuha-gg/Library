# Library

A Django book store with a Bootstrap interface in English and Ukrainian.

[Visit Library](https://library-web-kxn0.onrender.com/)

## Features

- Search by title or author, filter by category and manage books with author permissions.
- Register, sign in or check out as a guest. Keep a session cart and review your orders.
- Reserve stock in PostgreSQL and pay in Stripe Sandbox. Signed webhooks confirm payment
  or release expired reservations. Retrying a payment reuses an open Checkout session.
- Send order confirmations, calculate daily sales and clear expired sessions.

## Tech Stack

Python 3.14, Django 6.1, django-allauth, Django REST Framework, PostgreSQL 17,
Redis, Celery, Gunicorn with Uvicorn, NGINX, WhiteNoise and Docker Compose.
