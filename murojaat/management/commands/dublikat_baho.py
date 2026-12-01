"""Dublikat algoritmi aniqligini xodim qarorlari asosida o'lchash: python manage.py dublikat_baho [--csv fayl.csv]

Belgilangan ma'lumot: DublikatNomzod jadvalidagi qarorlar —
  * «birlashtirildi» — haqiqiy dublikat (algoritm topgan yoki xodim o'zi birlashtirgan);
  * «dublikat emas» — algoritm adashgan (yoki xato birlashtirilib, keyin ajratilgan).
Har bir qaror qilingan juftlik uchun o'xshashlik JORIY algoritm bilan qayta hisoblanadi va turli chegaralarda
aniqlik (precision), to'liqlik (recall) va F1 chiqariladi.

Diqqat (ilmiy ish uchun): to'liqlik faqat xodim ko'rgan juftliklar ichida o'lchanadi — algoritm umuman taklif
qilmagan va xodim ham sezmagan dublikatlar hisobga kirmaydi. Ishonchli o'lchov uchun juftliklarning bir qismini
ikkinchi kishi mustaqil belgilab, kelishuvni (Cohen kappa) hisoblang; chegarani ma'lumotning 70% ida tanlab,
natijani qolgan 30% ida e'lon qiling (--ajrat).
"""
import csv
import random

from django.core.management.base import BaseCommand

from core import dublikat as dub
from murojaat.models import DublikatNomzod


def _olchov(juftlar, chegara):
    tp = sum(1 for b, h in juftlar if b >= chegara and h)
    fp = sum(1 for b, h in juftlar if b >= chegara and not h)
    fn = sum(1 for b, h in juftlar if b < chegara and h)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f, tp, fp, fn


class Command(BaseCommand):
    help = "Dublikat algoritmini xodim qarorlari bo'yicha baholaydi (aniqlik, to'liqlik, F1, eng yaxshi chegara)"

    def add_arguments(self, parser):
        parser.add_argument("--csv", help="Qaror qilingan juftliklarni CSV ga yozish (tadqiqot uchun)")
        parser.add_argument("--ajrat", action="store_true", help="70/30: chegarani 70% da tanlab, 30% da tekshirish")

    def handle(self, *args, **o):
        qarorlar = list(DublikatNomzod.objects.filter(holat__in=["birlashdi", "rad"]).select_related("a", "b"))
        if not qarorlar:
            self.stdout.write("Hali xodim qarorlari yo'q. Dublikatlar sahifasida «Birlashtirish» yoki «Dublikat emas» bosilgach qayta ishga tushiring.")
            return
        juftlar = []
        for q in qarorlar:
            ball, izoh = dub.oxshashlik(q.a, q.b, lambda x: x.matn_toliq)
            juftlar.append((ball, q.holat == "birlashdi", q, izoh))
        self.stdout.write(f"Qarorlar: {len(juftlar)} (birlashtirildi: {sum(1 for j in juftlar if j[1])}, "
                          f"dublikat emas: {sum(1 for j in juftlar if not j[1])})\n")
        chegaralar = [round(0.30 + 0.05 * i, 2) for i in range(10)]
        oqit, sinov = juftlar, juftlar
        if o["ajrat"]:
            random.Random(42).shuffle(juftlar)
            k = int(len(juftlar) * 0.7)
            oqit, sinov = juftlar[:k], juftlar[k:]
            self.stdout.write(f"Ajratildi: tanlash {len(oqit)}, tekshirish {len(sinov)}\n")
        jadval = [(c, *_olchov([(b, h) for b, h, _, _ in oqit], c)) for c in chegaralar]
        self.stdout.write("chegara  aniqlik  to'liqlik  F1     TP  FP  FN")
        for c, p, r, f, tp, fp, fn in jadval:
            belgi = " ← joriy" if abs(c - dub.CHEGARA) < 1e-9 else ""
            self.stdout.write(f"  {c:.2f}    {p:.2f}     {r:.2f}      {f:.2f}  {tp:3} {fp:3} {fn:3}{belgi}")
        eng = max(jadval, key=lambda t: (t[3], t[1]))
        self.stdout.write(self.style.SUCCESS(f"\nEng yaxshi chegara: {eng[0]:.2f} (F1 {eng[3]:.2f}). Joriy: {dub.CHEGARA:.2f}"))
        if o["ajrat"]:
            p, r, f, *_ = _olchov([(b, h) for b, h, _, _ in sinov], eng[0])
            self.stdout.write(self.style.SUCCESS(f"Tekshirish to'plamida ({eng[0]:.2f}): aniqlik {p:.2f}, to'liqlik {r:.2f}, F1 {f:.2f}"))
        if o["csv"]:
            with open(o["csv"], "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh, delimiter=";")
                w.writerow(["a", "b", "masala_a", "masala_b", "ball", "izoh", "qaror", "qaror_bergan", "qaror_vaqt"])
                for b, h, q, izoh in juftlar:
                    w.writerow([q.a.raqam, q.b.raqam, q.a.kategoriya, q.b.kategoriya, f"{b:.3f}", izoh,
                                "dublikat" if h else "dublikat emas", q.qaror_bergan_id or "", q.qaror_vaqt or ""])
            self.stdout.write(f"CSV: {o['csv']}")
