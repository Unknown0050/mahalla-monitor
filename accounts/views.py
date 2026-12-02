from django.contrib import messages
from django.contrib.auth import logout, login
from django.contrib.auth.hashers import check_password
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import demo
from . import ikki_bosqich as ib
from .forms import ProfilForm, RoyxatForm
from .models import User

SESSIYA = "ikki_bosqich"
SESSIYA_UMRI = 10 * 60  # parol kiritilgandan keyin kodni kiritish uchun 10 daqiqa


def _royxat_kaliti(request):
    from core.jurnal import _ip

    return f"royxat_ip_{_ip(request) or 'nomalum'}"


def royxat(request):
    """Ro'yxatdan o'tish. Spamga qarshi: bir IP'dan soatiga ROYXAT_SOATLIK_LIMIT ta hisob va yashirin «tuzoq» maydon
    (odam ko'rmaydi, bot to'ldiradi)."""
    from django.conf import settings
    from django.core.cache import cache

    if request.user.is_authenticated:
        return redirect("kabinet")
    form = RoyxatForm(request.POST or None)
    if request.method == "POST" and request.POST.get("veb_sayt"):   # tuzoq maydon to'ldirilgan — bot
        messages.success(request, "Ro'yxatdan o'tdingiz.")
        return redirect("home")
    if request.method == "POST" and cache.get(_royxat_kaliti(request), 0) >= settings.ROYXAT_SOATLIK_LIMIT:
        messages.error(request, "Bu tarmoqdan juda ko'p hisob ochildi. Bir soatdan keyin qayta urinib ko'ring yoki mahalla raisiga murojaat qiling.")
        return render(request, "accounts/royxat.html", {"form": form}, status=429)
    if request.method == "POST" and form.is_valid():
        k = _royxat_kaliti(request)
        cache.add(k, 0, 3600)
        try:
            cache.incr(k)
        except ValueError:
            cache.set(k, 1, 3600)
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Ro'yxatdan o'tdingiz. Endi murojaat yuborishingiz mumkin.")
        return redirect("kabinet")
    return render(request, "accounts/royxat.html", {"form": form})


@login_required
def profil(request):
    """Shaxsiy ma'lumotlarni ko'rish."""
    from django.utils import timezone

    u = request.user
    yosh = None
    if u.tugilgan_sana:
        b = timezone.localdate()
        d = u.tugilgan_sana
        yosh = b.year - d.year - ((b.month, b.day) < (d.month, d.day))
    if u.is_xodim:
        from murojaat.models import Murojaat
        biriktirilgan = Murojaat.objects.filter(masul=u)
        faoliyat = [
            ("Menga biriktirilgan murojaatlar", biriktirilgan.count(), "/murojaat/boshqaruv/?masul=men"),
            ("Shundan ochiq", biriktirilgan.exclude(holat__in=["hal", "rad"]).count(), "/murojaat/boshqaruv/?masul=men&holat=ochiq"),
            ("Men hal qilganlar", biriktirilgan.filter(holat="hal").count(), "/murojaat/boshqaruv/?masul=men&holat=hal"),
            ("Men yuklagan hujjatlar", u.yuklagan_hujjatlar.count(), "/hujjat/"),
        ]
    else:
        faoliyat = [
            ("Murojaatlarim", u.murojaatlar.count(), "/murojaat/"),
            ("Ochiq murojaatlar", u.murojaatlar.exclude(holat__in=["hal", "rad"]).count(), "/murojaat/"),
            ("Hal qilingan", u.murojaatlar.filter(holat="hal").count(), "/murojaat/"),
            ("Hujjatlarim", u.hujjatlar.filter(ichki=False).count(), "/hujjat/"),
        ]
    # Profil to'liqligi
    maydonlar = ["last_name", "first_name", "otasining_ismi", "telefon", "tugilgan_sana", "jins", "manzil"]
    if not u.is_xodim:
        maydonlar += ["mahalla", "oila_azolari"]
    toldirilgan = sum(1 for f in maydonlar if getattr(u, f))
    yetishmaydi = [u._meta.get_field(f).verbose_name for f in maydonlar if not getattr(u, f)]
    kredit = None
    daftar_qarorlar = []
    if not u.is_xodim:
        from kredit.models import KreditDastur
        mos = [d for d in KreditDastur.objects.filter(faol=True) if d.mosligi(u)[0]]
        kredit = {"mos": mos[:3], "mos_soni": len(mos), "arizalar": u.kredit_arizalari.select_related("dastur")[:4],
                  "ariza_soni": u.kredit_arizalari.count()}
        daftar_qarorlar = u.daftar_tavsiyalari.filter(holat="tasdiqlandi").select_related("qaror_bergan")[:5]
    from django.conf import settings as dj
    from telegram_bot.models import TelegramProfil
    telegram = {"profil": TelegramProfil.objects.filter(user=u).first(), "bot": dj.TELEGRAM_BOT_USERNAME,
                "yoqilgan": dj.TELEGRAM_YOQILGAN}
    xavfsizlik = {"faol": ib.kerak(u), "parol": ib.parol_bor(u), "ilova": ib.ilova_bor(u),
                  "majburiy": ib.majburiy(u), "zaxira": ib.zaxira_qoldi(u)}
    from core.models import KorishJurnali

    kim_kordi = KorishJurnali.objects.filter(fuqaro=u).only("vaqt", "lavozim", "amal", "obyekt_turi")[:15] if not u.is_xodim else None
    return render(request, "accounts/profil.html", {
        "telegram": telegram, "xavfsizlik": xavfsizlik, "kim_kordi": kim_kordi, "qurilmalar": _qurilmalar(request),
        "kredit": kredit, "daftar_qarorlar": daftar_qarorlar,
        "yosh": yosh, "faoliyat": faoliyat,
        "toliq_pct": round(toldirilgan / len(maydonlar) * 100), "yetishmaydi": yetishmaydi,
    })


