from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core import jurnal, rejali

from accounts.models import DaftarTavsiya, User
from kredit.models import KreditAriza, KreditDastur
from murojaat import services
from murojaat.models import Murojaat

from . import yettilik as yt
from .models import KpiBaho, Mahalla
from .utils import mahalla_scope, murojaat_scope, xodim_required


def home(request):
    ctx = {
        "rollar": [{"key": r, **yt.ROLLAR[r]} for r in yt.ROL_TARTIB],
        "masala_soni": len(yt.MASALALAR),
        "mahalla_soni": Mahalla.objects.count(),
    }
    return render(request, "core/home.html", ctx)


@login_required
def kabinet(request):
    u = request.user
    if u.is_xodim:
        return xodim_panel(request)
    tartib = {r: i for i, r in enumerate(yt.ROL_TARTIB)}
    yettilik = sorted(User.objects.filter(rol=User.Rol.XODIM, mahalla=u.mahalla, is_active=True), key=lambda x: tartib.get(x.lavozim, 9)) if u.mahalla_id else []
    ctx = {
        "murojaatlar": u.murojaatlar.select_related("mahalla")[:5],
        "ochiq": u.murojaatlar.exclude(holat__in=["hal", "rad"]).count(),
        "hal_soni": u.murojaatlar.filter(holat="hal").count(),
        "hujjat_soni": u.hujjatlar.filter(ichki=False).count(),
        "yettilik": yettilik,
        "baho_kutmoqda": [m for m in u.murojaatlar.filter(holat="hal", fuqaro_baho="") if m.baho_kutilmoqda][:3],
    }
    return render(request, "core/kabinet.html", ctx)


def _counts(qs, field, choices):
    raw = dict(qs.values_list(field).annotate(n=Count("id")))
    return [{"key": k, "nomi": v, "n": raw.get(k, 0)} for k, v in choices]


@xodim_required
def xodim_panel(request):
    u = request.user
    m = murojaat_scope(u, Murojaat.objects.all())
    rejali.kafolat("muddat_nazorati")  # odatda ishchi bajaradi; 2 soatdan beri bajarilmagan bo'lsa — shu yerda
    rejali.kafolat("ustuvorlik", soat=1)  # ballar soatiga bir marta (har sahifa ochilganda emas)
    yop = Q(holat__in=["hal", "rad"])
    ochiq = m.exclude(yop)
    hafta = timezone.now() - timedelta(days=7)
    bugun = timezone.localdate()
    rol = yt.ROLLAR.get(u.lavozim)
    mening = ochiq.filter(Q(masul=u) | Q(yonaltirilgan=u.lavozim, masul__isnull=True)) if u.lavozim else ochiq.none()
    rol_masalalar = []
    if u.lavozim:
        mm = dict(m.filter(yonaltirilgan=u.lavozim).values_list("kategoriya").annotate(n=Count("id")))
        rol_masalalar = [{"key": k, "nomi": n, "n": mm.get(k, 0)} for k, n, *_ in yt.rol_masalalari(u.lavozim)]
    hal30 = m.filter(holat="hal", hal_qilingan__gte=timezone.now() - timedelta(days=30))
    avg = hal30.aggregate(d=Avg(F("hal_qilingan") - F("yaratilgan")))["d"]
    kat = sorted(_counts(m, "kategoriya", Murojaat.Kategoriya.choices), key=lambda x: -x["n"])
    mx = max([k["n"] for k in kat] + [1])
    for k in kat:
        k["pct"] = round(k["n"] / mx * 100)
    aholi = mahalla_scope(u, User.objects.filter(rol=User.Rol.FUQARO))
    # bitta so'rovda barcha sanoqlar (har biri alohida COUNT bo'lsa, kuchsiz serverda sahifa sezilarli sekinlashadi)
    asos = Q(asosiy__isnull=True)
    s = m.aggregate(
        jami=Count("id"), ochiq=Count("id", filter=~yop),
        shoshilinch=Count("id", filter=~yop & Q(ustuvorlik=4)),
        hafta=Count("id", filter=Q(yaratilgan__gte=hafta)),
        favqulodda=Count("id", filter=~yop & asos & Q(ustuvorlik_daraja="favqulodda")),
        birgalikda=Count("id", filter=~yop & Q(birgalikda=True)),
        muddati_otgan=Count("id", filter=~yop & asos & Q(nazorat_muddati__lt=bugun)),
        hokimlik_nazorat=Count("id", filter=~yop & asos & Q(eskalatsiya=2)),
        qayta_ochilgan=Count("id", filter=~yop & Q(qayta_ochilgan__gt=0)),
        baho_kutmoqda=Count("id", filter=Q(holat="hal", fuqaro_baho="")),
        yuqori=Count("id", filter=~yop & ~Q(yuqori_organ="")),
    )
    menga = mening.count()
    dt = mahalla_scope(u, DaftarTavsiya.objects.filter(holat="kutilmoqda"), "fuqaro__mahalla").aggregate(
        jami=Count("id"), otgan=Count("id", filter=Q(muddat__lt=bugun)))
    ctx = {
        "jami": s["jami"],
        "ochiq": s["ochiq"],
        "shoshilinch": s["shoshilinch"],
        "hafta": s["hafta"],
        "ortacha_kun": round(avg.total_seconds() / 86400, 1) if avg else None,
        "holatlar": _counts(m, "holat", Murojaat.Holat.choices),
        "kategoriyalar": kat,
        "navbat": (mening if menga else ochiq).filter(asosiy__isnull=True).select_related("muallif", "mahalla")
                   .annotate(dub_soni=Count("dublikatlar")).order_by("-ustuvorlik_bali", "yaratilgan")[:8],
        "favqulodda": s["favqulodda"],
        "dublikat_guruh": len(services.guruhlar(services.nomzodlar_qs_scope(u))),
        "navbat_mening": bool(menga),
        "menga": menga,
        "rol": rol, "rol_masalalar": rol_masalalar,
        "birgalikda": s["birgalikda"],
        "muddati_otgan": s["muddati_otgan"],
        "hokimlik_nazorat": s["hokimlik_nazorat"],
        "qayta_ochilgan": s["qayta_ochilgan"],
        "baho_kutmoqda": s["baho_kutmoqda"],
        "daftar_otgan": dt["otgan"],
        "yuqori": s["yuqori"],
        "azolar": _azolar_yuklama(u, ochiq),
        "tasdiq_kutmoqda": dt["jami"],
        "temir_daftar": aholi.filter(temir_daftar=True, daftar_tasdiqlangan=True).count(),
        "arizalar_yangi": mahalla_scope(u, KreditAriza.objects.filter(holat__in=["yuborildi", "mahallada"]), "fuqaro__mahalla").count(),
    }
    return render(request, "core/xodim_panel.html", ctx)


