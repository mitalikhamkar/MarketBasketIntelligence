from django.urls import path
from . import real_views, views

app_name = "datasets"

urlpatterns = [
    path("", views.dataset_list, name="index"),
    path("preprocessing/", views.preprocessing, name="preprocessing"),
    path("real/<str:kind>/", real_views.download_real, name="real"),
    path("delete/<int:pk>/", views.delete_dataset, name="delete"),
]