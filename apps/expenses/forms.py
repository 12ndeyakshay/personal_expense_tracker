from django import forms

from apps.core.forms import TransactionForm

from .defaults import DEFAULT_EXPENSE_CATEGORIES
from .models import Expense, ExpenseCategory

# Icons offered in the picker: those of the default categories, plus a few more.
EXTRA_ICONS = [
    "bi-tag", "bi-gift", "bi-piggy-bank", "bi-car-front", "bi-fuel-pump",
    "bi-tools", "bi-bandaid", "bi-controller", "bi-music-note-beamed",
    "bi-scissors", "bi-people", "bi-credit-card", "bi-droplet", "bi-globe",
]
ICONS = [icon for _, _, icon, _ in DEFAULT_EXPENSE_CATEGORIES] + EXTRA_ICONS


class ExpenseForm(TransactionForm):
    class Meta:
        model = Expense
        fields = [
            "title", "amount", "category", "date", "payment_method", "description", "notes",
        ]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        # The menu, and the check when saving, both use only the user's categories.
        self.fields["category"].queryset = user.expense_categories.all()


class ExpenseCategoryForm(forms.ModelForm):
    icon = forms.ChoiceField(widget=forms.RadioSelect)

    class Meta:
        model = ExpenseCategory
        fields = ["name", "description", "color", "icon"]
        widgets = {"color": forms.TextInput(attrs={"type": "color"})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.user = user
        self.initial.setdefault("icon", self.instance.icon)  # Preselect the default
        icons = list(ICONS)
        if self.instance.icon not in icons:  # For example, one set in the admin
            icons.append(self.instance.icon)
        # "bi-cup-hot" is read out as "cup hot" by screen readers.
        self.fields["icon"].choices = [
            (icon, icon.removeprefix("bi-").replace("-", " ")) for icon in icons
        ]

    def clean_name(self):
        name = self.cleaned_data["name"]
        same_name = self.instance.user.expense_categories.filter(name__iexact=name)
        if same_name.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("You already have a category with this name.")
        return name


class MoveExpensesForm(forms.Form):
    """Asks where a category's expenses should go before it is deleted."""

    new_category = forms.ModelChoiceField(
        queryset=None, label="Move the expenses to", empty_label="Choose a category"
    )

    def __init__(self, *args, category, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_category"].queryset = (
            category.user.expense_categories.exclude(pk=category.pk)
        )
