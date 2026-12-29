"""A signal runs code automatically when something happens in Django."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .defaults import DEFAULT_EXPENSE_CATEGORIES
from .models import ExpenseCategory


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_default_categories(sender, instance, created, raw, **kwargs):
    """Give every new user their own copy of the default categories."""
    # raw is True while loading a backup, which already contains the categories.
    if not created or raw:
        return
    ExpenseCategory.objects.bulk_create(
        ExpenseCategory(
            user=instance, name=name, description=description, icon=icon, color=color
        )
        for name, description, icon, color in DEFAULT_EXPENSE_CATEGORIES
    )
