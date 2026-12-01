"""«Mahalla yettiligi»: a'zolar, ularning vazifalari va murojaatlarni yo'naltirish qoidalari.

Bu fayl tizimdagi yagona ma'lumot manbai: murojaat formasi, avtomatik mas'ul
biriktirish, «Kimga murojaat qilaman?» sahifasi va KPI shu yerdan o'qiydi.
Qonunchilik o'zgarsa, faqat shu faylni yangilang.
"""
from datetime import date

# ---------------------------------------------------------------- A'zolar
ROLLAR = {
    "rais": {
        "nomi": "Mahalla raisi",
        "qisqa": "Yettilik ishini muvofiqlashtiradi va unga rahbarlik qiladi.",
        "tavsif": "Mahalladagi umumiy muammolar, ma'lumotnoma berish va qaysi xodimga borishni bilmagan fuqarolarni yo'naltirish. "
                  "A'zolar faoliyatini KPI asosida baholashda 20 foiz ball berish huquqiga ega.",
        "masalalar": ["Yo'l, ko'cha chirog'i, suv, gaz, chiqindi", "Ma'lumotnoma olish", "Qaysi xodimga borishni bilmasangiz",
                      "Bir nechta xodimga tegishli masalalar (birgalikdagi qaror)"],
        "vazifa_soni": None,
        "belgi": "rais",
    },
    "hokim": {
        "nomi": "Hokim yordamchisi",
        "qisqa": "Tadbirkorlik, bandlik va kambag'allikni qisqartirish.",
        "tavsif": "Aholini kredit va subsidiya orqali ishga va tadbirkorlikka jalb qiladi. Yettilik kotibi vazifasini bajaradi.",
        "masalalar": ["Ish topish", "Tadbirkorlik boshlash", "Kredit yoki subsidiya olish", "Kambag'allikdan chiqish",
                      "Yer va tomorqadan foydalanish"],
        "vazifa_soni": None,
        "belgi": "hokim",
    },
    "yoshlar": {
        "nomi": "Yoshlar yetakchisi",
        "qisqa": "Yoshlar bilan ishlaydi.",
        "tavsif": "Yoshlarning ta'limi, kasb-hunari, bandligi va bo'sh vaqtini mazmunli o'tkazishi; «Yoshlar daftari» bilan ishlaydi.",
        "masalalar": ["Yoshlarning o'qishi", "Kasb-hunar kurslari", "Yoshlarni ishga joylashtirish", "Sport va to'garaklar",
                      "«Yoshlar daftari»ga kiritish"],
        "vazifa_soni": None,
        "belgi": "yoshlar",
    },
    "xotin": {
        "nomi": "Xotin-qizlar faoli",
        "qisqa": "Ayollar muammolari va oilaviy munosabatlar.",
        "tavsif": "Ayollarni ishga va tadbirkorlikka jalb qilish, oilaviy nizolar va ajrimlarning oldini olish; «Ayollar daftari» bilan ishlaydi.",
        "masalalar": ["Ayollarning ishga joylashuvi", "Oilaviy nizolar, ajrimlar oldini olish", "Ayollar tadbirkorligi",
                      "«Ayollar daftari»ga kiritish"],
        "vazifa_soni": None,
        "belgi": "xotin",
    },
    "profil": {
        "nomi": "Profilaktika inspektori",
        "qisqa": "Jamoat tartibi, huquqbuzarlik va jinoyatlarning oldini olish.",
        "tavsif": "Huquq-tartibot masalalari bo'yicha rais o'rinbosari. Qo'shnilar o'rtasidagi nizolar, tartibbuzarlik, "
                  "voyaga yetmaganlar xulqi va oiladagi zo'ravonlik bilan shug'ullanadi.",
        "masalalar": ["Qo'shnilar bilan janjal", "Tartibbuzarlik, o'g'irlik, bezorilik", "Voyaga yetmaganlar xulqi",
                      "Oiladagi zo'ravonlik"],
        "vazifa_soni": 22,
        "belgi": "profil",
    },
    "soliq": {
        "nomi": "Soliq inspektori",
        "qisqa": "Soliqlar va tadbirkorlarni ro'yxatdan o'tkazish.",
        "tavsif": "Soliq yig'imi, tadbirkorlarni ro'yxatdan o'tkazish, yashirin iqtisodiyotni kamaytirish va mahalliy budjet daromadlarini oshirish.",
        "masalalar": ["Mol-mulk va yer solig'i", "Soliq qarzdorligi", "Tadbirkorni ro'yxatdan o'tkazish",
                      "O'zini o'zi band qilgan shaxs sifatida ro'yxatdan o'tish", "Soliq imtiyozlari"],
        "vazifa_soni": 13,
        "belgi": "soliq",
    },
    "ijtimoiy": {
        "nomi": "Ijtimoiy xodim",
        "qisqa": "Yolg'iz keksalar, nogironligi bor va boshqa muhtojlarga ijtimoiy xizmat.",
        "tavsif": "Ijtimoiy nafaqa va moddiy yordam, uyga xizmat ko'rsatish, «Temir daftar» bilan ishlaydi. "
                  "«Saxovat va ko'mak» jamg'armasidan yordam bo'yicha xulosa kiritadi.",
        "masalalar": ["Yolg'iz keksalar", "Nogironligi bor shaxslarga yordam", "Ijtimoiy nafaqa", "Moddiy yordam",
                      "Uyga xizmat ko'rsatish", "«Temir daftar»"],
        "vazifa_soni": 5,
        "belgi": "ijtimoiy",
    },
}
ROL_TARTIB = ["rais", "hokim", "yoshlar", "xotin", "profil", "soliq", "ijtimoiy"]

