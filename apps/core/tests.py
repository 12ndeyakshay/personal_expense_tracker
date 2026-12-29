from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.templatetags.money_tags import money
from apps.expenses.models import Expense


class MoneyFilterTests(SimpleTestCase):
    def test_indian_number_format(self):
        for value, expected in [
            (None, "₹0.00"),
            (Decimal("299"), "₹299.00"),
            (Decimal("1250.5"), "₹1,250.50"),
            (Decimal("125000"), "₹1,25,000.00"),
            (Decimal("12345678.90"), "₹1,23,45,678.90"),
            (Decimal("-1500"), "-₹1,500.00"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(money(value), expected)


class SecurityTests(TestCase):
    def setUp(self):
        self.asha = get_user_model().objects.create_user("asha", "asha@example.com")

    def test_forms_without_a_csrf_token_are_refused(self):
        # The normal test client skips this check, so ask for it.
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.asha)
        for name in ["expenses:add", "income:add", "budgets:add", "accounts:logout"]:
            with self.subTest(page=name):
                self.assertEqual(client.post(reverse(name)).status_code, 403)

    def test_private_pages_are_not_kept_by_the_browser(self):
        self.client.force_login(self.asha)
        response = self.client.get(reverse("expenses:list"))
        self.assertIn("no-store", response["Cache-Control"])

    def test_every_section_needs_a_login(self):
        for name in ["dashboard:home", "expenses:list", "expenses:add", "income:list",
                     "categories:list", "budgets:list", "reports:page"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertIn(reverse("accounts:login"), response["Location"])

    def test_missing_page_is_friendly(self):
        response = self.client.get("/no-such-page/")
        self.assertContains(response, "Page not found", status_code=404)


class AdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.boss = User.objects.create_superuser("boss", "boss@example.com")
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.client.force_login(self.boss)

    def add_expense(self, category):
        return self.client.post(
            reverse("admin:expenses_expense_add"),
            {
                "user": self.asha.pk,
                "category": category.pk,
                "title": "Petrol",
                "amount": "1500",
                "date": timezone.localdate().isoformat(),
                "payment_method": "cash",
            },
        )

    def test_list_and_add_pages_open(self):
        for model in [
            "expenses_expense",
            "expenses_expensecategory",
            "income_income",
            "income_incomecategory",
            "budgets_budget",
        ]:
            for page in ["changelist", "add"]:
                with self.subTest(model=model, page=page):
                    response = self.client.get(reverse(f"admin:{model}_{page}"))
                    self.assertEqual(response.status_code, 200)

    def test_expense_can_be_added_and_listed(self):
        self.add_expense(self.asha.expense_categories.get(name="Transportation"))
        self.assertEqual(Expense.objects.get().user, self.asha)
        response = self.client.get(reverse("admin:expenses_expense_changelist"))
        self.assertContains(response, "Petrol")

    def test_mixing_up_two_users_is_rejected(self):
        response = self.add_expense(self.boss.expense_categories.first())
        self.assertContains(response, "Choose one of your own categories.")
        self.assertFalse(Expense.objects.exists())
