
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Case, Count, IntegerField, Q, When
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core import jurnal, rejali

from core import yettilik as yt
from core.utils import murojaat_scope, xodim_required

from hujjat.views import blok

from . import services
from .forms import IzohForm, MurojaatForm, UzaytirishForm, XodimMurojaatForm
from .models import Harakat, Murojaat


def _korish_mumkin(user, m):
    return m.korish_mumkin(user)


@login_required
def mening(request):
    qs = request.user.murojaatlar.select_related("mahalla", "masul")
    return render(request, "murojaat/mening.html", {"murojaatlar": qs})


@login_required
def yangi(request):
    if not request.user.mahalla_id:
        messages.error(request, "Murojaat yuborish uchun profilingizda mahallani tanlang.")
        return redirect("profil")
    u = request.user
    initial = {"kategoriya": request.GET.get("k")} if request.GET.get("k") in yt.MASALALAR else None
    initial = dict(initial or {})
    if u.mahalla_id:
        k = services.kocha_aniqla(u.mahalla_id, u.manzil)
        if k:
            initial["kocha"] = k.pk
    form = MurojaatForm(request.POST or None, request.FILES or None, initial=initial, mahalla=u.mahalla)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            m, masul, lav, sabab = services.yarat(u, d["kategoriya"], d["sarlavha"], d["matn"], d.get("manzil", ""),
                                                  d.get("ustuvorlik") or 2, rasm=d.get("rasm") or None,
                                                  lat=d.get("lat"), lon=d.get("lon"), tasir_oila=d.get("tasir_oila") or 1,
                                                  turi=d.get("turi") or "ariza", kocha=d.get("kocha"),
                                                  kichik_masala=d.get("kichik_masala") or "", xavfli=d.get("xavfli"))
        except services.KunlikChegara:
            messages.error(request, "Bugun yuborish mumkin bo'lgan murojaatlar soniga yetdingiz. Ertaga qayta urinib ko'ring. "
                                    "Hayot uchun xavfli holatda «Hayot yoki sog'liq uchun xavfli» belgisini qo'ying yoki 112 ga qo'ng'iroq qiling.")
            return redirect("murojaat:mening")
        msg = (f"{m.raqam} raqamli murojaatingiz qabul qilindi va {yt.ROLLAR[lav]['nomi'].lower()}ga yo'naltirildi. "
               f"Ko'rib chiqish muddati — {m.nazorat_muddati:%d.%m.%Y}.")
        if m.birgalikda:
            msg += " Bu masala bo'yicha qaror yettilikning birgalikdagi majlisida qabul qilinadi."
        messages.success(request, msg)
        if services.fuqaroga_taklif(m):
            return redirect("murojaat:oxshash", pk=m.pk)
        return redirect(m)
    # Har bir masala bu fuqaro uchun qaysi a'zoga borishi (jins va yoshga qarab aniqlashtiriladi)
    xodimlar = {x.lavozim: x for x in u.mahalla.aholi.filter(rol="xodim")} if u.mahalla_id else {}
    yonaltirish = {}
    for k in yt.MASALALAR:
        lav, sabab = yt.masul_lavozim(k, u)
        x = xodimlar.get(lav)
        yonaltirish[k] = {"rol": yt.ROLLAR[lav]["nomi"], "xodim": x.fio if x else "", "sabab": sabab,
                          "birgalikda": k in yt.BIRGALIKDA, "maxfiy": k in yt.MAXFIY}
    tanlangan = form["kategoriya"].value() or ""
    qidiruv = [{"k": k, "n": v[0], "r": v[1], "rn": yonaltirish[k]["rol"], "m": v[4], "w": yt.KALIT_SOZLAR.get(k, "")}
               for k, v in yt.MASALALAR.items()]
    guruhlar = [(r, info, mas, xodimlar.get(r)) for r, info, mas in yt.guruhlangan()]
    return render(request, "murojaat/yangi.html", {
        "form": form, "guruhlar": guruhlar, "yonaltirish": yonaltirish, "tanlangan": tanlangan,
        "tanlangan_rol": yt.MASALALAR.get(tanlangan, ("", ""))[1], "qidiruv": qidiruv,
    })


