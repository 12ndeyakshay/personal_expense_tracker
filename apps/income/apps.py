from django.apps import AppConfig


class IncomeConfig(AppConfig):
    """Handles money coming in, and the income categories."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.income"
