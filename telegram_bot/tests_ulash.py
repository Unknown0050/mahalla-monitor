from unittest import mock
from django.test import TestCase, override_settings
from accounts.models import User
from core.models import Mahalla
from telegram_bot import bot
from telegram_bot.models import TelegramProfil, TgUlashKodi
from telegram_bot.tests import FakeTelegram, msg

DATA = lambda m, tel, un: {"username": un, "last_name": "X", "first_name": "Y", "telefon": tel, "jins": "e", "mahalla": m.pk,
                           "password1": "Juda-Uzun-Parol-77", "password2": "Juda-Uzun-Parol-77", "rozilik": "on", "oila_azolari": 1}

@override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_SYNC=True)
class UlashXavfsizligi(TestCase):
    def setUp(self):
        self.m = Mahalla.objects.create(nomi="A", tuman="B")
        self.tg = FakeTelegram(); p = mock.patch("telegram_bot.api.call", self.tg); p.start(); self.addCleanup(p.stop)

    def test_begona_raqam_bilan_hisobga_ulanmaydi(self):
        self.client.post("/royxat/", DATA(self.m, "+998 90 111 22 33", "hujumchi"))
        self.assertTrue(User.objects.filter(username="hujumchi").exists())
        bot.handle_update(msg(555, contact={"phone_number": "998901112233", "user_id": 555}))
        self.assertFalse(TelegramProfil.objects.filter(chat_id=555).exists())
        self.assertIn("tasdiqlanmagan", self.tg.oxirgi(555))

    def test_band_raqam_bilan_royxatdan_otolmaydi(self):
        self.client.post("/royxat/", DATA(self.m, "+998 90 111 22 33", "birinchi"))
        self.client.logout()
        r = self.client.post("/royxat/", DATA(self.m, "90-111-22-33", "ikkinchi"))
        self.assertContains(r, "boshqa hisobga yozilgan")
        self.assertFalse(User.objects.filter(username="ikkinchi").exists())

    def test_havola_bilan_ulangan_raqamni_tasdiqlaydi_keyin_raqam_bilan_ulanadi(self):
        self.client.post("/royxat/", DATA(self.m, "+998 90 111 22 33", "egasi"))
        u = User.objects.get(username="egasi")
        k = TgUlashKodi.yangi(u)
        bot.handle_update(msg(555, text=f"/start {k.kod}"))
        bot.handle_update(msg(555, contact={"phone_number": "998901112233", "user_id": 555}))
        u.refresh_from_db(); self.assertTrue(u.telefon_tasdiqlangan)
        # yangi qurilma/akkaunt: endi raqam bo'yicha ulash mumkin
        bot.handle_update(msg(777, contact={"phone_number": "998901112233", "user_id": 777}))
        self.assertEqual(TelegramProfil.objects.get(chat_id=777).user, u)

    def test_botdagi_royxat_tasdiqlangan(self):
        bot.handle_update(msg(9, contact={"phone_number": "998935554433", "user_id": 9}))
        bot.handle_update(msg(9, text="Karimov Anvar"))
        self.assertIn("mahalla", self.tg.oxirgi(9).lower())
