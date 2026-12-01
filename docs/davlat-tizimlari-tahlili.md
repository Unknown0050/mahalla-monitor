# Amaldagi davlat axborot tizimlari tahlili va «Mahalla Monitor» bilan solishtirish

*Holat: 2026-yil 16-noyabr. Manbalar oxirida.*

## 1. Amaldagi tizimlar

| Tizim | Kim yuritadi / asos | Nima qiladi | Bizning loyiha uchun ahamiyati |
|---|---|---|---|
| **Prezident Virtual qabulxonasi va Xalq qabulxonalari** | PF-51 (01.04.2026); 2026-yil martidan mahalla kabineti | 2026-yil 1-maydan nazorat muddatlari: muddatida hal bo'lmagan murojaat avtomatik yuqori organga o'tadi. Murojaatlar «shoshilinch», «odatiy», «maslahat talab qiladi» turlariga ajratiladi. Qayta nazoratga olingan murojaat 3 ish kunida qayta ko'riladi. Jamoaviy murojaat jamoatchilik vakillari va «mahalla yettiligi» roziligi bilangina nazoratdan yechiladi. Har mahallaga kabinet ochiladi: rais va yoshlar yetakchisi murojaat sabablarini o'rganib, hokimga kunlik ma'lumot beradi | Avtomatik eskalatsiya, jamoaviy murojaatni yopishga rozilik, kunlik hisobot bizda yo'q |
| **«Raqamli mahalla», «Mahalla AI», «Aqlli mahalla»** | Mahallalar uyushmasi; Prezidentga 2026-yil iyunda taqdim etildi | 35 ta vazirlik tizimini integratsiya qilish rejalashtirilgan; xonadonlar ijtimoiy holati, ehtiyojmand oilalar, ishsizlar, murojaatlar ijrosi nazorati. Mahalla AI: 8 992 mahalla, 7 786 rais ro'yxatdan o'tgan, 12 rol, interaktiv xarita (yettilik a'zolari bilan) | Davlat xuddi shu yo'nalishda tizim qurmoqda — loyihamiz mahalla darajasidagi namuna/model sifatida asoslanadi; integratsiya uchun ma'lumot almashish (API) kerak |
| **Xalq nazorati** (xalqnazorati.uz, mobil ilova) | Davlat platformasi | Qurilish, kommunal, suv, kanalizatsiya, issiqlik, elektr, transport, yo'l muammolari. Shaxsni tasdiqlash + telefon bilan ro'yxatdan o'tish, manzil va geolokatsiya. Ko'rib chiqish muddati 10 kalendar kungacha. «Mening yo'lim» bo'limi | Infratuzilma muammolari uchun parallel kanal. Mahalla hal qila olmaydigan muammoni shu yerga yo'naltirish va raqamini kuzatish foydali |
| **«Real holat» bot va ijtimoiy infratuzilma geoportali** | Delivery Unit, Iqtisodiyot va moliya vazirligi (2025) | Aholidan mahalla/ko'cha bo'yicha ichimlik suvi, kanalizatsiya, yo'l qoplamasi holati so'raldi; 23 mingdan ortiq ijtimoiy obyekt xaritada | Rasmiy foizlar aholi soniga, haqiqiy ehtiyoj esa xonadonga qarab o'lchanishi kerak (Yangiyo'l: rasmiy 16%, so'rovnoma 24% suvsiz). Ko'chalar bo'yicha infratuzilma pasporti g'oyasi |
| **Ijtimoiy reyestr** | 2026-yil 1-fevraldan; my.gov.uz orqali ma'lumotnoma | Davlat yordamiga muhtoj oilalar ro'yxati; ma'lumotnoma avtomatik va bepul | «Kam ta'minlangan oila» maqomini mahalla emas, davlat tizimi belgilaydi. 2026-yil iyulida asossiz rad etishlar tanqid qilindi |
| **Temir daftar** | VMQ 313 (2024) | Ijtimoiy xodim oilani baholaydi, yettilik 5 kunda (shoshilinch holatda 1 kunda) ko'rib chiqadi; ariza «Inson» markazi orqali | Bizdagi daftar oqimida muddat va ijtimoiy xodim bahosi yo'q |
| **Ayollar daftari** | Nizom 145 (2022) | 30 yoshdan katta ayollar; 9 ish kunigacha; 30 yoshgacha — Yoshlar daftariga | Yosh bo'yicha tekshiruv yo'q |
| **OneID** | VMQ 679 (30.10.2020) | Yagona identifikatsiya; davlat tashkilotlari uchun bepul, boshqalar uchun shartnoma asosida | Istiqbolda fuqaro kirishi uchun |

**Qonunchilik:**
- «Jismoniy va yuridik shaxslarning murojaatlari to'g'risida»gi Qonun: ariza va shikoyat 15 kunda; qo'shimcha o'rganish kerak bo'lsa 1 oygacha; istisno holda yana 1 oygacha uzaytirish, murojaatchiga xabar beriladi; taklif 1 oygacha.
- Avtomobil yo'llari to'g'risidagi qonun (O'RQ-1162, 10-modda): umumiy foydalanishdagi yo'llar — Avtomobil yo'llari qo'mitasi, ichki ko'chalar — hokimlik.
- Shaxsga doir ma'lumotlar: sub'ekt roziligi; 2026-yilgi o'zgarishlar bo'yicha biometrik, genetik va telekom abonentlari ma'lumotlari O'zbekistonda saqlanadi, boshqalari shartlar bilan chet elda saqlanishi mumkin.

