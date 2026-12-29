"""Fill the shared income category list."""
from django.db import migrations

DEFAULT_INCOME_CATEGORIES = [
    ("Salary", "bi-briefcase", "#2a9d8f"),
    ("Freelancing", "bi-laptop", "#4361ee"),
    ("Business", "bi-shop", "#f3722c"),
    ("Investment", "bi-graph-up-arrow", "#8338ec"),
    ("Interest", "bi-percent", "#e0a100"),
    ("Other", "bi-three-dots", "#6c757d"),
]


def add_categories(apps, schema_editor):
    IncomeCategory = apps.get_model("income", "IncomeCategory")
    for name, icon, color in DEFAULT_INCOME_CATEGORIES:
        IncomeCategory.objects.get_or_create(
            name=name, defaults={"icon": icon, "color": color}
        )


class Migration(migrations.Migration):
    dependencies = [("income", "0001_initial")]

    operations = [migrations.RunPython(add_categories, migrations.RunPython.noop)]
