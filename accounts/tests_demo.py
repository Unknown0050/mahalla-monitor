"""Demo rejimi (Render ko'rgazmasi): namunaviy hisoblarni himoyalash va bazani tayyorlash."""
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts import demo
from accounts import ikki_bosqich as ib
from accounts.kirish import bloklash_parametrlari
from accounts.models import User
from core.models import Mahalla

P = demo.PAROL


@override_settings(DEMO_REJIM=True, IKKI_BOSQICH_XODIM=True)
class DemoRejimTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        m = Mahalla.objects.create(nomi="Bodomzor", tuman="Yunusobod")
        cls.fuqaro = User.objects.create_user("fuqaro", password=P, rol="fuqaro", mahalla=m)
        cls.rais = User.objects.create_user("bodomzor_rais", password=P, rol="xodim", lavozim="rais", mahalla=m)
        ib.ikkinchi_parol_qoy(cls.rais, demo.IKKINCHI_PAROL)
        cls.mehmon = User.objects.create_user("mehmon_ali", password=P, rol="fuqaro", mahalla=m)

    def test_kirish_sahifasida_demo_hisoblar(self):
        r = self.client.get(reverse("login"))
        self.assertContains(r, "Demo hisoblar")
        self.assertContains(r, 'data-login="fuqaro"')
        self.assertContains(r, P)
        r = self.client.get(reverse("xodim_login"))
        self.assertContains(r, 'data-login="bodomzor_rais"')
        self.assertContains(r, demo.IKKINCHI_PAROL)
        self.assertContains(r, "demo-lenta")

    @override_settings(DEMO_REJIM=False)
    def test_oddiy_rejimda_korinmaydi(self):
        r = self.client.get(reverse("login"))
        self.assertNotContains(r, "Demo hisoblar")
        self.assertNotContains(r, P)
        self.assertNotContains(r, "demo-lenta")

    def test_demo_xodim_ikkinchi_parol_bilan_kiradi(self):
        self.client.post(reverse("xodim_login"), {"username": "bodomzor_rais", "password": P})
        self.assertContains(self.client.get(reverse("kirish_tasdiq")), demo.IKKINCHI_PAROL)
        self.client.post(reverse("kirish_tasdiq"), {"ikkinchi": demo.IKKINCHI_PAROL})
        self.assertEqual(self.client.get(reverse("kabinet")).status_code, 200)

    def test_namuna_hisob_parollari_ozgarmaydi(self):
        self.client.force_login(self.rais)
        r = self.client.post(reverse("parol"), {"old_password": P, "new_password1": "Boshqa-Parol-77", "new_password2": "Boshqa-Parol-77"}, follow=True)
        self.assertContains(r, "namunaviy (demo) hisob")
        self.client.post(reverse("ikkinchi_parol"), {"amal": "qoy", "parol": P, "yangi": "Yangi-sir 99", "takror": "Yangi-sir 99"})
        self.client.post(reverse("ikki_bosqich_sozla"), {"kod": "123456", "parol": P})
        self.rais.refresh_from_db()
        self.assertTrue(self.rais.check_password(P))
        self.assertTrue(ib.tekshir(self.rais, ikkinchi=demo.IKKINCHI_PAROL)[0])
        self.assertFalse(ib.ilova_bor(self.rais))
        # fuqaro hisobini o'chirib (anonimlashtirib) bo'lmaydi
        self.client.force_login(self.fuqaro)
        self.client.post(reverse("rozilik_qaytar"), {"parol": P, "tasdiq": "ha"})
        self.fuqaro.refresh_from_db()
        self.assertTrue(self.fuqaro.is_active)

    def test_ozi_ochgan_hisobda_hammasi_ishlaydi(self):
        self.client.force_login(self.mehmon)
        r = self.client.post(reverse("ikkinchi_parol"), {"amal": "qoy", "parol": P, "yangi": "Yangi-sir 99", "takror": "Yangi-sir 99"})
        self.assertContains(r, "Ikkinchi parol saqlandi")

    def test_bloklash_login_va_ip(self):
        self.assertEqual(bloklash_parametrlari(None, {"username": "fuqaro"}), [["username", "ip_address"]])

    def test_admin_parol_ozgartirish_bloklangan(self):
        admin = User.objects.create_superuser("admin", password=P)
        ib.ikkinchi_parol_qoy(admin, demo.IKKINCHI_PAROL)
        self.client.force_login(admin)
        r = self.client.get(reverse("admin:auth_user_password_change", args=[self.fuqaro.pk]))
        self.assertRedirects(r, reverse("admin:accounts_user_change", args=[self.fuqaro.pk]), fetch_redirect_response=False)
        r = self.client.get(reverse("admin:auth_user_password_change", args=[self.mehmon.pk]))
        self.assertEqual(r.status_code, 200)


