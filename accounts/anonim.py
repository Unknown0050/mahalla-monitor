"""Fuqaro ma'lumotlarini anonimlashtirish (hisobni o'chirish o'rniga).

«Shaxsga doir ma'lumotlar to'g'risida»gi Qonun: sub'ekt rozilikni qaytarib olsa (21-modda) yoki maqsadga
erishilsa (17-modda), shaxsga doir ma'lumotlar yo'q qilinadi. Lekin murojaatlar — rasmiy yozuv va
statistika manbai, ularni o'chirish hisobotlarni buzadi. Shuning uchun shaxsni aniqlaydigan barcha maydonlar
tozalanadi, murojaat, ariza va harakatlar tarixi esa «Anonim fuqaro #N» nomi bilan saqlanadi.
"""
import secrets

from django.db import transaction
from django.utils import timezone


@transaction.atomic
def anonimlashtir(user, kim=None, sabab="rozilik qaytarib olindi"):
    from accounts.models import ZaxiraKod
    from telegram_bot.models import TelegramProfil, TgHolat, TgUlashKodi

    if user.is_superuser or user.is_xodim:
        raise ValueError("Xodim va ma'mur hisoblari anonimlashtirilmaydi — ularni faolsizlantiring.")
    tg = TelegramProfil.objects.filter(user=user).first()
    if tg:
        TgHolat.objects.filter(chat_id=tg.chat_id).delete()
        tg.delete()
    TgUlashKodi.objects.filter(user=user).delete()
    ZaxiraKod.objects.filter(user=user).delete()
    # kirishlar tarixi (IP manzil, qurilma) ham shaxsga doir ma'lumot
    from accounts.models import Seans
    Seans.objects.filter(user=user).delete()
    try:
        from axes.models import AccessAttempt, AccessFailureLog, AccessLog
        for m in (AccessLog, AccessFailureLog, AccessAttempt):
            m.objects.filter(username=user.username).delete()
    except Exception:
        pass

    user.username = f"anonim-{user.pk}-{secrets.token_hex(3)}"
    user.first_name = "Anonim"
    user.last_name = f"fuqaro #{user.pk}"
    user.otasining_ismi = ""
    user.email = ""
    user.telefon = ""
    user.telefon_tasdiqlangan = False
    user.tugilgan_sana = None
    user.manzil = ""
    user.jins = ""
    user.oila_azolari = None
    user.kam_taminlangan = user.temir_daftar = user.yoshlar_daftari = user.ayollar_daftari = False
    user.daftar_tasdiqlangan = False
    user.ikki_bosqich = False
    user.totp_kalit = ""
    user.ikkinchi_parol = ""
    user.rozilik_vaqt = None
    user.is_active = False
    user.set_unusable_password()
    user.save()
    # Infratuzilma muammosining joyi (chuqur, chiroq) shaxsiy ma'lumot emas — xarita va statistika uchun qoladi.
    # Maxfiy (oilaviy, ijtimoiy) murojaatlarda esa manzil uy manzili — u o'chiriladi.
    from murojaat.models import Murojaat

    Murojaat.objects.filter(muallif=user, maxfiy=True).update(manzil="", lat=None, lon=None)
    # jurnal: kim va qachon anonimlashtirgani (fuqaroga bog'lanishsiz)
    import logging

    logging.getLogger("mahalla").info("Foydalanuvchi #%s anonimlashtirildi (%s), bajardi: %s, %s",
                                      user.pk, sabab, kim or "o'zi", timezone.now().isoformat())
    return user
