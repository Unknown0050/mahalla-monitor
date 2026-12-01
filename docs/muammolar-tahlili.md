# Mahalla Monitor — muammolar tahlili va tuzatish rejasi

Tekshiruv sanasi: 29.11.2026. Loyihaning joriy holati: 89 test o'tadi, kodning 88% qismi testlar bilan qoplangan.

Har bir muammo kodda tekshirildi. Uchta muammo amalda qayta yaratib ko'rildi: Telegram orqali begona hisobga ulanish, dublikat algoritmining aniqligi va guruhlash tezligi.

## Ustuvorlik bo'yicha qisqa ro'yxat

| # | Muammo | Xavf | Taxminiy ish |
|---|---|---|---|
| 1 | Botda telefon orqali **begona hisobga ulanib qolish** | Kritik | 1 kun |
| 2 | Dublikat algoritmi: «bir joyda» qoidasi **gaz sizishini oddiy bosim muammosiga qo'shib yuboradi** | Yuqori | 2–3 kun |
| 3 | Kirishda parolni terib ko'rishga cheklov yo'q | Yuqori | 1 kun |
| 4 | Foydalanuvchi o'chirilsa, uning **murojaatlari ham o'chib ketadi** (CASCADE) | Yuqori | 0,5 kun |
| 5 | Murojaat rasmlari: ochiq havola, **EXIF'da GPS koordinatalari qoladi**, hajm chegarasi yo'q | Yuqori | 1 kun |
| 6 | Kirishlar jurnali yo'q (kim qaysi fuqaro ma'lumotini ochdi) | Yuqori | 2 kun |
| 7 | Avtomatik zaxira nusxa (backup) yo'q | Yuqori | 1 kun |
| 8 | Rejali vazifalar tizimi yo'q, bildirishnomalar fon oqimida yo'qolishi mumkin | O'rta | 2 kun |
| 9 | `muddat_nazorati` bir vaqtda ikki marta ishlasa, Harakat yozuvi va xabar ikki marta yaratiladi | O'rta | 0,5 kun |
| 10 | Bayram kunlari va ish kuni qilingan shanbalar hisobga olinmaydi | O'rta | 1 kun |
| 11 | Guruhlash O(n²): 2000 murojaatda sahifa ~20 soniya ochiladi | O'rta | 1 kun |
| 12 | `DEBUG` sukut bo'yicha yoqilgan, xatolar jurnali (LOGGING) yo'q | O'rta | 0,5 kun |
| 13 | CSV eksportda formula in'ektsiyasi | O'rta | 0,5 soat |
| 14 | Saytda kunlik murojaat chegarasi yo'q, ro'yxatdan o'tishda spamga qarshi himoya yo'q | Past | 0,5 kun |
| 15 | Xodim sessiyasi 2 hafta amal qiladi; GET so'rovlari bazaga yozadi | Past | 0,5 kun |
| 16 | Fuqaro profilini yettilikning barcha a'zolari to'liq ko'radi (ma'lumotni minimallashtirish) | Siyosat | 1 kun |
| 17 | Mahallalar chegarasidagi dublikatlar topilmaydi | Past | 0,5 kun |
| 18 | Testlanmagan qismlar: buyruqlar (0%), `telegram_bot/api.py` (26%), bot (73%) | O'rta | 2 kun |

Hammasi taxminan 3–4 hafta ish. 1–7-bandlar pilotdan oldin albatta bajarilishi kerak.

---

## 1. Botda telefon orqali begona hisobga ulanib qolish (kritik)

**Nima bo'ladi.** Saytda ro'yxatdan o'tishda telefon raqami tasdiqlanmaydi va takrorlanmasligi ham tekshirilmaydi. Bot esa fuqaro ulashgan raqamni topsa, o'sha hisobni hech qanday parolsiz ulaydi (`telegram_bot/bot.py`, `kontakt()` → `ulash()`).

**Amalda tekshirildi.** Ssenariy:
1. Hujumchi saytda jabrlanuvchining raqami bilan ro'yxatdan o'tdi.
2. Jabrlanuvchi botda o'z raqamini ulashdi.
3. Bot javobi: «✅ Hisobingiz ulandi», ya'ni **hujumchining hisobiga**.

