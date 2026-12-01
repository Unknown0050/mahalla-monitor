"""Dublikat (takroriy) murojaatlarni aniqlash va guruhlash.

Modul Django'ga bog'liq emas: murojaat sifatida quyidagi atributlari bor istalgan obyekt beriladi —
`pk`, `kategoriya`, `lat`, `lon`, `yaratilgan` (datetime), ixtiyoriy `kichik_masala`, `xavfli`, `manzil`
va matn (`matn_ol` funksiyasi orqali; manzilsiz — sarlavha + tavsif).

Qoidalar (2-versiya, docs/yechimlar-tahlili.md, 4-band):
1. Masala bir xil yoki «yaqin» bo'lishi kerak: {suv, kanal}, {elektr, yoritish}, {yo'l, obod} — fuqaro
   masalani xato tanlashi mumkin; yaqin masalalar 0.10 jarima bilan solishtiriladi.
2. Ikkalasida kichik masala tanlangan va ular har xil bo'lsa (chuqur ≠ svetofor) — dublikat emas.
3. Xavfli murojaat (gaz hidi, sim uzilgan, ochiq lyuk; yoki fuqaro «xavfli» deb belgilagan) oddiy murojaatga
   hech qachon qo'shilmaydi — uning shoshilinchligi yo'qolmasligi kerak.
4. Joy yaqinligi faqat qo'shimcha ball beradi: matn umuman o'xshamasa (0.15 dan past) bir joydagi
   murojaatlar ham dublikat emas (bir ko'chada chuqur, trotuar va belgi — uch xil muammo).
5. Sinonimlar (svet/chiroq/fonar, musor/axlat, truba/quvur, tok/elektr) bitta tushunchaga keltiriladi.
6. Manzil matnga qo'shilmaydi (bir ko'chadagi turli muammolar o'xshab qolmasin); joylashuv yo'q bo'lsa,
   bir xil ko'cha nomi kichik bonus beradi.
7. Guruhlash: har bir a'zo guruhning asosiy (eng eski) murojaatiga o'xshash bo'lishi shart —
   zanjir effekti (A≈B, B≈C ⇒ A, C) yo'q.

Sinov: mustaqil to'plamda F1 0.57 → 0.90 (1-versiyaga nisbatan; optimistik, docs/yechimlar-tahlili.md). Haqiqiy aniqlik pilotdagi
«birlashtirildi / dublikat emas» qarorlari asosida `python manage.py dublikat_baho` bilan o'lchanadi.
"""
import math
import re
from difflib import SequenceMatcher

CHEGARA = 0.45          # shu va undan yuqori o'xshashlik — dublikat nomzodi
KUN = 60                # nechta kunlik murojaatlar bilan solishtiriladi
BIR_JOY_M = 50          # shu masofa ichida — bir joy
UZOQ_M = 300            # shundan uzoq — dublikat emas
OZAK = 4                # so'z o'zagi uchun birinchi nechta harf (o'zbek tili qo'shimchalarga boy)
MATN_MIN = 0.15         # matn shundan kam o'xshasa — joy yaqinligi hisobga olinmaydi
YAQIN_JARIMA = 0.10

YAQIN = [{"suv", "kanal"}, {"elektr", "yoritish"}, {"yol", "obod"}]

_KIRILL = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z", "и": "i", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
    "х": "x", "ц": "s", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}
