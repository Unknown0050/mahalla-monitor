"""
Mahalla Monitor — mahalla infratuzilmasi va aholi muammolarini monitoring qilish
hamda tahlil etish axborot tizimi. Django sozlamalari.
"""
import os
import sys
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_fayl(path):
    """Loyiha papkasidagi .env faylidan KALIT=QIYMAT qatorlarini o'qiydi (kutubxonasiz)."""
    if not path.exists():
        return
    for qator in path.read_text(encoding="utf-8").splitlines():
        qator = qator.strip()
        if not qator or qator.startswith("#") or "=" not in qator:
            continue
        k, v = qator.split("=", 1)
        v = v.strip()
        if v[:1] in ("'", '"') and v[:1] in v[1:]:   # qo'shtirnoq ichidagi qiymat — # belgisi saqlanadi
            v = v[1:v.index(v[0], 1)]
        else:
            v = v.split(" #", 1)[0].strip()          # qator oxiridagi izoh: KALIT=qiymat   # izoh
        os.environ.setdefault(k.strip(), v)


_env_fayl(BASE_DIR / ".env")

_DEV_KEY = "dev-only-change-me-in-production"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", _DEV_KEY)
TESTDA = len(sys.argv) > 1 and sys.argv[1] == "test"
# Sukut bo'yicha DEBUG o'chiq: serverda .env unutilsa ham xato sahifasi kod va sozlamalarni ko'rsatmaydi
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
if not DEBUG and SECRET_KEY == _DEV_KEY and not TESTDA:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY berilmagan. Serverda .env fayliga uzun tasodifiy DJANGO_SECRET_KEY yozing; "
        "o'z kompyuteringizda ishlab chiqish uchun esa .env fayliga DJANGO_DEBUG=1 qatorini qo'shing.")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
# Render.com: xizmat manzili (masalan mahalla-monitor.onrender.com) avtomatik qo'shiladi
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

# Demo rejimi (Render'dagi ko'rgazma): namunaviy hisoblar kirish sahifasida ko'rsatiladi, ularning paroli va
# ikkinchi paroli o'zgartirilmaydi; baza har ishga tushganda namunaviy ma'lumotlar bilan qaytadan to'ldiriladi
DEMO_REJIM = os.environ.get("DEMO_REJIM", "0") == "1" and not TESTDA
if DEMO_REJIM:
    # Bepul serverning protsessori juda kuchsiz: PBKDF2'ning standart 1 000 000 takrori bitta parolga ~3 soniya
    # ketadi (xodim kirishda ikki parol — ~6 soniya). Demo (o'ylab topilgan ma'lumotlar) uchun 100 000 takror.
    # Haqiqiy tizimda (DEMO_REJIM=0) Django standarti ishlaydi.
    PASSWORD_HASHERS = [
        "accounts.demo.DemoPBKDF2",
        "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
        "django.contrib.auth.hashers.Argon2PasswordHasher",
        "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
        "django.contrib.auth.hashers.ScryptPasswordHasher",
    ]

INSTALLED_APPS = [
    "axes",
    # Boshqaruv paneli ko'rinishi (Unfold) — django.contrib.admin dan oldin turishi kerak
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "unfold.contrib.inlines",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # loyiha ilovalari
    "accounts",
    "core",
    "murojaat",
    "kredit",
    "hujjat",
    "telegram_bot",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # statik fayllar gunicorn'ning o'zidan (Render, Nginx'siz server)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.middleware.SessiyaMuddati",
    "accounts.seans.SeansKuzatuv",
    "accounts.middleware.SozlashMajburiy",
    "axes.middleware.AxesMiddleware",
]