Endi jabrlanuvchi bot orqali yuborgan barcha murojaatlar, shu jumladan oiladagi zo'ravonlik haqidagilari ham, paroli hujumchida bo'lgan hisobga tushadi.

**Tuzatish:**
- `User` modeliga `telefon_tasdiqlangan` maydonini qo'shish. U faqat Telegram kontakt orqali yoki ulash havolasi + kontakt orqali `True` bo'ladi.
- Bot raqam bo'yicha **faqat** shu hollarda ulaydi:
  - hisob botda yaratilgan bo'lsa;
  - hisobning telefoni avval tasdiqlangan bo'lsa.
- Saytda yaratilgan, telefoni tasdiqlanmagan hisob uchun bot «Saytga kiring → Profil → Telegram'ni ulash» deb javob beradi. Bu bir martalik kodli havola bo'lib, allaqachon mavjud.
- Faol hisoblar orasida telefonni yagona qilish: `UniqueConstraint(fields=["telefon_norm"], condition=Q(is_active=True))`. Raqam `+998XXXXXXXXX` ko'rinishiga keltiriladi.
- Ro'yxatdan o'tishda raqam band bo'lsa: «Bu raqam boshqa hisobga yozilgan — mahalla raisiga murojaat qiling».
- Test: yuqoridagi ssenariy endi ulamasligi kerak.

## 2. Dublikat algoritmi: aniqlik va to'liqlik

**Qanday o'lchandi.** Real tarzda yozilgan 34 ta murojaatdan sinov to'plami tuzildi:
- lotin va kirill yozuvlari;
- ruscha so'zlar («svet», «musor», «truba»);
- bir joyda turli muammolar;
- fuqaro masalani xato tanlagan holatlar.

To'plamda 561 juft murojaat bor, ulardan 34 tasi haqiqiy dublikat.

| | Aniqlik (precision) | To'liqlik (recall) | F1 |
|---|---|---|---|
| Hozirgi algoritm (chegara 0,60) | **0,51** | **0,53** | 0,52 |
| Taklif qilingan o'zgarishlar (prototip, chegara 0,45–0,50) | 0,75–0,76 | 0,76–0,79 | 0,76–0,77 |

Chegarani o'zgartirish deyarli yordam bermaydi: 0,45 dan 0,75 gacha F1 0,50–0,52 oralig'ida qoladi. Sabab — quyidagi qoidalarning tuzilishi.

**Topilgan sabablar (`core/dublikat.py`):**

1. **«Bir joyda» qoidasi.** Masala bir xil va masofa 50 m dan kam bo'lsa, matndan qat'i nazar ball kamida 0,75 bo'ladi. Natijada:
   - «gaz bosimi past» va «ko'chada gaz hidi, quvurdan sizyapti» dublikat deb topildi. Xavfli murojaat oddiy murojaatga birlashtirilsa, uning shoshilinchligi yo'qoladi;
   - chuqur, trotuar plitkasi va yo'l belgisi bir guruhga tushdi.

   Chegara 0,60 da topilgan 17 ta noto'g'ri dublikatning hammasi shu qoida sababli.
2. **Sinonimlar yo'q.** Shu juftlar o'xshash deb topilmadi:
   - svet / chiroq / fonar / yoritish;
   - musor / axlat / chiqindi;
   - truba / quvur;
   - tok / elektr;
   - vodoprovod / suv.
3. **Masala qat'iy bir xil bo'lishi shart.** Fuqaro «kanalizatsiya»ni «suv» deb yoki «transformator»ni «ko'cha chirog'i» deb tanlasa, dublikat topilmaydi.
4. **Zanjir effekti.** Guruhlash usuli (union-find) A≈B va B≈C bo'lsa, A va C o'xshamasa ham ularni bitta guruhga qo'shadi. Sinovda 3 xil muammo bitta 7 a'zoli guruhga tushdi.
5. **Manzil matnga qo'shilgan.** `matn_toliq` sarlavha, tavsif va manzildan iborat. Shuning uchun bir ko'chadagi turli muammolar o'xshab qoladi.

