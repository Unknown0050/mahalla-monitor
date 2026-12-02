"""Kirishni cheklash (django-axes) va xodim sessiyasi muddati."""
import time

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.models import Mahalla

P = "Mahalla2026!"


@override_settings(AXES_ENABLED=True, PROKSI_SONI=0, MIJOZ_IP_SARLAVHA="")
class KirishChekloviTest(TestCase):
    def setUp(self):
        m = Mahalla.objects.create(nomi="A", tuman="B")
        self.f = User.objects.create_user("ali", password=P, rol="fuqaro", mahalla=m)
        self.x = User.objects.create_user("rais1", password=P, rol="xodim", lavozim="rais", mahalla=m)

    def kir(self, username, pw, ip="1.1.1.1", url="login"):
        return self.client.post(reverse(url), {"username": username, "password": pw}, REMOTE_ADDR=ip)

    def kirgan(self):
        return "_auth_user_id" in self.client.session

    def test_fuqaro_5_xatodan_keyin_bloklanadi(self):
        for _ in range(5):
            r = self.kir("ali", "xato")
        self.assertEqual(r.status_code, 429)
        self.assertContains(r, "Kirish vaqtincha cheklandi", status_code=429)
        r = self.kir("ali", P)
        self.assertEqual(r.status_code, 429)
        self.assertFalse(self.kirgan())

    def test_fuqaro_boshqa_iplardan_ham_bloklanadi(self):
        for i in range(5):
            self.kir("ali", "xato", ip=f"2.2.2.{i}")
        self.kir("ali", P, ip="3.3.3.3")
        self.assertFalse(self.kirgan())

    def test_xodimni_begona_ip_bloklay_olmaydi(self):
        for _ in range(5):
            self.kir("rais1", "xato", ip="6.6.6.6", url="xodim_login")
        self.assertEqual(self.kir("rais1", P, ip="6.6.6.6", url="xodim_login").status_code, 429)
        r = self.kir("rais1", P, ip="7.7.7.7", url="xodim_login")  # raisning o'z kompyuteri
        self.assertTrue(self.kirgan())

    def test_muvaffaqiyatli_kirish_hisoblagichni_tozalaydi(self):
        for _ in range(4):
            self.kir("ali", "xato")
        self.kir("ali", P)
        self.assertTrue(self.kirgan())
        self.client.logout()
        for _ in range(4):
            self.kir("ali", "xato")
        self.kir("ali", P)
        self.assertTrue(self.kirgan())

    def test_ikki_bosqichli_kirish_bilan_birga(self):
        from accounts import ikki_bosqich as ib

        kalit = ib.yangi_kalit()
        ib.ulash(self.f, kalit)
        User.objects.filter(pk=self.f.pk).update(totp_oxirgi=0)
        r = self.kir("ali", P)
        self.assertEqual(r["Location"], reverse("kirish_tasdiq"))
        self.client.post(reverse("kirish_tasdiq"), {"kod": ib.kod(kalit, ib.hozirgi_oraliq())})
        self.assertTrue(self.kirgan())

    def test_royxatdan_keyin_avtomatik_kirish(self):
        r = self.client.post(reverse("royxat"), {
            "username": "yangi", "last_name": "X", "first_name": "Y", "telefon": "+998 93 222 11 00", "jins": "e",
            "mahalla": self.f.mahalla_id, "password1": "Juda-Uzun-Parol-77", "password2": "Juda-Uzun-Parol-77",
            "rozilik": "on", "oila_azolari": 1})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(self.kirgan())


class SessiyaTest(TestCase):
    def setUp(self):
        m = Mahalla.objects.create(nomi="A", tuman="B")
        self.x = User.objects.create_user("rais1", password=P, rol="xodim", lavozim="rais", mahalla=m)
        self.f = User.objects.create_user("ali", password=P, rol="fuqaro", mahalla=m)

    def test_xodim_harakatsizlikdan_keyin_chiqariladi(self):
        self.client.force_login(self.x)
        self.assertEqual(self.client.get(reverse("kabinet")).status_code, 200)
        s = self.client.session
        s["_xodim_oxirgi"] = int(time.time()) - 31 * 60
        s.save()
        r = self.client.get(reverse("kabinet"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("xodim_login"), r["Location"])
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_xodim_8_soatdan_keyin_chiqariladi(self):
        self.client.force_login(self.x)
        self.client.get(reverse("kabinet"))
        s = self.client.session
        s["_xodim_boshlangan"] = int(time.time()) - 9 * 3600
        s.save()
        self.assertEqual(self.client.get(reverse("kabinet")).status_code, 302)

    def test_fuqaro_sessiyasi_uzun(self):
        self.client.force_login(self.f)
        self.client.get(reverse("kabinet"))
        self.assertGreater(self.client.session.get_expiry_age(), 13 * 24 * 3600)
