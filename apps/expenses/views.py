from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Count, Q, RestrictedError, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.budgets.alerts import BudgetAlertMixin
from apps.core.views import OwnerMixin, TransactionListView, UserFormMixin

from .forms import ExpenseCategoryForm, ExpenseForm, MoveExpensesForm
from .models import Expense, ExpenseCategory

# --- Expenses ----------------------------------------------------------------


class ExpenseListView(TransactionListView):
    model = Expense
    template_name = "expenses/expense_list.html"
    search_fields = ["title", "description", "notes"]
    url_namespace = "expenses"

    def get_filter_categories(self):
        return self.request.user.expense_categories.all()


class ExpenseCreateView(BudgetAlertMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = "core/form_page.html"
    success_url = reverse_lazy("expenses:list")
    success_message = "Expense added."
    extra_context = {"heading": "Add expense", "cancel_url": success_url}


class ExpenseUpdateView(
    BudgetAlertMixin, OwnerMixin, UserFormMixin, SuccessMessageMixin, UpdateView
):
    model = Expense
    form_class = ExpenseForm
    template_name = "core/form_page.html"
    success_url = reverse_lazy("expenses:list")
    success_message = "Expense updated."
    extra_context = {"heading": "Edit expense", "cancel_url": success_url}


class ExpenseDeleteView(OwnerMixin, SuccessMessageMixin, DeleteView):
    model = Expense
    template_name = "core/confirm_delete.html"
    success_url = reverse_lazy("expenses:list")
    success_message = "Expense deleted."
    extra_context = {"heading": "Delete expense", "cancel_url": success_url}


# --- Expense categories ------------------------------------------------------


class CategoryListView(OwnerMixin, ListView):
    model = ExpenseCategory
    template_name = "expenses/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        # annotate() lets PostgreSQL add the totals to each category, which is
        # much faster than loading every expense into Python.
        today = timezone.localdate()
        this_month = Q(expenses__date__gte=today.replace(day=1), expenses__date__lte=today)
        return super().get_queryset().annotate(
            expense_count=Count("expenses"),
            month_total=Sum("expenses__amount", filter=this_month),
            total=Sum("expenses__amount"),
        ).order_by("name")  # Totals switch off the model's own ordering.


class CategoryCreateView(UserFormMixin, SuccessMessageMixin, CreateView):
    model = ExpenseCategory
    form_class = ExpenseCategoryForm
    template_name = "expenses/category_form.html"
    success_url = reverse_lazy("categories:list")
    success_message = "Category added."
    extra_context = {"heading": "Add category", "cancel_url": success_url}


class CategoryUpdateView(OwnerMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    model = ExpenseCategory
    form_class = ExpenseCategoryForm
    template_name = "expenses/category_form.html"
    success_url = reverse_lazy("categories:list")
    success_message = "Category updated."
    extra_context = {"heading": "Edit category", "cancel_url": success_url}


def category_delete(request, pk):
    """Delete a category. If it has expenses, they must move elsewhere first."""
    category = get_object_or_404(request.user.expense_categories, pk=pk)
    expense_count = category.expenses.count()
    form = None
    if expense_count:
        form = MoveExpensesForm(request.POST or None, category=category)

    if request.method == "POST" and (form is None or form.is_valid()):
        try:
            # atomic: either both steps succeed, or neither of them happens.
            with transaction.atomic():
                if form:
                    category.expenses.update(
                        category=form.cleaned_data["new_category"],
                        updated_at=timezone.now(),
                    )
                category.delete()
        except RestrictedError:
            # An expense was added in the meantime, perhaps in another tab.
            messages.error(request, "This category has expenses. Please try again.")
            return redirect("categories:delete", pk=pk)
        messages.success(request, "Category deleted.")
        return redirect("categories:list")

    return render(
        request,
        "expenses/category_confirm_delete.html",
        {
            "category": category,
            "expense_count": expense_count,
            "budget_count": category.budgets.count(),
            "form": form,
        },
    )
