"""Murojaat yaratish, holatini o'zgartirish, dublikatlarni birlashtirish va ustuvorlik bali —
sayt va Telegram bot uchun umumiy mantiq."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from core import dublikat as dub
from core import yettilik as yt

from .models import Harakat, Murojaat

YOPIQ = (Murojaat.Holat.HAL, Murojaat.Holat.RAD)


def kocha_aniqla(mahalla_id, *matnlar):
    """Manzil matnidan mahalladagi ko'chani topadi («Bodomzor yo'li, 35-uy» → «Bodomzor yo'li»)."""
    from core.dublikat import normallashtir
    from core.models import Kocha

    kochalar = sorted(Kocha.objects.filter(mahalla_id=mahalla_id), key=lambda k: -len(k.nomi))
    for t in matnlar:
        n = normallashtir(t)
        for k in kochalar:
            if n and normallashtir(k.nomi) and n.startswith(normallashtir(k.nomi)):
                return k
    return None


class KunlikChegara(Exception):
    """Fuqaro bir kunlik murojaat chegarasiga yetdi."""


def kunlik_qoldi(muallif):
    """Bugun yana nechta murojaat yuborish mumkin (sayt va bot uchun umumiy chegara)."""
    from django.conf import settings

    bugun = Murojaat.objects.filter(muallif=muallif, yaratilgan__date=timezone.localdate(), xavfli=False).count()
    return max(0, settings.KUNLIK_MUROJAAT_LIMIT - bugun)


def yarat(muallif, kategoriya, sarlavha, matn, manzil="", ustuvorlik=2, rasm=None, manba="sayt",
          lat=None, lon=None, tasir_oila=1, turi="ariza", kocha=None, kichik_masala="", xavfli=False,
          chegara_tekshir=True):
    """Murojaatni yaratadi va masalaga qarab yettilikning tegishli a'zosiga yo'naltiradi.

    Qaytaradi: (murojaat, mas'ul_xodim|None, lavozim, sabab).
    """
    xavfli = bool(xavfli) or dub.xavfli_matn(f"{sarlavha} {matn}")
    # Kunlik chegara (spamga qarshi). Hayot uchun xavfli murojaat hech qachon to'xtatilmaydi.
    if chegara_tekshir and not xavfli and kunlik_qoldi(muallif) <= 0:
        raise KunlikChegara
    if xavfli:
        ustuvorlik = max(ustuvorlik, 4)
    if kategoriya in yt.MAXFIY and kategoriya == "zoravonlik":
        ustuvorlik = max(ustuvorlik, 4)
    m = Murojaat(muallif=muallif, mahalla=muallif.mahalla, kategoriya=kategoriya, sarlavha=sarlavha[:150],
                 matn=matn, manzil=(manzil or "")[:255], ustuvorlik=ustuvorlik,
                 lat=lat, lon=lon, tasir_oila=max(1, tasir_oila or 1),
                 turi=turi if turi in yt.MUDDAT_KUN else "ariza", xavfli=xavfli,
                 kichik_masala=kichik_masala if (kichik_masala or "").startswith(f"{kategoriya}:") else "")
    if kocha is not None and kocha.mahalla_id == muallif.mahalla_id:
        m.kocha = kocha
    elif muallif.mahalla_id:
        m.kocha = kocha_aniqla(muallif.mahalla_id, manzil, muallif.manzil)
    rasm_joyi = None
    if rasm is not None:
        from django.core.exceptions import ValidationError

        from core import rasm as rasm_xizmat

        try:
            rasm_joyi = rasm_xizmat.gps(rasm)          # tozalashdan oldin o'qiymiz
            m.rasm = rasm_xizmat.tozala(rasm)           # EXIF (GPS, telefon) olib tashlanadi
        except ValidationError:
            m.rasm = None                               # yaroqsiz rasm — murojaatning o'zi qabul qilinadi
    masul, lav, sabab = m.yonaltir(muallif)
    # Fuqaro joyni belgilamagan bo'lsa — rasmdagi GPS'dan taxminiy joylashuv (maxfiy murojaatlarda ishlatilmaydi)
    if rasm_joyi and m.lat is None and m.lon is None and not m.maxfiy:
        m.lat, m.lon = rasm_joyi
        m.joy_rasmdan = True
    m.ball_yangila(saqla=False)
    m.save()
    nomzod_hisobla(m)
    Harakat.objects.create(murojaat=m, muallif=muallif, yangi_holat=m.holat,
                           matn="Murojaat yuborildi" + (" (Telegram bot orqali)" if manba == "telegram" else ""))
    Harakat.objects.create(murojaat=m, muallif=None,
                           matn=f"Avtomatik yo'naltirildi: {yt.ROLLAR[lav]['nomi']}" + (f" ({masul.fio})" if masul else "") + f". {sabab}.")
    return m, masul, lav, sabab


