"""locale/tarjimalar.py lug'atidan boshqaruv paneli uchun o'zbekcha .po va .mo fayllarini yaratadi.

GNU gettext (msgfmt) talab qilinmaydi — .mo fayli Python bilan yoziladi:
    python manage.py tarjima_yangila
"""
import importlib.util
import struct

from django.conf import settings
from django.core.management.base import BaseCommand


def mo_yoz(lugat, yol):
    """GNU .mo formatida yozadi (sarlavha + tartiblangan juftliklar)."""
    juft = {"": "Content-Type: text/plain; charset=UTF-8\nLanguage: uz\nPlural-Forms: nplurals=2; plural=(n != 1);\n"}
    juft.update(lugat)
    kalitlar = sorted(juft)
    ids = b""
    strs = b""
    offs = []
    for k in kalitlar:
        kb, vb = k.encode(), juft[k].encode()
        offs.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\0"
        strs += vb + b"\0"
    n = len(kalitlar)
    kstart = 7 * 4 + 16 * n
    vstart = kstart + len(ids)
    jadval_k, jadval_v = [], []
    for o1, l1, o2, l2 in offs:
        jadval_k += [l1, o1 + kstart]
        jadval_v += [l2, o2 + vstart]
    sarlavha = struct.pack("Iiiiiii", 0x950412DE, 0, n, 7 * 4, 7 * 4 + n * 8, 0, 0)
    with open(yol, "wb") as f:
        f.write(sarlavha + struct.pack(f"{len(jadval_k)}i", *jadval_k) + struct.pack(f"{len(jadval_v)}i", *jadval_v) + ids + strs)


def po_yoz(lugat, yol):
    def q(s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'

    qator = ['msgid ""', 'msgstr ""', '"Content-Type: text/plain; charset=UTF-8\\n"', '"Language: uz\\n"', ""]
    for k in sorted(lugat):
        qator += [f"msgid {q(k)}", f"msgstr {q(lugat[k])}", ""]
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(qator))


class Command(BaseCommand):
    help = "Boshqaruv paneli o'zbekcha tarjimalarini yangilaydi"

    def handle(self, *args, **opts):
        papka = settings.BASE_DIR / "locale"
        spec = importlib.util.spec_from_file_location("tarjimalar", papka / "tarjimalar.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        chiqish = papka / "uz" / "LC_MESSAGES"
        chiqish.mkdir(parents=True, exist_ok=True)
        po_yoz(mod.TARJIMA, chiqish / "django.po")
        mo_yoz(mod.TARJIMA, chiqish / "django.mo")
        self.stdout.write(self.style.SUCCESS(f"{len(mod.TARJIMA)} ta tarjima yozildi: {chiqish}"))
