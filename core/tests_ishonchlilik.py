"""Ishonchlilik va xavfsizlik: rasmlar, CSV, anonimlashtirish, xabarlar navbati, Telegram API, rejali vazifalar,
ish kalendari, zaxira nusxa, ko'rish jurnali."""
import io
import json
import logging
import tempfile
import urllib.error
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db.models import ProtectedError
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import User
from core import csvx, jurnal_handler, rejali, yettilik as yt, zaxira
from core.models import IshKalendari, KorishJurnali, Mahalla, RejaliVazifa
from murojaat import services
from murojaat.models import Harakat, Murojaat
from telegram_bot import api, navbat
from telegram_bot.models import ChiquvchiXabar, TelegramProfil
from telegram_bot.tests import FakeTelegram

P = "Mahalla2026!"


def gps_rasm(fmt="JPEG", kenglik=(41, 17, 58.2), uzunlik=(69, 14, 24.4), olcham=(3000, 2000)):
    im = Image.new("RGB", olcham, (120, 160, 200))
    ex = Image.Exif()
    ex[0x0110] = "Galaxy A54"
    ex[0x0112] = 6
    ex[0x8825] = {1: "N", 2: kenglik, 3: "E", 4: uzunlik}
    b = io.BytesIO()
    im.save(b, fmt, exif=ex)
    return b.getvalue()


class Asos(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.m = Mahalla.objects.create(nomi="Navro'z", tuman="Chilonzor")
        cls.f = User.objects.create_user("fuqaro1", password=P, rol="fuqaro", mahalla=cls.m, first_name="Ali",
                                         last_name="Valiyev", telefon="+998 90 123 45 67", manzil="Navoiy 5")
        cls.f2 = User.objects.create_user("fuqaro2", password=P, rol="fuqaro", mahalla=cls.m)
        cls.rais = User.objects.create_user("rais1", password=P, rol="xodim", lavozim="rais", mahalla=cls.m, first_name="Rais")
        cls.soliq = User.objects.create_user("soliq1", password=P, rol="xodim", lavozim="soliq", mahalla=cls.m)


# ---------------------------------------------------------------- rasmlar
@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class RasmTest(Asos):
    def yubor(self, data, nomi="r.jpg", k="yol"):
        self.client.force_login(self.f)
        return self.client.post(reverse("murojaat:yangi"), {
            "turi": "ariza", "kategoriya": k, "sarlavha": "Yo'lda chuqur", "matn": "Navoiy ko'chasida katta chuqur bor",
            "manzil": "Navoiy", "tasir_oila": 1, "ustuvorlik": 2, "rasm": SimpleUploadedFile(nomi, data)})

    def test_exif_olib_tashlanadi_va_kichrayadi(self):
        self.yubor(gps_rasm())
        m = Murojaat.objects.latest("id")
        im = Image.open(m.rasm.path)
        self.assertEqual(len(im.getexif()), 0)
        self.assertEqual(im.size, (1333, 2000))     # aylantirildi (Orientation=6) va 2000 px gacha kichraydi
        self.assertTrue(m.rasm.name.endswith(".jpg"))

    def test_rasmdagi_gps_joylashuv_sifatida(self):
        self.yubor(gps_rasm())
        m = Murojaat.objects.latest("id")
        self.assertAlmostEqual(m.lat, 41.29950, places=4)
        self.assertAlmostEqual(m.lon, 69.24011, places=4)
        self.assertTrue(m.joy_rasmdan)

    def test_maxfiy_murojaatda_gps_ishlatilmaydi(self):
        k = next(iter(yt.MAXFIY))
        m = services.yarat(self.f, k, "Oilaviy muammo", "Tavsif", rasm=SimpleUploadedFile("r.jpg", gps_rasm()))[0]
        self.assertIsNone(m.lat)
        self.assertFalse(m.joy_rasmdan)

    def test_rasm_bolmagan_fayl_rad_etiladi(self):
        r = self.yubor(b"<html><script>alert(1)</script></html>", nomi="r.jpg")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Murojaat.objects.exists())

    def test_gif_rad_etiladi(self):
        b = io.BytesIO()
        Image.new("RGB", (10, 10)).save(b, "GIF")
        self.yubor(b.getvalue(), nomi="r.gif")
        self.assertFalse(Murojaat.objects.exists())

    @override_settings(MUROJAAT_RASM_MAX_MB=1)
    def test_hajm_chegarasi(self):
        b = io.BytesIO()
        Image.effect_noise((1500, 1500), 100).convert("RGB").save(b, "PNG")
        self.assertGreater(len(b.getvalue()), 1024 * 1024)
        self.yubor(b.getvalue(), nomi="r.png")
        self.assertFalse(Murojaat.objects.exists())

    def test_rasm_faqat_huquqi_borlarga(self):
        self.yubor(gps_rasm())
        m = Murojaat.objects.latest("id")
        url = reverse("murojaat:rasm", args=[m.pk])
        self.assertEqual(self.client.get(url).status_code, 200)        # muallif
        self.client.force_login(self.rais)
        self.assertEqual(self.client.get(url).status_code, 200)        # rais
        self.client.force_login(self.f2)
        self.assertEqual(self.client.get(url).status_code, 404)        # begona fuqaro
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)        # kirmagan
        self.client.force_login(self.f)
        self.assertContains(self.client.get(m.get_absolute_url()), url)
        self.assertNotContains(self.client.get(m.get_absolute_url()), "/media/murojaat/")

    @override_settings(TELEGRAM_BOT_TOKEN="t")
    def test_x_accel(self):
        self.yubor(gps_rasm())
        m = Murojaat.objects.latest("id")
        with mock.patch.dict("os.environ", {"MEDIA_X_ACCEL": "/himoyalangan/"}):
            r = self.client.get(reverse("murojaat:rasm", args=[m.pk]))
        self.assertEqual(r["X-Accel-Redirect"], "/himoyalangan/" + m.rasm.name)


