from django.db import models

from apps.core.models import Transaction
from apps.core.validators import validate_color, validate_icon


class IncomeCategory(models.Model):
    """
    A fixed list shared by all users (Salary, Freelancing, ...).

    It holds no personal data, so nobody's information is exposed by sharing it.
    """

    name = models.CharField(max_length=50, unique=True)
    icon = models.CharField(max_length=50, default="bi-tag", validators=[validate_icon])
    color = models.CharField(max_length=7, default="#6c757d", validators=[validate_color])

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "income categories"

    def __str__(self):
        return self.name


class Income(Transaction):
    """Money coming in."""

    # PROTECT: a category that is in use cannot be deleted.
    category = models.ForeignKey(
        IncomeCategory, on_delete=models.PROTECT, related_name="incomes"
    )

    class Meta(Transaction.Meta):
        verbose_name_plural = "income"
