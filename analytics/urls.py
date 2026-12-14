from django.urls import path
from . import apriori_views, reports

app_name = "analytics"

urlpatterns = [
    path("", apriori_views.association, name="index"),
    path("reports/", reports.reports, name="reports"),
    path("reports/<str:kind>/<int:pk>/<str:part>/", reports.download, name="download"),
]