# ---------------------------------------------------------------- CSV
class CsvTest(TestCase):
    def test_formula_zararsizlanadi(self):
        self.assertEqual(csvx.xavfsiz('=HYPERLINK("http://x")'), '\'=HYPERLINK("http://x")')
        for b in "+-@\t\r":
            self.assertTrue(csvx.xavfsiz(b + "1").startswith("'"))
        self.assertEqual(csvx.xavfsiz("Oddiy matn"), "Oddiy matn")
        self.assertEqual(csvx.xavfsiz(-5), -5)          # son o'zgarmaydi
        self.assertEqual(csvx.xavfsiz(None), "")


class CsvEksportTest(Asos):
    def test_admin_eksport(self):
        services.yarat(self.f, "yol", "=cmd|' /C calc'!A0", "matn")
        admin = User.objects.create_superuser("bosh", password=P)
        self.client.force_login(admin)
        r = self.client.post(reverse("admin:murojaat_murojaat_changelist"),
                             {"action": "csv_eksport", "_selected_action": list(Murojaat.objects.values_list("pk", flat=True))})
        matn = r.content.decode("utf-8")
        self.assertIn("'=cmd", matn)
        self.assertTrue(KorishJurnali.objects.filter(amal="eksport", user=admin).exists())


# ---------------------------------------------------------------- anonimlashtirish
class AnonimTest(Asos):
    def test_ochirib_bolmaydi_anonimlashtiriladi(self):
        m = services.yarat(self.f, "yol", "Chuqur", "Navoiy ko'chasida", manzil="Navoiy 5", lat=41.3, lon=69.2)[0]
        with self.assertRaises(ProtectedError):
            self.f.delete()
        from accounts.anonim import anonimlashtir

        anonimlashtir(self.f)
        u = User.objects.get(pk=self.f.pk)
        self.assertEqual(u.telefon, "")
        self.assertEqual(u.manzil, "")
        self.assertFalse(u.is_active)
        self.assertFalse(u.has_usable_password())
        self.assertIn("Anonim", u.first_name)
        m.refresh_from_db()
        self.assertEqual(m.muallif_id, u.pk)            # murojaat saqlandi
        self.assertEqual(m.lat, 41.3)                   # infratuzilma joyi — shaxsiy emas, qoladi

    def test_maxfiy_murojaat_manzili_ochadi(self):
        m = services.yarat(self.f, next(iter(yt.MAXFIY)), "Muammo", "Tavsif", manzil="Uy manzili", lat=41.3, lon=69.2)[0]
        from accounts.anonim import anonimlashtir

        anonimlashtir(self.f)
        m.refresh_from_db()
        self.assertEqual(m.manzil, "")
        self.assertIsNone(m.lat)

    def test_xodim_anonimlashtirilmaydi(self):
        from accounts.anonim import anonimlashtir

        with self.assertRaises(ValueError):
            anonimlashtir(self.rais)

    def test_fuqaro_ozi_rozilikni_qaytaradi(self):
        self.client.force_login(self.f)
        self.assertContains(self.client.get(reverse("profil")), "Rozilikni qaytarib olish")
        self.client.post(reverse("rozilik_qaytar"), {"parol": "xato", "tasdiq": "ha"})
        self.assertTrue(User.objects.get(pk=self.f.pk).is_active)
        r = self.client.post(reverse("rozilik_qaytar"), {"parol": P, "tasdiq": "ha"})
        self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)
        self.assertFalse(User.objects.get(pk=self.f.pk).is_active)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_amali(self):
        admin = User.objects.create_superuser("bosh", password=P)
        self.client.force_login(admin)
        self.client.post(reverse("admin:accounts_user_changelist"),
                         {"action": "anonimlashtir_amal", "_selected_action": [self.f.pk, self.rais.pk]})
        self.assertFalse(User.objects.get(pk=self.f.pk).is_active)
        self.assertTrue(User.objects.get(pk=self.rais.pk).is_active)   # xodim tegilmaydi


