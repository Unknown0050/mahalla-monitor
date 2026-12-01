# Mahalla Monitor — yechimlarning chuqur tahlili

Sana: 29.11.2026. Bu hujjat `muammolar-tahlili.md`ning davomi.

Har bir muammo bo'yicha quyidagilar yozilgan:
- ildiz sababi;
- ko'rib chiqilgan yechim variantlari;
- tanlangan yechim va uning sababi;
- sinov natijasi;
- yechimdan keyin ham qoladigan xavf.

Yechimlarning eng muhimlari loyihaning **alohida nusxasida, Python 3.11 da** amalda sinab ko'rildi. Asosiy loyiha kodi o'zgartirilmadi.

## Sinab ko'rilgan yechimlar natijasi

| Muammo | Yechimdan oldin | Yechimdan keyin |
|---|---|---|
| Bot orqali begona hisobga ulanish | Hujumchi hisobiga ulandi | Ulanmaydi, foydalanuvchiga to'g'ri yo'l ko'rsatiladi (4 ta yangi test) |
| Kirishda parolni terib ko'rish | Cheklov yo'q | django-axes 9.1.0: 5 xatodan keyin blok (HTTP 429), ikki bosqichli kirish bilan mos ishlaydi |
| Muddat nazoratining poyga holati | 1 ta o'rniga 2 ta yozuv va 2 ta xabar | 1 ta yozuv |
| Dublikat aniqligi (**mustaqil** sinov to'plami) | F1 0,57 | F1 0,87 |
| Guruhlash, 2000 ta murojaat | 19,5 s | Har yangi murojaat uchun 16 ms (oldindan hisoblash) |
| Rasmdagi GPS va telefon modeli | Saqlanadi | Olib tashlanadi, rasm 10 baravar kichrayadi |
| Bayramlar | Hisobga olinmaydi | 2026 kalendarida 4 ta holatdan 4 tasida sana o'zgardi |

Nusxadagi barcha **97 test** o'tdi: asosiy loyihadagi 89 tasi va 8 ta yangi test (django-axes uchun 3 ta, bot ulanishi uchun 4 ta, poyga holati uchun 1 ta).

---

## 1. Bot orqali begona hisobga ulanish

**Ildiz sababi.** Tizim telefon raqamini ikki xil ishonch darajasida qabul qiladi, lekin ularni farqlamaydi:
- **saytda** raqamni foydalanuvchi o'zi yozadi, u hech qanday tasdiqlanmaydi;
- **botda** raqamni Telegram tasdiqlaydi: kontakt «o'zingizning raqamingizni ulashing» tugmasi orqali keladi va `contact.user_id == from.id` tekshiriladi.

Bot tasdiqlangan raqamni tasdiqlanmagan raqam bilan solishtirib, mos kelsa hisobni ulaydi. Shu sababli raqamni birinchi bo'lib saytga yozgan kishi hisob egasi bo'lib qoladi.

**Variantlar:**

| Variant | Afzalligi | Kamchiligi |
|---|---|---|
| A. Saytda SMS kod bilan tasdiqlash | Eng ishonchli, Telegram'siz ham ishlaydi | SMS shlyuz kerak (Eskiz, Play Mobile): pullik, shartnoma va API kalit talab qiladi |
| B. Bot raqam bo'yicha faqat **tasdiqlangan** hisobni ulaydi, saytdagi hisob faqat ulash havolasi orqali ulanadi | Xarajatsiz, mavjud havola mexanizmidan foydalanadi | Saytda ro'yxatdan o'tgan fuqaro botga bir marta saytdagi havola orqali kirishi kerak |
| C. Raqamni yagona qilish | Bir raqam ikki hisobda bo'lmaydi | O'zi yetarli emas: hujumchi raqamni birinchi bo'lib yozib olishi mumkin |

**Tanlangan yechim: B + C.** A esa kelajak uchun qoladi.
- `User.telefon_tasdiqlangan` maydoni qo'shiladi. U faqat Telegram kontakti orqali `True` bo'ladi. Ma'lumotlar migratsiyasi botda ro'yxatdan o'tganlarga avtomatik `True` qo'yadi.
- Bot raqam bo'yicha **faqat tasdiqlangan** hisobni ulaydi. Tasdiqlanmagan hisob uchun javob: «saytga parolingiz bilan kiring → Profil → Telegram'ni ulash».
- Foydalanuvchi havola orqali ulangandan keyin o'z kontaktini ulashsa va raqam mos kelsa, raqam tasdiqlanadi. Shundan keyin u boshqa qurilmadan ham raqam orqali ulana oladi.
- Ro'yxatdan o'tishda band raqam rad etiladi: «Bu raqam boshqa hisobga yozilgan — mahalla raisiga murojaat qiling».

**Sinov (nusxada).** 4 ta yangi test yozildi:
- hujumchi ssenariysi endi **ulanmaydi**;
- band raqam bilan ro'yxatdan o'tib bo'lmaydi;
- havola orqali ulanish raqamni tasdiqlaydi, keyin raqam bo'yicha ulanish ishlaydi;
- botda ro'yxatdan o'tish o'zgarishsiz ishlaydi.

Eski `test_telefon_orqali_ulash` testi yangi qoidaga moslab yangilandi.

**Qolgan xavf:**
- Eski ma'lumotlarda bir raqamga ikki hisob yozilgan bo'lishi mumkin. Migratsiyadan oldin ularni aniqlash buyrug'i kerak. Ma'mur ularni qo'lda hal qiladi.
- Raqam egasi o'zgarishi mumkin (operator raqamni boshqa odamga beradi). Shuning uchun ma'murda «tasdiqni bekor qilish» amali bo'lishi kerak.

## 2. Kirishda parolni terib ko'rishni cheklash

**Ildiz sababi.** Django'da login urinishlarini cheklash standart holatda yo'q, loyihada ham qo'shilmagan.

**Variantlar:**

| Variant | Afzalligi | Kamchiligi |
|---|---|---|
| A. `django-axes` 9.1.0 | Yetuk va keng qo'llanadi; urinishlar va kirishlar jurnali, admin, `axes_reset` buyrug'i, proksi ortidagi IP'ni aniqlash bor | Yangi bog'liqlik qo'shiladi; 9.x Python ≥3.11 talab qiladi, keyingi versiya 3.11 ni tashlashi mumkin, shuning uchun versiya qat'iy belgilanadi |
| B. O'zimiz yozgan `KirishUrinish` modeli (~80 qator) | Bog'liqlik yo'q, to'liq nazorat | Proksi, IP va chegaraviy holatlarni o'zimiz yozib, testlashimiz kerak |
| C. `django-ratelimit` (keshga asoslangan) | Yengil | Bir nechta jarayonda umumiy kesh (Redis) kerak; jurnal yo'q |

**Tanlangan yechim: A, `django-axes==9.1.0`.** Avvalgi tahlilda B ni tavsiya qilgandim, chunki Unfold'dagi Python versiya muammosi takrorlanishidan xavotir bor edi. Endi tekshirdim: 9.1.0 versiyasi (22.11.2026) Python 3.11 va Django 5.2 ni rasman qo'llab-quvvatlaydi va Python 3.11 venv'ga muammosiz o'rnatildi. Uning `AccessLog` jadvali kirishlar tarixi vazifasini ham bajaradi, ya'ni 6-bandning bir qismini ham yopadi.

**Sinov (nusxada, Python 3.11):**
- 5 ta xato urinishdan keyin to'g'ri parol bilan ham kirib bo'lmaydi (HTTP 429);
- har xil IP'lardan qilingan 5 ta xato urinish ham hisobni bloklaydi;
- ikki bosqichli kirish axes bilan birga to'g'ri ishlaydi;
- qolgan barcha testlar o'tdi.

**Integratsiyada chiqqan ikkita muammo:**
1. Ikkita autentifikatsiya backend'i bo'lganda, ro'yxatdan o'tgandan keyingi avtomatik kirish (`accounts/views.py:23`) `AttributeError` berdi. Tuzatish: `login(request, user, backend="django.contrib.auth.backends.ModelBackend")`.
2. Testlardagi `client.login()` so'rovsiz ishlaydi, axes esa buni rad etadi (17 ta xato). Tuzatish: testlarda `AXES_ENABLED=False`, axes testlarida `override_settings(AXES_ENABLED=True)`.

**Sozlamalar:**
```python
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "accounts/bloklangan.html"   # xom "429" o'rniga tushunarli sahifa
AXES_IPWARE_PROXY_COUNT = 1                          # Nginx ortida
```

**Muhim tanlov — kimni bloklash:**
- **Login bo'yicha bloklash:** botnetga qarshi kuchli. Lekin begona odam raisning loginini ataylab 5 marta xato terib, uni 15 daqiqa kiritmay qo'yishi mumkin.
- **Login + IP bo'yicha bloklash:** bunday ataylab bloklashning oldini oladi, lekin ko'p IP'dan qilingan hujumga ojizroq.
- **Tavsiya:** fuqarolar uchun login bo'yicha bloklash. Xodimlar uchun login + IP bo'yicha bloklash, chunki ularda ikki bosqichli kirish majburiy va parolni bilish yetarli emas. Axes'da bloklash parametrini funksiya orqali berish mumkin, ya'ni rolga qarab tanlash amalga oshadi.

## 3. Muddat nazoratining poyga holati

**Ildiz sababi.** `muddat_nazorati()` «o'qi, keyin yoz» usulida ishlaydi: avval `eskalatsiya=0` bo'lgan murojaatlar ro'yxatini oladi, keyin har biriga shartsiz `update()` qiladi va Harakat yozuvi yaratadi. Kabinetni ikki kishi bir vaqtda ochsa, ikkala so'rov bir xil eski ro'yxatni ko'radi.

**Amalda takrorlandi.** Test birinchi so'rov o'qib bo'lgan, lekin hali yozmagan paytda ikkinchi so'rovni to'liq ishga tushiradi. Natija: «rais nazoratiga olindi» yozuvi **2 ta**. Harakat yaratilishi Telegram xabarini ham chaqiradi, shuning uchun xodimga xabar ham 2 marta boradi.

**Variantlar:**

| Variant | Izoh |
|---|---|
| A. `select_for_update()` (qatorni qulflash) | PostgreSQL'da ishlaydi, SQLite'da amalda butun bazani qulflaydi |
| B. Shartli yangilash (compare-and-set): `filter(pk=..., eskalatsiya=0).update(...)` 1 qaytarsagina yozish | Har qanday bazada ishlaydi, qulf yo'q, kodi 3 qator |
| C. Faqat rejali vazifa ishlatsin (bitta jarayon) | Ehtimolni kamaytiradi, lekin kafolat bermaydi |

**Tanlangan yechim: B** (uchala bosqichga ham), keyinchalik C bilan birga.

**Sinov.** Tuzatishdan keyin o'sha testda yozuvlar soni 1 ta. Monitoring testlari ham o'tdi.

## 4. Dublikat algoritmi

**Ildiz sabablari** (avvalgi tahlilda o'lchangan):
1. «Bir joyda» qoidasi matnni e'tiborsiz qoldiradi.
2. Sinonimlar yo'q.
3. Masala qat'iy bir xil bo'lishi shart.
4. Zanjir effekti.
5. Manzil matnga qo'shilgan.

**Variantlar:**

| Variant | Afzalligi | Kamchiligi |
|---|---|---|
| A. Qoidalarni tuzatish (joy faqat bonus, xavf belgilari, sinonimlar, yaqin masalalar) | Tez, tushuntirib berish oson (izoh ko'rsatiladi), serversiz | Lug'atni qo'lda to'ldirish kerak |
| B. Formada kichik masala tanlash (masalan, «yo'l» ichida chuqur, trotuar, belgi yoki svetofor, ariq) | Turli muammolarni ajratishning eng ishonchli yo'li | Formaga bitta qadam qo'shiladi |
| C. Matn embedding modeli (masalan, ko'p tilli sentence-transformers) | Sinonimlarni o'zi tushunadi | O'zbek lotin/kirill yozuvi va ruscha aralash matnda sifati noma'lum; ~500 MB model, server GPU yoki CPU yuklamasi; natijani tushuntirib bo'lmaydi |
| D. Belgilangan ma'lumotda o'qitiladigan model | Ma'lumot ko'paygan sari aniqlashadi | Hozir belgilangan ma'lumot yo'q, uni pilot beradi |

**Tanlangan yechim: A + B hozir, D pilotdan keyin.** C ilmiy ishda taqqoslash uchun yaxshi tajriba bo'ladi, lekin asosiy yechim emas.

**Sinov — mustaqil to'plamda.** Prototip birinchi to'plamda sozlangani uchun uning natijasi optimistik edi. Shuning uchun prototip tayyor bo'lgandan **keyin** yangi, mustaqil to'plam yozildi: 25 ta murojaat, 300 juftlik, ulardan 14 tasi dublikat. Unga qarab prototipda hech narsa o'zgartirilmadi.

| Mustaqil to'plam | Aniqlik | To'liqlik | F1 |
|---|---|---|---|
| Hozirgi algoritm (0,60) | 0,57 | 0,57 | 0,57 |
| Prototip (0,45) | 0,81 | 0,93 | **0,87** |

**Prototip hali yo'l qo'yayotgan 4 ta xato yechimning chegaralarini ko'rsatadi:**
- «Elektr simi uzilib yerda yotibdi, **tok urishi** mumkin» xavfli deb tanilmadi. Lug'atda «urdi» bor, «urish» va «uzil» yo'q. **Xulosa:** kalit so'z ro'yxati hamma holatni qamrab olmaydi. Formaga «Hayot uchun xavfli» belgisi (fuqaro o'zi belgilaydi) va xodimning «xavfli» belgisi qo'shilsin. Lug'at faqat qo'shimcha himoya bo'ladi.
- «Svetofor ishlamaydi» va «chorrahada chuqur» (14–20 m) dublikat deb topildi. Buni faqat **kichik masala** (B variant) to'g'ri ajratadi.
- «Chiqindi maydonchasi to'lgan» va «axlat qutilari atrofi iflos» (joylashuvsiz) topilmadi. Joylashuvsiz qisqa matnlar eng qiyin holat. Joylashuvni majburiy qilish emas, «xaritada belgilash» tugmasini ko'zga ko'rinarli qilish yordam beradi.

**Ilmiy ish uchun o'lchash tartibi:**
1. Pilotda rais har bir taklifga «birlashtirdi» yoki «dublikat emas» deb javob beradi. Buning uchun `DublikatQaror` modeli va «Dublikat emas» tugmasi kerak.
2. 1 oyda 200–300 juftlik yig'iladi. Ularning 20 foizini ikkinchi kishi mustaqil belgilaydi va kelishuv Cohen kappa bilan o'lchanadi (≥0,7 bo'lsa, belgilash ishonchli).
3. Chegara ma'lumotning 70 foizida tanlanadi, natija qolgan 30 foizda e'lon qilinadi.
4. Uch usul solishtiriladi: hozirgi algoritm, yangi qoidalar va (ixtiyoriy) embedding.

## 5. Guruhlash tezligi

**Ildiz sababi.** `klasterlash()` sahifa har ochilganda barcha juftliklarni (n²/2) solishtiradi va har juftlik uchun matnni qaytadan normallashtiradi.

**Sinab ko'rilgan variantlar** (2000 ta ochiq murojaat):

| Variant | Vaqt |
|---|---|
| Hozirgi | 19,5 s |
| O'zaklarni bir marta hisoblash + 300 m katakchalar | 3,6 s |
| + masala oilasi + teskari indeks (umumiy o'zak bo'yicha nomzodlar) | 4,3 s: juftliklar soni 10 baravar kamaydi, lekin nomzod to'plamini qurishning o'zi qimmat |
| **Oldindan hisoblash:** yangi murojaat kelganda uni bir marta mavjudlari bilan solishtirib, natijani jadvalga yozish | **16 ms** har murojaatga (4900 ta ochiq murojaat bilan solishtirilganda); sahifa faqat jadvalni o'qiydi |

**Tanlangan yechim: oldindan hisoblash.**
- `DublikatNomzod` jadvali: a, b, ball, izoh, holat (taklif, birlashtirildi, rad etildi).
- `services.yarat()` yangi murojaatni shu masala oilasidagi so'nggi 60 kunlik ochiq murojaatlar bilan solishtiradi.
- Algoritm o'zgarganda `dublikat_qayta_hisobla` buyrug'i hammasini bir marta qayta hisoblaydi.
- Bonus: «rad etildi» holati 4-banddagi belgilangan ma'lumotni o'z-o'zidan to'playdi.
- Sinov to'plamida nomzodlarni tanlash birorta ham haqiqiy dublikatni yo'qotmadi.

## 6. Kirishlar jurnali

**Huquqiy asos.** «Shaxsga doir ma'lumotlar to'g'risida»gi Qonun:
- 27-modda ma'lumotlarni himoya qilish uchun huquqiy, tashkiliy va texnik choralar ko'rishni talab qiladi;
- 12-modda xodimlar ma'lumotdan faqat xizmat vazifasi doirasida foydalanishini belgilaydi.

Qonunning o'qilgan qismida «kim ko'rganini yozib borish» to'g'ridan-to'g'ri talab sifatida topilmadi. Lekin 12-moddaga rioya qilinayotganini isbotlashning yagona amaliy yo'li shu jurnal.

**Variantlar:**

| Variant | Afzalligi | Kamchiligi |
|---|---|---|
| A. `django-auditlog` / `django-simple-history` | Tayyor, o'zgarishlarni yozadi | Faqat **o'zgarishni** yozadi, **ko'rishni** yozmaydi; asosiy talab esa ko'rish |
| B. Ko'rishlarni yozadigan o'z `KorishJurnali` modelimiz + o'zgarishlar uchun A | Aynan kerakli narsa | Har bir view'ga ulash kerak |
| C. Middleware ichida har bir so'rovni yozish | Bitta joyda | Kimning ma'lumoti ochilganini bilmaydi, juda shovqinli |

**Tanlangan yechim: B.** Kirish va chiqishlar 2-banddagi axes `AccessLog`dan olinadi.
- `@jurnal("korish", fuqaro=lambda obj: obj)` dekoratori yoki `jurnal.yoz(request, obyekt, fuqaro)` funksiyasi.
- Qayerga ulanadi:
  - `core.fuqaro`;
  - `murojaat.batafsil` (ko'ruvchi muallifning o'zi bo'lmasa);
  - `hujjat.yuklab_olish`;
  - CSV eksportlar;
  - kunlik hisobot;
  - admin `change_view` (umumiy mixin).
- O'zgartirib ham, o'chirib ham bo'lmaydi: admin'da faqat ko'rish ruxsati.
- Yozish sekinlashmasligi uchun `bulk_create` va indeks `(fuqaro, vaqt)`.
- **«Ma'lumotlaringizni kim ko'rdi»** bo'limi fuqaro profilida. Ko'ruvchining ismi emas, lavozimi ko'rsatiladi (masalan, «mahalla raisi»), shunda xodimga bosim bo'lmaydi.
- **Signal:** bir xodim 1 soatda 50+ fuqaro profilini ochsa, ma'murga ogohlantirish boradi.

**Saqlash muddati.** Qonun «ishlov berish maqsadiga erishilganda» o'chirishni talab qiladi (17-modda). Muddatni hokimlik yoki yurist belgilaydi, kodda u sozlama bo'ladi (taklif: 3 yil).

## 7. Foydalanuvchi o'chirilganda yozuvlar yo'qolishi

**Ildiz sababi.** Foydalanuvchiga bog'langan 7 ta jadval `CASCADE`:
- `Murojaat.muallif`;
- `KreditAriza.fuqaro`;
- `Hujjat.fuqaro`;
- `DaftarTavsiya.fuqaro`;
- `core` modelidagi xodimga bog'liq yozuvlar (`xodim`): xodim o'chirilsa, uning baholash tarixi yo'qoladi;
- ikki bosqichli kirish kodlari va Telegram profili (bular o'chishi to'g'ri).

**Variantlar:**

| Variant | Izoh |
|---|---|
| A. `PROTECT` + anonimlashtirish amali | Rasmiy yozuvlar saqlanadi, shaxs ma'lumoti o'chadi |
| B. `SET_NULL` | Murojaat muallifsiz qoladi, statistika saqlanadi, lekin «kim yozgan» butunlay yo'qoladi va murojaatni tiklab bo'lmaydi |
| C. Yumshoq o'chirish (`is_active=False`) | Shaxsiy ma'lumot bazada qoladi, rozilik qaytarib olinganda qonunga zid (17-modda) |

**Tanlangan yechim: A.**
- Anonimlashtirish: ism → «Anonim fuqaro #id», telefon, manzil, tug'ilgan sana va otasining ismi tozalanadi, `is_active=False`, parol yaroqsiz qilinadi, Telegram bog'lanishi o'chiriladi.
- Murojaatlar, statistika va harakatlar tarixi saqlanadi.
- **E'tibor:** `namuna --tozala` buyrug'i foydalanuvchilarni o'chiradi. U avval bog'liq yozuvlarni o'chiradigan qilib o'zgartirilishi kerak.
- Arxiv saqlash muddati: murojaatlar bo'yicha hujjatlarning aniq saqlash muddatini topa olmadim. Bu idoraning hujjatlar nomenklaturasida belgilanadi, kodda esa sozlama bo'ladi.

## 8. Murojaat rasmlari

**Sinov (Pillow).** Telefon rasmi taqlid qilindi: 4000×3000, GPS koordinatalar, telefon modeli, «90° aylantirilgan» belgisi. Tozalash funksiyasidan keyin:
- EXIF teglar soni 0 (GPS va model o'chdi);
- rasm to'g'ri aylantirildi (1500×2000);
- hajmi taxminan 10 baravar kamaydi.

```python
def tozala(fayl, maks=2000):
    im = Image.open(fayl); im.verify()                  # buzilgan yoki soxta fayl
    im = ImageOps.exif_transpose(Image.open(fayl))      # aylanishni to'g'rilash
    if im.mode not in ("RGB", "L"): im = im.convert("RGB")
    im.thumbnail((maks, maks))
    out = BytesIO(); im.save(out, "JPEG", quality=82, optimize=True)   # EXIF yozilmaydi
    return out
```

Qayta kodlash rasm ichiga yashirilgan boshqa fayllarni (polyglot) ham zararsizlantiradi. Pillow'ning «decompression bomb» chegarasi (89 mln piksel) yoqilgan, uni o'chirmaslik kerak.

**Foydali qo'shimcha.** Fuqaro xaritada joyni belgilamagan bo'lsa, rasmdagi GPS'ni tozalashdan **oldin** o'qib, xodimga «taxminiy joylashuv (rasmdan)» deb taklif qilish mumkin. Bu dublikat to'liqligini oshiradi (4-band). Lekin buni maxfiylik siyosatida ochiq aytish kerak, maxfiy murojaatlarda esa umuman ishlatmaslik kerak.

**Ochiq havola muammosi:**

| Variant | Izoh |
|---|---|
| A. Django view + Nginx `X-Accel-Redirect` (internal papka) | Huquq Django'da tekshiriladi, faylni Nginx tez beradi; hujjatlar uchun shu usul allaqachon bor |
| B. Imzolangan va muddati cheklangan havola (`django.core.signing`, 10 daqiqa) | Havola ulashilsa ham tez eskiradi |
| C. Faqat Django `FileResponse` | Oddiy, lekin katta trafikda sekin |

**Tanlangan yechim:** A, Windows'dagi ishlab chiqish muhitida esa C.

**Hajm.** Formada 8 MB va faqat JPEG/PNG/WebP, Nginx'da `client_max_body_size 12m`. Botdan keladigan rasm uchun ham xuddi shunday: `getFile` javobidagi `file_size` tekshiriladi.

## 9. Rejali vazifalar va bildirishnomalar

**Ildiz sabablari:**
- Vazifalar foydalanuvchi sahifani ochishiga bog'langan.
- Bildirishnomalar xotiradagi fon oqimida yuboriladi: jarayon qayta ishga tushsa, ular yo'qoladi.
- Telegram cheklovlari hisobga olinmaydi. Rasmiy FAQ bo'yicha: bitta chatga soniyasiga ~1 xabar, turli foydalanuvchilarga soniyasiga ~30 xabar, oshib ketsa 429 xatosi.

**Variantlar:**

| Variant | Afzalligi | Kamchiligi |
|---|---|---|
| A. Celery + Redis | Sanoat standarti | Windows'da rasman qo'llab-quvvatlanmaydi; Redis kerak; mahalla tizimi uchun ortiqcha |
| B. django-q2 (navbat bazada) | Redis'siz, jadval admin'da | Bazaga doimiy so'rov yuboradi; Windows'da jarayon modeli alohida sinashni talab qiladi; yana bir bog'liqlik |
| C. OS rejalashtiruvchisi (systemd timer, cron, Windows Task Scheduler) + `manage.py rejali` | Bog'liqlik yo'q, eng oddiy | OS darajasida sozlash kerak; bildirishnomalar navbatini hal qilmaydi |
| D. **Bitta doimiy `ishchi` jarayoni:** bot polling + navbatni bo'shatish + jadval bo'yicha vazifalar | Bot jarayoni allaqachon doimiy ishlaydi; bitta xizmatni kuzatish kifoya; Windows'da NSSM bilan ishlaydi | O'zimiz yozamiz (~150 qator) |

**Tanlangan yechim: D, zaxira sifatida C.**
- `ChiquvchiXabar` jadvali (navbat): chat_id, matn, tugmalar, holat, urinish, `keyingi_urinish`, xato.
- `notify.yubor()` faqat navbatga yozadi. Fon oqimlari olib tashlanadi.
- `ishchi` aylanishi:
  1. `getUpdates` (5 s kutish bilan);
  2. navbatdagi tayyor xabarlarni yuborish: soniyasiga 25 tadan, bir chatga soniyasiga 1 tadan oshmaydi;
  3. 429 kelsa, `retry_after` soniya kutish;
  4. 403 kelsa (bot bloklangan), bildirishnomani o'chirish;
  5. boshqa xatoda 1, 5, 30, 120 daqiqadan keyin qayta urinish, 5 urinishdan keyin «xato» holati;
  6. har 15 daqiqada jadvaldagi vazifalar.
- Har vazifa `RejaliVazifa(nomi, oxirgi_muvaffaqiyat, oxirgi_xato)` jadvaliga yoziladi. Admin bosh sahifasida «Ishchi oxirgi marta 2 daqiqa oldin ishladi ✓» yoki qizil ogohlantirish ko'rsatiladi.
- Bot tokeni bo'lmasa, `ishchi` bot qismini o'tkazib yuboradi, vazifalar baribir ishlaydi. Bir nechta nusxa ishga tushib qolmasligi uchun bazada qulf (`select_for_update` yoki fayl qulfi) qo'yiladi.

## 10. Bayram kunlari

**Ildiz sababi.** `ish_kuni_qosh()` faqat shanba va yakshanbani o'tkazib yuboradi.

O'zbekistonda bayram kunlari har yili Prezident qarori bilan ko'chiriladi. Bundan tashqari:
- olti kunlik va besh kunlik ish haftasi uchun ko'chirishlar har xil;
- ba'zi shanbalar ish kuni bo'ladi;
- Ramazon va Qurbon hayiti alohida qaror bilan e'lon qilinadi.

**Sinov (2026 qarori bo'yicha):**

| Muddat o'tgan sana | +3 ish kuni, hozir | Kalendar bilan | Sabab |
|---|---|---|---|
| 19.03.2026 | 24.03 | 25.03 | Navro'z 23-martga ko'chirilgan |
| 26.05.2026 | 29.05 | 02.06 | 28–29-may qo'shimcha dam olish kuni |
| 27.08.2026 | 01.09 | 03.09 | 31-avgust va 1-sentabr |
| 09.12.2026 | 14.12 | **12.12** | 12-dekabr (shanba) besh kunlik hafta uchun ish kuni |

Ko'rinib turibdiki, xato ikki tomonga ham ketadi: hozirgi hisob ba'zan murojaatni hokimlikka **erta**, ba'zan **kech** o'tkazadi.

**Variantlar:**

| Variant | Izoh |
|---|---|
| A. `holidays` Python kutubxonasi | O'zbekiston bayramlari bor, lekin qaror bilan ko'chirishlar va ish kuni qilingan shanbalar unda o'z vaqtida bo'lmasligi mumkin; hayit sanalari taxminiy |
| B. Admin'da tahrirlanadigan `IshKalendari` jadvali | Rasmiy qarorga 100% mos, ma'mur har yili kiritadi |
| C. A + B: A boshlang'ich to'ldirish uchun, B ustun turadi | Qulay, lekin yana bir bog'liqlik |

**Tanlangan yechim: B.**
- `IshKalendari(sana, tur: dam|ish, izoh)` jadvali.
- `kalendar_yukla YIL` buyrug'i doimiy bayramlarni qo'shadi. Ko'chirishlar va hayitlarni ma'mur qarordan kiritadi.
- Dekabrdan boshlab admin bosh sahifasida ogohlantirish: «2027 kalendari kiritilmagan».
- Mahalla tizimi uchun besh kunlik ish haftasi qabul qilinadi.

**Qonuniy muddat.** Murojaatlar to'g'risidagi Qonun 28-moddasida muddat 15 kalendar kun. Oxirgi kun dam olish kuniga to'g'ri kelsa nima bo'lishi haqida qoida topilmadi. Kodda sozlama bo'ladi, yakuniy qarorni yurist beradi.

## 11. Sozlamalar va xatolar jurnali

**Ildiz sababi.** Sozlamalar ishlab chiqish uchun qulay qilib yozilgan: `DEBUG` sukut bo'yicha yoqilgan, `LOGGING` yo'q.

**Yechim:**
- **`DEBUG` sukut bo'yicha `0`**, ishlab chiqishda `.env`da `1`. `check --deploy` chiqargan ogohlantirishlar README'ga qo'shiladi.
- **`LOGGING`:**
  - `RotatingFileHandler` (`logs/mahalla.log`, 10 MB × 10);
  - xatolar uchun alohida fayl;
  - `mail_admins` o'rniga o'zimizning `TelegramXatoHandler`. U ma'murga xatoni qisqa yuboradi, takroriylarini 10 daqiqada bittaga cheklaydi va navbat orqali ishlaydi (9-band).
- **Sentry** — ixtiyoriy. Bu bepul tarif, lekin ma'lumot chet elga ketadi. Shuning uchun shaxsiy ma'lumotlarni yubormaslik sozlamasi (`send_default_pii=False`) majburiy.

## 12. CSV formula in'ektsiyasi

**Yechim** (OWASP tavsiyasi):

```python
XAVFLI = ("=", "+", "-", "@", "\t", "\r")
def xavfsiz(v):
    s = "" if v is None else str(v)
    return "'" + s if s.startswith(XAVFLI) else s
```

Barcha CSV yozuvchilarda `w.writerow([xavfsiz(x) for x in qator])` ishlatiladi. Bu manfiy sonlarga ham `'` qo'yadi. Sonli ustunlarni (ball, foiz) esa funksiyadan o'tkazmaslik kerak.

## 13. Spam va ro'yxatdan o'tish

**Yechim:**
- **Kunlik chegara** botdan `services.yarat()` ichiga ko'chiriladi: bitta qoida ikkala kanal uchun ishlaydi (kuniga 5 ta murojaat). Favqulodda xavfli murojaatlar chegaraga kirmaydi.
- **Ro'yxatdan o'tish:** axes'ning IP mexanizmi yoki o'zimizning IP bo'yicha cheklov — soatiga 5 ta hisob.
- **CAPTCHA** hozircha kerak emas. Google reCAPTCHA ma'lumotni chet elga yuboradi va O'zbekistonda ba'zan sekin ishlaydi. Spam paydo bo'lsa, oddiy yashirin maydon (honeypot) yetarli.

## 14. Sessiyalar va GET so'rovlarda bazaga yozish

**Yechim:**
- **Xodim sessiyasi:** 8 soat va 30 daqiqa harakatsizlikdan keyin chiqish. Bu kichik middleware: `request.session.set_expiry()` rolga qarab qo'yiladi. Fuqaro uchun 14 kun qoladi.
- `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS` — serverda (HTTPS) yoqiladi.
- **GET so'rovlarda yozish:** `dublikatlar` sahifasidagi `ballarni_yangila` va sahifalardagi `muddat_nazorati` 9-banddagi `ishchi`ga ko'chadi.

## 15. Fuqaro profilini kim ko'radi (ma'lumotni minimallashtirish)

**Huquqiy asos.** Qonunning 12-moddasi: xodim ma'lumotdan faqat xizmat vazifasi doirasida foydalanadi.

**Yechim.** `core/yettilik.py`ga profil bloklari uchun ruxsat jadvali qo'shiladi:

| Blok | Rais | Hokim yordamchisi | Yoshlar yetakchisi | Xotin-qizlar faoli | Profilaktika inspektori | Soliq inspektori | Ijtimoiy xodim |
|---|---|---|---|---|---|---|---|
| Asosiy ma'lumot | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Murojaatlar (maxfiyidan tashqari) | ✓ | ✓ | o'z masalalari | o'z masalalari | ✓ | o'z masalalari | o'z masalalari |
| Daftarlar | ✓ | ✓ | yoshlar | ayollar | — | — | ✓ |
| Kredit arizalari | ✓ | ✓ | yoshlar | ayollar | — | — | — |
| Hujjatlar | ✓ | ✓ | o'z masalalari | o'z masalalari | ✓ | — | ✓ |

**Bu jadval — taklif.** Yakuniy shaklini mahalla raisi va hokimlik bilan kelishib olish kerak. Shablon `{% if blok_ruxsat.kredit %}` kabi shartlar bilan ishlaydi, view esa ruxsatsiz ma'lumotni umuman so'ramaydi.

## 16. Mahallalar chegarasi

**Yechim.** Oldindan hisoblash (5-band) masala oilasi va 300 m radiusda mahalla chegarasidan qat'i nazar ishlaydi.
- Boshqa mahalladagi nomzod «qo'shni mahallada ham shunday murojaat bor» deb ko'rsatiladi.
- Birlashtirish uchun ikkala raisning roziligi kerak.
- Bu yo'l, magistral quvur va elektr tarmog'i kabi umumiy infratuzilma uchun muhim.

## 17. Testlanmagan qismlar

| Qism | Hozir | Reja |
|---|---|---|
| `muddat_nazorati`, `ustuvorlik_yangila` buyruqlari | 0% | `call_command()` + natijani tekshirish; 3-banddagi poyga testi tayyor |
| `telegram_bot` (polling) buyrug'i | 0% | `ishchi --bir-marta` rejimi + soxta `api.call` |
| `telegram_bot/api.py` | 26% | `urlopen`ni mock qilish: 200, 400, 403, 429 (`retry_after`), tarmoq xatosi, noto'g'ri JSON |
| Yangi qismlar: navbat, ishchi, kalendar, jurnal, zaxira | — | Har biri birinchi kundan testlar bilan |

Maqsad — 92% qoplanish. CI uchun GitHub Actions'da Python 3.11 va 3.13 ikkalasida test, chunki Unfold bilan bo'lgan versiya muammosi takrorlanmasin.

## 18. Zaxira nusxa

**Variantlar:**

| Variant | Izoh |
|---|---|
| A. Fayl nusxasi (`db.sqlite3`ni ko'chirish) | Ishlab turgan SQLite'da buzilgan nusxa berishi mumkin. **Ishlatmaslik kerak** |
| B. `sqlite3.Connection.backup()` / `pg_dump -Fc` | To'g'ri, izchil nusxa |
| C. Server darajasidagi snapshot (hosting) | Qo'shimcha himoya, lekin yagona himoya bo'lmasin |

**Tanlangan yechim: B, imkon bo'lsa C bilan birga.**
- `zaxira` buyrug'i: baza va `media/` → `.tar.gz` → shifrlash (`cryptography` Fernet, kalit `.env`da va qog'ozda seyfda) → boshqa diskka yoki serverga.
- Saqlash: 7 kunlik, 4 haftalik, 12 oylik.
- Natija `RejaliVazifa` jadvaliga yoziladi. Admin'da «Oxirgi zaxira» ko'rsatiladi, 26 soatdan oshsa qizil ogohlantirish.
- `zaxira --tekshir`: oxirgi nusxani vaqtinchalik bazaga ochadi, `check` va yozuvlar sonini solishtiradi. Oyiga bir marta avtomatik ishlaydi.
- Shifrlash kaliti yo'qolsa, nusxalar foydasiz bo'lib qoladi. Kalitni saqlash tartibini hokimlik IT bo'limi bilan kelishish kerak.

## 19. Huquqiy talablar (kod emas, lekin pilotdan oldin kerak)

**«Shaxsga doir ma'lumotlar to'g'risida»gi Qonun:**
- **27-1-modda.** O'zbekiston hududida majburiy saqlanadigan ma'lumotlar ro'yxatida biometrik va genetik ma'lumotlar hamda aloqa operatorlari xizmatidan foydalanuvchilar ma'lumotlari bor. Qonunning o'qilgan qismiga ko'ra, boshqa ma'lumotlarni ma'lum shartlar bajarilsa chet elda saqlash mumkin. Davlat tizimi uchun eng xavfsiz yo'l — serverni baribir O'zbekistonda joylashtirish.
- **20-modda.** 27-1-moddadagi ma'lumotlar bazalari shaxsga doir ma'lumotlar bazalari davlat reyestrida ro'yxatdan o'tkaziladi (ariza berib xabardor qilish tartibida).
- **21-modda.** Fuqaro rozilikni qaytarib olishi mumkin, **17-modda** bo'yicha shunda ma'lumot o'chiriladi. Buning texnik yechimi 7-banddagi anonimlashtirish.

Bularni yakuniy tasdiqlash uchun hokimlik yuristi bilan maslahatlashish kerak.

---

## Bajarish tartibi

1. **1-hafta:** 1-band (bot), 2-band (django-axes), 3-band (poyga), 7-band (CASCADE), 8-band (rasmlar), 11-band (sozlamalar), 12-band (CSV). Nusxada 1, 2, 3-bandlar tayyor va testdan o'tgan, ularni asosiy loyihaga ko'chirish qoladi.
2. **2-hafta:** 9-band (navbat va ishchi), 10-band (kalendar), 18-band (zaxira), 17-band (testlar).
3. **3-hafta:** 4–5-bandlar (dublikat: qoidalar, kichik masalalar, oldindan hisoblash, «dublikat emas» tugmasi), 6-band (jurnal).
4. **4-hafta:** 13–16-bandlar; pilotga tayyorgarlik va huquqiy masalalar (19-band).

## Manbalar

- [«Shaxsga doir ma'lumotlar to'g'risida»gi Qonun (lex.uz)](https://lex.uz/docs/-4396419)
- [«Jismoniy va yuridik shaxslarning murojaatlari to'g'risida»gi Qonun (lex.uz)](https://lex.uz/docs/-3336169)
- [2026 yilda dam olish kunlarini ko'chirish to'g'risida (yuz.uz)](https://yuz.uz/uz/news/2026-yilda-rasmiy-sanalarni-nishonlash-davrida-qoshimcha-ishlanmaydigan-kunlarni-belgilash-va-dam-olish-kunlarini-kochirish-togrisida)
- [django-axes (PyPI)](https://pypi.org/project/django-axes/)
- [Telegram Bots FAQ — xabar yuborish cheklovlari](https://core.telegram.org/bots/faq)
- [Celery va django-q2 arxitekturasi taqqoslanishi](https://www.technetexperts.com/celery-vs-django-q2-architecture/)

---

## Joriy etish holati (30.11.2026)

Barcha yechimlar asosiy loyihaga kiritildi. Testlar: **168 ta**, Python 3.13 va 3.11 da o'tadi (3.11 da `.env` siz, `DEBUG=0` holatida ham). Kod qoplanishi 88% → 90%; `telegram_bot/api.py` 26% → 78%, buyruqlar 0% → 81–100%.

| # | Yechim | Asosiy fayllar |
|---|---|---|
| 1 | Bot faqat tasdiqlangan raqam bo'yicha ulaydi; raqam yagona | `telegram_bot/bot.py`, `accounts/forms.py`, migratsiya `accounts/0006` |
| 2 | django-axes 9.1.0: fuqaro — login, xodim — login+IP bo'yicha blok; tushunarli blok sahifasi | `accounts/kirish.py`, `templates/accounts/bloklangan.html` |
| 3 | Muddat nazoratida shartli yangilash | `murojaat/services.py` |
| 4–5 | Dublikat 2-versiya; kichik masala va «xavfli» belgisi; `DublikatNomzod` (oldindan hisoblash); «Dublikat emas»; qo'shni mahalla; `dublikat_baho`, `dublikat_qayta_hisobla` | `core/dublikat.py`, `murojaat/services.py`, `murojaat/models.py` |
| 6 | Ko'rish jurnali (sayt va admin), «kim ko'rdi», g'ayrioddiy faollik ogohlantirishi | `core/jurnal.py`, `core/admin_jurnal.py` |
| 7 | PROTECT + anonimlashtirish (fuqaro o'zi va ma'mur) | `accounts/anonim.py` |
| 8 | Rasm: EXIF tozalash, kichraytirish, format va hajm; himoyalangan berish (X-Accel) | `core/rasm.py`, `core/fayl_berish.py` |
| 9 | Bildirishnomalar navbati, `ishchi`, `rejali`, rejali vazifalar holati | `telegram_bot/navbat.py`, `core/rejali.py` |
| 10 | Ish kalendari, `kalendar_yukla` (2026 qarori), `MUDDAT_SURILSIN` | `core/models.py`, `core/yettilik.py` |
| 11 | DEBUG sukut bo'yicha o'chiq, LOGGING, Telegram xato xabari, `.env` izohlari | `config/settings.py`, `core/jurnal_handler.py` |
| 12 | CSV formula in'ektsiyasidan himoya | `core/csvx.py` |
| 13 | Umumiy kunlik chegara (xavfli — istisno), ro'yxat IP chegarasi, tuzoq maydon | `murojaat/services.py`, `accounts/views.py` |
| 14 | Xodim sessiyasi 8 soat / 30 daqiqa | `accounts/middleware.py` |
| 15 | Profil bloklari lavozim bo'yicha (`PROFIL_RUXSAT`) | `core/yettilik.py`, `core/views.py` |
| 18 | Zaxira: online backup, shifrlash, aylanma saqlash, `--tekshir` | `core/zaxira.py` |

**Dublikat algoritmi, yakuniy o'lchov:** tuzish to'plamida F1 0.52 → 0.83, mustaqil to'plamda 0.57 → 0.90. Diqqat: mustaqil to'plamdagi «yurish»/«urish» xatosi aniqlangach xavf belgilari so'z chegaralari bilan qayta yozildi — bu to'plam endi butunlay «ko'rilmagan» emas, shuning uchun 0.90 optimistik. Haqiqiy o'lchov pilotdagi qarorlar bilan (`dublikat_baho --ajrat`). Qolgan 2 xato (svetofor ≈ chorrahadagi chuqur) kichik masala tanlansa yo'qoladi.

**Yangilash tartibi (mavjud o'rnatish uchun):**
1. `pip install -r requirements.txt` (django-axes, cryptography qo'shildi).
2. O'z kompyuteringizda `.env` ga `DJANGO_DEBUG=1` (endi DEBUG sukut bo'yicha o'chiq).
3. `python manage.py migrate`
4. `python manage.py kalendar_yukla 2026` va `python manage.py kalendar_yukla 2027` (2027 ko'chirishlarini qarordan kiriting).
5. `python manage.py dublikat_qayta_hisobla`
6. Serverda: `python manage.py ishchi` ni doimiy xizmat qiling; `python manage.py zaxira --kalit-yarat`; Nginx'da `media/murojaat` va `media/hujjatlar` ni yoping.
