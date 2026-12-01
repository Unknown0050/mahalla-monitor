import os
import uuid


from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core import dublikat as dub
from core import prioritet as pr
from core import yettilik as yt



def rasm_yoli(instance, filename):
    """Rasm nomi tasodifiy: maxfiy murojaat rasmlarining manzilini taxmin qilib bo'lmasin."""
    ext = os.path.splitext(filename)[1].lower()
    return f"murojaat/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{ext}"

class Murojaat(models.Model):
    class Kategoriya:
        """Masalalar ro'yxati core/yettilik.py faylida (yagona manba)."""
        choices = yt.KATEGORIYA_CHOICES

    INFRA = yt.INFRA

    class Holat(models.TextChoices):
        YANGI = "yangi", "Yangi"
        KORIB = "korib", "Ko'rib chiqilmoqda"
        BAJAR = "bajar", "Bajarilmoqda"
        HAL = "hal", "Hal qilindi"
        RAD = "rad", "Rad etildi"

    class Daraja(models.TextChoices):
        FAVQULODDA = "favqulodda", "Favqulodda"
        YUQORI = "yuqori", "Yuqori"
        ORTA = "orta", "O'rta"
        PAST = "past", "Past"

    class Ustuvorlik(models.IntegerChoices):
        PAST = 1, "Past"
        ORTA = 2, "O'rta"
        YUQORI = 3, "Yuqori"
        SHOSHILINCH = 4, "Shoshilinch"

    class Baho(models.TextChoices):
        HAL = "hal", "Hal bo'lganini tasdiqladi"
        HAL_EMAS = "hal_emas", "Hal bo'lmaganini bildirdi"

    class Eskalatsiya(models.IntegerChoices):
        YOQ = 0, "Yo'q"
        RAIS = 1, "Mahalla raisi nazoratida"
        HOKIMLIK = 2, "Hokimlik nazoratida"

    muallif = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Murojaatchi", on_delete=models.PROTECT, related_name="murojaatlar")
    mahalla = models.ForeignKey("core.Mahalla", verbose_name="Mahalla", on_delete=models.PROTECT, related_name="murojaatlar")
    turi = models.CharField("Murojaat turi", max_length=8, choices=yt.MUROJAAT_TURLARI, default="ariza")
    kategoriya = models.CharField("Masala", max_length=16, choices=yt.KATEGORIYA_CHOICES)
    sarlavha = models.CharField("Muammo qisqacha", max_length=150)
    matn = models.TextField("Batafsil tavsif")
    manzil = models.CharField("Manzil yoki mo'ljal", max_length=255, blank=True)
    ustuvorlik = models.PositiveSmallIntegerField("Ustuvorlik", choices=Ustuvorlik.choices, default=Ustuvorlik.ORTA)
    holat = models.CharField("Holat", max_length=8, choices=Holat.choices, default=Holat.YANGI)
    masul = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Mas'ul xodim", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="biriktirilgan_murojaatlar",
    )
    yonaltirilgan = models.CharField("Yo'naltirilgan a'zo", max_length=12, blank=True, help_text="Masalaga qarab avtomatik aniqlanadi")
    yonaltirish_sababi = models.CharField("Yo'naltirish sababi", max_length=255, blank=True)
    birgalikda = models.BooleanField("Yettilikning birgalikdagi qarori talab qilinadi", default=False)
    maxfiy = models.BooleanField("Maxfiy (faqat rais va profilaktika inspektori ko'radi)", default=False)
    yuqori_organ = models.CharField("Yuqori organga yuborilgan", max_length=12, choices=yt.YUQORI_ORGANLAR, blank=True)
    yuqori_vaqt = models.DateTimeField("Yuqoriga yuborilgan vaqt", null=True, blank=True)
    tashqi_raqam = models.CharField("Tashqi tashkilotdagi raqam", max_length=40, blank=True,
                                    help_text="Masalan, «Xalq nazorati» yoki Virtual qabulxonadagi murojaat raqami")
    kocha = models.ForeignKey("core.Kocha", verbose_name="Ko'cha", on_delete=models.SET_NULL, null=True, blank=True, related_name="murojaatlar")
    # qonuniy nazorat muddati va eskalatsiya
    nazorat_muddati = models.DateField("Nazorat muddati", null=True, blank=True)
    uzaytirilgan = models.BooleanField("Muddat uzaytirilgan", default=False)
    uzaytirish_sababi = models.CharField("Uzaytirish sababi", max_length=255, blank=True)
    ogohlantirildi = models.BooleanField("Muddat yaqinligi eslatilgan", default=False)
    eskalatsiya = models.PositiveSmallIntegerField("Nazorat darajasi", choices=Eskalatsiya.choices, default=0)
    eskalatsiya_vaqt = models.DateTimeField("Nazoratga olingan vaqt", null=True, blank=True)
    # fuqaro bahosi
    fuqaro_baho = models.CharField("Fuqaro bahosi", max_length=8, choices=Baho.choices, blank=True)
    fuqaro_baho_vaqt = models.DateTimeField("Baho vaqti", null=True, blank=True)
    qayta_ochilgan = models.PositiveSmallIntegerField("Qayta ochilgan", default=0)
    lat = models.FloatField("Kenglik", null=True, blank=True)
    lon = models.FloatField("Uzunlik", null=True, blank=True)
    joy_rasmdan = models.BooleanField("Joylashuv rasmdan olingan (taxminiy)", default=False)
    kichik_masala = models.CharField("Aniqroq muammo", max_length=40, blank=True, choices=yt.KICHIK_MASALA_CHOICES)
    xavfli = models.BooleanField("Hayot yoki sog'liq uchun xavfli", default=False,
                                 help_text="Gaz hidi, uzilgan sim, ochiq lyuk va h.k. Xavfli murojaat oddiy murojaatga birlashtirilmaydi.")
    tasir_oila = models.PositiveIntegerField("Taxminan nechta oilaga ta'sir qiladi", default=1)
    asosiy = models.ForeignKey(
        "self", verbose_name="Asosiy murojaat (dublikat bo'lsa)", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="dublikatlar",
    )
    birlashtirilgan_vaqt = models.DateTimeField("Birlashtirilgan vaqt", null=True, blank=True)
    ustuvorlik_bali = models.PositiveSmallIntegerField("Ustuvorlik bali (0–100)", default=0)
    ustuvorlik_daraja = models.CharField("Ustuvorlik darajasi", max_length=10, choices=Daraja.choices, default=Daraja.PAST)
    rasm = models.ImageField("Rasm", upload_to=rasm_yoli, blank=True)
    qollab = models.ManyToManyField(settings.AUTH_USER_MODEL, verbose_name="Qo'llab-quvvatlaganlar", blank=True, related_name="qollagan_murojaatlar")
    yaratilgan = models.DateTimeField("Yuborilgan", default=timezone.now)
    yangilangan = models.DateTimeField("Yangilangan", auto_now=True)
    hal_qilingan = models.DateTimeField("Hal qilingan", null=True, blank=True)

    class Meta:
        verbose_name = "Murojaat"
        verbose_name_plural = "Murojaatlar"
        ordering = ["-yaratilgan"]
        indexes = [models.Index(fields=["mahalla", "holat"]), models.Index(fields=["kategoriya"]), models.Index(fields=["yonaltirilgan"]),
                   models.Index(fields=["ustuvorlik_bali"])]

    def __str__(self):
        return f"{self.raqam} — {self.sarlavha}"

    @property
    def raqam(self):
        return f"MM-{self.pk:05d}" if self.pk else "MM-yangi"

    @property
    def yonalish(self):
        return yt.ROLLAR[yt.MASALALAR.get(self.kategoriya, ("", "rais"))[1]]["nomi"]

    @property
    def yonaltirilgan_nomi(self):
        return yt.ROLLAR.get(self.yonaltirilgan, {}).get("nomi", "")

    def save(self, *args, **kwargs):
        if self.nazorat_muddati is None:
            boshi = timezone.localtime(self.yaratilgan).date() if self.yaratilgan else timezone.localdate()
            self.nazorat_muddati = yt.qonuniy_muddat(boshi, self.turi)
        super().save(*args, **kwargs)

    @property
    def muddati_otgan(self):
        return self.ochiq and self.nazorat_muddati is not None and timezone.localdate() > self.nazorat_muddati

    @property
    def muddatida_emas(self):
        """KPI uchun: ochiq bo'lsa muddati o'tgan, yopilgan bo'lsa muddatdan keyin hal qilingan."""
        if self.nazorat_muddati is None:
            return False
        if self.ochiq:
            return self.muddati_otgan
        return bool(self.hal_qilingan) and timezone.localtime(self.hal_qilingan).date() > self.nazorat_muddati

    @property
    def kun_qoldi(self):
        return (self.nazorat_muddati - timezone.localdate()).days if self.nazorat_muddati else None

    @property
    def baho_kutilmoqda(self):
        """Hal qilingan, fuqaro hali baho bermagan va baho muddati tugamagan."""
        return (self.holat == self.Holat.HAL and not self.fuqaro_baho and self.hal_qilingan is not None
                and (timezone.now() - self.hal_qilingan).days <= yt.FUQARO_BAHO_KUN)

    @property
    def tashqi_yoriqnoma(self):
        return yt.TASHQI_YORIQNOMA.get(self.kategoriya, [])

    def jamoaviy_tasdiq(self):
        """Birlashtirilgan (jamoaviy) murojaat mualliflarining bahosi: {jami, hal, hal_emas, kutmoqda}."""
        guruh = [self] + list(self.dublikatlar.all())
        r = {"jami": len(guruh), "hal": 0, "hal_emas": 0, "kutmoqda": 0}
        for x in guruh:
            r[x.fuqaro_baho or "kutmoqda"] += 1
        return r

    def yonaltir(self, muallif=None):
        """Masalaga qarab mas'ulni, birgalikdagi qaror va maxfiylik belgilarini qo'yadi."""
        u, lav, sabab = yt.masul_tanla(self.kategoriya, muallif or self.muallif, self.mahalla)
        self.masul = u
        self.yonaltirilgan = lav
        self.yonaltirish_sababi = sabab[:255]
        self.birgalikda = self.kategoriya in yt.BIRGALIKDA
        self.maxfiy = self.kategoriya in yt.MAXFIY
        return u, lav, sabab

    @property
    def joy_bor(self):
        return self.lat is not None and self.lon is not None

    @property
    def xarita_url(self):
        return f"https://maps.google.com/?q={self.lat:.6f},{self.lon:.6f}" if self.joy_bor else ""

    @property
    def matn_toliq(self):
        """Dublikat qidirish uchun: sarlavha va tavsif (manzil alohida solishtiriladi — core/dublikat.py)."""
        return f"{self.sarlavha} {self.matn}"

    def ball_hisobla(self, dublikat_soni=None):
        """Ustuvorlik balini hisoblaydi (saqlamaydi). Qaytaradi: prioritet.hisobla() natijasi."""
        if dublikat_soni is None:
            dublikat_soni = self.dublikatlar.count() if self.pk else 0
        return pr.hisobla(
            self.kategoriya, self.matn_toliq, dublikat_soni=dublikat_soni,
            oilalar=(self.tasir_oila or 1) + dublikat_soni, kutish_kun=self.muddat_kun,
            ochiq=self.ochiq, shoshilinch=self.ustuvorlik == self.Ustuvorlik.SHOSHILINCH,
        )

    def ball_yangila(self, saqla=True):
        r = self.ball_hisobla()
        self.ustuvorlik_bali, self.ustuvorlik_daraja = r["ball"], r["daraja"]
        if saqla and self.pk:
            Murojaat.objects.filter(pk=self.pk).update(ustuvorlik_bali=r["ball"], ustuvorlik_daraja=r["daraja"])
        return r

    @property
    def ball_tafsilot(self):
        return self.ball_hisobla()

    def korish_mumkin(self, user):
        if not user.is_authenticated:
            return False
        if self.muallif_id == user.id or user.is_admin:
            return True
        if not (user.is_xodim and user.mahalla_id == self.mahalla_id):
            return False
        return not self.maxfiy or user.lavozim in yt.MAXFIY_KORADI or self.masul_id == user.id

    @property
    def ochiq(self):
        return self.holat not in (self.Holat.HAL, self.Holat.RAD)

    @property
    def muddat_kun(self):
        end = self.hal_qilingan or timezone.now()
        return (end - self.yaratilgan).days

    def get_absolute_url(self):
        return reverse("murojaat:detail", args=[self.pk])