# ---------------------------------------------------------------- Telegram API va navbat
class ApiTest(TestCase):
    def javob(self, body):
        cm = mock.MagicMock()
        cm.__enter__.return_value.read.return_value = json.dumps(body).encode()
        return cm

    def http_xato(self, kod, body):
        return urllib.error.HTTPError("u", kod, "x", {}, io.BytesIO(json.dumps(body).encode()))

    @override_settings(TELEGRAM_BOT_TOKEN="t")
    def test_muvaffaqiyat(self):
        with mock.patch("urllib.request.urlopen", return_value=self.javob({"ok": True, "result": {"message_id": 5}})):
            self.assertEqual(api.call("sendMessage", chat_id=1, text="x"), {"message_id": 5})
        self.assertIsNone(api.oxirgi_xato())

    @override_settings(TELEGRAM_BOT_TOKEN="t")
    def test_429_va_403(self):
        with mock.patch("urllib.request.urlopen", side_effect=self.http_xato(429, {"ok": False, "description": "Too Many Requests", "parameters": {"retry_after": 7}})):
            self.assertIsNone(api.call("sendMessage", chat_id=1, text="x"))
        self.assertEqual(api.oxirgi_xato()["kod"], 429)
        self.assertEqual(api.oxirgi_xato()["retry_after"], 7)
        with mock.patch("urllib.request.urlopen", side_effect=self.http_xato(403, {"ok": False, "description": "bot was blocked by the user"})):
            api.call("sendMessage", chat_id=1, text="x")
        self.assertEqual(api.oxirgi_xato()["kod"], 403)

    @override_settings(TELEGRAM_BOT_TOKEN="t")
    def test_tarmoq_xatosi_va_notogri_json(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("timeout")):
            self.assertIsNone(api.call("getMe"))
        self.assertEqual(api.oxirgi_xato()["kod"], -1)
        cm = mock.MagicMock()
        cm.__enter__.return_value.read.return_value = b"<html>"
        with mock.patch("urllib.request.urlopen", return_value=cm):
            self.assertIsNone(api.call("getMe"))

    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_tokensiz(self):
        self.assertIsNone(api.call("getMe"))
        self.assertFalse(api.yoqilgan())

    @override_settings(TELEGRAM_BOT_TOKEN="t")
    def test_fayl_yukla_hajm(self):
        with mock.patch("telegram_bot.api.call", return_value={"file_path": "a.jpg", "file_size": 50 * 1024 * 1024}):
            self.assertIsNone(api.fayl_yukla("x"))


