"""Boshqaruv paneli (Unfold): bosh sahifa ma'lumotlari, menyu belgilari (badge), muhit yorlig'i."""
import json
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

YOPIQ = ["hal", "rad"]


def muhit(request):
    """Sarlavhadagi muhit yorlig'i: ishlab chiqishda — sariq, serverda — ko'rsatilmaydi."""
    return ["Sinov muhiti", "warning"] if settings.DEBUG else None


def _son(qs):
    n = qs.count()
    return str(n) if n else ""


def badge_ochiq(request):
    from murojaat.models import Murojaat
    return _son(Murojaat.objects.filter(asosiy__isnull=True, nazorat_muddati__lt=timezone.localdate()).exclude(holat__in=YOPIQ))


def badge_daftar(request):
    from accounts.models import DaftarTavsiya
    return _son(DaftarTavsiya.objects.filter(holat="kutilmoqda"))


def badge_kredit(request):
    from kredit.models import KreditAriza
    return _son(KreditAriza.objects.filter(holat="yangi"))


def badge_rejali(request):
    from core import rejali

    h = rejali.holat()
    n = sum(1 for v in h["vazifalar"] if v["xato"] or (v["kechikdi"] and v["nomi"] != "eslatma"))
    return str(n) if n else ""


def badge_navbat(request):
    from telegram_bot.models import ChiquvchiXabar

    return _son(ChiquvchiXabar.objects.filter(holat="xato"))


def _url(name, **query):
    u = reverse(name)
    if query:
        u += "?" + "&".join(f"{k}={v}" for k, v in query.items())
    return u


