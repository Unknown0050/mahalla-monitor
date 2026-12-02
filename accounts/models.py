from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """Tizim foydalanuvchisi: fuqaro yoki «Mahalla yettiligi» a'zosi (xodim)."""

    class Rol(models.TextChoices):
        FUQARO = "fuqaro", "Fuqaro"
        XODIM = "xodim", "Mahalla yettiligi a'zosi"
        ADMIN = "admin", "Tizim ma'muri"

    class Lavozim(models.TextChoices):
        RAIS = "rais", "Fuqarolar yig'ini raisi"
        HOKIM = "hokim", "Hokim yordamchisi"
        YOSHLAR = "yoshlar", "Yoshlar yetakchisi"
        XOTIN = "xotin", "Xotin-qizlar faoli"
        PROFIL = "profil", "Profilaktika inspektori"
        IJTIMOIY = "ijtimoiy", "Ijtimoiy xodim"
        SOLIQ = "soliq", "Soliq inspektori"

    class Jins(models.TextChoices):
        ERKAK = "e", "Erkak"
        AYOL = "a", "Ayol"

    rol = models.CharField("Rol", max_length=10, choices=Rol.choices, default=Rol.FUQARO)
    lavozim = models.CharField("Lavozim", max_length=12, choices=Lavozim.choices, blank=True)
    otasining_ismi = models.CharField("Otasining ismi", max_length=80, blank=True)
    telefon = models.CharField("Telefon", max_length=20, blank=True)
    telefon_tasdiqlangan = models.BooleanField(
        "Telefon tasdiqlangan", default=False,
        help_text="Faqat Telegram kontakt orqali tasdiqlanadi. Bot raqam bo'yicha faqat tasdiqlangan hisobni ulaydi.")
    tugilgan_sana = models.DateField("Tug'ilgan sana", null=True, blank=True)
    jins = models.CharField("Jinsi", max_length=1, choices=Jins.choices, blank=True)
    mahalla = models.ForeignKey(
        "core.Mahalla", verbose_name="Mahalla", on_delete=models.PROTECT,
        null=True, blank=True, related_name="aholi",
    )
    manzil = models.CharField("Yashash manzili", max_length=255, blank=True)
    rozilik_vaqt = models.DateTimeField("Shaxsga doir ma'lumotlarni qayta ishlashga rozilik", null=True, blank=True)
    ikkinchi_parol = models.CharField("Ikkinchi parol (xesh)", max_length=128, blank=True, editable=False,
                                      help_text="Hisob egasi o'zi qo'yadi; kirishda asosiy paroldan keyin so'raladi")
    ikki_bosqich = models.BooleanField("Autentifikator ilovasi", default=False,
                                       help_text="Paroldan keyin telefondagi autentifikator ilovasidagi kod ham so'raladi")
    totp_kalit = models.CharField("Autentifikator kaliti (shifrlangan)", max_length=255, blank=True, editable=False)
    totp_oxirgi = models.BigIntegerField("Oxirgi ishlatilgan kod oralig'i", default=0, editable=False)
    ikki_xato = models.PositiveSmallIntegerField("Kod bo'yicha xato urinishlar", default=0, editable=False)
    ikki_xato_vaqt = models.DateTimeField("Oxirgi xato urinish", null=True, blank=True, editable=False)

    # Davlat daftarlari: fuqaro o'zi belgilamaydi, mahalla yettiligi qarori bilan o'rnatiladi (DaftarTavsiya)
    # «Kam ta'minlangan» maqomini 2026-yil 1-fevraldan Ijtimoiy reyestr belgilaydi — mahalla faqat hujjat bilan qayd etadi
    kam_taminlangan = models.BooleanField("Ijtimoiy reyestrda (kam ta'minlangan oila)", default=False)
    temir_daftar = models.BooleanField("«Temir daftar»da turadi", default=False)
    yoshlar_daftari = models.BooleanField("«Yoshlar daftari»da turadi", default=False)
    ayollar_daftari = models.BooleanField("«Ayollar daftari»da turadi", default=False)
    oila_azolari = models.PositiveSmallIntegerField("Oila a'zolari soni", null=True, blank=True)
    daftar_tasdiqlangan = models.BooleanField("Ijtimoiy holat yettilik qarori bilan belgilangan", default=False)
    tasdiqlagan = models.ForeignKey(
        "self", verbose_name="Tasdiqlagan xodim", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="+",
    )
    tasdiqlangan_vaqt = models.DateTimeField("Tasdiqlangan vaqt", null=True, blank=True)

    class Meta:
        verbose_name = "Foydalanuvchi"
        verbose_name_plural = "Foydalanuvchilar"

    def __str__(self):
        return self.fio or self.username

    @property
    def fio(self):
        return " ".join(p for p in [self.last_name, self.first_name, self.otasining_ismi] if p).strip()

    @property
    def is_xodim(self):
        return self.rol in (self.Rol.XODIM, self.Rol.ADMIN) or self.is_superuser

    @property
    def is_admin(self):
        return self.rol == self.Rol.ADMIN or self.is_superuser

    @property
    def toifalar(self):
        """Fuqaroning o'zi belgilagan ijtimoiy toifalari (nomlari)."""
        out = []
        if self.temir_daftar:
            out.append("Temir daftar")
        if self.yoshlar_daftari:
            out.append("Yoshlar daftari")
        if self.ayollar_daftari:
            out.append("Ayollar daftari")
        if self.kam_taminlangan:
            out.append("Ijtimoiy reyestr")
        return out

    @property
    def ijtimoiy_toifali(self):
        return bool(self.toifalar)

    def tasdiqla(self, xodim):
        self.daftar_tasdiqlangan = True
        self.tasdiqlagan = xodim
        self.tasdiqlangan_vaqt = timezone.now()
        self.save(update_fields=["daftar_tasdiqlangan", "tasdiqlagan", "tasdiqlangan_vaqt"])


