"""Mahalla monitoringi: infratuzilma pasporti, murojaatlar xaritasi, hokim uchun kunlik hisobot,
maxfiylik siyosati va rozilik."""
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core import jurnal, rejali
from core.csvx import Yozuvchi

from accounts.models import DaftarTavsiya
from murojaat.models import Murojaat

from . import yettilik as yt
from .models import InfraHolat, Kocha, Mahalla
from .utils import mahalla_scope, murojaat_scope, xodim_required

XIZMATLAR = InfraHolat.Xizmat.choices
YOPIQ = ["hal", "rad"]


def _mahalla_tanla(request):
    """Xodim — o'z mahallasi; ma'mur — ?mahalla= bo'yicha (bo'lmasa birinchisi)."""
    u = request.user
    if u.is_admin:
        pk = request.GET.get("mahalla") or request.POST.get("mahalla")
        m = Mahalla.objects.filter(pk=pk).first() if pk and str(pk).isdigit() else None
        return m or Mahalla.objects.order_by("tuman", "nomi").first()
    return u.mahalla


def _tahrirlay_oladi(u, mahalla):
    return u.is_admin or (u.is_xodim and u.mahalla_id == mahalla.pk)


# ---------------------------------------------------------------- Infratuzilma pasporti
@xodim_required
def pasport(request):
    u = request.user
    mahalla = _mahalla_tanla(request)
    if mahalla is None:
        raise Http404
    if request.method == "POST" and request.POST.get("amal") == "kocha_qosh":
        if not _tahrirlay_oladi(u, mahalla):
            raise Http404
        nomi = request.POST.get("nomi", "").strip()[:120]
        xonadon = request.POST.get("xonadon", "0")
        if len(nomi) < 3:
            messages.error(request, "Ko'cha nomini yozing.")
        elif Kocha.objects.filter(mahalla=mahalla, nomi__iexact=nomi).exists():
            messages.error(request, "Bu ko'cha allaqachon bor.")
        else:
            k = Kocha.objects.create(mahalla=mahalla, nomi=nomi, xonadon=int(xonadon) if xonadon.isdigit() else 0)
            messages.success(request, f"«{k.nomi}» qo'shildi. Endi xizmatlar holatini kiriting.")
            return redirect("kocha_tahrir", pk=k.pk)
        return redirect(f"{request.path}?mahalla={mahalla.pk}")

    kochalar = list(Kocha.objects.filter(mahalla=mahalla).prefetch_related("holatlar"))
    ochiq = dict(
        ((r["kocha_id"], r["kategoriya"]), r["n"]) for r in
        Murojaat.objects.filter(mahalla=mahalla, kocha__isnull=False, asosiy__isnull=True).exclude(holat__in=YOPIQ)
        .values("kocha_id", "kategoriya").annotate(n=Count("id"))
    )
    jami_xonadon = sum(k.xonadon for k in kochalar)
    jamlanma = {x: {"qamrov": 0, "xonadon": 0, "kocha": 0, "yomon": 0} for x, _ in XIZMATLAR}
    qatorlar = []
    for k in kochalar:
        hl = {h.xizmat: h for h in k.holatlar.all()}
        cells = []
        for x, nomi in XIZMATLAR:
            h = hl.get(x)
            if h:
                j = jamlanma[x]
                j["qamrov"] += min(h.qamrov, k.xonadon)
                j["xonadon"] += k.xonadon
                j["kocha"] += 1
                j["yomon"] += h.baho in ("yomon", "yoq")
            cells.append({"x": x, "h": h, "ochiq": ochiq.get((k.pk, x), 0)})
        qatorlar.append({"k": k, "cells": cells, "ochiq": sum(ochiq.get((k.pk, x), 0) for x, _ in XIZMATLAR)})
    xulosa = []
    for x, nomi in XIZMATLAR:
        j = jamlanma[x]
        foiz = round(100 * j["qamrov"] / j["xonadon"]) if j["xonadon"] else None
        xulosa.append({"x": x, "nomi": nomi, "foiz": foiz, "qamrov": j["qamrov"], "xonadon": j["xonadon"],
                       "yetishmaydi": j["xonadon"] - j["qamrov"], "kocha": j["kocha"], "yomon": j["yomon"],
                       "daraja": "yaxshi" if foiz is not None and foiz >= 90 else "orta" if foiz is not None and foiz >= 60 else "past"})
    return render(request, "core/pasport.html", {
        "mahalla": mahalla, "qatorlar": qatorlar, "xizmatlar": XIZMATLAR, "xulosa": xulosa,
        "jami_xonadon": jami_xonadon, "tahrir": _tahrirlay_oladi(u, mahalla),
        "mahallalar": Mahalla.objects.all() if u.is_admin else None, "bahol": InfraHolat.Baho.choices,
    })


