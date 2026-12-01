"""Telegram xabarlari navbati: yozish va yuborish (Telegram cheklovlariga rioya qilib)."""
import logging
import time
from datetime import timedelta

from django.conf import settings

from django.utils import timezone

from . import api
from .models import ChiquvchiXabar, TelegramProfil

log = logging.getLogger("telegram_bot")

SONIYADA = 25            # Telegram: turli foydalanuvchilarga ~30 xabar/soniya — zaxira bilan 25
CHATGA_ORALIQ = 1.0      # bitta chatga ~1 xabar/soniya
QAYTA = [60, 300, 1800, 7200]   # 1, 5, 30, 120 daqiqa
MAX_URINISH = len(QAYTA) + 1


def navbatga(chat_id, matn, tugmalar=None):
    x = ChiquvchiXabar.objects.create(chat_id=chat_id, matn=matn[:4000], tugmalar=tugmalar)
    if settings.TELEGRAM_SYNC:   # testlar va ishchisiz sinov: darhol yuboramiz
        _yubor(x)
    return x


def _yubor(x):
    """Bitta xabarni yuboradi va holatini yangilaydi. Qaytaradi: (muvaffaqiyat, kutish_soniya)."""
    r = api.call("sendMessage", chat_id=x.chat_id, text=x.matn, parse_mode="HTML",
                 reply_markup=x.tugmalar, disable_web_page_preview=True)
    hozir = timezone.now()
    if r is not None:
        ChiquvchiXabar.objects.filter(pk=x.pk).update(holat="yuborildi", yuborilgan=hozir, urinish=x.urinish + 1, xato="")
        return True, 0
    xato = api.oxirgi_xato() or {"kod": -1, "matn": "noma'lum"}
    kod = xato.get("kod")
    if kod == 429:   # juda tez — urinish hisoblanmaydi, Telegram aytgan vaqtcha kutamiz
        kut = int(xato.get("retry_after") or 5)
        ChiquvchiXabar.objects.filter(pk=x.pk).update(keyingi_urinish=hozir + timedelta(seconds=kut), xato=xato["matn"])
        return False, kut
    if kod == 403 or (kod == 400 and "chat not found" in (xato.get("matn") or "").lower()):
        # foydalanuvchi botni bloklagan / chat yo'q — qayta urinish befoyda, bildirishnomani o'chiramiz
        ChiquvchiXabar.objects.filter(pk=x.pk).update(holat="bekor", urinish=x.urinish + 1, xato=xato["matn"])
        TelegramProfil.objects.filter(chat_id=x.chat_id).update(bildirishnoma=False)
        return False, 0
    n = x.urinish + 1
    if n >= MAX_URINISH or kod == 400:   # 400 — xabar noto'g'ri tuzilgan, qayta urinish befoyda
        ChiquvchiXabar.objects.filter(pk=x.pk).update(holat="xato", urinish=n, xato=xato["matn"])
        log.error("Telegram xabari yuborilmadi (%s urinish): %s", n, xato["matn"])
    else:
        ChiquvchiXabar.objects.filter(pk=x.pk).update(urinish=n, xato=xato["matn"],
                                                      keyingi_urinish=hozir + timedelta(seconds=QAYTA[n - 1]))
    return False, 0


def bosh(chegara=200, uxla=time.sleep):
    """Vaqti kelgan xabarlarni yuboradi. Qaytaradi: yuborilganlar soni."""
    if not api.yoqilgan():
        return 0
    soni = 0
    oxirgi_chat = {}
    boshlanish = time.monotonic()
    tayyor = list(ChiquvchiXabar.objects.filter(holat="kutmoqda", keyingi_urinish__lte=timezone.now())[:chegara])
    for i, x in enumerate(tayyor):
        # umumiy tezlik: soniyasiga SONIYADA tadan oshmasin
        if i and i % SONIYADA == 0:
            qoldi = 1.0 - (time.monotonic() - boshlanish)
            if qoldi > 0:
                uxla(qoldi)
            boshlanish = time.monotonic()
        # bir chatga ketma-ket xabarlar orasida pauza
        if x.chat_id in oxirgi_chat:
            qoldi = CHATGA_ORALIQ - (time.monotonic() - oxirgi_chat[x.chat_id])
            if qoldi > 0:
                uxla(qoldi)
        ok, kut = _yubor(x)
        oxirgi_chat[x.chat_id] = time.monotonic()
        if ok:
            soni += 1
        elif kut:          # 429 — butun navbatni to'xtatamiz, keyingi aylanishda davom etadi
            break
    return soni
