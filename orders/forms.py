from django import forms

from .models import Order


class OrderForm(forms.ModelForm):
    """Форма для оформления заказа."""

    class Meta:
        """Настройки формы заказа."""

        model = Order
        fields = (
            "first_name",
            "last_name",
            "email",
            "address",
        )
        widgets = {
            "first_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "last_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "address": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                }
            ),
        }
