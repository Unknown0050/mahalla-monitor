"""dublikat.py va prioritet.py uchun birlik testlari (bazasiz)."""
from datetime import datetime, timedelta
from types import SimpleNamespace as NS
from unittest import TestCase

from core import dublikat as d
from core import prioritet as p

T0 = datetime(2026, 11, 1, 9, 0)
MATN = lambda m: m.matn  # noqa: E731


def M(pk, kat, matn, lat=None, lon=None, kun=0):
    return NS(pk=pk, kategoriya=kat, matn=matn, lat=lat, lon=lon, yaratilgan=T0 + timedelta(days=kun))


class DublikatTest(TestCase):
    def test_normallashtirish(self):
        self.assertEqual(d.normallashtir("Ko‘chadagi YO'L, g`isht!"), "kochadagi yol gisht")
        self.assertEqual(d.normallashtir("Йўл бузилган"), "yol buzilgan")

    def test_masofa(self):
        self.assertAlmostEqual(d.masofa_m(41.3, 69.24, 41.3, 69.24), 0, places=3)
        # 0.001 daraja kenglik ≈ 111 m
        self.assertTrue(105 < d.masofa_m(41.300, 69.24, 41.301, 69.24) < 117)

    def test_matn_oxshash(self):
        a = "Ko'chamizda chiroqlar yonmayapti, kechasi qorong'i"
        b = "Kochada chiroq yonmayapti, kechqurun qorongi bo'lib qoladi"
        c = "Bolalar maydonchasiga yangi arg'imchoq kerak"
        self.assertGreater(d.matn_oxshashlik(a, b), d.matn_oxshashlik(a, c))
        self.assertGreaterEqual(d.matn_oxshashlik(a, b), 0.6)
        self.assertLess(d.matn_oxshashlik(a, c), 0.3)

    def test_kategoriya_boshqa(self):
        b, _ = d.oxshashlik(M(1, "suv", "suv yo'q"), M(2, "gaz", "suv yo'q"), MATN)
        self.assertEqual(b, 0)

    def test_joylashuv(self):
        a = M(1, "yol", "Ko'chada katta chuqur bor", 41.3000, 69.2400)
        yaqin = M(2, "yol", "Yo'lda chuqur paydo bo'ldi", 41.3002, 69.2401)       # ~25 m, matni o'xshash
        boshqa = M(3, "yol", "Trotuar plitkalari ko'chib ketgan", 41.3002, 69.2401)  # ~25 m, boshqa muammo
        uzoq = M(4, "yol", "Ko'chada katta chuqur bor", 41.3050, 69.2400)        # ~555 m
        self.assertGreaterEqual(d.oxshashlik(a, yaqin, MATN)[0], d.CHEGARA)
        # 2-versiya: joy yaqinligi faqat bonus — bir joydagi boshqa muammo dublikat emas
        self.assertLess(d.oxshashlik(a, boshqa, MATN)[0], d.CHEGARA)
        self.assertEqual(d.oxshashlik(a, uzoq, MATN)[0], 0)

    def test_xavfli_oddiyga_qoshilmaydi(self):
        past = M(1, "gaz", "Gaz bosimi juda past, ovqat pishirib bo'lmaydi", 41.3000, 69.2400)
        hid = M(2, "gaz", "Ko'chada gaz hidi kelyapti, quvurdan sizyapti", 41.3001, 69.2401)
        self.assertTrue(d.xavfli_matn(hid.matn))
        self.assertFalse(d.xavfli_matn("Bog' atrofida chiroq yo'q, yurish qo'rqinchli"))      # «yurish» ≠ «urish»
        self.assertFalse(d.xavfli_matn("Kechqurun tok kuchlanishi tushib ketyapti"))
        self.assertTrue(d.xavfli_matn("Elektr simi uzilib yerda yotibdi, tok urishi mumkin"))
        self.assertEqual(d.oxshashlik(past, hid, MATN)[0], 0)

    def test_sinonimlar_va_yaqin_masala(self):
        a = M(1, "yoritish", "Ko'cha chiroqlari yonmayapti", 41.3000, 69.2400)
        b = M(2, "yoritish", "Svet yo'q, fonarlar ishlamaydi", 41.3001, 69.2401)
        self.assertGreaterEqual(d.oxshashlik(a, b, MATN)[0], d.CHEGARA)
        c = M(3, "kanal", "Kanalizatsiya toshib ketdi, ko'chaga oqyapti", 41.3000, 69.2400)
        e = M(4, "suv", "Kanalizatsiya suvi ko'chaga chiqib ketdi", 41.3001, 69.2401)   # masala xato tanlangan
        self.assertGreaterEqual(d.oxshashlik(c, e, MATN)[0], d.CHEGARA)

    def test_kichik_masala(self):
        a = M(1, "yol", "Chorrahada muammo, tezda tuzating", 41.3000, 69.2400)
        b = M(2, "yol", "Chorrahada muammo, tezda tuzating", 41.3001, 69.2400)
        a.kichik_masala, b.kichik_masala = "yol:chuqur", "yol:belgi"
        self.assertEqual(d.oxshashlik(a, b, MATN)[0], 0)

    def test_zanjir_yoq(self):
        # A≈B, B≈C, lekin A≉C — C alohida qolishi kerak (yulduz usuli)
        ms = {"A": M(1, "suv", "a", kun=0), "B": M(2, "suv", "b", kun=1), "C": M(3, "suv", "c", kun=2)}
        ball = {frozenset("AB"): 0.9, frozenset("BC"): 0.9, frozenset("AC"): 0.1}
        nom = {v.pk: k for k, v in ms.items()}
        g = d.yulduz_guruhlash(ms.values(), lambda x, y: ball[frozenset(nom[x.pk] + nom[y.pk])])
        self.assertEqual([sorted(nom[m.pk] for m in x["azolar"]) for x in g], [["A", "B"]])

    def test_topish_va_muddat(self):
        yangi = M(10, "elektr", "Svet yo'q, transformator ishlamayapti", kun=0)
        eski = M(1, "elektr", "Transformator ishlamayapti, svet yoq", kun=-70)
        yangiroq = M(2, "elektr", "Transformator ishlamayapti svet yo'q uchinchi kun", kun=-5)
        top = d.topish(yangi, [eski, yangiroq], MATN, hozir=T0)
        self.assertEqual([m.pk for _, _, m in top], [2])

    def test_klasterlash(self):
        ms = [
            M(1, "suv", "Ichimlik suvi kelmayapti", kun=0),
            M(2, "suv", "Ichimlik suv kelmayapti uch kundan beri", kun=1),
            M(3, "suv", "Ichimlik suvi kelmayapti, yordam bering", kun=2),
            M(4, "yol", "Yo'lda katta chuqur bor", kun=0),
        ]
        g = d.klasterlash(ms, MATN)
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0]["asosiy"].pk, 1)
        self.assertEqual({m.pk for m in g[0]["azolar"]}, {1, 2, 3})


