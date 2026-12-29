from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Sum
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, UpdateView

from apps.core.periods import next_month, previous_month
from apps.core.views import OwnerMixin, UserFormMixin

from .calculations import budget_progress
from .forms import BudgetForm, MonthForm
from .models import Budget


def selected_month(request):
    """The month in the address, or the current one if missing or wrong."""
    form = MonthForm(request.GET)
    if form.is_valid():
        return form.cleaned_data["month"]
    return timezone.localdate().replace(day=1)


def budget_list(request):
    """All budgets of one month and how much of each is used."""
    month = selected_month(request)
    budgets = budget_progress(request.user, month)
    category_budgets = request.user.budgets.filter(month=month, category__isnull=False)
    return render(
        request,
        "budgets/budget_list.html",
        {
            "month": month,
            "previous_month": previous_month(month),
            "next_month": next_month(month),
            "budgets": budgets,
            "category_total": category_budgets.aggregate(total=Sum("amount"))["total"],
        },
    )


class BudgetPageMixin(SuccessMessageMixin):
    """After saving, deleting or cancelling, return to the budget's own month."""

    model = Budget

    def get_success_url(self):
        return self.object.get_absolute_url()


class BudgetCreateView(BudgetPageMixin, UserFormMixin, CreateView):
    form_class = BudgetForm
    template_name = "core/form_page.html"
    success_message = "Budget added."
    extra_context = {"heading": "Add budget"}

    def get_initial(self):
        return {"month": selected_month(self.request)}

    def get_context_data(self, **kwargs):
        month = selected_month(self.request)
        cancel_url = f"{reverse('budgets:list')}?month={month:%Y-%m}"
        return super().get_context_data(cancel_url=cancel_url, **kwargs)


class BudgetUpdateView(BudgetPageMixin, OwnerMixin, UserFormMixin, UpdateView):
    form_class = BudgetForm
    template_name = "core/form_page.html"
    success_message = "Budget updated."
    extra_context = {"heading": "Edit budget"}

    def get_context_data(self, **kwargs):
        return super().get_context_data(cancel_url=self.object.get_absolute_url(), **kwargs)


class BudgetDeleteView(BudgetPageMixin, OwnerMixin, DeleteView):
    template_name = "core/confirm_delete.html"
    success_message = "Budget deleted."
    extra_context = {"heading": "Delete budget"}

    def get_context_data(self, **kwargs):
        return super().get_context_data(cancel_url=self.object.get_absolute_url(), **kwargs)
