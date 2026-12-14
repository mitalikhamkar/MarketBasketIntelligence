from django.urls import path
from . import apriori_views

app_name = "analytics"

urlpatterns = [path("", apriori_views.association, name="index")]