UMUMIY_VAZIFALAR_SONI = 9
STATISTIKA_MATN = "Yurtimizda 9 mingdan ortiq mahalla fuqarolar yig'ini va 60 ming nafardan ziyod «mahalla yettiligi» vakillari faoliyat olib bormoqda."

MANBALAR = [
    ("UzA — Mahalla yettiligiga yangi vazifalar tushuntirildi", "https://uza.uz/ar/posts/mahalla-yettiligiga-yangi-vazifalar-tushuntirildi_880891"),
    ("UzA — «Mahalla yettiligi»ning vazifalari aniq belgilandi", "https://uza.uz/ar/posts/mahalla-yettiligining-vazifalari-aniq-belgilandi_524528"),
    ("Kun.uz — Mahalla yettiligi tashkil etiladi (2023-yil sentabr)", "https://kun.uz/news/2023/09/26/mahalla-yettiligi-tashkil-etiladi-mahalla-raisi-vakolatlari-kengaytiriladi"),
    ("gov.uz — Mahalla tizimini yanada kuchaytirish", "https://gov.uz/oz/news/view/2916"),
    ("gov.uz — Mahallalar uyushmasi murojaati", "https://gov.uz/oz/bv/news/view/4998"),
]

# ---------------------------------------------------------------- Masalalar
# kalit: (nomi, mas'ul rol, birgalikdagi qaror?, maxfiy?, misol)
MASALALAR = {
    # Mahalla raisi — umumiy va infratuzilma
    "yol":        ("Yo'l va trotuar", "rais", False, False, "Asfaltda chuqurlar, trotuar buzilgan"),
    "yoritish":   ("Ko'cha chirog'i", "rais", False, False, "Ko'cha chiroqlari yonmayapti"),
    "suv":        ("Ichimlik suvi", "rais", False, False, "Suv kelmayapti, quvur yorilgan"),
    "gaz":        ("Gaz ta'minoti", "rais", False, False, "Gaz bosimi past"),
    "elektr":     ("Elektr ta'minoti", "rais", False, False, "Kuchlanish past, tez-tez o'chadi"),
    "kanal":      ("Kanalizatsiya", "rais", False, False, "Quduq toshib ketmoqda"),
    "chiqindi":   ("Chiqindi olib ketish", "rais", False, False, "Chiqindi olib ketilmagan"),
    "obod":       ("Obodonlashtirish", "rais", False, False, "Bolalar maydonchasi, daraxtlar"),
    "malumotnoma": ("Ma'lumotnoma olish", "rais", False, False, "Yashash joyidan ma'lumotnoma"),
    "uyjoy":      ("Uy-joy sharoiti", "rais", True, False, "Uy ta'mirga muhtoj"),
    "boshqa":     ("Qaysi xodimga borishni bilmayman", "rais", False, False, "Rais o'zi tegishli a'zoga yo'naltiradi"),
    # Hokim yordamchisi
    "bandlik":    ("Ish topish", "hokim", False, False, "Ish qidiryapman"),
    "tadbirkor":  ("Tadbirkorlik boshlash", "hokim", False, False, "Oilaviy biznes ochmoqchiman"),
    "kredit":     ("Kredit yoki subsidiya olish", "hokim", True, False, "Imtiyozli kredit, subsidiya"),
    "kambagal":   ("Kambag'allikdan chiqish", "hokim", True, False, "Oilamiz daromadi yetmaydi"),
    "tomorqa":    ("Yer va tomorqadan foydalanish", "hokim", False, False, "Tomorqada issiqxona, ekin"),
    # Yoshlar yetakchisi
    "talim":      ("O'qish va kasb-hunar kurslari", "yoshlar", False, False, "Kursga yozilish, grant"),
    "yoshlar_ish": ("Yoshlarni ishga joylashtirish", "yoshlar", False, False, "18–30 yoshli yoshlar uchun ish"),
    "sport":      ("Sport va to'garaklar", "yoshlar", False, False, "Bolalar uchun to'garak, sport"),
    "ydaftar":    ("«Yoshlar daftari»ga kiritish", "yoshlar", True, False, "Yoshlar daftari orqali yordam"),
    # Xotin-qizlar faoli
    "ayollar_ish": ("Ayollarning ishga joylashuvi", "xotin", False, False, "Ayollar uchun ish, kasanachilik"),
    "oilaviy":    ("Oilaviy nizolar, ajrimning oldini olish", "xotin", False, True, "Oilada kelishmovchilik"),
    "ayol_biznes": ("Ayollar tadbirkorligi", "xotin", False, False, "Uyda tikuvchilik, qandolatchilik"),
    "adaftar":    ("«Ayollar daftari»ga kiritish", "xotin", True, False, "Ayollar daftari orqali yordam"),
    # Profilaktika inspektori
    "nizo":       ("Qo'shnilar bilan janjal", "profil", False, False, "Qo'shni bilan kelishmovchilik"),
    "tartib":     ("Tartibbuzarlik, o'g'irlik, bezorilik", "profil", False, False, "Jamoat tartibi buzilishi"),
    "voyaga":     ("Voyaga yetmaganlar xulqi", "profil", False, True, "O'smirlar xulqi, maktabga bormaslik"),
    "zoravonlik": ("Oiladagi zo'ravonlik", "profil", False, True, "Maxfiy: faqat inspektor va rais ko'radi"),
    # Soliq inspektori
    "soliq":      ("Mol-mulk va yer solig'i, qarzdorlik", "soliq", False, False, "Soliq hisobi, qarzdorlik"),
    "soliq_royxat": ("Tadbirkor yoki o'zini o'zi band qilgan sifatida ro'yxatdan o'tish", "soliq", False, False, "Ro'yxatdan o'tish tartibi"),
    "soliq_imtiyoz": ("Soliq imtiyozlari", "soliq", False, False, "Imtiyozga huquqim bormi"),
    # Ijtimoiy xodim
    "keksalar":   ("Yolg'iz keksalar, uyga xizmat ko'rsatish", "ijtimoiy", False, False, "Yolg'iz qariyaga parvarish"),
    "nogironlik": ("Nogironligi bor shaxslarga yordam", "ijtimoiy", False, False, "Aravacha, reabilitatsiya"),
    "nafaqa":     ("Ijtimoiy nafaqa", "ijtimoiy", False, False, "Nafaqa tayinlash"),
    "moddiy":     ("Moddiy yordam", "ijtimoiy", True, False, "Bir martalik moddiy yordam"),
    "tdaftar":    ("«Temir daftar»ga kiritish", "ijtimoiy", True, False, "Temir daftar orqali yordam"),
    "tibbiy":     ("Tibbiy yordam", "ijtimoiy", False, False, "Davolanish uchun yo'llanma"),
}

