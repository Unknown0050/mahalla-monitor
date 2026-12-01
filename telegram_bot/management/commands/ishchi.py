"""Doimiy ishchi jarayoni: python manage.py ishchi

Bitta jarayon uchta ishni bajaradi:
  1. Telegram bot (long polling) — token bo'lsa;
  2. bildirishnomalar navbatini yuborish (ChiquvchiXabar);
  3. rejali vazifalar (muddat nazorati, ustuvorlik, kunlik eslatma, tozalash, zaxira).
Bir vaqtda faqat bitta ishchi ishlaydi (bazadagi ijara orqali). To'xtatish: Ctrl+C.
Serverda systemd (Linux) yoki NSSM (Windows) bilan doimiy xizmat qilib ishga tushiring — README'ga qarang.
"""
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from core import rejali
from telegram_bot import api, navbat
from telegram_bot.bot import handle_update

BUYRUQLAR = [
    {"command": "start", "description": "Boshlash / menyu"},
    {"command": "help", "description": "Bot imkoniyatlari"},
    {"command": "bekor", "description": "Joriy amalni bekor qilish"},
]
REJALI_ORALIQ = 60   # soniya


class Command(BaseCommand):
    help = "Ishchi jarayoni: Telegram bot + xabarlar navbati + rejali vazifalar"

    def add_arguments(self, parser):
        parser.add_argument("--bir-marta", action="store_true", help="Bir aylanish bajarib chiqish (tekshirish uchun)")
        parser.add_argument("--botsiz", action="store_true", help="Telegram botsiz (faqat navbat va rejali vazifalar)")

    def _bot_tayyorla(self):
        me = api.call("getMe")
        if not me:
            raise CommandError("Telegram'ga ulanib bo'lmadi: token noto'g'ri yoki internet yo'q.")
        self.stdout.write(self.style.SUCCESS(f"Bot: @{me.get('username')}"))
        if settings.TELEGRAM_BOT_USERNAME and settings.TELEGRAM_BOT_USERNAME.lower() != (me.get("username") or "").lower():
            self.stdout.write(self.style.WARNING(
                f".env dagi TELEGRAM_BOT_USERNAME ({settings.TELEGRAM_BOT_USERNAME}) haqiqiy nomga mos emas: {me.get('username')}"))
        api.call("deleteWebhook")
        api.call("setMyCommands", commands=BUYRUQLAR)

    def handle(self, *args, **o):
        bot = api.yoqilgan() and not o["botsiz"]
        if not bot and not o["botsiz"]:
            self.stdout.write(self.style.WARNING("Telegram bot o'chiq (TELEGRAM_YOQILGAN=0 yoki token yo'q) — faqat rejali vazifalar ishlaydi."))
        if not rejali.ijara_ol():
            raise CommandError("Boshqa ishchi allaqachon ishlayapti (2 daqiqa ichida javob bermasa, qayta urinib ko'ring).")
        if bot:
            self._bot_tayyorla()
        self.stdout.write(self.style.SUCCESS("Ishchi ishga tushdi (to'xtatish: Ctrl+C)"))
        offset, oxirgi_rejali = None, 0.0
        try:
            while True:
                close_old_connections()
                if not rejali.ijara_ol():
                    raise CommandError("Ijara boshqa ishchiga o'tdi — to'xtayapman.")
                if bot:
                    # navbatda xabar bo'lsa qisqa kutamiz, aks holda uzoq (long polling)
                    kut = 0 if o["bir_marta"] else (2 if navbat_bor() else 25)
                    updates = api.call("getUpdates", _http_timeout=kut + 15, timeout=kut, offset=offset,
                                       allowed_updates=["message", "callback_query"])
                    for upd in updates or []:
                        offset = upd["update_id"] + 1
                        handle_update(upd)   # ichida xatolar ushlanadi — bitta xabar ishchini to'xtatmaydi
                    navbat.bosh()
                    if updates is None and not o["bir_marta"]:
                        time.sleep(3)   # tarmoq xatosi
                if time.monotonic() - oxirgi_rejali >= REJALI_ORALIQ or o["bir_marta"]:
                    oxirgi_rejali = time.monotonic()
                    for nomi, ok in rejali.bajar().items():
                        self.stdout.write(f"{nomi}: {'ok' if ok else 'XATO'}")
                if o["bir_marta"]:
                    break
                if not bot:
                    time.sleep(REJALI_ORALIQ)
        except KeyboardInterrupt:
            self.stdout.write("Ishchi to'xtatildi.")
        finally:
            rejali.ijara_qaytar()


def navbat_bor():
    from django.utils import timezone

    from telegram_bot.models import ChiquvchiXabar

    return ChiquvchiXabar.objects.filter(holat="kutmoqda", keyingi_urinish__lte=timezone.now()).exists()
