"""Ko'rish jurnali: xodim fuqaro ma'lumotini ochganda yozib boriladi."""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

log = logging.getLogger("mahalla")


def _ip(request):
    try:
        from axes.helpers import get_client_ip_address

        return get_client_ip_address(request) or None
    except Exception:
        return request.META.get("REMOTE_ADDR") or None


def yoz(request, amal, obyekt=None, fuqaro=None, nomi=""):
    """Jurnalga yozadi. Fuqaro o'z ma'lumotini ko'rsa yozilmaydi. Xato bo'lsa sahifani to'xtatmaydi."""
    from .models import KorishJurnali

    u = getattr(request, "user", None)
    if u is None or not u.is_authenticated:
        return None
    if fuqaro is not None and getattr(fuqaro, "pk", None) == u.pk:
        return None
    try:
        y = KorishJurnali.objects.create(
            user=u, kim_nomi=(u.get_full_name() or u.username)[:150],
            lavozim=(u.get_lavozim_display() if getattr(u, "lavozim", "") else ("Ma'mur" if u.is_superuser else u.get_rol_display()))[:60],
            amal=amal, obyekt_turi=obyekt._meta.verbose_name[:40] if obyekt is not None else "",
            obyekt_id=str(getattr(obyekt, "pk", "") or "")[:40], obyekt_nomi=(nomi or (str(obyekt) if obyekt is not None else ""))[:150],
            fuqaro=fuqaro, ip=_ip(request))
    except Exception as e:  # jurnal xatosi foydalanuvchi ishini to'xtatmasin
        log.error("Ko'rish jurnaliga yozilmadi: %s", e)
        return None
    _shubhali(u)
    return y


def _shubhali(u):
    """Bir xodim 1 soatda ko'p fuqaro ma'lumotini ochsa — ma'murlarga (soatiga bir marta) ogohlantirish."""
    from .models import KorishJurnali

    kalit = f"jurnal_shubhali_{u.pk}"
    if cache.get(kalit):
        return
    n = (KorishJurnali.objects.filter(user=u, vaqt__gte=timezone.now() - timedelta(hours=1), fuqaro__isnull=False)
         .values("fuqaro").distinct().count())
    if n >= settings.JURNAL_SHUBHALI_SONI:
        cache.set(kalit, True, 3600)
        try:
            from telegram_bot.notify import mamurlarga

            mamurlarga(f"🔎 <b>G'ayrioddiy faollik</b>\n{u.get_full_name() or u.username} oxirgi 1 soatda {n} ta fuqaro "
                       f"ma'lumotini ochdi. Admin → Ko'rish jurnali.")
        except Exception:
            pass
        log.warning("G'ayrioddiy faollik: %s 1 soatda %s ta fuqaro ma'lumotini ochdi", u, n)
