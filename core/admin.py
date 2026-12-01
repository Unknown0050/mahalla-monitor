from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.models import Group
from django.db.models import Count, Q, Sum
from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import RelatedDropdownFilter
from unfold.decorators import display

from .models import InfraHolat, KpiBaho, Kocha, Mahalla

admin.site.site_header = "Mahalla Monitor"
admin.site.site_title = "Mahalla Monitor"
admin.site.index_title = "Bosh sahifa"

BAHO_RANG = {"yaxshi": "success", "qoniqarli": "info", "yomon": "warning", "yoq": "danger"}

admin.site.unregister(Group)


def _admin_kirish(request, extra_context=None):
    """/admin/login/ orqali ikki bosqichli kirishni chetlab o'tib bo'lmasin — xodim kirish sahifasiga yo'naltiramiz."""
    from django.shortcuts import redirect
    from django.urls import reverse
    from django.utils.http import url_has_allowed_host_and_scheme, urlencode

    if request.user.is_active and request.user.is_staff:
        return redirect("admin:index")
    nxt = request.GET.get("next") or reverse("admin:index")
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        nxt = reverse("admin:index")
    return redirect(reverse("xodim_login") + "?" + urlencode({"next": nxt}))


admin.site.login = _admin_kirish


@admin.register(Group)
class GuruhAdmin(BaseGroupAdmin, ModelAdmin):
    pass


@admin.register(Mahalla)
class MahallaAdmin(ModelAdmin):
    list_display = ("mahalla", "aholi_soni", "ochiq", "kocha_soni", "telefon")
    list_filter = ("viloyat", "tuman")
    search_fields = ("nomi", "tuman")
    fieldsets = ((None, {"fields": ("nomi", ("tuman", "viloyat"), "manzil", "telefon")}),)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _aholi=Count("aholi", filter=Q(aholi__rol="fuqaro"), distinct=True),
            _ochiq=Count("murojaatlar", filter=Q(murojaatlar__asosiy__isnull=True) & ~Q(murojaatlar__holat__in=["hal", "rad"]), distinct=True),
            _kocha=Count("kochalar", distinct=True),
        )

    @display(description="Mahalla", header=True, ordering="nomi")
    def mahalla(self, obj):
        return [obj.nomi, f"{obj.tuman}, {obj.viloyat}"]

    @display(description="Ro'yxatdagi fuqarolar", ordering="_aholi")
    def aholi_soni(self, obj):
        return obj._aholi

    @display(description="Ochiq murojaatlar", ordering="_ochiq", label={"bor": "warning", "yoq": "success"})
    def ochiq(self, obj):
        return ("bor" if obj._ochiq else "yoq"), obj._ochiq

    @display(description="Ko'chalar", ordering="_kocha")
    def kocha_soni(self, obj):
        return obj._kocha


class InfraHolatInline(TabularInline):
    model = InfraHolat
    extra = 0
    fields = ("xizmat", "qamrov", "baho", "izoh", "yangilangan")
    readonly_fields = ("yangilangan",)
    verbose_name_plural = "Xizmatlar holati (infratuzilma pasporti)"


@admin.register(Kocha)
class KochaAdmin(ModelAdmin):
    list_display = ("nomi", "mahalla_nomi", "xonadon", "aholi", "qamrov_belgi", "yomon_belgi")
    list_filter = (("mahalla", RelatedDropdownFilter),)
    list_filter_submit = True
    search_fields = ("nomi", "mahalla__nomi")
    list_select_related = ("mahalla",)
    inlines = [InfraHolatInline]
    fieldsets = ((None, {"fields": (("mahalla", "nomi"), ("xonadon", "aholi"), ("lat", "lon"))}),)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _qamrov=Sum("holatlar__qamrov"), _xizmat=Count("holatlar"),
            _yomon=Count("holatlar", filter=Q(holatlar__baho__in=["yomon", "yoq"])),
        )

    @display(description="Mahalla", ordering="mahalla__nomi")
    def mahalla_nomi(self, obj):
        return obj.mahalla.nomi

    @display(description="O'rtacha qamrov", label={"yaxshi": "success", "orta": "warning", "past": "danger", "yoq": ""})
    def qamrov_belgi(self, obj):
        if not obj._xizmat or not obj.xonadon:
            return "yoq", "ma'lumot yo'q"
        f = round(100 * (obj._qamrov or 0) / (obj._xizmat * obj.xonadon))
        return ("yaxshi" if f >= 90 else "orta" if f >= 60 else "past"), f"{f}%"

    @display(description="Yomon xizmatlar", ordering="_yomon", label={"bor": "danger", "yoq": ""})
    def yomon_belgi(self, obj):
        return ("bor" if obj._yomon else "yoq"), obj._yomon


