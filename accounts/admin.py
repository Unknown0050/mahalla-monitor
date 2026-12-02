from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from core.admin_jurnal import JurnalMixin
from unfold.admin import ModelAdmin, StackedInline, TabularInline
from unfold.contrib.filters.admin import ChoicesDropdownFilter, RangeDateFilter, RelatedDropdownFilter
from unfold.decorators import action, display
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from telegram_bot.models import TelegramProfil

from .models import DaftarTavsiya, Seans, User

ROL_RANG = {"fuqaro": "", "xodim": "primary", "admin": "danger"}
TAVSIYA_RANG = {"kutilmoqda": "warning", "tasdiqlandi": "success", "rad": "danger"}


class DaftarTavsiyaInline(TabularInline):
    model = DaftarTavsiya
    fk_name = "fuqaro"
    extra = 0
    tab = True
    verbose_name_plural = "Daftar takliflari va qarorlar"
    fields = ("daftar", "amal", "holat", "qaror_turi", "muddat", "yaratilgan")
    readonly_fields = fields
    show_change_link = True
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class TelegramInline(StackedInline):
    model = TelegramProfil
    extra = 0
    tab = True
    verbose_name_plural = "Telegram"
    fields = (("chat_id", "username"), ("bildirishnoma", "bot_orqali"), "ulangan")
    readonly_fields = ("chat_id", "username", "ulangan", "bot_orqali")
    max_num = 1


@admin.register(User)
class FoydalanuvchiAdmin(JurnalMixin, UserAdmin, ModelAdmin):
    def user_change_password(self, request, id, form_url=""):
        from django.contrib import messages
        from django.shortcuts import redirect

        from . import demo
        u = self.get_object(request, id)
        if u is not None and demo.yoqilgan() and demo.namuna_login(u.username):
            messages.error(request, "Demo rejimi: namunaviy hisoblarning parolini o'zgartirib bo'lmaydi.")
            return redirect("admin:accounts_user_change", id)
        return super().user_change_password(request, id, form_url)

    def jurnal_fuqarosi(self, obj):
        return obj if obj.rol == "fuqaro" else None

    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    list_display = ("foydalanuvchi", "rol_belgi", "lavozim", "mahalla_nomi", "toifa_belgi", "is_active", "qoshilgan")
    list_filter = (
        ("rol", ChoicesDropdownFilter),
        ("lavozim", ChoicesDropdownFilter),
        ("mahalla", RelatedDropdownFilter),
        "temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan", "is_active",
        ("date_joined", RangeDateFilter),
    )
    list_filter_submit = True
    list_per_page = 30
    list_select_related = ("mahalla",)
    search_fields = ("username", "first_name", "last_name", "otasining_ismi", "telefon")
    search_help_text = "Familiya, ism, login yoki telefon bo'yicha"
    ordering = ("rol", "last_name", "first_name")
    inlines = [DaftarTavsiyaInline, TelegramInline]
    readonly_fields = ("last_login", "date_joined", "rozilik_vaqt", "tasdiqlangan_vaqt")
    fieldsets = (
        ("Hisob", {"classes": ["tab"], "fields": ("username", "password", ("rol", "lavozim"), ("last_login", "date_joined"))}),
        ("Shaxsiy ma'lumotlar", {"classes": ["tab"], "fields": (("last_name", "first_name", "otasining_ismi"), ("tugilgan_sana", "jins"),
                                                                 ("telefon", "email"), "rozilik_vaqt")}),
        ("Mahalla", {"classes": ["tab"], "fields": ("mahalla", "manzil", "oila_azolari")}),
        ("Ijtimoiy holat", {"classes": ["tab"], "fields": (("temir_daftar", "yoshlar_daftari"), ("ayollar_daftari", "kam_taminlangan"),
                                                            ("daftar_tasdiqlangan", "tasdiqlagan", "tasdiqlangan_vaqt"))}),
        ("Huquqlar", {"classes": ["tab"], "fields": (("is_active", "is_staff", "is_superuser"), "ikki_bosqich", "groups", "user_permissions")}),
    )
    actions = ["seanslarni_yakunla", "ikki_bosqich_tikla", "anonimlashtir_amal"]

    @action(description="Barcha qurilmalardan chiqarish (hisob buzilgan deb gumon qilinsa)")
    def seanslarni_yakunla(self, request, queryset):
        from . import demo
        from .seans import yakunla

        n = yakunla(Seans.objects.filter(user__in=demo.himoyasiz(queryset)), Seans.Holat.MAMUR)
        self.message_user(request, f"{n} ta seans yakunlandi — bu qurilmalar keyingi so'rovda hisobdan chiqariladi.")
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "password1", "password2", ("rol", "lavozim"), "mahalla",
                                                 ("last_name", "first_name"), "telefon")}),
    )
    autocomplete_fields = ("mahalla", "tasdiqlagan")

    @action(description="Anonimlashtirish (fuqaro rozilikni qaytarib olganda)")
    def anonimlashtir_amal(self, request, queryset):
        from .anonim import anonimlashtir

        from . import demo

        n = 0
        for u in demo.himoyasiz(queryset).filter(rol="fuqaro", is_superuser=False):
            anonimlashtir(u, kim=request.user, sabab="ma'mur tomonidan")
            n += 1
        self.message_user(request, f"{n} ta fuqaro anonimlashtirildi. Murojaatlari statistika uchun saqlandi. "
                                   "Xodim hisoblari anonimlashtirilmaydi — ularni «Faol» belgisini olib faolsizlantiring.")

    @action(description="Ikki bosqichli kirishni qayta tiklash (ikkinchi parol unutilganda / telefon yo'qolganda)")
    def ikki_bosqich_tikla(self, request, queryset):
        from . import demo
        from .models import ZaxiraKod
        queryset = demo.himoyasiz(queryset)
        n = queryset.update(ikkinchi_parol="", ikki_bosqich=False, totp_kalit="", totp_oxirgi=0, ikki_xato=0, ikki_xato_vaqt=None)
        ZaxiraKod.objects.filter(user__in=queryset).delete()
        self.message_user(request, f"{n} ta foydalanuvchida ikkinchi parol va autentifikator ilovasi bekor qilindi, zaxira kodlar o'chirildi. "
                                   "Yettilik a'zolari keyingi kirishda yangi ikkinchi parol qo'yishi so'raladi.")

    @display(description="Foydalanuvchi", header=True, ordering="last_name")
    def foydalanuvchi(self, obj):
        bosh = ((obj.last_name[:1] + obj.first_name[:1]) or obj.username[:2]).upper()
        ism = f"{obj.last_name} {obj.first_name}".strip() or obj.username
        return [ism, f"{obj.username}" + (f" · {obj.telefon}" if obj.telefon else ""), bosh]

    @display(description="Mahalla", ordering="mahalla__nomi")
    def mahalla_nomi(self, obj):
        return obj.mahalla.nomi.replace(" MFY", "") if obj.mahalla_id else "—"

    @display(description="Ro'yxatdan o'tgan", ordering="date_joined")
    def qoshilgan(self, obj):
        return obj.date_joined.strftime("%d.%m.%Y")

    @display(description="Rol", ordering="rol", label=ROL_RANG)
    def rol_belgi(self, obj):
        return obj.rol, obj.get_rol_display()

    @display(description="Daftarlar", label=True)
    def toifa_belgi(self, obj):
        return obj.toifalar or "—"


