"""Foydalanuvchining haqiqiy IP manzili.

Sayt odatda proksi orqasida turadi (Render: Cloudflare + Render proksisi; o'z serveri: Nginx). Bunday holda
REMOTE_ADDR — proksining manzili, foydalanuvchiniki emas. Tartib:

1. `MIJOZ_IP_SARLAVHA` (masalan Render'da `True-Client-IP`) — ishonchli proksi qo'yadigan sarlavha. Render'da
   Cloudflare uni o'zi to'ldiradi va foydalanuvchi soxtalashtira olmaydi (Render qo'llab-quvvatlash xizmati tavsiyasi).
   Proksisiz serverda bu sarlavhani YOQMANG — unda uni istalgan odam yubora oladi.
2. `X-Forwarded-For` — o'ngdan `PROKSI_SONI`-chi yozuv (har bir ishonchli proksi o'ngga bittadan qo'shadi;
   chapdagilarni foydalanuvchi o'zi yozib yuborishi mumkin, ularga ishonilmaydi).
3. `REMOTE_ADDR`.

Demo rejimida (umumiy namunaviy hisoblar, begona ko'ruvchilar) IP qisqartirib saqlanadi: IPv4 — oxirgi
qism 0 (203.0.113.0), IPv6 — /48. Shunda ko'ruvchilar bir-birining aniq manzilini ko'rmaydi.
"""
import ipaddress

from django.conf import settings


def _togri(v):
    try:
        return str(ipaddress.ip_address((v or "").strip()))
    except ValueError:
        return None


def qisqart(ip):
    """IP manzilni tarmoq qismigacha qisqartiradi (shaxsni aniqlab bo'lmaydigan darajada)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return None
    tarmoq = ipaddress.ip_network(f"{a}/{24 if a.version == 4 else 48}", strict=False)
    return str(tarmoq.network_address)


def aniq_ip(request):
    meta = request.META
    sarlavha = getattr(settings, "MIJOZ_IP_SARLAVHA", "")
    if sarlavha:
        ip = _togri(meta.get("HTTP_" + sarlavha.upper().replace("-", "_"), ""))
        if ip:
            return ip
    n = getattr(settings, "PROKSI_SONI", 0)
    if n > 0:
        xff = [x.strip() for x in meta.get("HTTP_X_FORWARDED_FOR", "").split(",") if x.strip()]
        if len(xff) >= n:
            ip = _togri(xff[-n])
            if ip:
                return ip
    return _togri(meta.get("REMOTE_ADDR", ""))


def mijoz_ip(request):
    """django-axes (AXES_CLIENT_IP_CALLABLE), kirishlar va ko'rish jurnallari shu funksiyadan foydalanadi."""
    ip = aniq_ip(request)
    if ip and getattr(settings, "DEMO_REJIM", False):
        return qisqart(ip)
    return ip
