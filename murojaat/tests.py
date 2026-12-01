"""2-bosqich: dublikat murojaatlarni birlashtirish va ustuvorlik bali — integratsiya testlari."""
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from accounts.models import User
from core.models import Mahalla
from telegram_bot import bot
from telegram_bot.models import TelegramProfil
from telegram_bot.tests import FakeTelegram, cb, msg

from . import services
from .models import Harakat, Murojaat

P = "Mahalla2026!"
MEDIA = tempfile.mkdtemp()
LAT, LON = 41.3500, 69.2900


@override_settings(MEDIA_ROOT=MEDIA, TELEGRAM_BOT_TOKEN="", TELEGRAM_SYNC=True)
class DublikatTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mah = Mahalla.objects.create(nomi="Sinov", tuman="Yunusobod tumani")
        cls.boshqa_mah = Mahalla.objects.create(nomi="Boshqa", tuman="Yunusobod tumani")

        def odam(username, **kw):
            u = User.objects.create_user(username, password=P, first_name=username.title(), last_name="Testov",
                                         mahalla=kw.pop("mahalla", cls.mah), **kw)
            return u

        cls.rais = odam("rais", rol=User.Rol.XODIM, lavozim="rais")
        cls.hokim = odam("hokim", rol=User.Rol.XODIM, lavozim="hokim")
        cls.soliq = odam("soliq", rol=User.Rol.XODIM, lavozim="soliq")
        cls.f1 = odam("ali", manzil="Bodomzor, 1-uy")
        cls.f2 = odam("vali", manzil="Bodomzor, 3-uy")
        cls.f3 = odam("sami", manzil="Bodomzor, 5-uy")
        cls.f4 = odam("begona", mahalla=cls.boshqa_mah)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def kir(self, u):
        self.client.force_login(u)

    def yarat(self, u, kat="suv", sarlavha="Ko'chamizda ichimlik suvi kelmayapti", matn="Uch kundan beri suv yo'q",
              lat=LAT, lon=LON, **kw):
        return services.yarat(u, kat, sarlavha, matn, u.manzil, lat=lat, lon=lon, **kw)[0]

    # ----------------------------------------------------------- fuqaro oqimi
    def test_fuqaroga_taklif_va_qoshilish(self):
        a = self.yarat(self.f1, tasir_oila=10)
        ball_oldin = a.ustuvorlik_bali
        self.kir(self.f2)
        r = self.client.post(reverse("murojaat:yangi"), {
            "kategoriya": "suv", "sarlavha": "Suv kelmayapti, ichimlik suvi yo'q", "matn": "Ko'chada suv yo'q",
            "manzil": "", "ustuvorlik": 2, "lat": LAT + 0.0001, "lon": LON, "tasir_oila": 1})
        b = Murojaat.objects.latest("pk")
        self.assertEqual((b.lat, b.muallif), (LAT + 0.0001, self.f2))
        self.assertRedirects(r, reverse("murojaat:oxshash", args=[b.pk]))
        sahifa = self.client.get(reverse("murojaat:oxshash", args=[b.pk])).content.decode()
        self.assertIn(escape(a.sarlavha), sahifa)
        self.assertNotIn(self.f1.first_name, sahifa)       # boshqa murojaatchining ismi ko'rinmaydi
        self.assertNotIn(a.matn, sahifa)                     # matni ham
        self.client.post(reverse("murojaat:oxshash", args=[b.pk]), {"asosiy": a.pk})
        b.refresh_from_db()
        a.refresh_from_db()
        self.assertEqual(b.asosiy, a)
        self.assertIn(self.f2, a.qollab.all())
        self.assertGreater(a.ustuvorlik_bali, ball_oldin)
        self.assertIn("birlashtirildi", self.client.get(b.get_absolute_url()).content.decode())
        # f2 asosiy murojaatni ochib ko'ra olmaydi
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 404)

    def test_taklif_idor_himoyasi(self):
        a = self.yarat(self.f1)
        uzoq = self.yarat(self.f3, lat=LAT + 0.01)           # ~1 km — nomzod emas
        b = self.yarat(self.f2)
        self.kir(self.f2)
        r = self.client.post(reverse("murojaat:oxshash", args=[b.pk]), {"asosiy": uzoq.pk})
        self.assertEqual(r.status_code, 404)
        b.refresh_from_db()
        self.assertIsNone(b.asosiy)
        # boshqa fuqaroning murojaati bo'yicha sahifa ochilmaydi
        self.kir(self.f3)
        self.assertEqual(self.client.get(reverse("murojaat:oxshash", args=[b.pk])).status_code, 404)
        self.assertTrue(a.pk)

    def test_taklif_chegaralari(self):
        self.yarat(self.f1)
        # boshqa mahalla — taklif yo'q
        self.assertEqual(services.fuqaroga_taklif(self.yarat(self.f4)), [])
        # boshqa masala — taklif yo'q
        self.assertEqual(services.fuqaroga_taklif(self.yarat(self.f2, kat="gaz")), [])
        # shaxsiy / maxfiy masalalar dublikat sifatida ko'rilmaydi
        self.yarat(self.f1, kat="kredit", sarlavha="Kredit olmoqchiman", matn="Tadbirkorlik uchun kredit", lat=None, lon=None)
        k2 = self.yarat(self.f2, kat="kredit", sarlavha="Kredit olmoqchiman", matn="Tadbirkorlik uchun kredit", lat=None, lon=None)
        self.assertEqual(services.fuqaroga_taklif(k2), [])
        self.assertEqual(services.oxshashlar(k2), [])
        z = self.yarat(self.f2, kat="zoravonlik", sarlavha="Maxfiy", matn="Maxfiy holat", lat=None, lon=None)
        self.assertEqual(services.fuqaroga_taklif(z), [])

    # ----------------------------------------------------------- xodim
    def test_holat_dublikatlarga_tarqaladi(self):
        a = self.yarat(self.f1)
        b = self.yarat(self.f2)
        services.birlashtir(a, b, self.rais)
        self.kir(self.rais)
        self.client.post(a.get_absolute_url(), {"amal": "xodim", "holat": "hal", "ustuvorlik": 2,
                                                "masul": self.rais.pk, "yuqori_organ": "", "izoh": "Quvur almashtirildi"})
        b.refresh_from_db()
        self.assertEqual(b.holat, "hal")
        self.assertIsNotNone(b.hal_qilingan)
        h = b.harakatlar.latest("pk")
        self.assertEqual(h.yangi_holat, "hal")
        self.assertIn(a.raqam, h.matn)
        self.assertIn("Quvur almashtirildi", h.matn)
        # dublikatda boshqaruv formasi yo'q, holatni service ham o'zgartirmaydi
        r = self.client.get(b.get_absolute_url())
        self.assertNotContains(r, 'value="xodim"')
        self.assertFalse(services.holat_ozgartir(b, self.rais, "korib"))

    def test_xodim_birlashtiradi_va_ajratadi(self):
        a = self.yarat(self.f1)
        b = self.yarat(self.f2)
        self.kir(self.rais)
        r = self.client.get(b.get_absolute_url())
        self.assertContains(r, "O'xshash murojaatlar")
        self.assertContains(r, a.raqam)
        r = self.client.post(b.get_absolute_url(), {"amal": "birlashtir", "boshqa": a.pk})
        b.refresh_from_db()
        self.assertEqual(b.asosiy, a)                         # eskirog'i asosiy bo'ldi
        self.assertRedirects(r, a.get_absolute_url())
        self.assertContains(self.client.get(a.get_absolute_url()), "Birlashtirilgan murojaatlar")
        self.assertTrue(Harakat.objects.filter(murojaat=a, matn__contains=b.raqam).exists())
        self.client.post(a.get_absolute_url(), {"amal": "ajrat", "bola": b.pk})
        b.refresh_from_db()
        self.assertIsNone(b.asosiy)
        self.assertNotIn(self.f2, a.qollab.all())

    def test_birlashtirish_ruxsati(self):
        a = self.yarat(self.f1)   # suv → hokim yordamchisi emas, rais/hokimga boradi (mas'ul aniqlanadi)
        b = self.yarat(self.f2)
        self.kir(self.soliq)      # mas'ul ham, rais ham emas
        self.client.post(a.get_absolute_url(), {"amal": "birlashtir", "boshqa": b.pk})
        self.assertFalse(Murojaat.objects.filter(asosiy__isnull=False).exists())
        # boshqa mahalla murojaatini birlashtirib bo'lmaydi
        c = self.yarat(self.f4)
        self.kir(self.rais)
        r = self.client.post(a.get_absolute_url(), {"amal": "birlashtir", "boshqa": c.pk})
        self.assertEqual(r.status_code, 404)
        self.assertFalse(services.birlashtir(a, c, self.rais))

    def test_dublikatlar_sahifasi(self):
        a = self.yarat(self.f1)
        b = self.yarat(self.f2)
        c = self.yarat(self.f3, kat="yoritish", sarlavha="Chiroq yonmayapti", matn="Kechasi qorong'i", lat=LAT + 0.02)
        self.kir(self.rais)
        r = self.client.get(reverse("murojaat:dublikatlar"))
        self.assertContains(r, a.raqam)
        self.assertContains(r, b.raqam)
        self.assertNotContains(r, c.raqam)
        self.client.post(reverse("murojaat:dublikatlar"), {"asosiy": a.pk, "azo": [a.pk, b.pk]})
        b.refresh_from_db()
        self.assertEqual(b.asosiy, a)
        self.assertNotContains(self.client.get(reverse("murojaat:dublikatlar")), b.raqam)

    def test_boshqaruv_ball_boyicha(self):
        oddiy = self.yarat(self.f1, kat="obod", sarlavha="Bog'ga skameyka kerak", matn="Skameyka yo'q", lat=None, lon=None)
        xavf = self.yarat(self.f2, kat="gaz", sarlavha="Gaz hidi kelyapti", matn="Ko'chada gaz hidi", lat=None, lon=None, tasir_oila=30)
        eski = self.yarat(self.f3, kat="yol", sarlavha="Yo'lda chuqur", matn="Chuqur bor", lat=None, lon=None)
        Murojaat.objects.filter(pk=eski.pk).update(yaratilgan=timezone.now() - timedelta(days=14))
        self.kir(self.rais)
        r = self.client.get(reverse("murojaat:boshqaruv"))
        tartib = [m.pk for m in r.context["page"]]
        self.assertEqual(tartib[0], xavf.pk)
        self.assertLess(tartib.index(eski.pk), tartib.index(oddiy.pk))  # kutish muddati ballni oshirdi
        xavf.refresh_from_db()
        self.assertEqual(xavf.ball_hisobla()["xavf"], "gaz hidi")
        self.assertEqual(xavf.ustuvorlik_daraja, "favqulodda")
        # panel ham ball bo'yicha
        self.assertEqual(self.client.get(reverse("kabinet")).context["navbat"][0].pk, xavf.pk)

    def test_ball_takrorlanish_bilan_oshadi(self):
        a = self.yarat(self.f1)
        ballar = [a.ustuvorlik_bali]
        for u in (self.f2, self.f3):
            services.birlashtir(a, self.yarat(u), self.rais)
            a.refresh_from_db()
            ballar.append(a.ustuvorlik_bali)
        self.assertEqual(ballar, sorted(ballar))
        self.assertGreater(ballar[-1], ballar[0])


