def site(request):
    from telegram_bot import api

    # Telegram bot o'chiq bo'lsa (sukut), saytdagi barcha Telegram havolalari va bo'limlari yashiriladi
    from django.utils.functional import SimpleLazyObject

    from accounts import demo

    d = {"SITE_NAME": "Mahalla Monitor", "TELEGRAM_YOQILGAN": api.yoqilgan(), "DEMO_REJIM": demo.yoqilgan()}
    if d["DEMO_REJIM"]:
        d["DEMO"] = {"parol": demo.PAROL, "ikkinchi": demo.IKKINCHI_PAROL,
                     "fuqaro": demo.HISOBLAR_FUQARO, "xodim": demo.HISOBLAR_XODIM}
    d["YANGI_KIRISHLAR"] = SimpleLazyObject(lambda: _yangi_kirishlar(request))
    return d


def _yangi_kirishlar(request):
    """Shu qurilmada kirgandan keyin hisobga boshqa qurilmadan kirilgan bo'lsa (hali faol) — ogohlantirish uchun."""
    from accounts import demo

    u = getattr(request, "user", None)
    joriy = getattr(request, "seans", None)
    if u is None or not u.is_authenticated or joriy is None or demo.himoyalangan(u):
        return []
    from accounts.seans import faol_seanslar

    return list(faol_seanslar(u).filter(kirgan__gt=joriy.kirgan).exclude(pk=joriy.pk)[:3])
