"""CSV eksport: Excel formula in'ektsiyasidan himoya (OWASP).

Fuqaro yozgan matn `=`, `+`, `-`, `@`, tab yoki CR bilan boshlansa, Excel uni formula sifatida bajaradi
(masalan, =HYPERLINK(...)). Bunday qiymatlar oldiga `'` qo'yiladi. Sonlar o'zgarmaydi.
"""
import csv

XAVFLI = ("=", "+", "-", "@", "\t", "\r")


def xavfsiz(v):
    if v is None:
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    s = str(v)
    return "'" + s if s.startswith(XAVFLI) else s


class Yozuvchi:
    """csv.writer o'rniga: writerow() har bir katakni xavfsizlantiradi."""

    def __init__(self, f, **kw):
        self._w = csv.writer(f, **kw)

    def writerow(self, qator):
        return self._w.writerow([xavfsiz(x) for x in qator])

    def writerows(self, qatorlar):
        for q in qatorlar:
            self.writerow(q)