**Tuzatish (prototipda F1 0,52 → 0,77):**
- Joy yaqinligi **faqat bonus** bo'lsin. Matn o'xshashligi 0,15 dan past bo'lsa, ball 0,3 dan oshmasin.
- **Xavf belgilari:** gaz hidi, sizish, yong'in, qulash, quvur yorilishi. Xavfli va oddiy murojaat hech qachon dublikat deb taklif qilinmaydi.
- **Sinonimlar lug'ati** (`core/dublikat.py` ichida, ma'mur kengaytira oladi).
- **Yaqin masalalar:** {suv, kanal}, {elektr, yoritish}, {yo'l, obod}. Ular 0,1 jarima bilan solishtiriladi.
- Manzilni matn o'xshashligidan chiqarish (manzil joy sifatida hisoblanadi).
- **Guruhlash:** zanjir o'rniga har bir a'zo guruhning asosiy murojaatiga o'xshashi shart (complete/average linkage).
- **Eng samarali chora — kichik masalalar.** «Yo'l» ichida: chuqur, trotuar, yo'l belgisi yoki svetofor, ariq. Fuqaro formada bitta qo'shimcha tanlov qiladi, shu bilan qolgan noto'g'ri dublikatlarning ko'pi yo'qoladi.
- **Haqiqiy o'lchash:** `dublikat_baho` buyrug'ini qo'shish. Pilotda rais «birlashtirdi» yoki «bu dublikat emas» deb bosgan har bir juftlik belgilangan ma'lumotga aylanadi. Buyruq shu ma'lumotda aniqlik va to'liqlikni hisoblaydi va eng yaxshi chegarani tanlaydi. Shuning uchun «Dublikat emas» tugmasi va `DublikatQaror` modeli kerak.

> Diqqat: prototip shu sinov to'plamida sozlangan, shuning uchun 0,77 natija optimistik. Ilmiy ish uchun real murojaatlardan kamida 200–300 juftlikni ikki kishi mustaqil belgilashi va natija alohida (sozlashda ishlatilmagan) to'plamda o'lchanishi kerak. Ikki kishining kelishuvi Cohen kappa bilan o'lchanadi.

## 3. Kirishda parolni terib ko'rishni cheklash

**Hozir:** `/kirish/` va `/xodim/kirish/` sahifalarida urinishlar soni cheklanmagan. Ikki bosqichli kirish faqat Telegram ulanganlarni himoya qiladi.

**Tuzatish.** Tashqi kutubxonasiz, bazaga yoziladigan yechim. Bir nechta gunicorn jarayonida ham ishlaydi, Redis kerak emas.
- `KirishUrinish` modeli: login, IP, vaqt, natija (muvaffaqiyatli, xato, bloklangan).
- **Login bo'yicha:** 15 daqiqada 5 xato → 15 daqiqa blok. Har keyingi blok ikki baravar uzayadi, eng ko'pi 24 soat.
- **IP bo'yicha:** 1 soatda 30 xato → 1 soat blok (bir IP'dan ko'p loginni terib ko'rishga qarshi).
- Xabar hamma holatda bir xil: «Login yoki parol noto'g'ri yoki vaqtincha bloklangan». Login mavjudligini oshkor qilmaydi.
- IP faqat ishonchli proksi orqali olinadi. `X-Forwarded-For` header'ini faqat `DJANGO_BEHIND_PROXY=1` bo'lsa va oxirgi proksidan o'qish kerak, aks holda uni soxtalashtirish mumkin.
- Xodim hisobi bloklansa, raisga yoki ma'murga Telegram orqali ogohlantirish yuboriladi.
- Bu jadval kirishlar jurnali ham bo'ladi: profilda «Oxirgi kirishlar» ro'yxati.
- `django-axes` ham bor, lekin Unfold'dagi kabi Python 3.11 bilan versiya muammosi chiqmasligi uchun o'z yechimimiz qulayroq.

## 4. Foydalanuvchi o'chirilganda murojaatlar yo'qolishi

