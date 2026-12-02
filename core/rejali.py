"""Rejali vazifalar: muddat nazorati, ustuvorlik bali, kunlik eslatma, tozalash, zaxira nusxa.

Ishga tushirish:
  * `python manage.py ishchi` — doimiy jarayon (bot + xabarlar navbati + shu vazifalar). Tavsiya etiladi.
  * `python manage.py rejali` — vazifalarni bir marta bajaradi (cron / Windows Task Scheduler uchun).
Har vazifa holati core.RejaliVazifa jadvaliga yoziladi va admin bosh sahifasida ko'rsatiladi.
"""
import logging
import traceback
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

log = logging.getLogger("mahalla")


def _muddat_nazorati():
    from murojaat import services

    r = services.muddat_nazorati()
    return f"ogohlantirish {r['ogohlantirish']}, rais {r['rais']}, hokimlik {r['hokimlik']}"


def _ustuvorlik():
    from murojaat import services
    from murojaat.models import Murojaat

    return f"{services.ballarni_yangila(Murojaat.objects.exclude(holat__in=['hal', 'rad']))} ta murojaatning bali o'zgardi"


def _eslatma():
    from telegram_bot.eslatma import kunlik

    return f"{kunlik()} ta xodimga"


def _tozalash():
    from django.contrib.sessions.models import Session

    from telegram_bot.models import ChiquvchiXabar, TgUlashKodi

    hozir = timezone.now()
    n = {
        "sessiya": Session.objects.filter(expire_date__lt=hozir).delete()[0],
        "ulash": TgUlashKodi.objects.filter(yaratilgan__lt=hozir - timedelta(days=1)).delete()[0],
        "xabar": ChiquvchiXabar.objects.filter(holat__in=["yuborildi", "bekor"], yaratilgan__lt=hozir - timedelta(days=30)).delete()[0],
    }
    try:
        from axes.models import AccessAttempt, AccessLog

        n["axes"] = AccessAttempt.objects.filter(attempt_time__lt=hozir - timedelta(days=30)).delete()[0]
        AccessLog.objects.filter(attempt_time__lt=hozir - timedelta(days=settings.JURNAL_SAQLASH_KUN)).delete()
        from axes.models import AccessFailureLog
        AccessFailureLog.objects.filter(attempt_time__lt=hozir - timedelta(days=90)).delete()
    except Exception:
        pass
    try:
        # kirgan qurilmalar: muddati o'tgan seanslar yopiladi, eski yozuvlar o'chiriladi
        from django.db.models import Q

        from accounts.models import Seans
        from accounts.seans import yakunla

        n["seans_yopildi"] = yakunla(Seans.objects.filter(
            Q(user__rol__in=["xodim", "admin"]) | Q(user__is_superuser=True),
            oxirgi_faollik__lt=hozir - timedelta(minutes=settings.SESSIYA_XODIM_HARAKATSIZ_DAQIQA)), Seans.Holat.MUDDAT)
        n["seans_yopildi"] += yakunla(Seans.objects.filter(oxirgi_faollik__lt=hozir - timedelta(seconds=settings.SESSION_COOKIE_AGE)),
                                      Seans.Holat.MUDDAT)
        n["seans"] = Seans.objects.filter(kirgan__lt=hozir - timedelta(days=settings.JURNAL_SAQLASH_KUN)).delete()[0]
    except Exception:
        log.exception("Seanslarni tozalashda xato")
    try:
        from core.models import KorishJurnali

        n["jurnal"] = KorishJurnali.objects.filter(vaqt__lt=hozir - timedelta(days=settings.JURNAL_SAQLASH_KUN)).delete()[0]
    except Exception:
        pass
    return ", ".join(f"{k} {v}" for k, v in n.items())


def _dublikat():
    from murojaat.management.commands.dublikat_qayta_hisobla import qayta_hisobla

    n, top = qayta_hisobla()
    return f"{n} ta murojaat, {top} ta o'xshashlik"


def _zaxira():
    from core.zaxira import zaxira_ol

    return zaxira_ol().name


def _vaqti_keldimi_soatda(soat):
    """Kuniga bir marta, belgilangan soatdan keyin."""
    def tekshir(v, hozir):
        mahalliy = timezone.localtime(hozir)
        if mahalliy.hour < soat:
            return False
        oxirgi = v.oxirgi_muvaffaqiyat and timezone.localtime(v.oxirgi_muvaffaqiyat).date()
        return oxirgi != mahalliy.date()
    return tekshir


def _har(daqiqa):
    def tekshir(v, hozir):
        return not v.oxirgi_muvaffaqiyat or hozir - v.oxirgi_muvaffaqiyat >= timedelta(minutes=daqiqa)
    return tekshir


VAZIFALAR = {
    # nomi: (vaqti keldimi, funksiya, tavsif)
    "muddat_nazorati": (_har(15), _muddat_nazorati, "Muddat nazorati va eskalatsiya"),
    "ustuvorlik": (_har(60), _ustuvorlik, "Ustuvorlik ballarini yangilash"),
    "eslatma": (_vaqti_keldimi_soatda(settings.TELEGRAM_ESLATMA_SOAT), _eslatma, "Xodimlarga kunlik eslatma"),
    "tozalash": (_vaqti_keldimi_soatda(2), _tozalash, "Eskirgan sessiya, kod va xabarlarni tozalash"),
    "dublikat": (_vaqti_keldimi_soatda(4), _dublikat, "Dublikat juftliklarini qayta hisoblash"),
    "zaxira": (_vaqti_keldimi_soatda(3), _zaxira, "Zaxira nusxa"),
}


