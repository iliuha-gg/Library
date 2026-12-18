from django import forms

from .models import Book


class BookForm(forms.ModelForm):
    """Форма для создания и редактирования книги."""

    class Meta:
        model = Book
        fields = (
            "title",
            "writer",
            "isbn",
            "cover_url",
            "price",
            "description",
            "stock",
            "category",
        )
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "writer": forms.TextInput(attrs={"class": "form-control"}),
            "isbn": forms.TextInput(attrs={"class": "form-control"}),
            "cover_url": forms.URLInput(attrs={"class": "form-control"}),
            "price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "stock": forms.NumberInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-control"}),
        }
