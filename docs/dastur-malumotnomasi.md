# Mahalla Monitor — dasturning to'liq ma'lumotnomasi (kod asosida)

Manba: `mahalla_monitor_16.zip` (219 fayl, ~10 750 qator Python kodi). Bu hujjat oldingi (faqat tahlil hujjatlariga asoslangan) variantni almashtiradi: u yerdagi ba'zi taxminlar kodga to'g'ri kelmadi, pastda ko'rsatilgan.

## 1. Umumiy

- **Nomi:** Mahalla Monitor. Django 5.0–5.2, til `uz`, vaqt `Asia/Tashkent`, `AUTH_USER_MODEL = accounts.User`.
- **Ilovalar (Django apps):** `accounts`, `core`, `murojaat`, `kredit`, `hujjat`, `telegram_bot`; admin Unfold mavzusida (`django-unfold==0.91.0`).
- **Bog'liqliklar:** Django, Pillow, django-unfold 0.91.0, django-axes 9.1.0, cryptography, segno 1.6.6 (QR-kod). Ixtiyoriy: psycopg (PostgreSQL), gunicorn, whitenoise. Grafiklar Chart.js 4.4.1 (loyiha ichida), xarita Leaflet (loyiha ichida, fon OpenStreetMap).
- **Baza:** `POSTGRES_*` o'zgaruvchilari berilsa PostgreSQL, aks holda SQLite.
- **Kanallar:** veb-sayt (telefonga moslashgan, PWA manifest bilan). Telegram bot kodda bor, lekin **hozircha o'chirilgan** (`TELEGRAM_YOQILGAN=0`, 12-bo'lim).
- **Testlar:** 186 ta, 13 ta test fayli.

