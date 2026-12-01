from django.urls import path

from . import views

app_name = "telegram"
urlpatterns = [
    path("ulash/", views.ulash, name="ulash"),
    path("uzish/", views.uzish, name="uzish"),
]
