"""Tests for: python manage.py generate_fake_data"""
import datetime
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.budgets.models import Budget
from apps.expenses.models import Expense, ExpenseCategory
from apps.income.models import Income, IncomeCategory

User = get_user_model()


@override_settings(DEBUG=True, DEMO_PASSWORD="a-Test-pass-123")
class GenerateFakeDataTests(TestCase):
    def setUp(self):
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.real_expense = Expense.objects.create(
            user=self.asha, title="Real dinner", amount=500, date=timezone.localdate(),
            category=self.asha.expense_categories.get(name="Food"),
        )

    def run_command(self, *args):
        output = StringIO()
        call_command("generate_fake_data", *args, stdout=output)
        return output.getvalue()

    def test_creates_enough_valid_data(self):
        output = self.run_command()
        demo_users = User.objects.filter(is_demo=True)
        expenses = Expense.objects.filter(user__is_demo=True)
        incomes = Income.objects.filter(user__is_demo=True)
        self.assertEqual(demo_users.count(), 5)
        self.assertGreaterEqual(expenses.count(), 500)
        self.assertGreaterEqual(incomes.count(), 100)
        self.assertIn("Done.", output)

        for user in demo_users:
            self.assertTrue(user.check_password("a-Test-pass-123"))
            self.assertFalse(user.is_staff or user.is_superuser)
            self.assertTrue(user.budgets.exists())

        # bulk_create skips validation, so check every record here instead.
        for record in [*expenses.select_related("category"), *incomes, *Budget.objects.all()]:
            record.full_clean(validate_unique=False, validate_constraints=False)

        today = timezone.localdate()
        year_ago = today - datetime.timedelta(days=365)
        dates = expenses.order_by("date").values_list("date", flat=True)
        self.assertGreaterEqual(dates.first(), year_ago)
        self.assertLess(dates.first(), year_ago + datetime.timedelta(days=35))
        self.assertGreater(dates.last(), today - datetime.timedelta(days=35))

    def test_running_twice_adds_nothing(self):
        self.run_command()
        count = Expense.objects.count()
        self.assertIn("already has data", self.run_command())
        self.assertEqual(Expense.objects.count(), count)
        self.assertEqual(User.objects.filter(is_demo=True).count(), 5)

    def test_clear_replaces_demo_data_but_keeps_real_data(self):
        self.run_command()
        old_ids = set(User.objects.filter(is_demo=True).values_list("pk", flat=True))
        real_before = (ExpenseCategory.objects.filter(user=self.asha).count(), IncomeCategory.objects.count())

        self.run_command("--clear")
        new_ids = set(User.objects.filter(is_demo=True).values_list("pk", flat=True))
        self.assertEqual(len(new_ids), 5)
        self.assertFalse(old_ids & new_ids)

        self.assertEqual(self.asha.expenses.get(), self.real_expense)
        real_after = (ExpenseCategory.objects.filter(user=self.asha).count(), IncomeCategory.objects.count())
        self.assertEqual(real_before, real_after)

    def test_real_user_with_a_demo_name_stops_the_command(self):
        for username, email in [
            ("demo_user3", "someone@example.com"),
            ("someone", "demo_user3@example.com"),
        ]:
            with self.subTest(username=username):
                person = User.objects.create_user(username, email)
                with self.assertRaisesMessage(CommandError, username):
                    self.run_command("--clear")
                self.assertTrue(User.objects.filter(pk=person.pk).exists())
                self.assertFalse(User.objects.filter(is_demo=True).exists())
                person.delete()

    def test_refuses_to_run_in_production_or_without_a_password(self):
        for wrong in [{"DEBUG": False}, {"DEMO_PASSWORD": ""}]:
            with self.subTest(settings=wrong), override_settings(**wrong):
                with self.assertRaises(CommandError):
                    self.run_command("--clear")
        self.assertFalse(User.objects.filter(is_demo=True).exists())

    def test_nobody_can_mark_an_account_as_demo_through_a_form(self):
        self.client.force_login(self.asha)
        self.client.post("/accounts/profile/", {"email": "asha@example.com", "is_demo": "on"})
        self.asha.refresh_from_db()
        self.assertFalse(self.asha.is_demo)
