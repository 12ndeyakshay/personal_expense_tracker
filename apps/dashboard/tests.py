from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.periods import Period, period_dates
from apps.expenses.models import Expense
from apps.income.models import Income, IncomeCategory

from . import calculations


class PeriodTests(SimpleTestCase):
    def test_ready_made_periods(self):
        tuesday = date(2026, 12, 29)
        for period, start, end in [
            (Period.TODAY, tuesday, tuesday),
            (Period.THIS_WEEK, date(2026, 12, 28), tuesday),
            (Period.THIS_MONTH, date(2026, 12, 1), tuesday),
            (Period.LAST_MONTH, date(2026, 11, 1), date(2026, 11, 30)),
            (Period.THIS_YEAR, date(2026, 1, 1), tuesday),
        ]:
            with self.subTest(period=period):
                self.assertEqual(period_dates(period, tuesday), (start, end))

    def test_last_month_in_january_is_december(self):
        self.assertEqual(
            period_dates(Period.LAST_MONTH, date(2026, 1, 15)),
            (date(2025, 12, 1), date(2025, 12, 31)),
        )


class DashboardTestCase(TestCase):
    """Asha has records in January and March 2026; Ravi's must never show up."""

    def setUp(self):
        User = get_user_model()
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.ravi = User.objects.create_user("ravi", "ravi@example.com")
        self.add_income(self.asha, 35000, date(2026, 1, 1))
        self.add_expense(self.asha, "Rent", 12000, date(2026, 1, 5))
        self.add_expense(self.asha, "Food", "850.50", date(2026, 3, 10))
        self.add_expense(self.asha, "Food", "149.50", date(2026, 3, 10))
        self.add_income(self.ravi, 99999, date(2026, 1, 1))
        self.add_expense(self.ravi, "Food", 77777, date(2026, 3, 10))

    def add_income(self, user, amount, day):
        Income.objects.create(
            user=user, title="Salary", amount=Decimal(amount), date=day,
            category=IncomeCategory.objects.get(name="Salary"),
        )

    def add_expense(self, user, category, amount, day):
        Expense.objects.create(
            user=user, title=category, amount=Decimal(amount), date=day,
            category=user.expense_categories.get(name=category),
        )


class CalculationTests(DashboardTestCase):
    def test_summary(self):
        result = calculations.summary(
            self.asha, date(2026, 3, 1), date(2026, 3, 31), today=date(2026, 3, 10)
        )
        self.assertEqual(
            result,
            {
                "income": 0,
                "expenses": 1000,
                "savings": -1000,
                "balance": 22000,  # 35000 - 12000 - 1000: includes January
                "month_expenses": 1000,
                "today_expenses": 1000,
            },
        )

    def test_balance_ignores_records_after_the_period(self):
        result = calculations.summary(
            self.asha, date(2026, 1, 1), date(2026, 1, 31), today=date(2026, 3, 10)
        )
        self.assertEqual(result["balance"], 23000)

    def test_months_without_records_are_shown_as_zero(self):
        self.assertEqual(
            calculations.monthly_comparison(self.asha, date(2026, 1, 1), date(2026, 3, 31)),
            [
                {"label": "Jan 2026", "income": 35000, "expenses": 12000},
                {"label": "Feb 2026", "income": 0, "expenses": 0},
                {"label": "Mar 2026", "income": 0, "expenses": 1000},
            ],
        )

    def test_trend_is_daily_for_short_periods_and_monthly_for_long_ones(self):
        daily = calculations.expense_trend(self.asha, date(2026, 3, 9), date(2026, 3, 11))
        self.assertEqual(daily["unit"], "day")
        self.assertEqual([point["total"] for point in daily["points"]], [0, 1000, 0])

        monthly = calculations.expense_trend(self.asha, date(2026, 1, 1), date(2026, 3, 31))
        self.assertEqual(monthly["unit"], "month")
        self.assertEqual([p["total"] for p in monthly["points"]], [12000, 0, 1000])

    def test_categories_are_grouped_and_largest_first(self):
        rows = calculations.spending_by_category(
            self.asha, date(2026, 1, 1), date(2026, 3, 31)
        )
        self.assertEqual(
            [(row["name"], row["total"]) for row in rows], [("Rent", 12000), ("Food", 1000)]
        )
        self.assertEqual(sum(row["percent"] for row in rows), 100)


class DashboardPageTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.asha)

    def get(self, **query):
        return self.client.get(reverse("dashboard:home"), query)

    def test_custom_period_updates_cards_and_charts(self):
        response = self.get(period="custom", date_from="2026-01-01", date_to="2026-01-31")
        self.assertEqual(response.context["summary"]["expenses"], 12000)
        self.assertEqual(response.context["chart_data"]["income"], 35000)
        self.assertContains(response, "₹23,000.00")

    def test_wrong_dates_show_an_error_and_fall_back_to_this_month(self):
        for query in [
            {"date_from": "2026-02-01", "date_to": "2026-01-01"},
            {"date_from": "2026-02-01"},
            {"date_from": "rubbish", "date_to": "2026-01-01"},
            {"date_from": "2026-01-01", "date_to": "9999-12-31"},
        ]:
            with self.subTest(query=query):
                response = self.get(period="custom", **query)
                self.assertTrue(response.context["form"].errors)
                self.assertEqual(response.context["period"], Period.THIS_MONTH)

    def test_unknown_period_falls_back_to_this_month(self):
        self.assertEqual(self.get(period="nonsense").context["period"], Period.THIS_MONTH)

    def test_empty_period_shows_a_helpful_message(self):
        response = self.get(period="custom", date_from="2020-01-01", date_to="2020-01-31")
        self.assertContains(response, "No income or expenses in this period.")

    def test_html_in_a_category_name_cannot_run(self):
        self.asha.expense_categories.filter(name="Rent").update(name="</script><b>x")
        response = self.get(period="custom", date_from="2026-01-01", date_to="2026-01-31")
        self.assertNotContains(response, "</script><b>x")


class HealthTests(TestCase):
    def test_health_is_ok_when_database_answers(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database"], "ok")

    def test_health_fails_when_database_is_down(self):
        with patch("config.views.connection.cursor", side_effect=DatabaseError):
            response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 503)
