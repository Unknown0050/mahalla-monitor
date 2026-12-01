from django.db import models


class Mahalla(models.Model):
    nomi = models.CharField("Mahalla nomi", max_length=120)
    tuman = models.CharField("Tuman (shahar)", max_length=120)
    viloyat = models.CharField("Viloyat", max_length=120, default="Toshkent shahri")
    manzil = models.CharField("MFY binosi manzili", max_length=255, blank=True)
    telefon = models.CharField("Telefon", max_length=32, blank=True)

    class Meta:
        verbose_name = "Mahalla"
        verbose_name_plural = "Mahallalar"
        ordering = ["tuman", "nomi"]
        unique_together = [("nomi", "tuman")]

    def __str__(self):
        return f"{self.nomi} MFY ({self.tuman})"


class KpiBaho(models.Model):
    """Mahalla raisining yettilik a'zosiga oylik bahosi (KPIning 20 foizi)."""

    xodim = models.ForeignKey("accounts.User", verbose_name="A'zo", on_delete=models.PROTECT, related_name="kpi_baholar")
    oy = models.DateField("Oy (1-sana)")
    ball = models.PositiveSmallIntegerField("Rais bahosi, 0–20")
    izoh = models.CharField("Izoh", max_length=300, blank=True)
    baholovchi = models.ForeignKey("accounts.User", verbose_name="Baholagan", on_delete=models.SET_NULL, null=True, related_name="bergan_baholar")
    vaqt = models.DateTimeField("Baholangan", auto_now=True)

    class Meta:
        verbose_name = "KPI bahosi"
        verbose_name_plural = "KPI baholari (rais)"
        unique_together = [("xodim", "oy")]
        ordering = ["-oy"]

    def __str__(self):
        return f"{self.xodim} — {self.oy:%m.%Y}: {self.ball}"


class Kocha(models.Model):
    """Mahalladagi ko'cha (yoki ko'p qavatli uylar guruhi) — infratuzilma pasporti birligi."""

    mahalla = models.ForeignKey(Mahalla, verbose_name="Mahalla", on_delete=models.CASCADE, related_name="kochalar")
    nomi = models.CharField("Ko'cha nomi", max_length=120)
    xonadon = models.PositiveIntegerField("Xonadonlar soni", default=0)
    aholi = models.PositiveIntegerField("Aholi soni (taxminan)", default=0)
    lat = models.FloatField("Kenglik", null=True, blank=True)
    lon = models.FloatField("Uzunlik", null=True, blank=True)

    class Meta:
        verbose_name = "Ko'cha"
        verbose_name_plural = "Ko'chalar"
        ordering = ["mahalla", "nomi"]
        unique_together = [("mahalla", "nomi")]

    def __str__(self):
        return self.nomi


