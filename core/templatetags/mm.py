from django import template

register = template.Library()


@register.filter
def som(v):
    """1250000 -> '1 250 000'"""
    try:
        return f"{int(round(float(v))):,}".replace(",", " ")
    except (TypeError, ValueError):
        return v


@register.filter
def holat_cls(v):
    return {
        "yangi": "st-yangi", "korib": "st-korib", "bajar": "st-bajar", "hal": "st-hal", "rad": "st-rad",
        "yuborildi": "st-yangi", "mahallada": "st-korib", "tavsiya": "st-bajar", "bankda": "st-bajar",
        "berildi": "st-hal",
    }.get(v, "st-yangi")


@register.filter
def field_type(bf):
    return bf.field.widget.__class__.__name__


@register.filter
def belgi_bor(item):
    """Boshqaruv paneli menyusi: belgi (badge) qiymati bo'sh bo'lsa (0 ta) — ko'rsatilmaydi."""
    if not isinstance(item, dict):
        return False
    cb = item.get("badge_callback")
    if cb is not None:
        return bool(str(cb).strip())
    return bool(item.get("badge"))


@register.filter
def cut_kat(v):
    """«yol:chuqur» → «yol» (kichik masala qaysi masalaga tegishli)."""
    return (v or "").split(":", 1)[0]
