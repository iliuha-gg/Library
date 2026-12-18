# AI prompts

These are verbatim excerpts from one Russian-language request used for this project. Local paths, account details and unrelated instructions are omitted. The excerpts were part of the same conversation. No separate reviewer or additional prompt history is claimed.

## Review

> Выбери три действительно сложных представления
> или сериализатора.
>
> Проведи содержательный code review.

> Сохрани исходный вариант каждого примера
> до внесения рекомендаций.

> Примени подходящие проверенные рекомендации.

## Orders and tests

> Используй transaction.atomic и select_for_update
>    при резервировании товаров.

> Не удерживай транзакцию PostgreSQL открытой
>    во время сетевого обращения к Stripe.

> Создай, проверь и доработай тесты для 2–3 моделей.

> Обеспечь для этих моделей покрытие не менее 60%.

> Мокируй внешние обращения к Stripe и отправку email.

## Documentation

> Проверь наличие docstrings у всех views.

> Основной README должен быть на английском языке.

> Используй простой технический английский.

## Scope of assistance

AI assisted with the application code, translations, tests, review, debugging, Docker and CI configuration, and documentation. The model tests selected for the assignment cover Order and OrderItem. Review added an empty order case and a check that a price change leaves a purchased item unchanged. The tests were executed against the project. The required test comment records this review and revision process. It does not certify independent human approval.

## Deployment follow-up

> Если полноценное круглосуточное размещение
> Celery Worker и Beat невозможно бесплатно, реализуй
> отдельный понятный режим бесплатного демонстрационного
> развёртывания.

AI also assisted with the release audit, image checks, free demo settings, search and reservation recovery tests.
