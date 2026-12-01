"""Ochiq murojaatlarning ustuvorlik balini qayta hisoblaydi (kutish muddati har kuni oshadi).

Sahifalar ochilganda ham avtomatik yangilanadi; bu buyruqni kuniga bir marta rejalashtirish mumkin:
    python manage.py ustuvorlik_yangila
"""
from django.core.management.base import BaseCommand

from murojaat import services
from murojaat.models import Murojaat


class Command(BaseCommand):
    help = "Ochiq murojaatlarning ustuvorlik balini qayta hisoblaydi"

    def handle(self, *args, **opts):
        n = services.ballarni_yangila(Murojaat.objects.all())
        self.stdout.write(self.style.SUCCESS(f"Yangilandi: {n} ta murojaat"))
