from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


def oylik_tolov(summa, yillik_foiz, muddat_oy, imtiyozli_oy=0):
    """Annuitet to'lovi. Imtiyozli davrda faqat foiz to'lanadi.

    Qaytaradi: (imtiyozli davrdagi oylik to'lov, asosiy davrdagi oylik to'lov, jami to'lov).
    """
    summa = float(summa)
    r = float(yillik_foiz) / 100 / 12
    imtiyozli_oy = min(int(imtiyozli_oy or 0), max(int(muddat_oy) - 1, 0))
    n = int(muddat_oy) - imtiyozli_oy
    foiz_tolov = summa * r
    if r == 0:
        asosiy = summa / n
    else:
        asosiy = summa * r / (1 - (1 + r) ** -n)
    jami = foiz_tolov * imtiyozli_oy + asosiy * n
    return round(foiz_tolov), round(asosiy), round(jami)


class KreditDastur(models.Model):
    class Maqsad(models.TextChoices):
        TADBIRKORLIK = "tadbirkorlik", "Tadbirkorlikni boshlash"
        KASANACHILIK = "kasanachilik", "Kasanachilik va hunarmandchilik"
        QISHLOQ = "qishloq", "Qishloq xo'jaligi va issiqxona"
        CHORVA = "chorva", "Chorvachilik va parrandachilik"
        TALIM = "talim", "Ta'lim va kasb o'rganish"
        UYJOY = "uyjoy", "Uy-joy sharoitini yaxshilash"

    nomi = models.CharField("Dastur nomi", max_length=160)
    bank = models.CharField("Bank yoki jamg'arma", max_length=120)
    maqsad = models.CharField("Maqsad", max_length=14, choices=Maqsad.choices)
    tavsif = models.TextField("Tavsif")
    min_summa = models.DecimalField("Eng kam summa, so'm", max_digits=14, decimal_places=0, default=Decimal("1000000"))
    max_summa = models.DecimalField("Eng ko'p summa, so'm", max_digits=14, decimal_places=0)
    foiz = models.DecimalField("Yillik foiz, %", max_digits=5, decimal_places=2)
    muddat_oy = models.PositiveSmallIntegerField("Eng uzoq muddat, oy")
    imtiyozli_oy = models.PositiveSmallIntegerField("Imtiyozli davr, oy", default=0)
    taminot = models.CharField("Ta'minot (garov)", max_length=255, blank=True)
    hujjatlar = models.TextField("Kerakli hujjatlar", blank=True, help_text="Har bir hujjat yangi qatordan")
    # Kimlar uchun
    uchun_temir_daftar = models.BooleanField("«Temir daftar»dagilar uchun", default=False)
    uchun_yoshlar_daftari = models.BooleanField("«Yoshlar daftari»dagilar uchun", default=False)
    uchun_ayollar_daftari = models.BooleanField("«Ayollar daftari»dagilar uchun", default=False)
    uchun_kam_taminlangan = models.BooleanField("Kam ta'minlangan oilalar uchun", default=False)
    hammaga = models.BooleanField("Barcha fuqarolar uchun", default=False)
    yettilik_tavsiyasi = models.BooleanField("Mahalla yettiligi tavsiyasi talab qilinadi", default=True)
    manba_url = models.URLField("Rasmiy manba", blank=True)
    faol = models.BooleanField("Faol", default=True)
    yangilangan = models.DateField("Shartlar yangilangan sana", default=timezone.localdate)

    class Meta:
        verbose_name = "Kredit dasturi"
        verbose_name_plural = "Kredit dasturlari"
        ordering = ["foiz", "-max_summa"]

    def __str__(self):
        return f"{self.nomi} ({self.bank})"

    def get_absolute_url(self):
        return reverse("kredit:dastur", args=[self.pk])

    @property
    def toifalar(self):
        out = []
        if self.hammaga:
            return ["Barcha fuqarolar"]
        if self.uchun_temir_daftar:
            out.append("Temir daftar")
        if self.uchun_yoshlar_daftari:
            out.append("Yoshlar daftari")
        if self.uchun_ayollar_daftari:
            out.append("Ayollar daftari")
        if self.uchun_kam_taminlangan:
            out.append("Kam ta'minlangan")
        return out

    @property
    def hujjatlar_royxati(self):
        return [h.strip() for h in self.hujjatlar.splitlines() if h.strip()]

    def mosligi(self, user):
        """(mos_keladimi: bool, izoh: str) — fuqaroning dasturga mosligi."""
        if not user.is_authenticated:
            return False, "Mosligini bilish uchun tizimga kiring."
        if self.hammaga:
            return True, "Barcha fuqarolar uchun ochiq."
        mos = (
            (self.uchun_temir_daftar and user.temir_daftar)
            or (self.uchun_yoshlar_daftari and user.yoshlar_daftari)
            or (self.uchun_ayollar_daftari and user.ayollar_daftari)
            or (self.uchun_kam_taminlangan and user.kam_taminlangan)
        )
        if not mos:
            return False, "Bu dastur faqat ko'rsatilgan daftarlarda turgan fuqarolar uchun. Daftarga kiritish masalasini mahalla yettiligi ko'radi."
        return True, "Siz bu dastur toifasiga kirasiz (mahalla yettiligi qarori bo'yicha)."

    def tolov(self, summa=None, oy=None):
        summa = summa or self.max_summa
        oy = oy or self.muddat_oy
        return oylik_tolov(summa, self.foiz, oy, self.imtiyozli_oy)