def bajar_bitta(nomi):
    from core.models import RejaliVazifa

    v, _ = RejaliVazifa.objects.get_or_create(nomi=nomi)
    _, fn, _ = VAZIFALAR[nomi]
    v.oxirgi_boshlanish = timezone.now()
    v.save(update_fields=["oxirgi_boshlanish"])
    try:
        natija = fn() or ""
    except Exception as e:
        v.oxirgi_xato = timezone.now()
        v.xato_matni = traceback.format_exc()[-3000:]
        v.save(update_fields=["oxirgi_xato", "xato_matni"])
        log.error("Rejali vazifa %s xato bilan tugadi: %s", nomi, e, exc_info=True)
        return False
    v.oxirgi_muvaffaqiyat = timezone.now()
    v.natija = str(natija)[:200]
    v.save(update_fields=["oxirgi_muvaffaqiyat", "natija"])
    return True


def _bot_yoqilgan():
    from telegram_bot import api

    return api.yoqilgan()


def bajar(hammasi=False, faqat=None):
    """Vaqti kelgan vazifalarni bajaradi. Qaytaradi: {nomi: True/False}."""
    from core.models import RejaliVazifa

    hozir = timezone.now()
    natija = {}
    for nomi, (vaqti, _, _) in VAZIFALAR.items():
        if faqat and nomi not in faqat:
            continue
        if nomi == "eslatma" and not _bot_yoqilgan():
            continue
        v, _ = RejaliVazifa.objects.get_or_create(nomi=nomi)
        if hammasi or faqat or vaqti(v, hozir):
            natija[nomi] = bajar_bitta(nomi)
    return natija


def kafolat(nomi, soat=2):
    """Ishchi ishlamay qolgan bo'lsa ham tizim to'xtamasin: vazifa `soat` dan beri bajarilmagan bo'lsa,
    shu so'rov ichida bajariladi (sahifalar uchun zaxira yo'l)."""
    from core.models import RejaliVazifa

    v = RejaliVazifa.objects.filter(nomi=nomi).first()
    if v and v.oxirgi_muvaffaqiyat and timezone.now() - v.oxirgi_muvaffaqiyat < timedelta(hours=soat):
        return False
    return bajar_bitta(nomi)


# ---------------------------------------------------------------- bitta ishchi ijarasi
ISHCHI_ID = uuid.uuid4().hex
IJARA = timedelta(minutes=2)


def ijara_ol():
    """Bir vaqtda faqat bitta ishchi ishlasin (ikki kompyuterda yoki ikki oynada ishga tushirilsa ham)."""
    from django.db.models import Q

    from core.models import RejaliVazifa

    hozir = timezone.now()
    RejaliVazifa.objects.get_or_create(nomi="ishchi")
    with transaction.atomic():
        n = RejaliVazifa.objects.filter(nomi="ishchi").filter(
            Q(egasi=ISHCHI_ID) | Q(ijara_muddati__isnull=True) | Q(ijara_muddati__lt=hozir)
        ).update(egasi=ISHCHI_ID, ijara_muddati=hozir + IJARA, oxirgi_muvaffaqiyat=hozir)
    return bool(n)


def ijara_qaytar():
    from core.models import RejaliVazifa

    RejaliVazifa.objects.filter(nomi="ishchi", egasi=ISHCHI_ID).update(egasi="", ijara_muddati=None)


def holat():
    """Admin bosh sahifasi uchun: [{nomi, tavsif, oxirgi, xato, kechikdi}] va ishchi holati."""
    from core.models import RejaliVazifa

    hozir = timezone.now()
    bor = {v.nomi: v for v in RejaliVazifa.objects.all()}
    chegaralar = {"muddat_nazorati": 2, "ustuvorlik": 3, "eslatma": 26, "tozalash": 26, "zaxira": 26, "dublikat": 26}
    royxat = []
    for nomi, (_, _, tavsif) in VAZIFALAR.items():
        v = bor.get(nomi)
        oxirgi = v.oxirgi_muvaffaqiyat if v else None
        xato = bool(v and v.oxirgi_xato and (not oxirgi or v.oxirgi_xato > oxirgi))
        royxat.append({"nomi": nomi, "tavsif": tavsif, "oxirgi": oxirgi, "xato": xato,
                       "natija": v.natija if v else "",
                       "kechikdi": not oxirgi or hozir - oxirgi > timedelta(hours=chegaralar[nomi])})
    ish = bor.get("ishchi")
    ishchi_faol = bool(ish and ish.ijara_muddati and ish.ijara_muddati > hozir)
    return {"vazifalar": royxat, "ishchi_faol": ishchi_faol, "ishchi_oxirgi": ish.oxirgi_muvaffaqiyat if ish else None}
