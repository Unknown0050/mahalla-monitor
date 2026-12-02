from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts import views as acc
from core import monitoring as mon
from core import views as core

urlpatterns = [
    path("", core.home, name="home"),
    path("kabinet/", core.kabinet, name="kabinet"),
    path("yettilik/", core.yettilik, name="yettilik"),
    path("xodim/kpi/", core.kpi, name="kpi"),
    path("xodim/fuqarolar/", core.fuqarolar, name="fuqarolar"),
    path("xodim/fuqarolar/<int:pk>/", core.fuqaro, name="fuqaro"),
    path("xodim/fuqarolar/<int:pk>/daftar/", core.daftar_taklif, name="daftar_taklif"),
    path("xodim/daftar/", core.daftar, name="daftar"),
    path("xodim/daftar/<int:pk>/qaror/", core.daftar_qaror, name="daftar_qaror"),
    path("xodim/statistika/", core.statistika, name="statistika"),
    path("xodim/aholi/", core.aholi, name="aholi"),
    path("xodim/pasport/", mon.pasport, name="pasport"),
    path("xodim/pasport/kocha/<int:pk>/", mon.kocha_tahrir, name="kocha_tahrir"),
    path("xodim/xarita/", mon.xarita, name="xarita"),
    path("xodim/xarita/data/", mon.xarita_data, name="xarita_data"),
    path("xodim/hisobot/", mon.hisobot, name="hisobot"),
    path("maxfiylik/", mon.maxfiylik, name="maxfiylik"),
    path("rozilik/", mon.rozilik, name="rozilik"),
    path("kirish/", acc.FuqaroKirish.as_view(), name="login"),
    path("xodim/kirish/", acc.XodimKirish.as_view(), name="xodim_login"),
    path("kirish/tasdiq/", acc.kirish_tasdiq, name="kirish_tasdiq"),
    path("profil/ikki-bosqich/", acc.ikki_bosqich, name="ikki_bosqich"),
    path("profil/ikki-bosqich/sozlash/", acc.ikki_bosqich_sozla, name="ikki_bosqich_sozla"),
    path("profil/ikkinchi-parol/", acc.ikkinchi_parol, name="ikkinchi_parol"),
    path("profil/qurilmalar/chiqarish/", acc.seans_yakunla, name="seanslar_yakunla"),
    path("profil/qurilmalar/<int:pk>/chiqarish/", acc.seans_yakunla, name="seans_yakunla"),
    path("profil/rozilik-qaytarish/", acc.rozilik_qaytar, name="rozilik_qaytar"),
    path("chiqish/", auth_views.LogoutView.as_view(), name="logout"),
    path("royxat/", acc.royxat, name="royxat"),
    path("profil/", acc.profil, name="profil"),
    path("profil/tahrir/", acc.profil_tahrir, name="profil_tahrir"),
    path("parol/", acc.ParolOzgartirish.as_view(), name="parol"),
    path("murojaat/", include("murojaat.urls")),
    path("kredit/", include("kredit.urls")),
    path("hujjat/", include("hujjat.urls")),
    path("telegram/", include("telegram_bot.urls")),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
