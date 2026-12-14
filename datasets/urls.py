from django.urls import path
from . import views

app_name = "datasets"

urlpatterns = [
    path("", views.dataset_list, name="index"),
    path("preprocessing/", views.preprocessing, name="preprocessing"),
    path("delete/<int:pk>/", views.delete_dataset, name="delete"),
]