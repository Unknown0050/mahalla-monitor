"""Mahalla Monitor Telegram boti: xabarlar va tugmalarni qayta ishlash.

Bot sayt bilan bitta bazada ishlaydi. Har bir yangilanish (update) `handle_update`
funksiyasiga beriladi; polling buyrug'i (`manage.py telegram_bot`) ularni Telegram'dan oladi.
"""
import logging
import re
from datetime import timedelta

from django.core.files.base import ContentFile
from django.db.models import Q
from django.utils import timezone

from accounts.models import DaftarTavsiya, User
from core import yettilik as yt
from core.utils import murojaat_scope
from murojaat import services
from murojaat.models import Harakat, Murojaat

from . import api
from .matn import (HOLAT_BELGI, e, fuqaro_tugmalar, masala_nomi, murojaat_kartochka, murojaat_qisqa, url_tugma,
                   xodim_tugmalar)
from .models import TelegramProfil, TgHolat, TgUlashKodi

log = logging.getLogger("telegram_bot")

# ---------------------------------------------------------------- Menyu tugmalari
B_YUBORISH = "✍️ Murojaat yuborish"
B_MENING = "📋 Murojaatlarim"
B_KIMGA = "👥 Kimga murojaat qilaman?"
B_YETTILIK = "📞 Mahalla yettiligi"
B_BILDIRISH = "🔔 Bildirishnomalar"
B_NAVBAT = "📥 Mening navbatim"
B_MUDDAT = "⏰ Muddati o'tganlar"
B_HOLAT = "📊 Bugungi holat"
B_DAFTAR = "🗂 Daftar takliflari"
B_BEKOR = "❌ Bekor qilish"
B_OTKAZ = "⏭ O'tkazib yuborish"
B_JOY = "📍 Joylashuvni yuborish"
B_TELEFON = "📱 Telefon raqamni ulashish"
MENYU_MATNLARI = {B_YUBORISH, B_MENING, B_KIMGA, B_YETTILIK, B_BILDIRISH, B_NAVBAT, B_MUDDAT, B_HOLAT, B_DAFTAR}


def menyu(user):
    if user.is_xodim:
        rows = [[B_NAVBAT, B_MUDDAT], [B_HOLAT, B_DAFTAR], [B_KIMGA, B_BILDIRISH]]
    else:
        rows = [[B_YUBORISH, B_MENING], [B_KIMGA, B_YETTILIK], [B_BILDIRISH]]
    return {"keyboard": [[{"text": t} for t in r] for r in rows], "resize_keyboard": True, "is_persistent": True}


def klaviatura(*rows, bir_martalik=True):
    return {"keyboard": [[b if isinstance(b, dict) else {"text": b} for b in r] for r in rows],
            "resize_keyboard": True, "one_time_keyboard": bir_martalik}


# ---------------------------------------------------------------- Telegram chaqiruvlari
def send(chat, text, markup=None):
    return api.call("sendMessage", chat_id=chat, text=text[:4000], parse_mode="HTML",
                    reply_markup=markup, disable_web_page_preview=True)


def edit(chat, msg_id, text, markup=None):
    return api.call("editMessageText", chat_id=chat, message_id=msg_id, text=text[:4000], parse_mode="HTML",
                    reply_markup=markup, disable_web_page_preview=True)


def answer(cb_id, text=None, alert=False):
    return api.call("answerCallbackQuery", callback_query_id=cb_id, text=text, show_alert=alert or None)


# ---------------------------------------------------------------- Holat (suhbat bosqichi)
def holat(chat):
    obj, _ = TgHolat.objects.get_or_create(chat_id=chat)
    return obj


def holat_qoy(chat, nom="", data=None):
    TgHolat.objects.update_or_create(chat_id=chat, defaults={"holat": nom, "data": data or {}})


def profil(chat):
    return TelegramProfil.objects.select_related("user", "user__mahalla").filter(chat_id=chat, user__is_active=True).first()


# ---------------------------------------------------------------- Kirish nuqtasi
def handle_update(upd):
    try:
        if "message" in upd:
            xabar(upd["message"])
        elif "callback_query" in upd:
            tugma(upd["callback_query"])
    except Exception:
        log.exception("Yangilanishni qayta ishlashda xato: %s", upd.get("update_id"))
        chat = (upd.get("message") or upd.get("callback_query", {}).get("message") or {}).get("chat", {}).get("id")
        if chat:
            send(chat, "Kechirasiz, xatolik yuz berdi. Qaytadan urinib ko'ring yoki /start bosing.")


# ---------------------------------------------------------------- Hisobni ulash
def salomlash(chat):
    send(chat,
         "Assalomu alaykum! Bu <b>Mahalla Monitor</b> boti: mahallangiz yettiligiga murojaat yuborish va uning "
         "holatini kuzatish uchun.\n\nBoshlash uchun pastdagi tugma orqali <b>telefon raqamingizni ulashing</b> — "
         "keyin ism-familiya va mahallangizni so'rayman. Saytda ro'yxatdan o'tish shart emas.\n\n"
         "🔒 Bot faqat murojaat yuborish va o'z murojaatlaringiz holatini ko'rish uchun. Ma'lumotlaringizni faqat "
         "mahallangiz yettiligining mas'ul a'zolari ko'radi.",
         klaviatura([{"text": B_TELEFON, "request_contact": True}]))


