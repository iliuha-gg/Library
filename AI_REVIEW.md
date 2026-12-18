# AI code review

The original excerpts come from the restored working tree before the changes. The final excerpts are the corresponding views in this revision. Linked modules contain the shared logic. Checks ran with pytest on PostgreSQL and Redis. See [coverage](COVERAGE.md) for the measured results.

## CheckoutView

File [orders/views.py](orders/views.py)

### Original

```python
class CheckoutView(FormView):
    """Оформляет заказ пользователя."""

    template_name = "orders/checkout.html"
    form_class = OrderForm

    def form_valid(self, form):
        """Создаёт заказ и сохраняет его позиции."""
        cart = Cart(self.request)

        if not cart:
            return redirect("cart_detail")

        with transaction.atomic():
            items = list(cart)

            if sum(item["quantity"] for item in items) != len(cart):
                form.add_error(None, "Some books are unavailable.")
                return self.form_invalid(form)

            for item in items:
                book = item["book"]

                if item["quantity"] > book.stock or book.price <= 0:
                    form.add_error(
                        None,
                        f"{book.title} is unavailable.",
                    )
                    return self.form_invalid(form)

            order = form.save(commit=False)

            if self.request.user.is_authenticated:
                order.user = self.request.user

            order.save()

            for item in items:
                OrderItem.objects.create(
                    order=order,
                    book=item["book"],
                    price=item["price"],
                    quantity=item["quantity"],
                )

            transaction.on_commit(cart.clear)
            transaction.on_commit(
                lambda: send_order_confirmation(order),
                robust=True,
            )

        # Создание платёжной сессии Stripe.
        try:
            session = create_checkout_session(
                order=order,
                success_url=self.request.build_absolute_uri(
                    reverse("payment_success")
                ),
                cancel_url=self.request.build_absolute_uri(
                    reverse("payment_cancel")
                ),
            )

        except stripe.StripeError:
            messages.error(
                self.request,
                "Payment is temporarily unavailable.",
            )
            return redirect("book_list")

        return redirect(session.url)
```

### Findings

The form validated a snapshot of the session cart. Another checkout could buy the same last copy because the SELECT did not lock the row. Saving one item at a time added round trips. The cart was cleared on commit but mail still ran in the request. Guests had no way to recover from a Stripe failure.

### AI recommendations

Keep the form limited to contact data. Lock books in primary key order and reserve stock in the same transaction as the order. Batch the inserts. Keep Stripe outside the lock. Provide a recovery path that checks ownership.

### Changes applied

The view calls `create_order` and `create_checkout_session` in [orders/services.py](orders/services.py). The REST endpoint uses the same functions. Prices come from locked rows. The session remembers guest orders on commit. Celery receives the order ID and language after commit. A validation error stays on the form and a payment error leads to the order list.

### Final

```python
class CheckoutView(FormView):
    """Оформляет заказ пользователя."""

    template_name = "orders/checkout.html"
    form_class = OrderForm

    def form_valid(self, form):
        """Резервирует книги и перенаправляет к оплате."""
        cart = Cart(self.request)
        if not cart:
            return redirect("cart_detail")
        try:
            order = create_order(self.request, cart, form.cleaned_data)
        except CheckoutError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        try:
            return redirect(create_checkout_session(order, self.request))
        except CheckoutError as error:
            messages.error(self.request, str(error))
            return redirect("order_list")
```

### Verification

`test_two_buyers_last_copy` produced one order and zero remaining copies with two PostgreSQL connections. `test_outer_rollback` kept the cart and suppressed the notification. `test_checkout_last_book` checked the database transaction state inside the Stripe mock. All passed.

## StripeWebhookView

File [orders/views.py](orders/views.py)

### Original

```python
@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    """Обрабатывает уведомления об оплате от Stripe."""

    def post(self, request):
        """Проверяет подпись и подтверждает оплату заказа."""
        payload = request.body
        signature = request.headers.get("Stripe-Signature", "")

        try:
            event = stripe.Webhook.construct_event(
                payload,
                signature,
                settings.STRIPE_WEBHOOK_SECRET,
            )
        except (ValueError, stripe.SignatureVerificationError):
            return HttpResponse(status=400)

        if event.type in (
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
        ):
            session = event.data.object

            if session.payment_status != "paid":
                return HttpResponse(status=200)

            with transaction.atomic():
                order = Order.objects.select_for_update().filter(
                    stripe_session_id=session.id,
                ).first()

                if order is None:
                    return HttpResponse(status=404)

                if order.paid:
                    return HttpResponse(status=200)

                if (
                    session.currency != settings.STRIPE_CURRENCY
                    or session.amount_total != int(
                        order.get_total_cost() * 100
                    )
                ):
                    return HttpResponse(status=400)

                order.paid = True
                order.save(update_fields=["paid"])

        return HttpResponse(status=200)
```