@login_required
def oxshash(request, pk):
    """Fuqaro yangi murojaat yuborgach: «shu muammo bo'yicha murojaat bor, qo'shilasizmi?».

    Fuqaroga boshqa murojaatchining ismi, matni va manzili ko'rsatilmaydi — faqat masala, qisqa nomi,
    masofa, holati va necha kishi qo'shilgani.
    """
    m = get_object_or_404(Murojaat, pk=pk, muallif=request.user)
    takliflar = services.fuqaroga_taklif(m)
    if not takliflar:
        return redirect(m)
    if request.method == "POST":
        tanlov = request.POST.get("asosiy", "")
        if tanlov == "alohida":
            messages.info(request, "Murojaatingiz alohida ko'rib chiqiladi.")
            return redirect(m)
        asosiy = next((x for _, _, x in takliflar if str(x.pk) == tanlov), None)
        if asosiy is None:  # ro'yxatda yo'q pk — boshqa murojaatga ulanib bo'lmaydi
            raise Http404
        services.birlashtir(asosiy, m, request.user)
        messages.success(request, f"Murojaatingiz {asosiy.raqam} murojaatiga qo'shildi. Muammo hal bo'lganda sizga ham xabar beriladi.")
        return redirect(m)
    return render(request, "murojaat/oxshash.html", {"m": m, "takliflar": takliflar})


def _asosiyni_tanla(a, b):
    """Ikki murojaatdan qaysi biri asosiy bo'ladi: dublikati ko'prog'i, teng bo'lsa — eskirog'i."""
    ka, kb = a.dublikatlar.count(), b.dublikatlar.count()
    if ka != kb:
        return (a, b) if ka > kb else (b, a)
    return (a, b) if a.yaratilgan <= b.yaratilgan else (b, a)


@login_required
@login_required
def rasm(request, pk):
    """Murojaat rasmi faqat murojaatni ko'rish huquqi borlarga beriladi (to'g'ridan-to'g'ri havola ishlamaydi)."""
    from core.fayl_berish import ber

    m = get_object_or_404(Murojaat.objects.select_related("muallif"), pk=pk)
    if not m.rasm or not _korish_mumkin(request.user, m):
        raise Http404
    if m.maxfiy:
        jurnal.yoz(request, "korish", m, fuqaro=m.muallif, nomi=f"Maxfiy murojaat rasmi {m.raqam}")
    return ber(m.rasm)


