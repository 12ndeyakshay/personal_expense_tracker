"""Tells users right away when an expense brings a budget near or over its limit."""
from django.contrib import messages

from apps.core.templatetags.money_tags import money

from .calculations import budget_progress


class BudgetAlertMixin:
    """For the add and edit expense pages. Shows a message for affected budgets."""

    def form_valid(self, form):
        response = super().form_valid(form)  # Saves the expense first
        expense = self.object
        for progress in budget_progress(expense.user, expense.date.replace(day=1)):
            category = progress.budget.category
            if category and category != expense.category:
                continue  # This expense does not count towards that budget.
            if progress.status == "exceeded":
                messages.error(
                    self.request,
                    f"{progress.budget} exceeded by {money(progress.overspent)}.",
                )
            elif progress.status == "warning":
                messages.warning(
                    self.request,
                    f"{progress.budget} is almost used up: "
                    f"{money(progress.remaining)} left.",
                )
        return response
