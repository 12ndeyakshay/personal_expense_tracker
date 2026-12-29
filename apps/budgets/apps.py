from django.apps import AppConfig


class BudgetsConfig(AppConfig):
    """Handles monthly spending limits."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.budgets"
