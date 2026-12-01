from django import forms

from accounts.models import User

from .models import Murojaat


class MurojaatForm(forms.ModelForm):
    class Meta:
        model = Murojaat
        fields = ["turi", "kategoriya", "kichik_masala", "sarlavha", "matn", "kocha", "manzil", "tasir_oila", "ustuvorlik",
                  "xavfli", "rasm", "lat", "lon"]
        error_messages = {"kategoriya": {"required": "Masalani tanlang."}}
        widgets = {
            "sarlavha": forms.TextInput(attrs={"placeholder": "Masalan: ko'chamizda 3 kundan beri suv yo'q"}),
            "matn": forms.Textarea(attrs={"rows": 5, "placeholder": "Muammo qachondan beri bor, kimlarga ta'sir qilmoqda, avval murojaat qilganmisiz"}),
            "tasir_oila": forms.NumberInput(attrs={"min": 1, "max": 5000}),
            "lat": forms.HiddenInput(), "lon": forms.HiddenInput(),
        }
        labels = {"tasir_oila": "Muammo taxminan nechta oilaga ta'sir qiladi", "kocha": "Ko'cha",
                  "kichik_masala": "Aniqroq nima muammo? (ixtiyoriy)", "xavfli": "Hayot yoki sog'liq uchun xavfli"}
        help_texts = {"ustuvorlik": "Hayot yoki sog'liqqa xavf bo'lsa, «Shoshilinch»ni tanlang.", "rasm": "Ixtiyoriy, 8 MB gacha (JPEG, PNG, WebP). Rasmdagi joylashuv va telefon ma'lumotlari saqlanmaydi.",
                      "kichik_masala": "Tanlasangiz, bir joydagi turli muammolar (masalan, chuqur va svetofor) adashtirilmaydi.",
                      "xavfli": "Gaz hidi, uzilgan elektr simi, ochiq lyuk, qulash xavfi. Bunday murojaat darhol shoshilinch deb belgilanadi.",
                      "tasir_oila": "Faqat o'zingiz bo'lsa — 1. Butun ko'cha bo'lsa — taxminiy son. Ustuvorlikni aniqlashda hisobga olinadi.",
                      "turi": "Ariza va shikoyat 15 kunda, taklif 1 oygacha ko'rib chiqiladi (murojaatlar to'g'risidagi qonun).",
                      "kocha": "Muammo qaysi ko'chada — mahalla infratuzilma pasportida hisobga olinadi."}

    def clean_sarlavha(self):
        s = self.cleaned_data["sarlavha"].strip()
        if len(s) < 8:
            raise forms.ValidationError("Muammoni kamida 8 belgida yozing.")
        return s

    def __init__(self, *args, mahalla=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tasir_oila"].required = False
        self.fields["turi"].required = False
        from core.models import Kocha
        self.fields["kocha"].queryset = Kocha.objects.filter(mahalla=mahalla) if mahalla else Kocha.objects.none()
        self.fields["kocha"].required = False
        self.fields["kocha"].empty_label = "— tanlanmagan —"

    def clean(self):
        d = super().clean()
        lat, lon = d.get("lat"), d.get("lon")
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            d["lat"] = d["lon"] = None
        if not d.get("tasir_oila"):
            d["tasir_oila"] = 1
        if not d.get("turi"):
            d["turi"] = "ariza"
        return d

    def clean_kichik_masala(self):
        v = self.cleaned_data.get("kichik_masala") or ""
        k = self.data.get("kategoriya") or ""
        return v if v.startswith(f"{k}:") else ""

    def clean_rasm(self):
        from django.conf import settings

        from core.rasm import _och

        r = self.cleaned_data.get("rasm")
        if r:
            if r.size > settings.MUROJAAT_RASM_MAX_MB * 1024 * 1024:
                raise forms.ValidationError(f"Rasm hajmi {settings.MUROJAAT_RASM_MAX_MB} MB dan oshmasligi kerak.")
            _och(r)   # haqiqatan rasmmi, ruxsat etilgan formatmi (JPEG/PNG/WebP)
        return r


class XodimMurojaatForm(forms.ModelForm):
    izoh = forms.CharField(label="Izoh (fuqaroga ko'rinadi)", required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def clean_kichik_masala(self):
        v = self.cleaned_data.get("kichik_masala") or ""
        return v if v.startswith(f"{self.instance.kategoriya}:") else ""

    class Meta:
        model = Murojaat
        fields = ["holat", "ustuvorlik", "masul", "kichik_masala", "xavfli", "yuqori_organ", "tashqi_raqam"]
        labels = {"yuqori_organ": "Tashqi tashkilotga yuborilgan", "kichik_masala": "Aniqroq muammo"}
        help_texts = {"yuqori_organ": "Masala mahalla darajasida hal bo'lmasa — qayerga yuborilgani", "masul": "Boshqa a'zoga o'tkazish mumkin",
                      "tashqi_raqam": "O'sha tashkilotdagi murojaat raqami — kuzatib borish uchun"}

    def __init__(self, *args, mahalla=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = User.objects.filter(rol=User.Rol.XODIM)
        if mahalla:
            qs = qs.filter(mahalla=mahalla)
        self.fields["masul"].queryset = qs
        self.fields["masul"].label_from_instance = lambda u: f"{u.get_lavozim_display()}: {u.fio}"
        k = getattr(self.instance, "kategoriya", "")
        self.fields["kichik_masala"].choices = [("", "— aniq emas —")] + [c for c in self.fields["kichik_masala"].choices if c[0].startswith(f"{k}:")]


class IzohForm(forms.Form):
    matn = forms.CharField(label="Izoh qo'shish", widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Qo'shimcha ma'lumot yoki savol"}), max_length=2000)


class UzaytirishForm(forms.Form):
    kun = forms.IntegerField(label="Necha kunga", min_value=1, max_value=30, initial=15)
    sabab = forms.CharField(label="Sabab (fuqaroga yuboriladi)", min_length=10, max_length=255,
                            widget=forms.TextInput(attrs={"placeholder": "Masalan: suv ta'minoti korxonasidan javob kutilmoqda"}))
