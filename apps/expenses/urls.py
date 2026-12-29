from django.urls import path

from . import views

app_name = "expenses"

# <int:pk> is the record's ID number ("primary key"), as in /expenses/12/edit/
urlpatterns = [
    path("", views.ExpenseListView.as_view(), name="list"),
    path("add/", views.ExpenseCreateView.as_view(), name="add"),
    path("<int:pk>/edit/", views.ExpenseUpdateView.as_view(), name="edit"),
    path("<int:pk>/delete/", views.ExpenseDeleteView.as_view(), name="delete"),
]
