from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """Handles summary cards and charts."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.dashboard"