@login_required
@require_POST
def rozilik_qaytar(request):
    """Fuqaro rozilikni qaytarib oladi: shaxsiy ma'lumotlar o'chiriladi, murojaatlar anonim saqlanadi."""
    from .anonim import anonimlashtir

    u = request.user
    if demo.himoyalangan(u):
        messages.error(request, demo.XABAR)
        return redirect("profil")
    if u.is_xodim:
        messages.error(request, "Xodim hisobini tizim ma'muri faolsizlantiradi.")
        return redirect("profil")
    if not u.check_password(request.POST.get("parol", "")) or request.POST.get("tasdiq") != "ha":
        messages.error(request, "Parol noto'g'ri yoki tasdiq belgisi qo'yilmagan.")
        return redirect("/profil/#rozilik")
    anonimlashtir(u, sabab="fuqaro rozilikni qaytarib oldi")
    logout(request)
    messages.success(request, "Shaxsiy ma'lumotlaringiz o'chirildi. Murojaatlaringiz statistika uchun anonim holda saqlanadi.")
    return redirect("home")


def _qurilmalar(request):
    """Profil → «Qurilmalar va kirishlar»: faol seanslar, oxirgi kirishlar va muvaffaqiyatsiz urinishlar."""
    from datetime import timedelta

    from django.utils import timezone

    from .models import Seans
    from .seans import faol_seanslar

    u = request.user
    joriy = getattr(request, "seans", None)
    if demo.himoyalangan(u):
        # umumiy demo hisob: boshqa ko'ruvchilarning qurilmasi va IP manzili ko'rsatilmaydi
        return {"faol": [joriy] if joriy else [], "tarix": [], "xatolar": [], "joriy": joriy, "demo": True}
    faol = sorted(faol_seanslar(u)[:20], key=lambda s: (s.pk != getattr(joriy, "pk", None), -s.oxirgi_faollik.timestamp()))
    tarix = list(Seans.objects.filter(user=u).exclude(pk__in=[s.pk for s in faol])[:10])
    try:
        from axes.models import AccessFailureLog
        xatolar = list(AccessFailureLog.objects.filter(username=u.username, attempt_time__gte=timezone.now() - timedelta(days=30))
                       .order_by("-attempt_time").only("attempt_time", "ip_address", "user_agent", "locked_out")[:8])
    except Exception:
        xatolar = []
    for x in xatolar:
        from .seans import qurilma_nomi
        x.qurilma = qurilma_nomi(x.user_agent)
    return {"faol": faol, "tarix": tarix, "xatolar": xatolar, "joriy": joriy, "demo": False}