### Findings

The signature, amount and currency checks were worth keeping. The handler only understood successful payments. It had no release path for an expired reservation and no check of the order metadata or live mode. Moving this logic into a second reconciliation task would duplicate the SQL and payment rules.

### AI recommendations

Verify the untouched body first. Restrict processing to sandbox events. Lock one order using its unique session ID and compare metadata and totals. Handle expiration and delayed payments. Keep retry delivery harmless.

### Changes applied

The handler delegates to `process_session` in [orders/services.py](orders/services.py). It ignores unrelated sessions, checks metadata, and only decrements on payment when a legacy order had no reservation. Release takes the same book locks as checkout and detaches the session. The periodic check uses the same processing function. Each verified payment reads its items to recompute the amount. No Stripe API call runs inside that transaction.

### Final

```python
@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    """Обрабатывает уведомления об оплате от Stripe."""

    def post(self, request):
        """Проверяет подпись и подтверждает оплату заказа."""
        if not settings.STRIPE_WEBHOOK_SECRET.startswith("whsec_"):
            return HttpResponse(status=503)
        try:
            event = stripe.Webhook.construct_event(
                request.body,
                request.headers.get("Stripe-Signature", ""),
                settings.STRIPE_WEBHOOK_SECRET,
            )
            if event.livemode:
                return HttpResponse(status=400)
            if event.type in (
                "checkout.session.completed",
                "checkout.session.async_payment_succeeded",
                "checkout.session.expired",
                "checkout.session.async_payment_failed",
            ):
                process_session(
                    event.data.object,
                    failed=event.type == "checkout.session.async_payment_failed",
                )
        except (ValueError, AttributeError, stripe.SignatureVerificationError):
            return HttpResponse(status=400)
        return HttpResponse(status=200)
```

### Verification

`test_invalid_signature`, `test_wrong_details`, `test_expiry_twice`, `test_late_expiry_does_not_reverse_payment`, `test_old_order_without_reservation` and `test_pending_then_paid` passed with signed test payloads or intentionally invalid signatures. No card payment was made.

## BookListView

File [books/views.py](books/views.py)

### Original

```python
class BookListView(
    ActionLogMixin,
    InStockOnlyMixin,
    ListView,
):
    """Отображает список книг с фильтрацией по категории."""

    model = Book
    template_name = "books/book_list.html"
    context_object_name = "books"
    paginate_by = 10

    def get_queryset(self):
        """Возвращает книги с учётом выбранной категории."""
        queryset = super().get_queryset()

        category = self.request.GET.get("category")

        if category:
            queryset = queryset.filter(
                category__slug=category,
            )

        return queryset.order_by("pk")

    def get_context_data(self, **kwargs):
        """Добавляет категории в контекст шаблона."""
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        return context
```

### Findings

The list combined mixins, pagination and a category filter. Accessing author and category separately in each card could add two queries per row. Page links dropped the filter. Caching the entire response would share the greeting, cart count and CSRF form.

### AI recommendations

Keep the stock filter and bound ORM parameters. Join both relations and order categories. Cache only the public card. Vary its key by language and a catalogue version. Keep the same ListView pagination errors and empty result handling.

### Changes applied

`select_related` loads both relations. The [template](books/templates/books/book_list.html) uses `querystring` and a public fragment. [Signals](books/signals.py) rotate the version after a successful write. Navigation and cart forms are rendered per request so CSRF tokens stay private. Search matches titles and writers, falling back to the owner name for legacy records without a writer. A global version invalidates more entries than a per-book key but also covers category renames.

### Final

```python
class BookListView(ActionLogMixin, InStockOnlyMixin, ListView):
    """Отображает список книг с фильтрацией по категории."""

    model = Book
    template_name = "books/book_list.html"
    context_object_name = "books"
    paginate_by = 12

    def get_queryset(self):
        """Возвращает книги с учётом выбранной категории."""
        queryset = super().get_queryset().select_related("author", "category")

        category = self.request.GET.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)

        search = self.request.GET.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(writer__icontains=search)
                | Q(writer="", author__username__icontains=search)
            )

        return queryset.order_by("pk")

    def get_context_data(self, **kwargs):
        """Добавляет категории в контекст шаблона."""
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.order_by("name")
        context["catalogue_version"] = catalogue_version()
        return context
```

### Verification

`test_catalogue_query_count` measured three queries for nine books. `test_filters_and_stock`, `test_language_switch`, `test_cached_pages_are_private`, `test_cache_changes_after_commit`, `test_writer_search` and `test_card_cart_csrf` passed.