def detail(request, pk):
    m = get_object_or_404(Murojaat.objects.select_related("muallif", "mahalla", "masul"), pk=pk)
    u = request.user
    if not _korish_mumkin(u, m):
        raise Http404
    if request.method == "GET":
        jurnal.yoz(request, "korish", m, fuqaro=m.muallif, nomi=f"Murojaat {m.raqam}")
    xodim_form = None
    izoh_form = IzohForm()
    xodim_mumkin = u.is_xodim and m.korish_mumkin(u) and m.muallif_id != u.id
    birlashtira = xodim_mumkin and services.birlashtira_oladi(u, m.asosiy or m)
    if m.asosiy_id:
        xodim_mumkin = False  # dublikat holati asosiy murojaat orqali boshqariladi
    if xodim_mumkin:
        xodim_form = XodimMurojaatForm(instance=m, mahalla=m.mahalla)
    uzaytirish_form = UzaytirishForm() if xodim_mumkin and m.ochiq and not m.uzaytirilgan else None

    if request.method == "POST":
        amal = request.POST.get("amal")
        if amal == "xodim" and xodim_mumkin:
            eski = m.holat
            eski_masul, eski_yuqori = m.masul_id, m.yuqori_organ
            xodim_form = XodimMurojaatForm(request.POST, instance=m, mahalla=m.mahalla)
            if xodim_form.is_valid():
                m = xodim_form.save(commit=False)
                if m.masul_id != eski_masul and m.masul:
                    m.yonaltirilgan = m.masul.lavozim
                    Harakat.objects.create(murojaat=m, muallif=u, matn=f"Qayta yo'naltirildi: {m.masul.get_lavozim_display()} ({m.masul.fio})")
                if m.yuqori_organ != eski_yuqori:
                    m.yuqori_vaqt = timezone.now() if m.yuqori_organ else None
                    if m.yuqori_organ:
                        Harakat.objects.create(murojaat=m, muallif=u, matn=f"Mahalla darajasida hal bo'lmagani uchun yuborildi: {m.get_yuqori_organ_display()}"
                                               + (f" (raqam: {m.tashqi_raqam})" if m.tashqi_raqam else ""))
                yangi = m.holat
                m.holat = eski
                services._holat_qoy(m, yangi)
                m.save()
                izoh = xodim_form.cleaned_data.get("izoh", "")
                if eski != m.holat or izoh:
                    Harakat.objects.create(murojaat=m, muallif=u, eski_holat=eski,
                                           yangi_holat=m.holat if eski != m.holat else "", matn=izoh)
                if eski != m.holat:
                    services.dublikatlarga_tarqat(m, u, izoh)
                if m.masul_id != eski_masul:
                    m.dublikatlar.update(masul=m.masul, yonaltirilgan=m.yonaltirilgan)
                m.ball_yangila()
                services.nomzod_hisobla(m)   # masala/xavf/holat o'zgargan bo'lishi mumkin — dublikat juftliklari yangilanadi
                messages.success(request, "Murojaat yangilandi." + (f" {m.dublikatlar.count()} ta birlashtirilgan murojaat ham yangilandi." if eski != m.holat and m.dublikatlar.exists() else ""))
                return redirect(m)
        elif amal == "birlashtir" and birlashtira and not m.asosiy_id:
            boshqa = murojaat_scope(u, Murojaat.objects.filter(pk=request.POST.get("boshqa") or 0, asosiy__isnull=True)).first()
            if boshqa is None or boshqa.pk == m.pk or not boshqa.korish_mumkin(u):
                raise Http404
            asosiy, d = _asosiyni_tanla(m, boshqa)
            if services.birlashtira_oladi(u, asosiy) and services.birlashtir(asosiy, d, u):
                messages.success(request, f"{d.raqam} murojaati {asosiy.raqam} ga birlashtirildi.")
                return redirect(asosiy)
            messages.error(request, "Bu murojaatlarni birlashtirib bo'lmaydi.")
            return redirect(m)
        elif amal == "ajrat" and birlashtira:
            bola = m if m.asosiy_id else m.dublikatlar.filter(pk=request.POST.get("bola") or 0).first()
            if bola is None:
                raise Http404
            services.ajrat(bola, u)
            messages.success(request, f"{bola.raqam} alohida murojaat sifatida qaytarildi.")
            return redirect(m)
        elif amal == "uzaytir" and uzaytirish_form is not None:
            uzaytirish_form = UzaytirishForm(request.POST)
            if uzaytirish_form.is_valid() and services.uzaytir(m, u, uzaytirish_form.cleaned_data["kun"], uzaytirish_form.cleaned_data["sabab"]):
                m.refresh_from_db()
                messages.success(request, f"Muddat {m.nazorat_muddati:%d.%m.%Y} gacha uzaytirildi, murojaatchiga xabar berildi.")
                return redirect(m)
        elif amal == "baho" and m.muallif_id == u.id:
            hal = request.POST.get("hal") == "1"
            if services.fuqaro_baho(m, u, hal, request.POST.get("izoh", "")):
                m.refresh_from_db()
                if hal:
                    messages.success(request, "Rahmat! Muammo hal bo'lgani qayd etildi.")
                else:
                    messages.info(request, f"Murojaat qayta ochildi va {m.nazorat_muddati:%d.%m.%Y} gacha qayta ko'rib chiqiladi.")
            else:
                messages.error(request, "Bahoni qabul qilib bo'lmadi.")
            return redirect(m)
        elif amal == "izoh":
            izoh_form = IzohForm(request.POST)
            if izoh_form.is_valid():
                Harakat.objects.create(murojaat=m, muallif=u, matn=izoh_form.cleaned_data["matn"])
                messages.success(request, "Izoh qo'shildi.")
                return redirect(m)

    oxshash_ruyxat, qoshni_ruyxat = [], []
    if u.is_xodim and m.korish_mumkin(u) and not m.asosiy_id and m.ochiq:
        qs = murojaat_scope(u, services.nomzodlar_qs_scope(u))
        oxshash_ruyxat = services.oxshashlar(m, n=5, qs=qs)
        qoshni_ruyxat = services.oxshashlar(m, n=5, qoshni=True)   # faqat raqam, masala, mahalla, holat ko'rsatiladi
    ctx = {
        "m": m,
        "dublikatlar": m.dublikatlar.select_related("muallif") if u.is_xodim else m.dublikatlar.none(),
        "dublikat_soni": m.dublikatlar.count(),
        "oxshash_ruyxat": oxshash_ruyxat, "qoshni_ruyxat": qoshni_ruyxat,
        "birlashtira": birlashtira,
        "asosiy_korinadi": bool(m.asosiy_id and m.asosiy.korish_mumkin(u)),
        "ball": m.ball_hisobla() if u.is_xodim else None,
        "uzaytirish_form": uzaytirish_form,
        "jamoaviy": m.jamoaviy_tasdiq() if (u.is_xodim and not m.asosiy_id and m.holat == "hal" and m.dublikatlar.exists()) else None,
        "harakatlar": m.harakatlar.select_related("muallif"),
        "xodim_form": xodim_form,
        "izoh_form": izoh_form,
        **blok(request, m.hujjatlar.all(), ("murojaat", m.pk), "Ilova qilingan hujjatlar"),
    }
    return render(request, "murojaat/detail.html", ctx)


