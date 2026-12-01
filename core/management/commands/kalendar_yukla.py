"""Ish kalendarini to'ldirish: python manage.py kalendar_yukla 2027

Doimiy bayramlar har yili qo'shiladi. Ko'chirishlar, qo'shimcha dam olish kunlari va hayit sanalari
har yili Prezident qarori bilan e'lon qilinadi — ularni admin → «Ish kalendari» bo'limida kiriting.
2026 yil uchun qaror (yuz.uz) bo'yicha ko'chirishlar tayyor kiritilgan.
"""
from datetime import date

from django.core.management.base import BaseCommand

from core.models import IshKalendari

DOIMIY = [
    ((1, 1), "Yangi yil"),
    ((3, 8), "Xotin-qizlar kuni"),
    ((3, 21), "Navro'z bayrami"),
    ((5, 9), "Xotira va qadrlash kuni"),
    ((9, 1), "Mustaqillik kuni"),
    ((10, 1), "O'qituvchi va murabbiylar kuni"),
    ((12, 8), "Konstitutsiya kuni"),
]

# 2026: «Rasmiy sanalarni nishonlash davrida qo'shimcha ishlanmaydigan kunlarni belgilash va
# dam olish kunlarini ko'chirish to'g'risida» qaror (besh kunlik ish haftasi uchun)
QAROR = {
    2026: [
        (date(2026, 1, 2), "dam", "Qo'shimcha dam olish kuni"),
        (date(2026, 3, 9), "dam", "8-mart (yakshanba) dan ko'chirilgan"),
        (date(2026, 3, 23), "dam", "Navro'z (shanba) dan ko'chirilgan"),
        (date(2026, 5, 11), "dam", "9-may (shanba) dan ko'chirilgan"),
        (date(2026, 5, 28), "dam", "Qo'shimcha dam olish kuni"),
        (date(2026, 5, 29), "dam", "Qo'shimcha dam olish kuni"),
        (date(2026, 8, 31), "dam", "Qo'shimcha dam olish kuni"),
        (date(2026, 12, 12), "ish", "Ish kuni (dam olish kuni 31-dekabrga ko'chirilgan)"),
        (date(2026, 12, 31), "dam", "12-dekabr (shanba) dan ko'chirilgan"),
    ],
}


class Command(BaseCommand):
    help = "Ish kalendariga yilning doimiy bayramlarini (va ma'lum qaror ko'chirishlarini) qo'shadi"

    def add_arguments(self, parser):
        parser.add_argument("yil", type=int)

    def handle(self, *args, yil, **o):
        qoshildi = 0
        for (oy, kun), nomi in DOIMIY:
            d = date(yil, oy, kun)
            _, yangi = IshKalendari.objects.get_or_create(sana=d, defaults={"tur": "dam", "izoh": nomi})
            qoshildi += yangi
        for d, tur, izoh in QAROR.get(yil, []):
            _, yangi = IshKalendari.objects.update_or_create(sana=d, defaults={"tur": tur, "izoh": izoh})
            qoshildi += yangi
        self.stdout.write(self.style.SUCCESS(f"{yil}: {qoshildi} ta kun qo'shildi."))
        self.stdout.write(self.style.WARNING(
            "Ramazon va Qurbon hayiti sanalari hamda shu yilgi ko'chirishlarni Prezident qaroridan olib, "
            "admin → «Ish kalendari» bo'limida kiriting." if yil not in QAROR else
            "Ramazon va Qurbon hayiti sanalarini (alohida qaror) admin → «Ish kalendari» bo'limida kiriting."))
