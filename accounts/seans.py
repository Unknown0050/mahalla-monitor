"""Kirgan qurilmalarni (seanslarni) kuzatish.

- Kirish (user_logged_in) — yangi Seans: IP, brauzer, qurilma, ikki bosqich bilan kirganmi.
- Har so'rovda (SeansKuzatuv) — oxirgi faollik va oxirgi IP (bazaga ko'pi bilan daqiqasiga bir marta yoziladi);
  seans boshqa qurilmadan yoki ma'mur tomonidan yakunlangan bo'lsa — shu qurilmada hisobdan chiqariladi.
- Chiqish (user_logged_out) — seans yopiladi.

Access/refresh token o'rniga server tomonidagi sessiya ishlatiladi: brauzerda faqat tasodifiy, HttpOnly cookie,
qolgani serverda; seansni istalgan payt serverning o'zida bekor qilish mumkin (JWT'da bu qiyin).
"""
import re
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver
from django.shortcuts import redirect
from django.utils import timezone

KALIT = "_seans_id"
YANGILASH = timedelta(seconds=60)   # oxirgi faollik bazaga shu oraliqdan tez-tez yozilmaydi


# ------------------------------------------------------------------ qurilma nomi (kutubxonasiz, taxminiy)
_OS = [
    (r"iPhone", "iPhone"), (r"iPad", "iPad"), (r"Android", "Android"), (r"CrOS", "ChromeOS"),
    (r"Windows", "Windows"), (r"Mac OS X|Macintosh", "macOS"), (r"Linux", "Linux"),
]
_BRAUZER = [
    (r"YaBrowser", "Yandex Browser"), (r"Edg(e|A|iOS)?/", "Edge"), (r"OPR/|Opera", "Opera"),
    (r"SamsungBrowser", "Samsung Internet"), (r"Telegram", "Telegram"), (r"Firefox|FxiOS", "Firefox"),
    (r"Chrome|CriOS", "Chrome"), (r"Safari", "Safari"),
]


def qurilma_nomi(ua):
    ua = ua or ""
    os_ = next((n for p, n in _OS if re.search(p, ua)), "")
    br = next((n for p, n in _BRAUZER if re.search(p, ua)), "")
    if not (os_ or br):
        return "Noma'lum qurilma"
    return " · ".join(x for x in (br, os_) if x)


def _ip(request):
    from core.ip import mijoz_ip

    try:
        return mijoz_ip(request)
    except Exception:
        return None


def faollik_chegarasi(user):
    """Shu vaqtdan beri harakat bo'lmagan seans amalda tugagan (sessiya muddati o'tgan)."""
    if user.is_xodim:
        return timezone.now() - timedelta(minutes=settings.SESSIYA_XODIM_HARAKATSIZ_DAQIQA)
    return timezone.now() - timedelta(seconds=settings.SESSION_COOKIE_AGE)


def faol_seanslar(user):
    from .models import Seans

    return Seans.objects.filter(user=user, holat=Seans.Holat.FAOL, oxirgi_faollik__gte=faollik_chegarasi(user))


def yarat(request, user, ikki_bosqich=False):
    from .models import Seans

    meta = getattr(request, "META", {}) or {}
    ua = (meta.get("HTTP_USER_AGENT") or "")[:255]
    ip = _ip(request) if meta else None
    s = Seans.objects.create(user=user, ip=ip, oxirgi_ip=ip, user_agent=ua, qurilma=qurilma_nomi(ua)[:80],
                             ikki_bosqich=ikki_bosqich)
    if hasattr(request, "session"):
        request.session[KALIT] = s.pk
    return s


def yakunla(qs, holat):
    """Seanslarni yopadi; o'sha qurilmalar keyingi so'rovda hisobdan chiqariladi."""
    from .models import Seans

    return qs.filter(holat=Seans.Holat.FAOL).update(holat=holat, tugagan=timezone.now())


@receiver(user_logged_in)
def _kirdi(sender, request, user, **kwargs):
    if request is None:
        return
    yarat(request, user, ikki_bosqich=bool(getattr(request, "_ikki_bosqich", False)))


@receiver(user_logged_out)
def _chiqdi(sender, request, user, **kwargs):
    from .models import Seans

    if request is None or not hasattr(request, "session"):
        return
    sid = request.session.get(KALIT)
    if sid:
        holat = getattr(request, "_seans_sabab", None) or Seans.Holat.CHIQDI
        yakunla(Seans.objects.filter(pk=sid), holat)


class SeansKuzatuv:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated:
            from .models import Seans

            sid = request.session.get(KALIT)
            s = Seans.objects.filter(pk=sid, user=u).first() if sid else None
            if s is None:
                # bu kuzatuv qo'shilishidan oldin ochilgan sessiya — endi ro'yxatga olinadi
                s = yarat(request, u)
            elif s.holat != Seans.Holat.FAOL:
                xodim = u.is_xodim
                request._seans_sabab = s.holat
                logout(request)
                messages.warning(request, "Bu qurilmadagi seans yakunlangan (boshqa qurilmadan yoki tizim ma'muri tomonidan). "
                                          "Qaytadan kiring.")
                return redirect("xodim_login" if xodim else "login")
            else:
                hozir = timezone.now()
                ip = _ip(request)
                if hozir - s.oxirgi_faollik > YANGILASH or (ip and ip != s.oxirgi_ip):
                    Seans.objects.filter(pk=s.pk).update(oxirgi_faollik=hozir, oxirgi_ip=ip or s.oxirgi_ip)
                    s.oxirgi_faollik, s.oxirgi_ip = hozir, ip or s.oxirgi_ip
            request.seans = s
        return self.get_response(request)