# Kirish: django-axes (parolni terib ko'rishni cheklash) birinchi turishi kerak
AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", "django.contrib.auth.backends.ModelBackend"]
AXES_FAILURE_LIMIT = int(os.environ.get("KIRISH_XATO_CHEGARA", "5"))
AXES_COOLOFF_TIME = timedelta(minutes=int(os.environ.get("KIRISH_BLOK_DAQIQA", "15")))
# fuqaro — login bo'yicha; xodim — login+IP bo'yicha (begona odam raisni ataylab bloklay olmasin; xodimda 2 bosqich majburiy)
AXES_LOCKOUT_PARAMETERS = "accounts.kirish.bloklash_parametrlari"
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "accounts/bloklangan.html"
# Foydalanuvchining haqiqiy IP manzili (core/ip.py): proksi orqasida REMOTE_ADDR — proksining manzili.
# Render'da (RENDER muhit o'zgaruvchisi bor) Cloudflare qo'yadigan True-Client-IP; Nginx'da X-Forwarded-For.
PROKSI_SONI = int(os.environ.get("DJANGO_PROXY_COUNT", "1" if os.environ.get("DJANGO_BEHIND_PROXY", "1") == "1" and not DEBUG else "0"))
MIJOZ_IP_SARLAVHA = os.environ.get("DJANGO_IP_SARLAVHA", "True-Client-IP" if os.environ.get("RENDER") else "")
AXES_CLIENT_IP_CALLABLE = "core.ip.mijoz_ip"
AXES_ENABLE_ACCESS_FAILURE_LOG = True        # har bir muvaffaqiyatsiz urinish (Profil'da egasiga ko'rsatiladi)
AXES_ACCESS_FAILURE_LOG_PER_USER_LIMIT = 300
AXES_ENABLED = not TESTDA  # testlarda client.login() so'rovsiz ishlaydi; axes testlari o'zi yoqadi

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Ishlab chiqishda SQLite; serverda PostgreSQL uchun DATABASE_URL o'rniga
# quyidagi o'zgaruvchilarni bering.
if os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", "postgres"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
LOCALE_PATHS = [BASE_DIR / "locale"]  # boshqaruv paneli o'zbekcha tarjimalari (python manage.py tarjima_yangila)
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Serverda: fayl nomiga xesh qo'shiladi (mahalla.4f2a1c.css) va brauzer uni bir yil keshda saqlaydi — sahifa har
    # ochilganda CSS/JS qayta so'ralmaydi. Kompyuterda (DEBUG=1) va testlarda oddiy nomlar (collectstatic shart emas).
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG and not TESTDA
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "kabinet"
LOGOUT_REDIRECT_URL = "home"

SESSION_COOKIE_HTTPONLY = True
# Sessiya muddati (accounts.middleware.SessiyaMuddati): xodim — 8 soat va 30 daqiqa harakatsizlik, fuqaro — 14 kun
SESSIYA_XODIM_SOAT = int(os.environ.get("SESSIYA_XODIM_SOAT", "8"))
SESSIYA_XODIM_HARAKATSIZ_DAQIQA = int(os.environ.get("SESSIYA_XODIM_HARAKATSIZ_DAQIQA", "30"))
SESSION_COOKIE_AGE = 14 * 24 * 3600
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    # HTTPS ortida (Nginx) ishlaganda: SSL yo'naltirish, HSTS va proksi sarlavhasi
    if os.environ.get("DJANGO_BEHIND_PROXY", "1") == "1":
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1" and not TESTDA
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "31536000"))
    SECURE_REFERRER_POLICY = "same-origin"

# Murojaat rasmlari: faqat JPEG/PNG/WebP, saqlashda EXIF (GPS, telefon modeli) olib tashlanadi
MUROJAAT_RASM_MAX_MB = int(os.environ.get("MUROJAAT_RASM_MAX_MB", "8"))
MUROJAAT_RASM_MAX_PX = 2000
# Bir fuqaro bir kunda yuboradigan murojaatlar (sayt + bot); xavfli murojaatlar chegaraga kirmaydi
KUNLIK_MUROJAAT_LIMIT = int(os.environ.get("KUNLIK_MUROJAAT_LIMIT", os.environ.get("TELEGRAM_KUNLIK_LIMIT", "5")))
# Bir IP'dan soatiga ro'yxatdan o'tish
ROYXAT_SOATLIK_LIMIT = int(os.environ.get("ROYXAT_SOATLIK_LIMIT", "5"))
# 15 kunlik qonuniy muddatning oxirgi kuni dam olish kuniga to'g'ri kelsa — keyingi ish kuniga surilsinmi (yurist hal qiladi)
MUDDAT_SURILSIN = os.environ.get("MUDDAT_SURILSIN", "0") == "1"
# Kim qaysi fuqaro ma'lumotini ko'rgani jurnali — saqlash muddati (kun)
JURNAL_SAQLASH_KUN = int(os.environ.get("JURNAL_SAQLASH_KUN", str(3 * 365)))
JURNAL_SHUBHALI_SONI = 50  # bir xodim 1 soatda shuncha fuqaro profilini ochsa — ma'murga ogohlantirish
# Zaxira nusxa
ZAXIRA_PAPKA = Path(os.environ.get("ZAXIRA_PAPKA", str(BASE_DIR / "zaxira")))
ZAXIRA_KALIT = os.environ.get("ZAXIRA_KALIT", "")  # bo'lsa nusxa shifrlanadi (python manage.py zaxira --kalit-yarat)
ZAXIRA_KUNLIK, ZAXIRA_HAFTALIK, ZAXIRA_OYLIK = 7, 4, 12

