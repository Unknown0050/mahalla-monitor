"""Sessiya muddati rolga qarab: xodim — qisqa (shaxsiy ma'lumotlar bilan ishlaydi), fuqaro — uzoq."""
import time

from django.conf import settings
from django.contrib.auth import logout
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import urlencode


class SessiyaMuddati:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated and u.is_xodim:
            s = request.session
            hozir = int(time.time())
            boshlangan = s.get("_xodim_boshlangan") or hozir
            oxirgi = s.get("_xodim_oxirgi") or hozir
            if (hozir - oxirgi > settings.SESSIYA_XODIM_HARAKATSIZ_DAQIQA * 60
                    or hozir - boshlangan > settings.SESSIYA_XODIM_SOAT * 3600):
                request._seans_sabab = "muddat"
                logout(request)
                messages.info(request, "Xavfsizlik uchun sessiya yakunlandi. Qaytadan kiring.")
                return redirect(reverse("xodim_login") + "?" + urlencode({"next": request.get_full_path()}))
            s["_xodim_boshlangan"] = boshlangan
            s["_xodim_oxirgi"] = hozir
            s.set_expiry(settings.SESSIYA_XODIM_HARAKATSIZ_DAQIQA * 60)
        return self.get_response(request)


class SozlashMajburiy:
    """Yettilik a'zosi yoki ma'mur ikkinchi parolni qo'ymaguncha faqat ikkinchi parol sahifasi (yoki ilova ulash),
    chiqish va statik fayllar ochiladi — asosiy parolning o'zi bilan fuqarolarning shaxsiy ma'lumotlariga kirib bo'lmaydi."""

    RUXSAT = ("/static/", "/favicon", "/chiqish/", "/logout/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated:
            from . import ikki_bosqich as ib

            if ib.sozlash_kerak(u):
                yol = request.path
                sozla = reverse("ikkinchi_parol")
                if yol not in (sozla, reverse("ikki_bosqich_sozla"), reverse("logout")) and not yol.startswith(self.RUXSAT):
                    if request.headers.get("x-requested-with") == "XMLHttpRequest" or yol.startswith("/api/"):
                        from django.http import JsonResponse
                        return JsonResponse({"xato": "Avval ikkinchi parolni qo'ying (Profil → Ikkinchi parol)."}, status=403)
                    return redirect(sozla)
        return self.get_response(request)
