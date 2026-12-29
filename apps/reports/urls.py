from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_page, name="page"),
    path("export/<slug:file_format>/", views.export, name="export"),
]