`Murojaat.muallif`, `KreditAriza.fuqaro`, `Hujjat.fuqaro` va `DaftarTavsiya.fuqaro` bog'lanishlari `on_delete=CASCADE`. Ma'mur fuqaro hisobini o'chirsa, uning barcha murojaatlari ham o'chadi: rasmiy yozuvlar va statistika yo'qoladi.

**Tuzatish:**
- Bu bog'lanishlarni `PROTECT` qilish.
- O'chirish o'rniga **anonimlashtirish** amali:
  - ism, telefon, manzil, tug'ilgan sana tozalanadi va `is_active=False` qilinadi;
  - murojaatlar «anonim fuqaro» nomi bilan saqlanadi.
- Bu shaxsiy ma'lumotlar qonuniga ham mos: fuqaro rozilikni qaytarib olsa, ma'lumot o'chiriladi, lekin hisobot buzilmaydi.

## 5. Murojaat rasmlari

- **Ochiq havola.** Serverda `media/murojaat/...` rasmlari Nginx orqali to'g'ridan-to'g'ri beriladi. Havola tasodifiy, lekin u ulashilsa, maxfiy murojaat rasmi ham har kimga ochiladi. **Tuzatish:** rasm alohida view orqali ochilsin, u `korish_mumkin()` huquqini tekshiradi. Fayl Nginx `X-Accel-Redirect` va `internal` papka orqali beriladi — hujjatlar uchun allaqachon shunday qilingan.
- **EXIF.** Telefon rasmida GPS koordinatalar, telefon modeli va vaqt saqlanadi. Hozir ular olib tashlanmaydi. **Tuzatish:** saqlashda Pillow bilan rasmni qayta yozish (EXIF'siz), aylanishni `ImageOps.exif_transpose` bilan to'g'rilash, eng uzun tomonni 2000 px gacha kichraytirish.
- **Hajm.** `FILE_UPLOAD_MAX_MEMORY_SIZE` hajm chegarasi emas. **Tuzatish:** formada 8 MB va faqat JPEG/PNG/WebP cheklovi, Nginx'da `client_max_body_size 12m`.

## 6. Kirishlar jurnali (kim qaysi fuqaro ma'lumotini ochdi)

**Model** `KorishJurnali`: kim, qachon, amal, obyekt turi va ID, qaysi fuqaroga tegishli, IP. Amal turlari: ko'rish, yuklab olish, eksport, tahrir.
- O'zgartirib ham, o'chirib ham bo'lmaydi (admin'da faqat o'qish). 3 yil saqlanadi.

**Qayerga ulanadi:**
- `core.fuqaro` (fuqaro profili);
- murojaat sahifasi (ko'ruvchi muallifning o'zi bo'lmasa);
- hujjat yuklab olish;
- CSV eksportlar va kunlik hisobot;
- admin'dagi o'zgartirish sahifalari (umumiy ModelAdmin mixin orqali);
- xaritadagi maxfiy nuqtalar.

**Ko'rinishi:**
- Ma'mur: filtrlar va «g'ayrioddiy faollik» (1 soatda 50+ fuqaro profili ochilgan).
- Fuqaro profilida «Ma'lumotlaringizni kim ko'rdi» bo'limi. Bu shaffoflik va ishonch uchun, davlat tizimlarida ham tobora talab qilinmoqda.

**Muhim:** jurnal ham shaxsiy ma'lumot. Unga faqat ma'mur kiradi.

## 7. Avtomatik zaxira nusxa

**`zaxira` buyrug'i:**
- PostgreSQL bo'lsa `pg_dump -Fc`, SQLite bo'lsa Python'ning `sqlite3.backup()` funksiyasi. Ishlab turgan SQLite faylini oddiy nusxalash buzilgan nusxa berishi mumkin.
- Nusxa va `media/` siqiladi va `.env`dagi kalit bilan shifrlanadi.
- Saqlash tartibi: 7 kunlik, 4 haftalik, 12 oylik nusxa, eskilari o'chiriladi.
- Nusxa boshqa serverga yoki diskka ko'chiriladi (rsync yoki S3 mos ombor). Bir serverdagi nusxa nusxa hisoblanmaydi.
- Natija admin bosh sahifasida ko'rinadi: «Oxirgi zaxira: bugun 03:00 ✓». 26 soatdan oshsa, qizil ogohlantirish chiqadi.
- **Oyiga bir marta tiklashni sinash** (`zaxira --tekshir`). U nusxani vaqtinchalik bazaga ochib, yozuvlar sonini solishtiradi.

## 8. Rejali vazifalar va bildirishnomalar

**Hozir:**
- `muddat_nazorati` kabinet, ro'yxat va hisobot sahifalari ochilganda hamda bot ichida ishlaydi.
- `ustuvorlik_yangila` umuman avtomatik ishlamaydi.
- Eskirgan sessiyalar va ikki bosqichli kirish kodlari tozalanmaydi.
- Bildirishnomalar `threading.Thread(daemon=True)` orqali yuboriladi. Server qayta ishga tushsa yoki Telegram vaqtincha ishlamasa, xabar qayta urinishsiz **yo'qoladi**. Telegram'ning 429 javobi («retry_after») ham hisobga olinmaydi.

**Tuzatish:**
- **Bitta buyruq:** `python manage.py rejali`. U quyidagilarni bajaradi:
  - `muddat_nazorati`;
  - `ustuvorlik_yangila`;
  - `clearsessions`;
  - eski kodlar va ulash havolalarini tozalash;
  - kunlik eslatma;
  - tunda zaxira.

  Har vazifa uchun «oxirgi muvaffaqiyatli ishga tushish» yozib boriladi va admin bosh sahifasida ko'rsatiladi.
- **Ishga tushirish:** Linux'da systemd timer yoki cron (har 15 daqiqada), Windows'da Task Scheduler. README'ga ikkalasi uchun tayyor sozlama yoziladi.
- **Navbatli jo'natish (outbox):**
  - `notify.yubor()` xabarni darhol yubormaydi, `ChiquvchiXabar` jadvaliga yozadi (holat, urinish, keyingi urinish vaqti, xato matni).
  - Doim ishlab turgan bot jarayoni har aylanishda navbatni bo'shatadi: soniyasiga 25 xabardan oshmaydi, 429 kelsa `retry_after` qadar kutadi, xato bo'lsa 1, 5, 30 daqiqadan keyin qayta urinadi, 5 urinishdan keyin «xato» holatiga o'tadi.
  - Fon oqimlari butunlay olib tashlanadi.
- Sahifalardan `muddat_nazorati()` chaqiruvi olib tashlanadi. Rejali vazifa 2 soatdan beri ishlamagan bo'lsa, zaxira sifatida qoldirish mumkin.

## 9. `muddat_nazorati`dagi poyga holati (race condition)

Kabinet sahifasini ikki xodim bir vaqtda ochsa, ikkala so'rov ham `eskalatsiya=0` bo'lgan murojaatni ko'radi. Natijada Harakat yozuvi va Telegram xabari ikki marta yaratiladi.

**Tuzatish:** shartli yangilash.

```python
n = Murojaat.objects.filter(pk=m.pk, eskalatsiya=0).update(eskalatsiya=1, eskalatsiya_vaqt=hozir)
if n:  # faqat shu so'rov o'zgartirgan bo'lsa
    Harakat.objects.create(...)
```

Ogohlantirish va hokimlik bosqichlari ham xuddi shunday tuzatiladi. Bu 8-band bajarilgandan keyin ham kerak.

## 10. Bayram kunlari

**Hozir:** `core/yettilik.py`, `ish_kuni_qosh()` faqat shanba va yakshanbani o'tkazib yuboradi.

O'zbekistonda dam olish kunlari har yili Prezident qarori bilan o'zgaradi. Masalan, 2026 yilda:
- 2-yanvar, 28–29-may va 31-avgust qo'shimcha dam olish kuni;
- 8-mart 9-martga, Navro'z 23-martga, 9-may 11-mayga ko'chirilgan;
- besh kunlik ish haftasi uchun 12-dekabr (shanba) ish kuni, uning o'rniga 31-dekabr dam olish kuni.

Ramazon va Qurbon hayit sanalari ham har yili alohida e'lon qilinadi. Shuning uchun bayramlarni kodga yozib bo'lmaydi, ular **ma'lumot** bo'lishi kerak.

**Tuzatish:**
- `IshKalendari` modeli: sana (yagona), tur (`dam` yoki `ish` — ish kuni qilingan shanba), izoh. Admin'da tahrirlanadi.
- `kalendar_yukla 2027` buyrug'i doimiy bayramlarni qo'shadi: 1-yanvar, 8-mart, 21-mart, 9-may, 1-sentabr, 1-oktabr, 8-dekabr. Ko'chirishlar va hayitlarni ma'mur qarordan kiritadi.
- `ish_kuni_qosh()` dam olish kunlari to'plamini keshdan oladi (kalendar o'zgarsa kesh tozalanadi).
- Admin bosh sahifasida ogohlantirish: «Keyingi yil kalendari hali kiritilmagan» (dekabrdan boshlab).
- **Qonuniy muddat.** «Jismoniy va yuridik shaxslarning murojaatlari to'g'risida»gi Qonun 28-moddasi: ariza va shikoyat 15 kun ichida, taklif 1 oy ichida ko'rib chiqiladi. Bu kalendar kunlari. Oxirgi kun dam olish kuniga to'g'ri kelsa nima bo'lishini modda aniq aytmaydi. Shuning uchun bu sozlama bo'lsin (`MUDDAT_SURILSIN`, sukut bo'yicha — surilmaydi, ya'ni fuqaro foydasiga). Yakuniy qarorni yurist bersin.

## 11. Guruhlash tezligi

**O'lchandi:**

| Murojaatlar soni | Vaqt |
|---|---|
| 300 | 0,4 s |
| 1000 | 4,9 s |
| 2000 | 19,5 s |

Tuman miqyosidagi ma'mur sahifasi shuning uchun ochilmay qoladi. Sabablar:
- har bir juftlik uchun matn qaytadan normallashtiriladi;
- 300 m dan uzoq juftliklar ham solishtiriladi.

**Tuzatish:**
- So'z o'zaklarini har murojaat uchun **bir marta** hisoblash.
- Murojaatlarni masala va ~300 m katakcha (geohash) bo'yicha guruhlab, faqat qo'shni kataklarni solishtirish.
- Natijani keshlab, murojaat yaratilganda yangilash.
- Shunda 2000 ta murojaat 1 soniyadan kam vaqtda guruhlanadi.

## 12. Sozlamalar va xatolar jurnali

- `DEBUG = os.environ.get("DJANGO_DEBUG", "1")`: serverda `.env` unutilsa, sayt DEBUG rejimida ochiladi va xato sahifasi kod hamda sozlamalarni ko'rsatadi. **Tuzatish:** sukut bo'yicha `0`, ishlab chiqishda `.env`da `DJANGO_DEBUG=1`.
- `LOGGING` va `ADMINS` yo'q: serverdagi xatolar hech qayerga yozilmaydi. **Tuzatish:**
  - aylanma faylga (`logs/mahalla.log`, 10 MB × 10) yozish;
  - jiddiy xatolar haqida ma'murga Telegram orqali xabar (o'zimizning handler);
  - ixtiyoriy ravishda Sentry.