def _azolar_yuklama(u, ochiq):
    """Yettilik a'zolari bo'yicha ochiq murojaatlar soni."""
    raw = dict(ochiq.values_list("yonaltirilgan").annotate(n=Count("id")))
    mx = max(list(raw.values()) + [1])
    return [{"key": r, "nomi": yt.ROLLAR[r]["nomi"], "n": raw.get(r, 0), "pct": round(raw.get(r, 0) / mx * 100), "men": r == u.lavozim} for r in yt.ROL_TARTIB]


@xodim_required
def fuqarolar(request):
    qs = mahalla_scope(request.user, User.objects.filter(rol=User.Rol.FUQARO)).select_related("mahalla", "telegram")
    toifa = request.GET.get("toifa", "")
    if toifa in ("temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan"):
        qs = qs.filter(**{toifa: True})
    holat = request.GET.get("holat", "")
    if holat == "kutmoqda":
        qs = qs.filter(daftar_tavsiyalari__holat="kutilmoqda").distinct()
    elif holat == "daftarsiz":
        qs = qs.exclude(TOIFA_Q)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(last_name__icontains=q) | Q(first_name__icontains=q) | Q(telefon__icontains=q) | Q(manzil__icontains=q))
    qs = qs.annotate(murojaat_soni=Count("murojaatlar", distinct=True), ariza_soni=Count("kredit_arizalari", distinct=True),
                     kutilayotgan=Count("daftar_tavsiyalari", filter=Q(daftar_tavsiyalari__holat="kutilmoqda"), distinct=True))
    kut_jami = mahalla_scope(request.user, DaftarTavsiya.objects.filter(holat="kutilmoqda"), "fuqaro__mahalla").count()
    return render(request, "core/fuqarolar.html", {"fuqarolar": qs.order_by("-kutilayotgan", "last_name"), "toifa": toifa, "holat": holat, "q": q, "kut_jami": kut_jami})


def _xavfsiz_next(request, default):
    """`next` faqat shu saytning ichki manzili bo'lsa olinadi (ochiq yo'naltirishdan himoya)."""
    nxt = request.POST.get("next") or ""
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return nxt
    return default


def _rais_mi(u):
    return u.is_admin or u.lavozim == "rais"


