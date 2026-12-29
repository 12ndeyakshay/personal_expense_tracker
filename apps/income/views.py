from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, UpdateView

from apps.core.views import OwnerMixin, TransactionListView, UserFormMixin

from .forms import IncomeForm
from .models import Income, IncomeCategory


class IncomeListView(TransactionListView):
    model = Income
    template_name = "income/income_list.html"
    url_namespace = "income"

    def get_filter_categories(self):
        return IncomeCategory.objects.all()  # Shared by all users


class IncomeCreateView(UserFormMixin, SuccessMessageMixin, CreateView):
    model = Income
    form_class = IncomeForm
    template_name = "core/form_page.html"
    success_url = reverse_lazy("income:list")
    success_message = "Income added."
    extra_context = {"heading": "Add income", "cancel_url": success_url}


class IncomeUpdateView(OwnerMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    model = Income
    form_class = IncomeForm
    template_name = "core/form_page.html"
    success_url = reverse_lazy("income:list")
    success_message = "Income updated."
    extra_context = {"heading": "Edit income", "cancel_url": success_url}


class IncomeDeleteView(OwnerMixin, SuccessMessageMixin, DeleteView):
    model = Income
    template_name = "core/confirm_delete.html"
    success_url = reverse_lazy("income:list")
    success_message = "Income deleted."
    extra_context = {"heading": "Delete income", "cancel_url": success_url}
