"""
Fills the database with invented data for testing and demonstrations.

    python manage.py generate_fake_data           Create the demo data once
    python manage.py generate_fake_data --clear   Delete it and create it afresh
"""
import datetime
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from faker import Faker

from apps.budgets.models import Budget
from apps.core.models import PaymentMethod
from apps.core.periods import next_month
from apps.expenses.models import Expense
from apps.income.models import Income, IncomeCategory

User = get_user_model()

# One entry per demo account: (username, monthly salary, monthly rent)
DEMO_USERS = [
    ("demo_user1", 35000, 9000),
    ("demo_user2", 48000, 12000),
    ("demo_user3", 62000, 15000),
    ("demo_user4", 40000, 10000),
    ("demo_user5", 75000, 18000),
]

# Everyday spending: (title, category, lowest amount, highest amount, how common)
EVERYDAY_EXPENSES = [
    ("Grocery Shopping", "Groceries", 400, 2200, 22),
    ("Fruits and Vegetables", "Groceries", 100, 500, 14),
    ("Restaurant Dinner", "Food", 400, 1500, 12),
    ("Lunch", "Food", 120, 350, 14),
    ("Tea and Snacks", "Food", 40, 200, 12),
    ("Petrol", "Transportation", 500, 1800, 10),
    ("Auto Rickshaw", "Transportation", 60, 300, 12),
    ("Metro Card Recharge", "Transportation", 200, 500, 6),
    ("Clothes", "Shopping", 700, 2500, 5),
    ("Household Items", "Shopping", 200, 1500, 6),
    ("Movie Tickets", "Entertainment", 300, 900, 6),
    ("Streaming Subscription", "Entertainment", 149, 499, 3),
    ("Medicines", "Healthcare", 100, 900, 5),
    ("Doctor Visit", "Healthcare", 400, 1200, 2),
    ("Books", "Education", 200, 1200, 3),
    ("Online Course", "Education", 499, 2000, 2),
    ("Weekend Trip", "Travel", 1500, 5000, 2),
    ("Gift", "Other", 300, 1500, 3),
]
EVERYDAY_PER_MONTH = (9, 15)  # Fewest and most everyday expenses in one month

BUDGET_CATEGORIES = ["Food", "Groceries", "Transportation", "Shopping"]

# UPI is listed more than once because it is used more often.
EVERYDAY_PAYMENTS = [
    PaymentMethod.UPI, PaymentMethod.UPI, PaymentMethod.UPI, PaymentMethod.CASH,
    PaymentMethod.CASH, PaymentMethod.CREDIT_CARD, PaymentMethod.DEBIT_CARD,
]


