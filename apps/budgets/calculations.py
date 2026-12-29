"""Compares budgets with what was actually spent."""
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Sum

from apps.core.periods import next_month

from .models import Budget

WARNING_PERCENT = 80
FULL_PERCENT = 100


@dataclass
class BudgetProgress:
    """One budget together with the money spent against it."""

    budget: Budget
    spent: Decimal

    @property
    def remaining(self):
        """Money left. Negative when the budget is exceeded."""
        return self.budget.amount - self.spent

    @property
    def overspent(self):
        return self.spent - self.budget.amount

    @property
    def percent(self):
        # A budget is always above zero, so this never divides by zero.
        return self.spent / self.budget.amount * 100

    @property
    def status(self):
        if self.percent > FULL_PERCENT:
            return "exceeded"
        if self.percent >= WARNING_PERCENT:
            return "warning"
        return "ok"

    @property
    def bar_width(self):
        """The bar's length in percent. It cannot be longer than its box."""
        return min(int(self.percent), 100)


def budget_progress(user, month):
    """Progress of all the user's budgets for a month, the total budget first."""
    budgets = user.budgets.filter(month=month).select_related("category")
    rows = (
        user.expenses.filter(date__gte=month, date__lt=next_month(month))
        .values("category")
        .annotate(total=Sum("amount"))
        .order_by()
    )
    spent = {row["category"]: row["total"] for row in rows}
    # A budget without a category (None) is measured against all spending.
    spent[None] = sum(spent.values(), Decimal("0"))

    progress = [
        BudgetProgress(budget, spent.get(budget.category_id, Decimal("0")))
        for budget in budgets
    ]
    # False sorts before True, so "has a category" puts the total first.
    progress.sort(
        key=lambda p: (
            p.budget.category is not None,
            p.budget.category.name.lower() if p.budget.category else "",
        )
    )
    return progress
