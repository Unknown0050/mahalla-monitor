"""Demo rejimi (DEMO_REJIM=1) — Render'dagi ko'rgazma uchun.

Namunaviy hisoblarga ko'p odam bir vaqtda kiradi. Kimdir parolini yoki ikkinchi parolini o'zgartirsa, qolganlar
kira olmay qoladi — shuning uchun demo rejimida bu hisoblarning kirish ma'lumotlari o'zgartirilmaydi va
login bo'yicha bloklanmaydi (faqat login+IP). O'zi ro'yxatdan o'tgan hisoblarda hamma narsa odatdagidek ishlaydi.
"""
import re

from django.conf import settings
from django.contrib.auth.hashers import PBKDF2PasswordHasher

PAROL = "Mahalla2026!"          # namuna buyrug'idagi parol
IKKINCHI_PAROL = "Demo-2026"    # demo xodim va ma'mur hisoblarining ikkinchi paroli
NAMUNA_LOGIN = r"^(admin|(bodomzor|minor)_[a-z]+|fuqaro[0-9]*)$"
_NAMUNA = re.compile(NAMUNA_LOGIN)

XABAR = ("Bu namunaviy (demo) hisob — undan boshqa ko'ruvchilar ham foydalanadi, shuning uchun paroli, ikkinchi paroli "
         "va xavfsizlik sozlamalari o'zgartirilmaydi. Bu imkoniyatlarni sinash uchun o'zingiz ro'yxatdan o'ting.")

# Kirish sahifasida ko'rsatiladigan hisoblar
HISOBLAR_FUQARO = [("fuqaro", "«Temir daftar»dagi fuqaro, Bodomzor MFY")]
HISOBLAR_XODIM = [
    ("bodomzor_rais", "Bodomzor MFY raisi"),
    ("bodomzor_hokim", "Hokim yordamchisi"),
    ("bodomzor_yoshlar", "Yoshlar yetakchisi"),
    ("bodomzor_xotin", "Xotin-qizlar faoli"),
    ("bodomzor_profil", "Profilaktika inspektori"),
    ("admin", "Tizim ma'muri (/admin/)"),
]


class DemoPBKDF2(PBKDF2PasswordHasher):
    """Demo rejimi uchun yengilroq PBKDF2 (algoritm nomi o'sha — standart xeshlar ham tekshiriladi)."""
    iterations = 100_000


def yoqilgan():
    return bool(settings.DEMO_REJIM)


def namuna_login(username):
    return bool(_NAMUNA.match(username or ""))


def himoyalangan(user):
    """Demo rejimida namunaviy hisobmi (kirish ma'lumotlarini o'zgartirib bo'lmaydi)."""
    return yoqilgan() and bool(getattr(user, "is_authenticated", False)) and namuna_login(user.username)


def himoyasiz(queryset):
    """Admin amallari uchun: demo rejimida namunaviy hisoblarni chiqarib tashlaydi."""
    return queryset.exclude(username__regex=NAMUNA_LOGIN) if yoqilgan() else queryset