@xodim_required
def kocha_tahrir(request, pk):
    u = request.user
    k = get_object_or_404(Kocha.objects.select_related("mahalla"), pk=pk)
    if not _tahrirlay_oladi(u, k.mahalla):
        raise Http404
    mavjud = {h.xizmat: h for h in k.holatlar.all()}
    baholar = set(InfraHolat.Baho.values)
    if request.method == "POST":
        try:
            k.xonadon = max(0, int(request.POST.get("xonadon") or 0))
            k.aholi = max(0, int(request.POST.get("aholi") or 0))
        except ValueError:
            messages.error(request, "Xonadon va aholi sonini raqamda kiriting.")
            return redirect("kocha_tahrir", pk=k.pk)
        k.save(update_fields=["xonadon", "aholi"])
        for x, _ in XIZMATLAR:
            if request.POST.get(f"{x}-bor") != "1":
                if x in mavjud:
                    mavjud[x].delete()
                continue
            h = mavjud.get(x) or InfraHolat(kocha=k, xizmat=x)
            try:
                h.qamrov = min(max(0, int(request.POST.get(f"{x}-qamrov") or 0)), k.xonadon or 10 ** 6)
            except ValueError:
                h.qamrov = 0
            b = request.POST.get(f"{x}-baho")
            h.baho = b if b in baholar else "qoniqarli"
            h.izoh = request.POST.get(f"{x}-izoh", "").strip()[:255]
            h.yangilagan = u
            h.save()
        messages.success(request, f"«{k.nomi}» pasporti yangilandi.")
        return redirect(f"/xodim/pasport/?mahalla={k.mahalla_id}")
    satrlar = [{"x": x, "nomi": n, "h": mavjud.get(x)} for x, n in XIZMATLAR]
    return render(request, "core/kocha_tahrir.html", {"k": k, "satrlar": satrlar, "bahol": InfraHolat.Baho.choices})


# ---------------------------------------------------------------- Xarita
@xodim_required
def xarita(request):
    u = request.user
    kat = sorted({k for k, in murojaat_scope(u, Murojaat.objects.filter(maxfiy=False)).values_list("kategoriya").distinct()})
    return render(request, "core/xarita.html", {
        "kategoriyalar": [(k, yt.MASALALAR[k][0]) for k in kat if k in yt.MASALALAR],
        "markaz": _markaz(u),
    })


def _markaz(u):
    qs = murojaat_scope(u, Murojaat.objects.filter(lat__isnull=False, maxfiy=False))
    pts = list(qs.values_list("lat", "lon")[:500])
    if not pts:
        return [41.311, 69.279]  # Toshkent
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


