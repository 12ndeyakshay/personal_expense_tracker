import datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import RestrictedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .defaults import DEFAULT_EXPENSE_CATEGORIES
from .models import Expense, ExpenseCategory


class ExpenseTestCase(TestCase):
    """Creates two users, so every test can check that their data stays apart."""

    def setUp(self):
        User = get_user_model()
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.ravi = User.objects.create_user("ravi", "ravi@example.com")
        self.food = self.asha.expense_categories.get(name="Food")

    def build_expense(self, **changes):
        """Return an unsaved, valid expense with the given changes applied."""
        values = {
            "user": self.asha,
            "category": self.food,
            "title": "Restaurant Dinner",
            "amount": Decimal("850.00"),
            "date": timezone.localdate(),
        }
        return Expense(**(values | changes))


class ExpenseCategoryTests(ExpenseTestCase):
    def test_new_user_gets_valid_default_categories(self):
        categories = self.asha.expense_categories.all()
        self.assertEqual(len(categories), len(DEFAULT_EXPENSE_CATEGORIES))
        for category in categories:
            category.full_clean()  # Raises an error if an icon or color is wrong

    def test_saving_a_user_again_adds_no_more_categories(self):
        self.asha.save()
        self.assertEqual(
            self.asha.expense_categories.count(), len(DEFAULT_EXPENSE_CATEGORIES)
        )

    def test_same_name_is_rejected_even_in_other_letter_case(self):
        with self.assertRaises(ValidationError):
            ExpenseCategory(user=self.asha, name="FOOD").full_clean()

    def test_unsafe_icon_and_color_are_rejected(self):
        category = ExpenseCategory(
            user=self.asha, name="New", icon='bi-x" onclick="', color="red;"
        )
        with self.assertRaises(ValidationError) as caught:
            category.full_clean()
        self.assertEqual(set(caught.exception.message_dict), {"icon", "color"})

    def test_category_in_use_cannot_be_deleted(self):
        self.build_expense().save()
        with self.assertRaises(RestrictedError):
            self.food.delete()

    def test_unused_category_can_be_deleted(self):
        self.food.delete()
        self.assertFalse(self.asha.expense_categories.filter(name="Food").exists())


class ExpenseModelTests(ExpenseTestCase):
    def assert_invalid(self, field, **changes):
        with self.assertRaises(ValidationError) as caught:
            self.build_expense(**changes).full_clean()
        self.assertIn(field, caught.exception.message_dict)

    def test_valid_expense_is_accepted(self):
        self.build_expense().full_clean()

    def test_zero_and_negative_amounts_are_rejected(self):
        self.assert_invalid("amount", amount=Decimal("0"))
        self.assert_invalid("amount", amount=Decimal("-5"))

    def test_database_itself_rejects_negative_amounts(self):
        with self.assertRaises(IntegrityError):
            self.build_expense(amount=Decimal("-5")).save()

    def test_future_and_ancient_dates_are_rejected(self):
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        self.assert_invalid("date", date=tomorrow)
        self.assert_invalid("date", date=datetime.date(202, 1, 1))

    def test_another_users_category_is_rejected(self):
        self.assert_invalid(
            "category", category=self.ravi.expense_categories.get(name="Food")
        )

    def test_deleting_a_user_removes_only_their_records(self):
        self.build_expense().save()
        self.build_expense(
            user=self.ravi, category=self.ravi.expense_categories.get(name="Food")
        ).save()
        self.asha.delete()
        self.assertEqual([e.user for e in Expense.objects.all()], [self.ravi])


