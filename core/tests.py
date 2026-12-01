from django.core.management import call_command
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from kredit.models import KreditAriza, KreditDastur, oylik_tolov
from hujjat.models import Hujjat
from murojaat.models import Murojaat

P = "Mahalla2026!"
MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class TizimTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("namuna", verbosity=0)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def login(self, u):
        self.client.logout()
        self.assertTrue(self.client.login(username=u, password=P))

    def test_ochiq_sahifalar(self):
        for name in ["home", "login", "xodim_login", "royxat", "yettilik"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        # kredit imkoniyatlari umumiy ekranda yo'q: faqat kirgan fuqaro profil orqali ochadi
        self.assertNotContains(self.client.get(reverse("home")), "/kredit/")
        self.assertEqual(self.client.get(reverse("kredit:dasturlar")).status_code, 302)
        d = KreditDastur.objects.first()
        self.assertEqual(self.client.get(d.get_absolute_url()).status_code, 302)

    def test_fuqaro_sahifalari(self):
        self.login("fuqaro")
        for name in ["kabinet", "profil", "profil_tahrir", "parol", "murojaat:mening", "murojaat:yangi", "hujjat:reyestr", "kredit:dasturlar", "kredit:arizalarim"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        # xodim sahifalari va statistika yopiq
        for name in ["murojaat:boshqaruv", "aholi", "statistika", "fuqarolar"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 302, name)
        # boshqa fuqaroning murojaati ko'rinmaydi
        boshqa = Murojaat.objects.exclude(muallif__username="fuqaro").filter(mahalla__nomi="Bodomzor").first()
        self.assertEqual(self.client.get(boshqa.get_absolute_url()).status_code, 404)

    def test_xodim_sahifalari(self):
        self.login("bodomzor_rais")
        for name in ["kabinet", "murojaat:boshqaruv", "fuqarolar", "aholi", "statistika", "kredit:arizalar"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        m = Murojaat.objects.filter(mahalla__nomi="Bodomzor").first()
        self.assertEqual(self.client.get(m.get_absolute_url()).status_code, 200)
        # boshqa mahalla murojaati yopiq
        boshqa = Murojaat.objects.exclude(mahalla__nomi="Bodomzor").first()
        self.assertEqual(self.client.get(boshqa.get_absolute_url()).status_code, 404)
        a = KreditAriza.objects.filter(fuqaro__mahalla__nomi="Bodomzor").first()
        if a:
            self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 200)

    def test_admin_hammasini_koradi(self):
        self.login("admin")
        for name in ["kabinet", "murojaat:boshqaruv", "fuqarolar", "aholi", "statistika", "kredit:arizalar"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        mah = User.objects.get(username="fuqaro").mahalla
        r = self.client.get(reverse("aholi") + f"?mahalla={mah.pk}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["mah_tanlov"], mah)

    def test_royxat_va_murojaat(self):
        mah = User.objects.get(username="fuqaro").mahalla
        malumot = {
            "username": "yangi_fuqaro", "last_name": "Test", "first_name": "Aziza", "telefon": "+998901112233",
            "mahalla": mah.pk, "temir_daftar": "on", "password1": "Qwerty!2026x", "password2": "Qwerty!2026x",
        }
        r = self.client.post(reverse("royxat"), malumot)  # roziliksiz — ro'yxatdan o'tmaydi
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="yangi_fuqaro").exists())
        r = self.client.post(reverse("royxat"), {**malumot, "rozilik": "on"})
        self.assertEqual(r.status_code, 302)
        u = User.objects.get(username="yangi_fuqaro")
        self.assertIsNotNone(u.rozilik_vaqt)
        # fuqaro daftarni o'zi belgilay olmaydi
        self.assertFalse(u.temir_daftar)
        from accounts.forms import ProfilForm, RoyxatForm
        for form in (RoyxatForm, ProfilForm):
            self.assertFalse({"temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan"} & set(form.base_fields))
        r = self.client.post(reverse("murojaat:yangi"), {"kategoriya": "suv", "sarlavha": "Ko'chamizda suv yo'q", "matn": "Uch kundan beri", "ustuvorlik": 3})
        m = Murojaat.objects.get(muallif=u)
        # o'xshash ochiq murojaat bo'lsa, fuqaroga avval qo'shilish taklif qilinadi
        self.assertIn(r["Location"], (m.get_absolute_url(), reverse("murojaat:oxshash", args=[m.pk])))
        # xodim holatni o'zgartiradi
        self.login("bodomzor_hokim")
        r = self.client.post(m.get_absolute_url(), {"amal": "xodim", "holat": "hal", "ustuvorlik": 3, "masul": User.objects.get(username="bodomzor_hokim").pk, "izoh": "Quvur almashtirildi"})
        self.assertEqual(r.status_code, 302)
        m.refresh_from_db()
        self.assertEqual(m.holat, "hal")
        self.assertIsNotNone(m.hal_qilingan)
        # yuborildi + avtomatik yo'naltirish (rais) + qayta yo'naltirish (hokim yordamchisi) + holat o'zgarishi
        self.assertEqual(m.harakatlar.count(), 4)
        self.assertEqual(m.yonaltirilgan, "hokim")


    def test_kredit_arizasi(self):
        self.login("fuqaro")
        u = User.objects.get(username="fuqaro")
        u.kredit_arizalari.all().delete()
        d = KreditDastur.objects.filter(uchun_temir_daftar=True).first()
        r = self.client.get(reverse("kredit:ariza_yangi", args=[d.pk]))
        self.assertEqual(r.status_code, 200)
        # chegaradan oshgan summa rad etiladi
        r = self.client.post(reverse("kredit:ariza_yangi", args=[d.pk]), {"summa": int(d.max_summa) + 1, "muddat_oy": d.muddat_oy, "ish_orni": 1, "loyiha": "x" * 50, "rozilik": "on"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(u.kredit_arizalari.exists())
        r = self.client.post(reverse("kredit:ariza_yangi", args=[d.pk]), {"summa": int(d.min_summa), "muddat_oy": d.muddat_oy, "ish_orni": 2, "loyiha": "Tikuvchilik sexi ochaman, ikki kishini ishga olaman va maktab formasi tikaman.", "rozilik": "on"})
        a = u.kredit_arizalari.get()
        self.assertRedirects(r, a.get_absolute_url() + "?hujjat=1")
        # mos kelmaydigan dastur
        yosh = KreditDastur.objects.filter(uchun_yoshlar_daftari=True, uchun_temir_daftar=False).first()
        if yosh and not u.yoshlar_daftari:
            r = self.client.get(reverse("kredit:ariza_yangi", args=[yosh.pk]))
            self.assertEqual(r.status_code, 302)

    def test_oylik_tolov(self):
        imt, asosiy, jami = oylik_tolov(12_000_000, 12, 12, 0)
        self.assertEqual(imt, 120000)
        self.assertAlmostEqual(asosiy, 1066185, delta=2)
        self.assertGreater(jami, 12_000_000)

    def test_alohida_kirish(self):
        # fuqaro xodim sahifasidan kira olmaydi
        r = self.client.post(reverse("xodim_login"), {"username": "fuqaro", "password": P})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        # xodim fuqaro sahifasidan kira olmaydi
        r = self.client.post(reverse("login"), {"username": "bodomzor_rais", "password": P})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        # to'g'ri sahifalardan kiradi
        self.assertEqual(self.client.post(reverse("xodim_login"), {"username": "bodomzor_rais", "password": P}).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.post(reverse("login"), {"username": "fuqaro", "password": P}).status_code, 302)
        # xodim sahifasiga kirmagan holda — xodim kirishiga yo'naltiriladi
        self.client.logout()
        r = self.client.get(reverse("fuqarolar"))
        self.assertTrue(r["Location"].startswith(reverse("xodim_login")))

    def test_hujjat_yuklash_va_ruxsat(self):
        pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
        self.login("fuqaro")
        u = User.objects.get(username="fuqaro")
        # reyestrga
        r = self.client.post(reverse("hujjat:reyestr"), {"fayl": SimpleUploadedFile("pasport.pdf", pdf, "application/pdf"), "tur": "id"})
        self.assertEqual(r.status_code, 302)
        h = Hujjat.objects.get(asl_nomi="pasport.pdf")
        self.assertEqual(h.fuqaro, u)
        self.assertEqual(h.nomi, "pasport")
        self.assertEqual(self.client.get(reverse("hujjat:yuklab", args=[h.pk])).status_code, 200)
        # soxta PDF va ruxsat etilmagan kengaytma rad etiladi
        self.client.post(reverse("hujjat:reyestr"), {"fayl": SimpleUploadedFile("soxta.pdf", b"MZ....", "application/pdf"), "tur": "id"})
        self.client.post(reverse("hujjat:reyestr"), {"fayl": SimpleUploadedFile("virus.exe", b"MZ....", "application/octet-stream"), "tur": "boshqa"})
        self.assertFalse(Hujjat.objects.filter(asl_nomi__in=["soxta.pdf", "virus.exe"]).exists())
        # murojaatga
        m = u.murojaatlar.first() or Murojaat.objects.create(muallif=u, mahalla=u.mahalla, kategoriya="suv", sarlavha="Suv yo'q uch kundan beri", matn="x")
        self.client.post(reverse("hujjat:yuklash", args=["murojaat", m.pk]), {"fayl": SimpleUploadedFile("rasm.png", b"\x89PNG\r\n", "image/png"), "tur": "rasm"})
        self.assertTrue(m.hujjatlar.filter(asl_nomi="rasm.png").exists())
        # boshqa fuqaro ko'ra olmaydi
        boshqa = User.objects.filter(rol="fuqaro", mahalla=u.mahalla).exclude(pk=u.pk).first()
        boshqa.set_password(P); boshqa.save()
        self.login(boshqa.username)
        self.assertEqual(self.client.get(reverse("hujjat:yuklab", args=[h.pk])).status_code, 404)
        # o'z mahallasi xodimi ko'radi, boshqa mahalla xodimi ko'rmaydi
        self.login("bodomzor_ijtimoiy")
        self.assertEqual(self.client.get(reverse("hujjat:yuklab", args=[h.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("fuqaro", args=[u.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("hujjat:reyestr")).status_code, 200)
        self.login("minor_rais")
        self.assertEqual(self.client.get(reverse("hujjat:yuklab", args=[h.pk])).status_code, 404)
        # xodim ichki hujjatni fuqaro kartochkasiga yuklaydi — fuqaro ko'rmaydi
        self.login("bodomzor_hokim")
        self.client.post(reverse("hujjat:yuklash", args=["fuqaro", u.pk]), {"fayl": SimpleUploadedFile("dalolatnoma.pdf", pdf, "application/pdf"), "tur": "dalolatnoma", "ichki": "on"})
        ichki = Hujjat.objects.get(asl_nomi="dalolatnoma.pdf")
        self.assertTrue(ichki.ichki)
        self.login("fuqaro")
        self.assertEqual(self.client.get(reverse("hujjat:yuklab", args=[ichki.pk])).status_code, 404)
        # fuqaro o'z hujjatini o'chiradi
        self.client.post(reverse("hujjat:ochirish", args=[h.pk]))
        self.assertFalse(Hujjat.objects.filter(pk=h.pk).exists())

    def test_profil(self):
        self.login("fuqaro")
        u = User.objects.get(username="fuqaro")
        r = self.client.get(reverse("profil"))
        self.assertContains(r, u.last_name)
        self.assertContains(r, u.telefon)
        self.assertContains(r, "Temir daftar")
        # tahrirlash: telefon o'zgaradi, ijtimoiy holat o'zgarmasa tasdiq saqlanadi
        data = {"last_name": u.last_name, "first_name": u.first_name, "otasining_ismi": u.otasining_ismi, "telefon": "+998 99 000 11 22",
                "jins": u.jins, "tugilgan_sana": u.tugilgan_sana.isoformat(), "mahalla": u.mahalla_id, "manzil": u.manzil,
                "oila_azolari": u.oila_azolari, "yoshlar_daftari": "on", "ayollar_daftari": "on"}
        eski = (u.temir_daftar, u.yoshlar_daftari, u.ayollar_daftari)
        r = self.client.post(reverse("profil_tahrir"), data)
        self.assertRedirects(r, reverse("profil"))
        u.refresh_from_db()
        self.assertEqual(u.telefon, "+998 99 000 11 22")
        # daftarlar fuqaro formasi orqali o'zgarmaydi
        self.assertEqual((u.temir_daftar, u.yoshlar_daftari, u.ayollar_daftari), eski)
        self.assertTrue(u.temir_daftar)
        # profilda kredit bo'limi bor
        self.assertContains(self.client.get(reverse("profil")), 'id="kredit"')
        # xodim profili: mahallani o'zi o'zgartira olmaydi
        self.login("bodomzor_rais")
        x = User.objects.get(username="bodomzor_rais")
        self.assertEqual(self.client.get(reverse("profil")).status_code, 200)
        boshqa = Murojaat.objects.exclude(mahalla=x.mahalla).first().mahalla
        self.client.post(reverse("profil_tahrir"), {"last_name": x.last_name, "first_name": x.first_name, "mahalla": boshqa.pk})
        x.refresh_from_db()
        self.assertNotEqual(x.mahalla_id, boshqa.pk)

    def test_daftar_tavsiya(self):
        from accounts.models import DaftarTavsiya
        f = User.objects.filter(rol="fuqaro", mahalla__nomi="Bodomzor", yoshlar_daftari=False).exclude(daftar_tavsiyalari__holat="kutilmoqda").first()
        f.tugilgan_sana = timezone_today().replace(year=timezone_today().year - 24)  # «Yoshlar daftari» — 30 yoshgacha
        f.save(update_fields=["tugilgan_sana"])
        url = reverse("fuqaro", args=[f.pk])
        # a'zo taklif kiritadi, lekin qaror qila olmaydi
        self.login("bodomzor_yoshlar")
        self.client.post(reverse("daftar_taklif", args=[f.pk]), {"daftar": "yoshlar_daftari", "amal": "kiritish", "asos": "Ishsiz, o'qishni davom ettira olmagan"})
        t = DaftarTavsiya.objects.get(fuqaro=f, daftar="yoshlar_daftari", holat="kutilmoqda")
        self.client.post(reverse("daftar_qaror", args=[t.pk]), {"amal": "rais"})
        t.refresh_from_db(); f.refresh_from_db()
        self.assertTrue(t.kutilmoqda)
        self.assertFalse(f.yoshlar_daftari)
        # takroriy taklif qabul qilinmaydi
        self.client.post(reverse("daftar_taklif", args=[f.pk]), {"daftar": "yoshlar_daftari", "amal": "kiritish", "asos": "Yana bir marta taklif"})
        self.assertEqual(DaftarTavsiya.objects.filter(fuqaro=f, daftar="yoshlar_daftari", holat="kutilmoqda").count(), 1)
        # rais: kvorumsiz yettilik qarori o'tmaydi
        self.login("bodomzor_rais")
        self.assertContains(self.client.get(url), "Yettilik kelishuvi")
        self.client.post(reverse("daftar_qaror", args=[t.pk]), {"amal": "yettilik", "ha": "3", "yoq": "1"})
        t.refresh_from_db(); self.assertTrue(t.kutilmoqda)
        # ko'pchilik qarshi bo'lsa tasdiqlab bo'lmaydi
        self.client.post(reverse("daftar_qaror", args=[t.pk]), {"amal": "yettilik", "ha": "2", "yoq": "4"})
        t.refresh_from_db(); self.assertTrue(t.kutilmoqda)
        # teng ovoz: rais ovozi hal qiladi
        self.client.post(reverse("daftar_qaror", args=[t.pk]), {"amal": "yettilik", "ha": "3", "yoq": "3"})
        t.refresh_from_db(); f.refresh_from_db()
        self.assertEqual(t.holat, "tasdiqlandi")
        self.assertEqual(t.qaror_turi, "yettilik")
        self.assertIn("rais ovozi", t.qaror_izoh)
        self.assertTrue(f.yoshlar_daftari)
        # rais tavsiyasi bilan chiqarish
        t2 = DaftarTavsiya.objects.create(fuqaro=f, daftar="yoshlar_daftari", amal="chiqarish", asos="30 yoshdan oshdi")
        self.client.post(reverse("daftar_qaror", args=[t2.pk]), {"amal": "rais", "izoh": "Yoshi o'tgan"})
        f.refresh_from_db()
        self.assertFalse(f.yoshlar_daftari)
        self.assertEqual(self.client.get(reverse("daftar")).status_code, 200)
        # fuqaro kira olmaydi
        self.login("fuqaro")
        self.assertEqual(self.client.get(reverse("daftar")).status_code, 302)

    def test_yonaltirish_qoidalari(self):
        from datetime import date

        from core import yettilik as yt
        f = User.objects.get(username="fuqaro")
        mah = f.mahalla
        # infratuzilma va bilmayman -> rais
        self.assertEqual(yt.masul_lavozim("suv")[0], "rais")
        self.assertEqual(yt.masul_lavozim("boshqa")[0], "rais")
        # jadval bo'yicha
        for k, rol in [("tadbirkor", "hokim"), ("tomorqa", "hokim"), ("sport", "yoshlar"), ("oilaviy", "xotin"),
                       ("nizo", "profil"), ("soliq_royxat", "soliq"), ("keksalar", "ijtimoiy"), ("tdaftar", "ijtimoiy")]:
            self.assertEqual(yt.masul_lavozim(k)[0], rol, k)
        # murojaatchiga qarab: ayol -> xotin-qizlar faoli, 30 yoshgacha erkak -> yoshlar yetakchisi, katta erkak -> hokim yordamchisi
        ayol = User(jins="a", tugilgan_sana=date(1980, 1, 1))
        yosh = User(jins="e", tugilgan_sana=date(timezone_today().year - 22, 1, 1))
        katta = User(jins="e", tugilgan_sana=date(1970, 1, 1))
        self.assertEqual(yt.masul_lavozim("bandlik", ayol)[0], "xotin")
        self.assertEqual(yt.masul_lavozim("tadbirkor", ayol)[0], "xotin")
        self.assertEqual(yt.masul_lavozim("bandlik", yosh)[0], "yoshlar")
        self.assertEqual(yt.masul_lavozim("bandlik", katta)[0], "hokim")
        # fuqaro yuborganda avtomatik biriktiriladi
        self.login("fuqaro")
        self.client.post(reverse("murojaat:yangi"), {"kategoriya": "moddiy", "sarlavha": "Qishki ko'mir uchun yordam", "matn": "x", "ustuvorlik": 2})
        m = Murojaat.objects.filter(muallif=f).latest("pk")
        self.assertEqual(m.yonaltirilgan, "ijtimoiy")
        self.assertEqual(m.masul, User.objects.get(username="bodomzor_ijtimoiy"))
        self.assertTrue(m.birgalikda)
        self.assertTrue(m.harakatlar.filter(matn__startswith="Avtomatik yo'naltirildi").exists())
        # formada guruhlangan masalalar ko'rinadi
        r = self.client.get(reverse("murojaat:yangi"))
        self.assertContains(r, "Profilaktika inspektori")
        self.assertContains(r, "«Temir daftar»ga kiritish")
        self.assertContains(r, "Qaysi muammo bilan kimga murojaat qilinadi?")
        self.assertContains(r, User.objects.get(username="bodomzor_soliq").last_name)

    def test_maxfiy_murojaat(self):
        self.login("fuqaro")
        f = User.objects.get(username="fuqaro")
        self.client.post(reverse("murojaat:yangi"), {"kategoriya": "zoravonlik", "sarlavha": "Maxfiy murojaat qilyapman", "matn": "x", "ustuvorlik": 4})
        m = Murojaat.objects.filter(muallif=f).latest("pk")
        self.assertTrue(m.maxfiy)
        self.assertEqual(m.yonaltirilgan, "profil")
        self.assertEqual(self.client.get(m.get_absolute_url()).status_code, 200)
        for u, kod in [("bodomzor_hokim", 404), ("bodomzor_soliq", 404), ("bodomzor_profil", 200), ("bodomzor_rais", 200)]:
            self.login(u)
            self.assertEqual(self.client.get(m.get_absolute_url()).status_code, kod, u)
            ro = self.client.get(reverse("murojaat:boshqaruv") + "?belgi=" + ("maxfiy" if kod == 200 else ""))
            self.assertEqual(m in list(ro.context["page"].object_list), kod == 200, u)

    def test_yuqori_organga_yuborish(self):
        self.login("bodomzor_rais")
        m = Murojaat.objects.filter(mahalla__nomi="Bodomzor", maxfiy=False).exclude(holat__in=["hal", "rad"]).first()
        r = self.client.post(m.get_absolute_url(), {"amal": "xodim", "holat": m.holat, "ustuvorlik": m.ustuvorlik,
                                                    "masul": m.masul_id or "", "yuqori_organ": "xalq", "izoh": ""})
        self.assertEqual(r.status_code, 302)
        m.refresh_from_db()
        self.assertEqual(m.yuqori_organ, "xalq")
        self.assertIsNotNone(m.yuqori_vaqt)
        self.assertTrue(m.harakatlar.filter(matn__contains="Xalq qabulxonasi").exists())

    def test_yettilik_sahifasi(self):
        r = self.client.get(reverse("yettilik"))
        self.assertContains(r, "Soliq inspektori")
        self.assertContains(r, "Xalq qabulxonasi")
        self.login("fuqaro")
        r = self.client.get(reverse("yettilik"))
        rais = User.objects.get(username="bodomzor_rais")
        self.assertContains(r, rais.last_name)

    def test_kpi(self):
        from core.models import KpiBaho
        hokim = User.objects.get(username="bodomzor_hokim")
        # rais baholaydi
        self.login("bodomzor_rais")
        r = self.client.get(reverse("kpi"))
        self.assertEqual(len(r.context["rows"]), 7)
        oy = r.context["oy"]
        self.client.post(reverse("kpi"), {f"ball-{hokim.pk}": "17", f"izoh-{hokim.pk}": "Yaxshi"})
        self.assertEqual(KpiBaho.objects.get(xodim=hokim, oy=oy).ball, 17)
        # 20 dan katta ball qabul qilinmaydi
        self.client.post(reverse("kpi"), {f"ball-{hokim.pk}": "35"})
        self.assertEqual(KpiBaho.objects.get(xodim=hokim, oy=oy).ball, 17)
        # oddiy a'zo faqat o'zini ko'radi va baholay olmaydi
        self.login("bodomzor_soliq")
        r = self.client.get(reverse("kpi"))
        self.assertEqual([x["x"].username for x in r.context["rows"]], ["bodomzor_soliq"])
        self.client.post(reverse("kpi"), {f"ball-{hokim.pk}": "2"})
        self.assertEqual(KpiBaho.objects.get(xodim=hokim, oy=oy).ball, 17)
        # fuqaro kira olmaydi
        self.login("fuqaro")
        self.assertEqual(self.client.get(reverse("kpi")).status_code, 302)


def timezone_today():
    from django.utils import timezone
    return timezone.localdate()


@override_settings(MEDIA_ROOT=MEDIA)
class TuzatishlarTest(TestCase):
    """Kod tahlilida topilgan xatolar uchun regressiya testlari."""

    @classmethod
    def setUpTestData(cls):
        call_command("namuna", verbosity=0)

    def login(self, u):
        self.client.logout()
        self.assertTrue(self.client.login(username=u, password=P))

    def test_daftar_next_ochiq_yonaltirish_yoq(self):
        self.login("bodomzor_rais")
        f = User.objects.filter(rol="fuqaro", mahalla__nomi="Bodomzor", temir_daftar=False).first()
        r = self.client.post(reverse("daftar_taklif", args=[f.pk]),
                             {"daftar": "temir_daftar", "amal": "kiritish", "asos": "Oilaning ahvoli og'ir", "next": "https://evil.example/"})
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("evil.example", r["Location"])

    def test_maxfiy_murojaatga_hujjat_yuklab_bolmaydi(self):
        from murojaat import services
        muallif = User.objects.get(username="fuqaro")
        m, *_ = services.yarat(muallif, "zoravonlik", "Maxfiy sinov murojaati", "Matn matn matn matn")
        self.assertTrue(m.maxfiy)
        x = User.objects.filter(mahalla__nomi="Bodomzor", rol="xodim").exclude(lavozim__in=["rais", "profil"]).exclude(pk=m.masul_id).first()
        self.assertFalse(m.korish_mumkin(x))
        self.login(x.username)
        f = SimpleUploadedFile("a.txt", b"salom")
        r = self.client.post(reverse("hujjat:yuklash", args=["murojaat", m.pk]), {"fayl": f, "tur": "boshqa"})
        self.assertEqual(r.status_code, 404)
        self.assertFalse(Hujjat.objects.filter(murojaat=m).exists())

    def test_rasm_nomi_tasodifiy(self):
        from murojaat.models import rasm_yoli
        a, b = rasm_yoli(None, "tg_123_20260101.jpg"), rasm_yoli(None, "tg_123_20260101.jpg")
        self.assertNotEqual(a, b)
        self.assertNotIn("tg_123", a)
        self.assertTrue(a.endswith(".jpg"))

    def test_telefon_tekshiruvi(self):
        from accounts.forms import _telefon_tekshir
        from django import forms
        self.assertEqual(_telefon_tekshir("+998 90 123 45 67"), "+998 90 123 45 67")
        self.assertEqual(_telefon_tekshir(""), "")
        for yomon in ("123", "abc12345678", "+998<script>"):
            with self.assertRaises(forms.ValidationError):
                _telefon_tekshir(yomon)

    def test_statistika_kategoriya_hisobi(self):
        self.login("bodomzor_rais")
        r = self.client.get(reverse("statistika"))
        self.assertEqual(r.status_code, 200)
        jami = sum(k["jami"] for k in r.context["kat"])
        from core.utils import murojaat_scope
        self.assertEqual(jami, murojaat_scope(User.objects.get(username="bodomzor_rais"), Murojaat.objects.all()).count())
