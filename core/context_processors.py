def site(request):
    from telegram_bot import api

    # Telegram bot o'chiq bo'lsa (sukut), saytdagi barcha Telegram havolalari va bo'limlari yashiriladi
    from accounts import demo

    d = {"SITE_NAME": "Mahalla Monitor", "TELEGRAM_YOQILGAN": api.yoqilgan(), "DEMO_REJIM": demo.yoqilgan()}
    if d["DEMO_REJIM"]:
        d["DEMO"] = {"parol": demo.PAROL, "ikkinchi": demo.IKKINCHI_PAROL,
                     "fuqaro": demo.HISOBLAR_FUQARO, "xodim": demo.HISOBLAR_XODIM}
    return d