def ulash(chat, user, tg_user):
    eski = TelegramProfil.objects.filter(chat_id=chat).exclude(user=user)
    eski.delete()
    TelegramProfil.objects.update_or_create(user=user, defaults={"chat_id": chat, "username": (tg_user or {}).get("username", "")[:64]})
    holat_qoy(chat)
    rol = user.get_lavozim_display() if user.is_xodim else "fuqaro"
    send(chat, f"✅ Hisobingiz ulandi: <b>{e(user.fio or user.username)}</b> ({e(rol)}"
               + (f", {e(user.mahalla.nomi)} MFY" if user.mahalla_id else "") + ").\n\n"
               + ("Sizga biriktirilgan murojaatlar shu yerga keladi va ularni tugmalar bilan boshqarasiz."
                  if user.is_xodim else "Endi murojaat yuborishingiz va uning holatini shu yerda kuzatishingiz mumkin.")
               + "\n\nMenyudan tanlang 👇", menyu(user))


def start(msg, arg):
    chat = msg["chat"]["id"]
    if arg:
        k = TgUlashKodi.objects.select_related("user").filter(kod=arg).first()
        if k and k.amal_qiladi:
            k.ishlatilgan = True
            k.save(update_fields=["ishlatilgan"])
            ulash(chat, k.user, msg.get("from"))
            return
        send(chat, "Ulash havolasi eskirgan yoki allaqachon ishlatilgan. Saytda <b>Profil → Telegram'ni ulash</b> tugmasini qayta bosing.")
    p = profil(chat)
    if p:
        holat_qoy(chat)
        send(chat, f"Assalomu alaykum, {e(p.user.first_name or p.user.username)}! Menyudan tanlang 👇", menyu(p.user))
    else:
        salomlash(chat)


def _raqam(s):
    d = re.sub(r"\D", "", s or "")
    return d[-9:] if len(d) >= 9 else ""


def kontakt(msg):
    chat = msg["chat"]["id"]
    c = msg["contact"]
    if c.get("user_id") != msg.get("from", {}).get("id"):
        send(chat, "Iltimos, boshqa odamning emas, <b>o'zingizning</b> raqamingizni tugma orqali ulashing.")
        return
    r = _raqam(c.get("phone_number"))
    if not r:
        send(chat, "Telefon raqamini o'qib bo'lmadi.")
        return
    nomzodlar = [u for u in User.objects.filter(is_active=True, telefon__endswith=r[-2:]) if _raqam(u.telefon) == r]
    if any(u.is_xodim for u in nomzodlar):
        # Xavfsizlik: xodim hisobiga telefon orqali ulanib bo'lmaydi — faqat saytga parol bilan kirib
        send(chat, "Bu raqam mahalla yettiligi a'zosiga tegishli. Xavfsizlik uchun xodim hisobi botga faqat saytga "
                   "kirib, <b>Profil → Telegram'ni ulash</b> tugmasi orqali ulanadi.")
        return
    p = profil(chat)
    if p and _raqam(p.user.telefon) == r:
        # sayt havolasi orqali ulangan foydalanuvchi o'z raqamini Telegram orqali tasdiqladi
        if not p.user.telefon_tasdiqlangan:
            p.user.telefon_tasdiqlangan = True
            p.user.save(update_fields=["telefon_tasdiqlangan"])
        send(chat, "✅ Telefon raqamingiz tasdiqlandi.", menyu(p.user))
        return
    tasdiqlangan = [u for u in nomzodlar if u.telefon_tasdiqlangan]
    if nomzodlar and not tasdiqlangan:
        # Saytda yozilgan, lekin tasdiqlanmagan raqam: kim yozganini bilmaymiz — raqam bo'yicha ULAMAYMIZ
        send(chat, "Bu raqam saytdagi hisobga yozilgan, lekin hali tasdiqlanmagan. Hisobingizni ulash uchun saytga "
                   "<b>parolingiz bilan kiring → Profil → Telegram'ni ulash</b> tugmasini bosing.\n\n"
                   "Agar saytda ro'yxatdan o'tmagan bo'lsangiz va raqamingizni kimdir ishlatgan bo'lsa, mahalla raisiga xabar bering.",
             {"remove_keyboard": True})
        return
    nomzodlar = tasdiqlangan
    if len(nomzodlar) == 1:
        ulash(chat, nomzodlar[0], msg.get("from"))
    elif not nomzodlar:
        holat_qoy(chat, "r_ism", {"tel": "+998" + r})
        send(chat, "✅ Raqam tasdiqlandi.\n\n<b>Familiya, ism va otangizning ismini</b> yozing.\nMasalan: <i>Karimov Anvar Rasul o'g'li</i>",
             {"remove_keyboard": True})
    else:
        send(chat, "Bu raqam bir nechta hisobga yozilgan. Mahalla raisiga murojaat qiling.")


# ---------------------------------------------------------------- Botda ro'yxatdan o'tish (saytga kirish huquqisiz)
ISM_RE = re.compile(r"^[A-Za-zÀ-ÿА-Яа-яЁёЎўҚқҒғҲҳʻʼ‘’'`\- ]{2,}$")


def royxat_xabar(chat, msg, st):
    text = (msg.get("text") or "").strip()
    data = dict(st.data or {})
    if st.holat == "r_ism":
        qism = text.split()
        if len(qism) < 2 or len(text) > 80 or not ISM_RE.match(text):
            send(chat, "Familiya va ismingizni harflar bilan yozing (kamida ikki so'z). Masalan: <i>Karimova Dilnoza</i>")
            return
        data.update({"fam": qism[0][:60], "ism": qism[1][:60], "ota": " ".join(qism[2:])[:80]})
        holat_qoy(chat, "r_mahalla", data)
        mahalla_sora(chat)
    elif st.holat == "r_mahalla":
        mahalla_sora(chat, text)