- `IKKI_BOSQICH_XODIM` qatoridagi izoh adashib qolgan (u `TELEGRAM_SYNC` haqida). Mayda xato.
- README'da `whitenoise` tilga olingan, lekin `requirements.txt`da ham, sozlamalarda ham yo'q.

## 13. CSV formula in'ektsiyasi

Fuqaro sarlavhani `=HYPERLINK("http://...")` yoki `=cmd|...` bilan boshlasa, Excel CSV'ni ochganda uni formula sifatida bajaradi. Bu `murojaat/admin.py` va `core/monitoring.py`dagi eksportlarga tegishli.

**Tuzatish:** matn `= + - @ \t \r` belgilaridan biri bilan boshlansa, oldiga `'` qo'yadigan yordamchi funksiya.

## 14–15. Spam va sessiyalar

- **Kunlik chegara.** Botda kuniga 5 ta murojaat chegarasi bor, saytda yo'q. Shu chegarani `services.yarat()` ichiga ko'chirib, ikkala kanal uchun umumiy qilish kerak.
- **Ro'yxatdan o'tish.** IP bo'yicha 1 soatda 5 ta hisob. Telefon tasdiqlansa (1-band), spam o'z-o'zidan kamayadi.
- **Xodim sessiyasi.** Hozir standart 2 hafta. Xodim uchun 8 soat va 30 daqiqa harakatsizlikdan keyin chiqish; fuqaro uchun 14 kun qolishi mumkin.
- **GET so'rovlarda bazaga yozish.** `dublikatlar` sahifasi har ochilishda barcha ballarni yangilab saqlaydi, `muddat_nazorati` ham sahifalarda ishlaydi. 8-banddan keyin bular rejali vazifaga ko'chadi.

