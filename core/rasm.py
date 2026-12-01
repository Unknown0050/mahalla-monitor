"""Yuklangan rasmlarni xavfsiz holatga keltirish.

* EXIF (GPS koordinatalar, telefon modeli, vaqt) olib tashlanadi — rasm qayta kodlanadi;
* aylanish (Orientation) to'g'rilanadi, eng uzun tomoni MUROJAAT_RASM_MAX_PX gacha kichraytiriladi;
* qayta kodlash rasm ichiga yashirilgan boshqa fayllarni (polyglot) ham zararsizlantiradi;
* Pillow'ning «decompression bomb» himoyasi yoqilgan qoladi.
"""
import io
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

RUXSAT = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO — ba'zi telefonlar JPEG'i


def _och(fayl):
    try:
        fayl.seek(0)
    except Exception:
        pass
    data = fayl.read() if hasattr(fayl, "read") else bytes(fayl)
    if len(data) > settings.MUROJAAT_RASM_MAX_MB * 1024 * 1024:
        raise ValidationError(f"Rasm hajmi {settings.MUROJAAT_RASM_MAX_MB} MB dan oshmasligi kerak.")
    try:
        im = Image.open(io.BytesIO(data))
        im.verify()
        im = Image.open(io.BytesIO(data))
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ValidationError("Fayl rasm emas yoki buzilgan. JPEG, PNG yoki WebP yuklang.")
    if im.format not in RUXSAT:
        raise ValidationError("Faqat JPEG, PNG yoki WebP rasm yuklash mumkin.")
    return im


def gps(fayl):
    """Rasm EXIF'idagi GPS koordinatalar (kenglik, uzunlik) yoki None. Tozalashdan OLDIN chaqiriladi."""
    try:
        im = _och(fayl)
        g = im.getexif().get_ifd(0x8825)
        if not g or 2 not in g or 4 not in g:
            return None

        def grad(v, ref):
            d = float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
            return -d if ref in ("S", "W") else d
        lat, lon = grad(g[2], g.get(1, "N")), grad(g[4], g.get(3, "E"))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
            return None
        return round(lat, 6), round(lon, 6)
    except Exception:
        return None


def tozala(fayl):
    """Toza JPEG (ContentFile) qaytaradi. Rasm yaroqsiz bo'lsa ValidationError."""
    im = _och(fayl)
    im = ImageOps.exif_transpose(im)
    if im.mode not in ("RGB", "L"):
        fon = Image.new("RGB", im.size, (255, 255, 255))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            fon.paste(im, mask=im.split()[-1])
            im = fon
        else:
            im = im.convert("RGB")
    im.thumbnail((settings.MUROJAAT_RASM_MAX_PX, settings.MUROJAAT_RASM_MAX_PX))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=82, optimize=True)   # exif berilmaydi — yozilmaydi
    return ContentFile(out.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
