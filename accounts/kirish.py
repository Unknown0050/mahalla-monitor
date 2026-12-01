"""Kirishni cheklash (django-axes) uchun qoidalar."""
from axes.models import AccessAttempt


def _login(request_or_attempt, credentials):
    if isinstance(request_or_attempt, AccessAttempt):
        return request_or_attempt.username or ""
    return ((credentials or {}).get("username") or "").strip()


def bloklash_parametrlari(request_or_attempt, credentials=None):
    """Fuqaro — login bo'yicha bloklanadi (botnetga qarshi).
    Xodim — login + IP bo'yicha: begona odam raisning loginini ataylab xato terib uni kiritmay qo'ya olmaydi;
    xodimda ikki bosqichli kirish majburiy, shuning uchun parolni bilishning o'zi yetarli emas."""
    from . import demo
    from .models import User

    if demo.yoqilgan():   # demo hisoblarini begona ko'ruvchi ataylab bloklay olmasin
        return [["username", "ip_address"]]
    u = User.objects.filter(username__iexact=_login(request_or_attempt, credentials)).only("rol", "is_superuser").first()
    if u and u.is_xodim:
        return [["username", "ip_address"]]
    return ["username"]
