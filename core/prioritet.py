"""Murojaat ustuvorlik bali (0–100).

Modul Django'ga bog'liq emas. Ball to'rt qismdan iborat:
- muammo turi — 30 ball (matnda «gaz hidi», «ochiq lyuk», «sim uzilgan» kabi xavf belgisi bo'lsa — 30);
- takrorlanish — 25 ball (birlashtirilgan dublikatlar soni; 5 ta dublikatda maksimum);
- ta'sir doirasi — 20 ball (taxminiy oilalar soni; 50 va undan ko'pda maksimum);
- kutish muddati — 25 ball (15 kunga yaqinlashgan sari oshadi).

Darajalar: Favqulodda (80+), Yuqori (60+), O'rta (35+), Past.
Matnda hayot yoki sog'liqqa xavf belgisi bo'lsa, ball kamida XAVF_MIN_BALL (80) bo'ladi — aks holda yangi
kelgan, hali takrorlanmagan gaz sizishi ham 50 balldan oshmay, «O'rta» bo'lib qolardi.
Og'irliklar va chegaralar ekspert baholash asosida belgilangan va sozlanadi.
"""
import math

from .dublikat import normallashtir

TUR_MAX, TAKROR_MAX, TASIR_MAX, KUTISH_MAX = 30, 25, 20, 25
TAKROR_TOLIQ = 5        # nechta dublikatda takrorlanish bali to'ladi
TASIR_TOLIQ = 50        # nechta oilada ta'sir bali to'ladi
KUTISH_NORMA = 15       # kun
XAVF_MIN_BALL = 80      # xavf belgisi bo'lsa — kamida «Favqulodda»

DARAJALAR = [(80, "favqulodda", "Favqulodda"), (60, "yuqori", "Yuqori"), (35, "orta", "O'rta"), (0, "past", "Past")]

# Masala turining asosiy og'irligi (0..30)
TUR_BALL = {
    "zoravonlik": 30, "gaz": 24, "elektr": 21, "kanal": 20, "suv": 20, "tartib": 18, "tibbiy": 18,
    "voyaga": 16, "keksalar": 16, "nogironlik": 16, "yol": 14, "yoritish": 14, "uyjoy": 14, "moddiy": 14,
    "kambagal": 14, "chiqindi": 12, "tdaftar": 12, "nafaqa": 12, "nizo": 12, "oilaviy": 12, "obod": 8,
    "bandlik": 10, "ayollar_ish": 10, "yoshlar_ish": 10, "kredit": 9, "tadbirkor": 8, "ayol_biznes": 8,
    "ydaftar": 9, "adaftar": 9, "tomorqa": 7, "talim": 8, "soliq": 6, "soliq_royxat": 5, "soliq_imtiyoz": 5,
    "sport": 4, "malumotnoma": 5, "boshqa": 8,
}
STANDART_TUR = 8

# Hayot yoki sog'liqqa xavf belgilari (normallashtirilgan ko'rinishda qidiriladi)
XAVF_SOZLARI = [
    "gaz hidi", "gaz chiqyapti", "gaz sizib", "gaz sizyapti", "ochiq lyuk", "lyuk ochiq", "qopqogi yoq", "qopqoq yoq",
    "sim uzilgan", "sim uzilib", "sim osilib", "tok urdi", "tok urib", "yongin", "yonib ketdi", "portlash",
    "suv bosdi", "suv bosgan", "qulab", "qulash", "bola tushib", "elektr urdi", "zaharlan", "hid sezil",
]


def xavf_bormi(matn):
    s = " " + normallashtir(matn) + " "
    return next((x for x in XAVF_SOZLARI if x in s), None)


def daraja(ball):
    for chegara, kalit, nomi in DARAJALAR:
        if ball >= chegara:
            return kalit, nomi
    return "past", "Past"


def hisobla(kategoriya, matn="", dublikat_soni=0, oilalar=1, kutish_kun=0, ochiq=True, shoshilinch=False):
    """Ustuvorlik bali va uning qismlari.

    Qaytaradi: {"ball": int, "daraja": kalit, "daraja_nomi": str, "qismlar": {...}, "xavf": so'z|None}
    """
    tur = TUR_BALL.get(kategoriya, STANDART_TUR)
    xavf = xavf_bormi(matn)
    if xavf:
        tur = TUR_MAX
    elif shoshilinch:
        tur = max(tur, 22)
    takror = TAKROR_MAX * min(1.0, max(0, dublikat_soni) / TAKROR_TOLIQ)
    oila = max(1, oilalar or 1)
    tasir = TASIR_MAX * min(1.0, math.log10(oila + 1) / math.log10(TASIR_TOLIQ + 1))
    kutish = KUTISH_MAX * min(1.0, max(0, kutish_kun) / KUTISH_NORMA) if ochiq else 0.0
    qismlar = {"tur": round(tur, 1), "takrorlanish": round(takror, 1), "tasir": round(tasir, 1), "kutish": round(kutish, 1)}
    ball = int(round(min(100.0, sum(qismlar.values()))))
    if xavf and ochiq:
        ball = max(ball, XAVF_MIN_BALL)
    k, nomi = daraja(ball)
    return {"ball": ball, "daraja": k, "daraja_nomi": nomi, "qismlar": qismlar, "xavf": xavf}
