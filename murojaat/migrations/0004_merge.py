"""Ikki parallel o'zgarish birlashtiriladi: tasodifiy rasm nomi va 2-bosqich (dublikat, ustuvorlik bali)."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("murojaat", "0003_dublikat_ustuvorlik"),
        ("murojaat", "0003_rasm_tasodifiy_nom"),
    ]
    operations = []