INFRA = {"yol", "suv", "elektr", "gaz", "kanal", "yoritish", "chiqindi", "obod"}
MAXFIY = {k for k, v in MASALALAR.items() if v[3]}
BIRGALIKDA = {k for k, v in MASALALAR.items() if v[2]}
MAXFIY_KORADI = {"rais", "profil"}  # maxfiy murojaatlarni ko'radigan lavozimlar (+ ma'mur)

KATEGORIYA_CHOICES = [(k, v[0]) for k, v in MASALALAR.items()]


def rol_masalalari(rol):
    return [(k, v[0], v[2], v[3], v[4]) for k, v in MASALALAR.items() if v[1] == rol]


def guruhlangan():
    """Murojaat formasi uchun: [(rol_kaliti, rol_ma'lumoti, [(kalit, nomi, birgalikda, maxfiy, misol), ...]), ...]"""
    return [(r, ROLLAR[r], rol_masalalari(r)) for r in ROL_TARTIB]


def _yosh(user):
    d = getattr(user, "tugilgan_sana", None)
    if not d:
        return None
    from django.utils import timezone
    b = timezone.localdate()
    return b.year - d.year - ((b.month, b.day) < (d.month, d.day))


def masul_lavozim(kategoriya, muallif=None):
    """Masala va murojaatchiga qarab mas'ul lavozimni aniqlaydi.

    Qaytaradi: (lavozim, sabab).
    """
    if kategoriya not in MASALALAR:
        return "rais", "Masala aniqlanmadi, rais tegishli a'zoga yo'naltiradi"
    nomi, rol, birgalikda, _, _ = MASALALAR[kategoriya]
    sabab = f"«{nomi}» masalasi {ROLLAR[rol]['nomi'].lower()} vakolatiga kiradi"
    # Murojaatchiga qarab aniqlashtirish (jadvaldagi qoidalar)
    if muallif is not None and kategoriya in ("bandlik", "tadbirkor"):
        yosh = _yosh(muallif)
        if muallif.jins == "a":
            return "xotin", ("Ayollarning ishga joylashuvi" if kategoriya == "bandlik" else "Ayollar tadbirkorligi") + " xotin-qizlar faoli vakolatiga kiradi"
        if kategoriya == "bandlik" and yosh is not None and yosh <= 30:
            return "yoshlar", "Yoshlarni (30 yoshgacha) ishga joylashtirish yoshlar yetakchisi vakolatiga kiradi"
    if birgalikda:
        sabab += "; yakuniy qaror yettilikning birgalikdagi majlisida qabul qilinadi"
    return rol, sabab