def _holat_qoy(m, yangi_holat):
    eski = m.holat
    m.holat = yangi_holat
    if yangi_holat == Murojaat.Holat.HAL:
        m.hal_qilingan = m.hal_qilingan or timezone.now()
        if eski != yangi_holat:  # yangi yopilish — fuqaro qaytadan baho beradi
            m.fuqaro_baho, m.fuqaro_baho_vaqt = "", None
    else:
        m.hal_qilingan = None


def dublikatlarga_tarqat(m, xodim, izoh=""):
    """Asosiy murojaat holati o'zgarganda unga birlashtirilgan murojaatlar ham shu holatga o'tadi.

    Har biriga tarix yoziladi — muallifiga Telegram orqali xabar ham shu yozuvdan ketadi.
    """
    for d in m.dublikatlar.exclude(holat=m.holat):
        eski = d.holat
        _holat_qoy(d, m.holat)
        d.hal_qilingan = m.hal_qilingan
        d.save(update_fields=["holat", "hal_qilingan", "fuqaro_baho", "fuqaro_baho_vaqt", "yangilangan"])
        matn = f"Asosiy murojaat {m.raqam} bo'yicha holat yangilandi." + (f" {izoh}" if izoh else "")
        Harakat.objects.create(murojaat=d, muallif=xodim, eski_holat=eski, yangi_holat=m.holat, matn=matn)
        d.ball_yangila()


def holat_ozgartir(m, xodim, yangi_holat, izoh=""):
    """Xodim murojaat holatini o'zgartiradi; tarixga yoziladi, dublikatlarga tarqaladi."""
    if m.asosiy_id:
        return False  # dublikat holati asosiy murojaat orqali boshqariladi
    eski = m.holat
    if yangi_holat == eski and not izoh:
        return False
    _holat_qoy(m, yangi_holat)
    if m.masul_id is None and xodim.is_xodim and not xodim.is_admin:
        m.masul = xodim
    m.save()
    Harakat.objects.create(murojaat=m, muallif=xodim, eski_holat=eski,
                           yangi_holat=yangi_holat if yangi_holat != eski else "", matn=izoh)
    if yangi_holat != eski:
        dublikatlarga_tarqat(m, xodim, izoh)
    m.ball_yangila()
    return True


# ---------------------------------------------------------------- dublikatlar

# Dublikat faqat umumiy infratuzilma masalalarida izlanadi (yo'l, suv, elektr, gaz, kanalizatsiya...).
# Shaxsiy masalalar (kredit, nafaqa, bandlik) bir xil nomlansa ham — har bir fuqaroning alohida ishi.
DUBLIKAT_MASALALAR = yt.INFRA


def nomzodlar_qs(mahalla_id, kategoriya=None, kun=dub.KUN):
    """Dublikat bo'lishi mumkin bo'lganlar: oxirgi `kun` kundagi ochiq, hali birlashtirilmagan murojaatlar."""
    qs = Murojaat.objects.filter(mahalla_id=mahalla_id, asosiy__isnull=True, kategoriya__in=DUBLIKAT_MASALALAR,
                                 yaratilgan__gte=timezone.now() - timedelta(days=kun)).exclude(holat__in=YOPIQ)
    if kategoriya:
        qs = qs.filter(kategoriya=kategoriya)
    return qs