class ExpensePageTests(ExpenseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.asha)
        self.ravis_expense = Expense.objects.create(
            user=self.ravi,
            category=self.ravi.expense_categories.get(name="Food"),
            title="Secret dinner",
            amount=Decimal("999"),
            date=timezone.localdate(),
        )

    def form_data(self, **changes):
        return {
            "title": "Petrol",
            "amount": "1500.50",
            "category": self.food.pk,
            "date": timezone.localdate().isoformat(),
            "payment_method": "cash",
        } | changes

    def titles(self, **filters):
        """Return the titles the list page shows for these filters."""
        response = self.client.get(reverse("expenses:list"), filters)
        return [expense.title for expense in response.context["page_obj"]]

    def test_add(self):
        response = self.client.post(reverse("expenses:add"), self.form_data())
        self.assertRedirects(response, reverse("expenses:list"))
        self.assertEqual(self.asha.expenses.get().amount, Decimal("1500.50"))

    def test_submitted_user_id_is_ignored(self):
        self.client.post(reverse("expenses:add"), self.form_data(user=self.ravi.pk))
        self.assertEqual(self.asha.expenses.count(), 1)
        self.assertEqual(self.ravi.expenses.count(), 1)

    def test_bad_values_are_rejected(self):
        ravis_category = self.ravis_expense.category.pk
        tomorrow = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        for change in [
            {"category": ravis_category}, {"amount": "-5"}, {"date": tomorrow}, {"title": ""},
        ]:
            with self.subTest(change=change):
                response = self.client.post(
                    reverse("expenses:add"), self.form_data(**change)
                )
                self.assertEqual(list(response.context["form"].errors), list(change))
        self.assertFalse(self.asha.expenses.exists())

    def test_edit(self):
        expense = self.build_expense()
        expense.save()
        url = reverse("expenses:edit", args=[expense.pk])
        # The browser's date box stays empty unless the date looks like this.
        self.assertContains(self.client.get(url), f'value="{expense.date.isoformat()}"')
        self.client.post(url, self.form_data(title="Diesel"))
        expense.refresh_from_db()
        self.assertEqual(expense.title, "Diesel")

    def test_delete_happens_only_after_confirming(self):
        expense = self.build_expense()
        expense.save()
        url = reverse("expenses:delete", args=[expense.pk])
        self.assertContains(self.client.get(url), "cannot be undone")
        self.assertTrue(self.asha.expenses.exists())
        self.assertRedirects(self.client.post(url), reverse("expenses:list"))
        self.assertFalse(self.asha.expenses.exists())

    def test_another_users_expense_cannot_be_reached(self):
        for page in ["edit", "delete"]:
            url = reverse(f"expenses:{page}", args=[self.ravis_expense.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.form_data()).status_code, 404)
        self.ravis_expense.refresh_from_db()
        self.assertEqual(self.ravis_expense.title, "Secret dinner")
        self.assertEqual(self.titles(), [])

    def test_search_filter_and_sort(self):
        rent = self.asha.expense_categories.get(name="Rent")
        self.build_expense(title="Pizza", amount=300, notes="With Meera",
                           date=datetime.date(2026, 1, 10)).save()
        self.build_expense(title="Flat", amount=12000, category=rent, payment_method="cash",
                           date=datetime.date(2026, 2, 1)).save()
        self.assertEqual(self.titles(), ["Flat", "Pizza"])
        self.assertEqual(self.titles(sort="amount"), ["Pizza", "Flat"])
        self.assertEqual(self.titles(sort="date"), ["Pizza", "Flat"])
        self.assertEqual(self.titles(q="meera"), ["Pizza"])
        self.assertEqual(self.titles(category=rent.pk), ["Flat"])
        self.assertEqual(self.titles(payment_method="cash"), ["Flat"])
        self.assertEqual(self.titles(date_from="2026-02-01"), ["Flat"])
        self.assertEqual(self.titles(date_to="2026-01-31"), ["Pizza"])

    def test_wrong_filters_show_an_error(self):
        self.build_expense().save()
        for filters in [
            {"category": self.ravis_expense.category.pk},
            {"date_from": "2026-02-01", "date_to": "2026-01-01"},
            {"sort": "user__password"},
        ]:
            with self.subTest(filters=filters):
                self.assertEqual(self.titles(**filters), [])

    def test_pages_keep_the_filters_and_the_full_total(self):
        for _ in range(16):
            self.build_expense(amount=10).save()
        response = self.client.get(reverse("expenses:list"), {"q": "dinner"})
        self.assertEqual(len(response.context["page_obj"]), 15)
        self.assertEqual(response.context["total"], 160)
        self.assertContains(response, "?q=dinner&amp;page=2")
        self.assertEqual(len(self.titles(q="dinner", page=2)), 1)


