from django.urls import path

from . import views

app_name = "murojaat"
urlpatterns = [
    path("", views.mening, name="mening"),
    path("yangi/", views.yangi, name="yangi"),
    path("boshqaruv/", views.boshqaruv, name="boshqaruv"),
    path("dublikatlar/", views.dublikatlar, name="dublikatlar"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/rasm/", views.rasm, name="rasm"),
    path("<int:pk>/oxshash/", views.oxshash, name="oxshash"),
]