## 16. Ma'lumotni minimallashtirish (siyosat masalasi)

Yettilikning barcha a'zolari fuqaro profilini to'liq ko'radi: daftarlar, kredit arizalari, hujjatlar. Masalan, soliq inspektoriga «Ayollar daftari» yoki kredit arizasi kerakmi?

**Taklif:** profil bloklariga lavozim bo'yicha ruxsat jadvali (`core/yettilik.py`da). Har bir a'zo faqat o'z masalalariga tegishli bloklarni ko'radi, rais va ma'mur hammasini ko'radi.

## 17. Mahallalar chegarasi

Dublikat nomzodlari faqat o'sha mahalla ichidan olinadi. Ikki mahalla chegarasidagi yo'l yoki quvur muammosi ikki joyda alohida qoladi.

**Tuzatish:** joylashuv berilgan bo'lsa, 300 m radiusdagi qo'shni mahalla murojaatlari ham «boshqa mahallada ham shunday murojaat bor» deb ko'rsatiladi. Birlashtirish uchun ikkala raisning roziligi kerak.

## 18. Testlanmagan qismlar

| Qism | Hozir | Qanday testlanadi |
|---|---|---|
| `muddat_nazorati`, `ustuvorlik_yangila` buyruqlari | 0% | `call_command()` + natijani tekshirish |
| `telegram_bot` buyrug'i (polling) | 0% | `--bir-marta` rejimi + soxta `api.call` |
| `telegram_bot/api.py` | 26% | `urllib.request.urlopen`ni mock qilish: 200, 429, 403, tarmoq xatosi |
| `bot.py` | 73% | qolgan tarmoqlar: xato kiritishlar, bekor qilish, chegaralar |