@xodim_required
def xarita_data(request):
    """Xarita uchun murojaatlar (maxfiy murojaatlar xaritaga chiqmaydi). Joylashuvi bo'lmasa — ko'cha nuqtasi."""
    u = request.user
    qs = murojaat_scope(u, Murojaat.objects.filter(maxfiy=False, asosiy__isnull=True)).select_related("kocha")
    holat = request.GET.get("holat", "ochiq")
    if holat == "ochiq":
        qs = qs.exclude(holat__in=YOPIQ)
    elif holat == "hal":
        qs = qs.filter(holat="hal")
    if request.GET.get("kategoriya") in yt.MASALALAR:
        qs = qs.filter(kategoriya=request.GET["kategoriya"])
    kun = request.GET.get("kun", "")
    if kun.isdigit():
        qs = qs.filter(yaratilgan__gte=timezone.now() - timedelta(days=int(kun)))
    qs = qs.filter(Q(lat__isnull=False) | Q(kocha__lat__isnull=False)).annotate(dub=Count("dublikatlar"))
    out = []
    for m in qs[:2000]:
        taxminiy = m.lat is None
        lat, lon = (m.kocha.lat, m.kocha.lon) if taxminiy else (m.lat, m.lon)
        out.append({
            "id": m.pk, "raqam": m.raqam, "sarlavha": m.sarlavha, "masala": m.get_kategoriya_display(),
            "holat": m.holat, "holat_nomi": m.get_holat_display(), "daraja": m.ustuvorlik_daraja,
            "ball": m.ustuvorlik_bali, "lat": lat, "lon": lon, "url": m.get_absolute_url(),
            "dub": m.dub, "taxminiy": taxminiy, "otgan": m.muddati_otgan,
        })
    return JsonResponse({"murojaatlar": out})


