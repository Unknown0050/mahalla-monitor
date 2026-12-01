"""Demo bazani tayyorlash: python manage.py demo_tayyorla

Render'da har ishga tushishda (render-start.sh) chaqiriladi: jadvallarni yaratadi, ish kalendarini yuklaydi,
namunaviy ma'lumotlarni qaytadan to'ldiradi va demo xodimlarga ma'lum ikkinchi parol qo'yadi.
Faqat DEMO_REJIM=1 bo'lganda ishlaydi — haqiqiy tizimda ma'lumotlarni o'chirib yubormasligi uchun.
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts import demo


class Command(BaseCommand):
    help = "Demo rejimi uchun bazani namunaviy ma'lumotlar bilan qaytadan to'ldiradi (faqat DEMO_REJIM=1)."

    def handle(self, *args, **opts):
        if not demo.yoqilgan():
            raise CommandError("Bu buyruq faqat demo rejimida ishlaydi (DEMO_REJIM=1). Haqiqiy tizimda ishlatmang: "
                               "u barcha ma'lumotlarni o'chirib, namunaviy ma'lumotlar bilan almashtiradi.")
        call_command("migrate", interactive=False, verbosity=0)
        yil = timezone.localdate().year
        for y in (yil, yil + 1):
            call_command("kalendar_yukla", str(y), verbosity=0)
        call_command("namuna", tozala=True, verbosity=0)

        from accounts.models import User

        from django.contrib.auth.hashers import make_password
        from django.db.models import Q

        xesh = make_password(demo.IKKINCHI_PAROL)   # bir marta (PBKDF2 sekin)
        n = User.objects.filter(username__regex=demo.NAMUNA_LOGIN).filter(
            Q(rol__in=["xodim", "admin"]) | Q(is_superuser=True)).update(ikkinchi_parol=xesh, ikki_xato=0, ikki_xato_vaqt=None)
        self.stdout.write(self.style.SUCCESS(
            f"Demo baza tayyor: {User.objects.count()} foydalanuvchi, {n} ta xodimga ikkinchi parol qo'yildi."))
