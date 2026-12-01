"""Rejali vazifalarni bir marta bajaradi — cron yoki Windows Task Scheduler uchun (har 15 daqiqada).

Odatda `python manage.py ishchi` yetarli (u bularni o'zi bajaradi). Ishchi ishlatilmasa:
  Linux:   */15 * * * *  cd /srv/mahalla && .venv/bin/python manage.py rejali
  Windows: Task Scheduler → har 15 daqiqada → python manage.py rejali
"""
from django.core.management.base import BaseCommand

from core import rejali


class Command(BaseCommand):
    help = "Vaqti kelgan rejali vazifalarni bajaradi (muddat nazorati, ustuvorlik, eslatma, tozalash, zaxira)"

    def add_arguments(self, parser):
        parser.add_argument("--hammasi", action="store_true", help="Vaqtidan qat'i nazar hammasini bajarish")
        parser.add_argument("--faqat", nargs="+", choices=list(rejali.VAZIFALAR), help="Faqat shu vazifalar")

    def handle(self, *args, **o):
        natija = rejali.bajar(hammasi=o["hammasi"], faqat=o["faqat"])
        if not natija:
            self.stdout.write("Vaqti kelgan vazifa yo'q.")
        for nomi, ok in natija.items():
            self.stdout.write((self.style.SUCCESS if ok else self.style.ERROR)(f"{nomi}: {'bajarildi' if ok else 'XATO (admin → Rejali vazifalar)'}"))
