from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Building blocks shared by the other apps. It has no tables of its own."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
