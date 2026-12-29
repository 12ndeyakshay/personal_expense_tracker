from django.shortcuts import render
from django.utils import timezone

from apps.budgets.calculations import budget_progress
from apps.core.periods import PeriodForm

from . import calculations


def home(request):
    """The dashboard: summary cards and charts for the chosen period."""
    form = PeriodForm(request.GET)
    period, start, end = form.get_selection()
    user = request.user

    summary = calculations.summary(user, start, end, today=timezone.localdate())
    months = calculations.monthly_comparison(user, start, end)
    trend = calculations.expense_trend(user, start, end)
    categories = calculations.spending_by_category(user, start, end)

    return render(
        request,
        "dashboard/home.html",
        {
            "form": form,
            "period": period,
            "start": start,
            "end": end,
            "summary": summary,
            # Budgets are monthly, so show those of the period's last month.
            "budget_month": end.replace(day=1),
            "budgets": budget_progress(user, end.replace(day=1)),
            "months": months,
            "trend": trend,
            "categories": categories,
            "has_data": bool(summary["income"] or summary["expenses"]),
            # The same numbers again, for JavaScript to draw.
            "chart_data": {
                "months": months,
                "trend": trend["points"],
                "categories": categories,
                "income": summary["income"],
                "expenses": summary["expenses"],
            },
        },
    )