@override_settings(TELEGRAM_BOT_TOKEN="test-token", TELEGRAM_BOT_USERNAME="mahalla_test_bot", TELEGRAM_SYNC=True,
                   SITE_URL="https://mahalla.example.uz", MEDIA_ROOT=MEDIA)
class BotDublikatTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mah = Mahalla.objects.create(nomi="Sinov", tuman="Yunusobod tumani")
        cls.f1 = User.objects.create_user("ali", password=P, mahalla=cls.mah, first_name="Ali")
        cls.f2 = User.objects.create_user("vali", password=P, mahalla=cls.mah, first_name="Vali")
        cls.rais = User.objects.create_user("rais", password=P, mahalla=cls.mah, rol=User.Rol.XODIM, lavozim="rais")

    def setUp(self):
        self.tg = FakeTelegram()
        p = mock.patch("telegram_bot.api.call", self.tg)
        p.start()
        self.addCleanup(p.stop)
        TelegramProfil.objects.create(user=self.f2, chat_id=30)

    def test_bot_joylashuv_va_dublikat_taklifi(self):
        a = services.yarat(self.f1, "yoritish", "Ko'cha chiroqlari yonmayapti", "Kechasi qorong'i", lat=LAT, lon=LON)[0]
        bot.handle_update(msg(30, "Ko'chada chiroq yonmayapti"))
        bot.handle_update(cb(30, "k:yoritish"))
        bot.handle_update(cb(30, "m:matn"))
        bot.handle_update(msg(30, location={"latitude": LAT + 0.0001, "longitude": LON}))
        bot.handle_update(msg(30, bot.B_OTKAZ))
        bot.handle_update(cb(30, "m:ok"))
        b = Murojaat.objects.latest("pk")
        self.assertEqual((b.muallif, round(b.lat, 4)), (self.f2, round(LAT + 0.0001, 4)))
        self.assertIn("allaqachon bor", self.tg.oxirgi(30))
        self.assertNotIn("Ali", self.tg.oxirgi(30))
        self.assertIn(f"d:{b.pk}:{a.pk}", self.tg.callbacklar(30))
        # ro'yxatda bo'lmagan murojaatga ulab bo'lmaydi
        boshqa = services.yarat(self.f1, "gaz", "Gaz yo'q", "Gaz bosimi past")[0]
        bot.handle_update(cb(30, f"d:{b.pk}:{boshqa.pk}"))
        b.refresh_from_db()
        self.assertIsNone(b.asosiy)
        bot.handle_update(cb(30, f"d:{b.pk}:{a.pk}"))
        b.refresh_from_db()
        self.assertEqual(b.asosiy, a)
        self.assertIn("qo'shildi", self.tg.oxirgi(30))
