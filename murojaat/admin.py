
from core import jurnal
from core.csvx import Yozuvchi
from django.contrib import admin, messages
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from core.admin_jurnal import JurnalMixin
from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import (ChoicesDropdownFilter, RangeDateFilter, RangeNumericFilter,
                                          RelatedDropdownFilter)
from unfold.decorators import action, display

from . import services
from .models import Harakat, Murojaat

HOLAT_RANG = {"yangi": "info", "korib": "primary", "bajar": "warning", "hal": "success", "rad": "danger"}
DARAJA_RANG = {"favqulodda": "danger", "yuqori": "warning", "orta": "info", "past": ""}


class HarakatInline(TabularInline):
    model = Harakat
    extra = 0
    tab = True
    verbose_name = "Harakat"
    verbose_name_plural = "Ko'rib chiqish tarixi"
    fields = ("vaqt", "muallif", "eski_holat", "yangi_holat", "matn")
    readonly_fields = fields
    can_delete = False
    ordering = ("-vaqt",)

    def has_add_permission(self, request, obj=None):
        return False


class DublikatInline(TabularInline):
    model = Murojaat
    fk_name = "asosiy"
    extra = 0
    tab = True
    verbose_name = "Birlashtirilgan murojaat"
    verbose_name_plural = "Birlashtirilgan murojaatlar"
    fields = ("sarlavha", "muallif", "holat", "yaratilgan")
    readonly_fields = fields
    show_change_link = True
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Murojaat)
class MurojaatAdmin(JurnalMixin, ModelAdmin):
    def jurnal_fuqarosi(self, obj):
        return obj.muallif

    list_display = ("murojaat", "holat_belgi", "ball_belgi", "kategoriya", "mahalla_nomi", "masul_qisqa", "muddat_belgi", "qisqa_sana")
    list_display_links = ("murojaat",)
    list_filter = (
        ("holat", ChoicesDropdownFilter),
        ("ustuvorlik_daraja", ChoicesDropdownFilter),
        ("kategoriya", ChoicesDropdownFilter),
        ("mahalla", RelatedDropdownFilter),
        ("turi", ChoicesDropdownFilter),
        ("eskalatsiya", ChoicesDropdownFilter),
        ("ustuvorlik_bali", RangeNumericFilter),
        ("yaratilgan", RangeDateFilter),
    )
    list_filter_submit = True
    list_per_page = 30
    list_select_related = ("mahalla", "masul", "muallif")
    search_fields = ("sarlavha", "matn", "manzil", "muallif__last_name", "muallif__first_name", "tashqi_raqam")
    search_help_text = "Muammo, matn, manzil, murojaatchi familiyasi yoki tashqi raqam bo'yicha"
    ordering = ("-ustuvorlik_bali", "-yaratilgan")
    date_hierarchy = "yaratilgan"
    autocomplete_fields = ("muallif", "masul", "asosiy", "kocha")
    readonly_fields = ("ustuvorlik_bali", "ustuvorlik_daraja", "birlashtirilgan_vaqt", "yaratilgan", "yangilangan",
                       "fuqaro_baho", "fuqaro_baho_vaqt", "qayta_ochilgan", "eskalatsiya_vaqt")
    inlines = [HarakatInline, DublikatInline]
    warn_unsaved_form = True
    actions = ["ballarni_yangila", "csv_eksport"]
    fieldsets = (
        ("Murojaat", {"classes": ["tab"], "fields": (("turi", "kategoriya"), "sarlavha", "matn", ("manzil", "kocha"), "rasm", "muallif")}),
        ("Holat va mas'ul", {"classes": ["tab"], "fields": (("holat", "ustuvorlik"), ("masul", "yonaltirilgan"), "yonaltirish_sababi",
                                                             ("birgalikda", "maxfiy"), ("yaratilgan", "yangilangan"))}),
        ("Muddat va nazorat", {"classes": ["tab"], "fields": (("nazorat_muddati", "uzaytirilgan"), "uzaytirish_sababi",
                                                               ("eskalatsiya", "eskalatsiya_vaqt"), ("yuqori_organ", "tashqi_raqam"))}),
        ("Ustuvorlik va dublikat", {"classes": ["tab"], "fields": (("ustuvorlik_bali", "ustuvorlik_daraja"), "tasir_oila",
                                                                    ("lat", "lon"), ("asosiy", "birlashtirilgan_vaqt"))}),
        ("Fuqaro bahosi", {"classes": ["tab"], "fields": (("fuqaro_baho", "fuqaro_baho_vaqt"), "qayta_ochilgan")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(dub_soni=Count("dublikatlar"))

    @display(description="Murojaat", header=True, ordering="sarlavha")
    def murojaat(self, obj):
        qosh = f" · +{obj.dub_soni} dublikat" if getattr(obj, "dub_soni", 0) else ""
        u = obj.muallif
        kim = f"{u.last_name} {u.first_name}".strip() or u.username
        return [obj.sarlavha if len(obj.sarlavha) <= 70 else obj.sarlavha[:68] + "…", f"{obj.raqam} · {kim}{qosh}"]

    @display(description="Mahalla", ordering="mahalla__nomi")
    def mahalla_nomi(self, obj):
        return obj.mahalla.nomi.replace(" MFY", "")

    @display(description="Mas'ul", ordering="masul__last_name")
    def masul_qisqa(self, obj):
        u = obj.masul
        if not u:
            return "—"
        return f"{u.last_name} {u.first_name[:1]}." if u.last_name else u.username

    @display(description="Yuborilgan", ordering="yaratilgan")
    def qisqa_sana(self, obj):
        return timezone.localtime(obj.yaratilgan).strftime("%d.%m.%Y")

    @display(description="Holat", ordering="holat", label=HOLAT_RANG)
    def holat_belgi(self, obj):
        return obj.holat, obj.get_holat_display()

    @display(description="Ball", ordering="ustuvorlik_bali", label=DARAJA_RANG)
    def ball_belgi(self, obj):
        if not obj.ochiq:
            return "past", "—"
        return obj.ustuvorlik_daraja, f"{obj.ustuvorlik_bali} · {obj.get_ustuvorlik_daraja_display()}"

    @display(description="Nazorat muddati", ordering="nazorat_muddati", label={"otgan": "danger", "hokimlik": "danger", "yaqin": "warning", "ok": ""})
    def muddat_belgi(self, obj):
        if not obj.ochiq or not obj.nazorat_muddati or obj.asosiy_id:
            return "ok", "—"
        sana = obj.nazorat_muddati.strftime("%d.%m.%Y")
        if obj.eskalatsiya == 2:
            return "hokimlik", f"{sana} · hokimlik"
        if obj.muddati_otgan:
            return "otgan", f"{sana} · o'tgan"
        if obj.kun_qoldi is not None and obj.kun_qoldi <= 2:
            return "yaqin", f"{sana} · {obj.kun_qoldi} kun"
        return "ok", sana

    @action(description="Ustuvorlik balini qayta hisoblash", icon="calculate")
    def ballarni_yangila(self, request, queryset):
        n = services.ballarni_yangila(queryset)
        messages.success(request, f"{n} ta murojaatning bali yangilandi.")

    @action(description="CSV (Excel) ga yuklab olish", icon="download")
    def csv_eksport(self, request, queryset):
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="murojaatlar-{timezone.localdate():%Y-%m-%d}.csv"'
        resp.write("﻿")
        w = Yozuvchi(resp, delimiter=";")   # formula in'ektsiyasidan himoya
        jurnal.yoz(request, "eksport", nomi=f"Murojaatlar CSV ({queryset.count()} ta)")
        w.writerow(["Raqam", "Turi", "Masala", "Muammo", "Mahalla", "Holat", "Ball", "Daraja", "Mas'ul", "Yuborilgan", "Nazorat muddati"])
        for m in queryset.select_related("mahalla", "masul"):
            w.writerow([m.raqam, m.get_turi_display(), m.get_kategoriya_display(), m.sarlavha, m.mahalla.nomi, m.get_holat_display(),
                        m.ustuvorlik_bali, m.get_ustuvorlik_daraja_display(), m.masul.fio if m.masul else "",
                        timezone.localtime(m.yaratilgan).strftime("%d.%m.%Y %H:%M"),
                        m.nazorat_muddati.strftime("%d.%m.%Y") if m.nazorat_muddati else ""])
        return resp


from .models import DublikatNomzod  # noqa: E402


@admin.register(DublikatNomzod)
class DublikatNomzodAdmin(ModelAdmin):
    """Algoritm topgan juftliklar va xodim qarorlari — `python manage.py dublikat_baho` shu jadvaldan o'lchaydi."""

    list_display = ("a", "b", "ball", "izoh", "holat", "qoshni", "qaror_bergan", "qaror_vaqt")
    list_filter = ("holat", "qoshni")
    search_fields = ("a__raqam", "b__raqam")
    readonly_fields = [f.name for f in DublikatNomzod._meta.fields]
    list_select_related = ("a", "b", "qaror_bergan")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
