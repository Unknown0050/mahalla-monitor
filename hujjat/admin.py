from django.contrib import admin
from core.admin_jurnal import JurnalMixin
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import ChoicesDropdownFilter, RangeDateFilter, RelatedDropdownFilter
from unfold.decorators import display

from .models import Hujjat


@admin.register(Hujjat)
class HujjatAdmin(JurnalMixin, ModelAdmin):
    def jurnal_fuqarosi(self, obj):
        return obj.fuqaro or (obj.murojaat.muallif if obj.murojaat_id else None) or (obj.ariza.fuqaro if obj.ariza_id else None)

    list_display = ("hujjat", "tur", "mahalla", "bogliq", "ichki", "yaratilgan")
    list_filter = (("tur", ChoicesDropdownFilter), ("mahalla", RelatedDropdownFilter), "ichki", ("yaratilgan", RangeDateFilter))
    list_filter_submit = True
    list_select_related = ("mahalla", "fuqaro", "murojaat", "ariza", "yuklagan")
    search_fields = ("nomi", "asl_nomi", "izoh")
    autocomplete_fields = ("yuklagan", "fuqaro", "murojaat", "ariza", "mahalla")
    readonly_fields = ("asl_nomi", "hajm", "yaratilgan")
    fieldsets = (
        ("Hujjat", {"classes": ["tab"], "fields": ("nomi", "tur", "fayl", ("asl_nomi", "hajm"), "izoh", "ichki")}),
        ("Bog'liqlik", {"classes": ["tab"], "fields": ("mahalla", "fuqaro", "murojaat", "ariza", ("yuklagan", "yaratilgan"))}),
    )

    @display(description="Hujjat", header=True, ordering="nomi")
    def hujjat(self, obj):
        hajm = f"{obj.hajm / 1024:.0f} KB" if obj.hajm >= 1024 else f"{obj.hajm} bayt"
        return [obj.nomi, f"{obj.raqam} · {hajm}"]

    @display(description="Kimga tegishli")
    def bogliq(self, obj):
        if obj.murojaat_id:
            return f"Murojaat {obj.murojaat.raqam}"
        if obj.ariza_id:
            return f"Kredit {obj.ariza.raqam}"
        if obj.fuqaro_id:
            return obj.fuqaro.fio or obj.fuqaro.username
        return "Mahalla"