@login_required
def seans_yakunla(request, pk=None):
    """Bitta begona qurilmani (pk) yoki shu qurilmadan boshqa hammasini (pk=None) hisobdan chiqaradi."""
    from .models import Seans
    from .seans import yakunla

    if request.method != "POST":
        return redirect("/profil/#qurilmalar")
    u = request.user
    if demo.himoyalangan(u):
        messages.error(request, "Demo hisobida boshqa qurilmalarni chiqarib bo'lmaydi — undan boshqa ko'ruvchilar ham foydalanmoqda.")
        return redirect("/profil/#qurilmalar")
    joriy = getattr(getattr(request, "seans", None), "pk", None)
    qs = Seans.objects.filter(user=u).exclude(pk=joriy)
    if pk is not None:
        qs = qs.filter(pk=pk)
    n = yakunla(qs, Seans.Holat.YAKUNLANDI)
    if n:
        messages.success(request, f"{n} ta qurilma hisobdan chiqarildi. Begona qurilma bo'lsa, parolni ham almashtiring."
                         if pk is None else "Qurilma hisobdan chiqarildi. Bu siz bo'lmasangiz — parolni ham almashtiring.")
    return redirect("/profil/#qurilmalar")


@login_required
def profil_tahrir(request):
    u = request.user
    form = ProfilForm(request.POST or None, instance=u)
    if u.is_xodim:
        # Xodimning mahallasi va lavozimini faqat ma'mur o'zgartiradi
        for f in ("mahalla", "temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan", "oila_azolari"):
            form.fields.pop(f, None)
    if request.method == "POST" and form.is_valid():
        u = form.save()
        if not u.is_xodim and not u.daftar_tasdiqlangan and u.ijtimoiy_toifali:
            messages.info(request, "Profil saqlandi. Mahalla o'zgargani uchun daftarlardagi holatingizni yangi mahalla yettiligi qayta ko'rib chiqadi.")
        else:
            messages.success(request, "Profil saqlandi.")
        return redirect("profil")
    return render(request, "accounts/profil_tahrir.html", {"form": form})


from django.contrib.auth.views import LoginView

from .forms import FuqaroKirishForm, XodimKirishForm


class IkkiBosqichMixin:
    """Parol to'g'ri bo'lsa: ikkinchi parol (va/yoki ilova) yoqilgan bo'lsa — hali kiritmaydi, 2-bosqich sahifasiga o'tkazadi.
    Xodim ikkinchi parolni hali qo'ymagan bo'lsa — kiradi, lekin SozlashMajburiy middleware'i uni ikkinchi parol
    qo'yish sahifasiga yo'naltiradi va qo'ymaguncha boshqa sahifalar ochilmaydi."""

    def form_valid(self, form):
        user = form.get_user()
        if not ib.kerak(user):
            return super().form_valid(form)
        self.request.session[SESSIYA] = {
            "uid": user.pk, "backend": getattr(user, "backend", "django.contrib.auth.backends.ModelBackend"),
            "next": self.get_success_url(), "t": int(timezone.now().timestamp()), "xodim": bool(user.is_xodim),
        }
        return redirect("kirish_tasdiq")


class FuqaroKirish(IkkiBosqichMixin, LoginView):
    template_name = "accounts/kirish.html"
    authentication_form = FuqaroKirishForm
    redirect_authenticated_user = True
    extra_context = {"xodim": False}


class XodimKirish(IkkiBosqichMixin, LoginView):
    template_name = "accounts/kirish.html"
    authentication_form = XodimKirishForm
    redirect_authenticated_user = True
    extra_context = {"xodim": True}


from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy


class ParolOzgartirish(SuccessMessageMixin, PasswordChangeView):
    template_name = "accounts/parol.html"
    success_url = reverse_lazy("profil")
    success_message = "Parol o'zgartirildi."

    def dispatch(self, request, *args, **kwargs):
        if demo.himoyalangan(request.user):
            messages.error(request, demo.XABAR)
            return redirect("profil")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        # asosiy va ikkinchi parol bir xil bo'lsa, ikki bosqichning ma'nosi qolmaydi
        u = self.request.user
        if u.ikkinchi_parol and check_password(form.cleaned_data.get("new_password1") or "", u.ikkinchi_parol):
            form.add_error("new_password1", "Yangi parol ikkinchi parolingizdan farqli bo'lishi kerak.")
            return self.form_invalid(form)
        javob = super().form_valid(form)
        # Django boshqa qurilmalardagi sessiyalarni parol o'zgargach o'zi bekor qiladi — ro'yxatda ham yopamiz
        from .models import Seans
        from .seans import yakunla
        joriy = getattr(getattr(self.request, "seans", None), "pk", None)
        yakunla(Seans.objects.filter(user=u).exclude(pk=joriy), Seans.Holat.PAROL)
        return javob




