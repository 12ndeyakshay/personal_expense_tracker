from django.contrib import admin

from .models import Income, IncomeCategory


@admin.register(IncomeCategory)
class IncomeCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "icon", "color"]


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ["title", "amount", "category", "date", "payment_method", "user"]
    list_filter = ["category", "payment_method", "date", "user"]
    list_select_related = ["category", "user"]
    search_fields = ["title", "description"]
    date_hierarchy = "date"
