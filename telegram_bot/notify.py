"""Saytdagi o'zgarishlar haqida Telegram bildirishnomalari (Django signallari orqali).

Xabar faqat botga ulangan va bildirishnomani o'chirmagan foydalanuvchiga boradi.
Xabar darhol yuborilmaydi — navbatga (ChiquvchiXabar) yoziladi; `ishchi` jarayoni uni Telegram
cheklovlariga rioya qilib yuboradi va xato bo'lsa qayta urinadi. Sayt sekinlashmaydi, xabar yo'qolmaydi.
"""
import logging

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from accounts.models import DaftarTavsiya, User
from kredit.models import ArizaHarakat
from murojaat.models import Harakat

from . import api
from .navbat import navbatga
from .matn import ARIZA_BELGI, e, fuqaro_tugmalar, murojaat_kartochka, url_tugma, xodim_tugmalar
from .models import TelegramProfil

log = logging.getLogger("telegram_bot")


def yubor(user, text, markup=None, majburiy=False):
    """Foydalanuvchiga Telegram xabari. majburiy=True — bildirishnoma o'chirilgan bo'lsa ham (bot javobi uchun emas)."""
    if user is None or not api.yoqilgan():
        return False
    qs = TelegramProfil.objects.filter(user=user)
    if not majburiy:
        qs = qs.filter(bildirishnoma=True)
    prof = qs.first()
    if not prof:
        return False
    navbatga(prof.chat_id, text, markup)
    return True


def mamurlarga(text):
    """Tizim ma'murlariga (superuser va «admin» roli) xabar — masalan, jiddiy xato haqida."""
    if not api.yoqilgan():
        return 0
    from django.db.models import Q

    n = 0
    for p in TelegramProfil.objects.filter(Q(user__is_superuser=True) | Q(user__rol=User.Rol.ADMIN), user__is_active=True):
        navbatga(p.chat_id, text)
        n += 1
    return n


# ---------------------------------------------------------------- Murojaatlar
def _raislar(m):
    return list(User.objects.filter(rol=User.Rol.XODIM, lavozim="rais", mahalla_id=m.mahalla_id, is_active=True))


@receiver(post_save, sender=Harakat)
def harakat_xabari(sender, instance, created, **kwargs):
    if not created or not api.yoqilgan():
        return
    h, m, kim = instance, instance.murojaat, instance.muallif
    try:
        if kim is None:
            t = h.matn
            # Yangi murojaat avtomatik yo'naltirildi -> mas'ul xodimga
            if t.startswith("Avtomatik yo'naltirildi") and m.masul_id:
                yubor(m.masul, "📥 <b>Sizga yangi murojaat biriktirildi</b>\n\n" + murojaat_kartochka(m, xodim=True, tarix=0), xodim_tugmalar(m))
            elif t.startswith("Nazorat muddati yaqinlashmoqda"):
                yubor(m.masul, f"⏳ <b>{m.raqam}</b> — {e(m.sarlavha)}\n{e(t)}", xodim_tugmalar(m))
            elif t.startswith("Nazorat muddati o'tdi"):
                for x in {u.pk: u for u in [m.masul, *_raislar(m)] if u}.values():
                    yubor(x, f"⏰ <b>{m.raqam}</b> — {e(m.sarlavha)}\n{e(t)}", xodim_tugmalar(m))
            elif t.startswith("Hokimlik nazoratiga"):
                for x in {u.pk: u for u in [m.masul, *_raislar(m)] if u}.values():
                    yubor(x, f"🏛 <b>{m.raqam}</b> — {e(m.sarlavha)}\n{e(t)}", xodim_tugmalar(m))
                yubor(m.muallif, f"🏛 <b>{m.raqam}</b> — {e(m.sarlavha)}\nMurojaatingiz belgilangan muddatda hal qilinmagani uchun "
                                 "tuman hokimligi nazoratiga o'tkazildi.", fuqaro_tugmalar(m))
            elif t.startswith("Qayta ochildi"):
                yubor(m.masul, f"🔁 <b>{m.raqam}</b> — {e(m.sarlavha)}\n{e(t)}", xodim_tugmalar(m))
            elif h.yangi_holat:
                yubor(m.muallif, f"🔔 <b>{m.raqam}</b> — {e(m.sarlavha)}\nHolati: <b>{e(h.yangi_holat_nomi)}</b>\n{e(t)}", fuqaro_tugmalar(m))
            return
        if kim.is_xodim:
            if h.matn.startswith("Qayta yo'naltirildi") and m.masul_id and m.masul_id != kim.id:
                kimdan = kim.get_lavozim_display() or "Tizim ma'muri"
                yubor(m.masul, f"📥 <b>Murojaat sizga qayta yo'naltirildi</b> ({e(kimdan)})\n\n"
                      + murojaat_kartochka(m, xodim=True, tarix=0), xodim_tugmalar(m))
                return
            if h.matn.startswith("Qayta yo'naltirildi"):
                return  # ichki yozuv: murojaatchiga yuborilmaydi
            if m.muallif_id != kim.id and (h.yangi_holat or h.matn):
                q = [f"🔔 <b>{m.raqam}</b> — {e(m.sarlavha)}"]
                if h.yangi_holat:
                    q.append(f"Holati: <b>{e(h.yangi_holat_nomi)}</b>")
                if h.matn:
                    q.append(f"💬 {e(kim.get_lavozim_display() or 'Mahalla')}: {e(h.matn)}")
                if h.yangi_holat == "hal":
                    q.append("\nMuammo haqiqatan hal bo'ldimi? Pastdagi tugma bilan javob bering — hal bo'lmagan bo'lsa, murojaat qayta ochiladi.")
                yubor(m.muallif, "\n".join(q), fuqaro_tugmalar(m))
        elif kim.id == m.muallif_id and h.eski_holat == "hal" and h.yangi_holat and m.masul_id:
            yubor(m.masul, f"🔁 <b>{m.raqam}</b>: murojaatchi muammo hal bo'lmaganini bildirdi — murojaat qayta ochildi.\n\n{e(h.matn)}", xodim_tugmalar(m))
        elif kim.id == m.muallif_id and not h.yangi_holat and h.matn and m.masul_id:
            yubor(m.masul, f"💬 <b>{m.raqam}</b> bo'yicha murojaatchi izoh qoldirdi:\n\n{e(h.matn)}", xodim_tugmalar(m))
    except Exception:
        log.exception("Murojaat bildirishnomasi yuborilmadi")