def mahalla_sora(chat, qidiruv=""):
    from core.models import Mahalla
    qs = Mahalla.objects.all()
    if qidiruv:
        qs = qs.filter(nomi__icontains=qidiruv.strip()[:40])
    jami = qs.count()
    if jami == 0:
        send(chat, "Bunday mahalla topilmadi. Mahalla nomini boshqacha yozib ko'ring (masalan: <i>Bodomzor</i>).")
        return
    if jami > 12 and not qidiruv:
        send(chat, "🏘 Mahallangiz nomini yozing (masalan: <i>Bodomzor</i>):")
        return
    rows = [[{"text": f"{m.nomi} ({m.tuman})", "callback_data": f"q:{m.pk}"}] for m in qs.order_by("nomi")[:12]]
    from django.conf import settings
    send(chat, "🏘 Mahallangizni tanlang:" + ("\n(ro'yxatda bo'lmasa, nomini yozing)" if jami > 12 else "")
         + "\n\n🔒 Mahallani tanlash orqali ism-familiyangiz, telefon raqamingiz va murojaatlaringiz mahalla yettiligi "
           "tomonidan murojaatlarni ko'rib chiqish uchun qayta ishlanishiga <b>rozilik bildirasiz</b>. "
           f"Batafsil: {settings.SITE_URL}/maxfiylik/", {"inline_keyboard": rows})


def royxat_yakun(chat, mahalla_id, tg_from):
    from core.models import Mahalla
    st = holat(chat)
    data = st.data or {}
    mahalla = Mahalla.objects.filter(pk=mahalla_id).first()
    if st.holat != "r_mahalla" or not mahalla or "tel" not in data:
        send(chat, "Ro'yxatdan o'tishni qaytadan boshlang: /start")
        return
    username = f"tg{chat}"
    n = 1
    while User.objects.filter(username=username).exists():
        n += 1
        username = f"tg{chat}_{n}"
    u = User(username=username, rol=User.Rol.FUQARO, first_name=data["ism"], last_name=data["fam"],
             otasining_ismi=data.get("ota", ""), telefon=data["tel"], telefon_tasdiqlangan=True, mahalla=mahalla, rozilik_vaqt=timezone.now())
    u.set_unusable_password()  # parol yo'q: bu hisob bilan saytga kirib bo'lmaydi
    u.save()
    TelegramProfil.objects.filter(chat_id=chat).delete()
    TelegramProfil.objects.create(user=u, chat_id=chat, username=(tg_from or {}).get("username", "")[:64], bot_orqali=True)
    holat_qoy(chat)
    send(chat, f"✅ Ro'yxatdan o'tdingiz: <b>{e(u.fio)}</b>, {e(mahalla.nomi)} MFY.\n\n"
               "Endi murojaat yuborishingiz va uning holatini shu yerda kuzatishingiz mumkin. Menyudan tanlang 👇", menyu(u))


# ---------------------------------------------------------------- Xabarlar
def xabar(msg):
    if msg.get("chat", {}).get("type") != "private":
        return
    chat = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if text.startswith("/start"):
        bolak = text.split(maxsplit=1)
        start(msg, bolak[1].strip() if len(bolak) > 1 else "")
        return
    if "contact" in msg:
        kontakt(msg)
        return
    p = profil(chat)
    if not p:
        st = holat(chat)
        if st.holat.startswith("r_") and text not in ("/bekor", "/cancel"):
            royxat_xabar(chat, msg, st)
        else:
            holat_qoy(chat)
            salomlash(chat)
        return
    u = p.user
    if text in ("/bekor", "/cancel", B_BEKOR):
        holat_qoy(chat)
        send(chat, "Bekor qilindi.", menyu(u))
        return
    if text in ("/menu", "/help", "/yordam"):
        holat_qoy(chat)
        yordam(chat, u)
        return
    if text in MENYU_MATNLARI:
        holat_qoy(chat)
        menyu_tugmasi(chat, u, p, text)
        return
    st = holat(chat)
    if st.holat.startswith("m_") and not u.is_xodim:
        usta_xabar(chat, u, msg, st)
        return
    if st.holat == "izoh":
        izoh_saqla(chat, u, st, text)
        return
    menyu_tugmasi(chat, u, p, text)


def yordam(chat, u):
    if u.is_xodim:
        matn = ("<b>Xodim uchun:</b>\n• 📥 Mening navbatim — sizga biriktirilgan ochiq murojaatlar\n"
                "• ⏰ Muddati o'tganlar — 15 kundan ortiq ochiq turganlar\n• 📊 Bugungi holat — mahalla bo'yicha qisqa hisobot\n"
                "• 🗂 Daftar takliflari — rais qarorini kutayotgan takliflar\n\nMurojaat kartochkasidagi tugmalar bilan holatni o'zgartirasiz va izoh yozasiz. "
                f"Har kuni soat {settings_soat()}:00 da kunlik eslatma keladi.")
    else:
        matn = ("<b>Bot imkoniyatlari:</b>\n• ✍️ Murojaat yuborish — masalani tanlang yoki shunchaki muammoni yozing\n"
                "• 📋 Murojaatlarim — holat, mas'ul xodim, izohlar\n• 👥 Kimga murojaat qilaman? — yettilik a'zolari vazifalari\n"
                "• 📞 Mahalla yettiligi — mahallangiz xodimlari kontaktlari\n\nMurojaat holati o'zgarsa, bot o'zi xabar beradi. "
                "Har qanday bosqichda /bekor — bekor qilish.")
    send(chat, matn, menyu(u))


def settings_soat():
    from django.conf import settings
    return settings.TELEGRAM_ESLATMA_SOAT


