# Library coverage report

Local Docker Compose run with Python 3.14.11, Django 6.1.4, PostgreSQL 17 and Redis. The test suite ran 27 unit, 64 integration and 40 API cases. All 131 passed with no failures or skips. Four Django subtests are part of the existing integration tests and are not added to the count.

```bash
docker compose exec web pytest -q --cov --cov-report=term-missing --cov-report=xml
docker compose exec web coverage report
```

The following output is from the measured run. Coverage is by statement. [Configuration](pyproject.toml) includes application and settings code. Test files and database migrations are omitted. The model tests for Order and OrderItem are in [test_unit.py](tests/test_unit.py). Both models are in orders/models.py.

```text
Name                                           Stmts   Miss   Cover   Missing
-----------------------------------------------------------------------------
accounts/__init__.py                               0      0 100.00%
accounts/adapter.py                                4      0 100.00%
accounts/admin.py                                  6      0 100.00%
accounts/apps.py                                   3      0 100.00%
accounts/models.py                                 6      0 100.00%
books/__init__.py                                  0      0 100.00%
books/admin.py                                    12      0 100.00%
books/api.py                                      53      0 100.00%
books/apps.py                                      5      0 100.00%
books/forms.py                                     7      0 100.00%
books/management/commands/seed_books.py           37      0 100.00%
books/management/commands/seed_categories.py      20      0 100.00%
books/middleware.py                               12      0 100.00%
books/mixins.py                                   21      0 100.00%
books/models.py                                   31      0 100.00%
books/serializers.py                              15      0 100.00%
books/signals.py                                  25      0 100.00%
books/urls.py                                      3      0 100.00%
books/views.py                                    92      0 100.00%
config/__init__.py                                 2      0 100.00%
config/api.py                                     12      0 100.00%
config/asgi.py                                     4      4   0.00%   3-9
config/celery.py                                   8      0 100.00%
config/settings/__init__.py                        0      0 100.00%
config/settings/base.py                           53      3  94.34%   78-80
config/settings/development.py                     9      3  66.67%   13-14, 19
config/settings/production.py                     32      1  96.88%   51
config/settings/test.py                           11      0 100.00%
config/urls.py                                    10      2  80.00%   21-23
config/views.py                                   14      0 100.00%
config/wsgi.py                                     4      4   0.00%   3-9
orders/__init__.py                                 0      0 100.00%
orders/admin.py                                   24      5  79.17%   18, 51, 55, 59, 63
orders/api.py                                     76      1  98.68%   93
orders/apps.py                                     3      0 100.00%
orders/cart.py                                    37      0 100.00%
orders/context_processors.py                       3      0 100.00%
orders/forms.py                                    7      0 100.00%
orders/middleware.py                              23      0 100.00%
orders/models.py                                  35      0 100.00%
orders/serializers.py                             37      0 100.00%
orders/services.py                               126      7  94.44%   89, 157, 178, 204-205, 210, 217
orders/tasks.py                                   64      4  93.75%   50, 93, 102-103
orders/urls.py                                     3      0 100.00%
orders/views.py                                   84      2  97.62%   81, 148
-----------------------------------------------------------------------------
TOTAL                                           1033     36  96.52%
```

The snapshot excludes separate container smoke tests and live Stripe requests.