def nomzodlar_qs_scope(user, kun=dub.KUN):
    """Xodim ko'ra oladigan (mahallasi, maxfiylik) dublikat nomzodlari."""
    from core.utils import murojaat_scope

    qs = Murojaat.objects.filter(asosiy__isnull=True, kategoriya__in=DUBLIKAT_MASALALAR,
                                 yaratilgan__gte=timezone.now() - timedelta(days=kun)).exclude(holat__in=YOPIQ)
    return murojaat_scope(user, qs)


def _matn(x):
    return x.matn_toliq


def nomzod_hisobla(m):
    """Yangi (yoki o'zgargan) murojaatni shu masala oilasidagi so'nggi 60 kunlik ochiq murojaatlar bilan bir marta
    solishtirib, o'xshashlarini DublikatNomzod jadvaliga yozadi. Qo'shni mahallalardagi 300 m ichidagilar ham
    («qo'shni» belgisi bilan). Xodim qarori (birlashdi/rad) o'zgartirilmaydi. Qaytaradi: topilganlar soni."""
    from django.db.models import Q

    from .models import DublikatNomzod

    if m.kategoriya not in DUBLIKAT_MASALALAR or m.asosiy_id or not m.ochiq:
        DublikatNomzod.objects.filter(Q(a=m) | Q(b=m), holat="taklif").delete()
        return 0
    oilasi = [k for k in DUBLIKAT_MASALALAR if dub.yaqin(k, m.kategoriya)]
    chegara_vaqt = (m.yaratilgan or timezone.now()) - timedelta(days=dub.KUN)
    qs = (Murojaat.objects.filter(asosiy__isnull=True, kategoriya__in=oilasi, yaratilgan__gte=chegara_vaqt)
          .exclude(holat__in=YOPIQ).exclude(pk=m.pk))
    joy = Q(mahalla_id=m.mahalla_id)
    if m.lat is not None and m.lon is not None:   # ~300 m quti — qo'shni mahallalar uchun
        joy |= Q(lat__range=(m.lat - 0.003, m.lat + 0.003), lon__range=(m.lon - 0.004, m.lon + 0.004))
    eski = {(x.a_id, x.b_id): x for x in DublikatNomzod.objects.filter(Q(a=m) | Q(b=m))}
    topildi = 0
    for x in qs.filter(joy).only("pk", "kategoriya", "kichik_masala", "xavfli", "lat", "lon", "manzil",
                                 "sarlavha", "matn", "yaratilgan", "mahalla_id"):
        ball, izoh = dub.oxshashlik(m, x, _matn)
        a, b = (x, m) if (x.yaratilgan, x.pk) < (m.yaratilgan, m.pk) else (m, x)
        mavjud = eski.pop((a.pk, b.pk), None)
        if ball >= dub.CHEGARA:
            topildi += 1
            if mavjud is None:
                DublikatNomzod.objects.create(a=a, b=b, ball=ball, izoh=izoh[:120], qoshni=x.mahalla_id != m.mahalla_id)
            elif mavjud.holat == "taklif":
                DublikatNomzod.objects.filter(pk=mavjud.pk).update(ball=ball, izoh=izoh[:120])
        elif mavjud is not None and mavjud.holat == "taklif":
            mavjud.delete()
    # endi nomzod bo'lmay qolganlar (masalasi o'zgargan va h.k.)
    DublikatNomzod.objects.filter(pk__in=[v.pk for v in eski.values() if v.holat == "taklif"]).delete()
    return topildi


