"""Dublikat juftliklarini qayta hisoblash: python manage.py dublikat_qayta_hisobla

Algoritm yangilangandan keyin (yoki birinchi o'rnatishda) bir marta ishga tushiring. Har kecha ishchi ham bajaradi.
Xodim qarorlari («birlashtirildi», «dublikat emas») o'zgarmaydi."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core import dublikat as dub
from murojaat import services
from murojaat.models import Murojaat


class Command(BaseCommand):
    help = "Ochiq murojaatlar uchun dublikat juftliklarini qayta hisoblaydi"

    def handle(self, *args, **o):
        n, top = qayta_hisobla()
        self.stdout.write(self.style.SUCCESS(f"{n} ta murojaat tekshirildi, {top} ta o'xshashlik topildi."))


def qayta_hisobla():
    qs = Murojaat.objects.filter(asosiy__isnull=True, kategoriya__in=services.DUBLIKAT_MASALALAR,
                                 yaratilgan__gte=timezone.now() - timedelta(days=dub.KUN)).exclude(holat__in=services.YOPIQ)
    n = top = 0
    for m in qs.order_by("yaratilgan").iterator():
        top += services.nomzod_hisobla(m)
        n += 1
    return n, top
