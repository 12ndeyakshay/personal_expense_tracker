from django.contrib import admin

from .models import Budget


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ["__str__", "amount", "user"]
    list_filter = ["month", "user"]
    list_select_related = ["category", "user"]
