from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Income, IncomeCategory


class IncomeModelTests(TestCase):
    def test_default_categories_exist_and_are_valid(self):
        names = set(IncomeCategory.objects.values_list("name", flat=True))
        self.assertEqual(
            names,
            {"Salary", "Freelancing", "Business", "Investment", "Interest", "Other"},
        )
        for category in IncomeCategory.objects.all():
            category.full_clean()

    def test_income_is_saved_and_protects_its_category(self):
        user = get_user_model().objects.create_user("asha", "asha@example.com")
        salary = IncomeCategory.objects.get(name="Salary")
        income = Income(
            user=user,
            category=salary,
            title="Monthly Salary",
            amount=Decimal("35000.00"),
            date=timezone.localdate(),
        )
        income.full_clean()
        income.save()
        self.assertEqual(user.incomes.get().amount, Decimal("35000.00"))
        with self.assertRaises(ProtectedError):
            salary.delete()


class IncomePageTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.ravi = User.objects.create_user("ravi", "ravi@example.com")
        self.client.force_login(self.asha)
        self.salary = IncomeCategory.objects.get(name="Salary")

    def form_data(self, **changes):
        return {
            "title": "Monthly Salary",
            "amount": "35000",
            "category": self.salary.pk,
            "date": timezone.localdate().isoformat(),
            "payment_method": "net_banking",
        } | changes

    def test_add_list_edit_and_delete(self):
        self.client.post(reverse("income:add"), self.form_data())
        income = self.asha.incomes.get()
        self.assertContains(self.client.get(reverse("income:list")), "₹35,000.00")

        self.client.post(
            reverse("income:edit", args=[income.pk]), self.form_data(amount="36000")
        )
        income.refresh_from_db()
        self.assertEqual(income.amount, 36000)

        self.client.post(reverse("income:delete", args=[income.pk]))
        self.assertFalse(self.asha.incomes.exists())

    def test_another_users_income_cannot_be_reached(self):
        income = Income.objects.create(
            user=self.ravi, category=self.salary, title="Secret bonus",
            amount=3000, date=timezone.localdate(),
        )
        for page in ["edit", "delete"]:
            url = reverse(f"income:{page}", args=[income.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.form_data()).status_code, 404)
        income.refresh_from_db()
        self.assertEqual(income.title, "Secret bonus")
        self.assertNotContains(self.client.get(reverse("income:list")), "Secret bonus")
