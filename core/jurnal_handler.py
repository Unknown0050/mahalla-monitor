"""Jiddiy xatolar haqida tizim ma'murlariga Telegram orqali qisqa xabar.

Takroriy xatolar 10 daqiqada bittaga cheklanadi; xabar navbat (ChiquvchiXabar) orqali ketadi,
shuning uchun so'rovni sekinlashtirmaydi va Telegram ishlamasa ham yo'qolmaydi.
Shaxsiy ma'lumot (so'rov tanasi, cookie) yuborilmaydi — faqat xato turi, joyi va manzil."""
import hashlib
import logging
import threading
import time

_oxirgi = {}
_qulf = threading.Lock()
TAKROR_SONIYA = 600


class TelegramXatoHandler(logging.Handler):
    def emit(self, record):
        try:
            imzo = f"{record.name}:{record.pathname}:{record.lineno}:{record.exc_info[0] if record.exc_info else ''}"
            k = hashlib.sha1(imzo.encode(), usedforsecurity=False).hexdigest()
            hozir = time.time()
            with _qulf:
                if hozir - _oxirgi.get(k, 0) < TAKROR_SONIYA:
                    return
                _oxirgi[k] = hozir
            req = getattr(record, "request", None)
            yol = f"{req.method} {req.path}" if req is not None else ""
            tur = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else record.levelname
            matn = (f"⚠️ <b>Tizimda xato</b>\n{tur}: {str(record.getMessage())[:300]}\n"
                    f"{yol}\n<code>{record.pathname.rsplit('/', 1)[-1]}:{record.lineno}</code>")
            from telegram_bot.notify import mamurlarga

            mamurlarga(matn)
        except Exception:  # jurnal yozuvchisi hech qachon o'zi xato chiqarmasligi kerak
            pass