class InfraHolat(models.Model):
    """Ko'chadagi bitta xizmat holati. Qamrov xonadonlar soni bo'yicha o'lchanadi
    (aholi soni bo'yicha foiz haqiqiy ehtiyojni yashiradi)."""

    class Xizmat(models.TextChoices):
        SUV = "suv", "Ichimlik suvi"
        KANAL = "kanal", "Kanalizatsiya"
        GAZ = "gaz", "Tabiiy gaz"
        ELEKTR = "elektr", "Elektr ta'minoti"
        YORITISH = "yoritish", "Ko'cha yoritishi"
        YOL = "yol", "Yo'l qoplamasi"
        CHIQINDI = "chiqindi", "Chiqindi olib ketish"

    class Baho(models.TextChoices):
        YAXSHI = "yaxshi", "Yaxshi"
        QONIQARLI = "qoniqarli", "Qoniqarli"
        YOMON = "yomon", "Yomon"
        YOQ = "yoq", "Mavjud emas"

    kocha = models.ForeignKey(Kocha, verbose_name="Ko'cha", on_delete=models.CASCADE, related_name="holatlar")
    xizmat = models.CharField("Xizmat", max_length=10, choices=Xizmat.choices)
    qamrov = models.PositiveIntegerField("Ta'minlangan xonadonlar", default=0)
    baho = models.CharField("Holati", max_length=10, choices=Baho.choices, default=Baho.QONIQARLI)
    izoh = models.CharField("Izoh", max_length=255, blank=True)
    yangilagan = models.ForeignKey("accounts.User", verbose_name="Yangilagan", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    yangilangan = models.DateTimeField("Yangilangan", auto_now=True)

    class Meta:
        verbose_name = "Infratuzilma holati"
        verbose_name_plural = "Infratuzilma pasporti"
        unique_together = [("kocha", "xizmat")]
        ordering = ["kocha", "xizmat"]

    def __str__(self):
        return f"{self.kocha} — {self.get_xizmat_display()}"

    @property
    def foiz(self):
        x = self.kocha.xonadon
        return round(100 * min(self.qamrov, x) / x) if x else None


class RejaliVazifa(models.Model):
    """Rejali vazifalar holati (ishchi jarayoni yozadi, admin bosh sahifasi ko'rsatadi).
    `ishchi` nomli yozuv bir vaqtda faqat bitta ishchi jarayoni ishlashi uchun ijara (lease) sifatida ham ishlatiladi."""

    nomi = models.CharField("Vazifa", max_length=40, unique=True)
    oxirgi_boshlanish = models.DateTimeField("Oxirgi boshlanish", null=True, blank=True)
    oxirgi_muvaffaqiyat = models.DateTimeField("Oxirgi muvaffaqiyat", null=True, blank=True)
    oxirgi_xato = models.DateTimeField("Oxirgi xato", null=True, blank=True)
    xato_matni = models.TextField("Xato matni", blank=True)
    natija = models.CharField("Natija", max_length=200, blank=True)
    egasi = models.CharField("Ijara egasi", max_length=64, blank=True)
    ijara_muddati = models.DateTimeField("Ijara muddati", null=True, blank=True)

    class Meta:
        verbose_name = "Rejali vazifa"
        verbose_name_plural = "Rejali vazifalar"
        ordering = ["nomi"]

    def __str__(self):
        return self.nomi


class IshKalendari(models.Model):
    """Rasmiy dam olish kunlari va ish kuni qilingan shanbalar (har yili Prezident qarori bilan belgilanadi).
    Besh kunlik ish haftasi bo'yicha kiritiladi."""

    class Tur(models.TextChoices):
        DAM = "dam", "Dam olish kuni (bayram yoki ko'chirilgan)"
        ISH = "ish", "Ish kuni (ko'chirilgan shanba/yakshanba)"

    sana = models.DateField("Sana", unique=True)
    tur = models.CharField("Turi", max_length=3, choices=Tur.choices, default=Tur.DAM)
    izoh = models.CharField("Izoh", max_length=150, blank=True, help_text="Masalan: Navro'z (21-martdan ko'chirilgan), qaror raqami")

    class Meta:
        verbose_name = "Ish kalendari kuni"
        verbose_name_plural = "Ish kalendari (bayramlar)"
        ordering = ["sana"]

    def __str__(self):
        return f"{self.sana:%d.%m.%Y} — {self.get_tur_display()}"


class KorishJurnali(models.Model):
    """Kim qaysi fuqaro ma'lumotini qachon ko'rgani/yuklab olgani (o'zgartirib bo'lmaydi).
    «Shaxsga doir ma'lumotlar to'g'risida»gi Qonun 12-modda: xodim ma'lumotdan faqat xizmat vazifasi doirasida
    foydalanadi — shu jurnal unga rioya qilinayotganini ko'rsatadi."""

    class Amal(models.TextChoices):
        KORISH = "korish", "Ko'rdi"
        YUKLAB = "yuklab", "Yuklab oldi"
        EKSPORT = "eksport", "Eksport qildi"
        TAHRIR = "tahrir", "Tahrirladi"

    vaqt = models.DateTimeField("Vaqt", auto_now_add=True, db_index=True)
    user = models.ForeignKey("accounts.User", verbose_name="Kim", on_delete=models.SET_NULL, null=True, related_name="+")
    kim_nomi = models.CharField("Kim (nusxa)", max_length=150, blank=True)
    lavozim = models.CharField("Lavozim", max_length=60, blank=True)
    amal = models.CharField("Amal", max_length=8, choices=Amal.choices)
    obyekt_turi = models.CharField("Obyekt", max_length=40, blank=True)
    obyekt_id = models.CharField("Obyekt ID", max_length=40, blank=True)
    obyekt_nomi = models.CharField("Obyekt nomi", max_length=150, blank=True)
    fuqaro = models.ForeignKey("accounts.User", verbose_name="Qaysi fuqaro", on_delete=models.SET_NULL, null=True,
                               blank=True, related_name="korish_jurnali")
    ip = models.GenericIPAddressField("IP", null=True, blank=True)

    class Meta:
        verbose_name = "Ko'rish jurnali yozuvi"
        verbose_name_plural = "Ko'rish jurnali"
        ordering = ["-vaqt"]
        indexes = [models.Index(fields=["fuqaro", "-vaqt"]), models.Index(fields=["user", "-vaqt"])]

    def __str__(self):
        return f"{self.vaqt:%d.%m.%Y %H:%M} {self.kim_nomi} {self.get_amal_display()} {self.obyekt_nomi}"
