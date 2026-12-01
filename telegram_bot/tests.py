"""Telegram bot testlari: Telegram API taqlid qilinadi, haqiqiy tarmoqqa ulanilmaydi."""
import shutil
import tempfile
from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import DaftarTavsiya, User
from murojaat.models import Murojaat

from . import bot
from .eslatma import kunlik
from .models import TelegramProfil, TgUlashKodi

P = "Mahalla2026!"
MEDIA = tempfile.mkdtemp()


class FakeTelegram:
    def __init__(self):
        self.calls = []
        self.n = 100

    def __call__(self, method, _http_timeout=15, **params):
        self.calls.append((method, params))
        if method in ("sendMessage", "editMessageText"):
            self.n += 1
            return {"message_id": self.n}
        return True

    def matnlar(self, chat=None):
        return [p.get("text", "") for m, p in self.calls if m in ("sendMessage", "editMessageText") and (chat is None or p.get("chat_id") == chat)]

    def oxirgi(self, chat=None):
        t = self.matnlar(chat)
        return t[-1] if t else ""

    def callbacklar(self, chat=None):
        out = []
        for m, p in self.calls:
            if m in ("sendMessage", "editMessageText") and (chat is None or p.get("chat_id") == chat):
                for row in (p.get("reply_markup") or {}).get("inline_keyboard", []):
                    out += [b.get("callback_data") for b in row if b.get("callback_data")]
        return out

    def alertlar(self):
        return [p.get("text") for m, p in self.calls if m == "answerCallbackQuery" and p.get("show_alert")]


def msg(chat, text=None, **extra):
    m = {"message_id": 1, "chat": {"id": chat, "type": "private"}, "from": {"id": chat, "username": f"u{chat}"}}
    if text is not None:
        m["text"] = text
    m.update(extra)
    return {"update_id": 1, "message": m}


def cb(chat, data, msg_id=55):
    return {"update_id": 2, "callback_query": {"id": "cb1", "data": data, "from": {"id": chat},
                                               "message": {"message_id": msg_id, "chat": {"id": chat, "type": "private"}}}}


@override_settings(TELEGRAM_BOT_TOKEN="test-token", TELEGRAM_BOT_USERNAME="mahalla_test_bot", TELEGRAM_SYNC=True,
                   SITE_URL="https://mahalla.example.uz", MEDIA_ROOT=MEDIA)
class BotTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        with mock.patch("telegram_bot.api.call", FakeTelegram()):
            call_command("namuna", verbosity=0)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.tg = FakeTelegram()
        p = mock.patch("telegram_bot.api.call", self.tg)
        p.start()
        self.addCleanup(p.stop)
        fy = mock.patch("telegram_bot.api.fayl_yukla", return_value=None)
        fy.start()
        self.addCleanup(fy.stop)

    def ula(self, username, chat):
        return TelegramProfil.objects.create(user=User.objects.get(username=username), chat_id=chat)

    # ------------------------------------------------------------ ulash
    def test_ulanmagan_foydalanuvchi(self):
        bot.handle_update(msg(1, "/start"))
        self.assertIn("telefon raqamingizni ulashing", self.tg.oxirgi(1))
        klav = self.tg.calls[-1][1]["reply_markup"]["keyboard"][0][0]
        self.assertTrue(klav.get("request_contact"))

    def test_telefon_orqali_ulash(self):
        f = User.objects.get(username="fuqaro")
        tel = "998" + "".join(c for c in f.telefon if c.isdigit())[-9:]
        # birovning kontakti qabul qilinmaydi
        bot.handle_update(msg(2, contact={"phone_number": tel, "user_id": 999}))
        self.assertFalse(TelegramProfil.objects.filter(chat_id=2).exists())
        self.assertIn("o'zingizning", self.tg.oxirgi(2))
        # saytda yozilgan, tasdiqlanmagan raqam — raqam bo'yicha ulanmaydi
        bot.handle_update(msg(2, contact={"phone_number": "+" + tel, "user_id": 2}))
        self.assertFalse(TelegramProfil.objects.filter(chat_id=2).exists())
        # raqam tasdiqlangan bo'lsa — ulanadi
        f.telefon_tasdiqlangan = True
        f.save(update_fields=["telefon_tasdiqlangan"])
        bot.handle_update(msg(2, contact={"phone_number": "+" + tel, "user_id": 2}))
        self.assertEqual(TelegramProfil.objects.get(chat_id=2).user, f)
        self.assertIn("ulandi", self.tg.oxirgi(2))
        # xodimning raqami bilan ulanib bo'lmaydi (faqat saytga parol bilan kirib)
        rais = User.objects.get(username="bodomzor_rais")
        rtel = "998" + "".join(c for c in rais.telefon if c.isdigit())[-9:]
        bot.handle_update(msg(3, contact={"phone_number": rtel, "user_id": 3}))
        self.assertFalse(TelegramProfil.objects.filter(chat_id=3).exists())
        self.assertIn("xodim hisobi", self.tg.oxirgi(3))

    def test_saytdan_ulash_havolasi(self):
        self.client.login(username="fuqaro", password=P)
        r = self.client.post(reverse("telegram:ulash"))
        self.assertTrue(r["Location"].startswith("https://t.me/mahalla_test_bot?start="))
        kod = r["Location"].split("start=")[1]
        bot.handle_update(msg(4, f"/start {kod}"))
        self.assertEqual(TelegramProfil.objects.get(chat_id=4).user.username, "fuqaro")
        # kod qayta ishlatilmaydi
        bot.handle_update(msg(5, f"/start {kod}"))
        self.assertFalse(TelegramProfil.objects.filter(chat_id=5).exists())
        self.assertTrue(TgUlashKodi.objects.get(kod=kod).ishlatilgan)
        # profil sahifasida holat ko'rinadi, uzish ishlaydi
        self.assertContains(self.client.get(reverse("profil")), "Ulangan")
        self.client.post(reverse("telegram:uzish"))
        self.assertFalse(TelegramProfil.objects.filter(chat_id=4).exists())

    # ------------------------------------------------------------ murojaat yuborish
    def test_murojaat_yuborish_va_xodimga_xabar(self):
        self.ula("fuqaro", 10)
        self.ula("bodomzor_rais", 20)
        oldin = Murojaat.objects.count()
        bot.handle_update(msg(10, "Kecha kechqurundan beri svet yo'q"))
        self.assertIn("k:elektr", self.tg.callbacklar(10))
        bot.handle_update(cb(10, "k:elektr"))
        self.assertTrue(any("mahalla raisi" in t.lower() for t in self.tg.matnlar(10)[-3:]))
        bot.handle_update(cb(10, "m:matn"))  # yozilgan matnni olish
        bot.handle_update(msg(10, location={"latitude": 41.3456, "longitude": 69.2845}))
        bot.handle_update(msg(10, bot.B_OTKAZ))
        self.assertIn("Murojaatni tekshiring", self.tg.oxirgi(10))
        bot.handle_update(cb(10, "m:ok"))
        self.assertEqual(Murojaat.objects.count(), oldin + 1)
        m = Murojaat.objects.latest("pk")
        self.assertEqual((m.kategoriya, m.yonaltirilgan, m.muallif.username), ("elektr", "rais", "fuqaro"))
        self.assertIn("Joylashuv: 41.34560, 69.28450", m.manzil)
        self.assertIn("Telegram", m.harakatlar.first().matn)
        self.assertIn(m.raqam, self.tg.oxirgi(10))
        # rais darhol xabar oldi, tugmalari bilan
        self.assertIn("yangi murojaat", self.tg.oxirgi(20).lower())
        self.assertIn(f"s:{m.pk}:hal", self.tg.callbacklar(20))
        # qayta bosish ikkinchi murojaat yaratmaydi
        bot.handle_update(cb(10, "m:ok"))
        self.assertEqual(Murojaat.objects.count(), oldin + 1)

    def test_bosqichda_menyu_tugmasi_va_bekor(self):
        self.ula("fuqaro", 11)
        bot.handle_update(msg(11, bot.B_YUBORISH))
        bot.handle_update(cb(11, "r:ijtimoiy"))
        self.assertIn("k:nafaqa", self.tg.callbacklar(11))
        bot.handle_update(msg(11, bot.B_MENING))  # menyu tugmasi bosqichni to'xtatadi
        self.assertEqual(bot.holat(11).holat, "")
        self.assertIn("murojaat", self.tg.oxirgi(11).lower())
        bot.handle_update(msg(11, bot.B_YUBORISH))
        bot.handle_update(msg(11, "/bekor"))
        self.assertIn("Bekor qilindi", self.tg.oxirgi(11))

    # ------------------------------------------------------------ xodim
    def test_xodim_holatni_ozgartiradi_fuqaroga_xabar(self):
        self.ula("fuqaro", 12)
        rais = self.ula("bodomzor_rais", 21).user
        f = User.objects.get(username="fuqaro")
        m = Murojaat.objects.create(muallif=f, mahalla=f.mahalla, kategoriya="suv", sarlavha="Suv kelmayapti uch kundan beri", matn="Quvur yorilib, yerto'lani suv bosdi")
        m.yonaltir(f)
        m.save()
        bot.handle_update(msg(21, bot.B_NAVBAT))
        self.assertIn(m.raqam, self.tg.oxirgi(21))
        bot.handle_update(cb(21, f"s:{m.pk}:hal"))
        m.refresh_from_db()
        self.assertEqual(m.holat, "hal")
        self.assertIsNotNone(m.hal_qilingan)
        self.assertIn("Hal qilindi", self.tg.oxirgi(12))
        # fuqaro izoh qoldiradi -> mas'ulga boradi
        bot.handle_update(cb(12, f"i:{m.pk}"))
        bot.handle_update(msg(12, "Suv hali ham past bosimda kelyapti"))
        self.assertTrue(m.harakatlar.filter(muallif=f, matn__startswith="Suv hali").exists())
        self.assertIn("murojaatchi izoh qoldirdi", self.tg.oxirgi(21))
        # fuqaro holatni o'zgartira olmaydi
        bot.handle_update(cb(12, f"s:{m.pk}:rad"))
        m.refresh_from_db()
        self.assertEqual(m.holat, "hal")
        self.assertTrue(self.tg.alertlar())
        self.assertEqual(m.masul, rais)

    def test_ruxsatlar(self):
        self.ula("minor_rais", 30)
        self.ula("bodomzor_hokim", 31)
        bm = Murojaat.objects.filter(mahalla__nomi="Bodomzor", maxfiy=False).first()
        bot.handle_update(cb(30, f"v:{bm.pk}"))  # boshqa mahalla
        self.assertIn("ruxsatingiz yo'q", self.tg.alertlar()[-1])
        f = User.objects.get(username="fuqaro")
        mx = Murojaat.objects.create(muallif=f, mahalla=f.mahalla, kategoriya="zoravonlik", sarlavha="Maxfiy murojaat matni", matn="x")
        mx.yonaltir(f)
        mx.save()
        bot.handle_update(cb(31, f"v:{mx.pk}"))  # maxfiy: hokim yordamchisi ko'rmaydi
        self.assertIn("ruxsatingiz yo'q", self.tg.alertlar()[-1])
        bot.handle_update(cb(31, f"s:{mx.pk}:hal"))
        mx.refresh_from_db()
        self.assertEqual(mx.holat, "yangi")

    def test_kunlik_eslatma_va_daftar_xabari(self):
        self.ula("bodomzor_rais", 40)
        soat = datetime(2026, 11, 13, 10, 0, tzinfo=ZoneInfo("Asia/Tashkent"))
        self.assertEqual(kunlik(soat.replace(hour=7)), 0)  # belgilangan soatdan oldin
        self.assertEqual(kunlik(soat), 1)
        self.assertIn("ochiq murojaatlar", self.tg.oxirgi(40))
        self.assertEqual(kunlik(soat.replace(hour=15)), 0)  # kuniga bir marta
        # yangi daftar taklifi raisga boradi
        f = User.objects.filter(rol="fuqaro", mahalla__nomi="Bodomzor", temir_daftar=False).first()
        DaftarTavsiya.objects.create(fuqaro=f, daftar="temir_daftar", asos="Oila boquvchisini yo'qotgan",
                                     taklif_berdi=User.objects.get(username="bodomzor_ijtimoiy"))
        self.assertIn("Yangi daftar taklifi", self.tg.oxirgi(40))

    def test_bildirishnomani_ochirish(self):
        p = self.ula("fuqaro", 13)
        bot.handle_update(cb(13, "n:off"))
        p.refresh_from_db()
        self.assertFalse(p.bildirishnoma)
        f = p.user
        m = Murojaat.objects.filter(muallif=f).first() or Murojaat.objects.create(muallif=f, mahalla=f.mahalla, kategoriya="yol", sarlavha="Yo'lda chuqurlar bor", matn="x")
        n = len(self.tg.matnlar(13))
        from murojaat.services import holat_ozgartir
        holat_ozgartir(m, User.objects.get(username="bodomzor_rais"), "bajar", izoh="Ishlar boshlandi")
        self.assertEqual(len(self.tg.matnlar(13)), n)

    def test_token_yoq_bolsa_jim(self):
        with override_settings(TELEGRAM_BOT_TOKEN=""):
            self.ula("fuqaro", 14)
            from murojaat.services import holat_ozgartir
            f = User.objects.get(username="fuqaro")
            m = Murojaat.objects.create(muallif=f, mahalla=f.mahalla, kategoriya="yol", sarlavha="Yo'lda chuqurlar bor", matn="x")
            holat_ozgartir(m, User.objects.get(username="bodomzor_rais"), "korib")
        self.assertEqual(self.tg.matnlar(14), [])


    def test_botda_royxatdan_otish_saytga_kirishsiz(self):
        oldin = User.objects.count()
        bot.handle_update(msg(50, "/start"))
        bot.handle_update(msg(50, contact={"phone_number": "+998 97 111 22 33", "user_id": 50}))
        self.assertIn("Familiya", self.tg.oxirgi(50))
        bot.handle_update(msg(50, "Ali"))  # bitta so'z — qabul qilinmaydi
        self.assertIn("kamida ikki so'z", self.tg.oxirgi(50))
        bot.handle_update(msg(50, "Karimov Anvar Rasul o'g'li"))
        cbs = [c for c in self.tg.callbacklar(50) if c.startswith("q:")]
        self.assertTrue(cbs)
        from core.models import Mahalla
        bod = Mahalla.objects.get(nomi="Bodomzor")
        bot.handle_update(cb(50, f"q:{bod.pk}"))
        self.assertEqual(User.objects.count(), oldin + 1)
        u = TelegramProfil.objects.get(chat_id=50).user
        self.assertEqual((u.last_name, u.first_name, u.otasining_ismi, u.mahalla, u.rol), ("Karimov", "Anvar", "Rasul o'g'li", bod, "fuqaro"))
        self.assertTrue(TelegramProfil.objects.get(chat_id=50).bot_orqali)
        self.assertEqual("".join(c for c in u.telefon if c.isdigit())[-9:], "971112233")
        # parol yo'q: saytga kirib bo'lmaydi
        self.assertFalse(u.has_usable_password())
        for pw in ("", P, "None"):
            self.assertFalse(self.client.login(username=u.username, password=pw))
        r = self.client.post(reverse("login"), {"username": u.username, "password": ""})
        self.assertNotIn("_auth_user_id", self.client.session)
        # murojaat yubora oladi, u mahalla raisiga yo'naltiriladi
        bot.handle_update(msg(50, "Ko'chamizda chiroqlar yonmayapti, qorong'i"))
        bot.handle_update(cb(50, "k:yoritish"))
        bot.handle_update(msg(50, "Ko'chamizda chiroqlar bir haftadan beri yonmayapti"))
        bot.handle_update(msg(50, bot.B_OTKAZ))
        bot.handle_update(msg(50, bot.B_OTKAZ))
        bot.handle_update(cb(50, "m:ok"))
        m = Murojaat.objects.filter(muallif=u).get()
        self.assertEqual((m.kategoriya, m.yonaltirilgan), ("yoritish", "rais"))
        # fuqaroga ketgan xabarlarda saytga havola yo'q
        for metod, prm in self.tg.calls:
            if prm.get("chat_id") == 50:
                for row in (prm.get("reply_markup") or {}).get("inline_keyboard", []):
                    self.assertFalse(any("url" in b for b in row), row)
        # faqat o'z murojaatini ko'radi
        boshqa = Murojaat.objects.exclude(muallif=u).filter(mahalla=bod, maxfiy=False).first()
        bot.handle_update(cb(50, f"v:{boshqa.pk}"))
        self.assertIn("ruxsatingiz yo'q", self.tg.alertlar()[-1])
        # xodim panellariga kira olmaydi
        bot.handle_update(msg(50, bot.B_NAVBAT))
        self.assertNotIn("Mening navbatim", self.tg.oxirgi(50))

    def test_kunlik_chegara(self):
        p = self.ula("fuqaro", 60)
        f = p.user
        with override_settings(KUNLIK_MUROJAAT_LIMIT=1):
            Murojaat.objects.create(muallif=f, mahalla=f.mahalla, kategoriya="yol", sarlavha="Bugungi birinchi murojaat", matn="x")
            bot.handle_update(msg(60, bot.B_YUBORISH))
            self.assertIn("kunlik chegara", self.tg.oxirgi(60))
            self.assertEqual(bot.holat(60).holat, "")
