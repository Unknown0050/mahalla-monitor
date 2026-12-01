from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Mahalla va infratuzilma"

    def ready(self):
        from django.db.models.signals import post_delete, post_save

        from . import yettilik
        from .models import IshKalendari

        post_save.connect(yettilik.kalendar_keshini_tozala, sender=IshKalendari, dispatch_uid="kalendar_saqlandi")
        post_delete.connect(yettilik.kalendar_keshini_tozala, sender=IshKalendari, dispatch_uid="kalendar_ochirildi")
