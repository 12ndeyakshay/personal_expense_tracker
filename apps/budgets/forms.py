import datetime

from django import forms
from django.core.validators import MaxValueValidator, MinValueValidator

from .models import Budget


class MonthInput(forms.DateInput):
    """Shows the browser's month picker, which writes months as 2026-12."""

    input_type = "month"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m", **kwargs)


class MonthField(forms.DateField):
    """Reads "2026-12" and returns 1 December 2026."""

    widget = MonthInput

    def __init__(self, **kwargs):
        super().__init__(
            input_formats=["%Y-%m"],
            validators=[
                MinValueValidator(datetime.date(2000, 1, 1), "Choose a month from 2000 on."),
                MaxValueValidator(datetime.date(2099, 12, 1), "Choose a month before 2100."),
            ],
            error_messages={"invalid": "Enter a month such as 2026-12."},
            **kwargs,
        )


class MonthForm(forms.Form):
    """Reads the month from the page address, such as ?month=2026-12"""

    month = MonthField()


class BudgetForm(forms.ModelForm):
    month = MonthField()

    class Meta:
        model = Budget
        fields = ["month", "category", "amount"]
        help_texts = {"category": ""}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.user = user
        self.fields["category"].label = "Budget for"
        self.fields["category"].empty_label = "All spending (total budget)"
        self.fields["category"].queryset = user.expense_categories.all()

    def clean(self):
        data = super().clean()
        if "month" in data and "category" in data:
            same = self.instance.user.budgets.filter(
                month=data["month"], category=data["category"]
            )
            if same.exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError(
                    "A budget for this month and category already exists. "
                    "Edit that one instead."
                )
        return data
