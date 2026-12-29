"""
Abstract models: they create no table themselves. Other models inherit their
fields, so that shared rules are written only once.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from .validators import validate_transaction_date


class PaymentMethod(models.TextChoices):
    # NAME = value stored in the database, label shown to people
    CASH = "cash", "Cash"
    UPI = "upi", "UPI"
    CREDIT_CARD = "credit_card", "Credit Card"
    DEBIT_CARD = "debit_card", "Debit Card"
    NET_BANKING = "net_banking", "Net Banking"
    OTHER = "other", "Other"


class TimeStampedModel(models.Model):
    """Records when a row was created and last changed."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Transaction(TimeStampedModel):
    """Everything an expense and an income record have in common."""

    # CASCADE: deleting a user also deletes that user's records.
    # "%(class)ss" becomes user.expenses and user.incomes.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="%(class)ss",
        db_index=False,  # The (user, date) index below already covers this.
    )
    title = models.CharField(max_length=120)
    # Decimal is exact. A float would turn 0.1 + 0.2 into 0.30000000000000004.
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    date = models.DateField(validators=[validate_transaction_date])
    payment_method = models.CharField(
        max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.UPI
    )
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        abstract = True
        ordering = ["-date", "-id"]  # Newest first
        indexes = [
            # Nearly every page asks for "this user's records between two dates".
            models.Index(fields=["user", "date"], name="%(class)s_user_date_idx"),
        ]
        constraints = [
            # PostgreSQL enforces this even if some code skips validation.
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="%(class)s_amount_positive"
            ),
        ]

    def __str__(self):
        return f"{self.title} (₹{self.amount})"