@xodim_required
@require_POST
def daftar_taklif(request, pk):
    """Yettilik a'zosi fuqaroni daftarga kiritish yoki chiqarish bo'yicha taklif kiritadi."""
    f = get_object_or_404(mahalla_scope(request.user, User.objects.filter(rol=User.Rol.FUQARO)), pk=pk)
    daftar, amal, asos = request.POST.get("daftar"), request.POST.get("amal", "kiritish"), request.POST.get("asos", "").strip()
    baho, hujjat = request.POST.get("ijtimoiy_baho", "").strip(), request.POST.get("hujjat_raqami", "").strip()
    shoshilinch = request.POST.get("shoshilinch") == "1"
    shart = DaftarTavsiya.shart_tekshir(f, daftar, amal) if daftar in DaftarTavsiya.Daftar.values else None
    if daftar not in DaftarTavsiya.Daftar.values or amal not in DaftarTavsiya.Amal.values:
        messages.error(request, "Daftar va amalni tanlang.")
    elif shart:
        messages.error(request, shart)
    elif daftar == DaftarTavsiya.Daftar.KAM:
        # Ijtimoiy reyestr: mahalla qaror qilmaydi — davlat tizimidagi holatni ma'lumotnoma bilan qayd etadi
        if (amal == "kiritish") == bool(f.kam_taminlangan):
            messages.error(request, "Fuqaroning Ijtimoiy reyestrdagi holati allaqachon shunday qayd etilgan.")
        elif amal == "kiritish" and len(hujjat) < 4:
            messages.error(request, "my.gov.uz orqali olingan «Ijtimoiy reyestrga kiritilgani to'g'risida ma'lumotnoma» raqami va sanasini kiriting.")
        else:
            t = DaftarTavsiya.objects.create(fuqaro=f, daftar=daftar, amal=amal, asos=(asos or "Ijtimoiy reyestr ma'lumoti")[:2000],
                                             hujjat_raqami=hujjat[:80], taklif_berdi=request.user)
            t.qaror(request.user, True, turi="hujjat", izoh=f"Ijtimoiy reyestr ma'lumotnomasi: {hujjat}" if hujjat else "Reyestrdan chiqarilgani qayd etildi")
            messages.success(request, f"{f.fio}: Ijtimoiy reyestrdagi holat qayd etildi.")
    elif daftar == DaftarTavsiya.Daftar.TEMIR and amal == "kiritish" and len(baho) < 20:
        messages.error(request, "«Temir daftar» uchun ijtimoiy xodimning oila ehtiyojlarini baholash natijasini yozing (kamida 20 belgi).")
    elif len(asos) < 10:
        messages.error(request, "Taklif asosini yozing (kamida 10 belgi): oilaning ahvoli, o'rganish natijasi yoki davlat ro'yxatidagi ma'lumot.")
    elif (amal == "kiritish") == bool(getattr(f, daftar)):
        messages.error(request, f"Fuqaro {'allaqachon' if amal == 'kiritish' else 'hozir'} {DaftarTavsiya.Daftar(daftar).label} {'da turadi' if amal == 'kiritish' else 'da turmaydi'}.")
    elif f.daftar_tavsiyalari.filter(daftar=daftar, holat="kutilmoqda").exists():
        messages.info(request, "Bu daftar bo'yicha taklif allaqachon qaror kutmoqda.")
    else:
        t = DaftarTavsiya.objects.create(fuqaro=f, daftar=daftar, amal=amal, asos=asos[:2000], taklif_berdi=request.user,
                                         ijtimoiy_baho=baho[:4000], shoshilinch=shoshilinch and daftar == DaftarTavsiya.Daftar.TEMIR)
        muddat = f" Ko'rib chiqish muddati — {t.muddat:%d.%m.%Y}." if t.muddat else ""
        if _rais_mi(request.user):
            messages.success(request, "Taklif kiritildi. Endi o'z tavsiyangiz bilan yoki yettilik kelishuvi bilan qaror qiling." + muddat)
        else:
            messages.success(request, f"Taklif kiritildi: {t.get_daftar_display()}ga {t.get_amal_display().lower()}. Mahalla raisi qaror qiladi." + muddat)
    return redirect(_xavfsiz_next(request, reverse("fuqaro", args=[f.pk])))


@xodim_required
@require_POST
def daftar_qaror(request, pk):
    """Mahalla raisi qaror qiladi: o'z tavsiyasi bilan yoki yettilik kelishuvi (ovozlar) bilan."""
    u = request.user
    t = get_object_or_404(mahalla_scope(u, DaftarTavsiya.objects.select_related("fuqaro"), "fuqaro__mahalla"), pk=pk)
    nxt = _xavfsiz_next(request, reverse("daftar"))
    if not _rais_mi(u):
        messages.error(request, "Daftar bo'yicha qarorni mahalla raisi qabul qiladi.")
        return redirect(nxt)
    if not t.kutilmoqda:
        messages.info(request, "Bu taklif bo'yicha qaror allaqachon qabul qilingan.")
        return redirect(nxt)
    amal, izoh = request.POST.get("amal"), request.POST.get("izoh", "").strip()
    if amal == "rad":
        t.qaror(u, False, izoh=izoh or "Rad etildi")
        messages.info(request, f"{t.fuqaro.fio}: taklif rad etildi.")
    elif amal == "rais":
        t.qaror(u, True, turi="rais", izoh=izoh)
        messages.success(request, f"{t.fuqaro.fio}: {t.get_daftar_display()}ga {t.get_amal_display().lower()} — rais tavsiyasi bilan tasdiqlandi.")
    elif amal == "yettilik":
        try:
            ha, yoq = int(request.POST.get("ha", "")), int(request.POST.get("yoq", ""))
        except ValueError:
            ha = yoq = None
        ok, xato, teng = DaftarTavsiya.yettilik_tekshir(ha, yoq)
        if not ok:
            messages.error(request, xato)
            return redirect(nxt)
        if teng:
            izoh = ("Ovozlar teng, rais ovozi hal qildi. " + izoh).strip()
        t.qaror(u, True, turi="yettilik", ha=ha, yoq=yoq, izoh=izoh)
        messages.success(request, f"{t.fuqaro.fio}: yettilik kelishuvi bilan tasdiqlandi (ha {ha}, yo'q {yoq}).")
    else:
        messages.error(request, "Qaror turini tanlang.")
    return redirect(nxt)