def menyu_tugmasi(chat, u, p, text):
    if text == B_KIMGA:
        kimga(chat)
    elif text == B_BILDIRISH:
        holat_txt = "yoqilgan ✅" if p.bildirishnoma else "o'chirilgan 🔕"
        send(chat, f"Bildirishnomalar hozir <b>{holat_txt}</b>.", {"inline_keyboard": [[
            {"text": "🔕 O'chirish" if p.bildirishnoma else "🔔 Yoqish", "callback_data": "n:off" if p.bildirishnoma else "n:on"}]]})
    elif u.is_xodim:
        if text == B_NAVBAT:
            xodim_royxat(chat, u, "navbat")
        elif text == B_MUDDAT:
            xodim_royxat(chat, u, "muddat")
        elif text == B_HOLAT:
            bugungi_holat(chat, u)
        elif text == B_DAFTAR:
            daftar_royxat(chat, u)
        else:
            send(chat, "Menyudagi tugmalardan foydalaning. Yordam: /help", menyu(u))
    else:
        if text == B_YUBORISH:
            usta_boshla(chat, u)
        elif text == B_MENING:
            mening(chat, u)
        elif text == B_YETTILIK:
            yettilik_kontakt(chat, u)
        elif text:
            # Erkin matn: masalani topishga urinib, murojaat yuborishni taklif qilamiz
            usta_boshla(chat, u, qidiruv=text)
        else:
            send(chat, "Menyudagi tugmalardan foydalaning.", menyu(u))


# ---------------------------------------------------------------- Ma'lumot bo'limlari
def kimga(chat):
    q = ["<b>Qaysi muammo bilan kimga murojaat qilinadi</b>", ""]
    for r in yt.ROL_TARTIB:
        rol = yt.ROLLAR[r]
        q.append(f"<b>{e(rol['nomi'])}</b> — {e(', '.join(rol['masalalar']))}")
    q += ["", "Bir nechta a'zoga tegishli masalalar (moddiy yordam, subsidiya, daftarlar) yettilikning birgalikdagi qarori bilan hal qilinadi — "
          "bunday hollarda raisdan boshlang. Mahallada hal bo'lmasa — tuman hokimligi yoki Xalq qabulxonasi.",
          "Xavf bo'lsa: <b>102</b> politsiya, <b>103</b> tez yordam, <b>101</b> yong'in xizmati.",
          "", "Murojaat yuborishda bot uni o'zi kerakli a'zoga yo'naltiradi."]
    send(chat, "\n".join(q))


def yettilik_kontakt(chat, u):
    if not u.mahalla_id:
        send(chat, "Profilingizda mahalla tanlanmagan. Saytda profilni to'ldiring.")
        return
    tartib = {r: i for i, r in enumerate(yt.ROL_TARTIB)}
    xs = sorted(User.objects.filter(rol=User.Rol.XODIM, mahalla=u.mahalla, is_active=True), key=lambda x: tartib.get(x.lavozim, 9))
    if not xs:
        send(chat, "Mahallangiz yettiligi hali tizimga kiritilmagan.")
        return
    q = [f"<b>{e(u.mahalla.nomi)} MFY yettiligi</b>", ""]
    for x in xs:
        q.append(f"<b>{e(x.get_lavozim_display())}</b>\n{e(x.fio)}" + (f" · <code>{e(x.telefon)}</code>" if x.telefon else ""))
    if u.mahalla.telefon:
        q += ["", f"MFY telefoni: <code>{e(u.mahalla.telefon)}</code>"]
    send(chat, "\n".join(q))


def mening(chat, u):
    ms = list(u.murojaatlar.order_by("-yaratilgan")[:10])
    if not ms:
        send(chat, "Siz hali murojaat yubormagansiz.", {"inline_keyboard": [[{"text": B_YUBORISH, "callback_data": "new"}]]})
        return
    ochiq = u.murojaatlar.exclude(holat__in=["hal", "rad"]).count()
    q = [f"<b>Murojaatlarim</b> (ochiq: {ochiq})", ""] + [murojaat_qisqa(m) for m in ms]
    rows = [[{"text": f"{HOLAT_BELGI.get(m.holat, '')} {m.raqam}", "callback_data": f"v:{m.pk}"} for m in ms[i:i + 3]] for i in range(0, len(ms), 3)]
    send(chat, "\n".join(q) + "\n\nBatafsil ko'rish uchun raqamni bosing:", {"inline_keyboard": rows})


# ---------------------------------------------------------------- Murojaat yuborish ustasi
def rollar_klaviatura():
    rows = [[{"text": yt.ROLLAR[r]["nomi"], "callback_data": f"r:{r}"}] for r in yt.ROL_TARTIB]
    return {"inline_keyboard": rows}


def limit_tugadi(chat, u, matn=""):
    """Kunlik chegara sayt bilan umumiy (services.kunlik_qoldi). Hayot uchun xavfli murojaat chegaraga kirmaydi."""
    from django.conf import settings

    from core.dublikat import xavfli_matn
    if services.kunlik_qoldi(u) <= 0 and not (matn and xavfli_matn(matn)):
        holat_qoy(chat)
        send(chat, f"Bugun {settings.KUNLIK_MUROJAAT_LIMIT} ta murojaat yubordingiz — bu kunlik chegara. Ertaga yana yuborishingiz mumkin. "
                   "Shoshilinch holatda mahalla raisiga qo'ng'iroq qiling (📞 Mahalla yettiligi), hayot uchun xavf bo'lsa — 112.", menyu(u))
        return True
    return False


