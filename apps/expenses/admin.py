from django.contrib import admin

from .models import Expense, ExpenseCategory


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "icon", "color"]
    list_filter = ["user"]
    list_select_related = ["user"]
    search_fields = ["name", "user__username"]


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ["title", "amount", "category", "date", "payment_method", "user"]
    list_filter = ["payment_method", "date", "user"]
    list_select_related = ["category", "user"]  # Avoids one extra query per row
    search_fields = ["title", "description", "notes"]
    date_hierarchy = "date"
