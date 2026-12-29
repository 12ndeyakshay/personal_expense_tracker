import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.expenses.models import Expense

from .calculations import budget_progress
from .models import Budget


class BudgetModelTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.ravi = User.objects.create_user("ravi", "ravi@example.com")

    def save_budget(self, day=15, category=None):
        budget = Budget(
            user=self.asha,
            category=category,
            month=datetime.date(2026, 3, day),
            amount=Decimal("20000"),
        )
        budget.full_clean()
        budget.save()
        return budget

    def test_month_is_stored_as_the_first_day(self):
        self.assertEqual(self.save_budget().month, datetime.date(2026, 3, 1))

    def test_only_one_total_budget_per_month(self):
        self.save_budget(day=1)
        with self.assertRaises(ValidationError):
            self.save_budget(day=20)

    def test_total_and_category_budgets_can_share_a_month(self):
        self.save_budget()
        self.save_budget(category=self.asha.expense_categories.get(name="Food"))
        self.assertEqual(self.asha.budgets.count(), 2)

    def test_another_users_category_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.save_budget(category=self.ravi.expense_categories.get(name="Food"))


class BudgetTestCase(TestCase):
    month = datetime.date(2026, 3, 1)

    def setUp(self):
        User = get_user_model()
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.ravi = User.objects.create_user("ravi", "ravi@example.com")
        self.client.force_login(self.asha)

    def add_budget(self, amount, category=None, user=None):
        user = user or self.asha
        if category:
            category = user.expense_categories.get(name=category)
        return Budget.objects.create(
            user=user, month=self.month, amount=Decimal(amount), category=category
        )

    def spend(self, amount, category="Food", day=datetime.date(2026, 3, 10), user=None):
        user = user or self.asha
        return Expense.objects.create(
            user=user, title=category, amount=Decimal(amount), date=day,
            category=user.expense_categories.get(name=category),
        )


class BudgetCalculationTests(BudgetTestCase):
    def test_total_and_category_budgets(self):
        self.add_budget(1000, "Food")
        self.add_budget(20000)
        self.spend(250)
        self.spend(12000, "Rent")
        total, food = budget_progress(self.asha, self.month)
        self.assertEqual((total.spent, total.remaining, total.percent), (12250, 7750, 61.25))
        self.assertEqual((food.spent, food.remaining, food.percent), (250, 750, 25))

    def test_only_own_expenses_of_that_month_count(self):
        self.add_budget(1000)
        self.spend(100, day=datetime.date(2026, 3, 1))
        self.spend(100, day=datetime.date(2026, 3, 31))
        self.spend(500, day=datetime.date(2026, 2, 28))
        self.spend(500, day=datetime.date(2026, 4, 1))
        self.spend(500, user=self.ravi)
        self.assertEqual(budget_progress(self.asha, self.month)[0].spent, 200)

    def test_status_changes_at_80_and_above_100_percent(self):
        budget = self.add_budget(1000)
        for spent, status, width in [
            ("0", "ok", 0),
            ("799.99", "ok", 79),
            ("800", "warning", 80),
            ("1000", "warning", 100),
            ("1000.01", "exceeded", 100),
        ]:
            with self.subTest(spent=spent):
                Expense.objects.all().delete()
                if spent != "0":
                    self.spend(spent)
                progress = budget_progress(self.asha, self.month)[0]
                self.assertEqual((progress.status, progress.bar_width), (status, width))
        self.assertEqual(budget.amount, 1000)


class BudgetPageTests(BudgetTestCase):
    list_url = "/budgets/?month=2026-03"

    def form_data(self, **changes):
        return {"month": "2026-03", "category": "", "amount": "5000"} | changes

    def test_add_edit_and_delete(self):
        self.assertRedirects(
            self.client.post(reverse("budgets:add"), self.form_data()), self.list_url
        )
        budget = self.asha.budgets.get()
        self.assertEqual((budget.month, budget.category), (self.month, None))

        edit_url = reverse("budgets:edit", args=[budget.pk])
        edit_page = self.client.get(edit_url)
        self.assertContains(edit_page, 'value="2026-03"')
        self.assertEqual(edit_page.context["cancel_url"], self.list_url)
        self.assertNotContains(edit_page, "(optional)")
        self.client.post(edit_url, self.form_data(amount="6000"))
        budget.refresh_from_db()
        self.assertEqual(budget.amount, 6000)

        delete_url = reverse("budgets:delete", args=[budget.pk])
        self.assertRedirects(self.client.post(delete_url), self.list_url)
        self.assertFalse(self.asha.budgets.exists())

    def test_bad_values_are_rejected(self):
        self.add_budget(1000)
        ravis_food = self.ravi.expense_categories.get(name="Food").pk
        for change, field in [
            ({}, "__all__"),  # A second total budget for the same month
            ({"category": ravis_food}, "category"),
            ({"amount": "0", "month": "2026-04"}, "amount"),
            ({"month": "March"}, "month"),
            ({"month": "9999-12"}, "month"),
        ]:
            with self.subTest(change=change):
                response = self.client.post(
                    reverse("budgets:add"), self.form_data(**change)
                )
                self.assertIn(field, response.context["form"].errors)
        self.assertEqual(self.asha.budgets.count(), 1)

    def test_another_users_budget_cannot_be_reached(self):
        budget = self.add_budget(7777, user=self.ravi)
        for page in ["edit", "delete"]:
            url = reverse(f"budgets:{page}", args=[budget.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.form_data()).status_code, 404)
        budget.refresh_from_db()
        self.assertEqual(budget.amount, 7777)
        self.assertNotContains(self.client.get(self.list_url), "7,777")

    def test_wrong_month_in_the_address_shows_the_current_month(self):
        for month in ["", "rubbish", "0001-01", "9999-12"]:
            with self.subTest(month=month):
                response = self.client.get(reverse("budgets:list"), {"month": month})
                self.assertContains(response, "No budgets for")

    def test_dashboard_shows_the_budget_alert(self):
        self.add_budget(1000, "Food")
        self.spend(1500)
        response = self.client.get(
            reverse("dashboard:home"),
            {"period": "custom", "date_from": "2026-03-01", "date_to": "2026-03-31"},
        )
        self.assertContains(response, "Budget exceeded by ₹500.00")


class ExpenseAlertTests(BudgetTestCase):
    def add_expense(self, amount, category="Food"):
        response = self.client.post(
            reverse("expenses:add"),
            {
                "title": "Test", "amount": amount, "date": "2026-03-10",
                "payment_method": "cash",
                "category": self.asha.expense_categories.get(name=category).pk,
            },
            follow=True,
        )
        return [str(message) for message in response.context["messages"]]

    def test_messages_when_a_budget_runs_out(self):
        self.add_budget(1000, "Food")
        self.assertEqual(self.add_expense(500), ["Expense added."])
        self.assertIn(
            "Food budget for March 2026 is almost used up: ₹100.00 left.",
            self.add_expense(400),
        )
        self.assertIn(
            "Food budget for March 2026 exceeded by ₹200.00.", self.add_expense(300)
        )
        # An expense in another category does not affect the Food budget.
        self.assertEqual(self.add_expense(50, "Travel"), ["Expense added."])
