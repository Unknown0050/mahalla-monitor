"""Ikki bosqichli kirish (ikkinchi parol, autentifikator ilovasi — TOTP) va parol maydonidagi ko'z belgisi."""
import base64
import re
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import ikki_bosqich as ib
from accounts.models import User, ZaxiraKod
from core.models import Mahalla

P = "Mahalla2026!"


class TotpAlgoritmTest(TestCase):
    def test_rfc6238_vektorlari(self):
        k = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
        for t, kutilgan in [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")]:
            self.assertEqual(ib.kod(k, t // 30), kutilgan)

    def test_soat_farqi_va_qayta_ishlatish(self):
        k = ib.yangi_kalit()
        t = 1_800_000_000
        self.assertIsNotNone(ib.tekshir_kod(k, ib.kod(k, t // 30 - 1), t=t))     # 30 s oldingi — qabul
        self.assertIsNone(ib.tekshir_kod(k, ib.kod(k, t // 30 - 3), t=t))        # 90 s oldingi — rad
        o = ib.tekshir_kod(k, ib.kod(k, t // 30), t=t)
        self.assertIsNone(ib.tekshir_kod(k, ib.kod(k, t // 30), oxirgi=o, t=t))  # bir kod ikki marta ishlamaydi

    def test_kalit_shifrlangan(self):
        k = ib.yangi_kalit()
        s = ib.shifrla(k)
        self.assertNotIn(k, s)
        self.assertEqual(ib.ochish(s), k)

    def test_qr(self):
        u = User(username="ali")
        svg = ib.qr_svg(ib.uri(ib.yangi_kalit(), u))
        self.assertIn("<svg", svg)
        self.assertIn("viewBox", svg)                       # o'lchamsiz — CSS bilan to'liq masshtablanadi (kesilib qolmaydi)
        self.assertNotIn("width=", svg.split(">", 1)[0])
        self.assertIn("otpauth://totp/Mahalla%20Monitor%3Aali", ib.uri("ABC", u))


@override_settings(IKKI_BOSQICH_XODIM=True)
class IkkiBosqichTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        m = Mahalla.objects.create(nomi="Navro'z MFY", tuman="Chilonzor")
        cls.fuqaro = User.objects.create_user("fuqaro1", password=P, rol="fuqaro", mahalla=m, first_name="Ali")
        cls.xodim = User.objects.create_user("rais1", password=P, rol="xodim", lavozim="rais", mahalla=m)

    def setUp(self):
        self.kalit = ib.yangi_kalit()

    def ula(self, user):
        ib.ulash(user, self.kalit)
        user.totp_oxirgi = 0
        user.save(update_fields=["totp_oxirgi"])

    def joriy(self, siljish=0):
        return ib.kod(self.kalit, ib.hozirgi_oraliq() + siljish)

    def kir(self, username, url="login", nxt=None):
        return self.client.post(reverse(url) + (f"?next={nxt}" if nxt else ""), {"username": username, "password": P})

    def kirgan(self):
        return "_auth_user_id" in self.client.session

    # --- kirish
    def test_kodsiz_kira_olmaydi_kod_bilan_kiradi(self):
        self.ula(self.fuqaro)
        r = self.kir("fuqaro1", nxt="/murojaat/")
        self.assertRedirects(r, reverse("kirish_tasdiq"), fetch_redirect_response=False)
        self.assertFalse(self.kirgan())
        self.assertContains(self.client.get(reverse("kirish_tasdiq")), "autentifikator ilovasini")
        r = self.client.post(reverse("kirish_tasdiq"), {"kod": self.joriy()})
        self.assertRedirects(r, "/murojaat/", fetch_redirect_response=False)
        self.assertTrue(self.kirgan())

    def test_bir_kod_ikki_marta_ishlamaydi(self):
        self.ula(self.fuqaro)
        kod = self.joriy()
        self.kir("fuqaro1")
        self.client.post(reverse("kirish_tasdiq"), {"kod": kod})
        self.assertTrue(self.kirgan())
        self.client.logout()
        self.kir("fuqaro1")
        self.client.post(reverse("kirish_tasdiq"), {"kod": kod})
        self.assertFalse(self.kirgan())

    def test_notogri_kod_va_blok(self):
        self.ula(self.fuqaro)
        xato = f"{(int(self.joriy()) + 500000) % 1000000:06d}"
        self.kir("fuqaro1")
        r = self.client.post(reverse("kirish_tasdiq"), {"kod": xato}, follow=True)
        self.assertContains(r, "Noto&#x27;g&#x27;ri: ilova kodi")
        self.assertFalse(self.kirgan())
        # parolni qayta-qayta kiritib ham kodni terib ko'rib bo'lmaydi: foydalanuvchi bo'yicha 10 xato — 15 daqiqa blok
        for _ in range(12):
            self.kir("fuqaro1")
            self.client.post(reverse("kirish_tasdiq"), {"kod": xato})
        self.fuqaro.refresh_from_db()
        self.assertIsNotNone(ib.bloklangan(self.fuqaro))
        self.kir("fuqaro1")
        r = self.client.post(reverse("kirish_tasdiq"), {"kod": self.joriy()}, follow=True)
        self.assertFalse(self.kirgan())                      # to'g'ri kod ham blok vaqtida ishlamaydi
        self.assertContains(r, "Juda ko")
        User.objects.filter(pk=self.fuqaro.pk).update(ikki_xato_vaqt=timezone.now() - timedelta(minutes=16))
        self.kir("fuqaro1")
        self.client.post(reverse("kirish_tasdiq"), {"kod": self.joriy(1)})
        self.assertTrue(self.kirgan())

    def test_zaxira_kod_bir_marta(self):
        self.ula(self.fuqaro)
        kodlar = ib.zaxira_yarat(self.fuqaro)
        self.assertEqual(len(kodlar), 8)
        self.assertRegex(kodlar[0], r"^[A-Z2-9]{4}-[A-Z2-9]{4}$")
        self.kir("fuqaro1")
        r = self.client.post(reverse("kirish_tasdiq"), {"kod": kodlar[0].lower()}, follow=True)
        self.assertTrue(self.kirgan())
        self.assertContains(r, "Zaxira kod bilan kirdingiz. 7 ta")
        self.client.logout()
        self.kir("fuqaro1")
        self.client.post(reverse("kirish_tasdiq"), {"kod": kodlar[0]})
        self.assertFalse(self.kirgan())

    def test_vaqt_tugadi(self):
        self.ula(self.fuqaro)
        self.kir("fuqaro1")
        s = self.client.session
        s["ikki_bosqich"]["t"] -= 11 * 60
        s.save()
        r = self.client.post(reverse("kirish_tasdiq"), {"kod": self.joriy()})
        self.assertRedirects(r, reverse("login"), fetch_redirect_response=False)
        self.assertFalse(self.kirgan())

    def test_ulanmagan_fuqaro_oddiy_kiradi(self):
        self.kir("fuqaro1")
        self.assertTrue(self.kirgan())

    def test_sessiyasiz_tasdiq_sahifasi(self):
        self.assertRedirects(self.client.get(reverse("kirish_tasdiq")), reverse("login"), fetch_redirect_response=False)

    def test_tashqi_next_rad_etiladi(self):
        self.ula(self.fuqaro)
        self.kir("fuqaro1", nxt="https://yomon.example/")
        r = self.client.post(reverse("kirish_tasdiq"), {"kod": self.joriy()})
        self.assertNotIn("yomon.example", r["Location"])

    # --- xodim uchun majburiy
    def test_xodim_ilovasiz_hech_narsa_ochmaydi(self):
        self.kir("rais1", url="xodim_login")
        self.assertTrue(self.kirgan())
        for url in (reverse("kabinet"), reverse("fuqaro", args=[self.fuqaro.pk]), "/admin/", reverse("murojaat:dublikatlar")):
            r = self.client.get(url)
            self.assertRedirects(r, reverse("ikkinchi_parol"), fetch_redirect_response=False, msg_prefix=url)
        # ikkinchi parol o'rniga ilovani ham tanlashi mumkin
        r = self.client.get(reverse("ikki_bosqich_sozla"))
        self.assertContains(r, "Majburiy qadam")
        self.assertContains(r, "<svg")
        # ilovani ulaydi
        kalit = self.client.session["ib_yangi_kalit"]
        r = self.client.post(reverse("ikki_bosqich_sozla"), {"kod": ib.kod(kalit, ib.hozirgi_oraliq())})
        self.assertContains(r, "Ilova ulandi")
        self.assertEqual(len(re.findall(r"<code>([A-Z2-9]{4}-[A-Z2-9]{4})</code>", r.content.decode())), 8)
        self.assertEqual(self.client.get(reverse("kabinet")).status_code, 200)
        # keyingi kirishda kod so'raladi
        self.client.logout()
        r = self.kir("rais1", url="xodim_login")
        self.assertRedirects(r, reverse("kirish_tasdiq"), fetch_redirect_response=False)

    def test_sozlashda_notogri_kod(self):
        self.client.force_login(self.fuqaro)
        self.client.get(reverse("ikki_bosqich_sozla"))
        r = self.client.post(reverse("ikki_bosqich_sozla"), {"kod": "000000"}, follow=True)
        self.assertContains(r, "Kod mos kelmadi")
        self.fuqaro.refresh_from_db()
        self.assertFalse(self.fuqaro.ikki_bosqich)
        self.assertEqual(self.fuqaro.totp_kalit, "")

    def test_kalit_bazaga_ochiq_yozilmaydi(self):
        self.client.force_login(self.fuqaro)
        self.client.get(reverse("ikki_bosqich_sozla"))
        kalit = self.client.session["ib_yangi_kalit"]
        self.client.post(reverse("ikki_bosqich_sozla"), {"kod": ib.kod(kalit, ib.hozirgi_oraliq())})
        self.fuqaro.refresh_from_db()
        self.assertTrue(self.fuqaro.ikki_bosqich)
        self.assertNotIn(kalit, self.fuqaro.totp_kalit)
        self.assertNotIn("ib_yangi_kalit", self.client.session)

    def test_yangi_telefonga_qayta_ulash_parol_talab_qiladi(self):
        self.ula(self.fuqaro)
        self.client.force_login(self.fuqaro)
        self.client.get(reverse("ikki_bosqich_sozla"))
        yangi = self.client.session["ib_yangi_kalit"]
        self.client.post(reverse("ikki_bosqich_sozla"), {"kod": ib.kod(yangi, ib.hozirgi_oraliq()), "parol": "xato"})
        self.fuqaro.refresh_from_db()
        self.assertEqual(ib.ochish(self.fuqaro.totp_kalit), self.kalit)       # o'zgarmadi
        self.client.post(reverse("ikki_bosqich_sozla"), {"kod": ib.kod(yangi, ib.hozirgi_oraliq()), "parol": P})
        self.fuqaro.refresh_from_db()
        self.assertEqual(ib.ochish(self.fuqaro.totp_kalit), yangi)

    def test_profilda_ochirish_va_zaxira(self):
        self.ula(self.fuqaro)
        ib.zaxira_yarat(self.fuqaro)
        self.client.force_login(self.fuqaro)
        self.assertContains(self.client.get(reverse("profil")), "Yangi telefonga ulash")
        r = self.client.post(reverse("ikki_bosqich"), {"amal": "zaxira", "parol": P})
        self.assertContains(r, "Eski zaxira kodlar endi ishlamaydi")
        self.client.post(reverse("ikki_bosqich"), {"amal": "ochirish", "parol": "xato"})
        self.fuqaro.refresh_from_db()
        self.assertTrue(self.fuqaro.ikki_bosqich)
        self.client.post(reverse("ikki_bosqich"), {"amal": "ochirish", "parol": P})
        self.fuqaro.refresh_from_db()
        self.assertFalse(self.fuqaro.ikki_bosqich)
        self.assertEqual(self.fuqaro.totp_kalit, "")
        self.assertFalse(ZaxiraKod.objects.filter(user=self.fuqaro).exists())

    def test_xodim_ochira_olmaydi(self):
        self.ula(self.xodim)
        self.client.force_login(self.xodim)
        r = self.client.get(reverse("profil"))
        self.assertContains(r, "majburiy")
        self.assertNotContains(r, 'value="ochirish"')
        self.client.post(reverse("ikki_bosqich"), {"amal": "ochirish", "parol": P})
        self.xodim.refresh_from_db()
        self.assertTrue(ib.kerak(self.xodim))

    def test_admin_login_chetlab_otilmaydi(self):
        r = self.client.get("/admin/login/?next=/admin/murojaat/murojaat/")
        self.assertIn(reverse("xodim_login"), r["Location"])
        self.client.post("/admin/login/", {"username": "rais1", "password": P})
        self.assertFalse(self.kirgan())

    def test_admin_tiklash_amali(self):
        self.ula(self.xodim)
        ib.zaxira_yarat(self.xodim)
        admin = User.objects.create_superuser("bosh", password=P)
        self.ula(admin)
        self.client.force_login(admin)
        self.client.post(reverse("admin:accounts_user_changelist"), {"action": "ikki_bosqich_tikla", "_selected_action": [self.xodim.pk]})
        self.xodim.refresh_from_db()
        self.assertFalse(self.xodim.ikki_bosqich)
        self.assertEqual(self.xodim.totp_kalit, "")
        self.assertFalse(ZaxiraKod.objects.filter(user=self.xodim).exists())
        self.assertTrue(ib.sozlash_kerak(self.xodim))     # keyingi kirishda qayta ulashi shart


@override_settings(IKKI_BOSQICH_XODIM=True)
class IkkinchiParolTest(TestCase):
    """Login va paroldan keyin hisob egasi o'zi qo'ygan ikkinchi parol so'raladi."""
    IP = "Qora-Tog' 7"

    @classmethod
    def setUpTestData(cls):
        m = Mahalla.objects.create(nomi="Navro'z MFY", tuman="Chilonzor")
        cls.fuqaro = User.objects.create_user("fuqaro1", password=P, rol="fuqaro", mahalla=m, first_name="Ali",
                                              telefon="+998901234567")
        cls.xodim = User.objects.create_user("rais1", password=P, rol="xodim", lavozim="rais", mahalla=m)

    def kir(self, username, url="login"):
        return self.client.post(reverse(url), {"username": username, "password": P})

    def kirgan(self):
        return "_auth_user_id" in self.client.session

    def qoy(self, user, ip=None):
        ib.ikkinchi_parol_qoy(user, ip or self.IP)

    def test_fuqaro_ixtiyoriy(self):
        # qo'ymagan fuqaro oddiy kiradi va hech qayerga majburlanmaydi
        self.kir("fuqaro1")
        self.assertTrue(self.kirgan())
        self.assertEqual(self.client.get(reverse("kabinet")).status_code, 200)

    def test_profilda_qoyish_va_kirish(self):
        self.client.force_login(self.fuqaro)
        self.assertContains(self.client.get(reverse("profil")), reverse("ikkinchi_parol"))
        r = self.client.post(reverse("ikkinchi_parol"), {"amal": "qoy", "parol": P, "yangi": self.IP, "takror": self.IP})
        self.assertContains(r, "Ikkinchi parol saqlandi")
        kodlar = re.findall(r"<code>([A-Z2-9]{4}-[A-Z2-9]{4})</code>", r.content.decode())
        self.assertEqual(len(kodlar), 8)
        self.fuqaro.refresh_from_db()
        self.assertTrue(self.fuqaro.ikkinchi_parol.startswith("pbkdf2_"))   # ochiq matn emas, xesh
        self.assertNotIn(self.IP, self.fuqaro.ikkinchi_parol)
        self.client.logout()
        # login+parol to'g'ri — lekin hali kirmagan, ikkinchi parol so'raladi
        r = self.kir("fuqaro1")
        self.assertRedirects(r, reverse("kirish_tasdiq"), fetch_redirect_response=False)
        self.assertFalse(self.kirgan())
        r = self.client.get(reverse("kirish_tasdiq"))
        self.assertContains(r, 'name="ikkinchi"')
        self.assertNotContains(r, 'name="kod"')
        self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": "boshqa-parol"})
        self.assertFalse(self.kirgan())
        self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": P})          # asosiy parol ikkinchi o'rnida ishlamaydi
        self.assertFalse(self.kirgan())
        self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": self.IP})
        self.assertTrue(self.kirgan())
        # zaxira kod ham ishlaydi (ikkinchi parol unutilganda), bir marta
        self.client.logout()
        self.kir("fuqaro1")
        self.client.post(reverse("kirish_tasdiq"), {"zaxira": kodlar[0].lower()})
        self.assertTrue(self.kirgan())
        self.client.logout()
        self.kir("fuqaro1")
        self.client.post(reverse("kirish_tasdiq"), {"zaxira": kodlar[0]})
        self.assertFalse(self.kirgan())

    def test_talablar(self):
        self.client.force_login(self.fuqaro)
        url = reverse("ikkinchi_parol")
        for yangi, takror, xato in [("abc", "abc", "kamida"), (self.IP, "boshqa1234", "bir xil emas"),
                                    (P, P, "asosiy paroldan farqli"), ("123456", "123456", "juda oddiy"),
                                    ("fuqaro1", "fuqaro1", "juda oddiy"), ("aaaaaaa", "aaaaaaa", "juda oddiy"),
                                    ("1234567", "1234567", "juda oddiy"), ("901234567", "901234567", "Telefon")]:
            r = self.client.post(url, {"amal": "qoy", "parol": P, "yangi": yangi, "takror": takror}, follow=True)
            self.assertContains(r, xato, msg_prefix=yangi)
        r = self.client.post(url, {"amal": "qoy", "parol": "xato", "yangi": self.IP, "takror": self.IP}, follow=True)
        self.assertContains(r, "Asosiy parol noto")
        self.fuqaro.refresh_from_db()
        self.assertEqual(self.fuqaro.ikkinchi_parol, "")

    def test_almashtirish_va_olib_tashlash(self):
        self.qoy(self.fuqaro)
        ib.zaxira_yarat(self.fuqaro)
        self.client.force_login(self.fuqaro)
        r = self.client.post(reverse("ikkinchi_parol"), {"amal": "qoy", "parol": P, "yangi": "Yangi-sir 99", "takror": "Yangi-sir 99"})
        self.assertRedirects(r, "/profil/#xavfsizlik", fetch_redirect_response=False)
        self.fuqaro.refresh_from_db()
        ok, _ = ib.tekshir(self.fuqaro, ikkinchi="Yangi-sir 99")
        self.assertTrue(ok)
        self.assertFalse(ib.tekshir(self.fuqaro, ikkinchi=self.IP)[0])
        self.client.post(reverse("ikkinchi_parol"), {"amal": "ochirish", "parol": P})
        self.fuqaro.refresh_from_db()
        self.assertFalse(ib.kerak(self.fuqaro))
        self.assertFalse(ZaxiraKod.objects.filter(user=self.fuqaro).exists())

    def test_xodimga_majburiy(self):
        self.kir("rais1", url="xodim_login")
        for url in (reverse("kabinet"), reverse("fuqaro", args=[self.fuqaro.pk]), "/admin/"):
            self.assertRedirects(self.client.get(url), reverse("ikkinchi_parol"), fetch_redirect_response=False, msg_prefix=url)
        r = self.client.get(reverse("ikkinchi_parol"))
        self.assertContains(r, "Majburiy qadam")
        self.assertNotContains(r, "Ikkinchi parolni olib tashlash")
        r = self.client.post(reverse("ikkinchi_parol"), {"amal": "qoy", "parol": P, "yangi": self.IP, "takror": self.IP})
        self.assertContains(r, "Ikkinchi parol saqlandi")
        self.assertEqual(self.client.get(reverse("kabinet")).status_code, 200)
        # olib tashlab bo'lmaydi
        self.client.post(reverse("ikkinchi_parol"), {"amal": "ochirish", "parol": P})
        self.xodim.refresh_from_db()
        self.assertTrue(ib.parol_bor(self.xodim))
        # keyingi kirishda so'raladi
        self.client.logout()
        r = self.kir("rais1", url="xodim_login")
        self.assertRedirects(r, reverse("kirish_tasdiq"), fetch_redirect_response=False)
        self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": self.IP})
        self.assertTrue(self.kirgan())

    def test_ikkalasi_yoqilganda_ikkalasi_soraladi(self):
        kalit = ib.yangi_kalit()
        self.qoy(self.fuqaro)
        ib.ulash(self.fuqaro, kalit)
        User.objects.filter(pk=self.fuqaro.pk).update(totp_oxirgi=0)
        self.kir("fuqaro1")
        r = self.client.get(reverse("kirish_tasdiq"))
        self.assertContains(r, 'name="ikkinchi"')
        self.assertContains(r, 'name="kod"')
        kod = ib.kod(kalit, ib.hozirgi_oraliq())
        self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": self.IP})                 # kodsiz — yo'q
        self.assertFalse(self.kirgan())
        self.client.post(reverse("kirish_tasdiq"), {"kod": kod, "ikkinchi": "boshqa-sir"})  # ikkinchi parol xato — yo'q
        self.assertFalse(self.kirgan())
        self.client.post(reverse("kirish_tasdiq"), {"kod": kod, "ikkinchi": self.IP})
        self.assertTrue(self.kirgan())

    def test_blok(self):
        self.qoy(self.fuqaro)
        self.kir("fuqaro1")
        for _ in range(ib.MAX_XATO):
            self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": "noto'g'ri"})
        self.assertFalse(self.kirgan())
        self.kir("fuqaro1")
        r = self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": self.IP}, follow=True)
        self.assertFalse(self.kirgan())                           # to'g'ri bo'lsa ham blok vaqtida kirmaydi
        self.assertContains(r, "Juda ko")

    def test_asosiy_parol_ikkinchisiga_teng_bolmaydi(self):
        self.qoy(self.fuqaro)
        self.client.force_login(self.fuqaro)
        r = self.client.post(reverse("parol"), {"old_password": P, "new_password1": self.IP, "new_password2": self.IP})
        self.assertContains(r, "ikkinchi parolingizdan farqli")
        self.fuqaro.refresh_from_db()
        self.assertTrue(self.fuqaro.check_password(P))

    def test_admin_tiklash_va_anonim(self):
        self.qoy(self.xodim)
        admin = User.objects.create_superuser("bosh", password=P)
        self.qoy(admin)
        self.client.force_login(admin)
        self.client.post(reverse("admin:accounts_user_changelist"), {"action": "ikki_bosqich_tikla", "_selected_action": [self.xodim.pk]})
        self.xodim.refresh_from_db()
        self.assertEqual(self.xodim.ikkinchi_parol, "")
        self.assertTrue(ib.sozlash_kerak(self.xodim))
        from accounts.anonim import anonimlashtir
        self.qoy(self.fuqaro)
        anonimlashtir(self.fuqaro)
        self.fuqaro.refresh_from_db()
        self.assertEqual(self.fuqaro.ikkinchi_parol, "")


class TelegramOchiqTest(TestCase):
    """Telegram sozlama bilan o'chirilganda: bot ishlamaydi, saytda Telegram bo'limlari ko'rinmaydi."""

    @classmethod
    def setUpTestData(cls):
        m = Mahalla.objects.create(nomi="A", tuman="B")
        cls.f = User.objects.create_user("f", password=P, rol="fuqaro", mahalla=m)

    @override_settings(TELEGRAM_YOQILGAN=False, TELEGRAM_BOT_TOKEN="haqiqiy-token", TELEGRAM_BOT_USERNAME="mahalla_bot")
    def test_yopiq(self):
        from telegram_bot import api, notify

        with mock.patch("urllib.request.urlopen") as u:
            self.assertFalse(api.yoqilgan())
            self.assertIsNone(api.call("getMe"))
            self.assertFalse(notify.yubor(self.f, "salom"))
            u.assert_not_called()                       # Telegram serveriga umuman murojaat qilinmaydi
        self.client.force_login(self.f)
        r = self.client.get(reverse("profil"))
        self.assertNotContains(r, 'id="telegram"')
        self.assertNotContains(r, "t.me/")
        r = self.client.post(reverse("telegram:ulash"), follow=True)
        self.assertContains(r, "Telegram bot hozircha o")

    @override_settings(TELEGRAM_YOQILGAN=False, TELEGRAM_BOT_TOKEN="haqiqiy-token")
    def test_ishchi_botsiz_ishlaydi(self):
        import io

        from django.core.management import call_command

        from pathlib import Path

        out = io.StringIO()
        with mock.patch("urllib.request.urlopen") as u, \
                mock.patch("core.zaxira.zaxira_ol", return_value=Path("mahalla-sinov.tar.gz")):   # TestCase'da SQLite backup kutib qoladi
            call_command("ishchi", "--bir-marta", stdout=out)
            u.assert_not_called()
        self.assertIn("Telegram bot o'chiq", out.getvalue())

    def test_uzish_buyrugi(self):
        import io

        from django.core.management import call_command

        from telegram_bot.models import ChiquvchiXabar, TelegramProfil

        TelegramProfil.objects.create(user=self.f, chat_id=1)
        ChiquvchiXabar.objects.create(chat_id=1, matn="x")
        call_command("telegram_uzish", "--tasdiq", stdout=io.StringIO())
        self.assertFalse(TelegramProfil.objects.exists())
        self.assertEqual(ChiquvchiXabar.objects.get().holat, "bekor")


class ParolKozBelgisiTest(TestCase):
    def test_skript_va_maydonlar(self):
        for url in ("login", "xodim_login", "royxat"):
            html = self.client.get(reverse(url)).content.decode()
            self.assertIn('type="password"', html)
            self.assertIn("pw-eye", html)
            self.assertIn("Parolni ko'rsatish", html)
            self.assertIn("aria-pressed", html)