def usta_boshla(chat, u, qidiruv=""):
    if not u.mahalla_id:
        send(chat, "Murojaat yuborish uchun mahallangiz ko'rsatilmagan. Mahalla raisiga murojaat qiling.", menyu(u))
        return
    if limit_tugadi(chat, u):
        return
    holat_qoy(chat, "m_masala")
    if qidiruv:
        topildi = yt.qidir(qidiruv, 5)
        if topildi:
            rows = [[{"text": f"{masala_nomi(k)} → {yt.ROLLAR[yt.MASALALAR[k][1]]['nomi']}", "callback_data": f"k:{k}"}] for k in topildi]
            rows.append([{"text": "📂 Barcha masalalar", "callback_data": "back"}])
            holat_qoy(chat, "m_masala", {"qidiruv": qidiruv[:500]})
            send(chat, f"«{e(qidiruv[:80])}» — murojaat yubormoqchimisiz? Masalani tanlang:", {"inline_keyboard": rows})
            return
    send(chat, "✍️ <b>Murojaat yuborish</b>\n\nMuammongizni bir-ikki so'z bilan yozing (masalan: <i>svet yo'q</i>, <i>pensiya</i>, "
               "<i>qo'shni janjal</i>) yoki yettilik a'zosini tanlang:", rollar_klaviatura())
    send(chat, "Bekor qilish uchun pastdagi tugmani bosing.", klaviatura([B_BEKOR], bir_martalik=False))


def masala_tanlandi(chat, u, k, msg_id=None):
    st = holat(chat)
    data = dict(st.data or {})
    data["k"] = k
    holat_qoy(chat, "m_matn", data)
    lav, sabab = yt.masul_lavozim(k, u)
    x = User.objects.filter(rol=User.Rol.XODIM, mahalla=u.mahalla, lavozim=lav, is_active=True).first()
    q = [f"Masala: <b>{e(masala_nomi(k))}</b>", f"Murojaat <b>{e(yt.ROLLAR[lav]['nomi'].lower())}</b>ga yo'naltiriladi" + (f" ({e(x.fio)})" if x else "") + "."]
    if k in yt.BIRGALIKDA:
        q.append("Bu masala bo'yicha qaror yettilikning birgalikdagi majlisida qabul qilinadi.")
    if k in yt.MAXFIY:
        q.append("🔒 Maxfiy murojaat: uni faqat mahalla raisi va profilaktika inspektori ko'radi. Bevosita xavf bo'lsa, darhol <b>102</b> ga qo'ng'iroq qiling.")
    matn = "\n".join(q)
    if msg_id:
        edit(chat, msg_id, matn)
    else:
        send(chat, matn)
    if data.get("qidiruv") and len(data["qidiruv"]) >= 15:
        send(chat, f"Muammo matni sifatida yozganingizni olaymi?\n\n<i>{e(data['qidiruv'][:300])}</i>",
             {"inline_keyboard": [[{"text": "✅ Ha, shuni olish", "callback_data": "m:matn"}]]})
    send(chat, "📝 Muammoni batafsil yozing: nima bo'ldi, qachondan beri, kimlarga ta'sir qilmoqda.", klaviatura([B_BEKOR], bir_martalik=False))


def _sarlavha(matn):
    birinchi = re.split(r"(?<=[.!?])\s|\n", matn.strip(), maxsplit=1)[0]
    return (birinchi[:97] + "…") if len(birinchi) > 100 else birinchi


def usta_xabar(chat, u, msg, st):
    text = (msg.get("text") or "").strip()
    data = dict(st.data or {})
    if st.holat == "m_masala":
        if text:
            usta_boshla(chat, u, qidiruv=text)
        else:
            send(chat, "Masalani tugmalardan tanlang yoki muammoni so'z bilan yozing.")
    elif st.holat == "m_matn":
        if len(text) < 10:
            send(chat, "Muammoni batafsilroq yozing (kamida 10 belgi).")
            return
        data["matn"] = text[:3000]
        manzil_sora(chat, data)
    elif st.holat == "m_manzil":
        if "location" in msg:
            lat, lon = msg["location"]["latitude"], msg["location"]["longitude"]
            data["lat"], data["lon"] = float(lat), float(lon)
            data["manzil"] = f"Joylashuv: {lat:.5f}, {lon:.5f}"
        elif text == B_OTKAZ:
            data["manzil"] = u.manzil or ""
        elif text:
            data["manzil"] = text[:255]
        else:
            send(chat, "Manzilni yozing, joylashuvni yuboring yoki «O'tkazib yuborish»ni bosing.")
            return
        holat_qoy(chat, "m_rasm", data)
        send(chat, "📷 Muammo rasmini yuboring (ixtiyoriy) yoki «O'tkazib yuborish»ni bosing.", klaviatura([B_OTKAZ], [B_BEKOR], bir_martalik=False))
    elif st.holat == "m_rasm":
        if msg.get("photo"):
            data["rasm"] = msg["photo"][-1]["file_id"]
        elif text != B_OTKAZ:
            send(chat, "Rasm yuboring yoki «O'tkazib yuborish»ni bosing.")
            return
        holat_qoy(chat, "m_tasdiq", data)
        tasdiq_kartochka(chat, u, data)
    elif st.holat == "m_tasdiq":
        send(chat, "Yuqoridagi «✅ Yuborish» yoki «✖️ Bekor qilish» tugmasini bosing.")


def manzil_sora(chat, data):
    holat_qoy(chat, "m_manzil", data)
    send(chat, "📍 Manzil yoki mo'ljalni yozing, joylashuvni yuboring yoki profilingizdagi manzilni olish uchun «O'tkazib yuborish»ni bosing.",
         klaviatura([{"text": B_JOY, "request_location": True}], [B_OTKAZ], [B_BEKOR], bir_martalik=False))