@admin.register(KpiBaho)
class KpiBahoAdmin(ModelAdmin):
    list_display = ("xodim", "oy", "ball_belgi", "baholovchi", "vaqt")
    list_filter = ("oy",)
    list_select_related = ("xodim", "baholovchi")
    autocomplete_fields = ("xodim", "baholovchi")
    search_fields = ("xodim__last_name", "xodim__first_name")

    @display(description="Rais bahosi", ordering="ball", label={"y": "success", "o": "warning", "p": "danger"})
    def ball_belgi(self, obj):
        return ("y" if obj.ball >= 16 else "o" if obj.ball >= 10 else "p"), f"{obj.ball} / 20"


# ---------------------------------------------------------------- Tizim: kalendar, rejali vazifalar
from .models import IshKalendari, RejaliVazifa  # noqa: E402


@admin.register(IshKalendari)
class IshKalendariAdmin(ModelAdmin):
    list_display = ("sana", "hafta_kuni", "tur_belgi", "izoh")
    list_filter = ("tur",)
    search_fields = ("izoh",)
    date_hierarchy = "sana"
    list_per_page = 50

    @display(description="Hafta kuni")
    def hafta_kuni(self, obj):
        return ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"][obj.sana.weekday()]

    @display(description="Turi", label={"Dam olish": "info", "Ish kuni": "warning"})
    def tur_belgi(self, obj):
        return "Dam olish" if obj.tur == "dam" else "Ish kuni"


@admin.register(RejaliVazifa)
class RejaliVazifaAdmin(ModelAdmin):
    list_display = ("nomi", "oxirgi_muvaffaqiyat", "natija", "holat_belgi")
    readonly_fields = [f.name for f in RejaliVazifa._meta.fields]
    actions = ["hozir_bajar"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @display(description="Holat", label={"OK": "success", "Xato": "danger", "—": "info"})
    def holat_belgi(self, obj):
        if obj.oxirgi_xato and (not obj.oxirgi_muvaffaqiyat or obj.oxirgi_xato > obj.oxirgi_muvaffaqiyat):
            return "Xato"
        return "OK" if obj.oxirgi_muvaffaqiyat else "—"

    @admin.action(description="Tanlangan vazifalarni hozir bajarish")
    def hozir_bajar(self, request, queryset):
        from . import rejali

        for v in queryset:
            if v.nomi in rejali.VAZIFALAR:
                ok = rejali.bajar_bitta(v.nomi)
                self.message_user(request, f"{v.nomi}: {'bajarildi' if ok else 'xato — tafsilot yozuvda'}")


from .models import KorishJurnali  # noqa: E402


@admin.register(KorishJurnali)
class KorishJurnaliAdmin(ModelAdmin):
    """O'zgartirib ham, o'chirib ham bo'lmaydi (eskirganlari JURNAL_SAQLASH_KUN dan keyin avtomatik o'chadi)."""

    list_display = ("vaqt", "kim_nomi", "lavozim", "amal_belgi", "obyekt_nomi", "fuqaro", "ip")
    list_filter = ("amal", "lavozim", ("vaqt", admin.DateFieldListFilter))
    search_fields = ("kim_nomi", "obyekt_nomi", "fuqaro__last_name", "fuqaro__first_name", "fuqaro__username", "ip")
    date_hierarchy = "vaqt"
    list_select_related = ("fuqaro",)
    readonly_fields = [f.name for f in KorishJurnali._meta.fields]
    list_per_page = 50

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @display(description="Amal", label={"Ko'rdi": "info", "Yuklab oldi": "warning", "Eksport qildi": "danger", "Tahrirladi": "success"})
    def amal_belgi(self, obj):
        return obj.get_amal_display()
