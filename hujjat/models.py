import os
import uuid

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone


def fayl_yoli(instance, filename):
    """Fayl nomi tasodifiy: asl nom bazada saqlanadi, diskda taxmin qilib bo'lmaydi."""
    ext = os.path.splitext(filename)[1].lower()
    return f"hujjatlar/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{ext}"


class Hujjat(models.Model):
    class Tur(models.TextChoices):
        ID = "id", "Shaxsni tasdiqlovchi hujjat"
        DAFTAR = "daftar", "Daftarga kiritilganlik ma'lumotnomasi"
        OILA = "oila", "Oila tarkibi ma'lumotnomasi"
        DAROMAD = "daromad", "Daromad to'g'risida ma'lumotnoma"
        TIBBIY = "tibbiy", "Tibbiy hujjat / nogironlik"
        BIZNES = "biznes", "Biznes reja"
        DALOLATNOMA = "dalolatnoma", "Dalolatnoma (uy-joy, sharoit)"
        BAYONNOMA = "bayonnoma", "Yettilik majlisi bayonnomasi"
        ROYXAT = "royxat", "Ro'yxat / reyestr (Temir daftar va boshq.)"
        BUYRUQ = "buyruq", "Qaror, buyruq, xat"
        RASM = "rasm", "Rasm"
        BOSHQA = "boshqa", "Boshqa"

    FUQARO_TURLARI = ["id", "daftar", "oila", "daromad", "tibbiy", "biznes", "dalolatnoma", "rasm", "boshqa"]

    nomi = models.CharField("Hujjat nomi", max_length=200)
    tur = models.CharField("Turi", max_length=12, choices=Tur.choices, default=Tur.BOSHQA)
    fayl = models.FileField(
        "Fayl", upload_to=fayl_yoli,
        validators=[FileExtensionValidator(allowed_extensions=settings.HUJJAT_KENGAYTMALAR)],
    )
    asl_nomi = models.CharField("Asl fayl nomi", max_length=255, blank=True)
    hajm = models.PositiveIntegerField("Hajmi, bayt", default=0)
    izoh = models.CharField("Izoh", max_length=500, blank=True)
    ichki = models.BooleanField("Faqat xodimlar uchun", default=False, help_text="Belgilansa, fuqaro bu hujjatni ko'rmaydi")

    yuklagan = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Yuklagan", on_delete=models.SET_NULL, null=True, related_name="yuklagan_hujjatlar")
    mahalla = models.ForeignKey("core.Mahalla", verbose_name="Mahalla", on_delete=models.PROTECT, related_name="hujjatlar")
    fuqaro = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Fuqaro", on_delete=models.PROTECT, null=True, blank=True, related_name="hujjatlar")
    murojaat = models.ForeignKey("murojaat.Murojaat", verbose_name="Murojaat", on_delete=models.CASCADE, null=True, blank=True, related_name="hujjatlar")
    ariza = models.ForeignKey("kredit.KreditAriza", verbose_name="Kredit arizasi", on_delete=models.CASCADE, null=True, blank=True, related_name="hujjatlar")
    yaratilgan = models.DateTimeField("Yuklangan", default=timezone.now)

    class Meta:
        verbose_name = "Hujjat"
        verbose_name_plural = "Hujjatlar reyestri"
        ordering = ["-yaratilgan"]

    def __str__(self):
        return self.nomi

    def get_absolute_url(self):
        return reverse("hujjat:yuklab", args=[self.pk])

    @property
    def raqam(self):
        return f"H-{self.pk:05d}"

    @property
    def ext(self):
        return os.path.splitext(self.asl_nomi or self.fayl.name)[1].lower().lstrip(".")

    @property
    def hajm_matn(self):
        if self.hajm >= 1024 * 1024:
            return f"{self.hajm / 1024 / 1024:.1f} MB"
        return f"{max(1, round(self.hajm / 1024))} KB"

    @property
    def bogliq(self):
        if self.murojaat_id:
            return f"Murojaat {self.murojaat.raqam}"
        if self.ariza_id:
            return f"Kredit arizasi {self.ariza.raqam}"
        if self.fuqaro_id:
            return "Fuqaro kartochkasi"
        return "Mahalla hujjati"

    def korish_mumkin(self, user):
        if not user.is_authenticated:
            return False
        if user.is_admin:
            return True
        if user.is_xodim:
            if self.murojaat_id and not self.murojaat.korish_mumkin(user):
                return False
            return user.mahalla_id == self.mahalla_id
        if self.yuklagan_id == user.id:
            return True
        if self.ichki:
            return False
        return (
            self.fuqaro_id == user.id
            or (self.murojaat_id and self.murojaat.muallif_id == user.id)
            or (self.ariza_id and self.ariza.fuqaro_id == user.id)
        )

    def ochirish_mumkin(self, user):
        if user.is_admin or self.yuklagan_id == user.id:
            return True
        return user.is_xodim and user.mahalla_id == self.mahalla_id

    def delete(self, *args, **kwargs):
        storage, name = self.fayl.storage, self.fayl.name
        super().delete(*args, **kwargs)
        if name:
            storage.delete(name)