class Command(BaseCommand):
    help = "Create 5 demo users with invented income, expenses and budgets."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete the existing demo users and their data first. "
            "Real users are never touched.",
        )

    @transaction.atomic  # If anything fails, the database stays as it was.
    def handle(self, *args, **options):
        self.check_that_it_is_safe()
        self.fake = Faker("en_IN")
        self.random = self.fake.random

        # The last 12 months, ending today.
        self.today = timezone.localdate()
        self.start = self.today - datetime.timedelta(days=365)
        self.months = [self.start.replace(day=1)]
        while next_month(self.months[-1]) <= self.today:
            self.months.append(next_month(self.months[-1]))

        if options["clear"]:
            self.clear()

        for username, salary, rent in DEMO_USERS:
            user, created = self.get_or_create_user(username)
            if not created and (user.expenses.exists() or user.incomes.exists()):
                self.stdout.write(f"{username} already has data, so it was left alone.")
                continue
            self.create_expenses(user, rent)
            self.create_income(user, salary)
            self.create_budgets(user)
            self.stdout.write(f"{username} was filled with demo data.")

        self.print_summary()

    # --- Safety --------------------------------------------------------------

    def check_that_it_is_safe(self):
        if not settings.DEBUG:
            raise CommandError(
                "Demo accounts share a known password, so they are only allowed "
                "in development (DEBUG=True)."
            )
        if not settings.DEMO_PASSWORD:
            raise CommandError(
                "DEMO_PASSWORD is missing. Copy that line from .env.example to .env, "
                "then run: docker compose up -d"
            )
        # A real person may have registered one of our usernames or addresses.
        usernames = [username for username, _, _ in DEMO_USERS]
        taken = User.objects.filter(is_demo=False).filter(
            Q(username__in=usernames)
            | Q(email__in=[self.email_for(username) for username in usernames])
        )
        if taken.exists():
            names = ", ".join(user.username for user in taken)
            raise CommandError(
                f"Real accounts already use a demo username or email: {names}. "
                "Nothing was changed."
            )

    def clear(self):
        """Deleting a user also deletes that user's records and categories."""
        demo_users = User.objects.filter(is_demo=True)
        count = demo_users.count()
        demo_users.delete()
        self.stdout.write(f"Deleted {count} demo users and their data.")

    # --- Creating records ----------------------------------------------------

    @staticmethod
    def email_for(username):
        # example.com is reserved for examples, so no real person gets this mail.
        return f"{username}@example.com"

    def get_or_create_user(self, username):
        user = User.objects.filter(username=username, is_demo=True).first()
        if user:
            return user, False
        # Creating a user also creates the default categories (see signals.py).
        user = User.objects.create_user(
            username=username,
            email=self.email_for(username),
            password=settings.DEMO_PASSWORD,
            first_name=self.fake.first_name(),
            last_name="(Demo)",
            is_demo=True,
        )
        return user, True

    def in_range(self, day):
        return self.start <= day <= self.today

    def random_day(self, month):
        """Any day of the month. Some fall outside the 12 months; see in_range."""
        days = (next_month(month) - month).days
        return month + datetime.timedelta(days=self.random.randrange(days))

    def amount(self, lowest, highest):
        """A random whole number of rupees, as an exact Decimal."""
        return Decimal(self.random.randint(lowest, highest))

    def create_expenses(self, user, rent):
        categories = {category.name: category for category in user.expense_categories.all()}
        recharge, internet = self.random.choice([239, 299, 349]), self.random.choice([799, 999])
        weights = [common for *_, common in EVERYDAY_EXPENSES]
        expenses = []

        def add(title, category, amount, day, payment_method, description=""):
            if category not in categories:  # Renamed or deleted by a demo visitor
                categories[category], _ = user.expense_categories.get_or_create(name=category)
            if self.in_range(day):
                expenses.append(
                    Expense(
                        user=user, title=title, category=categories[category],
                        amount=Decimal(amount), date=day, payment_method=payment_method,
                        description=description,
                    )
                )

        for month in self.months:
            # Bills arrive every month, on about the same day.
            add("Rent", "Rent", rent, month.replace(day=3), PaymentMethod.NET_BANKING)
            add("Electricity Bill", "Electricity", self.amount(700, 2400),
                month.replace(day=8), PaymentMethod.UPI)
            add("Internet Bill", "Internet", internet, month.replace(day=10),
                PaymentMethod.CREDIT_CARD)
            add("Mobile Recharge", "Mobile Recharge", recharge, month.replace(day=15),
                PaymentMethod.UPI)

            for title, category, lowest, highest, _ in self.random.choices(
                EVERYDAY_EXPENSES, weights, k=self.random.randint(*EVERYDAY_PER_MONTH)
            ):
                add(title, category, self.amount(lowest, highest), self.random_day(month),
                    self.random.choice(EVERYDAY_PAYMENTS), f"Paid in {self.fake.city()}")

        # bulk_create saves them all with a few queries instead of hundreds.
        Expense.objects.bulk_create(expenses)

    def create_income(self, user, salary):
        incomes = []

        def add(title, category, amount, day, payment_method):
            if self.in_range(day):
                incomes.append(
                    Income(
                        user=user, title=title, amount=Decimal(amount), date=day,
                        category=IncomeCategory.objects.get_or_create(name=category)[0],
                        payment_method=payment_method,
                    )
                )

        for month in self.months:
            add("Monthly Salary", "Salary", salary, month, PaymentMethod.NET_BANKING)
            add("Interest Income", "Interest", self.amount(200, 900),
                month.replace(day=5), PaymentMethod.NET_BANKING)
            if self.random.random() < 0.35:  # In about one month out of three
                add("Freelancing Payment", "Freelancing", self.amount(2000, 9000),
                    self.random_day(month), PaymentMethod.UPI)
            if self.random.random() < 0.1:
                add("Bonus", "Salary", self.amount(2000, 6000),
                    self.random_day(month), PaymentMethod.NET_BANKING)
        Income.objects.bulk_create(incomes)

    def create_budgets(self, user):
        """Set limits near the usual spending, so some months go over them."""
        spent = {
            row["category__name"]: row["total"]
            for row in user.expenses.values("category__name").annotate(total=Sum("amount"))
        }
        limits = {None: self.limit_near(sum(spent.values()))}
        for name in BUDGET_CATEGORIES:
            if name in spent:
                limits[user.expense_categories.get(name=name)] = self.limit_near(spent[name])

        Budget.objects.bulk_create(
            (
                Budget(user=user, month=month, category=category, amount=limit)
                for month in self.months
                for category, limit in limits.items()
            ),
            ignore_conflicts=True,  # Keep budgets a demo visitor already made
        )

    def limit_near(self, spent_in_a_year):
        """A little above the monthly average, rounded to a full ₹100."""
        average = spent_in_a_year / 12
        factor = Decimal(self.random.randint(100, 135)) / 100
        return max(round(average * factor / 100) * Decimal(100), Decimal(100))

    # --- Summary -------------------------------------------------------------

    def print_summary(self):
        self.stdout.write("")
        self.stdout.write(f"{'Demo user':<12}{'Expenses':>10}{'Income':>10}{'Budgets':>10}")
        totals = [0, 0, 0]
        for user in User.objects.filter(is_demo=True).order_by("username"):
            counts = [user.expenses.count(), user.incomes.count(), user.budgets.count()]
            totals = [total + count for total, count in zip(totals, counts)]
            self.stdout.write(f"{user.username:<12}" + "".join(f"{n:>10}" for n in counts))
        self.stdout.write(f"{'Total':<12}" + "".join(f"{n:>10}" for n in totals))
        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                "Done. Log in with a username above and the DEMO_PASSWORD from .env."
            )
        )