@xodim_required
def daftar(request):
    """Daftar takliflari: qaror kutayotganlar va so'nggi qarorlar."""
    qs = mahalla_scope(request.user, DaftarTavsiya.objects.select_related("fuqaro", "fuqaro__mahalla", "taklif_berdi", "qaror_bergan"), "fuqaro__mahalla")
    return render(request, "core/daftar.html", {
        "kutilayotgan": qs.filter(holat="kutilmoqda").order_by("yaratilgan"),
        "qarorlar": qs.exclude(holat="kutilmoqda").order_by("-qaror_vaqt")[:40],
        "rais_mi": _rais_mi(request.user), "kvorum": DaftarTavsiya.KVORUM,
    })


@xodim_required
def statistika(request):
    u = request.user
    m = murojaat_scope(u, Murojaat.objects.all())
    now = timezone.now()
    # 12 hafta: 24 ta alohida COUNT o'rniga ikki so'rov, haftalarga Python'da ajratiladi
    boshi = now - timedelta(days=84)
    keldi_v = list(m.filter(yaratilgan__gte=boshi, yaratilgan__lt=now).values_list("yaratilgan", flat=True))
    hal_v = list(m.filter(hal_qilingan__gte=boshi, hal_qilingan__lt=now).values_list("hal_qilingan", flat=True))
    haftalar = []
    for i in range(11, -1, -1):
        bosh = now - timedelta(days=7 * (i + 1))
        oxir = now - timedelta(days=7 * i)
        haftalar.append({
            "label": bosh.strftime("%d.%m"),
            "keldi": sum(1 for t in keldi_v if bosh <= t < oxir),
            "hal": sum(1 for t in hal_v if bosh <= t < oxir),
        })
    top = max([max(h["keldi"], h["hal"]) for h in haftalar] + [4])
    top = (top + 3) // 4 * 4
    w, h, pl, pb, pt = 600, 220, 34, 26, 10
    iw, ih = w - pl - 12, h - pt - pb
    def pts(key):
        return " ".join(f"{pl + i * iw / 11:.1f},{pt + ih - hh[key] / top * ih:.1f}" for i, hh in enumerate(haftalar))
    grid = [{"y": pt + ih - k / 4 * ih, "ty": pt + ih - k / 4 * ih + 4, "v": int(top * k / 4)} for k in range(5)]
    xl = [{"x": pl + i * iw / 11, "t": hh["label"]} for i, hh in enumerate(haftalar) if i % 2 == 0]

    agg = {r["kategoriya"]: r for r in m.values("kategoriya").annotate(
        jami=Count("id"),
        ochiq=Count("id", filter=~Q(holat__in=["hal", "rad"])),
        hal=Count("id", filter=Q(holat="hal", hal_qilingan__isnull=False)),
        kun=Avg(F("hal_qilingan") - F("yaratilgan"), filter=Q(holat="hal", hal_qilingan__isnull=False)),
    )}
    kat = []
    for k, nomi in Murojaat.Kategoriya.choices:
        r = agg.get(k, {})
        d = r.get("kun")
        kat.append({"nomi": nomi, "jami": r.get("jami", 0), "ochiq": r.get("ochiq", 0),
                    "hal": r.get("hal", 0), "kun": round(d.total_seconds() / 86400, 1) if d else None})
    kat = [k for k in kat if k["jami"]]
    kat.sort(key=lambda k: -k["jami"])

    from core.models import Mahalla
    mah_qs = Mahalla.objects.all() if u.is_admin else Mahalla.objects.filter(pk=u.mahalla_id)
    reyting = mah_qs.annotate(
        jami=Count("murojaatlar"),
        ochiq=Count("murojaatlar", filter=~Q(murojaatlar__holat__in=["hal", "rad"])),
        shosh=Count("murojaatlar", filter=Q(murojaatlar__ustuvorlik=4) & ~Q(murojaatlar__holat__in=["hal", "rad"])),
    ).order_by("-ochiq")

    holat = _counts(m, "holat", Murojaat.Holat.choices)
    davr = now - timedelta(days=28)
    oldin = now - timedelta(days=56)
    yop = Q(holat__in=["hal", "rad"])
    s = m.aggregate(
        jami=Count("id"), ochiq=Count("id", filter=~yop), hal=Count("id", filter=Q(holat="hal")),
        keldi_4=Count("id", filter=Q(yaratilgan__gte=davr)),
        keldi_oldin=Count("id", filter=Q(yaratilgan__gte=oldin, yaratilgan__lt=davr)),
        infra=Count("id", filter=Q(kategoriya__in=Murojaat.INFRA)),
        birgalikda=Count("id", filter=Q(birgalikda=True)), yuqori=Count("id", filter=~Q(yuqori_organ="")),
    )
    ochiq_n, jami_n, hal_n = s["ochiq"], s["jami"], s["hal"]
    keldi_4, keldi_oldin = s["keldi_4"], s["keldi_oldin"]
    yonalish = {"infra": s["infra"], "ijtimoiy": jami_n - s["infra"]}
    azo_raw = {r["yonaltirilgan"]: r for r in m.values("yonaltirilgan").annotate(
        ochiq=Count("id", filter=~yop), hal=Count("id", filter=Q(holat="hal")))}
    chart = {
        "hafta": {"labels": [h["label"] for h in haftalar], "keldi": [h["keldi"] for h in haftalar], "hal": [h["hal"] for h in haftalar]},
        "holat": {"labels": [x["nomi"] for x in holat], "keys": [x["key"] for x in holat], "data": [x["n"] for x in holat]},
        "kat": {"labels": [k["nomi"] for k in kat], "ochiq": [k["ochiq"] for k in kat], "hal": [k["hal"] for k in kat], "kun": [k["kun"] or 0 for k in kat]},
        "yonalish": yonalish,
        "azo": {"labels": [yt.ROLLAR[r]["nomi"] for r in yt.ROL_TARTIB],
                "ochiq": [azo_raw.get(r, {}).get("ochiq", 0) for r in yt.ROL_TARTIB],
                "hal": [azo_raw.get(r, {}).get("hal", 0) for r in yt.ROL_TARTIB]},
        "reyting": {"labels": [r.nomi for r in reyting], "ochiq": [r.ochiq for r in reyting], "shosh": [r.shosh for r in reyting]},
    }
    hal30 = m.filter(holat="hal", hal_qilingan__gte=now - timedelta(days=30))
    avg = hal30.aggregate(d=Avg(F("hal_qilingan") - F("yaratilgan")))["d"]
    ctx = {
        "chart": chart, "jami_n": jami_n, "ochiq_n": ochiq_n, "hal_pct": round(hal_n / jami_n * 100) if jami_n else 0,
        "keldi_4": keldi_4, "farq": keldi_4 - keldi_oldin,
        "birgalikda_n": s["birgalikda"], "yuqori_n": s["yuqori"],
        "ortacha_kun": round(avg.total_seconds() / 86400, 1) if avg else None,
        "w": w, "h": h, "grid": grid, "xl": xl, "pl": pl, "wr": w - 12, "lx": pl - 6, "ly": h - 6,
        "keldi_pts": pts("keldi"), "hal_pts": pts("hal"),
        "kat": kat, "reyting": reyting,
        "ariza_holat": _counts(mahalla_scope(u, KreditAriza.objects.all(), "fuqaro__mahalla"), "holat", KreditAriza.Holat.choices),
    }
    return render(request, "core/statistika.html", ctx)


