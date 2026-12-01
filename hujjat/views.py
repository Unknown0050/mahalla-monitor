
from core import jurnal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import User
from core.utils import mahalla_scope
from kredit.models import KreditAriza
from murojaat.models import Murojaat

from .forms import HujjatForm
from .models import Hujjat


def blok(request, qs, target, title="Hujjatlar"):
    """Murojaat, ariza va fuqaro sahifalaridagi «Hujjatlar» bloki uchun kontekst."""
    u = request.user
    items = [h for h in qs.select_related("yuklagan", "murojaat", "ariza") if h.korish_mumkin(u)]
    return {
        "hujjat_title": title,
        "hujjatlar": items,
        "hujjat_form": HujjatForm(user=u),
        "hujjat_target": target,
        "user_can_delete": {h.pk for h in items if h.ochirish_mumkin(u)},
    }


def _next(request, default):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return default


@login_required
def reyestr(request):
    u = request.user
    if u.is_xodim:
        qs = mahalla_scope(u, Hujjat.objects.all()).select_related("yuklagan", "fuqaro", "murojaat", "ariza", "mahalla")
    else:
        qs = Hujjat.objects.filter(Q(fuqaro=u) | Q(yuklagan=u) | Q(murojaat__muallif=u) | Q(ariza__fuqaro=u)).filter(Q(ichki=False) | Q(yuklagan=u)).distinct()
        qs = qs.select_related("yuklagan", "murojaat", "ariza")
    f = {k: request.GET.get(k, "") for k in ("q", "tur", "bogliq")}
    if f["q"]:
        qs = qs.filter(Q(nomi__icontains=f["q"]) | Q(asl_nomi__icontains=f["q"]) | Q(izoh__icontains=f["q"]) | Q(fuqaro__last_name__icontains=f["q"]))
    if f["tur"]:
        qs = qs.filter(tur=f["tur"])
    if f["bogliq"] == "mahalla":
        qs = qs.filter(fuqaro__isnull=True, murojaat__isnull=True, ariza__isnull=True)
    elif f["bogliq"] == "fuqaro":
        qs = qs.filter(fuqaro__isnull=False)
    elif f["bogliq"] == "murojaat":
        qs = qs.filter(murojaat__isnull=False)
    elif f["bogliq"] == "ariza":
        qs = qs.filter(ariza__isnull=False)

    form = HujjatForm(request.POST or None, request.FILES or None, user=u, reyestr=True)
    if request.method == "POST":
        mah = u.mahalla
        if form.is_valid():
            h = form.save(commit=False)
            if u.is_xodim:
                h.mahalla = h.fuqaro.mahalla if h.fuqaro_id else mah
            else:
                h.fuqaro = u
                h.mahalla = mah
            if not h.mahalla_id:
                messages.error(request, "Hujjat yuklash uchun profilingizda mahalla tanlangan bo'lishi kerak.")
                return redirect("profil")
            h.save()
            messages.success(request, f"«{h.nomi}» reyestrga yuklandi ({h.raqam}).")
            return redirect("hujjat:reyestr")
    items = [h for h in qs[:300] if h.korish_mumkin(u)]
    return render(request, "hujjat/reyestr.html", {
        "hujjatlar": items, "form": form, "f": f, "turlar": Hujjat.Tur.choices,
        "user_can_delete": {h.pk for h in items if h.ochirish_mumkin(u)},
    })


@login_required
@require_POST
def yuklash(request, turi, pk):
    """Murojaat, kredit arizasi yoki fuqaro kartochkasiga fayl yuklash."""
    u = request.user
    if turi == "murojaat":
        obj = get_object_or_404(Murojaat, pk=pk)
        ruxsat = obj.korish_mumkin(u)
        joy = {"murojaat": obj, "mahalla": obj.mahalla, "fuqaro": None}
    elif turi == "ariza":
        obj = get_object_or_404(KreditAriza.objects.select_related("fuqaro"), pk=pk)
        ruxsat = obj.fuqaro_id == u.id or (u.is_xodim and (u.is_admin or u.mahalla_id == obj.fuqaro.mahalla_id))
        joy = {"ariza": obj, "mahalla": obj.fuqaro.mahalla, "fuqaro": None}
    elif turi == "fuqaro":
        obj = get_object_or_404(User, pk=pk, rol=User.Rol.FUQARO)
        ruxsat = obj.pk == u.id or (u.is_xodim and (u.is_admin or u.mahalla_id == obj.mahalla_id))
        joy = {"fuqaro": obj, "mahalla": obj.mahalla}
    else:
        raise Http404
    if not ruxsat or not joy["mahalla"]:
        raise Http404
    form = HujjatForm(request.POST, request.FILES, user=u)
    if form.is_valid():
        h = form.save(commit=False)
        for k, v in joy.items():
            setattr(h, k, v)
        h.save()
        messages.success(request, f"«{h.nomi}» yuklandi.")
    else:
        errs = "; ".join(e for es in form.errors.values() for e in es)
        messages.error(request, f"Fayl yuklanmadi: {errs}")
    default = obj.get_absolute_url() if hasattr(obj, "get_absolute_url") else "/"
    return redirect(_next(request, default))


@login_required
def yuklab(request, pk):
    h = get_object_or_404(Hujjat.objects.select_related("murojaat", "ariza"), pk=pk)
    if not h.korish_mumkin(request.user):
        raise Http404
    egasi = h.fuqaro or (h.murojaat.muallif if h.murojaat_id else None) or (h.ariza.fuqaro if h.ariza_id else None)
    jurnal.yoz(request, "yuklab", h, fuqaro=egasi, nomi=f"Hujjat {h.raqam}")
    from core.fayl_berish import ber

    inline = h.ext in ("pdf", "jpg", "jpeg", "png") and not request.GET.get("yuklab")
    return ber(h.fayl, nomi=h.asl_nomi or f"{h.raqam}.{h.ext}", inline=inline)


@login_required
@require_POST
def ochirish(request, pk):
    h = get_object_or_404(Hujjat, pk=pk)
    if not h.ochirish_mumkin(request.user):
        raise Http404
    nomi = h.nomi
    h.delete()
    messages.info(request, f"«{nomi}» o'chirildi.")
    return redirect(_next(request, "hujjat:reyestr"))