@override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_SYNC=False)
class NavbatTest(Asos):
    def setUp(self):
        self.tg = FakeTelegram()
        p = mock.patch("telegram_bot.api.call", self.tg)
        p.start()
        self.addCleanup(p.stop)
        TelegramProfil.objects.create(user=self.rais, chat_id=10)

    def test_bildirishnoma_navbatga_yoziladi_keyin_yuboriladi(self):
        m = services.yarat(self.f, "yol", "Chuqur", "Navoiy")[0]
        Harakat.objects.create(murojaat=m, muallif=self.f, matn="Yangi izoh")
        self.assertTrue(ChiquvchiXabar.objects.filter(holat="kutmoqda").exists())
        self.assertEqual(self.tg.calls, [])                     # hali yuborilmagan
        n = navbat.bosh(uxla=lambda s: None)
        self.assertGreaterEqual(n, 1)
        self.assertFalse(ChiquvchiXabar.objects.filter(holat="kutmoqda").exists())

    def test_429_kutadi_urinish_hisoblanmaydi(self):
        x = navbat.navbatga(10, "salom")

        def tez(method, **p):
            api._xato(429, "Too Many Requests", 9)
            return None
        with mock.patch("telegram_bot.api.call", tez):
            navbat.bosh(uxla=lambda s: None)
        x.refresh_from_db()
        self.assertEqual(x.holat, "kutmoqda")
        self.assertEqual(x.urinish, 0)
        self.assertGreater(x.keyingi_urinish, timezone.now() + timedelta(seconds=7))

    def test_403_bekor_va_bildirishnoma_ochadi(self):
        x = navbat.navbatga(10, "salom")

        def blok(method, **p):
            api._xato(403, "bot was blocked by the user")
            return None
        with mock.patch("telegram_bot.api.call", blok):
            navbat.bosh(uxla=lambda s: None)
        x.refresh_from_db()
        self.assertEqual(x.holat, "bekor")
        self.assertFalse(TelegramProfil.objects.get(chat_id=10).bildirishnoma)

    def test_qayta_urinish_keyin_xato(self):
        x = navbat.navbatga(10, "salom")

        def yiqildi(method, **p):
            api._xato(-1, "tarmoq")
            return None
        with mock.patch("telegram_bot.api.call", yiqildi):
            for _ in range(navbat.MAX_URINISH):
                ChiquvchiXabar.objects.filter(pk=x.pk).update(keyingi_urinish=timezone.now())
                navbat.bosh(uxla=lambda s: None)
        x.refresh_from_db()
        self.assertEqual(x.holat, "xato")
        self.assertEqual(x.urinish, navbat.MAX_URINISH)

    def test_tezlik_chegarasi(self):
        for i in range(30):
            navbat.navbatga(1000 + i, f"x{i}")
        for _ in range(3):
            navbat.navbatga(10, "bir chatga")
        uxlashlar = []
        navbat.bosh(uxla=uxlashlar.append)
        self.assertTrue(uxlashlar)                        # 25 tadan keyin va bir chatga ketma-ket — pauza
        self.assertEqual(ChiquvchiXabar.objects.filter(holat="yuborildi").count(), 33)