_STOP = {
    "va", "ham", "bu", "shu", "u", "bir", "uchun", "bilan", "juda", "kerak", "iltimos", "hurmatli", "mahalla",
    "yettiligi", "beri", "kundan", "kun", "yoq", "bor", "edi", "emas", "men", "biz", "bizning", "mening", "yordam",
    "berishingizni", "soraymiz", "sorayman", "qilaman", "qilib", "qildi", "qilish", "deb", "esa", "endi", "hali",
    "kocha", "kochada", "kochasida", "kochadagi", "uyimiz", "uy", "oldida", "yonida",
}
# so'z yoki uning o'zagi (birinchi 4 harf) → umumiy tushuncha. Ma'mur kengaytirishi mumkin.
SINONIM = {
    "svet": "yorit", "fona": "yorit", "fonar": "yorit", "chir": "yorit", "yori": "yorit", "qoro": "yorit", "lampa": "yorit",
    "musor": "chiqi", "muso": "chiqi", "axla": "chiqi", "chiq": "chiqi", "kont": "chiqi", "chiqindi": "chiqi",
    "trub": "quvu", "quvu": "quvu", "vodo": "suv", "kran": "suv", "suvi": "suv",
    "tok": "elek", "elek": "elek", "tran": "elek", "kuch": "kuchl",
    "chuq": "chuq", "yama": "chuq", "opir": "chuq", "asfa": "yol", "yold": "yol",
    "kana": "kana", "kanalizatsiya": "kana", "quduq": "kana", "lyuk": "lyuk", "qopq": "lyuk",
}
# xavf belgilari — so'z chegaralari bilan (normallashtirilgan matnda): «yurish» ichidagi «urish»,
# «kuchlanish tushib ketdi» kabi oddiy iboralar xavfli deb topilmasin
XAVF = [re.compile(p) for p in (
    r"\bgaz\w*\b.{0,25}\bhid", r"\bhid\w*\b.{0,25}\bgaz",
    r"\bsiz(y|ib|ayot|ish)", r"\byong(in|ib|ayot)", r"\bportla",
    r"\b(tok|elektr)\w*\s+ur(di|ish|adi|yapti)",
    r"\bsim\w*\b.{0,25}\b(uzil|yer\w*\s+yot)", r"\buzil\w*\b.{0,25}\bsim",
    r"\bqula(b|di|gan|yapti|sh)", r"\byoril",
    r"\blyuk\w*\b.{0,25}\b(ochiq|qopqog\w*\s+yoq|ogirla)", r"\bochiq\s+lyuk", r"\bodam\s+tushib",
)]


def normallashtir(matn):
    """Kichik harf, kirill → lotin, o'/g' → o/g, tinish belgilari olib tashlanadi."""
    s = (matn or "").lower()
    s = "".join(_KIRILL.get(ch, ch) for ch in s)
    s = re.sub(r"[ʻʼ‘’`´']", "'", s).replace("o'", "o").replace("g'", "g").replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def ozaklar(matn):
    s = set()
    for w in normallashtir(matn).split():
        if w in _STOP or (len(w) < 3 and w != "tok"):
            continue
        s.add(SINONIM.get(w, SINONIM.get(w[:OZAK], w[:OZAK])))
    return s


def xavfli_matn(matn):
    n = normallashtir(matn)
    return any(x.search(n) for x in XAVF)


def _jaccard_mix(oa, ob):
    if not oa or not ob:
        return 0.0
    k = len(oa & ob)
    if not k:
        return 0.0
    jaccard = k / len(oa | ob)
    qamrov = k / min(len(oa), len(ob))   # qisqa matn uzunning ichida to'liq bo'lsa
    ketma = SequenceMatcher(None, " ".join(sorted(oa)), " ".join(sorted(ob))).ratio()
    return round(0.4 * jaccard + 0.35 * qamrov + 0.25 * ketma, 3)


def matn_oxshashlik(a, b):
    """0..1: so'z o'zaklari kesishmasi (Jaccard), qamrov va ketma-ketlik o'xshashligi aralashmasi."""
    return _jaccard_mix(ozaklar(a), ozaklar(b))


