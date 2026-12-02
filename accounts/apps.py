from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Aholi va daftarlar"

    def ready(self):
        from . import seans  # noqa: F401 — kirish/chiqish signallari
