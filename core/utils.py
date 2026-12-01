from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.urls import reverse
from django.shortcuts import redirect


def xodim_required(view):
    """Faqat «Mahalla yettiligi» a'zolari va ma'murlar uchun."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("xodim_login"))
        if not request.user.is_xodim:
            messages.error(request, "Bu sahifa faqat mahalla xodimlari uchun.")
            return redirect("kabinet")
        return view(request, *args, **kwargs)

    return wrapper


def mahalla_scope(user, qs, field="mahalla"):
    """Xodim faqat o'z mahallasi ma'lumotlarini ko'radi; ma'mur — hammasini."""
    if user.is_admin:
        return qs
    if user.mahalla_id:
        return qs.filter(**{field: user.mahalla_id})
    return qs.none()


def murojaat_scope(user, qs):
    """Xodim uchun murojaatlar: o'z mahallasi; maxfiylarini faqat rais, profilaktika inspektori va mas'ul ko'radi."""
    from django.db.models import Q

    from core.yettilik import MAXFIY_KORADI

    qs = mahalla_scope(user, qs)
    if user.is_admin or user.lavozim in MAXFIY_KORADI:
        return qs
    return qs.filter(Q(maxfiy=False) | Q(masul=user))