@xodim_required
def fuqaro(request, pk):
    from hujjat.models import Hujjat
    from hujjat.views import blok

    f = get_object_or_404(mahalla_scope(request.user, User.objects.filter(rol=User.Rol.FUQARO)).select_related("mahalla", "tasdiqlagan"), pk=pk)
    jurnal.yoz(request, "korish", f, fuqaro=f, nomi=f"Fuqaro profili: {f.fio}")
    ruxsat = yt.profil_ruxsat(request.user)   # lavozim bo'yicha: faqat xizmat vazifasiga kerakli bloklar
    ctx = {
        "f": f, "ruxsat": ruxsat,
        "murojaatlar": [x for x in f.murojaatlar.all()[:20] if x.korish_mumkin(request.user)][:10],
        "arizalar": f.kredit_arizalari.select_related("dastur") if ruxsat["kredit"] else [],
        "tavsiyalar": f.daftar_tavsiyalari.select_related("taklif_berdi", "qaror_bergan") if ruxsat["daftar"] else [],
        "daftarlar": [(d, l, getattr(f, d)) for d, l in DaftarTavsiya.Daftar.choices],
        "rais_mi": _rais_mi(request.user), "kvorum": DaftarTavsiya.KVORUM,
    }
    if ruxsat["hujjat"]:
        ctx.update(blok(request, Hujjat.objects.filter(Q(fuqaro=f) | Q(murojaat__muallif=f) | Q(ariza__fuqaro=f)).distinct(),
                        ("fuqaro", f.pk), "Reyestrdagi hujjatlari"))
    return render(request, "core/fuqaro.html", ctx)


OYLAR = ["yan", "fev", "mar", "apr", "may", "iyun", "iyul", "avg", "sen", "okt", "noy", "dek"]
TOIFALAR = [
    ("temir_daftar", "Temir daftar"),
    ("yoshlar_daftari", "Yoshlar daftari"),
    ("ayollar_daftari", "Ayollar daftari"),
    ("kam_taminlangan", "Kam ta'minlangan"),
]
TOIFA_Q = Q(temir_daftar=True) | Q(yoshlar_daftari=True) | Q(ayollar_daftari=True) | Q(kam_taminlangan=True)


def _guruhla(qiymatlar, chegaralar):
    """chegaralar: [(nomi, min, max|None)] -> [{nomi, n, pct}] (pct — eng kattasiga nisbatan)."""
    out = [{"nomi": n, "n": 0} for n, _, _ in chegaralar]
    nomalum = 0
    for v in qiymatlar:
        if v is None:
            nomalum += 1
            continue
        for i, (_, lo, hi) in enumerate(chegaralar):
            if v >= lo and (hi is None or v <= hi):
                out[i]["n"] += 1
                break
    if nomalum:
        out.append({"nomi": "Noma'lum", "n": nomalum})
    mx = max([g["n"] for g in out] + [1])
    for g in out:
        g["pct"] = round(g["n"] / mx * 100)
    return out


