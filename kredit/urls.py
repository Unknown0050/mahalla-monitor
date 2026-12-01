from django.urls import path

from . import views

app_name = "kredit"
urlpatterns = [
    path("", views.dasturlar, name="dasturlar"),
    path("dastur/<int:pk>/", views.dastur, name="dastur"),
    path("dastur/<int:pk>/ariza/", views.ariza_yangi, name="ariza_yangi"),
    path("arizalarim/", views.arizalarim, name="arizalarim"),
    path("ariza/<int:pk>/", views.ariza, name="ariza"),
    path("arizalar/", views.arizalar, name="arizalar"),
]