def oxshashlar(m, n=5, qs=None, qoshni=False):
    """Murojaatga o'xshash ochiq murojaatlar (oldindan hisoblangan): [(ball, izoh, murojaat), ...].
    qoshni=True — boshqa mahallalardagilar."""
    from django.db.models import Q

    from .models import DublikatNomzod

    if m.kategoriya not in DUBLIKAT_MASALALAR:
        return []
    juftlar = DublikatNomzod.objects.filter(Q(a=m) | Q(b=m), holat="taklif", qoshni=qoshni)
    boshqa = {(j.b_id if j.a_id == m.pk else j.a_id): j for j in juftlar}
    if not boshqa:
        return []
    ms = Murojaat.objects.filter(pk__in=boshqa, asosiy__isnull=True).exclude(holat__in=YOPIQ).exclude(asosiy_id=m.pk)
    if qs is not None and not qoshni:
        ms = ms.filter(pk__in=qs.values("pk"))
    ms = ms.select_related("mahalla").annotate(dub_soni=Count("dublikatlar"))
    natija = [(boshqa[x.pk].ball, boshqa[x.pk].izoh, x) for x in ms]
    natija.sort(key=lambda t: (-t[0], t[2].yaratilgan))
    return natija[:n]


def qaror_yoz(a, b, holat, kim):
    """Ikki murojaat bo'yicha xodim qarori (birlashdi/rad) — belgilangan ma'lumot (dublikat_baho uchun)."""
    from .models import DublikatNomzod

    if a.pk == b.pk:
        return
    a, b = (a, b) if (a.yaratilgan, a.pk) < (b.yaratilgan, b.pk) else (b, a)
    ball, izoh = dub.oxshashlik(a, b, _matn)
    DublikatNomzod.objects.update_or_create(
        a=a, b=b, defaults={"holat": holat, "qaror_bergan": kim if kim and kim.is_authenticated else None,
                            "qaror_vaqt": timezone.now(), "qoshni": a.mahalla_id != b.mahalla_id},
        create_defaults={"ball": ball, "izoh": izoh[:120], "holat": holat, "qaror_vaqt": timezone.now(),
                         "qaror_bergan": kim if kim and kim.is_authenticated else None,
                         "qoshni": a.mahalla_id != b.mahalla_id})


def rad_et(asosiy, azolar, kim):
    """«Dublikat emas»: tanlangan murojaatlar asosiyning dublikati emas (keyin taklif qilinmaydi)."""
    n = 0
    for d in azolar:
        if d.pk != asosiy.pk:
            qaror_yoz(asosiy, d, "rad", kim)
            n += 1
    return n


def fuqaroga_taklif(m):
    """Yangi murojaat yuborgan fuqaroga «qo'shilasizmi?» deb taklif qilinadigan murojaatlar.

    Faqat umumiy infratuzilma masalalari (maxfiy emas) va murojaat hali hech kim ko'rmagan holatda.
    """
    if m.kategoriya not in DUBLIKAT_MASALALAR or m.maxfiy or m.asosiy_id or m.holat != Murojaat.Holat.YANGI:
        return []
    if m.dublikatlar.exists():
        return []
    return [(b, izoh, x) for b, izoh, x in oxshashlar(m, n=3) if not x.maxfiy and x.muallif_id != m.muallif_id]


def birlashtira_oladi(user, asosiy):
    """Rais, ma'mur yoki asosiy murojaatning mas'uli birlashtira oladi."""
    if not (user.is_authenticated and user.is_xodim):
        return False
    if user.is_admin:
        return True
    return user.mahalla_id == asosiy.mahalla_id and (user.lavozim == "rais" or asosiy.masul_id == user.id)