@xodim_required
def aholi(request):
    """Mahallada ro'yxatda turgan aholi statistikasi (faqat yettilik a'zolari uchun)."""
    from django.db.models import Sum

    from core.models import Mahalla

    u = request.user
    qs = mahalla_scope(u, User.objects.filter(rol=User.Rol.FUQARO))
    mah_tanlov = None
    if u.is_admin and request.GET.get("mahalla", "").isdigit():
        mah_tanlov = Mahalla.objects.filter(pk=request.GET["mahalla"]).first()
        if mah_tanlov:
            qs = qs.filter(mahalla=mah_tanlov)

    jami = qs.count()
    oila = qs.aggregate(s=Sum("oila_azolari"), a=Avg("oila_azolari"))
    ijtimoiy = qs.filter(TOIFA_Q)
    ijt_n = ijtimoiy.count()
    pct = lambda a, b: round(a / b * 100) if b else 0

    # to'rt toifa × 5 ko'rsatkich — bitta so'rovda (Exists bilan), kutilayotgan tavsiyalar — yana bittada
    from django.db.models import Exists, OuterRef
    belgili = qs.annotate(
        _m=Exists(Murojaat.objects.filter(muallif=OuterRef("pk"))),
        _a=Exists(KreditAriza.objects.filter(fuqaro=OuterRef("pk"))),
        _k=Exists(KreditAriza.objects.filter(fuqaro=OuterRef("pk"), holat="berildi")),
    )
    agg = {}
    for f, _ in TOIFALAR:
        t = Q(**{f: True})
        agg.update({f"{f}__n": Count("id", filter=t), f"{f}__oila": Sum("oila_azolari", filter=t),
                    f"{f}__m": Count("id", filter=t & Q(_m=True)), f"{f}__a": Count("id", filter=t & Q(_a=True)),
                    f"{f}__k": Count("id", filter=t & Q(_k=True))})
    agg = belgili.aggregate(**agg)
    kut_t = dict(DaftarTavsiya.objects.filter(fuqaro__in=qs, holat="kutilmoqda").values_list("daftar").annotate(n=Count("id")))
    toifalar = []
    for f, nomi in TOIFALAR:
        n = agg[f"{f}__n"]
        tasdiq = kut_t.get(f, 0)
        toifalar.append({
            "key": f, "nomi": nomi, "jami": n, "ulush": round(n / jami * 100, 1) if jami else 0,
            "tasdiq": tasdiq, "tasdiq_pct": pct(tasdiq, n),
            "oila": agg[f"{f}__oila"] or 0,
            "murojaat": agg[f"{f}__m"], "ariza": agg[f"{f}__a"], "kredit": agg[f"{f}__k"],
        })

    # Yosh-jins piramidasi
    bugun = timezone.localdate()
    GURUH = [("18–30", 0, 30), ("31–45", 31, 45), ("46–60", 46, 60), ("60+", 61, 200)]
    piramida = {"labels": [g[0] for g in GURUH], "e": [0] * 4, "a": [0] * 4}
    yosh_nomalum = 0
    for d, j in qs.values_list("tugilgan_sana", "jins"):
        if d is None:
            yosh_nomalum += 1
            continue
        y = bugun.year - d.year - ((bugun.month, bugun.day) < (d.month, d.day))
        for i, (_, lo, hi) in enumerate(GURUH):
            if lo <= y <= hi:
                if j in ("e", "a"):
                    piramida[j][i] += 1
                break

    oila_g = _guruhla(qs.values_list("oila_azolari", flat=True), [("1–2", 0, 2), ("3–4", 3, 4), ("5–6", 5, 6), ("7+", 7, None)])

    # Ro'yxatdan o'tish — so'nggi 12 oy, oylik va jami
    oylar = []
    y, m = bugun.year, bugun.month
    for _ in range(12):
        oylar.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    oylar.reverse()
    joined = [timezone.localtime(d).date() for d in qs.values_list("date_joined", flat=True)]
    boshlang = sum(1 for d in joined if (d.year, d.month) < oylar[0])
    oylik, jamlanma, acc = [], [], boshlang
    for y, m in oylar:
        n = sum(1 for d in joined if d.year == y and d.month == m)
        acc += n
        oylik.append(n)
        jamlanma.append(acc)

    # Kredit voronkasi (ijtimoiy toifadagilar)
    ar = KreditAriza.objects.filter(fuqaro__in=ijtimoiy)
    voronka = [
        ("Ijtimoiy toifadagi fuqarolar", ijt_n),
        ("Kreditga ariza bergan", ar.values("fuqaro").distinct().count()),
        ("Yettilik tavsiya etgan", ar.filter(holat__in=["tavsiya", "bankda", "berildi"]).values("fuqaro").distinct().count()),
        ("Bankka yuborilgan", ar.filter(holat__in=["bankda", "berildi"]).values("fuqaro").distinct().count()),
        ("Kredit olgan", ar.filter(holat="berildi").values("fuqaro").distinct().count()),
    ]
    voronka = [{"nomi": n, "n": v, "w": max(pct(v, voronka[0][1]), 4) if voronka[0][1] else 4, "pct": pct(v, voronka[0][1])} for n, v in voronka]

    # Ijtimoiy toifadagilar murojaatlari
    ijt_m = Murojaat.objects.filter(muallif__in=ijtimoiy)
    kat_nomi = dict(Murojaat.Kategoriya.choices)
    ijt_kat = list(ijt_m.values("kategoriya").annotate(n=Count("id")).order_by("-n")[:7])
    ijt_jami = ijt_m.count()
    ijt_hal = ijt_m.filter(holat="hal").count()
    boshqa_m = Murojaat.objects.filter(muallif__in=qs.exclude(TOIFA_Q))
    boshqa_hal_pct = pct(boshqa_m.filter(holat="hal").count(), boshqa_m.count())

    jj = belgili.aggregate(mq=Count("id", filter=Q(_m=True)), e=Count("id", filter=Q(jins="e")), a=Count("id", filter=Q(jins="a")))
    murojaat_qilgan, jins_e, jins_a = jj["mq"], jj["e"], jj["a"]

    mahallalar = None
    if u.is_admin and not mah_tanlov:
        f = Q(aholi__rol=User.Rol.FUQARO)
        mahallalar = list(Mahalla.objects.annotate(
            n=Count("aholi", filter=f),
            td=Count("aholi", filter=f & Q(aholi__temir_daftar=True)),
            yd=Count("aholi", filter=f & Q(aholi__yoshlar_daftari=True)),
            ad=Count("aholi", filter=f & Q(aholi__ayollar_daftari=True)),
            kt=Count("aholi", filter=f & Q(aholi__kam_taminlangan=True)),
        ).order_by("-td", "nomi"))
        kut = dict(DaftarTavsiya.objects.filter(holat="kutilmoqda").values_list("fuqaro__mahalla").annotate(n=Count("id")))
        for m in mahallalar:
            m.kut = kut.get(m.pk, 0)

    chart = {
        "toifa": {"labels": [t["nomi"] for t in toifalar], "data": [t["jami"] for t in toifalar]},
        "qamrov": {"ijtimoiy": ijt_n, "boshqa": jami - ijt_n},
        "piramida": piramida,
        "oila": {"labels": [g["nomi"] for g in oila_g], "data": [g["n"] for g in oila_g]},
        "royxat": {"labels": [f"{OYLAR[m - 1]}" + (f" {str(y)[2:]}" if m == 1 or i == 0 else "") for i, (y, m) in enumerate(oylar)], "oylik": oylik, "jami": jamlanma},
        "kat": {"labels": [kat_nomi[k["kategoriya"]] for k in ijt_kat], "data": [k["n"] for k in ijt_kat]},
        "mahallalar": {"labels": [m.nomi for m in mahallalar], "td": [m.td for m in mahallalar], "yd": [m.yd for m in mahallalar], "ad": [m.ad for m in mahallalar], "kt": [m.kt for m in mahallalar]} if mahallalar else None,
    }
    yangi_oy = oylik[-1]
    ctx = {
        "jami": jami, "oila_jami": oila["s"] or 0, "oila_ortacha": round(oila["a"], 1) if oila["a"] else None,
        "ijtimoiy": ijt_n, "ijtimoiy_pct": pct(ijt_n, jami),
        "kutmoqda": DaftarTavsiya.objects.filter(fuqaro__in=qs, holat="kutilmoqda").count(),
        "tasdiq_pct": pct(ijtimoiy.filter(murojaatlar__holat="hal").distinct().count(), ijt_n),
        "toifalar": toifalar, "td": toifalar[0],
        "yangi_oy": yangi_oy, "oylik_spark": oylik[-6:],
        "jins_e": jins_e, "jins_a": jins_a, "jins_e_pct": pct(jins_e, jins_e + jins_a), "yosh_nomalum": yosh_nomalum,
        "murojaat_qilgan": murojaat_qilgan, "murojaat_pct": pct(murojaat_qilgan, jami),
        "voronka": voronka,
        "ijt_jami": ijt_jami, "ijt_hal_pct": pct(ijt_hal, ijt_jami), "boshqa_hal_pct": boshqa_hal_pct,
        "mahallalar": mahallalar, "mah_tanlov": mah_tanlov,
        "mahalla_royxat": Mahalla.objects.all() if u.is_admin else None,
        "chart": chart,
    }
    return render(request, "core/aholi.html", ctx)