class PrioritetTest(TestCase):
    def test_chegaralar(self):
        r = p.hisobla("sport", "maydon kerak", 0, 1, 0)
        self.assertEqual(r["daraja"], "past")
        self.assertLess(r["ball"], 35)
        r = p.hisobla("gaz", "Ko'chada gaz hidi kelyapti", dublikat_soni=5, oilalar=60, kutish_kun=20)
        self.assertEqual(r["ball"], 100)
        self.assertEqual(r["daraja"], "favqulodda")
        self.assertEqual(r["xavf"], "gaz hidi")

    def test_xavf_sozi_turni_oshiradi(self):
        oddiy = p.hisobla("kanal", "kanalizatsiya to'lib qoldi")["qismlar"]["tur"]
        xavf = p.hisobla("kanal", "Lyuk ochiq, qopqog'i yo'q, bola tushib ketishi mumkin")["qismlar"]["tur"]
        self.assertEqual(xavf, 30)
        self.assertLess(oddiy, xavf)

    def test_xavf_kamida_favqulodda(self):
        r = p.hisobla("gaz", "Ko'chada gaz hidi kelyapti")  # yangi, takrorlanmagan
        self.assertEqual((r["ball"], r["daraja"]), (80, "favqulodda"))
        self.assertLess(p.hisobla("gaz", "Gaz hidi", ochiq=False)["ball"], 80)

    def test_yopilgan_kutmaydi(self):
        self.assertEqual(p.hisobla("yol", kutish_kun=30, ochiq=False)["qismlar"]["kutish"], 0)
        self.assertEqual(p.hisobla("yol", kutish_kun=30)["qismlar"]["kutish"], 25)

    def test_monoton(self):
        b = [p.hisobla("suv", dublikat_soni=n)["ball"] for n in range(7)]
        self.assertEqual(b, sorted(b))
        self.assertEqual(b[5], b[6])  # 5 tadan keyin to'yinadi

    def test_daraja(self):
        self.assertEqual(p.daraja(80)[0], "favqulodda")
        self.assertEqual(p.daraja(79)[0], "yuqori")
        self.assertEqual(p.daraja(35)[0], "orta")
        self.assertEqual(p.daraja(34)[0], "past")
