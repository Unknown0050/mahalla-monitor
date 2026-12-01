from django.urls import path

from . import views

app_name = "hujjat"
urlpatterns = [
    path("", views.reyestr, name="reyestr"),
    path("<int:pk>/", views.yuklab, name="yuklab"),
    path("<int:pk>/ochirish/", views.ochirish, name="ochirish"),
    path("yuklash/<str:turi>/<int:pk>/", views.yuklash, name="yuklash"),
]
