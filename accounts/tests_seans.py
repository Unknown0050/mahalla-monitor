"""Kirgan qurilmalar (seanslar), haqiqiy IP manzil va begona qurilmani chiqarib yuborish."""
from datetime import timedelta

from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import ikki_bosqich as ib
from accounts.models import Seans, User
from accounts.seans import qurilma_nomi
from core.ip import mijoz_ip, qisqart
from core.models import Mahalla

P = "Qattiq-parol-2026"
CHROME_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SAFARI_IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
                 "Version/18.1 Mobile/15E148 Safari/604.1")


class IpTest(TestCase):
    def setUp(self):
        self.rf = RequestFactory()

    def req(self, **meta):
        return self.rf.get("/", REMOTE_ADDR=meta.pop("REMOTE_ADDR", "10.0.0.9"), **meta)

    @override_settings(MIJOZ_IP_SARLAVHA="", PROKSI_SONI=0)
    def test_proksisiz(self):
        self.assertEqual(mijoz_ip(self.req(HTTP_X_FORWARDED_FOR="1.2.3.4")), "10.0.0.9")   # XFF'ga ishonilmaydi

    @override_settings(MIJOZ_IP_SARLAVHA="", PROKSI_SONI=1)
    def test_nginx_xff_ongdan(self):
        # chapdagi «6.6.6.6» ni foydalanuvchi o'zi yozib yuborgan; Nginx o'ngga haqiqiysini qo'shgan
        self.assertEqual(mijoz_ip(self.req(HTTP_X_FORWARDED_FOR="6.6.6.6, 95.214.10.7")), "95.214.10.7")
        self.assertEqual(mijoz_ip(self.req(HTTP_X_FORWARDED_FOR="yaroqsiz")), "10.0.0.9")

    @override_settings(MIJOZ_IP_SARLAVHA="", PROKSI_SONI=2)
    def test_ikki_proksi(self):
        self.assertEqual(mijoz_ip(self.req(HTTP_X_FORWARDED_FOR="6.6.6.6, 95.214.10.7, 172.70.1.1")), "95.214.10.7")

    @override_settings(MIJOZ_IP_SARLAVHA="True-Client-IP", PROKSI_SONI=1)
    def test_render_cloudflare(self):
        r = self.req(HTTP_TRUE_CLIENT_IP="84.54.70.12", HTTP_X_FORWARDED_FOR="84.54.70.12, 172.70.1.1")
        self.assertEqual(mijoz_ip(r), "84.54.70.12")
        r = self.req(HTTP_TRUE_CLIENT_IP="<script>", HTTP_X_FORWARDED_FOR="84.54.70.12, 172.70.1.1")
        self.assertEqual(mijoz_ip(r), "172.70.1.1")   # yaroqsiz sarlavha — keyingi usul

    @override_settings(MIJOZ_IP_SARLAVHA="True-Client-IP", DEMO_REJIM=True)
    def test_demo_qisqartiradi(self):
        self.assertEqual(mijoz_ip(self.req(HTTP_TRUE_CLIENT_IP="84.54.70.12")), "84.54.70.0")
        self.assertEqual(qisqart("2a05:45c0:1234:5678::1"), "2a05:45c0:1234::")

    def test_qurilma_nomi(self):
        self.assertEqual(qurilma_nomi(CHROME_WIN), "Chrome · Windows")
        self.assertEqual(qurilma_nomi(SAFARI_IPHONE), "Safari · iPhone")
        self.assertIn("Edge", qurilma_nomi(CHROME_WIN.replace("Safari/537.36", "Safari/537.36 Edg/131.0")))
        self.assertIn("Yandex", qurilma_nomi("Mozilla/5.0 (Linux; Android 14) Chrome/120 YaBrowser/24.1 Mobile Safari/537.36"))
        self.assertEqual(qurilma_nomi(""), "Noma'lum qurilma")


