"""Bot xabarlari va tugmalari uchun umumiy matnlar."""
import html

from django.conf import settings
from django.utils import timezone

from core import yettilik as yt

HOLAT_BELGI = {"yangi": "🆕", "korib": "👀", "bajar": "🛠", "hal": "✅", "rad": "⛔"}
ARIZA_BELGI = {"yuborildi": "📨", "mahallada": "👀", "tavsiya": "👍", "bankda": "🏦", "berildi": "✅", "rad": "⛔"}


def e(s):
    return html.escape(str(s or ""), quote=False)


def sayt_url(path):
    """Saytdagi sahifa havolasi. Lokal manzil bo'lsa None (Telegram bunday tugmani qabul qilmaydi)."""
    base = settings.SITE_URL
    if not base or "127.0.0.1" in base or "localhost" in base:
        return None
    return base + path


def lokal(dt):
    return timezone.localtime(dt).strftime("%d.%m.%Y %H:%M") if dt else "—"


def murojaat_qisqa(m):
    return f"{HOLAT_BELGI.get(m.holat, '•')} <b>{m.raqam}</b> · {e(m.sarlavha)}"


def murojaat_kartochka(m, xodim=False, tarix=3):
    q = [f"{HOLAT_BELGI.get(m.holat, '•')} <b>{m.raqam}</b> — {e(m.sarlavha)}", ""]
    q.append(f"<b>Masala:</b> {e(m.get_kategoriya_display())}")
    q.append(f"<b>Holat:</b> {e(m.get_holat_display())}")
    belgilar = []
    if m.birgalikda:
        belgilar.append("birgalikdagi qaror")
    if m.maxfiy:
        belgilar.append("maxfiy")
    if m.yuqori_organ:
        belgilar.append(f"↑ {m.get_yuqori_organ_display()}")
    if m.asosiy_id:
        belgilar.append(f"birlashtirilgan → {m.asosiy.raqam}" if xodim else "o'xshash murojaat bilan birlashtirilgan")
    else:
        n = m.dublikatlar.count()
        if n:
            belgilar.append(f"+{n} dublikat" if xodim else f"yana {n} kishi qo'shilgan")
    if belgilar:
        q.append(f"<b>Belgilar:</b> {e(', '.join(belgilar))}")
    q.append(f"<b>Yo'naltirilgan:</b> {e(m.yonaltirilgan_nomi or '—')}")
    if m.masul:
        mas = f"{m.masul.get_lavozim_display()}: {m.masul.fio}"
        if not xodim and m.masul.telefon:
            mas += f" ({m.masul.telefon})"
        q.append(f"<b>Mas'ul:</b> {e(mas)}")
    if xodim:
        f = m.muallif
        q.append(f"<b>Murojaatchi:</b> {e(f.fio or f.username)}" + (f" · <code>{e(f.telefon)}</code>" if f.telefon else ""))
        if f.toifalar:
            q.append(f"<b>Daftarlar:</b> {e(', '.join(f.toifalar))}")
        q.append(f"<b>Ustuvorlik:</b> {e(m.get_ustuvorlik_display())}"
                 + (f" · ball <b>{m.ustuvorlik_bali}</b> ({e(m.get_ustuvorlik_daraja_display())})" if m.ochiq else ""))
    if m.manzil:
        q.append(f"<b>Manzil:</b> {e(m.manzil)}")
    if m.joy_bor and xodim:
        q.append(f'<a href="{m.xarita_url}">📍 Xaritada ko\'rish</a>')
    q.append(f"<b>Yuborilgan:</b> {lokal(m.yaratilgan)} · {m.muddat_kun} kun")
    if m.ochiq and m.nazorat_muddati and not m.asosiy_id:
        q.append(f"<b>Nazorat muddati:</b> {m.nazorat_muddati:%d.%m.%Y}" + (" ⏰ o'tgan" if m.muddati_otgan else "")
                 + (" (uzaytirilgan)" if m.uzaytirilgan else ""))
    if xodim and m.eskalatsiya:
        q.append(f"<b>Nazorat:</b> {e(m.get_eskalatsiya_display())}")
    matn = m.matn if len(m.matn) <= 700 else m.matn[:700] + "…"
    q += ["", e(matn)]
    if tarix:
        hs = [h for h in m.harakatlar.select_related("muallif").order_by("-vaqt")[:tarix]]
        if hs:
            q += ["", "<b>So'nggi harakatlar:</b>"]
            for h in reversed(hs):
                kim = "tizim" if not h.muallif else (h.muallif.get_lavozim_display() if h.muallif.is_xodim else "murojaatchi")
                nima = h.yangi_holat_nomi or (h.matn[:160] if h.matn else "")
                q.append(f"• {timezone.localtime(h.vaqt):%d.%m} · {e(kim)}: {e(nima)}")
    return "\n".join(q)


def url_tugma(matn, path):
    url = sayt_url(path)
    return [{"text": matn, "url": url}] if url else None


def xodim_tugmalar(m):
    holatlar = [("korib", "👀 Ko'rib chiqilmoqda"), ("bajar", "🛠 Bajarilmoqda"), ("hal", "✅ Hal qilindi"), ("rad", "⛔ Rad etish")]
    tugmalar = [{"text": t, "callback_data": f"s:{m.pk}:{h}"} for h, t in holatlar if h != m.holat]
    rows = [tugmalar[i:i + 2] for i in range(0, len(tugmalar), 2)]
    rows.append([{"text": "💬 Izoh yozish", "callback_data": f"i:{m.pk}"}])
    u = url_tugma("🌐 Saytda ochish", m.get_absolute_url())
    if u:
        rows.append(u)
    return {"inline_keyboard": rows}


def fuqaro_tugmalar(m):
    # Fuqaroga saytga havola berilmaydi: bot — alohida, yopiq kanal
    rows = []
    if m.baho_kutilmoqda:
        rows.append([{"text": "✅ Hal bo'ldi", "callback_data": f"b:{m.pk}:1"},
                     {"text": "❌ Hal bo'lmadi", "callback_data": f"b:{m.pk}:0"}])
    rows.append([{"text": "💬 Izoh qo'shish", "callback_data": f"i:{m.pk}"},
                 {"text": "🔄 Yangilash", "callback_data": f"v:{m.pk}"}])
    return {"inline_keyboard": rows}


def masala_nomi(k):
    return yt.MASALALAR[k][0] if k in yt.MASALALAR else k
