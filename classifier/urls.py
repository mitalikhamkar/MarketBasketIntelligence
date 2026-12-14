from django.urls import path
from . import car_views

app_name = "classifier"

urlpatterns = [path("", car_views.classification, name="index")]