# ---------------------------------------------------------------- Kredit arizalari
@receiver(post_save, sender=ArizaHarakat)
def ariza_xabari(sender, instance, created, **kwargs):
    if not created or not instance.yangi_holat or not api.yoqilgan():
        return
    a = instance.ariza
    if instance.muallif_id == a.fuqaro_id:
        return
    q = [f"{ARIZA_BELGI.get(a.holat, '💳')} <b>Kredit arizangiz {a.raqam}</b>", f"{e(a.dastur.nomi)}", f"Holati: <b>{e(instance.yangi_holat_nomi)}</b>"]
    if instance.matn:
        q.append(f"💬 {e(instance.matn)}")
    yubor(a.fuqaro, "\n".join(q))


# ---------------------------------------------------------------- Daftar takliflari
@receiver(pre_save, sender=DaftarTavsiya)
def _daftar_eski(sender, instance, **kwargs):
    instance._eski_holat = DaftarTavsiya.objects.filter(pk=instance.pk).values_list("holat", flat=True).first() if instance.pk else None


@receiver(post_save, sender=DaftarTavsiya)
def daftar_xabari(sender, instance, created, **kwargs):
    if not api.yoqilgan():
        return
    t = instance
    if created and t.kutilmoqda:
        raislar = User.objects.filter(rol=User.Rol.XODIM, lavozim="rais", mahalla_id=t.fuqaro.mahalla_id, is_active=True)
        tugma = url_tugma("🌐 Qaror qilish", f"/xodim/fuqarolar/{t.fuqaro_id}/#daftar")
        for r in raislar:
            if r.pk == t.taklif_berdi_id:
                continue
            yubor(r, f"🗂 <b>Yangi daftar taklifi</b>\n{e(t.fuqaro.fio)} — {e(t.get_daftar_display())}ga {e(t.get_amal_display().lower())}\n"
                     f"Taklif: {e(t.taklif_berdi.get_lavozim_display() if t.taklif_berdi else '—')}\n\n{e(t.asos[:500])}\n\n"
                     "Qarorni rais tavsiyasi yoki yettilik kelishuvi bilan saytda qabul qilasiz.",
                  {"inline_keyboard": [tugma]} if tugma else None)
    elif getattr(t, "_eski_holat", None) == "kutilmoqda" and t.holat == "tasdiqlandi":
        if t.amal == "kiritish":
            matn = f"ℹ️ Mahalla yettiligi qarori bilan siz {e(t.get_daftar_display())}ga kiritildingiz."
        else:
            matn = f"ℹ️ Mahalla yettiligi qarori bilan siz {e(t.get_daftar_display())}dan chiqarildingiz."
        yubor(t.fuqaro, matn + f"\nQaror: {e(t.get_qaror_turi_display())}, {t.qaror_vaqt:%d.%m.%Y}.")
