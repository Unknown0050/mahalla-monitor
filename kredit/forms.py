from django import forms

from .models import KreditAriza


class ArizaForm(forms.ModelForm):
    rozilik = forms.BooleanField(
        label="Ma'lumotlarim mahalla yettiligi va bank tomonidan arizani ko'rib chiqish uchun ishlatilishiga roziman",
        required=True,
    )

    class Meta:
        model = KreditAriza
        fields = ["summa", "muddat_oy", "ish_orni", "loyiha"]
        widgets = {"loyiha": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, dastur=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.dastur = dastur
        if dastur:
            self.fields["summa"].widget.attrs.update({"min": int(dastur.min_summa), "max": int(dastur.max_summa), "step": 100000})
            self.fields["muddat_oy"].widget.attrs.update({"min": dastur.imtiyozli_oy + 1, "max": dastur.muddat_oy})
            self.fields["summa"].help_text = f"{dastur.min_summa:,.0f} — {dastur.max_summa:,.0f} so'm".replace(",", " ")
            self.fields["muddat_oy"].help_text = f"{dastur.muddat_oy} oygacha, shundan {dastur.imtiyozli_oy} oy imtiyozli davr"

    def clean_loyiha(self):
        t = self.cleaned_data["loyiha"].strip()
        if len(t) < 40:
            raise forms.ValidationError("Loyihani batafsilroq yozing (kamida 40 belgi): nima qilasiz, kredit nimaga sarflanadi.")
        return t


class XodimArizaForm(forms.ModelForm):
    class Meta:
        model = KreditAriza
        fields = ["holat", "yettilik_xulosasi"]
        widgets = {"yettilik_xulosasi": forms.Textarea(attrs={"rows": 4, "placeholder": "Yettilik majlisi qarori, oilaning ahvoli, loyihaning hayotiyligi"})}