# ---------------------------------------------------------------- Kunlik hisobot (hokim uchun)
def _sana(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return timezone.localdate()


@xodim_required
def hisobot(request):
    u = request.user
    rejali.kafolat("muddat_nazorati")  # odatda ishchi bajaradi; 2 soatdan beri bajarilmagan bo'lsa — shu yerda
    kun = _sana(request.GET.get("sana"))
    mahalla = _mahalla_tanla(request) if u.is_admin and request.GET.get("mahalla") else None
    m = murojaat_scope(u, Murojaat.objects.all())
    if mahalla:
        m = m.filter(mahalla=mahalla)
    asosiy = m.filter(asosiy__isnull=True)
    ochiq = asosiy.exclude(holat__in=YOPIQ)
    bugun = timezone.localdate()
    hafta = kun - timedelta(days=6)
    oy30 = timezone.now() - timedelta(days=30)
    baholangan = m.filter(fuqaro_baho_vaqt__gte=oy30).exclude(fuqaro_baho="")
    tasdiq = baholangan.filter(fuqaro_baho="hal").count()
    k = {
        "yangi": m.filter(yaratilgan__date=kun).count(),
        "hal": m.filter(hal_qilingan__date=kun, holat="hal").count(),
        "ochiq": ochiq.count(),
        "otgan": ochiq.filter(nazorat_muddati__lt=bugun).count(),
        "rais": ochiq.filter(eskalatsiya=1).count(),
        "hokimlik": ochiq.filter(eskalatsiya=2).count(),
        "qayta": ochiq.filter(qayta_ochilgan__gt=0).count(),
        "baho_kutmoqda": m.filter(holat="hal", fuqaro_baho="").count(),
        "tasdiq_foiz": round(100 * tasdiq / baholangan.count()) if baholangan.count() else None,
        "favqulodda": ochiq.filter(ustuvorlik_daraja="favqulodda").count(),
        "tashqi": ochiq.exclude(yuqori_organ="").count(),
    }
    top = list(m.filter(yaratilgan__date__gte=hafta, yaratilgan__date__lte=kun).values("kategoriya")
               .annotate(n=Count("id")).order_by("-n")[:6])
    for t in top:
        t["nomi"] = yt.MASALALAR.get(t["kategoriya"], (t["kategoriya"],))[0]
    otganlar = ochiq.filter(nazorat_muddati__lt=bugun).select_related("masul", "mahalla").order_by("-eskalatsiya", "nazorat_muddati")[:30]
    favqulodda = ochiq.filter(ustuvorlik_daraja="favqulodda").select_related("masul", "mahalla").order_by("-ustuvorlik_bali")[:15]
    tashqi = ochiq.exclude(yuqori_organ="").select_related("mahalla").order_by("yuqori_vaqt")[:30]
    daftar_q = mahalla_scope(u, DaftarTavsiya.objects.filter(holat="kutilmoqda"), "fuqaro__mahalla")
    if mahalla:
        daftar_q = daftar_q.filter(fuqaro__mahalla=mahalla)
    daftar = {"kutilmoqda": daftar_q.count(), "otgan": daftar_q.filter(muddat__lt=bugun).count()}

    if request.GET.get("format") == "csv":
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="mahalla-hisobot-{kun:%Y-%m-%d}.csv"'
        resp.write("﻿")  # Excel o'zbek harflarini to'g'ri ochishi uchun
        w = Yozuvchi(resp, delimiter=";")   # formula in'ektsiyasidan himoya
        jurnal.yoz(request, "eksport", nomi=f"Kunlik hisobot CSV {kun:%d.%m.%Y}")
        w.writerow(["Kunlik hisobot", kun.strftime("%d.%m.%Y"), mahalla.nomi if mahalla else (u.mahalla.nomi if u.mahalla_id else "Barcha mahallalar")])
        for nomi, kalit in [("Bugun kelgan", "yangi"), ("Bugun hal qilingan", "hal"), ("Ochiq", "ochiq"),
                            ("Nazorat muddati o'tgan", "otgan"), ("Rais nazoratida", "rais"), ("Hokimlik nazoratida", "hokimlik"),
                            ("Fuqaro qayta ochgan", "qayta"), ("Fuqaro bahosini kutmoqda", "baho_kutmoqda"),
                            ("Favqulodda", "favqulodda"), ("Tashqi tashkilotga yuborilgan", "tashqi")]:
            w.writerow([nomi, k[kalit]])
        w.writerow(["Fuqaro tasdiqlagan (30 kun), %", k["tasdiq_foiz"] if k["tasdiq_foiz"] is not None else "—"])
        w.writerow([])
        w.writerow(["Muddati o'tgan murojaatlar"])
        w.writerow(["Raqam", "Mahalla", "Masala", "Muammo", "Nazorat muddati", "Nazorat", "Mas'ul", "Ball"])
        for x in otganlar:
            w.writerow([x.raqam, x.mahalla.nomi, x.get_kategoriya_display(), x.sarlavha, x.nazorat_muddati.strftime("%d.%m.%Y"),
                        x.get_eskalatsiya_display(), x.masul.fio if x.masul else "", x.ustuvorlik_bali])
        w.writerow([])
        w.writerow(["Haftaning asosiy muammolari"])
        for t in top:
            w.writerow([t["nomi"], t["n"]])
        return resp

    return render(request, "core/hisobot.html", {
        "kun": kun, "k": k, "top": top, "otganlar": otganlar, "favqulodda": favqulodda, "tashqi": tashqi,
        "daftar": daftar, "mahalla": mahalla or (u.mahalla if not u.is_admin else None),
        "mahallalar": Mahalla.objects.all() if u.is_admin else None, "bugun": bugun,
    })


# ---------------------------------------------------------------- Maxfiylik va rozilik
def maxfiylik(request):
    return render(request, "core/maxfiylik.html")


@login_required
@require_POST
def rozilik(request):
    u = request.user
    if not u.rozilik_vaqt:
        u.rozilik_vaqt = timezone.now()
        u.save(update_fields=["rozilik_vaqt"])
        messages.success(request, "Rozilingiz qayd etildi. Rahmat!")
    return redirect(request.POST.get("next") if (request.POST.get("next") or "").startswith("/") and not request.POST.get("next", "").startswith("//") else "kabinet")
