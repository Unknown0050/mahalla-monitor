"""Zaxira nusxa: python manage.py zaxira [--tekshir [FAYL]] [--ochish FAYL PAPKA] [--royxat] [--kalit-yarat]"""
from django.core.management.base import BaseCommand, CommandError

from core import zaxira


class Command(BaseCommand):
    help = "Baza va yuklangan fayllarning zaxira nusxasini oladi, tekshiradi yoki ochadi"

    def add_arguments(self, parser):
        parser.add_argument("--tekshir", nargs="?", const="", metavar="FAYL", help="Nusxani ochib tekshirish (sukut: oxirgisi)")
        parser.add_argument("--ochish", nargs=2, metavar=("FAYL", "PAPKA"), help="Nusxani papkaga ochish (qo'lda tiklash uchun)")
        parser.add_argument("--royxat", action="store_true", help="Mavjud nusxalar ro'yxati")
        parser.add_argument("--kalit-yarat", action="store_true", help="Shifrlash kaliti yaratish (.env ga ZAXIRA_KALIT=...)")

    def handle(self, *args, **o):
        if o["kalit_yarat"]:
            self.stdout.write("Quyidagi qatorni .env fayliga yozing va kalitni qog'ozda xavfsiz joyda ham saqlang\n"
                              "(kalit yo'qolsa, nusxalarni ochib bo'lmaydi):\n")
            self.stdout.write(f"ZAXIRA_KALIT={zaxira.kalit_yarat()}")
            return
        if o["royxat"]:
            for p in zaxira.nusxalar():
                self.stdout.write(f"{p.name}  {p.stat().st_size / 1e6:.2f} MB")
            return
        if o["ochish"]:
            zaxira.och(*o["ochish"])
            self.stdout.write(self.style.SUCCESS(f"Ochildi: {o['ochish'][1]}"))
            return
        if o["tekshir"] is not None:
            try:
                h = zaxira.tekshir(o["tekshir"] or None)
            except (FileNotFoundError, ValueError) as e:
                raise CommandError(str(e))
            self.stdout.write(f"Fayl: {h['fayl']} ({h['hajm_mb']} MB), media fayllar: {h['media_fayllar']}")
            self.stdout.write(f"Butunlik: {h['butunlik']}")
            for t, (n, hozir) in h.get("jadvallar", {}).items():
                self.stdout.write(f"  {t}: nusxada {n}, hozir {hozir}")
            if h["butunlik"] != "ok":
                raise CommandError("Nusxa buzilgan!")
            self.stdout.write(self.style.SUCCESS("Nusxa yaroqli."))
            return
        p = zaxira.zaxira_ol()
        self.stdout.write(self.style.SUCCESS(f"Zaxira nusxa: {p} ({p.stat().st_size / 1e6:.2f} MB)"))
