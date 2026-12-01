"""Namunaviy ma'lumotlar: python manage.py namuna [--tozala]

Mahallalar, «Mahalla yettiligi» xodimlari, fuqarolar, murojaatlar va
namunaviy kredit dasturlari yaratiladi. Kredit shartlari NAMUNA — haqiqiy
shartlarni admin panel orqali kiriting.
"""
import io
import random
from datetime import timedelta
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import DaftarTavsiya, User
from core import yettilik as yt
from core.models import InfraHolat, KpiBaho, Kocha, Mahalla
from kredit.models import ArizaHarakat, KreditAriza, KreditDastur
from murojaat.models import Harakat, Murojaat
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from hujjat.models import Hujjat

PAROL = "Mahalla2026!"
MAHALLALAR = ["Bodomzor", "Minor", "Navoiy", "Oqtepa", "Chinor", "Do'stlik", "Ko'kcha", "Yangiobod"]
FAM = ["Karimov", "Yusupov", "Rahimov", "Abdullayev", "Ergashev", "Islomov", "Qodirov", "Saidov", "Nazarov", "Toshmatov", "Xolmatov", "Mirzayev", "Umarov", "Sobirov"]
ERKAK = ["Anvar", "Bahodir", "Sardor", "Otabek", "Jasur", "Dilshod", "Rustam", "Shuhrat", "Ulug'bek", "Farrux"]
AYOL = ["Dilnoza", "Malika", "Gulnora", "Nodira", "Zarina", "Shahlo", "Feruza", "Madina"]
OTA = ["Akmal", "Rasul", "Hamid", "Karim", "Erkin", "Olim", "Sharof", "Bahrom"]
QOSHIMCHA_KOCHA = ["Bog'ishamol ko'chasi", "Mustaqillik ko'chasi", "Yoshlik ko'chasi", "Navro'z ko'chasi",
                   "Istiqlol ko'chasi", "Gulzor ko'chasi", "Bunyodkor ko'chasi", "Mehr ko'chasi", "Olmazor tor ko'chasi"]
# Xizmatlar bo'yicha xonadonlar qamrovi oralig'i (namuna; kanalizatsiya qamrovi odatda past)
QAMROV = {"suv": (0.7, 1.0), "kanal": (0.0, 0.65), "gaz": (0.8, 1.0), "elektr": (0.97, 1.0),
          "yoritish": (0.4, 1.0), "yol": (0.5, 1.0), "chiqindi": (0.75, 1.0)}