@never_cache
def kirish_tasdiq(request):
    """2-bosqich: hisob egasi o'zi qo'ygan ikkinchi parol (va ilova yoqilgan bo'lsa — ilovadagi kod) yoki zaxira kod."""
    d = request.session.get(SESSIYA)
    qaytish = "xodim_login" if d and d.get("xodim") else "login"
    if not d or timezone.now().timestamp() - d.get("t", 0) > SESSIYA_UMRI:
        request.session.pop(SESSIYA, None)
        if d:
            messages.error(request, "Kod kiritish vaqti tugadi. Qaytadan kiring.")
        return redirect(qaytish)
    user = User.objects.filter(pk=d["uid"], is_active=True).first()
    if user is None:
        request.session.pop(SESSIYA, None)
        return redirect(qaytish)
    if request.method == "POST":
        zaxira = request.POST.get("zaxira", "").strip()
        if zaxira:
            togri, xabar = ib.tekshir(user, kod=zaxira)
        else:
            togri, xabar = ib.tekshir(user, kod=request.POST.get("kod", ""), ikkinchi=request.POST.get("ikkinchi", ""))
        if togri:
            request.session.pop(SESSIYA, None)
            request._ikki_bosqich = True   # seans ro'yxatida «ikki bosqich bilan kirgan» deb belgilanadi
            login(request, user, backend=d["backend"])
            if xabar == "zaxira":
                qoldi = ib.zaxira_qoldi(user)
                messages.warning(request, f"Zaxira kod bilan kirdingiz. {qoldi} ta zaxira kod qoldi."
                                 + (" Profilda yangilarini yarating." if qoldi <= 2 else "")
                                 + " Ikkinchi parolni unutgan bo'lsangiz — Profil → «Ikkinchi parol»da yangisini qo'ying;"
                                 " telefon yo'qolgan bo'lsa — ilovani yangi telefonga ulang.")
            nxt = d.get("next") or "/"
            if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                nxt = "/"
            return redirect(nxt)
        # sessiya bo'yicha ham hisoblanadi (asosiy hisob — foydalanuvchi bo'yicha, ib.tekshir ichida)
        d["xato"] = d.get("xato", 0) + 1
        if d["xato"] >= ib.MAX_XATO or ib.bloklangan(user):
            request.session.pop(SESSIYA, None)
            messages.error(request, xabar + " Qaytadan kiring.")
            return redirect(qaytish)
        request.session[SESSIYA] = d
        messages.error(request, xabar)
        return redirect("kirish_tasdiq")
    return render(request, "accounts/kirish_tasdiq.html", {
        "qaytish": qaytish, "zaxira_bor": ib.zaxira_qoldi(user) > 0,
        "parol_bor": ib.parol_bor(user), "ilova_bor": ib.ilova_bor(user),
    })


@never_cache
@login_required
def ikkinchi_parol(request):
    """Ikkinchi parolni qo'yish, almashtirish yoki olib tashlash. Har bir amal asosiy parolni talab qiladi
    (ochiq qolgan sessiyadan begona odam o'zgartira olmasin)."""
    u = request.user
    bor = ib.parol_bor(u)
    if request.method == "POST" and demo.himoyalangan(u):
        messages.error(request, demo.XABAR)
        return redirect("/profil/#xavfsizlik")
    if request.method == "POST":
        if not u.check_password(request.POST.get("parol", "")):
            messages.error(request, "Asosiy parol noto'g'ri.")
            return redirect("ikkinchi_parol")
        if request.POST.get("amal") == "ochirish":
            if not bor:
                return redirect("/profil/#xavfsizlik")
            if ib.majburiy(u) and not ib.ilova_bor(u):
                messages.error(request, "Yettilik a'zolari va ma'murlar uchun ikkinchi parol majburiy — olib tashlab bo'lmaydi. "
                                        "Uni faqat almashtirish mumkin.")
                return redirect("ikkinchi_parol")
            ib.ikkinchi_parol_ochir(u)
            messages.success(request, "Ikkinchi parol olib tashlandi." + ("" if ib.kerak(u) else " Endi faqat asosiy parol bilan kirasiz."))
            return redirect("/profil/#xavfsizlik")
        xato = ib.ikkinchi_parol_xatosi(u, request.POST.get("yangi", ""), request.POST.get("takror", ""))
        if xato:
            messages.error(request, xato)
            return redirect("ikkinchi_parol")
        birinchi = not ib.kerak(u)
        ib.ikkinchi_parol_qoy(u, request.POST["yangi"])
        if birinchi or ib.zaxira_qoldi(u) == 0:
            return render(request, "accounts/zaxira_kodlar.html", {"kodlar": ib.zaxira_yarat(u), "yangi": True, "usul": "parol"})
        messages.success(request, "Ikkinchi parol almashtirildi. Keyingi kirishda yangisini kiriting.")
        return redirect("/profil/#xavfsizlik")
    return render(request, "accounts/ikkinchi_parol.html", {
        "bor": bor, "majburiy": ib.majburiy(u), "sozlash_kerak": ib.sozlash_kerak(u), "ilova_bor": ib.ilova_bor(u),
        "min": ib.IKKINCHI_MIN,
    })


