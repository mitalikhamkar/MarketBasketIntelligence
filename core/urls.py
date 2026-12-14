from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path(
        "preprocessing/",
        views.section_page,
        {"section": "preprocessing"},
        name="preprocessing",
    ),
    path(
        "rules/",
        views.section_page,
        {"section": "rules"},
        name="rules",
    ),
    path(
        "reports/",
        views.section_page,
        {"section": "reports"},
        name="reports",
    ),
    path(
        "settings/",
        views.section_page,
        {"section": "settings"},
        name="settings",
    ),
]
