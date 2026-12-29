"""
Builds the reports.

Every report has the same simple shape: columns, rows and an optional last row
with totals. The web page, the CSV file and the Excel file all read that shape,
so the three can never show different numbers.
"""
from dataclasses import dataclass

from django.db import models
from django.db.models import Count, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear

from apps.dashboard.calculations import (
    ZERO,
    months_between,
    spending_by_category,
    total,
    totals_by_month,
)


class ReportType(models.TextChoices):
    DAILY = "daily", "Daily expenses"
    WEEKLY = "weekly", "Weekly expenses"
    MONTHLY = "monthly", "Monthly expenses"
    YEARLY = "yearly", "Yearly expenses"
    CATEGORY = "category", "Expenses by category"
    INCOME = "income", "Income"
    SAVINGS = "savings", "Savings"


@dataclass
class Column:
    label: str
    kind: str  # text, date, month, year, number, percent or money

    @property
    def is_numeric(self):
        return self.kind in {"number", "percent", "money"}


@dataclass
class Report:
    columns: list
    rows: list  # Each row is a list with one value per column.
    totals: list | None = None

    def with_columns(self, row):
        """Pair every value with its column, so a page knows how to format it."""
        return list(zip(self.columns, row))

    @property
    def table_rows(self):
        return [self.with_columns(row) for row in self.rows]

    @property
    def table_totals(self):
        return self.with_columns(self.totals) if self.totals else None


def expenses_per(user, start, end, truncate, column):
    """
    Group expenses by day, week, month or year.

    `truncate` cuts a date down to the start of its group: TruncMonth turns
    17 March into 1 March, so all March expenses end up together.
    """
    groups = (
        user.expenses.filter(date__range=(start, end))
        .annotate(group=truncate("date"))
        .values("group")
        .annotate(count=Count("id"), total=Sum("amount"))
        .order_by("group")
    )
    rows = [[group["group"], group["count"], group["total"]] for group in groups]
    return Report(
        columns=[column, Column("Expenses", "number"), Column("Total", "money")],
        rows=rows,
        totals=["Total", sum(row[1] for row in rows), sum((row[2] for row in rows), ZERO)],
    )


def daily(user, start, end):
    return expenses_per(user, start, end, TruncDay, Column("Date", "date"))


def weekly(user, start, end):
    # PostgreSQL weeks start on Monday.
    return expenses_per(user, start, end, TruncWeek, Column("Week starting", "date"))


def monthly(user, start, end):
    return expenses_per(user, start, end, TruncMonth, Column("Month", "month"))


def yearly(user, start, end):
    return expenses_per(user, start, end, TruncYear, Column("Year", "year"))


def category(user, start, end):
    rows = [
        [row["name"], row["percent"], row["total"]]
        for row in spending_by_category(user, start, end)
    ]
    return Report(
        columns=[Column("Category", "text"), Column("Share (%)", "percent"), Column("Total", "money")],
        rows=rows,
        totals=["Total", 100 if rows else 0, sum((row[2] for row in rows), ZERO)],
    )


def income(user, start, end):
    """Every income record, oldest first."""
    records = (
        user.incomes.filter(date__range=(start, end))
        .select_related("category")
        .order_by("date", "id")
    )
    return Report(
        columns=[
            Column("Date", "date"),
            Column("Title", "text"),
            Column("Category", "text"),
            Column("Payment method", "text"),
            Column("Amount", "money"),
        ],
        rows=[
            [r.date, r.title, r.category.name, r.get_payment_method_display(), r.amount]
            for r in records
        ],
        totals=["Total", None, None, None, total(records)],
    )


def savings(user, start, end):
    """Income minus expenses for every month, including months without records."""
    incomes = totals_by_month(user.incomes.filter(date__range=(start, end)))
    expenses = totals_by_month(user.expenses.filter(date__range=(start, end)))
    rows = []
    if incomes or expenses:
        for month in months_between(start, end):
            earned = incomes.get(month, ZERO)
            spent = expenses.get(month, ZERO)
            rows.append([month, earned, spent, earned - spent])
    return Report(
        columns=[
            Column("Month", "month"),
            Column("Income", "money"),
            Column("Expenses", "money"),
            Column("Savings", "money"),
        ],
        rows=rows,
        totals=["Total", *(sum((row[n] for row in rows), ZERO) for n in (1, 2, 3))],
    )


BUILDERS = {
    ReportType.DAILY: daily,
    ReportType.WEEKLY: weekly,
    ReportType.MONTHLY: monthly,
    ReportType.YEARLY: yearly,
    ReportType.CATEGORY: category,
    ReportType.INCOME: income,
    ReportType.SAVINGS: savings,
}


def build_report(report_type, user, start, end):
    """Build one report from this user's records between two dates."""
    return BUILDERS[report_type](user, start, end)