### Oldingi hujjatdagi to'g'rilashlar
- `DublikatQaror` modeli **yo'q**: rais qarori `DublikatNomzod.holat` (taklif / birlashdi / rad) va `qaror_bergan`, `qaror_vaqt` maydonlarida saqlanadi.
- Murojaat turi (ariza / shikoyat / taklif) **amalga oshirilgan**: `Murojaat.turi`.
- Ustuvorlik bali formulasi **bor** (8-bo'lim).
- Eskalatsiya: «ogohlantirish» alohida daraja emas, bu muddatdan 2 kun oldingi eslatma. Darajalar: Yo'q → Rais nazorati → Hokimlik nazorati.
- KPI formulasidagi tezlik va intizom aniq formula bilan hisoblanadi (9-bo'lim).

## 2. Papka tuzilmasi

```
config/        settings.py, urls.py, wsgi/asgi
accounts/      User, DaftarTavsiya, ZaxiraKod; ro'yxat, profil, kirish, ikki bosqichli kirish, anonimlashtirish
core/          Mahalla, Kocha, InfraHolat, KpiBaho, RejaliVazifa, IshKalendari, KorishJurnali;
               yettilik.py (qoidalar), dublikat.py, prioritet.py, monitoring.py (xarita, pasport, hisobot),
               rejali.py, zaxira.py, jurnal.py, rasm.py, fayl_berish.py, csvx.py, views.py (panel, KPI, statistika)
murojaat/      Murojaat, Harakat, DublikatNomzod; services.py (asosiy xizmatlar); buyruqlar
kredit/        KreditDastur, KreditAriza, ArizaHarakat; to'lov kalkulyatori
hujjat/        Hujjat; yuklash va xavfsiz yuklab olish
telegram_bot/  TelegramProfil, TgHolat, TgUlashKodi, ChiquvchiXabar; bot.py (780 qator), navbat.py, notify.py, eslatma.py
templates/     HTML shablonlar (core, murojaat, kredit, hujjat, accounts, partials, admin)
locale/        o'zbekcha tarjimalar (tarjimalar.py, django.po/.mo)
docs/          muammolar-tahlili, yechimlar-tahlili, davlat-tizimlari-tahlili
```

## 3. Ma'lumotlar bazasi: barcha jadvallar va maydonlar (23 ta model + django-axes)

Belgi: PK avtomatik `id` (BigAutoField). FK `on_delete`: C = CASCADE, P = PROTECT, N = SET_NULL.

### 3.1 `accounts.User` (AbstractUser'dan; Django standart maydonlari: username, password, first_name, last_name, email, is_active, is_staff, is_superuser, last_login, date_joined)
| Maydon | Tur | Izoh |
|---|---|---|
| rol | char(10) | `fuqaro` / `xodim` / `admin`; sukut fuqaro |
| lavozim | char(12) | `rais`, `hokim`, `yoshlar`, `xotin`, `profil`, `ijtimoiy`, `soliq` |
| otasining_ismi | char(80) | |
| telefon | char(20) | |
| telefon_tasdiqlangan | bool | faqat Telegram kontakti orqali True |
| tugilgan_sana | date, null | |
| jins | char(1) | `e` erkak, `a` ayol |
| mahalla | FK → core.Mahalla (P), null | related_name `aholi` |
| manzil | char(255) | |
| rozilik_vaqt | datetime, null | shaxsga doir ma'lumotlarga rozilik |
| ikkinchi_parol | char(128) | hisob egasi o'zi qo'ygan ikkinchi parol — faqat xesh (PBKDF2); bo'sh = qo'yilmagan |
| ikki_bosqich | bool | autentifikator ilovasi (qo'shimcha, ixtiyoriy) yoqilgan |
| totp_kalit | char(255) | autentifikator ilovasi kaliti, Fernet bilan shifrlangan (SECRET_KEY'dan) |
| totp_oxirgi | bigint | oxirgi ishlatilgan kod oralig'i (kod qayta ishlatilmasin) |
| ikki_xato, ikki_xato_vaqt | smallint, datetime | kod bo'yicha xato urinishlar (15 daqiqada 10 → blok) |
| kam_taminlangan, temir_daftar, yoshlar_daftari, ayollar_daftari | bool | davlat daftarlari; fuqaro o'zi belgilamaydi |
| oila_azolari | smallint, null | |
| daftar_tasdiqlangan | bool | yettilik qarori bilan belgilanganmi |
| tasdiqlagan | FK → User (N), null | |
| tasdiqlangan_vaqt | datetime, null | |

Xossalar: `fio`, `is_xodim` (xodim, admin yoki superuser), `is_admin`, `toifalar`, `ijtimoiy_toifali`.

### 3.2 `accounts.DaftarTavsiya`
fuqaro (FK User, P), daftar (`temir_daftar`/`yoshlar_daftari`/`ayollar_daftari`/`kam_taminlangan`), amal (`kiritish`/`chiqarish`), asos (text), taklif_berdi (FK User, N), yaratilgan, holat (`kutilmoqda`/`tasdiqlandi`/`rad`), qaror_turi (`rais`/`yettilik`/`hujjat`), ha, yoq (smallint, null), qaror_bergan (FK User, N), qaror_vaqt, qaror_izoh (char 500), shoshilinch (bool), ijtimoiy_baho (text), hujjat_raqami (char 80), muddat (date, null).
Konstantalar: `KVORUM = 5`, `AZOLAR = 7`. Muddat avtomatik: Temir daftar 5 kun (shoshilinch 1 kun), Ayollar daftari 9 ish kuni. Mezonlar (`shart_tekshir`): Ayollar daftari faqat ayollar va 30 yoshdan katta; Yoshlar daftari 30 yoshgacha. Yettilik ovozi (`yettilik_tekshir`): ha+yo'q ≤ 7, kamida 5 ovoz (kvorum), ha ≥ yo'q, teng bo'lsa rais ovozi hal qiladi.

### 3.3 ~~`accounts.KirishKodi`~~
O'chirildi (migratsiya `0008`): Telegram orqali yuboriladigan kod o'rniga autentifikator ilovasi (TOTP) ishlatiladi.

### 3.4 `accounts.ZaxiraKod`
user (FK, C), kod_hash, yaratilgan, ishlatilgan (datetime, null). Har foydalanuvchiga 8 ta (ikkinchi parol unutilganda yoki telefon yo'qolganda kirish uchun).

### 3.5 `core.Mahalla`
nomi (120), tuman (120), viloyat (120, sukut «Toshkent shahri»), manzil (255), telefon (32). `unique_together (nomi, tuman)`.

### 3.6 `core.Kocha`
mahalla (FK, C), nomi (120), xonadon (uint), aholi (uint), lat, lon (float, null). `unique (mahalla, nomi)`.

### 3.7 `core.InfraHolat`
kocha (FK, C), xizmat (`suv`, `kanal`, `gaz`, `elektr`, `yoritish`, `yol`, `chiqindi`), qamrov (ta'minlangan xonadonlar), baho (`yaxshi`/`qoniqarli`/`yomon`/`yoq`), izoh (255), yangilagan (FK User, N), yangilangan (auto). `unique (kocha, xizmat)`. `foiz` = qamrov / ko'cha xonadonlari.

### 3.8 `core.KpiBaho`
xodim (FK User, P), oy (date, oyning 1-sanasi), ball (0–20), izoh (300), baholovchi (FK User, N), vaqt (auto). `unique (xodim, oy)`.

### 3.9 `core.RejaliVazifa`
nomi (40, unique), oxirgi_boshlanish, oxirgi_muvaffaqiyat, oxirgi_xato (datetime, null), xato_matni, natija (200), egasi (64), ijara_muddati. `ishchi` nomli yozuv bir vaqtda faqat bitta ishchi ishlashi uchun «ijara» (lease) vazifasini ham bajaradi.

### 3.10 `core.IshKalendari`
sana (date, unique), tur (`dam`/`ish`), izoh (150).

### 3.11 `core.KorishJurnali`
vaqt (auto, indeks), user (FK, N), kim_nomi (150), lavozim (60), amal (`korish`/`yuklab`/`eksport`/`tahrir`), obyekt_turi, obyekt_id, obyekt_nomi, fuqaro (FK User, N), ip. Indekslar: `(fuqaro, -vaqt)`, `(user, -vaqt)`. Admin'da faqat o'qiladi.

### 3.12 `murojaat.Murojaat`
| Maydon | Tur / qiymatlar |
|---|---|
| muallif | FK User (P) |
| mahalla | FK Mahalla (P) |
| turi | `ariza` / `shikoyat` / `taklif` |
| kategoriya | 37 ta masala kaliti (5.1) |
| sarlavha (150), matn, manzil (255) | |
| ustuvorlik | 1 past, 2 o'rta, 3 yuqori, 4 shoshilinch |
| holat | `yangi`, `korib`, `bajar`, `hal`, `rad` |
| masul | FK User (N) |
| yonaltirilgan (12), yonaltirish_sababi (255) | |
| birgalikda, maxfiy | bool |
| yuqori_organ, yuqori_vaqt, tashqi_raqam | 11 ta organ (6.3) |
| kocha | FK Kocha (N) |
| nazorat_muddati (date), uzaytirilgan, uzaytirish_sababi, ogohlantirildi | muddat nazorati |
| eskalatsiya | 0 yo'q, 1 rais, 2 hokimlik; eskalatsiya_vaqt |
| fuqaro_baho (`hal`/`hal_emas`), fuqaro_baho_vaqt, qayta_ochilgan (smallint) | |
| lat, lon, joy_rasmdan | joylashuv; rasmdan olinganmi |
| kichik_masala (40) | masalan `yol:chuqur` |
| xavfli, tasir_oila (uint, sukut 1) | |
| asosiy | FK self (N): dublikat bo'lsa asosiy murojaat; `birlashtirilgan_vaqt` |
| ustuvorlik_bali (0–100), ustuvorlik_daraja | `favqulodda`/`yuqori`/`orta`/`past` |
| rasm | ImageField (tasodifiy nom: `murojaat/YYYY/MM/uuid.ext`) |
| qollab | M2M User |
| yaratilgan, yangilangan, hal_qilingan | datetime |

Indekslar: `(mahalla, holat)`, `kategoriya`, `yonaltirilgan`, `ustuvorlik_bali`. Raqam: `MM-00001`. `korish_mumkin(user)`: muallif yoki admin; xodim faqat o'z mahallasida; maxfiy bo'lsa faqat rais, profilaktika inspektori yoki mas'ul.

### 3.13 `murojaat.Harakat`
murojaat (FK, C), muallif (FK User, N), matn, eski_holat, yangi_holat, vaqt.

### 3.14 `murojaat.DublikatNomzod`
a (FK Murojaat, C, eski), b (FK Murojaat, C, yangi), ball (float), izoh (120), qoshni (bool: boshqa mahalla), holat (`taklif`/`birlashdi`/`rad`, indeks), qaror_bergan (FK User, N), qaror_vaqt, yaratilgan, algoritm (10, sukut «2»). `unique (a, b)`.

### 3.15 `hujjat.Hujjat`
nomi (200), tur (id, daftar, oila, daromad, tibbiy, biznes, dalolatnoma, bayonnoma, royxat, buyruq, rasm, boshqa), fayl (FileField, tasodifiy nom), asl_nomi, hajm (bayt), izoh (500), ichki (bool: faqat xodimlar), yuklagan (FK User, N), mahalla (FK, P), fuqaro (FK User, P, null), murojaat (FK, C, null), ariza (FK KreditAriza, C, null), yaratilgan. Raqam `H-00001`. Ruxsat etilgan: pdf, doc, docx, xls, xlsx, csv, txt, jpg, jpeg, png; 10 MB gacha.

### 3.16 `kredit.KreditDastur`
nomi (160), bank (120), maqsad (tadbirkorlik, kasanachilik, qishloq, chorva, talim, uyjoy), tavsif, min_summa, max_summa (decimal), foiz (decimal 5,2), muddat_oy, imtiyozli_oy, taminot (255), hujjatlar (text), uchun_temir_daftar / uchun_yoshlar_daftari / uchun_ayollar_daftari / uchun_kam_taminlangan / hammaga (bool), yettilik_tavsiyasi (bool), manba_url, faol, yangilangan (date). Metodlar: `mosligi(user)`, `tolov()`. Funksiya `oylik_tolov()` — annuitet formulasi, imtiyozli davrda faqat foiz.

### 3.17 `kredit.KreditAriza`
fuqaro (FK User, P), dastur (FK, P), summa, muddat_oy, loyiha (text), ish_orni, holat (`yuborildi`, `mahallada`, `tavsiya`, `bankda`, `berildi`, `rad`), yettilik_xulosasi, korib_chiqdi (FK User, N), yaratilgan, yangilangan. Raqam `KA-00001`. `clean()` summa va muddatni dastur chegarasi bilan tekshiradi.

### 3.18 `kredit.ArizaHarakat`
ariza (FK, C), muallif (FK User, N), yangi_holat, matn, vaqt.

### 3.19 `telegram_bot.TelegramProfil`
user (OneToOne, C), chat_id (bigint, unique), username, bildirishnoma (bool), ulangan, oxirgi_eslatma (date), bot_orqali (bool: botda ro'yxatdan o'tgan, saytga kirmaydi).

### 3.20 `telegram_bot.TgHolat`
chat_id (unique), holat (20), data (JSON), yangilangan. Suhbat bosqichlari.

### 3.21 `telegram_bot.TgUlashKodi`
user (FK, C), kod (unique, `secrets.token_urlsafe(18)`), yaratilgan, ishlatilgan. 30 daqiqa amal qiladi.

### 3.22 `telegram_bot.ChiquvchiXabar`
chat_id (indeks), matn, tugmalar (JSON), holat (`kutmoqda`/`yuborildi`/`xato`/`bekor`), urinish, keyingi_urinish, xato (300), yaratilgan, yuborilgan. Indeks `(holat, keyingi_urinish)`.

### 3.23 django-axes
`AccessAttempt`, `AccessLog` (kirish urinishlari va tarixi; 30 kundan eskilari rejali vazifa tozalaydi).

### 3.24 Aloqalar qisqacha
`Mahalla` 1—N `User`, `Murojaat`, `Kocha`, `Hujjat` · `Kocha` 1—N `InfraHolat`, `Murojaat` · `User` 1—N `Murojaat` (muallif, masul) · `Murojaat` 1—N `Harakat`, `Hujjat`; o'zi bilan (`asosiy`) · `KreditDastur` 1—N `KreditAriza` 1—N `ArizaHarakat`, `Hujjat` · `User` 1—1 `TelegramProfil`.

## 4. Foydalanuvchi turlari va ruxsatlar

- **Fuqaro:** faqat o'z murojaatlari, arizalari, hujjatlari; saytda (bot hozircha o'chiq).
- **Xodim (yettilik a'zosi, 7 lavozim):** ikkinchi parol qo'ymaguncha hech narsa ochilmaydi; faqat o'z mahallasi; maxfiy murojaatlarni faqat rais, profilaktika inspektori va biriktirilgan mas'ul ko'radi.
- **Admin:** hammasi.
- Fuqaro profili bloklarini ko'rish (`PROFIL_RUXSAT`, `core/yettilik.py`):

| Lavozim | Daftarlar | Kredit | Hujjatlar |
|---|---|---|---|
| rais, ma'mur | ✓ | ✓ | ✓ |
| hokim, yoshlar, xotin | ✓ | ✓ | ✓ |
| ijtimoiy, profil | ✓ | — | ✓ |
| soliq | — | ✓ | — |

## 5. Yo'naltirish va masalalar

### 5.1 37 ta masala (kalit — nomi — mas'ul; B = birgalikdagi qaror, M = maxfiy)
- **Rais:** yol (Yo'l va trotuar), yoritish, suv, gaz, elektr, kanal, chiqindi, obod, malumotnoma, uyjoy (B), boshqa («Qaysi xodimga borishni bilmayman»).
- **Hokim yordamchisi:** bandlik, tadbirkor, kredit (B), kambagal (B), tomorqa.
- **Yoshlar yetakchisi:** talim, yoshlar_ish, sport, ydaftar (B).
- **Xotin-qizlar faoli:** ayollar_ish, oilaviy (M), ayol_biznes, adaftar (B).
- **Profilaktika inspektori:** nizo, tartib, voyaga (M), zoravonlik (M).
- **Soliq inspektori:** soliq, soliq_royxat, soliq_imtiyoz.
- **Ijtimoiy xodim:** keksalar, nogironlik, nafaqa, moddiy (B), tdaftar (B), tibbiy.

Infratuzilma masalalari (`INFRA`): yol, suv, elektr, gaz, kanal, yoritish, chiqindi, obod. Dublikat qidirish faqat shularda.

### 5.2 Mas'ulni tanlash (`masul_lavozim`, `masul_tanla`)
1. Masaladan asosiy lavozim olinadi.
2. `bandlik` yoki `tadbirkor` va murojaatchi ayol (jins = `a`) → xotin-qizlar faoli.
3. `bandlik` va yosh ≤ 30 → yoshlar yetakchisi.
4. Mahallada shu lavozim egasi yo'q bo'lsa → rais (sabab yozib qo'yiladi).
5. `birgalikda` va `maxfiy` belgilari masaladan qo'yiladi.
6. `zoravonlik` murojaati ustuvorligi avtomatik «shoshilinch» (4).

### 5.3 Boshqa tashkilotga yo'naltirish yo'riqnomasi (`TASHQI_YORIQNOMA`)
Yo'l → hokimlik, Avtomobil yo'llari qo'mitasi, «Xalq nazorati»; suv va kanalizatsiya → suv ta'minoti korxonasi; elektr → hududiy elektr tarmoqlari; gaz → Hududgaztaminot (gaz hidida avval 104); chiqindi va obodonlashtirish → hokimlik; Temir daftar, moddiy yordam, kambag'allikdan chiqish → «Inson» markazi. Yuqori organlar (11): hokimlik, Xalq qabulxonasi, Prezident Virtual qabulxonasi, Xalq nazorati, Avtomobil yo'llari qo'mitasi, suv, elektr, gaz, «Inson», boshqa tashkilot.

## 6. Murojaat hayot sikli

### 6.1 Yaratish (`services.yarat`)
1. Xavfli-ligi aniqlanadi (matndan yoki fuqaro belgisi bilan).
2. Kunlik chegara (5 ta); xavfli murojaat chegaraga kirmaydi.
3. Xavfli bo'lsa ustuvorlik = 4.
4. Ko'cha avtomatik aniqlanadi (`kocha_aniqla`).
5. Rasm: avval GPS o'qiladi, so'ng EXIF tozalanadi. Fuqaro joy bermagan va murojaat maxfiy bo'lmasa, rasm GPS'i taxminiy joy bo'ladi (`joy_rasmdan`).
6. Yo'naltirish, ball hisoblash, saqlash, dublikat nomzodlarini hisoblash.
7. `Harakat` yozuvlari: «Murojaat yuborildi» va «Avtomatik yo'naltirildi».

### 6.2 Muddatlar
- Ariza va shikoyat 15 kalendar kun, taklif 30 kun (`MUDDAT_KUN`). Oxirgi kun dam olishga to'g'ri kelsa surish sozlamasi `MUDDAT_SURILSIN` (sukut o'chiq).
- Uzaytirish (`uzaytir`): bir marta, ko'pi bilan 30 kun, sabab kamida 10 belgi, murojaatchiga xabar.
- **Nazorat (`muddat_nazorati`, har 15 daqiqada):**
  1. Muddatdan 2 kun oldin (`OGOHLANTIRISH_KUN`) mas'ulga eslatma (`ogohlantirildi`).
  2. Muddat o'tsa → eskalatsiya 1 (rais nazoratida).
  3. Muddat o'tganiga 3 ish kunidan oshsa (`ESKALATSIYA_ISH_KUNI`) → eskalatsiya 2 (hokimlik), `yuqori_organ = hokimlik`.
  4. Har bosqich shartli `update()` bilan (poyga holatiga qarshi).
- Ish kunlari hisobi `ish_kuni_qosh()`: shanba, yakshanba, `IshKalendari` bayramlari hisobga olinmaydi; `ish` turidagi sanalar ish kuni.

### 6.3 Fuqaro bahosi (`fuqaro_baho`)
«Hal qilindi»dan keyin 30 kun ichida fuqaro «hal bo'ldi» yoki «hal bo'lmadi» deydi. «Hal bo'lmadi» → murojaat (yoki uning asosiysi) qayta ochiladi, holat «ko'rib chiqilmoqda», yangi muddat 3 ish kuni, `qayta_ochilgan` oshadi, birlashtirilgan murojaatlar ham qayta ochiladi.

### 6.4 Holat o'zgarishi
`holat_ozgartir`: Harakat yoziladi, asosiy murojaat holati o'zgarsa birlashtirilganlar ham shu holatga o'tadi va mualliflariga xabar boradi.

## 7. Dublikat aniqlash (`core/dublikat.py`, Django'siz)

Sozlamalar: `CHEGARA = 0.45`, `KUN = 60`, `BIR_JOY_M = 50`, `UZOQ_M = 300`, `OZAK = 4`, `MATN_MIN = 0.15`, `YAQIN_JARIMA = 0.10`.

Tartib (`oxshashlik(a, b)`):
1. Masalalar bir xil yoki yaqin bo'lmasa → 0. Yaqin guruhlar: {suv, kanal}, {elektr, yoritish}, {yo'l, obod}.
2. Kichik masalalar ikkalasida tanlangan va har xil bo'lsa → 0.
3. Biri xavfli, biri oddiy → 0.
4. Matn o'xshashligi = 0.4·Jaccard + 0.35·qamrov + 0.25·ketma-ketlik (`SequenceMatcher`), so'z o'zaklari (birinchi 4 harf), sinonimlar, kirill → lotin, o'/g' bir xillashtirish, stop-so'zlar.
5. Ikkalasida koordinata bo'lsa: 300 m dan uzoq → 0. Matn < 0.15 bo'lsa ball = 0.3·joy. Aks holda ball = 0.45·joy + 0.55·matn + 0.1 − (yaqin masala bo'lsa 0.10).
6. Koordinata yo'q bo'lsa: ball = matn + 0.05 + (manzil o'zaklari ≥ 50% mos bo'lsa 0.1) − jarima.
7. Xavf belgilari: so'z chegarali regexlar (gaz hidi, sizish, yong'in, portlash, tok urishi, uzilgan sim, qulash, ochiq lyuk va h.k.).

Guruhlash — «yulduz» usuli: har a'zo asosiy (eng eski) murojaatga o'xshash bo'lishi shart, zanjir effekti yo'q. Nomzodlar yangi murojaat yaratilganda hisoblanib `DublikatNomzod`ga yoziladi; xodim «Birlashtirish» yoki «Dublikat emas» bosadi (har qaror saqlanadi). Qo'shni mahalla nomzodlari 300 m radiusda faqat raqam, masala va holat bilan ko'rinadi.

Natija: mustaqil to'plamda F1 0.57 → 0.90 (README bo'yicha optimistik).

## 8. Ustuvorlik bali (`core/prioritet.py`, 0–100)

Ball = tur + takrorlanish + ta'sir + kutish:
- **Tur (0–30):** masalaga qarab jadval (zoravonlik 30, gaz 24, elektr 21, kanal va suv 20, tartib va tibbiy 18, yo'l, yoritish, uyjoy 14, chiqindi 12, obod 8, soliq 6, sport 4 va h.k.; standart 8). Xavf belgisi bo'lsa 30; «shoshilinch» bo'lsa kamida 22.
- **Takrorlanish (0–25):** 25 × min(1, dublikatlar_soni / 5).
- **Ta'sir (0–20):** 20 × min(1, log10(oilalar+1) / log10(51)), oilalar = tasir_oila + dublikat soni.
- **Kutish (0–25):** 25 × min(1, kun / 15), faqat ochiq murojaatda.
- Xavf belgisi va ochiq bo'lsa ball kamida 80.
- **Darajalar:** 80+ Favqulodda, 60+ Yuqori, 35+ O'rta, qolgani Past.
- Ballni rejali vazifa har soatda yangilaydi.

## 9. KPI (`kpi_tizim_ball`, `core/views.kpi`)

- Jami 100 ball: **80 tizim + 20 rais bahosi** (`KpiBaho`, 0–20, oyiga bir marta, raisga baho yo'q).
- Tizim balli = **50·H + 20·T + 10·M**, bunda:
  - H = hal qilinganlar / jami (oy ichida yaratilgan va shu a'zoga biriktirilgan murojaatlar);
  - T = max(0, 1 − o'rtacha_kun / 30), o'rtacha_kun = hal qilish o'rtacha muddati (maqsad 15 kun); hal qilinmagan bo'lsa 1;
  - M = max(0, 1 − muddatida_emaslar / jami).
- Rais hammani ko'radi va baholaydi, boshqalar faqat o'zini.
- Formula «namunaviy, rasmiy metodika emas».

## 10. Boshqa funksiyalar

- **Daftar jarayoni:** yettilik a'zosi taklif kiritadi → rais tavsiyasi yoki yettilik kelishuvi bilan qaror → `User` belgilari yangilanadi → fuqaroga bot xabari. Sahifa: `/xodim/daftar/`.
- **Kredit:** dasturlar ro'yxati va kalkulyator (Profil → Kredit imkoniyatlari), ariza bosqichlari, xodim xulosasi. Namuna dasturlar o'ylab topilgan, haqiqiy shartlarni admin kiritadi.
- **Monitoring:** xarita (nuqtalar va issiqlik xaritasi, maxfiylar chiqmaydi), infratuzilma pasporti (qamrov xonadonlar bo'yicha), hokim uchun kunlik hisobot (CSV va chop etish), aholi statistikasi, grafiklar.
- **Hujjatlar reyestri:** fayllar tasodifiy nom bilan, faqat ruxsat tekshirilgandan so'ng beriladi.
- **Rozilik:** ro'yxatdan o'tishda majburiy; `/maxfiylik/` sahifasi; rozilikni qaytarib olish → anonimlashtirish.

## 11. Sahifalar (URL)

`/` bosh · `/kabinet/` · `/yettilik/` (kimga murojaat qilaman) · `/murojaat/` (mening), `/murojaat/yangi/`, `/murojaat/boshqaruv/`, `/murojaat/dublikatlar/`, `/murojaat/<id>/`, `/<id>/rasm/`, `/<id>/oxshash/` · `/xodim/kpi/`, `/xodim/fuqarolar/`, `/xodim/fuqarolar/<id>/`, `/xodim/daftar/`, `/xodim/statistika/`, `/xodim/aholi/`, `/xodim/pasport/`, `/xodim/xarita/`, `/xodim/hisobot/` · `/kredit/…` · `/hujjat/…` · `/telegram/ulash/`, `/telegram/uzish/` · `/kirish/` (fuqaro), `/xodim/kirish/`, `/kirish/tasdiq/`, `/royxat/`, `/profil/`, `/profil/ikki-bosqich/`, `/profil/ikki-bosqich/sozlash/`, `/profil/ikkinchi-parol/`, `/profil/rozilik-qaytarish/`, `/maxfiylik/`, `/rozilik/`, `/admin/`.

## 12. Telegram bot — hozircha O'CHIQ

**30.11.2026 qarori:** bot sozlama bilan yopildi (`TELEGRAM_YOQILGAN=0`, sukut). Sabab: xodimning Telegram akkaunti buzilsa, bot orqali murojaatchilarning ismi, telefoni, manzili, «Mening navbatim» ro'yxatlari va daftar takliflari begona qo'lga o'tishi, murojaatlarga izoh yozilishi mumkin edi; ikki bosqichli kirish kodi ham Telegram'ga kelardi.
- O'chiqligida: Telegram serveriga umuman so'rov yuborilmaydi (`api.yoqilgan()` False), saytdagi Telegram bo'limlari yashiriladi, `ishchi` faqat rejali vazifalarni bajaradi, bildirishnomalar saytdagi kabinetda.
- Yopilgandan keyin: `python manage.py telegram_uzish` (barcha bog'lanishlar va navbatdagi xabarlar o'chadi), @BotFather → `/revoke`.
- Bot kodi saqlangan va testlanadi (testlarda yoqiq). Qayta yoqish: `TELEGRAM_YOQILGAN=1` + yangi token. Tavsiya: avval xodim bildirishnomalaridan shaxsiy ma'lumotlarni olib tashlash yoki botni faqat fuqarolar uchun qoldirish.

Bot yoqilgan holatdagi imkoniyatlar:

- **Ro'yxatdan o'tish botda:** telefon (faqat o'z kontakti, `contact.user_id == from.id`), F.I.Sh., mahalla, rozilik. Bunday hisobning paroli yo'q, saytga kirib bo'lmaydi.
- **Ulash:** saytdagi hisob telefon bo'yicha faqat `telefon_tasdiqlangan` bo'lsa ulanadi; boshqa holda Profil → «Telegram'ni ulash» (bir martalik havola, 30 daqiqa). Xodim hisobi telefon orqali ulanmaydi.
- **Fuqaro:** masalani tanlash yoki oddiy so'z bilan yozish (`qidir()` kalit so'zlar bo'yicha mos masalalarni taklif qiladi), matn, joylashuv, rasm, dublikatga qo'shilish taklifi, «Murojaatlarim», izoh, baho berish, kontaktlar.
- **Xodim:** yangi murojaat xabari, holat tugmalari, «Mening navbatim», «Muddati o'tganlar», «Bugungi holat», daftar takliflari, kunlik eslatma (`TELEGRAM_ESLATMA_SOAT`, sukut 9).
- **Bildirishnomalar:** holat o'zgarishi, izoh, qayta yo'naltirish, kredit arizasi holati, daftar taklifi va qarori. Hammasi `ChiquvchiXabar` navbati orqali.
- Navbat: soniyasiga 25 ta, bir chatga 1 ta; 429 → `retry_after`; xatoda 1/5/30/120 daqiqadan keyin qayta; 403 → bekor.

## 13. Xavfsizlik va ishonchlilik

- **Kirish:** django-axes, 5 xato → 15 daqiqa blok (fuqaro: login bo'yicha; xodim: login+IP); tushunarli blok sahifasi; `axes_reset_username <login>`.
- **Ikki bosqichli kirish — ikkinchi parol** (`accounts/ikki_bosqich.py`, migratsiya `0009`): login va asosiy paroldan keyin hisob egasi o'zi qo'ygan ikkinchi parol so'raladi. Profil → «Ikkinchi parol» (`/profil/ikkinchi-parol/`): qo'yish, almashtirish, olib tashlash — har biri asosiy parol bilan. Faqat xesh saqlanadi (`make_password`). Talablar: ≥6 belgi, asosiy paroldan farqli (asosiy parolni o'zgartirishda ham tekshiriladi), oddiy/login/telefon rad etiladi. Xodim va ma'mur uchun **majburiy** (`IKKI_BOSQICH_XODIM=1`): qo'ymaguncha `SozlashMajburiy` middleware faqat ikkinchi parol (yoki ilova ulash) sahifasini ochadi; xodim uni olib tashlay olmaydi. Fuqaroga ixtiyoriy. Birinchi qo'yilganda 8 zaxira kod. 15 daqiqada 10 xato → 15 daqiqa blok (ilova kodi bilan umumiy hisoblagich).
- **Qo'shimcha (ixtiyoriy) — autentifikator ilovasi (TOTP, RFC 6238):** ikkinchi parol bilan birga yoqilsa, kirishda ikkalasi ham so'raladi; zaxira kod ikkinchi bosqichni to'liq almashtiradi. Google/Microsoft Authenticator, Aegis, FreeOTP; 6 raqam, 30 soniya, ±1 oraliq; kod internetsiz, hech qayerga yuborilmaydi; kalit Fernet bilan shifrlangan; bitta kod qayta ishlamaydi; 15 daqiqada 10 xato → 15 daqiqa blok (foydalanuvchi bo'yicha, bazada); 8 zaxira kod; QR (`segno`, SVG). Yangi telefon — Profil → «Ilovani yangi telefonga ulash» (parol bilan); ma'mur «qayta tiklash» amali. `/admin/login/` xodim kirishiga yo'naltiriladi. RFC 6238 test vektorlari bilan tekshirilgan.
- **Sessiya:** xodim 8 soat va 30 daqiqa harakatsizlik; fuqaro 14 kun; HttpOnly, SameSite=Lax; `DEBUG=0` da Secure cookie, HSTS, SSL yo'naltirish.
- **Ko'rish jurnali** (`KorishJurnali`), «Ma'lumotlaringizni kim ko'rdi», bir xodim soatiga 50+ profil ochsa ma'murga ogohlantirish, saqlash muddati 3 yil (`JURNAL_SAQLASH_KUN`).
- **Rasm:** EXIF tozalash, 2000 px, JPEG, 8 MB, himoyalangan berish (`MEDIA_X_ACCEL`, Nginx `internal`).
- **Anonimlashtirish** (`accounts/anonim.py`): ism «Anonim fuqaro #id», telefon, manzil, tug'ilgan sana, jins, daftar belgilari tozalanadi, hisob o'chiriladi, parol yaroqsiz, Telegram bog'lanishi va kodlar o'chadi; maxfiy murojaatlarning manzili va koordinatasi o'chadi; murojaatlar qoladi. Xodim va ma'mur anonimlashtirilmaydi.
- **CSV:** formula in'ektsiyasidan himoya (`core/csvx.py`).
- **Spam:** kuniga 5 murojaat; ro'yxatdan o'tishda soatiga 5 hisob; yashirin «tuzoq» maydon; band telefon rad etiladi.
- **Zaxira** (`core/zaxira.py`): baza (SQLite online backup yoki `pg_dump`) + media → `.tar.gz` → Fernet shifrlash (`ZAXIRA_KALIT`), aylanma saqlash 7 kun / 4 hafta / 12 oy, `--tekshir`, `--ochish`, ikkinchi nusxa papkasi.
- **Loglar:** `logs/mahalla.log`, `logs/xatolar.log` (10 MB × 10); jiddiy xatolar ma'murga Telegram orqali (faqat bot yoqilgan bo'lsa; takrori 10 daqiqada bittaga cheklanadi).

## 14. Fon vazifalari (`core/rejali.py`) va buyruqlar

| Vazifa | Jadval |
|---|---|
| muddat_nazorati | har 15 daqiqada |
| ustuvorlik | har soatda |
| eslatma (xodimlarga; faqat bot yoqilgan bo'lsa) | kuniga bir marta, 9:00 dan keyin |
| tozalash (sessiya, ulash havolalari, eski xabarlar, axes, jurnal) | 2:00 |
| zaxira | 3:00 |
| dublikat (qayta hisoblash) | 4:00 |

Buyruqlar: `ishchi` (bot + navbat + rejali vazifalar, bitta jarayon; `telegram_bot` eski nomi), `rejali` (bir marta), `muddat_nazorati`, `ustuvorlik_yangila`, `dublikat_qayta_hisobla`, `dublikat_baho [--ajrat] [--csv]`, `zaxira [--kalit-yarat | --tekshir | --ochish]`, `kalendar_yukla YIL`, `namuna [--tozala]`, `tarjima_yangila`, `telegram_uzish [--tasdiq]`, `axes_reset_username`.

## 15. Sozlamalar (`.env`)

`DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (sukut 0), `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_SSL_REDIRECT`, `DJANGO_BEHIND_PROXY`, `POSTGRES_DB/USER/PASSWORD/HOST/PORT`, `TELEGRAM_YOQILGAN` (0), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `SITE_URL`, `TELEGRAM_ESLATMA_SOAT`, `IKKI_BOSQICH_XODIM`, `KUNLIK_MUROJAAT_LIMIT` (5), `ROYXAT_SOATLIK_LIMIT` (5), `KIRISH_XATO_CHEGARA` (5), `KIRISH_BLOK_DAQIQA` (15), `SESSIYA_XODIM_SOAT` (8), `SESSIYA_XODIM_HARAKATSIZ_DAQIQA` (30), `MUDDAT_SURILSIN` (0), `ZAXIRA_KALIT`, `ZAXIRA_PAPKA`, `ZAXIRA_NUSXA_PAPKA`, `MEDIA_X_ACCEL`.
Boshqa: `MUROJAAT_RASM_MAX_MB=8`, `MUROJAAT_RASM_MAX_PX=2000`, `HUJJAT_MAX_MB=10`, `JURNAL_SHUBHALI_SONI=50`.

## 16. Testlar (186 ta)

`core/tests_ishonchlilik.py` 50, `accounts/tests_ikki_bosqich.py` 33 (ikkinchi parol, TOTP, majburiy sozlash, Telegram o'chiqligi), `core/tests.py` 21, `core/tests_algoritm.py` 17, `core/tests_monitoring.py` 15, `telegram_bot/tests.py` 12, `murojaat/tests.py` 10, `accounts/tests_axes.py` 9, `murojaat/tests_dublikat2.py` 8, `telegram_bot/tests_ulash.py` 4, `core/tests_admin.py` 3, `accounts/tests_siyosat.py` 3, `murojaat/tests_poyga.py` 1. Ishga tushirish: `python manage.py test`.

## 17. O'rnatish va namuna hisoblar

```
python -m venv .venv && pip install -r requirements.txt
cp .env.example .env     # o'z kompyuteringizda DJANGO_DEBUG=1
python manage.py migrate
python manage.py kalendar_yukla 2026
python manage.py namuna
python manage.py runserver
```
Namuna hisoblar (parol `Mahalla2026!`): `admin`; `bodomzor_rais`, `bodomzor_hokim`, `bodomzor_yoshlar`, `bodomzor_xotin`, `bodomzor_profil`, `bodomzor_ijtimoiy`, `bodomzor_soliq`; `minor_rais` va boshqalar; `fuqaro`. Xodimlar va `admin` birinchi kirishda ikkinchi parol qo'yadi. Serverda: gunicorn + Nginx, `ishchi` doimiy xizmat sifatida, Nginx'da `/media/murojaat/` va `/media/hujjatlar/` yopiladi.

## 18. Cheklovlar (kodda tilga olingan)

- Kredit dasturlari namunaviy (o'ylab topilgan), haqiqiy shartlarni admin kiritadi.
- KPI formulasi va ustuvorlik og'irliklari ekspert baholash asosida, rasmiy metodika emas.
- Dublikat natijasi mustaqil to'plamda optimistik; real baho pilotda `dublikat_baho` bilan.
- Telefon raqami saytda SMS bilan tasdiqlanmaydi.
- Telegram bot xavfsizlik sababli o'chiq; fuqarolar faqat sayt orqali murojaat qiladi.
- `DJANGO_SECRET_KEY` o'zgartirilsa, autentifikator kalitlari o'qilmaydi — hamma ilovani qayta ulaydi (zaxira kod yoki ma'mur orqali).
- Shaxsga doir ma'lumotlar bo'yicha server joyi, saqlash muddatlari va ro'yxatdan o'tkazish yurist bilan kelishiladi.
- Brauzer joylashuvi faqat HTTPS yoki localhost'da ishlaydi.
