from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Handles who the users are (login, registration, profile)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
