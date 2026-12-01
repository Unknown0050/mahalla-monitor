from django.contrib import messages
from core import jurnal
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from core.utils import mahalla_scope, xodim_required

from hujjat.views import blok

from .forms import ArizaForm, XodimArizaForm
from .models import ArizaHarakat, KreditAriza, KreditDastur


@login_required
def dasturlar(request):
    qs = KreditDastur.objects.filter(faol=True)
    maqsad = request.GET.get("maqsad", "")
    if maqsad:
        qs = qs.filter(maqsad=maqsad)
    items = []
    for d in qs:
        mos, izoh = d.mosligi(request.user)
        items.append({"d": d, "mos": mos, "izoh": izoh, "tolov": d.tolov()})
    if request.GET.get("faqat_mos") and request.user.is_authenticated:
        items = [i for i in items if i["mos"]]
    items.sort(key=lambda i: (not i["mos"], i["d"].foiz))
    return render(request, "kredit/dasturlar.html", {"items": items, "maqsadlar": KreditDastur.Maqsad.choices, "maqsad": maqsad, "faqat_mos": bool(request.GET.get("faqat_mos"))})


@login_required
def dastur(request, pk):
    d = get_object_or_404(KreditDastur, pk=pk, faol=True)
    mos, izoh = d.mosligi(request.user)
    mavjud = None
    if request.user.is_authenticated:
        mavjud = request.user.kredit_arizalari.filter(dastur=d).exclude(holat__in=["rad", "berildi"]).first()
    return render(request, "kredit/dastur.html", {"d": d, "mos": mos, "izoh": izoh, "tolov": d.tolov(), "mavjud": mavjud})


@login_required
def ariza_yangi(request, pk):
    d = get_object_or_404(KreditDastur, pk=pk, faol=True)
    u = request.user
    if u.is_xodim:
        messages.error(request, "Ariza fuqaro hisobidan beriladi.")
        return redirect(d)
    mos, izoh = d.mosligi(u)
    if not mos:
        messages.error(request, izoh)
        return redirect(d)
    if not u.mahalla_id:
        messages.error(request, "Ariza berish uchun profilingizda mahallani tanlang.")
        return redirect("profil")
    mavjud = u.kredit_arizalari.filter(dastur=d).exclude(holat__in=["rad", "berildi"]).first()
    if mavjud:
        messages.info(request, "Bu dastur bo'yicha arizangiz allaqachon ko'rib chiqilmoqda.")
        return redirect(mavjud)
    form = ArizaForm(request.POST or None, dastur=d, initial={"summa": int(d.min_summa), "muddat_oy": d.muddat_oy, "ish_orni": 1})
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.fuqaro = u
        a.dastur = d
        a.save()
        ArizaHarakat.objects.create(ariza=a, muallif=u, yangi_holat=a.holat, matn="Ariza yuborildi")
        messages.success(request, f"{a.raqam} raqamli arizangiz mahalla yettiligiga yuborildi. Endi kerakli hujjatlarni (pasport, daftar ma'lumotnomasi, biznes reja) shu sahifaga yuklang.")
        return redirect(a.get_absolute_url() + "?hujjat=1")
    return render(request, "kredit/ariza_yangi.html", {"d": d, "form": form, "izoh": izoh})


@login_required
def arizalarim(request):
    return render(request, "kredit/arizalarim.html", {"arizalar": request.user.kredit_arizalari.select_related("dastur")})


@login_required
def ariza(request, pk):
    a = get_object_or_404(KreditAriza.objects.select_related("dastur", "fuqaro", "fuqaro__mahalla", "korib_chiqdi"), pk=pk)
    u = request.user
    xodim_mumkin = u.is_xodim and (u.is_admin or u.mahalla_id == a.fuqaro.mahalla_id)
    if a.fuqaro_id != u.id and not xodim_mumkin:
        raise Http404
    if request.method == "GET":
        jurnal.yoz(request, "korish", a, fuqaro=a.fuqaro, nomi=f"Kredit arizasi #{a.pk}")
    form = None
    if xodim_mumkin:
        form = XodimArizaForm(request.POST or None, instance=a)
        if request.method == "POST" and form.is_valid():
            eski = KreditAriza.objects.get(pk=a.pk).holat
            a = form.save(commit=False)
            a.korib_chiqdi = u
            a.save()
            ArizaHarakat.objects.create(ariza=a, muallif=u, yangi_holat=a.holat if a.holat != eski else "", matn=a.yettilik_xulosasi if a.holat != eski else "Xulosa yangilandi")
            messages.success(request, "Ariza yangilandi.")
            return redirect(a)
    return render(request, "kredit/ariza.html", {
        "a": a, "form": form, "tolov": a.tolov, "harakatlar": a.harakatlar.select_related("muallif"),
        **blok(request, a.hujjatlar.all(), ("ariza", a.pk), "Ariza hujjatlari"),
        "open_upload": request.GET.get("hujjat") == "1",
    })


@xodim_required
def arizalar(request):
    qs = mahalla_scope(request.user, KreditAriza.objects.select_related("fuqaro", "dastur"), "fuqaro__mahalla")
    holat = request.GET.get("holat", "")
    if holat:
        qs = qs.filter(holat=holat)
    return render(request, "kredit/arizalar.html", {"arizalar": qs, "holat": holat, "holatlar": KreditAriza.Holat.choices})
