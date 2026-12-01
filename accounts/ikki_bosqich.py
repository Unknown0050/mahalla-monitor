"""Ikki bosqichli kirish.

Asosiy usul — **ikkinchi parol**: hisob egasi Profil'da o'zi qo'yadi; kirishda login va paroldan keyin so'raladi.
Yettilik a'zolari va ma'murlar uchun majburiy, fuqarolar uchun ixtiyoriy. Bazada faqat xeshi saqlanadi
(Django parol xeshi — PBKDF2), asosiy paroldan farqli bo'lishi shart.

Qo'shimcha (ixtiyoriy) usul — telefondagi autentifikator ilovasi (TOTP, RFC 6238). Ikkalasi yoqilgan bo'lsa,
kirishda ikkalasi ham so'raladi. Zaxira kod ikkinchi bosqichni to'liq almashtiradi (telefon yo'qolganda yoki
ikkinchi parol unutilganda — bir martalik).

Nega Telegram emas: Telegram akkaunti buzilsa, kod ham, bot orqali ma'lumotlar ham begona qo'lga o'tadi.
Autentifikator ilovasi (Google Authenticator, Microsoft Authenticator, Aegis, FreeOTP va h.k.) internetsiz
ishlaydi, kod faqat telefonning o'zida 30 soniyada bir yangilanadi va hech qayerga yuborilmaydi.

- kalit bazada shifrlangan holda saqlanadi (SECRET_KEY'dan hosil qilingan kalit bilan, Fernet);
- bitta kod ikki marta ishlatilmaydi (oxirgi ishlatilgan vaqt oralig'i saqlanadi);
- telefon soati biroz farq qilsa ham ishlaydi (±30 soniya);
- 15 daqiqada 10 marta xato kiritilsa — 15 daqiqa blok (parol to'g'ri bo'lsa ham kodni terib ko'rib bo'lmaydi);
- telefon yo'qolsa — bir martalik zaxira kodlar (8 ta) yoki ma'mur qayta tiklaydi;
- «Mahalla yettiligi» a'zolari va ma'murlar uchun ikkinchi parol majburiy (IKKI_BOSQICH_XODIM).
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import ZaxiraKod

DAVR = 30            # soniya
RAQAM = 6
OYNA = 1             # ±1 davr (telefon soati farqi uchun)
MAX_XATO = 10
BLOK = timedelta(minutes=15)
ZAXIRA_SONI = 8
NOMI = "Mahalla Monitor"
_ALIFBO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # chalkash belgilar (0/O, 1/I) yo'q


# ------------------------------------------------------------------ TOTP algoritmi (RFC 6238 / 4226)
def yangi_kalit():
    """160 bitli tasodifiy kalit, base32 (ilovaga qo'lda kiritish uchun ham qulay)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _b32(kalit):
    kalit = kalit.replace(" ", "").upper()
    return base64.b32decode(kalit + "=" * (-len(kalit) % 8))


def kod(kalit, oraliq):
    """`oraliq` (Unix vaqti // 30) uchun 6 xonali kod."""
    h = hmac.new(_b32(kalit), struct.pack(">Q", oraliq), hashlib.sha1).digest()
    o = h[-1] & 0x0F
    n = (struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** RAQAM
    return f"{n:0{RAQAM}d}"


def hozirgi_oraliq(t=None):
    return int((time.time() if t is None else t) // DAVR)


def tekshir_kod(kalit, kiritilgan, oxirgi=0, t=None):
    """To'g'ri bo'lsa ishlatilgan oraliqni, aks holda None qaytaradi. `oxirgi` dan eski/teng oraliq qabul qilinmaydi
    (bitta kodni qayta ishlatib bo'lmaydi)."""
    kiritilgan = "".join(ch for ch in (kiritilgan or "") if ch.isdigit())
    if len(kiritilgan) != RAQAM:
        return None
    hozir = hozirgi_oraliq(t)
    for d in range(-OYNA, OYNA + 1):
        o = hozir + d
        if o > oxirgi and constant_time_compare(kod(kalit, o), kiritilgan):
            return o
    return None


def uri(kalit, user):
    """Autentifikator ilovasi QR-kodi uchun manzil (otpauth://)."""
    hisob = quote(f"{NOMI}:{user.username}")
    return f"otpauth://totp/{hisob}?secret={kalit}&issuer={quote(NOMI)}&digits={RAQAM}&period={DAVR}&algorithm=SHA1"


def qr_svg(matn):
    import segno

    return segno.make(matn, error="l").svg_inline(dark="#000000", light="#ffffff", border=4, omitsize=True)  # viewBox — CSS bilan to'liq masshtablanadi


# ------------------------------------------------------------------ kalitni shifrlash
def _fernet():
    from cryptography.fernet import Fernet

    k = hashlib.sha256((settings.SECRET_KEY + "|ikki-bosqich-totp").encode()).digest()
    return Fernet(base64.urlsafe_b64encode(k))


def shifrla(kalit):
    return _fernet().encrypt(kalit.encode()).decode()


def ochish(shifrlangan):
    return _fernet().decrypt(shifrlangan.encode()).decode()


# ------------------------------------------------------------------ foydalanuvchi darajasi
IKKINCHI_MIN = 6
_ODDIY = {"123456", "1234567", "12345678", "123456789", "111111", "000000", "654321", "qwerty", "qwerty123",
          "parol", "parol123", "password", "mahalla", "mahalla123", "112233", "121212", "123123"}


def majburiy(user):
    return bool(settings.IKKI_BOSQICH_XODIM and user.is_xodim)


def parol_bor(user):
    return bool(user.ikkinchi_parol)


def ilova_bor(user):
    return bool(user.ikki_bosqich and user.totp_kalit)


def kerak(user):
    """Kirishda ikkinchi bosqich so'ralishi kerakmi: ikkinchi parol yoki ilova yoqilgan bo'lsa."""
    return parol_bor(user) or ilova_bor(user)


def sozlash_kerak(user):
    """Xodim/ma'mur, lekin ikkinchi parol (yoki ilova) hali qo'yilmagan — tizimdan foydalanishdan oldin qo'yishi shart."""
    return majburiy(user) and not kerak(user)


def ikkinchi_parol_xatosi(user, yangi, takror):
    """Yangi ikkinchi parol talablarga javob bermasa — xato matni, aks holda None."""
    yangi = yangi or ""
    if len(yangi) < IKKINCHI_MIN:
        return f"Ikkinchi parol kamida {IKKINCHI_MIN} belgidan iborat bo'lsin."
    if yangi != (takror or ""):
        return "Ikkinchi parol va uning takrori bir xil emas."
    if user.check_password(yangi):
        return "Ikkinchi parol asosiy paroldan farqli bo'lishi kerak."
    if yangi.lower() in _ODDIY or yangi.lower() == user.username.lower() or len(set(yangi)) <= 2:
        return "Bu parol juda oddiy — taxmin qilish oson. Boshqasini tanlang."
    if user.telefon and "".join(ch for ch in user.telefon if ch.isdigit()).endswith(yangi):
        return "Telefon raqamingizni ikkinchi parol qilmang."
    return None


def ikkinchi_parol_qoy(user, yangi):
    user.ikkinchi_parol = make_password(yangi)
    user.ikki_xato, user.ikki_xato_vaqt = 0, None
    user.save(update_fields=["ikkinchi_parol", "ikki_xato", "ikki_xato_vaqt"])


def ikkinchi_parol_ochir(user):
    user.ikkinchi_parol = ""
    user.save(update_fields=["ikkinchi_parol"])
    if not kerak(user):
        ZaxiraKod.objects.filter(user=user).delete()


def ulash(user, kalit):
    user.totp_kalit = shifrla(kalit)
    user.totp_oxirgi = hozirgi_oraliq()
    user.ikki_bosqich = True
    user.ikki_xato, user.ikki_xato_vaqt = 0, None
    user.save(update_fields=["totp_kalit", "totp_oxirgi", "ikki_bosqich", "ikki_xato", "ikki_xato_vaqt"])


def ochirish(user):
    """Ilovani uzish (ikkinchi parol qolsa, zaxira kodlar ham qoladi)."""
    user.totp_kalit = ""
    user.totp_oxirgi = 0
    user.ikki_bosqich = False
    user.save(update_fields=["totp_kalit", "totp_oxirgi", "ikki_bosqich"])
    if not kerak(user):
        ZaxiraKod.objects.filter(user=user).delete()


def bloklangan(user):
    """Ko'p xato kiritilgan bo'lsa — blok tugaguncha qolgan vaqt (timedelta), aks holda None."""
    if user.ikki_xato >= MAX_XATO and user.ikki_xato_vaqt:
        qoldi = user.ikki_xato_vaqt + BLOK - timezone.now()
        if qoldi.total_seconds() > 0:
            return qoldi
    return None


def _xato(user):
    hozir = timezone.now()
    if not user.ikki_xato_vaqt or hozir - user.ikki_xato_vaqt > BLOK:
        user.ikki_xato = 0
    user.ikki_xato += 1
    user.ikki_xato_vaqt = hozir
    user.save(update_fields=["ikki_xato", "ikki_xato_vaqt"])


def _xesh(k):
    return salted_hmac("mahalla-ikki-bosqich", k).hexdigest()


def _normal(k):
    return "".join(ch for ch in (k or "").upper() if ch.isalnum())


def _zaxira_ishlat(user, qiymat):
    k = _normal(qiymat)
    if len(k) != 8:
        return False
    h = _xesh(k)
    for z in ZaxiraKod.objects.filter(user=user, ishlatilgan__isnull=True):
        if constant_time_compare(z.kod_hash, h):
            z.ishlatilgan = timezone.now()
            z.save(update_fields=["ishlatilgan"])
            return True
    return False


def _ilova_togri(user, kod_):
    k = _normal(kod_)
    if not (k.isdigit() and len(k) == RAQAM):
        return False
    try:
        kalit = ochish(user.totp_kalit)
    except Exception:
        return False
    o = tekshir_kod(kalit, k, user.totp_oxirgi)
    if o is None:
        return False
    user.totp_oxirgi = o
    user.save(update_fields=["totp_oxirgi"])
    return True


def tekshir(user, kod=None, ikkinchi=None):
    """Kirishdagi ikkinchi bosqich: yoqilgan har bir usul to'g'ri bo'lishi kerak (ikkinchi parol va/yoki ilova kodi).
    Zaxira kod (istalgan maydonga kiritilgan) ikkinchi bosqichni to'liq almashtiradi.
    Qaytaradi: (to'g'ri: bool, xabar: str). Xabar "zaxira" — zaxira kod ishlatildi."""
    qoldi = bloklangan(user)
    if qoldi:
        return False, f"Juda ko'p noto'g'ri urinish. {int(qoldi.total_seconds() // 60) + 1} daqiqadan keyin qayta urinib ko'ring."
    if not (kod or ikkinchi):
        return False, "Ikkinchi bosqich ma'lumotini kiriting."
    ok = True
    if parol_bor(user):
        ok = bool(ikkinchi) and check_password(ikkinchi, user.ikkinchi_parol)
    if ok and ilova_bor(user):
        ok = _ilova_togri(user, kod)
    if ok:
        user.ikki_xato = 0
        user.save(update_fields=["ikki_xato"])
        return True, ""
    # zaxira kod: ikkinchi parol yoki kod maydoniga kiritilgan bo'lishi mumkin
    for qiymat in (kod, ikkinchi):
        if qiymat and _zaxira_ishlat(user, qiymat):
            user.ikki_xato = 0
            user.save(update_fields=["ikki_xato"])
            return True, "zaxira"
    _xato(user)
    qoldi_urinish = MAX_XATO - user.ikki_xato
    if qoldi_urinish <= 0:
        return False, "Juda ko'p noto'g'ri urinish. 15 daqiqadan keyin qayta urinib ko'ring."
    nima = " va ".join(x for x, bor in (("ikkinchi parol", parol_bor(user)), ("ilova kodi", ilova_bor(user))) if bor)
    return False, f"Noto'g'ri: {nima}. Yana {qoldi_urinish} marta urinish mumkin."


def zaxira_yarat(user):
    """Eski zaxira kodlarni o'chirib, yangilarini yaratadi. Ochiq matn ro'yxati faqat shu yerda qaytadi."""
    ZaxiraKod.objects.filter(user=user).delete()
    kodlar = ["".join(secrets.choice(_ALIFBO) for _ in range(8)) for _ in range(ZAXIRA_SONI)]
    ZaxiraKod.objects.bulk_create([ZaxiraKod(user=user, kod_hash=_xesh(x)) for x in kodlar])
    return [f"{x[:4]}-{x[4:]}" for x in kodlar]


def zaxira_qoldi(user):
    return ZaxiraKod.objects.filter(user=user, ishlatilgan__isnull=True).count()