def yettilik(request):
    """«Kimga murojaat qilaman?» — yettilik a'zolari, vazifalari va mahalladagi xodimlar."""
    xodimlar = {}
    mahalla = None
    u = request.user
    if u.is_authenticated and u.mahalla_id:
        mahalla = u.mahalla
        xodimlar = {x.lavozim: x for x in User.objects.filter(rol=User.Rol.XODIM, mahalla=mahalla, is_active=True)}
    rollar = []
    for r in yt.ROL_TARTIB:
        d = dict(yt.ROLLAR[r])
        d["key"] = r
        d["xodim"] = xodimlar.get(r)
        d["masala_kalitlar"] = yt.rol_masalalari(r)
        rollar.append(d)
    return render(request, "core/yettilik.html", {
        "rollar": rollar, "mahalla": mahalla, "manbalar": yt.MANBALAR,
        "umumiy_soni": yt.UMUMIY_VAZIFALAR_SONI, "statistika_matn": yt.STATISTIKA_MATN,
    })


def _oy_boshi(d):
    return d.replace(day=1)


@xodim_required
def kpi(request):
    """Yettilik a'zolari samaradorligi: 80% tizim ko'rsatkichlari + 20% rais bahosi."""
    u = request.user
    bugun = timezone.localdate()
    oylar = []
    d = _oy_boshi(bugun)
    for _ in range(6):
        oylar.append(d)
        d = _oy_boshi(d - timedelta(days=1))
    try:
        oy = date.fromisoformat(request.GET.get("oy", "") + "-01") if request.GET.get("oy") else oylar[0]
    except ValueError:
        oy = oylar[0]
    oy = _oy_boshi(oy)
    keyingi = _oy_boshi(oy + timedelta(days=32))

    if u.is_admin:
        mahalla = Mahalla.objects.filter(pk=request.GET.get("mahalla") or 0).first() or Mahalla.objects.filter(aholi__rol=User.Rol.XODIM).distinct().first()
    else:
        mahalla = u.mahalla
    rais_mi = u.is_admin or u.lavozim == "rais"
    azolar = User.objects.filter(rol=User.Rol.XODIM, mahalla=mahalla, is_active=True) if mahalla else User.objects.none()
    if not rais_mi:
        azolar = azolar.filter(pk=u.pk)

    if request.method == "POST" and rais_mi:
        saqlandi = 0
        for x in azolar.exclude(lavozim="rais"):
            raw = request.POST.get(f"ball-{x.pk}", "").strip()
            izoh = request.POST.get(f"izoh-{x.pk}", "").strip()[:300]
            if raw == "":
                continue
            if not raw.isdigit() or not 0 <= int(raw) <= yt.KPI_RAIS_MAX:
                messages.error(request, f"{x.fio}: ball 0 dan {yt.KPI_RAIS_MAX} gacha butun son bo'lishi kerak.")
                continue
            KpiBaho.objects.update_or_create(xodim=x, oy=oy, defaults={"ball": int(raw), "izoh": izoh, "baholovchi": u})
            saqlandi += 1
        if saqlandi:
            messages.success(request, f"{saqlandi} ta a'zoning {oy:%m.%Y} oyi bahosi saqlandi.")
        return redirect(f"{request.path}?oy={oy:%Y-%m}" + (f"&mahalla={mahalla.pk}" if u.is_admin and mahalla else ""))

    baholar = {b.xodim_id: b for b in KpiBaho.objects.filter(oy=oy, xodim__in=azolar)}
    tartib = {r: i for i, r in enumerate(yt.ROL_TARTIB)}
    rows = []
    azolar = list(azolar)
    # a'zo boshiga 6 ta so'rov o'rniga: oy murojaatlari va ko'rilgan arizalar bitta-bitta so'rovda
    davr_m = {}
    for m in (Murojaat.objects.filter(yaratilgan__date__gte=oy, yaratilgan__date__lt=keyingi, masul__in=azolar)
              .only("masul_id", "holat", "yaratilgan", "hal_qilingan", "nazorat_muddati")):
        davr_m.setdefault(m.masul_id, []).append(m)
    kredit_n = dict(KreditAriza.objects.filter(korib_chiqdi__in=azolar, yangilangan__date__gte=oy, yangilangan__date__lt=keyingi)
                    .values_list("korib_chiqdi").annotate(n=Count("id")))
    for x in sorted(azolar, key=lambda a: tartib.get(a.lavozim, 99)):
        q = davr_m.get(x.pk, [])
        jami = len(q)
        hal_q = [m for m in q if m.holat == "hal" and m.hal_qilingan]
        hal = len(hal_q)
        ort = round(sum((m.hal_qilingan - m.yaratilgan).total_seconds() for m in hal_q) / hal / 86400, 1) if hal else None
        otgan = sum(1 for m in q if m.muddatida_emas)
        tizim = yt.kpi_tizim_ball(jami, hal, ort, otgan)
        b = baholar.get(x.id)
        rais_ball = b.ball if b else None
        jami_ball = None if tizim is None else round(tizim + (rais_ball or 0), 1)
        rows.append({
            "x": x, "rol": yt.ROLLAR.get(x.lavozim, {}).get("nomi", ""), "jami": jami, "hal": hal,
            "hal_pct": round(hal / jami * 100) if jami else None, "ort": ort, "otgan": otgan,
            "kredit": kredit_n.get(x.pk, 0),
            "tizim": tizim, "baho": b, "rais_ball": rais_ball, "jami_ball": jami_ball,
            "baholanadi": x.lavozim != "rais",
        })
    return render(request, "core/kpi.html", {
        "rows": rows, "oy": oy, "oylar": oylar, "mahalla": mahalla, "rais_mi": rais_mi,
        "mahallalar": Mahalla.objects.all() if u.is_admin else None,
        "norma": yt.KPI_NORMA_KUN, "rais_max": yt.KPI_RAIS_MAX, "tizim_max": yt.KPI_TIZIM_MAX,
        "chart": {"labels": [r["rol"] for r in rows], "tizim": [r["tizim"] or 0 for r in rows], "rais": [r["rais_ball"] or 0 for r in rows]},
    })