@transaction.atomic
def birlashtir(asosiy, d, kim, izoh=""):
    """`d` murojaatini `asosiy`ga birlashtiradi. `d` ning o'z dublikatlari ham asosiyga o'tadi.

    Qaytaradi: True — birlashtirildi, False — mumkin emas (boshqa mahalla, o'zi, allaqachon va h.k.).
    """
    if asosiy.asosiy_id:  # dublikatga emas, uning asosiysiga birlashtiramiz
        asosiy = asosiy.asosiy
    if d.pk == asosiy.pk or d.mahalla_id != asosiy.mahalla_id or d.asosiy_id == asosiy.pk:
        return False
    if d.kategoriya != asosiy.kategoriya and not (kim and kim.is_xodim):
        return False
    hozir = timezone.now()
    kim_nomi = "fuqaroning o'zi" if kim and kim.id == d.muallif_id else (kim.fio if kim else "tizim")
    # d ga oldin birlashtirilganlar ham asosiyga o'tadi
    for bola in list(d.dublikatlar.all()):
        bola.asosiy = asosiy
        bola.save(update_fields=["asosiy", "yangilangan"])
        Harakat.objects.create(murojaat=bola, muallif=kim, matn=f"Asosiy murojaat o'zgardi: {asosiy.raqam}.")
    eski = d.holat
    d.asosiy, d.birlashtirilgan_vaqt = asosiy, hozir
    d.masul, d.yonaltirilgan = asosiy.masul, asosiy.yonaltirilgan
    _holat_qoy(d, asosiy.holat)
    d.hal_qilingan = asosiy.hal_qilingan
    d.save()
    Harakat.objects.create(
        murojaat=d, muallif=kim, eski_holat=eski, yangi_holat=d.holat if d.holat != eski else "",
        matn=f"Shu masala bo'yicha avvalroq yuborilgan {asosiy.raqam} murojaatiga birlashtirildi ({kim_nomi}). "
             f"Endi holati u bilan birga yangilanadi." + (f" {izoh}" if izoh else ""),
    )
    if d.muallif_id != asosiy.muallif_id:
        asosiy.qollab.add(d.muallif_id)
    soni = asosiy.dublikatlar.count()
    Harakat.objects.create(murojaat=asosiy, muallif=kim,
                           matn=f"{d.raqam} murojaati birlashtirildi — shu muammo bo'yicha jami {soni + 1} ta murojaat.")
    asosiy.ball_yangila()
    d.ball_yangila()
    if kim and kim.is_authenticated and kim.is_xodim:
        qaror_yoz(asosiy, d, "birlashdi", kim)
    return True


@transaction.atomic
def ajrat(d, kim):
    """Xato birlashtirilgan murojaatni qayta alohida qiladi."""
    asosiy = d.asosiy
    if not asosiy:
        return False
    d.asosiy, d.birlashtirilgan_vaqt = None, None
    d.save(update_fields=["asosiy", "birlashtirilgan_vaqt", "yangilangan"])
    Harakat.objects.create(murojaat=d, muallif=kim, matn=f"{asosiy.raqam} murojaatidan ajratildi — endi alohida ko'rib chiqiladi.")
    Harakat.objects.create(murojaat=asosiy, muallif=kim, matn=f"{d.raqam} murojaati ajratildi.")
    if kim and kim.is_authenticated and kim.is_xodim:
        qaror_yoz(asosiy, d, "rad", kim)   # xato birlashtirilgan — algoritm uchun «dublikat emas» belgisi
    if not asosiy.dublikatlar.filter(muallif_id=d.muallif_id).exists():
        asosiy.qollab.remove(d.muallif_id)
    asosiy.ball_yangila()
    d.ball_yangila()
    return True


def guruhlar(qs):
    """Hali birlashtirilmagan o'xshash murojaatlar guruhlari — oldindan hisoblangan juftliklardan, har mahalla alohida.
    Har bir a'zo guruhning asosiysiga o'xshash bo'lishi shart (zanjir effekti yo'q)."""
    from .models import DublikatNomzod

    items = {m.pk: m for m in qs.order_by("yaratilgan")}
    if not items:
        return []
    juft = {(j.a_id, j.b_id): j.ball for j in DublikatNomzod.objects.filter(
        holat="taklif", qoshni=False, a_id__in=items, b_id__in=items)}

    def ball(x, y):
        return juft.get((x.pk, y.pk)) or juft.get((y.pk, x.pk)) or 0.0

    bor = {i for k in juft for i in k}
    mahallalar = {}
    for m in items.values():
        if m.pk in bor:
            mahallalar.setdefault(m.mahalla_id, []).append(m)
    natija = []
    for ms in mahallalar.values():
        natija += dub.yulduz_guruhlash(ms, ball)
    natija.sort(key=lambda g: (-len(g["azolar"]), -g["ball"]))
    return natija


