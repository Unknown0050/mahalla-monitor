"""Telegram Bot API uchun minimal mijoz (qo'shimcha kutubxonasiz, urllib orqali)."""
import json
import logging
import threading
import urllib.error
import urllib.request

from django.conf import settings

log = logging.getLogger("telegram_bot")
API = "https://api.telegram.org"
_holat = threading.local()


def oxirgi_xato():
    """Shu oqimdagi oxirgi `call` xatosi: {"kod": 429, "retry_after": 7, "matn": "..."} yoki None (muvaffaqiyatli)."""
    return getattr(_holat, "xato", None)


def _xato(kod, matn, retry_after=None):
    _holat.xato = {"kod": kod, "matn": (matn or "")[:300], "retry_after": retry_after}


def yoqilgan():
    """Bot faqat ma'mur ataylab yoqqanda ishlaydi: TELEGRAM_YOQILGAN=1 va token berilgan bo'lishi kerak."""
    return bool(getattr(settings, "TELEGRAM_YOQILGAN", False) and settings.TELEGRAM_BOT_TOKEN)


def call(method, _http_timeout=15, **params):
    """Bot API metodini chaqiradi. Natija (result) yoki xato bo'lsa None qaytaradi.

    _http_timeout — HTTP so'rovni kutish vaqti; Telegram'ning o'z `timeout` parametri (getUpdates) params ichida beriladi.
    """
    _holat.xato = None
    if not yoqilgan():
        _xato(0, "token yo'q")
        return None
    params = {k: v for k, v in params.items() if v is not None}
    data = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(f"{API}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}", data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=_http_timeout) as r:  # nosec B310 — faqat https://api.telegram.org
            body = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {"description": str(e)}
        # 403 — foydalanuvchi botni bloklagan; 429 — juda tez (retry_after soniya kutish kerak)
        _xato(e.code, body.get("description"), (body.get("parameters") or {}).get("retry_after"))
        log.warning("Telegram %s xatosi (%s): %s", method, e.code, body.get("description"))
        return None
    except Exception as e:  # tarmoq xatosi, vaqt tugashi
        _xato(-1, str(e))
        log.warning("Telegram %s ulanmadi: %s", method, e)
        return None
    if not body.get("ok"):
        _xato(body.get("error_code") or -1, body.get("description"), (body.get("parameters") or {}).get("retry_after"))
        log.warning("Telegram %s: %s", method, body.get("description"))
        return None
    return body.get("result")


def fayl_yukla(file_id, max_bayt=5 * 1024 * 1024):
    """Telegram'dagi faylni (rasmni) baytlar ko'rinishida yuklab oladi."""
    info = call("getFile", file_id=file_id)
    if not info or not info.get("file_path") or info.get("file_size", 0) > max_bayt:
        return None
    url = f"{API}/file/bot{settings.TELEGRAM_BOT_TOKEN}/{info['file_path']}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:  # nosec B310 — faqat https://api.telegram.org
            return r.read(max_bayt + 1)[:max_bayt]
    except Exception as e:
        log.warning("Telegram fayl yuklanmadi: %s", e)
        return None
