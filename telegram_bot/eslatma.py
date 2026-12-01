"""Yettilik a'zolariga kunlik eslatma (botda, belgilangan soatda bir marta)."""
from django.conf import settings
from django.utils import timezone

from accounts.models import DaftarTavsiya
from murojaat.models import Murojaat

from .matn import e, url_tugma
from .models import TelegramProfil
from .notify import yubor


def kunlik(hozir=None):
    """Belgilangan soatdan keyin har bir xodimga kuniga bir marta qisqa hisobot yuboradi. Yuborilganlar sonini qaytaradi."""
    hozir = timezone.localtime(hozir or timezone.now())
    if hozir.hour < settings.TELEGRAM_ESLATMA_SOAT:
        return 0
    bugun = hozir.date()
    soni = 0
    for p in TelegramProfil.objects.select_related("user").filter(bildirishnoma=True, user__is_active=True, user__rol__in=["xodim", "admin"]).exclude(oxirgi_eslatma=bugun):
        u = p.user
        ochiq = Murojaat.objects.exclude(holat__in=["hal", "rad"]).filter(masul=u)
        jami = ochiq.count()
        otgan = ochiq.filter(nazorat_muddati__lt=bugun, asosiy__isnull=True).count()
        hokimlik = ochiq.filter(eskalatsiya=2, asosiy__isnull=True).count()
        shosh = ochiq.filter(ustuvorlik=4).count()
        daftar = DaftarTavsiya.objects.filter(holat="kutilmoqda", fuqaro__mahalla_id=u.mahalla_id).count() if u.lavozim == "rais" else 0
        daftar_otgan = DaftarTavsiya.objects.filter(holat="kutilmoqda", fuqaro__mahalla_id=u.mahalla_id, muddat__lt=bugun).count() if u.lavozim == "rais" else 0
        p.oxirgi_eslatma = bugun
        p.save(update_fields=["oxirgi_eslatma"])
        if not (jami or daftar):
            continue
        q = [f"☀️ <b>Xayrli kun, {e(u.first_name or u.username)}!</b>", "",
             f"Sizdagi ochiq murojaatlar: <b>{jami}</b>"]
        if shosh:
            q.append(f"‼️ Shoshilinch: <b>{shosh}</b>")
        if otgan:
            q.append(f"⏰ Nazorat muddati o'tgan: <b>{otgan}</b>")
        if hokimlik:
            q.append(f"🏛 Hokimlik nazoratida: <b>{hokimlik}</b>")
        if daftar:
            q.append(f"🗂 Qaroringizni kutayotgan daftar takliflari: <b>{daftar}</b>" + (f" (muddati o'tgan: {daftar_otgan})" if daftar_otgan else ""))
        q.append("\nRo'yxat: «📥 Mening navbatim» tugmasi.")
        tugma = url_tugma("🌐 Panelni ochish", "/kabinet/")
        if yubor(u, "\n".join(q), {"inline_keyboard": [tugma]} if tugma else None):
            soni += 1
    return soni
