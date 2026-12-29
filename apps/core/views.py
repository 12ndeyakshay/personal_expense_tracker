"""View building blocks shared by several apps."""
from django.db.models import Sum
from django.views.generic import ListView

from .forms import TransactionFilterForm


class OwnerMixin:
    """
    Limits a view to the logged-in user's own records.

    Changing the ID in the address to someone else's record gives "404 not
    found", exactly as if that record did not exist.
    """

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)


class UserFormMixin:
    """Passes the logged-in user to the form."""

    def get_form_kwargs(self):
        return super().get_form_kwargs() | {"user": self.request.user}


class TransactionListView(OwnerMixin, ListView):
    """A searchable, sortable list with pages. Expenses and income extend it."""

    paginate_by = 15
    search_fields = ["title", "description"]
    url_namespace = None  # "expenses" or "income"

    def get_filter_categories(self):
        raise NotImplementedError("Return the categories this user may filter by.")

    def get_queryset(self):
        # select_related loads the categories in the same query as the records.
        records = super().get_queryset().select_related("category")
        self.filter_form = TransactionFilterForm(
            self.request.GET, categories=self.get_filter_categories()
        )
        if not self.filter_form.is_valid():
            return records.none()  # The page explains which filter is wrong.
        return self.filter_form.apply(records, self.search_fields)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        paginator, page = context["paginator"], context["page_obj"]
        return context | {
            "filter_form": self.filter_form,
            # object_list is the whole filtered list, not just this page.
            "total": self.object_list.aggregate(total=Sum("amount"))["total"],
            "page_numbers": paginator.get_elided_page_range(page.number, on_each_side=1),
            "list_url": f"{self.url_namespace}:list",
            "add_url": f"{self.url_namespace}:add",
            "edit_url": f"{self.url_namespace}:edit",
            "delete_url": f"{self.url_namespace}:delete",
        }
