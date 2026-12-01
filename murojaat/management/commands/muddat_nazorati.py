"""Qonuniy nazorat muddatlarini tekshiradi: muddat yaqin — eslatma, o'tdi — rais nazorati,
o'tganiga 3 ish kunidan oshdi — hokimlik nazorati. Sahifalar ochilganda va botning kunlik
eslatmasida ham avtomatik bajariladi; serverda kuniga bir marta rejalashtirish mumkin:
    python manage.py muddat_nazorati
"""
from django.core.management.base import BaseCommand

from murojaat import services


class Command(BaseCommand):
    help = "Murojaatlarning nazorat muddatlarini tekshiradi va eskalatsiya qiladi"

    def handle(self, *args, **opts):
        r = services.muddat_nazorati()
        self.stdout.write(self.style.SUCCESS(
            f"Eslatma: {r['ogohlantirish']}, rais nazoratiga: {r['rais']}, hokimlik nazoratiga: {r['hokimlik']}"))