class CategoryPageTests(ExpenseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.asha)
        self.rent = self.asha.expense_categories.get(name="Rent")
        self.delete_url = reverse("categories:delete", args=[self.food.pk])

    def form_data(self, **changes):
        return {"name": "Pets", "color": "#123456", "icon": "bi-gift"} | changes

    def test_add_and_edit(self):
        self.client.post(reverse("categories:add"), self.form_data())
        pets = self.asha.expense_categories.get(name="Pets")
        self.client.post(
            reverse("categories:edit", args=[pets.pk]), self.form_data(name="pets")
        )
        pets.refresh_from_db()
        self.assertEqual(pets.name, "pets")

    def test_default_icon_is_preselected(self):
        form = self.client.get(reverse("categories:add")).context["form"]
        self.assertEqual(form["icon"].value(), "bi-tag")

    def test_duplicate_name_shows_an_error(self):
        response = self.client.post(
            reverse("categories:add"), self.form_data(name="fOOD")
        )
        self.assertContains(response, "You already have a category with this name.")

    def test_unknown_icon_is_rejected(self):
        response = self.client.post(
            reverse("categories:add"), self.form_data(icon='"><script>')
        )
        self.assertIn("icon", response.context["form"].errors)

    def test_list_shows_spending(self):
        self.build_expense(amount=100).save()
        self.build_expense(amount=50, date=datetime.date(2020, 1, 1)).save()
        response = self.client.get(reverse("categories:list"))
        names = [category.name for category in response.context["categories"]]
        self.assertEqual(names, sorted(names))
        food = next(c for c in response.context["categories"] if c.name == "Food")
        self.assertEqual((food.expense_count, food.month_total, food.total), (2, 100, 150))

    def test_unused_category_is_deleted(self):
        self.assertRedirects(self.client.post(self.delete_url), reverse("categories:list"))
        self.assertFalse(ExpenseCategory.objects.filter(pk=self.food.pk).exists())

    def test_used_category_needs_a_new_home_for_its_expenses(self):
        expense = self.build_expense()
        expense.save()
        ravis_rent = self.ravi.expense_categories.get(name="Rent")
        for bad_choice in ["", self.food.pk, ravis_rent.pk]:
            with self.subTest(choice=bad_choice):
                self.client.post(self.delete_url, {"new_category": bad_choice})
                self.assertTrue(ExpenseCategory.objects.filter(pk=self.food.pk).exists())

        self.client.post(self.delete_url, {"new_category": self.rent.pk})
        expense.refresh_from_db()
        self.assertEqual(expense.category, self.rent)
        self.assertFalse(ExpenseCategory.objects.filter(pk=self.food.pk).exists())

    def test_failed_delete_leaves_the_expenses_where_they_were(self):
        expense = self.build_expense()
        expense.save()
        with patch.object(
            ExpenseCategory, "delete", side_effect=RestrictedError("in use", set())
        ):
            response = self.client.post(self.delete_url, {"new_category": self.rent.pk})
        self.assertRedirects(response, self.delete_url)
        expense.refresh_from_db()
        self.assertEqual(expense.category, self.food)

    def test_another_users_category_cannot_be_reached(self):
        ravis_food = self.ravi.expense_categories.get(name="Food")
        for page in ["edit", "delete"]:
            url = reverse(f"categories:{page}", args=[ravis_food.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.form_data()).status_code, 404)
        self.assertTrue(ExpenseCategory.objects.filter(pk=ravis_food.pk).exists())