def masul_tanla(kategoriya, muallif, mahalla):
    """Mahalladagi tegishli xodimni qaytaradi: (user|None, lavozim, sabab). Xodim bo'lmasa — raisga."""
    from accounts.models import User

    lav, sabab = masul_lavozim(kategoriya, muallif)
    xodimlar = User.objects.filter(rol=User.Rol.XODIM, mahalla=mahalla, is_active=True)
    u = xodimlar.filter(lavozim=lav).order_by("pk").first()
    if u is None and lav != "rais":
        u = xodimlar.filter(lavozim="rais").order_by("pk").first()
        if u:
            sabab += f". Mahallada {ROLLAR[lav]['nomi'].lower()} tayinlanmagani uchun raisga biriktirildi"
            lav = "rais"
    return u, lav, sabab


# ---------------------------------------------------------------- Yuqori organlar
YUQORI_ORGANLAR = [
    ("", "Yuborilmagan"),
    ("hokimlik", "Tuman (shahar) hokimligi"),
    ("xalq", "Xalq qabulxonasi"),
    ("virtual", "Prezident Virtual qabulxonasi"),
    ("xalq_naz", "«Xalq nazorati» platformasi"),
    ("yol_qom", "Avtomobil yo'llari qo'mitasi"),
    ("suv_korx", "Suv ta'minoti korxonasi"),
    ("elektr_t", "Hududiy elektr tarmoqlari"),
    ("gaz_korx", "Hududgaztaminot"),
    ("inson", "«Inson» ijtimoiy xizmatlar markazi"),
    ("tashkilot", "Boshqa mas'ul tashkilot"),
]
TASHQI_KOD = {k for k, _ in YUQORI_ORGANLAR if k}