# Yuklanadigan fayllar hajmi (rasm/hujjat) — 5 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

# Hujjatlar reyestri
HUJJAT_MAX_MB = 10
HUJJAT_KENGAYTMALAR = ["pdf", "doc", "docx", "xls", "xlsx", "csv", "txt", "jpg", "jpeg", "png"]

# Telegram bot (@BotFather bergan token va bot nomi .env faylida saqlanadi)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "").lstrip("@")
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000").rstrip("/")
TELEGRAM_ESLATMA_SOAT = int(os.environ.get("TELEGRAM_ESLATMA_SOAT", "9"))
TELEGRAM_KUNLIK_LIMIT = KUNLIK_MUROJAAT_LIMIT  # eski nom (moslik uchun)
# testlarda True: xabarlar navbatga yozilib, darhol yuboriladi (ishchi jarayonini kutmasdan)
TELEGRAM_SYNC = False
# Ikki bosqichli kirish (autentifikator ilovasi): yettilik a'zolari va ma'murlar uchun majburiy, fuqarolar ixtiyoriy
# (testlarda o'chiq — boshqa testlar xodim sifatida force_login qiladi; ikki bosqichli kirish testlari o'zi yoqadi)
IKKI_BOSQICH_XODIM = os.environ.get("IKKI_BOSQICH_XODIM", "1") == "1" and not TESTDA
# Telegram bot hozircha O'CHIQ: akkaunt buzilsa bot orqali ma'lumot sizib chiqishi mumkin (docs/telegram-yopildi.md).
# Yoqish uchun .env da TELEGRAM_YOQILGAN=1 va TELEGRAM_BOT_TOKEN kerak. Testlarda bot kodi tekshirilishi uchun yoqiq.
TELEGRAM_YOQILGAN = os.environ.get("TELEGRAM_YOQILGAN", "0") == "1" or TESTDA

# ---------------------------------------------------------------- Jurnal (xatolar)
LOG_PAPKA = Path(os.environ.get("LOG_PAPKA", str(BASE_DIR / "logs")))
if not TESTDA:
    LOG_PAPKA.mkdir(parents=True, exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"oddiy": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "filters": {"debug_ochiq": {"()": "django.utils.log.RequireDebugTrue"}},
    "handlers": {
        "konsol": {"class": "logging.StreamHandler", "formatter": "oddiy", "level": "CRITICAL" if TESTDA else "INFO"},
        "fayl": ({"class": "logging.handlers.RotatingFileHandler", "filename": str(LOG_PAPKA / "mahalla.log"),
                  "maxBytes": 10 * 1024 * 1024, "backupCount": 10, "encoding": "utf-8", "formatter": "oddiy", "level": "INFO"}
                 if not TESTDA else {"class": "logging.NullHandler"}),
        "xato_fayl": ({"class": "logging.handlers.RotatingFileHandler", "filename": str(LOG_PAPKA / "xatolar.log"),
                       "maxBytes": 10 * 1024 * 1024, "backupCount": 10, "encoding": "utf-8", "formatter": "oddiy", "level": "ERROR"}
                      if not TESTDA else {"class": "logging.NullHandler"}),
        # jiddiy xatolar haqida ma'murlarga Telegram orqali qisqa xabar (takrorlari 10 daqiqada bittaga cheklanadi)
        "telegram": {"class": "core.jurnal_handler.TelegramXatoHandler", "level": "ERROR"},
    },
    "root": {"handlers": ["konsol", "fayl", "xato_fayl"], "level": "INFO"},
    "loggers": {
        "django.request": {"handlers": ["telegram"], "level": "ERROR", "propagate": True},
        "mahalla": {"handlers": ["telegram"], "level": "ERROR", "propagate": True},
        "axes": {"level": "WARNING"},
    },
}

# ---------------------------------------------------------------- Boshqaruv paneli (Unfold)
from django.templatetags.static import static  # noqa: E402
from django.urls import reverse_lazy  # noqa: E402