Yangi qismlar (outbox, rejali, zaxira, jurnal, kalendar) ham birinchi kundan testlar bilan yoziladi. Maqsad — 92% qoplanish.

---

## Bajarish tartibi

1. **1-hafta (xavfsizlik):** 1, 3, 4, 5, 12, 13-bandlar.
2. **2-hafta (ishonchlilik):** 7, 8, 9, 10, 18-bandlar.
3. **3-hafta (sifat):** 2, 11, 6-bandlar.
4. **4-hafta (siyosat):** 14, 15, 16, 17-bandlar; pilotga tayyorgarlik.

Pilotning birinchi oyida dublikat qarorlarini yig'ib, 2-banddagi o'lchashni real ma'lumotda qayta bajarish kerak. Bu ilmiy ishning asosiy natijalaridan biri bo'ladi.

## Manbalar

- [«Jismoniy va yuridik shaxslarning murojaatlari to'g'risida»gi Qonun (lex.uz)](https://lex.uz/docs/-3336169)
- [2026 yilda qo'shimcha ishlanmaydigan kunlar va dam olish kunlarini ko'chirish to'g'risida (yuz.uz)](https://yuz.uz/uz/news/2026-yilda-rasmiy-sanalarni-nishonlash-davrida-qoshimcha-ishlanmaydigan-kunlarni-belgilash-va-dam-olish-kunlarini-kochirish-togrisida)
