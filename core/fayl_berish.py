"""Himoyalangan fayllarni berish: huquq Django'da tekshiriladi, faylni esa (serverda) Nginx beradi.

`.env` da MEDIA_X_ACCEL=/himoyalangan/ bo'lsa — X-Accel-Redirect sarlavhasi qaytariladi va Nginx faylni
`internal` papkadan o'zi uzatadi (tez, Django jarayonini band qilmaydi). Bo'lmasa — Django FileResponse
(o'z kompyuterida ishlab chiqish uchun).

Nginx:
    location /media/murojaat/  { deny all; }
    location /media/hujjatlar/ { deny all; }
    location /himoyalangan/    { internal; alias /srv/mahalla/media/; }
"""
import mimetypes
import os

from django.http import FileResponse, Http404, HttpResponse


def ber(fieldfile, nomi=None, inline=True):
    if not fieldfile:
        raise Http404
    ctype = mimetypes.guess_type(nomi or fieldfile.name)[0] or "application/octet-stream"
    prefiks = os.environ.get("MEDIA_X_ACCEL", "").strip()
    if prefiks:
        resp = HttpResponse(content_type=ctype)
        resp["X-Accel-Redirect"] = prefiks.rstrip("/") + "/" + fieldfile.name.lstrip("/")
    else:
        try:
            fh = fieldfile.open("rb")
        except FileNotFoundError:
            raise Http404("Fayl serverda topilmadi")
        resp = FileResponse(fh, content_type=ctype)
    disp = "inline" if inline else "attachment"
    if nomi:
        from django.utils.http import content_disposition_header

        resp["Content-Disposition"] = content_disposition_header(not inline, nomi)
    else:
        resp["Content-Disposition"] = disp
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, max-age=3600"
    return resp