def dashboard(request, context):
    from accounts.models import DaftarTavsiya, User
    from core.models import Mahalla
    from kredit.models import KreditAriza
    from murojaat.models import Murojaat

    bugun = timezone.localdate()
    m = Murojaat.objects.all()
    asosiy = m.filter(asosiy__isnull=True)
    ochiq = asosiy.exclude(holat__in=YOPIQ)
    oy30 = timezone.now() - timedelta(days=30)
    baholangan = m.filter(fuqaro_baho_vaqt__gte=oy30).exclude(fuqaro_baho="")
    tasdiq = baholangan.filter(fuqaro_baho="hal").count()
    jami_30 = m.filter(yaratilgan__gte=oy30).count()
    hal_30 = m.filter(hal_qilingan__gte=oy30, holat="hal").count()

    kpi = [
        {"nomi": "Ochiq murojaatlar", "qiymat": ochiq.count(), "izoh": f"30 kunda {jami_30} ta keldi",
         "icon": "inbox", "url": _url("admin:murojaat_murojaat_changelist")},
        {"nomi": "Nazorat muddati o'tgan", "qiymat": ochiq.filter(nazorat_muddati__lt=bugun).count(),
         "izoh": f"hokimlik nazoratida: {ochiq.filter(eskalatsiya=2).count()}", "icon": "alarm", "ogoh": True,
         "url": _url("admin:murojaat_murojaat_changelist", eskalatsiya__exact=2)},
        {"nomi": "30 kunda hal qilingan", "qiymat": hal_30,
         "izoh": f"fuqaro tasdiqlagan: {round(100 * tasdiq / baholangan.count())}%" if baholangan.count() else "fuqaro bahosi hali yo'q",
         "icon": "task_alt", "url": _url("admin:murojaat_murojaat_changelist", holat__exact="hal")},
        {"nomi": "Fuqarolar", "qiymat": User.objects.filter(rol="fuqaro").count(),
         "izoh": f"daftarda: {User.objects.filter(rol='fuqaro').filter(Q(temir_daftar=True) | Q(yoshlar_daftari=True) | Q(ayollar_daftari=True)).count()}",
         "icon": "groups", "url": _url("admin:accounts_user_changelist", rol__exact="fuqaro")},
        {"nomi": "Daftar takliflari", "qiymat": DaftarTavsiya.objects.filter(holat="kutilmoqda").count(),
         "izoh": f"muddati o'tgan: {DaftarTavsiya.objects.filter(holat='kutilmoqda', muddat__lt=bugun).count()}",
         "icon": "fact_check", "url": _url("admin:accounts_daftartavsiya_changelist", holat__exact="kutilmoqda")},
        {"nomi": "Yangi kredit arizalari", "qiymat": KreditAriza.objects.filter(holat="yangi").count(),
         "izoh": f"jami: {KreditAriza.objects.count()}", "icon": "request_quote",
         "url": _url("admin:kredit_kreditariza_changelist", holat__exact="yangi")},
    ]

    # 14 kunlik dinamika
    kunlar = [bugun - timedelta(days=i) for i in range(13, -1, -1)]
    kel = dict(m.filter(yaratilgan__date__gte=kunlar[0]).values_list("yaratilgan__date").annotate(n=Count("id")))
    hal = dict(m.filter(hal_qilingan__date__gte=kunlar[0]).values_list("hal_qilingan__date").annotate(n=Count("id")))
    grafik = json.dumps({
        "labels": [k.strftime("%d.%m") for k in kunlar],
        "datasets": [
            {"label": "Kelgan", "data": [kel.get(k, 0) for k in kunlar], "backgroundColor": "var(--color-primary-600)", "borderRadius": 4, "maxBarThickness": 14},
            {"label": "Hal qilingan", "data": [hal.get(k, 0) for k in kunlar], "backgroundColor": "var(--color-primary-300)", "borderRadius": 4, "maxBarThickness": 14},
        ],
    })

    # Unfold `options` berilsa standart sozlamalarni to'liq almashtiradi — shuning uchun hammasi shu yerda
    grafik_sozlama = json.dumps({
        "animation": False, "responsive": True, "maintainAspectRatio": False,
        "grouped": True, "barPercentage": 0.85, "categoryPercentage": 0.7, "maxBarThickness": 12,
        "plugins": {"legend": {"display": False}, "tooltip": {"enabled": True}},
        "scales": {
            "x": {"grid": {"display": False}, "border": {"width": 0}, "ticks": {"color": "#9ca3af"}},
            "y": {"beginAtZero": True, "border": {"width": 0}, "ticks": {"color": "#9ca3af", "precision": 0},
                  "grid": {"color": "rgba(148,163,184,.18)"}},
        },
    })

    # eng ustuvor ochiq murojaatlar
    ustuvor = list(ochiq.select_related("mahalla").order_by("-ustuvorlik_bali", "nazorat_muddati")[:8])

    # mahallalar kesimi
    mahallalar = []
    for x in Mahalla.objects.annotate(
        ochiq=Count("murojaatlar", filter=Q(murojaatlar__asosiy__isnull=True) & ~Q(murojaatlar__holat__in=YOPIQ)),
        otgan=Count("murojaatlar", filter=Q(murojaatlar__asosiy__isnull=True, murojaatlar__nazorat_muddati__lt=bugun) & ~Q(murojaatlar__holat__in=YOPIQ)),
        jami=Count("murojaatlar"),
        hal=Count("murojaatlar", filter=Q(murojaatlar__holat="hal")),
    ).order_by("-ochiq", "nomi"):
        mahallalar.append({"nomi": x.nomi, "tuman": x.tuman, "ochiq": x.ochiq, "otgan": x.otgan,
                           "foiz": round(100 * x.hal / x.jami) if x.jami else 0,
                           "url": _url("admin:murojaat_murojaat_changelist", mahalla__id__exact=x.pk)})

    # masalalar bo'yicha (ochiq)
    top = list(ochiq.values("kategoriya").annotate(n=Count("id")).order_by("-n")[:6])
    nomlar = dict(Murojaat._meta.get_field("kategoriya").choices)
    maks = max([t["n"] for t in top] or [1])
    for t in top:
        t["nomi"] = nomlar.get(t["kategoriya"], t["kategoriya"])
        t["foiz"] = round(100 * t["n"] / maks)

    # tizim holati: ishchi, rejali vazifalar, xabarlar navbati, kalendar
    from core import rejali
    from core.models import IshKalendari
    from telegram_bot.models import ChiquvchiXabar

    rh = rejali.holat()
    ogohlar = []
    if not rh["ishchi_faol"]:
        ogohlar.append(("warning", "Ishchi jarayoni ishlamayapti — bildirishnomalar navbatda kutmoqda. Serverda: python manage.py ishchi"))
    for v in rh["vazifalar"]:
        if v["xato"]:
            ogohlar.append(("danger", f"«{v['tavsif']}» vazifasi xato bilan tugadi — Rejali vazifalar bo'limiga qarang."))
        elif v["kechikdi"] and v["nomi"] in ("zaxira",):
            ogohlar.append(("danger", "Zaxira nusxa 26 soatdan beri olinmagan."))
    xato_xabar = ChiquvchiXabar.objects.filter(holat="xato").count()
    if xato_xabar:
        ogohlar.append(("warning", f"{xato_xabar} ta Telegram xabari yuborilmadi — Xabarlar navbati."))
    if bugun.month == 12 and not IshKalendari.objects.filter(sana__year=bugun.year + 1).exists():
        ogohlar.append(("warning", f"{bugun.year + 1}-yil ish kalendari kiritilmagan: python manage.py kalendar_yukla {bugun.year + 1} va qarordagi ko'chirishlar."))
    if not IshKalendari.objects.filter(sana__year=bugun.year).exists():
        ogohlar.append(("warning", f"{bugun.year}-yil ish kalendari bo'sh — muddatlarda bayramlar hisobga olinmayapti: python manage.py kalendar_yukla {bugun.year}"))

    context.update({
        "mm_tizim": {"ogohlar": ogohlar, **rh},
        "mm_kpi": kpi, "mm_grafik": grafik, "mm_grafik_sozlama": grafik_sozlama, "mm_ustuvor": ustuvor, "mm_mahallalar": mahallalar, "mm_top": top,
        "mm_bugun": bugun,
    })
    return context
