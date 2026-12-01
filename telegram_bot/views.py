from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from .models import TelegramProfil, TgUlashKodi


@login_required
@require_POST
def ulash(request):
    """Bir martalik kod yaratib, botga deep-link orqali yo'naltiradi: t.me/<bot>?start=<kod>."""
    from . import api

    if not api.yoqilgan():
        messages.error(request, "Telegram bot hozircha o'chirilgan.")
        return redirect("profil")
    if not settings.TELEGRAM_BOT_USERNAME:
        messages.error(request, "Telegram bot hali sozlanmagan (TELEGRAM_BOT_USERNAME). Tizim ma'muriga murojaat qiling.")
        return redirect("profil")
    k = TgUlashKodi.yangi(request.user)
    return redirect(f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start={k.kod}")


@login_required
@require_POST
def uzish(request):
    TelegramProfil.objects.filter(user=request.user).delete()
    messages.info(request, "Telegram bot hisobingizdan uzildi.")
    return redirect("profil")