class KreditAriza(models.Model):
    class Holat(models.TextChoices):
        YUBORILDI = "yuborildi", "Yuborildi"
        MAHALLADA = "mahallada", "Mahallada ko'rilmoqda"
        TAVSIYA = "tavsiya", "Yettilik tavsiya etdi"
        BANKDA = "bankda", "Bankka yuborildi"
        BERILDI = "berildi", "Kredit ajratildi"
        RAD = "rad", "Rad etildi"

    fuqaro = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Arizachi", on_delete=models.PROTECT, related_name="kredit_arizalari")
    dastur = models.ForeignKey(KreditDastur, verbose_name="Dastur", on_delete=models.PROTECT, related_name="arizalar")
    summa = models.DecimalField("So'ralgan summa, so'm", max_digits=14, decimal_places=0)
    muddat_oy = models.PositiveSmallIntegerField("Muddat, oy")
    loyiha = models.TextField("Loyiha (biznes g'oya) tavsifi", help_text="Nima qilmoqchisiz, kredit nimaga sarflanadi, qanday daromad kutyapsiz")
    ish_orni = models.PositiveSmallIntegerField("Yaratiladigan ish o'rinlari", default=1)
    holat = models.CharField("Holat", max_length=10, choices=Holat.choices, default=Holat.YUBORILDI)
    yettilik_xulosasi = models.TextField("Mahalla yettiligi xulosasi", blank=True)
    korib_chiqdi = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Ko'rib chiqqan xodim", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="korilgan_arizalar",
    )
    yaratilgan = models.DateTimeField("Yuborilgan", default=timezone.now)
    yangilangan = models.DateTimeField("Yangilangan", auto_now=True)

    class Meta:
        verbose_name = "Kredit arizasi"
        verbose_name_plural = "Kredit arizalari"
        ordering = ["-yaratilgan"]

    def __str__(self):
        return f"{self.raqam} — {self.fuqaro}"

    @property
    def raqam(self):
        return f"KA-{self.pk:05d}" if self.pk else "KA-yangi"

    def get_absolute_url(self):
        return reverse("kredit:ariza", args=[self.pk])

    def clean(self):
        d = self.dastur if self.dastur_id else None
        if not d:
            return
        if self.summa is not None and not (d.min_summa <= self.summa <= d.max_summa):
            raise ValidationError({"summa": f"Summa {d.min_summa:,.0f} — {d.max_summa:,.0f} so'm oralig'ida bo'lishi kerak.".replace(",", " ")})
        if self.muddat_oy and self.muddat_oy > d.muddat_oy:
            raise ValidationError({"muddat_oy": f"Muddat {d.muddat_oy} oydan oshmasligi kerak."})
        if self.muddat_oy and self.muddat_oy <= d.imtiyozli_oy:
            raise ValidationError({"muddat_oy": f"Muddat imtiyozli davrdan ({d.imtiyozli_oy} oy) uzun bo'lishi kerak."})

    @property
    def tolov(self):
        return oylik_tolov(self.summa, self.dastur.foiz, self.muddat_oy, self.dastur.imtiyozli_oy)


class ArizaHarakat(models.Model):
    ariza = models.ForeignKey(KreditAriza, on_delete=models.CASCADE, related_name="harakatlar")
    muallif = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    yangi_holat = models.CharField(max_length=10, blank=True)
    matn = models.TextField(blank=True)
    vaqt = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["vaqt"]

    @property
    def yangi_holat_nomi(self):
        return KreditAriza.Holat(self.yangi_holat).label if self.yangi_holat else ""
