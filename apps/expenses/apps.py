from django.apps import AppConfig


class ExpensesConfig(AppConfig):
    """Handles money going out, and the expense categories."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.expenses"

    def ready(self):
        # Importing the file is what switches the signal on.
        from . import signals  # noqa: F401
