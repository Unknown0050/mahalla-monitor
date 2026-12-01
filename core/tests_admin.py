"""Boshqaruv paneli (Unfold) sahifalari ochilishini tekshiradi."""
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import DaftarTavsiya, User
from core.models import Kocha, Mahalla
from murojaat.models import Murojaat


class AdminPanelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("namuna", verbosity=0)

    def setUp(self):
        self.client.force_login(User.objects.get(username="admin"))

    def test_barcha_sahifalar(self):
        r = self.client.get(reverse("admin:index"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Eng ustuvor ochiq murojaatlar")
        self.assertContains(r, "Mahallalar kesimi")
        royxatlar = [("murojaat", "murojaat"), ("accounts", "user"), ("accounts", "daftartavsiya"), ("core", "mahalla"),
                     ("core", "kocha"), ("core", "kpibaho"), ("kredit", "kreditdastur"), ("kredit", "kreditariza"),
                     ("hujjat", "hujjat"), ("telegram_bot", "telegramprofil"), ("auth", "group")]
        for app, model in royxatlar:
            self.assertEqual(self.client.get(reverse(f"admin:{app}_{model}_changelist")).status_code, 200, model)
        obyektlar = [("murojaat", "murojaat", Murojaat.objects.first()), ("accounts", "user", User.objects.get(username="fuqaro")),
                     ("accounts", "daftartavsiya", DaftarTavsiya.objects.first()), ("core", "kocha", Kocha.objects.first()),
                     ("core", "mahalla", Mahalla.objects.first())]
        for app, model, o in obyektlar:
            self.assertEqual(self.client.get(reverse(f"admin:{app}_{model}_change", args=[o.pk])).status_code, 200, model)

    def test_ozbekcha_va_csv(self):
        r = self.client.get(reverse("admin:murojaat_murojaat_changelist"))
        self.assertContains(r, "Filtrlar")
        ids = list(Murojaat.objects.values_list("pk", flat=True)[:3])
        r = self.client.post(reverse("admin:murojaat_murojaat_changelist"), {"action": "csv_eksport", "_selected_action": ids})
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Raqam;Turi;Masala", r.content.decode("utf-8-sig"))

    def test_fuqaro_kira_olmaydi(self):
        self.client.force_login(User.objects.get(username="fuqaro"))
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
