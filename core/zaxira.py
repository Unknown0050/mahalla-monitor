"""Zaxira nusxa: baza + yuklangan fayllar → .tar.gz (ixtiyoriy shifrlangan), aylanma saqlash, tiklashni tekshirish.

Muhim: ishlab turgan SQLite faylini oddiy nusxalash buzilgan nusxa berishi mumkin, shuning uchun
`sqlite3.Connection.backup()` ishlatiladi; PostgreSQL uchun `pg_dump -Fc`.
"""
import io
import os
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.utils import timezone

KENGAYTMA = ".tar.gz"
SHIFR = ".enc"


def _fernet():
    if not settings.ZAXIRA_KALIT:
        return None
    from cryptography.fernet import Fernet

    return Fernet(settings.ZAXIRA_KALIT.encode())


def kalit_yarat():
    from cryptography.fernet import Fernet

    return Fernet.generate_key().decode()


def _baza_nusxa(papka):
    db = settings.DATABASES["default"]
    if db["ENGINE"].endswith("sqlite3"):
        # Django'ning o'z ulanishi orqali: ishlab turgan bazadan ham izchil nusxa (SQLite online backup API)
        connection.ensure_connection()
        nishon = sqlite3.connect(str(papka / "db.sqlite3"))
        with nishon:
            connection.connection.backup(nishon)
        nishon.close()
        return "db.sqlite3"
    if db["ENGINE"].endswith("postgresql"):
        env = dict(os.environ, PGPASSWORD=str(db.get("PASSWORD", "")))
        fayl = papka / "db.dump"
        subprocess.run(["pg_dump", "-Fc", "-h", str(db.get("HOST") or "localhost"), "-p", str(db.get("PORT") or 5432),
                        "-U", str(db.get("USER", "")), "-f", str(fayl), str(db["NAME"])], check=True, env=env,
                       capture_output=True, timeout=1800)
        return "db.dump"
    from django.core.management import call_command

    with open(papka / "dump.json", "w", encoding="utf-8") as f:
        call_command("dumpdata", "--natural-foreign", "--exclude=contenttypes", "--exclude=auth.permission", stdout=f)
    return "dump.json"


def zaxira_ol(papka=None):
    """Yangi zaxira nusxa yaratadi va eskilarini aylanma tartibda o'chiradi. Fayl yo'lini qaytaradi."""
    papka = Path(papka or settings.ZAXIRA_PAPKA)
    papka.mkdir(parents=True, exist_ok=True)
    nom = f"mahalla-{timezone.localtime():%Y%m%d-%H%M%S}{KENGAYTMA}"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        baza = _baza_nusxa(tmp)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            tar.add(tmp / baza, arcname=baza)
            media = Path(settings.MEDIA_ROOT)
            if media.exists():
                tar.add(media, arcname="media")
        data = buf.getvalue()
    f = _fernet()
    if f:
        data, nom = f.encrypt(data), nom + SHIFR
    yol = papka / nom
    yol.write_bytes(data)
    # ikkinchi joyga nusxa (boshqa disk / tarmoq papkasi) — bir serverdagi nusxa yetarli emas
    ikkinchi = os.environ.get("ZAXIRA_NUSXA_PAPKA")
    if ikkinchi:
        Path(ikkinchi).mkdir(parents=True, exist_ok=True)
        shutil.copy2(yol, Path(ikkinchi) / nom)
    aylantir(papka)
    return yol


def nusxalar(papka=None):
    papka = Path(papka or settings.ZAXIRA_PAPKA)
    if not papka.exists():
        return []
    return sorted((p for p in papka.iterdir() if p.name.startswith("mahalla-") and (p.name.endswith(KENGAYTMA) or p.name.endswith(SHIFR))),
                  key=lambda p: p.name, reverse=True)


def _sana(p):
    return datetime.strptime(p.name[8:23], "%Y%m%d-%H%M%S")


def aylantir(papka=None, kunlik=None, haftalik=None, oylik=None):
    """So'nggi `kunlik` ta + har haftaning oxirgisi (`haftalik` hafta) + har oyning oxirgisi (`oylik` oy) qoladi."""
    kunlik = kunlik or settings.ZAXIRA_KUNLIK
    haftalik = haftalik or settings.ZAXIRA_HAFTALIK
    oylik = oylik or settings.ZAXIRA_OYLIK
    royxat = nusxalar(papka)
    qoldir = set(royxat[:kunlik])
    haftalar, oylar = {}, {}
    for p in royxat:
        d = _sana(p)
        haftalar.setdefault(d.isocalendar()[:2], p)
        oylar.setdefault((d.year, d.month), p)
    qoldir |= set(list(haftalar.values())[:haftalik])
    qoldir |= set(list(oylar.values())[:oylik])
    ochirildi = 0
    for p in royxat:
        if p not in qoldir:
            p.unlink()
            ochirildi += 1
    return ochirildi


def _och(yol, nishon):
    data = Path(yol).read_bytes()
    if str(yol).endswith(SHIFR):
        f = _fernet()
        if not f:
            raise ValueError("Nusxa shifrlangan, lekin .env da ZAXIRA_KALIT yo'q.")
        data = f.decrypt(data)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        if hasattr(tarfile, "data_filter"):   # Python 3.11.4+ — xavfli yo'llarni (../) rad etadi
            tar.extractall(nishon, filter="data")
        else:
            for m in tar.getmembers():
                if m.name.startswith(("/", "\\")) or ".." in Path(m.name).parts or m.issym() or m.islnk():
                    raise ValueError(f"Nusxada xavfli yo'l: {m.name}")
            tar.extractall(nishon)  # nosec B202 — a'zolar yuqorida tekshirildi (../, mutlaq yo'l, havolalar)


def tekshir(yol=None):
    """Nusxani vaqtinchalik papkaga ochib, butunligini va yozuvlar sonini tekshiradi. Hisobot (dict) qaytaradi."""
    yol = Path(yol) if yol else (nusxalar() or [None])[0]
    if not yol:
        raise FileNotFoundError("Zaxira nusxa topilmadi.")
    with tempfile.TemporaryDirectory() as tmp:
        _och(yol, tmp)
        db = Path(tmp) / "db.sqlite3"
        hisobot = {"fayl": yol.name, "hajm_mb": round(yol.stat().st_size / 1e6, 2),
                   "media_fayllar": sum(len(f) for _, _, f in os.walk(Path(tmp) / "media"))}
        if db.exists():
            c = sqlite3.connect(str(db))
            hisobot["butunlik"] = c.execute("PRAGMA integrity_check").fetchone()[0]
            hisobot["jadvallar"] = {}
            for t in ("accounts_user", "murojaat_murojaat", "murojaat_harakat", "core_mahalla"):
                nusxada = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]  # nosec B608 — jadval nomlari qat'iy ro'yxatdan
                with connection.cursor() as cur:
                    cur.execute(f"SELECT COUNT(*) FROM {t}")  # nosec B608 — jadval nomlari qat'iy ro'yxatdan
                    hozir = cur.fetchone()[0]
                hisobot["jadvallar"][t] = (nusxada, hozir)
            c.close()
        else:
            hisobot["butunlik"] = "ok" if any(Path(tmp).iterdir()) else "bo'sh"
        return hisobot


def och(yol, nishon):
    """Nusxani papkaga ochadi (qo'lda tiklash uchun)."""
    Path(nishon).mkdir(parents=True, exist_ok=True)
    _och(yol, nishon)
