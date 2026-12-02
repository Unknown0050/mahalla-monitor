# Mahalla Monitor

Mahalla infratuzilmasi va aholi muammolarini monitoring qilish hamda tahlil etish axborot tizimi (Django).

## Imkoniyatlar

**Fuqaro uchun (sayt; Telegram bot hozircha o'chiq)**
- Ro'yxatdan o'tish: F.I.Sh., telefon, mahalla. Davlat daftarlarini («Temir daftar», «Yoshlar daftari», «Ayollar daftari», kam ta'minlangan oila) fuqaro o'zi belgilamaydi — ular mahalla yettiligi qarori bilan qo'yiladi.
- Murojaat yuborish: 37 ta masala, 7 a'zo bo'yicha guruhlangan; «qaysi muammo bilan kimga» yo'riqnomasi va oddiy so'zlar bilan qidiruv; rasm, manzil yoki joylashuv. Murojaat masalaga qarab yettilikning tegishli a'zosiga avtomatik yo'naltiriladi.
- Murojaat holatini, mas'ul xodimni va tarixini kuzatish, izoh qoldirish; hujjat (PDF, Word, Excel, rasm) yuklash.
- Fuqaro faqat o'z murojaatlari, arizalari va hujjatlarini ko'radi. Umumiy statistika va boshqalarning ma'lumotlari unga yopiq.
- Kredit imkoniyatlari umumiy ekranlarda ko'rinmaydi — faqat Profil → «Kredit imkoniyatlari» bo'limida: mos dasturlar, kalkulyator, ariza va uning bosqichlari.
- Telegram bot: saytda hisobi bo'lmasa ham murojaat yuborish (bot hisobi bilan saytga kirib bo'lmaydi), holat o'zgarganda bildirishnoma.

**«Mahalla yettiligi» a'zosi uchun** (VM 2024-yil 15-martdagi 137-son qarori asosida)
- Panel: «Mening yo'nalishim», «Mening navbatim», muddati o'tgan, birgalikdagi qaror kutayotgan va yuqori organga yuborilgan murojaatlar, a'zolar yuklamasi.
- Murojaatlar reyestri: a'zo, masala, belgi (muddat, birgalikda, maxfiy, yuqoriga) bo'yicha filtrlar; qayta yo'naltirish, holat, izoh, tuman hokimligi yoki Xalq qabulxonasiga yuborish.
- Fuqarolar reyestri va fuqaro kartochkasi; davlat daftarlariga kiritish/chiqarish taklifi → rais tavsiyasi yoki yettilik kelishuvi (kvorum va ovozlar bilan).
- Kredit arizalari: yettilik xulosasi va tavsiyasi, bankka yuborish bosqichlari.
- Aholi statistikasi va murojaatlar tahlili (grafiklar), KPI (80% tizim ko'rsatkichlari + 20% rais bahosi), hujjatlar reyestri.
- Telegram bot: yangi murojaat haqida darhol xabar, holatni tugmalar bilan o'zgartirish, kunlik eslatma.
- Har bir xodim faqat o'z mahallasi ma'lumotlarini ko'radi; maxfiy murojaatlarni faqat rais, profilaktika inspektori va mas'ul ko'radi; tizim ma'muri hammasini.

## Mahalla yettiligi: yo'naltirish, maxfiylik, KPI

Barcha qoidalar bitta faylda: `core/yettilik.py` (a'zolar, vazifalar, 37 ta masala, kim nimaga mas'ul, KPI formulasi).

- **Avtomatik yo'naltirish.** Fuqaro masalani tanlaydi, murojaat tegishli a'zoga biriktiriladi. Infratuzilma, ma'lumotnoma va «bilmayman» raisga; ish, tadbirkorlik, kredit, tomorqa hokim yordamchisiga; ta'lim, sport, «Yoshlar daftari» yoshlar yetakchisiga; oilaviy masalalar va «Ayollar daftari» xotin-qizlar faoliga; nizo, tartibbuzarlik, zo'ravonlik profilaktika inspektoriga; soliqlar soliq inspektoriga; keksalar, nogironlik, nafaqa, moddiy yordam, «Temir daftar» ijtimoiy xodimga. Ish va tadbirkorlik masalasida ayollar xotin-qizlar faoliga, 30 yoshgacha yoshlar yoshlar yetakchisiga yo'naltiriladi. Mahallada lavozim bo'sh bo'lsa, raisga tushadi.
- **Birgalikdagi qaror.** Daftarlar, subsidiya, moddiy yordam, kambag'allikdan chiqish va uy-joy masalalari «birgalikdagi qaror» belgisini oladi.
- **Maxfiy murojaatlar.** Oiladagi zo'ravonlik, oilaviy nizolar va voyaga yetmaganlar xulqi bo'yicha murojaatlarni (va ularga ilova qilingan hujjatlarni) faqat rais, profilaktika inspektori va biriktirilgan mas'ul ko'radi.
- **Yuqori organga yuborish.** Xodim murojaatni tuman hokimligi, Xalq qabulxonasi yoki mas'ul tashkilotga yuborilgan deb belgilaydi; tarixga yoziladi.
- **«Kimga murojaat qilaman?»** (`/yettilik/`): 7 a'zo, vazifalari, masala→a'zo jadvali, mahalladagi xodimlarning ism va telefoni, manbalar.
- **KPI** (`/xodim/kpi/`): 80 ball tizim ko'rsatkichlaridan (namunaviy formula), 20 ballni rais beradi. Rais hammani ko'radi va baholaydi, boshqa a'zolar faqat o'zini ko'radi.

## Davlat daftarlari va kredit imkoniyatlari

- Fuqaro ro'yxatdan o'tishda va profilda «Temir daftar», «Yoshlar daftari», «Ayollar daftari», «kam ta'minlangan» belgilarini **o'zi belgilay olmaydi**: ular davlat ro'yxati asosida mahalla yettiligi qarori bilan qo'yiladi.
- Tartib: yettilik a'zosi fuqaro kartochkasida (`Fuqarolar → fuqaro → Davlat daftarlari`) kiritish yoki chiqarish taklifini asosi bilan kiritadi → mahalla raisi **o'z tavsiyasi bilan** yoki **yettilik kelishuvi bilan** (ha/yo'q ovozlari; kamida 5 a'zo, oddiy ko'pchilik, teng bo'lsa rais ovozi hal qiluvchi) tasdiqlaydi yoki rad etadi. Barcha takliflar va qarorlar: `/xodim/daftar/`.
- Avval fuqarolar o'zi belgilagan, lekin tasdiqlanmagan belgilar `migrate` paytida avtomatik ravishda qaror kutayotgan takliflarga aylantiriladi.
- Kredit imkoniyatlari umumiy menyu, bosh sahifa va kabinetda ko'rsatilmaydi: fuqaro ularni faqat **Profil → Kredit imkoniyatlari** bo'limidan ochadi (kirish talab qilinadi). Xodimlar uchun «Kreditlar» (arizalarni ko'rib chiqish) menyusi saqlangan.

## Boshqaruv paneli (/admin/)

Django admin [Unfold](https://unfoldadmin.com) mavzusi bilan qayta bezatilgan (`pip install -r requirements.txt` — `django-unfold==0.91.0` qo'shildi; bu versiya Python 3.11 va undan yangisida ishlaydi, yangiroq Unfold versiyalari Python 3.12 talab qiladi):
- **Bosh sahifa** — asosiy ko'rsatkichlar (ochiq, muddati o'tgan, 30 kunda hal qilingan, fuqarolar, daftar takliflari, kredit arizalari), 14 kunlik grafik, ochiq murojaatlar masalalari, eng ustuvor murojaatlar, mahallalar kesimi va so'nggi amallar;
- **yon menyu** o'zbekcha bo'limlar bilan, muddati o'tgan murojaatlar, kutilayotgan daftar takliflari va yangi kredit arizalari soni belgida ko'rinadi; `Ctrl+K` — bo'lim va yozuvlarni qidirish;
- **ro'yxatlar** ixcham: holat, ustuvorlik bali va nazorat muddati rangli belgilar bilan, ochiladigan filtrlar (masala, mahalla, sana oralig'i, ball oralig'i), murojaatlarni CSV (Excel) ga yuklab olish va ballni qayta hisoblash amallari;
- **tahrir sahifalari** bo'limlarga (tab) ajratilgan: masalan murojaatda — Murojaat, Holat va mas'ul, Muddat va nazorat, Ustuvorlik va dublikat, Fuqaro bahosi, Ko'rib chiqish tarixi, Birlashtirilgan murojaatlar;
- qorong'i/yorug' rejim, telefonga moslashgan; ishlab chiqish muhitida sarlavhada «Sinov muhiti» yorlig'i chiqadi.

Unfold va Django admin'da o'zbekcha tarjima to'liq emas — yetishmaganlari `locale/tarjimalar.py` da. O'zgartirsangiz: `python manage.py tarjima_yangila` (gettext o'rnatish shart emas).

## Davlat talablariga moslashtirish va monitoring (3-bosqich)

Amaldagi davlat tizimlari tahlili (`docs/davlat-tizimlari-tahlili.md`) asosida mahalla ish tartibiga moslab qo'shildi.

**Murojaat muddatlari** («Jismoniy va yuridik shaxslarning murojaatlari to'g'risida»gi Qonun, PF-51):
- murojaat turi: ariza va shikoyat — 15 kun, taklif — 1 oy; nazorat muddati avtomatik qo'yiladi;
- mas'ul muddatni bir marta, ko'pi bilan 1 oyga, sababini yozib uzaytiradi — murojaatchiga xabar boradi;
- muddatdan 2 kun oldin mas'ulga eslatma; muddat o'tsa — mahalla raisi nazorati; o'tganiga 3 ish kunidan oshsa — tuman hokimligi nazorati (murojaatchiga va raisga xabar);
- tekshiruv sahifalar ochilganda, botning kunlik eslatmasida va `python manage.py muddat_nazorati` buyrug'i bilan bajariladi.

**Fuqaro bahosi:** «Hal qilindi»dan keyin murojaatchi 30 kun ichida «Ha, hal bo'ldi» yoki «Yo'q, hal bo'lmadi» deydi (saytda yoki bot tugmasi bilan). «Yo'q» bo'lsa murojaat qayta ochiladi va 3 ish kunida qayta ko'riladi. Jamoaviy (birlashtirilgan) murojaatda kimdir rozi bo'lmasa, butun guruh qayta ochiladi; xodim mualliflar bahosini ko'radi.

**Daftarlar:** «Temir daftar» — ijtimoiy xodim bahosi majburiy, yettilik 5 kunda (shoshilinch holatda 1 kunda) ko'radi (VMQ 313); «Ayollar daftari» — 30 yoshdan katta ayollar, 9 ish kuni (Nizom 145); «Yoshlar daftari» — 30 yoshgacha. «Kam ta'minlangan» o'rniga **Ijtimoiy reyestr**: mahalla qaror qilmaydi, my.gov.uz ma'lumotnomasi raqami bilan qayd etadi.

**Monitoring bo'limi** (menyuda «Monitoring»):
- **Xarita** — murojaatlar nuqtalari (rang — ustuvorlik) va issiqlik xaritasi; joylashuvi yo'qlari ko'cha nuqtasida; maxfiy murojaatlar chiqmaydi. Leaflet kutubxonasi loyiha ichida, xarita fonini OpenStreetMap beradi (internet kerak).
- **Infratuzilma pasporti** — ko'chalar bo'yicha suv, kanalizatsiya, gaz, elektr, yoritish, yo'l, chiqindi; qamrov xonadonlar soni bo'yicha; har katakda ochiq murojaatlar soni.
- **Kunlik hisobot** — hokim uchun: bugun kelgan/hal qilingan, muddati o'tgan, rais va hokimlik nazoratidagilar, qayta ochilganlar, fuqaro tasdiqlagan foiz, favqulodda, tashqi tashkilotlardagilar; CSV (Excel) va chop etish/PDF.

**Tashqi tashkilotlar:** «Xalq nazorati», Avtomobil yo'llari qo'mitasi, suv/gaz/elektr korxonalari, «Inson» markazi, Virtual qabulxona va boshqalar; tashqi raqamni kuzatish; har masala uchun «qayerga yuboriladi» yo'riqnomasi.

**Rozilik:** ro'yxatdan o'tishda shaxsga doir ma'lumotlarni qayta ishlashga rozilik majburiy, botda mahallani tanlashda rozilik bildiriladi, eski foydalanuvchilardan kabinetda so'raladi; `/maxfiylik/` sahifasi.

## Dublikat murojaatlar va ustuvorlik bali (2-bosqich)

**Dublikatlar, 2-versiya** (`core/dublikat.py`, Django'siz sof funksiyalar; tahlil — `docs/yechimlar-tahlili.md`, 4–5-band):
- faqat umumiy infratuzilma masalalarida izlanadi (yo'l, suv, elektr, gaz, kanalizatsiya, yoritish, chiqindi, obodonlashtirish);
- masala bir xil yoki **yaqin** bo'lishi kerak ({suv, kanal}, {elektr, yoritish}, {yo'l, obod} — fuqaro masalani xato tanlashi mumkin);
- formada ixtiyoriy **«Aniqroq muammo»** (chuqur / trotuar / svetofor…) — har xil bo'lsa, bir joyda bo'lsa ham dublikat emas;
- **xavfli** murojaat (gaz hidi, uzilgan sim, ochiq lyuk; yoki fuqaro «Hayot yoki sog'liq uchun xavfli» belgisini qo'ygan) oddiy murojaatga hech qachon qo'shilmaydi va avtomatik «Shoshilinch» bo'ladi;
- joy yaqinligi faqat qo'shimcha ball beradi: matn umuman o'xshamasa, bir joydagi murojaatlar ham dublikat emas; 300 m dan uzoq — dublikat emas;
- sinonimlar (svet/chiroq/fonar, musor/axlat, truba/quvur, tok/elektr), kirill-lotin, o'/g' bir xillashtiriladi; manzil matnga qo'shilmaydi;
- guruhlash «yulduz» usulida: har bir a'zo asosiy murojaatga o'xshash bo'lishi shart (zanjir effekti yo'q);
- oxirgi 60 kundagi ochiq murojaatlar, chegara 0.45. Sinov: mustaqil to'plamda F1 0.57 → 0.90 (optimistik — docs/yechimlar-tahlili.md).

**Oldindan hisoblash.** O'xshashlik murojaat yaratilganda bir marta hisoblanib `DublikatNomzod` jadvaliga yoziladi (sahifa har ochilganda emas): 2000 ta murojaatda sahifa 19,5 s o'rniga darhol ochiladi. Har kecha ishchi qayta hisoblaydi; qo'lda: `python manage.py dublikat_qayta_hisobla`. Qo'shni mahalladagi 300 m ichidagi o'xshash murojaat murojaat sahifasida «Qo'shni mahallada ham» bo'limida ko'rinadi (faqat raqam, masala, holat).

**Aniqlikni o'lchash.** «O'xshash murojaatlar» sahifasida **«Birlashtirish»** va **«Dublikat emas»** tugmalari bor; har bir qaror saqlanadi. `python manage.py dublikat_baho [--ajrat] [--csv fayl.csv]` shu qarorlar asosida aniqlik, to'liqlik, F1 va eng yaxshi chegarani chiqaradi (ilmiy ish uchun).

**Ustuvorlik bali** (`core/prioritet.py`, 0–100): muammo turi 30 + takrorlanish 25 (5 ta dublikatda to'ladi) + ta'sir doirasi 20 (oilalar soni) + kutish muddati 25 (15 kunga yaqinlashgan sari). Matnda «gaz hidi», «ochiq lyuk», «sim uzilgan» kabi xavf belgisi bo'lsa — muammo turi 30 va ball kamida 80. Darajalar: Favqulodda 80+, Yuqori 60+, O'rta 35+, Past.
Og'irliklar ekspert baholash asosida belgilangan va sozlanadi (fayl boshidagi o'zgarmaslar).

**Saytda:**
- fuqaro murojaat yuborgach, yaqinda shu muammo bo'yicha murojaat bo'lsa — «qo'shilasizmi?» sahifasi (boshqa murojaatchining ismi, matni, manzili ko'rsatilmaydi). Formada «📍 Joylashuvimni qo'shish» tugmasi va «nechta oilaga ta'sir qiladi» maydoni bor;
- «Murojaatlar» reyestri sukut bo'yicha ball bo'yicha saralanadi, «+N dublikat» belgisi, daraja filtri;
- «O'xshash murojaatlar» sahifasi (`/murojaat/dublikatlar/`) — guruhlar, «Birlashtirish» va «Dublikat emas» tugmalari;
- murojaat sahifasida: ball tafsiloti, birlashtirilganlar ro'yxati («Ajratish»), o'xshashlar («Birlashtirish»);
- asosiy murojaat holati o'zgarsa, birlashtirilganlar ham shu holatga o'tadi va mualliflariga (Telegram orqali ham) xabar boradi;
- birlashtirishni rais, ma'mur yoki asosiy murojaatning mas'uli bajaradi.

**Botda:** joylashuv yuborilsa kenglik/uzunlik saqlanadi; yuborilgandan keyin o'xshash murojaat bo'lsa, qo'shilish taklif qilinadi. Xodim navbati ball bo'yicha.

Ballarni ishchi har soatda yangilaydi; qo'lda: `python manage.py ustuvorlik_yangila`.
Telefonda brauzer joylashuvi faqat HTTPS (yoki localhost) da ishlaydi.

## Telegram bot (hozircha o'chiq)

> **Bot sukut bo'yicha o'chirilgan** (`TELEGRAM_YOQILGAN=0`). Sabab: xodimning Telegram akkaunti buzilsa, bot orqali
> murojaatchilarning ismi, telefoni, manzili, ro'yxatlar va daftar takliflari begona qo'lga o'tishi, murojaatlarga izoh
> yozilishi mumkin edi. Bot o'chiqligida Telegram serveriga umuman so'rov yuborilmaydi, saytdagi Telegram bo'limlari
> yashiriladi, bildirishnomalar saytdagi kabinetda ko'rinadi. Yopilgandan keyin bajaring:
> 1. `python manage.py telegram_uzish` — barcha Telegram bog'lanishlarini va navbatdagi xabarlarni o'chiradi;
> 2. @BotFather → `/revoke` — bot tokenini bekor qiling va `.env` dan `TELEGRAM_BOT_TOKEN` ni o'chiring.
>
> Kelajakda qayta yoqish uchun (masalan, faqat fuqarolar uchun, xodim bildirishnomalarida shaxsiy ma'lumotlarsiz):
> `.env` da `TELEGRAM_YOQILGAN=1` va yangi token. Quyidagi bo'lim bot yoqilgan holat uchun.

Bot sayt bilan bitta bazada ishlaydi (`telegram_bot/`). Qo'shimcha kutubxona kerak emas.

**Sozlash.** Loyiha papkasida `.env` fayl yarating (`.env.example` dan nusxa) va yozing:
```
TELEGRAM_BOT_TOKEN=<@BotFather bergan token>
TELEGRAM_BOT_USERNAME=<bot nomi, @ belgisisiz>
SITE_URL=https://sizning-saytingiz.uz   # ixtiyoriy: botdagi «Saytda ochish» tugmalari uchun
```
Tokenni hech kimga yubormang va kodga yozmang. `.env` arxiv va gitga kirmaydi.

**Ishga tushirish** (sayt bilan parallel, alohida oynada): `python manage.py ishchi` (eski nomi `telegram_bot` ham ishlaydi). To'xtatish: Ctrl+C.
Ishchi bitta jarayonda bot, bildirishnomalar navbati va rejali vazifalarni bajaradi — quyidagi «Xavfsizlik va ishonchlilik» bo'limiga qarang.

**Botda ro'yxatdan o'tish (saytsiz).** Fuqaro botda telefon raqamini ulashadi (faqat o'z kontakti; raqamni Telegram tasdiqlaydi), F.I.Sh. va mahallasini tanlaydi — shundan keyin murojaat yubora oladi. Bunday hisobning **paroli yo'q, u bilan saytga kirib bo'lmaydi**; xodimlar ro'yxatida «Telegram» belgisi bilan ko'rinadi. Saytdagi hisob raqam bo'yicha **faqat raqami tasdiqlangan bo'lsa** ulanadi (saytda raqam tasdiqlanmaydi — begona odam boshqaning raqamini yozib qo'ygan bo'lishi mumkin); aks holda bot «saytga kiring → Profil → Telegram'ni ulash» deb javob beradi. Havola orqali ulangandan keyin kontakt ulashilsa, raqam tasdiqlanadi. Bir raqam faqat bitta faol hisobga yozilishi mumkin.

**Xavfsizlik:**
- botda fuqaro faqat o'z murojaatlarini ko'radi; boshqalarning ma'lumotlari, statistika va xodim bo'limlari unga yopiq;
- fuqaroga yuboriladigan xabarlarda saytga havolalar yo'q;
- **xodim hisobini telefon orqali ulab bo'lmaydi** — faqat saytga parol bilan kirib, Profil → «Telegram'ni ulash» (bir martalik havola, 30 daqiqa amal qiladi, bir marta ishlatiladi);
- sayt va botdan jami kuniga ko'pi bilan `KUNLIK_MUROJAAT_LIMIT` (standart 5) ta murojaat; hayot uchun xavfli murojaat chegaraga kirmaydi.

**Fuqaro uchun:** murojaat yuborish (masalani tanlash yoki muammoni oddiy so'z bilan yozish → bot mos masalani taklif qiladi; matn, joylashuv, rasm; avtomatik yo'naltirish), «Murojaatlarim» (holat, mas'ul, tarix, izoh qo'shish), «Kimga murojaat qilaman?», mahalla yettiligi kontaktlari, bildirishnomalarni yoqish/o'chirish.

**Yettilik a'zosi uchun:** yangi biriktirilgan murojaat haqida darhol xabar, kartochkada holatni o'zgartirish tugmalari (ko'rib chiqilmoqda / bajarilmoqda / hal qilindi / rad) va izoh, «Mening navbatim», «Muddati o'tganlar», «Bugungi holat», «Daftar takliflari»; har kuni `TELEGRAM_ESLATMA_SOAT` (standart 9:00) da kunlik eslatma.

**Avtomatik bildirishnomalar:** murojaat holati o'zgarsa yoki xodim izoh yozsa — fuqaroga; fuqaro izoh yozsa yoki murojaat qayta yo'naltirilsa — mas'ul xodimga; kredit arizasi holati — fuqaroga; yangi daftar taklifi — raisga; daftarga kiritish/chiqarish qarori — fuqaroga. Maxfiy murojaatlar botda ham faqat rais, profilaktika inspektori va mas'ulga ko'rinadi.

## Mavzu

Sarlavhadagi oy/quyosh tugmasi oq va qora mavzu o'rtasida almashtiradi. Tanlov brauzerda eslab qolinadi; tanlanmagan bo'lsa, qurilmaning sozlamasi ishlatiladi.

## Telefon va planshet

- Telefonda yuqori menyu yig'iladi (☰ tugmasi), pastda ilovalardagidek tezkor menyu paneli chiqadi: fuqaro uchun Kabinet, Murojaatlar, Yuborish, Kredit, Profil; xodim uchun Panel, Murojaatlar, Fuqarolar, Statistika, Profil.
- Jadvallar telefonda kartochka ko'rinishiga o'tadi, filtrlar ikki ustunga joylashadi.
- Sensorli ekranda tugmalar kamida 44 px; iPhone'da maydonga bosganda sahifa kattalashmaydi; iPhone'ning yuqori va pastki chetlari (notch) hisobga olinadi.
- Saytni telefon ekraniga ilova kabi o'rnatish mumkin: Chrome'da «Bosh ekranga qo'shish», Safari'da «Ulashish → Bosh ekranga» (`static/mahalla/manifest.json`, belgilar).

## Kirish sahifalari

| Manzil | Kim uchun |
|---|---|
| `/kirish/` | Fuqarolar (ro'yxatdan o'tish ham shu yerdan) |
| `/xodim/kirish/` | «Mahalla yettiligi» a'zolari va tizim ma'muri |

Har bir sahifa faqat o'z rolidagi foydalanuvchini kiritadi. Xodim hisoblarini ma'mur `/admin/` orqali yaratadi (Rol: «Mahalla yettiligi a'zosi», lavozim va mahalla tanlanadi).

### Parol va ikki bosqichli kirish

- Har bir parol maydonida **ko'z belgisi** bor: bosilsa yozilgan parol ko'rinadi, yana bosilsa yashiriladi (forma yuborilganda avtomatik yashiriladi). Ro'yxatdan o'tish va parolni o'zgartirishda parol ikki marta so'raladi.
- **Ikki bosqichli kirish — ikkinchi parol.** Login va asosiy paroldan keyin hisob egasi **o'zi qo'ygan ikkinchi parol** so'raladi. Uni Profil → «Ikki bosqichli kirish» → «Ikkinchi parol» bo'limida qo'yadi va almashtiradi (har amal asosiy parol bilan tasdiqlanadi).
  - Bazada faqat xeshi saqlanadi (Django PBKDF2, asosiy parol kabi) — ma'mur ham ko'ra olmaydi.
  - Talablar: kamida 6 belgi; asosiy paroldan farqli (asosiy parolni ikkinchisiga teng qilib o'zgartirib ham bo'lmaydi); 123456, login, telefon raqami kabi oddiylari rad etiladi.
  - 15 daqiqada 10 xato — 15 daqiqa blok (foydalanuvchi bo'yicha, bazada; to'g'ri kiritilsa ham blok tugaguncha kiritmaydi). Xato xabari qaysi qismi noto'g'riligini oshkor qilmaydi.
- **«Mahalla yettiligi» a'zolari va ma'murlar uchun majburiy:** ikkinchi parol qo'ymaguncha kirgandan keyin faqat ikkinchi parol sahifasi ochiladi — asosiy parolning o'zi bilan fuqarolar ma'lumotiga kirib bo'lmaydi. Xodim uni olib tashlay olmaydi, faqat almashtiradi. **Fuqarolar uchun ixtiyoriy.** Namunaviy xodim hisoblari birinchi kirishda ikkinchi parol qo'yishni so'raydi.
- Birinchi marta qo'yilganda 8 ta **zaxira kod** beriladi (bir martalik): ikkinchi parol unutilganda kirish sahifasidagi «Ikkinchi parolni unutdingizmi?» orqali kiriladi, keyin Profil'da yangi ikkinchi parol qo'yiladi.
- **Qo'shimcha (ixtiyoriy) — telefondagi autentifikator ilovasi** (TOTP, RFC 6238: Google/Microsoft Authenticator, Aegis, FreeOTP). Profil → «Telefon ilovasi» → «Ulash». Ikkinchi parol bilan birga yoqilsa, kirishda **ikkalasi ham** so'raladi. Kod internetsiz hosil bo'ladi, hech qayerga yuborilmaydi; kalit bazada shifrlangan (SECRET_KEY'dan; SECRET_KEY o'zgartirilsa ilovani qayta ulash kerak); bitta kod ikki marta ishlamaydi.
- `/admin/login/` ham xodim kirish sahifasiga yo'naltiriladi — ikkinchi bosqichni chetlab o'tib bo'lmaydi.
- Ikkinchi parol ham, zaxira kodlar ham yo'qolsa: ma'mur `/admin/` → Foydalanuvchilar → «Ikki bosqichli kirishni qayta tiklash» — foydalanuvchi keyingi kirishda yangi ikkinchi parol qo'yadi.

### Qurilmalar, IP manzil va sessiya

- **Kirgan qurilmalar** (`accounts.Seans`, `accounts/seans.py`): har kirishda IP manzil, brauzer va qurilma turi (masalan «Chrome · Windows», «Safari · iPhone»), ikki bosqich bilan kirganmi, kirgan va oxirgi faollik vaqti, oxirgi IP (o'zgarsa ko'rinadi) yoziladi.
- **Profil → «Qurilmalar va kirishlar»:** faol qurilmalar ro'yxati («shu qurilma» belgisi bilan), begona qurilmani **«Chiqarish»** yoki **«Boshqa barcha qurilmalardan chiqish»** (o'sha qurilma keyingi so'rovda hisobdan chiqariladi), so'nggi 30 kundagi muvaffaqiyatsiz kirish urinishlari (vaqt, IP, qurilma), kirishlar tarixi.
- Shu qurilmada kirgandan keyin hisobga boshqa qurilmadan kirilsa, kabinet va panelda **ogohlantirish** chiqadi.
- Parol o'zgarganda boshqa barcha qurilmalar avtomatik chiqariladi. Ma'mur: `/admin/` → «Seanslar» (qidiruv IP va login bo'yicha) va foydalanuvchilar ro'yxatida «Barcha qurilmalardan chiqarish» amali.
- Saqlash: kirishlar 3 yil, muvaffaqiyatsiz urinishlar 90 kun; muddati o'tgan seanslar avtomatik yopiladi. Fuqaro rozilikni qaytarib olsa, uning kirishlar tarixi ham o'chiriladi.
- **Haqiqiy IP manzil** (`core/ip.py`): proksi orqasida `REMOTE_ADDR` — proksining manzili. Render'da Cloudflare qo'yadigan `True-Client-IP` (`DJANGO_IP_SARLAVHA`, Render'da avtomatik), Nginx orqasida `X-Forwarded-For`ning o'ngdan `DJANGO_PROXY_COUNT`-chi yozuvi olinadi (chapdagilarni foydalanuvchi soxtalashtirishi mumkin). Shu manzil kirishni cheklash (django-axes), kirishlar va ko'rish jurnallarida ishlatiladi. Demo rejimida IP qisqartirib saqlanadi (`84.54.70.0`).
- **Access/refresh token yo'q — ataylab.** Sayt server tomonida sahifa yasaydi, shuning uchun Django sessiyasi ishlatiladi: brauzerda faqat tasodifiy identifikator (HttpOnly, Secure, SameSite=Lax cookie — JavaScript o'qiy olmaydi), hamma ma'lumot serverda. Vazifasi bo'yicha xuddi shu: xodimda 30 daqiqa harakatsizlikdan keyin tugaydi (access token kabi) va 8 soatdan oshmaydi (refresh token muddati kabi), fuqaroda 14 kun; kirishda identifikator yangilanadi; seansni serverning o'zida darhol bekor qilish mumkin (JWT'da bu qiyin). Access/refresh token alohida mobil ilova yoki tashqi API qilinganda kerak bo'ladi (masalan DRF + SimpleJWT, tokenni aylantirish va qora ro'yxat bilan).

## Hujjatlar reyestri

- Formatlar: PDF, DOC/DOCX, XLS/XLSX, CSV, TXT, JPG/PNG; 10 MB gacha (`config/settings.py` → `HUJJAT_MAX_MB`, `HUJJAT_KENGAYTMALAR`).
- Fayl biriktiriladigan joylar: fuqaro kartochkasi, murojaat, kredit arizasi yoki mahallaning umumiy hujjati (bayonnoma, Temir daftar ro'yxati, qaror).
- Fuqaro o'z hujjatlarini ko'radi va yuklaydi; xodim o'z mahallasidagi barcha hujjatlarni ko'radi. «Faqat xodimlar uchun» belgisi qo'yilgan hujjat fuqaroga ko'rinmaydi.
- Fayllar tasodifiy nom bilan saqlanadi va faqat ruxsatni tekshiruvchi `/hujjat/<id>/` orqali beriladi. PDF fayl imzosi tekshiriladi.
- Serverda `media/hujjatlar/` papkasini Nginx orqali ochiq **bermang**: yuklab olish faqat Django orqali bo'lishi kerak.

## O'rnatish

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env              # Linux: cp; o'z kompyuteringizda .env ichida DJANGO_DEBUG=1 qiling
python manage.py migrate
python manage.py kalendar_yukla 2026   # bayramlar (har yili)
python manage.py namuna             # namunaviy ma'lumotlar (ixtiyoriy)
python manage.py runserver
```

Brauzerda: http://127.0.0.1:8000

### Namunaviy hisoblar (parol: `Mahalla2026!`)

| Login | Rol |
|---|---|
| `admin` | Tizim ma'muri, `/admin/` boshqaruv paneli |
| `bodomzor_rais` | Bodomzor MFY raisi |
| `bodomzor_hokim`, `bodomzor_yoshlar`, `bodomzor_xotin`, `bodomzor_profil`, `bodomzor_ijtimoiy`, `bodomzor_soliq` | Yettilikning qolgan a'zolari |
| `minor_rais` va boshqalar | Minor MFY yettiligi |
| `fuqaro` | «Temir daftar»dagi fuqaro (Bodomzor), `/kirish/` orqali |

Yettilik a'zolari va `admin` birinchi kirishda o'zlariga **ikkinchi parol** qo'yadi (majburiy), keyingi kirishlarda u so'raladi.

Ma'lumotlarni qaytadan yaratish: `python manage.py namuna --tozala`

Testlar: `python manage.py test`

## Muhim: kredit dasturlari

`namuna` buyrug'i yaratadigan kredit dasturlari **namunaviy** (nomida «namuna» yozilgan); foiz, summa va muddatlar o'ylab topilgan.
Haqiqiy dasturlar shartlarini `/admin/` → «Kredit dasturlari» bo'limida rasmiy manbalardan (bank, jamg'arma, qarorlar) kiriting va «Rasmiy manba» havolasini to'ldiring.

## Tuzilma

```
config/        sozlamalar, URL'lar
accounts/      foydalanuvchi modeli (fuqaro / yettilik a'zosi / ma'mur), ro'yxat, profil
core/          mahallalar, kabinet, xodim paneli, fuqarolar reyestri, daftar takliflari, statistika, KPI, namuna buyrug'i, testlar
core/yettilik.py  yettilik a'zolari, 37 masala, yo'naltirish qoidalari, qidiruv, KPI formulasi (yagona manba)
murojaat/      murojaatlar, tarixi, umumiy xizmatlar (services.py: yaratish, holatni o'zgartirish)
kredit/        kredit dasturlari, arizalar, to'lov hisobi
hujjat/        hujjatlar reyestri, fayl yuklash va xavfsiz yuklab olish
telegram_bot/  Telegram bot: xabarlar (bot.py), bildirishnomalar (notify.py), kunlik eslatma, ishga tushirish buyrug'i, testlar
templates/     HTML shablonlar
static/mahalla/ CSS, grafiklar (Chart.js 4.4.1, loyiha ichida) va kalkulyator
```

## Render.com'da demo (bepul)

Repozitoriyda tayyor fayllar bor: `render.yaml` (Blueprint), `render-build.sh`, `render-start.sh`, `.python-version` (3.11).

1. Kodni GitHub'ga yuklang.
2. [dashboard.render.com](https://dashboard.render.com) → **New → Blueprint** → GitHub repozitoriyni tanlang → **Apply**. Render `render.yaml` dagi sozlamalar bilan bepul veb-xizmat yaratadi (`DJANGO_SECRET_KEY` avtomatik hosil qilinadi).
3. Bir necha daqiqada sayt `https://mahalla-monitor-xxxx.onrender.com` manzilida ochiladi (manzil Render panelida ko'rinadi).

**Demo rejimi (`DEMO_REJIM=1`):**
- Demo baza **qurish bosqichida** (`render-build.sh` → `demo_tayyorla`) tayyorlanadi va obrazga kiradi. Server uyg'onganda (`render-start.sh` → `demo_tayyorla --tez`) baza qaytadan qurilmaydi: faqat vaqtlar qurilgandan beri o'tgan vaqtga suriladi (bir soniyadan kam), shuning uchun «3 soat oldin kelgan» murojaat bir haftadan keyin ham «3 soat oldin» bo'lib turadi. Ichida: 8 mahalla, 135 foydalanuvchi, 216 murojaat, 7 kredit dasturi va 16 ariza, 12 hujjat, KPI baholari, dublikat nomzodlari.
- Kirish sahifalarida demo hisoblar ro'yxati chiqadi (bosilsa login va parol o'zi yoziladi). Parol `Mahalla2026!`, xodim va `admin` uchun ikkinchi parol `Demo-2026`.
- Namunaviy hisoblarning paroli, ikkinchi paroli va xavfsizlik sozlamalarini o'zgartirib bo'lmaydi (aks holda keyingi ko'ruvchi kira olmay qoladi). Bu imkoniyatlarni sinash uchun yangi hisob bilan ro'yxatdan o'ting.
- Xato parol tufayli bloklash login+IP bo'yicha — begona odam demo hisobni boshqalar uchun bloklay olmaydi.
- Har sahifa tepasida «Demo» lentasi turadi.

**Bepul tarif cheklovlari:** protsessor ulushi juda kichik (oddiy kompyuterdan ~10 baravar sekin). 15 daqiqa so'rov bo'lmasa server uxlaydi va keyingi ochilishda Render uni qayta ishga tushiradi (~30–50 soniya; bu Render'ning o'z vaqti). Disk vaqtinchalik — uyg'onganda baza va yuklangan fayllar boshlang'ich demo holatiga qaytadi. Fon ishchisi (`ishchi`) bepul tarifda yo'q: muddat nazorati (2 soatda bir) va ustuvorlik ballari (soatda bir) yettilik paneli ochilganda bajariladi. Telegram o'chiq.

**Tezlik uchun qilingan sozlamalar:**
- demo baza qurish bosqichida tayyorlanadi (uyg'onish ~25 soniyaga qisqardi);
- demo rejimida parol xeshi yengillashtirilgan (PBKDF2 100 000 takror; standart 1 000 000 da kuchsiz protsessorda bitta parol ~3 soniya, xodim kirishi ~6 soniya edi). Haqiqiy tizimda (`DEMO_REJIM=0`) Django standarti;
- statik fayllar nomiga xesh qo'shiladi (`mahalla.c01ca394.css`) va brauzer ularni bir yil keshda saqlaydi — sahifa almashganda CSS/JS qayta yuklanmaydi; Render javoblarni o'zi siqadi (gzip/brotli);
- yettilik paneli, statistika, aholi va KPI sahifalarida o'nlab alohida SQL so'rovlar bir nechtaga birlashtirildi (panel 34 → 21, statistika 57 → 15, aholi 50 → 26, KPI 43 → 10 so'rov);
- gunicorn: 1 jarayon, 4 oqim (bepul tarifga mos).

**Uxlab qolmasligi uchun (ixtiyoriy):** bepul monitoring xizmati (masalan UptimeRobot) saytni har 10 daqiqada ochib tursa, server uxlamaydi va har doim tez ochiladi. Bepul tarifning oyiga 750 soati bitta saytning to'xtovsiz ishlashiga yetadi. Lekin bunda demo ma'lumotlar o'z-o'zidan tiklanmaydi — ko'ruvchilar kiritgan narsalar qayta joylashguncha (**Manual Deploy**) qoladi.

`demo_tayyorla` faqat `DEMO_REJIM=1` da ishlaydi — haqiqiy tizimda bu o'zgaruvchini yoqmang. Haqiqiy foydalanish uchun doimiy baza (PostgreSQL) va pullik tarif kerak.

## Serverga joylash (qisqacha)

1. `.env.example` asosida muhit o'zgaruvchilarini bering (`DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` — usiz ishga tushmaydi, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, PostgreSQL). `DEBUG=0` da HTTPS yo'naltirish va HSTS avtomatik yoqiladi.
2. `pip install psycopg[binary] gunicorn whitenoise`
3. `python manage.py migrate && python manage.py collectstatic`
4. `gunicorn config.wsgi` va Nginx orqali HTTPS bilan ishga tushiring. Murojaat rasmlari va hujjatlar faqat huquq tekshirilgandan keyin beriladi — Nginx'da to'g'ridan-to'g'ri kirishni yoping va `.env` ga `MEDIA_X_ACCEL=/himoyalangan/` yozing:
   ```nginx
   location /media/murojaat/  { deny all; }
   location /media/hujjatlar/ { deny all; }
   location /himoyalangan/    { internal; alias /srv/mahalla/media/; }
   client_max_body_size 12m;
   ```
5. **Ishchi** jarayonini doimiy xizmat sifatida ishga tushiring: `python manage.py ishchi` (Linux — systemd, Windows — NSSM). Usiz bildirishnomalar navbatda kutadi va admin bosh sahifasida ogohlantirish chiqadi.
6. Zaxira: `python manage.py zaxira --kalit-yarat` → kalitni `.env` ga (`ZAXIRA_KALIT=...`) va qog'ozda seyfga; `ZAXIRA_NUSXA_PAPKA` — ikkinchi disk yoki tarmoq papkasi.

## Xavfsizlik va ishonchlilik

Tahlil va har bir yechimning asoslanishi: `docs/muammolar-tahlili.md`, `docs/yechimlar-tahlili.md`.

**Kirish**
- Parolni terib ko'rishga qarshi — `django-axes`: 5 ta xato urinishdan keyin 15 daqiqa blok. Fuqaro login bo'yicha, xodim login + IP bo'yicha bloklanadi (begona odam raisni ataylab kiritmay qo'ya olmaydi). Blokni qo'lda ochish: `python manage.py axes_reset_username <login>`.
- Xodim sessiyasi 8 soat va 30 daqiqa harakatsizlikdan keyin tugaydi; fuqaroniki — 14 kun.
- Profilda «Oxirgi kirishlar» (vaqt, IP, brauzer). Admin → «Kirish urinishlari», «Kirishlar tarixi».
- Ro'yxatdan o'tish: bir IP'dan soatiga 5 ta hisob, yashirin «tuzoq» maydon (botlarga qarshi), band telefon raqami rad etiladi.

**Shaxsiy ma'lumotlar**
- **Ko'rish jurnali:** xodim fuqaro profilini, murojaatini, hujjatini, kredit arizasini ochsa yoki CSV eksport qilsa (admin'da ham) yozib boriladi; o'zgartirib, o'chirib bo'lmaydi. Fuqaro profilida «Ma'lumotlaringizni kim ko'rdi» (lavozim, vaqt). Bir xodim soatiga 50+ fuqaro ma'lumotini ochsa — ma'murga Telegram ogohlantirishi.
- **Profil bloklari lavozim bo'yicha** (`core/yettilik.py`, `PROFIL_RUXSAT`): masalan, soliq inspektori daftarlarni, profilaktika inspektori kredit arizalarini ko'rmaydi. Jadvalni rais va hokimlik bilan kelishib o'zgartiring.
- **Rasmlar:** saqlashda EXIF (GPS, telefon modeli) o'chiriladi, 2000 px gacha kichraytiriladi, faqat JPEG/PNG/WebP, 8 MB gacha; rasm faqat murojaatni ko'rish huquqi borlarga ochiladi.
- **O'chirish o'rniga anonimlashtirish:** fuqaro o'zi (Profil → «Rozilikni qaytarib olish») yoki ma'mur (admin amali) — shaxsiy ma'lumotlar o'chadi, murojaatlar statistika uchun anonim saqlanadi. Murojaati bor foydalanuvchini o'chirib bo'lmaydi (PROTECT).
- **CSV eksport** Excel formula in'ektsiyasidan himoyalangan.

**Ishonchlilik**
- **Ishchi** (`python manage.py ishchi`) — bitta doimiy jarayon: Telegram bot + bildirishnomalar navbati + rejali vazifalar. Bir vaqtda faqat bittasi ishlaydi.
- **Bildirishnomalar navbati** (admin → «Xabarlar navbati»): xabar avval bazaga yoziladi, keyin Telegram cheklovlariga rioya qilib yuboriladi (soniyasiga 25, bir chatga 1); 429 da `retry_after` kutiladi, xatoda 1/5/30/120 daqiqadan keyin qayta urinadi; bot bloklangan bo'lsa bildirishnoma o'chadi. Server qayta ishga tushsa ham xabar yo'qolmaydi.
- **Rejali vazifalar** (admin → «Rejali vazifalar»): muddat nazorati (15 daqiqa), ustuvorlik (1 soat), kunlik eslatma (9:00), tozalash (2:00), zaxira (3:00), dublikatlarni qayta hisoblash (4:00). Ishchi ishlatilmasa — cron yoki Windows Task Scheduler bilan har 15 daqiqada `python manage.py rejali`. Ishchi ham, cron ham bo'lmasa, muddat nazorati sahifalar ochilganda (2 soatda bir marta) bajariladi.
- **Muddat nazorati** bir vaqtda ikki marta ishga tushsa ham yozuv va xabar takrorlanmaydi (shartli yangilash).
- **Ish kalendari** (admin → «Ish kalendari»): bayramlar, ko'chirilgan dam olish kunlari va ish kuni qilingan shanbalar. `python manage.py kalendar_yukla YIL` doimiy bayramlarni qo'shadi (2026 qarori tayyor); hayit va yangi yil ko'chirishlarini qarordan kiriting. Dekabrda keyingi yil kiritilmagan bo'lsa admin'da ogohlantirish. 15 kunlik qonuniy muddatning oxirgi kuni dam olishga to'g'ri kelsa surilishi — `MUDDAT_SURILSIN` (sukut: yo'q; yurist hal qiladi).
- **Zaxira nusxa:** `python manage.py zaxira` (baza + media → `.tar.gz`, `ZAXIRA_KALIT` bo'lsa shifrlangan), aylanma saqlash 7 kun / 4 hafta / 12 oy; `--tekshir` nusxani ochib butunligini tekshiradi; `--ochish FAYL PAPKA` — qo'lda tiklash uchun. SQLite ishlab turgan holda ham to'g'ri nusxalanadi (online backup API).
- **Xatolar jurnali:** `logs/mahalla.log`, `logs/xatolar.log` (10 MB × 10); jiddiy xatolar haqida ma'murlarga Telegram xabari (takrorlari 10 daqiqada bittaga cheklanadi).
- `DEBUG` sukut bo'yicha **o'chiq**: o'z kompyuteringizda `.env` ga `DJANGO_DEBUG=1` yozing.

## Shaxsiy ma'lumotlar

Tizim ijtimoiy holat kabi nozik ma'lumotlarni saqlaydi. Real foydalanishda «Shaxsga doir ma'lumotlar to'g'risida»gi Qonun talablariga rioya qiling: ma'lumotlar bazasini O'zbekiston hududidagi serverda saqlang, HTTPS'ni yoqing, xodimlar kirishini cheklang va zaxira nusxalarini shifrlang.