def tasdiq_kartochka(chat, u, data):
    k = data["k"]
    lav, _ = yt.masul_lavozim(k, u)
    q = ["<b>Murojaatni tekshiring</b>", "",
         f"<b>Masala:</b> {e(masala_nomi(k))}",
         f"<b>Kimga:</b> {e(yt.ROLLAR[lav]['nomi'])}",
         f"<b>Manzil:</b> {e(data.get('manzil') or '—')}",
         f"<b>Rasm:</b> {'bor' if data.get('rasm') else 'yo‘q'}", "", e(data["matn"][:1500])]
    send(chat, "Deyarli tayyor.", menyu(u))
    send(chat, "\n".join(q), {"inline_keyboard": [[{"text": "✅ Yuborish", "callback_data": "m:ok"}, {"text": "✖️ Bekor qilish", "callback_data": "m:no"}]]})


def usta_yakun(chat, u, msg_id):
    st = holat(chat)
    data = st.data or {}
    if st.holat != "m_tasdiq" or "k" not in data or "matn" not in data:
        edit(chat, msg_id, "Bu murojaat allaqachon yuborilgan yoki bekor qilingan.")
        return
    if limit_tugadi(chat, u, data.get("matn", "")):
        edit(chat, msg_id, "Murojaat yuborilmadi: kunlik chegara.")
        return
    holat_qoy(chat)  # tugma ikki marta bosilsa, ikkinchi bosish "allaqachon yuborilgan" bo'ladi
    rasm = None
    if data.get("rasm"):
        baytlar = api.fayl_yukla(data["rasm"])
        if baytlar:
            rasm = ContentFile(baytlar, name=f"tg_{chat}_{timezone.now():%Y%m%d%H%M%S}.jpg")
    m, masul, lav, _ = services.yarat(u, data["k"], _sarlavha(data["matn"]), data["matn"], data.get("manzil", ""),
                                      2, rasm=rasm, manba="telegram", lat=data.get("lat"), lon=data.get("lon"),
                                      chegara_tekshir=False)   # chegara yuqorida tekshirildi
    holat_qoy(chat)
    q = [f"✅ <b>{m.raqam}</b> raqamli murojaatingiz qabul qilindi.",
         f"Yo'naltirildi: <b>{e(yt.ROLLAR[lav]['nomi'])}</b>" + (f" — {e(masul.fio)}" if masul else "") + "."]
    if m.birgalikda:
        q.append("Qaror yettilikning birgalikdagi majlisida qabul qilinadi.")
    q.append("Holat o'zgarsa, shu yerga xabar keladi.")
    edit(chat, msg_id, "\n".join(q), fuqaro_tugmalar(m))
    dublikat_taklif(chat, m)


def dublikat_taklif(chat, m):
    """Yaqin joyda shu muammo bo'yicha ochiq murojaat bo'lsa — qo'shilishni taklif qiladi.

    Boshqa murojaatchining ismi, matni va manzili ko'rsatilmaydi.
    """
    takliflar = services.fuqaroga_taklif(m)
    if not takliflar:
        return
    q = ["🔁 <b>Shu muammo bo'yicha murojaat allaqachon bor</b>", ""]
    rows = []
    for i, (_, izoh, x) in enumerate(takliflar, 1):
        q.append(f"{i}. {e(x.sarlavha)} — {e(izoh)}, {timezone.localtime(x.yaratilgan):%d.%m.%Y}, holati: {e(x.get_holat_display())}"
                 + (f", yana {x.dub_soni} kishi qo'shilgan" if getattr(x, "dub_soni", 0) else ""))
        rows.append([{"text": f"✅ {i}-ga qo'shilish", "callback_data": f"d:{m.pk}:{x.pk}"}])
    q += ["", "Qo'shilsangiz, yettilik ikkalasini bitta ish sifatida hal qiladi, ustuvorlik oshadi va hal bo'lganda sizga ham xabar keladi."]
    rows.append([{"text": "✖️ Yo'q, mening muammom boshqa", "callback_data": f"d:{m.pk}:0"}])
    send(chat, "\n".join(q), {"inline_keyboard": rows})


def baho_tanlov(chat, u, msg_id, data):
    """Fuqaro «hal bo'ldi / hal bo'lmadi» tugmasini bosdi."""
    bolak = data.split(":")
    if len(bolak) != 3 or not bolak[1].isdigit() or bolak[2] not in ("0", "1"):
        return
    m = Murojaat.objects.filter(pk=int(bolak[1]), muallif=u).first()
    if m is None:
        edit(chat, msg_id, "Murojaat topilmadi.")
        return
    if not services.fuqaro_baho(m, u, bolak[2] == "1"):
        send(chat, f"<b>{m.raqam}</b> bo'yicha baho qabul qilinmadi: murojaat hal qilingan holatda emas yoki baho allaqachon berilgan.")
        return
    m.refresh_from_db()
    if bolak[2] == "1":
        send(chat, f"✅ Rahmat! <b>{m.raqam}</b> bo'yicha muammo hal bo'lgani qayd etildi.")
    else:
        send(chat, f"🔁 <b>{m.raqam}</b> qayta ochildi va {m.nazorat_muddati:%d.%m.%Y} gacha qayta ko'rib chiqiladi.\n"
                   "Nima hal bo'lmaganini «💬 Izoh qo'shish» tugmasi orqali yozib qoldiring.", fuqaro_tugmalar(m))


