from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse

from apps.core.models import TimeStampedModel
from apps.expenses.models import ExpenseCategory


class Budget(TimeStampedModel):
    """
    A spending limit for one month.

    With a category it limits that category; without one it limits all spending.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="budgets",
        db_index=False,  # The unique constraint below starts with user.
    )
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.CASCADE,
        related_name="budgets",
        null=True,
        blank=True,
        help_text="Leave empty to set the total budget for the month.",
    )
    month = models.DateField(help_text="Any day in the month. It is saved as the 1st.")
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        ordering = ["-month", "category__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "month", "category"],
                name="budget_unique_per_month",
                # Without this, several "total" budgets (empty category) could
                # exist for one month, because databases treat empty as different.
                nulls_distinct=False,
                violation_error_message="A budget for this month and category already exists.",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="budget_amount_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(month__day=1), name="budget_month_is_first_day"
            ),
        ]

    def __str__(self):
        scope = self.category.name if self.category else "Total"
        return f"{scope} budget for {self.month:%B %Y}"

    def get_absolute_url(self):
        """The budget page of this budget's month."""
        return f"{reverse('budgets:list')}?month={self.month:%Y-%m}"

    def clean(self):
        super().clean()
        if self.month:
            self.month = self.month.replace(day=1)
        if self.category_id and self.user_id and self.category.user_id != self.user_id:
            raise ValidationError({"category": "Choose one of your own categories."})