@admin.register(DaftarTavsiya)
class DaftarTavsiyaAdmin(JurnalMixin, ModelAdmin):
    def jurnal_fuqarosi(self, obj):
        return obj.fuqaro

    list_display = ("fuqaro", "daftar", "amal", "holat_belgi", "muddat_belgi", "qaror_turi", "taklif_berdi", "yaratilgan")
    list_filter = (("holat", ChoicesDropdownFilter), ("daftar", ChoicesDropdownFilter), "amal", "qaror_turi", "shoshilinch",
                   ("yaratilgan", RangeDateFilter))
    list_filter_submit = True
    list_select_related = ("fuqaro", "taklif_berdi")
    search_fields = ("fuqaro__last_name", "fuqaro__first_name", "asos", "hujjat_raqami")
    autocomplete_fields = ("fuqaro", "taklif_berdi", "qaror_bergan")
    ordering = ("-yaratilgan",)
    fieldsets = (
        ("Taklif", {"classes": ["tab"], "fields": ("fuqaro", ("daftar", "amal"), "asos", "ijtimoiy_baho", ("shoshilinch", "muddat"),
                                                    "hujjat_raqami", "taklif_berdi")}),
        ("Qaror", {"classes": ["tab"], "fields": (("holat", "qaror_turi"), ("ha", "yoq"), ("qaror_bergan", "qaror_vaqt"), "qaror_izoh")}),
    )

    @display(description="Holat", ordering="holat", label=TAVSIYA_RANG)
    def holat_belgi(self, obj):
        return obj.holat, obj.get_holat_display()

    @display(description="Muddat", ordering="muddat", label={"otgan": "danger", "ok": ""})
    def muddat_belgi(self, obj):
        if not obj.muddat:
            return "ok", "—"
        return ("otgan" if obj.muddati_otgan else "ok"), obj.muddat.strftime("%d.%m.%Y")


@admin.register(Seans)
class SeansAdmin(ModelAdmin):
    """Kirgan qurilmalar jurnali (faqat ko'rish). Seansni yakunlash — amal orqali."""

    list_display = ("user", "qurilma", "ip", "oxirgi_ip", "kirgan", "oxirgi_faollik", "holat", "ikki_bosqich")
    list_filter = (("holat", ChoicesDropdownFilter), "ikki_bosqich", ("kirgan", RangeDateFilter))
    list_filter_submit = True
    search_fields = ("user__username", "user__last_name", "ip", "oxirgi_ip", "qurilma")
    readonly_fields = [f.name for f in Seans._meta.fields]
    date_hierarchy = "kirgan"
    list_per_page = 50
    actions = ["yakunla_amal"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @action(description="Tanlangan seanslarni yakunlash (qurilmani hisobdan chiqarish)")
    def yakunla_amal(self, request, queryset):
        from . import demo
        from .seans import yakunla

        if demo.yoqilgan():
            queryset = queryset.exclude(user__username__regex=demo.NAMUNA_LOGIN)
        n = yakunla(queryset, Seans.Holat.MAMUR)
        self.message_user(request, f"{n} ta seans yakunlandi.")
