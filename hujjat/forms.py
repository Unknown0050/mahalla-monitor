import os

from django import forms
from django.conf import settings

from accounts.models import User

from .models import Hujjat


class HujjatForm(forms.ModelForm):
    class Meta:
        model = Hujjat
        fields = ["fayl", "tur", "nomi", "izoh", "ichki", "fuqaro"]
        widgets = {"izoh": forms.TextInput(attrs={"placeholder": "Ixtiyoriy"})}
        help_texts = {"fayl": ""}

    def __init__(self, *args, user=None, reyestr=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["nomi"].required = False
        self.fields["nomi"].widget.attrs["placeholder"] = "Bo'sh qolsa, fayl nomi olinadi"
        exts = ", ".join(e.upper() for e in settings.HUJJAT_KENGAYTMALAR)
        self.fields["fayl"].help_text = f"{exts}; {settings.HUJJAT_MAX_MB} MB gacha"
        self.fields["fayl"].widget.attrs["accept"] = ",".join("." + e for e in settings.HUJJAT_KENGAYTMALAR)
        if not (user and user.is_xodim):
            del self.fields["ichki"]
            self.fields["tur"].choices = [c for c in Hujjat.Tur.choices if c[0] in Hujjat.FUQARO_TURLARI]
        if reyestr and user and user.is_xodim:
            qs = User.objects.filter(rol=User.Rol.FUQARO).order_by("last_name", "first_name")
            if not user.is_admin:
                qs = qs.filter(mahalla=user.mahalla)
            self.fields["fuqaro"].queryset = qs
            self.fields["fuqaro"].required = False
            self.fields["fuqaro"].empty_label = "Mahalla hujjati (fuqaroga biriktirilmagan)"
            self.fields["fuqaro"].label_from_instance = lambda u: f"{u.fio or u.username}" + (f" · {u.manzil}" if u.manzil else "")
            self.fields["fuqaro"].label = "Fuqaro kartochkasiga biriktirish"
        else:
            del self.fields["fuqaro"]

    def clean_fayl(self):
        f = self.cleaned_data["fayl"]
        if f.size > settings.HUJJAT_MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"Fayl hajmi {settings.HUJJAT_MAX_MB} MB dan oshmasligi kerak.")
        if f.size == 0:
            raise forms.ValidationError("Fayl bo'sh.")
        # PDF imzosini tekshirish (kengaytmasi o'zgartirilgan fayllarga qarshi)
        if f.name.lower().endswith(".pdf"):
            head = f.read(5)
            f.seek(0)
            if head != b"%PDF-":
                raise forms.ValidationError("Fayl haqiqiy PDF emas.")
        return f

    def clean(self):
        d = super().clean()
        f = d.get("fayl")
        if f and not d.get("nomi"):
            d["nomi"] = os.path.splitext(os.path.basename(f.name))[0][:200]
        return d

    def save(self, commit=True):
        h = super().save(commit=False)
        h.asl_nomi = os.path.basename(self.cleaned_data["fayl"].name)[:255]
        h.hajm = self.cleaned_data["fayl"].size
        h.nomi = self.cleaned_data["nomi"]
        h.yuklagan = self.user
        if commit:
            h.save()
        return h
