"""
All dashboard arithmetic, kept apart from the page so it is easy to test.

Every function starts from `user.expenses` or `user.incomes`, so the results can
never include another user's money. PostgreSQL does the adding up.
"""
import datetime
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import TruncMonth

from apps.core.periods import next_month

ZERO = Decimal("0")

# Longer periods are drawn per month, because hundreds of days are unreadable.
MAX_DAYS_IN_DAILY_CHART = 62


def total(records):
    """Add up the amounts. SQL returns None for "no records", so use zero then."""
    return records.aggregate(total=Sum("amount"))["total"] or ZERO


def summary(user, start, end, today):
    """The numbers on the six summary cards."""
    income = total(user.incomes.filter(date__range=(start, end)))
    expenses = total(user.expenses.filter(date__range=(start, end)))
    return {
        "income": income,
        "expenses": expenses,
        "savings": income - expenses,
        # Everything ever received minus everything ever spent, up to `end`.
        "balance": total(user.incomes.filter(date__lte=end))
        - total(user.expenses.filter(date__lte=end)),
        # These two always describe today, whatever period is selected.
        "month_expenses": total(
            user.expenses.filter(date__range=(today.replace(day=1), today))
        ),
        "today_expenses": total(user.expenses.filter(date=today)),
    }


def months_between(start, end):
    """Return the first day of every month from start to end."""
    months = []
    month = start.replace(day=1)
    while month <= end:
        months.append(month)
        month = next_month(month)
    return months


def totals_by_month(records):
    """Return {first day of month: total}. Months without records are missing."""
    rows = (
        records.annotate(month=TruncMonth("date"))
        .values("month")
        .annotate(total=Sum("amount"))
        .order_by("month")
    )
    return {row["month"]: row["total"] for row in rows}


def monthly_comparison(user, start, end):
    """Income and expenses for each month, with zeros for the empty months."""
    income = totals_by_month(user.incomes.filter(date__range=(start, end)))
    expenses = totals_by_month(user.expenses.filter(date__range=(start, end)))
    return [
        {
            "label": f"{month:%b %Y}",
            "income": income.get(month, ZERO),
            "expenses": expenses.get(month, ZERO),
        }
        for month in months_between(start, end)
    ]


def expense_trend(user, start, end):
    """Spending over time: per day for short periods, otherwise per month."""
    records = user.expenses.filter(date__range=(start, end))
    day_count = (end - start).days + 1

    if day_count > MAX_DAYS_IN_DAILY_CHART:
        totals = totals_by_month(records)
        points = [(f"{m:%b %Y}", totals.get(m, ZERO)) for m in months_between(start, end)]
        unit = "month"
    else:
        rows = records.values("date").annotate(total=Sum("amount")).order_by("date")
        totals = {row["date"]: row["total"] for row in rows}
        days = [start + datetime.timedelta(days=n) for n in range(day_count)]
        points = [(f"{d.day} {d:%b}", totals.get(d, ZERO)) for d in days]
        unit = "day"
    return {
        "unit": unit,
        "points": [{"label": label, "total": value} for label, value in points],
    }


def spending_by_category(user, start, end):
    """Each category's total and its share of all spending, largest first."""
    rows = list(
        user.expenses.filter(date__range=(start, end))
        .values("category__name", "category__color")
        .annotate(total=Sum("amount"))
        .order_by("-total", "category__name")
    )
    grand_total = sum((row["total"] for row in rows), ZERO)
    return [
        {
            "name": row["category__name"],
            "color": row["category__color"],
            "total": row["total"],
            "percent": row["total"] / grand_total * 100,
        }
        for row in rows
    ]