# ---------------------------------------------------------------- rejali vazifalar va ishchi
class RejaliTest(Asos):
    def setUp(self):
        p = mock.patch("core.zaxira.zaxira_ol", return_value=Path("mahalla-sinov.tar.gz"))   # ZaxiraTest'da alohida
        p.start()
        self.addCleanup(p.stop)

    def test_bajar_va_holat(self):
        services.yarat(self.f, "yol", "Chuqur", "Navoiy")
        Murojaat.objects.update(nazorat_muddati=timezone.localdate() - timedelta(days=1))
        natija = rejali.bajar(faqat=["muddat_nazorati", "ustuvorlik", "tozalash"])
        self.assertTrue(all(natija.values()))
        self.assertEqual(Murojaat.objects.get().eskalatsiya, 1)
        v = RejaliVazifa.objects.get(nomi="muddat_nazorati")
        self.assertIsNotNone(v.oxirgi_muvaffaqiyat)
        self.assertIn("rais 1", v.natija)

    def test_vaqti_kelmagani_bajarilmaydi(self):
        rejali.bajar(faqat=["muddat_nazorati"])
        self.assertNotIn("muddat_nazorati", rejali.bajar())

    def test_xato_yoziladi(self):
        with mock.patch.dict(rejali.VAZIFALAR, {"ustuvorlik": (rejali._har(60), lambda: 1 / 0, "x")}):
            self.assertFalse(rejali.bajar_bitta("ustuvorlik"))
        v = RejaliVazifa.objects.get(nomi="ustuvorlik")
        self.assertIn("ZeroDivisionError", v.xato_matni)
        self.assertTrue(any(x["xato"] for x in rejali.holat()["vazifalar"] if x["nomi"] == "ustuvorlik"))

    def test_kafolat(self):
        self.assertTrue(rejali.kafolat("muddat_nazorati"))     # hech qachon bajarilmagan — bajaradi
        self.assertFalse(rejali.kafolat("muddat_nazorati"))    # yangi — bajarmaydi
        RejaliVazifa.objects.filter(nomi="muddat_nazorati").update(oxirgi_muvaffaqiyat=timezone.now() - timedelta(hours=3))
        self.assertTrue(rejali.kafolat("muddat_nazorati"))

    def test_sahifa_kafolat_orqali_nazorat_qiladi(self):
        services.yarat(self.f, "yol", "Chuqur", "Navoiy")
        Murojaat.objects.update(nazorat_muddati=timezone.localdate() - timedelta(days=1))
        self.client.force_login(self.rais)
        self.client.get(reverse("kabinet"))
        self.assertEqual(Murojaat.objects.get().eskalatsiya, 1)

    def test_bitta_ishchi(self):
        self.assertTrue(rejali.ijara_ol())
        with mock.patch.object(rejali, "ISHCHI_ID", "boshqa"):
            self.assertFalse(rejali.ijara_ol())
        rejali.ijara_qaytar()
        with mock.patch.object(rejali, "ISHCHI_ID", "boshqa"):
            self.assertTrue(rejali.ijara_ol())

    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_ishchi_botsiz_bir_marta(self):
        out = io.StringIO()
        call_command("ishchi", "--bir-marta", stdout=out)
        self.assertIn("muddat_nazorati: ok", out.getvalue())
        self.assertFalse(RejaliVazifa.objects.get(nomi="ishchi").egasi)   # ijara qaytarildi

    @override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_SYNC=False)
    def test_ishchi_bot_bilan(self):
        tg = FakeTelegram()
        TelegramProfil.objects.create(user=self.rais, chat_id=10)
        navbat.navbatga(10, "navbatdagi xabar")

        def fake(method, _http_timeout=15, **p):
            if method == "getMe":
                return {"username": "mahalla_bot"}
            if method == "getUpdates":
                return [{"update_id": 7, "message": {"message_id": 1, "chat": {"id": 55, "type": "private"},
                                                     "from": {"id": 55}, "text": "/start"}}]
            return tg(method, **p)
        with mock.patch("telegram_bot.api.call", fake):
            call_command("telegram_bot", "--bir-marta", stdout=io.StringIO())   # eski nom ham ishlaydi
        self.assertIn("navbatdagi xabar", tg.matnlar(10))
        self.assertTrue(tg.matnlar(55))                                          # /start ga javob

    def test_rejali_buyrugi(self):
        out = io.StringIO()
        call_command("rejali", "--faqat", "ustuvorlik", stdout=out)
        self.assertIn("ustuvorlik: bajarildi", out.getvalue())

    def test_eski_buyruqlar(self):
        out = io.StringIO()
        call_command("muddat_nazorati", stdout=out)
        call_command("ustuvorlik_yangila", stdout=out)
        self.assertIn("Yangilandi", out.getvalue())

    def test_admin_holat(self):
        admin = User.objects.create_superuser("bosh", password=P)
        self.client.force_login(admin)
        rejali.bajar(faqat=["ustuvorlik"])
        self.assertEqual(self.client.get(reverse("admin:core_rejalivazifa_changelist")).status_code, 200)
        self.assertContains(self.client.get(reverse("admin:index")), "Rejali vazifalar")


