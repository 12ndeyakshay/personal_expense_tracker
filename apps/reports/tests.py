import csv
import io
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.expenses.models import Expense
from apps.income.models import Income, IncomeCategory

from .builders import ReportType, build_report


class ReportTestCase(TestCase):
    """Asha has records in 2025 and 2026; Ravi's must never show up."""

    def setUp(self):
        User = get_user_model()
        self.asha = User.objects.create_user("asha", "asha@example.com")
        self.ravi = User.objects.create_user("ravi", "ravi@example.com")
        self.client.force_login(self.asha)
        self.add_expense(self.asha, "Rent", 12000, date(2025, 12, 31))
        self.add_expense(self.asha, "Food", 600, date(2026, 1, 1))
        self.add_expense(self.asha, "Food", 150, date(2026, 1, 1))
        self.add_expense(self.asha, "Travel", 250, date(2026, 3, 9))
        self.add_income(self.asha, "Monthly Salary", 35000, date(2026, 1, 1))
        self.add_expense(self.ravi, "Food", 77777, date(2026, 1, 1))
        self.add_income(self.ravi, "Ravi's salary", 88888, date(2026, 1, 1))

    def add_expense(self, user, category, amount, day):
        Expense.objects.create(
            user=user, title=category, amount=Decimal(amount), date=day,
            category=user.expense_categories.get(name=category),
        )

    def add_income(self, user, title, amount, day):
        Income.objects.create(
            user=user, title=title, amount=Decimal(amount), date=day,
            category=IncomeCategory.objects.get(name="Salary"),
        )

    def build(self, report_type, start=date(2025, 12, 1), end=date(2026, 3, 31)):
        return build_report(report_type, self.asha, start, end)


class ReportNumberTests(ReportTestCase):
    def test_expense_reports_group_by_day_week_month_and_year(self):
        for report_type, rows in [
            (ReportType.DAILY, [
                [date(2025, 12, 31), 1, 12000], [date(2026, 1, 1), 2, 750],
                [date(2026, 3, 9), 1, 250],
            ]),
            # 31 December and 1 January fall in the week of Monday 29 December.
            (ReportType.WEEKLY, [[date(2025, 12, 29), 3, 12750], [date(2026, 3, 9), 1, 250]]),
            (ReportType.MONTHLY, [
                [date(2025, 12, 1), 1, 12000], [date(2026, 1, 1), 2, 750],
                [date(2026, 3, 1), 1, 250],
            ]),
            (ReportType.YEARLY, [[date(2025, 1, 1), 1, 12000], [date(2026, 1, 1), 3, 1000]]),
        ]:
            with self.subTest(report=report_type):
                report = self.build(report_type)
                self.assertEqual(report.rows, rows)
                self.assertEqual(report.totals, ["Total", 4, 13000])

    def test_date_range_limits_the_report(self):
        report = self.build(ReportType.DAILY, date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(report.rows, [[date(2026, 1, 1), 2, 750]])

    def test_category_report(self):
        report = self.build(ReportType.CATEGORY, start=date(2026, 1, 1))
        self.assertEqual(report.rows, [["Food", 75, 750], ["Travel", 25, 250]])

    def test_income_report(self):
        report = self.build(ReportType.INCOME)
        self.assertEqual(
            report.rows, [[date(2026, 1, 1), "Monthly Salary", "Salary", "UPI", 35000]]
        )
        self.assertEqual(report.totals[-1], 35000)

    def test_savings_report_includes_empty_months(self):
        report = self.build(ReportType.SAVINGS)
        self.assertEqual(
            report.rows,
            [
                [date(2025, 12, 1), 0, 12000, -12000],
                [date(2026, 1, 1), 35000, 750, 34250],
                [date(2026, 2, 1), 0, 0, 0],
                [date(2026, 3, 1), 0, 250, -250],
            ],
        )
        self.assertEqual(report.totals, ["Total", 35000, 13000, 22000])


class ReportPageTests(ReportTestCase):
    dates = {"period": "custom", "date_from": "2025-12-01", "date_to": "2026-03-31"}

    def page(self, **query):
        return self.client.get(reverse("reports:page"), query)

    def download(self, file_format, **query):
        return self.client.get(
            reverse("reports:export", args=[file_format]), self.dates | query
        )

    def csv_rows(self, **query):
        content = self.download("csv", **query).content.decode("utf-8-sig")
        return list(csv.reader(io.StringIO(content)))

    def test_every_report_opens_and_downloads(self):
        for report_type in ReportType.values:
            with self.subTest(report=report_type):
                self.assertEqual(self.page(type=report_type, **self.dates).status_code, 200)
                self.assertGreater(len(self.csv_rows(type=report_type)), 2)
                self.assertEqual(self.download("excel", type=report_type).status_code, 200)

    def test_page_shows_indian_amounts(self):
        self.assertContains(self.page(type="savings", **self.dates), "-₹12,000.00")

    def test_empty_period_and_wrong_input(self):
        empty = {"period": "custom", "date_from": "2020-01-01", "date_to": "2020-01-31"}
        for report_type in ReportType.values:
            self.assertContains(self.page(type=report_type, **empty), "No records in this period")
        self.assertEqual(self.page(type="nonsense").context["report_type"], "monthly")
        backwards = self.dates | {"date_to": "2020-01-01"}
        self.assertTrue(self.page(**backwards).context["form"].errors)
        response = self.client.get(reverse("reports:export", args=["csv"]), backwards)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.download("pdf").status_code, 404)

    def test_csv_file(self):
        response = self.download("csv", type="monthly")
        self.assertIn("monthly-report_2025-12-01_to_2026-03-31.csv",
                      response["Content-Disposition"])
        self.assertEqual(
            self.csv_rows(type="monthly"),
            [
                ["Month", "Expenses", "Total"],
                ["2025-12", "1", "12000.00"],
                ["2026-01", "2", "750.00"],
                ["2026-03", "1", "250.00"],
                ["Total", "4", "13000.00"],
            ],
        )

    def test_excel_file(self):
        sheet = load_workbook(io.BytesIO(self.download("excel", type="monthly").content)).active
        self.assertEqual([c.value for c in sheet[1]], ["Month", "Expenses", "Total"])
        self.assertEqual(sheet["A2"].value.date(), date(2025, 12, 1))
        self.assertEqual([c.value for c in sheet[5]], ["Total", 4, 13000])

    def test_negative_amounts_keep_their_minus_sign(self):
        self.assertEqual(self.csv_rows(type="savings")[1][1:], ["0.00", "12000.00", "-12000.00"])
        sheet = load_workbook(
            io.BytesIO(self.download("excel", type="savings").content)
        ).active
        self.assertEqual(sheet["D2"].value, -12000)
        # Formats with several parts (split by ";") hide the minus sign.
        self.assertNotIn(";", sheet["D2"].number_format)

    def test_files_contain_only_own_records(self):
        self.assertNotIn("Ravi", str(self.csv_rows(type="income", user=self.ravi.pk)))
        self.client.logout()
        response = self.download("csv")
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_formulas_and_control_characters_are_harmless(self):
        self.add_income(self.asha, '=HYPERLINK("http://evil")', 1, date(2026, 2, 1))
        self.add_income(self.asha, "Odd\x07title", 1, date(2026, 2, 2))
        self.assertEqual(self.csv_rows(type="income")[2][1], '\'=HYPERLINK("http://evil")')
        sheet = load_workbook(
            io.BytesIO(self.download("excel", type="income").content)
        ).active
        self.assertEqual(sheet["B3"].data_type, "s")
        self.assertEqual(sheet["B4"].value, "Oddtitle")
