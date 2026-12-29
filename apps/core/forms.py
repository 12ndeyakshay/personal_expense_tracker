"""Form building blocks shared by expenses and income."""
from django import forms
from django.db.models import Q
from django.utils import timezone

from .models import PaymentMethod


class DateInput(forms.DateInput):
    """Shows the browser's calendar, which needs dates written as 2026-12-31."""

    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class TransactionForm(forms.ModelForm):
    """
    Base for the expense and income forms.

    The owner comes from the logged-in session, never from the submitted form.
    """

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.user = user
        today = timezone.localdate()
        self.fields["date"].widget = DateInput(attrs={"max": today.isoformat()})
        if not self.instance.pk:
            self.initial.setdefault("date", today)


class TransactionFilterForm(forms.Form):
    """The search and filter bar above a list. Every field is optional."""

    SORT_CHOICES = [
        ("-date", "Newest first"),
        ("date", "Oldest first"),
        ("-amount", "Highest amount"),
        ("amount", "Lowest amount"),
    ]

    q = forms.CharField(label="Search", max_length=100, required=False)
    category = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All categories"
    )
    payment_method = forms.ChoiceField(
        choices=[("", "All methods"), *PaymentMethod.choices], required=False
    )
    date_from = forms.DateField(label="From", required=False, widget=DateInput())
    date_to = forms.DateField(label="To", required=False, widget=DateInput())
    sort = forms.ChoiceField(label="Sort by", choices=SORT_CHOICES, required=False)

    def __init__(self, *args, categories, **kwargs):
        super().__init__(*args, **kwargs)
        # Only these categories are accepted; any other ID gives an error.
        self.fields["category"].queryset = categories

    def clean(self):
        data = super().clean()
        if data.get("date_from") and data.get("date_to") and data["date_from"] > data["date_to"]:
            self.add_error("date_to", "This must not be before the From date.")
        return data

    def is_filtering(self):
        """True if anything besides the sort order was filled in."""
        return any(self.data.get(name) for name in self.fields if name != "sort")

    def apply(self, records, search_fields):
        """Return only the records that match. Call after is_valid()."""
        data = self.cleaned_data
        if data["q"]:
            matches = Q()
            for field in search_fields:
                matches |= Q(**{f"{field}__icontains": data["q"]})  # | means "or"
            records = records.filter(matches)
        if data["category"]:
            records = records.filter(category=data["category"])
        if data["payment_method"]:
            records = records.filter(payment_method=data["payment_method"])
        if data["date_from"]:
            records = records.filter(date__gte=data["date_from"])
        if data["date_to"]:
            records = records.filter(date__lte=data["date_to"])
        # "-id" gives records with the same date or amount a fixed order.
        return records.order_by(data["sort"] or "-date", "-id")