# ---------------------------------------------------------------- ish kalendari
class KalendarTest(TestCase):
    def setUp(self):
        call_command("kalendar_yukla", "2026", stdout=io.StringIO())

    def test_2026_qaror_boyicha(self):
        self.assertEqual(yt.ish_kuni_qosh(date(2026, 3, 19), 3), date(2026, 3, 25))   # Navro'z 23-mart
        self.assertEqual(yt.ish_kuni_qosh(date(2026, 5, 26), 3), date(2026, 6, 2))    # 28-29 may
        self.assertEqual(yt.ish_kuni_qosh(date(2026, 8, 27), 3), date(2026, 9, 3))    # 31-avg, 1-sen
        self.assertEqual(yt.ish_kuni_qosh(date(2026, 12, 9), 3), date(2026, 12, 12))  # 12-dek shanba — ish kuni

    def test_kesh_yangilanadi(self):
        self.assertTrue(yt.ish_kunimi(date(2026, 4, 1)))
        IshKalendari.objects.create(sana=date(2026, 4, 1), izoh="Ramazon hayiti (sinov)")
        self.assertFalse(yt.ish_kunimi(date(2026, 4, 1)))
        IshKalendari.objects.filter(sana=date(2026, 4, 1)).delete()
        self.assertTrue(yt.ish_kunimi(date(2026, 4, 1)))

    def test_qonuniy_muddat(self):
        # 2026-03-08 + 15 = 23-mart (ko'chirilgan dam olish kuni)
        self.assertEqual(yt.qonuniy_muddat(date(2026, 3, 8), "ariza"), date(2026, 3, 23))
        with self.settings(MUDDAT_SURILSIN=True):
            self.assertEqual(yt.qonuniy_muddat(date(2026, 3, 8), "ariza"), date(2026, 3, 24))

    def test_takror_yuklash(self):
        n = IshKalendari.objects.count()
        call_command("kalendar_yukla", "2026", stdout=io.StringIO())
        self.assertEqual(IshKalendari.objects.count(), n)


# ---------------------------------------------------------------- zaxira nusxa
class ZaxiraTest(TransactionTestCase):
    """TransactionTestCase: SQLite online backup ochiq tranzaksiya ichida (TestCase) umumiy keshli xotira bazasini kutib qoladi;
    haqiqiy ishchi jarayoni avtocommit rejimida ishlaydi."""

    def setUp(self):
        self.papka = Path(tempfile.mkdtemp())
        self.m = Mahalla.objects.create(nomi="Navro'z", tuman="Chilonzor")
        self.f = User.objects.create_user("fuqaro1", password=P, rol="fuqaro", mahalla=self.m)

    def test_olish_va_tekshirish(self):
        services.yarat(self.f, "yol", "Chuqur", "Navoiy")
        with self.settings(ZAXIRA_PAPKA=self.papka):
            p = zaxira.zaxira_ol()
            self.assertTrue(p.exists())
            h = zaxira.tekshir(p)
        self.assertEqual(h["butunlik"], "ok")
        self.assertEqual(h["jadvallar"]["murojaat_murojaat"], (1, 1))

    def test_shifrlangan(self):
        kalit = zaxira.kalit_yarat()
        with self.settings(ZAXIRA_PAPKA=self.papka, ZAXIRA_KALIT=kalit):
            p = zaxira.zaxira_ol()
            self.assertTrue(p.name.endswith(".enc"))
            self.assertNotIn(b"SQLite format", p.read_bytes()[:200])
            self.assertEqual(zaxira.tekshir(p)["butunlik"], "ok")
        with self.settings(ZAXIRA_KALIT=""):
            with self.assertRaises(ValueError):
                zaxira.tekshir(p)

    def test_aylanma_saqlash(self):
        boshi = timezone.localtime().replace(hour=3, minute=0, second=0)
        for i in range(400):        # 400 kunlik nusxa
            (self.papka / f"mahalla-{(boshi - timedelta(days=i)):%Y%m%d-%H%M%S}.tar.gz").write_bytes(b"x")
        zaxira.aylantir(self.papka, kunlik=7, haftalik=4, oylik=12)
        qoldi = zaxira.nusxalar(self.papka)
        self.assertLessEqual(len(qoldi), 7 + 4 + 12)
        self.assertGreaterEqual(len(qoldi), 12)
        self.assertEqual(qoldi[0].name[8:16], f"{boshi:%Y%m%d}")       # eng yangisi qoladi

    def test_buyruq(self):
        out = io.StringIO()
        with self.settings(ZAXIRA_PAPKA=self.papka):
            call_command("zaxira", stdout=out)
            call_command("zaxira", "--tekshir", stdout=out)
            call_command("zaxira", "--kalit-yarat", stdout=out)
        self.assertIn("Nusxa yaroqli", out.getvalue())
        self.assertIn("ZAXIRA_KALIT=", out.getvalue())


