"""Give default categories to users who registered before categories existed."""
from django.conf import settings
from django.db import migrations

from apps.expenses.defaults import DEFAULT_EXPENSE_CATEGORIES


def add_categories(apps, schema_editor):
    User = apps.get_model(settings.AUTH_USER_MODEL)
    ExpenseCategory = apps.get_model("expenses", "ExpenseCategory")
    for user in User.objects.filter(expense_categories__isnull=True):
        ExpenseCategory.objects.bulk_create(
            ExpenseCategory(
                user=user, name=name, description=description, icon=icon, color=color
            )
            for name, description, icon, color in DEFAULT_EXPENSE_CATEGORIES
        )


class Migration(migrations.Migration):
    dependencies = [("expenses", "0001_initial")]

    # Undoing this migration does nothing, so no categories are ever lost.
    operations = [migrations.RunPython(add_categories, migrations.RunPython.noop)]