# ---------------------------------------------------------------- ustuvorlik bali

def ballarni_yangila(qs):
    """Ochiq murojaatlar balini qayta hisoblaydi (kutish muddati har kuni oshadi). O'zgarganlar soni."""
    ozgar = []
    for m in qs.exclude(holat__in=YOPIQ).annotate(dub_soni=Count("dublikatlar")):
        r = m.ball_hisobla(dublikat_soni=m.dub_soni)
        if (m.ustuvorlik_bali, m.ustuvorlik_daraja) != (r["ball"], r["daraja"]):
            m.ustuvorlik_bali, m.ustuvorlik_daraja = r["ball"], r["daraja"]
            ozgar.append(m)
    if ozgar:
        Murojaat.objects.bulk_update(ozgar, ["ustuvorlik_bali", "ustuvorlik_daraja"])
    return len(ozgar)


# ---------------------------------------------------------------- qonuniy muddat va eskalatsiya

def uzaytir(m, xodim, kun, sabab):
    """Ko'rib chiqish muddatini bir marta, ko'pi bilan 1 oyga uzaytiradi. Murojaatchiga xabar boradi."""
    if m.asosiy_id or not m.ochiq or m.uzaytirilgan:
        return False
    kun = max(1, min(int(kun), yt.UZAYTIRISH_MAX_KUN))
    sabab = (sabab or "").strip()
    if len(sabab) < 10:
        return False
    m.nazorat_muddati = max(m.nazorat_muddati or timezone.localdate(), timezone.localdate()) + timedelta(days=kun)
    m.uzaytirilgan, m.uzaytirish_sababi, m.ogohlantirildi = True, sabab[:255], False
    if m.eskalatsiya == Murojaat.Eskalatsiya.RAIS:
        m.eskalatsiya = Murojaat.Eskalatsiya.YOQ
    m.save(update_fields=["nazorat_muddati", "uzaytirilgan", "uzaytirish_sababi", "ogohlantirildi", "eskalatsiya", "yangilangan"])
    Harakat.objects.create(murojaat=m, muallif=xodim,
                           matn=f"Ko'rib chiqish muddati {m.nazorat_muddati:%d.%m.%Y} gacha uzaytirildi. Sabab: {sabab}")
    return True


def muddat_nazorati(bugun=None):
    """Kunlik nazorat: muddat yaqin — mas'ulga eslatma; o'tdi — rais nazorati;
    o'tganiga 3 ish kunidan oshdi — hokimlik nazorati. Qaytaradi: {ogohlantirish, rais, hokimlik}."""
    bugun = bugun or timezone.localdate()
    hozir = timezone.now()
    ochiq = Murojaat.objects.exclude(holat__in=YOPIQ).filter(asosiy__isnull=True, nazorat_muddati__isnull=False)
    natija = {"ogohlantirish": 0, "rais": 0, "hokimlik": 0}
    for m in ochiq.filter(ogohlantirildi=False, eskalatsiya=0, nazorat_muddati__gte=bugun,
                          nazorat_muddati__lte=bugun + timedelta(days=yt.OGOHLANTIRISH_KUN)):
        # shartli yangilash: parallel so'rov allaqachon o'zgartirgan bo'lsa — 0 qaytadi va qayta yozmaymiz
        if not Murojaat.objects.filter(pk=m.pk, ogohlantirildi=False).update(ogohlantirildi=True):
            continue
        Harakat.objects.create(murojaat=m, muallif=None,
                               matn=f"Nazorat muddati yaqinlashmoqda: {m.nazorat_muddati:%d.%m.%Y}.")
        natija["ogohlantirish"] += 1
    for m in ochiq.filter(eskalatsiya=0, nazorat_muddati__lt=bugun):
        if not Murojaat.objects.filter(pk=m.pk, eskalatsiya=0).update(eskalatsiya=1, eskalatsiya_vaqt=hozir):
            continue
        Harakat.objects.create(murojaat=m, muallif=None,
                               matn=f"Nazorat muddati o'tdi ({m.nazorat_muddati:%d.%m.%Y}) — murojaat mahalla raisi nazoratiga olindi.")
        natija["rais"] += 1
    for m in ochiq.filter(eskalatsiya__lt=2, nazorat_muddati__lt=bugun):
        if yt.ish_kuni_qosh(m.nazorat_muddati, yt.ESKALATSIYA_ISH_KUNI) >= bugun:
            continue
        upd = {"eskalatsiya": 2, "eskalatsiya_vaqt": hozir}
        if not m.yuqori_organ:
            upd.update(yuqori_organ="hokimlik", yuqori_vaqt=hozir)
        if not Murojaat.objects.filter(pk=m.pk, eskalatsiya__lt=2).update(**upd):
            continue
        Harakat.objects.create(murojaat=m, muallif=None,
                               matn="Hokimlik nazoratiga o'tkazildi: nazorat muddati o'tganiga "
                                    f"{yt.ESKALATSIYA_ISH_KUNI} ish kunidan oshdi.")
        natija["hokimlik"] += 1
    return natija


