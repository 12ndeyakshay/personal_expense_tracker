from django.apps import AppConfig


class ReportsConfig(AppConfig):
    """Handles reports plus CSV and Excel exports."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.reports"
