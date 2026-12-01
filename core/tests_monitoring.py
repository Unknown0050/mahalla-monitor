"""3-bosqich: qonuniy muddatlar, eskalatsiya, fuqaro bahosi, daftar qoidalari, infratuzilma pasporti,
xarita, kunlik hisobot va rozilik — integratsiya testlari."""
import shutil
import tempfile
from datetime import date, timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import DaftarTavsiya, User
from core import yettilik as yt
from core.models import InfraHolat, Kocha, Mahalla
from murojaat import services
from murojaat.models import Harakat, Murojaat
from telegram_bot import bot
from telegram_bot.models import TelegramProfil
from telegram_bot.tests import FakeTelegram, cb

P = "Mahalla2026!"
MEDIA = tempfile.mkdtemp()


def yil_oldin(n):
    b = timezone.localdate()
    return b.replace(year=b.year - n)


@override_settings(MEDIA_ROOT=MEDIA, TELEGRAM_BOT_TOKEN="", TELEGRAM_SYNC=True)
class MonitoringTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mah = Mahalla.objects.create(nomi="Sinov", tuman="Yunusobod tumani")
        cls.boshqa = Mahalla.objects.create(nomi="Boshqa", tuman="Yunusobod tumani")

        def odam(username, mahalla=None, **kw):
            return User.objects.create_user(username, password=P, first_name=username.title(), last_name="Testov",
                                            mahalla=mahalla or cls.mah, rozilik_vaqt=timezone.now(), **kw)

        cls.rais = odam("rais", rol=User.Rol.XODIM, lavozim="rais")
        cls.ijtimoiy = odam("ijtimoiy", rol=User.Rol.XODIM, lavozim="ijtimoiy")
        cls.profil = odam("profil", rol=User.Rol.XODIM, lavozim="profil")
        cls.begona_rais = odam("begona_rais", mahalla=cls.boshqa, rol=User.Rol.XODIM, lavozim="rais")
        cls.k1 = Kocha.objects.create(mahalla=cls.mah, nomi="Bodomzor yo'li", xonadon=80, lat=41.35, lon=69.29)
        cls.f1 = odam("ali", manzil="Bodomzor yo'li, 3-uy", jins="e", tugilgan_sana=yil_oldin(40))
        cls.f2 = odam("vali", manzil="Bodomzor yo'li, 5-uy", jins="e", tugilgan_sana=yil_oldin(25))
        cls.ayol_yosh = odam("dilnoza", jins="a", tugilgan_sana=yil_oldin(26))
        cls.ayol = odam("malika", jins="a", tugilgan_sana=yil_oldin(38))

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def kir(self, u):
        self.client.force_login(u)

    def yarat(self, u=None, kat="suv", turi="ariza", **kw):
        return services.yarat(u or self.f1, kat, kw.pop("sarlavha", "Suv kelmayapti uch kundan beri"),
                              kw.pop("matn", "Ko'chada suv yo'q"), (u or self.f1).manzil, turi=turi, **kw)[0]

    # ----------------------------------------------------------- muddatlar
    def test_ish_kuni(self):
        juma = date(2026, 11, 13)
        self.assertEqual(juma.weekday(), 4)
        self.assertEqual(yt.ish_kuni_qosh(juma, 3), date(2026, 11, 18))  # dushanba, seshanba, chorshanba

    def test_qonuniy_muddat_va_kocha(self):
        bugun = timezone.localdate()
        a = self.yarat()
        t = self.yarat(turi="taklif", kat="obod", sarlavha="Bog'ga skameyka qo'yish taklifi")
        self.assertEqual(a.nazorat_muddati, bugun + timedelta(days=15))
        self.assertEqual(t.nazorat_muddati, bugun + timedelta(days=30))
        self.assertEqual(a.kocha, self.k1)  # manzildan aniqlandi
        self.assertFalse(a.muddati_otgan)

    def test_uzaytirish(self):
        m = self.yarat()
        eski = m.nazorat_muddati
        self.assertFalse(services.uzaytir(m, self.rais, 10, "qisqa"))
        self.kir(self.rais)
        self.client.post(m.get_absolute_url(), {"amal": "uzaytir", "kun": 20, "sabab": "Suv ta'minoti korxonasi javobi kutilmoqda"})
        m.refresh_from_db()
        self.assertEqual(m.nazorat_muddati, eski + timedelta(days=20))
        self.assertTrue(m.uzaytirilgan)
        self.assertTrue(Harakat.objects.filter(murojaat=m, matn__contains="uzaytirildi", muallif=self.rais).exists())
        self.assertFalse(services.uzaytir(m, self.rais, 5, "Yana bir marta uzaytirish kerak"))  # faqat bir marta
        self.assertNotContains(self.client.get(m.get_absolute_url()), 'value="uzaytir"')

    def test_eskalatsiya(self):
        bugun = timezone.localdate()
        yaqin = self.yarat()
        otgan = self.yarat(kat="yol", sarlavha="Yo'lda katta chuqur paydo bo'ldi")
        uzoq = self.yarat(kat="gaz", sarlavha="Gaz bosimi past, isitish ishlamayapti")
        Murojaat.objects.filter(pk=yaqin.pk).update(nazorat_muddati=bugun + timedelta(days=1))
        Murojaat.objects.filter(pk=otgan.pk).update(nazorat_muddati=bugun - timedelta(days=1))
        Murojaat.objects.filter(pk=uzoq.pk).update(nazorat_muddati=bugun - timedelta(days=10))
        r = services.muddat_nazorati()
        self.assertEqual((r["ogohlantirish"], r["rais"]), (1, 2))
        self.assertEqual(r["hokimlik"], 1)
        for x in (yaqin, otgan, uzoq):
            x.refresh_from_db()
        self.assertTrue(yaqin.ogohlantirildi)
        self.assertEqual(otgan.eskalatsiya, 1)
        self.assertEqual((uzoq.eskalatsiya, uzoq.yuqori_organ), (2, "hokimlik"))
        self.assertTrue(uzoq.harakatlar.filter(matn__startswith="Hokimlik nazoratiga").exists())
        self.assertEqual(services.muddat_nazorati(), {"ogohlantirish": 0, "rais": 0, "hokimlik": 0})  # takrorlanmaydi
        # xodim formasi saqlanganda tashqi tashkilot belgisi o'chib ketmaydi
        self.kir(self.rais)
        self.client.post(uzoq.get_absolute_url(), {"amal": "xodim", "holat": "bajar", "ustuvorlik": 2, "masul": self.rais.pk,
                                                   "yuqori_organ": "hokimlik", "tashqi_raqam": "VQ-123", "izoh": ""})
        uzoq.refresh_from_db()
        self.assertEqual((uzoq.yuqori_organ, uzoq.tashqi_raqam), ("hokimlik", "VQ-123"))
        self.assertEqual(self.client.get(reverse("murojaat:boshqaruv") + "?belgi=hokimlik").context["page"].paginator.count, 1)

    # ----------------------------------------------------------- fuqaro bahosi
    def test_fuqaro_tasdiqlaydi(self):
        m = self.yarat()
        services.holat_ozgartir(m, self.rais, "hal", "Quvur almashtirildi")
        m.refresh_from_db()
        self.assertTrue(m.baho_kutilmoqda)
        self.kir(self.f2)  # boshqa fuqaro baho bera olmaydi
        self.assertFalse(services.fuqaro_baho(m, self.f2, True))
        self.kir(self.f1)
        self.assertContains(self.client.get(reverse("kabinet")), "haqiqatan hal bo")
        self.client.post(m.get_absolute_url(), {"amal": "baho", "hal": "1"})
        m.refresh_from_db()
        self.assertEqual((m.fuqaro_baho, m.holat), ("hal", "hal"))
        self.assertFalse(services.fuqaro_baho(m, self.f1, False))  # ikkinchi marta baho yo'q

    def test_hal_bolmadi_qayta_ochiladi(self):
        m = self.yarat()
        services.holat_ozgartir(m, self.rais, "hal")
        m.refresh_from_db()
        self.kir(self.f1)
        self.client.post(m.get_absolute_url(), {"amal": "baho", "hal": "0", "izoh": "Suv hali ham yo'q"})
        m.refresh_from_db()
        self.assertEqual((m.holat, m.fuqaro_baho, m.qayta_ochilgan), ("korib", "hal_emas", 1))
        self.assertEqual(m.nazorat_muddati, yt.ish_kuni_qosh(timezone.localdate(), 3))
        self.assertIsNone(m.hal_qilingan)
        # qayta yopilsa — fuqaro yana baho beradi
        services.holat_ozgartir(m, self.rais, "hal")
        m.refresh_from_db()
        self.assertEqual(m.fuqaro_baho, "")
        self.assertTrue(m.baho_kutilmoqda)

    def test_jamoaviy_murojaat_qayta_ochilishi(self):
        a = self.yarat(lat=41.35, lon=69.29)
        b = self.yarat(self.f2, lat=41.35, lon=69.29)
        services.birlashtir(a, b, self.rais)
        services.holat_ozgartir(a, self.rais, "hal")
        b.refresh_from_db()
        self.assertEqual(b.holat, "hal")
        a.refresh_from_db()
        self.assertEqual(a.jamoaviy_tasdiq(), {"jami": 2, "hal": 0, "hal_emas": 0, "kutmoqda": 2})
        services.fuqaro_baho(b, self.f2, False)  # dublikat muallifi rozi emas
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual((a.holat, b.holat), ("korib", "korib"))
        self.assertTrue(a.harakatlar.filter(matn__startswith="Qayta ochildi").exists())

    # ----------------------------------------------------------- daftarlar
    def _taklif(self, f, daftar, **extra):
        self.kir(self.ijtimoiy)
        return self.client.post(reverse("daftar_taklif", args=[f.pk]),
                                {"daftar": daftar, "amal": "kiritish", "asos": "Xonadon o'rganildi, oila og'ir ahvolda", **extra}, follow=True)

    def test_daftar_mezonlari(self):
        self._taklif(self.f1, "yoshlar_daftari")  # 40 yosh
        self.assertFalse(DaftarTavsiya.objects.filter(fuqaro=self.f1, daftar="yoshlar_daftari").exists())
        r = self._taklif(self.ayol_yosh, "ayollar_daftari")  # 26 yosh
        self.assertContains(r, "Yoshlar daftari")
        self.assertFalse(DaftarTavsiya.objects.filter(fuqaro=self.ayol_yosh).exists())
        self._taklif(self.f1, "ayollar_daftari")  # erkak
        self.assertFalse(DaftarTavsiya.objects.filter(fuqaro=self.f1, daftar="ayollar_daftari").exists())
        self._taklif(self.ayol, "ayollar_daftari")
        t = DaftarTavsiya.objects.get(fuqaro=self.ayol, daftar="ayollar_daftari")
        self.assertEqual(t.muddat, yt.ish_kuni_qosh(timezone.localdate(), 9))

    def test_temir_daftar_muddati(self):
        self._taklif(self.f1, "temir_daftar")  # ijtimoiy xodim bahosisiz
        self.assertFalse(DaftarTavsiya.objects.filter(fuqaro=self.f1).exists())
        self._taklif(self.f1, "temir_daftar", ijtimoiy_baho="Oilada ishlaydigan a'zo yo'q, uch farzand, uy ta'mirtalab", shoshilinch="1")
        t = DaftarTavsiya.objects.get(fuqaro=self.f1, daftar="temir_daftar")
        self.assertTrue(t.shoshilinch)
        self.assertEqual(t.muddat, timezone.localdate() + timedelta(days=1))
        DaftarTavsiya.objects.filter(pk=t.pk).update(muddat=timezone.localdate() - timedelta(days=1))
        self.kir(self.rais)
        self.assertEqual(self.client.get(reverse("kabinet")).context["daftar_otgan"], 1)

    def test_ijtimoiy_reyestr_hujjat_bilan(self):
        self._taklif(self.f2, "kam_taminlangan")  # ma'lumotnomasiz
        self.f2.refresh_from_db()
        self.assertFalse(self.f2.kam_taminlangan)
        self._taklif(self.f2, "kam_taminlangan", hujjat_raqami="№ 123456, 10.11.2026")
        self.f2.refresh_from_db()
        self.assertTrue(self.f2.kam_taminlangan)  # rais qarorisiz, hujjat bilan qayd etildi
        t = DaftarTavsiya.objects.get(fuqaro=self.f2, daftar="kam_taminlangan")
        self.assertEqual((t.holat, t.qaror_turi), ("tasdiqlandi", "hujjat"))
        self.assertIn("Ijtimoiy reyestr", self.f2.toifalar)

    # ----------------------------------------------------------- pasport, xarita, hisobot
    def test_pasport(self):
        InfraHolat.objects.create(kocha=self.k1, xizmat="suv", qamrov=60, baho="qoniqarli")
        self.yarat()
        self.kir(self.rais)
        r = self.client.get(reverse("pasport"))
        suv = next(s for s in r.context["xulosa"] if s["x"] == "suv")
        self.assertEqual((suv["foiz"], suv["yetishmaydi"]), (75, 20))
        self.assertContains(r, "1 murojaat")
        # yangi ko'cha va tahrir
        r = self.client.post(reverse("pasport"), {"amal": "kocha_qosh", "nomi": "Yangi ko'cha", "xonadon": "40"})
        k = Kocha.objects.get(nomi="Yangi ko'cha")
        self.client.post(reverse("kocha_tahrir", args=[k.pk]), {"xonadon": 40, "aholi": 180, "gaz-bor": "1", "gaz-qamrov": "50", "gaz-baho": "yaxshi"})
        h = InfraHolat.objects.get(kocha=k, xizmat="gaz")
        self.assertEqual(h.qamrov, 40)  # xonadondan oshmaydi
        self.assertEqual(h.yangilagan, self.rais)
        # boshqa mahalla raisi tahrirlay olmaydi
        self.kir(self.begona_rais)
        self.assertEqual(self.client.get(reverse("kocha_tahrir", args=[k.pk])).status_code, 404)
        # fuqaro kirmaydi
        self.kir(self.f1)
        self.assertEqual(self.client.get(reverse("pasport")).status_code, 302)

    def test_xarita_maxfiylik(self):
        ochiq = self.yarat(lat=41.351, lon=69.291)
        kochadan = self.yarat(kat="yol", sarlavha="Yo'lda chuqur, mashinalar shikastlanmoqda")  # joylashuvsiz → ko'cha nuqtasi
        maxfiy = self.yarat(kat="zoravonlik", sarlavha="Maxfiy holat haqida", lat=41.352, lon=69.292)
        self.kir(self.rais)
        d = self.client.get(reverse("xarita_data") + "?holat=hammasi").json()["murojaatlar"]
        ids = {x["id"]: x for x in d}
        self.assertIn(ochiq.pk, ids)
        self.assertTrue(ids[kochadan.pk]["taxminiy"])
        self.assertEqual(ids[kochadan.pk]["lat"], self.k1.lat)
        self.assertNotIn(maxfiy.pk, ids)  # maxfiy murojaat xaritaga chiqmaydi
        self.assertEqual(self.client.get(reverse("xarita")).status_code, 200)
        self.kir(self.begona_rais)
        self.assertEqual(self.client.get(reverse("xarita_data")).json()["murojaatlar"], [])

    def test_kunlik_hisobot(self):
        m = self.yarat()
        Murojaat.objects.filter(pk=m.pk).update(nazorat_muddati=timezone.localdate() - timedelta(days=10))
        self.kir(self.rais)
        r = self.client.get(reverse("hisobot"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["k"]["yangi"], 1)
        self.assertEqual(r.context["k"]["hokimlik"], 1)  # sahifa ochilganda eskalatsiya bajarildi
        r = self.client.get(reverse("hisobot") + "?format=csv")
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        matn = r.content.decode("utf-8-sig")
        self.assertIn("Hokimlik nazoratida;1", matn)
        self.assertIn(m.raqam, matn)
        self.kir(self.f1)
        self.assertEqual(self.client.get(reverse("hisobot")).status_code, 302)

    def test_maxfiylik_va_rozilik(self):
        self.assertEqual(self.client.get(reverse("maxfiylik")).status_code, 200)
        eski = User.objects.create_user("eski", password=P, mahalla=self.mah)
        self.kir(eski)
        self.assertContains(self.client.get(reverse("kabinet")), "Roziman")
        self.client.post(reverse("rozilik"))
        eski.refresh_from_db()
        self.assertIsNotNone(eski.rozilik_vaqt)
        self.assertNotContains(self.client.get(reverse("kabinet")), "Roziman")


@override_settings(TELEGRAM_BOT_TOKEN="test-token", TELEGRAM_BOT_USERNAME="mahalla_test_bot", TELEGRAM_SYNC=True,
                   SITE_URL="https://mahalla.example.uz", MEDIA_ROOT=MEDIA)
class BotBahoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mah = Mahalla.objects.create(nomi="Sinov", tuman="Yunusobod tumani")
        cls.f = User.objects.create_user("ali", password=P, mahalla=cls.mah, first_name="Ali")
        cls.rais = User.objects.create_user("rais", password=P, mahalla=cls.mah, rol=User.Rol.XODIM, lavozim="rais")

    def setUp(self):
        self.tg = FakeTelegram()
        p = mock.patch("telegram_bot.api.call", self.tg)
        p.start()
        self.addCleanup(p.stop)
        TelegramProfil.objects.create(user=self.f, chat_id=40)

    def test_bot_orqali_baho(self):
        m = services.yarat(self.f, "suv", "Suv kelmayapti uch kundan beri", "Ko'chada suv yo'q")[0]
        services.holat_ozgartir(m, self.rais, "hal", "Quvur almashtirildi")
        self.assertIn(f"b:{m.pk}:0", self.tg.callbacklar(40))  # bildirishnomada baho tugmalari
        bot.handle_update(cb(40, f"b:{m.pk}:0"))
        m.refresh_from_db()
        self.assertEqual((m.holat, m.qayta_ochilgan), ("korib", 1))
        self.assertIn("qayta ochildi", self.tg.oxirgi(40))
