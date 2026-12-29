"""The site's address book: which URL is handled by which view."""
from django.contrib import admin
from django.urls import include, path

from config.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("accounts/", include("apps.accounts.urls")),
    path("expenses/", include("apps.expenses.urls")),
    path("categories/", include("apps.expenses.category_urls")),
    path("income/", include("apps.income.urls")),
    path("budgets/", include("apps.budgets.urls")),
    path("reports/", include("apps.reports.urls")),
    path("", include("apps.dashboard.urls")),
]