def masofa_m(lat1, lon1, lat2, lon2):
    """Ikki nuqta orasidagi masofa, metr (haversine)."""
    r = 6371000.0
    f1, f2 = math.radians(lat1), math.radians(lat2)
    df, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    h = math.sin(df / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _joy_bor(m):
    return getattr(m, "lat", None) is not None and getattr(m, "lon", None) is not None


def yaqin(k1, k2):
    return k1 == k2 or any({k1, k2} <= g for g in YAQIN)


def oila(k):
    """Masala oilasi (nomzodlarni tanlash uchun): yaqin masalalar bitta oila."""
    for i, g in enumerate(YAQIN):
        if k in g:
            return "+".join(sorted(g))
    return k


class _Belgi:
    """Murojaatning bir marta hisoblanadigan belgilari (guruhlashda har juftlik uchun qayta hisoblanmasin)."""

    __slots__ = ("oz", "xavf", "manzil")

    def __init__(self, m, matn_ol):
        matn = matn_ol(m)
        self.oz = ozaklar(matn)
        self.xavf = bool(getattr(m, "xavfli", False)) or xavfli_matn(matn)
        self.manzil = ozaklar(getattr(m, "manzil", "") or "")


def _belgi(m, matn_ol):
    b = getattr(m, "_dub_belgi", None)
    if b is None:
        b = _Belgi(m, matn_ol)
        try:
            m._dub_belgi = b
        except AttributeError:
            pass
    return b


def oxshashlik(a, b, matn_ol):
    """Ikki murojaat o'xshashligi 0..1 va sababi: (ball, izoh)."""
    if not yaqin(a.kategoriya, b.kategoriya):
        return 0.0, "masala boshqa"
    ka, kb = getattr(a, "kichik_masala", ""), getattr(b, "kichik_masala", "")
    if a.kategoriya == b.kategoriya and ka and kb and ka != kb:
        return 0.0, "kichik masala boshqa"
    ba, bb = _belgi(a, matn_ol), _belgi(b, matn_ol)
    if ba.xavf != bb.xavf:
        return 0.0, "biri xavfli"
    mt = _jaccard_mix(ba.oz, bb.oz)
    jarima = 0.0 if a.kategoriya == b.kategoriya else YAQIN_JARIMA
    if _joy_bor(a) and _joy_bor(b):
        d = masofa_m(a.lat, a.lon, b.lat, b.lon)
        if d > UZOQ_M:
            return 0.0, f"{round(d)} m uzoqda"
        joy = 1.0 if d <= BIR_JOY_M else 1 - (d - BIR_JOY_M) / (UZOQ_M - BIR_JOY_M)
        if mt < MATN_MIN:
            return round(0.3 * joy, 3), f"{round(d)} m yaqinda, lekin matni boshqa"
        ball = 0.45 * joy + 0.55 * mt + 0.1 - jarima
        izoh = f"bir joyda ({round(d)} m)" if d <= BIR_JOY_M else f"{round(d)} m yaqinda"
        return round(min(ball, 1.0), 3), izoh + (", masalasi yaqin" if jarima else "")
    bonus = 0.1 if ba.manzil and bb.manzil and len(ba.manzil & bb.manzil) / min(len(ba.manzil), len(bb.manzil)) >= 0.5 else 0.0
    ball = mt + 0.05 + bonus - jarima if mt else 0.0
    return round(min(ball, 1.0), 3), "matni o'xshash" + (", manzili bir xil" if bonus else "") + (", masalasi yaqin" if jarima else "")


def topish(yangi, nomzodlar, matn_ol, hozir=None, chegara=CHEGARA, kun=KUN, n=5):
    """Yangi murojaatga o'xshash ochiq murojaatlar: [(ball, izoh, murojaat), ...] — kamayish tartibida."""
    natija = []
    for m in nomzodlar:
        if m.pk == yangi.pk:
            continue
        if hozir is not None and getattr(m, "yaratilgan", None) and (hozir - m.yaratilgan).days > kun:
            continue
        ball, izoh = oxshashlik(yangi, m, matn_ol)
        if ball >= chegara:
            natija.append((ball, izoh, m))
    natija.sort(key=lambda x: (-x[0], x[2].yaratilgan))
    return natija[:n]


def yulduz_guruhlash(items, juft_ball, chegara=CHEGARA):
    """Har bir murojaat (eskisidan boshlab) asosiysiga eng o'xshash guruhga qo'shiladi; asosiysiga o'xshamasa — yangi
    guruh. `juft_ball(a, b)` — o'xshashlik. Zanjir effekti yo'q. Faqat 2+ a'zoli guruhlar qaytariladi."""
    guruhlar = []
    for m in sorted(items, key=lambda x: x.yaratilgan):
        eng, eng_b = None, chegara
        for g in guruhlar:
            b = juft_ball(g["asosiy"], m)
            if b >= eng_b:
                eng, eng_b = g, b
        if eng is None:
            guruhlar.append({"asosiy": m, "azolar": [m], "ball": 0.0})
        else:
            eng["azolar"].append(m)
            eng["ball"] = max(eng["ball"], round(eng_b, 2))
    natija = [g for g in guruhlar if len(g["azolar"]) > 1]
    natija.sort(key=lambda g: (-len(g["azolar"]), -g["ball"]))
    return natija


def klasterlash(murojaatlar, matn_ol, chegara=CHEGARA):
    """Murojaatlarni o'xshashlik bo'yicha guruhlaydi (asosiyga o'xshashlik — yulduz usuli).

    Qaytaradi: [{"asosiy": eng_eski, "azolar": [...], "ball": guruhdagi eng yuqori o'xshashlik}, ...]
    """
    return yulduz_guruhlash(list(murojaatlar), lambda a, b: oxshashlik(a, b, matn_ol)[0], chegara)