class DaftarTavsiya(models.Model):
    """Fuqaroni davlat daftariga kiritish yoki undan chiqarish bo'yicha taklif.

    Fuqaro o'zi belgilay olmaydi. Yettilik a'zosi taklif kiritadi; mahalla raisi
    o'z tavsiyasi bilan yoki yettilik kelishuvi (kvorum: kamida 5 a'zo, oddiy
    ko'pchilik, teng bo'lsa rais ovozi hal qiluvchi) bilan qaror qiladi.
    """

    class Daftar(models.TextChoices):
        TEMIR = "temir_daftar", "«Temir daftar»"
        YOSHLAR = "yoshlar_daftari", "«Yoshlar daftari»"
        AYOLLAR = "ayollar_daftari", "«Ayollar daftari»"
        KAM = "kam_taminlangan", "Ijtimoiy reyestr (kam ta'minlangan oila)"

    class Amal(models.TextChoices):
        KIRITISH = "kiritish", "Kiritish"
        CHIQARISH = "chiqarish", "Chiqarish"

    class Holat(models.TextChoices):
        KUTILMOQDA = "kutilmoqda", "Qaror kutilmoqda"
        TASDIQLANDI = "tasdiqlandi", "Tasdiqlandi"
        RAD = "rad", "Rad etildi"

    class QarorTuri(models.TextChoices):
        RAIS = "rais", "Rais tavsiyasi"
        YETTILIK = "yettilik", "Yettilik kelishuvi"
        HUJJAT = "hujjat", "Ijtimoiy reyestr ma'lumotnomasi"

    KVORUM = 5
    AZOLAR = 7

    fuqaro = models.ForeignKey(User, verbose_name="Fuqaro", on_delete=models.PROTECT, related_name="daftar_tavsiyalari")
    daftar = models.CharField("Daftar", max_length=16, choices=Daftar.choices)
    amal = models.CharField("Amal", max_length=10, choices=Amal.choices, default=Amal.KIRITISH)
    asos = models.TextField("Asos", help_text="Oilaning ahvoli, o'rganish natijasi, davlat ro'yxatidagi ma'lumot")
    taklif_berdi = models.ForeignKey(User, verbose_name="Taklif kiritgan", on_delete=models.SET_NULL, null=True, related_name="+")
    yaratilgan = models.DateTimeField("Kiritilgan", default=timezone.now)
    holat = models.CharField("Holat", max_length=12, choices=Holat.choices, default=Holat.KUTILMOQDA)
    qaror_turi = models.CharField("Qaror turi", max_length=10, choices=QarorTuri.choices, blank=True)
    ha = models.PositiveSmallIntegerField("Ha", null=True, blank=True)
    yoq = models.PositiveSmallIntegerField("Yo'q", null=True, blank=True)
    qaror_bergan = models.ForeignKey(User, verbose_name="Qaror bergan", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    qaror_vaqt = models.DateTimeField("Qaror vaqti", null=True, blank=True)
    qaror_izoh = models.CharField("Qaror izohi", max_length=500, blank=True)
    shoshilinch = models.BooleanField("Shoshilinch holat (yong'in, og'ir kasallik va h.k.)", default=False)
    ijtimoiy_baho = models.TextField("Ijtimoiy xodim bahosi", blank=True,
                                     help_text="«Temir daftar» uchun: oilaning ehtiyojlarini baholash natijasi")
    hujjat_raqami = models.CharField("Ma'lumotnoma raqami va sanasi", max_length=80, blank=True)
    muddat = models.DateField("Ko'rib chiqish muddati", null=True, blank=True)

    class Meta:
        verbose_name = "Daftar tavsiyasi"
        verbose_name_plural = "Daftar tavsiyalari"
        ordering = ["-yaratilgan"]

    def __str__(self):
        return f"{self.fuqaro} — {self.get_daftar_display()} ({self.get_amal_display().lower()})"

    @property
    def kutilmoqda(self):
        return self.holat == self.Holat.KUTILMOQDA

    def save(self, *args, **kwargs):
        if self.muddat is None and self.holat == self.Holat.KUTILMOQDA:
            from core import yettilik as yt

            bugun = timezone.localtime(self.yaratilgan).date() if self.yaratilgan else timezone.localdate()
            if self.daftar == self.Daftar.TEMIR:
                self.muddat = bugun + timedelta(days=yt.TEMIR_SHOSHILINCH_KUN if self.shoshilinch else yt.TEMIR_KUN)
            elif self.daftar == self.Daftar.AYOLLAR:
                self.muddat = yt.ish_kuni_qosh(bugun, yt.AYOLLAR_ISH_KUNI)
        super().save(*args, **kwargs)

    @property
    def muddati_otgan(self):
        return self.kutilmoqda and self.muddat is not None and timezone.localdate() > self.muddat

    @staticmethod
    def shart_tekshir(fuqaro, daftar, amal):
        """Daftar mezonlari: xato matni yoki None."""
        from core import yettilik as yt

        if amal != "kiritish":
            return None
        yosh = yt._yosh(fuqaro)
        if daftar == DaftarTavsiya.Daftar.AYOLLAR:
            if fuqaro.jins != "a" and fuqaro.jins:
                return "«Ayollar daftari» faqat ayollar uchun."
            if yosh is None:
                return "Fuqaroning tug'ilgan sanasi kiritilmagan — «Ayollar daftari» mezonini tekshirib bo'lmaydi."
            if yosh <= yt.YOSHLAR_MAX_YOSH:
                return f"«Ayollar daftari» 30 yoshdan katta ayollar uchun. {yosh} yoshli fuqarolar «Yoshlar daftari»ga kiritiladi."
        if daftar == DaftarTavsiya.Daftar.YOSHLAR:
            if yosh is None:
                return "Fuqaroning tug'ilgan sanasi kiritilmagan — «Yoshlar daftari» mezonini tekshirib bo'lmaydi."
            if yosh > yt.YOSHLAR_MAX_YOSH:
                return f"«Yoshlar daftari» 30 yoshgacha bo'lganlar uchun (fuqaro {yosh} yoshda)."
        return None

    @staticmethod
    def yettilik_tekshir(ha, yoq):
        """(qabul_qilindimi, xato_matni|None, rais_ovozi_hal_qildimi)."""
        if ha is None or yoq is None or ha < 0 or yoq < 0:
            return False, "Ovozlar sonini kiriting.", False
        jami = ha + yoq
        if jami > DaftarTavsiya.AZOLAR:
            return False, f"Ovozlar yig'indisi {DaftarTavsiya.AZOLAR} tadan oshmasligi kerak.", False
        if jami < DaftarTavsiya.KVORUM:
            return False, f"Kvorum yo'q: kamida {DaftarTavsiya.KVORUM} a'zo (uchdan ikki qismi) ovoz berishi kerak.", False
        if ha < yoq:
            return False, "Ko'pchilik qarshi ovoz bergan: taklifni faqat rad etish mumkin.", False
        return True, None, ha == yoq

    def qaror(self, xodim, tasdiq, turi="", ha=None, yoq=None, izoh=""):
        self.holat = self.Holat.TASDIQLANDI if tasdiq else self.Holat.RAD
        self.qaror_turi = turi
        self.ha, self.yoq = ha, yoq
        self.qaror_bergan = xodim
        self.qaror_vaqt = timezone.now()
        self.qaror_izoh = izoh[:500]
        self.save()
        if tasdiq:
            f = self.fuqaro
            setattr(f, self.daftar, self.amal == self.Amal.KIRITISH)
            f.daftar_tasdiqlangan = f.ijtimoiy_toifali
            f.tasdiqlagan = xodim if f.daftar_tasdiqlangan else None
            f.tasdiqlangan_vaqt = self.qaror_vaqt if f.daftar_tasdiqlangan else None
            f.save(update_fields=[self.daftar, "daftar_tasdiqlangan", "tasdiqlagan", "tasdiqlangan_vaqt"])


class ZaxiraKod(models.Model):
    """Telefon yo'qolsa yoki ilova ishlamay qolsa kirish uchun bir martalik zaxira kodlar (faqat xeshi saqlanadi)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="zaxira_kodlar")
    kod_hash = models.CharField(max_length=128)
    yaratilgan = models.DateTimeField(auto_now_add=True)
    ishlatilgan = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Zaxira kod"
        verbose_name_plural = "Zaxira kodlar"


class Seans(models.Model):
    """Hisobga kirgan qurilma (seans): qachon, qaysi IP manzildan, qaysi brauzer va qurilmadan.

    Hisob egasi Profil → «Qurilmalar va kirishlar» bo'limida faol seanslarini ko'radi va begona qurilmani
    chiqarib yuboradi. Seans yakunlansa, o'sha qurilmadagi keyingi so'rovda hisobdan chiqariladi."""

    class Holat(models.TextChoices):
        FAOL = "faol", "Faol"
        CHIQDI = "chiqdi", "O'zi chiqdi"
        YAKUNLANDI = "yakunlandi", "Boshqa qurilmadan yakunlandi"
        MUDDAT = "muddat", "Muddati tugadi"
        MAMUR = "mamur", "Ma'mur yakunladi"
        PAROL = "parol", "Parol o'zgargani uchun yakunlandi"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="seanslar", verbose_name="Foydalanuvchi")
    ip = models.GenericIPAddressField("Kirgan IP manzil", null=True, blank=True)
    oxirgi_ip = models.GenericIPAddressField("Oxirgi IP manzil", null=True, blank=True)
    user_agent = models.CharField("Brauzer (User-Agent)", max_length=255, blank=True)
    qurilma = models.CharField("Qurilma", max_length=80, blank=True)
    ikki_bosqich = models.BooleanField("Ikki bosqich bilan kirgan", default=False)
    kirgan = models.DateTimeField("Kirgan vaqt", default=timezone.now, db_index=True)
    oxirgi_faollik = models.DateTimeField("Oxirgi faollik", default=timezone.now)
    tugagan = models.DateTimeField("Tugagan vaqt", null=True, blank=True)
    holat = models.CharField("Holat", max_length=12, choices=Holat.choices, default=Holat.FAOL, db_index=True)

    class Meta:
        verbose_name = "Seans (kirgan qurilma)"
        verbose_name_plural = "Seanslar (kirgan qurilmalar)"
        ordering = ["-oxirgi_faollik"]
        indexes = [models.Index(fields=["user", "holat", "-oxirgi_faollik"])]

    def __str__(self):
        q = self.qurilma or "noma'lum qurilma"
        return f"{self.user} · {q} · {self.ip or '—'}"

    @property
    def hozirgina(self):
        """Oxirgi 2 daqiqada faol bo'lgan («0 daqiqa oldin» o'rniga «hozirgina»)."""
        from datetime import timedelta
        return timezone.now() - self.oxirgi_faollik < timedelta(minutes=2)

    @property
    def ip_ozgargan(self):
        return bool(self.oxirgi_ip and self.ip and self.oxirgi_ip != self.ip)
