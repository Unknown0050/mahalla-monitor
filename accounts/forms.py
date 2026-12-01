from django import forms
from django.utils import timezone
from django.contrib.auth.forms import UserCreationForm

from .models import User

# Davlat daftarlari fuqaro formalarida yo'q: ularni faqat mahalla yettiligi qarori o'zgartiradi
TOIFA_FIELDS = ["temir_daftar", "yoshlar_daftari", "ayollar_daftari", "kam_taminlangan"]


class DateInput(forms.DateInput):
    input_type = "date"


def _telefon_tekshir(v):
    """Telefon: kamida 9 ta raqam (masalan +998 90 123 45 67)."""
    v = (v or "").strip()
    if v and (len([c for c in v if c.isdigit()]) < 9 or any(not (c.isdigit() or c in "+-() ") for c in v)):
        raise forms.ValidationError("Telefon raqamini to'g'ri kiriting: +998 90 123 45 67")
    return v


class RoyxatForm(UserCreationForm):
    rozilik = forms.BooleanField(
        label="Shaxsga doir ma'lumotlarimni murojaatlarni ko'rib chiqish uchun qayta ishlashga roziman",
        error_messages={"required": "Ro'yxatdan o'tish uchun shaxsga doir ma'lumotlarni qayta ishlashga rozilik kerak."},
    )

    class Meta:
        model = User
        fields = [
            "username", "last_name", "first_name", "otasining_ismi", "telefon", "jins",
            "tugilgan_sana", "mahalla", "manzil", "oila_azolari",
        ]
        labels = {"username": "Login", "last_name": "Familiya", "first_name": "Ism"}
        help_texts = {"username": "Lotin harflari, raqamlar va @ . + - _ belgilari."}
        widgets = {"tugilgan_sana": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in ("last_name", "first_name", "telefon", "mahalla"):
            self.fields[f].required = True
        self.fields["telefon"].widget.attrs["placeholder"] = "+998 90 123 45 67"

    def clean_telefon(self):
        v = _telefon_tekshir(self.cleaned_data.get("telefon"))
        oxiri = "".join(c for c in v if c.isdigit())[-9:]
        if oxiri and any("".join(c for c in (u.telefon or "") if c.isdigit())[-9:] == oxiri
                         for u in User.objects.filter(is_active=True, telefon__endswith=oxiri[-2:])):
            raise forms.ValidationError("Bu raqam boshqa hisobga yozilgan. Agar raqam sizniki bo'lsa, mahalla raisiga murojaat qiling.")
        return v

    def save(self, commit=True):
        user = super().save(commit=False)
        user.rol = User.Rol.FUQARO
        user.rozilik_vaqt = timezone.now()
        if commit:
            user.save()
        return user


class ProfilForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "last_name", "first_name", "otasining_ismi", "telefon", "jins", "tugilgan_sana",
            "mahalla", "manzil", "oila_azolari",
        ]
        labels = {"last_name": "Familiya", "first_name": "Ism"}
        widgets = {"tugilgan_sana": DateInput()}
        help_texts = {"mahalla": "Mahallani o'zgartirsangiz, daftarlardagi holatingizni yangi mahalla yettiligi qayta ko'rib chiqadi."}

    def clean_telefon(self):
        return _telefon_tekshir(self.cleaned_data.get("telefon"))

    def save(self, commit=True):
        user = super().save(commit=False)
        # Boshqa mahallaga ko'chsa, daftarlar bo'yicha qarorni yangi mahalla yettiligi qayta ko'radi
        if "mahalla" in self.changed_data and user.ijtimoiy_toifali:
            user.daftar_tasdiqlangan = False
        if commit:
            user.save()
        return user


from django.contrib.auth.forms import AuthenticationForm


class FuqaroKirishForm(AuthenticationForm):
    """Faqat fuqarolar kiradi."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Login yoki parol noto'g'ri. Qaytadan urinib ko'ring.",
        "rol": "Bu hisob mahalla yettiligi a'zosiga tegishli. «Mahalla yettiligi uchun kirish» sahifasidan foydalaning.",
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.is_xodim:
            raise forms.ValidationError(self.error_messages["rol"], code="rol")


class XodimKirishForm(AuthenticationForm):
    """Faqat «Mahalla yettiligi» a'zolari va ma'murlar kiradi."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Login yoki parol noto'g'ri. Qaytadan urinib ko'ring.",
        "rol": "Bu sahifa faqat mahalla yettiligi a'zolari uchun. Fuqarolar «Fuqaro kirishi» sahifasidan kiradi.",
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_xodim:
            raise forms.ValidationError(self.error_messages["rol"], code="rol")
