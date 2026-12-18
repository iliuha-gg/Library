# Library coverage report

Local Docker Compose run with Python 3.14.11, Django 6.1.4, PostgreSQL 17 and Redis. The test suite ran 25 unit, 56 integration and 38 API cases. All 119 passed with no failures or skips. Four Django subtests are part of the existing integration tests and are not added to the count.

```bash
docker compose exec web pytest -q --cov --cov-report=term-missing --cov-report=xml --cov-fail-under=70
docker compose exec web coverage report
```

The following output is from the measured run. Coverage is by statement. [Configuration](.coveragerc) includes application and settings code. Test files and database migrations are omitted. The model tests for Order and OrderItem are in [test_unit.py](tests/test_unit.py). Both models are in orders/models.py.

```text
Name                                      Stmts   Miss   Cover   Missing
------------------------------------------------------------------------
accounts/__init__.py                          0      0 100.00%
accounts/admin.py                             6      0 100.00%
accounts/apps.py                              3      0 100.00%
accounts/models.py                            6      0 100.00%
accounts/urls.py                              2      0 100.00%
accounts/views.py                             0      0 100.00%
books/__init__.py                             0      0 100.00%
books/admin.py                               12      0 100.00%
books/api.py                                 51      0 100.00%
books/apps.py                                 5      0 100.00%
books/forms.py                                7      0 100.00%
books/management/commands/seed_books.py      22      0 100.00%
books/middleware.py                          12      0 100.00%
books/mixins.py                              21      0 100.00%
books/models.py                              25      0 100.00%
books/serializers.py                         13      0 100.00%
books/signals.py                             25      0 100.00%
books/urls.py                                 3      0 100.00%
books/views.py                               92      0 100.00%
config/__init__.py                            2      0 100.00%
config/api.py                                12      0 100.00%
config/asgi.py                                4      4   0.00%   3-9
config/celery.py                              8      0 100.00%
config/settings/__init__.py                   0      0 100.00%
config/settings/base.py                      53      3  94.34%   83-85
config/settings/development.py                8      8   0.00%   3-16
config/settings/production.py                29      1  96.55%   51
config/settings/test.py                      11      0 100.00%
config/urls.py                               10      2  80.00%   20-22
config/views.py                              14      0 100.00%
config/wsgi.py                                4      4   0.00%   3-9
orders/__init__.py                            0      0 100.00%
orders/admin.py                              24      5  79.17%   23, 64, 68, 72, 76
orders/api.py                                74      3  95.95%   93, 120-121
orders/apps.py                                3      0 100.00%
orders/cart.py                               40      0 100.00%
orders/context_processors.py                  3      0 100.00%
orders/forms.py                               7      0 100.00%
orders/middleware.py                         20      0 100.00%
orders/models.py                             35      0 100.00%
orders/serializers.py                        37      0 100.00%
orders/services.py                          126      7  94.44%   94, 168, 189, 215-216, 221, 228
orders/tasks.py                              60      4  93.33%   48, 90, 98-99
orders/urls.py                                3      0 100.00%
orders/views.py                              84      2  97.62%   81, 148
------------------------------------------------------------------------
TOTAL                                       976     43  95.59%
```

The snapshot excludes separate container smoke tests and live Stripe requests.