@override_settings(MIJOZ_IP_SARLAVHA="", PROKSI_SONI=0)
class SeansTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        m = Mahalla.objects.create(nomi="Navro'z MFY", tuman="Chilonzor")
        cls.f = User.objects.create_user("ali_valiyev", password=P, rol="fuqaro", mahalla=m, first_name="Ali")
        cls.boshqa = User.objects.create_user("vali_aliyev", password=P, rol="fuqaro", mahalla=m)

    def mijoz(self, ip="95.214.10.7", ua=CHROME_WIN):
        c = Client(REMOTE_ADDR=ip, HTTP_USER_AGENT=ua)
        c.post(reverse("login"), {"username": "ali_valiyev", "password": P})
        return c

    def test_kirish_qurilma_va_ip_yoziladi(self):
        c = self.mijoz()
        s = Seans.objects.get(user=self.f)
        self.assertEqual((s.ip, s.oxirgi_ip, s.qurilma, s.holat), ("95.214.10.7", "95.214.10.7", "Chrome · Windows", "faol"))
        self.assertFalse(s.ikki_bosqich)
        self.assertEqual(c.session["_seans_id"], s.pk)
        r = c.get(reverse("profil"))
        self.assertContains(r, "Qurilmalar va kirishlar")
        self.assertContains(r, "Chrome · Windows")
        self.assertContains(r, "shu qurilma")
        self.assertContains(r, "95.214.10.7")

    def test_ip_ozgarsa_yangilanadi(self):
        c = self.mijoz()
        c.get(reverse("kabinet"), REMOTE_ADDR="213.230.80.1")
        s = Seans.objects.get(user=self.f)
        self.assertEqual((s.ip, s.oxirgi_ip), ("95.214.10.7", "213.230.80.1"))
        self.assertTrue(s.ip_ozgargan)

    def test_begona_qurilmani_chiqarish(self):
        men = self.mijoz()
        begona = self.mijoz(ip="5.188.1.1", ua=SAFARI_IPHONE)
        # men kabinetda ogohlantirishni ko'raman
        r = men.get(reverse("kabinet"))
        self.assertContains(r, "Hisobingizga boshqa qurilmadan kirildi")
        self.assertContains(r, "Safari · iPhone")
        sb = Seans.objects.get(user=self.f, qurilma="Safari · iPhone")
        men.post(reverse("seans_yakunla", args=[sb.pk]))
        sb.refresh_from_db()
        self.assertEqual(sb.holat, "yakunlandi")
        r = begona.get(reverse("kabinet"))
        self.assertRedirects(r, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", begona.session)
        self.assertEqual(men.get(reverse("kabinet")).status_code, 200)          # men qolaman

    def test_boshqa_hammasidan_chiqish(self):
        men = self.mijoz()
        b1, b2 = self.mijoz(ip="5.188.1.1"), self.mijoz(ip="5.188.1.2", ua=SAFARI_IPHONE)
        men.post(reverse("seanslar_yakunla"))
        for b in (b1, b2):
            self.assertEqual(b.get(reverse("kabinet")).status_code, 302)
        self.assertEqual(Seans.objects.filter(user=self.f, holat="faol").count(), 1)
        self.assertEqual(men.get(reverse("kabinet")).status_code, 200)

    def test_birovning_seansini_yopib_bolmaydi(self):
        c2 = Client(REMOTE_ADDR="1.1.1.1")
        c2.post(reverse("login"), {"username": "vali_aliyev", "password": P})
        sv = Seans.objects.get(user=self.boshqa)
        men = self.mijoz()
        men.post(reverse("seans_yakunla", args=[sv.pk]))
        sv.refresh_from_db()
        self.assertEqual(sv.holat, "faol")

    def test_chiqish_va_parol_ozgarishi(self):
        men, begona = self.mijoz(), self.mijoz(ip="5.188.1.1")
        r = men.post(reverse("parol"), {"old_password": P, "new_password1": "Yangi-parol-2027!", "new_password2": "Yangi-parol-2027!"})
        self.assertEqual(r.status_code, 302)
        holat = dict(Seans.objects.filter(user=self.f).values_list("ip", "holat"))
        self.assertEqual(holat["5.188.1.1"], "parol")
        self.assertEqual(holat["95.214.10.7"], "faol")
        self.assertEqual(begona.get(reverse("kabinet")).status_code, 302)
        men.post(reverse("logout"))
        self.assertFalse(Seans.objects.filter(user=self.f, holat="faol").exists())
        self.assertTrue(Seans.objects.filter(user=self.f, holat="chiqdi").exists())

    def test_ikki_bosqich_belgisi(self):
        ib.ikkinchi_parol_qoy(self.f, "Ikkinchi-sir 7")
        c = Client(REMOTE_ADDR="95.214.10.7", HTTP_USER_AGENT=CHROME_WIN)
        c.post(reverse("login"), {"username": "ali_valiyev", "password": P})
        self.assertFalse(Seans.objects.filter(user=self.f).exists())   # 2-bosqichgacha hali kirmagan
        c.post(reverse("kirish_tasdiq"), {"ikkinchi": "Ikkinchi-sir 7"})
        self.assertTrue(Seans.objects.get(user=self.f).ikki_bosqich)

    def test_eski_sessiya_royxatga_olinadi(self):
        c = Client(REMOTE_ADDR="95.214.10.7")
        c.force_login(self.f)
        s = c.session
        s.pop("_seans_id", None)
        s.save()
        Seans.objects.all().delete()
        c.get(reverse("kabinet"))
        self.assertEqual(Seans.objects.filter(user=self.f, holat="faol").count(), 1)

    @override_settings(AXES_ENABLED=True)
    def test_muvaffaqiyatsiz_urinishlar_korinadi(self):
        c = Client(REMOTE_ADDR="5.188.1.1", HTTP_USER_AGENT=SAFARI_IPHONE)
        for _ in range(2):
            c.post(reverse("login"), {"username": "ali_valiyev", "password": "noto'g'ri"})
        men = self.mijoz()
        r = men.get(reverse("profil"))
        self.assertContains(r, "Muvaffaqiyatsiz kirish urinishlari")
        self.assertContains(r, "5.188.1.1")

    def test_tozalash_va_anonim(self):
        from core import rejali
        self.mijoz()
        Seans.objects.update(oxirgi_faollik=timezone.now() - timedelta(days=30))
        rejali._tozalash()
        self.assertEqual(Seans.objects.get(user=self.f).holat, "muddat")
        from accounts.anonim import anonimlashtir
        anonimlashtir(self.f)
        self.assertFalse(Seans.objects.filter(user=self.f).exists())

    def test_admin_amali(self):
        begona = self.mijoz(ip="5.188.1.1")
        admin = User.objects.create_superuser("bosh", password=P)
        ib.ikkinchi_parol_qoy(admin, "Ikkinchi-sir 7")
        a = Client()
        a.force_login(admin)
        self.assertEqual(a.get(reverse("admin:accounts_seans_changelist")).status_code, 200)
        a.post(reverse("admin:accounts_user_changelist"), {"action": "seanslarni_yakunla", "_selected_action": [self.f.pk]})
        self.assertEqual(Seans.objects.get(user=self.f).holat, "mamur")
        self.assertEqual(begona.get(reverse("kabinet")).status_code, 302)


@override_settings(DEMO_REJIM=True, MIJOZ_IP_SARLAVHA="", PROKSI_SONI=0)
class DemoSeansTest(TestCase):
    def test_demo_hisobda_boshqalar_korinmaydi(self):
        m = Mahalla.objects.create(nomi="Bodomzor", tuman="Yunusobod")
        User.objects.create_user("fuqaro", password=P, rol="fuqaro", mahalla=m)
        a = Client(REMOTE_ADDR="84.54.70.12", HTTP_USER_AGENT=CHROME_WIN)
        b = Client(REMOTE_ADDR="213.230.80.99", HTTP_USER_AGENT=SAFARI_IPHONE)
        for c in (a, b):
            c.post(reverse("login"), {"username": "fuqaro", "password": P})
        self.assertEqual(set(Seans.objects.values_list("ip", flat=True)), {"84.54.70.0", "213.230.80.0"})  # qisqartirilgan
        r = a.get(reverse("profil"))
        self.assertContains(r, "84.54.70.0")
        self.assertNotContains(r, "213.230.80")          # boshqa ko'ruvchining IP manzili yo'q
        self.assertNotContains(r, "Safari · iPhone")
        self.assertNotContains(a.get(reverse("kabinet")), "boshqa qurilmadan kirildi")
        a.post(reverse("seanslar_yakunla"))
        self.assertEqual(b.get(reverse("kabinet")).status_code, 200)   # boshqa ko'ruvchi chiqarilmaydi
