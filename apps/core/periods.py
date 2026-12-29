"""Turns choices such as "Last month" into a start and an end date."""
import datetime

from django import forms
from django.db import models
from django.utils import timezone

from .forms import DateInput
from .validators import validate_transaction_date


class Period(models.TextChoices):
    TODAY = "today", "Today"
    THIS_WEEK = "this_week", "This week"
    THIS_MONTH = "this_month", "This month"
    LAST_MONTH = "last_month", "Last month"
    THIS_YEAR = "this_year", "This year"
    CUSTOM = "custom", "Custom"


def next_month(first_day):
    """1 January becomes 1 February. Give it the first day of a month."""
    # Day 1 plus 32 days always lands somewhere in the next month.
    return (first_day + datetime.timedelta(days=32)).replace(day=1)


def previous_month(first_day):
    """1 February becomes 1 January. Give it the first day of a month."""
    return (first_day - datetime.timedelta(days=1)).replace(day=1)


def period_dates(period, today):
    """Return (first day, last day), both included, for a ready-made period."""
    first_of_month = today.replace(day=1)
    if period == Period.TODAY:
        return today, today
    if period == Period.THIS_WEEK:
        # weekday() is 0 on Monday, so this steps back to this week's Monday.
        return today - datetime.timedelta(days=today.weekday()), today
    if period == Period.LAST_MONTH:
        last_day = first_of_month - datetime.timedelta(days=1)
        return last_day.replace(day=1), last_day
    if period == Period.THIS_YEAR:
        return today.replace(month=1, day=1), today
    return first_of_month, today


class PeriodForm(forms.Form):
    """Reads the period from the page address, such as ?period=this_year"""

    period = forms.ChoiceField(choices=Period.choices, required=False)
    date_from = forms.DateField(
        label="From", required=False, widget=DateInput(),
        validators=[validate_transaction_date],
    )
    date_to = forms.DateField(
        label="To", required=False, widget=DateInput(),
        validators=[validate_transaction_date],
    )

    def clean(self):
        data = super().clean()
        if data.get("period") == Period.CUSTOM:
            for name in ["date_from", "date_to"]:
                if not data.get(name) and name not in self.errors:
                    self.add_error(name, "Choose a date.")
            if not self.errors and data["date_from"] > data["date_to"]:
                self.add_error("date_to", "This must not be before the From date.")
        return data

    # Shown as buttons. Custom has its own two date boxes instead.
    period_buttons = [choice for choice in Period.choices if choice[0] != Period.CUSTOM]

    def get_selection(self, default=Period.THIS_MONTH):
        """Return (period, first day, last day). Mistakes give the default period."""
        period = default
        if self.is_valid() and self.cleaned_data["period"]:
            period = Period(self.cleaned_data["period"])
        if period == Period.CUSTOM:
            return period, self.cleaned_data["date_from"], self.cleaned_data["date_to"]
        return period, *period_dates(period, timezone.localdate())