def dublikat_tanlov(chat, u, msg_id, data):
    bolak = data.split(":")
    if len(bolak) != 3 or not (bolak[1].isdigit() and bolak[2].isdigit()):
        return
    m = Murojaat.objects.filter(pk=int(bolak[1]), muallif=u).first()
    if m is None:
        edit(chat, msg_id, "Murojaat topilmadi.")
        return
    if bolak[2] == "0":
        edit(chat, msg_id, f"Yaxshi, <b>{m.raqam}</b> alohida ko'rib chiqiladi.")
        return
    asosiy = next((x for _, _, x in services.fuqaroga_taklif(m) if x.pk == int(bolak[2])), None)
    if asosiy is None:  # ro'yxatda bo'lmagan murojaatga ulab bo'lmaydi
        edit(chat, msg_id, "Bu taklif endi amalda emas — murojaatingiz alohida ko'rib chiqiladi.")
        return
    services.birlashtir(asosiy, m, u)
    edit(chat, msg_id, f"✅ <b>{m.raqam}</b> shu muammo bo'yicha avvalgi murojaatga qo'shildi. Holat o'zgarsa, sizga xabar keladi.")


# ---------------------------------------------------------------- Izoh
def izoh_saqla(chat, u, st, text):
    m = Murojaat.objects.filter(pk=(st.data or {}).get("m")).first()
    holat_qoy(chat)
    if not m or not m.korish_mumkin(u):
        send(chat, "Murojaat topilmadi.", menyu(u))
        return
    if len(text) < 2:
        send(chat, "Izoh bo'sh. Bekor qilindi.", menyu(u))
        return
    if u.is_xodim and m.muallif_id != u.id:
        services.holat_ozgartir(m, u, m.holat, izoh=text[:2000])
    else:
        Harakat.objects.create(murojaat=m, muallif=u, matn=text[:2000])
    send(chat, f"💬 Izoh <b>{m.raqam}</b> murojaatiga qo'shildi.", menyu(u))


# ---------------------------------------------------------------- Xodim bo'limlari
def xodim_royxat(chat, u, tur):
    qs = murojaat_scope(u, Murojaat.objects.exclude(holat__in=["hal", "rad"]).filter(asosiy__isnull=True))
    services.ballarni_yangila(qs)
    if tur == "navbat":
        qs = qs.filter(Q(masul=u) | Q(yonaltirilgan=u.lavozim, masul__isnull=True)) if u.lavozim else qs
        sarlavha = "📥 <b>Mening navbatim</b>"
    else:
        qs = qs.filter(nazorat_muddati__lt=timezone.localdate())
        if u.lavozim and u.lavozim not in ("rais",):
            qs = qs.filter(masul=u)
        sarlavha = "⏰ <b>Nazorat muddati o'tganlar</b>"
    jami = qs.count()
    ms = list(qs.select_related("muallif").order_by("-ustuvorlik_bali", "yaratilgan")[:10])
    if not ms:
        send(chat, sarlavha + "\n\nHozircha bo'sh 👍", menyu(u))
        return
    q = [f"{sarlavha} — {jami} ta", ""]
    for m in ms:
        q.append(murojaat_qisqa(m) + f" · {m.muddat_kun} kun · ball {m.ustuvorlik_bali}"
                 + (" · ‼️" if m.ustuvorlik_daraja == "favqulodda" else ""))
    if jami > 10:
        q.append(f"\n…va yana {jami - 10} ta (saytda).")
    rows = [[{"text": f"{HOLAT_BELGI.get(m.holat, '')} {m.raqam}", "callback_data": f"v:{m.pk}"} for m in ms[i:i + 3]] for i in range(0, len(ms), 3)]
    send(chat, "\n".join(q), {"inline_keyboard": rows})


def bugungi_holat(chat, u):
    qs = murojaat_scope(u, Murojaat.objects.all())
    bugun = timezone.localdate()
    ochiq = qs.exclude(holat__in=["hal", "rad"])
    q = [f"📊 <b>Bugungi holat</b> — {bugun:%d.%m.%Y}" + (f", {e(u.mahalla.nomi)} MFY" if u.mahalla_id else ""), "",
         f"Bugun kelib tushdi: <b>{qs.filter(yaratilgan__date=bugun).count()}</b>",
         f"Bugun hal qilindi: <b>{qs.filter(hal_qilingan__date=bugun).count()}</b>",
         f"Ochiq: <b>{ochiq.count()}</b> (shoshilinch: {ochiq.filter(ustuvorlik=4).count()})",
         f"Muddati o'tgan: <b>{ochiq.filter(nazorat_muddati__lt=timezone.localdate()).count()}</b>",
         f"Birgalikdagi qaror kutmoqda: <b>{ochiq.filter(birgalikda=True).count()}</b>"]
    if u.lavozim:
        q.append(f"\nSizga biriktirilgan ochiq: <b>{ochiq.filter(masul=u).count()}</b>")
    send(chat, "\n".join(q), menyu(u))


def daftar_royxat(chat, u):
    qs = DaftarTavsiya.objects.filter(holat="kutilmoqda").select_related("fuqaro", "taklif_berdi")
    if not u.is_admin:
        qs = qs.filter(fuqaro__mahalla_id=u.mahalla_id)
    ts = list(qs.order_by("yaratilgan")[:10])
    if not ts:
        send(chat, "🗂 Qaror kutayotgan daftar taklifi yo'q.", menyu(u))
        return
    q = [f"🗂 <b>Daftar takliflari</b> — {qs.count()} ta", ""]
    for t in ts:
        q.append(f"• <b>{e(t.fuqaro.fio)}</b> — {e(t.get_daftar_display())}ga {e(t.get_amal_display().lower())} ({t.yaratilgan:%d.%m})")
    q.append("\nQarorni mahalla raisi saytda qabul qiladi: rais tavsiyasi yoki yettilik kelishuvi (ovozlar) bilan.")
    tugma = url_tugma("🌐 Daftar takliflarini ochish", "/xodim/daftar/")
    send(chat, "\n".join(q), {"inline_keyboard": [tugma]} if tugma else menyu(u))