# Mahalla o'zi hal qila olmaydigan infratuzilma muammosi qayerga yuboriladi (yo'riqnoma)
TASHQI_YORIQNOMA = {
    "yol": [("hokimlik", "Mahalla ichidagi ko'cha (ichki yo'l) — tuman hokimligi"),
            ("yol_qom", "Umumiy foydalanishdagi yo'l (xalqaro, davlat, mahalliy) — Avtomobil yo'llari qo'mitasi (O'RQ-1162, 10-modda)"),
            ("xalq_naz", "«Xalq nazorati» → «Mening yo'lim» bo'limi: rasm va geolokatsiya bilan, 10 kungacha ko'riladi")],
    "yoritish": [("hokimlik", "Ko'cha yoritishi — tuman hokimligi (obodonlashtirish bo'limi)"),
                 ("xalq_naz", "«Xalq nazorati» platformasi")],
    "suv": [("suv_korx", "Ichimlik suvi tarmog'i — hududiy suv ta'minoti korxonasi"),
            ("xalq_naz", "«Xalq nazorati» platformasi (suv ta'minoti bo'limi)")],
    "kanal": [("suv_korx", "Kanalizatsiya tarmog'i — suv ta'minoti korxonasi"),
              ("xalq_naz", "«Xalq nazorati» platformasi")],
    "elektr": [("elektr_t", "Elektr ta'minoti — hududiy elektr tarmoqlari korxonasi"),
               ("xalq_naz", "«Xalq nazorati» platformasi")],
    "gaz": [("gaz_korx", "Gaz ta'minoti — Hududgaztaminot (gaz hidi bo'lsa avval 104 avariya xizmati)"),
            ("xalq_naz", "«Xalq nazorati» platformasi")],
    "chiqindi": [("hokimlik", "Chiqindi olib ketish — tuman hokimligi va sanitar tozalash korxonasi"),
                 ("xalq_naz", "«Xalq nazorati» platformasi")],
    "obod": [("hokimlik", "Obodonlashtirish — tuman hokimligi")],
    "tdaftar": [("inson", "«Temir daftar»ga ariza — tuman «Inson» ijtimoiy xizmatlar markazi")],
    "moddiy": [("inson", "Moddiy yordam — «Inson» ijtimoiy xizmatlar markazi")],
    "kambagal": [("inson", "Kambag'allikdan chiqarish — «Inson» markazi va bandlik organlari")],
}

# ---------------------------------------------------------------- Murojaat muddatlari
# «Jismoniy va yuridik shaxslarning murojaatlari to'g'risida»gi Qonun: ariza va shikoyat — 15 kun,
# taklif — 1 oygacha; qo'shimcha o'rganish kerak bo'lsa yana 1 oygacha uzaytiriladi (murojaatchiga xabar beriladi).
MUROJAAT_TURLARI = [("ariza", "Ariza"), ("shikoyat", "Shikoyat"), ("taklif", "Taklif")]
MUDDAT_KUN = {"ariza": 15, "shikoyat": 15, "taklif": 30}
UZAYTIRISH_MAX_KUN = 30
OGOHLANTIRISH_KUN = 2         # muddatdan necha kun oldin mas'ulga eslatiladi
ESKALATSIYA_ISH_KUNI = 3      # muddat o'tgach necha ish kunidan keyin hokimlik nazoratiga o'tadi (PF-51 mantig'i)
QAYTA_KORISH_ISH_KUNI = 3     # fuqaro «hal bo'lmadi» desa — qayta ko'rish muddati (PF-51)
FUQARO_BAHO_KUN = 30          # hal qilingandan keyin fuqaro necha kun ichida baho bera oladi