@xodim_required
def boshqaruv(request):
    rejali.kafolat("muddat_nazorati")  # odatda ishchi bajaradi; 2 soatdan beri bajarilmagan bo'lsa — shu yerda
    hammasi = murojaat_scope(request.user, Murojaat.objects.all())
    services.ballarni_yangila(hammasi)
    qs = hammasi.select_related("muallif", "mahalla", "masul", "asosiy").annotate(dub_soni=Count("dublikatlar"))
    f = {k: request.GET.get(k, "") for k in ("q", "kategoriya", "holat", "azo", "masul", "tartib", "belgi", "daraja", "dublikat")}
    if f["dublikat"] != "1":
        qs = qs.filter(asosiy__isnull=True)  # birlashtirilganlar asosiy murojaat ichida ko'rinadi
    if f["q"]:
        q = f["q"]
        qs = qs.filter(Q(sarlavha__icontains=q) | Q(manzil__icontains=q) | Q(muallif__last_name__icontains=q) | Q(matn__icontains=q))
    if f["kategoriya"]:
        qs = qs.filter(kategoriya=f["kategoriya"])
    if f["holat"] == "ochiq":
        qs = qs.exclude(holat__in=["hal", "rad"])
    elif f["holat"]:
        qs = qs.filter(holat=f["holat"])
    if f["azo"] in yt.ROLLAR:
        qs = qs.filter(yonaltirilgan=f["azo"])
    if f["belgi"] == "birgalikda":
        qs = qs.filter(birgalikda=True)
    elif f["belgi"] == "yuqori":
        qs = qs.exclude(yuqori_organ="")
    elif f["belgi"] == "maxfiy":
        qs = qs.filter(maxfiy=True)
    elif f["belgi"] == "muddat":
        qs = qs.exclude(holat__in=["hal", "rad"]).filter(nazorat_muddati__lt=timezone.localdate())
    elif f["belgi"] == "hokimlik":
        qs = qs.exclude(holat__in=["hal", "rad"]).filter(eskalatsiya=2)
    elif f["belgi"] == "qayta":
        qs = qs.filter(qayta_ochilgan__gt=0)
    elif f["belgi"] == "tasdiq":
        qs = qs.filter(holat="hal", fuqaro_baho="")
    elif f["belgi"] == "tashqi":
        qs = qs.exclude(yuqori_organ="")
    if f["masul"] == "men":
        qs = qs.filter(masul=request.user)
    elif f["masul"] == "yoq":
        qs = qs.filter(masul__isnull=True)
    if f["daraja"] in Murojaat.Daraja.values:
        qs = qs.filter(ustuvorlik_daraja=f["daraja"])
    if f["tartib"] == "yangi":
        qs = qs.order_by("-yaratilgan")
    elif f["tartib"] == "ustuvorlik":
        qs = qs.order_by("-ustuvorlik", "-yaratilgan")
    else:  # standart: ustuvorlik bali bo'yicha, ochiqlar oldinda
        qs = qs.annotate(yopiq=Case(When(holat__in=["hal", "rad"], then=1), default=0, output_field=IntegerField())
                         ).order_by("yopiq", "-ustuvorlik_bali", "yaratilgan")
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "murojaat/boshqaruv.html", {
        "page": page, "f": f, "params": params.urlencode(),
        "guruhlar": yt.guruhlangan(), "holatlar": Murojaat.Holat.choices, "rollar": [(r, yt.ROLLAR[r]["nomi"]) for r in yt.ROL_TARTIB],
        "darajalar": Murojaat.Daraja.choices,
        "guruh_soni": len(services.guruhlar(services.nomzodlar_qs_scope(request.user))),
    })


