"""Ro'yxatdan o'tishda spamga qarshi himoya va profil bloklari ruxsati."""
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.models import Mahalla

P = "Juda-Uzun-Parol-77"


class RoyxatSpamTest(TestCase):
    def setUp(self):
        cache.clear()
        self.m = Mahalla.objects.create(nomi="A", tuman="B")

    def data(self, i):
        return {"username": f"u{i}", "last_name": "X", "first_name": "Y", "telefon": f"+998 90 000 00 {i:02d}", "jins": "e",
                "mahalla": self.m.pk, "password1": P, "password2": P, "rozilik": "on", "oila_azolari": 1}

    @override_settings(ROYXAT_SOATLIK_LIMIT=2)
    def test_ip_boyicha_chegara(self):
        for i in range(3):
            r = self.client.post(reverse("royxat"), self.data(i), REMOTE_ADDR="5.5.5.5")
            self.client.logout()
        self.assertEqual(r.status_code, 429)
        self.assertEqual(User.objects.filter(username__startswith="u").count(), 2)
        self.client.post(reverse("royxat"), self.data(9), REMOTE_ADDR="6.6.6.6")
        self.assertTrue(User.objects.filter(username="u9").exists())

    def test_tuzoq_maydon(self):
        self.assertContains(self.client.get(reverse("royxat")), 'name="veb_sayt"')
        self.client.post(reverse("royxat"), {**self.data(1), "veb_sayt": "http://spam"})
        self.assertFalse(User.objects.filter(username="u1").exists())


class ProfilRuxsatTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        m = Mahalla.objects.create(nomi="A", tuman="B")
        cls.f = User.objects.create_user("f", password=P, rol="fuqaro", mahalla=m, first_name="Ali")
        cls.x = {l: User.objects.create_user(l, password=P, rol="xodim", lavozim=l, mahalla=m) for l in ("rais", "soliq", "profil")}

    def test_lavozim_boyicha_bloklar(self):
        url = reverse("fuqaro", args=[self.f.pk])
        self.client.force_login(self.x["rais"])
        r = self.client.get(url)
        self.assertContains(r, "Kredit arizalari")
        self.assertContains(r, 'id="daftar"')
        self.client.force_login(self.x["soliq"])
        r = self.client.get(url)
        self.assertContains(r, "Kredit arizalari")
        self.assertNotContains(r, 'id="daftar"')
        self.assertContains(r, "ba'zi bo'limlari ko'rsatilmaydi")
        self.client.force_login(self.x["profil"])
        r = self.client.get(url)
        self.assertNotContains(r, "Kredit arizalari")
        self.assertContains(r, 'id="daftar"')