_KALENDAR_KESH = "ish_kalendari_v1"


def kalendar():
    """(dam olish kunlari, ish kuni qilingan dam kunlari) — keshda saqlanadi, kalendar o'zgarsa tozalanadi."""
    from django.core.cache import cache

    k = cache.get(_KALENDAR_KESH)
    if k is None:
        from core.models import IshKalendari

        dam, ish = set(), set()
        for sana, tur in IshKalendari.objects.values_list("sana", "tur"):
            (dam if tur == "dam" else ish).add(sana)
        k = (frozenset(dam), frozenset(ish))
        cache.set(_KALENDAR_KESH, k, 3600)
    return k


def kalendar_keshini_tozala(*args, **kwargs):
    from django.core.cache import cache

    cache.delete(_KALENDAR_KESH)


def ish_kunimi(sana):
    dam, ish = kalendar()
    if sana in ish:
        return True
    return sana.weekday() < 5 and sana not in dam


def ish_kuni_qosh(sana, n):
    """Sanaga n ish kunini qo'shadi: shanba-yakshanba, rasmiy bayramlar va ko'chirilgan dam olish kunlari
    hisoblanmaydi, ish kuni qilingan shanbalar hisoblanadi (core.IshKalendari)."""
    from datetime import timedelta

    d = sana
    while n > 0:
        d += timedelta(days=1)
        if ish_kunimi(d):
            n -= 1
    return d


def keyingi_ish_kuni(sana):
    """Sana ish kuni bo'lmasa — keyingi ish kunini qaytaradi."""
    from datetime import timedelta

    while not ish_kunimi(sana):
        sana += timedelta(days=1)
    return sana


# ---------------------------------------------------------------- Daftar muddatlari
# «Temir daftar» (VMQ 313, 2024): yettilik 5 kunda, shoshilinch holatda (yong'in, og'ir kasallik) 1 kunda ko'radi.
# «Ayollar daftari» (Nizom 145, 2022): 9 ish kunigacha; 30 yoshdan katta ayollar, yoshroqlar — «Yoshlar daftari».
TEMIR_KUN, TEMIR_SHOSHILINCH_KUN = 5, 1
AYOLLAR_ISH_KUNI = 9
YOSHLAR_MAX_YOSH = 30

# ---------------------------------------------------------------- KPI
KPI_RAIS_MAX = 20     # rais beradigan ball (20%)
KPI_TIZIM_MAX = 80    # tizim ko'rsatkichlari (namunaviy formula)
KPI_NORMA_KUN = 15    # murojaatni hal qilishning maqsadli muddati


def kpi_tizim_ball(jami, hal, ortacha_kun, muddati_otgan):
    """Namunaviy formula (rasmiy metodika emas, sozlanadi):
    80 ball = 50 × hal qilinganlar ulushi + 20 × tezlik + 10 × muddat intizomi.
    """
    if not jami:
        return None
    ulush = hal / jami
    tezlik = 1.0 if ortacha_kun is None else max(0.0, 1 - ortacha_kun / (2 * KPI_NORMA_KUN))
    intizom = max(0.0, 1 - muddati_otgan / jami)  # muddatida hal qilinmaganlar (qonuniy nazorat muddati bo'yicha)
    return round(50 * ulush + 20 * tezlik + 10 * intizom, 1)