## 2. Loyihaning ustun tomonlari (diplom yangiligi)

- Dublikat murojaatlarni avtomatik aniqlash va birlashtirish, ustuvorlik bali (0–100) — ochiq manbalarda davlat tizimlarida bunday mexanizm tasvirlanmagan.
- Masala bo'yicha yettilik a'zosiga avtomatik yo'naltirish jadvali.
- Maxfiy murojaatlar (oilaviy, zo'ravonlik) uchun cheklangan ko'rish huquqi.
- Telegram bot: sayt va boshqalar ma'lumotiga kirish imkonisiz murojaat yuborish.
- Yettilik KPI (tizim ko'rsatkichlari + rais bahosi).

## 3. Bo'shliqlar va takliflar

**A. Qonun va farmon talablariga moslash**
1. Fuqaro tasdig'i: «Muammo hal bo'ldimi?» — «Yo'q» bo'lsa qayta ochiladi va 3 ish kunida qayta ko'riladi. Jamoaviy (birlashtirilgan) murojaat mualliflar roziligi bilan yopiladi.
2. Qonuniy muddatlar: murojaat turi (ariza / shikoyat / taklif), 15 kun yoki 1 oy, sababi ko'rsatilgan uzaytirish (yana 1 oygacha, fuqaroga xabar). Muddat o'tsa — avtomatik eskalatsiya (rais → hokimlik belgisi), ogohlantirish.
3. Daftarlar: Temir daftar uchun 5 kun / shoshilinch 1 kun muddat va ijtimoiy xodim bahosi; Ayollar daftariga 30 yoshdan katta ayollar, yoshroqlar — Yoshlar daftari; «Kam ta'minlangan» o'rniga «Ijtimoiy reyestr» — mahalla qaror qilmaydi, faqat my.gov.uz ma'lumotnomasi bilan qayd etadi.
4. Ro'yxatdan o'tishda shaxsga doir ma'lumotlarni qayta ishlashga rozilik.

**B. Monitoringni kuchaytirish**
5. Murojaatlar xaritasi va issiqlik xaritasi (joylashuvlar allaqachon saqlanmoqda).
6. Ko'chalar bo'yicha infratuzilma pasporti: suv, kanalizatsiya, gaz, elektr, yoritish, yo'l qoplamasi — xonadon soni bilan; qamrov foizi xonadon bo'yicha.
7. Tashqi tashkilotga yo'naltirish: Xalq nazorati, Avtomobil yo'llari qo'mitasi, suv/gaz/elektr korxonalari; tashqi raqam va sana, muammo turiga qarab qayerga yuborish bo'yicha yo'riqnoma.
8. Hokim uchun kunlik hisobot (yangi, hal qilingan, muddati o'tgan, eng ko'p muammolar, sabablar) — CSV/PDF.

**C. Istiqbol (diplomda yozish uchun)**
9. «Raqamli mahalla» bilan integratsiya: shaxsiy ma'lumotsiz agregat statistika API.
10. OneID orqali kirish (shartnoma asosida).
11. Serverni O'zbekistonda joylashtirish.

## Manbalar

- PF-51, 01.04.2026 — https://lex.uz/docs/-8113448
- Virtual qabulxonada mahalla kabineti — https://uz.kursiv.media/uz/2026-03-13/prezident-virtual-qabulxonasida-har-bir-mahalla-uchun-alohida-kabinet-ochiladi/
- «Raqamli mahalla» platformasi — https://uz.kursiv.media/uz/2026-06-22/raqamli-mahalla-platformasi/
- «Raqamli mahalla», «Aqlli mahalla», «Mahalla AI» taqdimoti — https://uza.uz/ar/posts/raqamli-mahalla-aqlli-mahalla-va-mahalla-ai-platformalarining-taqdimoti_899192
- Xalq nazorati orqali xabar yuborish — https://advice.uz/oz/news/2072
- Yo'llardagi chuqurlar bo'yicha shikoyat — https://kun.uz/news/2026/10/26/ozbekistonda-yollardagi-cuqurlar-yuzasidan-qayerga-sikoyat-qilis-mumkin
- «Real holat» bot — https://kun.uz/en/news/2025/03/06/govt-launches-telegram-bot-to-report-public-utilities-infrastructure-conditions
- Geoportal — https://anhor.uz/news/geoportal-uzbekistan/
- Ichimlik suvi statistikasi ishonchliligi — https://kun.uz/news/2025/04/15/ichimlik-suvi-va-kanalizatsiya-raqamlar-yaxshilanyapti-lekin-ular-qanchalik-haqqoniy
- Temir daftar va Ayollar daftari — https://kun.uz/news/2026/10/05/qanday-qilib-temir-daftar-va-ayollar-daftaridan-yordam-olish-mumkin
- Ijtimoiy reyestr ma'lumotnomasi — https://kun.uz/news/2026/10/21/kam-taminlangan-oila-malumotnomasi-mygovuz-orqali-qanday-olinadi
- Ijtimoiy yordamlar (2026-yil iyul) — https://kun.uz/news/2026/07/17/mahallalarda-ijtimoiy-yordamlar-kolami-kengaytiriladi-0bdfb0
- Murojaatlarni ko'rib chiqish muddatlari — https://gov.uz/oz/advice/549/document/1569
- OneID — https://egov.uz/en/projects/one-id
- Shaxsga doir ma'lumotlar, 2026 o'zgarishlar — https://www.spot.uz/oz/2026/03/27/personal-information/