@xodim_required
def dublikatlar(request):
    """O'xshash, hali birlashtirilmagan murojaatlar guruhlari — bir tugma bilan birlashtirish."""
    u = request.user
    nomzod = services.nomzodlar_qs_scope(u).select_related("muallif", "masul")
    if request.method == "POST":
        asosiy = nomzod.filter(pk=request.POST.get("asosiy") or 0).first()
        azolar = list(nomzod.filter(pk__in=request.POST.getlist("azo")).exclude(pk=asosiy.pk if asosiy else 0))
        if asosiy is None or not azolar:
            messages.error(request, "Asosiy murojaatni va kamida bitta murojaatni tanlang.")
            return redirect("murojaat:dublikatlar")
        if not services.birlashtira_oladi(u, asosiy):
            messages.error(request, "Bu qarorni rais yoki asosiy murojaatning mas'uli qabul qiladi.")
            return redirect("murojaat:dublikatlar")
        if request.POST.get("amal") == "rad":
            n = services.rad_et(asosiy, azolar, u)
            messages.success(request, f"{n} ta murojaat «dublikat emas» deb belgilandi — ular endi alohida ko'rib chiqiladi.")
            return redirect("murojaat:dublikatlar")
        n = sum(services.birlashtir(asosiy, d, u) for d in azolar)
        messages.success(request, f"{n} ta murojaat {asosiy.raqam} ga birlashtirildi.")
        return redirect("murojaat:dublikatlar")
    # ustuvorlik ballari va dublikat juftliklari oldindan hisoblangan (ishchi / murojaat yaratilganda)
    gr = services.guruhlar(nomzod)
    for g in gr:
        g["ruxsat"] = services.birlashtira_oladi(u, g["asosiy"])
    return render(request, "murojaat/dublikatlar.html", {"guruhlar": gr, "kun": services.dub.KUN,
                                                         "chegara": int(services.dub.CHEGARA * 100)})
