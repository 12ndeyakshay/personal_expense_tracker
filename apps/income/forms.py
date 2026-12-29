from apps.core.forms import TransactionForm

from .models import Income


class IncomeForm(TransactionForm):
    class Meta:
        model = Income
        fields = ["title", "amount", "category", "date", "payment_method", "description"]
