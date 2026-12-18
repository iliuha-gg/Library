"""Регистрация в демоверсии без почтового сервера."""

from allauth.account.adapter import DefaultAccountAdapter


class DemoAccountAdapter(DefaultAccountAdapter):
    """Оставляет адрес неподтверждённым, если SMTP не настроен."""

    def send_mail(self, template_prefix, email, context):
        """Не отправляет письма и не выводит их содержимое в журнал."""
        return