KOCHA = ["Bodomzor yo'li", "Minor ko'chasi", "Navoiy ko'chasi", "Oqtepa tor ko'chasi", "Chinor ko'chasi", "Do'stlik ko'chasi", "Ko'kcha darvoza", "Yangiobod ko'chasi"]
SARLAVHA = {
    "yol": ["Asfaltda chuqur o'pqonlar paydo bo'lgan", "Trotuar plitalari ko'chib ketgan", "Piyodalar o'tish joyi chizig'i o'chib ketgan"],
    "suv": ["Ichimlik suvi kunlab kelmayapti", "Suv quvuri yorilib, ko'chaga oqmoqda", "Suv bosimi juda past"],
    "elektr": ["Kechqurun kuchlanish pasayib ketmoqda", "Transformator tez-tez o'chmoqda", "Elektr simi past osilib turibdi"],
    "gaz": ["Gaz bosimi past, isitish ishlamayapti", "Gaz quvurida hid sezilmoqda"],
    "kanal": ["Kanalizatsiya qudug'i toshib ketmoqda", "Quduq qopqog'i yo'q, xavfli"],
    "yoritish": ["Ko'cha chiroqlari yonmayapti", "Bolalar maydonchasi yoritilmagan"],
    "chiqindi": ["Chiqindi uch kundan beri olib ketilmagan", "Konteyner maydonchasi to'lib ketgan"],
    "obod": ["Bolalar maydonchasidagi arg'imchoq singan", "Daraxtlar sug'orilmay qurib qolmoqda"],
    "malumotnoma": ["Yashash joyidan ma'lumotnoma kerak", "Oila tarkibi haqida ma'lumotnoma olmoqchiman"],
    "uyjoy": ["Uyimiz tomi oqmoqda, ta'mirlashga yordam kerak", "Uy-joy sharoitimiz og'ir"],
    "boshqa": ["Qayerga murojaat qilishni bilmayman", "Maslahat kerak"],
    "bandlik": ["Ish topishda yordam so'rayman", "Doimiy ish qidiryapman"],
    "tadbirkor": ["Oilaviy do'kon ochmoqchiman", "Kichik ustaxona ochishga maslahat kerak"],
    "kredit": ["Imtiyozli kredit olishda yordam so'rayman", "Subsidiya olish tartibini bilmoqchiman"],
    "kambagal": ["Oilamiz daromadi yetmayapti, yordam kerak"],
    "tomorqa": ["Tomorqada issiqxona qurmoqchiman", "Tomorqaga suv chiqarishda yordam kerak"],
    "talim": ["Farzandimni kasb-hunar kursiga yozdirmoqchiman", "Kontrakt to'lovida yordam kerak"],
    "yoshlar_ish": ["O'g'limga ish topishda yordam kerak"],
    "sport": ["Mahallada futbol to'garagi ochilsa", "Qizim uchun sport seksiyasi kerak"],
    "ydaftar": ["«Yoshlar daftari»ga kiritishni so'rayman"],
    "ayollar_ish": ["Uyda ishlash imkoniyati kerak", "Kasanachilik uchun tikuv mashinasi kerak"],
    "oilaviy": ["Oilamizda kelishmovchilik bor, maslahat kerak"],
    "ayol_biznes": ["Qandolatchilik bilan shug'ullanmoqchiman"],
    "adaftar": ["«Ayollar daftari»ga kiritishni so'rayman"],
    "nizo": ["Qo'shni bilan yer chegarasi bo'yicha kelishmovchilik", "Qo'shnilar kechasi shovqin qilmoqda"],
    "tartib": ["Ko'chada kechqurun bezorilik qilinmoqda", "Hovlidan velosiped o'g'irlandi"],
    "voyaga": ["O'smirlar kechasi ko'chada to'planib yurishmoqda"],
    "zoravonlik": ["Oiladagi zo'ravonlik haqida maxfiy murojaat"],
    "soliq": ["Mol-mulk solig'i noto'g'ri hisoblangan", "Yer solig'i bo'yicha qarzdorlikni aniqlamoqchiman"],
    "soliq_royxat": ["O'zini o'zi band qilgan sifatida ro'yxatdan o'tmoqchiman"],
    "soliq_imtiyoz": ["Nogironligim bor, soliq imtiyoziga huquqim bormi"],
    "keksalar": ["Yolg'iz yashovchi buvimizga parvarish kerak", "Qo'shnimiz yolg'iz qariya, yordam kerak"],
    "nogironlik": ["Nogironligi bor farzandim uchun aravacha kerak"],
    "nafaqa": ["Ijtimoiy nafaqa tayinlashni so'rayman"],
    "moddiy": ["Qishki kiyim va ko'mir uchun moddiy yordam so'rayman"],
    "tdaftar": ["Oilamizni «Temir daftar»ga kiritishni so'rayman"],
    "tibbiy": ["Operatsiya uchun yo'llanma olishda yordam kerak"],
}
MATN_MAXFIY = "Bu masala bo'yicha maxfiy murojaat qilyapman. Iltimos, men bilan alohida bog'laning."
DASTURLAR = [
    dict(nomi="Oilaviy tadbirkorlik (namuna)", bank="Namunaviy tijorat banki", maqsad="tadbirkorlik",
         tavsif="Oilaviy biznesni boshlash uchun: kichik do'kon, xizmat ko'rsatish, ishlab chiqarish. «Temir daftar» va kam ta'minlangan oilalar uchun mahalla yettiligi tavsiyasi asosida.",
         min_summa=5_000_000, max_summa=100_000_000, foiz=Decimal("14"), muddat_oy=36, imtiyozli_oy=6,
         taminot="Uchinchi shaxs kafilligi yoki sug'urta polisi", uchun_temir_daftar=True, uchun_kam_taminlangan=True),
    dict(nomi="Kasanachilik va hunarmandchilik (namuna)", bank="Hunarmandchilikni qo'llab-quvvatlash jamg'armasi (namuna)", maqsad="kasanachilik",
         tavsif="Uyda ishlash uchun asbob-uskuna va xomashyo: tikuvchilik, to'quvchilik, kulolchilik, qandolatchilik.",
         min_summa=2_000_000, max_summa=33_000_000, foiz=Decimal("12"), muddat_oy=36, imtiyozli_oy=6,
         taminot="Sug'urta polisi", uchun_temir_daftar=True, uchun_ayollar_daftari=True, uchun_kam_taminlangan=True),
    dict(nomi="Yoshlar startapi (namuna)", bank="Namunaviy tijorat banki", maqsad="tadbirkorlik",
         tavsif="«Yoshlar daftari»dagi 18–30 yoshli yigit-qizlarning biznes g'oyalarini moliyalashtirish.",
         min_summa=5_000_000, max_summa=50_000_000, foiz=Decimal("13"), muddat_oy=48, imtiyozli_oy=12,
         taminot="Kafillik yoki sug'urta", uchun_yoshlar_daftari=True),
    dict(nomi="Issiqxona va tomorqa (namuna)", bank="Namunaviy agrobank", maqsad="qishloq",
         tavsif="Tomorqada issiqxona qurish, ko'chat va urug' xarid qilish, tomchilatib sug'orish tizimi.",
         min_summa=3_000_000, max_summa=40_000_000, foiz=Decimal("14"), muddat_oy=36, imtiyozli_oy=6,
         taminot="Sug'urta polisi", uchun_temir_daftar=True, uchun_kam_taminlangan=True, uchun_ayollar_daftari=True),
    dict(nomi="Chorvachilik va parrandachilik (namuna)", bank="Namunaviy agrobank", maqsad="chorva",
         tavsif="Qoramol, qo'y-echki, parranda va em-xashak xarid qilish.",
         min_summa=5_000_000, max_summa=60_000_000, foiz=Decimal("14"), muddat_oy=36, imtiyozli_oy=6,
         taminot="Xarid qilinadigan mol garovi va sug'urta", uchun_temir_daftar=True, uchun_yoshlar_daftari=True),
    dict(nomi="Kasb o'rganish krediti (namuna)", bank="Namunaviy tijorat banki", maqsad="talim",
         tavsif="Kasb-hunar kurslari va o'quv markazlarida o'qish to'lovi uchun.",
         min_summa=1_000_000, max_summa=15_000_000, foiz=Decimal("10"), muddat_oy=24, imtiyozli_oy=3,
         taminot="Kafillik", uchun_yoshlar_daftari=True, uchun_ayollar_daftari=True, uchun_temir_daftar=True),
    dict(nomi="Mikroqarz (namuna)", bank="Namunaviy mikromoliya tashkiloti", maqsad="tadbirkorlik",
         tavsif="Kichik ehtiyojlar uchun tezkor mikroqarz. Barcha fuqarolar uchun ochiq.",
         min_summa=1_000_000, max_summa=20_000_000, foiz=Decimal("24"), muddat_oy=24, imtiyozli_oy=0,
         taminot="Garovsiz", hammaga=True, yettilik_tavsiyasi=False),
]
def oddiy_pdf(sarlavha, qatorlar):
    """Kutubxonasiz oddiy bir sahifali PDF (namunaviy hujjatlar uchun)."""
    def esc(t):
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace").decode("latin-1")
    lines = ["BT /F1 16 Tf 60 780 Td (" + esc(sarlavha) + ") Tj ET"]
    y = 750
    for q in qatorlar:
        lines.append(f"BT /F1 11 Tf 60 {y} Td (" + esc(q) + ") Tj ET")
        y -= 18
    stream = "\n".join(lines).encode("latin-1")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode()
    return out