class Harakat(models.Model):
    """Murojaat tarixi: holat o'zgarishi va izohlar."""

    murojaat = models.ForeignKey(Murojaat, on_delete=models.CASCADE, related_name="harakatlar")
    muallif = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    matn = models.TextField("Izoh", blank=True)
    eski_holat = models.CharField(max_length=8, blank=True)
    yangi_holat = models.CharField(max_length=8, blank=True)
    vaqt = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["vaqt"]
        verbose_name = "Harakat"
        verbose_name_plural = "Murojaat tarixi"

    @property
    def yangi_holat_nomi(self):
        return Murojaat.Holat(self.yangi_holat).label if self.yangi_holat else ""


class DublikatNomzod(models.Model):
    """Oldindan hisoblangan dublikat juftliklari va ular bo'yicha qaror.

    Yangi murojaat kelganda bir marta hisoblanadi (sahifa har ochilganda emas). Xodim qarori
    («birlashtirildi» / «dublikat emas») algoritm aniqligini o'lchash uchun belgilangan ma'lumotga aylanadi."""

    class Holat(models.TextChoices):
        TAKLIF = "taklif", "Taklif"
        BIRLASHDI = "birlashdi", "Birlashtirildi"
        RAD = "rad", "Dublikat emas"

    a = models.ForeignKey(Murojaat, verbose_name="Eski murojaat", on_delete=models.CASCADE, related_name="nomzod_a")
    b = models.ForeignKey(Murojaat, verbose_name="Yangi murojaat", on_delete=models.CASCADE, related_name="nomzod_b")
    ball = models.FloatField("O'xshashlik")
    izoh = models.CharField("Sabab", max_length=120, blank=True)
    qoshni = models.BooleanField("Boshqa mahallada", default=False)
    holat = models.CharField("Holat", max_length=10, choices=Holat.choices, default=Holat.TAKLIF, db_index=True)
    qaror_bergan = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Qaror bergan", on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="+")
    qaror_vaqt = models.DateTimeField("Qaror vaqti", null=True, blank=True)
    yaratilgan = models.DateTimeField("Topilgan", auto_now_add=True)
    algoritm = models.CharField("Algoritm versiyasi", max_length=10, default="2")

    class Meta:
        verbose_name = "Dublikat nomzodi"
        verbose_name_plural = "Dublikat nomzodlari"
        constraints = [models.UniqueConstraint(fields=["a", "b"], name="dublikat_juft_yagona")]
        ordering = ["-ball"]

    def __str__(self):
        return f"{self.a.raqam} ≈ {self.b.raqam} ({self.ball:.2f})"
