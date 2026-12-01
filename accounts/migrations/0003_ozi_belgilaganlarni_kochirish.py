"""Fuqaro o'zi belgilagan, lekin mahalla tasdiqlamagan daftar belgilarini
yettilik ko'rib chiqadigan takliflarga aylantiradi va belgilarni olib tashlaydi."""
from django.db import migrations

DAFTARLAR = ["temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan"]


def kochir(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    DaftarTavsiya = apps.get_model("accounts", "DaftarTavsiya")
    for u in User.objects.filter(rol="fuqaro", daftar_tasdiqlangan=False):
        bor = [d for d in DAFTARLAR if getattr(u, d)]
        if not bor:
            continue
        for d in bor:
            DaftarTavsiya.objects.create(
                fuqaro=u, daftar=d, amal="kiritish", holat="kutilmoqda",
                asos="Fuqaro ro'yxatdan o'tishda o'zi belgilagan. Davlat ro'yxati bilan solishtirib, yettilikda ko'rib chiqish kerak.",
            )
            setattr(u, d, False)
        u.save(update_fields=bor)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_daftar_tavsiya")]
    operations = [migrations.RunPython(kochir, migrations.RunPython.noop)]