HUJJATLAR = "Shaxsni tasdiqlovchi hujjat (ID-karta)\nMahalla yettiligi tavsiyanomasi\nBiznes reja yoki loyiha tavsifi\nKafil yoki sug'urta hujjati"


class Command(BaseCommand):
    help = "Namunaviy ma'lumotlarni yaratadi"

    def add_arguments(self, parser):
        parser.add_argument("--tozala", action="store_true", help="Avvalgi ma'lumotlarni o'chirish")

    @transaction.atomic
    def handle(self, *args, **opts):
        rnd = random.Random(2026)
        if opts["tozala"]:
            for h in Hujjat.objects.all():
                h.delete()
            KreditAriza.objects.all().delete()
            DaftarTavsiya.objects.all().delete()
            KpiBaho.objects.all().delete()
            Kocha.objects.all().delete()
            Murojaat.objects.all().delete()
            KreditDastur.objects.all().delete()
            from core.models import KorishJurnali, RejaliVazifa
            from telegram_bot.models import ChiquvchiXabar
            KorishJurnali.objects.all().delete()
            RejaliVazifa.objects.all().delete()
            ChiquvchiXabar.objects.all().delete()
            try:
                from axes.models import AccessAttempt, AccessLog
                AccessAttempt.objects.all().delete()
                AccessLog.objects.all().delete()
            except Exception:
                pass
            User.objects.exclude(is_superuser=True).delete()
            Mahalla.objects.all().delete()

        # Parol xeshi bir marta hisoblanadi: PBKDF2 ataylab sekin (~0,3 soniya), 135 hisob uchun alohida
        # hisoblansa buyruq 40+ soniya ishlardi (Render'da har uyg'onishda). Namunaviy hisoblar uchun bir xil xesh yetarli.
        parol_xesh = make_password(PAROL)
        mahallalar = [Mahalla.objects.get_or_create(nomi=n, tuman="Yunusobod tumani", defaults={"telefon": "+998 71 200 00 00"})[0] for n in MAHALLALAR]

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "", PAROL, rol=User.Rol.ADMIN, first_name="Tizim", last_name="Ma'muri")

        def odam(fem=None):
            fem = rnd.random() < 0.45 if fem is None else fem
            f = rnd.choice(FAM)
            return (f + "a" if fem else f), rnd.choice(AYOL if fem else ERKAK), rnd.choice(OTA) + (" qizi" if fem else " o'g'li"), fem

        # Mahalla yettiligi — dastlabki ikki mahalla uchun
        xodimlar = {}
        slug = {"Bodomzor": "bodomzor", "Minor": "minor"}
        for mah in mahallalar[:2]:
            xodimlar[mah.pk] = []
            for lav, _ in User.Lavozim.choices:
                uname = f"{slug[mah.nomi]}_{lav}"
                fam, ism, ota, fem = odam(fem=(lav == "xotin"))
                u, created = User.objects.get_or_create(username=uname, defaults=dict(
                    rol=User.Rol.XODIM, lavozim=lav, mahalla=mah, last_name=fam, first_name=ism,
                    otasining_ismi=ota, jins="a" if fem else "e", telefon=f"+998 90 {rnd.randint(100,999)} {rnd.randint(10,99)} {rnd.randint(10,99)}"))
                if created:
                    u.password = parol_xesh
                    u.save()
                xodimlar[mah.pk].append(u)

        # Ko'chalar va infratuzilma pasporti
        markaz = {mah.pk: (41.3600 + i * 0.012, 69.2850 + i * 0.009) for i, mah in enumerate(mahallalar)}
        kocha_nomlari = {}
        for i, mah in enumerate(mahallalar):
            nomlar = [KOCHA[i]] + rnd.sample(QOSHIMCHA_KOCHA, 4)
            kocha_nomlari[mah.pk] = nomlar
            if Kocha.objects.filter(mahalla=mah).exists():
                continue
            clat, clon = markaz[mah.pk]
            for j, nomi in enumerate(nomlar):
                xon = rnd.randint(35, 140)
                k = Kocha.objects.create(mahalla=mah, nomi=nomi, xonadon=xon, aholi=int(xon * rnd.uniform(4.2, 5.6)),
                                         lat=round(clat + (j - 2) * 0.0018 + rnd.uniform(-0.0006, 0.0006), 6),
                                         lon=round(clon + rnd.uniform(-0.004, 0.004), 6))
                for x, (a, b) in QAMROV.items():
                    ulush = rnd.uniform(a, b)
                    baho = "yaxshi" if ulush >= 0.95 else "qoniqarli" if ulush >= 0.75 else "yomon" if ulush > 0.05 else "yoq"
                    InfraHolat.objects.create(kocha=k, xizmat=x, qamrov=round(xon * ulush), baho=baho,
                                              izoh=rnd.choice(["", "", "Tarmoq eskirgan", "Kunora keladi", "Ta'mir rejada"]) if baho in ("yomon", "qoniqarli") else "")

        # Fuqarolar
        fuqarolar = []
        for i in range(120):
            mah = mahallalar[0] if i < 38 else mahallalar[1] if i < 62 else rnd.choice(mahallalar[2:])
            fam, ism, ota, fem = odam()
            uname = "fuqaro" if i == 0 else f"fuqaro{i}"
            if User.objects.filter(username=uname).exists():
                fuqarolar.append(User.objects.get(username=uname))
                continue
            td = i == 0 or rnd.random() < 0.3
            u = User(username=uname, rol=User.Rol.FUQARO, mahalla=mah, last_name=fam, first_name=ism, otasining_ismi=ota,
                     jins="a" if fem else "e", telefon=f"+998 9{rnd.randint(0,9)} {rnd.randint(100,999)} {rnd.randint(10,99)} {rnd.randint(10,99)}",
                     manzil=f"{rnd.choice(kocha_nomlari[mah.pk]) if i else KOCHA[mahallalar.index(mah)]}, {rnd.randint(1,80)}-uy", oila_azolari=rnd.randint(2, 9),
                     temir_daftar=td, kam_taminlangan=td or rnd.random() < 0.15,
                     yoshlar_daftari=rnd.random() < 0.18, ayollar_daftari=fem and rnd.random() < 0.3)
            yosh = rnd.randint(19, 29) if u.yoshlar_daftari else rnd.choice([rnd.randint(18, 30), rnd.randint(31, 45), rnd.randint(31, 45), rnd.randint(46, 60), rnd.randint(61, 80)])
            u.tugilgan_sana = (timezone.now() - timedelta(days=yosh * 365 + rnd.randint(0, 364))).date()
            u.date_joined = timezone.now() - timedelta(days=int((rnd.random() ** 1.3) * 175))
            u.rozilik_vaqt = u.date_joined
            u.password = parol_xesh
            # Daftarlar davlat ro'yxati asosida yettilik qarori bilan belgilangan
            if u.ijtimoiy_toifali:
                u.daftar_tasdiqlangan = True
                u.tasdiqlangan_vaqt = timezone.now() - timedelta(days=rnd.randint(5, 200))
                if mah.pk in xodimlar:
                    u.tasdiqlagan = xodimlar[mah.pk][0]
            u.save()
            fuqarolar.append(u)
            xs = xodimlar.get(mah.pk)
            if xs and u.ijtimoiy_toifali:
                for d in [d for d in ("temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan") if getattr(u, d)]:
                    turi = rnd.choice(["rais", "yettilik", "yettilik"])
                    ha = rnd.randint(5, 7) if turi == "yettilik" else None
                    DaftarTavsiya.objects.create(
                        fuqaro=u, daftar=d, amal="kiritish", taklif_berdi=rnd.choice(xs[1:]),
                        asos="Xonadon o'rganildi: oila daromadi past, davlat ro'yxati ma'lumotlari bilan mos keladi.",
                        yaratilgan=u.tasdiqlangan_vaqt - timedelta(days=rnd.randint(2, 10)), holat="tasdiqlandi", qaror_turi=turi,
                        ha=ha, yoq=rnd.randint(0, 7 - ha) if turi == "yettilik" else None,
                        qaror_bergan=xs[0], qaror_vaqt=u.tasdiqlangan_vaqt)
            elif xs and rnd.random() < 0.12:
                d = "yoshlar_daftari" if 18 <= yosh <= 30 and rnd.random() < 0.5 else "temir_daftar"
                DaftarTavsiya.objects.create(
                    fuqaro=u, daftar=d, amal="kiritish", taklif_berdi=rnd.choice(xs[1:]), shoshilinch=d == "temir_daftar" and rnd.random() < 0.15,
                    ijtimoiy_baho=rnd.choice(["Oilada ishlaydigan a'zo yo'q, ikki nafar voyaga yetmagan farzand. Uy-joy sharoiti qoniqarsiz.",
                                              "Boquvchisini yo'qotgan oila; ona parvarishga muhtoj, oylik daromad minimal iste'mol xarajatlaridan past."]) if d == "temir_daftar" else "",
                    asos=rnd.choice(["Oila boquvchisini yo'qotgan, uchta voyaga yetmagan farzand bor.",
                                     "Xonadon o'rganildi: oila a'zolari ishsiz, daromad manbai yo'q.",
                                     "Fuqaro murojaat qildi; tuman ro'yxati bilan solishtirish talab etiladi."]),
                    yaratilgan=timezone.now() - timedelta(days=rnd.randint(1, 12)))

        # Kredit dasturlari
        dasturlar = []
        for d in DASTURLAR:
            obj, _ = KreditDastur.objects.get_or_create(nomi=d["nomi"], defaults={**d, "hujjatlar": HUJJATLAR})
            dasturlar.append(obj)

        # Murojaatlar — har biri masalaga qarab yettilikning tegishli a'zosiga yo'naltiriladi
        if not Murojaat.objects.exists():
            now = timezone.now()
            kat_w = {"yol": 9, "suv": 8, "elektr": 6, "gaz": 4, "kanal": 4, "yoritish": 6, "chiqindi": 7, "obod": 4,
                     "malumotnoma": 3, "uyjoy": 2, "boshqa": 2, "bandlik": 5, "tadbirkor": 3, "kredit": 3, "kambagal": 2,
                     "tomorqa": 2, "talim": 3, "yoshlar_ish": 2, "sport": 2, "ydaftar": 1, "ayollar_ish": 2, "oilaviy": 1,
                     "ayol_biznes": 1, "adaftar": 1, "nizo": 3, "tartib": 2, "voyaga": 1, "zoravonlik": 1, "soliq": 3,
                     "soliq_royxat": 2, "soliq_imtiyoz": 1, "keksalar": 3, "nogironlik": 2, "nafaqa": 2, "moddiy": 3,
                     "tdaftar": 2, "tibbiy": 2}
            kats = [k for k, w in kat_w.items() for _ in range(w)]
            base = {"yol": 12, "suv": 4, "elektr": 3, "gaz": 3, "kanal": 5, "yoritish": 6, "chiqindi": 2, "obod": 14,
                    "uyjoy": 20, "bandlik": 15, "tadbirkor": 12, "kredit": 18, "kambagal": 16, "tomorqa": 10, "talim": 10,
                    "yoshlar_ish": 12, "sport": 9, "nizo": 4, "tartib": 3, "voyaga": 5, "zoravonlik": 2, "soliq": 6,
                    "soliq_royxat": 3, "keksalar": 4, "nogironlik": 9, "nafaqa": 10, "moddiy": 7, "tdaftar": 12, "tibbiy": 6}
            kochalar = {k.pk: k for k in Kocha.objects.all()}
            from murojaat.services import kocha_aniqla
            for _ in range(190):
                f = rnd.choice(fuqarolar)
                k = rnd.choice(kats)
                if k in ("ydaftar", "yoshlar_ish") and not f.yoshlar_daftari:
                    k = "talim"
                if k in ("adaftar", "ayollar_ish", "ayol_biznes", "oilaviy") and f.jins != "a":
                    k = "bandlik"
                age = (rnd.random() ** 0.8) * 84
                yarat = now - timedelta(days=age, hours=rnd.randint(0, 12))
                pr = 4 if (rnd.random() < 0.1 or k == "zoravonlik") else 3 if rnd.random() < 0.3 else 2 if rnd.random() < 0.7 else 1
                if rnd.random() < min(0.88, age / 28):
                    holat = "hal" if rnd.random() > 0.05 else "rad"
                else:
                    holat = "yangi" if age < 2 else rnd.choice(["korib", "bajar", "bajar", "yangi"])
                m = Murojaat(
                    muallif=f, mahalla=f.mahalla, kategoriya=k, sarlavha=rnd.choice(SARLAVHA[k]),
                    matn=MATN_MAXFIY if k in ("zoravonlik", "oilaviy", "voyaga") else "Hurmatli mahalla yettiligi! " + rnd.choice([
                        "Bu muammo bir necha kundan beri davom etmoqda, qo'shnilar ham aziyat chekmoqda.",
                        "Avval og'zaki murojaat qilgan edik, lekin hal bo'lmadi. Yordam berishingizni so'raymiz.",
                        "Bolalar va keksalar uchun xavfli, tezroq chora ko'rilishini so'rayman.",
                        "Oilamiz og'ir ahvolda, ko'mak berishingizni iltimos qilaman."]),
                    manzil=f.manzil, ustuvorlik=pr, holat=holat, yaratilgan=yarat,
                    turi="shikoyat" if rnd.random() < 0.18 else "taklif" if k in ("obod", "sport", "talim") and rnd.random() < 0.4 else "ariza",
                    kocha=kocha_aniqla(f.mahalla_id, f.manzil),
                    hal_qilingan=min(now - timedelta(hours=3), yarat + timedelta(days=base.get(k, 6) * (0.5 + rnd.random()))) if holat == "hal" else None,
                )
                if k in yt.INFRA:
                    if rnd.random() < 0.7:
                        clat, clon = markaz[f.mahalla_id]
                        m.lat, m.lon = round(clat + rnd.uniform(-0.006, 0.006), 6), round(clon + rnd.uniform(-0.008, 0.008), 6)
                    m.tasir_oila = rnd.choice([1, 1, 3, 5, 8, 12, 20, 35])
                    if m.lat is None and m.kocha and m.kocha.lat and rnd.random() < 0.5:
                        m.lat, m.lon = round(m.kocha.lat + rnd.uniform(-0.0008, 0.0008), 6), round(m.kocha.lon + rnd.uniform(-0.0015, 0.0015), 6)
                if holat == "hal" and rnd.random() < 0.65:
                    m.fuqaro_baho, m.fuqaro_baho_vaqt = "hal", m.hal_qilingan + timedelta(hours=rnd.randint(2, 40))
                masul, lav, sabab = m.yonaltir(f)
                if holat != "hal" and age > 25 and rnd.random() < 0.35:
                    m.yuqori_organ = rnd.choice(["hokimlik", "hokimlik", "xalq", "tashkilot"])
                    m.yuqori_vaqt = yarat + timedelta(days=rnd.randint(12, 20))
                m.save()
                Harakat.objects.create(murojaat=m, muallif=f, yangi_holat="yangi", matn="Murojaat yuborildi", vaqt=yarat)
                Harakat.objects.create(murojaat=m, muallif=None, vaqt=yarat + timedelta(seconds=1),
                                       matn=f"Avtomatik yo'naltirildi: {yt.ROLLAR[lav]['nomi']}" + (f" ({masul.fio})" if masul else "") + f". {sabab}.")
                if holat != "yangi" and masul:
                    Harakat.objects.create(murojaat=m, muallif=masul, eski_holat="yangi", yangi_holat="korib", vaqt=yarat + timedelta(hours=rnd.randint(3, 30)), matn="Murojaat qabul qilindi, o'rganilmoqda.")
                if holat in ("bajar", "hal") and masul:
                    Harakat.objects.create(murojaat=m, muallif=masul, eski_holat="korib", yangi_holat="bajar", vaqt=yarat + timedelta(days=1, hours=rnd.randint(1, 20)),
                                           matn="Yettilik majlisida ko'rib chiqildi." if m.birgalikda else "Mas'ul tashkilotga topshirildi.")
                if m.yuqori_organ and masul:
                    Harakat.objects.create(murojaat=m, muallif=masul, vaqt=m.yuqori_vaqt, matn=f"Mahalla darajasida hal bo'lmagani uchun yuborildi: {m.get_yuqori_organ_display()}")
                if holat == "hal" and masul:
                    Harakat.objects.create(murojaat=m, muallif=masul, eski_holat="bajar", yangi_holat="hal", vaqt=m.hal_qilingan, matn="Muammo bartaraf etildi.")
                if m.fuqaro_baho == "hal":
                    Harakat.objects.create(murojaat=m, muallif=f, vaqt=m.fuqaro_baho_vaqt, matn="Murojaatchi muammo hal bo'lganini tasdiqladi.")
                if holat in ("korib", "bajar") and masul and rnd.random() < 0.3:
                    # fuqaro «hal bo'lmadi» deb qayta ochgan
                    qv = yarat + timedelta(days=min(age - 0.5, base.get(k, 6) * 0.8))
                    Harakat.objects.create(murojaat=m, muallif=masul, eski_holat="bajar", yangi_holat="hal", vaqt=qv - timedelta(days=1), matn="Muammo bartaraf etildi.")
                    Harakat.objects.create(murojaat=m, muallif=f, eski_holat="hal", yangi_holat="korib", vaqt=qv,
                                           matn="Murojaatchi muammo hal bo'lmaganini bildirdi. Faqat bir qismi tuzatildi.")
                    m.qayta_ochilgan = 1
                    m.fuqaro_baho, m.fuqaro_baho_vaqt = "hal_emas", qv
                    m.nazorat_muddati = yt.ish_kuni_qosh(timezone.localtime(qv).date(), yt.QAYTA_KORISH_ISH_KUNI)
                    m.save(update_fields=["qayta_ochilgan", "nazorat_muddati", "fuqaro_baho", "fuqaro_baho_vaqt"])

            # Dublikatlar: bir joydagi bir xil muammo bo'yicha bir nechta fuqaro murojaat qilgan
            from murojaat import services as msv
            stsenariylar = [
                ("suv", "Ko'chamizda ichimlik suvi kelmayapti", [
                    "Uch kundan beri ichimlik suvi kelmayapti, butun ko'cha suvsiz qoldi.",
                    "Ichimlik suvi yo'q, ko'chamizdagi barcha xonadonlarda suv kelmayapti.",
                    "Suv kelmayapti, bolalar bilan qiynalyapmiz, ko'chadagi quvur buzilgan bo'lsa kerak.",
                    "Ko'chamizga ichimlik suvi kelmayapti, iltimos tezroq chora ko'ring."], True, 12),
                ("yoritish", "Ko'cha chiroqlari yonmayapti", [
                    "Kechqurun ko'chamiz qorong'i, ko'cha chiroqlari bir haftadan beri yonmayapti.",
                    "Ko'cha chiroqlari yonmayapti, kechasi yurish xavfli.",
                    "Chiroqlar yonmayapti, ko'cha butunlay qorong'i bo'lib qoladi."], False, 6),
                ("kanal", "Lyuk ochiq qolgan", [
                    "Maktab yo'lida kanalizatsiya lyuki ochiq qolgan, qopqog'i yo'q, bola tushib ketishi mumkin.",
                    "Kanalizatsiya lyuki ochiq qolgan, qopqog'i yo'q, maktab yo'lida bolalar tushib ketishi mumkin.",
                    "Maktab yonidagi kanalizatsiya lyuki ochiq, qopqog'i yo'q — bolalar tushib ketishi mumkin."], False, 2),
            ]
            for mah in mahallalar[:2]:
                mf = [x for x in fuqarolar if x.mahalla_id == mah.pk]
                rais = next((x for x in xodimlar.get(mah.pk, []) if x.lavozim == "rais"), None)
                for kat, sarl, matnlar, birlashsin, oila in stsenariylar:
                    clat, clon = markaz[mah.pk]
                    plat, plon = clat + rnd.uniform(-0.003, 0.003), clon + rnd.uniform(-0.003, 0.003)
                    joyli = kat != "kanal"
                    yaratilganlar = []
                    for i, matn in enumerate(matnlar):
                        f = mf[(i * 3 + len(kat)) % len(mf)]
                        mm, *_ = msv.yarat(f, kat, sarl if i == 0 else f"{sarl} ({f.manzil.split(',')[0]})", matn, f.manzil,
                                           lat=round(plat + rnd.uniform(-0.0002, 0.0002), 6) if joyli else None,
                                           lon=round(plon + rnd.uniform(-0.0002, 0.0002), 6) if joyli else None,
                                           tasir_oila=oila if i == 0 else rnd.randint(1, oila))
                        vaqt = now - timedelta(days=len(matnlar) * 2 - i * 2, hours=rnd.randint(1, 10))
                        Murojaat.objects.filter(pk=mm.pk).update(yaratilgan=vaqt)
                        mm.harakatlar.update(vaqt=vaqt)
                        mm.refresh_from_db()
                        yaratilganlar.append(mm)
                    if birlashsin and rais:
                        asosiy = yaratilganlar[0]
                        msv.holat_ozgartir(asosiy, asosiy.masul or rais, "korib", "Suv ta'minoti korxonasiga xabar berildi.")
                        for d in yaratilganlar[1:-1]:  # oxirgisi birlashtirilmagan — «O'xshash» blokida ko'rinadi
                            msv.birlashtir(asosiy, d, rais)
            self._yangi_imkoniyatlar(rnd, now, mahallalar, markaz, fuqarolar, xodimlar)
            for mm in Murojaat.objects.all():
                mm.ball_yangila()
            msv.muddat_nazorati()  # muddati o'tganlar rais / hokimlik nazoratiga
            from murojaat.management.commands.dublikat_qayta_hisobla import qayta_hisobla
            qayta_hisobla()       # dublikat juftliklari (DublikatNomzod) — «O'xshash murojaatlar» sahifasi uchun

        # KPI: rais bahosi (o'tgan va joriy oy)
        if not KpiBaho.objects.exists():
            bu_oy = timezone.localdate().replace(day=1)
            otgan_oy = (bu_oy - timedelta(days=1)).replace(day=1)
            for mah_pk, xs in xodimlar.items():
                rais = next((x for x in xs if x.lavozim == "rais"), None)
                for x in xs:
                    if x.lavozim == "rais":
                        continue
                    KpiBaho.objects.create(xodim=x, oy=otgan_oy, ball=rnd.randint(12, 20), baholovchi=rais,
                                           izoh=rnd.choice(["Faol ishlagan", "Murojaatlarga tez javob beradi", "Hisobotlarni o'z vaqtida topshirgan", ""]))
                    if rnd.random() < 0.5:
                        KpiBaho.objects.create(xodim=x, oy=bu_oy, ball=rnd.randint(10, 20), baholovchi=rais)

        # Kredit arizalari
        if not KreditAriza.objects.exists():
            holatlar = ["yuborildi", "yuborildi", "mahallada", "tavsiya", "bankda", "berildi", "rad"]
            for f in [x for x in fuqarolar if x.ijtimoiy_toifali][:16]:
                mos = [d for d in dasturlar if d.mosligi(f)[0] and not d.hammaga]
                if not mos:
                    continue
                d = rnd.choice(mos)
                h = rnd.choice(holatlar)
                summa = Decimal(rnd.randrange(int(d.min_summa), int(d.max_summa) + 1, 1_000_000))
                a = KreditAriza.objects.create(
                    fuqaro=f, dastur=d, summa=summa, muddat_oy=d.muddat_oy, ish_orni=rnd.randint(1, 4), holat=h,
                    loyiha=rnd.choice([
                        "Uyimiz yonida kichik tikuvchilik sexi ochmoqchiman: 3 ta tikuv mashinasi va mato xarid qilaman, maktab formasi tikib sotaman.",
                        "Tomorqada 2 sotixli issiqxona qurib, pomidor va bodring yetishtirmoqchiman. Mahsulotni yaqin bozorga sotaman.",
                        "5 bosh qoramol sotib olib, sut mahsulotlari ishlab chiqarmoqchiman. Oila a'zolarim ham ishlaydi.",
                        "Uy yonida non va qandolat mahsulotlari pishiradigan tandir quraman, mahalladagi do'konlarga yetkazib beraman."]),
                    yettilik_xulosasi="Oila sharoiti o'rganildi, loyiha hayotiy deb topildi. Yettilik majlisi qarori bilan tavsiya etildi." if h in ("tavsiya", "bankda", "berildi") else ("Loyiha yetarlicha asoslanmagan, qayta ishlab chiqish tavsiya etildi." if h == "rad" else ""),
                    korib_chiqdi=xodimlar.get(f.mahalla_id, [None, None])[1] if h not in ("yuborildi",) else None,
                    yaratilgan=timezone.now() - timedelta(days=rnd.randint(1, 50)),
                )
                ArizaHarakat.objects.create(ariza=a, muallif=f, yangi_holat="yuborildi", matn="Ariza yuborildi", vaqt=a.yaratilgan)
                if h != "yuborildi":
                    ArizaHarakat.objects.create(ariza=a, muallif=a.korib_chiqdi, yangi_holat=h, matn=a.yettilik_xulosasi, vaqt=a.yaratilgan + timedelta(days=3))

        # Namunaviy hujjatlar
        if not Hujjat.objects.exists():
            def qosh(fayl_nomi, data, **kw):
                h = Hujjat(asl_nomi=fayl_nomi, hajm=len(data), **kw)
                h.fayl.save(fayl_nomi, ContentFile(data), save=False)
                h.save()
            for mah in mahallalar[:2]:
                xs = xodimlar[mah.pk]
                td = [f for f in fuqarolar if f.mahalla_id == mah.pk and f.temir_daftar]
                csv = "T/r;F.I.Sh.;Manzil;Oila a'zolari\n" + "\n".join(f"{i};{f.fio};{f.manzil};{f.oila_azolari}" for i, f in enumerate(td, 1))
                qosh(f"temir_daftar_{mah.nomi}.csv", csv.encode("utf-8-sig"), nomi=f"«Temir daftar» ro'yxati — {mah.nomi} MFY", tur="royxat", mahalla=mah, yuklagan=xs[1], ichki=True)
                qosh("yettilik_bayonnoma_1.pdf", oddiy_pdf(f"{mah.nomi} MFY - Mahalla yettiligi majlisi bayonnomasi No 1",
                     ["Ishtirok etdi: 7 / 7, kvorum bor", "Kun tartibi: kredit arizalari va ijtimoiy yordam", "Qaror: 3 ta ariza bankka tavsiya etildi",
                      f"Rais: {xs[0].fio}", f"Kotib: {xs[1].fio}"]),
                     nomi="Yettilik majlisi bayonnomasi №1", tur="bayonnoma", mahalla=mah, yuklagan=xs[1])
                for f in td[:4]:
                    qosh("temir_daftar_malumotnoma.pdf", oddiy_pdf("Temir daftarga kiritilganlik to'g'risida ma'lumotnoma",
                         [f"F.I.Sh.: {f.fio}", f"Manzil: {f.manzil}", f"Oila a'zolari: {f.oila_azolari}", f"Berdi: {xs[1].fio}"]),
                         nomi="«Temir daftar» ma'lumotnomasi", tur="daftar", mahalla=mah, fuqaro=f, yuklagan=f)

        call_command("kalendar_yukla", str(timezone.localdate().year), stdout=io.StringIO())   # ish kalendari (bayramlar)
        self._jurnal_va_vazifalar(rnd, fuqarolar, xodimlar, mahallalar)
        self.stdout.write(self.style.SUCCESS("Namunaviy ma'lumotlar tayyor."))
        self.stdout.write(f"Barcha namunaviy hisoblar paroli: {PAROL}")
        self.stdout.write("  admin             — tizim ma'muri (barcha mahallalar)")
        self.stdout.write("  bodomzor_rais     — Bodomzor MFY raisi (shuningdek _hokim, _yoshlar, _xotin, _profil, _ijtimoiy, _soliq)")
        self.stdout.write("  minor_rais        — Minor MFY raisi")
        self.stdout.write("  fuqaro            — «Temir daftar»dagi fuqaro (Bodomzor)")

    # ------------------------------------------------------------ xavfsizlik va dublikat 2-versiya namunalari
    KICHIK = {  # sarlavha bo'yicha «aniqroq muammo» (fuqarolarning ~70% i tanlaydi)
        "Asfaltda chuqur": "yol:chuqur", "Trotuar": "yol:trotuar", "Piyodalar o'tish": "yol:belgi",
        "Ichimlik suvi kunlab": "suv:yoq", "Suv quvuri yorilib": "suv:quvur", "Suv bosimi": "suv:yoq",
        "Kechqurun kuchlanish": "elektr:kuchlanish", "Transformator": "elektr:yoq", "Elektr simi": "elektr:sim",
        "Gaz bosimi": "gaz:bosim", "Gaz quvurida hid": "gaz:hid", "Kanalizatsiya qudug'i": "kanal:toshgan",
        "Quduq qopqog'i": "kanal:lyuk", "Ko'cha chiroqlari": "yoritish:yonmaydi", "Bolalar maydonchasi yoritilmagan": "yoritish:yonmaydi",
        "Chiqindi uch kundan": "chiqindi:olib_ketilmaydi", "Konteyner": "chiqindi:konteyner",
        "Bolalar maydonchasidagi": "obod:maydoncha", "Daraxtlar": "obod:daraxt",
    }
    XAVFLI_SARLAVHA = ("Gaz quvurida hid", "Quduq qopqog'i yo'q", "Elektr simi past osilib")

    def _yangi_imkoniyatlar(self, rnd, now, mahallalar, markaz, fuqarolar, xodimlar):
        from core import dublikat as dub
        from murojaat import services as msv

        # 1) kichik masala va «xavfli» belgisi (fuqaro formada tanlagandek)
        for m in Murojaat.objects.filter(kategoriya__in=list(dub.YAQIN[0] | dub.YAQIN[1] | dub.YAQIN[2]) + ["gaz", "chiqindi"]):
            upd = {}
            km = next((v for k, v in self.KICHIK.items() if m.sarlavha.startswith(k)), "")
            if km and rnd.random() < 0.7:
                upd["kichik_masala"] = km
            if m.sarlavha.startswith(self.XAVFLI_SARLAVHA) or dub.xavfli_matn(f"{m.sarlavha} {m.matn}"):
                upd.update(xavfli=True, ustuvorlik=4)
            if upd:
                Murojaat.objects.filter(pk=m.pk).update(**upd)

        mah = mahallalar[0]
        mf = [x for x in fuqarolar if x.mahalla_id == mah.pk]
        rais = next((x for x in xodimlar.get(mah.pk, []) if x.lavozim == "rais"), None)
        clat, clon = markaz[mah.pk]

        def yangi(f, kat, sarlavha, matn, lat, lon, kun, **kw):
            mm, *_ = msv.yarat(f, kat, sarlavha, matn, f.manzil, lat=lat, lon=lon, chegara_tekshir=False, **kw)
            Murojaat.objects.filter(pk=mm.pk).update(yaratilgan=now - timedelta(days=kun, hours=rnd.randint(1, 8)))
            mm.refresh_from_db()
            return mm

        # 2) xavfli murojaat oddiy murojaat bilan guruhlanmaydi: bir joyda «gaz bosimi past» va «gaz hidi»
        glat, glon = clat + 0.0021, clon - 0.0017
        yangi(mf[1], "gaz", "Gaz bosimi past, ovqat pishmayapti", "Kechqurunlari gaz bosimi juda tushib ketadi.", glat, glon, 3)
        yangi(mf[2], "gaz", "Ko'chada gaz hidi", "Ko'chada gaz hidi kelyapti, quvurdan sizyapti shekilli. Tezroq keling!",
              glat + 0.0001, glon + 0.0001, 1)

        # 3) «Dublikat emas»: bir chorrahada svetofor va chuqur (kichik masala tanlanmagan) — rais «dublikat emas» degan
        slat, slon = clat - 0.0019, clon + 0.0012
        a = yangi(mf[3], "yol", "Chorrahada muammo", "Chorrahadagi svetofor ikki kundan beri ishlamaydi, tirbandlik.", slat, slon, 5)
        b = yangi(mf[4], "yol", "Chorrahada muammo bor", "Chorraha o'rtasida chuqur paydo bo'lgan, mashinalar urilyapti.",
                  slat + 0.0001, slon, 4)
        if rais:
            msv.qaror_yoz(a, b, "rad", rais)

        # 4) qo'shni mahalla: ikki mahalla chegarasidagi bitta yo'l — 300 m ichida, turli mahallalarda
        if len(mahallalar) > 1:
            m2 = mahallalar[1]
            (alat, alon), (blat, blon) = markaz[mah.pk], markaz[m2.pk]
            olat, olon = (alat + blat) / 2, (alon + blon) / 2
            f2 = next(x for x in fuqarolar if x.mahalla_id == m2.pk)
            yangi(mf[5], "yol", "Ikki mahalla orasidagi yo'lda katta chuqur", "Mahallalar chegarasidagi yo'lda katta chuqur, mashinalar o'tolmaydi.",
                  olat - 0.0004, olon, 6, kichik_masala="yol:chuqur")
            yangi(f2, "yol", "Yo'lda chuqur paydo bo'ldi", "Katta chuqur, kechasi ko'rinmaydi, g'ildirak tushib ketdi.",
                  olat + 0.0004, olon + 0.0002, 2, kichik_masala="yol:chuqur")

    def _jurnal_va_vazifalar(self, rnd, fuqarolar, xodimlar, mahallalar):
        """Ko'rish jurnali («kim ko'rdi») va rejali vazifalar holati namunasi."""
        from core import rejali
        from core.models import KorishJurnali

        if not KorishJurnali.objects.exists():
            hozir = timezone.now()
            asosiy = User.objects.filter(username="fuqaro").first()
            for mah in mahallalar[:2]:
                xs = xodimlar.get(mah.pk, [])
                mf = [x for x in fuqarolar if x.mahalla_id == mah.pk][:12]
                if asosiy and asosiy.mahalla_id == mah.pk:
                    mf = [asosiy] + mf
                for f in mf:
                    for _ in range(rnd.randint(1, 3)):
                        x = rnd.choice(xs)
                        amal, nomi = rnd.choice([("korish", f"Fuqaro profili: {f.fio}"), ("korish", "Murojaat"),
                                                 ("yuklab", "Hujjat")])
                        j = KorishJurnali.objects.create(user=x, kim_nomi=x.fio[:150], lavozim=x.get_lavozim_display(), amal=amal,
                                                         obyekt_turi="Foydalanuvchi" if "profili" in nomi else nomi,
                                                         obyekt_nomi=nomi, fuqaro=f, ip=f"10.0.0.{rnd.randint(2, 60)}")
                        KorishJurnali.objects.filter(pk=j.pk).update(vaqt=hozir - timedelta(days=rnd.randint(0, 20), hours=rnd.randint(0, 9)))
        # admin bosh sahifasida «Rejali vazifalar» holati bo'sh turmasin (zaxira va eslatma — haqiqiy ishchi bajaradi)
        rejali.bajar(faqat=["muddat_nazorati", "ustuvorlik", "tozalash", "dublikat"])