# ---------------------------------------------------------------- Qidiruv uchun kalit so'zlar
# Fuqarolar kundalik nutqda ishlatadigan so'zlar (lotin va ruscha-o'zbekcha aralash).
KALIT_SOZLAR = {
    "yol": "yo'l yol asfalt chuqur trotuar ko'cha yo'lak",
    "yoritish": "chiroq fonar yoritish qorong'i lampa ko'cha chirog'i",
    "suv": "suv vodoprovod kran quvur ichimlik suvi yo'q",
    "gaz": "gaz bosim isitish pech qozon",
    "elektr": "svet tok elektr kuchlanish transformator sim o'chdi",
    "kanal": "kanalizatsiya kanaliz quduq oqova hojatxona",
    "chiqindi": "musor chiqindi axlat konteyner",
    "obod": "daraxt bog' maydoncha arg'imchoq skameyka obodonlashtirish",
    "malumotnoma": "ma'lumotnoma spravka hujjat propiska",
    "uyjoy": "uy tom ta'mir remont uy-joy kvartira",
    "boshqa": "bilmayman maslahat boshqa",
    "bandlik": "ish ishsiz ish joyi vakansiya ishga kirish",
    "tadbirkor": "biznes tadbirkorlik do'kon ustaxona firma ochish",
    "kredit": "kredit qarz subsidiya bank grant pul",
    "kambagal": "kambag'al daromad yetmaydi qashshoq",
    "tomorqa": "tomorqa yer issiqxona ekin dehqon",
    "talim": "o'qish kurs kasb-hunar kontrakt universitet maktab ta'lim",
    "yoshlar_ish": "yoshlar ish talaba",
    "sport": "sport to'garak futbol seksiya",
    "ydaftar": "yoshlar daftari",
    "ayollar_ish": "ayol ish kasanachilik uyda ishlash",
    "oilaviy": "oila er-xotin ajrim janjal oilada",
    "ayol_biznes": "ayol biznes tikuvchilik qandolat",
    "adaftar": "ayollar daftari",
    "nizo": "qo'shni janjal shovqin chegara nizo",
    "tartib": "o'g'irlik bezori tartibbuzarlik mast urish politsiya",
    "voyaga": "o'smir bola maktabga bormaydi voyaga yetmagan",
    "zoravonlik": "zo'ravonlik kaltak urmoqda xavf",
    "soliq": "soliq nalog mulk solig'i yer solig'i qarzdorlik",
    "soliq_royxat": "o'zini o'zi band yakka tartibdagi tadbirkor ro'yxatdan o'tish",
    "soliq_imtiyoz": "soliq imtiyoz l'gota",
    "keksalar": "keksa qariya pensioner yolg'iz parvarish",
    "nogironlik": "nogiron nogironlik aravacha invalid",
    "nafaqa": "nafaqa posobiya pensiya bolalar puli",
    "moddiy": "moddiy yordam pul ko'mir kiyim oziq-ovqat",
    "tdaftar": "temir daftar kam ta'minlangan",
    "tibbiy": "kasal davolanish operatsiya dori shifoxona",
}


# ---------------------------------------------------------------- Matn bo'yicha masala qidirish (bot va server uchun)
import re as _re

_QIDIRUV_STOP = {"yoq", "kerak", "bor", "emas", "juda", "menga", "bizga", "uchun", "bilan", "va", "ham",
                 "qilish", "qanday", "nima", "iltimos", "salom", "assalomu", "alaykum"}


def _norm(s):
    s = (s or "").lower()
    s = _re.sub(r"[ʻʼ‘’`´]", "'", s).replace("o'", "o").replace("g'", "g")
    return " " + _re.sub(r"[^a-zа-яё0-9 ]", " ", s)


def qidir(matn, n=5):
    """Fuqaro yozgan oddiy matn bo'yicha eng mos masalalar kalitlarini qaytaradi."""
    sozlar = [w for w in _norm(matn).split() if len(w) >= 2 and w not in _QIDIRUV_STOP]
    if not sozlar:
        return []
    natija = []
    for k, v in MASALALAR.items():
        t = _norm(f"{v[0]} {v[4]} {KALIT_SOZLAR.get(k, '')} {ROLLAR[v[1]]['nomi']}")
        ball = sum(2 if " " + w in t else 1 if w in t else 0 for w in sozlar)
        if ball:
            natija.append((ball, k))
    natija.sort(key=lambda x: -x[0])
    return [k for _, k in natija[:n]]


