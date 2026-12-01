import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class TelegramProfil(models.Model):
    """Sayt hisobi bilan bog'langan Telegram chat."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, verbose_name="Foydalanuvchi", on_delete=models.CASCADE, related_name="telegram")
    chat_id = models.BigIntegerField("Chat ID", unique=True)
    username = models.CharField("Telegram username", max_length=64, blank=True)
    bildirishnoma = models.BooleanField("Bildirishnomalar yoqilgan", default=True)
    ulangan = models.DateTimeField("Ulangan", default=timezone.now)
    oxirgi_eslatma = models.DateField("Oxirgi kunlik eslatma", null=True, blank=True)
    bot_orqali = models.BooleanField("Botda ro'yxatdan o'tgan (saytga kirish huquqi yo'q)", default=False)

    class Meta:
        verbose_name = "Telegram profili"
        verbose_name_plural = "Telegram profillari"

    def __str__(self):
        return f"{self.user} ↔ {self.chat_id}"


class TgHolat(models.Model):
    """Chatdagi suhbat holati (murojaat yuborish bosqichlari va h.k.)."""

    chat_id = models.BigIntegerField(unique=True)
    holat = models.CharField(max_length=20, blank=True)
    data = models.JSONField(default=dict, blank=True)
    yangilangan = models.DateTimeField(auto_now=True)


class TgUlashKodi(models.Model):
    """Saytdagi «Telegram'ni ulash» tugmasi uchun bir martalik kod (30 daqiqa amal qiladi)."""

    MUDDAT = timedelta(minutes=30)

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kod = models.CharField(max_length=40, unique=True)
    yaratilgan = models.DateTimeField(default=timezone.now)
    ishlatilgan = models.BooleanField(default=False)

    @classmethod
    def yangi(cls, user):
        cls.objects.filter(user=user, ishlatilgan=False).delete()
        return cls.objects.create(user=user, kod=secrets.token_urlsafe(18))

    @property
    def amal_qiladi(self):
        return not self.ishlatilgan and timezone.now() - self.yaratilgan < self.MUDDAT


class ChiquvchiXabar(models.Model):
    """Yuborilishi kerak bo'lgan Telegram xabarlari navbati.

    Bildirishnomalar darhol emas, shu jadvalga yoziladi; `ishchi` jarayoni ularni Telegram cheklovlariga
    rioya qilib yuboradi (soniyasiga 25 ta, bir chatga soniyasiga 1 ta), xato bo'lsa qayta urinadi.
    Server qayta ishga tushsa ham xabar yo'qolmaydi."""

    class Holat(models.TextChoices):
        KUTMOQDA = "kutmoqda", "Navbatda"
        YUBORILDI = "yuborildi", "Yuborildi"
        XATO = "xato", "Yuborib bo'lmadi"
        BEKOR = "bekor", "Bekor qilindi (bot bloklangan)"

    chat_id = models.BigIntegerField("Chat ID", db_index=True)
    matn = models.TextField("Matn")
    tugmalar = models.JSONField("Tugmalar", null=True, blank=True)
    holat = models.CharField("Holat", max_length=10, choices=Holat.choices, default=Holat.KUTMOQDA)
    urinish = models.PositiveSmallIntegerField("Urinishlar", default=0)
    keyingi_urinish = models.DateTimeField("Keyingi urinish", default=timezone.now)
    xato = models.CharField("Oxirgi xato", max_length=300, blank=True)
    yaratilgan = models.DateTimeField("Yaratilgan", auto_now_add=True)
    yuborilgan = models.DateTimeField("Yuborilgan", null=True, blank=True)

    class Meta:
        verbose_name = "Chiquvchi xabar"
        verbose_name_plural = "Chiquvchi xabarlar navbati"
        ordering = ["id"]
        indexes = [models.Index(fields=["holat", "keyingi_urinish"])]

    def __str__(self):
        return f"{self.chat_id}: {self.matn[:40]}"