UNFOLD = {
    "SITE_TITLE": "Mahalla Monitor",
    "SITE_HEADER": "Mahalla Monitor",
    "SITE_SUBHEADER": "Boshqaruv paneli",
    "SITE_URL": "/",
    "SITE_SYMBOL": "location_city",
    "SITE_ICON": lambda request: static("mahalla/icon.svg"),
    "SITE_FAVICONS": [{"rel": "icon", "sizes": "any", "type": "image/svg+xml", "href": lambda request: static("mahalla/icon.svg")}],
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "SHOW_BACK_BUTTON": True,
    "ENVIRONMENT": "core.admin_ui.muhit",
    "DASHBOARD_CALLBACK": "core.admin_ui.dashboard",
    "STYLES": [lambda request: static("mahalla/admin.css") + "?v=1"],
    "COLORS": {
        # loyihaning ko'k rangi (sayt bilan bir xil)
        "primary": {
            "50": "oklch(97% .014 254.604)", "100": "oklch(93.2% .032 255.585)", "200": "oklch(88.2% .059 254.128)",
            "300": "oklch(80.9% .105 251.813)", "400": "oklch(70.7% .165 254.624)", "500": "oklch(62.3% .214 259.815)",
            "600": "oklch(54.6% .245 262.881)", "700": "oklch(48.8% .243 264.376)", "800": "oklch(42.4% .199 265.638)",
            "900": "oklch(37.9% .146 265.522)", "950": "oklch(28.2% .091 267.935)",
        },
    },
    "SITE_DROPDOWN": [
        {"icon": "public", "title": "Saytni ochish", "link": "/"},
        {"icon": "space_dashboard", "title": "Xodim paneli", "link": reverse_lazy("kabinet")},
        {"icon": "map", "title": "Murojaatlar xaritasi", "link": reverse_lazy("xarita")},
        {"icon": "summarize", "title": "Kunlik hisobot", "link": reverse_lazy("hisobot")},
    ],
    "COMMAND": {"search_models": True},
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": "Asosiy",
                "items": [
                    {"title": "Bosh sahifa", "icon": "dashboard", "link": reverse_lazy("admin:index")},
                    {"title": "Murojaatlar", "icon": "inbox", "link": reverse_lazy("admin:murojaat_murojaat_changelist"),
                     "badge": "core.admin_ui.badge_ochiq"},
                    {"title": "Daftar takliflari", "icon": "fact_check", "link": reverse_lazy("admin:accounts_daftartavsiya_changelist"),
                     "badge": "core.admin_ui.badge_daftar"},
                ],
            },
            {
                "title": "Aholi va mahalla",
                "items": [
                    {"title": "Foydalanuvchilar", "icon": "group", "link": reverse_lazy("admin:accounts_user_changelist")},
                    {"title": "Mahallalar", "icon": "location_city", "link": reverse_lazy("admin:core_mahalla_changelist")},
                    {"title": "Ko'chalar va pasport", "icon": "signpost", "link": reverse_lazy("admin:core_kocha_changelist")},
                    {"title": "KPI baholari", "icon": "military_tech", "link": reverse_lazy("admin:core_kpibaho_changelist")},
                ],
            },
            {
                "title": "Kredit va hujjatlar",
                "items": [
                    {"title": "Kredit dasturlari", "icon": "account_balance", "link": reverse_lazy("admin:kredit_kreditdastur_changelist")},
                    {"title": "Kredit arizalari", "icon": "request_quote", "link": reverse_lazy("admin:kredit_kreditariza_changelist"),
                     "badge": "core.admin_ui.badge_kredit"},
                    {"title": "Hujjatlar", "icon": "folder_open", "link": reverse_lazy("admin:hujjat_hujjat_changelist")},
                ],
            },
            {
                "title": "Tizim",
                "collapsible": True,
                "items": [
                    {"title": "Rejali vazifalar", "icon": "schedule", "link": reverse_lazy("admin:core_rejalivazifa_changelist"),
                     "badge": "core.admin_ui.badge_rejali"},
                    {"title": "Ish kalendari", "icon": "calendar_month", "link": reverse_lazy("admin:core_ishkalendari_changelist")},
                    {"title": "Ko'rish jurnali", "icon": "visibility", "link": reverse_lazy("admin:core_korishjurnali_changelist")},
                    {"title": "Kirish urinishlari", "icon": "lock_clock", "link": reverse_lazy("admin:axes_accessattempt_changelist")},
                    {"title": "Kirishlar tarixi", "icon": "login", "link": reverse_lazy("admin:axes_accesslog_changelist")},
                    {"title": "Telegram bot", "icon": "send", "link": reverse_lazy("admin:telegram_bot_telegramprofil_changelist")},
                    {"title": "Xabarlar navbati", "icon": "outbox", "link": reverse_lazy("admin:telegram_bot_chiquvchixabar_changelist"),
                     "badge": "core.admin_ui.badge_navbat"},
                    {"title": "Guruhlar va huquqlar", "icon": "admin_panel_settings", "link": reverse_lazy("admin:auth_group_changelist")},
                ],
            },
        ],
    },
}
