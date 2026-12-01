from django.contrib import admin
from core.admin_jurnal import JurnalMixin
from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import ChoicesDropdownFilter, RangeDateFilter, RelatedDropdownFilter
from unfold.decorators import display

from .models import ArizaHarakat, KreditAriza, KreditDastur

ARIZA_RANG = {"yuborildi": "info", "mahallada": "primary", "tavsiya": "warning", "bankda": "warning", "berildi": "success", "rad": "danger"}


@admin.register(KreditDastur)
class KreditDasturAdmin(ModelAdmin):
    list_display = ("dastur", "maqsad", "foiz_belgi", "max_summa", "muddat_oy", "faol", "yangilangan")
    list_filter = ("faol", ("maqsad", ChoicesDropdownFilter), "uchun_temir_daftar", "uchun_yoshlar_daftari", "uchun_ayollar_daftari")
    list_filter_submit = True
    search_fields = ("nomi", "bank")
    fieldsets = (
        ("Dastur", {"classes": ["tab"], "fields": (("nomi", "bank"), "maqsad", "tavsif", "manba_url", ("faol", "yangilangan"))}),
        ("Shartlar", {"classes": ["tab"], "fields": (("min_summa", "max_summa"), ("foiz", "muddat_oy", "imtiyozli_oy"), "taminot", "hujjatlar")}),
        ("Kimlar uchun", {"classes": ["tab"], "fields": (("uchun_temir_daftar", "uchun_yoshlar_daftari"), ("uchun_ayollar_daftari", "uchun_kam_taminlangan"),
                                                          ("hammaga", "yettilik_tavsiyasi"))}),
    )

    @display(description="Dastur", header=True, ordering="nomi")
    def dastur(self, obj):
        return [obj.nomi, obj.bank]

    @display(description="Foiz", ordering="foiz", label=True)
    def foiz_belgi(self, obj):
        return f"{obj.foiz}%"


class ArizaHarakatInline(TabularInline):
    model = ArizaHarakat
    extra = 0
    tab = True
    verbose_name_plural = "Ko'rib chiqish tarixi"
    fields = ("vaqt", "muallif", "yangi_holat", "matn")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(KreditAriza)
class KreditArizaAdmin(JurnalMixin, ModelAdmin):
    def jurnal_fuqarosi(self, obj):
        return obj.fuqaro

    list_display = ("ariza", "dastur", "summa", "muddat_oy", "holat_belgi", "yaratilgan")
    list_filter = (("holat", ChoicesDropdownFilter), ("dastur", RelatedDropdownFilter), ("yaratilgan", RangeDateFilter))
    list_filter_submit = True
    list_select_related = ("fuqaro", "dastur")
    search_fields = ("fuqaro__last_name", "fuqaro__first_name", "loyiha")
    autocomplete_fields = ("fuqaro", "korib_chiqdi")
    inlines = [ArizaHarakatInline]
    ordering = ("-yaratilgan",)
    fieldsets = (
        ("Ariza", {"classes": ["tab"], "fields": ("fuqaro", "dastur", ("summa", "muddat_oy", "ish_orni"), "loyiha")}),
        ("Ko'rib chiqish", {"classes": ["tab"], "fields": ("holat", "yettilik_xulosasi", "korib_chiqdi")}),
    )

    @display(description="Ariza", header=True, ordering="yaratilgan")
    def ariza(self, obj):
        return [obj.fuqaro.fio or obj.fuqaro.username, obj.raqam]

    @display(description="Holat", ordering="holat", label=ARIZA_RANG)
    def holat_belgi(self, obj):
        return obj.holat, obj.get_holat_display()
