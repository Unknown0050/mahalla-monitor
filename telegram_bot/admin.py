from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from .models import TelegramProfil


@admin.register(TelegramProfil)
class TelegramProfilAdmin(ModelAdmin):
    list_display = ("foydalanuvchi", "chat_id", "bildirishnoma", "manba", "ulangan", "oxirgi_eslatma")
    list_filter = ("bildirishnoma", "bot_orqali")
    search_fields = ("user__username", "user__last_name", "user__first_name", "username")
    autocomplete_fields = ("user",)
    readonly_fields = ("ulangan",)

    @display(description="Foydalanuvchi", header=True, ordering="user__last_name")
    def foydalanuvchi(self, obj):
        return [obj.user.fio or obj.user.username, f"@{obj.username}" if obj.username else "username yo'q"]

    @display(description="Ro'yxatdan o'tgan joyi", label={True: "warning", False: "info"})
    def manba(self, obj):
        return obj.bot_orqali, "Botda" if obj.bot_orqali else "Saytda"


from .models import ChiquvchiXabar  # noqa: E402


@admin.register(ChiquvchiXabar)
class ChiquvchiXabarAdmin(ModelAdmin):
    list_display = ("id", "chat_id", "qisqa", "holat_belgi", "urinish", "yaratilgan", "yuborilgan")
    list_filter = ("holat",)
    search_fields = ("chat_id",)
    readonly_fields = [f.name for f in ChiquvchiXabar._meta.fields]
    actions = ["qayta_yubor"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @display(description="Matn")
    def qisqa(self, obj):
        return obj.matn[:60]

    @display(description="Holat", label={"Navbatda": "info", "Yuborildi": "success", "Yuborib bo'lmadi": "danger",
                                         "Bekor qilindi (bot bloklangan)": "warning"})
    def holat_belgi(self, obj):
        return obj.get_holat_display()

    @admin.action(description="Qayta navbatga qo'yish")
    def qayta_yubor(self, request, queryset):
        from django.utils import timezone

        n = queryset.exclude(holat="yuborildi").update(holat="kutmoqda", urinish=0, keyingi_urinish=timezone.now())
        self.message_user(request, f"{n} ta xabar qayta navbatga qo'yildi.")