def qonuniy_muddat(boshi, turi):
    """Murojaatlar to'g'risidagi Qonun 28-modda: ariza/shikoyat — 15, taklif — 30 kalendar kun.
    Oxirgi kun dam olish kuniga to'g'ri kelsa surilishi — MUDDAT_SURILSIN sozlamasi (sukut: surilmaydi)."""
    from datetime import timedelta

    from django.conf import settings

    d = boshi + timedelta(days=MUDDAT_KUN.get(turi, 15))
    return keyingi_ish_kuni(d) if getattr(settings, "MUDDAT_SURILSIN", False) else d


# Kichik masalalar: bir joydagi turli muammolarni ajratadi (chuqur ≠ svetofor) — dublikat aniqligi uchun eng
# samarali belgi. Fuqaro tanlashi ixtiyoriy; tanlanmasa matn bo'yicha solishtiriladi.
KICHIK_MASALALAR = {
    "yol": [("chuqur", "Chuqur, yo'l buzilgan"), ("trotuar", "Trotuar, piyoda yo'lagi"),
            ("belgi", "Svetofor, yo'l belgisi, chiziq"), ("ariq", "Ariq, suv chiqib ketishi")],
    "suv": [("yoq", "Suv yo'q yoki bosim past"), ("quvur", "Quvur yorilgan, suv oqyapti"),
            ("sifat", "Suv sifati yomon"), ("hisob", "Hisoblagich, to'lov")],
    "elektr": [("yoq", "Tok yo'q"), ("kuchlanish", "Kuchlanish past yoki sakraydi"),
               ("sim", "Sim uzilgan, ustun shikastlangan"), ("hisob", "Hisoblagich, to'lov")],
    "gaz": [("bosim", "Gaz yo'q yoki bosim past"), ("hid", "Gaz hidi, sizish"), ("hisob", "Hisoblagich, to'lov")],
    "kanal": [("toshgan", "Kanalizatsiya toshgan, tiqilgan"), ("lyuk", "Lyuk ochiq yoki shikastlangan")],
    "yoritish": [("yonmaydi", "Chiroq yonmaydi"), ("ustun", "Ustun qulagan yoki shikastlangan")],
    "chiqindi": [("olib_ketilmaydi", "Chiqindi olib ketilmayapti"), ("konteyner", "Konteyner yo'q yoki singan"),
                 ("axlatxona", "Noqonuniy axlatxona")],
    "obod": [("daraxt", "Daraxt, ko'kalamzorlashtirish"), ("maydoncha", "Bolalar yoki sport maydonchasi"),
             ("ariq", "Ariq, zovur tozalanmagan")],
}
KICHIK_MASALA_CHOICES = [(f"{k}:{v}", n) for k, lst in KICHIK_MASALALAR.items() for v, n in lst]


# Fuqaro profilining qaysi bloklarini kim ko'radi («Shaxsga doir ma'lumotlar to'g'risida»gi Qonun 12-modda:
# xodim ma'lumotdan faqat xizmat vazifasi doirasida foydalanadi). Bu — boshlang'ich taklif: mahalla raisi va
# hokimlik bilan kelishib, shu yerda o'zgartiring. Ma'mur va rais hammasini ko'radi.
PROFIL_BLOKLARI = {
    "daftar": "Davlat daftarlari",
    "kredit": "Kredit arizalari",
    "hujjat": "Hujjatlar",
}
PROFIL_RUXSAT = {
    "rais": {"daftar", "kredit", "hujjat"},
    "hokim": {"daftar", "kredit", "hujjat"},
    "yoshlar": {"daftar", "kredit", "hujjat"},
    "xotin": {"daftar", "kredit", "hujjat"},
    "ijtimoiy": {"daftar", "hujjat"},
    "profil": {"daftar", "hujjat"},
    "soliq": {"kredit"},
}


def profil_ruxsat(user):
    """Foydalanuvchi fuqaro profilining qaysi bloklarini ko'radi: {"daftar": True, ...}."""
    if user.is_superuser or getattr(user, "is_admin", False):
        bor = set(PROFIL_BLOKLARI)
    else:
        bor = PROFIL_RUXSAT.get(getattr(user, "lavozim", ""), set())
    return {k: k in bor for k in PROFIL_BLOKLARI}
