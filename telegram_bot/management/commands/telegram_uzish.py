"""Barcha Telegram bog'lanishlarini o'chirish: python manage.py telegram_uzish [--tasdiq]

Telegram bot yopilganda ishlating: foydalanuvchilarning Telegram profillari, bot suhbat holatlari, ulash havolalari
va navbatda kutayotgan xabarlar o'chiriladi. Shundan keyin bot qayta yoqilsa ham hech kim avtomatik ulangan bo'lmaydi
(har kim saytdan qayta ulashi kerak). Bundan tashqari @BotFather'da /revoke bilan tokenni bekor qilish tavsiya etiladi.
"""
from django.core.management.base import BaseCommand

from telegram_bot.models import ChiquvchiXabar, TelegramProfil, TgHolat, TgUlashKodi


class Command(BaseCommand):
    help = "Barcha foydalanuvchilarning Telegram bog'lanishlarini va navbatdagi xabarlarni o'chiradi"

    def add_arguments(self, parser):
        parser.add_argument("--tasdiq", action="store_true", help="So'ramasdan bajarish")

    def handle(self, *args, **o):
        n = TelegramProfil.objects.count()
        if not o["tasdiq"]:
            javob = input(f"{n} ta Telegram bog'lanishi o'chiriladi. Davom etilsinmi? [ha/yo'q]: ").strip().lower()
            if javob not in ("ha", "h", "yes", "y"):
                self.stdout.write("Bekor qilindi.")
                return
        TgHolat.objects.all().delete()
        TgUlashKodi.objects.all().delete()
        x = ChiquvchiXabar.objects.filter(holat="kutmoqda").update(holat="bekor", xato="Telegram yopildi")
        TelegramProfil.objects.all().delete()
        self.stdout.write(self.style.SUCCESS(f"{n} ta Telegram bog'lanishi o'chirildi, {x} ta navbatdagi xabar bekor qilindi."))
        self.stdout.write("Tavsiya: @BotFather → /revoke bilan bot tokenini bekor qiling va .env dan TELEGRAM_BOT_TOKEN ni o'chiring.")