# ---------------------------------------------------------------- fuqaro bahosi

@transaction.atomic
def fuqaro_baho(m, user, hal, izoh=""):
    """Murojaatchi natijani baholaydi. «Hal bo'lmadi» — murojaat (yoki uning asosiysi) qayta ochiladi
    va 3 ish kunida qayta ko'riladi. Qaytaradi: True/False."""
    if m.muallif_id != user.id or not m.baho_kutilmoqda:
        return False
    izoh = (izoh or "").strip()[:500]
    m.fuqaro_baho = Murojaat.Baho.HAL if hal else Murojaat.Baho.HAL_EMAS
    m.fuqaro_baho_vaqt = timezone.now()
    m.save(update_fields=["fuqaro_baho", "fuqaro_baho_vaqt", "yangilangan"])
    if hal:
        Harakat.objects.create(murojaat=m, muallif=user,
                               matn="Murojaatchi muammo hal bo'lganini tasdiqladi." + (f" {izoh}" if izoh else ""))
        return True
    asosiy = m.asosiy or m
    muddat = yt.ish_kuni_qosh(timezone.localdate(), yt.QAYTA_KORISH_ISH_KUNI)
    Harakat.objects.create(murojaat=m, muallif=user, eski_holat=Murojaat.Holat.HAL, yangi_holat=Murojaat.Holat.KORIB,
                           matn="Murojaatchi muammo hal bo'lmaganini bildirdi." + (f" {izoh}" if izoh else ""))
    for x in {asosiy.pk: asosiy, m.pk: m}.values():
        _holat_qoy(x, Murojaat.Holat.KORIB)
        x.nazorat_muddati, x.eskalatsiya, x.ogohlantirildi = muddat, Murojaat.Eskalatsiya.YOQ, False
        x.qayta_ochilgan += 1
        x.save()
    if asosiy.pk != m.pk:
        Harakat.objects.create(murojaat=asosiy, muallif=None, eski_holat=Murojaat.Holat.HAL, yangi_holat=Murojaat.Holat.KORIB,
                               matn=f"Qayta ochildi: {m.raqam} muallifi muammo hal bo'lmaganini bildirdi. "
                                    f"Qayta ko'rish muddati — {muddat:%d.%m.%Y}.")
    else:
        Harakat.objects.create(murojaat=m, muallif=None,
                               matn=f"Qayta ochildi. Qayta ko'rish muddati — {muddat:%d.%m.%Y} ({yt.QAYTA_KORISH_ISH_KUNI} ish kuni).")
    dublikatlarga_tarqat(asosiy, None, "Murojaatchilardan biri muammo hal bo'lmaganini bildirdi.")
    asosiy.ball_yangila()
    return True
