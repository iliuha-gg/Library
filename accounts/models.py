from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUser(AbstractUser):
    """Пользователь магазина."""

    phone_number = models.CharField(
        _("Phone number"), max_length=11, unique=True, blank=True, null=True
    )
    date_of_birth = models.DateField(_("Date of birth"), null=True, blank=True)