# ---------------------------------------------------------------- Inline tugmalar
def tugma(cb):
    data = cb.get("data", "")
    msg = cb.get("message") or {}
    chat = msg.get("chat", {}).get("id")
    msg_id = msg.get("message_id")
    p = profil(chat) if chat else None
    if not p:
        if data.startswith("q:") and data[2:].isdigit():
            answer(cb["id"])
            edit(chat, msg_id, "🏘 Mahalla tanlandi.")
            royxat_yakun(chat, int(data[2:]), cb.get("from"))
        else:
            answer(cb["id"], "Avval ro'yxatdan o'ting: /start", alert=True)
        return
    u = p.user

    if data in ("n:on", "n:off"):
        p.bildirishnoma = data == "n:on"
        p.save(update_fields=["bildirishnoma"])
        answer(cb["id"], "Saqlandi")
        edit(chat, msg_id, f"Bildirishnomalar <b>{'yoqildi ✅' if p.bildirishnoma else 'o‘chirildi 🔕'}</b>.")
        return

    if data.startswith("b:") and not u.is_xodim:
        answer(cb["id"])
        baho_tanlov(chat, u, msg_id, data)
        return

    if data.startswith("d:") and not u.is_xodim:
        answer(cb["id"])
        dublikat_tanlov(chat, u, msg_id, data)
        return

    if data == "new" and not u.is_xodim:
        answer(cb["id"])
        usta_boshla(chat, u)
        return

    if not u.is_xodim and (data.startswith(("r:", "k:", "m:")) or data == "back"):
        st = holat(chat)
        if not st.holat.startswith("m_"):
            answer(cb["id"], "Bu bosqich tugagan. «Murojaat yuborish»ni qayta bosing.", alert=True)
            return
        answer(cb["id"])
        if data == "back":
            holat_qoy(chat, "m_masala", st.data)
            edit(chat, msg_id, "Yettilik a'zosini tanlang:", rollar_klaviatura())
        elif data.startswith("r:"):
            r = data[2:]
            if r not in yt.ROLLAR:
                return
            rows = [[{"text": nomi + (" 🔒" if mx else ""), "callback_data": f"k:{k}"}] for k, nomi, b, mx, misol in yt.rol_masalalari(r)]
            rows.append([{"text": "⬅️ Orqaga", "callback_data": "back"}])
            edit(chat, msg_id, f"<b>{e(yt.ROLLAR[r]['nomi'])}</b>\n{e(yt.ROLLAR[r]['qisqa'])}\n\nMasalani tanlang:", {"inline_keyboard": rows})
        elif data.startswith("k:"):
            k = data[2:]
            if k in yt.MASALALAR:
                masala_tanlandi(chat, u, k, msg_id)
        elif data == "m:matn":
            d = dict(st.data or {})
            if st.holat == "m_matn" and d.get("qidiruv"):
                d["matn"] = d["qidiruv"]
                edit(chat, msg_id, "✅ Matn olindi.")
                manzil_sora(chat, d)
        elif data == "m:ok":
            usta_yakun(chat, u, msg_id)
        elif data == "m:no":
            holat_qoy(chat)
            edit(chat, msg_id, "Murojaat bekor qilindi.")
            send(chat, "Menyudan tanlang 👇", menyu(u))
        return

    m_id = re.match(r"^[vsi]:(\d+)", data)
    m = Murojaat.objects.select_related("muallif", "masul").filter(pk=m_id.group(1)).first() if m_id else None
    if m_id and (not m or not m.korish_mumkin(u)):
        answer(cb["id"], "Murojaat topilmadi yoki uni ko'rishga ruxsatingiz yo'q.", alert=True)
        return

    if data.startswith("v:"):
        answer(cb["id"])
        xodim_mi = u.is_xodim and m.muallif_id != u.id
        send(chat, murojaat_kartochka(m, xodim=xodim_mi), xodim_tugmalar(m) if xodim_mi else fuqaro_tugmalar(m))
    elif data.startswith("i:"):
        holat_qoy(chat, "izoh", {"m": m.pk})
        answer(cb["id"])
        send(chat, f"💬 <b>{m.raqam}</b> uchun izohingizni yozing" + (" (murojaatchiga yuboriladi)" if u.is_xodim and m.muallif_id != u.id else "") + ":",
             klaviatura([B_BEKOR], bir_martalik=False))
    elif data.startswith("s:"):
        bolak = data.split(":")
        yangi = bolak[2] if len(bolak) == 3 else ""
        if not (u.is_xodim and m.muallif_id != u.id) or yangi not in Murojaat.Holat.values:
            answer(cb["id"], "Holatni faqat mahalla yettiligi a'zosi o'zgartiradi.", alert=True)
            return
        if m.asosiy_id:
            answer(cb["id"], f"Bu murojaat {m.asosiy.raqam} ga birlashtirilgan — holatni o'shanda o'zgartiring.", alert=True)
            return
        if services.holat_ozgartir(m, u, yangi):
            m.refresh_from_db()
            answer(cb["id"], f"Holat: {m.get_holat_display()}")
            edit(chat, msg_id, murojaat_kartochka(m, xodim=True), xodim_tugmalar(m))
        else:
            answer(cb["id"], "Holat o'zgarmadi")
    else:
        answer(cb["id"])
