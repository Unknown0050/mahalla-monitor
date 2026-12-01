"""Dublikat 2-versiya: oldindan hisoblangan juftliklar, «dublikat emas», qarorlar, qo'shni mahalla, kunlik chegara."""
import io

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.models import Mahalla
from murojaat import services
from murojaat.models import DublikatNomzod, Murojaat

P = "Mahalla2026!"


class Dublikat2Test(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.m = Mahalla.objects.create(nomi="Navro'z", tuman="Chilonzor")
        cls.qoshni = Mahalla.objects.create(nomi="Bog'ishamol", tuman="Chilonzor")
        cls.rais = User.objects.create_user("rais1", password=P, rol="xodim", lavozim="rais", mahalla=cls.m)
        cls.f = [User.objects.create_user(f"f{i}", password=P, rol="fuqaro", mahalla=cls.m) for i in range(4)]
        cls.fq = User.objects.create_user("fq", password=P, rol="fuqaro", mahalla=cls.qoshni)

    def yarat(self, f, k, sarlavha, matn, lat=None, lon=None, **kw):
        return services.yarat(f, k, sarlavha, matn, lat=lat, lon=lon, **kw)[0]

    def test_yaratilganda_juftlik_yoziladi(self):
        a = self.yarat(self.f[0], "suv", "Ichimlik suvi kelmayapti", "3 kundan beri suv yo'q", 41.30, 69.24)
        b = self.yarat(self.f[1], "suv", "Suv yo'q", "Ichimlik suvi kelmayapti, kranda bosim yo'q", 41.3001, 69.2401)
        j = DublikatNomzod.objects.get()
        self.assertEqual((j.a, j.b, j.holat, j.qoshni), (a, b, "taklif", False))
        self.assertEqual([x.pk for _, _, x in services.oxshashlar(b)], [a.pk])

    def test_xavfli_oddiy_bilan_juftlanmaydi(self):
        self.yarat(self.f[0], "gaz", "Gaz bosimi past", "Kechqurun gaz kuchsiz", 41.30, 69.24)
        h = self.yarat(self.f[1], "gaz", "Gaz hidi", "Ko'chada gaz hidi kelyapti, quvurdan sizyapti", 41.3001, 69.2401)
        self.assertTrue(h.xavfli)
        self.assertEqual(h.ustuvorlik, 4)
        self.assertFalse(DublikatNomzod.objects.exists())

    def test_dublikat_emas_va_birlashtirish_qarorlari(self):
        a = self.yarat(self.f[0], "suv", "Ichimlik suvi kelmayapti", "suv yo'q", 41.30, 69.24)
        b = self.yarat(self.f[1], "suv", "Ichimlik suvi kelmayapti", "suv yo'q uch kun", 41.3001, 69.2401)
        c = self.yarat(self.f[2], "suv", "Ichimlik suvi kelmayapti", "suv yo'q, bosim yo'q", 41.3002, 69.2401)
        self.client.force_login(self.rais)
        r = self.client.get(reverse("murojaat:dublikatlar"))
        self.assertContains(r, "Dublikat emas")
        self.client.post(reverse("murojaat:dublikatlar"), {"asosiy": a.pk, "azo": [b.pk], "amal": "rad"})
        self.assertEqual(DublikatNomzod.objects.get(a=a, b=b).holat, "rad")
        self.client.post(reverse("murojaat:dublikatlar"), {"asosiy": a.pk, "azo": [c.pk], "amal": "birlashtir"})
        c.refresh_from_db()
        self.assertEqual(c.asosiy, a)
        j = DublikatNomzod.objects.get(a=a, b=c)
        self.assertEqual((j.holat, j.qaror_bergan), ("birlashdi", self.rais))
        # rad etilgan juftlik qayta hisoblashda tiklanmaydi
        services.nomzod_hisobla(b)
        self.assertEqual(DublikatNomzod.objects.get(a=a, b=b).holat, "rad")

    def test_ajratish_rad_belgisi(self):
        a = self.yarat(self.f[0], "suv", "Ichimlik suvi kelmayapti", "suv yo'q", 41.30, 69.24)
        b = self.yarat(self.f[1], "suv", "Ichimlik suvi kelmayapti", "suv yo'q", 41.3001, 69.2401)
        services.birlashtir(a, b, self.rais)
        b.refresh_from_db()
        services.ajrat(b, self.rais)
        self.assertEqual(DublikatNomzod.objects.get(a=a, b=b).holat, "rad")

    def test_qoshni_mahalla(self):
        a = self.yarat(self.f[0], "yol", "Katta chuqur", "Chegaradagi yo'lda katta chuqur", 41.30, 69.24)
        b = self.yarat(self.fq, "yol", "Yo'lda chuqur", "Katta chuqur, mashinalar o'tolmaydi", 41.3002, 69.2401)
        j = DublikatNomzod.objects.get()
        self.assertTrue(j.qoshni)
        self.assertEqual(services.oxshashlar(a), [])                       # o'z mahallasida — yo'q
        self.assertEqual([x.pk for _, _, x in services.oxshashlar(a, qoshni=True)], [b.pk])
        self.client.force_login(self.rais)
        r = self.client.get(a.get_absolute_url())
        self.assertContains(r, "Qo'shni mahallada ham")
        self.assertContains(r, b.raqam)
        self.assertNotContains(r, b.matn)                                  # begona mahalla murojaati matni ko'rinmaydi
        self.assertEqual(services.guruhlar(Murojaat.objects.all()), [])   # turli mahallalar guruhlanmaydi

    def test_kichik_masala_formada(self):
        self.client.force_login(self.f[0])
        r = self.client.get(reverse("murojaat:yangi"))
        self.assertContains(r, 'name="kichik_masala"')
        self.assertContains(r, 'name="xavfli"')
        self.client.post(reverse("murojaat:yangi"), {"turi": "ariza", "kategoriya": "yol", "kichik_masala": "suv:quvur",
                                                     "sarlavha": "Yo'lda katta chuqur", "matn": "Navoiy ko'chasida chuqur", "tasir_oila": 1, "ustuvorlik": 2})
        self.assertEqual(Murojaat.objects.get().kichik_masala, "")       # boshqa masalaning varianti qabul qilinmaydi
        self.client.post(reverse("murojaat:yangi"), {"turi": "ariza", "kategoriya": "yol", "kichik_masala": "yol:belgi",
                                                     "sarlavha": "Svetofor ishlamayapti", "matn": "Chorrahadagi svetofor o'chiq", "tasir_oila": 1, "ustuvorlik": 2})
        self.assertEqual(Murojaat.objects.latest("id").kichik_masala, "yol:belgi")

    @override_settings(KUNLIK_MUROJAAT_LIMIT=2)
    def test_kunlik_chegara_sayt(self):
        self.client.force_login(self.f[3])
        d = {"turi": "ariza", "kategoriya": "obod", "sarlavha": "Daraxtlar qurib qolgan", "matn": "Ko'chadagi daraxtlar qurigan", "tasir_oila": 1, "ustuvorlik": 2}
        for _ in range(3):
            r = self.client.post(reverse("murojaat:yangi"), d, follow=True)
        self.assertEqual(Murojaat.objects.filter(muallif=self.f[3]).count(), 2)
        self.assertContains(r, "Bugun yuborish mumkin")
        # xavfli murojaat chegaraga qaramaydi
        self.client.post(reverse("murojaat:yangi"), {**d, "kategoriya": "elektr", "sarlavha": "Elektr simi uzilgan",
                                                     "matn": "Elektr simi uzilib yerda yotibdi", "xavfli": "on"})
        self.assertEqual(Murojaat.objects.filter(muallif=self.f[3]).count(), 3)

    def test_qayta_hisoblash_va_baho_buyruqlari(self):
        a = self.yarat(self.f[0], "suv", "Ichimlik suvi kelmayapti", "suv yo'q", 41.30, 69.24)
        b = self.yarat(self.f[1], "suv", "Ichimlik suvi kelmayapti", "suv yo'q", 41.3001, 69.2401)
        c = self.yarat(self.f[2], "yol", "Svetofor ishlamaydi", "Chorrahada svetofor o'chiq", 41.31, 69.25)
        e = self.yarat(self.f[3], "yol", "Chorrahada chuqur", "Chorrahada chuqur paydo bo'ldi", 41.3101, 69.2501)
        DublikatNomzod.objects.all().delete()
        out = io.StringIO()
        call_command("dublikat_qayta_hisobla", stdout=out)
        self.assertTrue(DublikatNomzod.objects.filter(a=a, b=b).exists())
        services.birlashtir(a, b, self.rais)
        services.qaror_yoz(c, e, "rad", self.rais)
        out = io.StringIO()
        call_command("dublikat_baho", stdout=out)
        self.assertIn("Qarorlar: 2", out.getvalue())
        self.assertIn("Eng yaxshi chegara", out.getvalue())