YANGI_KALIT = "ib_yangi_kalit"


@never_cache
@login_required
def ikki_bosqich_sozla(request):
    """Autentifikator ilovasini ulash (yoki yangi telefonga qayta ulash): QR-kod → ilovadagi kod bilan tasdiqlash →
    zaxira kodlar. Kalit tasdiqlanmaguncha bazaga yozilmaydi, faqat sessiyada turadi."""
    u = request.user
    qayta = ib.ilova_bor(u)
    parol_sora = ib.kerak(u)  # ikki bosqich allaqachon yoqilgan bo'lsa — o'zgartirish asosiy parolni talab qiladi
    if demo.himoyalangan(u):
        messages.error(request, demo.XABAR)
        return redirect("/profil/#xavfsizlik")
    if request.method == "POST":
        kalit = request.session.get(YANGI_KALIT)
        if not kalit:
            return redirect("ikki_bosqich_sozla")
        if parol_sora and not u.check_password(request.POST.get("parol", "")):
            messages.error(request, "Parol noto'g'ri.")
            return redirect("ikki_bosqich_sozla")
        if ib.tekshir_kod(kalit, request.POST.get("kod", "")) is None:
            messages.error(request, "Kod mos kelmadi. Ilovadagi eng yangi kodni kiriting va telefon soati to'g'riligini tekshiring.")
            return redirect("ikki_bosqich_sozla")
        ib.ulash(u, kalit)
        request.session.pop(YANGI_KALIT, None)
        return render(request, "accounts/zaxira_kodlar.html", {"kodlar": ib.zaxira_yarat(u), "yangi": not qayta, "qayta": qayta, "usul": "ilova"})
    kalit = request.session.get(YANGI_KALIT) or ib.yangi_kalit()
    request.session[YANGI_KALIT] = kalit
    return render(request, "accounts/ikki_bosqich_sozla.html", {
        "qr": ib.qr_svg(ib.uri(kalit, u)), "kalit": " ".join(kalit[i:i + 4] for i in range(0, len(kalit), 4)),
        "qayta": qayta, "parol_sora": parol_sora, "majburiy": ib.sozlash_kerak(u),
    })


@never_cache
@login_required
@require_POST
def ikki_bosqich(request):
    """Profil amallari: ilovani uzish va zaxira kodlarni yangilash (ikkalasi ham parol talab qiladi)."""
    u = request.user
    amal = request.POST.get("amal")
    if not u.check_password(request.POST.get("parol", "")):
        messages.error(request, "Parol noto'g'ri.")
        return redirect("/profil/#xavfsizlik")
    if amal == "ochirish":
        if demo.himoyalangan(u):
            messages.error(request, demo.XABAR)
        elif ib.majburiy(u) and not ib.parol_bor(u):
            messages.error(request, "Yettilik a'zolari uchun ikki bosqichli kirish majburiy — avval ikkinchi parol qo'ying, keyin ilovani uzing.")
        else:
            ib.ochirish(u)
            messages.success(request, "Autentifikator ilovasi uzildi." + (" Kirishda ikkinchi parol so'ralishda davom etadi."
                                                                       if ib.parol_bor(u) else " Endi faqat parol bilan kirasiz."))
        return redirect("/profil/#xavfsizlik")
    if amal == "zaxira" and ib.kerak(u):
        return render(request, "accounts/zaxira_kodlar.html", {"kodlar": ib.zaxira_yarat(u), "yangi": False})
    return redirect("/profil/#xavfsizlik")
