"""Ikki so'rov bir vaqtda muddat_nazorati() ni chaqirgan holatni deterministik taqlid qilish."""
from datetime import timedelta
from unittest import mock
from django.db.models.query import QuerySet
from django.test import TestCase
from django.utils import timezone
from accounts.models import User
from core.models import Mahalla
from murojaat import services
from murojaat.models import Harakat, Murojaat


class Poyga(TestCase):
    def test_parallel_chaqiruv_ikki_marta_yozmaydi(self):
        mh = Mahalla.objects.create(nomi="A", tuman="B")
        f = User.objects.create_user("f", password="x", rol="fuqaro", mahalla=mh)
        m = services.yarat(f, "yol", "Chuqur bor", "Ko'chada chuqur")[0]
        Murojaat.objects.filter(pk=m.pk).update(nazorat_muddati=timezone.localdate() - timedelta(days=1))
        asl_update = QuerySet.update
        holat = {"ichki": False}

        def update(self, **kw):
            # 1-so'rov qatorlarni o'qib bo'ldi, yozishdan oldin 2-so'rov to'liq ishlab o'tadi
            if not holat["ichki"] and "eskalatsiya" in kw:
                holat["ichki"] = True
                services.muddat_nazorati()
            return asl_update(self, **kw)

        with mock.patch.object(QuerySet, "update", update):
            services.muddat_nazorati()
        n = Harakat.objects.filter(murojaat=m, matn__contains="raisi nazoratiga").count()
        print(f"\n'rais nazoratiga olindi' yozuvlari: {n}")
        self.assertEqual(n, 1)
