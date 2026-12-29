from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import TimeStampedModel, Transaction
from apps.core.validators import validate_color, validate_icon


class ExpenseCategory(TimeStampedModel):
    """A category owned by one user, who can rename or delete it freely."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="expense_categories",
    )
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=255, blank=True)
    icon = models.CharField(max_length=50, default="bi-tag", validators=[validate_icon])
    color = models.CharField(max_length=7, default="#6c757d", validators=[validate_color])

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "expense categories"
        constraints = [
            # Lower() makes "Food" and "food" count as the same name.
            models.UniqueConstraint(
                "user",
                Lower("name"),
                name="expense_category_unique_name",
                violation_error_message="You already have a category with this name.",
            ),
        ]

    def __str__(self):
        return self.name


class Expense(Transaction):
    """Money going out."""

    # RESTRICT blocks deleting a category that still has expenses. Unlike
    # PROTECT, it still lets a whole user be deleted with everything they own.
    category = models.ForeignKey(
        ExpenseCategory, on_delete=models.RESTRICT, related_name="expenses"
    )
    notes = models.TextField(blank=True)

    class Meta(Transaction.Meta):
        # No "abstract" here, so Django creates a real table.
        pass

    def clean(self):
        """Never accept a category that belongs to somebody else."""
        super().clean()
        if self.category_id and self.user_id and self.category.user_id != self.user_id:
            raise ValidationError({"category": "Choose one of your own categories."})
