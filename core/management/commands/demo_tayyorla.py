"""Demo bazani tayyorlash: python manage.py demo_tayyorla [--tez]

Render'da ikki bosqichda ishlatiladi:
- qurishda (render-build.sh): `demo_tayyorla` — jadvallar, ish kalendari, namunaviy ma'lumotlar, demo xodimlarning
  ikkinchi paroli. Qurish mashinasi kuchli, natija (baza va hujjat fayllari) tayyor obrazga kiradi;
- ishga tushishda (render-start.sh): `demo_tayyorla --tez` — bazani qaytadan qurmaydi, faqat vaqtlarni qurilgandan
  beri o'tgan vaqtga suradi (murojaat «3 soat oldin» kelgan bo'lsa, bir haftadan keyin ham «3 soat oldin» bo'lib qoladi).
  Bepul serverning kuchsiz protsessorida to'liq qurish ~25 soniya, surish esa bir soniyadan kam.

Faqat DEMO_REJIM=1 bo'lganda ishlaydi — haqiqiy tizimda ma'lumotlarni o'chirib yubormasligi uchun.
"""
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts import demo

def sana_fayli():
    """Baza qachon qurilgani (yoki oxirgi marta surilgani) yozilgan fayl — baza fayli yonida."""
    return Path(getattr(settings, "DEMO_SANA_FAYLI", settings.BASE_DIR / "demo_sana.txt"))


# Namunaviy ma'lumotlardagi «hozirga nisbatan» sanalar. Tug'ilgan sana, ish kalendari va kredit dasturining
# yangilangan sanasi surilmaydi. KPI oylari alohida (oy boshi bo'lib qolishi kerak).
SURILADI = {
    "murojaat.Murojaat": ["yaratilgan", "yangilangan", "hal_qilingan", "nazorat_muddati", "yuqori_vaqt",
                          "eskalatsiya_vaqt", "fuqaro_baho_vaqt", "birlashtirilgan_vaqt"],
    "murojaat.Harakat": ["vaqt"],
    "murojaat.DublikatNomzod": ["yaratilgan", "qaror_vaqt"],
    "accounts.User": ["date_joined", "last_login", "rozilik_vaqt", "tasdiqlangan_vaqt"],
    "accounts.DaftarTavsiya": ["yaratilgan", "qaror_vaqt", "muddat"],
    "core.KorishJurnali": ["vaqt"],
    "core.InfraHolat": ["yangilangan"],
    "core.KpiBaho": ["vaqt"],
    "core.RejaliVazifa": ["oxirgi_boshlanish", "oxirgi_muvaffaqiyat", "oxirgi_xato"],
    "kredit.KreditAriza": ["yaratilgan", "yangilangan"],
    "kredit.ArizaHarakat": ["vaqt"],
    "hujjat.Hujjat": ["yaratilgan"],
}


def _oy_qosh(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return d.replace(year=y, month=m + 1, day=1)


def sanalarni_sur(otdi, kun):
    """Nisbiy vaqtlarni oldinga suradi: vaqt (DateTime) maydonlari — aniq `otdi` ga, sana (Date) maydonlari — kalendar
    bo'yicha `kun` ga (bulk_update — auto_now ishga tushmaydi)."""
    from django.apps import apps
    from django.db import transaction

    jami = 0
    with transaction.atomic():
        for label, maydonlar in SURILADI.items():
            model = apps.get_model(label)
            qadam = {f: timedelta(days=kun) if model._meta.get_field(f).get_internal_type() == "DateField" else otdi
                     for f in maydonlar}
            ozgar = []
            for obj in model.objects.only("pk", *maydonlar).iterator(chunk_size=1000):
                bor = False
                for f in maydonlar:
                    v = getattr(obj, f)
                    if v is not None and qadam[f]:
                        setattr(obj, f, v + qadam[f])
                        bor = True
                if bor:
                    ozgar.append(obj)
            if ozgar:
                model.objects.bulk_update(ozgar, maydonlar, batch_size=500)
                jami += len(ozgar)
        # KPI oyi: oy boshi bo'lib qolishi kerak — necha oy o'tganiga qarab suriladi (kattasidan boshlab, unique buzilmasin)
        from core.models import KpiBaho
        bugun = timezone.localdate()
        avval = bugun - timedelta(days=kun)
        oy_farq = (bugun.year * 12 + bugun.month) - (avval.year * 12 + avval.month)
        if oy_farq:
            for b in KpiBaho.objects.order_by("-oy"):
                b.oy = _oy_qosh(b.oy, oy_farq)
                b.save(update_fields=["oy"])
    return jami


class Command(BaseCommand):
    help = "Demo rejimi uchun bazani namunaviy ma'lumotlar bilan to'ldiradi (faqat DEMO_REJIM=1)."

    def add_arguments(self, parser):
        parser.add_argument("--tez", action="store_true",
                            help="Baza oldindan qurilgan bo'lsa, faqat sanalarni bugunga suradi (Render'da ishga tushishda).")

    def handle(self, *args, **opts):
        if not demo.yoqilgan():
            raise CommandError("Bu buyruq faqat demo rejimida ishlaydi (DEMO_REJIM=1). Haqiqiy tizimda ishlatmang: "
                               "u barcha ma'lumotlarni o'chirib, namunaviy ma'lumotlar bilan almashtiradi.")
        hozir = timezone.now()
        bugun = timezone.localdate(hozir)
        fayl = sana_fayli()
        if opts["tez"] and fayl.exists():
            try:
                qurilgan = datetime.fromisoformat(fayl.read_text().strip())
            except ValueError:
                qurilgan = None
            if qurilgan:
                otdi = hozir - qurilgan
                if otdi > timedelta(minutes=1):
                    kun = (bugun - timezone.localdate(qurilgan)).days
                    n = sanalarni_sur(otdi, kun)
                    self._kalendar(bugun)
                    fayl.write_text(hozir.isoformat())
                    self.stdout.write(self.style.SUCCESS(
                        f"Demo baza tayyor: vaqtlar {otdi.total_seconds() / 3600:.1f} soatga surildi ({n} yozuv)."))
                else:
                    self.stdout.write(self.style.SUCCESS("Demo baza tayyor (hozirgina qurilgan)."))
                return

        call_command("migrate", interactive=False, verbosity=0)
        self._kalendar(bugun)
        call_command("namuna", tozala=True, verbosity=0)

        from django.contrib.auth.hashers import make_password
        from django.db.models import Q

        from accounts.models import User

        xesh = make_password(demo.IKKINCHI_PAROL)   # bir marta (PBKDF2 ataylab sekin)
        n = User.objects.filter(username__regex=demo.NAMUNA_LOGIN).filter(
            Q(rol__in=["xodim", "admin"]) | Q(is_superuser=True)).update(ikkinchi_parol=xesh, ikki_xato=0, ikki_xato_vaqt=None)
        fayl.write_text(timezone.now().isoformat())
        self.stdout.write(self.style.SUCCESS(
            f"Demo baza tayyor: {User.objects.count()} foydalanuvchi, {n} ta xodimga ikkinchi parol qo'yildi."))

    def _kalendar(self, bugun):
        from core.models import IshKalendari
        for y in (bugun.year, bugun.year + 1):
            if not IshKalendari.objects.filter(sana__year=y).exists():
                call_command("kalendar_yukla", str(y), verbosity=0)