# ---------------------------------------------------------------- ko'rish jurnali
class JurnalTest(Asos):
    def test_xodim_fuqaro_profilini_ochsa_yoziladi(self):
        self.client.force_login(self.rais)
        self.client.get(reverse("fuqaro", args=[self.f.pk]))
        j = KorishJurnali.objects.get()
        self.assertEqual(j.user, self.rais)
        self.assertEqual(j.fuqaro, self.f)
        self.assertEqual(j.amal, "korish")
        self.assertEqual(j.lavozim, "Fuqarolar yig'ini raisi")

    def test_ozini_korsa_yozilmaydi(self):
        m = services.yarat(self.f, "yol", "Chuqur", "Navoiy")[0]
        self.client.force_login(self.f)
        self.client.get(m.get_absolute_url())
        self.assertFalse(KorishJurnali.objects.exists())
        self.client.force_login(self.rais)
        self.client.get(m.get_absolute_url())
        self.assertTrue(KorishJurnali.objects.filter(fuqaro=self.f, obyekt_nomi__contains=m.raqam).exists())

    def test_fuqaro_kim_korganini_koradi(self):
        self.client.force_login(self.rais)
        self.client.get(reverse("fuqaro", args=[self.f.pk]))
        self.client.force_login(self.f)
        r = self.client.get(reverse("profil"))
        self.assertContains(r, 'id="kim-kordi"')
        self.assertContains(r, "Fuqarolar yig")

    def test_admin_ochish_yoziladi_ochirib_bolmaydi(self):
        admin = User.objects.create_superuser("bosh", password=P)
        self.client.force_login(admin)
        self.client.get(reverse("admin:accounts_user_change", args=[self.f.pk]))
        self.assertTrue(KorishJurnali.objects.filter(user=admin, fuqaro=self.f).exists())
        j = KorishJurnali.objects.first()
        self.assertEqual(self.client.post(reverse("admin:core_korishjurnali_delete", args=[j.pk]), {"post": "yes"}).status_code, 403)

    @override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_SYNC=True, JURNAL_SHUBHALI_SONI=3)
    def test_gayrioddiy_faollik(self):
        from django.core.cache import cache

        cache.clear()
        admin = User.objects.create_superuser("bosh", password=P)
        TelegramProfil.objects.create(user=admin, chat_id=900)
        tg = FakeTelegram()
        fuqarolar = [User.objects.create_user(f"f{i}", password=P, rol="fuqaro", mahalla=self.m) for i in range(4)]
        self.client.force_login(self.soliq)
        with mock.patch("telegram_bot.api.call", tg):
            for f in fuqarolar:
                self.client.get(reverse("fuqaro", args=[f.pk]))
        self.assertEqual(len([t for t in tg.matnlar(900) if "G'ayrioddiy" in t]), 1)   # bir marta


# ---------------------------------------------------------------- xatolar jurnali
@override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_SYNC=True)
class XatoHandlerTest(TestCase):
    def test_takrorlar_cheklanadi(self):
        admin = User.objects.create_superuser("bosh", password=P)
        TelegramProfil.objects.create(user=admin, chat_id=900)
        jurnal_handler._oxirgi.clear()
        tg = FakeTelegram()
        h = jurnal_handler.TelegramXatoHandler()
        with mock.patch("telegram_bot.api.call", tg):
            for _ in range(3):
                try:
                    1 / 0
                except ZeroDivisionError:
                    import sys

                    h.emit(logging.LogRecord("django.request", logging.ERROR, __file__, 10, "Server xatosi", None, sys.exc_info()))
        self.assertEqual(len(tg.matnlar(900)), 1)
        self.assertIn("ZeroDivisionError", tg.oxirgi(900))