class DemoTayyorlaTest(TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fayl = Path(self.tmp.name) / "demo_sana.txt"
        o = override_settings(DEMO_SANA_FAYLI=self.fayl)
        o.enable()
        self.addCleanup(o.disable)

    def test_oddiy_rejimda_ishlamaydi(self):
        with self.assertRaises(CommandError):
            call_command("demo_tayyorla")

    @override_settings(DEMO_REJIM=True)
    def test_bazani_toldiradi(self):
        call_command("demo_tayyorla", verbosity=0)
        rais = User.objects.get(username="bodomzor_rais")
        self.assertTrue(ib.tekshir(rais, ikkinchi=demo.IKKINCHI_PAROL)[0])
        self.assertTrue(User.objects.get(username="admin").ikkinchi_parol)
        self.assertEqual(User.objects.get(username="fuqaro").ikkinchi_parol, "")
        self.assertGreater(User.objects.filter(rol="fuqaro").count(), 100)
        self.assertFalse(ib.sozlash_kerak(rais))
        self.assertTrue(self.fayl.exists())
        # qayta chaqirilsa ham buzilmaydi
        call_command("demo_tayyorla", verbosity=0)
        self.assertEqual(User.objects.filter(username="bodomzor_rais").count(), 1)

    @override_settings(DEMO_REJIM=True)
    def test_tez_vaqtlarni_suradi(self):
        """Server uyg'onganda: baza qaytadan qurilmaydi, vaqtlar qurilgandan beri o'tgan vaqtga suriladi."""
        from datetime import datetime, timedelta

        from django.utils import timezone

        from core.models import KpiBaho
        from murojaat.models import Murojaat

        call_command("demo_tayyorla", verbosity=0)
        otdi = timedelta(days=40, hours=7)
        qurilgan = datetime.fromisoformat(self.fayl.read_text()) - otdi
        self.fayl.write_text(qurilgan.isoformat())
        m = Murojaat.objects.exclude(nazorat_muddati=None).order_by("pk").first()
        oy_oldin = sorted(KpiBaho.objects.values_list("oy", flat=True).distinct())
        n_oldin = User.objects.count()
        call_command("demo_tayyorla", tez=True, verbosity=0)
        m2 = Murojaat.objects.get(pk=m.pk)
        self.assertAlmostEqual((m2.yaratilgan - m.yaratilgan).total_seconds(), otdi.total_seconds(), delta=5)
        kun = (timezone.localdate() - timezone.localdate(qurilgan)).days
        self.assertEqual(m2.nazorat_muddati - m.nazorat_muddati, timedelta(days=kun))
        oy_keyin = sorted(KpiBaho.objects.values_list("oy", flat=True).distinct())
        self.assertTrue(all(o.day == 1 for o in oy_keyin))
        self.assertGreater(oy_keyin[0], oy_oldin[0])
        self.assertEqual(User.objects.count(), n_oldin)          # qaytadan qurilmagan
        # yana bir marta — hozirgina surilgan, hech narsa o'zgarmaydi
        call_command("demo_tayyorla", tez=True, verbosity=0)
        self.assertEqual(Murojaat.objects.get(pk=m.pk).yaratilgan, m2.yaratilgan)

    @override_settings(DEMO_REJIM=True)
    def test_tez_baza_yoq_bolsa_quradi(self):
        call_command("demo_tayyorla", tez=True, verbosity=0)
        self.assertTrue(User.objects.filter(username="bodomzor_rais").exists())


class DemoXeshTest(TestCase):
    def test_yengil_xesh_va_standart_xesh_tekshiriladi(self):
        from django.contrib.auth.hashers import PBKDF2PasswordHasher
        h = demo.DemoPBKDF2()
        x = h.encode("Mahalla2026!", h.salt())
        self.assertIn("$100000$", x)
        self.assertTrue(h.verify("Mahalla2026!", x))
        self.assertFalse(h.must_update(x))
        std = PBKDF2PasswordHasher().encode("Mahalla2026!", "tuz1234567890abc")
        self.assertTrue(h.verify("Mahalla2026!", std))   # avval standart bilan saqlangan parollar ham ishlaydi
