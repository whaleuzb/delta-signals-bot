# Trade Controller — loyiha konteksti

Telegram guruhdagi trading signallarni avtomatik kuzatib, foiz va R statistikasini
yurituvchi bot. Delta Community uchun.

**Stack:** Python 3.11+ · python-telegram-bot 21 · asyncpg + Railway PostgreSQL ·
MEXC Spot public API (kripto) · Twelve Data (forex, ixtiyoriy) · matplotlib

> Avval Binance USDⓈ-M Futures ishlatilgan, lekin Railway serveri joylashgan
> hududni Binance 451 (huquqiy sabab) bilan bloklagani uchun MEXC Spot'ga
> o'tildi (2026-08). MEXC'da kichik altcoinlar ham ko'proq bor.

> **Rasmiy kanal (egasi buyrug'i, 2026-12-09):** @tradecontroller — «Trade Controller | Announcements»
> (https://t.me/tradecontroller). HAR BIR yangilanish e'loni (`announce/…` orqali foydalanuvchilarga
> ketadigan har qanday post) egasi alohida aytmasa ham shu kanalga ham yuboriladi — faqat INGLIZ tilida:
> `announce/<nom>-en.txt` (+ `<nom>-en/` albomi yoki `<nom>-en.png`), rasmlardagi yozuvlar ham inglizcha.
> Kod: `ANNOUNCE_CH_CHAT` va `announce_channel_job` (bot.py). Yangi e'lon tayyorlanganda `-en` nusxasini
> ham albatta yarating va egaga ko'rinishda ikkalasini ko'rsating.

> **Boshqa platformalar nomi (egasi qoidasi, 2026-12-10):** sayt, ilova, bot xabarlari, e'lonlar va reklamalarda
> boshqa platformalar nomi (TradingView, Bookmap, ATAS, CoinGlass va h.k.) ishlatilmaydi — taqqoslash ham («…dan
> qolishmaydi», «…ga o'xshash») yo'q; faqat o'zimizga tegishli matn. Birjalar (Binance, Bybit…) — integratsiya sifatida
> mumkin. `tests/brand_check.py` (run.sh ichida) tekshiradi.

> **Reliz tartibi (egasi qarori, 2026-12-10, 636):** kam va tekshirilgan relizlar. O'zgarishlar avval `staging`
> branch'iga push qilinadi → Railway «staging» muhiti (faqat web + cex relay, bot YO'Q, alohida bo'sh Postgres,
> `STAGING=1`) avtomatik yangilanadi → logda `SELFCHECK …` qatorlari va oxirida `SELFCHECK YAKUN: ok` ko'rilsin
> (har birja/bozor uchun BTC/ETH narx + shamlar + farq <1.5%, Binance perpetual ro'yxati, CC.P), kerak bo'lsa
> staging domenida ilova qo'lda ochib ko'riladi → faqat shundan keyin `main`ga birlashtiriladi (prod deploy).
> Bir nechta tuzatish bitta relizga yig'iladi; 09:00 Toshkent (04:00 UTC) atrofida prod'ga chiqarilmaydi.
> Staging'da bot servisi yaratilmaydi (Telegram polling to'qnashuvi) va xabar/to'lov fon ishlari o'chiq.
> **Har relizdan oldin MAJBURIY:** `bash tests/run.sh` → oxirida «HAMMASI O'TDI» bo'lishi shart (Python/JS sintaksis,
> Binance oqimi va bildirishnomalar — soxta Binance bilan, ilova brauzer smoke testlari — mobil va kompyuter). Yangi tuzatish
> qilinganda unga mos test `tests/` ga qo'shiladi (xato qaytib kelmasin).
> **668 (egasi: «1 2 3 4 5 bosqichma-bosqich», 2026-12-14 hodisasidan keyin):** `.githooks/pre-push` — main'ga push faqat:
> toza ishchi papka, push qilinayotgan commit = checkout qilingan HEAD, `tests/run.sh` «HAMMASI O'TDI», 03:30–04:30 UTC emas,
> oxirgi relizdan ≥3 soat (shoshilinch tuzatish: `RELEASE_HOTFIX=1`). Har yangi klonda: `git config core.hooksPath .githooks`.
> Relizdan keyin 10 daqiqa kuzatiladi: deploy SUCCESS, `SELFCHECK YAKUN: ok`, `-1003`/418/«banned», «cex servisiga ulanib bo'lmadi» yo'q.
> Binance limitiga oid o'zgarish — butun IP yukini (hisob so'rovlari ham) o'lchab, taxmin bilan emas. Bir relizda bitta mavzu.
> **Kod yozish tartibi (673, egasi: Ponytail qoidalari — plagin o'rnatilmadi, qoidalar moslab olindi):** eng kichik TO'LIQ yechim.
> Yozishdan oldin: o'zgarish tegadigan hamma joyni (chaqiruvchilar, testlar, klient/server ikkala tomoni, relay) toping va nima buzilishi
> mumkinligini (foydalanuvchi ma'lumoti, savdo, Binance limiti) aniqlang. Keyin birinchi ishlaydigan variant: (1) umuman kerakmi —
> so'ralmagan imkoniyat/sozlama yo'q; (2) kodda allaqachon bormi (yordamchi, naqsh) — o'shani ishlating; (3) standart kutubxona/platforma;
> (4) o'rnatilgan kutubxona — bir necha qator uchun yangi bog'liqlik qo'shilmaydi; (5) bir qatorda aniq bo'lsa — bir qator; (6) aks holda eng kam kod.
> Xato tuzatish: avval funksiyaning barcha chaqiruvchilarini grep qiling, ildiz sababni umumiy joyda bir marta tuzating. Ko'chirilgan kod
> xato ishlovi va tekshiruvlarini saqlaydi. Teng variantlardan chekka holatlarda to'g'risini tanlang. Izoh — faqat kod ko'rsatmaydigan «nega».
> Ma'lum cheklovli qisqa yo'l: `# shortcut: <cheklov>, <qachon yangilash>`. Hech qachon qisqartirilmaydi: ishonch chegarasidagi tekshiruv,
> ma'lumot yo'qolishining oldini oluvchi xato ishlovi, xavfsizlik, egasi so'ragan narsa. Har tarmoq/tsikl/parser/pul/xavfsizlik mantig'iga
> bitta kichik test (`tests/`). Javob oxirida bir-ikki qator: nima tekshirilmadi/o'tkazib yuborildi va qanday xavf bor.
> **Barqarorlik davri (2026-12-14 dan ~2 hafta):** yangi funksiya yo'q — faqat xatolar va monitoring hisobotidagi har bir xato turini nolga tushirish.

---

## Brend va rasmiy sahifalar

- Sayt: `https://tradecontroller.app` (ilova fayllari `/dl/apk|exe|dmg`, `/privacy`, `/terms`).
- Instagram: `https://instagram.com/trade_controller` (@trade_controller, biznes hisob). Ism qatori:
  «Terminal | Orderflow | Heatmaps». Bio (ingliz): «All-in-one trading control 📈 / Signals · Order flow ·
  Exchanges / Web app 24/7 — start free 👇», havola — tradecontroller.app.
- Logo: belgi — 5 ta sham (eni 70, bo'yi 194; x 295/386/477/568/659, y 443/385/443/385/443) va gorizontal
  chiziq (x 235–788, y 519) 1024 setkada (`desktop/icon.png`); yozuv «TRADE CONTROL» (asl shrift fayli yo'q,
  4K nusxalarda Inter Bold). Ilova belgisi — qora yumaloq kvadrat (96–928, rx 176). Profil rasmi uchun
  belgi doira diametrining ~58% bo'lsin (aks holda qirqiladi).

## Arxitektura

Bitta process (`python bot.py`) — Telegram polling va kuzatuv sikli bir joyda,
PTB `job_queue` orqali. Trafik oshsa `tracker.run_once()` ni alohida service'ga
ajratish mumkin, lekin hozirgi hajmda kerak emas.

| Fayl | Vazifa |
|---|---|
| `config.py` | barcha env o'zgaruvchilar va savdo qoidalari |
| `db.py` | schema, pool, so'rovlar, statistika SQL |
| `exchange.py` | MEXC klines/exchangeInfo, symbol normalizatsiya (kripto) |
| `forex.py` | Twelve Data klines/forex_pairs, symbol normalizatsiya (forex, ixtiyoriy) |
| `parsing.py` | caption matnidan darajalarni o'qish + validatsiya |
| `vision.py` | caption bo'lmasa grafik rasmidan o'qish (Claude tool use) |
| `tracker.py` | **asosiy dvigatel** — shamlarni qayta o'ynatib TP/SL aniqlaydi |
| `stats.py` | hisobotlar, equity curve + drawdown, `/symbols` uchun ochiq pozitsiyalarning joriy (live) foizi |
| `bot.py` | handlerlar, asosiy menyu, signal kiritish sehrgari (wizard), tasdiqlash oqimi, guruhga e'lonlar |
| `test_tracker.py` | sintetik shamlarda dvigatel testi (baza/internet kerak emas) |
| `lazymp.py` | matplotlib'ni birinchi grafikda yuklaydi (`plt`, `ticker`, `patches`, `lines` proksilari; Agg + `text.parse_math=False`) — bot ishga tushganda ~35 MB xotira tejaladi. Grafik kodida `import matplotlib.pyplot` o'rniga `from lazymp import plt` |

Signal hayot sikli:
`PENDING → ACTIVE → TP | SL | BREAKEVEN` (yoki `EXPIRED` / `CANCELLED`)

---

## BUZILMASIN — qiyin yo'l bilan topilgan qarorlar

- **Birjalar tengligi (foydalanuvchi talabi, doimiy):** Binance'ga qo'shilgan HAR bir imkoniyat (savdo, order book, grafikda boshqaruv, tarix, statistika va h.k.) avtomatik ravishda MEXC, Bitget, BingX, Bitunix, Bybit (va keyin qo'shiladigan har bir birja)ga ham qo'shiladi — alohida so'ralmasa ham, kelajakda ham. Birja API ruxsat bermasa (masalan, ochiq API yo'q) — buni foydalanuvchiga aniq aytish va ilovada izoh bilan ko'rsatish.
- **Yangi birja = logosi bilan (foydalanuvchi talabi, doimiy):** har qanday yangi birja qo'shilganda uning RASMIY logosi ham shu ishning o'zida qo'shiladi (`CXL.<ex>`), alohida so'ratmasdan. Manba: `npm pack @web3icons/core` (`dist/svgs/exchanges/branded/<ex>.svg.js`), `simple-icons`, yoki boshqa npm paketlari (sandbox birja saytlarini yopadi, npm ochiq). Hech qayerda topilmasa — vaqtincha harf belgisi va DARHOL foydalanuvchidan rasmini so'rash. Rasm tekshiruvi: Playwright skrinshot (38 va 24 px).

Bular allaqachon sinovdan o'tgan. O'zgartirishdan oldin `test_tracker.py` ni ishlating.

1. **1 daqiqalik klines, `ticker/price` emas.**
   Bot 45 soniya uxlaydi; shu vaqtda narx TP'ga tegib qaytishi mumkin. Klines'dagi
   `high`/`low` shuning uchun kerak. `last_price()` faqat `/open` ko'rsatkichi uchun.

2. **`last_checked_ms` dan davom etish.**
   Bot uzilib qolsa, qayta ishga tushganda o'tgan shamlar ketma-ket qayta o'ynatiladi.
   Natija bir xil chiqishi kerak — `test_tracker.py` dagi "Uzilgan sikl" testi shuni tekshiradi.

3. **asyncpg `NUMERIC` ustunga `float` qabul qilmaydi.**
   `db._d()` orqali `Decimal` ga o'girish shart. Bu birinchi signaldayoq crash beradigan bug edi.

4. **Bitta shamda TP ham SL ham teksa — SL hisoblanadi.**
   1 daqiqa ichida tartibni bilib bo'lmaydi. Signal `ambiguous=true` bo'ladi va admin
   ogohlantiriladi. Statistika optimistik bo'lib qolmasligi uchun ataylab konservativ.

5. **`run_polling(drop_pending_updates=False)`.**
   `True` qilinsa restart paytida kelgan xabarlar jimgina yo'qoladi.

6. **`parsing.py` dagi ikkita raqam regexi.**
   `NUM` — bo'sh joyli minglikni tushunadi (`65 000`), bitta qiymat kutilgan joyda.
   `NUMS` — bo'sh joyni ajratgich deb biladi (`172 168` = ikkita raqam), ketma-ket
   qiymatlar uchun. Ikkalasini bittaga birlashtirmang — `"tp 172 168"` yopishib qoladi.
   Shuningdek `tp\d` — indeks faqat `tp` ga yopishgan bo'lsa (`TP1`), aks holda
   `"tp 172"` da `1` narxdan yeb ketiladi.

7. **Vision natijasi hech qachon to'g'ridan-to'g'ri bazaga tushmaydi.**
   Har doim admin tasdiqlash tugmasidan o'tadi. Bu oqimni avtomatlashtirmang —
   bitta noto'g'ri o'qilgan raqam butun statistikani buzadi.

8. **Spot rejimi.** PnL leveragesiz. TP'lar `TP_ALLOCATION` bo'yicha bo'lib sotiladi
   (50/30/20), foiz shu ulushlarga tortiladi. `r_multiple` `sl_initial` dan hisoblanadi,
   BE ga ko'chgan `sl` dan emas.

9. **Signal kiritishning IKKI yo'li bor, ikkalasi ham ishlaydi.**
   - Tezkor: bitta xabar (caption/matn, `on_photo`/`on_text_signal`) — tajribali admin uchun.
   - Sehrgar (wizard): `➕ Yangi signal` tugmasi yoki `/new` — `ConversationHandler`
     orqali bosqichma-bosqich (grafik → juftlik → yo'nalish → entry → TP → SL).
   Ikkalasi ham oxirida bitta umumiy `show_preview()` ga tushadi — tasdiqlash/tahrirlash/
   bekor tugmalari bir xil. Wizard faqat shaxsiy chatda ishlaydi (guruhda emas).

10. **Guruh — forum (topics) rejimida.** `CHANNEL_ID` supergroup uchun `-100` prefiksi
    bilan bo'lishi SHART (masalan `-1001804915914`, oddiy `-1804915914` emas — aks holda
    Telegram "Chat not found" beradi). Aniq mavzuga yozish uchun `CHANNEL_TOPIC_ID`
    (`message_thread_id`) kerak — bo'sh bo'lsa umumiy (General) mavzuga tushadi.
    To'g'ri qiymatlarni topish uchun `on_group_message` debug logi ishlatiladi (guruhga
    xabar yozilganda `chat_id`/`thread_id`ni logga chiqaradi).

11. **Kirish nazorati — alohida obunachilar bazasi YO'Q, guruh a'zoligi tekshiriladi.**
    whale-payment-bot muddati tugagan obunachilarni "Whales Uzb" guruhidan (aynan shu
    workspace'ning `group_chat_id`'si) har 6 soatda avtomatik chiqarib turadi — shuning
    uchun "hozir guruh a'zosimi" tekshiruvi "hozir obunachimi" degani bilan bir xil.
    `can_view()` (`bot.py`) `get_chat_member(group_chat_id, uid)` chaqiradi, ikkala botni
    DB darajasida bog'lash SHART EMAS. Bu faqat `type='group'` workspace'larga tegishli —
    shaxsiy workspace'da faqat egasi ko'radi. Statistikaga oid barcha buyruq/tugmalar
    shu bilan himoyalangan; super-adminlar (`is_admin`, `config.ADMIN_IDS`) har doim o'tadi.

12. **Multi-tenant: `workspaces` jadvali, `CHANNEL_ID` env o'zgaruvchisi endi YO'Q.**
    Bitta bot ko'p mustaqil "joy"ga xizmat qiladi — har bir `signals` yozuvi bitta
    `workspace_id`ga tegishli, workspace'lar bir-birining ma'lumotini ko'rmaydi.
    - `type='group'` — yopiq Telegram guruhi, guruh admini `/setup` yozib ochadi
      (`cmd_setup`, faqat guruh ichida, faqat creator/administrator, bitta admin —
      bitta guruh: `UNIQUE(owner_id,type)`). `group_chat_id`/`group_topic_id` shu
      workspace ichida saqlanadi (avval global `CHANNEL_ID`/`CHANNEL_TOPIC_ID` edi).
    - `type='personal'` — istalgan odam uchun avtomatik ochiladigan shaxsiy jurnal
      (`get_or_create_personal_workspace`), hech qayerga post qilinmaydi, faqat egasi
      ko'radi.
    - Ruxsat ikki bosqich: `can_manage()` (signal kirita/yopa oladi — workspace admini
      yoki super-admin) va `can_view()` (statistikani ko'ra oladi — yuqoridagi #11).
    - Shaxsiy chatda qaysi workspace ishlatilishini `resolve_workspace()` aniqlaydi:
      `ctx.user_data["workspace_id"]` keshi → agar bitta variant bo'lsa avtomatik →
      ikkalasi ham bo'lsa (o'z guruhi + shaxsiy) `send_workspace_switcher()` tugmalarini
      ko'rsatadi (`switch` / `ws:<id>` callback'lar). Guruh ichida — doim o'sha
      guruhning workspace'i, tanlov yo'q.
    - **Birinchi murojaat (ikkalasi ham yo'q)** — hech narsa avtomatik yaratilmaydi.
      `send_onboarding()` ikkita tugma ko'rsatadi: "Shaxsiy jurnal" (darhol yaratadi)
      yoki "Menda guruh bor" (`on_onboard`, `onboard:` callback — botni guruhga
      qo'shish va `/setup` yozish yo'riqnomasini beradi). Avval har doim shaxsiy
      workspace sukut bo'yicha avtomatik ochilar edi — foydalanuvchi tanlamasdan;
      bu endi noto'g'ri, chunki guruh egalari ham shu yo'l bilan kelishi kerak.
    - Signal kiritish (tezkor va sehrgar) endi FAQAT shaxsiy chatda ishlaydi (guruh
      ichida emas) — chunki bitta guruh xabaridan qaysi workspace'ga tegishli ekanini
      bilib bo'lmaydi (agar bitta admin bir nechta guruhni boshqarsa). Guruhga post
      `ws["group_chat_id"]` orqali `on_button`/`poll_job` ichida amalga oshadi.
    - `tracker.run_once()` barcha workspace'lardagi ochiq signallarni bitta so'rovda
      oladi (`db.live_signals(None)`), har hodisaga o'z `workspace_id`sini qo'shib
      qaytaradi — `poll_job` shu bo'yicha guruhni topib xabar yuboradi (yoki shaxsiy
      bo'lsa hech narsa yubormaydi).
    - Eski production ma'lumotlar `migrate_multitenant.py` bir martalik skripti bilan
      "Whales Uzb" workspace'iga bog'landi (startCommand vaqtincha
      `python migrate_multitenant.py; python bot.py` qilingan holda ishga tushirildi).

13. **Real (kapitalga bog'liq) PnL — `workspaces.deposit` + `signals.alloc_amount`.**
    Hozirgacha barcha foiz "signal narxi qancha harakatlandi" degani edi (masalan
    "TP1'da +4%") — bu HAQIQIY portfel natijasi emas, chunki har bir savdoga qancha
    pul qo'yilgani hisobga olinmagan. Endi ixtiyoriy qo'shimcha qatlam bor:
    - `workspaces.deposit` — workspace egasining umumiy kapitali (`/depozit 1000`
      yoki "💰 Depozit" tugmasi bilan belgilanadi). `can_manage()` bo'lganlargagina
      ko'rinadi/o'zgartiriladi (guruhda — faqat admin, guruh a'zolari admin qancha
      pul bilan savdo qilayotganini bilmasligi kerak; shaxsiy workspace'da — faqat
      egasi, u yerda bu muammo emas).
    - `signals.alloc_amount` + `signals.deposit_snapshot` — har bir signal
      tasdiqlangach (`on_button`), agar workspace'da depozit belgilangan bo'lsa,
      bot ixtiyoriy ravishda "necha pul ishlatasiz?" deb so'raydi (`AWAITING_ALLOC`,
      `⏭ O'tkazib yuborish` tugmasi bilan bekor qilsa bo'ladi). `deposit_snapshot`
      — o'sha ONDAGI depozit qiymati, keyinchalik depozit o'zgarsa ham bu signalning
      real hisobi o'zgarmasin uchun saqlanadi (`sl_initial` R-hisobda saqlanganidek).
    - Real natija = `pnl_pct/100 * alloc_amount` (pulda), foizi esa shu summani
      workspace'ning JORIY depozitiga nisbatan hisoblanadi (`stats.summary`'dagi
      `deposit` parametri) — davr ichida deposit o'zgargan bo'lsa taxminiy, lekin
      amaliy jihatdan yetarli.
    - `stats.summary(..., deposit=..., show_money=...)` — `show_money` guruhda
      `can_manage(uid, ws)` orqali aniqlanadi: admin pul miqdorini ham ko'radi,
      oddiy a'zo faqat foizni. Shaxsiy workspace'da egasi doim `can_manage`, shuning
      uchun avtomatik ikkalasini ham ko'radi.
    - Depozit belgilanmagan workspace'larda bu qator umuman chiqmaydi (`deposit`
      yoki `real_pnl_money` `None` bo'lsa) — eski, faqat-foizli statistika ishlayveradi,
      hech narsa buzilmaydi. To'liq ixtiyoriy, orqaga mos (backward-compatible) qatlam.

14. **Forex — `forex.py` (Twelve Data), `signals.market` orqali kripto'dan ajratiladi.**
    `exchange.py` (MEXC) faqat kripto beradi — forex/metallar (EURUSD, XAUUSD va h.k.)
    uchun butunlay boshqa manba kerak bo'ldi.
    - `tracker.py`'dagi `provider(market)` / `bot.py`'dagi `provider_for(market)` —
      `market == 'forex'` bo'lsa `forex` modulini, aks holda `exchange` (MEXC) ni
      qaytaradi. Ikkala modul bir xil interfeys beradi: `resolve()`, `klines()`,
      `last_price()`, `close()`, bir xil `Candle` shakli — shu sabab `process()`,
      `close_now()` va bot.py'dagi barcha narx so'rovlari faqat provider tanlashni
      almashtirdi, ichki mantiq (shamlarni qayta o'ynatish, TP/SL, R) O'ZGARMADI.
    - **Bozor avtomatik aniqlanadi, admin tanlamaydi**: avval `exchange.resolve()`
      (kripto, MEXC/USDT juftlik) sinaladi, topilmasa `forex.resolve()` (Twelve
      Data'ning `/forex_pairs` ro'yxati) sinaladi. Kripto juftliklar doim `USDT` bilan
      tugagani uchun (`config.QUOTE`) va forex kodlari (EURUSD, XAUUSD) undan farqli
      bo'lgani uchun to'qnashuv ehtimoli past. Bitta joyda — `show_preview()` —
      hal qilinadi, `wizard_symbol()` ham xuddi shu tartibni ishlatadi (ikki marta
      alohida yozilgan, lekin natija bir xil bo'lishi SHART).
    - `TWELVE_DATA_API_KEY` bo'sh bo'lsa `forex.enabled()` `False` qaytaradi —
      `forex.resolve()` har doim `None`, demak forex butunlay o'chadi, kripto
      hech qanday o'zgarishsiz ishlayveradi (`ANTHROPIC_API_KEY` naqshi bilan bir xil).
    - Forex'da SHORT ochiq savdo — `ALLOW_SHORT` ogohlantirishi faqat kripto uchun
      (`draft.get("market") != "forex"` tekshiruvi), chunki forex/CFD tabiatan
      ikki tomonlama, spot-emas cheklovi yo'q.
    - **Bepul reja limiti**: Twelve Data bepul rejasi daqiqasiga ~8, kuniga ~800
      so'rov bilan cheklangan. `POLL_SECONDS=45` bilan bir nechta ochiq forex
      signal parallel bo'lsa bu limitga tez yetish mumkin — hozircha alohida
      navbat/keshlash qilinmagan (MVP), kerak bo'lsa keyinroq qo'shiladi.

15. **`signals.entry_mode` — 'market' (oddiy) vs 'limit' (standart), `tracker.py`
    ga UMUMAN TEGILMAGAN.**
    Avval har bir signal PENDING'dan boshlanib, narx `entry` darajasiga tegmaguncha
    kutar edi (limit-order mantig'i) — admin "allaqachon kirib bo'lgan" savdoni
    yozganda ham shu tekshiruv ishlar edi, ba'zan chalkashlikka sabab bo'lardi.
    - Yechim ataylab `tracker.py`'da EMAS, `db.create_signal()`'da: `entry_mode`
      `'market'` bo'lsa, signal to'g'ridan-to'g'ri `status='ACTIVE'`,
      `opened_at=now()` bilan yaratiladi (PENDING bosqichisiz). `tracker.process()`
      buni PENDING deb hech qachon ko'rmaydi — shuning uchun uning BUZILMASIN
      #1-4 dagi sinovdan o'tgan holat mashinasi bir qatorga ham tegilmadi
      (`test_tracker.py` shu sababdan o'zgarishsiz qoladi).
    - `'limit'` (standart, hozirgi xatti-harakat) — status PENDING, `tracker.py`
      narx `entry`ga tegishini kutadi, xuddi avvalgidek.
    - Tanlov ikki joyda: sehrgarda (`WIZ_MODE` bosqichi, symbol'dan keyin, side'dan
      oldin — "🎯 Oddiy" / "⏳ Limit" tugmalari) va tezkor matn/caption'da
      (`parsing.parse()` — matnda "market" yoki "bozor" so'zi bo'lsa market,
      aks holda limit; shu so'zlar juftlik nomi deb noto'g'ri o'qilib qolmasligi
      uchun symbol-exclusion ro'yxatiga ham qo'shilgan).
    - Market rejimda `tracker.py` hech qachon "OPEN" hodisasini chiqarmaydi (chunki
      status hech qachon PENDING→ACTIVE o'tmaydi), shuning uchun guruhga "▶️
      pozitsiya ochildi" xabari `poll_job` orqali emas — `on_button()`'ning o'zida,
      signal yaratilgan zahoti, sinxron yuboriladi.

16. **`/symbols` — ⏳ (ochilgan, live foiz bilan) va 🕐 (hali limitga bormagan,
    foizsiz) ikkita ALOHIDA stiker.**
    Avval ikkalasi ham bitta ⏳ badge ostida "ochiq" deb ko'rsatilardi, foizsiz.
    Endi `db.open_signals_summary()` PENDING va ACTIVE'ni ajratib qaytaradi:
    - **ACTIVE** (⏳) — allaqachon ochilgan, ishlayotgan pozitsiya. `stats.py`
      o'zi `exchange`/`forex`'dan joriy narxni so'rab, `tracker.pnl_at()` bilan
      LIVE (realizatsiya qilinmagan) foizni hisoblab ko'rsatadi — shu sabab
      `stats.py` endi narx manbalariga bog'liq (avval faqat `db` + formatlash edi,
      bu `bot.py`'dagi `open_signals_view()` bilan bir xil naqsh).
    - **PENDING** (🕐) — hali entry/limit darajasiga tegmagan, kutilmoqda. Foiz
      KO'RSATILMAYDI (hisoblash uchun asos yo'q — pozitsiya hali ochilmagan).
    - Bitta juftlikda ham yopilgan tarix, ham joriy ochiq pozitsiya bo'lsa —
      ikkalasi ham ko'rinadi: yopilganlar yig'indisi (qalin) + jarayondagi live
      foiz (kursiv, alohida). Saralash hamon faqat yopilgan `sum_pct` bo'yicha
      (o'zgarmadi) — live foiz saralashga ta'sir qilmaydi.
    - `/open` (`open_signals_view()`, `bot.py`) shu bilan bir xil `🕐`ni PENDING
      uchun ishlatadi (avval ⏳ edi — ikki joyda ikki xil ma'noni oldini olish
      uchun birlashtirildi). ACTIVE uchun esa endi bitta statik belgi emas —
      joriy live foizga qarab `📈` (foydada) yoki `📉` (zararda) ko'rsatiladi;
      narx olinmasa (kamdan-kam) `▶️` bilan orqaga qaytadi.

17. **Guruh a'zosi (egasi emas) ham DM'da statistikani ko'ra oladi — `group_viewers`
    jadvali orqali, `can_manage`/`can_view` modeliga hech narsa qo'shmasdan.**
    Onboarding'dagi "🏘 Menda yopiq guruh bor" endi ikkiga bo'linadi
    (`GROUP_ROLE_KB`): "👥 Men a'zoman" va "👑 Men egaman". Muammo: Telegram Bot
    API foydalanuvchi qaysi guruhlarga a'zoligini o'zi bilib bo'lmaydi — shuning
    uchun "a'zoman" tanlansa `send_group_picker()` barcha RO'YXATDAN O'TGAN
    guruh workspace'larini (`db.list_group_workspaces()`) tugma qilib ko'rsatadi,
    foydalanuvchi o'zinikini tanlaydi, `on_view_join()` shu guruhda haqiqatan
    (jonli) a'zoligini `get_chat_member()` bilan tekshiradi — aks holda rad etadi.
    - `group_viewers (user_id, workspace_id)` — faqat DM'da qaysi workspace'ni
      ko'rsatishni ESLAB QOLISH uchun (marshrutlash keshi, restart'dan keyin ham
      qolishi uchun DB'da, `ctx.user_data` kabi vaqtinchalik emas). Bu HAQIQIY
      ruxsat EMAS — `can_view()` har safar guruh a'zoligini jonli qayta
      tekshiradi, shuning uchun a'zolikdan chiqib ketsa yozuv qolsa ham ko'rish
      avtomatik yopiladi.
    - `resolve_workspace()` endi 2 emas N-way: owned_group + personal +
      barcha viewer_links yig'ilib, aynan bitta bo'lsa avtomatik, ko'p bo'lsa
      switcher (`send_workspace_switcher()` endi 👑 egasi / 👥 a'zo bo'lgan
      guruhlar / 🧑 shaxsiy / ➕ yana guruhga qo'shilish — barchasini ko'rsatadi).
    - Viewer sifatida kirgan workspace'da `can_manage()` avtomatik `False`
      (egasi ham, super-admin ham emas) — shuning uchun "➕ Yangi signal",
      "💰 Depozit" tugmalari va pul miqdorlari ko'rinmaydi, faqat statistika —
      qo'shimcha tekshiruv yozish shart bo'lmadi, mavjud modeldan bepul keldi.

18. **O'sish uchun 3 ta funksiya: `/top` reyting, `/taklif` referral, shaxsiy
    workspace'ga DM bildirishnoma.**
    - `/top` — joriy oy bo'yicha eng yaxshi GURUH workspace'lari reytingi
      (`db.top_workspaces()`, faqat `type='group' AND public=TRUE`). Shaxsiy
      workspace'lar reytingga umuman kirmaydi. Standart holat — `public=FALSE`
      (YASHIRIN): guruh admini o'zi `/public on` yozmaguncha hech kim ko'rmaydi.
      `/top` o'zi workspace talab qilmaydi — istalgan joyda, istalgan
      foydalanuvchi ishlata oladi (kirish nazoratisiz, ataylab — kashfiyot/o'sish
      uchun ochiq).
    - `/taklif` — har bir foydalanuvchiga shaxsiy deep-link beradi
      (`t.me/<bot>?start=ref_<uid>`). `cmd_start()` `ref_` prefiksini o'qib
      `db.add_referral()` chaqiradi (`referred_id` UNIQUE — bitta odam faqat bir
      marta "taklif qilingan" bo'ladi, birinchi havola g'olib). Hozircha faqat
      hisoblagich (`db.count_referrals()`) — mukofot mexanizmi yo'q, chunki bu
      botda to'lov tizimi yo'q (obuna whale-payment-bot'da, alohida).
    - **Shaxsiy workspace endi jim emas.** `poll_job()` avval faqat
      `type='group'` uchun xabar yuborardi, shaxsiy uchun butunlay `continue`
      qilardi. Endi `type='personal'` bo'lsa xuddi guruhdagidek barcha
      hodisalar (OPEN/TP/BE/STOP/EXPIRED) `ws["owner_id"]`ga DM qilinadi —
      hozircha yoqib/o'chirib bo'lmaydigan qatiy standart (opt-out yo'q, kerak
      bo'lsa keyinroq qo'shiladi).

19. **`/top` reytingidagi guruh nomlari — bosiladigan havola (`/havola`).**
    - `workspaces.invite_link` (nullable TEXT) — guruh admini/egasi `/havola
      <link>` bilan belgilaydi, `/havola off` bilan o'chiradi. `/depozit` va
      `/public` bilan bir xil naqsh: `get_ws_or_prompt()` → `can_manage()` →
      faqat `type='group'` → argumentsiz joriy qiymatni ko'rsatadi.
      `https://`/`http://` bo'lmasa avtomatik `https://` qo'shiladi.
    - `cmd_top()` endi har bir qatorda `r["invite_link"]` bo'lsa guruh nomini
      `<a href="...">` bilan o'raydi — bosilsa botga qo'shiladigan havolaga
      olib boradi. Bo'lmasa oddiy qalin matn (eski xatti-harakat).
    - **HTML-escaping tuzatildi.** Guruh nomi (`workspaces.name`) Telegram
      guruh sarlavhasidan (`chat.title`) kelgan — ixtiyoriy foydalanuvchi
      matni, `parse_mode=ParseMode.HTML` bilan chop etilganda maxsus belgilar
      (`<`, `>`, `&`) Telegram HTML parserini buzishi yoki (ayniqsa yangi
      `<a href>` holatida) link/markup in'ektsiyasiga olib kelishi mumkin
      edi. Endi `html.escape()` — `cmd_top()`, `cmd_public()`, `cmd_deposit()`
      va `cmd_link()` da guruh nomi va havola HTML'ga chiqarilishdan oldin
      har doim escape qilinadi.

20. **Ochiq pozitsiya foizi bosqichma-bosqich (±5%) bildirishnomasi (`milestone_job`).**
    - Alohida job (`poll_job` bilan bir xil `POLL_SECONDS` intervalda, lekin
      20 soniya siljigan boshlanish bilan — ikkalasi bir vaqtda urilib
      ketmasin uchun) — `poll_job`dan mustaqil, TP/SL kuzatuviga tegmaydi,
      faqat `db.live_signals()` orqali barcha ACTIVE signallarni olib, joriy
      narxni so'raydi va `tracker.pnl_at()` bilan joriy foizni hisoblaydi.
    - `signals.milestone_pct` (INT, ishorali, 5 ga karrali) — oxirgi xabar
      qilingan bosqich. `bot.milestone_band(pnl)` joriy foizni bosqichga
      aylantiradi (masalan +12.3% → 10, -7.1% → -5, |pnl|<5% → 0). Bosqich
      o'zgarsa (ikki tomonga ham — foyda oshsa/kamaysa, zarar chuqurlashsa/
      kamaysa) va nolga teng bo'lmasa — xabar yuboriladi (📈/📉) va
      `db.set_milestone()` yangilanadi.
    - **TUZATILDI (spam edi):** avval bosqich HAR o'zgarganda xabar ketardi va
      `band == 0` ham saqlanardi. Narx chegara atrofida tebranganda
      (+5.35% → +4.98% → +5.01%) har siklda bir xil "+5% bosqichi" xabari
      qayta yuborilardi — jonli guruhda 3 ta signal uchun soatiga o'nlab
      xabar. Mening dastlabki asosim ("qaytib kirsa qayta xabar berish
      foydali") amalda noto'g'ri chiqdi.
      Endi `milestone_should_notify(last, band)` — ratchet: xabar faqat
      NOLDAN UZOQROQ yangi bosqichga birinchi marta yetganda beriladi
      (+5 e'lon qilingach yana +5 emas, faqat +10; zararga o'tsa -5).
      `milestone_pct` faqat XABAR YUBORILGANDA saqlanadi — 0 ga hech qachon
      qaytarilmaydi. Ishora almashsa hisob qaytadan boshlanadi (bu kamida
      2 bosqichlik haqiqiy yurish).
    - Xabar yo'nalishi `poll_job` bilan bir xil: guruh workspace bo'lsa signal
      postiga reply, shaxsiy workspace bo'lsa egasiga DM.

21. **Statistika: pozitsiya hajmiga (real pul) qarab hisoblanadigan "Jami natija"/
    "Kompaund" + jarayondagi pozitsiyalar hisobotda ko'rinishi.**
    - **Muammo edi:** `/stats`dagi "Jami foiz"/"Kompaund" har bir yopilgan
      signalni xuddi BUTUN depozit o'sha savdoga kirgandek hisoblar edi (raw
      `pnl_pct`larni to'g'ridan-to'g'ri yig'ish/kompaundlash) — shuning uchun
      +210%/+437% kabi haqiqatdan uzoq, shishirilgan raqamlar chiqardi.
      Position sizing (`alloc_amount` — signalga necha pul ishlatilgani)
      butunlay hisobga olinmas edi.
    - **Yechim:** `deposit` belgilangan bo'lsa, har bir signal endi
      `pnl_pct * alloc_amount / deposit` — ya'ni o'sha savdo DEPOZITNING necha
      foizini harakatlantirgani bo'yicha tortiladi (`stats.summary()`).
      "Jami natija" — shu tortilgan foizlar yig'indisi, "Kompaund" — shularni
      ketma-ket kompaundlash (`_compound()` xuddi shu tortilgan ro'yxatga
      qo'llanadi). `deposit` belgilanmagan workspace'larda eski (raw,
      pozitsiya hajmisiz) hisob saqlanib qoladi — hech narsa buzilmaydi.
      Winrate o'zgarmadi (g'alaba/mag'lubiyat belgisi pozitsiya hajmidan
      qat'i nazar bir xil).
    - `alloc_amount` yo'q signallar tortilgan ro'yxatdan chetda qoladi (lekin
      Signallar/Winrate sonига kiraveradi). Mamurjonning "Whales Uzb"
      guruhida (workspace id=1, 1101182189 egalik qiladi) 14 ta eski yopilgan
      signalda `alloc_amount` yo'q edi — foydalanuvchining aniq so'rovi bilan
      bir martalik skript orqali har biriga 2500 dan belgilandi (faqat shu
      foydalanuvchining guruhiga tegdi, boshqa tenant'larga tegilmadi).
    - `db.equity_series()` endi `since`/`until` qabul qiladi (avval doim
      BUTUN tarixni qaytarardi — shuning uchun `/month`/`/yil`da "Jami foiz"
      to'g'ri davrga mos kelsa ham "Kompaund" sirli ravishda har doim
      ALL-TIME edi, alohida latent xato). `equity_chart()` argumentsiz
      chaqiraveradi (grafik har doim to'liq tarixni ko'rsatadi — davr bilan
      kesilmaydi), lekin #22'da o'zi ham pozitsiya hajmiga qarab hisoblanadigan
      bo'ldi.
    - **Yangi: jarayondagi (ochiq) pozitsiyalar `/stats`da ham ko'rinadi**
      (`stats._open_summary()`) — foydalanuvchi "nega guruhda ko'proq signal
      bor-ku, hisobotda faqat yopilganlar ko'rinadi" deb chalkashgani uchun.
      🕐 kutilayotgan (PENDING) soni va ⏳ ochiq (ACTIVE) pozitsiyalarning
      joriy (unrealized) foizi/puli — xuddi yopilganlar kabi `alloc_amount`ga
      tortilgan holda. Faqat davr "joriy"ga tegishli bo'lsa ko'rinadi (o'tgan
      oy/yil hisobotida yo'q — chunki ochiq pozitsiya hali qaysi davrga
      tegishli ekani noaniq).
    - **`/symbols` standart davri `/stats` bilan mos qilindi** — avval
      `/symbols` standart holatda JORIY OYni, `/stats` esa BUTUN DAVRni
      ko'rsatardi (`cmd_symbols()`/`on_menu()`'s "symbols" tarmog'i). Ikkala
      bo'lim solishtirilganda "mos kelmayapti" degan taassurot shundan edi —
      endi ikkalasi ham "Barchasi" bilan boshlanadi.

22. **Depozit endi signal yopilganda avtomatik yangilanadi + Equity grafigi
    ham pozitsiya hajmiga qarab (real balans) chiziladi.**
    - **Depozit avval statik son edi.** `/depozit` faqat qo'lda kiritilardi —
      signal yopilganda hech qachon o'zgarmasdi, shuning uchun "joriy depozit"
      haqiqiy hisob balansini aks ettirmasdi (foydalanuvchi buni to'g'ri
      payqadi: "yopilgan pnl umumiy depozitga nega qo'shilmagan?").
      `db.apply_deposit_delta()` — yangi funksiya, faqat `deposit IS NOT NULL`
      workspace'larda ishlaydi. `bot.poll_job()` endi signal TO'LIQ yopilganda
      (STOP hodisasi, yoki yakuniy TP — `e.get("closes")`) va unda
      `alloc_amount` bo'lsa, real pul natijasini (`pnl_pct/100*alloc_amount`)
      depozitga qo'shadi/ayiradi — bir marta, signal yopilgan zahoti.
    - Bir martalik skript (`reconcile_deposit.py`, ishlatilib o'chirilgan) —
      yangi avtomatik yangilanish yozilishidan OLDIN yopilgan signallarning
      real natijasini joriy depozitga bir martalik qo'shib qo'ydi (Whales Uzb:
      100 000 → 105 261.42, 14 ta signal).
    - **Equity grafigi (`stats.equity_chart()`) xuddi shu sabab bilan
      shishirilgan edi** — `pnl_pct`ni to'g'ridan-to'g'ri kompaundlab, 100'dan
      boshlanuvchi indeks chizardi (har savdo xuddi butun depozit bilan
      kirilgandek). Endi `deposit` parametri qo'shildi (`cmd_equity()`/
      `on_menu()`'s "equity" tarmog'i ikkalasi ham `ws["deposit"]`ni
      uzatadi): berilsa, egri chiziq REAL PUL balansida chiziladi — boshlang'ich
      balans joriy depozitdan shu davrdagi jami real natijani ORQAGA AYIRIB
      topiladi, keyin har savdo o'z `alloc_amount`i bilan ketma-ket qo'shiladi
      (`summary()`dagi bilan bir xil mantiq). Drawdown %'i o'zgarmadi (nisbiy
      hisob — pul yoki indeks, farqi yo'q). `deposit` yo'q workspace'larda —
      eski 100-indeksli, pozitsiya hajmisiz egri chiziq (o'zgarmagan).

23. **Equity grafigi qayta ishlangan: ikkita panel, `twinx` YO'Q.**
    - Foydalanuvchi bir necha variantdan "har savdo ustunlari + kumulyativ
      balans" ko'rinishini tanladi, lekin birinchi urinishda ustunlar va
      balans chizig'i bitta panelda ikkita y o'qi bilan (`ax.twinx()`)
      chizilgandi. **Bu chalkash edi va shunday qilmaslik kerak:** ikki o'qning
      nol nuqtasi va masshtabi bir-biriga bog'liq emas, shuning uchun chiziq
      ustunlar orasidan kesib o'tib, "+1,025 ustun turibdi-yu, chiziq nega
      pastda?" degan yolg'on taassurot berardi (foydalanuvchi: "pnl nega
      aralashib ketgan").
    - Endi ikkita alohida panel, `sharex=True`: YUQORIDA kumulyativ balans
      (o'z o'lchovida, boshlang'ich punktir chiziq bilan), PASTDA har savdo
      hissasi (nol chizig'idan yuqori/past). Bir xil x o'qi tufayli qaysi savdo
      balansni qayerga surgani baribir ko'rinadi, lekin o'lchovlar aralashmaydi.
    - x o'qi — sana emas, **savdo tartibi** (1..N). Sana bo'lsa ustunlar
      notekis joylashib bir-birining ustiga chiqib ketardi. Sana oralig'i
      sarlavha ostidagi qatorda ko'rsatiladi. Yorliq "Signal #" emas, "Savdo
      tartibi" — chunki bu ketma-ketlik raqami, `signals.id` emas.
    - Ko'p signalga chidamli: `n > 25` bo'lsa ustun ustidagi raqamlar
      chiqarilmaydi (ustma-ust tushardi), `n > 20` bo'lsa x belgilari
      siyraklashtiriladi, kenglik `n`ga qarab o'sadi (maks. 20 dyuym).
    - Ustma-ust tushishning oldini olish uchun: "cho'qqi" yozuvi faqat oxirgi
      nuqtadan kamida 3 savdo uzoqda bo'lsa chiqadi, sarlavha va uning ostidagi
      xulosa qatori `fig.suptitle()` + `fig.text()` bilan alohida y'da turadi
      (avval bitta `set_title()` ichida bo'lib, matn ustma-ust tushardi).
    - Drawdown paneli olib tashlandi (o'rniga savdo ustunlari) — lekin
      **max DD sarlavha ostidagi xulosa qatorida saqlanib qoldi**, ma'lumot
      yo'qolmasin uchun.

24. **Xavfsizlik ko'rigi natijalari (foydalanuvchi so'rovi bilan).**
    - **Qo'lda yopishda depozit yangilanmasdi (tuzatildi).** `poll_job()`
      avtomatik yopilganda `apply_deposit_delta()` chaqirardi, lekin
      `on_close_confirm()` ("vaqtidan oldin yopish" tugmasi) chaqirmasdi —
      depozit jimgina haqiqatdan uzoqlashardi. Endi ikkala yo'l ham
      yangilaydi. **Yangi yopish yo'li qo'shilsa, depozitni yangilashni
      unutmang.**
    - **Narx so'rovlari portlashi (tuzatildi).** `/stats`, `/symbols`, `/open`
      HAR ochiq signal uchun alohida `last_price()` chaqirardi — 20 ta ochiq
      signalda bitta tugma bosilishi 20 ta so'rov. Kesh ham, rate-limit ham
      yo'q edi, ya'ni istalgan guruh a'zosi buyruqni tez-tez bosib bot IP'sini
      birja limitiga uchratishi va shu bilan **kuzatuv siklini ham** (poll_job
      → klines) buzishi mumkin edi. Twelve Data'da bu ayniqsa xavfli —
      bepul reja daqiqasiga atigi 8 so'rov. Yechim: `exchange.last_price()` va
      `forex.last_price()` ga 5 soniyalik kesh. `tracker.close_now()` esa
      `fresh=True` bilan chaqiradi — u yerdagi narx savdoning YAKUNIY natijasi
      sifatida bazaga yoziladi, shuning uchun keshdan olinmasligi kerak.
    - **Eski bir martalik skriptlar o'chirildi.** `delete_test_signal.py` da
      `DELETE FROM signals WHERE symbol='BTCUSDT'` — workspace bo'yicha
      CHEKLANMAGAN, ya'ni ishga tushsa BARCHA tenant'larning ma'lumotini
      o'chirardi. Botdan chaqirilmasdi, lekin biz bir martalik skriptlarni
      aynan `startCommand`ni almashtirib ishga tushiramiz — shuning uchun
      bunday skriptni repoda qoldirish xavfli. `add_signal_manual.py`,
      `backfill_manual.py`, `fix_signal16.py`, `migrate_multitenant.py` ham
      birga olib tashlandi. **Bir martalik skript ishlatilgach darhol
      o'chirilsin.**
    - **Toza chiqqan joylar** (qayta tekshirishga hojat yo'q, lekin buzmang):
      SQL — barcha foydalanuvchi qiymatlari `$N` parametr orqali, f-string
      ichida faqat konstantalar (`CLOSED`, `config.TZ`); signal ustidan amal
      qiluvchi callback'lar (`close:`, `closeok:`, `/cancel`) signalning O'Z
      workspace'ini olib `can_manage()` tekshiradi (cached workspace'ga
      ishonmaydi) — IDOR yo'q; `on_button` tokeni `secrets` bilan generatsiya
      qilinadi va egasi tekshiriladi; `can_view()` xatolikda `False` qaytaradi
      (fail-closed); `/havola` `http(s)://` bo'lmagan sxemani majburan
      `https://` bilan almashtiradi (`javascript:` zararsizlanadi); repoda
      hardcoded sir yo'q, `.env` gitignore'da.
    - `/top` moderatsiyasi — 25-bandda hal qilindi.

25. **`/top` reytingi endi moderatsiyadan o'tadi (super-admin tasdig'i).**
    - Sabab: reytingdagi guruh nomi va `/havola` havolasi BARCHA bot
      foydalanuvchilariga ko'rinadi, ya'ni istalgan guruh egasi u yerga
      fishing havolasini qo'yishi mumkin edi.
    - `workspaces.public_approved` — egasining `public` xohishidan ALOHIDA
      ustun. `top_workspaces()` ikkalasini ham talab qiladi. `/public on`
      endi darhol chiqarmaydi, super-adminlarga tugmali so'rov yuboradi
      (`pubok:`/`pubno:` — `is_admin()` bilan himoyalangan). Rad etilsa
      `public` ham FALSE ga qaytariladi. Egaga qaror haqida DM boradi.
      `/tasdiq` — super-admin uchun kutayotganlar ro'yxati (ataylab
      `set_my_commands()` ga QO'SHILMAGAN — hammaga ko'rinmasin uchun).
    - **Eng muhim qism: `db.set_invite_link()` havola o'zgarsa tasdiqni
      BEKOR qiladi** (`public_approved AND invite_link IS NOT DISTINCT FROM $2`
      — UPDATE'ning o'ng tomonida ustun ESKI qiymatni beradi). Busiz
      moderatsiya ma'nosiz bo'lardi: zararsiz havola bilan tasdiqlanib,
      keyin uni almashtirib qo'yish mumkin edi. Bu chetlab o'tish yo'li
      haqiqiy Postgres'da test qilib yopilgani tasdiqlandi.
    - Migratsiya `DO $$ ... $$` bloki ichida: ustun BIRINCHI yaratilganda
      eski `public=TRUE` guruhlar avtomatik tasdiqlanadi (reytingdan jimgina
      tushib qolmasliklari uchun). Oddiy `UPDATE` bo'lsa MIGRATE har
      restartda bajarilgani uchun RAD ETILGAN guruhlarni qayta tasdiqlab
      yuborardi — bu ham haqiqiy bazada test qilingan.

26. **Majburiy obuna + `/admin` paneli (super-admin uchun).**
    - Yangi jadvallar: `users` (har update'da upsert — statistika uchun; avval
      foydalanuvchilar HECH QAYERDA yozilmasdi) va `required_channels`.
    - **Gate `TypeHandler(Update, gate)` da, `group=-1`** — hamma
      handlerlardan oldin ishlaydi, shuning uchun birorta yo'l ochiq qolib
      ketmaydi. Obuna bo'lmasa `ApplicationHandlerStop`. Faqat SHAXSIY chat
      gate qilinadi: guruh ichidagi oqimlar (`/setup`, signal postlari,
      `poll_job` xabarlari) to'sib qo'yilmaydi.
    - **`missing_subscriptions()` XATOLIKDA OCHIQ QOLADI (fail-open).** Bot
      kanalda admin bo'lmasa yoki kanal o'chirilgan bo'lsa `get_chat_member`
      xato beradi — bunda foydalanuvchi O'TKAZILADI. Aks holda bitta noto'g'ri
      sozlama butun botni hamma uchun qulflab qo'yardi. Shuning uchun kanal
      qo'shilayotganda botning o'sha kanalda admin ekani tekshiriladi va
      admin emas bo'lsa ochiq OGOHLANTIRISH beriladi (aks holda talab
      jimgina ishlamay turaverardi).
    - Adminlar hech qachon gate qilinmaydi — o'zini qulflab qo'yish xavfi.
    - `_sub_ok_until` — to'liq obuna bo'lganlar 5 daqiqa keshlanadi (har
      update'da N ta `get_chat_member` bo'lmasin). Obuna BO'LMAGAN holat
      ataylab keshlanmaydi — "✅ Obuna bo'ldim" tugmasi darhol ishlashi kerak.
      Kanal qo'shilganda/o'chirilganda kesh butunlay tozalanadi.
    - `/admin` — tugmali panel: 📊 statistika (foydalanuvchi/workspace/signal),
      🎁 referrallar (eng faol takliflovchilar), 📢 majburiy obuna kanallari
      (qo'shish/o'chirish), 🛡 `/top` tasdiqlari. `/admin` ham `/tasdiq` ham
      `set_my_commands()` ga QO'SHILMAGAN — oddiy foydalanuvchilarga
      ko'rinmasin uchun (`is_admin()` bilan himoyalangan, ko'rinmasligi
      qo'shimcha qatlam).
    - Kanal qo'shish: `@username` yoki kanaldan forward. Forward rasm bo'lishi
      mumkin, shuning uchun `AWAITING_CHANNEL` tekshiruvi `on_text_signal`
      va `on_photo` ikkalasida ham bor — aks holda forward qilingan post
      signal deb o'qilib ketardi.

26. **PDF hisobot (`stats.pdf_report()`, `/pdf` va statistika ostidagi tugma).**
    - `matplotlib`ning `PdfPages` backend'i ishlatiladi — reportlab/weasyprint
      kabi YANGI KUTUBXONA QO'SHILMADI (matplotlib allaqachon equity grafigi
      uchun bor edi; weasyprint bo'lsa Railway'ga og'ir tizim bog'liqliklari
      kerak bo'lardi).
    - 2 sahifa: 1) ko'rsatkichlar + balans egri chizig'i, 2) juftliklar va
      oylar kesimi. Fon ataylab OQ (bot grafiklari qorong'i) — hujjat chop
      etiladi/ulashiladi, qorong'i fon siyohni yeydi va bosmada yomon chiqadi.
    - Ruxsat: `can_view()` tekshiriladi, `show_money` esa `can_manage()`dan
      keladi — guruh a'zosi olgan PDF'da real pul summasi ko'rinmaydi, faqat
      foiz (bot ichidagi statistika bilan bir xil qoida).
    - PDF doim BUTUN davrni oladi (ekrandagi Oy/Yil tugmalari faqat matnga
      tegishli).
    - `_equity_curve()` — `equity_chart()` va `pdf_report()` uchun umumiy
      hisob; balans mantig'i ikki joyda takrorlanib, keyin bir-biridan
      ajralib ketmasligi uchun ajratildi.
    - **Yo'l-yo'lakay tuzatildi:** oy nomlari `[:3]` bilan qisqartirilganda
      "Iyun" va "Iyul" IKKALASI HAM "Iyu" bo'lib qolar edi (`monthly_table()`
      dagi eski xato). Endi matnli jadvalda `[:4]`, PDF'da to'liq nom.

27. **Admin panelida guruhlarni boshqarish, foydalanuvchilar kesimi va PDF eksport.**
    - **Guruhlar** (`adm:groups`) — ulangan har bir guruh workspace'i, yonida
      JONLI holat: `group_health()` `get_chat_member(chat_id, bot.id)` bilan
      botning guruhda hali borligini va admin ekanini tekshiradi
      (✅ ishlayapti · ⚠️ admin emas · 🚫 chiqarilgan · ⚪ biriktirilmagan).
      "Bloklash holati" aynan shu — bot guruhdan chiqarib yuborilgan bo'lsa
      darhol ko'rinadi. Tekshiruv faqat admin ro'yxatni ochganda bajariladi
      (har guruh uchun 1-2 so'rov), fon jarayonida emas.
    - **Arxivlash** (`workspaces.archived`) — o'chirish EMAS, ataylab
      qaytariladigan: arxivlangan guruh `/top` reytingida, "men a'zoman"
      ro'yxatida va kuzatuvchi ulanishlarida ko'rinmaydi, lekin signal tarixi
      butunlay saqlanadi. O'chirish `signals.workspace_id` FK'si tufayli
      baribir tarixni yo'q qilishni talab qilardi — arxiv xavfsizroq.
    - **Foydalanuvchilar** (`adm:users:<offset>`) — sahifalangan ro'yxat,
      har birida rol nishonlari: 🧑 shaxsiy jurnal · 👑 guruh egasi ·
      👥 yopiq guruhga ulangan · 🎁 taklif qilgan. Karta ichida (`adm:usr:`)
      egalik qiladigan va ulangan guruhlar ro'yxati chiqadi.
    - **Jonli a'zolik tekshiruvi** (`adm:usrchk:`) — `group_viewers` faqat
      foydalanuvchi guruhni TANLAGANINI bildiradi; hozir haqiqatan a'zomi
      yo'qmi faqat Telegram aytadi. Shuning uchun bu alohida tugma ostida,
      ataylab talab bo'yicha: barcha foydalanuvchi × guruh juftligini
      avtomatik tekshirish juda ko'p so'rov bo'lardi.
    - **PDF eksport** — `stats.pdf_table_report()` umumiy ko'p sahifali
      monospace jadval generatori (guruhlar va userlar ro'yxati ikkalasi
      shundan foydalanadi, sahifa to'lganda avtomatik yangisi ochiladi).

28. **`/yordam` — bot ichidagi yo'riqnoma + tashqi rasmli qo'llanma.**
    - Sabab: foydalanuvchilarning katta qismi guruh ulash va signal kiritishda
      qotib qolardi. Eng ko'p uchraydigan xato — signalni GURUHGA yozish
      (bot faqat shaxsiy chatda qabul qiladi).
    - Yordam matni ataylab bot ICHIDA to'liq saqlanadi (`HELP_TOPICS`) —
      odam qotib qolgan paytda tashqi sahifaga o'tishni xohlamaydi. Havola
      qo'shimcha, almashtirish emas.
    - 4 ta mavzu: guruh ulash · signal kiritish · limit/market farqi ·
      ko'p uchraydigan xatolar. Bosh menyuda "❓ Yordam" tugmasi,
      `/yordam` va `/help` buyruqlari (`/help` avval bosh menyuni ochardi).
    - `config.GUIDE_URL` — rasmli qo'llanma havolasi, env orqali
      o'zgartiriladi (qo'llanma ko'chirilsa kodga tegish shart emas).
      Bo'sh qilinsa tugma ko'rsatilmaydi.
    - Yordam matnlari Telegram HTML sifatida tekshirilgan (faqat ruxsat
      etilgan teglar, escape qilinmagan `<`/`>` yo'q, 4096 belgidan qisqa) —
      noto'g'ri teg butun xabarni yuborilmay qoldiradi.

29. **Qo'llanma — Telegraph maqolasi, veb-sahifa emas.**
    - Avval qo'llanma oddiy veb-sahifa (Claude artifact) edi — foydalanuvchidan
      LOGIN so'rardi va bu to'siq bo'ldi. Telegraph esa Telegram ichida darhol
      ochiladi, login talab qilmaydi va guruhga qadab qo'yish mumkin.
    - `guide.py` — matn Telegraph node ko'rinishida. Telegraph faqat cheklangan
      teglarni qabul qiladi (h3/h4, p, ul/ol/li, b, i, code, pre, blockquote,
      aside, hr, a) — **h1/h2 va JADVAL yo'q**, shuning uchun kalit so'zlar
      jadvali ro'yxatga aylantirilgan.
    - `publish_guide.py` — chop etadi va `getPage` bilan tekshiradi.
      `TELEGRAPH_TOKEN` + `TELEGRAPH_PATH` env bo'lsa `editPage` ishlatiladi:
      YANGI sahifa yaratilmaydi, **havola o'zgarmaydi** — guruhga qadalgan
      xabar eskirmaydi. Ikkalasi Railway env'ida saqlangan.
    - Chop etish Railway'dan bajariladi: bu sandbox'dan `api.telegra.ph` ga
      tarmoq ruxsati yo'q (tashkilot siyosati, 403).

30. **Yo'riqnoma rasmlari — botning o'zi yuboradi, tashqi hosting yo'q.**
    - Rasmlar HTML/CSS dan **Chromium (Playwright) skrinshoti** bilan
      yasalgan (`guide_images/_manba.html` — manba, tahrirlab qayta render
      qilish mumkin). matplotlib bunday maket uchun yaroqsiz edi.
    - **Telegraph rasm yuklashni QABUL QILMAYDI.** Ikki xato ketma-ket
      chiqdi: avval `api.telegra.ph/upload` → `UNKNOWN_METHOD` (yuklash
      `api.` prefiksisiz boshqa hostda), keyin to'g'ri manzilda ham
      `Unknown error` — xizmat anonim yuklashni cheklab qo'ygan. Chetlab
      o'tilmadi.
    - Yechim: rasmlar **bot orqali** yuboriladi (`send_help_photo`).
      Tashqi hosting kerak emas, login yo'q, rasm foydalanuvchi chatida
      qolib ketadi. Telegram `file_id` keshlanadi (`_photo_ids`) — bir marta
      yuklanadi, keyin qayta ishlatiladi.
    - `guide.py` dagi `_fig()` baribir qoldirildi: rasm URL'i bo'lmasa figure
      tashlab ketiladi, ya'ni maqola matn bilan buzilmasdan chop etiladi.
      Kelajakda rasm hosting topilsa, faqat URL berish kifoya.
    - `.gitignore` da `*.png` bor edi — `!guide_images/*.png` istisnosi
      qo'shildi, aks holda rasmlar repoga tushmasdi.

31. **Broadcast (`/admin` → 📣 Broadcast).**
    - **`copy_message` ishlatiladi, `send_message` emas** — admin xabarni
      qanday yozsa (matn, rasm, video, formatlash) shundayligicha ketadi va
      "forwarded from" yozuvi chiqmaydi. Aks holda har bir tur uchun alohida
      kod yozish kerak bo'lardi.
    - **Tezlik ataylab cheklangan: 20 xabar/sekund** (`BROADCAST_PER_SEC`).
      Telegram ~30/sek ruxsat beradi; undan oshsa flood-limit tushadi va bot
      VAQTINCHA JAZOLANADI — ya'ni signal xabarlari ham yetmay qoladi.
    - `RetryAfter` tutilganda kutiladi va **o'sha odamga qayta urinadi**
      (tashlab ketilmaydi — aks holda xabar unga yetmasdi).
    - `Forbidden` (bot bloklangan) → `users.blocked = TRUE`, keyingi
      broadcast'da o'tkazib yuboriladi. Odam qaytib kelsa `upsert_user()`
      uni avtomatik FALSE ga qaytaradi (u har update'da ishlaydi).
    - **Job sifatida ishlaydi** (`job_queue.run_once`) — yuborish uzoq
      davom etsa ham bot javob berishda davom etadi.
    - Tasdiqlash bosqichi majburiy: hammaga ketgan xabarni qaytarib
      bo'lmaydi, shuning uchun avval nechta odamga ketishi va taxminiy vaqt
      ko'rsatiladi.

32. **Jonli narx chaqiruvlari himoyalandi (to'liq tekshiruvda topildi).**
    - Muammo: `last_price()` faqat status != 200 bo'lsa None qaytarardi, lekin
      TARMOQ XATOSI (timeout, connection reset) yuqoriga otilardi. Chaqiruv
      joylarining 6 tadan 5 tasi himoyasiz edi — ya'ni birjadagi bir soniyalik
      uzilish `/stats`, `/symbols`, `/open` va signal ko'rinishini BUTUNLAY
      yiqitardi.
    - Bu ayniqsa bema'ni edi, chunki **yopilgan signallar statistikasi jonli
      narxga umuman bog'liq emas** — foydalanuvchi bekorga butun hisobotini
      yo'qotardi.
    - Yechim: `bot.safe_last_price()` va `stats._safe_price()` — xatoni
      log qilib None qaytaradi. Chaqiruvchilar None'ni allaqachon to'g'ri
      ishlatardi ("narx olinmadi" deb ko'rsatadi), shuning uchun degradatsiya
      silliq.
    - `tracker.close_now()` ham o'raldi: endi None qaytaradi va chaqiruvchi
      "Yopib bo'lmadi (narx olinmadi)" degan ANIQ xabar beradi, umumiy xato
      ekrani o'rniga. Signal ochiqligicha qoladi — hech narsa buzilmaydi.
    - Tekshirish usuli: birja mavjud bo'lmagan muhitda (sandbox proksisi
      bloklaydi) `/stats` chaqirildi — avval yiqilardi, endi yopilgan
      statistika to'liq chiqadi va faqat ochiq pozitsiya qatori
      "narx olinmadi" deb degradatsiya qiladi.

33. **Yopilgan signal uchun real narx grafigi (`chart.py`, `stats.signal_chart` emas —
    alohida modul).**
    - Foydalanuvchi so'rovi: signal yopilganda faqat matn kelayotgan edi —
      "tiker nomi va kirish/chiqish nuqtasini aniq yozsa o'zi grafik topib
      rasmda ko'rsatib guruhga yubora oladimi" degan savolga javoban.
    - Bannner-reklama emas, **haqiqiy dalil** yasashga qaror qilindi: signal
      ochilgan-yopilgan oralig'idagi haqiqiy 1m shamlar (`tracker.provider(
      market).klines()` — kuzatuvda ishlatilayotgan xuddi shu chaqiruv,
      yangi so'rov turi yo'q) ustiga Entry/SL/TP chiziqlari va aniq chiqish
      nuqtasi chizib beriladi. Forex tomonida Twelve Data bepul rejasi
      daqiqasiga 8 so'rov bilan cheklangani uchun **pagination yo'q** —
      bitta `klines(limit=...)` chaqiruvi, agar butun oraliqni qamrab
      olmasa grafik shunchaki qisqaroq chiqadi (hech qachon qo'shimcha
      so'rov otilmaydi).
    - Rasm chetiga workspace nomi (pastki chap) va bot havolasi —
      `t.me/{ctx.bot.username}` (pastki o'ng) — qo'yiladi: bunday natija
      rasmlari ko'pincha guruhdan tashqarida qayta ulashiladi, shu payt ham
      qaysi guruh va qaysi bot ekanligi ko'rinib tursin degan talab bilan.
    - `poll_job()`dagi STOP va yakuniy TP hodisalarida ishlatiladi:
      `chart.signal_chart()` muvaffaqiyatli bo'lsa `send_photo(caption=txt)`,
      aks holda (shamlar yetarli emas, birja javob bermadi va h.k.) jim
      tarzda avvalgi `send_message(txt)`ga qaytiladi — hech qachon
      natija xabarining o'zi yo'qolmaydi.
    - Qo'lda yopish (`on_close_confirm` → `tracker.close_now()`, "vaqtidan
      oldin yopish") ham xuddi shunday grafik oladi — foydalanuvchi savoli:
      "vaqtidan oldin yopsam ham natijasi ko'rinadimi?". `close_now()`
      bazaga yozib bo'lgach `db.get_signal()` bilan yangilangan yozuv qayta
      o'qiladi (closed_at/exit_price/pnl_pct endi to'ldirilgan), keyin xuddi
      avtomatik yopilishdagi bir xil `chart.signal_chart()` chaqiriladi.
      CANCELLED holat (PENDING entryga tegmay bekor qilingan) bundan
      mustasno — u yerda hech qachon narx harakati bo'lmagan, grafik
      ma'nosiz.
    - `tracker.py`ga tegilmadi — faqat `tracker.provider()` funksiyasi
      qayta ishlatildi, shuning uchun `test_tracker.py` qayta ishga
      tushirilib (9/9 holat o'zgarishsiz), tracker buzilmagani tasdiqlandi.

34. **Signal e'lon qilishda ikki tugma: o'z rasming yoki bot grafigi
    (`chart.setup_chart()`).**
    - Foydalanuvchi savoli: "signal kiritayotganimda ham rasm yuborish shart
      bo'lmasin? Yoki ikki tugma — biri rasm yuborish, ikkinchi bot o'zi
      topishi". Rasm avval ham majburiy EMAS edi (matnli signal to'liq
      ishlardi), lekin buni tugmadan ko'rish mumkin emasdi.
    - Endi ko'rish oynasida (`show_preview`) ikki tasdiqlash tugmasi:
      `ok:` — "🖼 Mening rasmim bilan" (rasm biriktirilgan bo'lsa) yoki
      "📝 Rasmsiz e'lon"; `okc:` — "📈 Bot grafigi bilan". Handler patterni
      `^(okc|ok|no|ed):` — `okc` birinchi turishi shart emas (regex `ok`
      alternativi ":" ni talab qilgani uchun "okc:" ga mos kelmaydi), lekin
      aniqlik uchun oldinga qo'yildi.
    - `chart.py` ikkala holatga umumiy `_render()` atrofida qayta tuzildi:
      `setup_chart()` — e'lon paytidagi oxirgi ~150 sham + rejalashtirilgan
      darajalar (chiqish nuqtasi yo'q, o'ng yuqorida "kutilmoqda"/"ochildi"),
      `signal_chart()` — yopilgandagi haqiqiy yo'l. Guruhda ikkala rasm bir
      xil uslubda ko'rinadi.
    - Zaxira zanjiri: bot grafigi chizilmasa → foydalanuvchi rasmi →
      oddiy matn. Signal hech qachon yuborilmay qolmaydi.
    - Grafik `db.create_signal()` dan KEYIN chiziladi, chunki sarlavhaga
      haqiqiy `#id` kerak.

35. **Xato signalni hisobdan chiqarish (`signals.excluded`, `/tuzat`).**
    - Foydalanuvchi so'rovi: "xato signal kiritsam yopilganidan keyin uni
      o'chira olmayapman... umumiy statistikani tahrirlash imkonini ber".
    - **Raqamlarni qo'lda tahrirlash ATAYLAB QILINMADI.** Agar `pnl_pct`
      ni qo'ldan yozish mumkin bo'lsa, statistika hech kim tekshira
      olmaydigan qo'lyozmaga aylanadi va `/top` reytingi ma'nosini
      yo'qotadi. Buning o'rniga noto'g'ri signalning O'ZI hisobdan
      chiqariladi — qolgan har bir raqam haqiqiy bozor ma'lumotidan
      hisoblanaveradi.
    - O'chirish emas, BAYROQ (`excluded`): qator saqlanadi, guruhdagi eski
      xabar bilan bog'liqlik buzilmaydi va istalgan payt qaytarish mumkin.
    - Filtrlangan joylar (hammasida `AND NOT excluded`): `period_stats`,
      `monthly_breakdown`, `equity_series`, `top_symbols`, `top_workspaces`,
      `platform_stats`, `admin_list_groups`, va **`live_signals` +
      `open_signals_summary`** — oxirgi ikkisi muhim: chiqarilgan OCHIQ
      signal kuzatuvdan ham chiqadi, ya'ni xato signal guruhga TP/SL
      xabarlari yubormay qo'yadi.
    - Depozit ham to'g'rilanadi: `alloc_amount` bilan yopilgan signal
      chiqarilsa unga qo'shilgan pul qaytarib olinadi, qaytarilsa yana
      qo'shiladi (`on_fix`). Aks holda depozit jimgina noto'g'ri bo'lardi.
    - `/tuzat` — faqat super-admin, `set_my_commands` ro'yxatiga
      qo'shilmagan. `/tuzat ARIAUSDT` — bitta juftlik bo'yicha filtr.
      Ro'yxatda chiqarilganlar ham ko'rinadi (🚫 belgisi bilan) — qaytarish
      uchun ular ham kerak.
    - Haqiqiy Postgres'da tekshirildi: chiqarish/qaytarishda `period_stats`,
      `top_symbols`, `equity_series`, `live_signals`, `platform_stats` va
      depozit — hammasi to'g'ri o'zgardi.

36. **Juftlikni tanib olish — nomzodlar ro'yxati (`parsing.symbol_candidates`,
    `bot.resolve_symbol`).**
    - Shikoyat: "btcusdt, btc, Btc yozuvlarini o'qimayapti, faqat BTCUSDT
      qabul qilyapti". Tekshirganda **registr aybdor emasligi** aniqlandi —
      parser ham, `normalize()` ham hammasini katta harfga o'girardi.
      Ikkita boshqa nuqson bor edi:
      1. **Parser matndagi BIRINCHI so'zni juftlik deb olardi.** Shu sabab
         "Yangi signal: btc long..." da juftlik `Yangi` bo'lib chiqar va
         "❌ Yangi topilmadi" chiqardi. Foydalanuvchiga bu "faqat toza
         BTCUSDT ishlaydi" bo'lib ko'rinadi, chunki toza qatorda birinchi
         so'z chindan ham juftlik bo'ladi. Aynan shu asosiy sabab.
      2. `exchange.normalize()` bo'sh joy va `_` ni tashlamasdi:
         "BTC USDT" va "BTC_USDT" rad etilardi.
    - Yechim: matndan bitta so'zni TAXMIN QILISH o'rniga nomzodlar ro'yxati
      yig'iladi va tanlov BIRJAGA qoldiriladi — ro'yxatida bori o'sha.
      Avval hamma nomzod kripto, keyin forex bo'yicha sinaladi. Qimmat emas:
      ikkala manba juftliklar ro'yxatini 1 soatga keshlaydi, ya'ni bu
      to'plamda qidiruv, tarmoq so'rovi emas.
    - `_NOT_SYMBOL` ro'yxati endi faqat tezlik uchun — to'liq bo'lishi shart
      emas, chunki begona so'z baribir birjada topilmaydi.
    - `resolve_symbol()` uch joyda ishlatiladi: `show_preview`,
      `wizard_symbol`, `/tuzat`. Birja ro'yxatini olishda xato bo'lsa
      `try/except` bilan tutiladi (avval bu yerda himoya yo'q edi).
    - `valid_symbols()` status filtri yumshatildi ("1" | "ENABLED" |
      "TRADING"): MEXC bir kun yozilishni o'zgartirsa butun ro'yxat bo'shab
      qolib BARCHA signallar rad etilishi mumkin edi.
    - 23 ta holatda tekshirildi (registr, ajratgichlar, oldidagi begona
      so'zlar, forex, topilmasligi kerak bo'lgani).

37. **Grafik timeframe'i (`signals.chart_tf`, `tf:` tugmalari).**
    - Muammo: grafik doim 1m shamlarda chizilardi, holbuki signal 15m yoki
      4h asosida berilgan bo'lishi mumkin — masshtab mos kelmasdi.
    - "📈 Bot grafigi bilan" bosilganda endi timeframe so'raladi
      (1m/5m/15m/1h/4h/1d). Tanlov `signals.chart_tf` ga yoziladi va
      **yopilgandagi natija grafigi ham AYNAN shu tf'da** chiziladi.
    - **`tracker.py` ga TEGILMADI va tegilmasligi ham kerak**: u
      `klines()` ni `tf` bermasdan chaqiradi, ya'ni standart `1m` da qoladi.
      Yirikroq shamda TP/SL teginishi sham ichida yashirinib qolardi —
      timeframe faqat KO'RSATISH uchun, hisob uchun emas.
    - `exchange`/`forex.klines()` ga `tf` parametri qo'shildi (standart
      "1m", shuning uchun eski chaqiruvlar o'zgarmadi). MEXC 1 soatni
      "60m", Twelve Data "1h" deb ataydi — moslashtirish jadvallari
      har bir modulda. Twelve Data kunlik shamda faqat sanani qaytaradi
      ("2026-08-24") — sana formati shunga qarab tanlanadi.
    - `chart.py` daqiqa emas, **SHAM SONI** bo'yicha oyna hisoblaydi
      (`SETUP_BARS=120`). Yopilgan signalda savdo tanlangan tf'da bir
      necha shamgina davom etgan bo'lsa (4h grafikda 40 daqiqalik savdo)
      oyna orqaga cho'ziladi — kamida ~40 sham (`MIN_BARS`), aks holda
      grafik bo'm-bo'sh ko'rinardi.
    - `chart_tf` NULL (eski signallar, yoki foydalanuvchi o'z rasmini
      tanlagan holat) → `DEFAULT_TF = "15m"`.
    - Oqim: `okc:` endi darhol e'lon qilmaydi, `tf_kb()` ni ko'rsatadi;
      `tf:<token>:<tf>` tasdiqlaydi; `bk:<token>` orqaga qaytaradi.
      Handler patterni `^(okc|ok|no|ed|tf|bk):`.
    - 14 ta holatda tekshirildi (har bir tf, standartga tushish, natija
      grafigi tf'i, eski signal, qisqa savdo yirik tf'da).

38. **"Yangi signal" tugmasi o'lik qolib ketardi (`allow_reentry`).**
    - Shikoyat: "yangi signal tugmasi ishlamayapti" — hech qanday xabar ham,
      xato ham chiqmasdi.
    - Sabab: `ConversationHandler(allow_reentry=False)` (standart). Sehrgar
      YARIM YO'LDA tashlab ketilgan bo'lsa suhbat OCHIQ qoladi va PTB
      entry_point'larni umuman tekshirmaydi — tugma bosilishi jimgina
      yo'qoladi. `conversation_timeout=900` tufayli bu 15 daqiqa davom
      etardi.
    - Ayni holatga tushishning eng oson yo'li: `/bekor`. U global
      `CommandHandler` edi, fallback EMAS — ya'ni `user_data["wiz"]` ni
      tozalardi, lekin suhbatni tugatmasdi. Natijada suhbat ochiq qolar,
      ustiga `wiz` yo'qolgani uchun keyingi bosqich `KeyError` berardi.
    - Tuzatish: `allow_reentry=True`, `/bekor` fallback sifatida ham
      qo'shildi, va har bir bosqichga `_wiz_or_end()` qo'riqchisi —
      holat yo'qolgan bo'lsa KeyError o'rniga tushunarli xabar.
    - Diagnostika usuli (kelajakda foydali): `main()` ni `run_polling`
      patch qilib chaqirib, `ConversationHandler.check_update()` ni sun'iy
      `Update` bilan sinash — tarmoqsiz, qaysi handler ushlashini aniq
      ko'rsatadi. Shu bilan avval marshrutlash to'g'riligi tasdiqlandi
      (`newsig` → ConversationHandler), keyin ochiq suhbatda ISHLAMASLIGI
      isbotlandi.

39. **Signal kiritish oqimi: 3 tugma → YAKUNIY KO'RISH → tasdiqlash.**
    - Foydalanuvchi so'rovi: uchta tugma (rasm yuklash / bot grafigi /
      rasmsiz) va "hammasi kiritilgandan keyin bot avval RASMNI o'ziga
      yuborsin, tasdiqlash tugmasi chiqsin".
    - 1-bosqich (`preview_kb`): `pic:` — 🖼 Rasm yuklash (rasm allaqachon
      biriktirilgan bo'lsa "Yuborgan rasmim bilan" va to'g'ridan 2-bosqichga),
      `okc:` — 📈 Bot grafikni aniqlasin (→ `tf_kb`), `nopic:` — 📝 Rasmsiz.
    - 2-bosqich (`send_final_preview`): signal guruhga QANDAY chiqishi AYNAN
      shu ko'rinishda avval muallifga yuboriladi, ostida ✅ Tasdiqlash.
      `go:` bosilgandagina baza yozuvi yaratiladi va guruhga ketadi.
    - **Rasm ikki marta yuklanmaydi**: ko'rish uchun yuborilgan rasmning
      Telegram qaytargan `file_id` si (`ready_file_id`) saqlanadi va guruhga
      o'sha yuboriladi. Ya'ni guruh AYNAN ko'rilgan rasmni oladi.
    - `setup_chart()` dan `sig_id` OLIB TASHLANDI: grafik endi baza yozuvidan
      OLDIN, ko'rish uchun chiziladi — raqam hali mavjud emas. Raqam xabar
      matnida (`draft_text(d, sig_id)`) baribir ko'rinadi.
    - Grafik chizilmasa oqim to'xtamaydi: ogohlantiradi va rasmsiz
      tasdiqlashni taklif qiladi.
    - `AWAITING_SIGNAL_PHOTO` — "Rasm yuklash" bosilgandan keyingi rasm
      YANGI signal deb o'qilmasligi uchun (`on_photo` da eng oldin
      tekshiriladi). `/bekor` uni ham tozalaydi.
    - Handler patterni: `^(okc|nopic|pic|go|no|ed|tf|bk):` — eski `ok:`
      olib tashlandi.
    - 17 ta holatda tekshirildi (uchala yo'l, rasm biriktirish, file_id
      qayta ishlatish, grafik chizilmagan holat).
    - **Sehrgar (`/new`) ham shu oqimga keltirildi**: avval u BIRINCHI qadamda
      rasm so'rardi ("1/6 — Grafik rasmni yuboring"), ya'ni 3 tugma umuman
      chiqmasdi va foydalanuvchi "chiqmadiku?" deb yozdi. `WIZ_PHOTO` holati,
      `wizard_photo`/`wizard_skip_photo` va `WIZ_PHOTO_KB` butunlay olib
      tashlandi — endi sehrgar juftlikdan boshlanadi (1/6 … 6/6, raqamlar
      nihoyat ketma-ket) va rasm tanlovi oxirida, `show_preview()` da
      chiqadi. Ikkala yo'l (tez matnli va sehrgar) endi bir xil tugaydi.
    - **Daraja yorliqlari grafik ICHIGA ko'chirildi** (foydalanuvchi: "grafik
      juda chetga tiqilib qolgan"). Avval "Entry 71,000" kabi yorliqlar
      o'qlar TASHQARISIDA turardi va `right=0.86` bilan o'zi uchun
      kenglikning ~15% ini zaxiralab, shamlarni chapga siqardi. Endi ular
      o'ng chekkada, ichkarida, yarim shaffof fon (`bbox`) ostida —
      `right=0.985`, ya'ni shamlar deyarli butun kenglikni egallaydi.
    - Keyin foydalanuvchi TradingView skrinshotini yubordi: oxirgi shamdan
      KEYIN bo'sh joy qolishi kerak ("right offset"). Birinchi urinishda
      shamlar o'ng chekkaga taqalib, yorliqlar ular USTIGA tushgan edi.
      Endi `right_pad = max(8, len(candles) * 0.14)` va
      `xlim = (-1.5, len(candles) - 1 + right_pad)` — yorliqlar aynan shu
      bo'shliqqa tushadi va narx harakatini to'smaydi.


40. **To'liq tekshiruv (foydalanuvchi so'rovi) — 4 ta kamchilik topildi va
    tuzatildi.**
    - Tekshiruv usuli: kompilyatsiya → o'lik havolalar → **har bir tugmani
      ro'yxatdan o'tgan handler patternlari bilan solishtirish** (65 ta
      `callback_data`, 24 ta pattern: o'lik tugma ham, to'qnashuv ham,
      ishlatilmaydigan handler ham YO'Q) → haqiqiy Postgres'da 45 ta
      funksional chaqiruv → tracker regressiyasi.
    - **(a) Tugmani ikki marta bosish xato berardi.** Telefonda bu juda
      tez-tez bo'ladi: ikkinchi bosishda Telegram "message is not modified"
      deydi va foydalanuvchi bekorga qo'rqinchli xato xabarini ko'rardi.
      `_clear_kb()` yordamchisi qo'shildi — barcha
      `edit_message_reply_markup(None)` chaqiruvlari shu orqali ketadi.
    - **(b) Uzun sarlavhada RASM butunlay yo'qolardi.** Telegram rasm
      sarlavhasi 1024 belgi; ko'p TP + ogohlantirish + vision izohi bo'lsa
      `send_photo` yiqilib, matnga tushardi — ya'ni bot chizgan grafik
      guruhga umuman bormasdi. Endi sarlavha oldindan qisqartiriladi.
    - **(c) Rasm baytlari xotirada osilib qolardi.** Tasdiqlanmagan qoralama
      `PENDING` da PNG baytlari bilan abadiy qolardi. Endi Telegram'ga
      yuklangach `gen` tozalanadi (file_id yetarli) va `MAX_PENDING = 500`
      chegarasi qo'shildi — eng eski qoralama chiqarib yuboriladi.
    - **(d) Admin ro'yxatida bloklaganlar ko'rinmasdi.** `users.blocked`
      broadcast'da ishlatilardi, lekin `/admin → Foydalanuvchilar` uni
      ko'rsatmasdi. Endi 🚫 belgisi bilan chiqadi.

---

## Buyruqlar

```bash
python test_tracker.py          # dvigatel testi — o'zgartirishdan keyin majburiy
python bot.py                   # lokal ishga tushirish (.env kerak)
pip install -r requirements.txt
```

Deploy: Railway, GitHub repo'dan avtomatik. Start command `python bot.py`.
Schema `db.init()` da avtomatik yaratiladi.

---

## Env o'zgaruvchilar

`BOT_TOKEN` · `DATABASE_URL` · `ADMIN_IDS` — majburiy.
`ANTHROPIC_API_KEY` endi YO'Q — LLM umuman ishlatilmaydi (204-band).
`TWELVE_DATA_API_KEY` — bo'sh bo'lsa forex jim o'chadi, kripto ishlayveradi (#14).
`CHANNEL_ID`/`CHANNEL_TOPIC_ID` endi YO'Q — har bir guruh o'zini `/setup` bilan
ro'yxatdan o'tkazadi (#12 ga qarang). Qolganlari `.env.example` da.

---

## Uslub

- Kod izohlari va bot xabarlari **o'zbek tilida**, texnik atamalar inglizcha qoladi.
- Bot xabarlarida HTML parse mode (`<b>`, `<code>`), Markdown emas.
- Yangi funksiya qo'shilsa `test_tracker.py` ga tegishli holat qo'shilsin.
- To'liq fayl qaytaring, qismli diff emas.

---

## Keyingi qo'shimchalar

40. **Ochiq pozitsiyani boshqarish (`/open` → ⚙️ Boshqarish).**
    - Bo'shliq: signal e'lon qilingandan keyin faqat "to'liq yopish" va
      "bekor" bor edi. Savdoda esa stopni ko'chirish, maqsadni o'zgartirish
      va qisman yopish kundalik amallar.
    - `mng:` — boshqaruv oynasi (joriy holat, to'plangan foiz, jonli natija).
      `mbe:` — stop breakeven'ga, `msl:` — stop yangi narxga,
      `mtp:` — maqsadlarni almashtirish, `mpc:<id>:<25|50|75>` — qisman yopish.
    - Har bir o'zgarish guruhga asl signal postiga JAVOB qilib yoziladi
      (`notify_group`) — a'zolar nima o'zgarganini ko'rib turadi.
    - `db.set_stop()` **`sl_initial` ga TEGMAYDI**: R hisobi asl risk bo'yicha
      qolishi shart, aks holda stopni ko'chirish statistikani sun'iy
      chiroyliroq ko'rsatib yuborardi.
    - **`tracker.partial_close()`** — TP tegishi bilan bir xil hisob: ulush ×
      joriy foiz `realized_pct` ga qo'shiladi, `filled_pct` oshadi, qolgan
      qism odatdagidek kuzatilaveradi. Qolgan qism tugasa signal to'liq
      yopiladi va depozit ham yangilanadi.
    - **`tracker.process()` da bitta himoya qo'shildi** (yagona o'zgarish):
      `share = min(alloc[tp_hit], 1 - filled)`. Qo'lda qisman yopilgandan
      keyin TP tegsa `filled_pct` 1 dan oshib, foiz IKKI MARTA hisoblanardi.
      Qo'lda aralashuv bo'lmasa `min()` hech narsani o'zgartirmaydi
      (alloc yig'indisi aynan 1) — shu sabab `test_tracker.py` ning 9 ta
      holati o'zgarishsiz qoldi.
    - Himoyalar: stop kirish narxidan ±50% dan uzoq bo'lsa rad etiladi
      (nol tushib qolgan yozuv signalni bejiz yopib yuborardi); maqsadlar
      soni allaqachon bajarilganidan kam bo'lsa rad etiladi (`tp_hit`
      indeksi ro'yxatdan chiqib ketardi).
    - 15 ta holatda tekshirildi: qisman yopish hisobi, to'liq yopilishga
      o'tish, R, qisman yopish + TP, qisman yopish + STOP.

41. **Avtomatik kunlik hisobot (`/hisobot 21`).**
    - Belgilangan mahalliy soatda guruhga kun yakuni chiqadi: nechta signal
      yopildi, winrate, umumiy natija, eng yaxshi/yomon juftlik, ochiq
      pozitsiyalar soni. Egasidan hech qanday harakat talab qilmaydi.
    - `digest_job` har 15 daqiqada aylanadi (soatni o'tkazib yubormaslik
      uchun), lekin `workspaces.digest_last` (DATE) tufayli har guruhga
      kuniga FAQAT BIR MARTA yuboriladi — bot restart bo'lsa ham takrorlanmaydi.
    - `mark_digest_sent()` yuborishdan OLDIN chaqiriladi: matn tayyorlash yoki
      yuborish yiqilsa, keyingi aylanish qayta urinib guruhni bezovta qilmasin.
    - Bugun yopilgan signal bo'lmasa post umuman yuborilmaydi (bo'sh
      "bugun hech narsa yo'q" xabari spam bo'lardi).
    - Natija `/stats` bilan AYNI usulda hisoblanadi: depozit belgilangan
      bo'lsa har savdo `alloc_amount/deposit` bo'yicha tortiladi, aks holda
      sof foizlar yig'indisi. Ikki joyda ikki xil raqam chiqmasligi uchun.
    - Standart holat — O'CHIRILGAN (`digest_hour IS NULL`): hech kimga
      bexosdan post ketmaydi.
    - 14 ta holatda tekshirildi (bo'sh kun, sof foiz, tortilgan hisob,
      kechagi signallar chetda, faqat belgilangan soatda, takrorlanmaslik).

42. **Risk kalkulyatori (pozitsiya hajmi tugmalari).**
    - Avval depozit belgilangan bo'lsa bot shunchaki "necha pul ishlatasiz?"
      deb so'rardi va hisobni odam o'zi qilardi.
    - Endi 1% / 2% / 3% tugmalari chiqadi va hajm o'zi hisoblanadi:
      `hajm = depozit * risk% / (|entry - sl| / entry)`. Tasdiqlangach bot
      "stop tegsa qancha yo'qotasiz" ni ham ko'rsatadi.
    - **Hajm depozitdan oshmaydi**: spot rejimda leverage yo'q, juda tor
      stopda formula depozitdan katta son berardi. Cheklanganda buni
      ochiq yozadi, jimgina kesib qo'ymaydi.
    - Qo'lda summa yozish ham, o'tkazib yuborish ham avvalgidek qoladi.
    - `alloc:` va `allocskip:` patternlari to'qnashmaydi (`^alloc:` "allocskip:"
      ga mos kelmaydi — tekshirildi).

43. **Ochiq natijalar sahifasi (`web.py`) — alohida veb servis.**
    - Maqsad: guruh egasi skrinshot tashlash o'rniga JONLI havola beradi.
      Skrinshotni tahrirlash mumkin, sahifani esa yo'q — u to'g'ridan-to'g'ri
      bazadan o'qiladi. Bu botga qila olmaydigan ish.
    - **Ruxsat darvozasi `/top` bilan AYNAN bir xil**: `public` (egasi yoqqan)
      + `public_approved` (super-admin tasdiqlagan) + arxivlanmagan.
      `db.public_workspace()` shu shartni bitta joyda ushlab turadi. Ya'ni veb
      YANGI ruxsat ochmaydi — allaqachon ommaviy bo'lgan narsanigina ko'rsatadi.
      Tekshirildi: tasdiqlanmagan guruh ham 404 beradi.
    - **Faqat o'qish**: hech bir yo'l bazaga yozmaydi.
    - **Bot bilan ALOHIDA servis** (`python web.py`): bot polling rejimida
      ishlaydi va HTTP port ochmaydi. Bitta jarayonga qo'shilsa veb yiqilganda
      signal kuzatuvi ham to'xtardi.
    - Yo'llar: `/` (ochiq guruhlar ro'yxati), `/g/<id>` (statistika, equity,
      juftliklar, oylik, oxirgi savdolar), `/g/<id>/equity.png`, `/healthz`.
    - Kesh: sahifa va PNG 120 soniyaga keshlanadi (matplotlib qimmat), kesh
      200 yozuvdan oshsa eng eskilari tashlanadi.
    - Barcha matn (guruh nomi, juftlik) HTML uchun ekranlanadi.
    - Yagona yangi bog'liqlik: `aiohttp`.

44. **Veb sahifa botga ulandi (`/sahifa`, menyudagi 🌐 tugma).**
    - `web_page_url(ws)` — havola FAQAT `/top` darvozasidan o'tgan guruhlarda
      qaytariladi (`public` + `public_approved` + arxivlanmagan + guruh
      turi). Aks holda None va tugma umuman ko'rsatilmaydi: bosilib 404
      olishdan ko'ra tugmaning yo'qligi to'g'ri.
    - `WebAppInfo` — sahifa Telegram ICHIDA (Mini App) ochiladi. Telegram
      buni faqat SHAXSIY chatdagi inline tugmada qo'llaydi; bosh menyu doim
      shaxsiy chatda ko'rsatilgani uchun bu yerda xavfsiz.
    - Yonida "🔗 Havola" tugmasi — ulashish uchun manzil `<code>` ichida
      alohida qatorda beriladi (ko'chirishga qulay).
    - `config.WEB_URL` bo'sh bo'lsa tugma ham, buyruq ham havola bermaydi —
      ya'ni veb servis o'chirilsa bot hech narsani buzmasdan ishlayveradi.
    - Veb tomonda guruhlar ostiga chaqiruv bloki qo'shildi ("O'z guruhingizni
      shu yerda ko'rmoqchimisiz?") — uch qadamli yo'riqnoma va botga tugma.
      Sahifaga kelganlarning aksari guruh egasi, ular uchun keyingi qadam
      aniq bo'lishi kerak.

45. **Mobil ko'rinish va Mini App xatti-harakati tuzatildi.**
    - Shikoyat: "ma'lumotlar oxirigacha ko'rinmayapti, yonga surish hojat
      bo'lmasin" + "pastga slayd qilinsa veb yopilib ketyapti".
    - **Jadvallar**: `min-width:560px` tor ekranda gorizontal siljish
      hosil qilar va ustunlar kesilib qolardi. Endi `@media (max-width:640px)`
      da har qator BLOKKA aylanadi: birinchi katak (juftlik/oy) alohida
      qatorda qalin, qolganlari `data-k` atributidan olingan yorliq bilan
      "SAVDO 14  WINRATE 79%  NATIJA +119.99%" ko'rinishida yoniga tiziladi.
      Hech narsa yashirilmaydi — barcha ustun ko'rinadi.
      Tekshirildi (390px): sahifa 390 vs 390, uchala jadval 350 vs 350 —
      gorizontal siljish YO'Q.
    - **Mini App yopilib ketishi**: Telegram'da pastga surish ilovani
      yopadi. `telegram-web-app.js` ulanib, `disableVerticalSwipes()`
      chaqiriladi (Bot API 7.7+; eskirog'ida jimgina o'tkazib yuboriladi).
      Shu bilan birga `expand()` — to'liq balandlik, va header/fon rangi
      sahifa foniga moslanadi.
    - Skript har chaqiruvni `window.Telegram` va metod mavjudligiga
      tekshiradi — oddiy brauzerda sahifa hech narsa buzilmasdan ishlayveradi.

46. **Har bir savdo uchun kichik grafik (`chart.mini_chart`, `/s/<id>/mini.png`).**
    - "Oxirgi savdolar" jadval emas, endi KARTA ro'yxati: chapda juftlik va
      kirish→chiqish, o'rtada kichik grafik, o'ngda natija.
    - Grafik ataylab soddalashtirilgan (320×110, o'q ham yozuv ham yo'q):
      narx chizig'i, kirish darajasi (ko'k punktir) va chiqish nuqtasi.
      Bu o'lchamda shamlar o'qilmaydi, chiziq esa savdo shaklini bir
      qarashda ko'rsatadi.
    - **Birjani ortiqcha yuklamaslik uchun ikki himoya**:
      1. `loading="lazy"` — ekranga chiqmagan rasm umuman yuklanmaydi.
      2. Yopilgan savdo grafigi HECH QACHON o'zgarmaydi (savdo tugagan,
         shamlar tarixiy) → `MINI_TTL = 24 soat` va HTTP
         `Cache-Control: max-age=86400`. Ya'ni birjaga savdo boshiga
         faqat BIR marta murojaat qilinadi.
      Bu muhim edi: bitta sahifada 25 ta savdo bor, keshsiz har ochilish
      25 ta klines so'rovi yuborib, birja limitini yeb qo'yardi va
      kuzatuv siklini ham buzardi.
    - **Xavfsizlik**: `db.public_signal()` signalning o'zini emas, uning
      WORKSPACE'ini tekshiradi (`public_workspace()` bilan bir xil shart).
      Shu sabab yopiq guruh signalini id taxmin qilib ko'rish mumkin emas —
      tekshirildi: yopiq guruh signali va mavjud bo'lmagan id — ikkalasi 404.
    - Rasm yuklanmasa `onerror` uni olib tashlaydi — buzuq rasm belgisi
      chiqmaydi, karta shunchaki grafiksiz qoladi.

47. **`startTime` sham chegarasiga tushirilishi shart (`chart.align`).**
    Ishlab turgan serverda BARCHA `/s/<id>/mini.png` 404 qaytardi, holbuki
    MEXC `200 OK` javob berardi. Sabab: chegaraga tushmagan `startTime`
    (masalan `1787136373499` — 15m qadamiga bo'linmaydi) uchun MEXC 200
    bilan BO'SH ro'yxat qaytaradi. `_fetch` bo'sh ro'yxatni "ma'lumot yo'q"
    deb tushunib, grafikni jimgina chizmay qo'yardi.
    - Kuzatuv (tracker) bu tuzoqqa tushmaydi: uning `last_checked_ms` qiymati
      sham OCHILISH vaqtidan olinadi va allaqachon chegarada. Grafikda esa
      boshlang'ich nuqta `opened_at` — ixtiyoriy soniya.
    - `align()` uchala grafik funksiyasida ham qo'llanadi. Chegaraga PASTGA
      tushiriladi, ya'ni oyna faqat kengayadi — hech qanday sham yo'qolmaydi.
    - Yonida ikkita kichik tuzatish:
      - `exchange.klines` endi har qanday 4xx da traceback ko'tarmay, ogohlantirish
        yozib bo'sh ro'yxat qaytaradi (`VANRYUSDT` — ro'yxatdan chiqarilgan
        juftlik — 400 berib log'ni traceback bilan to'ldirgandi).
      - `web.py` da `asyncio.Semaphore(2)`: brauzer sahifadagi rasmlarni
        birdan so'raganda birjaga ~15 ta parallel so'rov ketardi. Navbatda
        turgan so'rov keshni QAYTA tekshiradi — oldingisi allaqachon
        chizib qo'ygan bo'lishi mumkin.
    - Diagnostika: `mini_chart` endi ikkala "grafik chizilmadi" yo'lida ham
      sababni log'ga yozadi (sham kelmadi / oraliqqa tushmadi).

48. **Mini App tepasida Telegram sarlavhasi uchun joy (`--tgtop`).**
    Telegram kengaytirilgan oynada "Yopish", cheveron va menyu tugmalarini
    sahifa USTIDAN chizadi — "TRADE CONTROLLER" yozuvi va sarlavha ular
    tagida qolib ketardi.
    - `header{padding-top:calc(34px + var(--tgtop,0px))}`. Standart qiymat —
      `env(safe-area-inset-top,0px)`, ya'ni oddiy brauzerda 0.
    - Skript `safeAreaInset.top` (holat qatori) + `contentSafeAreaInset.top`
      (Telegram sarlavhasi) yig'indisini qo'yadi va uni
      `safeAreaChanged` / `contentSafeAreaChanged` / `viewportChanged`
      hodisalarida qayta hisoblaydi.
    - Mijoz insetlarni bermasa (eski API), lekin mobil va oyna kengaytirilgan
      bo'lsa — 56px zaxira. Desktop va oddiy brauzerda hech narsa qo'shilmaydi.
    - O'lchandi (390px, Chromium): oddiy brauzer 34px, tdesktop 34px,
      insetli iOS (59+46) 139px, insetsiz iOS 90px.

49. **Veb sahifa: HTML keshlanmaydi, "Juftliklar kesimi" olib tashlandi.**
    - `NO_CACHE = {"Cache-Control": "no-store, max-age=0"}` — bosh va guruh
      sahifasida. Telegram WebView HTML'ni saqlab qolib, yangilanish
      chiqqanidan keyin ham ESKI sahifani ko'rsatardi (tepa bo'shlig'i
      tuzatilgani ko'rinmadi). Server keshi (`CACHE_TTL=120`) o'z holicha
      ishlayveradi — bu faqat mijoz keshi haqida.
    - `--tgtop`: mobil Telegram'da endi SHARTSIZ kamida 72px. Ba'zi mijozlar
      `safeAreaInset`/`contentSafeAreaInset` ni 0 deb qaytaradi, suzuvchi
      sarlavha esa baribir sahifa ustida turadi. Desktop va oddiy brauzerda
      0 — u yerda tugmalar sahifadan tashqarida.
      O'lchandi (390px): brauzer 34px, tdesktop 34px, insetli iOS 139px,
      insetsiz iOS 106px.
    - Guruh sahifasidan "Juftliklar kesimi" jadvali olib tashlandi (`top_symbols`
      endi faqat botda ishlatiladi). Oxirgi savdolar kartalari o'sha
      ma'lumotni ko'rgazmaliroq beradi.

50. **MEXC `startTime` ni yolg'iz qabul qilmaydi — `endTime` ham kerak.**
    `align()` dan keyin shamlar kela boshladi, lekin grafiklar baribir
    chizilmadi. Diagnostika log'i sababni ko'rsatdi:
    `"34 shamdan 0 tasi oraliqqa tushdi"` — MEXC so'ralgan oynaning BOSHIDAN
    emas, OXIRIDAN `limit` ta sham qaytaradi (Binance'dan farqi shu). Ya'ni
    o'tmishdagi savdo uchun eng SO'NGGI shamlar kelib, hammasi filtrdan
    o'tmay tushib qolardi.
    - `exchange.klines` va `forex.klines` ga `end_ms` qo'shildi
      (`endTime` / `end_date`), `chart._fetch` uni uzatadi,
      `mini_chart` va `signal_chart` oyna oxirini fetch'dan OLDIN hisoblaydi.
    - **Kuzatuv (tracker) buni sezmaydi** — u doim "hozirgacha" o'qiydi,
      shuning uchun `end_ms` siz ham to'g'ri ishlaydi. Shu sabab bu xato
      faqat grafiklarda ko'rindi.
    - Tekshirildi (MEXC xatti-harakatini taqlid qiluvchi soxta birja +
      haqiqiy Postgres): `endTime` yo'q → uchala `mini.png` 404;
      `endTime` bor → uchalasi ham 200. Sahifada 10/10 grafik chizildi.

51. **Telefonda savdo kartasi bir qator.**
    Avval grafik pastga to'liq kenglikda tushardi va bitta savdo ekranning
    uchdan birini egallardi. Endi: chapda juftlik, o'rtada 84×30 grafik,
    o'ngda natija.
    - `.tsym`/`.tsub` — `nowrap + ellipsis`: matn ko'chib, kartalar notekis
      balandlikda bo'lib qolmasin.
    - Kartadagi sana `dd.mm` (yilsiz) — tor ekranda joy yetsin uchun.
    - O'lchandi (Chromium, haqiqiy sahifa): 390px va 360px — 10/10 grafik
      chizildi, hamma karta 68px, kesilgan matn 0, gorizontal siljish yo'q.

52. **Kirish narxi shamlarga mos kelmasa — chiziq chizilmaydi, grafik qoladi.**
    Eski sinov signallarida narxlar qo'lda o'ylab yozilgan ("kirish 100,
    chiqish 91"), shamlar esa haqiqiy bozordan keladi. Miqyos kirish
    chizig'iga tortilib, haqiqiy narx harakati tep-tekis chiziqqa aylanardi —
    savdo +60% deb turgani holda grafik hech narsa ko'rsatmasdi.
    - `show_entry = c_lo*0.9 <= entry <= c_hi*1.1`. Shart bajarilmasa kirish
      punktiri CHIZILMAYDI va — muhimi — `set_ylim` ham uni HISOBGA OLMAYDI.
      Faqat chiziqni yashirish yetarli emas edi: miqyos baribir buzilgan
      bo'lardi.
    - Grafikning o'zi baribir chiziladi: u o'sha davrdagi haqiqiy narx
      harakatini ko'rsatadi. Eski statistika ham grafikli bo'lib qoladi.
    - Haqiqiy savdoda kirish HAR DOIM oyna ichida (savdo o'sha narxdan
      ochilgan), shuning uchun bu shart yangi signallarga umuman tegmaydi.

53. **Kichik grafik havolasida versiya (`MINI_V`).**
    Rasm brauzerda 24 soat keshlanadi (yopilgan savdo o'zgarmaydi). Chizish
    uslubi o'zgarganda esa telefonda ESKI rasm ko'rinib qolardi — sahifa
    yangilansa ham. Havola endi `/s/<id>/mini.png?v=2` ko'rinishida:
    yangi manzil eski keshga tushmaydi. **Grafik ko'rinishini
    o'zgartirsangiz, `MINI_V` ni oshiring.** So'rov qatori route'ga ta'sir
    qilmaydi — tekshirildi, `?v=2` bilan ham 200 keladi.

54. **"Guruhga qo'shilish" — matn havolasi emas, tugma.**
    U sahifaning asosiy maqsadi, lekin sarlavha ostidagi kichkina havola
    bo'lib ko'zga tashlanmasdi. Endi `.join` tugmasi: oddiy `.btn` dan
    kattaroq (16px matn, 13×26 padding) va yengil ko'k soya bilan.
    Telefonda `display:block` — butun kenglikni egallaydi, barmoq bilan
    bosish oson. O'lchandi: 390px ekranda 350×52, desktopda 218×50.

55. **Bosh sahifa: umumiy plitalar olib tashlandi, guruh kartalari yangilandi.**
    - "2 ochiq guruh / 19 signal / 58% winrate / 6 kuzatuvda" plitalari
      olib tashlandi. Bu raqamlar HECH KIMNING natijasi emas — turli
      guruhlarning aralashmasi; har bir guruhning o'z raqamlari kartasida
      va o'z sahifasida bor. `.htiles`/`.htile` uslublari ham o'chirildi.
    - Sarlavha: "Guruhlar" → **"Top daromad beruvchi guruhlar"** (ro'yxat
      allaqachon daromad bo'yicha tartiblangan, sarlavha buni aytadi).
    - Har bir kartada endi **o'rin raqami** bor (1, 2, 3 — oltin/kumush/
      bronza, keyingilari kulrang), fon yengil gradient, "Batafsil →" esa
      matn emas — ramkali tugma (kursor ustiga kelganda to'lib ko'karadi).
      Guruh nomi uzun bo'lsa ellipsis bilan kesiladi, karta buzilmaydi.
    - O'lchandi (390px): 3 karta, 3 o'rin raqami, 3 tugma, plita 0,
      gorizontal siljish yo'q.

56. **Dizayn Whale Payment Bot mini-ilovasidan olindi.**
    Manba: `whale-payment-bot/webapp_static/index.html` — qora-kumush palitra,
    yuqorida yengil kumush yorug'lik, shishasimon kartalar.
    - Ranglar: `--bg:#0A0A0C`, `--card:#17171B`, `--card2:#1E1E23`,
      `--line:#28282E`, `--silver:#DADDE2`, `--mut:#95979E`. Ko'k urg'u
      butunlay olib tashlandi — yashil/qizil FAQAT savdo natijasi uchun,
      shuning uchun ko'z birinchi raqamga tushadi.
    - Shriftlar: **Space Grotesk** (sarlavha, tugma, juftlik nomi),
      **Inter** (matn), **IBM Plex Mono** (barcha raqamlar, eyebrow).
    - Asosiy tugma — kumush gradient, qora matn; bosilganda `scale(.98)`.
    - `body` foni `radial-gradient(... at 50% -8%)` + `background-attachment:fixed`.
    - **Grafik ranglari ham moslashtirildi**: `chart.BG`/`stats.BG` → `#101013`,
      `GRID` → `#28282E`, `ACC` → kumush. Kichik grafik esa alohida
      `chart.CARD_BG = "#17171B"` bilan chiziladi va `.trade` foni AYNAN
      shu rang (shaffof emas) — shunda rasm chegarasi ko'rinmaydi.
      Rasm uslubi o'zgargani uchun `MINI_V` 3 ga oshirildi.
    - 3D kit va `three.js` OLINMADI: 670 KB, ustiga u Whale brendining
      belgisi — Trade Controller sahifasiga tegishli emas.
    - Savdo kartasiga ham chap chetdagi rangli chiziq qo'shildi.
    - Tor ekranlar: ≤380px da grafik 62×24 va matn 10px; ≤340px da grafik
      butunlay yashiriladi — narx va sana muhimroq.
    - O'lchandi: 390px va 360px — 10/10 grafik, kesilgan matn 0, hamma
      karta 67px, gorizontal siljish yo'q. 320px — matn to'liq, grafik yo'q.

57. **Fon qatlamlari, shaffof tugmalar, bosilish sezgisi.**
    - Tepadagi "Botni ochish" olib tashlandi — bitta sahifada bitta asosiy
      harakat yetadi, u endi faqat sahifa oxiridagi CTA blokida.
    - **Fon**: `body::before` — uchta kumush yorug'lik (tepada, chapda,
      o'ngda), 26 soniyalik `drift` animatsiyasi bilan sekin suzadi.
      `body::after` — mayin SVG shovqin (`feTurbulence`): tekis qora fonda
      gradient "chiziqlari" (banding) ko'rinmay ketadi. Ikkalasi ham
      `position:fixed`, `z-index:-1/-2`, `pointer-events:none`.
      `prefers-reduced-motion` da animatsiya o'chadi.
      Whale ilovasidagi 3D to'lqin JS+670 KB kutubxona talab qiladi;
      bu yechim faqat CSS va GPU faqat transform/opacity bilan ishlaydi.
    - **`.ghost`** — shaffof shishasimon tugma: `rgba(218,221,226,.06)` fon,
      kumush chegara, blur. Ikkilamchi harakatlar uchun ("← Barcha guruhlar",
      "Batafsil"). Asosiy kumush tugma bilan raqobat qilmaydi.
    - **Bosilish sezgisi**: `.btn:active` → `scale(.955)` + yorug'lik pasayadi,
      `.ghost:active` → `scale(.955)` + fon yorishadi, `.gcard:active` →
      `scale(.975)` + chegara kumushga o'tadi va ichidagi "Batafsil" yorishadi.

58. **Ochiq pozitsiyalar sahifada — faqat foiz, juftlik nomisiz.**
    Guruh sahifasida "Hozir ochiq" bo'limi: har bir ACTIVE pozitsiya
    "Pozitsiya N", ochilgan sanasi va JORIY foizi bilan ko'rsatiladi.
    - Tiker ATAYLAB yashiriladi: ochiq savdoning juftligi guruh a'zolarining
      haqqi, ochiq sahifada uni berish signalni tekinga berish bo'lardi.
      Foiz esa guruh hozir qanday ishlayotganini ko'rsatadi va hech narsani
      oshkor qilmaydi.
    - PENDING chiqmaydi — hali ochilmagan, joriy foizi ham yo'q.
    - Foiz `tracker.pnl_at()` bilan joriy narxdan hisoblanadi (bot ichidagi
      ayni funksiya). Sahifa 120 s keshlanadi, `last_price` esa 5 s —
      ya'ni birjaga ortiqcha yuk tushmaydi.

59. **`web_app` tugmasi GURUHDA xabarni butunlay rad etadi.**
    Guruhdagi "🏠 Bosh menyu" tugmasi bosilganda "Ishlov berishda xato"
    chiqardi. Sabab: Mini App (`WebAppInfo`) tugmasi FAQAT shaxsiy chatda
    ruxsat etilgan; guruhga yuborilsa Telegram butun xabarni
    BUTTON_TYPE_INVALID bilan rad etadi va bitta tugma tufayli MENYU
    UMUMAN ochilmaydi.
    - `main_menu_kb(uid, ws, private)` va `send_web_link` endi chat turini
      biladi: shaxsiy chatda `web_app`, guruhda oddiy `url` tugmasi
      (sahifani brauzerda ochadi, hamma joyda ishlaydi).
    - Chaqiruv joylari `update.effective_chat.type` / `q.message.chat.type`
      ni uzatadi.
    - Tekshirildi: shaxsiy chat → web_app tugma bor, url yo'q;
      guruh → web_app yo'q, url tugma bor.

60. **"🔗 Havola" tugmasi olib tashlandi.** U "🌐 Ochiq sahifa" bilan AYNI
    sahifaga olib borardi — bitta harakat uchun ikkita tugma. Endi bosh
    menyuda faqat "Ochiq sahifa". Havolani ulashish kerak bo'lsa `/sahifa`
    buyrug'i qoldi (u manzilni `<code>` ichida yuboradi, nusxalashga qulay);
    `m:weblink` ishlov beruvchisi ham saqlandi — eski xabarlardagi tugmalar
    ishlayversin.

61. **Guruh logotipi = Telegram guruh AVATARI.**
    - Rasm **bazada bayt ko'rinishida** saqlanadi (`workspaces.logo BYTEA`,
      `logo_at`). Nega `file_id` emas: veb servis ALOHIDA jarayon va unda
      `BOT_TOKEN` yo'q — `file_id` bilan rasmni yuklab ololmaydi. Bayt bazada
      tursa, veb uni to'g'ridan to'g'ri beradi va Telegram'ga umuman
      murojaat qilmaydi.
    - `bot.refresh_logo()` — `get_chat` → `photo.big_file_id` → `get_file` →
      yuklab olish → markazidan kvadrat qirqish → 256×256 PNG. Guruhda avatar
      bo'lmasa bazadagi eskisi tozalanadi.
    - Chaqiriladi: `/setup` da darhol, so'ng `logo_job` (sutkada bir marta,
      bir siklda 25 tagacha guruh — `db.logo_targets(24)`). Avatar
      o'zgartirilsa sahifada ham bir kun ichida yangilanadi.
    - Veb: `/g/<id>/logo.png` — darvoza `public_workspace()` bilan bir xil
      (yopiq guruh rasmi id taxmin qilib olinmaydi), brauzerda 1 soat
      keshlanadi. Ro'yxatda 32×32, guruh sahifasida 76×76 (telefonda 60×60).
    - **Rasm bo'lmasa** — nomning birinchi harfi bilan avatar (`.glogo.ph`,
      `.blogo.ph`), shunda kartalar bir xil ko'rinishda qoladi.
    - `requirements.txt` ga `pillow` qo'shildi: avval u faqat matplotlib
      orqali kelardi, endi kod uni to'g'ridan-to'g'ri ishlatadi.
    - Tekshirildi: kvadrat avatar → 256×256 PNG; kvadrat bo'lmagan rasm →
      qirqilib 256×256; avatarsiz guruh → baza tozalandi; Telegram xatosi →
      yiqilmaydi. Sahifada 2 ta rasm + 1 ta harf-avatar, buzuq rasm yo'q.

62. **Kompaniya aksiyalari (AAPL, TSLA, NVDA ...) — `market="stock"`.**
    - Narx manbai forex bilan AYNI: Twelve Data, ayni API kalit, ayni so'rov
      chegarasi. Shu sabab `stocks.py` o'z HTTP mijozini OCHMAYDI —
      `forex.time_series()` va `forex.price()` ni ishlatadi. Buning uchun
      forex.py ichida `klines`/`last_price` ikkiga bo'lindi: tashqi qism
      juftlikni "EUR/USD" shakliga keltiradi, ichki qism esa API bilan
      gaplashadi. Forex xatti-harakati o'zgarmadi (tekshirildi).
    - **Tiker o'zgarishsiz uzatiladi.** Forexdagi `_api_symbol` 6 belgili
      nomni ikkiga bo'ladi — aksiyada bu tikerni buzardi.
    - Tiker BITTALAB tekshiriladi (68-bandga qarang) — ro'yxat yuklab
      olinmaydi.
    - `resolve_symbol` tartibi: **kripto → forex → aksiya**. Aksiya oxirida,
      chunki bot asosan kripto uchun ishlatiladi va to'qnashuvda kripto
      ustun bo'lishi kerak. Tiker uzunligi 6 dan oshsa umuman qidirilmaydi —
      "SIGNAL" kabi tasodifiy so'zlar ro'yxatga urilmasin.
    - `normalize`: `$AAPL`, `NASDAQ:NVDA`, `tsla` → toza tiker; nuqta
      saqlanadi (BRK.B kabi sinf belgisi).
    - Bozor yopiq bo'lsa (kechasi, dam olish, bayram) Twelve Data yangi sham
      bermaydi → `time_series` bo'sh ro'yxat qaytaradi va kuzatuv keyingi
      ochilishda davom etadi. Forexdagi dam olish kuni bilan bir xil holat.
    - Belgisi: 📈 (forex 💱). SPOT SHORT ogohlantirishi endi FAQAT kriptoga
      chiqadi — forex va aksiyada short oddiy hol.
    - Tekshirildi (soxta Twelve Data): tiker aniqlash 7/7, Meksika birjasidagi
      AAPL ro'yxatga tushmadi, `/time_series` ga `NVDA` (bo'linmagan) va
      forexga `EUR/USD` ketdi, uchala moduldagi `provider("stock")` → stocks,
      `resolve_symbol(["TSLA"])` → `("TSLA","stock")`.

63. **XAUUSD (oltin) topilmasligi — `/forex_pairs` metallarni bermaydi.**
    Modul izohida "oltin/kumush kabi metallar" deb yozilgan bo'lsa ham,
    ishlab turgan serverda `XAUUSD` "topilmadi" edi: Twelve Data'ning
    `/forex_pairs` ro'yxatida metallar yo'q ekan. `/time_series` va `/price`
    esa `XAU/USD` ni bemalol qabul qiladi.
    - Yechim: `_METALS` to'plami (XAU/XAG/XPT/XPD + EUR juftliklari) ro'yxatdan
      TASHQARI tekshiriladi.
    - **Shunchaki ro'yxatga qo'shib qo'yish YETARLI EMAS edi**: reja yoki
      hudud sabab narx kelmasa, signal qabul qilinib, keyin PENDING'da qotib
      qolardi. Shu sabab `_probe()` bir marta `/price` so'raydi va javobni
      1 soat keshlaydi — narx kelmasa juftlik topilmagan hisoblanadi.
    - Tekshirildi (soxta API, metallar ro'yxatda YO'Q holatda): narx kelganda
      XAUUSD/XAGUSD topiladi va API'ga `XAU/USD` shaklida ketadi; narx
      kelmaganda topilmaydi; EURUSD ikkala holatda ham ishlayveradi; probe
      ikkinchi chaqiruvda qayta so'ramaydi.

64. **"Tahrirlash" va "Bekor qilish" rasmli ko'rikda ishlamasligi.**
    Signal ko'rigi RASM bo'lib yuboriladi (`send_final_preview`). Rasmli
    xabarda `edit_message_text` ni Telegram RAD ETADI ("there is no text in
    the message to edit") — shu sabab ikkala tugma ham "Ishlov berishda xato"
    berardi. (Ilgari ko'rik matn edi, shuning uchun ilgari ishlagan.)
    - `_edit(q, text, ...)` yordamchisi qo'shildi: rasm bo'lsa IZOH
      (`edit_message_caption`), matn bo'lsa matn tahrirlanadi; `BadRequest`
      bo'lsa oxirgi chora — yangi xabar yoziladi.
    - Ko'rik oqimidagi to'rtala joyga qo'llandi: "eskirgan", "Bekor qilindi",
      "Tahrirlash", "Ruxsat yo'q".
    - Tahrirdan keyin eski ko'rikning tugmalari olib tashlanadi: yangi ko'rik
      yuboriladi, eskisidan "Tasdiqlash" bosilsa ekrandagi rasm bilan
      yuboriladigan signal mos kelmasligi mumkin edi.
    - Tekshirildi: rasmli xabar → caption tahrirlandi; matnli → matn;
      Telegram rad etsa → yangi xabar yozildi.

65. **Rasmdan o'qish (vision) sifatini oshirish.**
    "Ko'p rasmlarni o'qiy olmayabti" muammosi bo'yicha beshta o'zgarish:
    - **Model**: `claude-sonnet-5` → **`claude-opus-5`**. Bu yerda xato narxi
      baland (noto'g'ri daraja = noto'g'ri signal), rasm esa kuniga bir necha
      marta o'qiladi — pul jihatidan farq sezilmaydi.
    - **Javob shakli**: majburiy asbob chaqirish (`tool_choice`) o'rniga
      **structured outputs** (`output_config.format` + JSON sxema). Sabab:
      majburiy asbob tanlash fikrlash bilan yaxshi birlashmaydi, fikrlash esa
      aynan grafik o'qishda (narx o'qini solishtirish, darajalarni taqqoslash)
      eng ko'p yordam beradi. Buning uchun `anthropic` 0.40 → **1.0.0**
      (Railway Python 3.13 — 1.x talabi ≥3.10, mos).
    - **Prompt qayta yozildi**: qayerga qarash (pozitsiya asbobi, matnli
      yorliqlar, gorizontal chiziqlar), ming ajratgichi tuzog'i
      ("65 000" va "65.000"), va **javob berishdan oldin mantiqiy tekshiruv**
      (LONG'da stop past, TP yuqori; SHORT'da teskari).
    - **Rasm ostidagi yozuv MASLAHAT sifatida beriladi**: to'liq signal
      sifatida o'qib bo'lmasa ham, unda ko'pincha juftlik nomi yoki tomon
      bo'ladi. Zid bo'lsa rasmga ishonish aytilgan.
    - **Javobdan keyingi tozalash (`_clean`)**: model darajani to'g'ri o'qib,
      stop bilan TP ni ALMASHTIRIB qo'yishi mumkin (ayniqsa SHORT'da). Endi
      darajalar kirish narxiga nisbatan joylashuvi bo'yicha qayta taqsimlanadi
      (geometriya yolg'on gapirmaydi) va ishonch 0.6 gacha pasaytiriladi.
      Geometriya baribir buzuq bo'lsa — modelga aynan shu xato aytilib **bir
      marta qayta so'raladi**.
    - Yonida: rasm turi baytlardan aniqlanadi (avval doim "image/jpeg" deb
      yuborilardi — fayl sifatida yuborilgan PNG'da API xato berardi), va
      grafikdagi "BINANCE:BTCUSDT.P" kabi nom nomzodlarga bo'linadi
      (`_vision_symbols`) — aks holda birja prefiksi bilan birga qidirilib
      topilmasdi.
    - Tekshirildi (mahalliy soxta API): so'rovda `claude-opus-5`, json_schema,
      to'g'ri media turi va caption maslahati bor; almashtirilgan SHORT
      darajalari qayta taqsimlandi va ishonch pasaydi; "grafik emas" javobida
      qayta so'ralmadi (1 so'rov); buzuq geometriyada qayta so'raldi (2 so'rov)
      va ogohlantirish promptga tushdi.

66. **Shaxsiy jurnalda signal KARTASI yuborilmasdi.**
    Guruhda signal tasdiqlangach karta (rasm + darajalar) guruhga post
    qilinardi; shaxsiy jurnalda esa faqat "✅ qabul qilindi" tasdig'i chiqib,
    signalning o'zi hech qayerda ko'rinmasdi. Natijada keyingi xabarlar
    (TP, stop, ±5%) javob beradigan asosiy xabar ham yo'q edi.
    - Endi karta egasining shaxsiy chatiga yuboriladi va uning `message_id`
      `signals.group_msg_id` ga saqlanadi (ustun nomi guruhdan qolgan, lekin
      bu shunchaki xabar id'si — javob o'sha chatda bo'ladi).
    - "Oddiy rejim" ochilish xabari ham shaxsiyda ishlaydi (avval faqat
      guruhga ketardi).
    - Natija va ±5% xabarlari endi shaxsiyda ham signal kartasiga JAVOB
      bo'lib keladi — guruhdagi bilan bir xil tartib.
    - Tekshirildi (haqiqiy Postgres + soxta Telegram): karta ketdi
      (`karta_xabar_id=1002`), ochilish xabari unga javob bo'ldi, TP
      yopilishi va +5% bosqichi ham javob bo'lib keldi.
    - **Kunlik hisobot (`/hisobot`) hali FAQAT guruh uchun** —
      `db.digest_workspaces()` da `type='group'` sharti bor.

67. **Kunlik hisobot shaxsiy jurnal uchun ham yoqildi.**
    `db.digest_workspaces()` dagi `type='group'` sharti olib tashlandi:
    endi guruh ham, shaxsiy jurnal ham qamrab olinadi. `digest_job` hisobotni
    guruh chatiga yoki egasining shaxsiy chatiga yuboradi; `/hisobot`
    buyrug'idagi "shaxsiy jurnal uchun mavjud emas" to'sig'i ham olib
    tashlandi, matnlar workspace turiga qarab yoziladi.
    `digest_last` himoyasi o'zgarmadi — kuniga bir marta.
    Tekshirildi: ikkala workspace ham ro'yxatga tushdi, hisobot ikkalasiga
    ham ketdi (guruh chatiga va shaxsiy chatga), ikkinchi aylanishda
    takrorlanmadi.

68. **Aksiya ro'yxatini yuklab olish ISHLAMADI — bittalab tekshirishga o'tildi.**
    Ishlab turgan serverda hech bir tiker topilmasdi va bot "qotib qolardi".
    Log: `Aksiyalar ro'yxati olinmadi` + `httpx.ReadTimeout`. Sabab:
    `/stocks?country=United States` javobi bir necha megabayt — 15 soniyalik
    chegaraga sig'maydi. Ro'yxat DOIM bo'sh qolar, har bir tiker esa o'sha 15
    soniyani kutardi.
    - Endi `/price?symbol=TSLA` so'raladi: javob bir necha bayt va bir yo'la
      IKKI savolga javob beradi — tiker bormi VA shu rejada narx keladimi.
      Ikkinchisi muhim: narx kelmasa signal qabul qilinib, keyin PENDING'da
      qotib qolardi (metallardagi bilan bir xil mantiq, 63-band).
    - Kesh: topilgani 24 soat, topilmagani 1 soat. Tarmoq xatosi
      KESHLANMAYDI — vaqtinchalik uzilish tikerni bir soatga "yo'q" qilib
      qo'ymasin.
    - `resolve_symbol` da aksiya bosqichi FAQAT dastlabki 2 nomzodni sinaydi:
      bu tarmoq so'rovi (kripto/forex esa keshdagi ro'yxatda qidiruv), bepul
      reja esa daqiqasiga 8 so'rov beradi.
    - 6 belgidan uzun so'z umuman so'ralmaydi.
    - Tekshirildi: DOCU, docu, CRCL, crcl, tsla, $AAPL, NASDAQ:TSLA — hammasi
      topildi; uzun so'zlar tarmoqqa chiqmadi; ikkinchi chaqiruvda 0 so'rov;
      olti nomzodli xabarda atigi 2 so'rov.

69. **Uzoq ishda "yozmoqda…" ko'rsatkichi (`busy`).**
    Ba'zi javoblar 5-7 soniya kechikardi (juftlik tekshiruvi tarmoqqa
    chiqadi) va foydalanuvchi bot ishlamayapti deb o'ylardi.
    - `busy(bot, chat_id, note=None, after=1.2)` — async kontekst menejer,
      IKKI bosqichli:
      1. darhol Telegram'ning "yozmoqda…" belgisi (u ~5 soniya turadi,
         shuning uchun 4 soniyada bir yangilanadi);
      2. ish `after` dan cho'zilsa — matnli xabar ("🔎 Juftlikni
         tekshiryapman…"), va u ish tugagach **o'chiriladi**.
      Shu sabab tez javoblarda chat toza qoladi, sekinlarida esa nima
      bo'layotgani ko'rinadi.
    - Sikl qadami 0.25 s, lekin tarmoqqa 4 soniyada bir marta chiqadi.
      **Avval qadam ham 4 soniya edi va 2.5 soniyalik ishda xabar umuman
      chiqmasdi** — buni sinov ochib berdi.
    - Ko'rsatkichdagi har qanday Telegram xatosi yutiladi: bu faqat
      ko'rsatkich, asosiy ishga xalaqit bermasligi kerak. Ish istisno bilan
      tugasa ham xabar o'chiriladi (`finally`).
    - Qo'llangan joylar: sehrgar juftlik qadami, matn/rasm signal ko'rigi,
      rasmdan o'qish, menyudagi Statistika / Juftliklar / Ochiq signallar,
      `/stats`, `/open`, `/equity`.
    - Tekshirildi: 0.3 s → faqat "yozmoqda"; 2.5 s → xabar chiqdi va o'chdi;
      9 s → belgi 3 marta yangilandi, xabar bitta; xato bo'lsa ham tozalandi.

70. **News Trade AI — bozorni qimirlatadigan yangiliklarni avtomatik topib,
    alohida kanalga jonli grafik bilan joylash (1-bosqich: faqat SEC).**
    Foydalanuvchi "NewsTrade.AI" kanalining formatini ko'rsatdi: tanga+%
    sarlavha, shamlar grafigi + "News" belgisi, AI xulosa, vaqt o'tishi
    bilan tahrirlanadigan xabar. `NEWS_CHANNEL_ID` bo'sh bo'lsa butun
    funksiya jimgina o'chiq (mavjud ixtiyoriy-funksiya andozasi).
    - Yangi modullar: `news.py` (SEC EDGAR full-text qidiruv —
      `efts.sec.gov`, rasmiy, bepul, kalitsiz; Telegram'ga bog'liq emas),
      `newsai.py` (`vision.py` andozasida, lekin matn uchun — tarjima/
      qisqa xulosa/"bu bozorni qimirlatadimi" filtri/tiker taxmini).
    - Unlock kalendari va cryptocurrencyalerting.com (listing/delisting)
      ATAYLAB ta'sirlanmagan: unlock manbai (DefiLlama Pro $300/oy yoki
      GitHub'dagi emissions-adapters skaneri) hali tanlanmagan;
      listing/delisting bepul rejasi webhook bermaydi (faqat Trader
      $19.99/oy+dan), foydalanuvchi avval bepul rejani sinab ko'rishni
      tanladi — botning o'z kodi bilan ulanmagan, xizmatning o'z Telegram
      integratsiyasidan foydalaniladi.
    - `chart.py`: `_render()`ga TEGILMADI (entry/sl/tps u yerda majburiy,
      "ixtiyoriy" qilish mavjud signal grafiklarini buzish xavfi edi).
      Shamlar chizish qismi `_draw_candles()`ga ajratilib, ham `_render()`,
      ham yangi `news_chart()`da ishlatiladi. `news_chart()` — Entry/SL/TP
      yo'q, faqat "News" vertikal chizig'i + nuqta va sarlavhada joriy %.
      **Birinchi urinishda foiz sarlavha yoniga belgilar soni bo'yicha
      taxmin qilingan joyga qo'yilgan edi — matn ustma-ust tushib qoldi**
      (proporsional shrift monospace emas). `_render()`dagi pnl kabi
      o'ng burchakka (`ha="right"`) ko'chirildi — aniq ishladi.
    - `db.py`: `news_events` — GLOBAL jadval (`required_channels` kabi,
      workspace_id yo'q). `external_key UNIQUE` — bir xil hodisa ikki
      marta post qilinmasin (SEC accession number). `posted` — kelajakda
      webhook manbalari (masalan listing) `FALSE` bilan yozib qo'yishi,
      `news_scan_job` esa navbatdagi ishlanmagan qatorni topishi uchun
      (hozir faqat SEC bor, u o'zi darhol `TRUE` bilan yaratadi).
    - `bot.py`: `news_scan_job` (90s) — SEC skanerdan kelgan har hodisani
      AI tahlildan o'tkazadi. **Market-moving bo'lmagan yoki tiker
      topilmagan hodisalar HAM bazaga yoziladi** (postlanmasa ham) — aks
      holda keyingi skaner siklida xuddi shu hodisa qayta topilib, Claude
      bekorga qayta chaqirilardi.
    - Jonli yangilanish (`_live_update`) — `job_queue` emas, alohida
      `asyncio.create_task`: bitta HODISAGA tegishli, chegaralangan
      davomiylik (`NEWS_LIVE_MINUTES`, standart 20 daq). Har
      `NEWS_REFRESH_SECONDS` (standart 4s) qayta chiziladi va
      `edit_message_media` bilan yangilanadi. **Umumiy tezlik cheklovi**
      (`_paced_media_edit`, global lock + oxirgi tahrirlash vaqti,
      `NEWS_MIN_EDIT_GAP`): bir nechta hodisa parallel jonli bo'lsa ham
      Telegram flood-control'ga urilmaydi — bitta hodisa yolg'iz bo'lsa
      amalda 3-4s bilan yangilanadi, bir nechtasi bo'lsa avtomatik
      sekinlashadi. `RetryAfter` kelsa shuncha kutib, KEYINGI siklda
      davom etadi (darhol qayta urinmaydi, sikl o'zi qayta chaqiradi).
    - `news_idx` (demak "kirish" narxi) `event_at`dan hisoblanadi va HAR
      chaqiriqda bir xil qoladi (start_ms/event_ms o'zgarmas) — shuning
      uchun % butun jonli oyna davomida bitta ONdan, barqaror hisoblanadi.
    - Tekshirildi: to'liq zanjir (SEC → AI → resolve → grafik → post)
      mock bilan — yangi hodisa postlanadi, takroriy hodisa Claude'ni
      QAYTA CHAQIRMAYDI (dedup DB darajasida), rutin hodisa postlanmay
      lekin yozilib qo'yiladi, `NEWS_CHANNEL_ID` bo'sh bo'lsa job hech
      narsa qilmaydi. `_live_update`: yolg'iz holatda davriy tahrirlash,
      ikkita parallel hodisada umumiy tezlik cheklovi ushlab turildi,
      `RetryAfter`da yiqilmadi. `test_tracker.py` 9/9 — o'zgarmadi.

71. **Iqtisodiy taqvim — AQSH makro yangiliklari (`econcalendar.py`).**
    Har kuni `ECON_DIGEST_HOUR`da (standart 12:00, mahalliy vaqt) kunlik
    ro'yxat, har hodisadan `ECON_REMIND_MINUTES` (standart 15) oldin
    eslatma — News Trade AI bilan bir xil `NEWS_CHANNEL_ID` kanaliga.
    - Manba: Forex Factory'ning ochiq, kalitsiz JSON eksporti
      (`nfs.faireconomy.media/ff_calendar_thisweek.json`) — ko'plab MT4/5
      indikatorlari shundan foydalanadi, lekin RASMIY EMAS. Shu sabab
      hamma maydon `.get()` bilan, keng `try/except` bilan o'qiladi.
      Manba o'zi 5 daqiqada 2 so'rovga cheklagan — natija 30 daqiqa
      keshlanadi (`_econ_events_cached`), bo'sh javob ESKI keshni
      o'chirmaydi (vaqtincha uzilish eslatmalarni butunlay
      to'xtatmasin).
    - Faqat `country=="USD"` va `impact` "High"/"Medium" (foydalanuvchi
      "faqat AQSH" dedi; "Low" va bayramlar chiqarib tashlanadi — PMI,
      iste'molchi ishonchi kabi ko'p e'tiborli hodisalar odatda "Medium"
      bo'lgani uchun faqat "High" bilan chegaralanmadi).
    - **Bir xil vaqtdagi hodisalar BITTA eslatma xabarida birlashadi**
      (masalan ikkita PMI bir vaqtda chiqsa) — foydalanuvchi ko'rsatgan
      namuna shunday edi. `due: dict[when, list[hodisa]]` bilan guruhlanadi.
    - Dedup — `news_events`ga o'xshamaydi (u yerda UNIQUE tashqi kalit),
      bu yerda alohida GLOBAL jadval `econ_calendar_state(kind, event_key)`
      — `kind='digest'` uchun kalit `YYYY-MM-DD`, `kind='reminder'` uchun
      hodisa vaqtining ISO satri. `digest_job`dagi kabi: kun/hodisa AVVAL
      belgilanadi, keyin yuboriladi — yuborish yiqilsa ham qayta-qayta
      urinib bezovta qilmaydi.
    - Tekshirildi (mock): digest bir marta (2-o'tishda 0 xabar), bir xil
      vaqtdagi ikkita hodisa BITTA guruh xabarida, 15 daqiqadan uzoqroq
      hodisa hali chiqarilmagan, `NEWS_CHANNEL_ID` bo'sh bo'lsa job hech
      narsa qilmaydi. `test_tracker.py` 9/9 — o'zgarmadi.

72. **Hajm portlashi (surge) — uzoq pasaygan, keyin hajmi keskin oshgan
    tangalarni topib, CryptoPanic'dan sababini qidirish.**
    Foydalanuvchi: "uzoq vaqtdan beri pasayib kelgan token birdaniga
    savdo hajmi oshib ketishi va u bilan bog'liq yangilikni real vaqtda
    qo'shsak-chi". Binance emas, **MEXC**da qolindi — Binance Futures
    Railway hududini 451 bilan bloklagan (loyiha shu sabab MEXC'ga
    o'tgan), va aynan shu funksiya uchun MEXC'da kichik tangalar ko'proq.
    - **Sovuq boshlanish ochiq aytilgan**: "portladimi yo'qmi"ni bilish
      uchun bot O'ZI hajm tarixini yig'ib borishi kerak (`volume_snapshots`,
      har `SURGE_SNAPSHOT_HOURS` — standart 4 soat). Bot yangi ishga
      tushgan kuni HECH NARSA aniqlanmaydi — bu kutilgan holat, xato emas.
    - `exchange.ticker_24hr()` — MEXC'ning BITTA so'rovi BARCHA USDT
      juftliklarining 24 soatlik hajmini beradi (minglab alohida so'rov
      o'rniga). `db.volume_surge_candidates()` — bitta SQL bilan "oxirgi
      hajm > bazaviy o'rtacha × multiplier" bo'lgan barcha nomzodlarni
      qaytaradi (har juftlik uchun alohida so'rov emas).
    - **Ikki bosqichli tekshiruv**: (1) hajm nomzodi arzon SQL so'rov bilan
      topiladi, (2) FAQAT nomzodlar uchun kunlik shamlar so'raladi (`exchange.
      klines(tf="1d")`) — uzoq muddatli pasayish (`SURGE_DECLINE_PCT`,
      standart -25%/`SURGE_DECLINE_DAYS` kunda) TASDIQLANMASA (masalan bu
      oddiy davom etayotgan o'sish edi) — post qilinmaydi VA bazaga
      yozilmaydi (keyingi siklda yangi ma'lumot bilan qayta baholanishi
      mumkin — `news_events.external_key` UNIQUE bilan dedup faqat
      POST QILINGANDA ishga tushadi).
    - `cryptonews.py` — CryptoPanic (`?currencies=TICKER`, bepul token,
      `vision.py`/`news.py` andozasida ixtiyoriy). **Yangilik topilmasa
      ham post ketadi** ("aniq sabab topilmadi — spekulyatsiya bo'lishi
      mumkin") — kichik tanga portlashining aksariyati haqiqatan
      yangiliksiz bo'ladi, bu botning KAMCHILIGI emas.
    - `chart.news_chart()`ga `label` parametri qo'shildi ("News" ->
      surge uchun "Portlash"); `_news_render()`/`_live_update()`ga
      `tf`/`before_ms`/`label` — SEC standart qiymatlarda (1m, 60 daqiqa,
      "News") ISHLAYVERADI, surge esa BOSHQA oyna bilan (1h, 4 kun oldin,
      "Portlash") XUDDI SHU funksiyalarni qayta ishlatadi. `before_ms`
      ataylab `_news_render`dagi `limit=200` chegarasidan ANCHA past
      (4 kun = 96 sham) — aks holda so'ralgan oyna limitga sig'may,
      "hozirgi" sham o'rniga eski shamda to'xtab qolardi.
    - Tekshirildi (mock): to'liq zanjir (nomzod → pasayish tasdig'i →
      CryptoPanic → grafik → post) ishladi; bir xil tanga/kun QAYTA
      postlanmadi; pasayish tasdiqlanmasa POST HAM, BAZA YOZUVI HAM
      bo'lmadi; yangilik topilmasa ham "spekulyatsiya" matni bilan
      post ketdi. `volume_snapshot_job`/`surge_scan_job` tashqi
      qatlamlari va `NEWS_CHANNEL_ID` bo'sh holati alohida tekshirildi.
      `test_tracker.py` 9/9 — o'zgarmadi.

73. **News Trade AI/surge postlari ostida tugmalar: MEXC referal havolasi
    + tikersiz "Jurnalga kiritish".**
    - **"💹 Savdo qilish"** — `/refhavola` bilan admin belgilagan MEXC
      REFERAL havolasi (Railway o'zgaruvchisi emas — `bot_settings`
      jadvalida, qayta deploy qilmasdan o'zgartirilishi uchun). Havolada
      `{symbol}` bo'lsa `BAZA_QUOTE` shaklidagi juftlik bilan (masalan
      `BTC_USDT` — MEXC URL formati `BTCUSDT` emas, orada `_` talab
      qiladi) almashtiriladi. **Belgilanmagan bo'lsa tugma UMUMAN
      chiqmaydi** — referalsiz oddiy havola bexosdan postlanib qolmasin
      (foydalanuvchi ataylab shunday so'radi: "referal havola bo'lsin").
    - **"📝 Jurnalga kiritish"** — `https://t.me/<bot>?start=journal_<SYMBOL>`
      deep-link. Muhim arxitektura qarori: **wizard'ning `ConversationHandler`
      holat mashinasiga TEGILMADI** — `/start` conversation'ning
      `entry_points`ida emas (alohida `CommandHandler`), shuning uchun
      `cmd_start`dan to'g'ridan-to'g'ri biror `WIZ_*` holatiga "sakrash"
      ISHLAMAYDI (foydalanuvchi keyingi bosgan tugmasi hech qanday
      handler'ga to'g'ri kelmay, "o'lik tugma" bo'lib qolardi — bu
      loyihalash bosqichida aniqlanib, ataylab bu yo'ldan qaytildi).
      Buning o'rniga: mavjud "bitta xabar" erkin-matn yo'li (`parsing.parse`)
      qayta ishlatildi — `AWAITING_JOURNAL_SYMBOL[uid] = (symbol, ws_id)`
      o'rnatiladi, `on_text_signal` buni EDIT/ALLOC kabi boshqa AWAITING_*
      bilan bir qatorda tekshiradi, foydalanuvchi yozgan TIKERSIZ matnga
      symbol OLDIGA QO'SHIB (`parsing.parse(f"{symbol} {text}")`)
      beriladi — `parsing.py`ga sira tegilmadi. `show_preview()` baribir
      `resolve_symbol()`ni o'zi qayta chaqiradi, shuning uchun bu yetarli.
    - `/start journal_<SYMBOL>` — shaxsiy jurnalga (`get_or_create_personal_workspace`)
      yo'naltiriladi, guruhga emas (bu ommaviy kanal postidan kelgan
      shaxsiy harakat). Tiker resolve bo'lmasa AWAITING o'rnatilmaydi.
      `/bekor` `AWAITING_JOURNAL_SYMBOL`ni ham tozalaydi (boshqa AWAITING_*
      bilan bir xil ro'yxatda).
    - Yangi `bot_settings(key, value)` GLOBAL jadval — bitta qiymatli
      sozlamalar uchun qayta ishlatiladigan andoza (birinchi foydalanuvchisi
      `mexc_ref_url`, kelajakdagi shunga o'xshash sozlamalar ham shu
      jadvalga yozilishi mumkin).
    - Tekshirildi (mock): `_signal_buttons` — referal yo'q/bor/`{symbol}`
      almashtirish/bot_username yo'q holatlari; to'liq zanjir — deep-link
      → AWAITING → noto'g'ri matn (holat SAQLANADI) → to'g'ri tikersiz
      matn → `show_preview` chaqirilib PENDING'ga yoziladi (symbol/market
      to'g'ri aniqlangan) → noto'g'ri tiker bilan AWAITING o'rnatilmaydi.
      `test_tracker.py` 9/9 — o'zgarmadi.

74. **`/charttest`ning chalg'ituvchi xatosi va jonli grafikda tugmalar
    yo'qolib qolishi tuzatildi; News Trade AI aksiyalar (stock) bilan
    bog'liq yangiliklarni ham qamrab oldi.**
    - Railway logida `/charttest sol` bitta martalik `httpx.ReadTimeout`
      (`telegram.error.TimedOut`) tufayli muvaffaqiyatsiz bo'lgan, lekin
      xabar "Kanalga postlab bo'lmadi (bot admin emasmi?)" deb ruxsat
      xatosidek ko'rsatgan — chalg'ituvchi. `TimedOut`/`NetworkError`
      endi alohida ushlanadi, aniq "tarmoq vaqtincha javob bermadi, qayta
      urinib ko'ring" xabari bilan.
    - **Jonli grafik tugmalari yo'qolib qolishi**: `edit_message_media`ga
      `reply_markup` uzatilmasa, Telegram MAVJUD klaviaturani o'chirib
      tashlar ekan (`editMessageCaption`dan farqli — u yerda tegilmagan
      maydon saqlanib qoladi, `edit_message_media`da esa YO'Q). `_paced_media_edit`/
      `_live_update` endi `reply_markup` qabul qiladi va uni har bir
      tahrirlashda qayta uzatadi — barcha uchta chaqiruv joyida (SEC
      yangilik, hajm portlashi, `/charttest`).
    - **Aksiya (stock) yangiliklari**: `news.py`dagi `SEC_KEYWORDS`
      avval FAQAT kripto iboralarini o'z ichiga olardi (`cryptocurrency`,
      `digital asset`). Qo'shimcha `SEC_STOCK_KEYWORDS` — aksiyaga katta
      ta'sir qiladigan 8-K "Item" turlariga mos iboralar (bankrotlik —
      "chapter 11"/"going concern", birjadan chiqarish — "notice of
      delisting", hisobotni qayta ko'rib chiqish — "restatement...",
      yirik bitim — "merger agreement"/"definitive agreement to acquire",
      moliyaviy majburiyatni bajarmaslik — "event of default"). Boshqa
      HECH NARSA o'zgartirilmadi — pastdagi butun quvur (`newsai.analyze`,
      `_resolve_news_symbol`, `tracker.provider(market)` orqali
      `stocks.klines`, `chart.news_chart`) ALLAQACHON market-agnostik
      edi (`NEWS_MARKETS = (("crypto", exchange), ("stock", stocks),
      ("forex", forex))` — oldingi bosqichda tayyor bo'lgan), shuning
      uchun yagona kerakli o'zgarish qidiruv kalit so'zlarini kengaytirish
      bo'ldi. Railway `TWELVE_DATA_API_KEY` productionda ALLAQACHON
      sozlangan (tekshirildi) — aksiya narx ma'lumoti ishlab turibdi.
    - Tekshirildi (mock, real Postgres bilan): soxta SEC hodisasi
      ("Boeing... chapter 11") → `newsai.analyze` mock (symbol_hint="BA")
      → `exchange.resolve` muvaffaqiyatsiz → `stocks.resolve` muvaffaqiyatli
      → `stocks.klines` mock → grafik bilan post, bazada `market='stock'`,
      `symbol='BA'`. `test_tracker.py` 9/9 — o'zgarmadi.
    - **`/charttest` ham kriptoga cheklanmasin deb kengaytirildi**:
      foydalanuvchi `/charttest TSLA` sinab ko'rganda avvalgi versiya
      faqat `exchange.resolve` (MEXC)ni chaqirardi va "Tiker MEXC'da
      topilmadi: TSLA" deb chalg'ituvchi javob berardi — aslida TSLA
      MEXC'da yo'q, lekin aksiya sifatida ishlashi kerak edi. Endi
      `cmd_charttest` xuddi haqiqiy yangilik pipeline'i ishlatadigan
      `_resolve_news_symbol()` orqali kripto→aksiya→forex bo'ylab
      qidiradi. Market kripto bo'lmasa (aksiya/forex bozori yopiq
      bo'lishi mumkin — kecha/dam olish kuni) `tf`/`before_ms` ham
      `surge_scan_job`dagidek kengroq oynaga (1h, 4 kun) o'tkaziladi,
      aks holda oxirgi 60 daqiqada hech qanday 1m sham topilmasdi.
      Tekshirildi (mock): `/charttest TSLA` → `stocks.resolve` orqali
      topildi, `tf="1h"` bilan chaqirildi, bazada `market='stock'`
      yozildi; topilmaydigan tiker bilan aniq xato xabari qaytdi.

75. **Barcha grafiklarga (signal, News Trade AI, /charttest) doimiy
    Anchored Volume Profile qo'shildi.**
    - Foydalanuvchi TradingView'dan misol rasm yubordi: shamlardan keyin
      bo'sh joy, so'ng grafik pane'ning O'NG CHEKKASIGA tirab, ICHKARIGA
      qarab o'sadigan (kattaroq hajm — uzunroq ustun) gorizontal ustunlar
      zonasi — anchor nuqtadan (o'sha rasmda "NEWS") buyon narx darajalari
      bo'yicha hajm taqsimoti. Aynan shu format takrorlandi.
    - **Hajm ma'lumoti yo'q edi**: `exchange.Candle`/`forex.Candle`da
      (`stocks.Candle = forex.Candle`) `volume` maydoni umuman yo'q edi.
      Ikkalasiga ham `volume: float = 0.0` default bilan qo'shildi (eski
      pozitsion `Candle(...)` chaqiruvlari — testlarda, `tracker.py`da
      ham — buzilmadi). `exchange.klines()` MEXC kline massividan `k[5]`ni
      o'qiydi; `forex.time_series()` Twelve Data javobidagi `"volume"`
      kalitini (bor bo'lsa) o'qiydi — YO'Q bo'lsa (forex — markazlashtirilmagan
      bozor, ko'pincha hajm yo'q) `0.0`, AVP shunda shunchaki chizilmaydi
      (yolg'on "hajm 0" ko'rsatishdan ko'ra to'g'rirog'i).
    - **`chart.py`**: yangi umumiy `_draw_anchored_vp(ax, candles, anchor_idx,
      lo, hi, vp_left, vp_right)` — `anchor_idx`dan OXIRIGACHA bo'lgan
      shamlarning hajmini 60 ta narx-bin'ga taqsimlaydi, har bir bin uchun
      `vp_right` chekkasiga tirab, ICHKARIGA (`vp_left` tomon) o'sadigan
      `barh` chizadi; uzunlik VA shaffoflik (alpha) ikkalasi ham nisbiy
      hajmga qarab o'zgaradi (ko'proq savdo qilingan narx — uzunroq VA
      yorqinroq). Yangi `VP_COLOR` (oltin/amber) — shamlardan (yashil/
      qizil) va ACC (kumush, Entry chizig'i)dan ANIQ ajralib turishi uchun.
      `_render()`/`news_chart()` ikkalasida ham `right_pad`dan KEYIN,
      ALOHIDA doimiy zona sifatida (`vp_width`, "chartni o'rtaroqqa surish"
      — bo'sh joy avvalgidan bir oz qisqartirilib, o'rniga shu zona
      qo'shildi, natijada grafik butunligi to'liqroq/markazlashganroq
      ko'rinadi). Daraja yorliqlari (`Entry`/`SL`/`TP`) endi `gap_end`ga
      (VP zonasidan OLDIN) bog'langan — avval ular `x_max`ga bog'liq edi,
      VP zonasi qo'shilgach ular VP ustiga tushib qolardi.
    - **Anchor nuqtasi grafik turiga qarab**: `news_chart()` — `news_idx`
      (News/Portlash belgisi, allaqachon bor edi). `signal_chart()` —
      YANGI hisoblanadigan `entry_idx` (kirish shami, `exit_idx` qanday
      topilsa xuddi shunday — `opened_at`ga eng yaqin `close_ms`).
      `setup_chart()` (hali OCHILMAGAN signal — kirish shami yo'q) — anchor
      berilmaydi, `_render()` ichida `0`ga (butun ko'rinadigan oyna) tushadi.
      `mini_chart()`ga ATAYLAB TEGILMADI — bu sham chizmaydi, faqat kichik
      chiziq (320×110, ro'yxat kartochkasi uchun soddalashtirilgan grafik,
      docstring'ida "o'q ham, yozuv ham yo'q" deb ATAYLAB loyihalangan) —
      AVP tushunchasi bu yerda strukturaviy jihatdan qo'llanmaydi.
    - Tekshirildi: sun'iy shamlar (tasodifiy narx + tanlangan narx
      zonalarida 3x ko'proq hajm) bilan haqiqiy PNG chizildi va vizual
      ko'zdan kechirildi — `news_chart()` va `_render()` (Entry/SL/TP/
      Chiqish bilan) ikkalasida ham VP zonasi to'g'ri joyda, yorliqlar
      VP bilan ustma-ust tushmadi, "node" (ko'p savdo qilingan narx)
      joylarida ustunlar aniq uzunroq/yorqinroq chiqdi — TradingView
      namunasiga o'xshash natija. `_process_news_event`/`_process_surge_candidate`/
      `/charttest` to'liq zanjirlari (avvalgi bosqichlarda yozilgan mock
      skriptlar) qayta ishga tushirilib tekshirildi — buzilish yo'q.
    - **DARHOL TUZATILDI (foydalanuvchi productionda skrinshot yubordi)**:
      dastlabki versiya profilni FAQAT anchor nuqtasidan (News/Portlash/
      Entry) OXIRIGACHA hisoblardi — "haqiqiy Anchored VP" semantikasi.
      Amalda muammoli chiqdi: yangi post qilingan `/charttest`/News Trade AI
      xabarida anchordan keyin hali 1-2 ta sham bo'lgani uchun profil
      deyarli bo'sh/yupqa ko'rinardi ("nega bunaqa volume kam?").
      Foydalanuvchi "avvalgi charti volumesini ham olish kerak" dedi —
      shuning uchun `_draw_anchored_vp` → `_draw_volume_profile`ga
      o'zgartirildi: endi ANCHORDAN QAT'IY NAZAR, GRAFIKDA KO'RINAYOTGAN
      BARCHA shamlarning hajmi hisoblanadi (haqiqiy "Anchored" emas,
      "Visible Range Volume Profile"ga yaqinroq). `_render()`dagi
      `entry_idx` parametri va `signal_chart()`dagi hisoblash shu bilan
      ORTIQCHA bo'lib qoldi — OLIB TASHLANDI (o'lik kod qoldirilmadi).
      Tekshirildi: sun'iy stsenariy (60 sham anchordan OLDIN, FAQAT 2 ta
      KEYIN — aynan foydalanuvchi skrinshotidagi holat) bilan PNG qayta
      chizildi — profil endi to'liq/boy chiqdi, aniq "node"lar ko'rinadi.
      `test_tracker.py` 9/9 — o'zgarmadi.

76. **Signal grafigi (`_render()`) — "pozitsiya izi" uslubi, qisqa
    ikonka-yorliqlar, kattaroq bo'sh joy.**
    - Foydalanuvchi productionda TLMUSDT signal grafigi skrinshotini
      yubordi: "Entry 0.00157" kabi yorliqlar shamlar ustiga tushib,
      "chartga aralashib ketyabti" (aralashib/xalaqit berib). Ikkinchi
      referens sifatida boshqa botning dizaynini ko'rsatdi — so'zsiz,
      faqat kirish/chiqish nuqtalarida ikonka (uchburchak) belgilar,
      shamlar ustida to'g'ridan-to'g'ri.
    - **Yorliqlar qisqartirildi, ikonkaga almashtirildi** (foydalanuvchi
      "so'zlar o'rniga ikonkalar bo'lsa ham roziman" dedi): "Entry X" →
      "● X", "SL X" → "✕ X", "TPn X" → "▲n X" — matplotlib STANDART
      shrifti (DejaVu Sans) qo'llab-quvvatlaydigan oddiy geometrik
      belgilar ishlatildi (emoji EMAS — 🎯🛑 kabi rangli emoji matplotlib
      standart renderida ko'pincha "bo'sh katakcha" bo'lib chiqadi,
      shrift qo'llab-quvvatlamasa).
    - **Bo'sh joy kattalashtirildi** (`right_pad`: `len(candles)*0.10` →
      `*0.45`, ham `_render()`da ham `news_chart()`da) — foydalanuvchi
      "chart yana ham orqaroqqa surish kerak, hozirgi shamni ramka
      markaziga chiqarish kerak" dedi. Natijada oxirgi/joriy sham ramka
      markaziga ANCHA yaqinroq chiqadi, yorliqlar esa keng bo'sh joyda
      shamlarga tegmasdan joylashadi.
    - **"Pozitsiya izi" (position trace)**: YOPILGAN savdolarda (`entry_idx`
      ma'lum bo'lganda — `signal_chart()` `opened_at`dan hisoblaydi, xuddi
      `exit_idx` qanday topilsa shunday) kirish endi BUTUN KENGLIKDAGI
      chiziq+yorliq EMAS — aynan o'sha shamning USTIGA yo'nalishga mos
      uchburchak belgi qo'yiladi (LONG — "^" yuqoriga, SHORT — "v" pastga;
      chiqish belgisi teskari yo'nalishda, xuddi shu andozada, allaqachon
      bor edi). Natijada kirish→chiqish "iz"i shamlar ustida ko'rinadi —
      referens dizaynga o'xshash. Hali OCHILMAGAN signalda (`setup_chart`,
      `entry_idx=None`) — kirish shami yo'q, shuning uchun avvalgidek
      butun kenglikdagi chiziq+qisqa yorliq qoladi (yagona mantiqiy variant).
      SL/TP chiziqlari HAR IKKALA holatda ham qoladi (ochiq/yopiq) — bular
      rejalashtirilgan darajalar, savdo holatidan qat'iy nazar foydali.
    - Chiqish annotatsiyasidan ham "Chiqish" so'zi olib tashlandi — endi
      faqat narx+foiz (masalan "518  (+6.80%)").
    - Tekshirildi: uchta stsenariy (yopilgan savdo — kirish/chiqish
      uchburchaklar bilan, hali ochilmagan — kirish chizig'i bilan,
      news_chart) uchun haqiqiy PNG chizildi va vizual ko'zdan kechirildi —
      yorliqlar endi shamlardan aniq ajratilgan, joriy sham markazga
      yaqinroq, uchburchak belgilar to'g'ri yo'nalish va joyda chiqdi.
      `bot.py` `chart.signal_chart()`/`setup_chart()`/`news_chart()`ni
      FAQAT yuqori darajadagi funksiyalar orqali chaqiradi (`_render()`ga
      to'g'ridan-to'g'ri murojaat qilmaydi) — imzo o'zgarishi `bot.py`ga
      butunlay ta'sir qilmadi. `test_tracker.py` 9/9 — o'zgarmadi.

77. **Bosh menyuga "News Trade AI" tugmasi qo'shildi.**
    - `main_menu_kb()` — Statistika/Ochiq signallar qatoridan keyin, `url=
      f"https://t.me/{NEWS_CHANNEL_USERNAME}"` bilan URL tugma (channel
      havolasi to'g'ridan-to'g'ri, callback emas — Telegram kanalni ICHKI
      menyuda ocha olmaydi). Boshqa News Trade AI qismlari bilan bir xil
      andoza: `config.NEWS_CHANNEL_ID` bo'sh bo'lsa tugma UMUMAN chiqmaydi
      (funksiya o'chiq bo'lsa reklama ham chiqmasin). Havola qattiq yozilgan
      (mexc_ref_url kabi `bot_settings`ga chiqarilmadi) — sabab: bu referal/
      pul havolasi emas, botning o'z kanal identifikatori, tez-tez
      o'zgarmaydi (mexc_ref_url esa foydalanuvchi tez-tez yangilashi mumkin
      bo'lgan tashqi referal
      havolasi, shuning uchun u admin buyruq bilan sozlanadigan qilingan edi).

78. **News Trade AI/surge/`/charttest` postlariga "↗️ Do'stlarga yuborish"
    tugmasi qo'shildi.**
    - Telegram'ning RASMIY "share" chuqur-havolasidan foydalanildi:
      `https://t.me/share/url?url=<postning ochiq havolasi>` — bosilganda
      Telegram o'zi ICHKI chat-tanlash oynasini ochadi, foydalanuvchi
      istalgan do'stiga/guruhga OLDINGA yuboradi. Botda HECH QANDAY
      qo'shimcha logika (forward buyrug'i, inline mode va h.k.) YOZILMADI —
      bu to'liq Telegram'ning tayyor mexanizmi, faqat to'g'ri havola
      qurish kifoya.
    - **Arxitekturaviy qiyinchilik**: postning ochiq havolasi
      (`t.me/<kanal>/<message_id>`) `message_id`ga muhtoj, u esa faqat
      `send_photo`/`send_message` QAYTARGANDAN keyin ma'lum bo'ladi —
      ya'ni boshidanoq (`reply_markup=` bilan birga yuborishda) bu
      tugmani qo'sha olmaymiz. Yechim: yangi `_add_share_button(bot_,
      chat_id, message_id, buttons)` — post yuborilgach DARHOL
      chaqiriladi, mavjud tugmalarga ("Savdo qilish"/"Jurnalga kiritish")
      yangisini qo'shib, `edit_message_reply_markup` bilan xabarni
      tahrirlaydi (foydalanuvchi buni sezmaydi — bir necha millisoniya).
      Barcha uchta postlash joyida (`_process_news_event`,
      `_process_surge_candidate`, `cmd_charttest`) ishlatiladi; qaytgan
      YANGILANGAN `buttons` keyin `_live_update()`ga `reply_markup=`
      sifatida uzatiladi — aks holda birinchi jonli tahrirlashda
      "Do'stlarga yuborish" tugmasi yo'qolib qolardi (73-bandda
      hujjatlashtirilgan `edit_message_media` xatti-harakati bilan bir xil
      sabab).
    - Yangi `NEWS_CHANNEL_USERNAME = "newstradeuz"` konstantasi — kanal
      ochiq (public) username'i, `t.me/...` havola qurish uchun (raqamli
      `NEWS_CHANNEL_ID`dan farqli — u faqat postlash uchun). Bosh
      menyudagi "News Trade AI" tugmasi (77-band) ham shu konstantaga
      o'tkazildi — ikki joyda bir xil qiymat yozilmasligi uchun.
    - Tekshirildi (mock, real Postgres bilan): `/charttest btc` to'liq
      zanjiri — post yuborilgach `edit_message_reply_markup` chaqirilgani,
      oxirgi tugma matni va havolasi (`https://t.me/share/url?url=
      https%3A%2F%2Ft.me%2Fnewstradeuz%2F<message_id>` — to'g'ri
      URL-encode bilan) tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

79. **Umumiy tekshiruv (barcha o'zgarishlardan keyin): productionda
    kutilgan, lekin zararsiz `BadRequest` spami topildi va jimlantirildi.**
    - `/py_compile` barcha `.py` fayllarga, `test_tracker.py` 9/9 —
      tozalik uchun asosiy tekshiruv (o'zgarmadi).
    - Railway loglarini kengroq oynada (faqat deploy boshlanishi emas,
      keyingi bir necha daqiqalik ish) ko'zdan kechirishda haqiqiy
      productiondagi News Trade AI posti (msg=21, haqiqiy yangilik,
      sinov emas) jonli yangilanish davomida qayta-qayta
      `telegram.error.BadRequest: Message is not modified: specified new
      message content and reply markup are exactly the same...` xatosini
      berayotgani, har safar TO'LIQ traceback bilan `WARNING` darajasida
      loglanayotgani aniqlandi.
    - **Sabab — bug EMAS**: narx ikkita `NEWS_REFRESH_SECONDS` (4s) oralig'ida
      o'zgarmasa (shamlar ma'lumoti aynan bir xil qaytadi), qayta chizilgan
      grafik BAYT-BAYT avvalgisi bilan bir xil chiqadi — Telegram esa
      "hech narsa o'zgarmagan" tahrirlashni RAD ETADI. `_paced_media_edit`ning
      mavjud `except Exception` bloki buni allaqachon to'g'ri ushlab
      turgan edi (job HECH QACHON qulamadi, keyingi tsiklda davom etardi)
      — funksional buzilish YO'Q, faqat keraksiz log shovqini.
    - Tuzatildi: `except BadRequest as e` alohida qo'shildi — xabar matnida
      "message is not modified" bo'lsa `ok=True` (mazmun ALLAQACHON
      dolzarb) va HECH QANDAY log yozilmaydi; boshqa turdagi `BadRequest`lar
      (masalan "Chat not found") hamon avvalgidek to'liq traceback bilan
      `WARNING` beradi — faqat aniq zararsiz holat jimlantirildi, boshqa
      xatolar sezilarli qolishda davom etadi.
    - Tekshirildi (mock): "Message is not modified" `BadRequest` →
      `ok=True`, nol warning logi; boshqa `BadRequest` ("Chat not found")
      → `ok=False`, bitta warning logi (avvalgidek). `test_tracker.py`
      9/9 — o'zgarmadi.

80. **Jonli grafik yangilanganda postning TAGIDAGI MATNI (caption)
    o'chib qolishi tuzatildi.**
    - Foydalanuvchi: "kanalda grafik yangilanganda tagidagi matn
      yoqolib qolyabti". Xuddi 73-band (tugmalar) va 74-band
      (`edit_message_media` haqidagi umumiy tushuncha) bilan BIR XIL
      ILDIZ sabab, FAQAT boshqa maydonga tegishli: `_paced_media_edit`
      `InputMediaPhoto(photo, filename="news.png")`ni `caption`SIZ
      qurar edi — `edit_message_media` esa BUTUN media obyektini
      (rasm + izoh) yangisi bilan ALMASHTIRADI, eskisidan HECH NARSA
      "meros" bo'lib qolmaydi. Caption berilmasa — Telegram uni
      shunchaki BO'SH qiladi.
    - Tuzatish AYNAN 73-band bilan bir xil andozada: `_paced_media_edit`/
      `_live_update`ga yangi `caption: str | None = None` parametri
      qo'shildi, `InputMediaPhoto`ga endi `caption=caption,
      parse_mode=ParseMode.HTML` beriladi. Barcha uchta chaqiruv joyida
      (`_process_news_event`, `_process_surge_candidate`, `cmd_charttest`)
      dastlab `send_photo`ga berilgan AYNAN O'SHA `caption` o'zgaruvchisi
      `_live_update(..., caption=caption)`ga ham uzatiladi — ikkinchi
      marta yozilmaydi, faqat qayta ishlatiladi.
    - Tekshirildi (mock): `_paced_media_edit`ga caption berilganda
      `edit_message_media`ga uzatilgan `InputMediaPhoto.caption`/
      `.parse_mode` aynan mos kelishi tasdiqlandi; `/charttest` to'liq
      zanjiri (share tugmasi bilan birga) qayta ishga tushirilib
      tekshirildi — buzilish yo'q. `test_tracker.py` 9/9 — o'zgarmadi.

81. **"Kanalda ko'proq xabar kelishi uchun" — surge parametrlari
    yumshatildi, Upbit yangi listing e'lonlari va yirik likvidatsiyalar
    qo'shildi (aksiya watchlist hali kutilmoqda — foydalanuvchi tiker
    ro'yxatini beradi).**
    - Avval bir nechta variant taklif qilindi (birja e'lonlari, aksiya
      hajm portlashi, surge yumshatish, likvidatsiyalar); har birini
      QURISHDAN OLDIN WebSearch orqali TEKSHIRILDI (sandbox tarmog'i
      ko'p domenni bloklagani uchun to'g'ridan-to'g'ri test qilib
      bo'lmaydi) — natijada muhim CHEKLOVLAR aniqlandi va foydalanuvchiga
      aytilib, qamrov shunga qarab TORAYTIRILDI:
      - **Binance/Coinbase'ning bepul, ochiq yangi-listing API'si YO'Q**
        (faqat pullik/norasmiy scraping xizmatlar) — QOLDIRILDI.
      - **Upbit**'ning `api-manager.upbit.com/api/v1/notices` — ochiq,
        kalitsiz, bir nechta mustaqil manbada tasdiqlangan — QO'SHILDI.
      - **Bithumb**'ning rasmiy notices manzili sandbox'da tekshirib
        bo'lmadi (`apidocs.bithumb.com` butunlay bloklangan edi) —
        noto'g'ri/taxminiy URL yozib "ishlayotgandek" ko'rsatishdan
        ko'ra ROSHIQ QOLDIRILDI, keyinroq production loglaridan aniq
        manzil topilsa qo'shiladi.
      - **CoinGlass**'ning likvidatsiya API'sida BEPUL reja UMUMAN YO'Q
        ($29/oy dan boshlanadi) — o'rniga **Coinalyze** tanlandi (bepul,
        lekin ro'yxatdan o'tib kalit olish kerak — foydalanuvchi
        keyinroq beradi, hozircha `COINALYZE_API_KEY` bo'sh).
      - **Aksiya hajm portlashi**: Twelve Data bepul rejasi (daqiqasiga
        8 so'rov) minglab tikerni skanerlashga yetmaydi — kripto kabi
        bitta bulk so'rov (`ticker_24hr()`) yo'q. Foydalanuvchi o'zi
        kichik watchlist (~15-20 ta tiker) berishga rozi bo'ldi, lekin
        RO'YXATNI HALI YUBORMADI — shu qism KEYINGI bosqichga qoldirildi
        (kod tayyor emas, kutilmoqda).
    - **`config.py`**: `SURGE_VOLUME_MULTIPLIER` 3→2.2, `SURGE_DECLINE_PCT`
      25→15 (ko'proq, ozroq "kafolatlangan" signal). Yangi: `UPBIT_NOTICES_URL`,
      `COINALYZE_API_KEY` (bo'sh — jimgina o'chiq), `LIQUIDATION_SYMBOLS`
      (BTC/ETH/SOL/BNB/XRP, Coinalyze belgilash uslubida), `LIQUIDATION_MULTIPLIER=4`.
    - **`listings.py`** (yangi) — `upbit_scan(since)`, `news.sec_scan()`
      bilan BIR XIL natija shakli (`{source, external_key, symbol=None,
      market=None, headline_en, body_en, event_at, source_url}`) —
      `news_scan_job`ga qo'shimcha manba sifatida to'g'ridan-to'g'ri
      qo'shiladi, alohida ishlov KERAK EMAS. Notice sarlavhasi koreyscha
      keladi — TARJIMA QILINMAYDI, xom holda `newsai.analyze()`ga
      beriladi (Claude ko'p tilli, o'zi tarjima/tahlil/tiker-taxmin
      qiladi). `LISTING_KEYWORDS` — koreyscha ("상장"="listing",
      "거려지원"="savdo qo'llab-quvvatlash") + inglizcha filtr, texnik
      ishlar kabi aloqasiz e'lonlarni chiqarib tashlaydi.
    - **`liquidations.py`** (yangi) — `liquidation_candidates()`:
      Coinalyze'dan har bir kuzatilayotgan instrument uchun 5 daqiqalik
      likvidatsiya ustunlarini oladi, OXIRGI ustunni OLDINGI ustunlar
      o'rtachasi bilan solishtiradi, `LIQUIDATION_MULTIPLIER`dan katta
      bo'lsa `Spike` qaytaradi. **Javob shakli TASDIQLANMAGAN** (API
      hujjatiga to'g'ridan-to'g'ri kira olmadik) — `l`/`s` maydonlarini
      bir nechta ehtimoliy nom bilan sinab o'qiydi, aniqlik production
      loglarida tekshirilib kerak bo'lsa moslashtiriladi (SEC/CryptoPanic
      integratsiyalarida bo'lgani kabi).
    - **`bot.py`**: `news_scan_job` endi SEC va Upbit'ni ALOHIDA
      try/except ichida chaqiradi (bittasi ishlamay qolsa ikkinchisi
      davom etadi). Yangi `_process_liquidation_spike()`/
      `liquidation_scan_job()` (interval=300s, Coinalyze bucket
      o'lchamiga mos) — mavjud `_news_render`/`_signal_buttons`/
      `_add_share_button`/`_live_update` infratuzilmasini QAYTA
      ishlatadi (`label="Likvidatsiya"`), 15 daqiqalik oynada dedup.
      Coinalyze belgisidan (`BTCUSDT_PERP.A`) baza aktiv ajratilib
      (`BTC`) `exchange.resolve()` bilan MEXC juftligiga aylantiriladi;
      topilmasa (masalan MEXC'da yo'q kam tarqalgan tanga) jimgina
      o'tkazib yuboriladi.
    - Tekshirildi (mock): `listings.upbit_scan()` — koreyscha listing
      sarlavhasi TO'G'RI tanlandi, texnik-ish e'loni chiqarib tashlandi;
      `liquidations.liquidation_candidates()` — soxta 10 ta bucket
      (oxirgisi 46x portlash) bilan to'g'ri `Spike` qaytardi;
      `_process_liquidation_spike()` to'liq zanjiri (resolve → grafik →
      post → baza yozuvi) tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

82. **Upbit va Coinalyze — production'da real xatolar chiqib, ikkalasi
    ham tuzatildi (81-band bilan bir xil ish davomi, alohida band —
    haqiqiy manzil/sxema faqat DEPLOY qilingandan keyin ma'lum bo'ldi).**
    - **Upbit — 3 marta noto'g'ri manzil**: `api-manager.upbit.com/notices`
      → 404, `/notices/search` → 404, ochiq-manba crawler'dan topilgan
      `project-team.upbit.com/api/v1/disclosure` → `httpx.ConnectError:
      Name or service not known` (domen UMUMAN mavjud emas — o'sha
      crawler loyihasi ESKIRGAN edi). Uchala urinish ham xavfsiz
      ushlangan (`news_scan_job` HECH QACHON qulamadi, faqat Upbit
      qismi ishlamadi) — lekin funksiya haligacha ISHLAMAYDI. Aniq
      manzil topilmaguncha shu holatda qoladi (foydalanuvchidan brauzer
      DevTools orqali haqiqiy so'rov manzilini so'rash so'raldi).
    - **Coinalyze — RASMIY hujjat foydalanuvchi tomonidan taqdim etildi**
      (`api.coinalyze.net` sandbox'da bloklangani uchun o'zim to'g'ridan-
      to'g'ri o'qiy olmagan edim). Bu ANIQLAB berdi: (1) `/liquidation-history`
      `from`/`to` (UNIX soniya) parametrlarini MAJBURIY talab qiladi —
      dastlabki versiyada BU IKKALASI HAM YUBORILMAGAN edi (ishlatib
      ko'rilganda 400 bilan rad etilardi); (2) `symbols` BITTA so'rovda
      vergul bilan 20 tagacha instrumentni qabul qiladi — dastlab HAR
      BIR instrument uchun ALOHIDA so'rov yuborilardi (5 ta so'rov
      o'rniga endi 1 ta); (3) javob shakli — RO'YXAT, har biri
      `{"symbol", "history": [...]}` — bu qism to'g'ri taxmin qilingan
      edi. `liquidations.py` shu uchala tuzatish bilan to'liq qayta
      yozildi: `liquidation_candidates()` endi BITTA `httpx` chaqiruvi
      qiladi (`from`/`to`/`convert_to_usd=true` bilan), javobni
      `{symbol: history}` ro'yxati sifatida ishlaydi.
    - Tekshirildi: yangi so'rov URL'i sinov API kaliti bilan qurilib,
      barcha majburiy parametrlar (`symbols` — 5 ta instrument vergul
      bilan, `interval=5min`, `from`/`to`, `convert_to_usd=true`,
      `api_key`) to'g'ri mavjudligi tasdiqlandi; to'liq mock-zanjir
      (soxta ko'p-instrumentli javob → `Spike` → post) qayta ishga
      tushirilib tekshirildi. `test_tracker.py` 9/9 — o'zgarmadi.
    - **Upbit — TO'G'RI manzil topildi (foydalanuvchi brauzer orqali)**:
      uchala avvalgi urinish (ikkitasi 404, biri mavjud bo'lmagan domen)
      muvaffaqiyatsiz bo'lgach, foydalanuvchi DevTools (Network) orqali
      haqiqiy so'rovni tekshirib berdi — `pub-info.upbit.com/api/v1/announcements`
      (`os=web&page=1&per_page=20&category=all`), HTTP 200, to'liq javob
      namunasi bilan. Eskirgan manzillar (`api-manager.upbit.com`,
      `project-team.upbit.com`) Upbit tomonidan shu ALOHIDA mikroservisga
      ko'chirilgan ekan. `listings.py` ushbu tasdiqlangan shaklga
      (`data.notices[]` — `id`/`title`/`listed_at`/`category`, `+09:00`
      vaqt mintaqasi bilan) to'liq qayta yozildi. Tekshirildi (mock,
      foydalanuvchi yuborgan aniq javob namunasi bilan): listing e'loni
      TO'G'RI tanlandi (`external_key="upbit:6516"`), texnik-ish e'loni
      chiqarib tashlandi, KST vaqt mintaqasi UTC'ga to'g'ri aylantirildi.
      `test_tracker.py` 9/9 — o'zgarmadi. Bu bilan barcha 82-band
      elementlari (Upbit + Coinalyze) endi haqiqatan ISHLASHI kutilmoqda
      — Coinalyze faqat `COINALYZE_API_KEY` qo'yilgach.
    - **Upbit — 2-marta, 403 Forbidden**: manzil to'g'ri edi, lekin
      sarlavhasiz (standart httpx User-Agent) so'rov rad etilgan. Brauzer
      sarlavhalari (`User-Agent`/`Referer`/`Origin`) qo'shilgach ishladi
      (`news_scan_job` keyingi barcha yurishlarida Upbit haqida OGOHLANTIRISH
      chiqmadi). `COINALYZE_API_KEY` ham foydalanuvchi tomonidan Railway'ga
      qo'shildi — `liquidation_scan_job` ham xatosiz ishladi. Ikkalasi ham
      HOZIR HAQIQATAN ISHLAMOQDA (production loglarida tasdiqlangan).

83. **Likvidatsiya posti: long/short taqsimoti qo'shildi.**
    - Foydalanuvchi: "likvidatsiya longmi shortmi bilib bo'lmayabti" —
      caption faqat JAMI ($ va necha barobar) ko'rsatardi, long/short
      ALOHIDA ko'rinmasdi (bu esa narx yo'nalishini bildiradi: LONG ko'p
      yopilsa narx PASAYGANDA, SHORT ko'p yopilsa narx KO'TARILGANDA
      likvidatsiya bo'ladi — traderlar uchun muhim farq).
    - `liquidations.py`: `Spike`ga `long_usd`/`short_usd` maydonlari
      qo'shildi (`_bucket_sides()` — avvalgi `_bucket_total()` shu
      funksiya orqali qayta yozildi, natija o'zgarmadi). Oxirgi ustunning
      xom holati endi `log.debug()` bilan yoziladi — Coinalyze'ning
      individual maydon nomlari (`l`/`s` long/short deb TAXMIN qilingan,
      rasmiy hujjatda ko'rsatilmagan) production loglarida tasdiqlash
      uchun.
    - `bot.py` `_process_liquidation_spike()`: caption'ga "🔴 Long: $X
      🟢 Short: $Y" qatori va qaysi tomon USTUN bo'lsa shunga mos
      yo'nalish izohi ("narx pasaygan/ko'tarilgan bo'lishi mumkin")
      qo'shildi.
    - **Jonli yangilanish "umuman ishlamadi" muammosi**: kodni qayta
      ko'rib chiqishda `_live_update()`/`_paced_media_edit()` chaqiruvi
      surge/SEC bilan BIR XIL, allaqachon ishlayotgan infratuzilma —
      liquidationga xos xato TOPILMADI. Eng ehtimolli sabab: o'sha payt
      ketma-ket bir necha marta deploy qilingan edi (Upbit tuzatish +
      Coinalyze kalit) — `asyncio.create_task()` fon vazifasi konteyner
      qayta ishga tushganda O'CHIB QOLADI (bu BARCHA News Trade AI jonli
      yangilanishlariga tegishli umumiy, oldindan bilingan cheklov,
      alohida tuzatish talab qilmaydi — post yuborilgandan keyin qayta
      deploy qilinmasa muammo bo'lmasligi kerak).
    - Tekshirildi (mock): to'liq zanjir qayta ishga tushirilib, caption
      matnida "🔴 Long: $4,000,000   🟢 Short: $3,000,000" va "📉 Asosan
      LONG yopildi (57%)" qatorlari to'g'ri chiqishi tasdiqlandi.
      `test_tracker.py` 9/9 — o'zgarmadi.
    - **Grafikdagi belgi rangi ham qo'shildi** ("stikerlar bo'lsin,
      likvidatsiyada qizil yashil"): `chart.news_chart()`ga yangi
      `marker_color: str | None = None` parametri — berilmasa avvalgidek
      ACC (kumush, SEC/Upbit/Portlash/Sinov uchun o'zgarishsiz). Likvidatsiya
      uchun `_process_liquidation_spike()` LONG ustun bo'lsa `chart.RED`,
      SHORT ustun bo'lsa `chart.GREEN` hisoblab, buni `_news_render()` va
      `_live_update()` orqali OXIRIGACHA (jonli yangilanish davomida ham
      BARQAROR — narx o'zgarsa ham rang o'zgarmaydi, chunki yo'nalish
      likvidatsiya PAYTIDA aniqlangan, joriy narxdan emas) uzatadi.
      Tekshirildi: haqiqiy PNG chizilib (qizil — LONG ustun stsenariysi),
      belgi/chiziq/yorliq rangi to'g'ri RED chiqishi vizual tasdiqlandi;
      to'liq mock-zanjir qayta ishga tushirildi. `test_tracker.py` 9/9.

84. **Jonli yangilanish "umuman ishlamaydi" — HAQIQIY sabab topildi va
    tuzatildi (83-band'dagi "deploy vaqti" taxmini YETARLI emas edi).**
    - Foydalanuvchi 83-banddagi tuzatishdan KEYIN ham, oraliqda faqat
      BITTA deploy bo'lgan holda, "rasmlar yangilanmayabti" deb yana
      xabar berdi — bu deploy-vaqti taxminini yetarsiz qildi, chunki bu
      qadar kam deploy fonida muammo shunchalik tez-tez qaytmasligi kerak.
    - Haqiqiy sabab: Python hujjatlariga ko'ra `asyncio.create_task()`
      event loop'da qaytgan Task obyektiga faqat KUCHSIZ (weak) referens
      saqlaydi — chaqiruvchi natijani hech qayerda ushlab turmasa, Python
      uni ISHLASH DAVOMIDA, hech qanday xato bermay, kutilmagan payt
      "garbage collect" qilib yuborishi mumkin. `bot.py`da to'rtta joyda
      (`_process_news_event`, `_process_surge_candidate`,
      `_process_liquidation_spike`, `/charttest`) xuddi shu xato bor
      edi — qaytgan Task hech qayerga saqlanmagan.
    - Tuzatish: modul darajasida `_background_tasks: set[asyncio.Task]`
      to'plami va `_spawn_background(coro)` yordamchisi qo'shildi — Task
      to'plamda KUCHLI referens sifatida ushlab turiladi, tugagach
      `add_done_callback` orqali o'zi to'plamdan chiqib ketadi. Barcha
      to'rtta `asyncio.create_task(_live_update(...))` chaqiruvi
      `_spawn_background(_live_update(...))`ga almashtirildi.
    - Tekshirildi: standalone skriptda `_spawn_background` mexanizmi
      ishlashi tasdiqlandi (vazifa ishlayotganda to'plamda BOR, `gc.collect()`
      chaqirilsa ham tirik qoladi, tugagach to'plamdan avtomatik chiqadi).
      `test_tracker.py` 9/9 — o'zgarmadi (bu kod `tracker.py`ga tegmaydi).
      Production'da deploy tasdiqlandi.

85. **Likvidatsiya posti butunlay soddalashtirildi — foydalanuvchi aniq
    namuna berdi ("avvalgisi juda chalkash").** Namuna:
    `🔴 #PUMP Likvidlanish Long: $533,89K narx: $0,0045581 Binance`.
    - **Mezon o'zgardi**: avvalgi "o'rtachadan necha marta ko'p" nisbati
      (`LIQUIDATION_MULTIPLIER`) OLIB TASHLANDI — endi oddiy: oxirgi
      5-daqiqalik ustunda long YOKI short tomonning BIRI
      `config.LIQUIDATION_MIN_USD` (standart 500000)dan katta bo'lsa
      post qilinadi ("faqat 500.000$dan katta... kichiklari kerak emas").
      `liquidations.py` shu sabab soddalashtirildi: `Spike`dan
      `ratio`/`baseline_usd` olib tashlandi, faqat `long_usd`/`short_usd`
      qoldi; o'rtacha hisoblash mantig'i butunlay ketdi.
    - **Kuzatiladigan ro'yxat kengaytirildi**: namunada `#PUMP` — bu
      avvalgi 5 ta asosiy tanga (BTC/ETH/SOL/BNB/XRP) ro'yxatida yo'q
      edi. `LIQUIDATION_SYMBOLS`ga yana 15 ta mashhur fyuchers qo'shildi
      (DOGE/ADA/AVAX/LINK/LTC/TRX/DOT/SUI/APT/ARB/OP/NEAR/INJ/WIF/PUMP)
      — jami 20 ta (Coinalyze'ning bitta so'rovdagi maksimal chegarasi).
    - **Xabar formati butunlay yangi, ixcham bitta qatorga tushirildi**
      (avvalgi ko'p qatorli, izohli caption OLIB TASHLANDI):
      `{🔴/🟢} #{BAZA} Likvidlanish {Long/Short}: ${miqdorK} narx: ${narx} Binance`.
      Emoji/rang mantiqi eskisi bilan bir xil qoldi (LONG ustun → qizil,
      SHORT ustun → yashil). "Binance" qat'iy yozilgan — `.A` Coinalyze
      kodida haqiqatan BINANCE degani (config.py'dagi izohda tasdiqlangan),
      shuning uchun bu YOLG'ON emas.
    - **Yangi raqam formatlash** (`_eu_decimal`/`_fmt_usd_k`/`_fmt_price`,
      bot.py): foydalanuvchi namunasi Yevropa/rus uslubida (vergul =
      kasr belgisi, nuqta = minglik ajratgich) — standart Python
      `f"{x:,.2f}"` (AQSH uslubi) dan farqli. `_fmt_price()` narxni
      moslashuvchan aniqlik bilan (8 xonagacha, ortiqcha nollarsiz)
      chiqaradi — arzon tanga uchun ko'p kasr xonasi ($0,0045581), qimmat
      tanga uchun kam ($101,0065), popundek son uchun kasrsiz ($100).
      Narx `exchange.last_price(symbol, fresh=True)` orqali JONLI olinadi
      (Coinalyze bermaydi).
    - Dedup bucket granularligi 15 daqiqadan 5 daqiqaga tushirildi — skan
      joyi (`liquidation_scan_job`) allaqachon har 5 daqiqada ishlaydi,
      shunga mos.
    - Tekshirildi (mock, haqiqiy Postgres): to'liq zanjir ($533,89K PUMP
      long, $978,47K SOL short kabi) ishga tushirilib caption AYNAN
      foydalanuvchi namunasiga mos chiqishi tasdiqlandi
      (`🔴 #PUMP Likvidlanish Long: $533,89K narx: $0,0045581 Binance`);
      $500K'dan kichik nomzod (`ETHUSDT_PERP.A`, $10K) TO'G'RI filtrlanib
      tashlanishi ham tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

86. **MarketTwits (Telegram kanali) — Telethon userbot orqali yangi
    manba qo'shildi.** Foydalanuvchi: "telegram kanallardagi
    yangiliklardan qanday foydalansak bo'ladi?" -> "markettwits".
    - **Nega oddiy Bot API emas**: bot faqat O'ZI ADMIN qilingan
      kanallarni "eshitadi" — MarketTwits kabi begona ommaviy kanal
      bizni admin qilmaydi. Yechim: `tgsource.py` — Telethon (MTProto,
      foydalanuvchi-akkaunt) orqali kanalga oddiy A'ZO sifatida qo'shilib,
      barcha postlarni jonli o'qiydi.
    - **MUHIM sandbox cheklovi**: MTProto — HTTPS emas, xom TCP protokol;
      bu rivojlantirish sandbox'ining tarmoq siyosati tomonidan
      BLOKLANGAN (`curl .../__agentproxy/status` orqali tasdiqlandi —
      faqat HTTPS CONNECT qo'llab-quvvatlanadi, "raw-TCP" YO'Q). Shu
      sabab Telethon login/tinglash **faqat production'da (Railway)**
      ishlaydi va sinaladi — bu yerda faqat kod yozildi, ishga tushirish
      sinalmadi (`py_compile` va to'liq `import bot` orqali sintaksis/
      import xatolari yo'qligi tekshirildi, xolos).
    - **Login oqimi butunlay admin-buyruqlar orqali** (`/tg_login
      +998...` -> `/tg_code 12345` -> kerak bo'lsa `/tg_password ...`) —
      bevosita JONLI botga yozib amalga oshiriladi (bu yerda EMAS, sabab
      yuqorida). Sessiya `telethon.sessions.StringSession` bilan STRING
      sifatida Postgres'ga (`bot_settings`, `db.get_setting/set_setting`
      — mavjud kalit-qiymat jadvali qayta ishlatildi) saqlanadi — FAYL
      emas, chunki Railway konteyneri qayta ishga tushganda fayl
      yo'qoladi, baza esa yo'q.
    - `config.py`: `TELETHON_API_ID`/`TELETHON_API_HASH` (foydalanuvchi
      my.telegram.org'dan olib berdi — kodga YOZILMADI, faqat Railway
      maxfiy o'zgaruvchisiga), `TELEGRAM_NEWS_CHANNELS` (standart:
      `markettwits`, vergul bilan bir nechtasi qo'shilishi mumkin).
    - `bot.py`: `_process_markettwits_message()` kelgan xabarni SEC/Upbit
      bilan BIR XIL shaklga (`headline_en`/`external_key`/...) o'rab,
      mavjud `_process_news_event()` quvuridan (AI tahlil -> grafik ->
      post -> jonli yangilanish) o'tkazadi — yangi post-mantiq YOZILMADI,
      to'liq qayta ishlatildi. `_BotCtx` — yengil o'rovchi (`_process_
      news_event` faqat `ctx.bot`dan foydalanadi, Telethon tinglovchisi
      esa oddiy `Bot` obyekti beradi). `_start_markettwits_listener()`
      idempotent — `post_init`da (avval login qilingan bo'lsa) VA
      `/tg_code`/`/tg_password` muvaffaqiyatidan keyin (qayta deploy
      kutmasdan) chaqiriladi.
    - Tekshirildi (mock, haqiqiy Postgres): to'liq zanjir ("SEC
      Bitcoin ETF arizasini tasdiqladi" kabi matn) `_process_news_event`
      orqali to'g'ri postlanishi VA xuddi shu `external_key` bilan
      IKKINCHI marta kelsa dedup ishlashi (qayta postlanmasligi)
      tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

87. **MarketTwits: AI'siz (hashtag-asosli) filtrga o'tkazildi —
    Anthropic kredit tugagani sabab.** Foydalanuvchi `/tg_test` bilan 3
    ta xabar sinadi, birortasi ham postlanmadi — Railway loglarida sabab
    aniq ko'rindi: `anthropic.BadRequestError: Your credit balance is
    too low`. Bu MarketTwits'ga xos emas edi — `newsai.analyze()` orqali
    o'tuvchi HAMMA manba (SEC/Upbit ham) o'sha payt AI xatosi bilan
    jimgina hech narsa postlamayotgan edi. Foydalanuvchi: "AI siz o'zimiz
    filtr yaratsak o'sha filtr bilan ishlansa bo'lmaydimi?" — MarketTwits
    uchun HA, chunki manba o'zi deyarli har bir postga #HASHTAG qo'yadi
    (masalan `#ASTR #hisobot`, `#Sui`) — bu tayyor, bepul signal.
    - `bot.py`: `_process_markettwits_message()` endi `_process_news_event()`/
      `newsai.analyze()`ni UMUMAN chaqirmaydi (SEC/Upbit hali ham AI
      kerak — ular o'zgarmadi, faqat MarketTwits AI'siz). Yangi
      `_markettwits_symbol()` — matndagi har bir `#hashtag`ni
      `_resolve_news_symbol()` bilan (avval AI symbol_hint uchun
      ishlatilgan, o'sha funksiya qayta ishlatildi) sinab, birinchi
      RESOLVE bo'ladigan tikerni qaytaradi. Tiker topilmasa — post
      QILINMAYDI (bu AI'siz "kuchli yangilikmi" filtri — faqat aniq
      tikerga bog'liq postlar o'tadi, kengroq makro/geosiyosiy xabarlar
      esa STIKER YO'Q sabab tabiiy ravishda chiqarib tashlanadi — bu
      cheklov, ongli qabul qilindi).
    - Tarjima ham AI'siz — xabar QANDAY kelsa (odatda ruscha) shundayligicha
      postlanadi, faqat manba havolasi (`t.me/<kanal>/<msg_id>`) qo'shiladi.
      Grafik/jonli-yangilanish qismi o'zgarmadi (bu allaqachon AI'siz,
      faqat birja narx ma'lumoti).
    - `/tg_test` yordam matni yangilandi ("AI kuchli deb topsa" o'rniga
      "matnda tanish #hashtag bo'lsa").
    - Tekshirildi (mock, haqiqiy Postgres, `newsai.analyze` chaqirilsa
      AssertionError otadigan qilib ataylab sinov qilindi — ya'ni AI
      chaqirilmaganini ISBOTLAB): `#BTC` bilan post to'g'ri yuborildi;
      `#Eron #Ormuz #geopolitika` (tanish tiker yo'q) to'g'ri filtrlandi.
      `test_tracker.py` 9/9 — o'zgarmadi.
    - **Ochiq savol**: SEC/Upbit hali ham `newsai.analyze()`ga bog'liq —
      Anthropic kreditsiz ular ham postlamaydi. Foydalanuvchiga alohida
      aytilgan, hal qilinishi kutilmoqda (kredit qo'shish yoki ularni ham
      AI'siz qilish).

88. **MarketTwits: admin panelda boshqariladigan qo'shimcha #hashtag
    ro'yxati qo'shildi.** Foydalanuvchi: "boshqa hashtaglarni ham
    qo'shsa bo'ladimi? Yoki qo'shadigan tugma yarataylik admin panelga" —
    87-banddagi tiker-asosli filtr KENGROQ makro/geosiyosiy xabarlarni
    (masalan `#Eron #Ormuz #geopolitika` — hech qanday tikerga to'g'ridan-
    to'g'ri bog'lanmaydi) o'tkazib yubormasdi. Endi admin bunday
    "muhim" mavzu-hashtaglarni QAYTA DEPLOY QILMASDAN qo'sha oladi.
    - `db.py`: yangi `market_hashtags` jadvali (`hashtag TEXT PRIMARY
      KEY`) + `list_market_hashtags()`/`add_market_hashtag()`/
      `remove_market_hashtag()`.
    - `bot.py`: Admin panelga "📰 MarketTwits hashtaglar" tugmasi
      (`admin_home_kb()`), `_admin_hashtags_view()` (ro'yxat + har biriga
      ❌ o'chirish tugmasi + ➕ qo'shish), `handle_hashtag_add()` (bitta
      xabarda bir nechta hashtag, bo'shliq/vergul bilan ajratilgan,
      # bilan/#siz qabul qilinadi) — xuddi mavjud "📢 Majburiy obuna"
      bo'limi (`_admin_channels_view`/`handle_channel_add`) andozasida.
    - `_process_markettwits_message()`: yangi `_markettwits_matches_topic()`
      — tiker topilmasa, matndagi hashtaglardan biri `market_hashtags`
      ro'yxatida bormi tekshiradi; topilsa post qilinadi, lekin
      **grafiksiz, matn-only** (chizadigan tiker yo'q — jonli yangilanish
      ham yo'q, faqat statik matn + manba havolasi).
    - Tekshirildi (mock, haqiqiy Postgres — MIGRATE orqali yangi jadval
      qo'shilgani ham tasdiqlandi): hashtag qo'shilgach curated-topic
      orqali (tikersiz) matn-only post to'g'ri yuborildi; hashtag
      o'chirilgach xuddi shu matn endi filtrlanib qolishi tasdiqlandi.
      Ikkalasida ham `newsai.analyze` chaqirilmagani ISBOTLANDI
      (chaqirilsa AssertionError otadigan qilib sinaldi). `test_tracker.py`
      9/9 — o'zgarmadi.

89. **Jonli yangilanish arxitekturasi TUBDAN o'zgartirildi: bazadan
    qayta tiklanadigan, deploy'ga TO'LIQ chidamli qilindi.** Foydalanuvchi:
    "deploy vaqtida yangilanish to'xtab qolyapti shuni deploy qilinsa ham
    davom etadigan jarayon qilsak bo'ladimi? Bot ham deploy vaqtida
    ishlamayabti". 84-banddagi tuzatish (`_spawn_background` — task
    kuchli referensda saqlash) faqat GARBAGE COLLECTION muammosini
    hal qilgan edi; Railway DEPLOY qilinganda esa butun KONTEYNER (demak
    butun Python jarayoni, xotiradagi HAMMA narsa bilan) o'zi qayta
    ishga tushadi — hech qanday kuchli referens buni saqlab qololmaydi,
    chunki jarayonning o'zi yo'qoladi. Bu 82-bandda "kutilgan cheklov"
    deb yozilgan edi, lekin foydalanuvchi buni endi ANIQ muammo sifatida
    hal qilishni so'radi.
    - Yechim: `poll_job`/`tracker.run_once()` signal-kuzatuvi qanday
      qurilgan bo'lsa (har safar BAZADAN qayta o'qiydi, xotirada HECH
      qanday holat saqlamaydi) — jonli yangilanish ham xuddi shunga
      o'tkazildi. Avvalgi `_live_update()` (har HODISAGA bitta,
      `asyncio.sleep()` sikli bilan uzoq ishlaydigan fon vazifasi,
      holati FAQAT lokal o'zgaruvchilarda) BUTUNLAY OLIB TASHLANDI.
    - `db.py`: `news_events`ga yangi ustunlar (`ALTER TABLE ADD COLUMN
      IF NOT EXISTS`) — `caption`, `render_tf`, `render_before_ms`,
      `render_label`, `render_marker_color`. `set_news_message()` endi
      caption + render-holatini ham saqlaydi (grafiksiz post uchun
      `render_tf=None` — bu "jonli yangilanish kerak emas" belgisi).
      Yangi `active_live_events(cutoff_minutes)` — hali jonli oynasi
      tugamagan (+1 daqiqa zaxira bilan) hodisalarni qaytaradi.
    - `bot.py`: yangi `news_live_job()` — BITTA umumiy `job_queue`
      vazifasi (`NEWS_REFRESH_SECONDS` interval bilan, `poll_job` kabi),
      har safar `db.active_live_events()`dan hozir aktiv BARCHA
      hodisalarni oladi, har birini qayta chizadi/tahrirlaydi, muddati
      o'tganlarni `finalize_news_outcome()` bilan yakunlaydi. Tugmalar
      (`_signal_buttons` + `_share_button`) har safar QAYTADAN
      hisoblanadi (deterministik — saqlash shart emas). 5 ta post joyi
      (`_process_news_event`, `_process_surge_candidate`,
      `_process_liquidation_spike`, `cmd_charttest`,
      `_process_markettwits_message`) endi `_spawn_background(_live_update(...))`
      chaqirmaydi — shunchaki `db.set_news_message()`ga caption/render
      parametrlarini uzatadi, xolos. `_spawn_background`/`_background_tasks`
      o'zi QOLDI — Telethon tinglovchisi (`tgsource.start_listener`)
      hali ham chinakam UZOQ ishlaydigan yagona fon vazifasi, unga
      tegishli emas.
    - Tekshirildi (mock, haqiqiy Postgres, ATAYLAB "xotira yo'q" holatda):
      post qilingandek caption/render_tf/before_ms/label bazaga to'g'ri
      yozilishi; keyin XUDDI YANGI JARAYON birinchi marta ishga
      tushgandagidek (hech qanday oldingi Python obyekti/o'zgaruvchisiz)
      `news_live_job()` chaqirilib, bazadan hodisani to'g'ri topib
      `edit_message_media` chaqirilishi (= "restart-chidamlilik" real
      isbotlandi); muddati o'tgan hodisa uchun `outcome_pct` to'g'ri
      yozilishi (finalize). `test_tracker.py` 9/9 — o'zgarmadi.

90. **MarketTwits: AI'siz tarjima (o'zbekchaga) qo'shildi + manba
    havolasi olib tashlandi.** Foydalanuvchi: "rus tilida qanday o'zbek
    tiliga o'girib keyin yuborsak bo'ladi? Keyin post tagida link chiqib
    qolyabti... uni chiqmaydigan qilish kerak".
    - **Tarjima**: yangi `translate.py` — MyMemory
      (`api.mymemory.translated.net`) orqali, bepul/kalitsiz. AVVAL
      Google Translate'ning norasmiy endpoint'i (`translate.googleapis.com`)
      sinaldi — sandbox'dan **429 "Sorry... automated queries"** bilan
      RAD ETDI (avtomatlashtirilgan so'rovlarni faol bloklaydi). MyMemory
      esa aynan shu maqsad uchun MAXSUS qurilgan rasmiy API — shuning
      uchun tanlandi.
    - `bot.py`: `_process_markettwits_message()`da yangi `_CYRILLIC_RE`
      — matnda KIRILL harflar bo'lsagina tarjima chaqiriladi (kanal
      aralash, ba'zan inglizcha post ham keladi — ularni "ru->uz"
      juftligi orqali qayta "tarjima qilish" natijani buzardi). Tarjima
      muvaffaqiyatsiz bo'lsa (`translate.to_uz()` `None` qaytarsa) — asl
      matn ishlatiladi, POST BLOKLANMAYDI. Tarjima natijasi
      `news_events.translation_uz`ga ham yoziladi (SEC/Upbit bilan bir
      xil ustun, endi MarketTwits ham to'ldiradi).
    - **Havola olib tashlandi**: caption oxiridagi
      `🔗 <a href="t.me/...">MarketTwits</a>` qatori butunlay o'chirildi
      — endi faqat sarlavha+matn, hech qanday manba havolasi ko'rinmaydi.
    - MUHIM (keyingi ishlar uchun eslatma): MyMemory'ni sandbox'dan
      real so'rov bilan sinab bo'lmadi — proxy uni ORGANIZATSIYA
      siyosati bo'yicha 403 bilan rad etadi (Telethon/MTProto'dan FARQLI
      — bu HTTPS, lekin domen oq ro'yxatda emas). Shuning uchun bu ham
      (Telethon kabi) FAQAT production'da (Railway) haqiqiy so'rov bilan
      tasdiqlanishi kerak.
    - Tekshirildi (mock, tarjima funksiyasi soxta javob bilan): kirill
      matn uchun `translate.to_uz()` chaqirilishi VA natija captionda
      to'g'ri chiqishi; lotin/ingliz matn uchun `translate.to_uz()`
      UMUMAN chaqirilmasligi (AssertionError otadigan qilib sinaldi);
      ikkalasida ham captionda "🔗"/havola YO'QLIGI tasdiqlandi.
      `test_tracker.py` 9/9 — o'zgarmadi.

91. **Tarjima haqiqiy ishlatilganda 429 (juda ko'p so'rov) bilan
    rad etayotgani aniqlandi va tuzatildi.** Foydalanuvchi ekran
    skrinshotini yubordi — real kanal posti to'g'ri tarjima qilingan
    (birinchi so'rov), lekin keyingi (`/tg_test`) so'rov ruscha holida
    qoldi. Production loglarida sabab aniq: `httpx.HTTPStatusError:
    429 Too Many Requests` — MyMemory'ning email'siz (kalitsiz) so'rov
    chegarasi tez tugab qolar ekan.
    - MyMemory hujjatiga ko'ra so'rovga ISTALGAN email qo'shilsa
      (tasdiqlanishi shart EMAS) kunlik limit sezilarli ko'tariladi —
      `config.TRANSLATE_EMAIL` (standart: loyihaga xos umumiy manzil,
      foydalanuvchining shaxsiy emaili EMAS — shunday so'ralgan/tanlangan).
      `translate.py`da har bir so'rovga `de=<email>` parametri qo'shildi.
    - Qo'shimcha: 429 kelsa 3 soniya kutib BIR MARTA qayta uriniladi
      (vaqtinchalik tirbandlikni yengish uchun — doimiy limit tugashini
      "davolamaydi", faqat burst holatlarda yordam beradi).
    - Tekshirildi (mock, soxta HTTP javob bilan): birinchi so'rov 429
      qaytarsa, IKKINCHI (qayta) so'rov muvaffaqiyatli natija berishi va
      HAR IKKALA so'rovda ham `de` parametri to'g'ri qo'shilgani
      tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

92. **MarketTwits: Rossiya bayrog'i filtri + tarjima sifati (hashtag
    aralashmasligi + HTML entity leak) tuzatildi.** Foydalanuvchi
    haqiqiy postni misol keltirdi: "#T" (MOEX'dagi T-Technologies)
    tasodifan AT&T (NYSE: T)ga o'xshab RESOLVE bo'lib qolgan (soxta
    musbat), va tarjima natijasida xom `&#10;` matni ko'rinib qoldi.
    - **Rossiya filtri**: matnda 🇷🇺 bo'lsa — tiker/hashtag mos kelsa
      HAM post UMUMAN qilinmaydi ("Rossiya bayrog'i bor xabarlar
      kelmasin" — aniq so'ralgan). Bu tekshiruv symbol/topic filtridan
      OLDIN, dedup tekshiruvidan keyin joylashtirildi.
    - **HTML entity leak** (`&#10;` xom holda ko'rinib qolishi):
      MyMemory ko'p qatorli matndagi qator ko'chirishlarni ba'zan
      `&#10;` (HTML son-entity) sifatida qaytar ekan — `translate.py`
      endi natijani darhol `html.unescape()` qiladi (Telegram bu kabi
      entitylarni ORQAGA dekodlamaydi, xom matn sifatida ko'rsatadi —
      production'da tasdiqlangan).
    - **Bog'liq topilgan xato** (shu tekshiruv paytida): `html.escape()`
      standart holda `'`/`"` belgilarni ham `&#x27;`/`&quot;`ga
      aylantiradi — Telegram buni HAM orqaga dekodlamaydi (xuddi
      `&#10;` kabi). MarketTwits caption qurilishida `quote=False`
      qo'shildi (faqat matn, HTML atribut EMAS — xavfsiz).
    - **Tarjima sifati**: hashtaglar endi matndan AJRATIB olinadi va
      TARJIMA QILINMAYDI — birga yuborilganda (masalan "#новости" so'z
      bilan aralashib) natija chalkash chiqardi (foydalanuvchi
      tasdiqlagan "#xabar berish" kabi noto'g'ri natija). Endi faqat
      asosiy matn tarjima qilinadi, hashtaglar captionning boshiga
      o'zgarishsiz qaytariladi.
    - Tekshirildi (mock): 🇷🇺 bilan post UMUMAN yuborilmasligi (RESOLVE
      bo'ladigan "#T" bo'lsa ham); hashtaglar tarjima so'roviga
      YUBORILMAGANI (`translate.to_uz` ga uzatilgan matnda yo'qligi
      tekshirildi) va captionda saqlanib qolgani; apostrof to'g'ri
      chiqishi (`e'lon`, `&#x27;lon` EMAS). Alohida, haqiqiy HTTP javob
      simulyatsiyasi bilan: `translate.to_uz()`ning o'zi `&#10;`/`&#39;`
      kabi entitylarni to'g'ri asl belgilarga (`\n`, `'`) aylantirishi
      tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

93. **Neft (WTI/Brent) tovar narxi qo'shildi — foydalanuvchi so'radi:
    "neft bilan bog'liq aktivlar kiritilmaganmi?"** Javob: neft
    KOMPANIYALARI (XOM, CVX kabi aksiyalar) allaqachon avtomatik
    ishlaydi (`stocks.py` istalgan tikerni probe qiladi), lekin xom
    neftning O'ZI (tovar narxi) ulanmagan edi — endi qo'shildi.
    - `forex.py`: metallar (`_METALS`) qanday alohida tekshirilsa,
      neft ham xuddi shunday — `_OIL_API_SYMBOLS = {"WTIUSD": "WTI/USD",
      "BRENTUSD": "BRENT/USD"}` (Twelve Data'ning `/forex_pairs`
      ro'yxatida yo'q, lekin `/time_series`/`/price` qabul qiladi).
    - **Topilgan qo'shimcha nozik joy**: `_api_symbol()`ning standart
      3+3 pozitsion bo'lish mantig'i ("EURUSD" -> "EUR/USD") 8 harfli
      "BRENTUSD"ni "BRE/NTUSD" deb NOTO'G'RI bo'lardi — shu sabab neft
      uchun ANIQ xarita ishlatildi (metallarga esa tegilmadi, ular
      baxtlicha 6 harfli).
    - **Topilgan qo'shimcha nozik joy #2**: `resolve()` avval faqat
      kvota-valyutali shaklni ("XAUUSD") tekshirar edi — MarketTwits
      hashtaglari esa odatda QISQA keladi ("#BRENT", "#XAUUSD" emas).
      Endi `resolve()` bare nomga ("BRENT") ham "USD" qo'shib qayta
      tekshiradi — bu METALLARGA HAM (avvaldan mavjud, lekin shu
      kungacha bare "#XAU" ishlamas edi) foyda berdi, qo'shimcha
      o'zgarish talab qilinmadi (bitta umumiy tuzatish).
    - Tekshirildi (mock, `forex.price`/`enabled`/`valid_symbols`
      soxta javob bilan): `_api_symbol("BRENTUSD")` to'g'ri "BRENT/USD"
      berishi; `resolve("brent")` (bare, kichik harf) narx kelsa
      "BRENTUSD" ga RESOLVE bo'lishi; narx kelmasa (probe False)
      RESOLVE BO'LMASLIGI tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

94. **MarketTwits caption'idan hashtaglar butunlay olib tashlandi.**
    Foydalanuvchi: "bot o'zi aktivni nomini yozyabti, yana hashtaglar
    ham bor ko'payib ketyabti" — 92-bandda hashtaglar caption BOSHIGA
    qaytarilardi (`#BTC #новости\n\n...`), lekin sarlavhada aktiv nomi
    (masalan "BTCUSDT") allaqachon ko'rinadi — hashtaglar shunchaki
    ortiqcha qator edi.
    - `bot.py`: `hashtag_line` butunlay olib tashlandi — hashtaglar hali
      ham matndan AJRATIB tarjima qilinadi (92-band sababiga ko'ra,
      tarjima sifatini saqlash uchun), lekin endi captionga UMUMAN
      qaytarilmaydi, faqat tashlab yuboriladi.
    - Tekshirildi (mock): caption'da "#BTC"/"#новости" kabi hashtaglar
      ENDI YO'QLIGI, faqat sarlavha+tarjima qilingan matn qolishi
      tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.

95. **MarketTwits: noto'g'ri tikerga moslashish tuzatildi — faqat
    BIRINCHI hashtag tekshiriladi.** Foydalanuvchi production'da real
    misol keltirdi: "#BE #cot" (Bloom Energy haqidagi xabar) —
    kanalga **"COTUSDT"** (kripto!) grafigi bilan postlangan, garchi
    matn Bloom Energy (NYSE: BE) aksiya opsionlari haqida bo'lsa ham.
    - **Sabab**: `_markettwits_symbol()` HAMMA hashtagni ketma-ket
      sinardi. Birinchi ("BE" — to'g'ri tiker) ehtimol vaqtinchalik xato
      (Twelve Data tezlik chegarasi — `poll_job` signal kuzatuvi allaqachon
      shu limitni faol band qilib turadi, loglarda "Twelve Data rate
      limit — kutamiz" muntazam ko'rinadi) sabab RESOLVE bo'lmay qoldi,
      shunda funksiya ALOQASIZ ikkinchi hashtag "cot"ga o'tib, u
      tasodifan haqiqiy kripto tikeriga (COTUSDT) to'g'ri kelib qoldi.
    - **Tuzatish**: endi faqat BIRINCHI hashtag tekshiriladi (MarketTwits
      konventsiyasi — asosiy tiker doim birinchi, keyingilari mavzu-teg:
      "#hisobot", "#geopolitika" kabi). Birinchi hashtag RESOLVE bo'lmasa
      — post UMUMAN qilinmaydi, ALOQASIZ hashtagga sakrab NOTO'G'RI
      grafik chizishdan ko'ra shu xavfsizroq.
    - Tekshirildi (mock): "#BE #cot" holatida "BE" muvaffaqiyatsiz
      bo'lganda ENDI "cot"ga o'tmasligi (symbol=None qaytishi) VA "BE"
      muvaffaqiyatli bo'lganda to'g'ri ishlashi ikkalasi ham tasdiqlandi.
      `test_tracker.py` 9/9 — o'zgarmadi.

96. **Savdo hajmi portlashi endi (imkon qadar) Binance ma'lumotidan.**
    Foydalanuvchi: "Binance datalarini topishimiz kerak bo'lyabti
    baribir... Likvidatsiya, Savdo hajmi oshishi binanceda pul ko'p
    aylanadi" — ya'ni "pul qayerda ko'p aylanishi" eng aniq Binance'da
    ko'rinadi, MEXC'da emas.
    - **Muhim tarixiy topilma** (`exchange.py`ning boshidagi izohdan):
      Binance **Futures** API (`fapi.binance.com`) Railway serverining
      hududini ILGARI 451 (huquqiy sabab bilan bloklash) bilan rad
      etgan — shu sabab bu loyihada MEXC ishlatiladi. Foydalanuvchiga
      shu tarix ochiq aytildi (AskUserQuestion orqali) — u baribir
      Binance **Spot** API'sini (boshqa domen, ehtimol bloklanmagan)
      sinashni tanladi.
    - **Likvidatsiya allaqachon Binance'dan** — `liquidations.py`
      (Coinalyze, `.A` = Binance market kodi) o'zgarishsiz qoldi,
      bu band shunchaki tasdiqlash edi.
    - `exchange.py`: yangi `volume_ticker_24hr()` — avval Binance Spot
      (`api.binance.com/api/v3/ticker/24hr`) sinaydi, XATO bo'lsa
      (masalan 451 yana chiqsa) JIMGINA mavjud `ticker_24hr()`
      (MEXC)ga qaytadi — hech narsa to'xtamaydi. Ikkala API bir xil
      maydon nomlarini (`symbol`/`quoteVolume`) qaytargani uchun
      umumiy `_parse_ticker_24hr()` ga chiqarildi (nusxa ko'paytirilmadi).
    - `bot.py`: `volume_snapshot_job()` endi `exchange.ticker_24hr()`
      o'rniga `exchange.volume_ticker_24hr()` chaqiradi.
    - Tekshirildi (mock, `httpx` client'lar soxta javob bilan): Binance
      muvaffaqiyatli bo'lganda undan foydalanilishi; Binance xato
      (masalan "451 Blocked") qaytarganda JIMGINA MEXC'ga o'tilishi
      ikkalasi ham tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.
      **Haqiqiy Binance Spot'ning Railway'dan ochiqligi hali
      production'da tasdiqlanmagan** — keyingi deploy loglarida
      tekshiriladi (agar Binance so'rovi muvaffaqiyatsiz bo'lsa,
      "Binance hajm surati olinmadi" ogohlantirishi ko'rinadi va
      tizim baribir MEXC bilan ishlashda davom etadi).
    - **Production'da TASDIQLANDI (deploydan 30s keyin, `volume_snapshot_job`
      birinchi yurishida)**: Binance **Spot** API (`api.binance.com`) HAM
      451 bilan rad etadi — xuddi ilgari Futures (`fapi.binance.com`)
      kabi: `httpx.HTTPStatusError: Client error '451' for url
      'https://api.binance.com/api/v3/ticker/24hr'`. Railway'ning
      hozirgi hosting hududi Binance tomonidan TO'LIQ (Spot + Futures)
      bloklangan degani. Fallback mexanizmi mo'ljallangandek ishladi —
      xato ushlanib, MEXC'ga jimgina o'tdi, `volume_snapshot_job`
      "executed successfully" bilan yakunlandi, hech narsa buzilmadi.
      Amaliy natija: hozircha (Railway hudud o'zgarmaguncha) tizim
      baribir MEXC ma'lumotidan foydalanadi — kod o'zgarishsiz qoldi
      (kelajakda Binance ochilib qolsa, avtomatik ishlay boshlaydi,
      qayta deploy shart emas).

97. **Binance yangi listinglari qo'shildi — foydalanuvchi haqiqiy
    JSON API'ni topib berdi.** Ilgari cryptocurrencyalerting.com'ning
    bepul rejasi webhook bermasligi sabab listing manbai "hozircha kod
    tashqarisida" qoldirilgan edi. Foydalanuvchi shu sayt sahifasi
    (`binance-new-listings.html`) ORTIDAGI haqiqiy, kalitsiz JSON
    endpoint'ni (`main.min.js` faylidan) topib, standalone Python
    skript namunasi bilan taqdim etdi: `GET
    https://api.cryptocurrencyalerting.com/binance-new-coins` —
    `[{"code","name","exchange","alert_id","created_at","type",
    "market_url"}, ...]`.
    - **AI ISHLATILMAYDI** — MarketTwits qanday AI'siz bo'lsa xuddi
      shunday, lekin sababi BOSHQA: bu yerda ma'lumot ALLAQACHON
      tuzilgan (aniq tiker/nom/vaqt) — "muhimmi-yo'qmi" filtri kerak
      emas (yangi listing o'zi allaqachon signal), tarjima ham shart
      emas (shablon matn: "{nom} ({tiker}) Binance'da yangi ro'yxatga
      olindi").
    - `listings.py`: yangi `binance_scan(since)` — Upbit bilan BIR XIL
      shakl EMAS (AI kerak emasligi uchun `_process_news_event()`dan
      MUSTAQIL); `code`/`name`/`event_at`/`market_url` maydonlari bilan
      qaytaradi. `since` filtri MUHIM — API oylar oldingi tarixni ham
      qaytaradi, filtrsiz birinchi ishga tushishda o'nlab eski post
      "toshib ketardi".
    - `bot.py`: yangi `_process_binance_listing()` + `binance_listing_job()`
      (har 90s, `news_scan_job` bilan bir xil davriylik). Tiker
      `exchange.resolve()` orqali MEXC'da qidiriladi — YANGI listing
      ko'pincha bizning kuzatuvimizdagi birjada HALI yo'q, shunda
      matn-only post (grafiksiz, lekin baribir foydali — "yangi tanga
      qo'shildi" xabari).
    - **MUHIM tuzatish shu band paytida topildi**: birinchi yozganda
      ESKIRGAN naqsh (`_spawn_background(_live_update(...))`)
      ishlatilgan edi — bu funksiya ENDI MAVJUD EMAS (avvalroq, 83-90
      bandlar oralig'idagi ishda, "deploy vaqtida yangilanish to'xtab
      qolyabti" muammosi butunlay YANGI arxitektura — `news_live_job`,
      DB'dagi `render_tf`/`render_label` ustunlari orqali — bilan hal
      qilingan, `_live_update` o'chirilgan). Kod `py_compile`da xato
      bermadi (chunki `_spawn_background`ning o'zi hali mavjud, faqat
      `_live_update` yo'q edi — bu `NameError` sifatida FAQAT ishga
      tushganda chiqardi), lekin `db.set_news_message()`ning yangi
      imzosi (`caption` MAJBURIY parametr) mock testda DARHOL
      `TypeError` berdi — shu orqali xato ishlab chiqarishdan OLDIN
      ushlandi. To'g'rilanib, boshqa 6 ta chaqiruv joyi (SEC/Upbit,
      likvidatsiya, surge, MarketTwits, /charttest) bilan BIR XIL
      naqshga (`db.set_news_message(eid, msg_id, caption, render_tf=...,
      render_label=...)`, spawn YO'Q) moslashtirildi.
    - Tekshirildi (mock, haqiqiy Postgres): `binance_scan()` 24 soatdan
      eski yozuvni to'g'ri filtrlashi; tiker MEXC'da topilmasa matn-only
      post to'g'ri chiqishi; tiker topilsa GRAFIKLI post va bazada
      `render_tf='1m'`/`render_label='Listing'` to'g'ri saqlanishi
      (`news_live_job` buni "aktiv" deb topishi uchun MUHIM); dedup
      ishlashi — barchasi tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.
    - **Hali production'da haqiqiy so'rov bilan sinalmagan** (domen
      sandbox'da bloklangan) — keyingi deploydan keyin Railway
      loglarida tasdiqlanishi kerak.
    - **Production'da TASDIQLANDI** (keyingi deploy, `first=60`dan keyin):
      `binance_listing_job` xatosiz ("executed successfully", "olinmadi"
      ogohlantirishisiz) ishladi — `api.cryptocurrencyalerting.com`
      domeni Railway'dan ochiq.

98. **Coinbase va Kraken ham qo'shildi (xuddi shu sayt orqali) —
    foydalanuvchi so'radi: "coinbase va kreken ham shu sayt orqali
    olish imkoni bormi?"** Saytning boshqa sahifalari ("New Coinbase
    Listings", "New Kraken Listings") ham xuddi Binance'niki kabi naqshda
    (`{apiHost}/{birja}-new-coins`) ishlaydi deb TAXMIN qilindi — bu
    Binance endpoint'i qanday tasdiqlanganidan FARQLI (o'sha
    foydalanuvchi tomonidan aniq topilgan edi), hali sinalmagan taxmin.
    - `listings.py`: `binance_scan()` UMUMIY `exchange_listing_scan(exchange,
      since)` funksiyasiga qayta quriladi (`EXCHANGE_LISTING_URLS`
      lug'ati — Binance/Coinbase/Kraken), uchtasi ham shu bitta
      funksiyadan foydalanadigan yengil o'rovchilarga (`binance_scan`/
      `coinbase_scan`/`kraken_scan`) ega. Natija itemiga `exchange`
      maydoni qo'shildi.
    - `bot.py`: `_process_binance_listing()` -> `_process_exchange_listing()`
      (umumiy, `item["exchange"]` orqali sarlavha/caption/external_key
      moslashadi — "Binance'da"/"Coinbase'da"/"Kraken'da"). `binance_listing_job()`
      (nomi saqlanib qoldi, funksiyasi kengaydi) endi
      `EXCHANGE_LISTING_SCANNERS` lug'ati orqali UCHALASINI ham,
      HAR BIRINI ALOHIDA try/except bilan chaqiradi — Coinbase/Kraken
      (hali tasdiqlanmagan) ishlamasa ham, Binance (tasdiqlangan)
      baribir ishlashda davom etadi.
    - Tekshirildi (mock): `_process_exchange_listing()` Coinbase itemi
      bilan to'g'ri caption ("Coinbase'da yangi ro'yxatga olindi")
      chiqarishi tasdiqlandi. `test_tracker.py` 9/9 — o'zgarmadi.
    - **Coinbase/Kraken endpoint'lari hali production'da sinalmagan** —
      keyingi deploy loglarida tasdiqlanishi kerak (Binance'dan farqli,
      bular ENDPOINT NOMI TAXMIN qilingan, browser orqali tasdiqlanmagan).

99. **Coinbase/Kraken taxmini production'da SINALDI VA NOTO'G'RI chiqdi —
    ikkalasi ham kod bazasidan OLIB TASHLANDI, faqat Binance qoldi.**
    #98'dagi taxmin ikki bosqichda tekshirildi (Railway logi):
    - 1-urinish: `httpx.AsyncClient(follow_redirects=True)` YO'Q holda
      `/coinbase-new-coins` va `/kraken-new-coins` — ikkalasi ham
      **301 Moved Permanently** qaytardi (`raise_for_status()` buni ham
      xato deb hisoblaydi). `follow_redirects=True` qo'shib qayta
      deploy qilindi.
    - 2-urinish: redirect endi ergashildi, lekin javob TANASI BO'SH —
      `JSONDecodeError: Expecting value`. Sababni aniqlash uchun
      vaqtinchalik `log.info(url/status/len/body)` qo'shildi, qayta
      deploy qilindi — natija: ikkalasi ham `.../404` manziliga redirect
      bo'lib, saytning STANDART Rails 404 HTML sahifasini qaytargan
      ekan. Xulosa: `/coinbase-new-coins` va `/kraken-new-coins`
      MANZILLARI UMUMAN MAVJUD EMAS — cryptocurrencyalerting.com'da
      Binance uchungina shu naqshdagi ochiq endpoint bor, Coinbase/
      Kraken uchun YO'Q (ehtimol ular boshqa mexanizm — masalan faqat
      to'lovli Trader reja/webhook — talab qiladi).
    - Tuzatish: `listings.py`dagi `EXCHANGE_LISTING_URLS`dan Coinbase/
      Kraken o'chirildi (faqat Binance qoldi), `coinbase_scan()`/
      `kraken_scan()` o'rovchilari va vaqtinchalik diagnostika logi
      olib tashlandi. `bot.py`dagi `EXCHANGE_LISTING_SCANNERS`dan ham
      ikkalasi o'chirildi — endi faqat Binance skanerlanadi (avvalgi
      per-birja try/except arxitekturasi tufayli bu ham bitta qatorlik
      o'zgarish bo'ldi).
    - **Saboq**: taxmin qilingan API manzillarini HAR DOIM production
      logida haqiqiy javob (status+tana) bilan tekshirish kerak — "xato
      chiqmasligi" (masalan 301) hali "ishlayapti" degani emas, chunki
      httpx standart holatda redirectga ergashmaydi va uni xatoga
      chiqaradi; ergashtirilgandan keyin ham natija haqiqiy JSON emas,
      404 sahifa bo'lishi mumkin — shuning uchun status/tana matnini
      ko'rmasdan "ishladi" deb xulosa chiqarib bo'lmaydi.

100. **Foydalanuvchi: "economic calendar ishlamadi soat 12:00 da xabar
     kelmadi"** — production loglari tekshirildi (Railway):
     - Diagnostika (vaqtinchalik log): `TZ=Asia/Tashkent`,
       `ECON_DIGEST_HOUR=12`, `NEWS_CHANNEL_ID` sozlangan — sozlamalarda
       xato YO'Q.
     - `econ_job` bugun (2026-08-26) soat 07:00:43 UTC (=12:00:43
       Toshkent)da xatosiz ("executed successfully") ishlagan.
     - Bazadagi "digest bugun yuborilganmi" bayrog'i (`econ_calendar_state`,
       kind='digest') **True** — bu bayroq FAQAT bitta joyda (`econ_job`
       ichida, `send_message`dan BEVOSITA OLDIN) belgilanadi, boshqa hech
       qanday admin buyruq yoki test yo'li uni belgilamaydi.
     - Butun kun davomidagi (barcha deploy) loglarda "Iqtisodiy taqvim
       digest yuborilmadi" xatosi (`log.exception`, `send_message`
       muvaffaqiyatsiz bo'lsa chiqadi) **HECH QACHON ko'rinmadi**.
     - Xulosa: kodda xato TOPILMADI — barcha belgilar xabar 12:00'da
       NEWS_CHANNEL_ID kanaliga MUVAFFAQIYATLI yuborilganini ko'rsatadi
       (xuddi shu kanalga MarketTwits/listing postlari ham muammosiz
       borayotgani allaqachon tasdiqlangan). Foydalanuvchiga shu kanalni
       (soat 12:00 atrofida) qayta tekshirish so'raldi — agar haqiqatan
       ham yo'q bo'lsa, muammo Telegram tomonida yoki boshqa sababda
       bo'lishi mumkin, kod darajasida hozircha aniqlanmadi.
     - Diagnostika loglari (startup va har-tsiklli) tekshiruvdan keyin
       kod bazasidan olib tashlandi (vaqtinchalik edi).

101. **Foydalanuvchi: "likvidatsiya bilan bog'liq xabarlar rasmi
     yangilanmayabti"** — TOPILDI VA TUZATILDI (haqiqiy xato edi).
     - Diagnostika (vaqtinchalik loglar): `news_live_job` likvidatsiya
       postlarini har 4s tekshirar, `_paced_media_edit()` har safar
       Telegram'dan "message is not modified" javobini olar edi (kod bu
       holatni xato deb hisoblamay, jimgina "muvaffaqiyatli" deb
       belgilaydi — shu sabab tashqaridan sezilmasdi). Solishtirish
       uchun bir xil tsiklda boshqa manba (surge) posti HAR safar
       HAQIQIY yangilanardi.
     - **Ildiz sabab**: `_news_render()`dagi `limit = min(chart.MAX_CANDLES,
       200)` QATTIQ 200ga cheklangan edi. Likvidatsiya `liq_before_ms =
       4 soat` (1 daqiqalik shamlarda = 240 dona) ishlatadi — bu 200
       chegaradan OSHIB ketadi. MEXC `/klines`da `startTime`+`endTime`
       ikkalasi berilganda ham natija `limit`ga qarab START tomondan
       kesiladi (oxirigacha YETMAYDI) — natijada qaytgan shamlar HAR
       DOIM `start_ms`dan boshlab, "hozir"gacha yetmasdan, bir xil
       (harakatsiz) massiv bo'lib qolar edi — grafik doim BAYT-BAYT bir
       xil chiqib, Telegram tahrirlashni rad etardi. Boshqa manbalar
       (SEC/listing — standart 60 daqiqa, surge — 4 kun lekin 1 SOATLIK
       shamlarda = 96 dona) 200 chegaradan hech qachon oshmagani uchun
       muammo faqat likvidatsiyada ko'rinardi.
     - **Tuzatish** (`bot.py`, `_news_render()`): `limit` endi haqiqiy
       oyna kengligidan ([start_ms, end_ms] + jonli o'sish zaxirasi)
       DINAMIK hisoblanadi: `needed = (end_ms-start_ms)//shamDavomiyligi +
       NEWS_LIVE_MINUTES//shamDavomiyligi + 10`, `limit = min(MAX_CANDLES,
       max(200, needed))`. Standart holatlar (SEC/listing/surge) uchun
       natija o'zgarmadi (baribir 200 dan kichik chiqadi — sinov bilan
       tasdiqlandi), likvidatsiya uchun endi ~270-290 chiqadi (to'liq
       4 soat + jonli o'sishni qamrab oladi).
     - Tekshirildi: `chart.py`/`config.py`ni bevosita import qilib
       (bot.py to'liq import qilinmasdan — bu muhitda `cryptography`
       paketi buzilgan, loyihaga aloqasi yo'q) `needed`/`limit`
       hisob-kitobi qo'lda tasdiqlandi. `test_tracker.py` 9/9 —
       o'zgarmadi.
     - Diagnostika loglari (barchasi) tekshiruvdan keyin olib tashlandi.
     - **Keyingi qadam**: production'da yangi likvidatsiya posti chiqqach
       (yoki mavjud faol posting'lar orqali) grafik endi haqiqatan
       yangilanayotganini Railway logida ("message is not modified"
       o'rniga haqiqiy tahrirlash) tasdiqlash kerak.

102. **Foydalanuvchi: "Savdo hajmi keskin oshdi xabaridagi grafik taym
     freymi 1D yoki 4h lik bo'lsin."** Ikkalasidan qaysi birini
     tanlashini va oyna kengligini ham so'radim:
     - Taym freym: **1D (kunlik)** tanlandi.
     - Oyna kengligi: xabar matni "N kunlik pasayish" deydi
       (`SURGE_DECLINE_DAYS=30`), lekin grafik oldin faqat oxirgi 4
       kunni ko'rsatardi (matn/grafik NOMOS edi) — foydalanuvchi buni
       ham **30 kunga kengaytirishni** tanladi (grafik endi matndagi
       davrni to'liq qamrab oladi).
     - `bot.py` `_process_surge_candidate()`: `_news_render(...)`
       chaqiruvi `tf="1h"` -> `tf="1d"`, `surge_before_ms = 4 *
       86_400_000` (qattiq 4 kun) -> `config.SURGE_DECLINE_DAYS *
       86_400_000` (dinamik, standart 30 kun). `db.set_news_message(...,
       render_tf=...)` ham `"1h"` -> `"1d"`ga mos yangilandi (jonli
       yangilanish endi ham 1D shamlarda davom etadi).
     - Eski izoh (4 kun ataylab `limit=200`dan past qoldirilgani haqida)
       yangilandi — #101'da `_news_render()`ning `limit` chegarasi
       dinamik hisoblanadigan qilib tuzatilgani uchun bu cheklov endi
       muammo emas (30 kunlik shamlar soni — 30 — baribir 200dan ancha
       past).
     - Tekshirildi: `test_tracker.py` 9/9 — o'zgarmadi (tracker.py'ga
       tegilmadi).

103. **Foydalanuvchi: "Keyin harbir grafikda taym freym ko'rinib
     tursin."** Signal grafigi (`chart._render()`, LONG/SHORT
     tugmalar chizadigan asosiy grafik) allaqachon tf'ni sarlavha
     ostida ko'rsatib kelayotgan edi ("· 1m" kabi) — lekin News Trade
     AI/listing/likvidatsiya/hajm-portlashi grafigi (`chart.news_chart()`)
     buni umuman ko'rsatmasdi.
     - `chart.news_chart()`: yangi ixtiyoriy `tf: str | None = None`
       parametri qo'shildi, berilsa `_render()`dagi bilan bir xil
       uslubda ("· {tf}") sarlavha (symbol) ostiga chiziladi.
     - `bot.py` `_news_render()`: `chart.news_chart(...)` chaqiruviga
       `tf=tf` qo'shildi — bu ORTIQCHA parametr talab qilmaydi, chunki
       `_news_render()` allaqachon `tf` argumentini oladi va endi uni
       grafik chizuvchi funksiyaga ham uzatadi. Natijada `_news_render()`
       orqali o'tuvchi BARCHA post turlari (SEC/listing "1m", likvidatsiya
       "1m", hajm portlashi "1d", /charttest ixtiyoriy) avtomatik tf
       ko'rsatadigan bo'ldi — alohida har bir chaqiruv joyini
       o'zgartirish shart bo'lmadi.
     - Tekshirildi: `chart.news_chart()` to'g'ridan-to'g'ri soxta
       shamlar bilan chaqirilib (tf bilan VA tf'siz — orqaga
       muvofiqlik uchun) PNG muvaffaqiyatli chiqishi tasdiqlandi,
       natija rasmi foydalanuvchiga ko'rsatildi. `test_tracker.py`
       9/9 — o'zgarmadi.

104. **Foydalanuvchi: "men likvidatsiya xabarida oddiy chart emas
     heatmap chiqishini xoxlayabman"** — CoinGlass uslubidagi narx-
     klaster heatmap kerakligi aniqlashtirildi (AskUserQuestion orqali:
     CoinGlass uslubi vs o'zimizning vaqt-asosli heatmap — birinchisi
     tanlandi).
     - **CoinGlass'ning o'zi**: WebSearch+WebFetch bilan tekshirildi —
       `/liquidation-heatmap` endpoint'i FAQAT Professional ($699/oy)
       yoki Enterprise tarifda ochiq (GitHub'dagi rasmiy API docs
       mirror'ida ✅/❌ jadvali bilan tasdiqlangan) — Hobbyist/Startup/
       Standard'da YOPIQ. Juda qimmat, mos emas.
     - Foydalanuvchi "boshqa saytdan izlab koramizmi?" so'radi —
       WebSearch orqali muqobillar qidirildi: Hyblock Capital eng
       istiqbolli chiqdi (bepul tarifda shu turdagi endpoint bor
       ko'rinardi), lekin ularning docs sahifalari sandbox'da
       bloklangan edi. **Foydalanuvchi o'zi Hyblock'da bepul hisob
       ochib**, avval OAuth2 autentifikatsiya hujjatini, keyin
       `/liquidationHeatmap` endpoint'ining TO'LIQ rasmiy OpenAPI
       spetsifikatsiyasini (YAML) yuborib berdi — bu ilgari
       cryptocurrencyalerting.com bilan bo'lgan holatga o'xshash
       ("foydalanuvchi sandbox yeta olmagan joyni o'zi tekshiradi").
     - **`hyblock.py`** (yangi modul): OAuth2 Client Credentials oqimi
       — `POST /oauth2/token` (`x-api-key` header + Basic Auth
       `client_id:client_secret`) orqali `access_token` olinadi,
       xotirada `expires_in`ga qarab keshlanadi (60s zaxira bilan),
       401 kelsa BIR marta majburiy yangilanadi. `liquidation_heatmap
       (coin, lookback)` — `GET /liquidationHeatmap?coin=BTC&lookback=
       12h` so'raydi, `data` ro'yxatini (`{startingPrice, endingPrice,
       side, size, timestamp}`) qaytaradi. `HYBLOCK_API_KEY`/
       `_CLIENT_ID`/`_CLIENT_SECRET` (Railway'da, bo'sh bo'lsa modul
       jimgina o'chadi) — `config.py`ga qo'shildi.
     - **`chart.py`**: yangi `liquidation_heatmap_chart(buckets, coin,
       lookback)` — narx (Y) va vaqt (X) panjarasida `pcolormesh`
       (`inferno` rang xaritasi) bilan issiqlik xaritasi chizadi (bir
       xil narx+vaqt katagida ikkala tomon — long/short — `size`lari
       QO'SHILADI, chunki bu yerda yo'nalish emas, UMUMIY klaster
       zichligi ko'rsatiladi). `news_chart()`dan/`_draw_candles`dan
       BUTUNLAY ALOHIDA (mavjud shamli grafiklarga tegilmadi).
     - **`bot.py`**: yangi `_liquidation_heatmap_photo(base)` yordamchisi
       — Hyblock heatmap muvaffaqiyatli bo'lsa PNG qaytaradi, aks holda
       `None` (chaqiruvchi shunda MAVJUD shamli grafikka qaytadi —
       xatarsiz fallback, xuddi boshqa manbalar 451/404 bo'lganda
       qanday ishlagan bo'lsa). `_process_liquidation_spike()`: avval
       odatdagidek `_news_render()` chaqiriladi (bu `live_pct`/keyinги
       `finalize_news_outcome` hisobi UCHUN saqlanib qoladi —
       O'ZGARTIRILMADI), so'ng heatmap muvaffaqiyatli bo'lsa faqat
       YUBORILADIGAN RASM heatmap bilan ALMASHTIRILADI. `news_live_job()`:
       `row["source"] == "liquidation"` bo'lsa xuddi shunday heatmap'ga
       urinadi (jonli yangilanish davomida ham heatmap davom etadi).
     - Tekshirildi (mock, production kalitlarisiz): token olish, token
       keshlash (ikkinchi chaqiruvda POST QAYTA yubormasligi), 401'dan
       keyin BIR marta qayta token olish, kalitlar bo'sh bo'lganda
       so'rov umuman yubormaslik, `chart.liquidation_heatmap_chart()`
       haqiqiy PNG chiqarishi (foydalanuvchiga ko'rsatildi) va bo'sh/
       nol ma'lumotda `None` qaytarishi — barchasi tasdiqlandi.
       `test_tracker.py` 9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy Hyblock kalitlari bilan sinalmagan**
       — foydalanuvchidan `HYBLOCK_API_KEY`/`HYBLOCK_CLIENT_ID`/
       `HYBLOCK_CLIENT_SECRET` so'ralmoqda (Railway o'zgaruvchisi
       sifatida, kodga/CLAUDE.md'ga yozilmaydi).

105. **#104'dagi Hyblock Capital PULLIK bo'lib chiqdi (foydalanuvchi
     o'zi tekshirdi: "pullik ekan") — CoinAnk bilan ALMASHTIRILDI.**
     AskUserQuestion orqali yo'l so'ralganda foydalanuvchi savolni
     rad etib, o'zi "upbitdagidek malumotni olib kormaymizmi?" taklif
     qildi — ya'ni Upbit/cryptocurrencyalerting.com'da qanday qilingan
     bo'lsa, brauzer DevTools orqali biror bepul veb-sahifa ortidagi
     ICHKI JSON so'rovini topish. Foydalanuvchi **Claude in Chrome**
     orqali (29 ta amal) buni bajardi: `coinank.com`ning bepul heatmap
     sahifasi ortida `api.coinank.com/api/liqMap/getLiqHeatMap`
     endpoint'ini topdi va **login/token'siz (guest) holatda ham
     Python orqali to'g'ridan-to'g'ri ishlashini shaxsan tekshirdi**
     (200 OK).
     - `hyblock.py` BUTUNLAY O'CHIRILDI (o'rniga endi ishlatilmaydigan,
       pullik xizmat kodini saqlash ma'nosiz), o'rniga **`coinank.py`**
       yozildi — ancha SODDA (OAuth2 yo'q, faqat statik
       `coinank-apikey` header'i). `GET /getLiqHeatMap?exchangeName=
       Binance&symbol=...&interval=...` so'raydi, javobdagi
       `data.liqHeatMap.{data,chartTimeArray,priceArray}` uchligini
       `chart.liquidation_heatmap_chart()` kutgan umumiy `{startingPrice,
       timestamp, size}` shakliga o'giradi (shu sabab `chart.py`ga
       HECH QANDAY o'zgarish kerak bo'lmadi — faqat izohlar/parametr
       nomi `lookback`->`interval`ga yangilandi, mantiq bir xil qoldi).
     - **MUHIM OGOHLANTIRISH** (kodda ham yozilgan): bu RASMIY,
       hujjatlashtirilgan ochiq API EMAS — saytning frontend'i
       ishlatadigan ICHKI chaqiruv. `coinank-apikey` sayt darajasidagi
       STATIK kalit (shaxsiy hisob emas) — istalgan payt CoinAnk
       tomonidan o'zgartirilishi yoki bloklanishi mumkin. Shu sabab
       qattiq kodga yozilmadi, `COINANK_API_KEY` (Railway o'zgaruvchisi)
       orqali beriladi — agar kelajakda ishlamay qolsa, xuddi shu
       usulda (DevTools -> Network -> `getLiqHeatMap`) qayta olib,
       FAQAT o'zgaruvchini yangilash kifoya (qayta deploy shart emas).
     - `config.py`: `HYBLOCK_*` o'chirildi, `COINANK_API_KEY`/
       `COINANK_INTERVAL` (standart `"1d"`) qo'shildi.
     - `bot.py`: `import hyblock` -> `import coinank`,
       `_liquidation_heatmap_photo()` endi ikkita parametr oladi
       (`symbol` — CoinAnk so'rovi uchun to'liq juftlik, `base` —
       grafik sarlavhasi uchun) — CoinAnk'ning `symbol` parametri
       Hyblock'ning `coin`idan farqli, quote QO'SHILGAN holda kerak
       (masalan "ETHUSDT", "BTC" emas).
     - Tekshirildi (mock, foydalanuvchi yuborgan haqiqiy javob
       namunasiga asoslanib): to'g'ri parametrlar (`symbol`,
       `exchangeName=Binance`, `coinank-apikey` header) bilan so'ralishi,
       `size=0` nuqtalarning chiqarib tashlanishi, `[xIndex,yIndex,size]`
       uchliklarning `chartTimeArray`/`priceArray` orqali to'g'ri
       narx/vaqtga o'girilishi, o'chirilgan holatda so'rov umuman
       yubormasligi, `success:false` javobida `None` qaytarishi va
       yakuniy PNG chiqishi — barchasi tasdiqlandi (rasm foydalanuvchiga
       ko'rsatildi). `test_tracker.py` 9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy `coinank-apikey` bilan sinalmagan**
       — foydalanuvchi yuborgan kalit Railway'ga qo'yilgach keyingi
       deployda tasdiqlanadi.

106. **`/heatmaptest` admin buyrug'i qo'shildi** — CoinAnk heatmap
     zanjirini haqiqiy likvidatsiya hodisasini kutmasdan sinash uchun
     (`/charttest`ning heatmap versiyasi). `/heatmaptest ETH` — tikerni
     MEXC orqali tasdiqlaydi, `_liquidation_heatmap_photo()`ni
     to'g'ridan-to'g'ri chaqiradi, natijani (rasm yoki xato sababi)
     SHU CHATGA yuboradi — kanalga POSTLAMAYDI. `set_my_commands`ga
     ataylab qo'shilmagan (faqat super-admin, `/charttest` qanday
     bo'lsa xuddi shunday).
     - Haqiqiy `COINANK_API_KEY` (foydalanuvchi yuborgan) Railway
       o'zgaruvchisiga qo'yildi. Keyingi tekshiruv: `/heatmaptest`
       orqali production'da chindan ishlashini tasdiqlash (sandbox
       `api.coinank.com`ni bloklagani uchun bu yerdan sinab bo'lmadi —
       `curl` "CONNECT tunnel failed, response 403" bilan rad etdi).

107. **CoinAnk ham ishlamadi — production'da 403 "system error" qaytardi
     (server/datacenter IP bloklangan ko'rinadi, Binance 451'iga
     o'xshash, lekin geografik emas — botga qarshi himoya). Brauzerga
     o'xshash `Origin`/`Referer`/Chrome User-Agent sarlavhalari
     qo'shib ko'rildi — YORDAM BERMADI, xato o'zgarmadi. Foydalanuvchi:
     "shamda qolaqolsin" — heatmap g'oyasidan BUTUNLAY voz kechildi.**
     - `coinank.py` o'chirildi, `chart.py`dagi `liquidation_heatmap_chart()`
       (va faqat shu yerda ishlatilgan `import numpy as np`) olib
       tashlandi, `config.py`dagi `COINANK_API_KEY`/`COINANK_INTERVAL`
       o'chirildi, `bot.py`dagi barcha izlar (`import coinank`,
       `_liquidation_heatmap_photo()`, ikkala chaqiruv joyi —
       `_process_liquidation_spike()` va `news_live_job()`,
       `/heatmaptest` buyrug'i va uning handler ro'yxatdan
       o'tkazilishi) butunlay olib tashlandi. `COINANK_API_KEY`
       Railway'da bo'shatildi.
     - Likvidatsiya posti #101'dagi (klines `limit` dinamik hisoblash
       tuzatilgandan keyingi) holatiga to'liq qaytdi — faqat oddiy
       shamli grafik, hech qanday heatmap.
     - **To'liq saboq (#98-#107 yo'li)**: CoinGlass ($699/oy) ->
       Hyblock Capital (amalda pullik) -> CoinAnk (bepul ko'rindi,
       lekin server IP bloklandi) — UCHALASI HAM ishlamadi, ikkitasi
       narx, bittasi botga qarshi himoya sababli. Xulosa: "brauzerda
       bepul ko'ringan narsa" serverdan (Railway) doim ham ishlayvermaydi
       — buni ANIQ tasdiqlash uchun albatta production'da (sandbox'da
       emas) sinash kerak, xuddi shu holatda ham bo'lgani kabi.
     - `test_tracker.py` 9/9 — o'zgarmadi (bu butun epizod davomida
       hech qachon buzilmagan).

108. **Foydalanuvchi Hyblock Capital veb-sahifasidagi ko'rinishni
     yoqtirib, "jurnaldagi kiritilgan signallarga ham qoysak bo'ladimi?"
     so'radi — HAQIQIY MEXC savdo ma'lumotidan Volume + Volume Delta
     panellari endi HAM hajm portlashi (surge) postida, HAM jurnal
     signal grafiklarida (`setup_chart()`/`signal_chart()`) ishlaydi.**
     - Foydalanuvchi tasdiqladi: jurnal grafiklari (`_render()` orqali,
       `setup_chart()` — signal E'LON QILINGANDA, `signal_chart()` —
       YOPILGANDA) FAQAT BIR MARTA chiziladi, News Trade AI'ning har-
       4-soniyalik jonli yangilanishidek TAKROR emas — shuning uchun
       MEXC tezlik chegarasi xavfi bu yerda YO'Q, xavfsiz qo'shildi.
     - `exchange.py`: `_agg_trades(symbol, start_ms, end_ms)` — MEXC
       `/aggTrades`ni SAHIFALAB (`startTime`ni oxirgi savdodan keyingiga
       surib) oladi, 429/tarmoq xatosida QISMAN natija bilan jimgina
       to'xtaydi, `AGG_TRADES_MAX=60000` xavfsizlik devori bilan.
       `volume_delta_profile(symbol, start_ms, end_ms, lo, hi, n_bins)` —
       `m` (`isBuyerMaker`) maydoni orqali xarid/sotuvni ajratib, narx
       darajasi bo'yicha `(vol_bins, delta_bins)` qaytaradi.
     - `chart.py`: `_draw_side_profiles()` — Volume/Volume Delta
       panellarini chizuvchi UMUMIY yordamchi (`_render()` va
       `surge_profile_chart()` ikkalasida ham ishlatiladi, kod
       takrorlanishining oldini olish uchun). `_render()`ga ixtiyoriy
       `vol_bins`/`delta_bins`/`bin_lo`/`bin_size` parametrlari qo'shildi
       — berilsa uch ustunli (GridSpec: narx+Volume+Volume Delta)
       joylashuvga o'tadi, berilmasa (barcha ESKI chaqiruvlar) xatti-
       harakat BUTUNLAY O'ZGARMAYDI (bitta o'qli, ichki hajm profili
       bilan). `_delta_profile()` — `setup_chart()`/`signal_chart()`
       uchun umumiy: FAQAT kripto uchun (aksiya/forex'da tarixiy savdo
       ma'lumoti yo'q), oxirgi `DELTA_WINDOW_MS` (48 soat — #107'dagi
       MEXC `limit=1000` cheklovi sababli 30 kun EMAS) ichidan hisoblaydi,
       har qanday xato — `None` (chaqiruvchi ODDIY, profilsiz grafikka
       xatarsiz qaytadi).
     - `db.py`: yangi `profile_data JSONB` ustuni (`news_events`) +
       `set_news_profile(event_id, vol_bins, delta_bins, bin_lo,
       bin_size)` — surge posti uchun BIR MARTA hisoblangan profilni
       saqlaydi. Haqiqiy Postgres bilan JSONB yozish/o'qish (`$2::jsonb`
       cast, asyncpg bu ustunni xom JSON matni sifatida qaytaradi)
       TASDIQLANDI.
     - `bot.py`: `_news_render()` ikkiga bo'lindi — `_news_candles()`
       (shamlar/`news_idx`/`live_pct`ni hisoblaydi, RASM CHIZMAYDI) va
       yupqa `_news_render()` (`chart.news_chart()` chizadi, BARCHA ESKI
       chaqiruvchilar — SEC/listing/likvidatsiya — o'zgarishsiz davom
       etadi). `_process_surge_candidate()`: endi `_news_candles()` +
       `exchange.volume_delta_profile()` (48 soat) chaqiradi, muvaffaqiyatli
       bo'lsa `chart.surge_profile_chart()`, aks holda oddiy
       `chart.news_chart()` (fallback) — natija `db.set_news_profile()`
       bilan saqlanadi. `news_live_job()`: `row["profile_data"]` mavjud
       bo'lsa CACHED bin'lar + YANGI shamlar bilan `chart.surge_profile_
       chart()` chaqiradi (exchange'ga QAYTA so'rov YO'Q), aks holda
       eski `_news_render()` yo'li.
     - Tekshirildi: (1) `_agg_trades()` sahifalash (2 sahifa, `startTime`
       to'g'ri surilishi), 429'da qisman natija; (2) xarid/sotuv `m`
       maydoni orqali to'g'ri ajratilishi; (3) `chart._delta_profile()`
       faqat kripto uchun ishlashi va MEXC xatosida `None` qaytarishi;
       (4) `setup_chart()`/`signal_chart()` profilli VA profilsiz
       (forex, xato) holatlarda PNG chiqarishi; (5) haqiqiy Postgres
       bilan `profile_data` JSONB round-trip. Barcha natija rasmlari
       foydalanuvchiga ko'rsatildi (2 marta — birinchi versiyada
       "volume juda noaniq" fikri bo'yicha soxta test ma'lumoti
       realroq qilib qayta chizildi). `test_tracker.py` 9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy hajm portlashi/jurnal signali bilan
       tasdiqlanmagan** — keyingi haqiqiy surge hodisasi yoki jurnal
       signalida Railway logi orqali tekshirilishi kerak.

109. **Foydalanuvchi (ARIAUSDT misolidan keyin): "O'zi taym freym tanlansa
     natija ham o'sha taymda keladimi?" -> "Yoq, buni tuzatish kerak.
     Tanlangan taym freymda natijani yuborishi kerak."** AskUserQuestion
     orqali aniqlashtirildi: foydalanuvchi XAVFSIZ variantni tanladi —
     TP/SL ANIQLASH hamon 1 daqiqalik aniqlikda qoladi (`tracker.py`ga
     tegilmadi, #37'dagi qaror to'g'ri edi), FAQAT ko'RSATISH (yopilish
     grafigi) izchil bo'lishi kerak edi.
     - **Topilgan haqiqiy bo'shliq**: `preview_kb()`da UCHTA tanlov bor —
       "🖼 Yuborgan rasmim bilan"/"🖼 Rasm yuklash" (pic), "📈 Bot grafikni
       aniqlasin" (okc -> tf_kb), "📝 Rasmsiz davom etish" (nopic). Taym
       freym FAQAT "okc" yo'lida so'ralardi. Lekin **yopilish grafigi
       (`chart.signal_chart()`) HAR DOIM avtomatik chiziladi**, foydalanuvchi
       ochilishda "pic"/"nopic" tanlagan bo'lsa ham — bu holatlarda
       `chart_tf` NULL qolib, standart 15m'ga tushib qolardi (aynan
       ARIAUSDT holati).
     - **Tuzatish**: "pic" (mavjud fayl bilan), "nopic" va rasm-yuklash
       (`AWAITING_SIGNAL_PHOTO`) yo'llarining HAMMASI endi ham `tf_kb()`
       ko'rsatadi ("Yopilgandagi natija grafigi qaysi taym freymda
       chizilsin?" matni bilan) — FARQI: yangi `item["want_bot_chart"]`
       bayrog'i `False` qilib belgilanadi (faqat "okc" yo'lida `True`).
       `"tf"` handler'ida endi shu bayroq tekshiriladi: `True` bo'lsa
       OCHILISH uchun ham bot grafigi chiziladi (`chart.setup_chart()`),
       `False` bo'lsa faqat `chart_tf` saqlanadi va OCHILISH grafigisiz
       (yoki foydalanuvchi rasmi bilan) davom etadi — YOPILISH grafigi
       baribir keyinroq shu saqlangan `chart_tf`da chiziladi.
     - Natija: endi QANDAY variant tanlansa ham, `chart_tf` HECH QACHON
       NULL qolmaydi (standart 15m'ga tayanish yo'qoladi) — yopilish
       grafigi doim foydalanuvchi bilib tanlagan taym freymda chiqadi.

110. **Foydalanuvchi: "shaxsiy kabinetda nega natija grafik bilan
     kelmayabti? Buni tuzatgan edikku?"** — aniqlashtirildi: Telegram'dagi
     ShAXSIY chat (bot bilan DM) haqida, "yopish" TUGMASINI QO'LDA
     bosilgandagi holat.
     - **Haqiqiy xato topildi**: avtomatik yopilish (TP/SL tekkanda,
       `poll_job`/`tracker` orqali) shaxsiy workspace uchun grafikni
       TO'G'RI yuborardi (`elif ws["type"] == "personal":` shoxchasi bor
       edi) — LEKIN **qo'lda yopish** (`on_close_confirm()`, "Yopish"
       tugmasi) faqat `if ws["type"] == "group" and ws["group_chat_id"]:`
       shoxchasiga ega edi — shaxsiy workspace uchun HECH QANDAY qo'shimcha
       xabar/grafik yuborilmasdi, faqat asl xabar matni tahrirlanardi.
     - **Tuzatish**: `on_close_confirm()`da endi `ws["type"] in ("group",
       "personal")` ikkalasi uchun ham grafik (`chart.signal_chart()`)
       tayyorlanadi; keyin ICHKARIDA `if.../elif ws["type"] == "personal"`
       orqali guruh yoki `ws["owner_id"]`ga (shaxsiy DM) mos ravishda
       yuboriladi — bu naqsh avtomatik-yopilish yo'lidagi (`on_button`
       ichidagi poll_job hodisa handleri, ~qator 2426) mavjud "personal"
       shoxchasi bilan BIR XIL uslubda yozildi.

111. **Foydalanuvchi: "economik xabarlarni natijasi nega kelmayabti?"**
     AskUserQuestion orqali aniqlashtirildi ("Boshqa narsa" javobi, misol
     bilan): bu digest/eslatma (#17, ishlab turibdi) haqida EMAS —
     foydalanuvchi natija (`actual`) chiqqach BATAFSIL xabar (teglar,
     "AQSh - KATEGORIYA - KO'RSATKICH (oy):" sarlavhasi, har bir metrika
     uchun oylik/yillik "kutilgan/oldingi" qatorlari) VA shu yangilikning
     BTC narxiga ta'sirini (grafik bilan) xohlagan — o'zining haqiqiy
     misolini (PCE narx indeksasi posti) aynan shu formatda yuborgan.
     - **Yangi topilma**: `econcalendar.py` `actual` maydonini UMUMAN
       o'qimasdi (faqat `forecast`/`previous`) — Forex Factory'ning
       HAFTALIK fayli natija chiqqach shu maydonni O'ZI to'ldiradi,
       alohida so'rov shart emas (faqat mavjud 30-daqiqalik keshni
       kuting). Bu — yangi funksiyaning yagona texnik noaniqligi edi,
       endi tasdiqlandi (mock javob bilan sinaldi — bu domen ham
       sandbox'da bloklangan, production Railway logi orqali
       tasdiqlanishi kerak).
     - **Arxitektura qarori — YANGI infratuzilma emas, MAVJUDINI qayta
       ishlatish**: #108'dagi surge/SEC quvuri (`news_events` jadvali +
       `_news_render()`/`_news_candles()` + `news_live_job()`) allaqachon
       aynan shu narsani qiladi — hodisa post qilinadi, keyin
       `NEWS_LIVE_MINUTES` davomida narx grafigi avtomatik yangilanadi.
       Shuning uchun HECH QANDAY yangi jadval/ustun QO'SHILMADI — faqat
       `source="econ"`, `symbol="BTCUSDT"`, `market="crypto"` bilan bitta
       yangi `news_events` qatori yoziladi, qolgani (jonli % kuzatuv,
       grafik sarlavhasidagi `{symbol} ({live_pct:+.2f}%)`) BEPUL keladi.
     - **newsai.py**: yangi `econ_result(events)` — `analyze()` andozasida,
       LEKIN butun xabar matnini (teglar, sarlavha, har bir metrika
       qatori) TO'LIQ Claude'ga yozdiradi (qattiq shablon + foydalanuvchi
       bergan aynan o'zi misol PROMPT ichida) — bir xil `when` vaqtida
       chiqqan bir nechta ko'rsatkich (masalan oylik+yillik PCE) BITTA
       guruh sifatida uzatiladi, Claude ularni bitta xabarda birlashtiradi.
       `is_market_moving=false` bo'lsa (arzimas ko'rsatkich) chaqiruvchi
       postlamaydi.
     - **bot.py — `econ_job()`ga 3-bo'lim qo'shildi** (yangi alohida job
       EMAS, mavjud 60s tsiklga qo'shimcha): `actual` to'ldirilgan va
       `ECON_RESULT_LOOKBACK_MINUTES` (standart 180) ichida chiqqan
       hodisalar `when` bo'yicha guruhlanadi; `econ_calendar_state`
       (`kind="result"`) orqali AVVAL belgilanadi (Claude chaqiruvi/post
       muvaffaqiyatsiz bo'lsa ham qayta urinilmaydi — #17'dagi digest
       naqshi bilan bir xil); `newsai.econ_result()` natijasi ->
       `db.insert_news_event(source="econ", symbol="BTCUSDT", ...)` ->
       `_news_render("BTCUSDT", "crypto", when, label="BTC")` -> post ->
       `db.set_news_message(..., render_tf="1m", render_label="BTC")` —
       shundan keyin `news_live_job()` uni BOSHQA HECH QANDAY o'zgarishsiz
       avtomatik jonli yangilaydi (umumiy `active_live_events()` so'rovi
       `source`ga qaramaydi).
     - **config.py**: `ECON_RESULT_LOOKBACK_MINUTES=180` — funksiya
       birinchi marta ishga tushganda (yoki uzoq to'xtab qolgandan keyin)
       haftaning ESKI natijalarini birdaniga postlab tashlamasligi uchun.
     - Tekshirildi (mock): (1) `econcalendar.fetch_week()` `actual`ni
       to'g'ri o'qishi va past-ta'sirli hodisani hamon chiqarib
       tashlashi; (2) `newsai.econ_result()` — client yo'q/JSON bo'lmagan
       javob holatlarida xavfsiz `None`; (3) `econ_job()` uch xil
       hodisadan (actual bor+yaqin / actual yo'q / actual bor lekin
       ESKI) FAQAT to'g'risini postlashi, `insert_news_event`/`set_news_
       message` parametrlari to'g'ri uzatilishi, ikkinchi chaqiriqda
       TAKRORIY post YO'Qligi. `test_tracker.py` 9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy natija bilan tasdiqlanmagan** —
       keyingi haqiqiy AQSH makro relizida (masalan navbatdagi PCE/CPI/NFP)
       Railway logi orqali tekshirilishi kerak: `actual` maydoni
       haqiqatan kelayaptimi, Claude formatlash to'g'rimi, BTC grafigi
       to'g'ri postlanayaptimi.

112. **Foydalanuvchi (MOVRUSDT surge post skrinshoti bilan): "nega movr
     tokenini kech yubordi?"** Sabab topildi: `volume_snapshot_job` 24
     soatlik hajmni bazaga FAQAT `SURGE_SNAPSHOT_HOURS` (avvalgi qiymat:
     4) soatda bir yozardi, `surge_scan_job` esa shu bazadagi "oxirgi"
     yozuvni har 30 daqiqada tekshirardi — ya'ni portlash BOSHLANGANDAN
     keyin bazaga yozilishi uchun 4 soatgacha, keyin aniqlanishi uchun
     yana 30 daqiqagacha, jami ~4.5 soatgacha kechikish bo'lishi mumkin
     edi (MOVR aynan shunday kech ketgan).
     - **Tuzatish**: `SURGE_SNAPSHOT_HOURS` standart qiymati 4 -> 1
       (`config.py`). `exchange.volume_ticker_24hr()` — barcha juftliklar
       uchun BITTA bulk so'rov (har juftlikka alohida emas), shuning
       uchun soatiga bir chaqirish tezlik chegarasiga xavf solmaydi.
       Bazaviy o'rtacha (`SURGE_BASELINE_EXCLUDE_HOURS=12`,
       `min_snapshots=3`) mantig'iga tegilmadi — faqat ko'proq/tezroq
       yozuv to'planadi, kechikish endi ~4.5 soat o'rniga ~1.5 soatgacha.
     - `test_tracker.py` 9/9 — o'zgarmadi (`tracker.py`ga tegilmadi).

113. **Foydalanuvchi (likvidatsiya post skrinshoti bilan): "1 million
     dollorni 1.123,64K qilib yuboryabti tog'irlash kerak."** Xato
     topildi: `_fmt_usd_k()` HAR DOIM 1000ga bo'lib "K" qo'shardi —
     $1.123.640 kabi million miqdorlar "1.123,64K" bo'lib chiqib, "1
     mingga yaqin" deb chalkash o'qilardi.
     - **Tuzatish**: `value_usd >= 1_000_000` bo'lsa endi 1 000 000ga
       bo'linib "M" qo'shiladi (masalan "1,12M"), aks holda eskicha "K"
       (mingda). Yagona chaqiruvchi joyi — `_process_liquidation_spike()`
       likvidatsiya xabari.
     - Tekshirildi: 1.123.640 -> "1,12M", 533.890 -> "533,89K" (o'zgarmadi),
       chegara holatlari (999.999 -> "1.000,00K", 1.000.000 -> "1,00M").
       `test_tracker.py` 9/9 — o'zgarmadi.

114. **Foydalanuvchi (AASTUSDT/QAITUSDT portlash post skrinshotlari
     bilan): "Delta chiqmadi avvalgidek keklayapti portlash."** Ya'ni
     #108'da qo'shilgan Volume/Volume Delta ikki panelli grafik o'rniga
     ESKI (profilsiz, faqat bitta ichki hajm ustuni) ko'rinish qaytib
     kelayapti — bu `_process_surge_candidate()`ning `chart.news_chart()`
     FALLBACK yo'liga tushayotganini bildiradi (`exchange.volume_delta_
     profile()` `None` qaytarayotgani uchun).
     - **Ildiz sabab topildi**: `exchange.py`da MEXC `/api/v3` — Binance
       spot API'ni deyarli aynan oynaydi (fayl boshidagi izohga qarang),
       Binance'ning HUJJATLASHTIRILGAN cheklovi bo'yicha `/aggTrades`da
       `startTime` VA `endTime` ikkalasi ham berilsa, ular orasidagi FARQ
       1 SOATDAN KICHIK bo'lishi SHART. `_agg_trades()` esa 48 soatlik
       DELTA_WINDOW_MS oynasini BUTUNLIGICHA (`endTime=end_ms` o'zgarmas)
       BITTA so'rovda yuborardi — bu MEXC tomonidan doim rad etilib
       (400/bo'sh natija), `volume_delta_profile()` HAR DOIM `None`
       qaytarardi. Bu #108'dagi mock testlarda ANIQLANMAGAN edi, chunki
       ular `_client.get()`ni to'g'ridan-to'g'ri mocklab, MEXC'ning bu
       real vaqt-oyna cheklovini simulyatsiya qilmagan edi.
     - **Tuzatish**: `_agg_trades()` endi IKKI qavatli tsikl — TASHQI
       tsikl 48 soatlik oynani `AGG_TRADES_WINDOW_MS=55 daqiqa`lik
       kichik oynalarga bo'lib-bo'lib so'raydi (har biri < 1 soat, MEXC
       chegarasidan xavfsiz), ICHKI tsikl esa har bir kichik oyna ICHIDA
       (agar 1000 tadan ko'p savdo bo'lsa) avvalgidek `startTime`ni
       surib sahifalaydi. 400-499 status endi BUTUN funksiyani emas,
       FAQAT shu kichik oynani to'xtatadi (keyingi oynaga o'tiladi);
       429 esa hamon BUTUN funksiyani to'xtatadi (tezlik chegarasi —
       qayta urinish xavfli).
     - Tekshirildi (mock): MEXC'ning haqiqiy >1 soat cheklovi simulyatsiya
       qilindi (`endTime-startTime>1soat` bo'lsa 400) — ESKI (bitta
       so'rov) yondashuv 400 bilan muvaffaqiyatsiz bo'lishi, YANGI
       (oynali) yondashuv esa 48 soatlik oynadagi (oxirgi 30 daqiqadagi)
       savdoni MUVAFFAQIYATLI topishi va HECH BIR so'rov 1 soatdan
       oshmasligi tasdiqlandi (53 so'rov/nomzod — kam-tez-tez chaqiriladi,
       muammo emas). Eski pagination/429/xarid-sotuv testlari (#108)
       o'zgarishsiz 9/9 o'tdi. `test_tracker.py` 9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy portlash hodisasi bilan
       tasdiqlanmagan** — keyingi surge postida Railway logi orqali
       (yoki rasmning o'zida Volume+Delta ikki panel ko'rinishi bilan)
       tekshirilishi kerak.

115. **Foydalanuvchi (TACUSDT surge skrinshoti bilan): "Bu kechagi kungini
     xisoblayabtiyu? Nega bunaqa? Keyin chartni o'rtaroqqa surish kerak
     hammasi tiqlib qolgan. Portlash schemasini jiddiy o'zgartirishimiz
     kerak. Kech kelgan xabar hechkimga foyda bermaydi."** Uchta alohida
     narsa: (1) "Portlash" belgisi noto'g'ri shamda, (2) grafik joylashuvi
     tiqilib qolgan, (3) umuman kechikish hali ham katta.
     - **(1) "Kechagi kun" xatosi — ildiz sabab topildi**: `_news_candles()`
       (bot.py, barcha post turlari — SEC/surge/likvidatsiya/econ uchun
       UMUMIY) `news_idx`ni shamning `close_ms` (davr OXIRI)ga ENG YAQINini
       qidirib topardi. Lekin HALI TUGAMAGAN (joriy) sham uchun `close_ms`
       — davr OXIRI, ya'ni "1d"da BUGUN KECHQURUN (KELAJAKDA). Kunning ilk
       soatlarida "hozir"gacha bo'lgan masofa "bugun oxiri"gacha nisbatan
       "kecha oxiri"gacha YAQINROQ chiqib, `news_idx` bir sham OLDINGA
       (kechagiga) siljib qolardi — aynan TACUSDT'da ko'ringan xato.
       **Tuzatish**: endi `event_ms` qaysi shamning `[open_ms, close_ms)`
       oralig'iga TUSHISHINI qidiradi (joriy tugamagan sham uchun ham
       to'g'ri — `open_ms` allaqachon o'tgan, `event_ms` shu oraliqda),
       eski masofaviy usul faqat FALLBACK sifatida qoladi.
     - **(2) Tiqilib qolish**: `chart.surge_profile_chart()` narx panelida
       O'NG TOMONDA umuman bo'sh joy yo'q edi (`xlim` to'g'ridan-to'g'ri
       oxirgi shamda tugardi) — boshqa barcha grafik funksiyalarida
       (`_render()`/`news_chart()`) bor `right_pad` shu yerda YO'Q edi.
       Endi qo'shildi (`max(6.0, len(candles)*0.3)`), oxirgi sham va
       "Portlash" yorlig'i Volume panelidan ajralib turadi.
     - **(3) Kechikish — foydalanuvchi tafsilot berishni istamadi
       ("yuqorida bergan variantga o'zgartiraylik"), shuning uchun o'zim
       qaror qildim**: `SURGE_SNAPSHOT_HOURS` yana qisqartirildi (1 -> 0.25,
       ya'ni 15 daqiqa — bitta bulk so'rov bo'lgani uchun hamon xavfsiz),
       `surge_scan_job`ning qattiq yozilgan 1800s (30 daqiqa) intervali
       endi yangi `config.SURGE_SCAN_SECONDS=300` (5 daqiqa) bilan
       almashtirildi. Eng yomon holatda kechikish: ~4.5 soat (#108 oldin)
       -> ~1.5 soat (#112) -> endi **~20 daqiqa**.
     - Tekshirildi (mock): `news_idx` tuzatishi — sun'iy "joriy kun ertalab
       soat 02:00" holatida ESKI kod kechagi shamni tanlashi, YANGI kod
       to'g'ri BUGUNGI (oxirgi) shamni tanlashi isbotlandi. Vizual: mock
       ma'lumot bilan qayta chizilgan rasm foydalanuvchiga yuborildi —
       "Portlash" endi oxirgi shamda, o'ng tomonda bo'sh joy bor. Eski
       profil/pagination testlari (#108, #114) o'zgarishsiz o'tdi.
       `test_tracker.py` 9/9 — o'zgarmadi.
     - **Hali production'da tasdiqlanmagan** — keyingi haqiqiy portlash
       hodisasida Railway logi + kanaldagi rasmning o'zi orqali
       tekshirilishi kerak (news_idx to'g'ri shamda, grafik tiqilib
       qolmagan, kechikish kamaygan).

116. **Foydalanuvchi: boshqa bir botning "Big Whales Buy Activity" xabar
     namunasini yuborib, "Kunlik savdo hajmidan 10% baland summa kirsa
     buyga ham sellga ham xabar keladigan" funksiya so'radi.** AskUserQuestion
     orqali qamrov aniqlashtirildi: (1) FAQAT portlash nomzodlarida
     (butun bozor EMAS — MEXC individual savdolarni HAR juftlik uchun
     ALOHIDA so'rov talab qiladi, yuzlab juftlikda bu tezlik chegarasiga
     zarba berardi; portlash nomzodlari esa bir vaqtda kam sonli bo'ladi,
     xavfsiz), (2) mavjud News Trade AI kanaliga (alohida kanal shart emas).
     - **Arxitektura — deyarli hech qanday YANGI infratuzilma shart
       bo'lmadi**: `db.active_live_events()` (allaqachon `news_live_job`
       ishlatadigan, `source`ga qaramaydigan so'rov) orqali "hozir jonli
       kuzatilayotgan portlash hodisalari" ro'yxati olinadi (yangi so'rov
       shart emas), `exchange._agg_trades()` (#114'da tuzatilgan, MEXC
       1-soatlik oyna cheklovini hisobga oluvchi) orqali so'nggi
       `WHALE_WINDOW_MINUTES` (15) daqiqalik savdolar olinadi, `m`
       (isBuyerMaker) maydoni orqali xarid/sotuv ajratiladi.
     - **`db.py`**: yangi `latest_volume_snapshot(symbol)` — bitta
       juftlikning eng so'nggi USDT hajmi (`volume_snapshots`dan, allaqachon
       `exchange.volume_ticker_24hr()`ning `quoteVolume`i — USDT, aynan
       kerakli birlik).
     - **`bot.py` — yangi `whale_scan_job()`** (`WHALE_SCAN_SECONDS=120`da
       bir): aktiv portlash tangalarini oladi, har biri uchun 24s hajm +
       so'nggi 15 daqiqalik savdolarni oladi, xarid VA sotuv summasini
       (USDT) ALOHIDA hisoblaydi; qaysi tomon 24s hajmning `WHALE_MIN_
       PCT=10` foizidan OSHSA — o'sha tomon uchun ALOHIDA xabar (grafiksiz,
       oddiy matn, foydalanuvchi namunasiga o'xshash format: miqdor+tanga,
       narx+% o'zgarish, hajm+% ulush, davomiylik, 24s hajm). Ikkalasi
       ham chegaradan oshsa — ikkita alohida xabar (buy va sell).
     - **Dedup**: `news_events.source="whale"`, `external_key=
       "whale:{symbol}:{sana}:{buy|sell}"` — mavjud UNIQUE cheklov orqali
       (SEC/surge bilan bir xil naqsh), kuniga bitta tanga+tomon uchun
       bitta xabar. `active_live_events()`ga ta'sir qilmasligi uchun
       `message_id`/`render_tf` ATAYLAB o'rnatilmaydi (faqat dedup uchun
       yozuv, jonli yangilanish shart emas — bu bir martalik matn xabar).
     - **`config.py`**: `WHALE_MIN_PCT=10`, `WHALE_WINDOW_MINUTES=15`,
       `WHALE_SCAN_SECONDS=120`.
     - Miqdor formatlash (`_fmt_usd_k` — #113'dagi M/K tuzatishi) va narx
       formatlash (`_fmt_price`) — mavjud yordamchilar QAYTA ishlatildi,
       yangi funksiya yozilmadi.
     - Tekshirildi (mock): (1) faqat 10% chegaradan OSHGAN tomon (buy)
       uchun xabar yozilishi, sotuv (chegaradan past) e'tiborga
       olinmasligi, boshqa `source` (SEC) va `symbol=None` qatorlar
       chetlab o'tilishi; (2) xabar matni to'g'ri formatlanishi (miqdor,
       narx%, hajm%, davomiylik, 24s hajm barchasi to'g'ri hisoblangan);
       (3) dedup — `insert_news_event` `None` qaytarsa qayta yubormaslik;
       (4) 24s hajm topilmasa xavfsiz o'tkazib yuborish. `test_tracker.py`
       9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy kit faolligi bilan tasdiqlanmagan** —
       birinchi haqiqiy portlash+kit faolligi to'qnashganda Railway logi
       orqali tekshirilishi kerak.

117. **Foydalanuvchi: "Bunga ham 1D grafik bo'lishi kerak."** (#116'dagi
     kit faolligi xabariga nisbatan — u matn-only edi.) Boshqa BARCHA post
     turlari (SEC/surge/likvidatsiya/econ) grafik bilan keladi, kit
     faolligi shu naqshdan chiqib qolgan edi.
     - **Tuzatish**: `whale_scan_job()` endi `_news_render()` (mavjud,
       barcha oddiy — profilsiz — post turlari ishlatadigan umumiy
       funksiya) orqali "1d" grafik chizadi, portlashdagi bilan bir xil
       oyna (`SURGE_DECLINE_DAYS` kunlik). Belgi rangi/yorlig'i tomonga
       qarab: xarid — YASHIL "Xarid", sotuv — QIZIL "Sotuv" (likvidatsiya
       postidagi `marker_color` naqshi bilan bir xil). Matn (`caption`)
       o'zgarishsiz qoladi, `db.set_news_message(render_tf="1d", ...)`
       orqali endi `news_live_job()` grafikni BOSHQA hech qanday
       o'zgarishsiz avtomatik jonli yangilaydi (boshqa turlar bilan bir xil).
       Grafik yasalmasa (`_news_render()` `None`/xato qaytarsa) — avvalgidek
       matn-only postga xavfsiz qaytadi.
     - Tekshirildi (mock): (1) grafik muvaffaqiyatli bo'lsa `send_photo` +
       `set_news_message(render_tf="1d", render_label="Xarid", ...)` to'g'ri
       chaqirilishi; (2) grafik topilmasa matn-only (`send_message`)
       fallback ishlashi. Vizual: mock ma'lumot bilan chizilgan namuna
       (KERNELUSDT, YASHIL "Xarid" belgisi, +12.00%) News Trade AI
       uslubiga mos ekanligi tasdiqlandi. `test_tracker.py` 9/9 —
       o'zgarmadi.

118. **Foydalanuvchi: "Portlash habaridagi grafik bilan bir xil bo'lsin.
     Volume+delta."** (#117'da qo'shilgan grafik oddiy — profilsiz —
     `news_chart()` edi.)
     - **Yechim — MAVJUD profilni QAYTA ISHLATISH, yangi so'rov EMAS**:
       kit hodisasi doim shu tanga PORTLASH sifatida ALLAQACHON
       kuzatilayotgan payt yuz beradi (`whale_scan_job()` faqat surge
       nomzodlarini tekshiradi, #116), demak o'sha portlash hodisasi
       UCHUN ALLAQACHON hisoblangan Volume/Volume Delta profili
       (`news_events.profile_data`, #108'da qo'shilgan, 48 soatlik
       haqiqiy MEXC savdolaridan) bazada BOR. `whale_scan_job()` endi
       `db.active_live_events()`dan qaytgan surge qatorining
       `profile_data`sini o'qiydi (`surge_rows` endi symbol->QATOR
       xaritasi, faqat symbol to'plami emas) va bo'lsa `chart.
       surge_profile_chart()`ga TO'G'RIDAN-TO'G'RI uzatadi — MEXC'ga
       QO'SHIMCHA so'rov YO'Q, va ikkala xabar (portlash + kit) AYNAN
       BIR XIL profil ma'lumotini ko'rsatadi (foydalanuvchi so'ragan
       aynan shu). Profil topilmasa (masalan portlash chizilganda
       xato bo'lgan) — #117'dagi oddiy (marker rangli) grafikka
       xavfsiz qaytadi.
     - Kit hodisasining O'ZIGA ham `db.set_news_profile()` bilan bin'lar
       nusxalanadi — shunda `news_live_job()` ham uni keyingi jonli
       yangilanishlarda QAYTA SO'RAMASDAN xuddi shu profilli grafikni
       chizadi (surge live-update yo'lining AYNAN o'zi).
     - Tekshirildi (mock): (1) profil MAVJUD bo'lganda `surge_profile_
       chart()` (Volume+Delta) chaqirilishi, oddiy `news_chart()`
       chaqirilMASLIGI, profil kit hodisasiga ham nusxalanishi; (2) profil
       YO'Q bo'lganda oddiy `news_chart()` (marker rangi bilan) fallback
       ishlashi. Eski dedup/matn-format/24s-hajm-yo'q testlari (#116) ham
       yangilangan mocklar bilan qayta o'tkazildi. `test_tracker.py` 9/9 —
       o'zgarmadi.

119. **Foydalanuvchi: "⏰ Diqqat, 15 daqiqa keyin: 🇺🇸 Unemployment Claims —
     Shuni natijasi kelmadi."** (#111'da qo'shilgan econ natija funksiyasi
     haqida.) Railway logi orqali aniqlandi: aynan shu hodisa vaqti atrofida
     (`12:33:46 UTC` — AQSH haftalik ish o'rinlari hisoboti odatda 8:30 ET
     = shu payt) `econcalendar.fetch_week()` **429 (Too Many Requests)**
     qaytargan (`nfs.faireconomy.media`ning umumiy tezlik chegarasi —
     Railway'ning umumiy IP hududi sababli, #107'dagi CoinAnk holatiga
     o'xshash).
     - **Haqiqiy xato topildi**: `_econ_events_cached()` muvaffaqiyatsiz
       (bo'sh) javobda ham `_econ_cache_at`ni YANGILAB qo'yardi — bu esa
       KEYINGI qayta urinishni TO'LIQ 30 daqiqaga (`ECON_CACHE_TTL`)
       kechiktirar edi. Aynan "actual" natija chiqqan payt shu
       muvaffaqiyatsiz tsiklga to'g'ri kelib qolsa, tabiiy 429 o'zi
       tezda tuzalgan bo'lsa ham, bot 30 daqiqagacha ESKI (actual'siz)
       ma'lumot bilan qolib ketardi.
     - **Tuzatish**: yangi `_econ_cache_ok` bayrog'i — muvaffaqiyatsizlikdan
       keyin YANGI, ANCHA QISQAROQ `ECON_CACHE_RETRY_TTL=300` (5 daqiqa)
       qo'llanadi (muvaffaqiyatli holatda hamon 30 daqiqa — manbaning o'z
       tezlik chegarasini hurmat qilish uchun).
     - **Ikkinchi ehtimoliy sabab (bug EMAS, ATAYLAB)**: `newsai.econ_
       result()` bu ko'rsatkichni "kam ta'sirli" (`is_market_moving=false`)
       deb topgan bo'lishi ham mumkin — haftalik ish o'rinlari arizalari
       ko'pincha rutin, keskin bozor harakati keltirmaydigan ko'rsatkich.
       Bu holat oldin JIMGINA o'tkazib yuborilardi (loglarda iz qoldirmasdi)
       — endi `log.info(...)` qo'shildi, kelajakda shunga o'xshash "nega
       kelmadi" savollariga Railway logi orqali ANIQ javob berish mumkin
       bo'lishi uchun.
     - Tekshirildi (mock): (1) muvaffaqiyatsiz fetch'dan keyin qisqa
       (5 daqiqa) TTL ichida qayta so'ralmasligi, TTL o'tgach ESKI 30
       daqiqani emas, YANGI qisqa oralig'ni kutib qayta so'ralishi;
       (2) muvaffaqiyatli holatda odatdagi to'liq 30 daqiqalik TTL
       qo'llanishi (RETRY_TTL bilan aralashib ketmasligi). Eski econ
       testlari (#111) ham o'zgarishsiz o'tdi. `test_tracker.py` 9/9 —
       o'zgarmadi.
     - **Hali production'da haqiqiy 429 holatida tasdiqlanmagan** —
       keyingi shunga o'xshash hodisada (yangi manba muvaffaqiyatsizligi)
       Railway logi orqali tekshirilishi kerak: endi 5 daqiqada qayta
       urinilyaptimi.

120. **Foydalanuvchi: "Tokenlarni portlash va whales trakerga keladiganini
     top 500 ta tokenga o'zgartiraylik. Yoki savdo hajmi 10 million
     dollordan katta aktivlarni kuzatsin. Hozirgi beryotgan tokenlari
     kapitallashuvi juda past va yaroqsiz."** Ikkita variant taklif
     qilingan edi — ODDIYROQ va BARQARORROQ (top-N doim o'zgarib turadi,
     mutlaq chegara esa doim bir xil ma'noni bildiradi) bo'lgani uchun
     **mutlaq 24 soatlik hajm chegarasi** ($10M) tanlandi.
     - **Sabab**: `db.volume_surge_candidates()` FAQAT nisbiy o'sishga
       (`latest_volume > avg_volume * multiplier`) qarardi — mutlaq
       hajm/kapitallashuv haqida umuman fikr yuritmasdi. Shu sabab juda
       kichik/likvidsiz tanga ozgina dollarlik savdodan keyin ham "2.2x
       o'sdi" deb portlash sifatida chiqib ketardi.
     - **Bozor kapitallashuvi EMAS, 24 soatlik HAJM ishlatildi**:
       kapitallashuv uchun bepul/ishonchli manba yo'q (yangi tashqi
       integratsiya kerak bo'lardi), lekin 24s savdo hajmi — likvidlik va
       "amalda savdo qilса bo'ladimi" degan savolning to'g'ridan-to'g'ri
       o'lchovi — ALLAQACHON bazada bor (`volume_snapshots`,
       `exchange.volume_ticker_24hr()`ning `quoteVolume`si).
     - **Tuzatish**: `db.volume_surge_candidates()`ga yangi `min_volume_usd`
       parametri — SQL `WHERE`ga `AND l.latest_volume >= $4` qo'shildi.
       `config.SURGE_MIN_VOLUME_USD=10_000_000` (`surge_scan_job()`dan
       uzatiladi). Bu chegara PORTLASH VA kit (whale) kuzatuvining
       IKKALASIGA ham ta'sir qiladi — kit kuzatuvi FAQAT portlash
       nomzodlarida ishlaydi (#116), shuning uchun bitta joyni tuzatish
       ikkalasini ham hal qiladi.
     - Tekshirildi: haqiqiy Postgres bilan (`initdb`/`pg_ctl`, shu seansda
       ilgari ishlatilgan `/tmp/pgtest2` instansiyasi qayta ishga
       tushirilib) ikkita soxta tanga — biri katta hajm+3x o'sish, biri
       kichik hajm+5x o'sish (nisbiy o'sish YANA HAM katta, lekin mutlaq
       hajm past) — bilan sinaldi: `min_volume_usd=0` (eski xatti-harakat)
       ikkalasini ham qaytardi, `min_volume_usd=10_000_000` bilan FAQAT
       katta hajmli tanga qaytdi. `test_tracker.py` 9/9 — o'zgarmadi.

121. **Foydalanuvchi: "Nega stopni yuqoriga ko'tarsam hali tushmagan
     bo'lsayam erta yopib yuboryapti?"** Kod tekshirildi (`tracker.py`
     `process()`, `bot.py`ning "✏️ Stop"/"Stop → breakeven" oqimlari) —
     `last_checked_ms` orqali eskirgan shamlarni QAYTA SKAN QILISH bugi
     TOPILMADI (bu mexanizm to'g'ri ishlayapti, #37/#106'da tasdiqlangan
     1 daqiqalik aniqlik prinsipi ham buzilmagan).
     - **Haqiqiy topilma**: qo'lda yangi stop kiritishda ("✏️ Stop" matn
       oqimi, `handle_manage_input()`) YOKI "Stop → breakeven" tugmasida
       (`on_manage_be()`) JORIY bozor narxi bilan HECH QANDAY solishtirish
       yo'q edi. Agar foydalanuvchi yangi stopni JORIY narxning "narigi
       tomonida" qo'ysa (LONG: narx allaqachon yangi stopdan PAST; SHORT:
       BALAND) — bu texnik jihatdan TO'G'RI, chunki stop haqiqatan ham
       "allaqachon tegilgan" hisoblanadi, lekin `tracker.py`ning KEYINGI
       tsiklida (odatda sekundlar ichida) signal DARHOL yopiladi.
       Foydalanuvchi buni "narx hali yetmagan bo'lsa ham erta yopdi" deb
       xato tushunishi mumkin — ular buni CHARTdagi haqiqiy narx bilan
       emas, xayolidagi narx bilan solishtirgan.
     - **Tuzatish**: ikkalasi ham endi qo'llashdan OLDIN jonli narxni
       (`tracker.provider(market).last_price(symbol, fresh=True)`)
       tekshiradi — agar yangi stop allaqachon "tegilgan" bo'lsa,
       ANIQ ogohlantirish bilan RAD ETADI (o'rnatilmaydi): "✏️ Stop"da
       qayta kiritishni so'raydi (`AWAITING_SL` saqlanadi), "Stop →
       breakeven"da `show_alert=True` xabar ko'rsatib hech narsa
       o'zgartirmaydi. Ikkalasida ham "buni xohlasangiz '🔒 To'liq
       yopish'dan foydalaning" — chunki DARHOL yopish uchun mo'ljallangan
       to'g'ri vosita ALLAQACHON bor.
     - Narx olinmasa (tarmoq xatosi) — ESKI xatti-harakat (ogohlantirmasdan
       davom etadi) xavfsiz saqlanadi, funksiya butunlay to'xtab qolmaydi.
     - Tekshirildi (mock): (1) yangi stop allaqachon "tegilgan" bo'lsa
       ogohlantirish chiqishi va `db.set_stop()` CHAQIRILMASLIGI; (2)
       xavfsiz stop odatdagidek o'rnatilishi; (3) narx olinmasa xavfsiz
       davom etishi. `test_tracker.py` 9/9 — o'zgarmadi (`tracker.py`ga
       tegilmadi).

122. **Foydalanuvchi (#121'da ham #117'dagi bilan bir xil muammo
     kuzatilgach): "Oxirgi 0G 121 chi signalni hali yopmadim ochiqligicha
     qaytar tez. Keyin public dagi Madrimov Vip statistikasini 0 ga
     qaytarish kerak — shu kamchilik sabab signallari ishlamay qolgan."**
     Ikkita alohida ehtiyoj: (1) noto'g'ri yopilgan #121'ni ACTIVE holatiga
     qaytarish (YANGI FUNKSIYA — bunday imkoniyat oldin YO'Q edi), (2)
     "Madrimov Vip" workspace'ining ommaviy statistikasini tuzatish.
     - **(1) `/qaytar <ID>` — yangi super-admin buyrug'i**:
       `tracker.reopen_signal()` — yopiq (TP/SL/BREAKEVEN) signalni ACTIVE
       holatiga qaytaradi. Raqamlar QO'LDA KIRITILMAYDI — `cmd_tuzat`dagi
       bilan bir xil falsafa ("statistikani hech kim tekshira olmaydigan
       qo'lyozmaga aylantirmaslik"): `filled_pct`/`realized_pct` saqlangan
       `tp_hit`/`tps`/`entry`/`side`dan QAT'IY qayta hisoblanadi (yopilishdan
       OLDIN chinakam tegilgan TP'lar asosida — xato yopilishning o'zi
       hissasi butunlay olib tashlanadi). `sl` xavfsiz `sl_initial`ga
       qaytariladi (aynan shu yopilishga sabab bo'lgan xato stopni saqlab
       qolish ma'nosiz — #121'da yangi joriy-narx tekshiruvi #121'ni HAM
       himoya qiladi, endi qayta o'sha xato takrorlanmaydi). `last_checked_
       ms` HOZIRGA o'rnatiladi — aks holda keyingi tekshiruvda ESKI
       (allaqachon "tegilgan" holatni ko'rsatuvchi) shamlar qayta
       o'ynatilib, signal yana zumda yopilib qolardi. Depozit ham
       `cmd_tuzat`dagi bilan bir xil naqshda tuzatiladi (yopilishda
       ayirilgan/qo'shilgan pul qaytarib olinadi).
     - **(2) "Madrimov Vip" statistikasi — YANGI KOD KERAK EMAS, MAVJUD
       vosita bor**: `db.py`/`bot.py`ni tekshirganda aniqlandi — ommaviy
       sahifadagi statistika (`db.public_workspaces()`) HECH QANDAY alohida
       saqlangan "hisoblagich" EMAS, `signals` jadvalidan JONLI hisoblanadi
       (`excluded=FALSE` bo'lgan yopiq signallar bo'yicha). Xato signalni
       statistikadan chiqarish uchun ALLAQACHON `/tuzat` buyrug'i bor
       (super-admin, workspace ICHIDA ishlatiladi) — har bir signalni
       "🚫 chiqarish"/"↩️ qaytarish" bilan statistikaga kiritish/chiqarish
       mumkin, depozit ham mos ravishda tuzatiladi. **Bu Claude tomonidan
       BAJARILMADI** — chunki (a) `/tuzat` allaqachon aynan shu vazifa
       uchun mo'ljallangan va foydalanuvchining o'zi (super-admin) buni
       "Madrimov Vip" guruh chatida ishlatishi kerak (Claude Telegram
       foydalanuvchisi sifatida harakat qila olmaydi), (b) qaysi signallar
       ANIQ "shu kamchilik sabab" ekanini faqat foydalanuvchi biladi.
     - **Muhim cheklov, foydalanuvchiga aytilishi kerak**: Claude bu
       seansda production Postgres bazasiga TO'G'RIDAN-TO'G'RI ulanib
       yoza olmaydi (DATABASE_URL kabi maxfiy ma'lumotlarni ko'rish sandbox
       xavfsizlik siyosati tomonidan bloklangan) — shuning uchun `/qaytar`
       buyrug'ini HAM aynan foydalanuvchi (yoki boshqa super-admin)
       Telegram'da o'zi yozishi kerak, Claude buni ORQAVAROT bajara
       olmaydi.
     - Tekshirildi (mock): (1) `tp_hit=0` (hech qanday haqiqiy TP tegmagan)
       holatida to'liq ACTIVE'ga qaytishi, filled/realized 0'ga tushishi,
       sl `sl_initial`ga qaytishi; (2) `tp_hit=1` (TP1 chindan tegilgan)
       holatida FAQAT TP1 ulushi saqlanishi (qolgani emas); (3) ochiq yoki
       topilmagan signalni qaytarishga urinish xavfsiz `None`; (4)
       `cmd_qaytar()` to'liq oqimi — depozit to'g'ri tiklanishi (misolda
       -5% * $1000 yopilishda ayirilgan $50 qaytarilishi). `test_tracker.py`
       9/9 — o'zgarmadi.
     - **Hali production'da haqiqiy #121 bilan tasdiqlanmagan** —
       foydalanuvchi `/qaytar 121`ni ishlatgach Railway logi/signal holati
       orqali tekshirilishi kerak.

123. **Foydalanuvchi: "Madrimov guruhini statistikasini 1 marta 0 ga
     qaytarib ber. Keyingi safar o'zim qilaman."** (#122'ning davomi —
     "Madrimov Vip" statistikasi uchun `/tuzat` bor deb aytilgan edi, lekin
     bu safar foydalanuvchi ANIQ shu BIR martalik ishni Claude'dan
     bajarishni so'radi.)
     - **Muhim texnik cheklov (yana bir bor)**: Claude production Postgres
       bazasiga TO'G'RIDAN-TO'G'RI ulanolmaydi (DATABASE_URL kabi maxfiy
       ma'lumotlar sandbox xavfsizlik siyosati tomonidan bloklangan,
       `mcp__Railway__list-variables` sinab ko'rilganda tasdiqlandi). Shu
       sabab bu ONE-TIME tuzatish ALOHIDA admin buyruq sifatida EMAS
       (buni foydalanuvchi o'zi Telegram'da bosishi kerak bo'lardi),
       balki **bot ISHGA TUSHGANDA bir marta o'zi bajaradigan** kod
       sifatida yozildi — bu kod bot ICHIDA, uning O'Z qonuniy DB
       ulanishi bilan ishlaydi, Claude hech qanday maxfiy ma'lumotni
       ko'rmaydi.
     - **Xavfsizlik naqshi — `bot_settings` bayrog'i**: `_run_one_time_
       fixes()` (`post_init()`dan chaqiriladi) `onetime_reset_madrimov_
       stats` kalitini tekshiradi — allaqachon bajarilgan bo'lsa (konteyner
       qayta tushsa ham) IKKINCHI marta ISHLAMAYDI.
     - **Workspace'ni ANIQ topish — noto'g'ri guruhga tegib ketmaslik
       uchun**: `db.find_workspaces_by_name("madrimov")` (`ILIKE`, katta-
       kichik harfga bog'liq emas) — agar ANIQ 1 TA mos kelmasa (0 yoki
       bir nechta) — HECH NARSA QILINMAYDI, faqat aniq `log.warning()`
       bilan nima topilgani yoziladi (keyin Railway logi orqali tekshirib,
       kerak bo'lsa qo'lda hal qilinadi).
     - **`db.reset_workspace_stats(workspace_id)`** — `cmd_tuzat`dagi
       BITTA-BITTA "🚫 chiqarish" bilan BIR XIL natija, faqat bir martada
       BARCHASI uchun: workspace'ning barcha YOPIQ (`excluded=FALSE`)
       signallarini `excluded=TRUE` qiladi (statistika — jami/g'alaba/foiz
       yig'indisi — 0'ga tushadi), depozitni esa har bir signalning
       haqiqiy (`pnl_pct * alloc_amount`) hissasi bo'yicha TESKARI
       tuzatadi (bitta tranzaksiyada) — natijada depozit hech qanday
       signal yopilmagandagi boshlang'ich holatiga qaytadi (o'zboshimcha
       "0" emas, matematik izchil qiymat). **HECH NARSA O'CHIRILMAYDI** —
       `excluded` faqat bayroq, `/tuzat` bilan istalgan payt QAYTARISH
       mumkin (foydalanuvchining o'zi "keyingi safar o'zim qilaman" deb
       aytgan aynan shu vosita orqali).
     - Tekshirildi: haqiqiy Postgres bilan (shu seansda ilgari ishlatilgan
       `/tmp/pgtest2` instansiyasi) — 2 ta yopiq (biri foydali +20%, biri
       zararli -5%, ikkalasi ham $1000 hissali) va 1 ta ochiq (ACTIVE) va
       1 ta ALLAQACHON excluded signal + BOSHQA workspace'dagi signal bilan
       sinaldi: FAQAT 2 ta yopiq signal `excluded=TRUE` bo'ldi, ACTIVE va
       allaqachon-excluded signallarga tegilmadi, depozit to'g'ri
       ($1500 -> $1350, ya'ni -$150 = 20%*1000 - 5%*1000) tuzatildi,
       BOSHQA workspace butunlay tegilmay qoldi. `find_workspaces_by_name`
       aniq bitta va bir nechta mos kelish holatlarida ham sinaldi.
       `test_tracker.py` 9/9 — o'zgarmadi.
     - **Ishlashi Railway logi orqali (deploy'dan darhol keyin) TEKSHIRILISHI
       SHART** — "madrimov" bo'yicha aniq 1 ta workspace topilib, muvaffaqiyatli
       tuzatilganini tasdiqlash kerak; agar 0/bir nechta topilsa — foydalanuvchiga
       aniq nom/ID so'rab, prompt yangilanishi kerak.

124. **Foydalanuvchi: "Keyin botdagi hamma kamchiliklarni top. Menimcha
     Limit order qo'yishda kamchiliklar bor. Kichik foizlarda stop qo'yilsa
     darrov yopilib qolyabti. Katta foizdagi stop lossda hammasi yaxshi
     ishlayabti."** Real bug — kod bilan RIVAM TASDIQLANDI (`tracker.py`
     `process()`).
     - **Ildiz sabab**: Limit order (`PENDING`) to'lganda (`c.low<=entry
       <=c.high`) kod SHU SHAMNING O'ZIDA SL/TP tegishini ham darhol
       tekshirardi — orasiga `continue` YO'Q edi. Agar stop kirish narxiga
       YAQIN bo'lsa (kichik %), ODDIY sham shovqinining o'zi (halokatli
       harakat SHART EMAS) allaqachon SL darajasiga yetib qolardi — signal
       kirish bilan BIR VAQTDA zumda yopilardi. Katta % stopda esa xuddi
       shu sham hech qachon muammo tug'dirmasdi (shovqin unchalik uzoq
       yetmaydi) — foydalanuvchi tasvirlagan aynan shu naqsh.
       **FAQAT Limit orderlarga xos** — Market order (`entry_mode=
       'market'`) to'g'ridan-to'g'ri ACTIVE holatda boshlanadi ("kirish
       shami" tushunchasi umuman yo'q), shu sabab bu xato u yerda
       bo'lishi MUMKIN EMAS edi — foydalanuvchining o'z tashxisi
       ("Limit order qo'yishda") ANIQ to'g'ri chiqdi.
     - Mock bilan ANIQ reproduksiya qilindi: entry=100/sl=98 (2%) va bir
       xil sham (low=97.5) bilan entry=100/sl=80 (20%) solishtirildi —
       kichigi zumda "SL" (-2.00%), kattasi esa xuddi shu shamda "ACTIVE"
       (ochiq) qoldi — aynan foydalanuvchi ta'riflagan naqsh.
     - **AskUserQuestion orqali ikkita yechim taklif qilindi** (bu trade-
       simulyatsiya falsafasiga ta'sir qiladigan qaror, o'zim hal
       qilmadim): (A) hozirgi holat — konservativ, statistikani past
       ko'rsatishga moyil, lekin kichik % stoplar amalda ishlatib
       bo'lmas; (B) entry to'lgan shamda SL/TP TEKSHIRILMAYDI, keyingi
       shamdan boshlanadi — Market order bilan IZCHIL bo'ladi. **Foydalanuvchi
       (B)ni tanladi.**
     - **Tuzatish**: `process()`da entry to'lgan (yoki to'lmagan) holatning
       IKKALASI ham endi `continue` bilan tugaydi — SL/TP tekshiruvi HECH
       QACHON entry bilan bir xil shamda BAJARILMAYDI, faqat KEYINGI
       shamdan. Market order yo'li (status allaqachon ACTIVE bo'lib
       kirgan holatlar) BUTUNLAY TEGILMADI — o'sha yerda SL/TP hamon SHU
       shamning o'zida tekshiriladi (bu yerda hech qachon muammo yo'q edi).
     - Tekshirildi (mock): (1) reproduksiya stsenariysi endi ikkalasi ham
       "ACTIVE" (muammo yo'qoldi); (2) entry+SL bir shamda o'tkazib
       yuborilib, KEYINGI shamdagi HAQIQIY SL to'g'ri ishlashi; (3) entry+TP
       bir shamda o'tkazib yuborilib, KEYINGI shamdagi HAQIQIY TP1 to'g'ri
       ishlashi; (4) Market order (ACTIVE'dan boshlangan) — SHU shamning
       o'zida SL hamon ishlayveradi, xatti-harakat O'ZGARMAGAN. Mavjud
       `test_tracker.py` 9/9 — BARCHASI o'zgarishsiz o'tdi (hech qaysi
       mavjud test entry bilan bir shamda SL/TP tegishini sinamagan edi,
       shuning uchun ular buzilmadi).
     - **Ta'sir doirasi**: FAQAT KELAJAKDAGI (hali PENDING) Limit
       signallariga qo'llanadi — allaqachon yopilgan eski signallar
       QAYTA HISOBLANMAYDI (tarixni qayta yozish yo'q, izchil siyosat).
     - **"Botdagi hamma kamchiliklarni top" — keng so'rov, TO'LIQ audit
       BAJARILMADI**: bu seansda faqat foydalanuvchi ko'rsatgan ANIQ va
       tasdiqlangan yo'nalish (`tracker.py`ning trade-simulyatsiya
       yadrosi) chuqur tekshirildi va tuzatildi. Butun kod bazasini
       "hamma kamchilik" uchun audit qilish alohida, aniqroq so'rov
       (masalan qaysi qism: signal skanerlash, jonli yangilanish,
       xabarlar, UI oqimlari) bilan davom ettirilishi kerak.

125. **Foydalanuvchi: "boshqa kamchiliklarni top va tuzat."** — keyin bitta
     nazariy holat topilib ("Ha, shuni ham tuzat" bilan tasdiqlandi), keyin
     esa **"Balki oco rejimidan ko'nikma ko'chirarmiz?"** — bittasi
     noto'g'ri chiqib bekor qilindi, ikkinchisi esa CHINDAN eski (hech
     qachon ishlamagan) xatoni ochib, to'g'ri tuzatdi.
     - **1-urinish (BEKOR QILINDI)**: nazariy holat — TP1 tegib, stop
       breakeven'ga ko'chgach, XUDDI SHU shamda narx qaytib breakeven'ga
       tushsa, natija hozir "BREAKEVEN" bo'lib chiqadi, aslida "TP" (TP1
       olingan, foydali) bo'lishi kerak edi degan taxmin bilan tuzatish
       yozildi. **Taxmin NOTO'G'RI chiqdi**: shamning `low`'i albatta
       `high`'dan KEYIN keladi degan asossiz farazga tayangan edi — aslida
       bir tekis ko'tarilayotgan shamda `low == open` bo'lishi mumkin (TP1'ga
       chiqishdan OLDIN, "TP1'dan keyin qaytish" emas). Bu tuzatish
       `test_tracker.py`ning 9 tasidan 4 tasini BUZDI (TP1→TP2→TP3 ketma-
       ketligi noto'g'ri erta "BREAKEVEN" bilan to'xtab qolardi) — to'liq
       regressiya to'plami DARHOL ushladi. **To'liq bekor qilindi**;
       faqat haqiqatan hech qachon ishlamaydigan (isbotlangan no-op,
       o'chirilsa ham/qolsa ham natija bir xil) bitta o'lik qator xavfsiz
       deb topilib alohida olib tashlandi (`ec063e7`).
     - **2-urinish (MUVAFFAQIYATLI) — OCO'dan ko'nikma**: `process()`da SL
       va TP bitta shamning ICHIDA ikkalasi ham tegilganda (`ambiguous`),
       eski kod HAR DOIM "SL birinchi" deb TAXMIN qilardi
       (`CONSERVATIVE_SAME_CANDLE` bayrog'i "tuzatib" berishi kerak edi).
       Foydalanuvchi taklifi asosida — haqiqiy birjalardagi OCO (One-
       Cancels-the-Other) order'lar qanday ANIQ savdo tartibiga qarab
       hal qilinishini takrorlab — `exchange.resolve_touch_order()` (yangi)
       qo'shildi: shu 1-daqiqalik shamning ICHIDAGI HAQIQIY MEXC
       savdolarini (`_agg_trades()`, allaqachon mavjud, vaqt tartibida)
       ko'rib, SL va TP darajalaridan QAYSI BIRI CHINDAN OLDIN tegilganini
       topadi. Faqat `market == "crypto"` uchun (forex/aksiyada bunday
       ochiq individual savdo ma'lumoti yo'q); savdo topilmasa, tarmoq
       xatosi bo'lsa, yoki bitta savdoning o'zi ikkalasini ham "tegdi" deb
       ko'rsatsa (chegara narxlar bir-biriga juda yaqin) — `None` qaytadi
       va chaqiruvchi ESKI konservativ taxminga qaytadi (xavfsiz fallback).
     - **Yon kashfiyot — `CONSERVATIVE_SAME_CANDLE` HECH QACHON ishlamagan**:
       shu integratsiyani sinash chog'ida (birinchi urinish faqat
       `tp_touched=False` qo'yardi) test natija BUTUNLAY o'zgarmaganini
       ko'rsatdi — sabab: pastdagi yopish bloki (`if sl_touched:`)
       `tp_touched`ning qiymatiga UMUMAN qaramaydi, faqat `sl_touched`ga
       qaraydi. Ya'ni bu bayroq (va uni ishlatuvchi eski qator) qo'shilgan
       kundan beri **funksional o'lik** bo'lgan — SL har doim "g'olib"
       chiqargan, `CONSERVATIVE_SAME_CANDLE`ning qiymati (True/False)
       hech qanday farq qilmagan. Tuzatish: `resolved == "TP"` bo'lganda
       endi haqiqatan tekshiriladigan `sl_touched = False` qo'yiladi (
       `tp_touched` emas) — shu orqali TP1 to'g'ri hisoblanadi va signal
       ochiq qoladi (agar TP2/TP3 hali tegmagan bo'lsa).
     - Tekshirildi (mock, `test_tracker.py`ga 2 ta yangi holat qo'shildi):
       (4b) `resolve_touch_order` "TP" qaytarsa — signal "ACTIVE" bo'lib
       qoladi, faqat TP1 ulushi (+2.0%) hisoblangan; (4c) "SL" qaytarsa —
       eski konservativ natija bilan BIR XIL (-4.0%). Mavjud 9 ta holat
       (shu jumladan "konserv." — savdo ma'lumoti yo'q/`None` holati)
       o'zgarishsiz o'tdi. `python3 -m py_compile` — barcha o'zgargan
       fayllar (`exchange.py`, `tracker.py`, `test_tracker.py`) toza.
     - **Ta'sir doirasi**: FAQAT `market == "crypto"` signallariga (forex/
       aksiya konservativ xatti-harakatni saqlab qoladi) va FAQAT ikkalasi
       (SL va TP) bir xil shamda tegilgan (kamdan-kam, "noaniq") holatlarga
       tegishli — oddiy holatlar (faqat SL YOKI faqat TP tegilgan)
       butunlay tegilmagan.
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — bu haqiqiy
       "ikkalasi ham bitta shamda tegilgan" holat kamdan-kam uchraydi;
       birinchi shunday hodisa yuz berganda log'da `resolve_touch_order`
       chaqiruvi va natijasi (yoki xatosi) kuzatilishi kerak.

126. **Foydalanuvchi: "Darhol tugmasidagi kamchilik ham bor. Agar entry
     narxidan baland bo'lsa foiz xisoblaydi. Bu guruhlar o'rtasida
     noxaqlikni keltiradi. Darhol tugmasini bosganda bot o'zi bozor
     narxini olib entryni avtomatik xisoblasin. Entry yozish shart
     bo'lmasin."** Real bug — sehrgar (`/new`) oqimidagi
     `🎯 Oddiy (darhol)` tugmasiga tegishli.
     - **Ildiz sabab**: `entry_mode="market"` ("darhol ochiladi") tanlansa
       ham, sehrgar 4/6-bosqichda ("Entry narxini kiriting") entryni
       HAMON qo'lda yozdirardi (`wizard_entry()`). Foydalanuvchi
       yozayotgan "joriy narx" taxmini haqiqiy bozor narxidan bir necha
       soniya/foiz farq qilishi mumkin edi — natijada BIR XIL vaqtda
       ochilgan signal turli guruhlarda (turli admin turlicha entry
       yozgani sabab) turlicha % bilan hisoblanardi. `show_preview()`
       joriy narxni ko'rsatib ogohlantirar ("entrydan +X%"), lekin uni
       AVTOMATIK TUZATMASDI — faqat ma'lumot sifatida.
     - **Tuzatish**: `wizard_side()` (yo'nalish LONG/SHORT tanlangandan
       KEYIN, entry so'ralishidan OLDINGI nuqta) — `entry_mode=="market"`
       bo'lsa, endi `safe_last_price(market, symbol, fresh=True)` bilan
       (keshsiz, eng yangi) jonli narxni DARHOL o'zi oladi va
       `wiz["entry"]` sifatida o'rnatadi, so'ng WIZ_ENTRY bosqichini
       BUTUNLAY o'tkazib yuborib to'g'ridan-to'g'ri TP so'rashga (WIZ_TP)
       o'tadi — foydalanuvchiga entry umuman ko'rsatilmaydi/so'ralmaydi,
       faqat qaysi narx ishlatilgani xabar qilinadi. Narx olinmasa
       (tarmoq xatosi) — xavfsiz qaytish: eski yo'l bilan qo'lda so'raladi
       (sehrgar to'xtab qolmaydi). `⏳ Limit` rejimi BUTUNLAY tegilmadi —
       u yerda entry hamon qo'lda kiritiladi (narx hali noma'lum, kutish
       kerak, bu yerda "avtomatik" tushunchasi ma'nosiz).
     - **Qamrov — ATAYLAB faqat sehrgar tugmasiga**: foydalanuvchi aniq
       "Darhol tugmasi" dedi. Tezkor matn usulida ham (`BTCUSDT LONG
       market ...`) xuddi shu nazariy muammo bor (`parsing.py`da entry
       hamon majburiy), lekin bu ALOHIDA so'rov — bu yerda tegilmadi.
     - Tekshirildi (mock, `unittest.mock` bilan `wizard_side()`ni
       to'g'ridan-to'g'ri chaqirib): (1) market rejim + narx muvaffaqiyatli
       olinsa — `wiz["entry"]` avtomatik o'rnatildi, natija WIZ_TP (WIZ_ENTRY
       butunlay o'tkazib yuborildi); (2) market rejim + narx olinmadi
       (`None`) — xavfsiz WIZ_ENTRYga qaytdi, `wiz["entry"]` o'rnatilmadi;
       (3) limit rejim — `safe_last_price` UMUMAN chaqirilmadi (assert bilan
       tekshirildi), xatti-harakat eskicha. `python3 -m py_compile bot.py
       parsing.py` — toza. `test_tracker.py` 9/9 (bu o'zgarish tracker.py'ga
       tegmaydi, regressiya yo'q).
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — birinchi haqiqiy
       "Oddiy (darhol)" signal kiritilganda entry avtomatik va to'g'ri
       o'rnatilganini (`safe_last_price` xatosiz qaytganini) kuzatish kerak.

127. **Foydalanuvchi (skrinshot bilan, #126 TACUSDT signalini ko'rsatib):
     "Muammo haliyam hal bo'lmagan bu safar take bilan yopib yubordi."**
     Skrinshotda: signalda YAGONA TP bor edi (TP1 +6.84%), pozitsiya
     ochilib TP1 100% bajarilgani ("100% sotildi", yopilgan) darhol
     ko'rsatildi, lekin SHUNDAN KEYIN yana bitta mantiqsiz xabar kelgan —
     "🛡 stop breakeven'ga ko'chirildi" (garchi pozitsiya allaqachon
     to'liq yopilgan bo'lsa ham). Kod bilan RIVAM TASDIQLANDI.
     - **Ildiz sabab**: `tracker.py` `process()`ning TP siklida
       (`tp_hit == 1 and config.MOVE_SL_TO_BE_AFTER_TP1 and sl != entry`)
       sharti YAGONA (yoki oxirgi) TP TP1'ning o'zida bajarilib, pozitsiya
       SHU YERDA 100% yopilayotganini UMUMAN TEKSHIRMAS edi — natijada
       "BE" hodisasi (va unga mos "stop breakeven'ga ko'chirildi" xabari)
       pozitsiya ALLAQACHON to'liq yopilgandan keyin ham qo'shilib
       ketardi. Bu **faqat 1-TP li (yoki TP1 aynan OXIRGI TP bo'lgan)
       signallarga xos** — 2+ TP li signallarda (mavjud testlar 3 TP
       bilan sinaydi) BE to'g'ri, TP1'dan KEYIN ham signal ochiq
       qolganda ishlaydi, muammo yo'q edi — shu sabab bu xato oldingi
       to'liq regressiya to'plamida (9/9) hech qachon ushlanmagan edi.
     - **Eslatma**: bu skrinshotdagi TP1'ning "zudlik bilan" tegishi
       o'zi BUG EMAS — signal `entry_mode="market"` (Darhol) bilan
       ochilgan, bunday signal to'g'ridan-to'g'ri ACTIVE holatda
       boshlanadi (#124'da tasdiqlangan siyosat — "kirish shami"
       tushunchasi yo'q, SHU shamning o'zida SL/TP tekshirilishi mumkin,
       bu QASDDAN shunday). TACUSDT — o'ta uchuvchan kichik tanga,
       bir necha daqiqada +6.84% harakat haqiqiy bo'lishi mumkin.
       Muammo FAQAT keyin kelgan mantiqsiz "BE" xabari edi.
     - **Tuzatish**: shu shartga `and tp_hit < len(tps)` qo'shildi — BE
       endi FAQAT signal hali TO'LIQ yopilmagan (yana TP qolgan) bo'lsa
       ishlaydi. Yagona/oxirgi TP TP1'ning o'zida bajarilsa, "BE" hodisasi
       BUTUNLAY chiqarilmaydi (mantiqiy: yopilgan pozitsiyaning stopi
       endi ahamiyatsiz).
     - Tekshirildi (`test_tracker.py`ga yangi holat qo'shildi — "Yagona
       TP"): 1 TP li signal, TP tegilganda natija `[OPEN → TP1]` (BE YO'Q),
       `status="TP"`, `pnl=+4.00%`. Mavjud 3-TP holatlar (`[OPEN → TP1 →
       BE → TP2 → TP3]` va h.k.) O'ZGARISHSIZ qoldi — bu tuzatish FAQAT
       "yagona/oxirgi TP TP1'ning o'zida" holatiga tegishli. Barcha oldingi
       testlar (11 ta, OCO sub-holatlari bilan) ham o'zgarishsiz o'tdi.
       `python3 -m py_compile tracker.py test_tracker.py` — toza.
     - **Ta'sir doirasi**: xabar/hodisa darajasida (foydalanuvchiga
       ko'rinadigan chalkash xabar chiqmaydi) — statistika/pnl hisobiga
       ta'sir qilmaydi (`sl` o'zgaruvchisi baribir `status="TP"` bo'lgach
       ishlatilmaydi, faqat xabar generatsiyasiga ta'sir qilardi).
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — keyingi yagona
       TP li signal to'liq TP bilan yopilganda "BE" xabari ENDI
       chiqmasligini kuzatish kerak.

128. **Foydalanuvchi (davomida, #126 haqida): "Hali limitga kelmagandi
     ham."** — #127'dagi izoh ("TP1'ning tez tegishi o'zi bug emas")
     NOTO'G'RI chiqdi: foydalanuvchi aslida TP1 (limit/maqsad narx)
     signal TASDIQLANGAN paytda HALI haqiqatan tegilmagan bo'lishi
     mumkinligini ta'kidladi — bu #126'ning O'ZIGA emas, balki #126'ni
     yaratgan #126-oldi o'zgarishga (bugungi "Darhol" tugmasi entry
     avtomatik tuzatishi, yozuv 126) ISHORA.
     - **Ildiz sabab — #126 (Darhol/entry avtomatik) tuzatishning o'zi
       yangi eskirish oynasi ochib qo'ygan edi**: `wizard_side()` entryni
       yo'nalish TANLANGANDA (2/6-3/6 oralig'ida) DARHOL ushlaydi — lekin
       shundan keyin foydalanuvchi TP kiritadi, SL kiritadi, ko'rikni
       ko'radi, rasm tanlaydi, va NIHOYAT "✅ Tasdiqlash" tugmasini
       bosadi — bu bosqichlar HAQIQIY VAQT oladi (o'nlab soniyadan
       bir necha daqiqagacha, foydalanuvchining tezligiga qarab). Shu
       oraliqda (ayniqsa TACUSDT kabi o'ta uchuvchan kichik tangada)
       haqiqiy narx SEZILARLI siljib ketishi mumkin edi — natijada
       signal DB'ga yozilganda (kuzatuv shu lahzadan boshlanadi) TP1
       darajasi HAQIQATDA ALLAQACHON o'tib ketgan bo'lardi (chunki
       "entry" eskirgan, past qolgan qiymat edi) — kuzatuv birinchi
       shamda buni "TP1 tegdi" deb to'g'ri qayd etardi, lekin
       foydalanuvchi TASDIQLASH paytida ko'rgan narx bilan solishtirsa
       "hali yetmagandi" bo'lib chiqardi. **Matnli tezkor usulda ("...
       market ...") ham xuddi shu muammo — foydalanuvchi entryni QO'LDA
       yozgan payt bilan tasdiqlash payti orasida ham vaqt o'tadi.**
     - **Tuzatish**: `on_button()`ning tasdiqlash blokida (signal
       `db.create_signal()`ga yozilishidan BIR QADAM OLDIN) —
       `entry_mode=="market"` bo'lsa, narx YANA, ENG SO'NGGI (keshsiz,
       `fresh=True`) holda olinadi va `entry` shu YANGI narxga
       yangilanadi — kechikish endi FAQAT tarmoq javob vaqti bilan
       chegaralanadi (bir necha soniya emas, millisekund darajasida).
       Bu wizard'dagi avvalgi (#126) avtomatik-narx bilan ZIDDIYAT
       EMAS — ikkalasi BIRGA ishlaydi: wizard'dagi erta narx TP/SL
       kiritishda foydalanuvchiga MO'LJAL (taxminiy son) beradi,
       tasdiqlash paytidagi narx esa signal uchun HAQIQIY, YAKUNIY
       qiymat sifatida ishlatiladi.
       - Agar yangi narx bilan TP/SL endi MANTIQSIZ bo'lib qolsa
         (masalan narx allaqachon eng yuqori TP'dan ham o'tib ketgan) —
         signal SHUNDAY (darrov "yopilgan" holatda) YARATILMAYDI,
         o'rniga foydalanuvchiga aniq xato ko'rsatiladi ("✏️ Tahrirlash
         orqali qayta kiriting") va qoralama `PENDING`da saqlanib
         qoladi (qayta urinish yoki tahrirlash uchun) — bu ilgari
         qo'lda stop o'zgartirishda qo'llangan xuddi shu falsafa
         ("REJECT bilan aniq xabar, jimgina noto'g'ri qiymat bilan
         davom etmaslik").
       - Narx OLINMASA (tarmoq xatosi) — xavfsiz DAVOM ETADI, eski (ko'rib
         chiqilgan) narx bilan — signal umuman yaratilmay qolishidan
         yaxshiroq.
       - **Qamrov ATAYLAB manba-neytral**: tuzatish `on_button()`ning
         BARCHA manbalar (sehrgar, tezkor matn, rasm/vision) uchun
         UMUMIY tasdiqlash nuqtasida — shu sabab matnli "market" signal
         ham xuddi shu himoyani avtomatik oladi, alohida kod kerak
         bo'lmadi.
     - Tekshirildi (mock, `unittest.mock` bilan `on_button()`ni
       to'g'ridan-to'g'ri chaqirib, 4 ta holat): (1) market rejim + yangi
       narx MANTIQAN to'g'ri — `entry` yangilandi, signal yaratildi;
       (2) market rejim + yangi narx TP'dan o'tib ketgan — signal
       YARATILMADI, aniq xato ko'rsatildi, `PENDING`da qoldi; (3) market
       rejim + narx olinmadi (`None`) — xavfsiz ESKI narx bilan davom
       etdi; (4) limit rejim — `safe_last_price` UMUMAN chaqirilmadi
       (assert bilan tekshirildi), o'zgarishsiz. `python3 -m py_compile
       bot.py parsing.py tracker.py` — toza. `test_tracker.py` 12/12
       (bu o'zgarish tracker.py'ga tegmaydi, regressiya yo'q).
     - **Ta'sir doirasi**: FAQAT `entry_mode=="market"` (Darhol) signallar
       — limit rejim butunlay tegilmadi.
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — keyingi "Darhol"
       signalda tasdiqlash lahzasidagi narx to'g'ri olinganini va (agar
       kerak bo'lsa) mantiqsiz holatda signal to'xtatilganini kuzatish
       kerak. **#128 hali ham to'liq oldini olmaydi**: agar foydalanuvchi
       "Tasdiqlash" tugmasini bosgan MILLISEKUNDDA narx harakatlansa
       (real tarmoq kechikishi), nazariy jihatdan ozgina eskirish qoladi
       — bu endi amaliy jihatdan e'tiborga olinmaydigan darajada.

129. **Foydalanuvchi (davomida, yana ta'kidlab): "Hali buy limitga
     kelmagandiku qanday tp bilan yopildi? Bu juda jiddiy xatolik nima
     bo'ldi?"** — **#128'dagi tashxis NOTO'G'RI yo'nalishda edi**: #126'ning
     to'liq karta rasmi (`draft_text()`) "(🎯 darhol kirilgan)" belgisini
     KO'RSATMAGAN — demak #126 aslida oddiy **LIMIT** signal edi, Darhol
     (market) EMAS. #128'dagi tuzatish (tasdiqlashda narx qayta olish)
     shu holatga umuman ALOQADOR EMAS edi. Chuqurroq qazilganda MANGA
     ANCHA JIDDIYROQ, TUB (barcha signal turlariga tegishli) xato topildi.
     - **Ildiz sabab — `tracker.py`ning HAR BIR yangi signal uchun ENG
       BIRINCHI so'ragan shami**: `start_ms = sig["created_at"]` — bu
       DEYARLI HECH QACHON 1 daqiqalik sham chegarasiga (soniya=0) to'liq
       TUSHMAYDI, chunki signal tasodifiy soniyada yaratiladi. CLAUDE.md
       #47'da allaqachon hujjatlashtirilgan MEXC xususiyati bo'yicha —
       ILGARI faqat KATTA taym freymlarga (15m) tegishli deb hisoblangan
       edi ("Kuzatuv bu tuzoqqa tushmaydi" — lekin bu faqat KEYINGI
       so'rovlar uchun to'g'ri, ular doim chegaraga tushgan `last_checked_ms`
       ishlatadi) — MEXC 1 daqiqalik so'rovda ham so'ralgan vaqtni ICHIGA
       OLGAN TO'LIQ (boshidan, ya'ni daqiqaning :00 soniyasidan) shamni
       qaytaradi. Ya'ni signal yaratilishidan bir necha soniya OLDINGI
       narx harakati ham shu ENG BIRINCHI shamning high/low'iga kirib
       qolardi — kuzatuv esa buni signal yaratilgandan KEYIN sodir
       bo'lgan deb NOTO'G'RI hisoblardi. Bu LIMIT signalda entry
       "to'lmagan holda to'lgan" ko'rinishiga (aslida signal hali mavjud
       bo'lmagan paytdagi eski narxga "tegib" ketishi), Market signalda
       esa SL/TP darrov "tegilgandek" ko'rinishiga olib kelishi mumkin
       edi — ikkalasi ham "hali limitga/maqsadga kelmagandi" tuyg'usini
       beradi, chunki foydalanuvchi HAQIQIY (signal yaratilgandan keyingi)
       narx harakatini kuzatgan, bot esa signal yaratilishdan OLDINGI
       daqiqa segmentiga ham ishongan.
     - **Nega bu ilgari (9 ta asosiy test bilan) ushlanmagan**: mavjud
       testlar `NOW`ni ANIQ shamlar chegarasi sifatida ISHLATGANDEK
       qurilgan edi (`candle(0,...)`ning `open_ms`i signal `created_at`i
       bilan aynan BIR XIL edi) — ya'ni test infratuzilmasining o'zi bu
       chegara muammosini "yashirib" turgan, real productiondagi
       tasodifiy soniyalarni aks ettirmagan.
     - **Tuzatish**: `process()`da endi `is_first_poll = sig["last_checked_ms"]
       is None` hisoblab olinadi. Sikldagi ENG BIRINCHI (`idx==0`) sham
       agar `is_first_poll` bo'lsa VA uning `open_ms`i `start_ms`dan
       (`created_at`dan) OLDIN boshlangan bo'lsa — BUTUNLAY o'tkazib
       yuboriladi (`continue`, `last_ms` baribir yangilanadi — qayta
       so'ralmaydi). Tekshiruv KEYINGI, signal yaratilgandan keyin TO'LIQ
       boshlangan shamdan davom etadi. Keyingi barcha (ikkinchi va undan
       keyingi) chaqiriqlarda `start_ms` doim oldingi shamning `close_ms`
       +1'idan olinadi — bu HAR DOIM chegaraga tushgan bo'ladi, shuning
       uchun bu tuzatish faqat signalning ENG BIRINCHI tekshiruvida
       ishlaydi (qimmat emas — bir martalik).
     - Tekshirildi (`test_tracker.py`ga 3 ta yangi holat): (1) LIMIT
       signal — chegarasiz birinchi sham entryga "tegadi" (aslida OLDIN
       boshlangan) — o'tkazib yuborilishi, signal PENDING qolishi kerak,
       HECH QANDAY hodisa bo'lmasligi; (2) nazorat — signal yaratilgandan
       KEYIN boshlangan (chegaraga tushgan) ikkinchi shamda entryga
       tegilsa, bu TO'G'RI aniqlanishi (fix faqat BIRINCHI shamni
       o'tkazadi, qolganlarini emas); (3) MARKET (`entry_mode="market"`,
       ACTIVE'dan boshlangan) signal — chegarasiz birinchi shamdagi "SL"
       tegishi ham xuddi shunday o'tkazib yuborilishi kerak. Mavjud 12 ta
       holat (test infratuzilmasi `candle(0,...)`ni aynan chegarada
       qurgani sabab) o'zgarishsiz o'tdi — bu YANGI himoya ularga
       ta'sir qilmaydi (`open_ms < start_ms` sharti ular uchun `False`).
       `python3 -m py_compile tracker.py test_tracker.py` — toza.
     - **Ta'sir doirasi**: BARCHA yangi signallarning ENG BIRINCHI tekshiruv
       siklida (limit VA market, barcha bozorlar) — signal yaratilgandan
       biroz OLDINGI narx harakatiga endi ishonilmaydi. Xavfsiz/konservativ:
       eng ko'pi bilan ~1 daqiqalik HAQIQIY (signal yaratilgandan keyingi)
       tegishni biroz kechiktirishi mumkin (keyingi shamda baribir ushlanadi)
       — bu noto'g'ri-ijobiy (soxta tegish)dan ANCHA yaxshi.
     - **MUHIM — bu #128'ning O'RNINI BOSMAYDI, ULARNI BIRGA TO'LDIRADI**:
       #128 entry narxining wizard bilan tasdiqlash orasidagi ESKIRISHINI
       kamaytiradi (Market rejim uchun); #129 esa signalning ENG BIRINCHI
       kuzatuv shami signal mavjud bo'lmagan paytdagi narxga ISHONMASLIGINI
       kafolatlaydi (limit VA market, ikkalasi uchun ham). Ikkalasi ham
       kerak edi.
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — bu ANIQ #126'dagi
       naqshni takrorlaydigan keyingi signalda (yangi signal yaratilib,
       birinchi tekshiruvda darrov "tegish" qayd etilganda) log orqali
       kuzatilishi kerak. Agar foydalanuvchi #126'ga o'xshash holatni yana
       ko'rsa — bu MUHIM signal: demak muammo yana boshqa (masalan
       MEXC'ning haqiqiy real-time narx tarqalishi/lag'i) sababda bo'lishi
       mumkin, chuqurroq tekshiruv kerak bo'ladi.

130. **Foydalanuvchi (#127 TACUSDT skrinshoti bilan, #129'dan keyin HAM
     xuddi shu naqsh takrorlanganda): "Hali buy limitga kelmagandiku
     qanday tp bilan yopildi? Bu juda jiddiy xatolik. ishlamadi yana
     menimcha sen asl muammo qayerdaligini bilmayabsan. Balki boshida
     faqat limitni o'zini kiritishi qo'shamiz. Tp va sl ni limit
     aktivlashganidan keyin so'rov kelsa joylashtirsin."** — #129 deploy
     qilingandan KEYIN yaratilgan #127 signalida XUDDI SHU naqsh yana
     kuzatildi — demak #129 (chegara-sham tuzatishi) YOLG'IZ YETARLI
     emas edi (haqiqiy sabab hali ham noaniq — MEXC narx tarqalishi/lag'i,
     yoki boshqa nozik holat bo'lishi mumkin). Foydalanuvchi TAXMIN
     qilishni to'xtatib, MUAMMONING O'ZINI ARXITEKTURA DARAJASIDA
     yo'q qiluvchi yechim taklif qildi — **QABUL QILINDI va amalga
     oshirildi** (keyingi tekshiruv/taxmin kerak emas, chunki bu yechim
     TP/SL hali MAVJUD BO'LMAGANDA ularni "tegdi" deb hisoblashning
     TEXNIK JIHATDAN MUMKIN emasligini kafolatlaydi — qaysi tub sabab
     ekanidan qat'i nazar).
     - **Yangi arxitektura — Limit sehrgarida TP/SL ENDI ENTRYDAN KEYIN
       so'raladi**: foydalanuvchi endi FAQAT symbol/yo'nalish/entry
       (limit narxi) kiritadi — signal `sl=NULL, tps=[]` bilan PENDING
       holatda yaratiladi. Entry to'lib signal ACTIVE bo'lgandan KEYIN
       — HAQIQIY tasdiqlangan fakt asosida — bot foydalanuvchiga DM
       orqali TP/SL so'raydi ("📐 TP/SL kiriting" tugmasi bilan ham
       qayta so'raladigan). Faqat sehrgar (`/new`) — Darhol (market)
       rejimi VA tezkor matn usuli butunlay TEGILMADI (ular allaqachon
       darhol yoki bir yo'la kiritadi, "kutish" tushunchasi yo'q).
     - **`tracker.py`**: `process()` endi `sl IS NULL` bo'lsa
       (`awaiting_tpsl`) SL/TP tekshiruvini SHART SIZ o'tkazib yuboradi
       (`continue`) — TP/SL HALI MAVJUD BO'LMAGANI uchun ularni "tegdi"
       deb hisoblashning ILOJI YO'Q, taxmin/nazariya kerak emas. Entry
       to'lganda `OPEN` hodisasiga `needs_tpsl` bayrog'i qo'shiladi.
     - **`db.py`**: `signals.sl`/`sl_initial` endi NULL bo'lishi mumkin
       (`ALTER TABLE ... DROP NOT NULL`, `tps` allaqachon bo'sh massivni
       qabul qiladi). Yangi `set_tp_sl(sig_id, sl, tps)` — TP/SL'ni
       BIRINCHI marta joylashtiradi.
     - **`parsing.py`**: yangi `parse_tp_sl(text)` — faqat TP/SL matnini
       o'qiydi (symbol/side/entry allaqachon ma'lum), `parse()`dagi bilan
       bir xil regex andozalarini qayta ishlatadi.
     - **`bot.py`**: `wizard_entry()` — Limit rejimida entry kiritilgach
       WIZ_TP/WIZ_SL bosqichlari BUTUNLAY o'tkazib yuboriladi, draft
       to'g'ridan-to'g'ri `show_preview()`ga (`sl=None, tps=[]` bilan)
       uzatiladi. `draft_text()`/`preview_kb()` — `sl=None` bo'lsa
       yiqilmasdan ("TP/SL — limit to'lgandan keyin so'raladi" matni,
       bot-grafik tugmasi yashirilgan — u SL/TP'ni MAJBURIY parametr deb
       kutadi). `poll_job()` — `OPEN`+`needs_tpsl` hodisasida signal
       muallifiga DM orqali so'rov + tugma yuboriladi, `AWAITING_TPSL`
       o'rnatiladi. Yangi `handle_tpsl_input()` — javobni o'qiydi,
       tekshiradi (`parsing.validate()`), `db.set_tp_sl()` chaqiradi,
       guruhga/foydalanuvchiga tasdiq yuboradi. Yangi `on_tpsl_button()`
       — so'rov o'tkazib yuborilgan/kechiktirilgan bo'lsa qayta yoqadi.
     - **Yon ta'sirda topilgan 2 ta CHINDAN MUHIM crash xatosi** (kod
       yozilayotganda, deploy qilishdan OLDIN, o'z-o'zini tekshirishda
       topildi): `alloc_prompt()` (signal tasdiqlangach — depozit
       belgilangan BO'LSA HAR DOIM chaqiriladi!) va `manage_view()`
       ("⚙️ boshqarish" tugmasi) ikkalasi ham `float(d["sl"])`ni SHARTSIZ
       chaqirardi — `sl=None` bilan YANGI Limit signal tasdiqlansa yoki
       "boshqarish" bosilsa, ikkalasi ham DARHOL yiqilardi. Ikkalasi ham
       tuzatildi: `alloc_prompt()` — `sl=None` bo'lsa risk% tugmalari
       ko'rsatilmaydi (faqat "summani o'zingiz yozing"); `manage_view()`
       — `sl=None` bo'lsa alohida ("TP/SL kiriting" tugmali) ko'rinish
       qaytaradi. Boshqa ehtimoliy joylar (`open_signals_view`,
       `milestone_job`, `on_close_request`, `chart.signal_chart`) ATAYLAB
       tekshirildi — ularning hech biri `sl`ga bog'liq emas (yoki faqat
       YOPILGAN signallar uchun chaqiriladi, awaiting-tpsl signal hech
       qachon yopilmaydi) — xavfsiz.
     - Tekshirildi: (1) `test_tracker.py`ga yangi holat — yagona TP/SL
       hali `None` bo'lganda, HAR QANDAY keskin narx harakati (500
       gachа) e'tiborga OLINMASLIGI, faqat `OPEN(needs_tpsl=True)`
       hodisasi chiqishi; mavjud 12 ta holat o'zgarishsiz (jami 13/13).
       (2) Haqiqiy Postgres bilan TO'LIQ hayot davri: `create_signal
       (sl=None)` → entry to'ladi (keskin 500 gacha harakat e'tiborga
       olinmadi, `ACTIVE`+kutish) → `set_tp_sl()` → KEYINGI pollda
       TP odatdagidek to'g'ri aniqlandi. (3) Mock bilan (`unittest.mock`):
       `wizard_entry()` limit rejimda TP/SL bosqichlarini o'tkazib
       yuborishi; `handle_tpsl_input()` — muvaffaqiyatli, noto'g'ri
       matn, mantiqsiz TP/SL (SL entrydan noto'g'ri tomonda) — 3 holat;
       `on_button()` "go" tasdiqlash — `create_signal(sl=None, tps=[])`
       to'g'ri chaqirilishi, `draft_text` yiqilmasligi; `poll_job()` —
       `OPEN+needs_tpsl` hodisasida muallifga DM+tugma yuborilishi,
       `AWAITING_TPSL` o'rnatilishi; `alloc_prompt`/`manage_view`
       `sl=None` bilan yiqilmasligi (yuqoridagi crash tuzatishlari).
       `python3 -m py_compile` — barcha o'zgargan fayllar toza.
     - **Ta'sir doirasi**: FAQAT sehrgar orqali yaratilgan Limit
       signallariga — Market (Darhol) va tezkor matn usuli BUTUNLAY
       o'zgarishsiz (ular hamon entry+TP+SL'ni bir yo'la so'raydi/oladi).
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — birinchi haqiqiy
       Limit signalda: (a) TP/SL so'rovi muallifga to'g'ri yetib
       borishini, (b) javob to'g'ri saqlanishini, (c) shundan keyingi
       kuzatuv odatdagidek ishlashini kuzatish kerak. Agar #126/#127
       naqshi HALI HAM (bu arxitektura o'zgarishidan keyin ham) qandaydir
       shaklda takrorlansa — bu ENDI signal HAQIQIY YOPILISHI mumkin
       emasligi sabab (TP/SL entry to'lgunicha umuman mavjud bo'lmaydi)
       BUTUNLAY BOSHQA muammo bo'ladi, alohida chuqur tekshiruv kerak.

131. **Foydalanuvchi: "naga limitda rasmni aniqlash yo'q?"** — #130'da
     Limit-keyin-TP/SL oqimi qo'shilganda, "📈 Bot grafikni aniqlasin"
     tugmasi ATAYLAB olib tashlangan edi (`chart._render()` o'sha payt
     `sl`/`tps`ni MAJBURIY parametr deb kutardi — TP/SL hali mavjud
     bo'lmagan qoralamada chaqirilsa xato berardi). Foydalanuvchi buni
     kamchilik sifatida to'g'ri payqadi — tugmani butunlay OLIB
     TASHLASH o'rniga, GRAFIKNING O'ZINI TP/SL'siz ishlaydigan qilish
     to'g'riroq yechim edi.
     - **Tuzatish**: `chart.py`da `_render()`ning `sl` parametri endi
       `float | None` — `None` bo'lsa: (a) y-o'qi diapazoni hisobida
       e'tiborga olinmaydi (`levels` ro'yxatidan chiqarib tashlanadi),
       (b) qizil stop chizig'i (`hline`) chizilmaydi. `tps=[]` allaqachon
       xavfsiz edi (bo'sh sikl). `setup_chart()` endi `draft.get("sl")`/
       `draft.get("tps")`ni `None`/`[]` bilan mos tekshiradi. Natijada:
       Limit-keyin-TP/SL qoralamasida grafik CHIZILADI — faqat ENTRY
       chizig'i bilan (● belgi), stop/maqsad chiziqlarisiz — TP/SL
       kiritilgach keyingi (yopilish) grafiklarida ular normal chiqadi.
     - `bot.py`: `preview_kb()`dagi `has_tpsl` shartli yashirish BUTUNLAY
       OLIB TASHLANDI — "📈 Bot grafikni aniqlasin" endi HAR DOIM
       ko'rsatiladi (barcha uchta chaqiruv nuqtasida: `show_preview()`,
       "bk" orqaga qaytish tugmasi).
     - Tekshirildi: `chart.setup_chart()` haqiqiy (soxta) shamlar bilan
       `draft={"sl": None, "tps": []}` bilan chaqirildi — YIQILMADI,
       haqiqiy PNG (32KB+, to'g'ri PNG sarlavhasi bilan) qaytardi; nazorat
       — `sl`/`tps` mavjud bo'lganda ham eskicha ishlashi tasdiqlandi.
       `preview_kb()` endi tugmani doim qaytarishi tekshirildi. Barcha
       oldingi mock testlar (13/13 tracker + bot.py mock testlari)
       o'zgarishsiz o'tdi. `python3 -m py_compile chart.py bot.py` — toza.
     - **Ta'sir doirasi**: faqat Limit-keyin-TP/SL oqimidagi "ochilish"
       grafigiga tegishli — yopilish grafigi (`signal_chart()`, TP/SL
       kiritilgandan KEYIN chiziladi, allaqachon to'liq ma'lumot bilan)
       va boshqa barcha grafik funksiyalari tegilmagan.
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — keyingi Limit
       signalda "📈 Bot grafikni aniqlasin" tanlansa, grafik xatosiz
       chizilishini kuzatish kerak.

132. **Foydalanuvchi (#131 LINEAUSDT yopilish grafigi skrinshoti bilan):
     "yana o'sha muammo hal qilinmagan. Tarixdagi narxni aniqlab yopib
     yuboryabti. Tp orqada kirish oldinda bo'lib qolgan. Bu muammoga
     yechim bot tarixdagi narxni tekshiryotganida bo'lyabti. Buni
     kelajakdagi narxni tekshiradigan qilishimiz kerak."** — skrinshotda
     ENTRY belgisi (△) grafikda EXIT belgisi (▽)dan KEYIN (o'ngda)
     chiqib qolgan — xronologik jihatdan mumkin emas ko'rinish. Kod
     bilan tekshirilganda: bu #129/#130'dagi TRACKER (haqiqiy savdo
     hisob-kitobi) muammosi EMAS — **`chart.py`ning `signal_chart()`
     GRAFIK CHIZISH funksiyasidagi alohida, mustaqil xato** ekani
     aniqlandi. `sig["pnl_pct"]`/`sig["r_multiple"]` (chartda ko'rsatilgan
     +1.98%/+4.46R) to'g'ridan-to'g'ri `tracker.py`dan (haqiqiy, to'g'ri
     xronologik tartibda hisoblangan) olinadi — GRAFIKDAGI belgilarning
     JOYI esa ALOHIDA, o'zining xato mantig'i bilan hisoblanadi.
     - **Ildiz sabab**: `entry_idx`/`exit_idx` "eng yaqin `close_ms`"
       (mutlaq farq) usulida qidirilardi — CONTAINS (oraliqqa tushish)
       emas. Matematik isbot: 1 daqiqalik shamning `close_ms`'i doim
       O'SHA daqiqaning OXIRIDA (`open_ms + dur - 1`), lekin displaydagi
       KATTAROQ timeframe (masalan 15m, sarlavhada "· 15m" ko'ringan)da
       — agar maqsad vaqt (`opened_at`, HAR DOIM 1m to'ldirish shamining
       OCHILISH vaqti, `tracker.py`da `datetime.fromtimestamp(c.open_ms/
       1000,...)`) o'z 15 daqiqalik shamining BOSHIDA (birinchi yarmida)
       joylashsa — O'SHA shamning `close_ms`'i emas, balki OLDINGI 15m
       shamning `close_ms`'i RAQAMIY jihatdan YAQINROQ chiqadi (chunki
       ikkala masofa yig'indisi `dur`ga teng — kim kichik bo'lsa, o'sha
       g'olib). `opened_at` DEYARLI HAR DOIM o'z shamining BOSHIDA
       (chunki u 1 daqiqalik aniqlik bilan yozilgan, 15m shamning
       BOSHLANISHIGA yaqin bo'lishi ehtimoli katta) — shuning uchun bu
       KAMDAN-KAM emas, **odatiy** holat edi: `entry_idx` tizimli
       ravishda HAQIQIYSIDAN OLDINGI shamga siljib qolardi. `closed_at`
       esa (`c.close_ms`dan yozilgani sabab) o'z shamining OXIRIDA
       joylashadi — shu sabab `exit_idx` odatda TO'G'RI chiqardi. Bu
       ANIQ foydalanuvchi ko'rgan naqshni tushuntiradi: exit to'g'ri
       joyda, entry esa undan OLDINGA (chapga) siljib qolgan.
     - **Foydalanuvchining "tarixdagi narxni tekshiryapti" tashxisi
       NOTO'G'RI YO'NALISHDA edi** (haqiqiy sabab tracker emas, chart
       edi) — lekin muammoning O'ZI (vizual chalkashlik) 100% TASDIQLANDI
       va tuzatildi.
     - **Tuzatish**: yangi umumiy `chart._idx_for_ms(candles, target_ms)`
       — endi maqsad vaqt shamning `[open_ms, close_ms]` oralig'iga
       TO'G'RIDAN-TO'G'RI TUSHADIGAN shamni qidiradi (topilmasa — oyna
       chetida bo'lgani uchun — eski "eng yaqin" usulga XAVFSIZ
       fallback). `signal_chart()`dagi `entry_idx`/`exit_idx` va
       `mini_chart()`dagi `exit_idx` (bir xil eski xato naqshi bilan)
       shu yangi funksiyaga o'tkazildi.
     - Tekshirildi: (1) shamning BOSHIDAGI vaqt — yangi usul TO'G'RI
       shamga tushishi, ESKI usul bilan SOLISHTIRILGANDA aynan bir
       oldingi shamni (isbotlangan xato) tanlashi; (2) shamning
       OXIRIDAGI vaqt — ikkala usul ham to'g'ri (nazorat/regressiya
       yo'q); (3) oraliqdan tashqaridagi vaqt — xavfsiz fallback,
       IndexError yo'q; (4) real stsenariy (entry shamning boshida,
       exit KEYINGI shamning oxirida) — `entry_idx <= exit_idx`
       KAFOLATLANDI. Barcha oldingi testlar (13/13 tracker + bot.py/
       chart.py mock testlari) o'zgarishsiz o'tdi. `python3 -m py_compile
       chart.py` — toza.
     - **Ta'sir doirasi**: `signal_chart()` (yopilgan signal natija
       grafigi — HAR YOPILISH postida ishlatiladi) va `mini_chart()`
       (veb sahifadagi kichik grafik). **Faqat KO'RINISH** — tracker.py,
       pnl/R hisob-kitobi, yoki bazadagi qiymatlar HECH QANDAY o'zgarmadi
       va hech qachon noto'g'ri bo'lmagan edi.
     - **Ishlashi Railway logi orqali TEKSHIRILMAGAN** — keyingi yopilgan
       signal grafigida entry belgisi endi to'g'ri (exit'dan OLDIN yoki
       bir xil joyda) chiqishini kuzatish kerak.

133. **Foydalanuvchi (#132'dagi tushuntirishga ishonmay): "hech narsa
     o'zgarmadi meni aytganimni qil faqat kelajakdagi narx xisobga
     olinsin bu faqat limit funksiyasida ishlasin."** — foydalanuvchi
     yangi konkret misol (skrinshot) KO'RSATMASDAN, #131'dagi eski
     shikoyatni (grafik xatosi sifatida ISBOTLANGAN va TUZATILGAN edi)
     yana takrorladi.
     - **Holat**: kod QAYTA TEKSHIRILDI (uchinchi marta) — `tracker.py`
       `process()`'da LIMIT signallar uchun "faqat kelajakdagi narx"
       tamoyili ALLAQACHON ikki qatlamda amalga oshirilgan:
       (1) #129 — signalning ENG BIRINCHI shami, agar yaratilishdan
       OLDIN boshlangan bo'lsa, butunlay o'tkazib yuboriladi; (2) #130 —
       LIMIT signalda TP/SL umuman signal ACTIVE (entry to'lgan)
       bo'lgunicha MAVJUD BO'LMAYDI, shuning uchun ularni "kelajakda
       emas" deb hisoblashning ILOJI YO'Q. Uchinchi, YANGI, KONKRET
       xato TOPILMADI (kod diqqat bilan qayta o'qildi) — bu #131'ning
       o'zi ALOHIDA (chart.py, #132'da tuzatilgan) muammo ekani
       ALLAQACHON matematik isbotlangan edi.
     - **Qaror — taxmin qilishni TO'XTATIB, DALIL yig'ishga o'tildi**:
       foydalanuvchi yangi misol keltirmasdan eski shikoyatni
       takrorlagani sabab, keyingi (to'rtinchi) o'zgarish nazariy
       taxminga asoslanardi — bu xavfli (kod bazasiga keraksiz
       murakkablik qo'shishi, yoki hatto haqiqiy ishlayotgan mantiqni
       buzishi mumkin edi). Shuning o'rniga `tracker.py`'ga DIAGNOSTIKA
       (`log.info`) qo'shildi — Railway logi orqali KEYINGI holatni
       ANIQ dalil bilan tekshirish uchun:
       - Signalning ENG BIRINCHI shami o'tkazib yuborilganda — aniq
         qatorlar bilan (sham vaqti, signal yaratilgan vaqt, low/high).
       - Entry TO'LGANDA — aniq qaysi shamda, qaysi narxda.
       - SL yoki TP TEGILGANDA (har safar, hodisa yopilishidan qat'i
         nazar) — aniq sham vaqti/low/high va entry to'lgan vaqt bilan
         SOLISHTIRIB.
     - **Bu KOD XATTI-HARAKATINI O'ZGARTIRMAYDI** — faqat kuzatuv
       (`log.info`, mavjud xatti-harakatga hech qanday ta'sir qilmaydi).
       Tekshirildi: `test_tracker.py` 13/13 o'zgarishsiz (loglash
       yon ta'sirsiz).
     - **Keyingi qadam — foydalanuvchidan SO'RALDI**: keyingi safar shu
       naqsh (limit signal "darrov" yopilgandek tuyulsa) yuz bersa,
       ANIQ signal raqamini aytish kerak — endi Railway logidan O'SHA
       signal uchun QAYSI sham, QAYSI narxda, ENTRY to'lgan vaqtdan
       necha soniya/daqiqa keyin TP/SL tegilgani ANIQ ko'rinadi. Shu
       DALIL asosida — agar HAQIQIY yangi xato topilsa — to'g'ri
       tuzatiladi; agar (yana) chart yoki tushunish farqi bo'lsa, buni
       ham ANIQ ko'rsatib berish mumkin bo'ladi.
     - **Ishlashi hali TEKSHIRILMAGAN** — bu birinchi navbatda
       DIAGNOSTIKA, YAKUNIY tuzatish emas. Keyingi CLAUDE.md yozuvi
       shu loglardan topilgan HAQIQIY sabab (yoki "xato topilmadi,
       hammasi to'g'ri ishlagan" tasdig'i) bilan davom etishi kerak.

134. **Foydalanuvchi (#133 LINEAUSDT, ANIQ signal raqami bilan): "133 da
     ham hali buy limitga narx kelmagan lekin kirildi deb xabar keldi
     keyin 5 sekunddan keyin TP1 bajarildi... aslida narx men qoygan
     limitga yaqin ham kelmadi."** — #133'dagi diagnostika logi (shu
     kunda #133'dan oldin qo'shilgan) endi ANIQ, YAKUNIY DALIL berdi —
     **TUB SABAB TOPILDI VA TASDIQLANDI**, foydalanuvchi hammasi
     BOSHIDAN BERI TO'G'RI edi.
     - **Railway log dalili** (o'zgartirilmagan, aynan qatorlar):
       ```
       Signal #133 yaratilgan: 2026-08-31 17:38:41 UTC
       "ENTRY TO'LDI" deb hisoblangan sham: 2026-08-31 12:43:00 UTC
         — signal yaratilishidan 4 SOAT 55 DAQIQA OLDIN
       "TP tegdi" deb hisoblangan sham: 2026-08-31 11:24:00 UTC
         — signal yaratilishidan 6 SOAT 14 DAQIQA OLDIN
       ```
       Ya'ni bot HAQIQATAN ham soatlab OLDINGI (tarixiy) narxlarga
       nisbatan "entry to'ldi" va "TP tegdi" deb qaror qilgan — foydalanuvchi
       aytgan aynan shu ("tarixdagi narxni tekshiryapti") edi. #129
       (bitta chegarasiz shamni o'tkazib yuborish) YETARLI EMAS edi,
       chunki bu yerda BUTUN QAYTGAN massiv (bitta emas!) soatlab eski
       edi — muammo boshqa, ancha KATTAROQ va TUB darajada edi.
     - **Ildiz sabab — `tracker.py`da `exchange.klines()` `end_ms`SIZ
       chaqirilardi**: `candles = await provider(...).klines(symbol,
       start_ms + 1)` — `end_ms` parametri UMUMAN berilmagan edi. Bu
       ANIQ MEXC xususiyati CLAUDE.md #47/#50'da ALLAQACHON
       hujjatlashtirilgan edi ("MEXC faqat `startTime` berilganda
       so'ralgan vaqtni DEYARLI E'TIBORGA OLMAYDI — o'rniga eng SO'NGGI
       `limit` (standart 500) shamni, HOZIRDAN orqaga sanab, qaytaradi")
       — LEKIN o'sha yozuvda tracker.py "bunga duch kelmaydi" deb
       NOTO'G'RI xulosa qilingan edi ("u doim 'hozirgacha' o'qiydi,
       shuning uchun end_ms'siz ham to'g'ri ishlaydi"). Bu xulosa FAQAT
       `start_ms` "hozir"dan SEZILARLI OLDIN bo'lganda (masalan
       navbatdagi oddiy poll, `last_checked_ms` bir necha soniya oldin)
       to'g'ri edi. **YANGI signalning ENG BIRINCHI tekshiruvida
       (`start_ms = created_at`, demak U HAM "hozir"ga teng) bu xulosa
       BUTUNLAY BUZILADI**: kutilgan oyna DEYARLI BO'SH (signal endigina
       yaratilgan), lekin MEXC baribir OXIRGI 500 DAQIQALIK (8+ soatlik!)
       tarixni qaytaradi — kuzatuv bu BUTUN eski tarixni "signal
       yaratilgandan keyin sodir bo'lgan" deb NOTO'G'RI "qayta o'ynatib",
       entry/TP/SL'ni SOATLAB OLDINGI narxlarga nisbatan "tegdi" deb
       hisoblardi. #129'ning "bitta chegarasiz shamni o'tkazib yuborish"
       tuzatishi bu yerda YETARLI EMAS edi — chunki muammo FAQAT
       BIRINCHI shamda emas, QAYTGAN BUTUN MASSIVDA edi (500 daqiqalik
       terish MEXC tomonidan sodir bo'lardi, `start_ms`dan qat'i nazar).
     - **Tuzatish**: `tracker.py`da `klines()` chaqiruviga endi HAR DOIM
       aniq `end_ms=now_ms` (chaqiruv vaqti) beriladi. `end_ms` berilsa
       MEXC (dokumentatsiya #47/#50'ga ko'ra) oynani ANIQ `[start_ms,
       end_ms]`ga cheklaydi — "eng so'nggi 500 shamni qaytarish"
       xatti-harakati BUTUNLAY yo'qoladi. `exchange.klines`/`forex.klines`/
       `stocks.klines` uchtasi ham bir xil imzoga ega (`end_ms` allaqachon
       mavjud, faqat FOYDALANILMAGAN edi) — shuning uchun qamrov barcha
       bozor turlariga (kripto/forex/aksiya) avtomatik tarqaladi.
     - **Boshqa chaqiruv nuqtalari TEKSHIRILDI**: `chart.py`/`bot.py`ning
       grafik funksiyalari (`_fetch` orqali) `end_ms`ni ALLAQACHON
       to'g'ri berardi (#50'da tuzatilgan edi) — faqat `tracker.py`ning
       O'ZI qoldirilgan edi. `bot.py`ning `_process_surge_candidate()`
       (kunlik shamlar, uzoq muddatli pasayishni tasdiqlash) `end_ms`siz
       qoladi, lekin bu YERDA xato EMAS — u yerda `limit` kichik (taxminan
       10-15) va so'ralgan oyna ALLAQACHON "hozirgacha" bo'lgani uchun
       MEXC'ning "so'nggi N shamni qaytarish" xatti-harakati AYNAN
       kutilgan natijaning O'ZI (tasodifiy emas, tekshirilgan).
     - Tekshirildi: (1) `test_tracker.py`ga yangi doimiy regressiya testi
       — `tracker.process()` chaqirilganda `exchange.klines()` ANIQ
       `end_ms` bilan (chaqiruv vaqtiga mos) chaqirilishini tasdiqlaydi;
       agar kimdir kelajakda bu parametrni yana olib tashlasa, test
       DARHOL qizil bo'ladi. Mavjud 13 ta holat o'zgarishsiz (jami 14/14).
       (2) Scratchpad'da xuddi shu tekshiruv alohida ham tasdiqlandi.
       `python3 -m py_compile tracker.py test_tracker.py` — toza.
     - **Ta'sir doirasi — JUDA KENG**: bu BARCHA yangi signallarga (limit
       VA market, barcha bozorlarga) tegishli edi — har safar signal
       yaratilib ENG BIRINCHI marta tekshirilganda, MEXC'dan (yoki
       forex/aksiya provayderidan) qaytgan butun 500 daqiqalik tarix
       noto'g'ri "signal yaratilgandan keyin" deb hisoblanardi. Bu #126,
       #127, #133 (va ehtimol boshqa ko'plab, alohida shikoyat
       qilinmagan) hodisalarning ANIQ tub sababi edi.
     - **Muhim saboq**: #129 (chegara-sham) va #130 (limit-keyin-TP/SL)
       tuzatishlari o'zlari HAM to'g'ri va foydali edi (haqiqiy, kichikroq
       muammolarni yechgan), lekin ular USHBU (ancha kattaroq) muammoni
       QISMAN "yashirgan" bo'lishi mumkin edi — shu sabab foydalanuvchi
       "hech narsa o'zgarmadi" deb his qilardi. Faqat #133'ning ANIQ
       signal raqami va Railway logidagi qattiq dalil orqaligina haqiqiy
       tub sabab topildi — bu foydalanuvchining "aniq misol bering"
       so'roviga (bu safar ANIQ signal raqami bilan) rioya qilishning
       qanchalik muhim ekanini ko'rsatadi.
     - **Ishlashi Railway logi orqali TEKSHIRILISHI SHART** — keyingi
       yangi signalda diagnostika logi (`ENTRY TO'LDI`/`sl_touched`/
       `tp_touched` qatorlari) endi signal yaratilgan vaqtga YAQIN
       (soatlab emas) sham vaqtlarini ko'rsatishi kerak.

135. **Foydalanuvchi: "134 signal limitga keldi lekin limit aktivlashmadi.
     Xatto pastga ham tushib ketti."** — #134 LINEAUSDT LONG, entry=0.002492.
     Railway logida (17:34dan 18:12gacha, 3 soat, `end_ms` tuzatilgandan
     KEYINGI davr ham kiradi) signal #134 haqida BITTA HAM qator topilmadi —
     na "ENTRY TO'LDI", na "kuzatuvida xato". Skrinshot bilan tasdiqlandi:
     joriy narx haqiqatan entry (0.002492) dan PASTDA (~0.002480 atrofida).
     Sandbox'dan MEXC API'ga to'g'ridan-to'g'ri chiqish YO'Q (agent-proxy
     403 — tashkilot siyosati), shuning uchun haqiqiy sham tarixini mahalliy
     tekshirib bo'lmadi — production DB'ga ham to'g'ridan-to'g'ri kirish
     yo'q (avvalgi cheklov). Tub sabab HALI ANIQLANMAGAN.
     - **Vaqtinchа qo'shilgan diagnostika** (`tracker.py`, `process()`,
       PENDING blokining "tegmadi" shoxobchasi): endi entryga 0.5% ichida
       kelib TEGMAGAN har bir sham ham loglanadi (`"PENDING, entryga
       TEGMADI"`) — oldin FAQAT tegib ACTIVE bo'lgan holat loglanardi,
       "tekshirdim-lekin-tegmadi" holati uchun log UMUMAN yo'q edi (shu
       bo'shliq #134'ni loglardan aniqlashni imkonsiz qilgan edi). Xatti-
       harakat o'zgarmadi — faqat yangi log.info() qatori.
     - Tekshirildi: `python3 -m py_compile tracker.py`, `test_tracker.py`
       14/14 o'zgarishsiz.
     - **Keyingi qadam**: deploy qilingandan keyin Railway logida #134
       uchun yangi "PENDING, entryga TEGMADI" qatorlari kutilmoqda — ular
       narxning entryga qanchalik yaqinlashganini (aniq sham low/high bilan)
       ko'rsatadi, tub sababni ANIQLASHGA yordam beradi (masalan: entry
       noto'g'ri saqlangan, symbol/market noto'g'ri, yoki boshqa sabab).
       Hali TUZATISH QILINMADI — avval dalil kerak (#133'dagi kabi).

136. **#134 — TUB SABAB TOPILDI VA TUZATILDI: hali TO'LIQ yopilmagan
     (shakllanayotgan) sham "tekshirilgan" deb belgilanardi.** Yuqoridagi
     (135-band) diagnostika va bevosita bazadan o'qilgan forenzika ANIQ
     dalil berdi:
     - **Baza yozuvi** (`db.get_signal(134)` to'g'ridan-to'g'ri o'qildi):
       `created_at=2026-08-31 18:00:33.222 UTC`, `status=PENDING`.
     - **Haqiqiy sham tarixi** (birjadan to'g'ridan-to'g'ri): entry
       (0.002492) signal yaratilgandan KEYIN, 18:01:00 shamida ANIQ
       tegilgan (`low=0.00249 high=0.002493`) — bu #129'ning "yaratilishdan
       oldingi birinchi shamni o'tkazib yuborish" himoyasiga TEGMAYDI
       (chunki bu sham signal yaratilgandan KEYIN boshlangan). Shunga
       qaramay signal soatlab (30+ daqiqa) PENDING qolib ketaverdi.
     - **Ildiz sabab**: `tracker.py`da `for idx, c in enumerate(candles):
       last_ms = c.close_ms` — bu qator HAR BIR shamda SHARTSIZ ishlaydi,
       hatto sham hali TO'LIQ yopilmagan (MEXC joriy shakllanayotgan
       shamni ham qaytaradi, `close_ms`si hozirdan KEYIN bo'lsa ham)
       bo'lsa ham. Agar entry narxga aynan shu shamning HALI so'ralmagan
       (kelajakdagi) qismida tegsa — masalan poll 18:01:15da bo'lib,
       sham hali 18:01:59gacha davom etayotgan bo'lsa, o'sha ONDA
       shamning low/high'i hali YAKUNIY EMAS — keyingi pollda
       `last_checked_ms` bu shamning to'liq `close_ms`siga ALLAQACHON
       o'rnatilgan bo'lgani uchun bu sham QAYTA SO'RALMAYDI. Sham
       TO'LIQ yopilgach paydo bo'ladigan HAQIQIY (yakuniy) low/high
       ABADIY yo'qolib qoladi — signal narx entryga necha marta tegib
       o'tsa ham PENDING'da qolib ketaveradi.
     - **Tuzatish**: `klines()` chaqiruvidan keyin, sikldan OLDIN — oxirgi
       qaytgan sham(lar) hali TO'LIQ yopilmagan bo'lsa (`close_ms >
       now_ms`) BUTUNLAY tashlab yuboriladi: `while candles and
       candles[-1].close_ms > now_ms: candles = candles[:-1]`. Bunday
       sham keyingi pollda (u haqiqatan yopilib, YAKUNIY low/high bilan)
       qaytadan so'raladi — hech qanday teginish yo'qolmaydi.
     - **#133'dan FARQI**: #133 ESKI (signal yaratilishidan SOATLAB
       oldingi) narxni noto'g'ri "yangi" deb hisoblagan edi. #134 esa
       aksincha — YANGI (hali sodir bo'lmagan, kelajakdagi) narxni
       "allaqachon tekshirilgan" deb noto'g'ri belgilagan. Ikkalasi ham
       bir xil oilaga tegishli (sham chegaralari bilan bog'liq nozik
       xatolar), lekin mustaqil, alohida topilgan va tuzatilgan xatolar.
     - **Testlar**: `test_tracker.py`ga yangi (15-) holat qo'shildi — hali
       yopilmagan sham TASHLAB YUBORILISHINI (va `save_progress`
       chaqirilMAsligini) hamda xuddi shu narx TO'LIQ yopilgandan keyin
       TO'G'RI aniqlanishini tekshiradi. Sintetik shamlar HAQIQIY joriy
       vaqtga nisbatan hisoblangani sabab `NOW` konstantasi 1 soat ORQAGA
       suriltdi (aks holda barcha eski testlar ham "hali yopilmagan" deb
       noto'g'ri buzilardi). Mavjud 14 ta holat o'zgarishsiz (jami 15/15).
     - **Vaqtinchа forenzika kodi OLIB TASHLANDI** (`bot.py`dagi
       `_forensics_signal_134()`) — vazifasini bajardi, tub sabab
       topildi. Doimiy diagnostika (`tracker.py`dagi "PENDING, entryga
       TEGMADI" logi, 135-bandda qo'shilgan) esa SAQLAB QOLINDI —
       kelajakda shunga o'xshash holatlarni tezroq aniqlashga yordam
       beradi.
     - **Ta'sir doirasi**: bu HAR QANDAY Limit (PENDING) signalga
       tegishli edi — entry narxi aynan poll paytida shakllanayotgan
       shamning "hali sodir bo'lmagan" qismida tegilsa, signal ABADIY
       PENDING qolib ketardi (narx keyinroq entrydan uzoqlashib ketsa,
       foydalanuvchi buni "limit hech qachon aktivlashmadi" deb ko'rardi
       — aynan #134'dagi shikoyat).
     - **Ishlashi Railway logi orqali TEKSHIRILISHI SHART** — keyingi
       Limit signallarda entry narxga tegishi bilanoq (garchi bu poll
       paytida shakllanayotgan shamda bo'lsa ham) 1-2 poll ichida
       "ENTRY TO'LDI" logi chiqishi kerak, "PENDING, entryga TEGMADI"da
       abadiy qolib ketmasligi kerak.

137. **Foydalanuvchi: "bekor qilish tugmasi va entryni o'zgartirish
     tugmasini qo'sh."** — PENDING (hali entryga tegmagan) signalning
     boshqaruv oynasida (`manage_view()`) ilgari faqat stop/maqsad
     o'zgartirish va umumiy "🔒 To'liq yopish" tugmasi bor edi — PENDING
     uchun ma'nosi noaniq ("to'liq yopish" pozitsiya hali OCHILMAGANDA
     chalkash) va entry narxini tuzatishning umuman iloji yo'q edi
     (masalan xato yozilgan bo'lsa, faqat butun signalni bekor qilib
     qaytadan yaratish kerak edi).
     - `manage_view()`: `pending = sig["status"] == "PENDING"` — PENDING
       bo'lsa (sl mavjud yoki `sl=None` — ikkala holatda ham) endi
       "✏️ Entry" tugmasi qo'shildi. "🔒 To'liq yopish" tugmasi PENDINGda
       "❌ Bekor qilish" deb ko'rsatiladi (xuddi shu `close:` callback —
       `close_now()` PENDING uchun ALLAQACHON `db.cancel_signal()`
       chaqirardi, faqat matni chalkash edi; backend o'zgarmadi, faqat
       aniqroq nom).
     - Yangi `on_manage_entry()` (`mentry:{sid}`) — `AWAITING_ENTRY[uid]`
       o'rnatadi, `✏️ Stop` bilan bir xil andozada yangi narx so'raydi.
       Faqat PENDING'da ishlaydi (ACTIVE bo'lsa — entry ALLAQACHON
       bajarilgan, o'zgartirish ma'nosiz — aniq xabar bilan rad etiladi).
     - `handle_manage_input()`ga yangi shoxobcha: narxni tekshiradi
       (musbat, eski entrydan 0.5x–1.5x oralig'ida — xato yozuvni
       tutish uchun, `✏️ Stop` bilan bir xil himoya), agar `sl` allaqachon
       mavjud bo'lsa (tezkor matn usulida yaratilgan Limit) yangi entry
       mavjud SL/TP bilan `parsing.validate()` orqali mantiqan mos
       kelishini ham tekshiradi (masalan LONG uchun SL entrydan baland
       bo'lib qolmasin). `db.set_entry()` — yangi, faqat `status='PENDING'`
       bo'lganda ishlaydi.
     - Tekshirildi (scratchpad mock testlar, haqiqiy DB/Telegram'siz):
       (1) 4 holatning barchasida (`PENDING`/`sl bor`, `ACTIVE`/`sl bor`,
       `PENDING`/`sl=None`, `ACTIVE`/`sl=None`) tugmalar TO'G'RI
       ko'rsatiladi/yashiriladi; (2) `handle_manage_input()`ning Entry
       shoxobchasi — noto'g'ri raqam, juda uzoq narx, mavjud SL/TP bilan
       mantiqsiz narx barchasi rad etiladi (aniq xabar bilan, qayta
       so'raladi), to'g'ri narx saqlanadi va guruhga xabar boradi, ACTIVE
       signalda butunlay rad etiladi.
     - Sxema o'zgarishi YO'Q — `entry` ustuni allaqachon mavjud, faqat
       yangi `UPDATE` funksiyasi qo'shildi. `test_tracker.py` 15/15
       o'zgarishsiz (bu o'zgarish faqat `bot.py`/`db.py`da,
       `tracker.py`ga tegmaydi).

138. **Foydalanuvchi (Bulltard.com kanali skrinshoti bilan): "Biz ham
     shunaqa chart va shunaqa indikator qo'shilgan alohida keladigan
     xabar qo'sha olamizmi?"** — MACD kesishmasi skaneri qo'shildi: top
     hajmli juftliklarda MACD(12,26,9) chizig'i signal chizig'ini kesib
     o'tsa, sham grafigi + MACD paneli bilan `NEWS_CHANNEL_ID` kanaliga
     alohida xabar.
     - **Foydalanuvchi tanlovlari** (so'ralib aniqlangan): juftliklar —
       24s hajmi $10M dan yuqorilari (surge skaneridagi bilan bir xil
       mantiq); timeframe — **4h va 1d** (30m ataylab OLINMADI: kuniga
       100-200 xabar spamga aylanardi); kanal — mavjud NEWS kanali
       (yangi kanal ochilmadi).
     - **`indicators.py` (YANGI, kutubxonasiz)**: `ema()`, `macd()`,
       `crossover()`, `is_strong()`. Sof Python — `numpy`/`pandas`
       qo'shilmadi (requirements.txt o'zgarmadi). `is_strong()` —
       "super" kesishma: (1) kesishma nol chizig'ining TO'G'RI tomonida
       (trend yo'nalishi bo'yicha), (2) gistogramma oxirgi 20 ustunning
       o'rtacha mutlaq qiymatidan katta (shovqin emas).
     - **`chart.py` -> `macd_chart()`**: ikki panel bitta x-o'qida —
       yuqorida shamlar (`_draw_candles` QAYTA ISHLATILDI, yangi chizish
       kodi yozilmadi), pastda MACD/signal chiziqlari + rangli
       gistogramma. Kesishma shami ikkala panelda vertikal chiziq bilan
       belgilanadi. Hajm profili ATAYLAB chizilmaydi (MACD paneliga joy
       kerak va bu yerda profilning ma'nosi yo'q).
     - **TEZLIK CHEGARASI — asosiy dizayn qarori**: 250 juftlik x 2
       timeframe = har skanerda 500 so'rov bo'lardi. Lekin 4h shami har
       4 soatda, 1d shami kuniga BIR MARTA yopiladi — yopilmagan sham
       bo'yicha qayta skanerlash mutlaqo keraksiz. Shu sabab job har
       `MACD_SCAN_SECONDS` (300s) uyg'onadi, lekin har timeframe uchun
       oxirgi skanerlangan sham chegarasi `bot_settings`da saqlanadi va
       YANGI sham yopilmagan bo'lsa job **birjaga bitta ham so'rov
       yubormasdan** darhol qaytadi. Natijada kuniga ~1750 so'rov
       (6x4h + 1x1d skaner), har biri `MACD_CONCURRENCY=5` bilan
       cheklangan.
     - **Faqat YOPILGAN sham**: `_last_closed_open_ms()` joriy
       (shakllanayotgan) shamni ATAYLAB hisobga olmaydi va
       `_macd_check_symbol()` `c.open_ms <= expected_open_ms` bo'yicha
       filtrlaydi — bu #136 (signal #134) dagi bilan AYNAN BIR XIL
       tamoyil: yopilmagan shamning low/high/close'i hali yakuniy emas,
       MACD ham o'zgarib turadi.
     - **Takrorni bloklash ATOMAR**: yangi `macd_alerts` jadvali
       (PRIMARY KEY `symbol+timeframe+candle_open_ms`), `claim_macd_
       alert()` esa `INSERT ... ON CONFLICT DO NOTHING` — "avval
       tekshir, keyin yoz" ikki bosqichli bo'lgani uchun deploy paytida
       ikki jarayon ustma-ust kelsa bir xil xabar IKKI marta ketishi
       mumkin edi; endi qaysi biri yozuvni birinchi kiritsa — faqat
       o'sha postlaydi. 30 kundan eski yozuvlar skanerning o'zi
       tomonidan tozalanadi (alohida job kerak emas).
     - Tekshirildi: (1) `indicators.py` — 12 ta holat (EMA
       o'zgarmas/monoton, MACD nol/musbat, bullish va bearish kesishma
       aniqlanishi, `is_strong` nol chizig'i sharti, bo'sh/qisqa
       ro'yxatlarda yiqilmaslik); (2) `macd_chart()` — haqiqiy PNG
       chiqarildi va KO'RIB tekshirildi; (3) **HAQIQIY Postgres** bilan
       11 ta holat: MIGRATE o'tishi, ustunlar, birinchi/takroriy
       chaqiruv, boshqa timeframe/juftlik mustaqilligi, **5 ta parallel
       chaqiruvdan faqat bittasi True**, eski yozuv tozalanishi, MIGRATE
       idempotentligi; (4) to'liq `macd_scan_job()` oqimi soxta birja va
       soxta Telegram bilan — 11 ta holat, jumladan **ikkinchi
       chaqiruvda birjaga umuman so'rov yuborilmasligi** va belgi
       tozalansa ham dedup jadvali takrorni bloklashi.
       `test_tracker.py` 15/15 o'zgarishsiz.
     - Sozlamalar: `MACD_TIMEFRAMES` (4h,1d), `MACD_SCAN_SECONDS` (300),
       `MACD_MIN_VOLUME_USD` (10M), `MACD_MAX_SYMBOLS` (200),
       `MACD_CONCURRENCY` (5), `MACD_CANDLES` (120), `MACD_ONLY_STRONG`
       (0 — yoqilsa faqat "super" kesishmalar, xabar soni keskin
       kamayadi).
     - **Ishlashi Railway logi orqali TEKSHIRILISHI SHART** — keyingi
       4h sham yopilgandan keyin (UTC 00/04/08/12/16/20:00) logda
       "MACD skaner: 4h — N juftlikdan M ta kesishma" qatori chiqishi
       kerak.

139. **Foydalanuvchi: "Endi 3 xil til qo'shaylik. Uzbek Rus Ingiliz
     tili."** — ko'p tillilik BOSQICHMA-BOSQICH qo'shilyapti (kod bazasida
     ~530 ta foydalanuvchiga ko'rinadigan matn, 122 ta tugma, 303 ta
     xabar joyi bor — bir yo'la tarjima qilish xavfli). Bu **1-bosqich:
     infratuzilma + til tanlash + asosiy menyu**.
     - **Foydalanuvchi tanlovi** (so'ralib aniqlangan): qamrov — "menyu +
       guruh xabarlari" (kanal posti hozircha tegilmaydi); usul —
       bosqichma-bosqich.
     - **IKKI xil til ATAYLAB ajratilgan** — bu eng muhim arxitektura
       qarori: `users.lang` odamning SHAXSIY menyusi uchun,
       `workspaces.lang` esa GURUHGA ketadigan xabarlar uchun. Sabab:
       guruh posti hammaga BITTA ketadi, uni har bir a'zoga o'z tilida
       yuborib bo'lmaydi — shuning uchun tilni guruhning O'ZI tanlaydi.
     - **`i18n.py` (YANGI)**: `LANGS` (uz/ru/en), `STRINGS` lug'ati,
       `t(key, lang, **kwargs)`, `normalize()`, `missing()`. Kalit yoki
       tarjima topilmasa o'zbekchaga, u ham bo'lmasa kalitning O'ZIGA
       qaytadi — ekran HECH QACHON bo'sh qolmaydi. `missing()` qaysi
       kalitda qaysi til yozilmaganini qaytaradi (keyingi bosqichlarda
       to'ldirib borish uchun).
     - **Eski qatorlar buzilmaydi**: `lang` NULL = hali tanlanmagan ->
       `normalize()` o'zbekchaga tushiradi. Ya'ni migratsiyadan keyin
       hamma narsa avvalgidek o'zbekcha ko'rinadi.
     - **Bosqichma-bosqich ko'chirish**: `main_menu_kb(...)` ga
       ixtiyoriy `lang` parametri qo'shildi (berilmasa o'zbekcha), yangi
       `menu_back_kb(lang)` yordamchisi qo'shildi, `MENU_BACK_KB`
       konstantasi esa `menu_back_kb()` natijasi sifatida SAQLANDI —
       shu sabab hali tarjimaga o'tkazilmagan ~100 ta chaqiruv joyi
       o'zgarishsiz ishlayveradi.
     - **Til tanlash**: birinchi `/start`da (faqat shaxsiy chatda)
       UCHALA tilda yozilgan savol bilan so'raladi (odam qaysi tilni
       tushunishini hali bilmaymiz), keyin menyudagi "🌐 Til" tugmasi
       yoki `/til` buyrug'i orqali o'zgartiriladi. Til o'zgargach DARHOL
       yangi tildagi menyu ko'rsatiladi.
     - **Kesh**: til deyarli har xabarda kerak, shu sabab `_LANG_CACHE`
       (o'zgartirilganda darhol yangilanadi; til faqat shu bot orqali
       o'zgargani uchun boshqa eskirish yo'li yo'q).
     - Tekshirildi: (1) `i18n` birliklari — 3 til, noma'lum til va
       yo'q kalit fallback'i; (2) **HAQIQIY Postgres** bilan 10 ta holat
       (ustunlar, NULL fallback, UPSERT, mavjud qatorga yozishda
       `username` saqlanishi, guruh va odam tillari mustaqilligi,
       MIGRATE idempotentligi); (3) to'liq oqim 16 ta holat — birinchi
       `/start`da til so'ralishi, tanlangach menyu O'SHA tilda,
       ikkinchi `/start`da qayta so'ralmasligi, tilni almashtirish,
       `lang` berilmaganda o'zbekcha qolishi, eski `MENU_BACK_KB`
       o'zgarmagani. `test_tracker.py` 15/15, MACD oqimi 11/11.
     - **Keyingi bosqichlar** (hali QILINMAGAN): sehrgar (yangi signal),
       statistika/ochiq signallar ekranlari, yordam matni, xato
       xabarlari, guruhga ketadigan signal/TP/SL xabarlari
       (`workspaces.lang` ustuni tayyor, lekin hali ishlatilmayapti).

140. **Foydalanuvchi: "Shu sehrgar kerak emas chunki bizda limit order va
     market order bor. Sehrgarni qo'llanmadan ham umumiy ish jarayonidan
     ham olib tashlash kerak. Hamma signallarni birma bir qo'lda
     kiritishsa qulayroq bo'ladi."** — sehrgar (ConversationHandler, ~220
     qator) BUTUNLAY olib tashlandi, lekin uning IKKI imkoniyati matn
     usuliga KO'CHIRILDI (foydalanuvchi shu variantni tanladi).
     - **Nega ko'chirish kerak edi**: sehrgar orqali AYNAN SHU SESSIYADA
       qo'shilgan ikki funksiya ishlardi — (a) #128/#132 "Darhol" rejimida
       entry avtomatik (foydalanuvchi: "bot o'zi bozor narxini olib
       entryni avtomatik xisoblasin"), (b) #130 limit-keyin-TP/SL
       (foydalanuvchining O'Z taklifi, #133/#134 muammosining eng
       ishonchli yechimi). Sehrgarni shundoq o'chirsak, ikkalasi ham
       yo'qolardi — shu sabab avval foydalanuvchidan so'raldi.
     - **`parsing.parse()` ga `allow_partial` qo'shildi**: `"BTC long
       market"` -> `entry=None` (chaqiruvchi jonli narxni oladi),
       `"BTC long 65000"` -> `sl=None, tps=[]` (TP/SL limit to'lgach
       so'raladi).
     - **XAVF va uning yechimi**: `side` matnda ko'rsatilmasa AVTOMATIK
       "LONG" bo'ladi — ya'ni to'liq formatda yagona himoya "entry+SL+TP
       uchalasi bo'lsin" qoidasi edi. Uni yumshatganda oddiy suhbat
       ("BTC 65000 ga chiqadi") signal bo'lib qolardi. Shu sabab qisqa
       formatlarda **long/short so'zi MAJBURIY** (`explicit_side`), va
       raqamlar faqat SOF raqamli bo'laklardan olinadi (juftlik nomidagi
       raqam narx deb o'qilmasin). `allow_partial` standart holda
       `False` — vision (rasm) va tahrir oqimlari o'zgarishsiz qoldi.
     - **"➕ Yangi signal" tugmasi** endi sehrgarni emas, FORMAT
       yo'riqnomasini ko'rsatadi (uchala usul bitta ekranda) — `/new`
       ham shunga qaraydi. Tugma o'chirilmadi: eng ko'p beriladigan
       savol aynan "qanday yozaman?" edi.
     - **`_parse_price()` SAQLANDI** — u sehrgar blokining ichida edi,
       lekin stop/entry/maqsad tahririda va depozitda ham ishlatiladi
       (8 joyda); blok o'chirilganda ajratib olindi.
     - **Qo'llanma** (`guide.py`) va bot ichidagi yordam matni qayta
       yozildi: "sehrgar" bo'limi olib tashlandi, o'rniga uchta yo'l
       (to'liq / faqat kirish narxi / market) tushuntirildi.
     - Tekshirildi: (1) `parse()` 30 ta holat — eski to'liq format
       o'zgarmagani, ikki yangi format, **8 xil oddiy suhbat rad
       etilishi**, chegara holatlari (raqamsiz, ikkita raqam,
       yarim-yorti TP/SL); (2) `on_text_signal` oqimi 13 ta holat —
       market'da jonli narx olinishi, limit'da TP/SL kutilishi, suhbatga
       jim qolish, narx olinmaganda tushunarli xabar. `test_tracker.py`
       15/15, MACD 11/11, til oqimi 16/16 o'zgarishsiz.
     - **Yo'l-yo'lakay topilgan ESKI kamchilik** (tuzatilmadi, alohida
       ish): raqam bilan BOSHLANADIGAN juftliklar (`1INCHUSDT`,
       `1000PEPEUSDT`) `symbol_candidates()` tomonidan umuman tanilmaydi
       — to'liq formatda ham ishlamaydi, ya'ni sehrgar bilan bog'liq
       emas.

141. **Foydalanuvchi: "Til o'zgartirildi yozuvidan keyin xechnarsa
     chiqmayabti. Til tanlangan bosh menyuga avtomatik o'tqizib
     yuborsin."** — #139 dagi `on_lang_set()` da boshi berk ko'cha bor
     edi: u `resolve_workspace()` chaqirardi, u esa YANGI odamda (hali
     workspace yo'q, birinchi `/start`da til so'ralgan holat — ya'ni
     AYNAN eng ko'p uchraydigan yo'l!) `None` qaytarardi va ekranda
     faqat "✅ Til o'zgartirildi." qolib ketardi — tugmasiz, davom etish
     imkonisiz.
     - Tuzatish: endi `/start`dagi AYNAN o'sha oqim (`get_ws_or_prompt`)
       ishlatiladi — u workspace bo'lmasa onboarding/tanlov ekranini
       O'ZI ko'rsatadi, bo'lsa bosh menyu YANGI xabar sifatida yuboriladi
       (`q.message.reply_text`, eski xabar esa til tasdig'iga o'zgaradi).
       `can_view` tekshiruvi ham `/start`dagidek qo'shildi.
     - **Sabab (saboq)**: `resolve_workspace()` — sof "topib ber"
       funksiyasi, `get_ws_or_prompt()` esa "topib ber YOKI keyingi
       qadamni ko'rsat". Callback ichida birinchisini ishlatish oson
       xato — natijada foydalanuvchi hech qanday yo'l ko'rsatilmagan
       ekranda qoladi.
     - Tekshirildi: til oqimi testiga YANGI holat qo'shildi —
       `get_ws_or_prompt` workspace `None` qaytarganda ham chaqirilishi
       (ya'ni onboarding ko'rsatilishi) va til tasdig'i baribir
       chiqishi. Jami 19/19 (avval 16 ta edi). `test_tracker.py` 15/15,
       matn oqimi 13/13 o'zgarishsiz.

142. **Foydalanuvchi: "menga bu yoqmadi avvalgisini qaytar. 2 chi
     rasmdagidek harbir tp sl alohida alohida so'rasin. Darhol tugmasida
     avtomatik narxni belgilasin."** — #140 (sehrgarni olib tashlash)
     BEKOR QILINDI, sehrgar to'liq qaytarildi (`git revert 5c1c782`,
     tarix qayta yozilmadi).
     - **Sabab**: #140 da sehrgarning imkoniyatlari matn formatiga
       ko'chirilgan edi (`"BTC long market"`, `"BTC long 65000"`), lekin
       amalda foydalanuvchi juftlik nomini "btc" deb yozganda yoki
       kalit so'zsiz yozganda bot jim qolardi — ya'ni **matn usuli
       xatoga yo'l qo'yishga umuman toqat qilmaydi**, sehrgar esa har
       qadamda aniq savol beradi va noto'g'ri kiritilganda qayta so'raydi
       ("Noto'g'ri raqam. Qayta kiriting"). Qadamma-qadam so'rash —
       xatoni O'SHA ZAHOTI ko'rsatadi, bitta uzun satr esa faqat
       "tanilmadi" deydi.
     - **Saboq**: ishlab turgan, o'rganilgan UI oqimini "endi ortiqcha"
       deb o'chirishdan oldin, uning o'rniga qo'yiladigan yo'l AYNAN SHU
       xatolarga bardosh berishini tekshirish kerak. Bu yerda matn usuli
       funksional jihatdan teng edi, lekin kechirimli emas edi.
     - **Nima qaytdi**: `ConversationHandler` (WIZ_SYMBOL → WIZ_MODE →
       WIZ_SIDE → WIZ_ENTRY → WIZ_TP → WIZ_SL), "➕ Yangi signal" tugmasi
       va `/new` yana sehrgarni ochadi, `guide.py` dagi "Yo'l 1 —
       sehrgar" bo'limi.
     - **Nima YO'QOLDI (ataylab)**: `parsing.parse()` dagi
       `allow_partial` va u bilan kelgan qisqa formatlar. Ular sehrgar
       bilan birga turolmaydi: `allow_partial` yoqilgan holda oddiy
       suhbat ("BTC long 65000" kabi yozuv) signal loyihasini ochib
       yuborardi — bu #140 dan OLDIN mavjud bo'lmagan xatti-harakat va
       foydalanuvchi uni so'ramagan. Sehrgar bu ikki imkoniyatni
       (avtomatik entry, limit-keyin-TP/SL) allaqachon o'z ichida
       beradi, shuning uchun yo'qotish yo'q.
     - **Foydalanuvchi nomlagan ikki xatti-harakat MAVJUDLIGI
       tasdiqlandi**: (a) "🎯 Oddiy (darhol)" bosilganda `wizard_side()`
       `safe_last_price(..., fresh=True)` bilan jonli narxni oladi va
       "4/6 — Entry avtomatik: <narx> (joriy bozor narxi)" deb ko'rsatib,
       entry qadamini butunlay o'tkazib yuboradi; (b) TP (5/6) va SL
       (6/6) — ALOHIDA qadamlar.
     - Tekshirildi: sehrgar oqimi uchun YANGI test yozildi — 24 ta holat
       (darhol rejimida avtomatik entry va `fresh=True`, TP/SL alohida
       qadamlar, limit rejimida `sl=None, tps=[]`, noto'g'ri kiritishda
       qayta so'rash, bekor qilish, narx olinmaganda qo'lda so'rashga
       qaytish). `test_tracker.py` 15/15, til oqimi 19/19,
       `parse()` to'liq format o'zgarishsiz.

143. **To'lov boti (whale-payment-bot) Mini App'iga jonli statistika berish —
     `/g/<id>/stats.json` va `?solo=1`.** Foydalanuvchi: "webdagi statistikani
     mamurjonpaybotdagi statistikaga mos ravishda ulay olasanmi? Faqat meni
     guruhimini sahifasi ko'rinsin. Mamurjonpaybot web sahifasidagi umumiy
     statitika tagida umumiy ko'rish tugmasi bo'lsin va uni bosish orqali
     huddi tradecontrbot dagi web whales uzb sahifasi ochilsin."
     - **`_group_numbers(ws)` — yangi funksiya**: guruh sahifasidagi 4 plita
       (Yopilgan signallar / Winrate / Jami natija / O'rtacha R) endi SHU
       yerda hisoblanadi. `group_page` ham, yangi JSON nuqtasi ham o'shani
       chaqiradi. **Sabab**: to'lov botining Mini App'ida ko'rinadigan son
       guruh sahifasidagi son bilan bir xil bo'lishi SHART — ikki joyda ikki
       marta hisoblansa, kelajakdagi tuzatish bittasiga tegib, ikkinchisi
       eskirib qolardi.
     - **`GET /g/<id>/stats.json`** — `{name, total, wins, winrate, net_pct,
       net_label, avg_r, open, url, cards[]}`. `cards` — aynan plitalar
       ro'yxati, chaqiruvchi hech narsani qayta formatlamasligi uchun tayyor
       matn ko'rinishida.
     - **Darvoza YANGI EMAS**: `public_workspace()` — HTML sahifa bilan bir
       xil. Ochiq bo'lmagan guruh 404 qaytaradi. Ya'ni bu nuqta hech qanday
       yangi ma'lumot oshkor qilmaydi, allaqachon ochiq sahifada ko'rinib
       turgan raqamlarni mashina o'qiy oladigan shaklda beradi — shu sabab
       `Access-Control-Allow-Origin: *` ham xavfsiz.
     - **`?solo=1`** (guruh sahifasida) — "← Barcha guruhlar" havolasini
       yashiradi. Foydalanuvchining "Faqat meni guruhimini sahifasi
       ko'rinsin" talabi: sahifa boshqa botning Mini App'idan ochiladi va u
       yerdan boshqa guruhlar ro'yxatiga o'tish chalg'ituvchi. Kesh kaliti
       ham ajratildi (`g<id>` va `g<id>s`) — aks holda birinchi so'ragan
       ko'rinish ikkinchisiga ham berilib ketardi.
     - `open` — faqat ACTIVE pozitsiyalar soni (PENDING sanalmaydi, ular hali
       ochilmagan). Juftlik nomi berilmaydi — ochiq sahifadagi qoida bilan bir xil.
     - Tekshirildi: `aiohttp` test klienti bilan 24 ta holat — JSON raqamlari
       HTML sahifadagi raqamlar bilan bir xilligi, `solo=1` da havola
       yo'qolishi, ikki kesh kalitining aralashmasligi, ochiq bo'lmagan
       guruhda 404. `test_tracker.py` 15/15.

144. **`?embed=1` — sahifa boshqa Mini App ichidagi iframe'da.** Foydalanuvchi:
     "tugmani bossam brauzerga otib yuboryabti. Buni web sahifada saqlab
     qolish kerak. Balki alohida oyna sifatida. Brauzerga otib yuborsa
     to'lov qilish uchun mijoz yana qaytishi kerak bo'ladi telegramga."
     - To'lov botining Mini App'i endi `tg.openLink()` ishlatmaydi (u tashqi
       brauzerni ochadi) — sahifani O'Z ichida, ustidan chiqadigan oynada
       (iframe) ko'rsatadi. Sabab sof tijoriy: brauzerga chiqqan mijoz to'lov
       uchun Telegram'ga QAYTISHI kerak bo'ladi va ko'pi qaytmaydi.
     - Shu sabab `page()`ga `embed` argumenti qo'shildi: `embed=1` bo'lganda
       **`TG_SCRIPT` chiqarilmaydi**. Aks holda `applyTop()` mobil mijozda
       tepaga 72px bo'sh joy qo'shardi — u Telegram'ning suzuvchi sarlavhasi
       uchun, iframe ichida esa unday sarlavha yo'q va faqat katta bo'sh
       chiziq qolardi.
     - `embed` `solo`ni ham anglatadi ("Barcha guruhlar" havolasi yo'q).
       Kesh kaliti uchinchi ko'rinish uchun ajratildi: `g<id>` / `g<id>s` /
       `g<id>e` — aks holda iframe uchun tayyorlangan sahifa oddiy
       foydalanuvchiga ham berilib ketardi.
     - `stats.json` dagi `url` endi `?embed=1` qaytaradi (avval `?solo=1`).
       `solo` o'zi olib tashlanmadi — havolani oddiy joyda ulashish uchun
       hamon foydali.
     - Tekshirildi: 30/30 (avvalgi 24 tasiga embed uchun 6 ta yangi holat
       qo'shildi — Telegram skripti chiqmasligi, oddiy sahifada esa hamon
       chiqishi, uchta kesh kalitining aralashmasligi). `test_tracker.py` 15/15.

145. **Yopilgan savdo uchun ULASHISH kartasi (`card.py`).** Foydalanuvchi
     BingX'ning "PnL sharing" kartasini ko'rsatib: "harbir yopilgan signal
     uchun shunday rasm generat qiladigan ishlab chiqishimiz kerak. Spotga
     moslab. Birja logolari o'rniga username va tradecontrbot logosi va qr
     kodi."
     - **Grafikdan ALOHIDA maqsad**: `chart.signal_chart()` — TAHLIL uchun
       (shamlar, darajalar, chiqish nuqtasi). `card.pnl_card()` — ULASHISH
       uchun: bitta katta foiz, juftlik, QR. Ikkalasi bitta ALBOMDA ketadi
       (`send_media_group`), aks holda guruhga ketma-ket ikki bildirishnoma
       tushardi.
     - **Nega matplotlib emas, Pillow**: bu grafik emas, MAKET. Matnni
       pikselgacha joylashtirish, dumaloq avatar, QR paneli — Pillow'da
       to'g'ridan-to'g'ri va tezroq.
     - **Shriftlar matplotlib g'ildiragi ichidan olinadi**
       (`mpl-data/fonts/ttf/DejaVuSans*.ttf`). Tizim shriftlariga tayanib
       bo'lmaydi — Railway konteynerida ular bo'lmasligi mumkin, matplotlib
       esa allaqachon talab qilinadi, ya'ni shrift HAR DOIM bor.
     - **Spotga moslash**: yelka (`25X`) o'rnida `SPOT`; foiz esa
       "nereallashgan" emas, YOPILGAN natija.
     - **QR qayerga**: guruh OCHIQ bo'lsa `/g/<id>` sahifasiga (u yerda
       barcha natijalar va qo'shilish tugmasi), aks holda botga. Ochiq
       bo'lmagan guruh sahifasiga QR qo'yish ma'nosiz — bosgan odam 404
       olardi. Manzil umuman topilmasa karta YASALMAYDI (bo'sh QR bo'lmasin).
     - **QR oq panel ustida**: teskari (oq modul, qora fon) QR ko'p
       skanerlarda o'qilmaydi.
     - **Rang**: katta foiz uchun grafiklardagi `#26a69a` emas, yorqinroq
       `#2BE08D`/`#FF5F5F` — karta telefon ekranida, qora fonda ko'riladi
       va bosiq rang bu o'lchamda xira chiqadi. Grafiklar o'z rangida qoldi.
     - **Yiqilmaydi**: logotip bayti buzuq bo'lsa harf-avatarga, baza
       o'qilmasa username'siz, karta umuman chiqmasa faqat grafikka,
       albom rad etilsa bitta rasmga, hech nima bo'lmasa oddiy matnga
       qaytadi — natija xabari HECH QACHON yuborilmay qolmaydi.
     - **`/karta <id>`** — eski yopilgan savdoni qayta ulashish uchun
       (`can_manage` talab qilinadi: karta kirish/chiqish narxini ko'rsatadi).
     - Tekshirildi: `card` 20 ta holat (o'lcham, foyda/zarar rangi, buzuq
       logotip, uzun username, R yo'q, turli narx kattaliklari, ±9999%,
       SHORT, aksiya) — jumladan **TAYYOR KARTADAGI QR OpenCV bilan
       haqiqatan skanerlab** tekshirildi; `build_pnl_card` 11 ta holat
       (QR ochiq guruhda sahifaga, yopiqda botga, yopilmagan signalda
       karta yo'q, baza yiqilganda ham karta chiqishi). `test_tracker.py`
       15/15, veb 30/30.

146. **Kartadagi QR — guruh sahifasi emas, ODAMNING SHAXSIY taklif
     havolasi.** Foydalanuvchi: "qr kodni harbir odamni referal havolasi
     ochiladigan qilaylik. Umumiy natijalar shart emas menimcha."
     - #145'da QR `/g/<id>` sahifasiga olib borardi. To'g'ri e'tiroz:
       kartaning butun ma'nosi TARQALISHDA — skanerlagan odam bot orqali
       kelsa, taklif ulashgan odamga yozilishi kerak. Sahifa esa shunchaki
       ma'lumot beradi va hech kimga hech narsa qaytarmaydi.
     - QR endi `https://t.me/<bot>?start=ref_<uid>` — `/taklif` beradigan
       havola bilan AYNAN bir xil. `cmd_start` `ref_<uid>` payload'ini
       o'qib `db.add_referral()` chaqiradi, ya'ni skanerlash haqiqiy
       taklif sifatida hisobga olinadi.
     - **Havola endi bitta joyda** — yangi `referral_link(uid, bot_username)`.
       `cmd_invite` ham shunga o'tkazildi: format ikki joyda yozilsa,
       birини o'zgartirganda taklif jimgina hisobga olinmay qolardi.
     - **Kimning havolasi**: avtomatik kartada — signal MUALLIFI
       (`author_id`), u yo'q bo'lsa (eski signallar) workspace EGASI.
       `/karta <id>` da — buyruqni bergan odam (`ref_uid`), chunki kartani
       aynan u ulashadi.
     - QR ustidagi yozuv endi `@<bot_username>` — skanerlaydigan odam
       qayerga borishini oldindan ko'rsin ("Barcha natijalar" o'rniga).
     - Karta endi `config.WEB_URL`ga umuman bog'liq emas — sahifa ochiq
       bo'lmasa ham ishlaydi.
     - Tekshirildi: `build_pnl_card` 16 ta holat (jumladan payload'ning
       `cmd_start` kutgan `ref_<raqam>` shaklida ekani, ochiq/yopiq
       guruhda farq yo'qligi, `ref_uid` ustunligi, muallif yo'q bo'lsa
       egasiga o'tishi) — QR har safar TAYYOR KARTADAN OpenCV bilan
       skanerlab tekshirildi. `card` 20/20, `test_tracker` 15/15, veb 30/30.

147. **QISQA taklif kodi (`users.ref_code`) va uning kartada ko'rinishi.**
     Foydalanuvchi: "referal kodi qr kod yuqorisida ko'rinsin."
     - **Nega shunchaki ko'rsatib qo'yib bo'lmadi**: #146'gacha "kod"
       degani Telegram user id edi (`ref_1101182189`). Uni kartada
       "referal kodi" deb chiqarish mumkin emas — 10 xonali raqam na
       o'qiladi, na yodda qoladi, na og'zaki aytiladi. Shuning uchun
       BingX'dagi kabi QISQA kod qo'shildi.
     - `users.ref_code` — 6 belgi, alifboda **0/O va 1/I/L YO'Q**
       (kod og'zaki aytiladi va qo'lda teriladi). Qisman unikal indeks
       (`WHERE ref_code IS NOT NULL`) — kodsiz odamlar yonma-yon tura
       oladi, ya'ni migratsiya HECH KIMGA kod tarqatmaydi.
     - **Kod TALAB QILINGANDA yaratiladi** (`db.ensure_ref_code`) — u
       faqat kartani ulashgan yoki `/taklif` bergan odamga kerak.
       `INSERT ... ON CONFLICT DO UPDATE SET ref_code = COALESCE(...)` —
       mavjud qatorning `username`/`first_name`i buzilmaydi va ikkinchi
       chaqiruv AYNI kodni qaytaradi.
     - **`cmd_start` ikkala shaklni ham qabul qiladi**: `ref_A7K3QM`
       (yangi) va `ref_<uid>` (eski). Allaqachon tarqatilgan havolalar
       ishlab turishi shart — aks holda o'tmishdagi takliflar jimgina
       yo'qolardi. Katta-kichik harf farq qilmaydi (`upper()`).
     - **Kod yaratilmasa uid'ga qaytiladi** (`referral_token`): chiroyli
       kod — qulaylik, havolaning ISHLASHI esa majburiy.
     - Kartada QR **ustida** ikki qator: kichik "Taklif kodi" yorlig'i va
       katta kod. QR faqat kamerasi ochiq odam uchun; kodni skrinshotdan
       ko'chirib olish yoki aytib berish mumkin. Ajratuvchi chiziq
       qisqartirildi — u kod ostidan o'tsa siqilgan ko'rinardi.
     - Tekshirildi: **HAQIQIY Postgres**da 16 ta holat (kod barqarorligi,
       chalkash belgilar yo'qligi, katta-kichik harf, mavjud qatorning
       buzilmasligi, UNIQUE, qisman indeks, MIGRATE idempotentligi);
       `build_pnl_card` 20 ta holat — jumladan **TO'LIQ AYLANMA**:
       kartadagi QR OpenCV bilan skanerlandi -> payload `cmd_start`ga
       berildi -> `add_referral(muallif, skanerlagan)` chaqirilgani
       tasdiqlandi, eski `ref_<uid>` shakli ham, yo'q kod ham sinaldi.
       `card` 22/22, `test_tracker` 15/15, veb 30/30.

148. **O'z taklif kodini tanlash — 20 ta taklifdan keyin ochiladigan
     MUKOFOT.** Foydalanuvchi: "odamlar o'zi uchun referal kod
     yaratadigan funksiya qo'shaylik. u faqat hamma uchun emas kamida 20
     ta odam taklif qilgan odamlarga bu imkoniyat ochilsin. Menga esa
     hozir ochib ber."
     - **Nega chegara kerak**: imkoniyat hammaga ochiq bo'lsa, qisqa va
       chiroyli kodlar (`BTC`, `WHALE`, `VIP`) birinchi kelgan bo'sh
       akkauntlar tomonidan darrov band qilinardi. Chegara uni MUKOFOTGA
       aylantiradi. `config.REF_CUSTOM_MIN` (standart 20) — Railway
       o'zgaruvchisi orqali kod tegmasdan sozlanadi.
     - **"Menga hozir ochib ber"**: `can_pick_ref_code()` super-adminlarni
       chegaradan o'tkazadi, ya'ni imkoniyat egasiga DARHOL ochiq —
       bazaga qo'lda tegilmadi (bu loyihaning qat'iy qoidasi).
     - **Chegara ochiq aytiladi**: `/taklif` ekranida "yana N ta odam
       taklif qilsangiz..." deb yozilади. Yashirin mukofot hech kimni
       harakatga undamaydi.
     - **FAQAT RAQAMDAN iborat kod TAQIQLANGAN** — eng muhim tekshiruv:
       `cmd_start` `ref_<raqam>`ni ESKI shakl (Telegram id) deb o'qiydi,
       ya'ni raqamli kod hech qachon egasiga bog'lanmasdi va taklif
       BOSHQA odamga yozilib ketishi mumkin edi.
     - Qolgan qoidalar: 3–12 belgi (qisqasi ma'noli so'zlarni band qilib
       yuborardi, uzuni kartaga sig'maydi), faqat lotin harf/raqam,
       `REF/START/ADMIN/BOT/...` taqiqlangan.
     - **Band qilish katta-kichik harfga sezgir EMAS** (`upper()`):
       `whales` va `WHALES` bitta kod, aks holda ikki xil odamga tegib
       ketardi. Tekshiruv bilan yozuv orasida boshqasi ulgurib qolsa —
       unikal indeks oxirgi himoya (`UniqueViolationError` -> `False`).
     - **Kod o'zgarganda eski havolalar ishlamay qoladi** — yo'riqnomada
       ochiq ogohlantiriladi va test bilan ham tasdiqlangan.
     - Tekshirildi: 39 ta holat — validatsiya (11 xil kiritma), chegara
       (0/19/20/50/super-admin), **HAQIQIY Postgres**da band qilish
       (boshqa odam ololmasligi, kichik harf bilan ham ololmasligi, egasi
       o'zgartira olishi, eski kod bo'shashi), to'liq oqim (tugma ->
       matn -> saqlanish, xato kiritmada qayta so'rash, band kodda qayta
       so'rash, `/bekor` tozalashi) va yangi kod bilan kelgan odam taklif
       bo'lib yozilishi. `test_tracker` 15/15, `card` 22/22,
       `build_pnl_card` 20/20, `ref_code` 16/16, veb 30/30.

149. **⭐ Kuzatuv QO'LDA qo'yilgan stopni eskisiga qaytarib yuborardi
     (`save_progress` poygasi).** Foydalanuvchi: "Stop breakeven ga
     kochirgan narx kelganida ishlamayabti. Keyin -15% katta stop loss
     qo'yib bo'lmayabti."
     - **Ikki shikoyat — BITTA sabab.** `run_once()` barcha ochiq
       signallarni BITTA snapshot bilan o'qib, keyin har birini
       navbatma-navbat, birjaga chiqib ishlaydi. Sikl oxiridagi signalning
       qatori o'nlab soniya eskirgan bo'ladi. `process()` esa oxirida
       `save_progress()` bilan `sl`ni SHARTSIZ yozardi — ya'ni odam shu
       oraliqda stopni ko'chirgan bo'lsa, ESKI qiymat qaytarib yozilib,
       odamning amali JIMGINA bekor bo'lardi. Shundan:
       • "breakeven'ga ko'chirdim, narx keldi — ishlamadi" (stop aslida
         eski joyida turgan, breakeven'da emas);
       • "-15% katta stop qo'yib bo'lmayapti" (qo'yiladi, keyin qaytariladi).
     - **Isbot**: haqiqiy Postgres'da qayta ishlab chiqarildi — snapshot
       o'qildi → `set_stop(100)` → `save_progress(sl=90)` → bazada **90**
       qoldi. Tuzatishdan keyin **100** qoladi.
     - **Tuzatish 1 — `sl` SHARTLI yoziladi** (optimistik qulf):
       `sl = CASE WHEN sl IS NOT DISTINCT FROM $sl_prev THEN $new ELSE sl END`.
       `sl_prev` — kuzatuv ishni boshlagan paytdagi XOM (Decimal/None)
       qiymat; ataylab float'ga o'tkazilmaydi, aks holda juda kichik
       kasrli narxlarda taqqoslash hech qachon mos kelmay, kuzatuvning
       O'Z breakeven ko'chirishi ham yozilmay qolardi. `IS NOT DISTINCT
       FROM` NULL holatini ham qamraydi (limit to'lgach TP/SL kiritilishi).
       **To'qnashuvda ODAM yutadi** — u aniq va ataylab bosgan, kuzatuv esa
       eskirgan ma'lumot bilan ishlayotgan bo'ladi.
     - **Tuzatish 2 — `run_once()` har bir signalni ishlashdan OLDIN
       QAYTA o'qiydi.** Bu oynani "butun sikl"dan "bitta `process()`
       chaqiruvi"gacha qisqartiradi va oraliqda qo'lda yopilgan signal
       ustida behuda ishlanmaydi. Snapshot endi faqat "qaysi id'larni
       ko'rish kerak" uchun.
     - **Diagnostika**: to'qnashuv sodir bo'lganda `save_progress`
       `RETURNING sl` bilan buni aniqlab, logga yozadi. Aks holda bu
       holat jimgina o'tib ketib, kelajakda yana "stop ishlamadi" degan
       shikoyat kelsa sababini topib bo'lmasdi.
     - **Saboq**: bitta ustunni IKKI manba (kuzatuv va odam) yozsa,
       yozuvchining eskirgan nusxasi ustidan yozishi vaqt masalasi.
       `tps`/`entry` xavfsiz edi — ularni `save_progress` umuman yozmaydi.
     - Tekshirildi: haqiqiy Postgres'da 9 ta holat — qo'lda qo'yilgan
       stop saqlanishi, breakeven saqlanishi, **kuzatuvning O'Z BE
       ko'chirishi baribir yozilishi**, juda kichik kasrli narxda ham
       ishlashi, `sl IS NULL` holatida yangi kiritilgan -15% stopning
       o'chirilmasligi. `test_tracker.py` 15/15 va qolgan barcha to'plamlar
       (127 ta holat) o'zgarishsiz.

150. **Stop qo'yishdagi MASOFA cheklovlari olib tashlandi.** Foydalanuvchi:
     "stop loss qo'yishdagi cheklovni ham olib tashlash kerak. Har bir
     odamni riski o'ziga bog'liq."
     - Ikki joyda chegara bor edi: (a) `parsing.validate()` — "Risk juda
       katta" (entry bilan stop orasi 25% dan ko'p bo'lsa signal
       YARATILMASDI); (b) `handle_manage_input()` — mavjud signalning
       stopini tahrirlashda entrydan ±50% tashqarisi rad etilardi.
       Ikkalasi ham verguldan/nolddan adashishga qarshi himoya sifatida
       qo'yilgan edi, lekin amalda haqiqiy savdo qarorini bloklardi.
     - **NIMA QOLDI (bu himoyalar yetarli)**:
       • LONG'da stop entrydan PAST, SHORT'da BALAND bo'lishi sharti —
         eng ko'p uchraydigan xatoni (yo'nalish adashtirilishini) tutadi
         va aynan shu chalkash yozuvning asosiy alomati;
       • stop JORIY NARXNING NARIGI TOMONIGA qo'yilsa — "signal DARHOL
         yopiladi" ogohlantirishi (bu YAGONA haqiqatan xavfli holat:
         uzoqdagi, lekin to'g'ri tomondagi stop hech kimga zarar qilmaydi,
         u shunchaki tegmaydi);
       • musbat son va format tekshiruvlari.
     - **ENTRY tahriridagi ±50% chegara ATAYLAB QOLDIRILDI** — u risk
       emas, PENDING signalning limit narxi haqida: u yerdagi xato signal
       umuman to'lmasligiga yoki mutlaqo boshqa narxda "aktivlashishiga"
       olib keladi. Foydalanuvchi so'rovi stopga tegishli edi.
     - Yordam matni (`bot.py`) va qo'llanmadagi (`guide.py`) "«Risk juda
       katta»" bo'limi olib tashlandi — mavjud bo'lmagan xatoni
       tushuntirib turish chalg'itardi.
     - Tekshirildi: 18 ta holat — -15%, -40%, -70%, -90% stoplar qabul
       qilinishi; narxning narigi tomonidagi stop HAMON ogohlantirilishi;
       yaroqsiz raqam va yo'nalish adashuvi hamon rad etilishi; yordam
       matni va qo'llanmada eski izohning qolmagani. `test_tracker.py`
       15/15 va qolgan barcha to'plamlar (136 holat) o'zgarishsiz.

151. **⭐ Qisman yopish (✂️ 25%) IZSIZ yo'qolardi — endi qatorga optimistik
     qulf (`signals.rev`).** Foydalanuvchi: "qismlarga bo'lib yopishda ham
     muammo bor. Misol uchun 25% cut qilish umuman ishlamagan. #169
     signalda shunday muammo bo'lgan."
     - **#149 bilan BIR OILADAN, lekin tuzatish TOR bo'lgan.** #149'da
       faqat `sl` ustuni himoyalangan edi. Aslida `partial_close()`
       `filled_pct`/`realized_pct` ni yozadi, kuzatuv esa oxirida ularni
       ham eski nusxadan qaytarib yozardi — natijada 25% kesish BUTUNLAY
       o'chib ketardi (foiz ham, ulush ham nolga qaytardi).
     - **Isbot**: haqiqiy Postgres'da qayta ishlab chiqarildi — snapshot
       o'qildi → `partial_close(0.25)` (bazada `filled=0.25`,
       `realized=2.0`) → kuzatuv eski nusxa bilan yozdi → bazada
       `filled=0.0, realized=0.0`. Tuzatishdan keyin 0.25/2.0 qoladi.
     - **Yechim — bitta umumiy mexanizm**: `signals.rev` (INT, har
       o'zgarishda +1). `save_progress()` endi
       `WHERE id=$1 AND ($14::int IS NULL OR rev = $14)` bilan yozadi va
       `bool` qaytaradi. Kuzatuv `process()` boshida `rev`ni o'qib, oxirida
       shuni uzatadi — qator o'zgargan bo'lsa yozuv BUTUNLAY o'tkazib
       yuboriladi. Ustun-ustun (`sl_prev`) CAS o'rniga shu — bitta joyda,
       barcha ustunlar uchun.
     - **`last_checked_ms` ham yangilanmaydi** rad etilganda — bu MUHIM:
       o'sha shamlar keyingi siklda YANGI holat bilan qaytadan ko'riladi
       va hech qanday TP/SL teginishi yo'qolmaydi.
     - **`rev`ni oshiradigan odam tomonidagi yozuvlar**: `set_stop`,
       `set_tps`, `set_tp_sl`, `set_entry`, `cancel_signal`.
       `set_alloc`/`set_group_msg`/`set_excluded`/`set_milestone`
       ATAYLAB oshirmaydi — ular kuzatuv hisobiga umuman ta'sir qilmaydi,
       oshirilsa keraksiz rad etishlar paydo bo'lardi.
     - **`close_now()` va `reopen_signal()` `rev_prev` BERMAYDI** —
       ular odamning aniq buyrug'i (to'liq yopish / tuzatish) va
       kuzatuvning oraliqdagi yozuvidan qat'i nazar bajarilishi kerak.
       Shu sabab qulf `NULL`da o'tkazib yuboriladi.
     - **`partial_close()` bir marta QAYTA urinadi**: rad etilsa yangi
       holat bilan qaytadan hisoblab yozadi (qolgan ulush endi to'g'ri).
       Ikkinchi marta ham bo'lmasa `None` — tugma "yopib bo'lmadi" deydi
       va odam qayta bosadi; jimgina noto'g'ri ish qilishdan shunisi xavfsiz.
     - **Saboq**: bitta qatorni ikki manba yozsa, himoya USTUN darajasida
       emas, QATOR darajasida bo'lishi kerak. #149'dagi tor tuzatish
       aynan shu sabab yetmadi.
     - Tekshirildi: haqiqiy Postgres'da 14 ta holat — 25% kesishning
       saqlanishi, kuzatuv YANGI holat bilan yozganda o'tishi, eski `rev`
       bilan rad etilishi va `last_checked_ms`ning ham yangilanmasligi,
       poyga holatida `partial_close`ning qayta urinib muvaffaqiyat
       qozonishi. `test_tracker.py` 15/15 (fixture'ga `rev` qo'shildi) va
       qolgan barcha to'plamlar (154 holat) o'zgarishsiz.

152. **Natija kartasi endi UCHALA yopilish yo'lida ham keladi
     (`send_close_result`).** Foydalanuvchi: "vaqtidan oldin yopilgan
     signalda natija kartasi kelmayabti. Yoki faqat tp orqali
     yopilganlarga sozlanganmidi?" — Ha, aynan shunday bo'lgan; kamchilik.
     - Signal UCH xil yo'l bilan yopiladi: (a) avtomatik TP/SL
       (`poll_job`), (b) "🔒 To'liq yopish" (`on_close_confirm`),
       (c) "✂️" oxirgi qismni yopganda (`on_manage_partial`). #145'da
       karta FAQAT (a) ga ulangan edi.
     - **Bu uchinchi marta shu joyda uzilish bo'ldi**: ilgari GRAFIK ham
       faqat (a) da bor edi va (b) ga alohida qo'shilgan (kod izohida
       yozilib qolgan), (c) da esa hamon faqat matn bor edi — shaxsiy
       jurnalda umuman hech narsa kelmasdi.
     - Shu sabab tuzatish nuqtaviy emas: yuborish mantig'i BITTA
       `send_close_result(ctx, ws, sig, txt, ref_uid)` funksiyasiga
       ko'chirildi va uchala yo'l ham SHUNI chaqiradi. Endi yangi yopilish
       yo'li qo'shilsa ham u avtomatik ravishda grafik + karta oladi.
     - Ichida eski xatti-harakat saqlangan: albom (grafik + karta) →
       bitta rasm → oddiy matn. Karta yoki grafik chiqmasa, hatto ISTISNO
       bersa ham natija xabari BARIBIR ketadi.
     - `ref_uid`: (b) va (c) da kartadagi QR — TUGMANI BOSGAN odamning
       taklif havolasi (kartani aynan u ulashadi); (a) da esa signal
       muallifiniki.
     - Qisman yopish TUGAMAGAN bo'lsa (signal ochiqligicha qoladi) karta
       ATAYLAB yuborilmaydi — savdo hali tugamagan.
     - Tekshirildi: 15 ta holat — guruhda va shaxsiy jurnalda albom
       ketishi, mavzuga va signal postiga javob bo'lishi, karta/grafik
       yo'q bo'lganda va istisno bo'lganda ham xabar ketishi, albom rad
       etilganda bitta rasmga tushishi, "To'liq yopish" va "✂️ oxirgi
       qism" yo'llarining natijani yuborishi, tugamagan qisman yopishda
       yubormasligi. `test_tracker.py` 15/15 va qolgan to'plamlar
       (168 holat) o'zgarishsiz.

153. **Rasmdan darajalarni AVTOMATIK o'qish (`vision.py`) olib tashlandi.**
     Foydalanuvchi: "rasm yuborsa o'qish funksiyasini olib tashla. Bu hozir
     ortiqcha harajat."
     - Har bir izohsiz rasm Claude'ga (eng kuchli modelga) yuborilardi —
       ya'ni har bir skrinshot pul turardi. Endi bunday chaqiruv umuman yo'q.
     - **Rasm oqimining O'ZI qolди**: grafik rasmi hamon signalga
       biriktiriladi va guruhga u bilan birga ketadi. Faqat DARAJALAR endi
       rasm ostidagi izohdan (caption) o'qiladi. Izohsiz (yoki o'qib
       bo'lmaydigan izohli) rasmda bot namuna bilan tushuntirish beradi.
     - Olib tashlandi: `vision.py`, `bot.py`dagi `import vision`,
       `_vision_symbols()`, rasm yuklab olish bloki, ko'rikdagi
       "🤖 Rasmdan o'qildi (ishonch %)" ogohlantirishi va
       `config.VISION_MODEL`.
     - **`ANTHROPIC_API_KEY` QOLDI** — u News Trade AI (`newsai.py`,
       yangilik tarjimasi/tahlili) uchun hamon kerak. Faqat rasm o'qish
       olib tashlandi, Claude'ga bog'liq hamma narsa emas.
     - Qo'llanma (`guide.py`) ham yangilandi: "izoh bo'lmasa sun'iy
       intellekt grafikdan o'zi topadi" degan va'da endi yo'q — mavjud
       bo'lmagan xatti-harakatni tushuntirib turish chalg'itardi.
     - Tekshirildi: 19 ta holat — izohli rasm eskisicha ko'rikka chiqishi va
       `file_id` biriktirilishi, **izohsiz rasmda faylning YUKLAB
       OLINMASLIGI** (ya'ni tarmoq/model xarajati yo'qligi), tushunarli
       yo'riqnoma berilishi, `vision` moduli/sozlamasining qolmagani,
       `ANTHROPIC_API_KEY`ning saqlanib qolgani. `test_tracker.py` 15/15 va
       qolgan barcha to'plamlar (183 holat) o'zgarishsiz.

154. **⭐ BUTUN BOT UCHALA TILDA (o'zbek / rus / ingliz).** Foydalanuvchi:
     "Yaxshi endi barcha funksiyalar 3 xil tilda bo'lsin. Barcha
     barchasini hozirdan boshla."
     - **Eng muhim qaror — IKKI XIL TIL, ataylab:**
       `users.lang` — odamning SHAXSIY menyu tili; `workspaces.lang` —
       GURUHGA ketadigan xabar tili. Guruh posti hammaga BITTA ketadi,
       uni har bir a'zoga o'z tilida yozib bo'lmaydi. Shuning uchun
       `user_lang(uid)` va `ws_lang(ws)`/`tw(key, ws)` alohida.
     - **Ikkalasi bir ekranda uchrashadigan joy — ko'rik (preview):**
       signal KARTASI guruh tilida (u aynan shu ko'rinishda guruhga
       ketadi — "tasdiqlasangiz shunday yuboriladi" va'dasi buzilmasin),
       tugma/savol/ogohlantirish esa odamning tilida. Ikkalasi
       `PENDING[token]` ga (`lang`/`glang`) yoziladi, keyingi qadamlar
       bazani qayta so'ramaydi.
     - Bosqichlar (har biri alohida commit va sinov): guruh xabarlari →
       sehrgar → ko'rik va boshqaruv → statistika → onboarding/yordam/
       taklif → guruh sozlamalari va qolgan xabarlar → ochiq veb sahifa →
       Telegraph qo'llanmasi → admin panel.
     - **`i18n.STRINGS` — 506 ta kalit, `i18n.missing()` BO'SH.** Har bir
       til to'plamining borligini SINOV tekshiradi, ya'ni yangi kalit
       qo'shilib, tarjimasi unutilsa sinov yiqiladi.
     - `i18n.t()` tarjima topilmasa **o'zbekchaga**, u ham bo'lmasa
       kalitning o'ziga qaytadi — ekran hech qachon bo'sh qolmaydi.
     - `MENU_BACK_KB` va `ADMIN_BACK_KB` konstantalari OLIB TASHLANDI:
       modul yuklanganda til hali ma'lum emas, shuning uchun tugma
       funksiya bo'lishi shart (`menu_back_kb(lang)`).
     - **Veb sahifada til boshqacha aniqlanadi** (`web.req_lang`):
       `?lang=` → GURUH tili (guruh sahifasi o'sha auditoriya uchun) →
       brauzerning `Accept-Language` (bosh sahifada) → o'zbekcha. Kesh
       kalitlariga til qo'shildi, aks holda birinchi tashrifchining tili
       keyingilarga berilib ketardi.
     - Qo'llanma (Telegraph) — har til uchun ALOHIDA sahifa
       (`TELEGRAPH_PATH_RU/EN`), matn `guide.G` jadvalida, TUZILMA esa
       bitta joyda. `GUIDE_URL_RU/EN` bo'sh bo'lsa tugma o'zbekchasiga
       qaytadi.
     - **QOLGANI (ataylab o'zbekcha):** News Trade AI / surge / makro
       taqvim / MACD kanaliga ketadigan postlar — kanal BITTA va
       o'zbekzabon auditoriya uchun; guruh posti kabi, uni bir vaqtda
       uch tilda yozib bo'lmaydi.
     - Tekshirildi: 383 ta yangi holat (9 ta til to'plami) + mavjud
       to'plamlar o'zgarishsiz.

155. **⭐ Ulashish kartasi albomda KELMASDI — sabab: oldindan o'ralgan
     `InputFile`.** Foydalanuvchi: "pnl karta haliyam grafik bilan
     birgalikda albom sifatida kelmayabti."
     - `send_close_result()` albomni shunday yasardi:
       `InputMediaPhoto(InputFile(buf, "signal.png"))`. **Buzuq.**
       `InputMediaPhoto` o'zi ichida `parse_file_input(..., attach=True)`
       chaqiradi va faylni `attach://…` havolasi bilan bog'laydi — lekin
       FAQAT o'zi xom bytes/IO obyektini o'rasa. Oldindan `InputFile()`
       bilan o'ralgan bo'lsa `parse_file_input` uni o'zgarishsiz
       qaytaradi va `attach_uri` **None** qolib ketadi → Telegram
       albomni rad etadi → `except` ishlaydi → **faqat bitta rasm**
       (grafik) ketadi, karta umuman ko'rinmaydi.
     - To'g'risi: `InputMediaPhoto(buf, filename="signal.png")`.
     - **Bu xato bir marta ALLAQACHON topilgan edi** — `_paced_media_edit()`
       ustidagi "MUHIM" izohida aynan shu yozilgan. Albom kodi keyinroq
       yozilgan va xatoni QAYTA kiritgan. Yangi kod yozganda shu izohga
       qaralsin.
     - **Nega sinov tutmadi:** `test_close_card` `send_media_group`
       CHAQIRILGANINI tekshirardi, media obyektlarining ICHIGA
       qaramasdi. Endi `test_album_attach.py` har bir rasmning
       `attach_uri` si haqiqatan `attach://…` ekanini tekshiradi
       (tuzatishdan oldingi kodda bu sinov YIQILADI — tekshirilgan).
       **Dars: "chaqiruv bo'ldimi" degan sinov yetarli emas —
       yuboriladigan narsaning O'ZI to'g'ri yasalganini tekshirish
       kerak.**
     - Yo'l-yo'lakay: kartadagi matn (`card.py`) ham tarjima qilindi va
       endi GURUH tilida (`ws_lang`) chiziladi — karta guruh postiga
       biriktiriladi, ya'ni tili ham guruhniki bo'lishi kerak.

156. **⭐ BITTA EKRANDA IKKI TIL ARALASHARDI.** Foydalanuvchi: "til
     aralash bo'lib ketyabti. Ba'zilar o'zbekcha ba'zilar inglizcha."
     Ikkita alohida sabab bor edi — ikkalasi ham #154 dagi "ikki xil
     til" qaroridan kelib chiqqan:
     - **(a) Ko'rikda karta guruh tilida chizilardi.** Niyat to'g'ri edi
       ("tasdiqlasangiz guruhga SHU ko'rinishda ketadi"), lekin odam tili
       guruhnikidan farq qilsa natija shu bo'lardi: "Kirish: 100" ustida
       "Which image should be used?". **Endi SHAXSIY CHATDA HAMMASI ODAM
       TILIDA**, kartaning o'zi ham; guruhga esa `on_go` kartani guruh
       tilida QAYTA chizadi (matn qurish — arzon, tarmoq/baza so'rovi
       yo'q). Tillar farq qilsa yakuniy ko'rikda buni OCHIQ aytamiz:
       "guruhga <til> tilida yuboriladi". `handle_tpsl_input` ham xuddi
       shunday: shaxsiy javob odam tilida, guruh posti guruh tilida —
       karta ikki marta chiziladi.
     - **(b) SHAXSIY jurnalning `workspaces.lang` i hech qachon
       o'rnatilmasdi.** Shaxsiy jurnalda "guruh" — egasining O'ZI, lekin
       menyu `users.lang` dan, jurnalga tushadigan kartalar esa
       `workspaces.lang` (NULL -> o'zbekcha) dan o'qilardi. Endi:
       `/til` tanlanganda `set_personal_workspace_lang()` ham chaqiriladi,
       yangi jurnal darhol egasining tilida ochiladi, va MIGRATE bloki
       mavjud jurnallarni bir martalik to'ldiradi (faqat `lang IS NULL`
       bo'lganlarni — idempotent). **GURUH workspace'lariga TEGILMAYDI**:
       u yerda til guruhning umumiy sozlamasi (`/til` guruh ichida).
     - `i18n.t(key, lang, **kwargs)` da o'rin nomi `lang` BO'LMASIN —
       funksiyaning o'z parametri bilan to'qnashadi ("multiple values for
       argument 'lang'"). Shu sabab `{tl}` ishlatilgan.
     - Sinov: `test_lang_mix.py` — ko'rikni 3×3 (odam tili × guruh tili)
       kombinatsiyada chizib, matnda BOSHQA tilning belgilari yo'qligini
       tekshiradi; shaxsiy jurnal tilining ergashishini va guruh tiliga
       tegilmasligini haqiqiy Postgres'da tekshiradi.

157. **Bosh menyu tugmalari doim o'zbekcha chiqardi** (skrinshot:
     sarlavha "Main menu:" inglizcha, tugmalar esa "Yangi signal /
     Depozit / Statistika…"). Sabab oddiy: `main_menu_kb(uid, ws,
     private, lang)` TO'RTTA joyda `lang`SIZ chaqirilgan edi
     (`show_menu`, `on_onboard`, `on_view_join`, `on_workspace_pick`) —
     standart qiymat esa o'zbekcha.
     - **Bu xato TAKRORLANADIGAN turdagi:** `lang` ixtiyoriy parametr
       bo'lgani uchun uni unutish jimgina, xatosiz o'tadi va faqat
       ekranda ko'rinadi. Shu sabab `test_lang_mix.py` ga **STATIK
       AUDIT** qo'shildi: `bot.py`/`web.py`/`card.py`/`stats.py`/
       `parsing.py` AST orqali o'qiladi, `lang` parametri bor har bir
       funksiya topiladi va ular til BERILMASDAN chaqirilgan joy bo'lsa
       sinov yiqiladi. Yangi kod yozganda unutilsa — sinov aytadi.
     - Tilsiz `i18n.t()` ATAYLAB bitta joyda qolgan: `cmd_start` dagi
       birinchi til savoli uchala tilda yozilgan ("Tilni tanlang /
       Выберите язык / Choose language").

158. **Veb sahifada UZ / RU / EN tugmalari.** Foydalanuvchi: "webga ham
     3 xil til qo'shish kerak, oyna yuqorisida en ru uz tugmalari tursa,
     odamlar o'zlariga kerak tilda ko'rishlari kerak."
     - Tugmalar sarlavhaning O'NG YUQORISIDA (`.langsw`), joriy til
       ajratilgan. `header` ICHIDA, oqim bilan — `position:absolute`
       EMAS, chunki Telegram WebView'da tepadagi bo'shliq o'zgaruvchan
       (`--tgtop`).
     - **Tanlov URL'da yashaydi** (seans ham, cookie ham yo'q — sahifa
       butunlay statik va keshlanadi). Shu sabab `keep()` yordamchisi:
       HAR BIR ichki havola (guruh kartasi, "← Barcha guruhlar", til
       tugmalarining o'zi) joriy `lang` va `solo`/`embed` ni saqlab
       qoladi. Aks holda birinchi bosishda til yo'qolardi.
     - **Standart til qoidasi O'ZGARDI:** avval guruh tili brauzer
       tilidan ustun edi. Tugmalar qo'shilgach bu mantiqsiz: mehmon
       sahifani begona tilda ochib, keyin qo'lda almashtirishi kerak
       bo'lardi. Endi `?lang=` -> **brauzer** (`Accept-Language`) ->
       guruh tili -> o'zbekcha. Sahifa OCHIQ, marketing uchun: o'quvchi
       haqidagi signal poster haqidagisidan muhimroq.
     - **`stats.json` ISTISNO** (`req_lang(..., reader_first=False)`):
       uni to'lov botining Mini App'i o'qiydi va u yerdagi yozuvlar
       guruh sahifasi bilan bir xil qolishi kerak — mavjud shartnomani
       jimgina o'zgartirmaymiz.

159. **News Trade kanaliga FAQAT o'zbekcha post ketadi.** Foydalanuvchi:
     "News trade kanalidagi xabarlar ruscha kelyabti. Buni togrilash
     kerak. News trade kanalida xabar faqat uzbek tilida kelishi kerak."
     Tekshirganda ruscha/inglizcha matn kanalga UCH xil yo'ldan
     chiqayotgani aniqlandi — uchalasi ham tuzatildi:

     **(a) MarketTwits tarjimasi yiqilib, ASL RUSCHA matn postlanardi.**
     Railway loglari sababni aniq ko'rsatdi: `httpx.ReadTimeout` —
     `translate.py` 10 soniya kutar, MyMemory esa sekin javob berar edi,
     va har bir timeout bitta ruscha post degani edi.
     - `translate.py`: kutish 10s -> **20s**; qayta urinish endi FAQAT
       429 uchun emas, **har qanday xato** uchun (3 marta, orasida
       2s/4s); MyMemory butunlay ishlamasa **Claude zaxira tarjimon**
       sifatida chaqiriladi (`ANTHROPIC_API_KEY` bo'lsa); natijada
       KIRILL harf qolgan bo'lsa u tarjima hisoblanmaydi va rad etiladi
       (MyMemory ba'zan matnni o'zgarishsiz qaytaradi).
     - `translate.to_uz()` endi `str | None` qaytaradi va **`None` =
       "tarjima BO'LMADI"** degani. `bot.py` shu holatda postni
       BUTUNLAY o'tkazib yuboradi (hodisa `posted=True` bilan yoziladi
       — qayta urinilmasin). Asl matnga QAYTISH olib tashlandi: ruscha
       post chiqqandan ko'ra post umuman chiqmagani yaxshi.

     **(b) `newsai.py` ECON_PROMPT Claude'ga RUSCHA hashtag yozishni
     BUYURARDI** (`#сша #инфляция #экономика #отчетность`). Shablon
     rus kanalidan ko'chirilgan edi. Endi hashtaglar o'zbekcha
     (`#aqsh #inflyatsiya #iqtisodiyot #hisobot`) va shablonga aniq
     qoida qo'shildi: "BUTUN xabar FAQAT o'zbek tilida bo'lsin".

     **(c) Inglizcha matnlar ham kanalga chiqardi:**
     - Iqtisodiy taqvim sarlavhalari Forex Factory'dan INGLIZCHA
       keladi. `econcalendar.title_uz()` qo'shildi — **lug'at**
       (tarjimon API emas: bu yopiq, kichik, o'zgarmas ro'yxat;
       "Non-Farm Payrolls" kabi atamalarni API so'zma-so'z, noto'g'ri
       o'girardi). Aniqlovchilar (Core/Prelim/Flash/Advance/Revised/
       Final) va davr belgilari (m/m, q/q, y/y) alohida ajratiladi,
       shuning uchun lug'at kichik bo'lsa ham qamrov keng. Lug'atda
       yo'q sarlavha ASL holida qoladi (hodisani butunlay yashirgandan
       afzal) va logga yoziladi — keyin lug'atga qo'shiladi.
     - Hajm portlashi postidagi CryptoPanic sarlavhalari ham inglizcha
       edi. Endi har biri `translate.to_uz(..., source="en")` bilan
       o'giriladi; tarjima bo'lmagani captionga UMUMAN qo'shilmaydi.

     **⚠️ `html.escape()` — `quote=False` bo'lishi SHART.** Taqvim
     sarlavhalari o'zbekchaga o'girilgach ularda apostrof paydo bo'ldi
     ("iste'mol"), standart `html.escape()` esa uni `&#x27;` qiladi va
     Telegram buni ORQAGA o'girmaydi — foydalanuvchiga xom `&#x27;`
     ko'rinardi. Bu AYNAN `&#10;` xatosining takrori (128-band).

     **Sinov:** `test_news_uz_only.py` (24/24) — tarjima yiqilsa post
     UMUMAN chiqmasligi, tarjima bo'lsa captionda kirill qolmasligi,
     `to_uz()` ning qayta urinishi / Claude zaxirasi / kirill-qolgan
     natijani rad etishi, taqvim sarlavhalari lug'ati, ECON_PROMPT'da
     kirill yo'qligi va CryptoPanic sarlavhalari tarjimasi tekshiriladi.

     **Eslatma (scratchpad sinovlari).** MarketTwits sinovlari qat'iy
     `msg_id` ishlatgani uchun BIR MARTA o'tar, ikkinchi yugurishda
     bazadagi `news_events` qatori dedup bo'lib yiqilardi. Endi har
     yugurishda tasodifiy `msg_id`/kanal nomi olinadi (`test_reset_stats`
     ham xuddi shu sababdan `bot_settings` bayrog'ini oldin tozalaydi).

160. **Kanal jim qolib qoldi — 159-banddagi qoida haddan tashqari
     qattiq edi.** Foydalanuvchi: "News trade ai kanaliga umuman xabar
     kelmayabti. Menimcha claude translate olib tashlash kerak."
     Loglar tasdiqladi: kanalning o'zi soz (`news_live_job` ishlab
     turibdi), lekin 33 daqiqada kelgan IKKALA MarketTwits xabarining
     ham tarjimasi yiqilgan va 159-banddagi "tarjima bo'lmasa post
     BUTUNLAY o'tkazib yuboriladi" qoidasi ularni tashlab yuborgan.

     - **Claude zaxira tarjimoni olib tashlandi** (foydalanuvchi
       so'radi). Anthropic krediti tugagan holatda u hech qachon natija
       bermasdi, faqat har bir yiqilishga bekorga kutish qo'shardi.
       O'rniga **Google `translate_a/single` (gtx)** — norasmiy, lekin
       BEPUL va kalitsiz. U faqat MyMemory yiqilganda chaqiriladi.
     - **"Post yo'q" o'rniga "matnsiz post":** tarjima bo'lmasa endi
       TO'LIQ O'ZBEKCHA qisqa xabar va asl postga havola yuboriladi
       (`https://t.me/<kanal>/<msg_id>`), grafik va tugmalar joyida
       qoladi. Ruscha matn baribir CHIQMAYDI, lekin kanal ham jim
       qolmaydi: o'quvchi qaysi aktivda yangilik borligini ko'radi va
       matnni xohlasa havoladan o'qiydi.

     **Saboq:** "noto'g'ri natijadan ko'ra hech narsa yaxshi" qoidasi
     faqat XATO KAM bo'lganda ishlaydi. Tashqi bepul xizmatga tayangan
     joyda u butun funksiyani o'chirib qo'yadi — har doim uchinchi yo'l
     (kamroq ma'lumotli, lekin TO'G'RI post) qoldirish kerak.
     Sinov: `test_news_uz_only.py` 29/29.

161. **Kanalni ham workspace sifatida ulash mumkin.** Foydalanuvchi:
     "Endi guruhga ham kanalga ham ulash mumkin qilaylik."

     **Nega kanal `/setup` bilan ulanmaydi.** Kanal postlari ANONIM
     keladi — `from_user` yo'q, faqat `sender_chat`. Ya'ni kanal ichida
     `/setup` yozilsa ham uni KIM yozganini bilib bo'lmaydi, egasini
     aniqlash imkoni yo'q. Guruhda esa har bir xabarda muallif bor,
     shuning uchun u yerda `/setup` ishlaydi va TEGILMADI.

     **Yechim — `my_chat_member`.** Bot kanalga admin qilib qo'shilganda
     Telegram bu yangilanishni yuboradi va unda QO'SHGAN ODAM
     ko'rsatilgan bo'ladi. O'sha odamga shaxsiy chatda "Ulash / Kerak
     emas" tugmalari yuboriladi (`on_my_chat_member` -> `chsetup:<id>`
     -> `on_channel_connect`). "Kim egasi" savoli shu bilan aniq hal
     bo'ladi. Tugma bosilganda HAMMA shart qaytadan tekshiriladi
     (kanal hali ham bormi, bot admin ekanmi, odam admin ekanmi,
     kanal boshqasi tomonidan ulanib qolmadimi) — tugmaning o'ziga
     ishonilmaydi, u eskirgan bo'lishi mumkin.

     **Bazada kanal ALOHIDA TUR EMAS:** `workspaces.type` baribir
     `'group'`, `group_chat_id` esa kanal ID'si. Post qilish, a'zolik
     tekshiruvi (`get_chat_member` kanalda ham ishlaydi), natijani
     signal postiga javob qilib yozish, logotip olish — hammasi bir
     xil. Yangi tur qo'shilsa `ws["type"] == "group"` shartini ~10
     joyda tarmoqlantirish kerak bo'lardi va hech qanday foyda
     bermasdi.

     **Yo'l-yo'lakay tuzatilgan ikki narsa:**
     - `gate` endi KANAL POSTLARINI butunlay to'xtatadi
       (`ApplicationHandlerStop`). Ilgari kanalda yozilgan istalgan
       buyruq CommandHandler'larga yetib borardi va ular
       `update.effective_user.id` da `AttributeError` bilan
       yiqilardi (kanal postida `effective_user` YO'Q). Kanalda bot
       hech narsani "eshitmaydi" — u yerga faqat POST QILADI.
     - Guruh/kanal xabarlari tili endi SHAXSIY chatdagi `/til` dan
       ham tanlanadi (`lang:ws:<wid>:<kod>`). Kanalda `/til` yozib
       bo'lmagani uchun busiz kanal egasi post tilini UMUMAN
       o'zgartira olmasdi.

     Sinov: `test_channel_setup.py` 26/26 — taklifning kelishi va
     kelmasligi kerak bo'lgan holatlar, qayta tekshiruv, kanal
     postining to'xtatilishi, shaxsiy chatdan til tanlash va
     handlerlarning haqiqatan ro'yxatdan o'tgani (naqsh xatosi
     jimgina o'tib ketmasligi uchun).

162. **Kanal — onboardingda KO'RINADIGAN uchinchi yo'l.** Foydalanuvchi:
     "Hozir shaxsiy jurnal va guruhlar uchun ochiq, endi huddi shu
     funksiyani kanallarga ham ulaydigan qilishimiz kerak."

     161-bandda kanal ULANADIGAN bo'ldi, lekin UI'da ko'rinmasdi:
     onboarding menyusida aynan ikkita tugma bor edi — "🧑 Shaxsiy
     jurnal" va "🏘 Menda yopiq guruh bor". Ya'ni funksiya bor, lekin
     unga kirish nuqtasi yo'q. Endi:

     - Onboardingda **uchinchi tugma** — "📢 Menda kanal bor", va xush
       kelibsiz matnida kanal ham tushuntirilgan (uchala tilda).
     - **Telegram'ning o'z havolasi** ishlatiladi:
       `?startchannel&admin=post_messages+edit_messages` — bosilganda
       Telegram kanal tanlash oynasini ochadi va kerakli huquqlarni
       darhol so'raydi, ya'ni odam "Administratorlar → Admin qo'shish"
       ichiga kirib o'tirmaydi. Guruh ekraniga ham xuddi shunday
       `?startgroup=true` tugmasi qo'shildi (guruhda huquqlar ro'yxati
       ATAYLAB berilmaydi — u yerdagi huquq nomlari boshqacha va
       ortiqcha so'rov havolani buzishi mumkin).
     - **Almashtirish ekraniga ham kirish nuqtasi qo'shildi**
       ("➕ O'z guruhim yoki kanalimni ulash"). Sababi: onboarding FAQAT
       hech qanday workspace'i YO'Q odamga ko'rsatiladi, ya'ni bir marta
       shaxsiy jurnal ochgan odam keyin kanal ulamoqchi bo'lsa boshqa
       kirish nuqtasi qolmasdi. Egasi bo'lgan guruh/kanali bor odamga
       ko'rsatilmaydi — "bitta admin, bitta workspace" qoidasi.

     **Saboq:** funksiyani ishlaydigan qilish yetarli emas — unga
     KIRISH NUQTASI bo'lmasa, u yo'q bilan barobar. Yangi imkoniyat
     qo'shganda "buni odam qayerdan topadi?" degan savolni ham
     javoblash kerak, va javob "hujjatda yozilgan" bo'lmasligi kerak.

     Sinov: `test_channel_setup.py` 34/34 (161-banddagi 26 tasi ustiga
     onboarding tugmalari, qo'shish havolalarining aniq shakli va
     almashtirish ekranidagi tanlov).

163. **"Qaysi joy uchun?" ekraniga kanal ulash tugmasi + egalik qoidasi
     o'zgardi.** Foydalanuvchi skrinshot bilan: "shu yerga qo'shimcha
     kanal ulash tugmasini qo'shaylik". Skrinshotda guruhi bor odamning
     almashtirish ekrani: Whales Uzb / Shaxsiy jurnal / Boshqa guruhga
     a'zo bo'lish — kanal ulash yo'li yo'q.

     **Tugmani ko'rsatishning o'zi yetmasdi.** 162-bandda kirish nuqtasi
     `if not owned_group` sharti bilan edi, ya'ni aynan skrinshotdagi
     odamga ko'rinmasdi. Lekin shartni olib tashlash ham yetarli emas:
     bosilganda "Sizda allaqachon boshqa guruh bor" chiqib, tugma
     BOSHI BERK KO'CHAGA olib borardi. Sabab bazada edi:

     ```sql
     UNIQUE (owner_id, type)   -- kanal ham type='group'
     ```

     Kanal ham `type='group'` bo'lgani uchun bu cheklov amalda
     "guruhi bor odam kanal ULAY OLMAYDI" degani edi. Ya'ni bu
     161-banddagi qarorning (kanalni alohida tur qilmaslik) kutilmagan
     yon ta'siri — o'sha qaror hamon to'g'ri, lekin egalik qoidasi
     `type` ga emas, `is_channel` ga ham bog'liq bo'lishi kerak ekan.

     **Endi:** `workspaces.is_channel` ustuni qo'shildi, eski cheklov
     `idx_ws_owner_kind (owner_id, type, is_channel)` bilan almashtirildi.
     Qoida: **bitta odam — bitta shaxsiy jurnal, bitta guruh VA bitta
     kanal.** `/setup` faqat GURUH borligini, kanal oqimi faqat KANAL
     borligini tekshiradi.

     - Almashtirish ekranida guruh 👑, kanal 📢 belgisi bilan chiqadi,
       va yetishmayotgan TURI uchun alohida ulash tugmasi ko'rsatiladi
       ("➕ O'z guruhimni ulash" / "📢 Kanalimni ulash").
     - `resolve_workspace` endi guruh VA kanalni birga hisoblaydi
       (`get_owned_group_workspaces`) — aks holda ikkitasi bo'lgan odam
       switcher o'rniga bittasiga avtomatik tushib qolardi.
     - **`is_channel` O'ZINI TUZATADI:** ustun `DEFAULT FALSE` bilan
       qo'shilgani uchun bu commitdan OLDIN ulangan kanallar "guruh"
       bo'lib qolgan bo'lishi mumkin. `refresh_logo()` baribir
       `get_chat` chaqiradi — javobdagi chat turi to'g'ri qiymatni
       bepul beradi, shuning uchun `logo_job` (sutkada bir marta) uni
       jimgina to'g'rilab qo'yadi. Qo'lda migratsiya kerak emas.

     **Saboq:** UI shartini o'zgartirishdan oldin "bosilsa nima
     bo'ladi?" ni oxirigacha kuzatish kerak. Ko'rinmaydigan tugma —
     yomon, lekin xato beradigan tugma undan ham yomon. Bu yerda haqiqiy
     to'siq UI'da emas, BAZA CHEKLOVIDA edi va uni faqat sinov ochib
     berdi (`UniqueViolationError`).

     Sinov: `test_channel_setup.py` 45/45.

164. **Ochiq sahifada ikki bo'lim: "Yopiq guruhlar" | "Ommaviy kanallar".**
     Foydalanuvchi: "webda public kanallar alohida oyna qo'shish kerak.
     U yerda kanallar bo'lsin va har bir kanalning public nickname
     qo'shilish tugmasi ortida bo'lsin." (skrinshotda Telegram'dagi
     tugmachali "pill" uslubi ko'rsatilgan).

     **Nega alohida bo'lim.** Guruh va kanalga QO'SHILISH usuli har xil:
     yopiq guruhga taklif havolasi (`invite_link`) bilan kiriladi,
     ommaviy kanalga esa ochiq `@nik` orqali obuna bo'linadi. Bitta
     ro'yxatda aralashsa o'quvchi qaysi biriga qanday qo'shilishini
     tushunmasdi.

     - **JAVASCRIPTSIZ bo'limlar:** yashirin `<input type=radio>` +
       CSS `:checked ~ .pane`. Sahifa butunlay statik va keshlanadi
       (`_cache`), shuning uchun holat saqlaydigan skript ishlatilmadi;
       radio esa brauzerning o'zida ishlaydi, sahifa qayta yuklanmaydi
       va URL ham o'zgarmaydi (til tugmalaridan farqli — u yerda tanlov
       havolalarga ko'chishi SHART edi, bu yerda esa yo'q).
     - **`workspaces.username`** ustuni qo'shildi — ommaviy `@nik`.
       `is_channel` bilan bir joyda, `refresh_logo()` ichida
       `get_chat` javobidan yoziladi (`set_workspace_meta`), ya'ni
       o'zini o'zi to'ldiradi va qo'lda migratsiya kerak emas.
     - **Nik TUGMA ORTIDA:** kartada `@nik` matn sifatida
       KO'RSATILMAYDI, faqat "Obuna bo'lish" havolasi ichida
       (`https://t.me/<nik>`) — foydalanuvchi aynan shuni so'radi.
       Niki yo'q kanalda tugma umuman chizilmaydi (karta qoladi).
     - **`<a>` ichida `<a>` bo'lmaydi:** karta o'zi havola, shuning
       uchun obuna tugmasi kartadan KEYIN, `.gwrap` o'ramida turadi.
     - O'rin raqami HAR BO'LIMDA 1 dan boshlanadi — guruhlar va
       kanallar turli auditoriya, bitta umumiy reyting ma'nosiz.
     - `w.index_top` sarlavhasi endi "guruhlar" demaydi ("Top daromad
       beruvchilar") — kanallar bo'limi ochilganda eski sarlavha
       yolg'on bo'lib qolardi.

     Sinov: `test_web_channels.py` 23/23 + haqiqiy Chromium'da ikkala
     bo'lim rasmga olinib, obuna havolasi (`https://t.me/whalesignals`)
     va bo'limlarning almashishi tekshirildi.

165. **Yiqilgan News posti BUTUNLAY yo'qolardi.** Loglar qo'shilgach
     (162-band) birinchi haqiqiy hodisa ko'rindi: 10:42 da MarketTwits
     bir vaqtda 7 ta xabar yubordi. Beshtasi filtrdan o'tmadi (2 tasi
     🇷🇺 bayroq, 3 tasi tanish tikersiz), bittasi postlandi, bittasi esa
     `telegram.error.TimedOut` bilan yiqildi — o'sha daqiqada
     `news_live_job` ham tahrirlab turgani uchun Telegram tezlik
     chegarasiga urildi (`RetryAfter=6`).

     **Asosiy xato yiqilishning O'ZIDA emas, oqibatida edi.** Hodisa
     qatori `posted=False` bilan ALLAQACHON yozilgan, `news_event_exists()`
     esa `posted` ga QARAMAYDI — ya'ni bu xabar "ko'rib chiqilgan"
     hisoblanib, boshqa hech qachon urinilmasdi. MarketTwits tinglovchisi
     eski xabarni qayta yubormaydi, demak post butunlay yo'qolgan edi.

     - `_send_news_post()` — 3 marta urinadi: `RetryAfter` bo'lsa
       Telegram aytgancha kutadi, `TimedOut`/`NetworkError` bo'lsa
       3/6 soniya. Doimiy xatoda (noto'g'ri HTML, huquq yo'q) qayta
       urinmaydi — foydasi yo'q.
     - Uchala urinish ham yiqilsa hodisa qatori **o'chiriladi**
       (`db.delete_news_event`), ya'ni yarim bajarilgan holat qolmaydi.

     **Saboq:** "allaqachon ko'rib chiqilgan" belgisini ISH BOSHLANISHIDA
     emas, TUGAGANIDA qo'yish kerak. Aks holda har bir vaqtinchalik xato
     doimiy ma'lumot yo'qotishga aylanadi.

     Bu bandning o'zi 162-banddagi saboqning tasdig'i: log qo'shilmaganda
     bu xato jimgina davom etaverardi — kanal "ba'zan post qilmaydi"
     bo'lib ko'rinardi, sababi esa topilmasdi.

     Sinov: `test_news_uz_only.py` 32/32 (RetryAfter -> TimedOut ->
     muvaffaqiyat ketma-ketligi, uchala urinish yiqilishi, va yiqilgandan
     keyin bazada qator qolmasligi).

166. **Qo'llanmalar auditi — eskirganlari tuzatildi, rasmlar KODDAN
     yasaladigan bo'ldi.** Foydalanuvchi: "qo'llanmalarni tekshirib chiq.
     Keraksizlarini olib tashlab yangi qo'llanmalarni hammasiga joriy
     qil."

     Loyihada UCHTA qo'llanma bor edi va ular bir-biridan uzilib
     ketgan: (1) Telegraph maqolasi (`guide.py`), (2) bot ichidagi
     `/yordam` matnlari (`help.*`), (3) `guide_images/` rasmlari.

     **Topilgan eskirgan joylar (hammasi kanal qo'shilgandan keyin
     yolg'onga aylangan):**
     - "Bir admin — bitta guruh" — uchala qo'llanmada ham. Endi qoida
       "bitta guruh VA bitta kanal" (163-band).
     - "Bot uni guruhga o'zi chiqaradi" — kanal aytilmagan.
     - "Bot guruhga yozmayapti" bo'limi — kanal aytilmagan.
     - `/yordam` da kanal ulash umuman yo'q edi.
     - Qo'llanmadagi buyruqlar ro'yxatida `/til` va `/sahifa` yo'q edi
       (uchala til va ochiq sahifa mahsulotning bir qismi bo'lsa ham).

     **Rasmlar — eng jiddiy muammo.** Ular avgustda QO'LDA yasalgan
     (`_manba.html`) va FAQAT O'ZBEKCHA edi: rus/ingliz foydalanuvchi
     `/yordam → 🖼 Rasmlar` bosganda o'zbekcha rasm ko'rardi. Bu
     158-banddagi "til aralashuvi" muammosining rasmdagi ko'rinishi
     edi va hech qanday sinov uni ushlamasdi. Ustiga rasmdagi matn
     ("Bir admin — bitta guruh") endi noto'g'ri edi.

     Yechim: `make_help_images.py` — rasmlar **koddan** yasaladi, matn
     skript ichida uchala tilda, uslub esa bot/veb bilan bir xil
     (qora-kumush). `guide_images/uz|ru|en/` — 4 tadan 12 ta rasm.
     `send_help_photo(..., lang=)` foydalanuvchi tiliga qarab tanlaydi,
     til uchun rasm bo'lmasa o'zbekchaga qaytadi. Eski 4 ta rasm va
     `_manba.html` o'chirildi.

     **Kichik tuzatish:** rasm yo'li endi MODUL joylashuviga nisbatan
     (`__file__`), joriy papkaga emas — bot boshqa ish papkasidan ishga
     tushirilsa rasm topilmay qolardi.

     **Saboq:** qo'llanma eskirsa kod YIQILMAYDI — shuning uchun u
     jimgina noto'g'ri bo'lib qolaveradi. Endi `test_guides.py` (43/43)
     buni ushlaydi: eskirgan egalik qoidasi qolmaganini, kanal uchala
     qo'llanmada ham borligini, rasmlar har tilda mavjudligini va
     qo'llanmada aytilgan HAR BIR buyruq haqiqatan ro'yxatdan
     o'tganini tekshiradi.

     ⚠️ **Telegraph maqolasi qo'lda qayta chop etilishi kerak:**
     Railway'da `python publish_guide.py` (yoki bitta til uchun
     `python publish_guide.py ru`). Sandbox'dan telegra.ph bloklangan.

167. **Equity grafigi va PDF hisoboti ham tarjima qilindi.**
     Foydalanuvchi: "equity va pdf hisobot haliyam o'zbekcha chiqyabti."

     **Nega ular tarjimadan chetda qolgan.** Butun bot, veb sahifa va
     qo'llanmalar uchala tilga o'tkazilgan bo'lsa ham, bu ikkovi
     MATPLOTLIB RASMIGA chiziladi — matn HTML yoki i18n orqali emas,
     `set_ylabel()`, `suptitle()`, `fig.text()` ichida qatorga qadalgan
     edi. `test_lang_mix` ning statik auditi esa faqat `lang` PARAMETRI
     BOR funksiyalarni tekshiradi — bu funksiyalarda `lang` umuman
     yo'q edi, ya'ni audit ularni ko'rmasdi ham.

     - `stats.equity_chart(..., lang=)` va `stats.pdf_report(..., lang=)`
       qo'shildi; barcha yozuvlar yangi `rep.*` kalitlariga o'tdi
       (o'q nomlari, izohlar, afsona, sarlavha, PDF ko'rsatkichlari va
       jadval sarlavhalari). `lang` qo'shilgani bilan audit endi bu
       funksiyalarni HAM qamrab oladi.
     - **Oy nomi `%b` bilan chiqarilardi** — u tizim lokalidan keladi va
       tildan qat'i nazar inglizcha bo'lardi. Endi `stats.months_short()`.
       Sana uchun ataylab QISQA shakl: ruschada "9 Август" g'aliz
       ("9 августа" bo'lishi kerak), "9 авг" esa uchala tilda ham
       tabiiy o'qiladi va qaratqich kelishigi muammosini chetlab o'tadi.
     - **Veb keshida til unutilgan edi:** `equity.png` kaliti `eq{id}`
       edi, ya'ni BIRINCHI tashrifchi tilidagi rasm hammaga keshlanardi.
       Endi kalit `eq{id}:{lang}`, sahifadagi `<img src>` esa `keep()`
       bilan tilni olib o'tadi.
     - **Yo'l-yo'lakay xato:** `pdf_report` ichida `months = await
       db.monthly_breakdown(...)` mahalliy o'zgaruvchisi modul
       darajasidagi `months()` funksiyasini to'sib qo'ygan edi
       (`month_rows` ga o'zgartirildi).

     **Saboq:** "hammasi tarjima qilindi" degani faqat MATN oqimiga
     tegishli edi. Rasm ichidagi matn — grafik, PDF, yordam rasmlari —
     alohida oqim va u har safar unutiladi (166-band ham shu haqda).
     Yangi rasm chizadigan kod yozilsa, birinchi savol: "bu yerdagi
     yozuv qaysi tilda?"

     Sinov: `test_report_lang.py` 55/55 — matplotlib chaqiruvlari
     ushlab qolinib, HAR BIR yozuv tanlangan tilda ekani va o'zbekcha
     qoldiq yo'qligi tekshiriladi.

168. **"Depozitga nisbatan" foizi noto'g'ri edi — o'sib ketgan balansga
     bo'linardi.**
     Foydalanuvchi: "Men depozitni 100.000 kiritganman va hozir u
     164.000 bo'ldi. Lekin nega depozitga nisbatan foiz 40.18? 64%
     bo'lishi kerakku."

     **Sabab.** `deposit` ustuni STATIK sozlama emas — u JORIY balans:
     har yopilgan savdodan keyin `db.apply_deposit_delta()` unga pul
     natijasini qo'shib boradi (bot.py:1609). Hisob esa uchala joyda
     (SQL `public_workspaces()`, `web._group_numbers()`,
     `stats.summary()`) bir xil edi:

         sum_weighted = 100 · Σ(pnl_pct · alloc / deposit)
                      = 100 · Σ(foyda) / depozit

     Ya'ni foyda YAKUNIY balansga bo'linardi: 65 915 / 164 036 = 40.18%.
     To'g'ri javob — boshlang'ich kapitalga bo'lish:
     65 915 / 98 121 = 67.2%.

     **Yechim — `stats.net_vs_start()`, sof algebra, qo'shimcha
     ma'lumotsiz.** `w = sum_weighted/100 = foyda/depozit` bo'lsa:

         boshlang'ich = depozit − foyda = depozit·(1 − w)
         natija       = foyda / boshlang'ich = w / (1 − w)

     Shu bitta funksiya `stats.summary()`, `stats._pdf_metrics()`,
     `web._group_numbers()` va `web.net_result()` da qo'llanildi.
     Funksiya monoton o'suvchi — demak ochiq sahifadagi REYTING
     TARTIBI o'zgarmaydi (SQL'ni qayta yozish shart emas, saralash
     hamon `sum_weighted` bo'yicha ketaveradi).

     **Equity grafigi ALLAQACHON to'g'ri edi** — u haqiqiy balans
     egri chizig'ini quradi va 67.2% ko'rsatardi. Ya'ni bitta sahifada
     grafik bir sonni, plitka boshqa sonni ko'rsatib turgan; xatoni
     aynan shu ziddiyat ochib berdi. Endi ikkovi bir xil.

     **"Kompaund" qatori olib tashlandi (faqat depozit rejimida).**
     Depozit rejimida har savdo o'sha paytdagi balansga qo'shiladi,
     ya'ni natija ALLAQACHON kompaund: Π(1 + d_i/b_{i−1}) qisqarib
     yakuniy/boshlang'ich ga teng bo'ladi — bu esa yuqoridagi qatorning
     o'zi. Ikkita bir xil sonni ikki nom bilan ko'rsatish chalkashtirardi.
     Depozitsiz (sof foizlar) rejimida `_compound()` hamon kerak va
     o'z joyida qoldi.

     **Cheklov (foydalanuvchiga aytilgan).** "boshlang'ich = depozit −
     foyda" faqat depozit savdolardan boshqa yo'l bilan o'zgarmagan
     bo'lsa to'g'ri. Agar savdolar yopilgach `/depozit` bilan summa
     QO'LDA o'zgartirilsa, bu son ham, grafik ham siljiydi — ikkalasi
     bir xil taxminga tayanadi. To'liq yechim uchun depozit tarixi
     jadvali kerak bo'lardi; hozircha bunga ehtiyoj yo'q.

     **Saboq:** bitta sonni ikki joyda ikki xil formula bilan hisoblash —
     xato uchun eng qulay yashirinish joyi. Grafik va plitka bir xil
     narsani ko'rsatishi kerak bo'lsa, ular BITTA funksiyadan o'tsin.

     Sinov: `test_net_pct.py` 13/13 — jumladan "grafik 67.18% ==
     plitka 67.18%", manfiy natija (−20% → −16.67%), nolga bo'linish
     himoyasi va monotonlik (reyting tartibi buzilmasligi).

169. **Kanal sahifasida "obuna bo'lish" tugmasi yo'q edi.**
     Foydalanuvchi ochiq sahifadagi kanal sahifasini ko'rsatib: "nega
     bu yerda kanalga qo'shilish tugmasi yo'q?"

     **Sabab.** `group_page()` tugmani FAQAT `invite_link` bo'lsa
     chizardi. Guruh egasi bu havolani `/havola` bilan qo'lda kiritadi
     — kanal esa `my_chat_member` orqali ulanadi va o'sha oqimda havola
     UMUMAN so'ralmaydi. Ya'ni kanalda `invite_link` doim bo'sh, demak
     tugma hech qachon chiqmasdi.

     Ommaviy kanalning manzili — `username` ustuni (uni `logo_job` har
     kuni `get_chat` javobidan olib qo'yadi). U allaqachon bor edi va
     BOSH RO'YXATDAGI kartochkada ishlatilardi ham — faqat kanalning
     o'z sahifasiga yetib bormagan. Ikkita sahifa bitta narsani ikki
     xil manbadan olayotgani xatoni yashirib turgan.

     - Endi ustunlik tartibi turga qarab: **kanalda** `username`
       birinchi (o'zi ommaviy manzil), bo'lmasa `invite_link`;
       **guruhda** `invite_link` birinchi (egasi ataylab kiritgan va
       yopiq guruhga kirishning yagona yo'li), bo'lmasa `username`.
       Guruhning eski xatti-harakati shu bilan bit-ma-bit saqlandi.
     - Yangi kalit `w.join_channel_btn` ("Kanalga obuna bo'lish →").
       Mavjud `w.join_channel` ("Obuna bo'lish") bosh ro'yxatdagi
       kartochka ostida turadi va u yerda qisqa bo'lishi kerak; sahifa
       sarlavhasi ostidagi asosiy tugma esa `w.join_btn` bilan bir
       shaklda ("→" bilan) bo'lgani tabiiy ko'rinadi.

     **Sinov yozishda tuzoq.** Birinchi variant butun HTML ichidan
     `"Guruhga qo'shilish" in h` deb qidirardi va BEXOSDAN o'tardi —
     o'sha so'zlar sahifaning boshqa joyida ham bor. Endi tugma
     regex bilan ajratib olinadi va aynan uning matni tekshiriladi.
     Yo'l-yo'lakay: `e()` = `html.escape(quote=True)`, ya'ni o'zbekcha
     apostrof `&#x27;` bo'lib chiqadi. Vebda bu MUAMMO EMAS (brauzer
     ochib ko'rsatadi) — 142-banddagi Telegram xatosi bilan
     adashtirmaslik kerak; sinov taqqoslashdan oldin `html.unescape`
     qiladi.

     **Saboq:** bir xil ma'lumot ikki sahifada ikki xil ustundan
     olinsa, biri yangilanganda ikkinchisi jim qoladi. "Qo'shilish
     havolasi" degan tushuncha bitta joyda hal bo'lishi kerak edi.

     Sinov: `test_join_btn.py` 14/14 (kanal @nick bilan, kanal faqat
     invite_link bilan, ikkalasi ham yo'q, guruh eski yo'l bilan,
     guruh @nick bilan, uchala til). `test_web_lang.py` fiksturasiga
     `is_channel`/`username` qo'shildi.

170. **Pozitsiya hajmi depozitdan oshib ketardi — hech qanday tekshiruv
     yo'q edi.**
     Foydalanuvchi: "500$ depozit kiritdim. Lekin pozitsiya ochishda
     1000$ lik ochsam ham hisoblanib ketyabti."

     **Sabab.** `set_signal_allocation()` kelgan summani shundoq
     yozardi — na qo'lda yozilgan matn yo'lida, na risk tugmasi
     yo'lida hech qanday chegara yo'q edi. 500 lik depozitga 1000 lik
     hajm yozilsa, u depozitning **200%** i sifatida hisoblanardi va
     shu yerdan barcha foizlar (plitka, grafik, PDF, ochiq sahifa)
     yolg'on chiqardi. 168-banddagi tuzatish natijani to'g'ri
     BO'LADIGAN qilgan edi — bu esa kiruvchi ma'lumotning o'zi
     noto'g'ri bo'lishiga yo'l qo'yardi.

     **"Bo'sh depozit" tushunchasi kiritildi.** Depozit — umumiy
     balans, uning bir qismi allaqachon ochiq savdolarda ishlayotgan
     bo'lishi mumkin:

         bo'sh = depozit − Σ(ochiq pozitsiyalar hajmi)

     `db.open_allocated(ws_id, exclude_sig_id)` — PENDING va ACTIVE
     signallarning `alloc_amount` yig'indisi. PENDING ham sanaladi:
     pozitsiya hali ochilmagan bo'lsa ham o'sha pul unga ATALGAN.
     `exclude_sig_id` — hajmi hozir belgilanayotgan signalning o'z
     eski qiymati o'zini bloklab qo'ymasligi uchun.

     - Chegaradan oshsa hajm SAQLANMAYDI; o'rniga raqamlar bilan xabar
       (kiritilgan / bo'sh / umumiy / band / yetishmayotgan) va ikkita
       tugma: **"➕ Umumiy depozitga {yetishmagan} qo'shish"** va
       **"✏️ Boshqa summani kiritish"**.
     - **To'ldirish faqat YETISHMAGAN qismni qo'shadi.** 500 lik
       depozitga 1000 lik pozitsiya uchun 500 qo'shiladi va depozit
       AYNAN 1000 bo'ladi. Kiritilgan summani butunlay qo'shish
       (500 + 1000 = 1500) ham ko'rib chiqilgan edi — foydalanuvchi
       birinchi bo'lib shuni aytgan, keyin ikkinchisini tanladi:
       aks holda 500 pul bo'sh turib qolardi va "depozitga nisbatan"
       foizi haqiqatdan pastroq chiqardi (168-band shu bo'luvchi
       haqda edi).
     - Yetishmagan qism tugma BOSILGANDA qayta hisoblanadi: yorliq
       ko'rsatilgandan keyin boshqa pozitsiya ochilib, bo'sh pul yanada
       kamaygan bo'lishi mumkin. `callback_data` da shu sabab
       kiritilgan summa yuriladi, yetishmagan qism emas.
     - `risk_amount()` ga `cap` qo'shildi: xavf% umumiy depozitdan
       hisoblanadi ("depozitimning 1% ini yo'qotaman" degani shu),
       lekin chiqqan hajm BO'SH depozitdan oshmaydi. Aks holda bot
       o'zi taklif qilgan tugma o'zining chegarasidan oshib ketardi.
     - Risk tugmasi bosilganda ham QAYTA tekshiriladi: tugma
       ko'rsatilgandan keyin boshqa pozitsiya ochilgan bo'lishi mumkin.
     - Qo'lda yozish yo'lida `AWAITING_ALLOC` ataylab o'chirilmaydi —
       odam tugma bosmasdan darhol boshqa summa yozsa ham ishlashi kerak.

     **Yo'l-yo'lakay: `alloc_prompt()` umuman tarjima qilinmagan edi.**
     Matnlar funksiya ichida qatorga qadalgan va faqat o'zbekcha edi;
     funksiyada `lang` parametri yo'qligi uchun `test_lang_mix` auditi
     ham uni ko'rmasdi — 167-banddagi equity/PDF bilan AYNAN bir xil
     tuzoq. Endi `al.head/deposit_line/dist_line/free_line/pick_risk/
     capped/or_type/btn_skip` kalitlari orqali va `lang` bilan.

     **Saboq:** hisobni to'g'rilash yetarli emas — hisobga KIRADIGAN
     son ham haqiqatga mos bo'lishi kerak. "Bu son qayerdan keladi va
     uni kim cheklaydi?" degan savol har bir kiruvchi maydon uchun
     berilishi kerak edi.

     Sinov: `test_alloc_limit.py` 39/39 haqiqiy Postgres'da —
     foydalanuvchining aynan holati (500 dep / 1000 hajm), chegara
     nuqtalari (499/500/501), ochiq pozitsiya bo'sh pulni
     kamaytirishi, o'zini chetlab o'tish, `risk_amount` cheklovi,
     callback_data 64 baytdan oshmasligi, to'ldirish oqimi
     (500 → 1000, 1500 EMAS; ochiq pozitsiya bor holda 500 → 800) va
     uchala til.

171. **Bo'sh depozit endi IKKALA ekranda ham ko'rinadi.**
     Foydalanuvchi: "Depozit tugmasini bosganida qancha bo'sh summa
     qolganini ham ko'rsatsin. Shuningdek signalga summa kiritayotganda
     ham bo'sh summani ko'rsatsin."

     170-band bo'sh depozit hisobini kiritdi, lekin uni faqat CHEGARA
     BUZILGANDA ko'rsatardi. Ya'ni odam summani yozishdan oldin
     qanchasi ishlatilishi mumkinligini bilmasdi — xatoni oldindan
     ko'rish o'rniga xatoga urilib bilib olardi.

     - `free_lines(free, busy, lang)` — bitta yordamchi, uchala ekran
       ham SHUNI ishlatadi (`dep.free_line` + shartli `dep.busy_line`).
       `dep.*` prefiksi ataylab: bu depozit tushunchasi, hajm ekraniga
       tegishli emas. Ikki joyda ikki xil atama chalkashtirardi,
       shuning uchun eski `al.free_line` o'chirildi.
     - Depozit ekranlariga (`dep.current` — menyu tugmasi,
       `dep.help` — `/depozit` argumentsiz) `{extra}` o'rni qo'shildi.
       U qiymatdan KEYIN, "yangilash uchun" ko'rsatmasidan OLDIN
       turadi — shunda ko'z avval sonlarni, keyin ko'rsatmani ko'radi.
     - Hajm so'raladigan ekranda "Bo'sh: X" endi HAR DOIM chiqadi
       (ilgari faqat band pul bo'lganda). "Ochiq pozitsiyalarda: Y"
       esa hamon shartli — nol bo'lsa hech narsa qo'shmaydi.

     Sinov: `test_alloc_limit.py` 47/47 — jumladan qatorlar tartibi
     ("Bo'sh:" `/depozit` dan oldin), depozit belgilanmagan bo'lsa
     bo'sh satr qaytishi va band pul nol bo'lganda ikkinchi qator
     chiqmasligi.

172. **Obuna tugmasi hamon chiqmadi — `username` logotip TTL siga
     bog'lanib qolgan ekan.**
     169-band mantiqni to'g'irladi (kanalda `username` ishlatilsin),
     lekin foydalanuvchi deploydan keyin ham o'sha sahifani ko'rsatdi:
     tugma yo'q. Demak muammo mantiqda emas, MA'LUMOTDA edi.

     **Sabab.** `username` va `is_channel` faqat `refresh_logo()`
     ichida (`set_workspace_meta`) yoziladi, u esa `logo_job` →
     `logo_targets()` qaytargan qatorlar uchungina chaqiriladi:

         WHERE logo_at IS NULL OR logo_at < now() - 24 soat

     Ya'ni **logotipi yangi bo'lgan workspace bu ikki ustunni umuman
     olmasdi**. Ustunlar qo'shilishidan oldin mavjud bo'lgan
     workspace'larning logotipi allaqachon yangilangan edi — demak
     ular @nicksiz qolib ketdi va sahifada tugma chiqmadi. Yangi
     ulanadigan kanal muammosiz: `on_channel_connect` `refresh_logo`
     ni o'zi chaqiradi.

     **Yechim — `meta_at` ustuni.** `username IS NULL` ikki xil
     ma'noni bildirardi: "hali so'ralmagan" va "so'ralgan, lekin kanal
     yopiq". Ikkovini ajratmasdan turib "qaytadan so'ra" shartini
     yozib bo'lmasdi (yopiq kanal har siklda qayta so'ralib, LIMIT 25
     ni band qilardi).

     - `set_workspace_meta()` endi `meta_at=now()` ni HAR DOIM yozadi
       — qiymat o'zgarmagan bo'lsa ham. Bu "olindi" belgisi.
     - `logo_targets()` ga `OR meta_at IS NULL` qo'shildi va tartib
       `meta_at NULLS FIRST` bo'ldi: meta olinmaganlar birinchi
       navbatda. Shart BIR MARTALIK — meta olingach qator qaytib
       tanlanmaydi.
     - `logo_job` ishga tushgandan 90 s keyin va har 24 soatda 25
       qatordan ishlaydi, ya'ni eski workspace'lar bir-ikki siklda
       o'z @nikini oladi.

     **Saboq:** ikkita ma'lumot bitta yangilash sikliga qo'shilsa,
     ular BIR XIL yangilanish shartiga bo'ysunadi. Logotip sutkada bir
     marta yangilansa yetarli, `username` esa DARHOL kerak edi —
     "bepul qo'shib qo'yamiz" degan qaror ana shu farqni yashirgan.
     Kelasi safar: yangi maydonni mavjud jobga qo'shishdan oldin
     "uning yangilanish shartlari bir xilmi?" deb so'rash kerak.

     **Deploydan keyin loglarda topilgan ikkinchi xato — o'zim
     kiritganim.** `logo_job` muvaffaqiyatli o'tdi, lekin bitta
     workspace `get_chat` da yiqildi: `#232 — Chat not found` (bot
     o'sha chatdan chiqarilgan yoki chat o'chirilgan). `refresh_logo`
     esa bu holatda `set_workspace_meta` GACHA yetmasdan qaytadi, ya'ni
     `meta_at` abadiy NULL qoladi. Yangi `meta_at NULLS FIRST`
     tartibi bilan bu qator HAR SIKLDA ro'yxat boshida turib, 25
     talik navbatni band qilardi — bir nechta o'lik chat to'planса,
     haqiqiy workspace'lar navbatga umuman yetmasdi.

     `db.mark_meta_attempt()` qo'shildi: `get_chat` yiqilganda faqat
     `meta_at=now()` yoziladi. `is_channel`/`username` GA TEGILMAYDI —
     ma'lumot olinmadi, eski qiymatni yolg'onga almashtirish mumkin
     emas. Keyingi urinish odatdagi 24 soatlik logotip sikli bilan
     keladi.

     **Saboq (ikkinchisi):** saralash tartibini o'zgartirish "zararsiz"
     ko'rinadi, lekin `NULLS FIRST` + "NULL hech qachon to'lmaydigan
     yo'l" = navbatni abadiy bloklash. Yangi saralash kaliti
     qo'shilganda: "bu ustun HAR DOIM to'ladimi, xato yo'lida ham?"

     Sinov: `test_meta_refresh.py` 17/17 haqiqiy Postgres'da — aynan
     muammoli holat (logotip yangi + meta yo'q), meta olingach qayta
     tanlanmaslik, yopiq kanalda cheksiz sikl bo'lmasligi, logotip
     eskirganda odatdagidek tanlanish, navbat tartibi va bot
     kirolmaydigan chat navbatni band qilmasligi.

173. **Bitta savdo ikkita joyda: signalni ikkinchi workspace'ga
     nusxalash.**
     Foydalanuvchi: "163 signalni kanalimni natijasiga ham qo'shib
     qo'ya olasanmi? Hali yopilmagan, lekin uni ommaviy kanalda ham
     bergandim."

     **Nega qo'lda qilib bo'lmadi.** Claude ishlab chiqarish bazasiga
     tegmaydi (seans boshidagi doimiy qoida) — demak "163 ni qo'shib
     qo'y" iltimosini bajarishning YAGONA yo'li shu ishni
     foydalanuvchining o'zi bir tugma bilan qiladigan qilish edi.

     **Model.** `signals.workspace_id` BITTA — savdo faqat bitta joyda
     sanaladi. Ikkinchi joyda ham sanalishi uchun NUSXA qatori
     yaratiladi (`copied_from` ustuni kimdan kelganini yozadi).

     - Nusxa MUSTAQIL: o'z workspace'i, o'z depoziti, o'z hajmi, o'z
       guruh xabari. `tracker` ikkovini alohida kuzatadi, lekin juftlik
       (tanga, entry, stop, maqsadlar) bir xil bo'lgani uchun ikkovi
       AYNI paytda va AYNI natija bilan yopiladi — maxsus sinxronlash
       kerak emas.
     - `last_checked_ms` ham ko'chiriladi. Usiz `tracker` nusxani
       ochilish vaqtidan qayta tekshirar va allaqachon o'tib ketgan
       shamni "yangi hodisa" deb hisoblab yuborishi mumkin edi.
     - `group_msg_id` va `alloc_amount` ATAYLAB ko'chirilmaydi: nusxa
       o'z chatiga o'z xabarini yozadi, hajm esa boshqa depozitdan
       (170-band) alohida so'raladi.
     - `uq_signal_copy` unikal indeksi bir signalni bitta workspace'ga
       ikki marta qo'shishni bloklaydi — tugma ikki marta bosilsa
       natija ikki marta sanalardi.
     - Tugma boshqaruv ekranida, FAQAT qo'shish mumkin bo'lganda:
       signal ochiq, egada ikkinchi workspace bor va hali
       nusxalanmagan.

     **`manage_view` endi bazaga murojaat qiladi** — `copy_target()`
     uchta so'rov qiladi. Ular `try/except` ichida: biri yiqilsa tugma
     ko'rinmaydi, lekin ekranning ASOSIY vazifasi (stop ko'chirish,
     yopish) ishlashda davom etadi. Bu qo'shimcha ma'lumot uchun butun
     ekranni yo'qotish mumkin emas.

     **Sinov bazasi to'lib ketishi (yana).** `test_meta_refresh`
     yurishdan yurishga har xil natija berdi: `logo_targets` LIMIT 25
     bilan ishlaydi, sinov bazasi esa oldingi yurishlardan to'lgan va
     o'sha qatorlar navbatni egallab qo'yardi. Yechim — sinov boshida
     mavjud hammasini "bajarilgan" deb belgilash, shunda navbatga
     faqat o'sha sinov yaratgan qatorlar tushadi. (Bu naqsh CLAUDE.md
     da uchinchi marta uchrayapti — LIMIT bor so'rovni sinaganda
     birinchi savol shu bo'lishi kerak.)

     Sinov: `test_signal_copy.py` 35/35 haqiqiy Postgres'da — jonli
     holatning har bir maydoni ko'chishi, ko'chmasligi kerak
     bo'lganlar, ikki marta nusxalab bo'lmasligi, yopilgan signal
     nusxalanmasligi, tugma qachon chiqishi va uchala til.

174. **Ommaviy kanalda ochiq pozitsiyaning tikeri endi yashirilmaydi.**
     Foydalanuvchi: "public kanallar uchun pozitsiyalar ma'lumoti ochiq
     bo'laversin."

     Ochiq sahifada ochiq pozitsiya "Pozitsiya 1 · 05.09 dan beri ·
     +3.31%" ko'rinishida chiqardi — tiker ataylab yashirilgan, ostida
     izoh: "Juftlik nomi ko'rsatilmaydi — ochiq savdo guruh
     a'zolarining haqqi."

     **Bu qoida YOPIQ GURUH uchun to'g'ri, kanal uchun esa ma'nosiz.**
     Kanaldagi signal ALLAQACHON o'sha kanalda hamma uchun e'lon
     qilingan — yashiradigan narsa yo'q. Ustiga o'sha sahifadagi
     YOPILGAN savdolar ro'yxati tikerni baribir ko'rsatib turardi:
     bitta sahifada bir xil ma'lumot ikki xil qoida bilan chiqardi.

     - `open_public = bool(ws["is_channel"])`. Kanalda kartochka
       YOPILGAN savdolarnikiga AYNAN o'xshaydi: tiker + yo'nalish
       nishoni, ostida kirish narxi va sana. CSS o'zgarmadi —
       `.oname`/`.osub` allaqachon `.tsym`/`.tsub` bilan bir xil edi.
     - Izoh (`w.open_note`) faqat yashirilgan holatda chiqadi: kanalda
       tushuntiradigan narsa yo'q.
     - Yopiq guruhda hamma narsa avvalgidek — sinov buni alohida
       tekshiradi (tiker ham, kirish narxi ham chiqmasligi).
     - PENDING ikkala turda ham chiqmaydi (hali ochilmagan).

     **Saboq:** "maxfiylik" qoidasi kontekstga bog'liq. Bir xil kod
     ikki xil auditoriyaga xizmat qilsa (yopiq guruh a'zosi va ochiq
     kanal obunachisi), qoida ham ikkiga bo'linishi kerak. Buni
     ko'rsatib bergan narsa — bir sahifada yonma-yon turgan ikkita
     ziddiyatli ro'yxat.

     Sinov: `test_open_public.py` 23/23 — kanalda tiker/yo'nalish/
     kirish narxi bor va izoh yo'q, guruhda esa aksincha; SHORT
     nishoni; pozitsiya yo'q holat; PENDING; uchala til.
     Yo'l-yo'lakay sinovda: `w.open_note` sahifada `html.escape` dan
     o'tgan holda turadi (o'zbekcha apostrof -> `&#x27;`), shuning
     uchun taqqoslash ham escape qilingan matn bilan qilinadi.

175. **«Oxirgi savdolar» endi oy kesimida.**
     Foydalanuvchi: "Birinchi kirganida joriy oy yopilgan savdolari.
     Yonida o'tgan oyni tugmasi tursin, bemalol tarixni ko'ra olsin
     hamma. Guruhlarga ham kanallarga ham."

     Ilgari ro'yxat 25 ta savdo bilan cheklangan edi va tarixni ko'rish
     imkoni yo'q edi. Endi tepasida oy tugmalari: joriy oy ochiq
     turadi, yonida savdosi bo'lgan o'tgan oylar.

     - **Tab yana CSS bilan** (yashirin radio + `:checked ~ .pane`) —
       sahifa to'liq statik va keshlanadi, JS ham, qo'shimcha so'rov
       ham yo'q. Farqi: oylar soni O'ZGARUVCHAN, sof CSS esa
       "belgilangan radio -> mos panel" ni umumiy holda ifodalay
       olmaydi, shuning uchun qoidalar HAR TAB uchun serverda
       yasaladi va sahifaga `<style>` bo'lib qo'shiladi.
     - **Oyga bo'lish SQL'da emas, Python'da.** Kartochkadagi sana
       `closed_at.astimezone(stats.TZ)` bilan chiqadi, `TZ` esa
       sozlamadan keladi. SQL `date_trunc` boshqa mintaqada hisoblab,
       oyning birinchi kunidagi savdoni kartochkada bir oyga, tabda
       boshqa oyga tushirib yuborishi mumkin edi.
     - Oy ICHIDA tartib avvalgidek NATIJA bo'yicha (eng katta foyda
       tepada) — bu `recent_closed` dagi ataylab qilingan tanlov edi
       va saqlandi.
     - Savdosi YO'Q oyga tugma yasalmaydi (bo'sh tugma shovqin), lekin
       joriy oy istisno: unda hali savdo yopilmagan bo'lsa ham tugma
       turadi va "Bu oyda yopilgan savdo yo'q" deb yozadi — odam
       "hozir nima bo'lyapti" deb kirganda tushunarli javob olsin.
       Workspace'da UMUMAN yopilgan savdo bo'lmasa esa butun bo'lim
       chiqmaydi (sahifada allaqachon "hali yopilgan signal yo'q" bor).
     - `MONTH_TABS=12` va `PER_MONTH=50` — hamma oy sahifaning ICHIDA
       kelgani uchun hajmni shu ikkovi ushlab turadi. 12 — yuqoridagi
       oylik jadval bilan bir xil chuqurlik.
     - Tab qatori telefonda O'ZI gorizontal suriladi (`.mtabs>.tabbar`),
       sahifa tanasi emas.
     - `db.recent_closed()` o'chirildi — endi hech qayerda
       ishlatilmaydi (`closed_for_months()` uning o'rnini oldi).

     **Fikstura siljishi (yana).** Uchta sinov `db.recent_closed` ni
     almashtirardi; funksiya nomi o'zgargach ular haqiqiy bazaga
     urilib "db.init() chaqirilmagan" deb yiqildi. Nom o'zgarganda
     `grep` ni SINOVLARDA ham yurgizish kerak — ular repo ichida emas,
     scratchpad'da yotgani uchun oddiy qidiruvga tushmaydi.

     Sinov: `test_month_tabs.py` 30/30 — tugmalar tartibi (yangidan
     eskisiga), joriy oyning belgilanishi, har savdo o'z oyida,
     serverda yasalgan CSS qoidalari, oy ichidagi tartib, bo'sh joriy
     oy, savdosiz oy tashlab ketilishi, ikkala cheklov, eski yildagi
     oy yorlig'ida yil ko'rinishi, kanal va guruh uchun bir xil
     ishlashi va uchala til.

176. **Ikkala bepul tarjimon bir vaqtda 429 berib qoldi — News Trade
     kanali soatlab matnsiz postladi.**
     Foydalanuvchi skrinshot bilan: kanalda "Yangi bozor xabari
     chiqdi" + havola (COIN va TSM postlari) — matn yo'q, havola esa
     manba kanalga (MarketTwits) olib boryapti.

     **Diagnostika — production loglaridan (2026-09-10).**
     `04:19:13` dan boshlab **MyMemory** HAR BIR so'rovga 429 ("Client
     error 429") qaytara boshladi va shu holat kamida soat `07:44`
     gacha (loglar shu yergacha tekshirilgan) davom etdi — bu kunlik
     so'z limitining tugashi. Shu vaqt ichida zaxira — **Google**
     — butun yukni yolg'iz ko'tarib turdi, lekin `07:25:13` dan u ham
     429 bera boshladi. Ikkalasi ham ishlamagan payt — foydalanuvchi
     ko'rgan COIN (`07:41`) va TSM (`07:44`) postlari — ishga tushdi.

     **Bu KOD XATOSI EMAS edi.** 167-banddagi qasddan qilingan qoida
     ("tarjima bo'lmasa kanal jim qolmasin, matnsiz+havola post
     berilsin") aynan mo'ljallanganidek ishladi — faqat ikkala manba
     bir vaqtda tugashi kutilmagan holat edi.

     **Havola haqidagi savol ham xato emas.** `source_url` — bot
     kuzatib turgan ASL manba kanal (`config.TELEGRAM_NEWS_CHANNELS`,
     hozircha `markettwits`). "Asl xabarni o'qish" tugmasi aynan shuni
     va'da qiladi: tarjima bo'lmasa o'quvchi o'sha yerdan ruscha asl
     matnni o'qiy oladi. Bu ataylab shunday.

     **Yechim — Azure Translator, ASOSIY tarjimon sifatida.**
     Foydalanuvchi avval DeepL so'radi — tekshirilganda **DeepL
     o'zbek tilini UMUMAN qo'llab-quvvatlamasligi** aniqlandi (rasmiy
     til ro'yxatida yo'q). Azure esa o'zbek tilini rasman
     qo'llab-quvvatlaydi (kod: `uz`) va bepul rejasi (F0) oyiga
     **2 million belgi — DOIMIY** (12 oylik sinov emas), hozirgi
     yukdan necha o'n barobar katta.

     - `config.AZURE_TRANSLATOR_KEY`/`AZURE_TRANSLATOR_REGION` —
       ixtiyoriy (bo'sh string andozasi, boshqa API kalitlar kabi).
       Kalit bo'lmasa Azure bosqichi BUTUNLAY o'tkazib yuboriladi —
       eski MyMemory→Google zanjiri bit-ma-bit o'zgarishsiz qoladi.
     - Kalit BO'LSA — `to_uz()` zanjirining BOSHIGA qo'shiladi:
       Azure → MyMemory → Google. Azure yiqilsa (tarmoq xatosi,
       o'zining limiti) eski zanjirga tushadi — hech qanday yangi
       yagona nosozlik nuqtasi qo'shilmadi.
     - Azure so'rov/javob shakli boshqa ikkovidan farqli — JSON
       MASSIV va `Ocp-Apim-Subscription-Key` sarlavhasi; mintaqa
       sarlavhasi faqat `AZURE_TRANSLATOR_REGION` berilganda
       qo'shiladi ("Global" resurs uchun shart emas).
     - Kirill-qoldi tekshiruvi (mavjud qoida) Azure natijasiga ham
       qo'llanadi — u ham "tarjima bo'ldi, lekin hali ruscha" holatini
       tutadi.

     **Amalga oshirish uchun foydalanuvchiga qoladi:** Azure hisobi
     ochish (kredit karta so'ralishi mumkin, lekin limitdan o'tsa
     AVTOMATIK YECHIB OLINMAYDI — shunchaki 429/403 qaytaradi),
     Translator resursi yaratish, kalitni Railway'ga
     `AZURE_TRANSLATOR_KEY` sifatida qo'yish. Shu bosqichgacha bot
     eski (MyMemory/Google) zanjir bilan ishlayveradi.

     **Saboq:** "bepul, kalitsiz" ikkita zaxira ham bitta umumiy
     zaiflikka ega bo'lishi mumkin — IKKALASI HAM shu xizmat
     turi (norasmiy/kvota-cheklangan) bo'lgani uchun bir vaqtda
     tugab qolishi tabiiy edi. Yangi provayder tanlaganda til
     qo'llab-quvvatlanishini AVVAL tekshirish kerak — DeepL taklif
     qilingan, lekin tekshiruv uni chetlab o'tdi.

     Sinov: `test_azure_translate.py` 16/16 — kalitsiz holatda Azure
     chaqirilmasligi, kalit bilan Azure birinchi so'ralishi, Azure
     yiqilganda eski zanjirga tushish, so'rov shaklining to'g'riligi
     (sarlavhalar, JSON massiv, `from`/`to` parametrlari), mintaqa
     ixtiyoriyligi, kirill-qoldi qoidasining Azure'ga ham qo'llanishi.

177. **Boshqaruv ekraniga pul ko'rinishi qo'shildi — necha pulga
     kirilgani va hozirgi foyda/zarar summasi.**
     Foydalanuvchi: "ochiq signallarni kuzatishda nechpulga kirilgani
     va hozir qancha summa ziyonda yoki foydada ekanligi yetishmayabti.
     Buni ochiq signallar bo'limidagi har bir aktivni boshqaruv
     bo'limiga qo'sh."

     `manage_view()` (⚙️ ekrani — stop ko'chirish, qisman yopish,
     yopish) foiz ko'rsatardi, pul emas — holbuki hajm (170-band)
     allaqachon `alloc_amount` da saqlanadi.

     - **"Kiritilgan: X"** — `alloc_amount` bo'lsa, narxga BOG'LIQ
       EMAS, shuning uchun narx olinmagan holatda ham chiqadi
       (`man.no_price` bilan bir qatorda).
     - **Joriy narx qatoriga pul qo'shildi**: `(+50.00)` kabi, `live%
       * alloc_amount` formulasi bilan — bu signal RASMAN yopilganda
       ishlatiladigan AYNI formula (`pnl/100*alloc_amount`,
       bot.py:1609), faqat hali OCHIQ holat uchun. `live%` esa
       mavjud hisobning o'zi — yopilgan ulush (`realized_pct`) + ochiq
       ulushning joriy foizi, ya'ni QISMAN yopilgan pozitsiyada ham
       to'g'ri (5-sinov: 50% +8% da yopilgan, qolgani +12% —
       to'liq +10% / +100.00 chiqadi, alohida qo'shish shart emas).
     - `alloc_amount` YO'Q bo'lsa — hech narsa o'zgarmaydi, eski
       foizsiz qator (`man.live`) turaveradi. Yangi `man.live_money`
       kaliti FAQAT hajm borida ishlatiladi.

     **Fikstura siljishi (yana).** `test_manage_buttons.py` dagi soxta
     signal lug'atida `alloc_amount` kaliti umuman yo'q edi —
     `manage_view()` endi shu maydonga murojaat qilgach `KeyError`
     bilan yiqildi. Bu funksiyaga yangi maydon qo'shilganda
     scratchpad'dagi barcha soxta-signal fiksturalarini tekshirish
     kerakligini yana bir bor ko'rsatdi (170/173-bandlarda ham
     uchragan naqsh).

     Sinov: `test_manage_money.py` 22/22 — hajmsiz eski xatti-harakat,
     hajm bilan ikkalasi (foiz+pul), SHORT ishorasi, zararli holat,
     qisman yopilgan pozitsiyaning to'liq (realized+ochiq) pul hisobi,
     narx yo'qligida faqat "Kiritilgan" qolishi, TP/SL hali
     kiritilmagan holatda yiqilmasligi, uchala til.

178. **Majburiy obuna keshi olib tashlandi — endi HAR SAFAR jonli
     tekshiriladi.**
     Foydalanuvchi: "ba'zilar botga start bosib kanalga obuna
     bo'lyabtida bot ishlashi bilan darrov kanaldan chiqib
     ketishyabti. Shuni kanalda bo'lmasa qayta-qayta kanalga obuna
     bo'lmasangiz bot ishlamaydi deb yozuv chiqadigan qilaylik."

     **Diagnostika: mexanizm allaqachon "qayta-qayta" tekshirardi —
     lekin 5 daqiqalik teshik bilan.** `missing_subscriptions()` har
     bir gate() chaqiruvida ishlaydi (haqiqatan HAR safar), lekin
     TO'LIQ OBUNA holati `_sub_ok_until` da 300 soniya (`_SUB_TTL`)
     KESHLANARDI. Ya'ni: foydalanuvchi kanalga obuna bo'lib bir marta
     tekshiruvdan o'tsa, keyingi 5 daqiqa davomida kesh "ha, obunachi"
     deb javob berardi — API'ga umuman murojaat qilmasdan. Aynan shu
     oyna orqali "obuna bo'l → botdan foydalan → darhol chiq" hiylasi
     ishlardi: chiqqandan keyin ham 5 daqiqagacha bot baribir
     ishlayverardi.

     **Salbiy tomon KESHLANMAGAN edi** (fayl allaqachon to'g'ri
     yozilgan): `missing` bo'sh bo'lmasa `_sub_ok_until.pop()` chaqirilib
     kesh darhol tozalanardi, ya'ni obuna bo'lmagan foydalanuvchi HAR
     doim jonli tekshirilardi. Demak muammo faqat MUSBAT (obunachi)
     holatda edi.

     **Yechim — musbat kesh butunlay olib tashlandi.** Endi
     `missing_subscriptions()` har chaqiruvda Telegram'dan JONLI
     so'raydi (kesh yo'q). Amaliy natija: foydalanuvchi kanaldan
     chiqqach, ENG YAQIN keyingi harakati (tugma bosish, xabar
     yozish) darhol bloklanadi va `sub.prompt` qayta ko'rsatiladi —
     5 daqiqa kutish yo'q.

     - Xato holatida OCHIQ qolish qoidasi (kanal o'chirilgan, bot
       admin emas va h.k. — `except Exception: ... return []` yo'lida
       emas, balki har bir kanal alohida tekshirilib xato bo'lsa
       o'sha kanal `missing` ga QO'SHILMAYDI) o'zgarishsiz qoldi —
       bitta noto'g'ri sozlama butun botni qulflab qo'ymasligi kerak.
     - Admin va "majburiy kanal umuman yo'q" yo'llarida Telegram'ga
       HECH QANDAY murojaat qilinmaydi (erta `return []`) — kesh
       olib tashlangani bu ikki holatga tegmadi, xarajat oshmadi.
     - Ikkita `_sub_ok_until.clear()` chaqiruvi (admin kanal
       qo'shganda/o'chirganda, o'zgarish darhol kuchga kirishi uchun
       yozilgan edi) endi keraksiz — kesh yo'qligi sababli o'chirildi
       (mavjud bo'lmagan o'zgaruvchiga murojaat NameError berardi).

     **Savdo-tafovut:** endi har bir shaxsiy chatdagi HAR bir
     harakat (menyu tugmasi, xabar) uchun bitta qo'shimcha Telegram
     API chaqiruvi (`get_chat_member`) qo'shildi — majburiy kanal(lar)
     sozlangan workspace'lar uchun. Bu ataylab: foydalanuvchi
     to'g'ridan-to'g'ri "qat'iylashtirish" so'ragan, va bu funksiya
     FAQAT majburiy kanal sozlangan hollarda ishlaydi (aksariyat
     foydalanuvchilar uchun bu bo'lim umuman ishga tushmaydi).

     Sinov: `test_sub_strict.py` 12/12 — obunachi holatda HAR safar
     Telegram'ga murojaat qilinishi (kesh yo'qligi isboti), obunadan
     chiqqach DARHOL (keyingi chaqiriqda, 5 daqiqa kutmasdan)
     bloklanishi, `kicked` holati, admin har doim o'tishi va
     Telegram'ga umuman murojaat qilmasligi, majburiy kanal yo'qligida
     ham murojaat qilinmasligi, xatoda fail-open saqlangani.

179. **Yopiq guruh a'zolariga ham signal kiritish — egasi yoqib/
     o'chiradigan sozlama.**
     Foydalanuvchi: "yopiq guruh a'zolariga ham signal kiritish
     mumkin bo'ladigan funksiya qo'shishimiz kerak. Buni guruh egasi
     yoqib o'chiradigan qilishimiz kerak. ... Ha yoqish va Yo'q o'zim
     beraman. Bu funksiyani harbir yopiq guruh egasini menyusiga
     qo'shaylik."

     Ilgari signal KIRITISH ham, BOSHQARISH (yopish, TP/SL o'zgartirish)
     ham bitta funksiyaga — `can_manage()` (egasi yoki super-admin) —
     bog'langan edi. Ikkovini ajratish kerak edi: foydalanuvchi aniq
     "signal berish" so'radi, "boshqarish" emas.

     **Yangi ustun:** `workspaces.allow_member_signals` (standart
     FALSE). **Yangi funksiya:** `can_submit_signal(bot, uid, ws)` —
     egasi/admin HAR DOIM, oddiy a'zo esa FAQAT: (1) `type=='group'`
     VA `is_channel=FALSE` (kanalda "a'zo" tushunchasi yo'q, shaxsiy
     jurnalda ham), (2) `allow_member_signals=TRUE`, (3) HOZIR ham
     guruhning haqiqiy a'zosi (`can_view()` orqali — 178-band bilan
     bir xil jonli tekshiruv: kesh yo'q, guruhdan chiqqan odam DARHOL
     rad etiladi). Xato holatida — majburiy obunadan farqli — FAIL
     **CLOSED** (ruxsat berilmaydi): u yerda xato ochiq qolishi
     "botni yo'qotmaslik" edi, bu yerda esa xato ochiq qolsa RUXSATSIZ
     ODAM SIGNAL YOZA OLARDI — yo'nalish teskari, shuning uchun qoida
     ham teskari.

     **BOSHQARISH kengaytirilmadi — ataylab.** Signal yopish, TP/SL
     o'zgartirish hamon FAQAT `can_manage()` (egasi/admin). A'zo o'z
     yozgan signalini ham yopa olmaydi — bu kengroq va xavfliroq huquq
     (a'zo BOSHQA a'zoning yoki EGANING pozitsiyasini yopib qo'yishi
     mumkin bo'lardi), foydalanuvchi buni so'ramagan.

     **Beshta kirish nuqtasi** yangilandi (barchasi
     `can_manage`->`can_submit_signal` almashtirildi): sehrgar boshlanishi
     (`wizard_start`), rasm+izoh orqali signal (`on_photo`), erkin matn
     orqali signal va mavjud loyihani tahrirlash (`on_text_signal`,
     ikki joy), va ENG MUHIMI — **tasdiqlash bosqichi** (`on_button`,
     `db.create_signal` chaqirilishidan BEVOSITA OLDIN). Oxirgisi
     qasddan takroriy tekshiruv: sehrgar boshida ruxsat bo'lgan bo'lsa
     ham, bir necha bosqichlik oqim davomida (juftlik, TP, SL kiritish
     — vaqt oladi) egasi sozlamani o'chirib qo'yishi yoki a'zo guruhdan
     chiqib ketishi mumkin — bazaga YOZISHDAN oldingi so'nggi tekshiruv
     shu ikkalasini ham tutadi.

     **Menyu (asosiy ekran):**
     - Egaga: "➕ Yangi signal" + "💰 Depozit" bir qatorda (eski holat),
       ostida FAQAT egaga — "👥 A'zolar signal bersinmi?" (guruh turi
       VA kanal emasligida).
     - Ruxsat berilgan guruhda oddiy a'zoga: FAQAT "➕ Yangi signal" —
       "Depozit" YO'Q (moliyaviy sozlama, a'zoga tegishli emas — 170-band
       bilan bog'liq, a'zo bo'sh depozit hisobini ko'rmasligi kerak).
     - Bu sinxron (`main_menu_kb`) funksiya — bot'ga jonli murojaat
       qilmaydi, chunki HAR BIR chaqiruvchi joyda undan OLDIN allaqachon
       `can_view()`/a'zolik tekshiruvi o'tgan (7 ta chaqiruv joyi
       tekshirildi). Real xavfsizlik chegarasi — yuqoridagi beshta
       async gate, menyu faqat tugmani ko'rsatish/yashirish.

     **Sozlash ekrani:** `m:membersig` (yangi `on_menu` bo'limi) joriy
     holatni ko'rsatadi, `member_signals_kb()` ikkita tugma beradi —
     foydalanuvchining o'z so'zlari bilan: "✅ Ha, yoqish" /
     "❌ Yo'q, o'zim beraman" (`membersig:on`/`membersig:off`,
     `on_membersig_toggle`). Faqat egaga — a'zo yoki tashqi odam
     bossa jim rad etiladi (huquq yo'qligi haqida alert).

     **Muhit sozlashda uchragan ikkita muammo (kod bilan aloqasi yo'q):**
     `pip install`da `pyaes` (telethon qarami) "AttributeError:
     install_layout" bilan yiqilardi — `SETUPTOOLS_USE_DISTUTILS=stdlib`
     bilan tuzatildi (Debian'ning distutils yamog'i bilan yangi
     setuptools nomuvofiqligi). Shundan keyin `cryptography` (apt
     paketi, `/usr/lib/python3/dist-packages`) `_rust` moduli bilan
     nosoz chiqdi — `pip install --ignore-installed cryptography cffi`
     bilan pip versiyasi ustunlikka qo'yildi (sys.path'da apt
     paketidan OLDIN turadi).

     Sinov: `test_member_signals.py` 27/27 (ruxsat matritsasi: egasi/
     admin/a'zo/chiqib ketgan/kicked/kanal/shaxsiy/xato-holat, DB
     setter, menyu tugmalari, uchala til), `test_member_signals_ui.py`
     11/11 (sozlash ekrani + ikkala tugma + himoya), `test_confirm_gate.py`
     8/8 (ENG MUHIM sinov: oraliqda o'chirilgan ruxsat va guruhdan
     chiqib ketish tasdiqlash bosqichida tutiladi), `test_member_wizard_gate.py`
     9/9 (sehrgar boshlanishi, uchala holat + guruh-chat qoidasi
     o'zgarmagani).

180. **A'zo bergan signalda depozit summasi so'ralmaydi (179 dagi teshik).**
     Egasi so'radi: "a'zolar signalni vaqtidan oldin yopa olmaydimi?
     Stop va take'ni o'zgartira olmaydimi?" Tekshiruv natijasi —
     YOPOLMAYDI va O'ZGARTIROLMAYDI: yopish (`on_close_request`,
     `on_close_confirm`), stop/TP/kirish/qisman yopish (`_manage_guard`,
     `handle_manage_input`), TP/SL qo'shish (`handle_tpsl_input`,
     `on_tpsl_button`) — hammasi `can_manage()` bilan himoyalangan.
     `can_submit_signal()` faqat YANGI signal berish yo'llarida ishlatiladi
     (`AWAITING_EDIT` — bu tasdiqlanmagan QORALAMANI tahrirlash, jonli
     signalni emas).

     **Lekin tekshiruvda haqiqiy teshik topildi:** tasdiqlash bosqichi
     oxirida `ws["deposit"]` bo'lsa, bot tasdiqlagan ODAMdan summa
     so'rardi — ya'ni a'zo signal bersa, unga EGASINING depoziti,
     bo'sh summasi ko'rsatilardi ("Depozit: 1,000.00 · Bo'sh: 1,000.00")
     va a'zo raqam yozib egasining pulidan ulush ajrata olardi. Tugmalar
     (`on_alloc_pick`, `on_alloc_topup`, `on_alloc_again`) `can_manage`
     bilan himoyalangan edi, lekin MATN yo'li (`AWAITING_ALLOC` →
     `set_signal_allocation`) hech qanday huquq tekshirmasdi.

     Tuzatish (ikki qatlam): (1) summa so'rovi faqat `can_manage()`
     bo'lsa yuboriladi; (2) matn yo'lida ham `can_manage(uid, ws)`
     tekshiriladi — so'rov yuborilgandan keyin odam adminlikdan olingan
     bo'lsa ham o'tmaydi, holat tozalanadi. A'zo bergan signalga egasi
     summani keyinroq boshqaruv bo'limidan ajratadi.

     Sinov: `test_member_alloc.py` 7/7 (eski kodda 4 tasi YIQILDI —
     teshik tasdiqlandi), qolgan a'zo-signal sinovlari 27+11+8+9 va
     `test_tracker.py` o'zgarishsiz o'tdi.

181. **A'zo O'Z signalini boshqaradi + har bir signalda muallif ko'rsatiladi.**
     Foydalanuvchi: "Signal aynan qaysi a'zodan berilganligi bilinsin.
     Ya'ni username si yoki profili har bir kiritilgan signalda
     belgilansin. Shuningdek signalni tahrirlay olishi va vaqtidan oldin
     yopa olishi kerak." Bu 179-banddagi "boshqaruv kengaytirilmadi"
     qarorini ongli ravishda o'zgartiradi — endi egasi aniq so'radi.

     **Huquq — `can_manage_signal(bot, uid, ws, sig)`:** egasi/admin HAR
     QANDAY signalni; oddiy a'zo FAQAT `author_id == uid` bo'lgan signalni
     va faqat `can_submit_signal()` hozir ham True bo'lsa (sozlama yoqiq +
     jonli guruh a'zoligi). Egasi funksiyani o'chirsa yoki a'zo chiqib
     ketsa — a'zo o'z ochiq signallarini ham boshqara olmaydi, boshqaruv
     egasida qoladi. Muallifsiz eski signallar (`author_id` NULL) — faqat
     egasi. `can_manage` o'rniga shu funksiya qo'yilgan joylar:
     `_manage_guard` (6 ta tugma: ekran, BE, stop, kirish, TP, qisman
     yopish), `handle_manage_input` (stop/TP/kirish matni — 3 joy),
     `handle_tpsl_input`, `on_tpsl_button`, `on_close_request`,
     `on_close_confirm`, `cmd_cancel`. `_manage_guard` endi `bot`ni ham
     oladi (jonli a'zolik tekshiruvi uchun).

     **Egasida qolganlar (`can_manage`):** depozit, summa ajratish
     (`on_alloc_*`, `AWAITING_ALLOC` — 180), "kanalga ham qo'shish"
     (`on_signal_copy`). `manage_view(full=False)` a'zoga kiritilgan
     summani va jonli foyda/zarar SUMMASINI ko'rsatmaydi (foiz qoladi),
     nusxa tugmasini ham chiqarmaydi. Qo'lda yopishda depozit hamon
     avtomatik yangilanadi — bu buxgalteriya, kim yopganiga bog'liq emas.

     **Ochiq signallar ro'yxati:** a'zoga faqat o'z signallari yonida
     "⚙️ Boshqarish" tugmasi (jonli tekshiruv butun ro'yxat uchun bir
     marta); egasiga har bir a'zo signali yonida `· 👤 @user`.

     **Muallif qatori (`sig.author`: "👤 Signal berdi: @user"):**
     `author_html()` — `@username`, bo'lmasa `tg://user?id=` havolali ism
     (HTML-escape bilan). `shows_author(ws, author_id)`: faqat guruhda
     (kanal/shaxsiy emas) va (funksiya yoqiq YOKI muallif egasi emas) —
     ya'ni funksiyani yoqmagan guruhlarning postlari o'zgarmaydi, lekin
     funksiya keyin o'chirilsa ham eski a'zo signallari belgili qoladi.
     Qo'shilgan joylar: guruh posti (tasdiqlashda, `q.from_user`dan),
     yakuniy ko'rik (`send_final_preview`, "shu ko'rinishda yuboriladi"
     va'dasi uchun), "TP/SL joylashtirildi" guruh xabari (`users`
     jadvalidan). Hodisa xabarlari (TP, stop, yopildi) asl postga JAVOB
     sifatida ketadi — muallif u yerda allaqachon ko'rinadi.

     Sinov: `test_member_manage.py` 41/41 (ruxsat matritsasi, boshqaruv
     ekranida pul yashirilishi, stop matni, yopish, ro'yxat tugmalari,
     muallif qatori qoidalari, guruh posti, `/cancel`). Avvalgi sinovlar:
     27+11+8+9+7 va `test_tracker.py` o'tdi (`test_confirm_gate`/
     `test_member_alloc` soxta `from_user`iga `username` qo'shildi —
     haqiqiy Telegram `User`da u doim bor).

182. **Yopiq guruh/kanalga "Qo'shilish" tugmasi — faqat Pay Members boti.**
     Foydalanuvchi: "Agar o'z yopiq guruhini botga qo'shib unga qo'shilish
     linkini qoldirmoqchi bo'lsa u paymember dan foydalanib ochilgan guruh
     bo'lishi kerak. Yopiq guruhni qo'shish tekin, ammo unga qo'shilish
     tugmasini chiqarish uchun paymember orqali yaratilgan bot orqaligina
     link qo'ya olsin."

     **Nima o'zgardi:** egasi endi ixtiyoriy havola (`/havola <link>`)
     kirita OLMAYDI. `invite_link` ustuni hech qayerda o'qilmaydi (tarix
     uchun bazada qoldi), `db.set_invite_link` olib tashlandi. O'rniga
     `workspaces.pm_bot` — Pay Members tasdiqlagan to'lov boti username'i.
     Havolaning YAGONA manbai `paymembers.join_url(ws)`: ochiq @nik bo'lsa
     `t.me/<nik>` (bepul, o'zgarmadi), yopiq bo'lsa FAQAT `t.me/<pm_bot>`,
     aks holda tugma yo'q. Ishlatiladigan joylar: ochiq sahifa
     (`web.group_page`), `/top` reytingi (`db.top_workspaces` endi
     `username, pm_bot` qaytaradi), moderatorga yuboriladigan so'rov.
     Guruhni ulash (`/setup`) avvalgidek bepul va shartsiz.

     **Tekshiruv:** Pay Members'ga (whaleuzb/paymembers, commit acbc05d)
     `GET /api/signals/chat-bot?chat_id=…` qo'shildi — `X-Api-Key`
     sarlavhasi (`SIGNALS_API_KEY`, doimiy vaqtda solishtiriladi),
     `merchants` jadvalidan `status='active'` va `group_chat_id` yoki
     `channel_chat_id` mos kelgan eng yangi qatorning `bot_username`i.
     Faqat username qaytadi. Kalit bo'sh bo'lsa endpoint 404.
     Bu tomonda `config.PAYMEMBERS_URL` (standart
     `https://www.paymembers.net`) va `PAYMEMBERS_API_KEY` (Railway bot
     servisida o'rnatilgan, Pay Members `web` servisidagi
     `SIGNALS_API_KEY` bilan bir xil).

     **`/havola`:** ochiq guruhga — "tugma avtomatik". Yopiq guruhga —
     API so'raladi: topilsa `pm_bot` yoziladi ("✅ ulandi: @bot"), topilmasa
     tushuntirish (paymembers.net'da bot yarating va guruhni ulang, keyin
     qayta `/havola`). `/havola off` — o'chiradi. Argument sifatida
     berilgan har qanday havola e'tiborsiz qoldiriladi.

     **Ikki xil "yo'q" (`paymembers.py`):** `None` — platforma aniq "bizda
     yo'q" dedi; `Unavailable` — javob olinmadi (tarmoq, 403/5xx, kalit
     yo'q, yaroqsiz username). Ikkinchisida HECH NARSA o'zgartirilmaydi.
     `pm_job` (har 6 soatda): ulangan har bir workspace'ni qayta
     tekshiradi; bot almashgan bo'lsa yangilaydi, faol bo'lmasa `pm_bot`
     ni o'chiradi va egaga xabar beradi; `Unavailable` bo'lsa siklni
     to'xtatadi — platforma bir soat ishlamay qolsa barcha tugmalar
     o'chib ketmasin. Username `[A-Za-z0-9_]{4,32}` bilan tekshiriladi,
     chunki u to'g'ridan-to'g'ri HTML/havolaga tushadi.

     `/top` tasdig'i `pm_bot` o'zgarganda BEKOR QILINMAYDI (eski
     `set_invite_link` bekor qilardi): u egasi yozgan ixtiyoriy havolaga
     qarshi himoya edi, `pm_bot`ni esa ega emas, Pay Members beradi.

     Sinov: `test_pm_link.py` 26/26 (join_url qoidasi, API mijozi
     `httpx.MockTransport` bilan, `/havola` barcha holatlari, `pm_job`,
     ochiq sahifa tugmasi — eski fishing havolasi chiqmasligi), Pay
     Members tomonida `test_pm_api.py` 8/8 (sqlite, Flask test client).
     Avvalgi sinovlar o'zgarishsiz o'tdi.

183. **"Topga chiqarish" va "Qo'shilish havolasi" — menyuda tugma.**
     Foydalanuvchi: "shu topga chiqarishni tugmaga ko'chiraylik. Har bir
     guruh va kanal tagida topga chiqarish tugmasi bo'lsin. Topga chiqqan
     yopiq guruh uchun esa guruhga qo'shilish havolasi qo'yish tugmasi
     chiqsin. Public kanallar uchun bu shart emas."

     `main_menu_kb` — egasiga (`can_manage`), `type=='group'` (guruh VA
     kanal; shaxsiy jurnalda yo'q) uchun `top_menu_row()`:
     - "🏆 Topga chiqarish" / "🏆 Topda ✅" / "🏆 Top: kutilmoqda ⏳"
       (`public`/`public_approved` ga qarab) → `top:st:<wid>`;
     - `public` va @nik YO'Q (yopiq) bo'lsa yonida "🔗 Qo'shilish
       havolasini qo'yish" yoki "🔗 Qo'shilish: ulangan ✅" → `jl:set:<wid>`.
       Ochiq (@nikli) guruh/kanalga bu tugma chiqmaydi.

     Callback'larda workspace id bor (`_owned_ws_from_cb` egalikni
     tekshiradi): egada guruh VA kanal bo'lishi mumkin, eski xabardagi
     tugma ham aynan o'z workspace'iga tegishi kerak — faol tanlovga
     bog'liq emas.

     `on_top_button`: reytingda bo'lmasa bir bosishda chiqaradi
     (`public_enable()` — `/public on` bilan umumiy: tasdiqlangan bo'lsa
     darhol, aks holda moderatorga so'rov) va yopiq bo'lsa qo'shilish
     tugmasini darhol taklif qiladi; reytingda bo'lsa `top_status_view()`
     (holat, qo'shilish holati, "🔒 Topdan olib tashlash").
     `on_join_button` → `join_link_apply()` — `/havola` bilan umumiy
     mantiq (faqat Pay Members boti, 182). Moderator tasdiqlaganda yopiq
     va tugmasi yo'q guruh egasiga DM'da shu tugma bilan taklif ketadi.
     `/public` va `/havola` buyruqlari o'zgarishsiz ishlayveradi.

     Sinov: `test_top_menu.py` 24/24 (menyu tugmalari barcha holatlarda,
     bir bosishda chiqarish + moderator so'rovi, holat ekrani, olib
     tashlash, begona odam, Pay Members ulash/olib tashlash, ochiq kanal,
     tasdiq DM'i, i18n). `test_pm_link.py` endi `pm_job` oldidan boshqa
     testlar qoldirgan `pm_bot`larni tozalaydi (umumiy test bazasi).

184. **/top so'rovi — moderator uchun batafsil kartochka.**
     Foydalanuvchi: "topga chiqishni xohlayotgan guruh ma'lumotlari
     ko'proq kerak. Iloji bo'lsa guruhga qo'shilish imkoniyati va uni
     yaratgan user ma'lumotlari batafsilroq kerak."

     `request_public_approval` endi `public_review_text(bot, ws)` ni
     yuboradi (avval faqat nom + havola edi):
     - **Guruh:** ochiq(@nik)/yopiq, guruh/kanal, chat ID, botga ulangan
       sana, bot holati va a'zolar soni (`group_health`), tavsif
       (`get_chat`, 300 belgi).
     - **Faoliyat** (`db.ws_review_stats`): jami/yopilgan/WR/natija
       foizi/ochiq, birinchi va oxirgi signal sanasi, signal bergan
       odamlar soni, botdagi kuzatuvchilar.
     - **Qo'shilish:** hammaga ko'rinadigan tugma manzili
       (`paymembers.join_url`) — Pay Members boti bo'lsa belgilanadi.
     - **Odamlar** (`_person_line`): botdagi egasi — @username, to'liq
       ism, ID, profil havolasi, bio (`get_chat(uid)`), botda qachondan va
       oxirgi faollik, botni bloklaganmi; guruhdagi roli. Telegram'dagi
       HAQIQIY yaratuvchi (`get_chat_administrators` → `creator`): egasi
       bilan bir odam bo'lsa "✅ shu odamning o'zi", boshqa bo'lsa
       "⚠️ BOSHQA odam" va uning ma'lumoti; aniqlanmasa shuni aytadi.
     Har bir Telegram so'rovi alohida `try` — biri yiqilsa qolgani
     chiqadi. Barcha dinamik matn `html.escape`; 4000 belgidan uzun
     bo'lsa qisqartiriladi.

     Yangi tugmalar (`on_public_review_extra`, faqat super-admin, YANGI
     xabar yuboradi — asl so'rov tasdiqlash tugmalari bilan joyida
     qoladi): "🚪 Guruhga kirib ko'rish" (`pubjoin:<wid>`) — ochiq bo'lsa
     ommaviy manzil, yopiq bo'lsa bot BIR MARTALIK (1 kishi, 24 soat,
     nomi "Trade Controller moderatsiya") taklif havolasi yaratadi; faqat
     bosilganda, har so'rovda guruhda havola to'planmasin. Huquq bo'lmasa
     tushuntiradi. "👤 Egasi — batafsil" (`pubusr:<wid>`) — admin
     panelidagi `_admin_user_card`.

     Sinov: `test_pub_review.py` 20/20 (soxta Telegram bot bilan:
     escape, statistika, Pay Members, yaratuvchi=egasi / boshqa odam /
     aniqlab bo'lmadi, Telegram butunlay ishlamasa, tugmalar, bir
     martalik havola, huquqsiz, ochiq guruh, admin bo'lmagan, egasi
     kartochkasi) + HTML teglar muvozanati tekshirildi.

185. **Foydalanuvchilar o'rtasida turnir (`tournament.py`).**
     Foydalanuvchi: "webga turnir bo'limini qo'shishimiz kerak. Guruh yoki
     kanallar emas, userlar orasida turnirlar uyushtiramiz. Turnirni
     boshlashni admin panelga joylaysan. Turnir uchun beriladigan alohida
     depozit men tomonimdan belgilanadi. Har bir odam shaxsiy jurnal
     ichida turnirda qatnashish tugmasi bo'lsin. Men turnirga start
     bersamgina bu funksiyalar ishlasin."
     Egasi tanlagan qoidalar (AskUserQuestion): hajm — har savdoda turnir
     depozitidan summa, bo'shdan oshmaydi; tugash — muddat (kun) +
     admin oldinroq yakunlay oladi; yakunda ochiq pozitsiyalar joriy
     narxda; qo'shilgandan keyingi BARCHA shaxsiy jurnal signallari kiradi.

     **Jadval:** `tournaments` (bir vaqtda bitta ACTIVE — qisman unikal
     indeks), `tournament_players` (equity/trades/wins/rank — yozilgan
     reyting), `tournament_trades` (signal_id → amount, NULL = belgilanmagan).
     Turnir depoziti virtual, shaxsiy jurnal depozitiga TEGMAYDI.

     **Admin:** admin panel → "🏆 Turnir": faol bo'lmasa oxirgi natija va
     "▶️ Yangi turnir boshlash" → matn "1000 30" (depozit 10–1 000 000,
     1–365 butun kun; `_parse_tourney_setup`) → tasdiq → start. Faol
     bo'lsa TOP-10, "🔄 Yangilash", "⏹ Hozir yakunlash" (tasdiq bilan).

     **Qatnashchi:** shaxsiy jurnal menyusida "🏆 Turnir" FAQAT faol turnir
     bo'lsa (`tournament.ACTIVE` keshi — `main_menu_kb` sinxron; ishga
     tushishda, start/finish va `tournament_job`da yangilanadi). Qoidalar
     → "✅ Qatnashaman"; qatnashchiga — o'rni, natija, bo'sh turnir
     depoziti, reyting sahifasi. Guruh/kanal workspace'idan qatnasholmaydi.
     Signal tasdiqlanganda (`on_button`) shaxsiy jurnalda qatnashchi
     bo'lsa `register_signal` → `ask_tourney_amount` (balansning 10/25/50%,
     bo'shdan oshmaydi, yoki matn, yoki "➖ hisoblanmasin"). Shaxsiy
     depozit hajmi so'rovi (`ask_personal_alloc`, 170) shundan KEYIN
     (`DEFER_PERSONAL_ALLOC`) — ikki matnli so'rov bir vaqtda turmasin.

     **Firibgarlikka qarshi (`can_set_amount`):** summa BIR MARTA
     belgilanadi; signal PENDING (limit to'lmagan) bo'lsa istalgan payt,
     ACTIVE bo'lsa faqat ochilganiga `AMOUNT_WINDOW`=120 s ichida —
     aks holda foydaga chiqqan savdoga keyin katta summa yozilardi.
     Admin `/tuzat` bilan chiqargan (`excluded`) savdo sanalmaydi.

     **Hisob (`compute`, BITTA joy):** equity = depozit + Σ(amount ×
     foiz/100). Yopilgan — `pnl_pct`; ACTIVE — `realized + (1−filled) ×
     pnl_at(narx)` (boshqaruv ekranidagi `live` bilan bir xil); PENDING /
     CANCELLED / EXPIRED — 0. `balance()` = depozit + yopilganlar natijasi,
     band = ochiq savdolar summasi. Reyting: equity kamayish, teng bo'lsa
     oldin qo'shilgan. `tournament_job` (300 s) — `refresh()` jonli narx
     bilan bazaga yozadi; muddat o'tgan bo'lsa `finish_tourney` (oxirgi
     hisob, FINISHED, qatnashchilarga o'rni va natijasi, adminga g'olib).
     `finish` ikki marta chaqirilsa xavfsiz; yakundan keyin `refresh`
     hech narsa yozmaydi (natija qotadi).

     **Veb:** `/t` (joriy yoki oxirgi) va `/t/{id}`: holat (faol/yakunlangan),
     tile'lar (qatnashchilar, depozit, yetakchi), reyting jadvali
     (`tourney_table` — mobil `data-k`), o'tgan turnirlar, `tourney_cta`.
     Bosh sahifada uchinchi "🏆 Turnir" tabi (turnir bo'lgan bo'lsa) —
     TOP-10 + "To'liq reyting →"; turnir qismidagi xato bosh sahifani
     yiqitmaydi. Veb narx so'ramaydi — faqat yozilgan reytingni o'qiydi.
     Ismi: @username, bo'lmasa ism (escape bilan), bo'lmasa ID oxiri.

     Sinov: `test_tourney.py` 48/48 (turnirsiz holat, admin oqimi va
     parse, qatnashish, guruhdan rad, signal→turnir summasi→shaxsiy hajm
     tartibi, qayta o'zgartirish/ortiqcha/begona/kech/PENDING/skip,
     balans va reyting hisobi, excluded, "mening natijam", veb /t va
     bosh sahifa tabi + escape, avtomatik yakun, xabarlar, qotish,
     yakundan keyingi signal, qo'lda yakunlash, i18n). Sahifa telefon
     kengligida Chromium'da ko'rib chiqildi.

186. **Turnirdagi ochiq pozitsiyalar — hammaga ochiq.**
     Foydalanuvchi: "Turnirda ochiq pozitsiyalar ma'lumotlari ko'rinsin
     hammaga."

     `/t` sahifasida (faqat faol turnirda) reyting ostida "Ochiq
     pozitsiyalar (N)": har bir kartada juftlik + yo'nalish, qatnashchi
     (@username/ism, escape), turnir hajmi ($), kirish · SL · keyingi TP
     (`tps[tp_hit]`), jonli natija foizda va dollarda; to'lmagan limit —
     "⏳ limit kutilmoqda". Faqat summasi belgilangan va hisobdan
     chiqarilmagan savdolar (`tournament.open_positions`); faollari
     tepada, yangilari birinchi. Yakunlangan turnirda bo'lim yo'q.

     Jonli natija vebda HISOBLANMAYDI: `tournament._compute` reyting bilan
     BIR narx to'plamidan har ochiq savdoning foizini ham qaytaradi,
     `refresh` uni `tournament_trades.live_pct/live_price`ga yozadi (narx
     olinmasa oldingi narx saqlanadi). Shunda kartadagi +X$ reytingdagi
     balans bilan doim mos keladi va veb birjaga so'rov yubormaydi.

     Sinov: `test_tourney.py` 56/56 (yangi: jonli qiymatlar yozilishi,
     bo'lim va soni, ism/hajm/foiz/$, limit holati, yopilgan va summasiz
     savdo ko'rinmasligi, darajalar, narx olinmaganda eski narx,
     yakunlangan turnirda bo'lim yo'qligi). Telefon kengligida ko'rildi.

187. **MEXC'da bor, lekin botda "topilmadi" — alohida tekshiruv.**
     Foydalanuvchi (skrinshot: MEXC ilovasida MRNAON/USDT, botda "mrnaon
     topilmadi"): "Ba'zi aktivlar MEXC'da bor lekin botda chiqmayapti".
     MRNAON — RealStocks bo'limidagi tokenlashgan aksiya. Kripto juftliklar
     `exchange.valid_symbols()` (umumiy `exchangeInfo`, `isSpotTradingAllowed`
     + `status` filtri) dan olinadi; bunday tokenlar shu filtrdan tushib
     qoladi. Sandbox MEXC'ga chiqa olmagani uchun aniq qaysi maydon
     sabab ekanini ko'rib bo'lmadi — shu sabab filtr o'zgartirilmadi,
     o'rniga ZAXIRA tekshiruv qo'shildi.

     `exchange._probe(symbol)`: juftlikka jonli narx (`ticker/price`) VA
     so'nggi 7 kunda shamlar (`klines` — kuzatuv shu bilan ishlaydi) bo'lsa
     qabul qilinadi; `exchangeInfo?symbol=` javobidagi status/flaglar INFO
     logiga yoziladi (keyin filtrni aniqlashtirish uchun). Ijobiy natija
     1 soat, salbiy 10 daqiqa keshlanadi; tarmoq xatosi "yo'q" deb
     eslanmaydi. `resolve(raw, probe=False)` — probe standart O'CHIQ.

     `bot.resolve_symbol` tartibi: MEXC ro'yxati → forex → aksiya → faqat
     shundan KEYIN dastlabki 2 nomzod uchun probe. Ya'ni avval topilgan
     natijalar (masalan Twelve Data aksiyasi) o'zgarmaydi, erkin matndagi
     har bir so'z birjaga so'rov yubormaydi. Likvidatsiya oqimi
     (`exchange.resolve(base)`) probe'siz — eski xatti-harakat.

     Sinov: `test_probe.py` 14/14 (`httpx.MockTransport` bilan: ro'yxatdagi,
     probe'siz/probe bilan, kesh, mavjud emas, shamsiz, tarmoq xatosi,
     `resolve_symbol` tartibi va aksiya ustunligi, probe faqat 2 nomzodga).

188. **Aksiya tikeri "ON"siz: `MRNA` → `MRNAONUSDT` (MEXC RealStocks).**
     Foydalanuvchi: "ON qo'shib yozmasa ham chiqadigan qilsak bo'ladimi?
     Shunda bizda aksiyalar bazasidagi muammo hal bo'lardi."
     187-banddagi log sababni ko'rsatdi: MEXC bu tokenlarni `status='1'`,
     `isSpotTradingAllowed=False` bilan beradi (API savdosi yopiq, narx va
     shamlar bor). Endi `valid_symbols()` bir vaqtda `_online` to'plamini
     ham to'ldiradi (status online, flagdan qat'i nazar). Asosiy
     `_symbols` filtri O'ZGARMADI — oddiy kripto qidiruvi avvalgidek.

     `exchange.resolve_stock_token(raw)`: tikerni normallashtiradi va
     `{BASE}ONUSDT` `_online`da bo'lsa qaytaradi (keshdagi ro'yxat, tarmoq
     so'rovi yo'q; offline status olinmaydi; allaqachon "ON" bilan
     tugaganini qayta kengaytirmaydi). `resolve(probe=True)` ham avval
     `_online`ni tekshiradi, keyin `_probe`.

     `bot.resolve_symbol` tartibi: MEXC kripto → forex → **MEXC aksiya
     tokeni** (dastlabki 2 nomzod) → Twelve Data aksiyalari → probe.
     Ya'ni MEXC'da tokeni bor aksiya endi Twelve Data'dan EMAS, birjadan
     kuzatiladi (bozor `crypto`, narx kechikmaydi, Twelve Data limitlari
     yo'q); tokeni yo'q aksiyalar uchun Twelve Data zaxira bo'lib qoladi.
     Kripto baribir ustun: bir xil nomli kripto juftlik bo'lsa o'sha
     olinadi (aksiyani `…ON` deb yozish kerak bo'ladi).

     Sinov: `test_probe.py` 22/22 (yangi: `mrna`, `AAPL` Twelve Data'siz,
     bitta ro'yxat so'rovi, offline token, kripto ustunligi, tokeni yo'q
     aksiya Twelve Data'ga, `MRNA/USDT`; eski AAPL holati MSFT'ga
     almashtirildi — AAPL endi ataylab MEXC tokeniga ketadi).

189. **XAU / XAG — MEXC'dagi oltin va kumush tokenlari.**
     Foydalanuvchi (MEXC ilovasi skrinshoti: spotda "GOLD(XAUT)/USDT",
     "SILVER(XAG)"): "XAU, XAG deb so'raganda avtomatik topadigan qila
     olasanmi?" Ilgari XAU/XAG faqat Twelve Data (forex, `_METALS`, 63-band)
     orqali topilardi — o'sha limitlarga bog'liq.

     `exchange.resolve_metal(raw)`: `_metal_key` (#/$ va ajratgichlar
     tashlanadi, oxiridagi USDT/USD kesiladi) → `XAU`/`GOLD` yoki
     `XAG`/`SILVER` bo'lsa nomzodlar `_online`da tartib bilan tekshiriladi:
     oltin `XAUTUSDT, GOLDUSDT, PAXGUSDT`; kumush `XAGUSDT, SILVERUSDT,
     XAGTUSDT`. API'dagi aniq nom sandboxdan tekshirib bo'lmagani uchun
     ro'yxat; hech biri topilmasa MEXC'dagi o'xshash nomlar (XAU*/XAG*/
     PAXG*/*GOLD*/*SILVER*) BIR MARTA INFO logga yoziladi — shu log bilan
     nomzodlarni to'g'rilash kerak.

     `bot.resolve_symbol` tartibi: MEXC kripto → **MEXC metall tokeni**
     (dastlabki 2 nomzod) → forex (Twelve Data — topilmasa zaxira) → MEXC
     aksiya tokeni (188) → Twelve Data aksiyalari → probe. Oltin/kumush
     token narxi spot XAU/XAG'dan biroz farq qilishi mumkin (odatda
     0.1–0.5%) — foydalanuvchiga aytilgan.

     Sinov: `test_probe.py` 33/33 (yangi: xau, XAU/USD, xauusd, #XAU, gold,
     xag, silver → MEXC; forex chaqirilmaydi; `xaut` to'g'ridan-to'g'ri;
     boshqa so'z metall emas; token yo'q bo'lsa Twelve Data zaxirasi).

190. **Ochiq pozitsiyaga qo'shimcha kirish (o'rtachalash / DCA).**
     Foydalanuvchi: "Ochiq pozitsiyaga minusda yoki plusda bo'lsa
     qo'shimcha shu narxda olish. Keyin narxdan pastda qo'shimcha buy
     limitlar joylashtirish." Egasi tanlagan qoidalar (AskUserQuestion):
     natija — O'RTACHA narx bo'yicha; hajm — depozit bo'lsa $ (bo'shdan
     oshmaydi), bo'lmasa boshlang'ichga nisbatan (0.5x/1x/2x); turnirda
     ham ishlaydi, turnir summasi ham shu ulushda oshadi.

     **Asosiy g'oya:** `signals.entry` qo'shimcha kirishdan keyin O'RTACHA
     narxga aylanadi — shu sabab foiz, TP/SL, BE, R, statistika, depozit
     (`pnl × alloc_amount`), grafik va turnir hisobi O'ZGARISHSIZ ishlaydi.
     O'rtacha MIQDOR bo'yicha (`tracker.avg_entry`: jami hajm / jami
     miqdor), oddiy o'rtacha EMAS — shunda `pnl_at(o'rtacha) × jami hajm`
     har bir kirish natijalari yig'indisiga aniq teng (LONG va SHORT).
     Yangi ustunlar: `entry_first`, `units` (joriy jami hajm), `units_first`;
     birlik: `alloc_amount` bo'lsa $, aks holda boshlang'ich = 1
     (`tracker.base_units/first_units`). `$` rejimida `alloc_amount` ham
     oshadi. Jadval `signal_adds` (MARKET|LIMIT, PENDING|FILLED|CANCELLED).

     **Qoidalar:** faqat ACTIVE, TP/SL qo'yilgan va hech qismi yopilmagan
     (`filled_pct == 0`) pozitsiyaga; TP1 yoki qisman/to'liq yopishda
     kutayotgan limitlar bekor qilinadi (`save_progress(cancel_adds)`,
     `close_now`, `partial_close`). Market qo'shish narxi stopning to'g'ri
     tomonida bo'lishi kerak; limit — joriy narx bilan stop ORASIDA
     (LONG: pastda, SHORT: yuqorida), ko'pi bilan 5 ta. `$` rejimida
     kutayotgan limitlar puli ham BAND (`db.open_allocated` +
     `pending_add_usd`) va faqat egasi/admin qila oladi (egasining puli,
     180); nisbat rejimida — `can_manage_signal` (a'zo o'z signaliga).

     **Kuzatuv (`tracker.process`):** ACTIVE shamda limit (LONG: low<=narx)
     to'lsa — o'rtacha qayta hisoblanadi, `ADD` hodisasi; SL tekshiruvi
     SHUNDAN KEYIN (narx stopga borguncha limitdan o'tadi), TP esa o'sha
     shamda TEKSHIRILMAYDI (tartib noma'lum — "kirish shami" qoidasi).
     Bir shamda bir nechta limit — yaqinidan boshlab. `save_progress`
     endi tranzaksiyada: asosiy yozuv + o'rtacha/alloc + limit holati;
     **yozuv o'tmasa (rev o'zgargan) `process` hodisalarni QAYTARMAYDI** —
     ilgari hodisa yuborilib, keyingi siklda qayta yuborilishi mumkin edi.
     `db.add_market` qatorni `FOR UPDATE` bilan qulflaydi va `rev`ni
     oshiradi.

     **UI:** boshqaruv ekranida "➕ Qo'shib olish" (`madd` → joriy narx,
     o'rtacha, hajm → `maddgo`), "📌 Qo'shimcha limit" (`mlim` → narxlar
     matni → hajm → `mlimgo`), "✍️ O'zim yozaman" (`maddgoc/mlimgoc` →
     `AWAITING_ADDSIZE`), kutayotganlar ro'yxati va "❌ bekor" (`mlimx`).
     O'rtachalangan pozitsiyada "O'rtacha kirish" + "Birinchi kirish".
     Guruhga: `ev.add_mkt`, `ev.add_lim`, `ev.add_fill`, `ev.add_lim_x`.
     Turnir: `tournament.scale_for_add(sig, ratio)` — `amount_first ×
     ratio`, bo'sh turnir depozitidan oshmaydi (market qo'shishda darhol,
     limit to'lganda `poll_job` ichida).
     Cheklov: kanalga nusxalangan signal (`copied_from`) qo'shimcha
     kirishlarni avtomatik olmaydi.

     Sinov: `test_tracker.py` (fixture yangi ustunlar bilan, soxta
     `save_progress` True qaytaradi; yangi: limit→TP keyingi shamda,
     limit+stop bir shamda, $ rejimi ikki limit, SHORT, qismi yopilganda
     bekor, yozilmagan kuzatuv hodisasiz), `test_adds.py` 31/31 (baza:
     o'rtacha, alloc, rev, pul yig'indisi; bot: egasi, stop/bo'sh depozit
     rad, a'zo $ rad / nisbat ha, begona; limitlar: noto'g'ri narx rad,
     band pul, ro'yxat; kuzatuv bazada to'ldiradi; bekor; close_now;
     qismi yopilgan; turnir ulushi va cheklov).

191. **Tizim auditi: xavfsizlik, kamchiliklar, soddalashtirish.**
     Foydalanuvchi: "butun boshli tizimdagi kamchiliklarni tuzat.
     Xavfsizlik choralarini ko'r. Keraksiz narsalarni soddalashtir."

     **Tekshirildi va TOZA (o'zgartirish kerak emas):**
     - Barcha callback handler'lar (50+): ID/token oladiganlarining har
       birida huquq tekshiruvi bor (`can_manage`/`can_manage_signal`/
       `is_admin`/egalik; qoralama tokeni `item["user"]` bilan).
     - SQL: barcha qiymatlar parametr; f-string'larda faqat konstanta
       (`CLOSED`, `config.TZ`, `int(days)`, `$n` o'rinlari).
     - Web XSS: foydalanuvchi maydonlari (`name/username/first_name/
       symbol/...`) hammasi `e()` orqali; rasm/JSON endpoint'lar
       `public_*` darvozasidan o'tadi (yopiq guruh savdosini ID sanab
       ko'rib bo'lmaydi). Bot HTML xabarlarida ism/guruh nomi escape'li.

     **Tuzatildi:**
     - **Matplotlib formula (`$...$`) orqali yiqitish:** `$\x$` kabi guruh
       nomi/username grafik, karta va admin PDF eksportini
       `ParseFatalException` bilan yiqitardi (tasdiqlandi);
       `rcParams["text.parse_math"] = False` (chart.py, stats.py) —
       "1,000$ … 2,000$" kabi pul yozuvlari ham formula bo'lib buzilmaydi.
     - **API kalitlari logga sizishi:** web servis `httpx` INFO'da har
       so'rovni to'liq URL (Twelve Data `apikey=`) bilan yozardi —
       `logging.getLogger("httpx").setLevel(WARNING)` (bot'dagi kabi).
       Twelve Data `/forex_pairs`, Coinalyze, CryptoPanic'da
       `raise_for_status()` o'rniga URL'siz `RuntimeError(HTTP kod)` —
       xato matni (`exc_info` bilan logga tushadi) kalitni olmaydi.
     - **Web'da forex/aksiya grafiklari 401:** web servisda
       `TWELVE_DATA_API_KEY` yo'q edi — Railway'da
       `${{bot.TWELVE_DATA_API_KEY}}` havolasi bilan qo'yildi (qiymat
       ko'rilmagan/nusxalanmagan).
     - **Binance 451 shovqini:** Railway hududi bloklangan, lekin har 15
       daqiqada urinib to'liq traceback yozardi — 451 dan keyin 24 soat
       to'g'ridan-to'g'ri MEXC (`_binance_blocked_until`), boshqa xatolar
       qisqa WARNING.
     - **Deployda Telethon xatolari** ("Event loop is closed", "send
       loop"): `tgsource.close()` — `post_shutdown`da toza uzish.
     - Web xavfsizlik sarlavhalari (`security_headers` middleware):
       `X-Content-Type-Options: nosniff`, `Referrer-Policy`.
       `X-Frame-Options` ATAYLAB yo'q (Mini App iframe, `?embed=1`).

     **Soddalashtirildi:** o'lik `db.set_workspace_topic`,
     `db.pending_news_events`; `bot.provider_for` = `tracker.provider`
     (aynan takror edi); ishlatilmagan `json` importi va o'zgaruvchi
     (pyflakes toza — faqat qo'shtirnoqdagi `asyncpg` tip izohlari);
     har guruh xabarini yozadigan debug log va #134 vaqtinchalik
     diagnostikasi INFO'dan DEBUG'ga.

192. **PDF hisobot: to'liq juftliklar/oylar + har bir pozitsiya sana-vaqt bilan.**
     Foydalanuvchi: "pdf xisobotda juftliklar butun davrdagini to'liq
     ko'rsatmayapti. Iloji bo'lsa har bir pozitsiya ma'lumotlarini
     to'liqroq yozish kerak. Sana vaqti bilan."
     Sabab: 2-sahifada juftliklar `syms[:26]` va `y < 0.34` da kesilar,
     oylar `monthly_breakdown(..., 12)` — faqat so'nggi 12 oy edi.

     - Juftliklar va oylar endi TO'LIQ (`monthly_breakdown(..., 1200)`),
       sig'masa keyingi sahifa (`stats._paged_lines`: sarlavha va jadval
       boshi har sahifada, bo'sh ro'yxatda sahifa yo'q).
     - Yangi bo'lim "Barcha pozitsiyalar — N ta" (`db.report_positions`:
       yopilgan + ACTIVE + PENDING, `excluded`siz, ochilish vaqti bo'yicha)
       — albom (landscape) sahifalarda, 8pt monospace: #, juftlik, yo'nalish,
       ochilgan va yopilgan sana-vaqt (`TZ`, dd.mm.yy HH:MM), kirish
       (o'rtachalangan bo'lsa `*`, 190), chiqish, stop, TP (tegdi/jami),
       holat (TP/SL/BE/OCHIQ/LIMIT), natija %, R; `show_money` bo'lsa
       (egasi) summa $ va foyda $ (`pnl × alloc_amount`). Rang natijaga
       qarab; pastda izoh (`*` ma'nosi va vaqt mintaqasi).
     - `stats._fp` — narxni ixcham, lekin kichik tangalarda ham aniq yozadi.
     - `pdf_table_report` (admin PDF'lari) endi `_paged_lines` ustida —
       takrorlangan sahifalash kodi olib tashlandi.
     Sinov: 150 pozitsiya / 42 juftlik / 20 oy bilan hisobot yaratilib,
     sahifalar rasmga aylantirib ko'rildi (7 sahifa: ko'rsatkichlar,
     juftliklar, oylar, 4 albom sahifa pozitsiyalar); admin PDF 130 qator
     → 3 sahifa; regressiya testlari o'tdi.

193. **Har bir menyuda ortga qaytish tugmasi.**
     Foydalanuvchi: "har bir menyuga kirilganda ortga qaytish tugmasini
     qo'sh. Signal kiritayotganda shart emas." Callback javoblari
     avtomatik ko'zdan kechirildi (tugmasiz `edit_message_text`/
     `reply_text`); asosiy bo'limlarda (statistika, juftliklar, yordam,
     ochiq signallar, depozit, turnir, top, admin) "🏠 Bosh menyu" allaqachon
     bor edi. Signal kiritish (sehrgar, ko'rik, rasm) ATAYLAB tegilmadi —
     u yerda "Bekor qilish" bor.

     Qo'shildi (`menu.back` = "◀️ Ortga"):
     - Boshqaruvdagi matn so'rovlari (yangi stop, TP, kirish, TP/SL,
       qo'shimcha limit narxi, qo'lda hajm) — `manage_back_kb(sid)` →
       `mng:<sid>`. `on_manage` endi `clear_manage_waits(uid)` chaqiradi:
       ortga bosilgach keyingi raqam eski so'rovga (masalan yangi stop deb)
       tushib qolmaydi.
     - Joy almashtirish ro'yxati: `on_switch` joriy joyni ENDI o'chirmaydi
       (yangisi `ws:` bilan tanlanganda o'zi almashadi) va joriy joy bo'lsa
       "◀️ Ortga" → joriy menyu (`send_workspace_switcher(back=True)`).
     - Til menyusi (`lang_kb(back_lang=...)`, faqat menyudan ochilganda).
     - Kanal ulash natijalari va bekor qilish, taklif kodi so'rovi —
       "🏠 Bosh menyu".
     - `show_menu` (bosh menyu/ortga) boshqaruv kutishlari va taklif kodi
       kutishini tozalaydi.
     Sinov: `test_back.py` 15/15; regressiya testlari o'tdi.

194. **"◀️ Ortga" bosh menyu bo'limlarida (193 ga qo'shimcha).**
     Foydalanuvchi 193 dan keyin: "chiqmadiyu". Sabab: bosh menyu
     bo'limlarida (statistika, juftliklar, ochiq signallar, depozit,
     egri chiziq, a'zolar huquqi, top, turnir, yordam) faqat "🏠 Bosh menyu"
     bor edi va u YANGI xabar yuborardi; har bir bo'lim ham yangi xabar
     bo'lib ochilardi — "ortga" tuyg'usi yo'q edi. Onboarding ekranlarida
     (guruh roli, guruh/kanal qo'shish qadamlari, guruhlar ro'yxati)
     umuman tugma yo'q edi.

     Endi:
     - `back_row`/`back_kb` → `menu:back`; `show_menu` `menu:back` da
       SHU xabarni bosh menyuga tahrirlaydi (`_edit_or_reply`: matnsiz
       xabar — masalan equity rasmi — yoki tahrirlab bo'lmasa yangi xabar).
       Oddiy `menu` ("🏠 Bosh menyu") avvalgidek yangi xabar.
     - Bosh menyu bo'limlari (`on_menu`, turnir, joy almashtirish) endi
       bosilgan xabar O'RNIDA ochiladi (chat to'lmaydi).
     - Signal boshqaruvi: "◀️ Ortga" → `m:open` (ochiq signallar) +
       "🏠 Bosh menyu"; qo'shimcha hajm ekrani → `mng:<sid>`.
     - Onboarding: `onboard:home` (boshlang'ich ekran), rol tanlash va
       guruhlar ro'yxatida ortga; guruh/kanal qo'shish qadamlarida
       `onboard_back_cb` (joyi bor → `switch`, yangi odam → `onboard:home`);
       guruhga qo'shilish rad javoblarida → `joingroup`.
     Sinov: `test_back2.py` 24/24, `test_back.py` 15/15, regressiya
     testlari o'tdi.

195. **Baza tozalash: Railway xarajati (Postgres 0.64 GB RAM).**
     Foydalanuvchi Railway hisobi ($22.47) haqida so'radi, keyin "keraksiz
     keshlarni tozala" dedi (hamma loyiha kerak). 7 kunlik metrikalar: shu
     loyihaning Postgres'i o'rtacha 0.64 GB RAM (boshqa loyihalardagi
     Postgres'lar ~0.05 GB) va doimiy CPU. Sabab — `volume_snapshots`:
     har 15 daqiqada BARCHA juftliklar (~2500), 14 kun → ~3.4 mln qator
     (~420 MB), `volume_surge_candidates` esa har 5 daqiqada butun jadvalni
     saralardi (DISTINCT ON + GROUP BY).

     - `db.compact_volume_snapshots(exclude_hours)` (`volume_snapshot_job`
       yozgandan keyin): `exclude_hours`dan eski yozuvlarda soatiga BITTA
       qoladi (bazaviy o'rtacha faqat shu eski qismdan olinadi — farq
       <0.1%). Jarayon boshida bir marta butun tarix; ko'p o'chirilsa
       `VACUUM FULL` (fayl haqiqatan kichrayadi, faqat shu jadval bir necha
       soniya qulflanadi), keyin `recorded_at` indeksi (MIGRATE'da emas —
       web ham MIGRATE'ni ishlatadi, katta jadvalda ikki jarayon bir vaqtda
       indeks qurmasin). Keyingi chaqiriqlar faqat yangi eskirgan 3 soatlik
       oyna.
     - Nomzod so'rovi: "oxirgi surat" faqat so'nggi `latest_hours` (2) ichidan,
       bazaviy o'rtacha faqat `min_volume_usd`dan o'tgan juftliklar uchun.
       Suratlar to'xtab qolsa eskirgan hajm bilan portlash e'lon qilinmaydi.
     - `housekeeping_job` (kuniga bir): 3 kundan eski `news_events.profile_data`
       (katta JSON, faqat jonli oynada kerak) bo'shatiladi; `news_events(event_at)`
       indeksi (`news_live_job` har 4 soniyada so'raydi).
     Sinov (3.36 mln qatorli sintetik baza): natija eski so'rov bilan aynan
     bir xil; 3.36 mln → 0.93 mln qator, 417 → 96 MB; so'rov 2.9 s → 0.18 s.
     `test_volcompact.py` 12/12, `test_housekeep.py` OK.

196. **Postgres diskka ko'chirildi (ma'lumot yo'qolish xavfi).**
     Postgres'ni restart qilishdan oldingi tekshiruvda chiqdi: shu loyihaning
     Postgres'i 19-avgustdan beri DOIMIY DISKSIZ ishlagan — `postgres-data`
     volume'i va uning ulanishi Railway'da "staged" holatda qolib ketgan edi.
     Restart/ko'chish bo'lsa butun baza yo'qolishi mumkin edi. Staged patch
     foydalanuvchi tomonidan dashboard'da "Discard" qilindi (28-sentabr).
     ⚠️ Eski `Postgres` servisini RESTART QILMANG, unga volume ULAMANG.

     Yangi diskli `Postgres-T1tW` (shablon, 5 GB volume) yaratildi.
     `dbmove.py` — bir martalik ko'chirish: botda `MOVE_DB_TO` bo'lsa,
     `post_init` BOSHIDA (job/handlerlardan oldin) eski bazadagi har jadval
     (kod sxemasida bor ustunlar) CSV COPY bilan BITTA tranzaksiyada
     ko'chiriladi, FK tekshiruvi `session_replication_role=replica`, SERIAL
     hisoblagichlari `setval`, har jadval qator soni solishtiriladi (mos
     kelmasa rollback). Oxirida `_moved_from_old_db` belgi jadvali.
     Holatlar: moved/already → jarayon yangi baza bilan; refused (yangi bazada
     belgisiz ma'lumot) / failed → eski bazada qoladi. Natija adminlarga DM.
     `MOVE_DB_TO == DATABASE_URL` bo'lsa hech narsa qilinmaydi.
     Sinov: `test_dbmove.py` 11/11 (bytea, jsonb, NULL/'' , maxsus belgilar,
     kodda yo'q jadval/ustun, qayta ishga tushirish, xato holatlari).

     BAJARILDI (28-sentabr, 06:17 UTC): "moved — 16 jadval, 589 379 qator"
     (volume_snapshots 576 797, news_events 6 212, macd_alerts 3 610, users
     1 572, workspaces 596). Keyin bot VA web `DATABASE_URL` =
     `${{Postgres-T1tW.DATABASE_URL}}`; ikkalasi yangi bazada ishlayapti.
     Botda `MOVE_DB_TO` qoldi — endi `DATABASE_URL` bilan bir xil, hech narsa
     qilmaydi. Kod sxemasida yo'q eski `memberships`, `star_payments`
     jadvallari `dbmove.copy_legacy` (`COPY_LEGACY_FROM`) bilan yangi bazaga
     arxivlandi — ikkalasi ham bo'sh (0 qator) chiqdi; `COPY_LEGACY_FROM`
     keyin "" qilindi. Eski disksiz `Postgres` servisi foydalanuvchi
     so'rovi bilan O'CHIRILDI (28-sentabr, ~06:50 UTC; ~0.6 GB RAM tejaldi).
     Endi loyihada yagona baza — `Postgres-T1tW` (diskli).

197. **Eski (o'tgan sanali) signal qo'shish — `/eski`.**
     Foydalanuvchi: "bitta eski signalni qo'shish kerak" (TRBUSDT, kirish 13.8,
     TP 29.01/73.10, SL 12.32, 12-avgust 08:29, "Mamurjon mt" kanali).
     `/eski JUFTLIK KIRISH STOP TP1 [TP2..] SANA VAQT` (Toshkent vaqti;
     `2026-08-12 08:29` yoki `12.08.2026 08:29`; LONG/SHORT ixtiyoriy — TP'dan
     aniqlanadi). Faqat `can_manage`, joriy workspace'ga. Sana o'tmishda
     (≥10 daqiqa) va ≤180 kun. `db.create_backfill_signal`: ACTIVE,
     `created_at=opened_at=o'sha vaqt`, `backfill=TRUE`.
     - `tracker.process`: `backfill` bo'lsa oyna `[start, start+500 daqiqa]` —
       MEXC uzun oynada oxirgi 500 shamni qaytarib, o'rtadagi tarixni
       tashlab ketardi. ≈45 s da 8 soat tarix (48 kun ≈ 1 s 45 daq).
       Bo'sh javobda bo'lak O'TKAZILMAYDI (429 ham bo'sh) — qayta so'raladi.
     - `poll_job`: `backfill` signal hodisalari guruhga KETMAYDI; yopilsa
       natija qo'shgan odamga DM ("kanalga yuborilmadi"). Depozit hisobi odatdagidek.
     - `_finish_backfills` (har poll oxirida): `last_checked_ms` hozirdan
       ≤10 daq orqada yoki signal yopilgan → `end_backfill` (bosqich joriy
       foizga — eski foyda uchun bosqich xabari chiqmaydi) + DM "tarix ko'rib
       chiqildi, joriy natija".
     - `milestone_job` `backfill` signallarni o'tkazib yuboradi.
     - Summa: `20000$` yoki `$20000` tokeni → `set_signal_allocation(sid,
       summa, joriy depozit)`; depozit belgilanmagan bo'lsa rad. Tarixda
       yopilsa depozit farqi odatdagidek qo'llanadi.
     Sinov: `test_backfill.py` 25/25 (sintetik 48 kunlik tarix: ochiq qolishi
     +44.93%, tarixda stop −10.7% va sanasi, kanalga 0 xabar, oynalar
     uzluksiz ≤500 daq); regressiya testlari o'tdi.

198. **MEXC fyuchers narx manbasi (`futures.py`).**
     `/eski TRBUSDT …` "juftligi topilmadi" berdi: TRB MEXC spot'da umuman
     yo'q (probe narx topmadi — log ham yo'q), faqat fyuchersda. `futures.py`
     — `exchange` bilan bir xil interfeys (`resolve`, `klines`, `last_price`,
     `close`), `contract.mexc.com` (kalitsiz): `/api/v1/contract/detail`
     (state 0, faqat `_USDT`, 1 soat kesh), `/ticker?symbol=TRB_USDT`
     (`data.lastPrice`), `/kline/TRB_USDT?interval=Min1&start=<s>&end=<s>`
     (`data.time/open/high/low/close/vol` massivlar; soniyalar). Juftlik bot
     ichida `TRBUSDT`, bozor `futures`; `klines` oynani doim BOSHIDAN
     `limit` (≤2000) sham bilan cheklaydi. `resolve_symbol` — ENG OXIRIDA
     (spot bo'lsa spot ustun). `tracker.provider('futures')`; `stats._provider`
     endi `tracker.provider` (bitta qoida). Karta "FUTURES" deb ko'rsatadi.
     ⚠️ API formati sandboxdan tekshirib bo'lmadi (domen yopiq) — hujjat
     bo'yicha; prodda log bilan tasdiqlanadi. Sinov: `test_futures.py` 12/12.

199. **Hajm portlashi postlari o'chirildi (`SURGE_ENABLED`).**
     Foydalanuvchi "龙虾USDT — savdo hajmi keskin oshdi" postini ko'rib:
     "savdo hajmi oshishini olib tashlamaganmiding?" — avval olib
     tashlanmagan edi (yozuv yo'q); variantlardan "1 — butunlay o'chirish"ni
     tanladi. `config.SURGE_ENABLED` (standart "0"): o'chiq bo'lsa
     `volume_snapshot_job`, `surge_scan_job` va `whale_scan_job` (kit
     xabarlari faqat portlash nomzodlarida ishlardi) jadvalga QO'YILMAYDI;
     `housekeeping(drop_volume=True)` `volume_snapshots`ni bo'shatadi.
     MACD, yangiliklar, listing, likvidatsiya, iqtisodiy taqvim o'zgarmadi.
     Qayta yoqish: Railway botda `SURGE_ENABLED=1` (tarix 1–2 kunda yig'iladi).

200. **Eski signal #489 (TRB) to'xtab qoldi — 1m tarix yo'q.**
     `/eski` bilan #489 qo'shildi (29-sentabr, ws#290 "Mamurjon mt", 20000$),
     lekin 3 kun davomida har siklda "1786505340000 dan sham kelmadi":
     MEXC fyuchers 48 kun oldingi Min1 oynasi uchun 200 + bo'sh massiv
     qaytargan (xato logi yo'q). Tuzatish: `backfill` bo'lsa oyna navbat bilan
     1m → 15m → 1h shamlar bilan so'raladi (har biri 500 sham); teginish
     baribir low/high'dan. Hozirgi vaqtga yaqinlashganda yana 1m.
     `futures.klines` bo'sh javobni (10 daqiqada bir) logga yozadi — haqiqiy
     sabab prodda ko'rinsin. Sinov: `test_backfill.py` 28/28.

201. **Dip Funded hisoblari bot ichida (`dipfunded.py`, "💼 Dip Funded").**
     Foydalanuvchi: "tradecontrbot ga ham ulaylik. Hisobni boshqarish
     imkoniyati va bot ichidagi imkoniyatlar." Dip Funded (whaleuzb/delta-prop,
     dipfunded.com) — egasining spot prop-firma sayti.
     - **Dip Funded tomonda** `tcapi.py` (`/api/tc/*`): `X-Api-Key` =
       `TC_API_KEY` (bo'sh bo'lsa API 404). Foydalanuvchi `tg_id` bo'yicha
       topiladi — `dp_users.telegram_chat_id`, ya'ni Telegram'ini Dip Funded
       botida `/start <token>` bilan ULAGAN odam (shaxsiy chatda chat id =
       user id). Shu sabab bu botda alohida ulash qadami YO'Q va begona
       hisobga yetib bo'lmaydi. Savdo mantig'i saytdagi terminal bilan aynan
       bir xil (`trading.py`, hisob qatori qulflanadi, avval `tick`).
       Xato matnlari foydalanuvchining SAYT tilida keladi.
     - **Bu tomonda** `config.DIPFUNDED_URL` (standart https://dipfunded.com)
       va `DIPFUNDED_API_KEY` (Dip Funded'dagi `TC_API_KEY` bilan bir xil).
       Kalit bo'sh bo'lsa tugma ham chiqmaydi. Xatolar uch xil (paymembers
       andozasi): `NotLinked` (ulanmagan / profil to'liq emas — ulash
       yo'riqnomasi va saytga tugma), `ApiError` (amal rad etildi, matn
       escape bilan), `Unavailable` (tarmoq/5xx/kalit).
     - **UI** (faqat SHAXSIY chatda — hisob va pul guruhda ko'rinmasin;
       guruhda tugma yo'q, callback bosilsa alert): bosh menyuda
       "💼 Dip Funded" va `/dipfunded`. `df:home` — hisoblar; `df:a:<id>` —
       equity, balans, bo'sh pul, kunlik/maks. zarargacha qolgan, maqsad,
       savdo kunlari, pozitsiyalar (kirish → narx, foyda $/%, SL/TP) va limit
       buyurtmalar. Har pozitsiyada "✂️ 50%", "🔒 100%" (`df:s` → tasdiq
       `df:S`), "🛡 SL/TP" (`df:p` → matn `sl 58000 tp 70000`, `tp -` olib
       tashlaydi); limitda "❌ bekor" (`df:x`); "➕ Sotib olish" (`df:b` →
       matn `BTC 500` / `ETH 300 limit 2800 sl 2600 tp 3300` → xulosa →
       `df:B`). Xarid tasdig'i `DF_PENDING`dan BIR MARTA olinadi — ikki marta
       bosish ikki xarid qilmaydi. `AWAITING_DF`/`DF_PENDING` "◀️ Ortga",
       bosh menyu va `/bekor`da tozalanadi (`clear_manage_waits`).
     - Sinov: Dip Funded tomonda `tests/test_tcapi.py` (8 ta: kalit, ulanmagan,
       to'liq oqim, tarjima qilingan xatolar, begona hisob, yopiq hisob, narx
       yo'q); bu tomonda 49 ta holat (matn o'qish, `httpx.MockTransport`
       bilan so'rov shakli va xatolar, UI oqimi, callback naqshlari va
       64 bayt, guruhda rad, menyu tugmasi, i18n). `test_tracker.py` o'tdi.

202. **Dip Funded: statistika/jurnal, yangi savdo sehrgari, limitni tahrirlash,
     sozlamalar, ko'p tilli buyruqlar menyusi.** Foydalanuvchi: "Bot ichidagi
     menyu va sozlamalar Dip Funded uchun ham chiqsin" — tanlagani: statistika
     va jurnal, buyruqlar menyusi, Dip Funded sozlamalari, "yangi signal
     kiritish, TP/SL va limitlar joylashtirish".
     - **Dip Funded API** (delta-prop `tcapi.py`): `/stats` — yopilgan savdolar
       (har bir sotuv), winrate, profit factor, o'rtacha foyda/zarar, eng
       yaxshi/yomon, komissiya, juftliklar kesimi, balans egri chizig'i,
       sahifalangan jurnal (`limit`/`offset`). Kirish narxi bazada yo'q, lekin
       aniq tiklanadi: `o'rtacha = narx − (realized + komissiya) / miqdor`.
       `/modify` — limit narxi va SL/TP. Holat javobida barcha juftliklar
       narxi (`prices`) — sehrgar tekshiruvlari shu bilan oldindan qilinadi.
     - **Yangi savdo sehrgari** (`df:b` → `DF_PENDING[uid]`): juftlik (tugma
       yoki matn) → bozor/limit → limit narxi (joriydan past) → summa
       (standart summa + bo'sh pulning 10/25/50%) → SL → TP (ikkalasi
       o'tkazib yuborilishi mumkin) → xulosa → `df:B`. SL/TP narx yoki
       KIRISH narxiga nisbatan foiz (`-3%`, `6%`, `dipfunded.level`).
       Tajribali odam birinchi qadamda bitta qatorda yozishi mumkin:
       `BTC 500 limit 58000 sl -3% tp 6%`. Xatoda qadam o'zgarmaydi va sababi
       aytiladi. `df:B` qoralamani BIR MARTA oladi (ikki bosish = bitta xarid).
     - **Limit tahriri** `df:m:<aid>:<oid>` → `limit 2750 sl 2600 tp -`
       (foiz yangi limit narxiga nisbatan). Pozitsiya SL/TP'sida foiz JORIY
       narxga nisbatan (`DF_PRICES` — oxirgi ko'rilgan narxlar).
     - **Statistika/jurnal**: `df:st` matn, `df:eq` equity PNG (ikki panel,
       `stats` ranglari), `df:j:<aid>:<offset>` 8 tadan sahifalangan jurnal
       (🛑/🎯/✋/⛔ — yopilish turi), `df:c` — `card.pnl_card` natija kartasi,
       QR Dip Funded taklif havolasi (`/?ref=<kod>`).
     - **Sozlamalar** `df:set` (bot_settings, kalit `dfset:<uid>`, JSON):
       asosiy hisob ("💼 Dip Funded" va `/dipfunded` darhol shu hisobni
       ochadi; hisob topilmasa avtomatik tozalanadi), standart summa, tez
       sotish foizlari (`DF_SELL_PRESETS`). `df:home` — aqlli kirish, `df:l` —
       har doim ro'yxat.
     - **Buyruqlar menyusi** endi `i18n.BOT_COMMANDS` dan, uchala tilda
       (`set_my_commands(language_code=None/ru/en)`), `/dipfunded` bilan
       (kalit sozlanmagan bo'lsa ro'yxatda yo'q).
     - Sinov: delta-prop `test_tcapi.py` (10 ta); bu tomonda 145 ta holat
       (foiz o'qish, sehrgar barcha qadamlari va xatolari, bir qatorli kiritish,
       ortiqcha summa, limit tahriri, SL/TP foizda, sozlamalar, statistika,
       jurnal, equity va karta PNG, barcha callback'lar naqshga mos va ≤64
       bayt, guruhda rad, buyruqlar ro'yxati). `test_tracker.py` o'tdi.

203. **Dip Funded PnL kartasi — saytdagi bilan AYNAN bir xil, Dip Funded
     serverida chiziladi.** Foydalanuvchi: "Trade Controller'dagi Dip Funded
     hisobi PnL kartasi saytdagi PnL kartadagidek bo'lsin". 202-banddagi
     `card.pnl_card` (Trade Controller brendi) o'rniga:
     - delta-prop `sharecard.py` — saytdagi `terminal.js` `drawShare`ning
       Pillow nusxasi (Classic/Sherdor/Emerald, post 1080×1350 / story
       1080×1920, to'r fon, suv belgisi logotip, yo'lbars — zararda kulrang +
       "BUY THE DIP", referal havola, Onest shrifti). `/api/tc/accounts/<id>/
       card/<trade_id>?theme=&fmt=` PNG qaytaradi. Dizayn BITTA joyda turishi
       uchun bot uni o'zi chizmaydi — `terminal.js`dagi karta o'zgarsa,
       `sharecard.py` ham moslanadi.
     - Bu tomonda `dipfunded.card()`; jurnaldagi "🖼" (`df:c`) kartani
       yuboradi, ostida mavzu va format tugmalari (`df:ct:<aid>:<tid>:<mavzu>:
       <format>`) — o'sha xabarning rasmi almashtiriladi (`edit_message_media`,
       XOM bayt — 155-band). Tanlov sozlamada eslab qolinadi (`ctheme`/`cfmt`).
     - Sinov: delta-prop `test_share_card` (o'lchamlar, mavzular, begona/
       xarid qatori 404); bu tomonda 151 ta holat.
     - **Moon va Blue Eye mavzulari** (foydalanuvchi rasmlari): to'liq fon
       rasmi (`object-fit: cover` + mavzuga xos `focus`), matn chapdagi
       qoraytirilgan qismda. Sayt (`terminal.js`) va server (`sharecard.py`)
       bir xil; botda mavzu tugmalari ikki qatorda (3 + 2). Yangi mavzu
       qo'shilsa `DF_THEMES` VA `on_df` naqshidagi ro'yxat ikkalasi ham
       yangilansin (sinov aynan shuni ushladi).

201. **Broadcast: "Xato: 743" — botga /start bosmaganlar.**
     Hisobot: yuborildi 675, bloklagan 99, xato 743 (jami 1517). Logda
     hammasi `BadRequest: Chat not found`. Sabab: `gate` HAR update'da (guruh
     xabarlari, guruhga qo'shilish ham) `upsert_user` qilardi — botga hech
     qachon shaxsiy yozmagan guruh a'zolari `users`ga tushib, broadcast'da
     xato bo'lardi. Qo'shimcha xato: guruhdagi faollik `blocked=FALSE`
     qilib, bloklaganlarni ro'yxatga qaytarardi.
     - `users.dm_ok` (NULL noma'lum / TRUE shaxsiy chatda ko'rilgan / FALSE
       faqat guruhda yoki "Chat not found"). `upsert_user(private=...)`:
       faqat shaxsiy chat `dm_ok=TRUE, blocked=FALSE` qiladi; guruhda yangi
       odam `dm_ok=FALSE` bilan yoziladi, mavjudlarning bayroqlariga tegilmaydi.
     - `broadcast_targets`: `NOT blocked AND dm_ok IS NOT FALSE`.
     - `run_broadcast`: "Chat not found" → `mark_unreachable` va hisobotda
       alohida "📭 Botni ishga tushirmagan"; qolgan BadRequest — "Boshqa xato".
     Eski 743 kishi (NULL) keyingi broadcast'da bir marta urinilib belgilanadi.
     Sinov: `test_broadcast.py` 6/6.

202. **Guruh/kanal egasi uni botdan uzishi (tarix saqlanadi).**
     Foydalanuvchi: "guruh egalariga o'z guruhlarini bot imkoniyatlaridan
     o'chirish imkoniyatini qo'shaylik"; savolga javob: "Uzish, tarix
     saqlansin" (butunlay o'chirish EMAS).
     - Menyu (egasi, guruh/kanal): "🔌 Guruhni/Kanalni botdan uzish" →
       `wsdet:<wid>` tasdiq ekrani (oqibatlar + "tarix o'chmaydi") →
       `wsdetok:<wid>`. Ruxsat `_owned_ws_from_cb` (egasi/super-admin).
     - `db.detach_workspace`: `archived=TRUE`, `public/public_approved=FALSE`,
       `pm_bot=NULL`, `detached_chat_id=group_chat_id`, `group_chat_id=NULL`
       (UNIQUE bo'shaydi). Bot `leave_chat`; joriy tanlov tozalanadi.
       Ochiq signallar jim kuzatiladi (`send_close_result`/poll chat ID'siz
       guruhga yubormaydi), natija tarixga yoziladi.
     - Egalik cheklovi endi `idx_ws_owner_kind_live ... WHERE NOT archived`
       (eski `idx_ws_owner_kind` DROP) — uzgach ega boshqa guruh ulay oladi.
       `get_group_workspace_by_owner`/`get_owned_group_workspaces` faqat faol.
     - `create_group_workspace`: shu ega shu chatni avval uzgan bo'lsa ESKI
       workspace tiklanadi (signallar, statistika, depozit qaytadi); boshqa
       odam ulasa — yangi workspace.
     - Admin "arxivdan chiqarish" `detached_chat_id`ni qaytaradi; to'qnashuvda
       (chat boshqa joyda/egada faol guruh) alert `adm.unarch_conflict`.
     - `resolve_workspace`: keshdagi tanlov arxivlangan bo'lsa tashlanadi.
     Sinov: `test_detach.py` 16/16; regressiya testlari o'tdi.

203. **Admin panel: guruhlar va signal kanallari alohida.**
     Foydalanuvchi: "kanallarni alohida va guruhlarni alohida kuzatish — hozir
     hammasi aralash". `admin_home_kb`: "👥 Guruhlar" (`adm:groups:g`) va
     "📢 Kanallar" (`adm:groups:c`); PDF ham alohida (`adm:pdfg` / `adm:pdfc`).
     Majburiy obuna tugmasi 🔐 ga o'zgardi (📢 bilan adashmasin). Eski
     `adm:groups` callback'i guruhlarni ochadi (eski xabarlar uchun).
     `_kind_rows(rows, kind)` filtri; sarlavhada "faol N, arxivda M"; karta
     📢/👥 belgisi va o'z ro'yxatiga qaytadi; uzilgan (202) workspace'da
     `detached_chat_id` ko'rsatiladi. Statistika: "Guruhlar • Kanallar •
     Shaxsiy" (faqat faol). `admin_list_groups` endi `is_channel` bo'yicha
     saralanadi. Sinov: `test_admin_split.py` 12/12.

204. **News Trade AI Anthropic'siz (LLM yo'q).** Foydalanuvchi: "Antropic
     api kerakmas" — kalit yaroqsiz bo'lib (401), SEC/Upbit yangiliklari va
     iqtisodiy natija postlari to'xtab qolgan edi. `newsai.py` qoida va
     lug'at bilan qayta yozildi; `analyze()`/`econ_result()` interfeysi
     o'zgarmadi, `bot.py`ga tegilmadi.
     - **SEC**: tiker `display_names`dagi qavsdan ("Tesla, Inc. (TSLA)
       (CIK …)", sinflarda birinchisi, "BRK-A" → "BRK.A"). Tiker yo'q =
       postlanmaydi (avval Claude saralardi; endi birjada savdo qilinmaydigan
       kompaniya o'tib ketmaydi). Xulosa/tavsif — kalit so'z lug'ati
       (`SEC_PHRASES`, `news.SEC_KEYWORDS` bilan bir xil).
     - **Upbit**: tiker sarlavhadagi "(BTC)" qavsdan (KRW/BTC/USDT bozor
       belgilari emas); "거래지원 종료"/"상장폐지" → delisting; "유의"/
       "점검"/"이벤트" → postlanmaydi. Matn — shablon + `translate.to_uz()`
       (bepul tarjimon; yiqilsa faqat shablon).
     - **Iqtisodiy natija**: `econcalendar.title_uz()` lug'ati bilan aynan
       avvalgi formatdagi xabar. Foiz/o'zgarish ko'rsatkichlarida (m/m, q/q,
       y/y) ishora qo'shiladi. Postlanadi: "High" — har doim, "Medium" —
       natija kutilganidan farq qilsa (`fetch_week()` endi `impact`ni ham
       qaytaradi).
     - `anthropic` paketi, `ANTHROPIC_API_KEY`, `NEWS_MODEL` olib tashlandi.
     Sinov: scratchpad `t_newsai.py` 12/12; `test_tracker.py` o'tdi.


204. **SEC aksiya postlari: 8-K Item filtri.**
     "📰 WSO: qo'shilish bitimini e'lon qildi" posti tushunarsiz edi: bot
     8-K matnida "merger agreement" iborasi BIRORTA joyda uchrasa postlardi
     (ilova, eski bitimga havola ham) va matn shablon edi. Endi
     `news.SEC_KEYWORD_ITEMS`: aksiya kalit so'zi faqat EFTS `_source.items`
     mos kelsa olinadi (merger/acquire → 1.01/2.01, chapter 11 → 1.03,
     delisting → 3.01, restatement/material weakness → 4.02, event of
     default → 2.04, going concern → 1.03/2.06/4.02). Kripto kalit so'zlari
     filtrsiz (avvalgidek). Sarlavhaga " [items 1.01]" qo'shiladi,
     `newsai._sec` postga "Hujjat turi: yirik bitim tuzildi (Item 1.01)"
     yozadi. ⚠️ `items` maydoni sandboxdan tekshirilmadi (efts yopiq): u
     bo'lmasa aksiya hujjatlari O'TKAZILADI va bir marta WARNING logi
     (maydonlar ro'yxati bilan). Sinov: `test_sec_items.py` 6/6.

205. **SEC aksiya postlari o'chirildi.** Foydalanuvchi (204 dan keyin ham):
     "kerak emas ekan, juda ko'p kelyapti". `news.SEC_KEYWORDS` endi faqat
     `SEC_CRYPTO_KEYWORDS`; `SEC_STOCK_KEYWORDS`/`SEC_KEYWORD_ITEMS` kodda
     qoldi (qayta yoqish — ro'yxatga qo'shish).
206. **Mini App: narx olinmasa ochiq pozitsiya yo'qolmaydi.** #489 TRBUSDT
     (fyuchers) "Hozir ochiq" ro'yxatidan g'oyib bo'ldi: MEXC fyuchers
     ticker vaqti-vaqti bilan 403 / 510 ("Requests are too frequent")
     qaytaradi, `futures.last_price` jimgina None berardi, `web.py` esa
     None'da kartani `continue` bilan tashlab yuborardi. Endi:
     `last_price` xatoda oxirgi ma'lum narxni (1 soatgacha) qaytaradi va
     10 daqiqada bir log yozadi; tarmoq xatosi ham ushlanadi. `web.py`
     narx bo'lmasa ham kartani ko'rsatadi, foiz o'rnida "—".
207. **SEC postlari butunlay o'chirildi.** Foydalanuvchi "USB: raqamli
     aktivlar bo'yicha hujjat" kabi postlarni (bank 8-K'sida "digital
     asset" so'zi) kerak emas dedi. `news.SEC_KEYWORDS = []` — `sec_scan`
     hech narsa qidirmaydi; kalit so'z ro'yxatlari kodda qoldi. Kanalda
     endi faqat listing/delisting (Upbit va boshqalar) yangiliklari.
208. **Kanallar reytingga kamida 100 obunachi bilan.** Foydalanuvchi:
     "ommaviy kanallarni topga chiqarish uchun qat'iy qoida — kamida 100
     odam". `config.TOP_CHANNEL_MIN_MEMBERS` (env, standart 100);
     `workspaces.member_count/member_count_at`. `db._top_gate()` barcha
     ommaviy darvozalarga qo'shildi (public_workspace(s), public_logo,
     public_signal, top_workspaces); Python tomonda `bot.channel_top_ok`
     (web_page_url, top_status_view ogohlantirishi). `public_enable` kanal
     uchun sonni Telegram'dan oladi va 100 dan kam bo'lsa so'rovni
     moderatorga yubormaydi (`pub.ch_min`). `member_count_job` 6 soatda
     public kanallar sonini yangilaydi — tushsa yashirinadi, yetsa qaytadi.
     Son o'lchanmagan (NULL) kanal ham ko'rinmaydi. Guruhlarga taalluqli emas.
209. **Kanal sahifasida karta -> kanal posti.** Foydalanuvchi: ommaviy
     kanallarda ochiq/yopilgan signal ustiga bosilsa kanalga o'tib holatini
     ko'rish mumkin bo'lsin — yopiqda natija, ochiqda berilgan post.
     `signals.result_msg_id` (yangi): `send_close_result` natija xabari
     id'sini saqlaydi (albomda birinchi rasm). `web.post_url(ws, msg_id)` —
     faqat KANAL: @nik bo'lsa `t.me/<nik>/<id>`, aks holda `t.me/c/<id>/<id>`.
     Ochiq karta -> `group_msg_id`, yopilgan -> `result_msg_id` yoki
     (eski savdolarda) `group_msg_id`. Karta `<a class='... plink'>`, ko'rinish
     o'zgarmaydi. TG_SCRIPT t.me havolalarini `openTelegramLink` bilan
     Telegram ichida ochadi. Guruh sahifasida havola yo'q (ochiq savdo yashirin).
210. **Eski natija postlari + yopiq guruhlarda ham havola.** Foydalanuvchi:
     "eski yopilgan signallarda ham natija postiga olib borsin, yopiq
     guruhlarga ham amal qilsin".
     - `web.post_url(ws, msg_id, members_only)` endi guruhda ham ishlaydi.
       Yopilgan savdo — har doim; OCHIQ savdo guruhda faqat `t.me/c/...`
       (a'zolar ochadi), @nikli ommaviy guruhda ochiq savdoga havola YO'Q
       (juftlik yashirin qolsin).
     - `resultlink.py` + `result_link_job` (har daqiqa, 4 signal): Bot API'da
       tarix o'qish yo'q, shuning uchun xabar super-admin DM'ga (min ADMIN_IDS)
       jimgina forward qilinib o'qiladi va darhol o'chiriladi. Ikkilik
       qidiruv (id vaqt bo'yicha o'sadi) bilan `closed_at - 3 daq` topiladi,
       keyingi 60 xabardan "#<id> <juftlik>" bor OXIRGISI (rasmli ustun) —
       natija posti. Yuqori chegara (`hi`) — closed_at'dan 1 soat keyingi
       ma'lum post id'si; yo'q bo'lsa signal kutadi. `signals.result_msg_tried`
       — qidirildi. Kontent himoyalangan chat (12 ta ketma-ket rad, birorta
       muvaffaqiyatsiz) tashlab qo'yiladi; birorta forward o'tmasa (admin
       botni bloklagan) hech narsa "topilmadi" deb belgilanmaydi.
211. **Bir martalik yangilanish e'loni (broadcast).** Foydalanuvchi:
     "hamma foydalanuvchilarga yubor". `announce/2026-10-postlink.png|txt`;
     `bot.announce_job` (ishga tushgandan 60 s keyin): `settings`dagi
     `ANNOUNCE_KEY` bo'lmasa — avval bayroq qo'yiladi, so'ng rasm+matn
     super-adminga (min ADMIN_IDS) yuboriladi va o'sha xabar oddiy
     `run_broadcast` bilan hammaga nusxalanadi, oxirida adminga hisobot.
     Keyingi e'lon uchun: yangi fayllar + yangi `ANNOUNCE_KEY`.
212. **Broadcast: nega hammaga emas — taqsimot.** Foydalanuvchi: "2061 ta
     foydalanuvchi, nega 680 taga yuboryapti?" Sabab: `broadcast_targets`
     bloklaganlarni va `dm_ok = FALSE` (botga /start bosmagan, faqat guruhda
     ko'rilgan — Telegram bot ularga birinchi yoza olmaydi, 201) larni
     chiqaradi. `db.broadcast_breakdown()` + `adm.bc_breakdown` — tarqatish
     so'rovi va tasdiqlash xabarida jami/yozish mumkin/bloklagan/yozmagan.
213. **Yopiq guruh a'zosiga ochiq savdolarda juftlik nomi.** Foydalanuvchi:
     "yopiq guruh a'zolari uchun Position 01 o'rniga aktiv nomlari
     ko'rinsin". Sahifa (kesh) hammaga bir xil — "Pozitsiya N". Mini App
     ichida `member_reveal_js` Telegram initData'ni `POST /g/<id>/open`ga
     yuboradi; `verify_init_data` (HMAC, kalit HMAC("WebAppData", BOT_TOKEN),
     24 soat) + `is_member` (egasi/super-admin yoki jonli getChatMember:
     creator/administrator/member/restricted+is_member; 5 daq kesh, xato
     keshlanmaydi) o'tsa `open_cards(reveal=True)` HTML'i qaytadi (no-store)
     va JS kartalarni almashtiradi. `open_cards()` group_page'dan ajratildi.
     ⚠️ Veb servisda `BOT_TOKEN` o'zgaruvchisi bo'lishi SHART — bo'lmasa
     endpoint 503 va sahifa avvalgidek (yashirin). embed (iframe) rejimida
     ishlamaydi (u yerda Telegram skripti yo'q).
214. **Broadcast: albom (media group) va boshqa media.** Foydalanuvchi:
     "broadcast albomli postlarni ham yuborsin". Avval faqat birinchi rasm
     olinardi (qolgan qismlar `on_photo`ga tushardi), video/hujjat umuman
     qabul qilinmasdi. Endi `bc_capture` (group=-2, gate'dan oldin, faqat
     admin "xabar kutilmoqda" bo'lsa): albom qismlari `BC_ALBUM`ga
     yig'iladi, oxirgisidan `BC_ALBUM_WAIT` (1.5 s) keyin `_bc_album_ready`
     tasdiq so'raydi (`adm.bc_album`). `PENDING_BROADCAST` endi
     (chat, [id...]); `run_broadcast` 2+ id'da `copy_messages` (albom bitta
     bo'lib boradi), aks holda `copy_message`; eski `msg_id` kaliti ham
     qabul qilinadi (211 e'loni).
215. **Turnir bo'limida Dip Funded turniri + "Qatnashish".** Foydalanuvchi:
     "turnir bo'limiga dipfundeddagi turnirni qo'sh, yuqorisida qatnashish
     tugmasi bo'lsin". Dip Funded'da turnir uchun ochiq API YO'Q — jadval
     va qoidalar `dipfunded.py`da (delta-prop/tournament.py bilan AYNI:
     birinchisi 27.10.2026 16:00 UTC, har 14 kun, $10 000 hisob, sovrin
     100k/50k/25k; u yerda o'zgarsa bu yerda ham o'zgartirish kerak).
     `dipfunded.tour_window()` — holat/boshlanish/tugash.
     - Veb `/t`: `df_tour_block()` header ostida (faqat joriy turnir sahifasi,
       `/t/<id>` da emas); o'z turnirimiz bo'lmasa "hozircha turnir yo'q" va
       eski CTA endi chiqmaydi.
     - Bot: shaxsiy jurnalda "🏆 Turnir" tugmasi DOIM; `on_tourney` tepada
       `_df_tour_text` + `_df_tour_row` (URL tugma dipfunded.com/tournament),
       o'z turnirimiz faol bo'lsa ostida uning qoidalari/holati.
216. **Turnir bo'limida Dip Funded reytingi; ortiqcha matn olib tashlandi.**
     Foydalanuvchi: "reyting ham shu bo'limda ko'rinsin, ortiqcha yozuvlar
     shart emas — qo'shilish va sovrinlar yetadi". delta-prop'ga
     `GET /api/tc/tournament` qo'shildi (X-Api-Key, tg_id'siz; joriy turnir,
     holat, sovrinlar, soni, top-N niqoblangan ism/%/out). TC veb servisida
     DIPFUNDED_API_KEY YO'Q — shu sabab bot `df_tour_job` (120 s) javobni
     `bot_settings.df_tour`ga yozadi, veb/bot `dipfunded.cached_tour()` bilan
     o'qiydi (tugagan turnir nusxasi yoki nusxa yo'q — mahalliy jadval,
     reytingsiz). Blok: holat nishoni, sarlavha, "Qatnashish", sovrinlar,
     reyting (div qatorlar — global jadval CSS'i telefonda buzardi).
217. **Bosh sahifada ham Dip Funded turniri BIRINCHI.** Foydalanuvchi: "bu
     bo'limda ham birinchida ko'rsat" (Mini App "Public results"). `index()`
     header ostida `df_tour_block(lang, limit=5, more=/t)` — top 5 va
     "To'liq reyting →" (`df.tour_all`) turnir bo'limiga.
218. **Bosh sahifa: "Turnir" — tablarning BIRINCHISI.** Foydalanuvchi 217
     dan keyin skrinshot bilan aniqlashtirdi: blok sahifa tepasida emas,
     "Yopiq guruhlar | Ommaviy kanallar" tab qatorida birinchi bo'lsin.
     Endi tablar: Turnir (standart ochiq) | Yopiq guruhlar | Ommaviy
     kanallar. Turnir paneli: `df_tour_block(limit=5, more=/t)` + ostida o'z
     turnirimiz (bo'lsa). Tab qatori `max-width:100%; overflow-x:auto`.
219. **Har bir guruh/kanal signal posti ostida "⚡ from Trade Controller".**
     Foydalanuvchi: "auditoriyani kuchaytirish — har bir signal tagida
     from Trade Controller havolasi, har biri referal havolaga bog'lansin".
     `promo_line(bot, ws, body, limit)` — workspace EGASINING taklif havolasi
     (`referral_token`, `t.me/<bot>?start=ref_<kod>`): kim bosib botga
     kirsa egasining referali. Faqat `type=='group'` (guruh va kanal);
     shaxsiy jurnalda yo'q. Matn chegarasidan (rasm caption 1024, ko'rik 900)
     oshsa havola qo'shilmaydi — post ketishi muhimroq. Qo'shilgan joylar:
     yangi signal posti, guruh->kanal nusxasi, yakuniy ko'rik (ko'rinish
     va'dasi). Matnli postda `disable_web_page_preview=True`.
220. **Guruh/kanal postlarida signal raqami (#112) yo'q.** Foydalanuvchi:
     "post raqamlari shart emas, faqat menga va bot ichida ko'rinsa
     yetarli". `pub(ws, text)` — `type=='group'` bo'lsa `<code>#N</code>`,
     `<b>#N</b>`, `#N ` va qolgan `#N` larni olib tashlaydi (`&#39;` kabi
     HTML belgilarga tegmaydi). Qo'llangan joylar: yangi signal posti,
     guruh->kanal nusxasi, market ochilish xabari, `notify_group`, poll_job
     hodisalari, bosqich (milestone), kunlik hisobot, `send_close_result`
     (matn + rasmlar: `chart.signal_chart(show_id=False)` sarlavhasi va
     `build_pnl_card(show_id=False)` kartasi raqamsiz). Shaxsiy jurnal,
     boshqaruv, DM va admin xabarlarida raqam QOLADI. 210 (`resultlink`)
     eski postlardagi "#N SYM" bo'yicha qidiradi — yangi postlarda
     `result_msg_id` to'g'ridan-to'g'ri saqlanadi (209), shuning uchun
     ziddiyat yo'q.
221. **Darhol kirishda "pozitsiya ochildi" xabari yo'q; promo havola
     guruh tilida.** Foydalanuvchi: market (darhol) kirishda signal posti
     ostidagi alohida "▶️ pozitsiya ochildi" xabari ortiqcha — olib
     tashlandi (post o'zida "darhol kirilgan" deydi; market signal darrov
     ACTIVE, tracker OPEN hodisasi bermaydi). Limit signallarda ochilish
     xabari o'zgarmagan. `promo_line` matni `sig.promo` — workspace tilida:
     uz "Trade Controller orqali", ru "через Trade Controller",
     en "from Trade Controller".
222. **Promo havola belgisi 🤖; premium emoji ixtiyoriy.** ⚡ -> 🤖.
     `config.PROMO_EMOJI_ID` (env, faqat raqam) berilsa
     `<tg-emoji emoji-id=…>🤖</tg-emoji>`. Telegram bot xabarlarida custom
     emoji'ni faqat Fragment'da qo'shimcha username sotib olgan botlarga
     ruxsat beradi — yoqishdan oldin bitta signal bilan sinash kerak
     (standart: o'chiq, oddiy 🤖).
223. **Premium emoji avtomatik: to'plamdan va sinov bilan.** Foydalanuvchi
     to'plam yaratdi: t.me/addemoji/t_me_tradecontrbot_by_fStikBot.
     `config.PROMO_EMOJI_SET` (standart shu nom) — `PROMO_EMOJI_ID` bo'lmasa
     `promo_emoji_job` (ishga tushgach 15 s) `get_sticker_set` dan birinchi
     `custom_emoji_id`ni oladi, super-admin DM'iga jim sinov yuborib javobda
     `custom_emoji` entity qolganini tekshiradi va xabarni o'chiradi. Qolsa —
     `bot.PROMO_EMOJI` yoqiladi, aks holda oddiy 🤖 (Fragment username yo'q).
     Natija logda: "Promo emoji …: YOQILDI / Telegram ruxsat bermadi".
224. **Promo emoji tashxisi.** `_promo_emoji_seen` — yangi guruh/kanal
     postida custom emoji saqlandimi, logga yozadi. Kuzatuv: yopiq guruhda
     ko'rinadi, kanalda Telegram olib tashlaydi (oddiy 🤖).
225. **Futures yo'nalishi (leveraj).** Foydalanuvchi: "futures yo'nalishini
     qo'shaylik" — tanlov: leveraj bilan to'liq; reyting — alohida futures
     top. `signals.leverage` (NULL = spot). `pnl_pct` bazada DOIM 1x;
     ko'rsatish/pul/futures reytingida `pnl_pct * leverage` (`bot.lev(x)`).
     - Yaratish: sehrgarda kripto juftlikdan keyin Spot/Futures (`WIZ_KIND`),
       Futures -> leveraj tugmalari 5x 10x 20x 25x 30x 40x 50x 90x 100x va
       "Qo'lda kiritish" (2–125, `WIZ_LEV`). Matnli signal: "10x", "x10",
       "lev 10" (`parsing.parse_leverage`, raqamlar ro'yxatidan oldin
       o'chiriladi). Forex/aksiyada leveraj tashlanadi.
     - Likvidatsiya `parsing.liq_price` (izolyatsiya, MMR'siz: LONG
       entry*(1-1/x)). `validate` — stop likvidatsiyadan narida bo'lsa xato
       (`err.sl_liq`); stopni ko'chirishda ham. Kuzatuv: TP/SL hali yo'q
       futures'da likvidatsiyaga tegsa yopiladi (status SL, `liq` hodisa,
       `ev.liq`). `sl_init` None bo'lsa R hisoblanmaydi (avval crash xavfi).
     - Ko'rinish: post sarlavhasida "⚡ Futures 10x", TP/stop % leveraj
       bilan, "💥 Likvidatsiya" qatori; hodisalar, qisman/to'liq yopish,
       bosqich (chegara spot %da, ko'rsatish x), ochiq ro'yxat, boshqaruv,
       karta ("10X" yozuvi), grafik, veb kartalar (`b-lev` nishon).
     - Reyting: spot (`public_workspaces`, `/top`) faqat leverajsiz;
       `public_futures_workspaces` + Mini App "⚡ Futures" tabi, `/top`da
       "⚡ Futures top" bloki (`top_workspaces(futures=True)`).
     ⚠️ Guruh sahifasidagi umumiy statistika (stats.py, /stats, PDF)
     hali spot va futures'ni 1x hisobda birga sanaydi.
226. **Futures depoziti alohida.** `workspaces.fut_deposit`; `/fdepozit`
     (/fdeposit) va menyu "Depozit" ekranida blok. `bot.wsx(ws, sig)` —
     futures signal uchun ws'ning futures depozitli nusxasi (`_fut`);
     `free_deposit`/`open_allocated`/`pending_add_usd` futures/spot bo'yicha
     alohida; `apply_deposit_delta(..., futures)`. Hajm = MARJA: risk
     tugmalari `amt/L`, risk puli `amt*dist*L`.
227. **Statistika spot va futures alohida.** Foydalanuvchi: "statistikani
     ham alohida qil". `db.STATS_KIND` (ContextVar, standart "spot") +
     `with db.stats_kind("fut"):` — period_stats, monthly_breakdown,
     equity_series, top_symbols, report_positions shu bo'yicha filtrlaydi
     (`_kind_where`) va foizni `pnl_pct * COALESCE(leverage,1)` bilan oladi.
     ContextVar — har asyncio task'da o'ziniki, boshqa so'rovlarga tegmaydi.
     - Bot: statistika ekranida "📊 Spot / ⚡ Futures" (`stk:`), tanlov
       `user_data["st_kind"]`; /stats, juftliklar, equity, PDF shu turda;
       futures — `fut_deposit` bilan. `stats._open_summary` ham tur bo'yicha.
     - Veb guruh sahifasi: asosiy plitkalar va oylik — spot; futures savdo
       bo'lsa "⚡ Futures" plitkalari alohida (`_group_numbers(kind="fut")`).
       Savdolar ro'yxati (`closed_for_months`) — hammasi, futures nishon bilan.
     - Kunlik hisobot (digest) va /month, /year buyruqlari — spot.
228. **Digest va oylik/yillik hisobotda futures; likvidatsiyalar.**
     Foydalanuvchi: "digest va oylik hisobotga ham futures qo'sh.
     liquidations qo'sh". `signals.liquidated` (tracker likvidatsiya
     hodisasida `db.mark_liquidated`, qayta ochilganda tozalanadi);
     `period_stats.liqs`. `stats.summary` — "💥 Likvidatsiya: N ta".
     `build_digest` = spot + futures bo'limlari (`_digest_part`, har biri
     o'z depoziti, futures leveraj bilan); `/month`, `/year` — futures qismi
     (`_fut_report`) faqat futures savdo bo'lsa. Mini App futures blokida
     "Likvidatsiya" plitkasi.
229. **Likvidatsiya ulushi (%).** "💥 Likvidatsiya: N ta (X% savdolar)" —
     X = likvidatsiyalar / shu davrdagi futures yopilgan savdolar.
     `st.liqs` (stats.summary, digest) va Mini App plitkasi "N (X%)".
230. **Depozit tugmasi: Spot / Futures / Dip Funded + futures e'loni.**
     Foydalanuvchi: "depozit tugmasi bosilganida futures, spot va dipfunded
     tugmasi chiqsin, depozit holati avvalgidek qolsin". `m:deposit` —
     tanlov; `m:dep_spot` — avvalgi ekranning o'zi; `m:dep_fut` — futures
     depoziti bloki; Dip Funded (`df:home`, shaxsiy chatda, kalit bo'lsa).
     Orqaga — tanlov ekraniga (`_dep_back_kb`). E'lon: `ANNOUNCE_KEY =
     announce_2026_11_futures`, `ANNOUNCE_FILE = 2026-11-futures`
     (announce/*.png|txt) — keyingi e'lon uchun ikkalasini almashtirish.
231. **Spot kriptoda LONG/SHORT so'rovi yo'q.** Foydalanuvchi: "spotdagi
     long short so'rovi keraksiz". `wizard_mode`: `market == "crypto"` va
     leveraj yo'q bo'lsa `side = "LONG"` va to'g'ridan-to'g'ri kirish
     bosqichi (`_wiz_after_side`). Futures, forex va aksiyada yo'nalish
     so'raladi (u yerda short bor).
232. **Sehrgar qadam raqamlari tanlovga qarab.** 231 dan keyin spot'da
     "2/6 -> 4/6" sakrardi. `wiz_steps(wiz)` — yo'l: symbol, [kind (kripto)],
     [lev (futures)], mode, [side (futures/forex/aksiya)], entry, [tp, sl
     (limit bo'lmasa)]. `wt(key, lang, wiz, names)` matndagi "N/6 — "
     larni hisoblangan "n/jami — " bilan almashtiradi (raqam bo'lmasa
     boshiga qo'shadi). Jami tanlov aniqlashgach o'zgarishi mumkin
     (spot market 6, spot limit 4, futures 8).
233. **Jami boshidan /8.** Foydalanuvchi tanlovi: "Futures'dagina /8" —
     Spot/Futures tanlanmaguncha `wiz_steps` futures deb hisoblaydi (1/8,
     2/8); Futures — oxirigacha /8; Spot (`_kind = "spot"`) va forex/aksiya
     o'z soni (/6, limit /4).
234. **Hajm so'rovi TP/SL so'roviga yutilmasin (#979).** Limit yaratilgan
     zahoti to'lsa hajm (AWAITING_ALLOC) va TP/SL (AWAITING_TPSL) so'rovi
     bir vaqtda ochiq bo'ladi; avval TP/SL ishlovchisi yozilgan summani
     o'zi olardi. Endi bitta son (`_parse_price` o'tadi) kelsa va hajm
     kutilayotgan bo'lsa — `_alloc_text` (hajm). Boshqaruvda summa
     kiritilmagan ochiq signalga "💰 Hajmni kiritish" (`msize:<sid>`,
     `_size_row`: to'liq ko'rinish, depozit bor, PENDING/ACTIVE) —
     `ask_personal_alloc` orqali odatdagi hajm so'rovi.
     Yopilgan signal uchun: `/hajm <id> <summa>` (`cmd_size`, faqat summa
     YO'Q bo'lsa, can_manage) — `_save_alloc` summani yozadi va yopilishda
     qo'shilmagan natija pulini (pnl_pct×lev×summa, excluded bo'lmasa)
     depozitga qo'shadi. Ochiq signalda bo'sh depozit chegarasi (alloc_over).
     #979 uchun bir martalik `_fix_size_979` (post_init, bayroq
     `onetime_size_979`): egasi aytgan 30 000$ `_save_alloc` bilan yozildi,
     natija adminga DM.
235. **Natija posti qidiruvi admin DM'ni ishlatmaydi.** `resultlink`
     forward→delete super-admin chatida "o'z-o'zidan kelib o'chayotgan
     xabarlar" bo'lib ko'rinardi. Endi faqat `RESULTLINK_CHAT_ID` (bot admin
     bo'lgan yopiq kanal/guruh); bo'sh bo'lsa qidiruv o'chiq.
236. **Natija posti qidiruvi faqat so'rov bilan.** Avtomatik `result_link_job`
     olib tashlandi. Super-admin `/natijaqidir` yozsa (`cmd_result_search`)
     fon vazifasi barcha nomzodlarni ko'rib chiqadi (xizmat chati —
     `RESULTLINK_CHAT_ID` yoki buyruq yozilgan chat), tugagach hisobot.
237. **Rangli tugmalar.** Bot API `style` (primary ko'k / success yashil /
     danger qizil; PTB 21.9'da yo'q — `api_kwargs={"style": ...}`).
     `MENU_STYLE` + `_style_rows` bosh menyuda: Yangi signal, Ochiq
     signallar, Dip Funded — yashil; Depozit, Statistika, Equity, Turnir,
     sahifa (web_app) — ko'k. Boshqaruvda: Yopish/Bekor — qizil, TP/SL
     kiritish — yashil, Hajm — ko'k. Eski Telegram ilovalarida oddiy rangda.
     News Trade postlarida: "💹 Savdo qilish" — yashil, "📝 Jurnalga
     kiritish" — ko'k (`_signal_buttons`).
238. **Mini App, 1-bosqich** (`webapp.py`, `/app`). Tuzilish namunaga ko'ra:
     tepada workspace tanlovi + "🤖 Bot", logo va ochiq natija ($), katta
     kartalar (Ochiq signallar, Depozit, Statistika, Turnir, Dip Funded),
     pastda suzuvchi panel (Bosh, Signallar, Statistika, Turnir, Profil).
     Signallar: jonli %/$, BE, ✏️ Stop, 25/50/75%, Yopish/Bekor. API
     `/api/app/{me,open,act}` — har so'rovda initData (`web.verify_init_data`
     → `webapp.VERIFY`), faqat egasi/super-admin. Yozish veb'da EMAS:
     `app_actions` navbati → bot `app_action_job` (2 s) → `act_be/act_sl/
     act_partial/act_close` (bot tugmalari ham shu funksiyalardan
     foydalanadi). Veb natijani 25 s kutadi. Bosh menyuda egasiga
     "📱 Ilovani ochish" (faqat shaxsiy chatda, web_app).
239. **Mini App — 3 rang, emoji yo'q.** Faqat oq/kulrang (asos), yashil
     (urg'u, foyda, faol bo'lim) va qizil (zarar, yopish). Emoji o'rniga
     bir xil chiziqli SVG ikonkalar (`I` + `ic()` webapp.py'da); TP'lar
     nuqta (yashil — bajarilgan); bot javobidagi emoji toast'da olib
     tashlanadi.
240. **Mini App dizayni: kosmik fon + shisha.** Sahifa `webapp.html`da
     (`webapp.PAGE` o'qiydi, `__T__` — tarjimalar). Fon: canvas yulduzlar
     (miltillaydi, sekin suzadi), 3 ta xira tumanlik (kulrang/yashil),
     donadorlik, chetdagi nur chiziqlari; `body` foni shaffof bo'lishi SHART
     (aks holda manfiy z-index qatlamlar ko'rinmaydi). Kartalar `.glass`
     (backdrop blur + yarim shaffof + yuqori yorug' chet), `.acc` — yashil
     nur. Shriftlar kichraytirildi (asos 13px). Animatsiyalar: kartalar
     ketma-ket ko'tarilishi (faqat birinchi chizishda, 15 s yangilanishda
     EMAS), bo'limlar o'rtasida yon tomonga surish (swipe) va siljish,
     pastki panelda siljiydigan indikator, bosh slayder (scroll-snap, 5.5 s
     avto, nuqtalar), sonlarning sanab chiqishi, PnL o'zgarganda yorqin
     chaqnash, stop uchun pastdan chiqadigan oyna (pastga surib yopiladi),
     signallar filtri (Hammasi/LONG/SHORT/Limit), stop→TP chizig'i.
     `prefers-reduced-motion` — animatsiyasiz.
241. **Mini App: har signalda kichik grafik.** `/api/app/spark` — har ochiq
     signal uchun ochilishdan (yo'q bo'lsa yaratilishdan) beri yopilish
     narxlari; tf oynaga qarab (5m…1d, ~110 sham), kesh: kripto 2 daqiqa,
     forex/aksiya 10 daqiqa, bir vaqtda 3 so'rov. Kartada SVG: chiziq
     (foyda yashil / zarar qizil) + soya, kirish (oq), SL (qizil), keyingi
     TP (yashil) uzuq chiziqlari, ochilish vertikal chizig'i, oxirgi narxda
     miltillovchi nuqta; birinchi marta chizilish animatsiyasi. Avvalgi
     stop→TP chizig'i olib tashlandi.
242. **Mini App ichidan o'z sahifalarimiz brauzerga chiqmaydi.** `openLink`
     o'z domenimiz (statistika `/g/<id>`, turnir `/t`) uchun `location.href`
     (avval `tg.openLink` — tashqi brauzer edi) va `sessionStorage.tc_from_app`
     qo'yadi; `web.TG_SCRIPT` shu belgini ko'rsa Telegram "Orqaga" tugmasini
     ko'rsatadi (`history.back()`), /app qaytganda (`pageshow`) yashiriladi.
     Bot havolalari (t.me) — `openTelegramLink` (chatga o'tadi).
243. **Mini App: Profil bo'limi ilova ichida.** Avval Profil (va Depozit,
     Dip Funded kartalari, "Bot" tugmasi) `openTelegramLink(t.me/<bot>)` qilardi —
     ilova shu botning o'zidan ochilgani uchun Telegram hech narsa qilmasdi.
     Endi Profil — alohida bo'lim (avatar/ism, "Jurnallarim" — bosib
     almashtirish, ilova tili uz/ru/en — `localStorage.tc_lang`, "Botga
     qaytish" = `tg.close()`); swipe: Bosh ↔ Signallar ↔ Profil. Botga
     olib boradigan kartalar `toBot()` (= `tg.close()`).
244. **Hammasi bitta joyda — Mini App.** Ochiq natijalar sahifasi (`/g/<id>`),
     reyting (`/`) va turnir (`/t`) endi `/app` ichida, yangi uslubda.
     Panel: Bosh · Signallar · Top · Turnir · Profil (swipe — hammasi).
     API (`webapp.py`): `/api/app/top` (guruh/kanal/futures, `web.net_result`),
     `/api/app/group` (`web._group_numbers` — sahifa bilan AYNI son; xom
     raqamlar, equity egri chizig'i `_curve`, oylar, ochiq — kanalda/egaga/
     a'zoga juftlik bilan (213), yopilganlar), `/api/app/tour` (Dip Funded
     nusxasi + o'z turnirimiz), `/api/app/tspark` (yopilgan savdo grafigi,
     doimiy kesh; faqat ochiq workspace yoki egasi). Guruh sahifasi o'ngdan
     chiqadi, Telegram "Orqaga" bilan yopiladi; Top'da 1–3 o'rin podium.
     Grafiklar — SVG (eski PNG o'rniga), yozuvlar qisqartirildi.
     Telegram Mini App ichida eski sahifalar ochilsa (`tg.initData` bor)
     `web.TG_SCRIPT` `/app?g=<id>` / `?tab=top` / `?tab=tour`ga yo'naltiradi;
     tashqi brauzerdagi havolalar (postlar) eski sahifada qoladi.
     Bot menyusidagi "📱 Ilovani ochish" endi HAMMAGA (shaxsiy chatda).
245. **Chat pastidagi menyu tugmasi → /app.** BotFather'da "Web" tugmasi eski
     ochiq sahifaga sozlangan edi. `post_init` har ishga tushishda
     `set_chat_menu_button(MenuButtonWebApp("Ilova", WEB_URL/app))` qiladi
     (barcha chatlar uchun standart).
246. **Bosh menyudan "🌐 Ochiq sahifa" olib tashlandi** — guruh sahifasi Mini
     App ichida (Statistika kartasi / Top). `/sahifa` buyrug'i havolani
     ulashish uchun qoladi.
247. **Bosh menyu qisqartirildi (15 → 9).** Qoldi: Yangi signal, Depozit,
     📱 Ilova, Statistika, Ochiq signallar, Dip Funded, News Trade AI,
     ⚙️ Sozlamalar, Yordam. Olib tashlandi (Mini App'da bor): Equity, Turnir.
     `settings_kb` (`m:settings`): A'zolar signali, Topda/Qo'shilish havolasi,
     Juftliklar, Boshqa joyga o'tish, Til, Guruhni uzish, Ortga. Eski
     xabarlardagi `m:equity`, `tr:menu` ishlovchilari qoladi.
248. **Mini App: qolgan boshqaruv amallari.** Botdagi mantiq umumiy
     funksiyalarga ajratildi va bot matn oqimlari ham shularni chaqiradi:
     `act_tps`, `act_entry` (faqat PENDING), `act_tpsl` (limit to'lgandan keyin
     birinchi TP/SL), `act_add` (bozor narxida qo'shish), `act_addlim` +
     `addlim_check` (qo'shimcha limitlar), `limx` (bekor), `size` (summasiz
     signalga hajm, bo'sh depozit chegarasi, `_save_alloc`). `app_actions.args`
     (JSON) — TP ro'yxati / limit narxlari / {sl,tps}. Ilovada: TP, Kirish,
     TP/SL qo'yish, + Qo'shish (Hozirgi narx / Limit), $ Summa tugmalari va
     pastdan chiqadigan formalar; kutilayotgan limitlar kartada (Bekor).
     Bosh menyuda "Ochiq signallar" endi faqat ilovasiz holatda (guruh chati,
     o'z signalini boshqaradigan a'zo) chiqadi.
249. **"🔁 Boshqa joyga o'tish" asosiy menyuga qaytdi** (Sozlamalardan olindi):
     egada Statistika yonida, ilovasiz holatda alohida qatorda.
250. **Guruh sahifasi: oylar kvadrat plitkalarda, qo'shilish tugmasi.**
     Oylar — 3 ustunli kvadratlar (`.mgrid/.mtile`): oy, katta foiz, "n · WR";
     fon yashil/qizil nur, kuchi foiz kattaligiga qarab. Qo'shilish tugmasi
     `paymembers.join_url` (ochiq @nik yoki Pay Members boti) bo'lsagina; egasi
     ko'rsa va havola yo'q bo'lsa — "Qo'shilish havolasi ulanmagan — botda
     ulash" (`mine`).
251. **Whales Uzb → @mamurjonpaybot (qo'lda).** Egasining so'rovi: shaxsiy
     yopiq guruhiga qo'shilish tugmasi o'z to'lov boti orqali. `pm_manual`
     ustuni — qo'lda biriktirilgan bot `pm_job` (Pay Members tekshiruvi)
     tomonidan o'chirilmaydi; `set_pm_bot` (egasining "🔗" tugmasi/`/havola`)
     uni yana avtomatik rejimga qaytaradi. Bir martalik `_fix_whales_join`
     (bayroq `onetime_whales_join`): nomi aynan "Whales Uzb", egasi
     super-admin bo'lgan bitta guruh; natija adminga DM.
252. **Eski HTML sahifalar o'chirildi — faqat yangi ilova.** `/` → `/app?tab=top`,
     `/g/<id>` (embed/solo ham) → `/app?g=<id>`, `/t[/<id>]` → `/app?tab=tour`
     (302). `index`, `group_page`, `tourney_page`, `open_reveal` va faqat
     ular ishlatgan yordamchilar (CSS, TG_SCRIPT, page, open_cards, turnir
     jadvallari va h.k.) olib tashlandi; `stats.json`, `equity.png`,
     `logo.png`, `mini.png` qoldi. `stats.json` `url` → `/app?g=<id>` (to'lov
     boti — whale-payment-bot `trade_stats.py` — "Umumiy ko'rish" shu yerga
     ochadi). `/app` Telegram tashqarisida (brauzer) ham ishlaydi — ochiq
     rejim (`S.pub`): Top, Turnir, guruh sahifasi; til `?lang=` yoki uz;
     tashqi havolalar yangi oynada; `__BOT__` sahifaga server yozadi.
     `start_param` `g<id>` — guruh sahifasini ochadi. `web_page_url` →
     `/app?g=<id>`.
253. **E'lon: "Hammasi bitta ilovada" (rasm + tugma).** `ANNOUNCE_KEY =
     announce_2026_11_miniapp`, `announce/2026-11-miniapp.{png,txt}`. E'lon
     ostida "📱 Ilovani ochish" (web_app, yashil) — `_announce_kb()`;
     `run_broadcast` `data["markup"]`ni `copy_message`ga beradi (copy tugmani
     o'zi ko'chirmaydi). Broadcast paytida push qilinmasin (qayta ishga
     tushish yuborishni to'xtatadi).
254. **Mini App: Depozit, Statistika, Dip Funded ilova ichida.** Avval
     Depozit va Dip Funded kartalari `tg.close()` qilardi. Endi: Depozit —
     pastdan oyna (spot/futures: joriy, pozitsiyalarda, bo'sh; yangi qiymat →
     `dep`/`fdep` amali, `set_deposit`/`set_fut_deposit`). Dip Funded — oyna:
     "Hisoblarim (botda)" (`df` amali — bot `_df_open` menyusini chatga
     yuboradi, ilova yopiladi), sayt, Turnir. Workspace/odam darajasidagi
     amallar `app_actions.sig_id=0`, `_ws_act`. Statistika (guruh sahifasi)
     egaga davr tanlovi: Bugun/Hafta/Oy/Yil/Hammasi (`/api/app/period`,
     `db.period_stats`: natija %, $ natija, signal, WR, foyda/zarar, o'rtacha,
     likvidatsiya); egada umumiy plitkalar takrorlanmaydi. Shaxsiy jurnalda
     "qo'shilish havolasi" eslatmasi chiqmaydi.
255. **Dip Funded prop hisoblari Mini App ichida.** Veb servisda DIPFUNDED
     kaliti yo'q — ma'lumotni bot beradi: `dfacc` (ro'yxat) va `dfone` (hisob
     tafsiloti) amallari (`sig_id=0`), natija `app_actions.result`da JSON;
     `NotLinked` → `{"code":"not_linked"|"profile"}` (ilovada "Akkauntni
     ulash" — `/account/telegram/link`). Ilovada: hisoblar (equity, %),
     hisob sahifasi (balans, bo'sh, kunlik/maks. zarar va maqsad chiziqlari,
     savdo kunlari, pozitsiyalar, limit buyruqlar), "Savdo terminali"
     (sayt), "Botda boshqarish". "Prop hisob olish" — `/account/buy`
     (Depozit oynasida ham). Bosh menyudagi "💼 Dip Funded" endi web_app
     (`/app?df=1`).
256. **Depozit oynasidagi Dip Funded bloki chiqmasdi**: `api_me` havolalarni
     `dipfunded.enabled()` (DIPFUNDED_API_KEY) ga bog'lagan edi, veb servisda
     kalit yo'q. Endi havolalar faqat `config.DIPFUNDED_URL`ga bog'liq.
257. **Mini App telefonni qizdirmasin.** Sabab: yulduzli canvas 60 kadr/s
     qayta chizilardi, tumanlik/donadorlik doimiy animatsiyada edi, har shisha
     karta esa `backdrop-filter: blur(26px)` bilan HAR kadrda fonni qayta
     xiralashtirardi. Endi: yulduzlar bir marta chiziladi (rAF sikl yo'q),
     tumanlik va donadorlik harakatsiz, `backdrop-filter` faqat suzuvchi
     elementlarda (panel, toast, pastki oyna, tepadagi tugmalar; 14px),
     kartalar biroz quyuqroq fon bilan; guruh sahifasi qatlami blur'siz;
     signal nuqtasidagi halqa animatsiyasi olib tashlandi; avtomatik
     yangilanish 15 → 30 s va faqat Bosh/Signallar ochiq bo'lsa.
     Qaytadan og'ir doimiy animatsiya QO'SHMANG.
258. **Mini App: yangi signal va taklif (referal).** Bot sehrgaridagi
     yaratish qismi `publish_signal(ctx, ws, d, uid, username, first_name,
     post_file_id, chart_tf, photo)` ga ajratildi (bazaga yozish + guruh /
     shaxsiy jurnal posti) — sehrgar ham, ilova ham shuni chaqiradi. Ilovada
     "+ Yangi signal" (Bosh va Signallar): qayerga, juftlik, Spot/Futures,
     leveraj chiplari, yo'nalish (faqat Futures; spot kripto — LONG, 231),
     Bozor/Limit, SL, TP, summa. `newsig` amali (`_app_newsig`): huquq
     `can_submit_signal`, juftlik `resolve_symbol`, bozor narxi yangidan,
     `parsing.validate`, bot grafigi (`chart.setup_chart`, 1h, 12 s), muallif
     `get_chat`; shaxsiy jurnalda turnir summasi so'rovi chatga (`_DM`),
     aks holda summa bo'sh depozitdan oshmasa `_save_alloc`. Profil →
     "Taklif qilish": son, kod, havola (nusxa / Telegram ulashish), o'z
     kodini tanlash (`ref`/`refcode`, `_app_ref` — bot bilan bir xil
     tekshiruv). Guruh sahifasi qatlami endi to'liq qora (orqa ko'rinmaydi).
259. **Taklif havolasi — rasmli va tugmali post bilan ulashiladi.** Ilovada
     "Ulashish" → `refshare` amali: bot `save_prepared_inline_message`
     (InlineQueryResultPhoto: `WEB_URL/invite.jpg` — JPEG bo'lishi SHART,
     `static/invite.jpg`, 1280×800; matn `ref.share_caption`; tugma
     `ref.share_btn` → shaxsiy referal havola) qiladi, ilova
     `tg.shareMessage(id)` bilan Telegram chat tanlash oynasini ochadi.
     Bot API 8.0'dan eski ilovada yoki xatoda — oddiy `t.me/share/url`.
     Rasm o'zgarsa `?v=` raqamini oshiring (Telegram keshlaydi).
260. **Juftliklar — Statistika ichida alohida bo'lim.** Ilovada: guruh/
     statistika sahifasida "Juftliklar · N" (juftlik, signal soni, foyda/zarar,
     WR, jami %, nisbiy chiziq; 1–3 o'rin yashil). Egada tanlangan davr va
     Spot/Futures bo'yicha (`/api/app/period` → `syms`, `db.top_symbols`),
     ochiq sahifada butun davr (`/api/app/group` → `<kind>.syms`). Botda
     "📉 Juftliklar" Sozlamalardan Statistika ekraniga (PDF yonida) ko'chdi.
261. **Taklif uchun DIP (har taklif +5, chegarasiz).** DIP — Dip Funded DIP
     bilan bir xil qiymat (1000 DIP = $10, ya'ni 1 DIP = $0.01; Dip Funded
     `programs.DIP_PER_USD = 100`, u yerda ledger DOLLARDA — integratsiyada
     DIP/100); hozircha Trade Controller'da
     yig'iladi, Dip Funded'da ishlatish keyin. `dip_ledger` (balans = yig'indi;
     taklif uchun `ref_user` UNIQUE — bitta odam uchun bir marta). `cmd_start`:
     `add_referral` yangi yozuv bo'lsa `dip_referral` (`config.DIP_PER_REF`,
     standart 5) va taklif qilganga "🎉 +5 DIP" xabari. Ishga tushishda
     `dip_backfill` — oldingi takliflar uchun ham (idempotent). Ko'rinishi:
     /taklif xabarida DIP qatori; ilovada Taklif sahifasida "DIP balans".
262. **DIP token kartasi** (webapp.html): Taklif sahifasidagi DIP balans endi
     shisha uslubidagi "DIP Token" kartasi — kulrang tutunli fon (radial
     gradientlar + grain + vignette, hammasi statik, animatsiyasiz), ustida
     muzli shisha panel (`.dipglass`, blur 22px), SVG tanga (`dipCoin`),
     katta "DIP Token" sarlavhasi, balans, "≈ $" (bal/100) va "1000 DIP = $10"
     tabletkasi. Funksiya: `dipCard(bal, per)`; `refRender` ichida chaqiriladi.
263. **DIP tokenlarni chiqarish** — faqat balans `config.DIP_MIN_OUT` (standart
     3000) ga yetganda. Ilova (Taklif sahifasi, DIP kartasi tagida `dipOut`):
     progress chizig'i "135 / 3,000", 3000 gacha tugma o'chiq va "yana N DIP"
     yoziladi; yetgach tugma yoqiladi → tasdiq → `dipout` amali. Bot
     `_app_dipout`: `db.dip_withdraw_request` (advisory lock; butun balans
     `dip_withdrawals` ga 'pending' bo'lib yoziladi va ledger'dan ayriladi;
     bir vaqtda bitta so'rov) → adminlarga "✅ Bajarildi / ❌ Rad etish"
     (`dipw:ok|no:<id>`, `on_dip_withdraw`). Rad etilsa DIP qaytariladi
     ('withdraw_refund'), har ikki holatda foydalanuvchiga xabar. Chiqarishni
     (Dip Funded'ga o'tkazish / token) hozircha admin qo'lda bajaradi.
264. **DIP chiqarish yo'llari** — Dip Funded hisobiga yoki USDT qilib hamyonga.
     Ilovada "Tokenlarni chiqarish" (≥3000) → sheet `dipWithdraw`:
     (1) **Dip Funded** — komissiyasiz, darhol: `dipfunded.dip_credit(tg_id,
     ref=wid, dip)` → DF `POST /api/tc/dip/credit` (delta-prop tcapi.py; DF
     ledger'ga reason='tc', note='tc:<wid>' — idempotent; CSRF_EXEMPT'da).
     NotLinked → so'rov rad, DIP qaytadi, "kabinetda Telegram'ni ulang".
     Tarmoq xatosi → so'rov 'pending' qoladi, adminlarga "🔁 Qayta o'tkazish"
     (`dipw:retry:<id>`, xuddi shu ref bilan — ikki marta yozilmaydi).
     (2) **USDT** — TRC20 (T…, 34) yoki BEP20 (0x+40 hex) manzil tekshiriladi;
     tokenlardan `config.DIP_USDT_FEE_PCT` (10%) komissiya: 3000 DIP → 2700 →
     27.00 USDT. Adminlarga manzil/tarmoq/summa + "✅ To'landi / ❌ Rad etish";
     to'lovni admin qo'lda qiladi. Rad etilsa butun summa (komissiya ham)
     qaytadi. `dip_withdrawals`: dest, network, address, fee ustunlari.
265. **DIP'ni kimgadir o'tkazish** (Dip Funded ID yoki @username bo'yicha) —
     qo'shimcha yo'l. Ilova sheet'ida "Kimgadir o'tkazish" maydoni → `dipTo`:
     `diplook` amali (`_app_diplook` → `dipfunded.dip_lookup` → DF
     `GET /api/tc/dip/lookup?to=`; javob: ochiq ism "Ali V." + ID) → tasdiq
     "Ali V. (10025) ga N DIP o'tkazilsinmi?" → `dipout` dest='dfto'
     (address=ID). DF `POST /api/tc/dip/credit` `to` bilan (tg_id talab
     qilinmaydi, balans oshkor qilinmaydi). Topilmasa (`no_user`) DIP
     qaytariladi; tarmoq xatosida 'pending' + "🔁 Qayta o'tkazish" (o'sha
     odamga, o'sha ref bilan). Komissiyasiz, butun balans, ≥3000 DIP.
266. **USDT faqat BEP20** — TRC20 olib tashlandi (`USDT_NETS` da faqat BEP20:
     0x + 40 hex). Ilovada tarmoq tanlash tugmalari o'rniga "Tarmoq: faqat
     BEP20 (BNB Smart Chain)" yozuvi; `S.dnet='BEP20'`.
267. **Ilovada "Yangilash" turgan sahifada qoladi** (webapp.html). Har
     navigatsiyada (`tick()` → `setTimeout(saveNav)`, `closeGroup`) joriy
     bo'lim va sahifa URL'ga `history.replaceState` bilan yoziladi
     (`?tab=…&g=…|df=1&acc=…|ref=1`, initData hash'i saqlanadi) va
     `sessionStorage.tc_nav` ga. Init'da navigatsiya turi `reload` bo'lsa
     `tc_nav` ishlatiladi (yangi ochilishda — havoladagi parametrlar).
     Tiklanadi: tab, guruh sahifasi, Dip Funded ro'yxati/hisobi, Taklif.
268. **DIP bo'limi — pastki menyuda alohida tab** (`TABS`: home, signals,
     **dip**, top, tour, profile; tanga belgisi `I.dip`). `dipView`: DIP
     karta + chiqarish (`dipOut`) + "Do'st taklif qilish" (`refShare`) /
     "Taklif sahifasi" (`openRef`) va **reyting** — `POST /api/app/diptop`
     (`db.dip_top`): YIG'ILGAN DIP bo'yicha (withdraw/withdraw_refund
     hisobga olinmaydi — chiqargan odam tushib ketmaydi), top 50, ism faqat
     birinchi so'z (username ko'rsatilmaydi), taklif soni; o'z qatori
     "Siz · …" ajratilgan, 50 dan pastda bo'lsa oxirida "···" bilan. Taklif
     sahifasida katta karta o'rniga ixcham "DIP balans" qatori (→ DIP tab).
     `dipRefresh()` — chiqarishdan keyin qaysi sahifa ochiq bo'lsa o'shani
     yangilaydi.
269. **Pastki menyuda DIP — o'rtada katta tanga.** `nav()`: DIP tugmasi
     (`a.coinb`) 58px kumushrang tanga (`dipCoinFace`), paneldan yuqoriga
     chiqib turadi, faol bo'lsa yashil halqa. Animatsiya YENGIL: 8 soniyada
     bir marta Y o'qi bo'yicha aylanadi (`@keyframes coinspin`, faqat
     transform; `prefers-reduced-motion` da o'chadi) — 257 dagi qizish
     muammosi qaytmasin, uzluksiz/og'ir animatsiya qo'shilmasin. Tanga aniq
     markazda bo'lishi uchun chapdagi 2 tugma `flex:1.5`. Indikator endi
     tugmaning haqiqiy `offsetLeft/offsetWidth` bo'yicha; DIP'da yashiriladi.
270. **DIP karta faqat Taklif sahifasida.** Taklif sahifasi (`refRender`) yana
     to'liq DIP Token kartasi + chiqarish blokini ko'rsatadi. DIP bo'limida
     (`dipView`) karta yo'q: ixcham "DIP balans" qatori (≈ $, bosilsa
     `openRef`), taklif tugmalari va reyting.
271. **DIP bo'limi — fokus reytingda, avatarlar bilan.** `dipView`: 1–3
     shohsupa (`.dpod`, 1-o'rin o'rtada, toj va yashil halqa), 4–5 ikki
     alohida karta (`.d45`), keyin o'zim qatori ("Siz · #N", bosilsa Taklif
     sahifasi — karta va chiqarish o'sha yerda), 6+ ro'yxat, pastda "Do'st
     taklif qilish". Avatarlar: jadval `user_avatars` (user_id, tasodifiy
     `key`, 128px JPEG `img`); bot `dip_avatar_job` (15 daqiqada, ≤15 kishi,
     DIP top-50 dagilar uchun sutkada bir marta `get_user_profile_photos`);
     veb `GET /av/<key>.jpg` (user_id URL'da oshkor emas). Rasm yo'q yoki
     yashirilgan bo'lsa harf-avatar (`uav()`). `diptop` JSON'da `av`.
272. **Kompyuterda (keng oyna) ilova telefon kengligida.** `@media
     (min-width:640px)`: body max-width 480px o'rtada; `.page`, `.sheet`,
     `.toast` ham shu kenglikka moslanadi (nav allaqachon min(92vw,420px)).
     Telegram Desktop oynasining o'lchamini ilova boshqara olmaydi.
273. **"OCHISH" (chatlar ro'yxatidagi Mini App tugmasi) eski versiyani ochardi.**
     Sabab: Telegram (ayniqsa iOS) ilovani yopmasdan yig'ib qo'yadi
     (minimize) va qayta bosilganda o'sha eski yuklangan oynani qaytaradi.
     Yechim: `webapp.PAGE_VER` (webapp.html sha1, `__VER__`), `GET
     /api/app/ver`; ilova `visibilitychange`, Telegram `activated` hodisasi va
     har 5 daqiqada tekshiradi — versiya boshqa bo'lsa `saveNav()` +
     `location.reload()` (joyi saqlanadi, 267). Himoya: 2 daqiqada ko'pi bilan
     bir marta (`sessionStorage.tc_vr`). Shuningdek `/` endi `/app` ga
     (avval `/app?tab=top`) — BotFather'dagi asosiy ilova havolasi `/` bo'lsa
     Telegram ichida Bosh ochiladi; brauzerda (ochiq rejim) baribir Top.
274. **Yangi palitra: Cloud Grey · Jet Black · Acid Lime** (webapp.html).
     Urg'u `--g` = #c2f23a (avvalgi yashil #2ecc8f / rgba(46,204,143) hammasi
     almashtirildi), fon Jet Black #0e100d, shisha va tumanliklar Cloud Grey
     (#b4b9ae) tusida; zarar uchun qizil qoldi. Shisha shaffofligi 2 baravar:
     `--glass` asosi rgba(…,.72) → .36. **Shisha sezgirligi:** `.glass` ni
     bosganda (delegatsiyalangan `pointerdown`) bosilgan nuqtadan lime
     yorug'lik to'lqini (`.tapw > .tapfx`, 0.6s) va chetlar yorishadi
     (`.glass.tap`). Faqat bosilganda — doimiy animatsiya yo'q (257).
275. **Fon va asos — yana avvalgidek tungi rejim** (#050506, oq-kulrang
     shisha, avvalgi tumanliklar). 274 palitrasidan faqat ranglar urg'u
     sifatida qoldi: Acid Lime `--g` (#c2f23a), Cloud Grey — ikkinchi darajali
     matn (`--mut`/`--faint`). 2x shaffoflik va bosilganda shisha effekti qoldi.
276. **Apple uslubidagi tiniq shisha + donadorlik.** `.glass`: 0.5px hoshiya,
     yuqorida yorqin "specular" chiziq (inset 0 1px rgba(255,255,255,.30)),
     ichki ingichka hoshiya, pastki qorong'i chet, ikki qavat soya. Donadorlik
     `--glass` ning ichida (matn OSTIDA — `::after` ga qo'yilsa matn ustiga
     tushadi): ikki statik SVG feTurbulence qatlami (oq va qora mayda don,
     baseFrequency 1.45/1.25, past alfa). Fon `.grain` .10 → .14. Matn:
     `text-rendering:optimizeLegibility`, grayscale smoothing. Hammasi statik.
277. **Muzli (frosted) shisha** — namuna: orqadagi fon kuchli xiralashgan,
     sutsimon och shisha, chetlarda nur sinishi. `.slide/.card/.pod/.tile2/
     .eq/.sig/.empty/.mtile .glass`: `backdrop-filter: blur(20px)
     brightness(1.12)`, oq tus .035, ichki yorug'lik, chetlarda iliq/sovuq
     ingichka chiziq (xromatik aberratsiya taqlidi). Uzun ro'yxat qatorlarida
     (`.row/.trow`) blur YO'Q — 257 (qizish). Telefon yana qizisa — birinchi
     navbatda shu blurni kamaytirish/o'chirish kerak.
278. **Kartalardan donadorlik olib tashlandi** (foydalanuvchi namunasi —
     silliq muzli shisha). `--glass` dagi ikki SVG noise qatlami (276)
     o'chirildi; fon `.grain` yana .10. Tiniq chetlar (276) va frosted blur
     (277) qoldi. DIP karta ichidagi fon donadorligi (262) qoldi — u shisha
     emas, shisha ortidagi fon.
279. **Bosh sahifa kartalarida kichik grafiklar.** `POST /api/app/hstat`
     (egasi): spot/futures uchun `curve` (oxirgi 60, `_curve`), `last`
     (oxirgi 14 natija %), `n`, `wr`. Slayderlar: Ochiq natija — har ochiq
     signal jonli % ustuni (`mbars`); Spot/Futures depozit — natija egri
     chizig'i (`mline`) + "net % · N signal · WR"; Eng yaxshi pozitsiya — narx
     yo'li kirishga nisbatan %. Kartalar: Ochiq signallar — ustunlar, Depozit —
     oxirgi 14 natija ustunlari, Statistika — WR halqasi (`mring`). Ustunlar
     kam bo'lsa chapda kulrang nuqtalar (kamida 10 joy). `loadHst` ochiq
     signallar soni o'zgarganda qayta so'raydi.
280. **Yuqoridagi kartalar (slayder) bosiladi.** Ochiq natija → Signallar;
     Spot depozit → guruh statistikasi (spot) `openStats(id,'spot')`; Futures
     depozit → statistika (futures); Eng yaxshi pozitsiya → Signallar va shu
     signal kartasiga silliq aylantirib, yorug'lik bilan belgilaydi (`goSig`).
281. **Ilovada signal kiritishda taymfreym** (1m/5m/15m/1h/4h/1d, standart
     1h; `NS.tf` → `args.tf` → `_app_newsig`: `TF_CHOICES` dan, guruh posti
     grafigi va `chart_tf` shu taymda — avval qattiq "1h" edi). **Ochiq
     signallardagi kichik grafik** (`webapp._spark`) signalning `chart_tf` i
     bo'lsa shu taymda oxirgi 110 sham (`_TF_MS`), bo'lmasa avvalgidek
     avtomatik. Signal kartasida taym belgisi (`i.tf`, `/api/app/open` → "tf").
282. **DIP bo'limi: Reyting | Earn.** `dipView` tepasida `seg` (`S.dseg`).
     **Earn** (`earnView`): faol vazifalar (`POST /api/app/diptasks` →
     `db.dip_tasks_for`), "Bajarish" → havola ochiladi → "Tekshirish" →
     `diptask` amali (`_app_diptask`): `chat_id` bo'lsa `get_chat_member` bilan
     obuna tekshiriladi (bot o'sha kanalda admin bo'lishi shart), bot/havola
     vazifalarida tekshiruvsiz; `dip_task_done` (PK task+user) + ledger
     reason='task' — bir marta. Kichik "O'z kanalingizni joylashtirish"
     tugmasi → sheet (`earnApply`): narx `config.DIP_PLACE_PRICE` (99 USDT),
     jonli auditoriya (`db.audience_stats`: users, 30/7/1 kunda faol, guruhlar,
     DIP yig'uvchilar) va trafik haqida 4 band; forma (Kanal/Guruh/Bot,
     manzil, izoh) → `dipapply` (`_app_dipapply`, `dip_apps`) → adminlarga
     "✅ +5/+10/+20 DIP" / "❌" (`dipapp:`). Tasdiqlansa `get_chat` +
     botning adminligi tekshirilib vazifa qo'shiladi (`dip_tasks`), arizachiga
     xabar. Admin: `/earn` — vazifalar ro'yxati, o'chirish/yoqish (`dipt:`).
     To'lovni (99 USDT) admin qo'lda oladi.
283. **Guruh sahifasi: equity boshida, juftliklar faqat o'z statistikasida.**
     `pageRender`: equity grafigi Spot/Futures tugmalaridan keyin birinchi
     turadi (ochiq va o'z sahifasida). Ochiq (reyting orqali ochilgan) sahifada
     juftliklar yo'q — `api_group` `syms` ni faqat egasiga beradi. O'z
     statistikasida (`perHtml`) "Juftliklar · N" tugmasi — bosilsa ro'yxat
     ochiladi/yopiladi (`togPairs`, `g.showPairs`).
284. **Oq effektlar kamaytirildi, urg'u shaffof shishada.** `--glass` oq
     gradientlari ~2 baravar past (.06/.018/.01), asos .30; `.glass` hoshiyasi
     .13, yuqori chiziq .16; frosted kartalar: `brightness(1.12)` olib
     tashlandi (`saturate(1.15)` qoldi), oq tus .012, chetdagi nurlar
     yengilroq; `::after` yaltirashi .045; tumanlik `.neb.a` .22.
285. **Earn'ga joylashtirish — 1 oylik** (`config.DIP_PLACE_DAYS`, 30).
     `dip_tasks.expires_at`; admin tasdiqlaganda `now()+30 kun`. Muddati
     o'tgan vazifa Earn ro'yxatida ko'rinmaydi va DIP bermaydi
     (`dip_tasks_for`, `dip_task_get().expired`). Ilova: "99 USDT · 1 oy",
     4-band "1 oy davomida ko'rinadi"; adminga "99 USDT / 30 kun", `/earn` da
     "dd.mm.yyyy gacha" va ⌛️; arizachiga "30 kunga joylashtirildi".
286. **Dip Funded — asl logotip, shaffof shisha uslubida.** `dfLogo(z)`:
     delta-prop `templates/base.html` dagi logo-mark yo'li (uchburchak,
     ichi o'yilgan), to'ldirish — oq gradient .42→.04, chiziq — oqdan lime'ga
     o'tuvchi shaffof gradient. Ishlatiladi: bosh sahifadagi Dip Funded
     kartasi (52px, avvalgi ⚡ o'rniga), Dip Funded sahifasi sarlavhasi
     (`dfHead`), Depozit oynasidagi Dip Funded bloki.
287. **Taklif sahifasi bitta ekranga sig'adi; bosh sahifa pasti menyu ostida
     qolmaydi.** DIP karta ixcham: balandlik 168px (avval 4/5 nisbat),
     "DIP Token" bir qatorda 24px, balans 32px, "1000 DIP = $10" o'ng pastda,
     tanga 28px; chiqarish bloki va izoh ixchamroq. `body` pastki joyi
     110 → 150px (o'rtadagi DIP tanga menyudan 38px yuqori chiqadi — oxirgi
     karta uning ostida qolardi); `.page` pastki joyi 40px (u yerda menyu yo'q).
288. **iPhone'da bosh sahifa pasti hali menyu ostida edi** — pastki xavfsiz
     zona (~34px) hisobga olinmagan. `body` pastki joyi `calc(168px +
     max(env(safe-area-inset-bottom), var(--bot)))`; `--bot` init'da Telegram
     `safeAreaInset.bottom + contentSafeAreaInset.bottom` dan (Telegram iOS
     webview'da `env()` 0 bo'lishi mumkin).
289. **Signal terminali + menyu aylantirganda yashirinadi.**
     *Terminal:* signal kartasining sarlavhasi yoki kichik grafigi bosilsa
     `openTerm(id)` — o'z SVG shamli grafigi (kutubxonasiz, `termSvg`),
     taymfreym tugmalari (1m…1d; `tf` amali → `db.set_chart_tf`, signal
     `chart_tf` saqlanadi), chiziqlar: kirish (PENDING bo'lsa suriladi), SL,
     TP1..N (urilganlari ✓, surilmaydi), kutilayotgan limitlar. Chiziqni
     barmoq bilan surish (`termBind`, pointer events, `touch-action:none`) →
     "eski → yangi" paneli → Saqlash: `sl` / `tps` (ro'yxatdagi shu TP
     almashtiriladi) / `entry` / yangi `limmv` (`db.move_pending_add`,
     `addlim_check`, guruhga "↕️ qo'shimcha limit a → b"). Shamlar: `POST
     /api/app/candles` (egasi; 160 sham, 30s kesh, `adds`). Terminal ochiq
     bo'lsa narx 15 soniyada yangilanadi.
     *Menyu:* pastga aylantirganda `.nav.hid` (tanga bilan birga yashirinadi),
     yuqoriga — qaytadi; sahifa oxirida yashirin. iPhone'da oxirgi karta
     (Dip Funded) menyu ostida qolardi (288 yetmadi).
290. **Terminal grafigi suriladi va kattalashadi; narx chetga yopishmaydi.**
     Ko'rinish oynasi `termWin(g)`: `g.vn` (ko'rinadigan shamlar, 15…n+30%,
     boshida ≤80), `g.off` (o'ngdan siljish; boshida −18% — o'ngda bo'sh
     joy). Chiziqdan tashqarida barmoq bilan gorizontal surish — tarix
     (`g.pan`), ikki barmoq — pinch zoom (`g.pinch`), kompyuterda g'ildirak,
     ikki marta bosish — boshlang'ich holat. Narx shkalasi faqat ko'rinadigan
     shamlar + chiziqlar bo'yicha. Shamlar `clipPath` ichida, o'q yozuvlari va
     chiziqlar ustida. Surishda faqat SVG ichi qayta chiziladi (`termRedraw`).
291. **Terminal: vaqt va narx o'qlari bilan siqish/yoyish.** Grafik ostida
     vaqt o'qi (`TER.AX`=24px, vaqt/sana yozuvlari): uni chapga sursangiz
     shamlar siqiladi (ko'proq sham), o'ngga — yoyiladi (`g.tz`). O'ngdagi
     narx o'qini yuqori/pastga surish — vertikal masshtab (`g.ys`,
     0.2…8; `termScale` markaz atrofida). Ikki marta bosish hammasini tiklaydi.
292. **iPhone: bosh sahifa oxiri (Dip Funded) — 3-urinish.** Loglar bo'yicha
     yangi versiya ochilgan, lekin karta baribir menyu ostida edi. Ehtimoliy
     sabab: `body{overflow-x:hidden}` iOS WebKit'da body'ni ichki aylantiriladigan
     blokka aylantiradi — u yerda pastki padding e'tiborsiz qoladi va window
     `scroll` kelmaydi (288/289 ishlamagan). Endi: `overflow-x:clip` (blok
     yaratmaydi); har bir bo'lim oxiriga haqiqiy bo'sh element `.endsp`
     (150px + xavfsiz zona); menyuni yashirish `document` darajasida
     `capture` bilan istalgan aylantiruvchidan (`#page`, slayder, sheet
     bundan mustasno) va `max(scrollY, scrollingElement, body).scrollTop`.
293. **Admin panelda "📣 Earn vazifalari"** (`adm:earn`, `/earn` ham shu
     ko'rinish): ro'yxat (🟢/⚪️/⌛️, mukofot, necha kishi, tekshiriladimi,
     muddat), o'chirish/yoqish (`dipt:` — panelning o'zi yangilanadi),
     "➕ Vazifa qo'shish": turi (Kanal/Guruh/Bot/Havola, `adm:earnk:`) →
     havola matn bilan (`AWAITING_EARN`, `handle_earn_input`: kanal/guruhda
     `get_chat` nomi va botning adminligi — admin bo'lsa obuna tekshiriladi,
     bo'lmasa ogohlantirish) → mukofot +5/+10/+20/+50 (`adm:earnr:`) →
     muddat 7/30/90 kun yoki muddatsiz (`adm:earnd:`) → `db.dip_task_add`.
     Holat `ctx.user_data["earn_new"]` da.
294. **Earn vazifalari: avatar va izoh.** `dip_tasks.logo/logo_at/note`.
     Avatar avtomatik (`refresh_task_logo`): kanal/guruh/bot — Telegram
     `get_chat(chat_id yoki @username).photo`; sayt — `_site_icon`
     (apple-touch-icon / icon / og:image, bo'lmasa /favicon.ico; SVG
     o'tkaziladi), 128px PNG. Vazifa qo'shilganda darhol + `dip_task_logo_job`
     (30 daqiqada, sutkada bir yangilanadi). Veb `GET /tl/<id>.png`. Izoh:
     admin panelda havoladan keyin "✍️ izoh" bosqichi (yoki "⏭ Izohsiz"),
     mavjud vazifalarga "✍️ Izoh #id" (`adm:earnn:`; «-» — o'chirish).
     Ilovada izoh sarlavha ostida (3 qatorgacha); izoh bo'lmasa turiga
     qarab standart matn (`earn_def_*`). Sayt nomi "https://" siz.
295. Earn'dagi "O'z kanalingizni joylashtirish" tugmasi va oynasi →
     **"Hamkor bo'lish"** (ru "Стать партнёром", en "Become a partner"),
     belgisi `users`.
296. **Terminal: chiziqlar grafikdan chiqib ketmaydi + BUY/SELL tugmalari.**
     Sabab: `.eq svg{overflow:visible}` qoidasi terminal SVG'siga ham
     ta'sir qilardi — chiziqlar va narx yorlig'i grafik ostidagi bloklar
     ustiga chizilardi. `#tsvg{overflow:hidden!important}`; ko'rinish
     oynasidan tashqaridagi chiziqlar chetda "▲/▼ SL 99,000" yorlig'i
     bilan (bir chetda bir nechta bo'lsa ketma-ket teriladi, surish ham
     shu joydan boshlanadi); narx yorlig'i ham chetga qisiladi.
     Grafik ostida `termActs`: **BUY · Qo'shish** (`askAdd`, faqat
     qo'shish mumkin bo'lsa) va **SELL · Yopish** (`sellSheet`: 25/50/75% —
     `pc`, "Yopish · 100%" — `close`); ikkinchi qator: BE, Stop, TP (yoki
     TP/SL), Hajm, Limitlar ✕. PENDING signalda — kirishni o'zgartirish va
     bekor qilish. Amaldan keyin `load()` terminalni ham yangilaydi.
297. **Terminalda birjadagidek pozitsiya kartasi** (`termInfo`, Dip Funded
     mobil `m-card` uslubida). `/api/app/open` endi `unreal` (ochiq qism %,
     leverajli) va `real` (qisman yopilgan qism %) ham qaytaradi. Karta:
     Unrealized PnL (USDT) katta + ROE %; 3 ustunli to'r — Marja (alloc),
     Pozitsiya hajmi (alloc×lev), Miqdor, Kirish/O'rtacha kirish, Mark narx,
     Likvidatsiya (taxminiy: entry×(1∓1/lev), faqat futures), Stop, keyingi
     TP (n/N), R:R, SL'da / keyingi TP'da natija ($ yoki %), Yopilgan qism,
     Realized PnL, Jami natija, Ochilgan. Summa kiritilmagan bo'lsa natijalar
     % da va izoh. Karta grafik ostida, BUY/SELL undan keyin.
298. **Pozitsiya kartasi — Dip Funded mobil kartasi bilan bir xil ko'rinishda.**
     Tanga belgilari Dip Funded'dan nusxa: `static/coins/*.svg` (115 ta,
     CC0/MIT — `static/coins/LICENSE.md`), `GET /coins/<c>.svg`, ro'yxat
     sahifaga `__COINS__` bilan; `coinIc(sym)` (USDT/USDC/USD qo'shimchasiz,
     bo'lmasa harf). Karta: yorliqlar **Pozitsiya (1) | Buyurtmalar (N)**
     (kutilayotgan limit kirish va qo'shimcha limitlar, "Bekor qilish");
     sarlavha — tanga + SYMBOL + "Futures 10x"/"Spot" + yo'nalish; P&L (USDT) /
     ROI; 6 maydon: Hajm (USDT, joriy qiymat), Miqdor, Kirish narxi, Joriy
     narx, Stop, TP; karta ichida **TP/SL** (`tpslSheet`: SL, TP, BE) ·
     **Batafsil ▾** (marja, pozitsiya hajmi, likvidatsiya, R:R, SL'da/TP'da,
     yopilgan qism, realized, jami, ochilgan) · **Yopish** (`sellSheet`).
     Pastda BUY/SELL qoldi (BE/Stop/TP qatori kartaga ko'chdi).
299. **Kanal/guruh vazifalarida bot ADMIN bo'lishi shart — DIP faqat
     tekshirilgan obunaga.** `resolve_task_chat(bot, target)` → (chat_id,
     nom, 'ok'|'not_admin'|'not_found'); chat_id faqat bot admin bo'lsa.
     Admin panel: admin bo'lmasa vazifa yaratilmaydi ("Botni admin qiling va
     havolani qayta yuboring", havola qayta kutiladi). Ariza tasdig'i: admin
     bo'lmasa ogohlantirish (alert), ariza 'new' qoladi — admin qilib qayta
     bosish mumkin. `_app_diptask`: kanal/guruh vazifasida chat_id yo'q bo'lsa
     shu zahoti qayta tekshiradi, baribir yo'q bo'lsa DIP berilmaydi.
     `verify_tasks_job` (10 daqiqada, ishga tushganda 30s) — keyinroq admin
     qilingan kanallarni avtomatik "tekshiriladi" qiladi. Bot/havola
     vazifalari tekshiruvsiz qoladi.
300. **To'plam: Earn qayta tekshiruvi, hamkorlar, natijani ulashish, signal
     tarixi, zaxira.**
     *(1) Earn:* `dip_task_done.checks/revoked_at`; `earn_recheck_job`
     (soatda) obunani 3 va 7 kundan keyin qayta tekshiradi — chiqib ketgan
     bo'lsa `earn_revoke` (ledger reason='task_revoke', bir marta) va
     foydalanuvchiga xabar; Telegram xatosida hech narsa qilinmaydi. Ilova
     matni: "3, 7 kundan keyin qayta tekshiriladi".
     *(3) Hamkorlar* (ariza orqali joylashganlar, `dip_tasks.app_id`):
     `partner_job` (6 soatda) — tugashidan 3 kun oldin eslatma + "🔁
     Uzaytirish" (`dipext:` → adminlarga so'rov → "✅ +30 kun" `dipextok:`
     → `dip_task_extend`, hamkorga xabar); haftalik hisobot (7 kunda
     qo'shilganlar, jami tekshirilgan). `remind_sent`, `report_at`.
     *(4) Ulashish:* terminal kartasida "Ulashish" → `share` amali
     (`_app_sigshare`): `card.pnl_card` jonli narx bilan → JPEG
     `share_images` (30 kun) → `GET /sc/<key>.jpg` → InlineQueryResultPhoto
     (matn `share.caption`, tugma "🚀 Botni ochish" — ulashuvchining taklif
     havolasi) → `save_prepared_inline_message` → `tg.shareMessage`
     (referal ulashishdek).
     *(5) Tarix:* `signal_events` — `notify_group`, `poll_job` hodisalari va
     `send_close_result` matni (teglarsiz) yoziladi; `POST /api/app/sighist`;
     terminalda "Tarix" yorlig'i (yaratildi/ochildi + hodisalar, yangisi
     tepada). Eski signallarda faqat yaratildi/ochildi.
     *(10) Zaxira:* `backup_job` har kuni 03:17 (Toshkent) — DIP jadvallari,
     takliflar, foydalanuvchilar JSON.gz hujjat adminlarga; admin panel
     "💎 DIP jurnali" (`adm:diplog`): berilgan/chiqarilgan/qaytarilgan, jami
     balans, oxirgi 30 harakat, "📦 Zaxirani hozir yuborish".

## 301. Ulashish kartasi — ochiq pozitsiya (Unrealized PnL)
- `card.open_card(...)` (1080x1420): "● OCHIQ POZITSIYA" yorlig'i, LONG/SHORT·leveraj·tf chiplari, "UNREALIZED PNL · ROI" katta % va $ summa, shisha panelda shamli grafik (signal `chart_tf`, 70 sham) + TP/SL/IN chiziqlari, narxlar qatori (Kirish/Joriy/SL/TP), pastda avatar, @user, QR va taklif kodi.
- Yorliqlar panel ichida, o'ng tomonda; bir-biriga tegmasligi uchun 38px oraliq bilan suriladi. `_chip` foni alohida RGBA qatlamda (shaffoflik saqlanadi).
- `_app_sigshare` endi `pnl_card` (yopilgan savdo) o'rniga `open_card` chaqiradi; shamlar provayderdan olinadi (xato bo'lsa grafiksiz chiziladi). `share.caption` — "ochiq pozitsiya, unrealized {pnl}%".
- i18n: `card.open`, `card.upnl`, `card.mark`.

## 302. Ulashish kartasi: kichikroq shriftlar + bot logosi
- `open_card` shriftlari ~15% kichraytirildi (juftlik 58, % 124, $ 34, narxlar 28, yorliqlar 19).
- Tepada "TRADE CONTROLLER" oldida bot logosi (60px doira): `open_card(..., bot_logo=bytes)`. `bot._bot_logo(bot)` botning profil rasmini `get_user_profile_photos(bot.id)` orqali oladi, xotirada 6 soat saqlaydi; rasm yo'q bo'lsa logo chizilmaydi.
- Pastdagi ajratuvchi chiziq shaffof oq o'rniga to'q rang (#26262B) — RGBA rasmda alfa aralashmay oq chiqayotgan edi.
- 302b: foydalanuvchi "logo ko'rinmadi" — `_bot_logo` endi ikki yo'l bilan oladi (`getUserProfilePhotos(bot.id)`, so'ng `getChat(bot.id).photo.big_file_id`), natijani logga yozadi ("Bot logosi: N bayt / topilmadi"), topilmasa 10 daqiqa keshlaydi. Rasm baribir bo'lmasa karta `card._tc_mark` — lime doira ichida "TC" — chizadi, ya'ni logo joyi hech qachon bo'sh qolmaydi.
- 302c: "shamlarni chetga tiqib qo'yma" — shamlar grafik kengligining 80% iga joylashadi (`cx1`), o'ngda bo'sh joy; joriy narx nuqtasi oxirgi sham yonida, undan yorliqlargacha punktir narx chizig'i.

## 303. DIP token belgisi — Dip Funded logosi
- Foydalanuvchi: "Diptoken logosini Dipfunded logosiga mosla. Chunki u dipfundedning tokeni."
- `webapp.html`: `dipCoinFace()` (nav'dagi kumush tanga) va `dipCoin()` (DIP kartasi) ichidagi "D" harfi o'rniga Dip Funded uchburchagi (`dfLogo` bilan bir xil path, evenodd teshik bilan), `<g transform>` orqali 40x40 ga sig'dirilgan. Rang `currentColor`.
- 303b: "logo tanga o'rtasiga, kichik bo'lib pastga osilib qolgan" — uchburchak endi aylana markazi (553,552) bo'yicha joylashtiriladi (bbox markazi emas — uchburchakda u pastga og'diradi). Nav tangada svg 40px, scale .058; DIP kartasida scale .035 (ichki halqaga sig'adi).

## 304. Taklif posti rasmi — yangi uslub
- Foydalanuvchi: "Taklif kartasini ham o'zgartiraylik odamni jalb qiladigan. Ranglarini ham yangi dizaynga ko'chir."
- `static/invite.jpg` (1280x800) qayta chizildi: fon #050506, aksent lime #C2F23A (eski yashil o'rniga), "TC" belgisi + TRADE CONTROLLER, sarlavha "Signallaringiz natijasi — avtomatik.", 3 ta afzallik, shisha karta "Do'stingizni taklif qiling · +5 DIP · 1000 DIP = $10" (tanga ichida Dip Funded uchburchagi), lime "Botni ochish →" tugmasi; o'ngda joriy ilovaning 3 ta skrinshoti (Signallar, Bosh, Taklif), markaziy telefon ortida lime nur.
- Telegram rasmni URL bo'yicha keshlaydi, shuning uchun `_app_refshare` dagi URL `invite.jpg?v=2` qilindi.
- `ref.share_caption` ga "💎 Taklif uchun DIP token — Dip Funded tokeni" qatori (uz/ru/en).
- Rasmdagi "+5 DIP" qattiq yozilgan: `DIP_PER_REF` o'zgarsa rasmni ham yangilash kerak.

## 305. Yopilish xabari — bitta yangi karta (albom yo'q)
- Foydalanuvchi: "yopilgan xabar kartasi ham hozirgi yangilangan kartaga o'zgartir. Ikkita albom o'rniga hozirgi yuborilsin."
- `card.open_card(..., closed=True, r_multiple=...)`: chip "● YOPILGAN SAVDO", sarlavha `card.pnl` ("YAKUNIY PNL · ROI"), narxlar qatorida "Chiqish narxi", % ostida "$ · +1.31R".
- `bot._card_candles(sig, closed)` — umumiy shamlar yordamchisi (ochiq karta ham shundan foydalanadi). Yopilganda TF savdo davri ≤50 shamga sig'adigan eng kichigi (5m/15m/1h/4h/1d), oyna yopilish vaqti + 2 shamda tugaydi.
- `build_pnl_card(..., bot=)` endi `open_card(closed=True)` chiqaradi (eski `card.pnl_card` ishlatilmaydi, lekin o'chirilmadi); `/card` buyrug'i ham yangi karta beradi.
- `send_close_result`: `send_media_group` yo'q — BITTA `send_photo` (yangi karta + matn). Karta chiqmasa — eski `chart.signal_chart`, u ham bo'lmasa oddiy matn.
- Sinov: `test_305.py` 5/5 (albom yo'q, bitta rasm, 15m shamlar, PNG, kartasiz — grafik).

## 306. Yopilgan savdo — ilova ichida natija kartasi
- Foydalanuvchi: "yopilgan signallar ustiga bosilsa natijaga olib o'tmayabti. Shaxsiy jurnalda. Yoki ilova ichida ochiladigan qilish kerak yoki kartaga olib o'tadigan."
- Sabab: shaxsiy jurnalda natija DM'ga ketadi, `post_url` None — `openLink('')` hech narsa qilmasdi.
- `webapp.html`: `.trow` endi `openTrade(id, url, mine)`. Egasi (`d.mine`) — sheet: yuklanish skeleti → natija kartasi rasmi + "Ulashish" (`tg.shareMessage`, bo'lmasa `refShareUrl`) + post bo'lsa "Postni ochish". Begona — avvalgidek postga (bo'lsa).
- Yangi signal amali `rcard` (`webapp.ACTIONS`; web `_can` — egasi/admin). Bot `_app_exec` uni status tekshiruvidan OLDIN ushlaydi → `_app_rcard`: `can_manage`, `build_pnl_card(ref_uid=uid)` (305 yangi karta), JPEG `share_images` → `/sc/<key>.jpg`, `save_prepared_inline_message` (matn `share.caption_closed`, tugma `share.btn`). Javob `{"img","id","link"}`.
- Tarjimalar: `rc_share`, `rc_post` (webapp T), `share.caption_closed` (i18n).
- Sinov: `test_305.py` 9/9 (rcard: rasm, JPEG, matn, begonaga yo'q), brauzerda sheet ochildi (rc_sheet.png).

## 307. Xavfsizlik ko'rigi, eski kod tozalash, xarajatni kamaytirish
Foydalanuvchi: "xavfsizlik tomonlarini ko'rib chiq keraksiz narsalarni va eski ishlatilmaydigan kodlarni tozala. harajatni kamaytirish yo'llarini top va tuzat".

**O'lchov (Railway, 7 kun):** bot ~0.02 vCPU / 276 MB, web ~0 vCPU / 141 MB, Postgres 166 MB, disk 0.31 GB. Asosiy xarajat — RAM; CPU juda kichik.

**Xavfsizlik (tekshirildi, tartibda):** barcha `/api/app/*` endpointlari initData imzosi (HMAC, 24 soat) + `_can` (egasi/admin) bilan; ommaviy ma'lumotlar `public_workspace` orqali. Dip Funded `/api/tc/dip/credit` — `X-Api-Key` (compare_digest) + idempotent `ref`. Repoda kalit/token yo'q (`.env.example` faqat). Kunlik zaxirada `settings` (telethon sessiyasi) YO'Q. httpx loglari WARNING (URL'dagi bot tokeni logga tushmaydi). webapp'da foydalanuvchi matnlari `esc()` orqali.
- **Tuzatildi:** `api_act` da cheklov yo'q edi — `webapp._act_allowed`: har odamga 60 s da 30 ta amal, oshsa 429 (navbatni to'ldirib, bot jarayonida rasm chizdirib band qilishdan himoya).

**Eski kod o'chirildi (−491 qator):** `card.pnl_card` + `_glow` va ular uchungina bo'lgan konstantalar (305 dan beri ishlatilmaydi); `cmd_dip_tasks` ichidagi `return` dan keyingi o'lik blok; `tournament.compute` (o'rami); `chart.TF_LABELS`, `dipfunded.TOUR_ACCOUNT`; i18n'dan 82 ta ishlatilmaydigan kalit (asosan eski HTML sahifalarning `w.*`, 273 dan beri ilovaga yo'naltiriladi; `card.subtitle`, `card.r`, `menu.*`, `df.tour_*`); webapp T'dan 14 ta (`t_upnl`, `t_mark`, `goto_bot` ...) × 3 til. Dinamik kalit prefikslari (`df.fmt_`, `df.st_`, `help.`, `lang.name_`, `public.`, `earn_def_`) hisobga olingan.

**Xarajat / yuk:**
- `apscheduler` logi WARNING — `app_action_job` (2 s) har ishga tushishda 2 qator yozardi (daqiqasiga ~60+).
- Twelve Data (bepul: 8 so'rov/daqiqa) doim limitda edi: `news_live_job` forex/aksiya grafigini har 4 s da qayta so'rardi. Endi: kripto bo'lmagan jonli hodisa 45 s da bir (oyna tugagach darhol — yakuniy natija yo'qolmaydi, `_LIVE_AT`); `forex.time_series` 20 s kesh (bir xil oyna); 429 (status yoki JSON `code`) dan keyin 60 s hech narsa so'ralmaydi (`_hit_limit`), narx shu paytda 2 daqiqalik keshdan.
- MEXC fyuchers 4xx ("ma'lumot yo'q") logi juftlik bo'yicha soatiga bir marta.
- `db.housekeeping`: `app_actions` dan 14 kundan eski bajarilgan qatorlar o'chiriladi (jadval cheksiz o'sardi). `share_images` 30 kunlik tozalash avvaldan bor.
- Sinov: `test_307.py` 8/8; qolganlari — test_app 44, test_term 18, test_earn 16, test_adm_earn 14, test_adm299 7, test_dipout 27, test_300 17, test_305 9, test_tracker ✅.
- **307b:** deploydan keyin ham Twelve Data har ~70 s da 429 qaytardi — kunlik kvota (~800) tugagan edi. Asosiy iste'molchi `poll_job`: har faol forex/aksiya signali uchun har 45 s da `klines` (bitta signal ≈ 1900 so'rov/kun). Endi `tracker.process` forex/aksiya signalini `config.TD_POLL_SECONDS` (standart 300 s) da bir tekshiradi; oxirgi urinish xotirada (`_td_tried`) — `last_checked_ms` bo'sh javobda (dam olish kuni, limit) siljimagani uchun unga tayanib bo'lmaydi. Birinchi tekshiruv va eski signal (backfill) kutmaydi. Shamlar `last_checked_ms` dan o'qilgani uchun hech bir sham yo'qolmaydi — TP/SL faqat ≤5 daqiqa kechroq xabar qilinadi. Sinov: `test_307b.py` 4/4, test_tracker ✅.

## 308. Twelve Data butunlay olib tashlandi — hamma narx MEXC'dan
- Foydalanuvchi: "twelve data kerakmas mexcdan olyabmizku. O'chirib tashla". (307/307b dagi Twelve Data keshi, 429-pauza, forex 5 daqiqalik tekshiruv va yangilikdagi 45 s cheklov ham shu bilan keraksiz bo'lib o'chirildi.)
- O'chirildi: `forex.py`, `stocks.py`, `config.TWELVE_DATA_API_KEY` (+ `.env.example`, README), `TD_POLL_SECONDS`, `tracker._td_tried`, `bot._LIVE_AT`. `resolve_symbol` endi faqat MEXC: kripto → metall (GOLD/XAUT, SILVER) → aksiya tokeni (AAPL→AAPLONUSDT) → `resolve(probe=True)`. `NEWS_MARKETS` faqat `crypto`.
- Haqiqiy forex juftliklari (EURUSD, GBPJPY ...) endi TANILMAYDI — MEXC'da yo'q.
- Eski yozuvlar: `tracker.provider("forex"/"stock")` → `_offline` (bo'sh shamlar, narx None — tarmoqqa chiqmaydi); `tracker.process` bunday signalni darhol o'tkazib yuboradi. Tarix/statistika (`market` ustuni, 💱/📈 belgilari) o'zgarmaydi.
- Ko'chirish: `bot.migrate_td_signals` (ishga tushgandan 40 s keyin, bir marta) ochiq forex/aksiya signallarini MEXC ekvivalentiga o'tkazadi — `db.move_signal_to_mexc` (symbol + `market='crypto'`, `last_checked_ms` saqlanadi → kuzatuv shu joydan MEXC shamlari bilan davom etadi). Forex faqat metall bo'lsa, aksiya — metall yoki aksiya tokeni; `resolve(probe=True)` ATAYLAB ishlatilmaydi (EURUSD tasodifiy tokenga bog'lanmasin). O'tkazilmaganlar adminlarga ro'yxat bilan ("qo'lda yoping").
- Railway'dagi `TWELVE_DATA_API_KEY` o'zgaruvchisi endi o'qilmaydi — o'chirib qo'yish mumkin (zararsiz).
- Sinov: `test_308.py` 11/11; test_307 (qolgan qismi) 3/3; test_app 44, test_term 18, test_earn 16, test_adm_earn 14, test_adm299 7, test_dipout 27, test_300 17, test_305 9, test_tracker ✅.

## 309. Likvidatsiya narxi grafikda
- Foydalanuvchi: "likvidatsiya narxini ham chartda ko'rsat".
- Formula avvalgidek `parsing.liq_price` (izolyatsiyalangan, soddalashtirilgan): LONG entry·(1−1/x), SHORT entry·(1+1/x); faqat leveraj > 1.
- Terminal (`webapp.html` `termLines`): `{k:'liq', c:'#ff9f43', lb:'LIQ', dr:false, ns:true}` — surilmaydi; `ns` — `termScale` uni hisobga olmaydi (aks holda 10x da shamlar siqilib ketardi). Oynadan tashqarida bo'lsa mavjud mexanizm bilan chetda "▲/▼ LIQ narx" yorlig'i; siqilganda/surilganda nuqtali to'q sariq chiziq.
- Ulashish/natija kartasi (`card.open_card(..., liq=)`): LIQ masshtabga kirmaydi; panel ichida bo'lsa nuqtali chiziq, tashqarida — yorliq chetga mahkamlanadi ("▲/▼ LIQ"). Bot `_app_sigshare` va `build_pnl_card` `liq` ni uzatadi.
- Yorliqlar pastdan sig'masa endi FAQAT keraklilari yuqoriga suriladi (avval hammasi surilib, TP yorlig'i chizig'idan uzoqlashardi).

## 310. Dip Funded hisoblarini ilova ichida boshqarish + savdo terminali
- Foydalanuvchi: "dip hisoblarini boshqarish va terminal ham bot ichidagi tizimda bo'lsin. odamlar botdan chiqmay o'z hisoblarini boshqarishsin".
- Dip Funded API (delta-prop `tcapi.py`) allaqachon: `/accounts/<id>` (holat), `/buy` (symbol, amount USDT, limit?, sl?, tp?), `/sell` (fraction 0..1), `/protect` (sl/tp; kalit yo'q — o'zgarmaydi, null — olib tashlash), `/cancel`, `/modify` (limit/sl/tp). Spot uslubida (faqat BUY/SELL). Javob — yangilangan `state` + `prices` (juftlik → narx, kalitlar "BTC", "AAPLON").
- Bot: `_df_state_json(data, lang)` (dfone va savdo uchun umumiy: pozitsiyalar qty/avg/SL/TP, buyurtmalar SL/TP bilan, so'nggi 10 savdo, narxlar); yangi WS amali `dftrade` → `_app_dftrade` (op: buy|sell|protect|cancel|modify). Huquqni Dip Funded tekshiradi (hisob shu tg_id'gamikan). Xato: `ApiError.text` (DF tarjima qilgan matn) foydalanuvchiga; `NotLinked` → `not_linked`.
- Web: `dftrade` `WS_ACTIONS` da; `_ws_act` args'ni tozalaydi (op ro'yxati, acc/order_id int, symbol `^[A-Z0-9]{1,15}$`, son maydonlar >0 va chekli, "" → None). `/api/app/dfcandles` {sym, tf} — MEXC shamlari (`BTC` → `BTCUSDT`), 30 s kesh (`_CANDLES`), faqat initData.
- Ilova: signal terminali Dip Funded rejimida qayta ishlatiladi (`S.page.df={acc,sym}`): `termItem`→`dfItem`, `termLines`→`dfLines` (o'rtacha narx — surilmaydi; SL/TP — surib `protect`; limit buyurtma `o<ID>` — surib `modify`), `termLoad` → `dfcandles`, `termSave` → `dfSave`, `termRender` → `dfTermRender`. Sahifa: juftlik tanlash (`dfPick`, qidiruv, pozitsiyalar tepada), pozitsiyalar chiplari, TF, grafik, BUY (market/limit, summa + 10/25/50/100% bo'sh mablag'dan, SL/TP ixtiyoriy), SELL (25/50/75/100%), pozitsiya kartasi + TP/SL oynasi, limit buyurtmalar (✕ bekor), equity/bo'sh, kunlik/maks. zarar chiziqlari, so'nggi savdolar. Holat 12 s da yangilanadi (`dfRefresh`). Hisob sahifasida "Savdo terminali" tugmasi (sayt havolasi o'rniga) va pozitsiyalar bosiladigan.
- Tarjimalar (webapp T): `df_avg, df_market, df_limit_p, df_amount, df_sl_opt, df_tp_opt, df_qty, df_tpsl_hint, df_pick, df_pos1, df_mark, df_value, df_no_pos, df_trades`.
- Sinov: `test_310.py` 14/14 (bot chaqiruvlari, xatolar, web validatsiya); brauzerda to'liq oqim (BUY limit+SL, TP/SL, SELL 50%, juftlik tanlash, limitni surish) — `t_df.py`.

## 311. News Trade: "Do'stlarga yuborish" — taklif havolasi bilan (referal kabi)
- Foydalanuvchi: "newstradedagi do'stlarga yuborish tugmasini referal yuborgandek havolali yuborish qilaylik".
- Kanal tugmasi hamma uchun bir xil — shuning uchun endi botga olib boradi: `_share_button` → `https://t.me/<bot>?start=nws_<post_id>` (`BOT_USERNAME` `post_init` da `get_me` dan; bo'lmasa eski `t.me/share/url?url=<post>`). Yangi postlar va jonli (20 daqiqa) yangilanayotganlari yangi tugmani oladi; eski postlar o'zgarmaydi.
- `cmd_start` `nws_` → `_news_share`: bosgan odamga postning NUSXASI (`copy_message` — rasm va matn bilan) + tugmalar: "🚀 Botni ochish" (UNING taklif havolasi, `referral_token`) va "↗️ Do'stlarga yuborish" (`t.me/share/url?url=<taklif havolasi>&text=<post havolasi + bot tavsifi>`). Keyin yo'riqnoma (`nws.share_hint`): uzating yoki tugmani bosing, har kirgan uchun +DIP. Post topilmasa — havolali matn + o'sha tugmalar.
- i18n: `nws.share_btn`, `nws.share_text`, `nws.share_hint`.
- Sinov: `test_311.py` 7/7.

## 312. Terminal grafigi: yorliqlar ustma-ust tushmaydi, ingichkaroq uslub
- Foydalanuvchi (XAUUSDT 100x skrinshoti, Kirish/SL/LIQ yorliqlari ustma-ust): "Limitlar bir-birini ustiga chiqib ko'rinmay qolyabti. Shriftini kichiklashtir va raqamlarni ham kichikroq qil. Liniyalarni ham ingichka va rangini detalini kamaytir."
- `termSvg`: chiziq o'z narxida, YORLIQ alohida (`ly`): narx bo'yicha saralanib kamida 15px oraliqqa suriladi, pastdan sig'masa yuqoriga; surilgan yorliq chiziqqa ingichka bog'lovchi bilan. Chetga mahkamlanganlar (oynadan tashqari) 16px qadam bilan; `termBind` hit-testi ham shu qadamga moslandi (9+16k).
- Uslub: yorliq shrifti 10→8.5 (600), balandligi 18→14, ramka .6; chiziq 1.2→.8, shaffoflik .62 (sudralayotgani 1.4/1); sudrash tutqichi 30×18→22×14; o'q raqamlari 9→8, narx yorlig'i 9.5→8.5 (14px).
- Signal terminali ham, Dip Funded terminali ham (bitta `termSvg`) shu bilan.
- 312b (ulashish/natija kartasi, `card.open_card`): foydalanuvchi "Yuborish kartasida ham shu muammo". Yorliq shrifti 19→16, balandligi 30→26, oraliq 34→30, ramka 1px; chiziqlar 2→1px va `_mix(col, .6)` (panel foniga aralashtirilgan bosiq rang — RGBA rasmda alfa aralashmaydi); surilgan yorliq chiziq uchiga ingichka bog'lovchi bilan; joriy narx punktiri ingichka.

## 313. Umumiy juftlik tanlash oynasi (belgi + narx + qidiruv) — hamma joyda
- Foydalanuvchi (Dip Funded "Choose a pair" skrinshoti): "aktiv qidirishda hamma joyda shunday bo'lsin".
- `webapp.html` `pairPick(o)` — {title, list:[[sym,price]], held, typed, loading, pick}: qidiruv (USDT qo'shimchasi va belgilar tashlanadi), tartib: ochiq pozitsiyalar → aniq moslik → boshlanishi → ro'yxat tartibi (hajm), 80 tagacha; `typed` — ro'yxatda yo'q nom "shu nom bilan" qatori (XAU, MRNA — serverda `resolve_symbol` MEXC metall/aksiya tokeniga aylantiradi). `dfPick` shunga o'tdi.
- "Yangi signal" formasi: juftlik matn maydoni o'rniga tanlash tugmasi (belgi + nom, yashirin `#ns_sym` — `nsKeep` o'zgarmagan) → `nsPick` — Spot bo'lsa spot, Futures bo'lsa fyuchers ro'yxati.
- `/api/app/pairs` {kind: spot|fut} → `exchange.price_list()` (`/api/v3/ticker/24hr`, faqat `valid_symbols`, narx>0) yoki `futures.price_list()` (`/api/v1/contract/ticker`, `_USDT`), 24 soatlik hajm bo'yicha, 60 s kesh (modulda), 2500 tagacha; ilovada `pairsGet` 60 s kesh.
- Tarjimalar: `pp_typed`, `pp_choose`. Sinov: `test_313.py` 2/2 (MEXC javobini o'qish), brauzer `t_pp.py` (qidiruv, typed, futures ro'yxati).

## 314. Dip Funded terminali: pozitsiya kartasi signal terminalidagidek
- Foydalanuvchi (signal terminali pozitsiya kartasi skrinshoti): "dipfundeddagi position bo'limi ham shunday ko'rinishda bo'lsin, ya'ni bot ichidagi".
- `webapp.html` `dfInfo(i,g,s)` — `termInfo` bilan bir xil klasslar (`ttabs`, `mcg`, `mcb`, `ordrow`, `hist`): yorliqlar Pozitsiya (1) | Buyurtmalar (n) | Tarix (`termTab`); belgi + juftlik + "Spot" + LONG; P&L (USDT) / ROI katta; 6 maydon (Hajm, Miqdor, Kirish narxi, Joriy narx, Stop, TP); tugmalar TP/SL · Batafsil ▾ (`termMore`: marja, hisobdagi ulush, bo'sh, equity, kunlik/maks. zarar qoldig'i) · Yopish (`dfSellSheet`). Buyurtmalar — "Bekor qilish"; Tarix — shu juftlik savdolari.
- Yuqorida bitta "BUY <juftlik>" tugmasi (SELL kartadagi "Yopish"ga ko'chdi); pastda kunlik/maks. zarar chiziqlari. Tarjimalar: `df_share`, `df_equity2`.

## 315. News Trade "Do'stlarga yuborish" — PnL kartasidek: post + tugma avtomatik (botga o'tmasdan)
- Foydalanuvchi: "do'stlarga yuborish umuman yoqmadi, botga olib o'tishi kerak emas, xuddi pnl kartasini ulashganimizda avtomatik post va tugma paydo bo'lishi kerak, referal havola bo'lishi shart emas". (311 dagi bot orqali oqim o'rniga.)
- Kanal postidagi tugmada `switch_inline_query`/`web_app` ishlamaydi, `shareMessage` faqat Mini App ichida — shuning uchun tugma Mini App'ni TO'G'RIDAN-TO'G'RI ochadi: `https://t.me/<bot>?startapp=nws_<post_id>` (bot chati ochilmaydi). Bu BotFather'da **Main Mini App** yoqilgan bo'lishini talab qiladi; `post_init` `getMe().has_main_web_app` ni o'qiydi (`MAIN_APP`), yo'q bo'lsa tugma eski `t.me/share/url?url=<post>`.
- Post ma'lumoti: `_add_share_button` tahrir javobidan rasm `file_id` + `caption_html` → `news_share` jadvali (msg_id PK, 60 kun) va `_NEWS_LIVE` (xotira); jonli tahrir (`_paced_media_edit`) faqat `_NEWS_LIVE` ni yangilaydi (har 4 s bazaga yozilmaydi).
- Ilova: `start_param` `nws_<id>` → `newsShare(id)`: "Ulashish tayyorlanmoqda…" → amal `newsshare` → `_app_newsshare`: `InlineQueryResultCachedPhoto` (post rasmi + matni) + "📰 News Trade'da ochish" (post havolasi), rasm bo'lmasa `InlineQueryResultArticle`; `save_prepared_inline_message` → `tg.shareMessage` → so'ng `tg.close()`. Xato bo'lsa `t.me/share/url` post havolasi bilan. Taklif havolasi YO'Q.
- 311 dagi `start=nws_` bot oqimi o'sha kunlardagi postlar tugmasi uchun qoldirildi.
- i18n: `nws.open_btn`; webapp T: `nws_prep`. Sinov: `test_315.py` 9/9, brauzer `t_nws.py` (start_param → shareMessage → close).

## 316. Terminal grafigi: kirishda unrealized, TP/SL da kutilayotgan natija, ramkasiz yorliqlar
- Foydalanuvchi: "chartda avg price o'rniga unreal profit chiqsin. TP da ham qancha kutilayotgan profit summasi ko'rinsin. Stopda ham. TP SL avg price yozuvlaridagi ramka kerak emas."
- Chiziq obyektiga ixtiyoriy maydonlar: `f(p)` — shu narxdagi natija matni (yorliq "TP1 3,300 · +$285.71"; sudralayotganda ham jonli qayta hisoblanadi), `np` — narx yozilmaydi, `tc` — matn rangi.
- Signal (`termLines`): ochiq pozitsiyada kirish yorlig'i = unrealized (`i.unreal` % → summa `alloc` bo'lsa $, aks holda %), yashil/qizil; TP/SL: (p/entry−1)·100·dir·lev·(1−filled) → $ (alloc) yoki %. PENDING va tegilgan TP — avvalgidek.
- Dip Funded (`dfLines`): kirish = `upnl` ($), TP/SL = (p−avg)·qty.
- Yorliq ramkasi (stroke) olib tashlandi — faqat yengil fon `rgba(10,10,12,.72)`.

## 317. Grafik qoidalari ikkala tizimda umumiy + kirish/chiqish belgilari
- Foydalanuvchi: "Dipfunded bo'limida ham asosiyda ham shunday bo'lsin. Kelajakdagi chart sozlamalari ikkisiga ham amal qilishini ta'minla." + "aynan qaysi nuqtada kirilgani va chiqilgani bo'yicha kichik belgilar bo'lsin. Ulashish kartasida ham".
- **UMUMIY QOIDA (majburiy):** grafik yorliqlari/chiziqlari/belgilari bo'yicha har qanday o'zgarish BOT ICHIDAGI ikkala terminalga (signal + Dip Funded — `webapp.html` `termSvg`, bitta kod) va ulashish/natija kartasiga (`card.py` `open_card`) birga qilinadi. **367 dan:** terminal grafigi — TradingView Lightweight Charts (`lwMount/lwData/lwLines/lwPos/lwDown`, `termSvg` endi faqat joy tutqich); chiziqlar modeli hamon `termLines` — yorliq/chiziq o'zgarishi o'sha yerda.
- ⚠️ Dip Funded SAYTIGA (whaleuzb/delta-prop) TEGILMAYDI. Foydalanuvchi: "to'xta, dipfunded saytiga tegma. Faqat bot ichidagini dedim." — saytdagi o'zgarish (6a2c440) revert qilindi (4ed7b6d), sayt avvalgi holatida.
- Joriy qoidalar: kirish yorlig'i = unrealized `+$51.80 · +2.66%` (yashil/qizil); TP/SL = `TP 108,000 · +$124.80` (surishda jonli); yorliqlar ramkasiz (yengil qorong'i fon, matn chiziq rangida); chiziqlar ingichka; bitimlar belgilari — xarid OQ ▲ (narx ostida), sotuv SARIQ ▼ #FFC83D (narx ustida), o'rtada qora nuqta (319: yashil/qizil shamlar bilan qo'shilib ko'rinmay qolardi).
- Ilova: `termMarks(i)` — signal: `opened` vaqtida `entry_first` (yo'q bo'lsa `entry`) narxida, LONG ▲ / SHORT ▼; Dip Funded: `S.dfs.trades` (`ts`, `price`, `side`) shu juftlik bo'yicha. Belgi — uchburchak + oq nuqta aniq narxda. `/api/app/open` elementiga `entry_first`; `_df_state_json` savdolariga `ts`.
- Karta: `open_card(..., marks=[(ms, narx, xaridmi)])` — `bot._card_marks(sig, closed)`: kirish (`opened_at`, `entry_first`) va yopilganda chiqish (`closed_at`, `exit_price`, teskari tomon). Karta yorliqlari ham ramkasiz.
- 318: foydalanuvchi "yopilgan kartada tp sl liquidation avg price shart emas. Faqat kirib chiqilgan joylari belgisi ko'rinsa yetadi." — `open_card(closed=True)`: daraja chiziqlari/yorliqlari (TP/SL/IN/LIQ) va joriy narx nuqtasi yo'q; masshtab faqat shamlar + kirish/chiqish narxlari; yorliq ustuni yo'q — shamlar panelning ~94% kengligida. Ochiq karta o'zgarmagan.
- 319: foydalanuvchi "belgilar rangi sham bilan bir xil bo'lib ko'rinmay qolyapti. oq va sariq ranglarni qo'y" — belgilar: xarid oq, sotuv sariq (#FFC83D), markazda qora nuqta belgi rangida halqa bilan; ilova terminallari va karta birga.

## 320. Grafik belgilari: qo'shimcha limitlar va qisman sotishlar
- Foydalanuvchi: "qo'shimcha limit tarixi ham belgilar bo'lsin, shuningdek bir qismi sotilsa ham o'sha narxga belgi qo'yilsin".
- Qo'shimcha limitlar: `signal_adds` (status FILLED, `filled_at`, `price`) — eski ma'lumot ham bor.
- Qisman sotishlar ilgari vaqt/narx bilan saqlanmasdi → yangi jadval `signal_fills` (signal_id, at, price, share, kind tp|manual). Yoziladi: `tracker.process` — TP tegishi (sham `close_ms`, TP narxi; TP hodisasiga `at_ms` qo'shildi), saqlash muvaffaqiyatli bo'lgandan keyin; `tracker.partial_close` — joriy narx, hozirgi vaqt. Faqat bundan keyingilar uchun.
- `db.signal_marks(sig_id)` → [{at, price, kind: add|fill}]. `/api/app/open` elementida `marks`; `termMarks` — add = kirish tomoni, fill = chiqish tomoni (LONG: kirish ▲ oq, chiqish ▼ sariq; SHORT teskari). Karta: `bot._card_marks` (endi async) shu belgilarni ham qo'shadi.
- Sinov: `test_320.py` 4/4; test_tracker ✅.

## 321. Wallet bo'limi (hozircha "Tez orada")
- Foydalanuvchi: "wallet bo'limini qo'shaylik, ichiga kirganda tez orada yozuvi chiqsin. bosh va signallar orasiga joylashtir".
- `TABS`/`nav()`: `wallet` Bosh va Signallar orasida (belgi `wallet`). Endi DIP tangasining chap va o'ng tomonida 3 tadan tugma — chap tugmalarni kengaytiruvchi `flex:1.5` qoidasi olib tashlandi (tanga o'rtada, tekshirildi).
- `walletView(v)` — sarlavha + shisha karta: hamyon belgisi, "Tez orada", qisqa izoh (`w_txt`). Tarjimalar: `wallet`, `w_soon`, `w_sub`, `w_txt`.

## 322. Ulashilgan kartaning yarmi kulrang chiqishi
- Foydalanuvchi (chatga ulashilgan MOVRUSDT kartasi, pastki qismi kulrang): "Rasm yari yo'q".
- Sabab: Telegram rasmni bizning `/sc/<key>.jpg` dan yuklaydi; oddiy (baseline) JPEG yuqoridan pastga chiziladi — yuklash sekin/uzilgan bo'lsa pastki qismi kulrang qoladi; `thumbnail_url` ham to'liq rasm edi (tez preview yo'q).
- `bot._share_store(img)` → (url, thumb_url): asosiy rasm progressiv JPEG (q86, optimize — butun karta darhol xira ko'rinib tiniqlashadi, ~140→112 KB) + 360px miniatyura (`<key>t`, ~22 KB) `thumbnail_url` uchun. `_app_sigshare` va `_app_rcard` shundan foydalanadi.

## 323. News Trade matnli postlarini ulashish
- Foydalanuvchi (ulashish oynasida faqat "📰 News Trade"): "matnli xabarlar bunaqa chiqib qolyapti".
- Sabab (loglar): post yuborilgach tugma qo'shuvchi `edit_message_reply_markup` kanal band paytida (jonli grafik tahrirlari, RetryAfter) `TimedOut` — tugma odatda baribir qo'shilardi, lekin `_news_share_save` ishlamay, ulashishda zaxira havola chiqardi.
- `_add_share_button(..., sent=sent)` (9 ta chaqiruv): ma'lumot TAHRIRDAN OLDIN yuborilgan xabardan saqlanadi; TimedOut/NetworkError'da 2 s dan keyin bir qayta urinish ("not modified" — birinchisi o'tgan, xato emas).
- `_app_newsshare` zaxirasi: ma'lumot yo'q bo'lsa — post havolasi katta link preview bilan (`LinkPreviewOptions(url, prefer_large_media, show_above_text)`); matn bor bo'lsa preview yo'q (takrorlanmasin).
- Sinov: `test_323.py` 4/4, `test_315.py` 9/9.

## 324. News Trade postlarida "MarketTwits" sarlavhasi olib tashlandi
- Foydalanuvchi: "markettwits so'zini olib tashlasa bo'ladimi? Xabarni o'zi kelsin".
- `_process_markettwits_message`: tiker topilmasa sarlavha (`📰 <b>MarketTwits</b>`) QO'YILMAYDI — post faqat xabar matni. Tiker bo'lsa sarlavha avvalgidek aktiv nomi (masalan BTCUSDT).
- `_app_newsshare`: eski postlar ulashilganda boshidagi `📰 <b>MarketTwits</b>` sarlavhasi kesib tashlanadi.
- Manba nomi foydalanuvchiga ko'rinmasin — kelajakda ham post/ulashish matnida "MarketTwits" yozilmasin.

## 325. Wallet: birja hisoblarini ulash (MEXC, Bitget, BingX, Binance) — 1-bosqich, FAQAT O'QISH
- Foydalanuvchi: "Mexc bitget bingx va binance ulaydigan qilib ko'raylik".
- `cex.py`: har birja uchun imzolangan GET so'rovlar (savdo/POST YO'Q): spot balans, fyuchers (USDT-M) balansi, ochiq pozitsiyalar.
  - Binance: HMAC hex query, `X-MBX-APIKEY`; `/api/v3/account`, `/fapi/v2/account`, `/fapi/v2/positionRisk`; `/sapi/v1/account/apiRestrictions` → `enableWithdrawals` bo'lsa RAD.
  - MEXC: spot Binance uslubida (`X-MEXC-APIKEY`); fyuchers `ApiKey`/`Request-Time`/`Signature=hex(key+ts+params)`; qty = holdVol × contractSize; uPnL fairPrice'dan hisoblanadi. `canWithdraw` HISOB holati — unga qarab rad etilMAYDI.
  - Bitget v2: `ACCESS-SIGN = base64(hmac(ts+GET+path?query))` + passphrase; `authorities`da "withdraw" bo'lsa RAD.
  - BingX: HMAC hex query, `X-BX-APIKEY`; swap balans ham obyekt, ham ro'yxat bo'lishi mumkin.
  - Spot aktivlar $ qiymati MEXC narx ro'yxatidan (`exchange.price_list`), stable = 1; $1 dan kichiklar yashiriladi.
- Kalitlar: `cex_keys` jadvali, AES-GCM (`cex.seal`), shifr kaliti `EXCH_ENC_KEY` env (bo'lmasa BOT_TOKEN'dan). BOT_TOKEN/EXCH_ENC_KEY o'zgarsa — kalitlar ochilmaydi, ilovada "Kalitni qayta ulang". Kalit brauzerga HECH QACHON qaytmaydi (faqat `key_mask`).
- Web (`webapp.py`): `/api/app/cex` (ro'yxat + snapshot, 20 s kesh), `/api/app/cexadd` (birjada tekshirib saqlaydi), `/api/app/cexdel`. Ulash `_act_allowed` limiti ostida.
- Ilova: Wallet bo'limi — umumiy balans, ulangan birjalar, batafsil oyna (Spot/Futures, pozitsiyalar, aktivlar, Kalitni yangilash/Uzish), ulanmaganlar "Ulash".
- ⚠️ Web servis Railway `sfo` (AQSh) hududida — Binance 451 qaytaradi (`ApiErr("geo")`, ilovada tushunarli xabar). Bitget/BingX ham AQSh IP'larini cheklashi mumkin. Yechim — hudud o'zgartirish (foydalanuvchi qarori).
- `coinIc('USDT')` endi bo'sh emas (ilgari "?" chiqardi).
- Sinov: `test_324.py` 30/30 (imzolar, parsing, shifr, endpointlar), brauzer `t_cx.py`.

## 326. Birja so'rovlari Singapurdagi `cex` servisi orqali
- Foydalanuvchi: "Faqat birja ulash serverlarini singapurga ko'chirsakchi?" — bot/web/baza AQShda (sfo) qoladi (Telegram Bot API Amsterdamda, foydalanuvchilar O'zbekistonda), faqat birja so'rovlari Osiyodan.
- `cexrelay.py` — Railway `cex` servisi (`python cexrelay.py`, Singapur, OMMAVIY DOMENSIZ, faqat ichki tarmoq `cex.railway.internal`, IPv4 0.0.0.0 + IPv6 :: (asyncio :: ni V6ONLY ochadi — Railway healthcheck IPv4)). `/verify`, `/snapshot`, `/healthz`. Bazaga ulanmaydi, kalit saqlamaydi/loglamaydi. `RELAY_TOKEN` bo'lsa `X-Relay-Token` tekshiriladi.
- `webapp._cx_call(op, ex, k)`: `CEX_RELAY_URL` bo'lsa — relay (30 s timeout, ulanmasa `ApiErr("net")`), bo'lmasa — `cex` moduli to'g'ridan-to'g'ri (lokal/test).
- Web env: `CEX_RELAY_URL=http://${{cex.RAILWAY_PRIVATE_DOMAIN}}:8080`, `RELAY_TOKEN=${{cex.RELAY_TOKEN}}`.
- Sinov: `test_326.py` 8/8.

## 327. Birja kaliti rad etilganda — birja javobi ko'rinadi
- Foydalanuvchi: "binance ulanmadi" — loglarda faqat `auth` (sabab noma'lum).
- `cexrelay`: rad/xato bo'lsa birja javobi (`ApiErr.text`, kalitsiz) logga va `{"err","msg"}` javobga; `webapp._cx_msg` JSON'dan `msg` ni ajratib foydalanuvchiga (toastda kichik qator).
- `cx_e_auth`/`cx_how` matnlari: IP cheklovi yo'q (Unrestricted), Binance'da «System generated» (HMAC) kalit turi. Bizning servisning chiquvchi IP'si doimiy EMAS (Railway statik IP — Pro) — IP'ga bog'langan kalit ishlamaydi.

## 328. Wallet: balans tarixi
- Foydalanuvchi: "Balance tarixini ham olsin".
- `cex_hist (user_id, exchange, at, total, spot, fut)`. Yozish: `webapp._cex_rec` — har muvaffaqiyatli snapshot'dan keyin, hisob uchun soatiga ko'pi bilan 1 ta (`_CEX_REC_GAP` 50 daq). `cex_hist_loop` (web on_startup): har soat barcha ulangan hisoblar (ilova ochilmasa ham), sem=3.
- O'tmish: `cex.history` — faqat Binance (`/sapi/v1/accountSnapshot` SPOT+FUTURES, 30 kun kunlik): spot `totalAssetOfBtc` × o'sha kungi BTC yopilish narxi (MEXC 1d sham) + fyuchers stable `marginBalance`. Ulanganda `_cex_backfill` (fon), funksiyadan oldin ulanganlar — web ishga tushgandan 20 s keyin (`backfill_old`, tarixi 2 kundan yangi bo'lsa). Relay: `/history`.
- `/api/app/cexhist {ex?, days: 7|30|90|365}`: ≤7 kun — soatlik, aks holda kunlik nuqtalar; har hisob oxirgi ma'lum qiymati bilan davom ettiriladi (oraliq boshidan oldingi oxirgi qator ham olinadi), `ex` bo'lmasa — yig'indi. Uzilganda tarix ham o'chadi (`cex_del`).
- Ilova: umumiy balans kartasida 30 kunlik grafik + o'zgarish; birja oynasida "Balans tarixi" 7/30/90 kun (`balChart`, `cxhDet`, 2 daq kesh).
- Sinov: `test_328.py` 12/12, brauzer `t_cxh.py`.

## 329. Binance savdolar tarixi (Wallet)
- Foydalanuvchi: "Binanceda shu paytgacha qilgan savdolari tarixi ham ko'rinadigan qilaylik".
- `cex.trades(ex,k)` — hozircha faqat Binance (boshqalar `None` → ilovada "faqat Binance").
  - Fyuchers: `/fapi/v1/income` 180 kun, 7 kunlik oynalar (sem=4, oynada 1000 dan ko'p bo'lsa sahifalanadi). REALIZED_PNL — bir juftlikda 60 s ichidagi fill'lar bitta yopilish; COMMISSION `tradeId` bo'yicha bog'lanadi; FUNDING_FEE jami. Natija: items (eng yangisi tepada, 500 gacha), pnl, fees, funding, n, wins. Binance income o'zi qancha eski ma'lumot bersa — shuncha.
  - Spot: `/api/v3/myTrades` faqat juftlik bo'yicha → nomzodlar: hozirgi + accountSnapshot (30 kun) aktivlari (stable'siz, 40 tagacha) × USDT/FDUSD/USDC; har juftlikdan oxirgi 1000; fill'lar `orderId` bo'yicha. ⚠️ 30 kundan oldin to'liq sotilgan coinlar savdosi ko'rinmaydi (Binance'da umumiy spot tarix API'si yo'q).
- Relay `/trades`; web `/api/app/cextrades {ex, fresh?}` — 10 daq kesh (fresh — 60 s), `_act_allowed`, relay timeout 90 s. Saqlanmaydi (bazaga yozilmaydi).
- Ilova: Binance oynasida "📜 Savdolar tarixi" → Futures (PnL/savdolar/win rate, komissiya, funding, ro'yxat) | Spot (orderlar BUY/SELL, miqdor @ narx, summa), "Yangilash".
- Sinov: `test_329.py` 13/13, brauzer `t_ctr.py`.

## 330. Ilova ichida savdo — Binance Spot + USDT-M Futures (REAL PUL)
- Foydalanuvchi: "endi app ichida savdo qiladigan qilaylik" → tanlov: Binance, Spot va Futures ikkalasi.
- `cex.trade(ex,k,op,a)` (`TRADE_EX=("binance",)`), amallar `TRADE_OPS`: info, spot_order, spot_open, spot_cancel, fut_order, fut_close, fut_open, fut_cancel, fut_tpsl. `_bn_send` — imzolangan POST/DELETE (`_req` umumiy, `_get` uning ustida).
  - Ruxsat: har yozuvchi amaldan oldin `bn_trade_perms` (`apiRestrictions`: enableSpotAndMarginTrading / enableFutures) → yo'q bo'lsa `ApiErr("noperm")`. Pul yechish ruxsatli kalit baribir ulanmaydi (`verify`).
  - Filtrlar `bn_filters` (spot — juftlik bo'yicha, fyuchers — butun exchangeInfo, 1 soat kesh): miqdor step'ga PASTGA (`_floor`, Decimal), narx tick'ka (`_round`). Market — MARKET_LOT_SIZE step.
  - Spot: market BUY — `quoteOrderQty` (USDT, 0.01 ga pastga); limit BUY — qty = summa/narx; SELL — coin miqdori.
  - Futures: avval `/fapi/v1/leverage`, keyin qty = marja×leveraj/narx (market — mark narx). Hedge rejim (`positionSide/dual`) — `positionSide` LONG/SHORT; one-way — yo'q. TP/SL — `closePosition` shartli orderlar: avval Algo API (`/fapi/v1/algoOrder`, algoType=CONDITIONAL, triggerPrice — 2025-12 dan Binance shartli orderlarni shu yerga ko'chirgan), endpoint yo'q (404/-1100/-1102) bo'lsa eski `/fapi/v1/order` stopPrice. TP/SL xatosi asosiy orderni bekor qilmaydi — `warn` ro'yxati.
  - Yopish (`fut_close`, frac 0–1): one-way — `reduceOnly`, hedge — `positionSide` (reduceOnly YUBORILMAYDI); 100% — aniq pozitsiya miqdori.
  - `fut_tpsl`: shu pozitsiyaning eski TP/SL (trigger + closePosition yoki *_market) oddiy va algo orderlari bekor → yangilari qo'yiladi; bo'sh qiymat — olib tashlanadi. Oddiy limit orderlarga tegilmaydi.
- Snapshot (binance): `trade: {spot, fut}` ruxsatlari, pozitsiyada `ps` (positionSide).
- Web `/api/app/cextrade {ex, op, a}`: `a` kalitlari oq ro'yxat (`_TRADE_ARGS`), ≤1000 bayt, `_act_allowed`; yozuvchi amallar `cex_orders` jadvaliga (args, ok, natija/xato — kalitsiz) va logga; balans/savdolar keshi tozalanadi. Relay `/trade`.
- Ilova: Binance oynasida "Spot savdo"/"Futures savdo" (ruxsat bo'lmasa — ko'rsatma), pozitsiyada "TP / SL" va "Yopish" (25/50/75/100%), spot aktivni bosish — sotish oynasi. Savdo oynasi (`trOpen/trRender/trGo`): juftlik tanlash (`pairPick`), Long/Short yoki Buy/Sell, Market/Limit, leveraj chiplari, marja/summa + % chiplari, taxminiy hajm, TP/SL, ochiq orderlar (bekor qilish). HAR order/yopish/bekor — `confirmBox` tasdig'i.
- Sinov: `test_330.py` 35/35 (imzo, yaxlitlash, hedge/one-way, Algo fallback, TP/SL almashtirish, ruxsat, endpoint jurnali), brauzer `t_tr.py`. ⚠️ Real Binance bilan foydalanuvchi kichik summada sinashi kerak.

## 331. Workspace ro'yxatida birjalar; "Wallet" → "Birja"
- Foydalanuvchi (yuqoridagi workspace tanlash ro'yxati skrinshoti): "buyerda ulangan birjalar chiqadigan qilaylik. Keyin wallet bo'limini birjaga o'zgartir".
- `pill()`: `<select id="wsSel">`ga `<optgroup label="Birja">` — har ulangan birja `cx:<ex>` qiymati bilan ("Binance · $1,715.90"; xatoli bo'lsa summasiz). Tanlansa — select joriy workspace'ga qaytariladi, Birja bo'limiga o'tiladi va `cexOpen(ex)`. Workspace bitta bo'lsa ham birjalar bo'lsa ro'yxat ko'rinadi.
- Ilova ochilganda 0.8 s dan keyin `cexLoad()` (ro'yxat to'lishi uchun); `cexLoad` boshqa bo'limda bo'lsa faqat `pill()` ni yangilaydi.
- Tab nomi: uz "Birja", ru "Биржа", en "Exchange" (kalit `wallet` o'zgarmadi — ichki nom). Yangi belgi `I.xchg` (shamlar) — pastki panel va bo'lim sarlavhasida.

## 332. Birja logolari
- Foydalanuvchi: "Birjalarni logosi ko'rinib tursin".
- `CXL` (webapp.html) — 24×24 SVG: Binance — simple-icons'dagi asl yo'l (#F0B90B); MEXC (ko'k "tog'lar"), Bitget (feruza zigzag), BingX (ko'k X) — ochiq SVG manbasi topilmadi (sandbox'dan faqat raw.githubusercontent ochiladi, simple-icons'da faqat Binance bor), shuning uchun brend shakli/rangiga yaqin qo'lda chizilgan. Asl SVG topilsa — `CXL`dagi yo'lni almashtirish kifoya.
- `cexBadge(ex,z)` — qorong'i (#141417) fon ustida logo (z×0.62); `CXN` hisoblagich — gradient id'lari takrorlanmasin. Logo yo'q birja uchun eski harfli badge.
- Native `<select>` (workspace ro'yxati) ichida rasm ko'rsatib bo'lmaydi — u yerda faqat nom va balans.
- (332 davomi) Bitget rasmiy logosi ham (moviy fon, qora "S" strelkalar) — rasm, 14 px chetidan kesilgan (dumaloq burchaklar olib tashlandi). MEXC 2025 yangi logosi (oq fonda ko'k "M") — foydalanuvchi yuborgan rasmiy belgi 112×112 PNG (~3.5 KB) data-URI sifatida `CXL.mexc = '<png>…'`; `cexBadge` `<png>` prefiksida rasmni oq fonda to'liq ko'rsatadi. Qo'lda SVG chizish aniq chiqmadi (ikki kesishgan kapsula, XOR) — rasm ishonchliroq. Bitget/BingX rasmiysi yuborilsa — xuddi shunday almashtiriladi.

## 333. Birja = workspace (Bosh, pozitsiyalar, terminal)
- Foydalanuvchi (workspace ro'yxatidagi "Birja" guruhi skrinshoti): "birja bo'limida tanlanganda birja bo'limiga olib o'tmasin. Avvalgidek statistika, terminal, ochiq signallar, bosh bo'limni o'zida birjaga ham joriy etilsin". Funding/Earn — KERAK EMAS (faqat Spot + Futures).
- `S.cur = 'cx:<ex>'` (localStorage `tc_ws` da ham) → `cur()` psevdo-ws `{id, type:'cex', ex, name, acc}`. `render()`: cex kontekstda Bosh → `cxHome`, Signallar → `cxSignals`; `load()` → `cxRefresh()` (snapshot fresh + Binance `fut_open`). Birja uzilsa (`cexLoad`) kontekst birinchi workspace'ga qaytadi.
- `cxHome`: slayderlar (umumiy balans + 30 kunlik grafik, ochiq PnL, yil boshidan statistika), Spot/Futures savdo tugmalari, Ochiq pozitsiyalar, Statistika (WR halqasi), Savdolar tarixi, Hisob.
- `cxSignals`: pozitsiya kartalari (kirish, narx, LIQ, TP/SL — ochiq shartli orderlardan `cxPosTpsl`, marja, ROI), filtr Hammasi/LONG/SHORT/Ochiq orderlar (limit, ✕ — `cxCancel`).
- Terminal: `S.page={id:'term', cx:{ex,sym}}` — DF terminali yo'lidan (`cxItem` → `dfLines` formatida; `cxLines` LIQ qo'shadi, order chiziqlari surilmaydi, savdo ruxsati bo'lmasa hech narsa surilmaydi), shamlar `dfcandles` (MEXC), TP/SL chizig'ini surish → `cxSave` → `fut_tpsl`. 15 s yangilanish.

## 334. Birja savdo tarixi bazada + yil boshidan statistika
- Foydalanuvchi: "Statistika yillik hisobotni birjadagi savdolar tarixidan olsin. 90 kun juda kam... 2026 yil boshidan".
- Binance futures `income` oddiy API ~3 oy beradi → `cex_hist_tr` jadvaliga saqlanadi; sinx (`webapp._cx_sync`, Binance): 1) `inc_raw` cutoff(=birinchi sinxda now−85 kun)…hozir (keyingi safar oxirgi sinxdan 1 soat ustma-ust, kalit tranId); 2) yil boshidan cutoff gacha — asinxron yuklab olish `/fapi/v1/income/asyn` → `/asyn/id` → CSV/ZIP (`cex._parse_income_csv`, ustunlar moslashuvchan; oyiga 5 so'rov — hisobga 2 urinish, rad/2 kun → `fail` + sabab); 3) spot: `spot_cands` (6 soatda) + bazadagi juftliklar → `spot_sync` (juftlik kursorlari `fromId`, 5×1000/sinx, mavjud bo'lmagan juftlik `spot_bad`). Holat `cex_sync.state`.
- Ishga tushish: ulanganda, har soatlik `cex_hist_loop`, `/api/app/cexstats` (10 daqiqadan eski bo'lsa, fonda).
- `_cx_stats`: futures — REALIZED_PNL 60 s ichida bir juftlik bitta yopilish, komissiya tradeId bo'yicha, funding; spot — o'rtacha tannarx bo'yicha realizatsiya; davr 30d/90d/ytd/all; natija all/fut/spot: n, PnL, net (komissiya+funding), WR, PF, o'rtacha, eng yaxshi/yomon, egri chiziq (≤200 nuqta), oylar, juftliklar.
- Ilova `cxStats(ex)`: davr chiplari, Hammasi/Futures/Spot, sinx holati (yuklanmoqda / eski tarix yuklanmoqda / olinmadi), sof natija + egri chiziq, plitkalar, oylar, juftliklar, Yangilash. Boshqa birjalar — "faqat Binance".
- Sinov: `test_334.py` 17/17 (CSV, sinx bosqichlari, takrorlar yo'q, statistika hisoblari, endpoint), brauzer `t_cxw.py`. ⚠️ Asinxron CSV formati real Binance'da tekshirilmagan — relay logida "Income CSV: N qator, ustunlar …" ga qarash.

## 335. Statistika MEXC, Bitget, BingX uchun ham
- Foydalanuvchi: "statistika boshqa birjalar uchun ham ishlasin".
- `cex.trade(ex,k,"hist_sync",{since, spot_t})` → `HIST_EX[ex]` (relay orqali, bitta chaqiruv). Natija Binance formatida (`inc`: REALIZED_PNL/COMMISSION/FUNDING_FEE; `spot`: fill'lar; `spot_t` — juftlik bo'yicha oxirgi vaqt; `errs`; `depth`):
  - MEXC: futures `/api/v1/private/position/list/history_positions` (sahifalab, `realised` → REALIZED_PNL, kalit `m<positionId>`); spot `/api/v3/myTrades` (hozirgi aktivlar×USDT, ~30 kun).
  - Bitget: `/api/v2/mix/position/history-position` (89 kunlik oynalar ortga, `idLessThan`/`endId`; pnl, openFee+closeFee → COMMISSION (manfiy), totalFunding); eski oraliq rad etilsa to'xtaydi; spot `/api/v2/spot/trade/fills` (~90 kun).
  - BingX: `/openApi/swap/v2/user/income` (Binance kabi, 7 kunlik oynalar, TRADING_FEE → COMMISSION, `SOL-USDT` → `SOLUSDT`); spot `/openApi/spot/v1/trade/myTrades` (`fills`, 7 kunlik oynalar, ~30 kun).
- Web `_cx_sync_other`: `cutoff = year_from` (asinxron yo'q), keyingi sinxlar oxirgisidan 1 soat ustma-ust; `cexstats` endi barcha birjalar uchun; ulanganda va har soat — barcha birjalar. Ilovada Binance bo'lmasa: "{birja} tarixni ~90 kun (spot ~30 kun) beradi — keyin har soat saqlanib boradi".
- ⚠️ Endpoint maydonlari hujjat/xotiradan — real kalit bilan tekshirilmagan; xato bo'lsa `cex_sync.state.fut_err` va web logida "<ex> tarixi qisman olindi".
- Sinov: `test_335.py` 12/12.

## 336. Birja bo'limi soddalashtirildi
- Foydalanuvchi (birja oynasi skrinshoti): "bu bo'limdagi ma'lumotlar shart emas. Chunki statistikani qo'shdik. Umumiy balans va birja ulanishi tekshiruvlari va kalit yangilash yetadi".
- `cexOpen(ex)`: faqat ulanish holati (✓ ishlayapti + tekshirilgan vaqt / ✕ xato), umumiy balans + Spot/Futures summalari, kalit ruxsatlari (o'qish; Binance — Spot/Futures savdo), tugmalar: Tekshirish (`cexRecheck` — fresh), Kalitni yangilash, Birjani ochish (`cexGoWs` — workspace'ga o'tish), Uzish. Balans tarixi grafigi, pozitsiyalar, aktivlar, savdo tugmalari, savdolar tarixi bu oynadan OLIB TASHLANDI (ular birja workspace'ida: Bosh/Signallar/Statistika).
- `walletView` umumiy balans kartasidan 30 kunlik grafik ham olib tashlandi.

## 337. Boshqa birjalardan maksimal tarix (fayl eksportisiz)
- Foydalanuvchi: "export qilish foydalanuvchilarga muammo tug'diradi. Maksimum imkoniyatlarni och". Tekshiruv: Bitget API — 90 kun ("older data can be downloaded from web"), MEXC spot — ~30 kun, BingX — chegara hujjatda yo'q; asinxron yillik yuklab olish faqat Binance'da.
- Har birjadan yil boshigacha (`year_from`) so'raladi, birja rad etguncha: MEXC spot — avval yil boshidan, rad → so'nggi 29 kun; Bitget spot — 89 kunlik oynalar ortga (`idLessThan`), rad → to'xtash; BingX spot — yil boshidan 7 kunlik oynalar, eski oyna rad etilsa keyingisiga o'tiladi. Futures (MEXC history_positions sahifalab, Bitget 89 kunlik oynalar ortga, BingX income 7 kunlik oynalar) — avvaldan shunday.
- Yangi juftlik paydo bo'lsa ham spot tarixi `year_from` dan (`hist_sync` ga `year_from` uzatiladi), mavjudlari — `spot_t` kursoridan.
- Ilova izohi endi haqiqiy: "{birja} API orqali eng eski savdo: dd.mm.yyyy …" — faqat birinchi yozuv yil boshidan 7 kundan keyin bo'lsa.
- Sinov: `test_337.py` 4/4.

## 338. Birja Bosh sahifasidan "Hisob" olib tashlandi; Dip Funded reklamasi doim
- Foydalanuvchi: "bosh menyudagi hisob tugmasini olib tashla birja bo'limida bor. Dipfunded reklamasi doim tursin hatto birja oynasida ham".
- `dfAd()` — Dip Funded kartasi (openDf); `cxHome` oxirida (xato holatida ham) va `walletView` (Birja bo'limi) ichida. Oddiy workspace Bosh sahifasida avvaldan bor.
- (davomi) "turnir ham": birja Bosh sahifasida Statistika yonida Turnir kartasi (oddiy Bosh kabi), Savdolar tarixi — alohida karta; `tourAd()` — Birja bo'limida va xato holatida ham.

## 339. Birja kontekstida "Signallar" → "Savdo" ekrani (Binance uslubi)
- Foydalanuvchi (Binance Spot ekrani skrinshoti): "Signallar bo'limini savdoga o'zgartiraylik. Savdo qilish huddi birjanikidek bo'lsin. Ochiq savdolar pastda tursin. U kartalar bizda tayyor."
- `render()`: cex kontekstda Signallar tabi → `tvView`; `nav()` tab yorlig'ini kontekstga qarab almashtiradi ("Savdo" + `bars` belgisi / "Signallar").
- `tvView` (holat `S.tv`): tepada juftlik (coinIc, ▾ → `tvPick`), 24 soatlik o'zgarish, Spot|Futures; chap (57%) — Buy/Sell (Long/Short), Leveraj (`tvLev`), Limit|Market, Narx + BBO, Miqdor (base), 0/25/50/75/100% olmos slayder (`tvPct`), Jami (USDT, miqdor bilan ikki tomonlama `tvCalc`), TP/SL (futures), Mavjud/Maks., tugma; o'ng — order book (`tvBookHtml`, 7+7 daraja, chuqurlik fon chiziqlari, narxni bosish → narx maydoniga), 3 s poll (`tvPoll`, faqat shu tab ochiq/ko'rinib turganda). Pastda yorliqlar: Ochiq orderlar (spot — `spot_open`, futures — `S.cxo`; ✕ → `tvCancel`), Pozitsiyalar (`cxPosCard` — avvalgi kartalar), Aktivlar (bosilsa — shu coin Market Sell, miqdor to'ldirilgan).
- Yuborish (`tvGo`, tasdiq bilan): spot — `qty` (yoki faqat jami bo'lsa `quote`); futures — `margin = jami/leveraj`, `lev`, TP/SL.
- Backend: `cex.bn_depth` (op `depth`, imzosiz: depth limit=10 + ticker/24hr, spot/fapi) `TRADE_READ`da; web `api_cextrade` — `depth` `_act_allowed` limitiga kirmaydi, 1.5 s kesh (`_DEPTH`).
- `render()` — `tv_*` maydonga yozilayotganda (fokus) qayta chizilmaydi (30 s yangilanish fokusni o'g'irlamasin).
- Binance bo'lmagan birjalarda forma o'chiq + izoh, pozitsiyalar/aktivlar ko'rinadi. Brauzer sinovi `t_cxw.py`.

## 340. Savdo ekrani — Dip Funded terminalidan olingan qulayliklar
- Manba (faqat o'qildi, delta-prop o'zgartirilmadi): `static/js/terminal.js` (`loadBook`, `renderMid`), `terminal.html` (`mini-row`, `book-ratio`).
- TP/SL tezkor tugmalari (`tvQ(k,x)`): TP +2/+5/+10%, SL −1/−2/−5% — joriy narxdan (`tvPx`), Short'da yo'nalish teskari.
- Order book ostida xarid/sotuv nisbati chizig'i (10 daraja miqdorlari yig'indisi, yashil % | qizil %).
- O'rta narx oldingi yangilanishga nisbatan yashil ↑ / qizil ↓ (`book.tick`, `T.tick0`; juftlik/bozor almashganda 0).

## 341. Birja pozitsiya kartasi — signal terminali kartasi ko'rinishida
- `cxPosCard` qayta yozildi (`termInfo` uslubi, `.tile2/.mcg/.mci/.mcb`): coin + juftlik + "Futures Nx" + LONG/SHORT; P&L (USDT) | ROI; Hajm/Miqdor/Kirish narxi; Joriy narx/Stop/TP (`cxPosTpsl`).
- Tugmalar: TP/SL, Ulashish (`cxShare` — t.me/share matn + bot havolasi), Batafsil ▾ (`cxMoreT`, `S.cxMore[ex:sym:ps]`: Marja, Pozitsiya hajmi, Likvidatsiya, Birja, Leveraj, Rejim), Yopish. Karta ustiga bosish — `cxTerm`.
- Yangi i18n: `cx_pmode`.

## 342. Savdo → Grafik tugmasi; grafikda TP/SL va limitlar boshqaruvi
- Savdo ekrani sarlavhasida 🕯 tugma (`ic('candle')`) → `cxTerm(ex, S.tv.sym, S.tv.mkt)`; pozitsiya kartasida ham belgi (karta bosilsa grafik).
- `cxTerm(ex,sym,mkt)`: `g.cx.mkt` = 'fut'|'spot'. Spot: pozitsiya yo'q, orderlar `cxSpotOpen` → `g.so` (15 s yangilanadi). `cxCan(g)` — shu bozorga savdo ruxsati.
- Chiziqlar (`cxLines`): limit orderlar Buy (yashil)/Sell (qizil) + miqdor, suriladi → `fut_modify` (PUT /fapi/v1/order, origQty bilan) yoki `spot_modify` (`/api/v3/order/cancelReplace`, STOP_ON_FAILURE, qolgan miqdor). Narx tick bo'yicha yaxlitlanadi.
- ✕ belgisi (Dip Funded terminalidagi `lineAction` g'oyasi): yorliq yonida; 1-bosish qizartiradi + "yana bosing", 3 s ichida 2-bosish bajaradi (`cxLineX`): limit — bekor, TP/SL — olib tashlash (`fut_tpsl` boshqasi bilan), kirish chizig'i — yopish oynasi. Hit-box: `g.xb` (`termSvg` to'ldiradi), `termBind` pointerdown'da tekshiriladi.
- «+ TP» / «+ SL» (pozitsiyada yo'q bo'lsa) va «+ Limit» (`cxAdd`): ±2% / 1% da vaqtinchalik chiziq (`g.pend`, from=null), cx'da pend paytida ham surish mumkin. Saqlash: TP/SL → `cxSave`; Limit («Davom etish») → Savdo formasi shu juftlik/bozor, Limit, narx to'ldirilgan, tomon narxga qarab.
- Grafik ostida shu juftlik orderlari ro'yxati: ✏️ (`cxEditLim` — narx kiritish) va ✕ (`cxCancel(ex,sym,id,algo)` — spot/fut).
- Yangi i18n: `cx_nl_go`, `cx_lim_ok`, `cx_nl_next`, `cx_closepos`, `cx_drag_spot`, `cx_lim_new`, `cx_x_again`. Brauzer sinovi `t_cxc.py`.

## 343. Order book barcha birjalarda (Bitget, MEXC, BingX)
- `cex.bg_depth/mx_depth/bx_depth` (ochiq, imzosiz): Bitget v2 spot `orderbook` + `tickers`, mix `merge-depth` + `ticker` (USDT-FUTURES); MEXC spot v3 `depth` + `ticker/24hr`, futures `contract/depth/{BTC_USDT}` (miqdor × `_mx_contract_size`) + `contract/ticker` (`riseFallRate`); BingX spot `market/depth` + `ticker/24hr`, swap v2 `quote/depth` + `quote/ticker` (`BTC-USDT`).
- `_book` — asks o'sish, bids kamayish bo'yicha saralanadi (10 daraja); 24 soat % — imkon bo'lsa `last/open`dan hisoblanadi.
- `cex.trade`: `op=="depth"` Binance bo'lmasa `DEPTH_EX`ga; web `api_cextrade` depth'ni barcha `DEPTH_EX` birjalariga ruxsat beradi, kesh kaliti `(ex, mkt, sym)`.
- Frontend: `tvBookLoad` hamma birjada; yuklanmasa skelet o'rniga `tv_book_err`.
- Javob formatlari haqiqiy API'da sinalmagan (sessiya proksisi birjalarni bloklaydi) — relay logida "Savdo amali xato … depth" ni kuzatish.

## 344. E'lon: "Birjangiz endi ilova ichida" (faqat Spot — auditoriya spotchi)
- `ANNOUNCE_KEY = announce_2026_11_exchange`, `announce/2026-11-exchange.{png,txt}`; tugma `ANNOUNCE_BTN` = "🏦 Birjani ulash" → `/app?tab=wallet` (Birja bo'limi).
- Rasm: yangi dizayn (qora + #c2f23a), 4 birja logosi, 3 telefon (Savdo Spot, Spot grafik limit chiziqlari bilan, Spot statistika), pastda "Birjani ulash" tugmasi. Foydalanuvchi talabi: reklamada FAQAT Spot ko'rinsin.
- Skrinshotlar `t_ann.py` (sinov ma'lumotlari), banner `banner.html` (scratchpad) → Playwright 1600×1000.

## 345. E'lon "Mamurjon mt" kanaliga ham
- `announce_channel_job` (ishga tushgandan 90 s keyin, bir marta — `ANNOUNCE_CH_KEY`): kanal `workspaces` dan (`is_channel`, nomi "mamurjon mt…" yoki id=290), o'sha rasm + matn `send_photo`.
- Kanalda web_app tugma ishlamaydi → url tugma `t.me/<bot>?startapp=wallet`; `webapp.html` `start_param` TABS nomi bo'lsa (`wallet`) o'sha bo'limni ochadi.
- Sinov `test_345.py` (bir marta yuboradi, ikkinchisida yo'q).

## 346. Dip Funded — birjalar qatorida (kontekst `cx:dipfunded`), eski boshqaruv olib tashlandi
- Foydalanuvchi: "Dipfundedni ham birjalar qatoriga qo'shamiz… ulash/uzish… statistikasi birjalarnikidek… avvalgi boshqaruv kerak emas… yuqorida hisoblar orasida tursin… ko'p hisobli odamlarga hisob almashtirish alohida bo'lsin".
- Ulanish: Dip Funded Telegram orqali (tg_id) — kalit yo'q. "Uzish" faqat shu ilovada (`bot_settings` `dfoff:<uid>`, `/api/app/dfoff`, `api_me` → `df_off`); Dip Funded akkaunti o'zgarmaydi. Ulanmagan bo'lsa (`not_linked`/`profile`) — `dfLinkSheet` (sayt havolasi + Tekshirish).
- Ilova (`webapp.html`, 346 bloki): `dfEntry()` — S.cex.acc ga qo'shiladigan soxta birja yozuvi (`ex:'dipfunded'`, `df:1`, equity); `cxList()` (pill ro'yxati va Birja bo'limi), `cexAcc('dipfunded')`, `cexMeta/cexBadge` (dfLogo). Ma'lumot: `dfxLoad` (`dfacc` → `S.dfx {accs, main, cur}`; tanlangan hisob `localStorage tc_dfacc`), `dfOneLoad` (`dfone` → `S.dfs`).
- Hisob almashtirish: `dfSwitch(id)` — Bosh sahifa tepasida chiplar, pastda "Hisoblarim" ro'yxati, Birja oynasida (`dfOpen`) ham.
- Bosh (`dfHome`): slaydlar (equity, ochiq natija, yil boshidan), Balans/Bo'sh, kunlik/maks. zarar/maqsad/savdo kunlari, Spot savdo + Grafik, pozitsiyalar kartasi, Statistika + Turnir, Savdolar tarixi (`dfTrades`), Prop hisob olish / Sayt.
- Savdo (`tvView` DF rejimi): faqat Spot; Buy — Limit/Market, summa USDT (`amount`), TP/SL tezkor %; Sell — bozor narxida pozitsiya ulushi (`fraction`); order book `depth` ex=dipfunded → web MEXC'ga yo'naltiradi (kalit qatorisiz); pastda Ochiq orderlar (✕ → `cancel`) va Pozitsiyalar (`dfPosCard` — birja kartasi ko'rinishida). `dfAct` — sahifasiz `dftrade`.
- Grafik (`dfTerm`): ✕ (`dfLineX`: SL/TP olib tashlash, limit bekor, kirish — sotish oynasi), «+ TP/+ SL/+ Limit» (`cxAdd`; `nl` → `dfBuySheet('limit')` narx bilan), pend paytida surish mumkin.
- Statistika: `cxStats('dipfunded')` → `/api/app/cexstats {ex:'dipfunded', acc}` → `_df_stats` (bot amali `dfstats`: hisobning BARCHA yopilgan savdolari 100 tadan sahifalab) → `_cx_summary` (30k/90k/yil boshidan/hammasi), Futures/Spot chiplari yo'q.
- Eski boshqaruv: `openDf`/`dfAcc` sahifalari va "Botda boshqarish" olib tashlandi (`openDf()`/`dfAcc(id)` → `dfGo`); `?df=1` → `dfGo`; bot `_df_open` (💼 Dip Funded, /dipfunded) endi ilovani ochadigan tugma (`df.app_open`, `df.app_btn`).
- Sinov: `test_346.py` 4/4 (sahifalab yig'ish, not_linked), brauzer `t_dfx.py` (ro'yxat, almashtirish, xarid limit+TP/SL, 50% sotish, SL olib tashlash, limit bekor, + Limit, statistika).

## 347. Dip Funded: yopilgan hisoblar ko'rinmaydi, turnir hisobi "🏆 Turnir hisobi"
- `bot` `dfacc`: faqat `DF_LIVE` = active, funded, passed, review (failed, ended… yashirin).
- Turnir hisobi: Dip Funded API (`_meta`) `tournament_id` bermaydi, sayt o'zgartirilmaydi — `_df_tour_acc`: nomzod Dip Classic $10,000 crypto active; `/stats` dan `username`, `/tournament?limit=100` reytingida shu nom (out emas) va foyda % hisobnikiga ±0.1 (yoki nomzod bitta) → o'sha hisob. 10 daqiqa kesh (`_DF_TOUR`). Javobda `tour:true`, nom `df.tour_name`.
- Ilova: chiplarda 🏆, slayd/grafik sarlavhasida `dfAccName` (ro'yxatdagi nom).
- Sinov: `test_346.py` 8/8.

## 348. Birja bo'limidan Dip Funded va Turnir reklamasi olib tashlandi
- Foydalanuvchi: "birjalar bo'limida dipfunded reklamasi va turnir reklamasini olib tashla". `walletView` oxiridagi `dfAd()+tourAd()` olib tashlandi (338 dagi "doim tursin" qoidasi Birja bo'limi uchun bekor; Bosh sahifalarda qoladi). Dip Funded endi Birja ro'yxatining o'zida (346).

## 349. Dip Funded API: turnir belgisi (delta-prop o'zgarishi, egasi ruxsati bilan)
- Foydalanuvchi tanlovi (11): delta-prop `tcapi._meta` ga `"tournament": acc.tournament_id is not None` qo'shildi (+ `tests/test_tcapi.py::test_accounts_tournament_flag`; delta-prop 474/474). Commit a9ff92c, branch `claude/nifty-ptolemy-y0c3yo` (repo default).
- Bot `_df_tour_acc`: javobda `tournament` maydoni bo'lsa — faqat shu (aniq); bo'lmasa 347 dagi taxmin (zaxira). `test_346.py` 9/9.

## 350. Dip Funded: web to'g'ridan-to'g'ri (DIPFUNDED_API_KEY web'da)
- `dfapp.py` — umumiy modul (bot.py dan ko'chirildi): `df_status`, `df_name`, `DF_LIVE`, `df_tour_acc`, `state_json`, `trade`, `accounts`, `account`, `stats`; har biri `(ok, json)`. Bot'dagi eski nomlar alias (`_df_state_json`, `_app_dftrade`, `_df_status`…).
- Web `_ws_act`: `dfacc/dfone/dfstats/dftrade` — `_df_direct()` (= `dipfunded.enabled()`, ya'ni web'da `DIPFUNDED_API_KEY`) bo'lsa navbatsiz `dfapp.*`; bo'lmasa avvalgidek `app_actions` navbati (bot). `_df_stats` ham shunday.
- Railway web: `DIPFUNDED_API_KEY=${{bot.DIPFUNDED_API_KEY}}` (havola — qiymat ko'chirilmaydi).
- Sinov: `test_346.py` 14/14 (to'g'ridan-to'g'ri yo'l), `test_310.py` navbat yo'lini `_df_direct=False` bilan tekshiradi.

## 351. Birja / Dip Funded pozitsiyasi — natija kartasi (rasm) bilan ulashish
- "Ulashish" (`cxShare` — birja futures pozitsiyasi, `dfShare` — Dip Funded) → `cxShareImg(args, txt)` → WS amali `cxshare` (web faqat son/qisqa matnlarni tozalaydi) → bot `_app_cxshare`: `card.open_card` (signal kartasi bilan bir xil: ROI, $, kirish/joriy/SL/TP/LIQ, 1h shamlar — fut → MEXC futures, spot → MEXC spot), `ws_name` = "Binance Futures" / "Dip Funded", taklif QR; `savePreparedInlineMessage` → ilovada `tg.shareMessage`. Bo'lmasa — eski matn ulashish (taklif havolasi bilan).
- Sinov: `test_351.py` 5/5 (rasm, shamlar manbai, izoh, yomon argument, DF spot).

## 352. Telegram bildirishnomalar (birja + Dip Funded)
- `notify.py` (web servis, `web.py` `on_startup` → `notify.loop`): har ~120 s. Birja: `snapshot` + Binance'da `fut_open`/`spot_open` (o'qib bo'lmasa — faqat pozitsiyalar). Holat xotirada (`STATE`); qayta ishga tushgandan keyingi birinchi aylanish — faqat baza.
- Hodisalar (`cex_events`): limit order yo'qolgan va pozitsiya (fut) yoki aktiv (spot) o'zgargan → "bajarildi" (shu juftlikka "yangi pozitsiya" takrorlanmaydi); yo'qolgan-u o'zgarish yo'q → bekor (xabarsiz); pozitsiya yo'qoldi → yopildi, sabab: yo'qolgan shartli order turi (take_profit/stop), ikkalasi bo'lsa natija belgisi; yangi pozitsiya; qisman yopildi / qo'shildi.
- Dip Funded (`df_events`, `df_risk`): web'da kalit bo'lsa (`dipfunded.enabled()`), kuzatiladiganlar — ilovada Dip Funded ochganlar (`bot_settings` `dfw:<uid>`, `db.setting_users`), `dfoff` bo'lsa yo'q. Yopilish sababi narx TP/SL ga yaqinligidan; kunlik zarar ≥80% — kuniga bir marta, maks. zarar ≥80% — 60% dan tushguncha bir marta.
- Xabar: Bot API `sendMessage` (web'dagi BOT_TOKEN), "📱 Ilovada ochish" (web_app; DF — `?df=1&acc=`). Matnlar `i18n` `ntf.*`. O'chirish: Birja bo'limida "🔔 Bildirishnomalar" (`ntfToggle`, `/api/app/ntf`, `ntf_off:<uid>`, `api_me.ntf_off`).
- Sinov: `test_352.py` 15/15.

## 353. "🏦 Birjamda ochish" — signalni o'z birjasi yoki Dip Funded'da bir bosishda ochish
- Guruh/kanal postida (`publish_signal` → `_open_on_cex_kb`): url tugma `t.me/<bot>?startapp=sg_<id>` (faqat `MAIN_APP` va crypto/futures; post keyin tahrirlanmaydi — tugma saqlanadi). Ilova `start_param` `sg_<id>` → `sgOpen(id)`; ilovadagi signal terminalida ham tugma (`termActs`).
- `/api/app/sig {id}` (`api_sig`): belgi, tomon, kirish, SL, TP lar, keyingi TP (`tp_next`), leveraj, holat, guruh nomi, joriy narx (signal postda ochiq — har qanday ilova foydalanuvchisiga).
- Oyna (`sgRender`): kirish/SL/TP; "Qayerda ochamiz" — `sgDests`: Binance Futures (savdo ruxsati), Binance Spot (faqat LONG), Dip Funded #hisob (LONG, savdo mumkin bo'lsa). Market | Limit (signal kirishi; PENDING bo'lsa Limit tanlangan), summa USDT (+10/25/50/100% mavjuddan — Binance `info`, DF `available`), Futures — signal leveraji (yo'q bo'lsa 10x).
- Yuborish (`sgGo`, tasdiq bilan): Futures `fut_order {side, lev, margin, sl, tp}`; Spot `spot_order {side:buy, quote}` (TP/SL yo'q — izoh); DF `dftrade buy {amount, limit?, sl, tp}`. Manzil yo'q bo'lsa — ulash yo'riqnomasi va Birja bo'limiga tugma.
- i18n: `sig.open_cex` (bot), webapp `sg_*`. Sinov: brauzer `t_sg.py` (uchala manzil), tugma — qo'lda tekshirildi; `test_tracker.py` o'tdi.

## 354. Earn: "Delta Wear'dan kiyim xarid qiling" — 1000 DIP, xarid haqiqatan tekshiriladi
- Delta Wear (deltawear.co, repo `whaleuzb/deltawear-webhook`, Railway `dynamic-enchantment/perpetual-gentleness`): `POST /api/tc/purchase` (X-Api-Key = DW `TC_API_KEY`) — faqat `TASDIQ` holatidagi buyurtmalar; moslik: `orders.chat_id` = Telegram ID, yoki do'kon botidagi telefon (`telegram_users`), yoki buyurtma raqami + telefon (oxirgi 9 raqam) birga. Manzil qaytmaydi. DW commit ffbb7dc.
- Bu tomonda: `deltawear.py` (`purchases`), `config.DELTAWEAR_URL/API_KEY/REWARD` (bot servisida `DELTAWEAR_API_KEY` = DW `TC_API_KEY`). `ensure_dw_task` (ishga tushgandan 30 s) — Earn'da `kind='dw'` vazifa bir marta (1000 DIP, muddatsiz; 300 dagi qayta tekshiruvga tushmaydi — chat_id yo'q).
- `_app_diptask` → `_dw_task`: avtomatik topilmasa `DWNEED:` (ilova `dwSheet` — buyurtma raqami + telefon so'raydi); bitta buyurtma bitta odamga (`bot_settings dwclaim:<order>`), vazifa odamga bir marta (`dip_task_done`).
- Sinov: `test_354.py` 10/10, DW `test_dw.py` 9/9, brauzer `t_dw.py`.

## 355. Ilova ichida savdo — Bitget, BingX, MEXC ham (Binance bilan teng)
- Foydalanuvchi: "binanceda nima bo'lsa hammasi qolgan birjalarda ishlasin". `cex.TRADE_EX` = barcha 4 birja; `TRADE_IMPL[ex][op]` (Binance — eski `TRADE_OPS`), `TRADE_PERMS[ex]` (snapshot `trade: {spot, fut}`).
- Bitget v2 (`_bg_send` — JSON body imzosi `ts+METHOD+path+body`): spot place/unfilled/cancel/cancel-replace; mix place-order (presetStopSurplus/Loss — TP/SL order bilan), set-leverage (crossed), close-positions (100%) yoki reduceOnly/tradeSide close (qisman), orders-pending + orders-plan-pending (profit_loss), cancel-order / cancel-plan-order, place-pos-tpsl, modify-order. Ruxsatlar `spot/account/info.authorities` (stow/coow), bo'sh bo'lsa — ruxsat bor deb (xatoni birja qaytaradi).
- BingX (`_bx_send` — imzolangan query, POST/DELETE): spot order/openOrders/cancel, modify = bekor + yangi; swap v2 order (takeProfit/stopLoss JSON), leverage (side LONG/SHORT/BOTH), dual rejim (`positionSide/dual`, standart hedge), close — qarama-qarshi market (BOTH da reduceOnly), TP/SL — TAKE_PROFIT_MARKET/STOP_MARKET closePosition, modify = bekor + yangi. Ruxsat `account/apiPermissions` (1 spot, 3 perpetual), bo'lmasa — bor deb.
- MEXC: faqat Spot (v3, `_mx_send`); openOrders juftlik talab qiladi — balansdagi coinlar bo'yicha (≤15); modify = bekor + yangi. Futures buyurtma API'si MEXC tomonidan yopiq → `fut` ruxsati False, ilovada `tv_mexc_fut` izohi, Birja oynasida "MEXC yopgan".
- Order ID — MATN hamma joyda (`_oid`: harf/raqam/_-; Bitget/BingX 19 xonali, MEXC "C02__…"); ilovada onclick'larda qo'shtirnoqda, `+k.slice(1)` olib tashlandi.
- Ilova: `ex=='binance'` cheklovlari olib tashlandi (tvView, cexOpen ruxsatlari, cxOrders, tvSellAsset, aktivlar Sell); `cxEx()` — joriy birja (trOpen/trClose/trTpsl); `sgDests` — barcha birjalar (Futures: MEXC'dan tashqari, Spot: LONG). Bildirishnomalar orderlari ham barcha birjalarda.
- Bitget/BingX pozitsiyalarida `ps` (hedge tomoni). Sinov: `test_355.py` 30/30 (so'rov shakli, imzo, katta ID), `test_330` yangilandi (noma'lum birja — noex), brauzer `t_bg.py`. Haqiqiy API'da sinalmagan — birinchi orderlarni kichik summada tekshirish.

## 356. Rejalashtirilgan reklama: MT Community jamoaviy guruhga qabul (albom + tugma)
- Foydalanuvchi: 3 ta rasm + mamurjon.com dagi qabul ma'lumoti (mundarija, muddat) — 11-noyabr 09:00 (Toshkent) da "Mamurjon mt" kanali, News Trade (`NEWS_CHANNEL_ID`) va botda hammaga.
- Ma'lumot manbai: `https://mamurjon.com/api/config` (offline-group "Jamoaviy": 2–3 oy, $1299; `enrollEnd` 2026-11-15 23:59 +05; DIQQAT: o'sha paytda `available: false` edi). Narx postga qo'yilmadi.
- `announce/promo-2026-11-mt/{1,2,3}.jpg, caption.txt`; `promo_job` (har 60 s): `PROMO_AT` 04:00 UTC dan keyin, 6 soatdan kech emas, `PROMO_KEY` bayrog'i avval qo'yiladi. Albomga Telegram tugma qo'ymaydi → albom (3 rasm, izohsiz) + ostida TO'LIQ MATNLI post "📖 Batafsil" tugmasi bilan (mamurjon.com/#plans) — foydalanuvchi: "tugmali post bo'lsin, tugmada batafsil"; ogohlantirish qatori olib tashlangan. Bot foydalanuvchilariga: admin nusxasi → `run_broadcast` (`msg_ids` albom + `after` tugmali xabar).
- Sinov `test_356.py` 9/9. Broadcast paytida push qilinmasin (09:00 dan keyin ~2–3 daqiqa).

## 357. Bitunix birjasi (to'liq teng imkoniyat)
- `cex.py` (relay ham shu faylni ishlatadi): `_bu_sign`/`_bu` — imzo `sha256(sha256(nonce+ts+apiKey+saralangan "kalitqiymat"+bo'shliqsiz JSON body) + secret)`, sarlavhalar `api-key/nonce(32)/timestamp/sign`. Futures `fapi.bitunix.com`, spot `openapi.bitunix.com`.
- O'qish: `bu_spot` (spot API ochilmasa — kalit fyuchers hisobi orqali tekshiriladi, spot = bo'sh), `bu_fut` (available+frozen+margin+uPnL), `bu_pos` (`pid` = positionId, belgi narxi tickerdan), `bu_perms` = None (ruxsat API'si yo'q).
- `bu_depth`, `bu_hist` (yopilgan pozitsiyalar tarixi → REALIZED_PNL/COMMISSION/FUNDING_FEE), savdo: `bu_info`, `bu_fut_order` (leveraj + TP/SL bilan), `bu_fut_close` (to'liq — flash_close, qisman — CLOSE order), `bu_fut_open` (oddiy + TP/SL orderlar), `bu_fut_cancel`, `bu_fut_tpsl` (eski TP/SL bekor → pozitsiya TP/SL), `bu_fut_modify`, `bu_spot_*` (spot modify = bekor + qayta qo'yish).
- Ro'yxatlar: `EXCHANGES`, `TRADE_EX`, `TRADE_IMPL`, `TRADE_PERMS`; `_IMPL/DEPTH_EX/HIST_EX` ga fayl oxirida qo'shiladi. Relay `_PING`, `notify.py` nomi, ilova `CEX` (harf belgisi `BU`, rasmiy logo berilsa `CXL.bitunix`).
- Haqiqiy kalit bilan hali tekshirilmagan (sandbox birja hostlarini yopadi). Sinov `test_357.py` 31/31.

## 358. Bybit birjasi (V5, to'liq teng imkoniyat)
- `cex.py`: `_bb` — imzo `HMAC-SHA256(secret, ts + apiKey + recvWindow + (GET query | POST JSON))`, `retCode` ≠ 0 → ApiErr (10003/10004/10007/10010/33004 = auth, 10005 = noperm); CloudFront mamlakat bloki → `geo`.
- Hisob turi: avval `UNIFIED` (UTA) so'raladi, xato bo'lsa — klassik (`SPOT` + `CONTRACT`). UTA'da alohida futures balansi yo'q: spot = barcha tangalar, `fut = (totalPerpUPL, totalPerpUPL)` — jami ikki marta sanalmaydi. Klassikda futures = USDT `equity`.
- `bb_perms` / `bb_trade_perms` — `/v5/user/query-api` (Withdraw bo'lsa ulanmaydi; readOnly=1 → savdo yo'q).
- Savdo: `bb_fut_order` (set-leverage 110043 = o'zgarmagan, e'tiborsiz; "position idx" xatosida hedge `positionIdx` 1/2 bilan qayta), TP/SL — `/v5/position/trading-stop` (`"0"` = olib tashlash; 34040 = o'zgarish yo'q), pozitsiya TP/SL orderini bekor qilish ham trading-stop orqali; modify — `/v5/order/amend` (spot ham); spot market buy — `marketUnit=quoteCoin`.
- Tarix: `closed-pnl` (REALIZED_PNL = closedPnl + fee, COMMISSION = −fee; funding alohida yo'q) va spot `execution/list`; bir so'rov ≤ 7 kun → `_bb_windows` bo'laklab, 6 tadan parallel (relay 90 s chegarasi). Spot kursori `spot_t["_all"]`.
- Ro'yxatlar, relay `_PING`, `notify.py` nomi, ilova `CEX` (`BY`, #f7a600). Haqiqiy kalit bilan tekshirilmagan. Sinov `test_358.py` 33/33.

## 359. Birja logolari: Bybit
- `CXL.bybit` — rasmiy so'z-belgi (`@web3icons/core` paketidagi branded SVG), yangi `<full>FON|svg` formati: belgi butun doirani egallaydi (qora fon). Bitunix — foydalanuvchi bergan rasmiy logo (`CXL.bitunix`, `<png>` 112 px base64), rang #b9f641.

## 360. Guruh ↔ kanal: signalni ikkinchi joyga ham qo'shish — ilovaga qaytdi
- Foydalanuvchi: "kanalga ham signalni biriktirish, kanaldagi signalni guruhga biriktirish yo'qolib qolibdi". Bot tugmasi (`sigcopy:`, 173-band) joyida edi, lekin boshqaruv Mini App'ga ko'chgach ilovada bu amal YO'Q edi.
- `bot.signal_copy_do()` — umumiy yadro (bot tugmasi ham, ilova `copy` amali ham). `/api/app/open` har signalga `cp: {ws, name, ch}` beradi (faqat egasiga, ikkinchi workspace bor va hali nusxalanmagan bo'lsa). Ilovada: signal kartasi va terminalda "📢 Kanalga ham qo'shish" / "👥 Guruhga ham qo'shish" (`cpAsk` → tasdiq → `act(id,'copy',…,{ws})`), PENDING signalda ham.
- Tuzatildi: nusxaning o'zidan qayta nusxa (asl joyga ikkinchi marta qo'shib qo'yardi) — `copy_target` va `signal_copy_do` `copied_from` bo'lsa rad etadi.
- Sinov `test_360.py` 12/12.

## 361. Summa kiritilganda bo'sh summa (botdagidek) — ilovada
- Foydalanuvchi: "summa kiritayotganda bo'sh summani ko'rsat avvalgidek". Botda `alloc_prompt`/`free_lines` bor edi, ilovada faqat depozitning o'zi (yangi signal) yoki hech narsa (Summa, Qo'shish) chiqardi.
- `wsBusy(wid,fut)` — ochiq signallardagi `alloc` yig'indisi (spot/futures alohida; joriy workspace — `S.items`, boshqasi — `/api/app/open` bir marta, `S.busyC` keshi, `newSig()` da tozalanadi). `freeLine(w,fut)` → "Bo'sh: $X · Depozit $Y · Pozitsiyalarda $Z".
- Qo'yilgan joylar: yangi signal (summa maydoni ostida; joy almashtirilsa `ns_ws` onchange qayta chizadi), `askSize`, `askAdd` ($ rejimida).
- DIQQAT: `nsRender` HTML'i JS satri ichida — atribut ichidagi qo'shtirnoq `\'` bilan (birinchi urinishda butun skript yiqildi).
- Brauzer sinovi `t_free.py`: spot 150,622 / 200,622 / 50,000; futures 4,500 / 5,000 / 500.

## 362. Dip Funded: har bir tangaga ulush chegarasi, 100% = chegaragacha
- Dip Funded qoidasi (`delta-prop/trading.py`: `FULL_ALLOCATION={"BTC","ETH"}` → equity'ning 100%, boshqalari `DEFAULT_ALLOCATION=0.5`; pozitsiya + shu tangadagi ochiq limitlar + yangi xarid). Holat javobida `alloc` bor — `dfapp.state_json` uni o'tkazadi (yo'q bo'lsa shu standart).
- Ilova: `dfLim(ds,b)`, `dfMaxBuy(ds,b)` = min(bo'sh/1.004 (komissiya 0.4%), equity×chegara − pozitsiya×narx − limitlar), sentgacha pastga. Savdo ekrani (DF): `info.maxq`, "Maks." qatori USDT'da + qoida izohi; `tvPct(100)` aynan maks.ni qo'yadi (boshqa foizlar maks.dan). Terminal BUY oynasi (`dfBuySheet`): "Maks.: $X", 10/25/50/100% maks.dan.
- Brauzer sinovi `t_dflim.py`: BTC 6,175.79 (bo'sh pul cheklaydi), SOL 4,335.10 (50% − pozitsiya), ETH 6,175.79.

## 363. Chat widjetlari (Telegram Bot API 10.4) — 1 pozitsiyalar, 2 tezkor savdo, 4 Dip Funded, 5 DIP
- Rasmiy hujjat: core.telegram.org/bots/widgets (Default muhitga `core.telegram.org` ruxsati qo'shildi). Asosiylari: HTML ≤ 32 KB, zlib-9 da ≤ 4096 bayt; QuickJS sandbox, TARMOQ YO'Q, `input` yo'q (faqat `<button>`), vertikal surish yo'q; holat `chat_data`/`public_data` ≤ 1024 bayt va uni FAQAT bot yozadi; `TelegramWidget.request(1-64 bayt)` → `widget_query` → `answerWidgetQuery(data ≤ 1024)` 15 s ichida; foydalanuvchi + bot uchun 5 so'rov / 5 s; prod'da FAQAT bot bilan shaxsiy chat (guruh, inline va forward — test serverda).
- `widgets.py`: HTML shablonlar (`_CSS`, `_JS` umumiy: `Q()` so'rov, `T2()` ikki bosishli tasdiq, delegatsiya `data-a/data-v`, ko'rinib turganda har 20 s `RQ()` fon so'rovi), `build_html(kind, lang, link)`, `send()` (`sendWidget` — `bot.do_api_request`, PTB 21.9 bu usullarni bilmaydi), `answer()` (≤ 1000 bayt, ro'yxat oxiridan qisqartiriladi), `handle()`.
- So'rovlar: `r` → pozitsiyalar; `be:SID`, `pc:SID:50`, `cl:SID` (`can_manage_signal`, `act_be/act_partial/act_close`); `i:SID:EX:MKT` / `o:SID:EX:MKT:PCT` → web `/api/internal/wtrade` (X-Internal = sha256("wtrade:"+BOT_TOKEN)); `r:ACC` → Dip Funded (`dfapp`); `dr` → DIP; `ck:TID` → `_app_diptask` (Delta Wear `dw` vazifasi widjetda yo'q).
- Bot: `on_widget_update` (TypeHandler, group −2, `update.api_kwargs["widget_query"]`), `allowed_updates` ga `widget_query`, `shared_widget_query` qo'shildi. `/widgets` (`/vidjet`), asosiy menyuda "🧩 Chat vidjetlari" (`wg:menu`), `/start tw_<sid>` — savdo widjeti; guruh signal postida ikkinchi tugma "⚡ Chatda savdo".
- DIQQAT: bot `python bot.py` (`__main__`) — `widgets._B()` ishlab turgan modulni oladi; `import bot` modulni ikkinchi marta yuklardi.
- Web `api_wtrade`: info (bo'sh summa, narx), order: futures — marja = bo'sh × %, signal leveraji (yo'q bo'lsa birjadagi/10), SL + keyingi TP; spot — USDT summasi; 100% da 2% zaxira. `cex_orders` ga `via: widget`.
- Sinovlar: `test_363.py` 23/23 (Postgres; bot + web), `t_wg.py` brauzerda soxta `TelegramWidget` bilan (4 widjet × qorong'i/yorug', bosishlar). Siqilgan hajm 1.5–1.9 KB. Haqiqiy Telegram (QuickJS) ichida hali sinalmagan.

## 364. Widjetlar — Trade Controller uslubida
- Foydalanuvchi: "ranglarini bizning stilga moslab". `widgets._CSS`: fon body'da (hujjat: butun pufakni bo'yaydi) — `#13150f→#070807` gradient + chap tepada lime nur; urg'u Acid Lime `#c2f23a`, qizil `#ff5c5c`, ikkinchi darajali matn `rgba(200,205,194,.62)`; oynasimon qatorlar `.r`, pill chiplar `.c`, tugmalar `.p` (lime) / `.d` (qizil); sarlavhada belgi `.lg` (TC/⚡/DF/💎). Yorug' mavzuda ham bir xil (brend kartasi).
- Qo'shimcha: pozitsiyalar sarlavhasida jami $ P&L; har qatorda tanga belgisi va "SL → TP chizig'i" (`_track`: narx `q` va kirish `e` 0..1, TP matni — qator oxirida 3 maydon); savdo widjetida Kirish/SL/TP bloki va katta summa; DF shkalalari lime → sariq (50%) → qizil (75%).
- Siqilgan hajm 2.2–2.5 KB (≤ 4096). `t_wg.py` 4 × 2 mavzu, xatosiz.

## 364-2. Widjetlar: grafik + SL/TP surish, turnir, referal, guruhdagi jonli karta
- (1) Pozitsiya qatori ochilganda 📈 → `ch:SID` → `chart_data()`: oxirgi 40 sham (signal TF), har qiymat 0..4095 ga 2 belgili base64 (`_AB`) bilan kodlanadi (320 belgi), oraliq shamlar + kirish/SL/TP (2.5×dan uzoq chiziqlar diapazonga kirmaydi). Javob `{"g": …}` (alohida, D o'zgarmaydi). Widjetda SVG (`CH()`), chiziqlar: kirish, SL, TP.
- (2) Vertikal surish widjetda TAQIQLANGAN → grafik ostida gorizontal surgich (`.sl`, `touch-action:pan-y`, pointer capture): chap = past, o'ng = baland narx; surilganda faqat `#ed` chizig'i va `#kn` tutqich DOM'da yangilanadi (to'liq qayta chizish pointer capture'ni yo'qotadi). "Saqlash" → `sl:SID:P` (`act_sl`) yoki `tp:SID:P` (`act_tps`, joriy maqsad `tps[tp_hit]` almashtiriladi).
- (7) `tour` widjeti: `tr` → Dip Funded turniri (top-10, `dipfunded.cached_tour`) va ichki turnir (top-10 + "Siz: #o'rin"), ikki yorliq. (10) `ref` widjeti: `rf` → takliflar, shu hafta, ishlab topilgan DIP (`dip_ledger.reason='referral'`), havola, "Ulashish" (`t.me/share/url`, ≤ 256 belgi) va "Nusxa".
- (11) `sig` — guruhdagi jonli signal kartasi. Prod'da guruhga widjet hali TAQIQLANGAN (test server) → `WIDGET_GROUPS=1` bo'lgandagina: `publish_signal` guruh postiga javob sifatida yuboradi (so'rovsiz), `gw:<sid>` = "chat:msg"; `group_sig_job` (60 s) holat o'zgargandagina `editMessageWidgetData` (1 xabar limiti), yopilganda oxirgi tahrir va ro'yxatdan chiqarish. Kanalga widjet mumkin emas.
- `answer()`: `g=` (grafik) va xabar uchun bayt byudjeti (`_fit(…, 1010 - len(m))`).
- DIQQAT hajm: pos widjeti siqilganda ~3.7 KB (chegara 4096) — unga yangi narsa qo'shishdan oldin `packed_size` ni tekshiring (`test_364.py` 7 tur × 3 til tekshiradi).
- Sinov: `test_364.py` 14/14, `test_363.py` 23/23, brauzer `t_wg2.py` (grafik 40 sham, surgich → `sl:101:99500`, ulashish/nusxa, guruh kartasi).

## 365. Guruhdagi jonli signal kartasi — standart YOQILGAN, o'zini o'zi tekshiradi
- Prod'da widjet guruhga hali qabul qilinmaydi (test server). Bayroqni qo'lda yoqishni kutmaslik uchun: `widgets.GROUPS` endi standart `True` (`WIDGET_GROUPS=0` — butunlay o'chirish).
- Har yangi signalda `send_group_sig` yuborib ko'radi. Telegram rad etsa (`_gw_result(False)`), `gw_retry_at` = hozir + 12 soat — shu orada urinmaydi (har signalda xato spami yo'q). Guruhning o'z xatolari (`_GW_LOCAL`: bot chiqarilgan, huquq yo'q, chat topilmadi, mavzu) kutish qo'ymaydi.
- Birinchi muvaffaqiyatda `gw_live` yoziladi va adminlarga bir marta xabar boradi; keyin kartalar `group_sig_job` (60 s) bilan yangilanadi. Kanalga hech qachon urinmaydi.
- Sinov `test_365.py` 11/11.

## 366. Guruh kartalari har 30 soniyada
- `GW_EVERY = 30` (job oralig'i). Telegram guruhga ~20 xabar/daqiqa; har `editMessageWidgetData` = 1 xabar → guruh boshiga siklda ≤ `GW_PER_CHAT = 10` (≈ 20/daqiqa), yopilganlar ham shu chegarada. Navbat `_GW_AT` bo'yicha (eng uzoq kutgan birinchi) — ortib qolgani keyingi siklda. Flood/RetryAfter → sikl darhol to'xtaydi. Faqat ma'lumot o'zgarganda tahrir.
- Sinov `test_366.py` 8/8.


## 367. Terminal grafigi — TradingView Lightweight Charts (Dip Funded terminalidagi kabi)
- Foydalanuvchi (skrinshot, APTUSDT): "chartni surish, ko'rishda qiynalyapman — Dip Funded'dagi chart kodlaridan foydalan, unda deyarli TradingView'dek". Sabab: o'z SVG grafigi (`termScale`) shkalaga BARCHA chiziqlarni kiritardi — uzoq TP (0.9462) shamlarni pastga siqib qo'ydi; pan/zoom qo'lda yozilgan edi.
- Endi: `static/vendor/lightweight-charts/lightweight-charts-4.2.3.js` (Apache-2.0, LICENSE yonida; delta-prop'dagi bilan bir xil) — `/lwc.js`, kerak bo'lganda yuklanadi (`lwLoad`). Uchala terminal (signal, birja, Dip Funded) bitta kod: `termSvg` → `#tlw` joy tutqich, `termBind` → `lwMount(g)`, `termRedraw` → `lwLines(true)`.
- Shkala: `autoscaleInfoProvider` — shamlar + faqat 1.2× oraliqdagi chiziqlar (Dip Funded 0.6× ishlatadi; bizda kirish/SL ko'rinib tursin), LIQ (`ns`) kirmaydi. Uzoq chiziqlar — chetda "▲/▼" yorliq (18px qadam bilan yig'iladi), ulardan ham surish/✕ ishlaydi.
- Pan, pinch, narx o'qini cho'zish, ikki marta bosish — kutubxonaning o'zi; `handleScroll.vertTouchDrag:false` (sahifa vertikal aylanadi).
- Chiziq surish (`lwDown`): yorliq yoki o'ngdagi ⇕ tutqich; telefonda birinchi teginish TANLAYDI (`LW.arm`, 6 s, "lw_armed"), ikkinchisida suriladi (Dip Funded `armLine` kabi); sichqonchada darhol. Surilayotganda `handleScroll/handleScale` o'chadi. Qo'yilganda `g.pend` → mavjud "Saqlash / Bekor" oqimi (`termSave` → signal/`cxSave`/`dfSave`). ✕ — `cxLineX/dfLineX` (ikki bosish, `g.xarm`).
- Grafik obyekti saqlanadi (`LW.el` yangi `#tlw` ga ko'chiriladi) — 15 s yangilanishda qayta yaratilmaydi. Ko'rinish o'ng chetga nisbatan (`g.vr={span,right}`) — yangi sham kelsa grafik u bilan suriladi. DIQQAT: grafik DOM'ga tushmasdan o'lchami 0 — oraliq 60 ms va 400 ms dan keyin yana qo'yiladi (`lwView`), aks holda kutubxona minBarSpacing bilan butun tarixni ko'rsatib, oxirgi shamlarni kesardi.
- Belgilar (`termMarks`) → `series.setMarkers` (xarid ▲ oq, sotuv ▼ sariq); oxirgi sham `i.price` bilan yangilanadi.
- Yo'l-yo'lakay: `tvLoad` — birja `info` javobidagi `sym` boshqacha bo'lsa Savdo ekrani cheksiz qayta so'rardi (`tvView` → `tvLoad` → `tvRe`); endi so'ralgan `sym/mkt` saqlanadi.
- Sinov: `t_lw.py` (APTUSDT: shamlar to'liq balandlikda, TP chetda ▲, sichqoncha bilan SL surish → pend, teginish → tanlash, TF, qayta chizishda grafik o'sha obyekt), `t_cxc.py` (✕, limit surish, + Limit, spot), `t_dfx.py`, `t_cxw.py`.


## 368. Narx o'qida vertikal masshtab (telefonda) ishlamasdi
- Foydalanuvchi: "pastga-yuqoriga qisqartirish ishlamayapti, narxlar ustida suring — qisqarmayapti". Sabab: 367 da sahifa aylanishi uchun `handleScroll.vertTouchDrag:false` qo'yilgan edi — Lightweight Charts'da bu NARX O'QIDAGI teginish bilan cho'zishni ham o'chiradi (CDP touch sinovida tasdiqlandi: oraliq o'zgarmadi; yoqilganda 0.52–0.62 → 0.47–0.67).
- Endi `handleScroll` standart (Dip Funded va TradingView kabi): grafik ustida vertikal surish grafikni suradi, sahifa grafikdan tashqarida aylanadi. Narx o'qida 2 marta bosish — avtomasshtabga qaytish (kutubxona). `t_lw2.py` — CDP touch bilan narx o'qini tortish sinovi.

## 369. Yangi signal: "Tekshirish → Tahrirlash / Yuborish" qaytdi + TP/SL/limit foizlari hamma joyda
- Foydalanuvchi: "signal kiritganda tekshirish, o'zgartirish va keyin yuborish yo'qolib qolgan — faqat bot hisoblarida (birja uchun shart emas). TP, SL va limitga qo'yayotganda necha foizligi ko'rinsin — pozitsiya ochilayotgan hamma joyda."
- Bot: `_app_newsig` `dry=1` — xuddi shu tekshiruvlar (juftlik, narx, `parsing.validate`, huquq), lekin post qilmaydi; normallangan qiymatlar + joriy narx JSON qaytadi.
- Ilova: forma tugmasi "Tekshirish ›" → `nsSend` (dry) → `nsPrev` sahifasi: Lightweight Charts mini-grafik (shamlar `dfcandles`, kirish/SL/TP chiziqlari foiz bilan, shkala hamma chiziqni sig'diradi), Kirish (limit — joriy narxdan %), SL/TP (natija %, leverajli ROI, R:R), summa va risk $. "✏️ Tahrirlash" → forma (qiymatlar saqlangan), "✅ Signal berish" → `nsPost` (haqiqiy).
- Foiz yordamchisi: `pcF/pcT/pcH`, `ph(el)` (kiritish ostidagi `.ph`), `phA(ref,dir,lev,multi,refid,rk)` atributlari, `phAll` (`sheetOpen` o'zi chaqiradi), `PHR` (dinamik asos: `ns` — juftlik narxi, `tv` — Savdo narxi, `tvm` — bozor narxi). dir: 1 LONG / −1 SHORT (natija), 0 — "joriy narxdan" oddiy farq.
- Qo'yilgan joylar: yangi signal formasi (kirish, SL, TP — kirishdan; market'da juftlik narxidan), signal boshqaruvi (stop, TP, TP/SL, kirish, limit qo'shish), Savdo ekrani (limit narx, TP/SL, tezkor ±% tugmalari ham), Dip Funded BUY (limit, SL, TP), "Birjamda ochish" (kirish, SL, TP), grafikda chiziq surilganda yorliqda (`lwRef`) va saqlash panelida (`pendPc`).
- Sinov: `test_369.py` 5/5 (dry post qilmaydi, xato qaytadi, market narxi, haqiqiy yuborish), brauzer `t_369.py` (forma foizlari, tekshirish sahifasi, Tahrirlash → qiymatlar joyida, Yuborish), `t_cxc.py` (Savdo, saqlash paneli), `t_dfx.py` (DF BUY), `t_lw.py` (surish yorlig'i).

## 370. Binance Stocks — haqiqiy AQSh aksiyalari/ETF + bStock tokenlar (Savdo → "Aksiya")
- Foydalanuvchi: "binanceda aksiyalar savdo bor ekan — bStocks va real stock savdolar ularni ham qo'sha olamizmi?"
- Manba: rasmiy SDK (`@binance/stocks` 1.0.8, PyPI `binance-sdk-stocks` 1.8.1) — developers.binance.com WAF ortida, o'qib bo'lmadi. Endpointlar `/sapi/v1/equity/*`, oddiy Binance kaliti + HMAC, parametrlar camelCase.
- `cex.py` (`STK_OPS`, faqat `ex == "binance"`, boshqasida `ApiErr("bad")`): `stk_list` (exchangeInfo + tokenized-assets, 1 soat kesh), `stk_quote`, `stk_info` (narx, bid/ask, qoidalar `fx`, USDC qoldig'i, bStock kodi), `stk_order` (BUY MARKET — `notional` USDC; boshqalar — `quantity`, qadam/min/kasr tekshiruvi; LIMIT — price 2 xona, `tradingSession` RTH/EXTENDED/24H, `timeInForce` DAY/GTC, kasr GTC + RTH → EXTENDED; `tokenize` ixtiyoriy; `walletType` MAIN), `stk_open`, `stk_cancel`, `stk_disc` (bir martalik disclaimer), `stk_mint`/`stk_redeem` (aksiya ↔ bStock). Qoldiq endpointi YO'Q → `stk_hold` portfelni `trade/history`dan yig'adi (o'rtacha narx, realizatsiya), joriy narx kotirovkadan, bStock token qoldig'i spot hisobdan.
- `TRADE_READ`: stk_list/quote/info/hold/open. `webapp._TRADE_ARGS` += session, tif, tok, asset.
- Ilova (`webapp.html`): Binance Savdo seg'iga 3-tugma "Aksiya" (`T.mkt='stk'` → `stkView`). Aksiya tanlash (qidiruv, bStock/kasr belgisi), Bid/Ask (har ~6 s `stkQ`, DOM'ni joyida yangilaydi — `tvPoll` stk'da depth so'ramaydi), Buy/Sell, Market/Limit, foiz chiplari, limitda joriy narxdan % (`phA`), sessiya/TIF chiplari, "bStock tokeniga aylantirish" belgisi, tasdiqlash; portfel (qty, avg, qiymat, uPnL, mint/redeem tugmalari, bosilsa Sell), ochiq orderlar (✕). Disclaimer xatosi kelsa "Shartlarni qabul qilish" oynasi.
- Paritet istisnosi: aksiyalar faqat Binance'da bor (boshqa birjalarda bunday API yo'q) — parity qoidasi bu bo'limga taalluqli emas. Bybit/Bitget'dagi aksiya perp'lari oddiy futures juftligi sifatida mavjud oqim orqali ishlaydi.
- Real kalit bilan tekshirilmagan; Binance Stocks faqat ruxsat etilgan mamlakatlar foydalanuvchilari uchun (AQSh rezidentlari emas).
- Sinov: `test_370.py` 20/20 (so'rov shakllari, kasr/min, portfel hisobi, disclaimer, mint/redeem, boshqa birja rad), brauzer `t_stk.py` (seg, buy market/limit, kotirovka yangilanishi, tanlash, mint, Spot'ga qaytish).

## 371. Ilova navigatsiyasi — tartibli tarix (stack), «Orqaga» bitta oldingi sahifaga qaytaradi
- Foydalanuvchi: "harqanday sahifadan ortga tugmasini bosganimda dip bo'limiga o'tib qolyabti. Sahifalar ketma-ketligini tartibli saqlaydigan qil, ortga qaytganda bitta avvalgi sahifaga qaytsin."
- Avval: Telegram BackButton faqat ochiq sahifani (`#page`) yopardi, bo'limlar orasidagi o'tish tarixi yo'q edi.
- Endi (`webapp.html`): `S.nh` — holatlar stack'i `{tab, cur, re, key, y}` (40 tagacha). `navPush()` har bir o'tishdan oldin chaqiriladi: `go(tab)` (`go(tab,1)` — yozmasdan), workspace/birja tanlovi (`wsSel`), `pickWs`/`cexGoWs`/`dfGo` va barcha sahifa ochuvchilar (`openGroup, cxTerm, cxStats, openTerm, dfTrades, dfTerm, newSig, openRef`) — `navWrap` ularni o'raydi va qayta ochish funksiyasini (`S.pageRe`) eslab qoladi; bir tick ichidagi ikkinchi push e'tiborsiz (`NAVT`).
- `navBack()` (BackButton'ga init'da BIR marta ulanadi): ochiq sheet bo'lsa — avval uni yopadi; aks holda stack'dan bittasini olib bo'lim/workspace/sahifani (oldingi sahifa bo'lsa — qayta ochib) tiklaydi, scroll joyi ham qaytadi. `backSync()` tugmani ko'rsatadi/yashiradi (tarix, sahifa yoki sheet bo'lsa — ko'rinadi; aks holda Telegram X).
- `closeGroup()` = sahifadagi ‹ tugmasi → `navBack`. Faqat yashirish kerak bo'lsa — `pageHide()` (signal yuborilgandan keyin, terminal → Savdo limit, `dfGo`).
- Sinov: brauzer `t_nav.py` (signals → top → dip → referal → orqaga ×3; home → statistika → terminal → sheet → ‹ → orqaga ×3), `t_cxc.py`, `t_369.py`, `t_stk.py`.

## 372. Signal va natija postlari — rich xabar, «🤖 Trade Controller orqali» matn ichidagi tugma
- Foydalanuvchi (OnePC kanalidagi rich postni ko'rsatib): "pnl natijasi va signal yuborganda pastdagi Trade Controller orqali ni shunga o'zgartiraylik… yonida premium emoji ham tursin va shunday link".
- Matn ichidagi tugma (`<tg-button>`) faqat Rich Messages'da bor (Bot API 10.1+, `sendRichMessage`). Guruh/kanal signal posti (yangi + nusxa) va natija posti `rich_send` orqali: `<img src="tg://photo?id=p1"/>` (file_id yoki `attach://` yangi rasm) + paragraflar (`rich_html`: bo'sh qator → `<p>`, qator → `<br>`, blockquote/pre bo'lsa — eski format) + oxirida `promo_button` (`style="primary"`, ichida `PROMO_EMOJI` premium emoji yoki 🤖, egasining referal havolasi). Pastdagi inline tugmalar (`reply_markup`) saqlanadi.
- PTB 21.9 metodni bilmaydi → `bot.do_api_request("sendRichMessage")`; javob `Message.de_json`.
- Xavfsizlik: `RICH_POSTS=1` (Railway, bot servisi) bo'lmasa o'chiq. Rich yuborilmasa → post ESKI formatda (rasm+caption, `promo_line` havolasi) ketadi; 3 ta ketma-ket xatodan keyin jarayon oxirigacha o'chadi. Natija postiga eski formatda ham `promo_line` qo'shildi.
- Bu postlar keyin tahrirlanmaydi (hodisalar — alohida javoblar), shuning uchun faqat yuborish o'zgardi. News Trade (jonli grafik tahriri) — o'zgarmagan.
- `/richtest` (super-admin): namunaviy signal postini rich formatda O'ZIGA yuboradi, xato bo'lsa Telegram javobini ko'rsatadi.
- Eslatma: eski Telegram ilovalari rich xabarni ko'rsatmasligi mumkin — foydalanuvchiga aytilgan.
- Sinov: `test_372.py` 16/16 (HTML konvertatsiya, tugma+premium emoji, sukutda o'chiq, so'rov shakli, attach multipart, style serializatsiya, xato → zaxira, 3 xatodan keyin o'chish).
- Tuzatish: foydalanuvchi "orasida bo'sh joylar bo'lsin" — `rich_html` endi bitta `<p>`, har qator `<br>` (bo'sh qatorlar oddiy postdagidek saqlanadi); alohida `<p>` paragraflar rich'da zich chiqqan edi.

## 373. Guruh/kanal postlaridagi emojilar → premium (custom) emoji (`/emoji`)
- Foydalanuvchi: "postdagi hamma emojilarni premiumga o'tqiza olamizmi?" → "ha".
- Super-admin botga `/emoji <premium emojilar>` yuboradi: xabardagi har bir `custom_emoji` entity matni — uning oddiy emojisi (kalit, VS16 olib tashlanadi) → `custom_emoji_id`. `bot_settings["premium_emoji"]` (JSON), ishga tushganda `promo_emoji_job` boshida `pemo_load()`. `/emoji` — ro'yxat (oldindan ko'rinish bilan), `/emoji clear` — tozalash.
- `pub()` (guruhga ketadigan har bir matn: signal, nusxa, natija, hodisalar) oxirida `premoji()` — xaritadagi emojilarni `<tg-emoji emoji-id>` bilan o'raydi; mavjud `<tg-emoji>` va teglar ichiga tegmaydi. Faqat `PROMO_EMOJI` sinovi o'tgan bo'lsa (bot custom emoji ishlata oladi). Oddiy va rich formatda ishlaydi; `/richtest` namunasi ham.
- Sinov: `test_373.py` 8/8.

## 374. Tanga logotiplari: signal kartalarida + ~1800 tanga
- Foydalanuvchi: "Tokenlar logolarini bot ichida ko'rinmayabti".
- Sabab: (1) Signallar ro'yxatidagi kartalarda (`sigCard`) tanga belgisi umuman yo'q edi; (2) `coinIc` faqat `static/coins/*.svg` (115 ta) — qolganlarida harf.
- Tuzatish: `sigCard` sarlavhasida `coinIc(i.symbol,30)`. `static/coins/w3i.json.gz` — "@web3icons/core" 4.0.59 tokens/branded (MIT, 1789 ta, {TICKER: svg}, 1.7 MB); `webapp.COINS` = mahalliy ∪ w3i, `/coins/{c}.svg` avval mahalliy faylni, keyin w3i'ni beradi. `coinIc`: ro'yxatda yo'q bo'lsa `1000PEPE`/`1MBABYDOGE` kabi prefiks olib tashlanadi. Topilmasa — avvalgidek harf.
- Sinov: brauzer (guruh signallari: btc/eth/sol/epic rasmlari yuklandi), `test_app`, `t_cxc`.
- Qo'shimcha (foydalanuvchi: "chiqmadi"): logotip guruh sahifasining ochiq/yopilgan savdolari, Turnir ochiqlari va birja pozitsiya kartalariga ham qo'shildi (avval faqat terminal/Savdo/orderlarda edi). Brauzerda tekshirildi.
- 374-2 (foydalanuvchi skrinshoti: SPCXONUSDT, MEGAUSDT — harf): to'plamda yo'q tiker uchun `coinIc` `/coinx/<tiker>` ga so'raydi; server (`coin_ext`) CoinGecko `/api/v3/search` dan bir xil tikerlilarning bozor qiymati bo'yicha eng yuqorisini tanlab "large" rasmni oladi, `bot_settings["cimg:<tiker>"]` ("ct|base64") va xotirada keshlaydi; topilmasa `none:<ts>` (3 kun), vaqtinchalik xato (429/timeout) keshlanmaydi. Brauzerda 404 bo'lsa `onerror` → harf, `S.cxBad` qayta so'ramaydi. Sinov: `test_374.py` 7/7, brauzer (mega → rasm, spcxon 404 → harf).
- 374-3 (juftlik tanlash oynasi — TRUMP, ZRO, WIF, BONK, WLFI harf; loglarda ~50 parallel /coinx, ko'pi 429 → 404): `_cg_map` — `/coins/markets` 8 sahifa (eng yirik ~2000, tiker→large rasm URL, bazada `cg_map` 1 kun, ishga tushganda `cg_map_warm` fonda tuzadi); rasm CDN'dan. Xaritada yo'qlari — `search` navbat bilan (2.5 s, navbat >6 → darhol 404, keshlanmaydi). Sinov `test_374.py` 12/12.

## 375. Bosqich xabaridan "(+10% bosqichi)" olib tashlandi
- Foydalanuvchi: "📈 MEGAUSDT — joriy natija: +10.36% (+10% bosqichi) — 10% bosqichini olib tashla, kerak emas".
- `i18n` `ms.step` (uz/ru/en): oxiridagi `({band:+d}% bosqichi)` / `(рубеж …)` / `(… step)` olib tashlandi. Xabar mexanizmi (`milestone_job`, har ±5/10% da) o'zgarmagan; `band` argumenti uzatilaveradi, matnda ishlatilmaydi.

## 376. «Birjamda ochish» → Dip Funded: tanga chegarasi (100%/50%) qat'iy
- Foydalanuvchi: "Birjamda ochish tugmasidan keyin dipfundedda max bosilsa 10k hisob 100% belgilanyabti. Dip Funded'da faqat ishonchli tokenlarda 100%, qolganlarida maks 50% — Dip Funded API'sidan o'qib, qat'iy chegara bilan belgila."
- `sgAvail` (Dip Funded): `g.av = dfMaxBuy(S.dfs, tanga)` (362 dagi: `equity × dfLim − pozitsiya − ochiq limitlar`, naqd/1.004 dan oshmaydi; `dfLim` — `S.dfs.alloc` = Dip Funded API `alloc`, zaxira {full:[BTC,ETH], default:0.5}), `g.dfp` — foiz. «Mavjud» va 10/25/50/100% shu chegaradan; ostida `df_lim_note` izohi. `sgGo`: summa chegaradan oshsa — yuborilmaydi, toast "Max $…". Dip Funded serveri ham o'zi tekshiradi.
- Sinov: brauzer `t_sgdf.py` (GRASS → $5,000 / 50%, 100% → 5000, 9000 → rad; BTC → $9,960 / 100%).

## 377. «Orqaga» grafik amallariga emas, sahifalarga; grafikda alohida «↶» (avvalgi ko'rinish)
- Foydalanuvchi (Dip Funded GRASS terminali): "chartda biror harakat qilsam, ortga qaytmoqchi bo'lsam chartdagi necha o'zgartirish qilingan bo'lsa shuncha ortga qaytyabti. Ortga qaytish tizim ichidagi oynaga ta'sir qilishi kerak. Chartga avvalgi holat tugmasini alohida kichkina qo'shsa bo'ladi."
- Brauzerda takrorlanmadi (TF, chiziq surish/saqlash, + Limit — stack o'smadi), shuning uchun himoya: `navSame(e)` — joriy holatga teng yozuv `navPush`da qo'shilmaydi va `navBack`da tashlab o'tiladi (bir sahifa ketma-ket bir necha marta yozilsa ham bir bosishda chiqadi).
- Grafik tarixi alohida: `S.page.uh` (30 tagacha) — `termTf` oldidan va har surish/kattalashtirish seriyasidan oldin (`subscribeVisibleLogicalRangeChange`, 700 ms jimlik = yangi qadam; yuklash/o'lcham o'zgarishidan keyingi 900 ms e'tiborsiz — `LW.qu`) `{tf, vr, as(autoScale)}` yoziladi. `lwUndo()` — TF boshqa bo'lsa `termTf` (`LW.noUndo`, `g.vrKeep` → `lwData` shu ko'rinishni qo'yadi), aks holda `g.vr` + `lwView`; narx shkalasi avval avto bo'lgan bo'lsa qayta avto. Tugma «↶» — TF chiplari qatorining o'ng chetida (`#lwu`), tarix bo'sh bo'lsa yashirin; uchala terminalda (signal, birja, Dip Funded).
- Sinov: brauzer `t_lwu.py` (4h → surish ×2 → ↶ ×3 → 1h asl ko'rinish; «Orqaga» — bir bosishda chiqadi), `t_nav2/t_nav3` (stack o'smaydi), `t_nav`, `t_cxc`.
- 2026-11-15: foydalanuvchi so'rovi bilan Railway bot servisida `RICH_POSTS=1` yoqildi (guruh/kanal signal va natija postlari — rich).

## 378. Ko'z tugmasi — hisoblar/summalarni yashirish
- Foydalanuvchi: "hisoblarni ko'z tugmasi orqali yashirish funksiyasini qo'shaylik".
- Tepadagi panel: «Bot» yonida `#eyeBtn` (ko'z / chizilgan ko'z SVG, `eyeIc`). `hideTog()` → `S.hide`, `localStorage tc_hide` (qurilmada eslab qolinadi); qayta chizish: `render()` + ochiq sahifa (term/cxst/ns/guruh) + «Birjamda ochish» oynasi. Ochiq rejimda (Telegram tashqarisi) tugma yashirin.
- Yashiriladi (`••••`): `fm()` (±$ foyda/zarar), `f0()` (depozit/summa), yangi `mn()` — balans joylari (birja jami/Spot/Futures, aktivlar USD, marja, mavjud qoldiq, Dip Funded equity/balans/bo'sh/kunlik/maks. zarar/maqsad, hisoblar ro'yxati, aksiya portfeli qiymati/uPnL, USDC/USDT, ws tanlovidagi birja jami). Narxlar, foizlar, kiritish maydonlari va tasdiqlash xulosalari ko'rinadi.
- Sinov: brauzer `t_eye.py` (yoqilgach sahifada `$<raqam>` qolmaydi — birja Bosh, guruh Bosh, Signallar; qayta yuklashda saqlanadi; o'chirish), `test_app`, `t_cxc`.

## 379. Telegram ichida sahifadagi «‹» yashirildi
- Foydalanuvchi (terminal skrinshoti, Telegram «Orqaga» ostidagi ‹ belgilangan): "bu tugma nega kerak?"
- Sahifa sarlavhasidagi `.ghd>.bk[onclick="closeGroup()"]` Telegram'ning «Orqaga» tugmasi bilan bir xil ish qilardi. Telegram ichida (initData + BackButton, 6.1+) `<html class="tgb">` → bu tugma yashirin; oddiy brauzerda (ochiq rejim) ko'rinadi. Ichki qadamlar (`nsRender` — tekshiruvdan formaga, `openDf(1)`) qoladi.
- Sinov: brauzer `t_bk.py` (terminal, statistika — display:none).

## 380. Grafik ochiq bo'lsa «Orqaga» uni to'liq yopadi
- Foydalanuvchi: "Chartda bitta o'zgarish qilsam va qaytish bossam baribir oldingi o'zgarishga qaytaryabti." (377 dan keyin ham; brauzerda takrorlanmadi.)
- `navBack`: `S.page.id=='term'` bo'lsa — saqlanmagan `pend/drag` bekor, stack'dan har qanday terminal yozuvi (`openTerm|cxTerm|dfTerm:`) tashlab o'tiladi → bir bosishda grafikdan oldingi bo'lim/sahifaga. Grafik ichidagi qaytarish — faqat «↶» (377). `navWrap` kaliti argumentlarni satrga keltiradi (364 va "364" — bitta kalit).
- Sinov: `t_lwu2.py` (stack'ga qo'shimcha terminal yozuvlari kiritilganda ham bitta «Orqaga» → Signallar), `t_nav`.

## 381. TUZATISH: ilovadan signal yuborishda xato ("'bytes' object has no attribute 'seek'")
- Foydalanuvchi: "acu ga signal bermoqchi edim error chiqdi". Loglar: `_app_newsig → publish_signal → rich_send → photo.seek(0)` — ilova grafik rasmini `bytes` qilib uzatadi; 372 dagi `rich_send` BytesIO kutgan. Xato `publish_signal`da signal bazaga yozilgandan KEYIN, guruh postidan OLDIN chiqqani uchun #781, #783–#786 bazada yaratilib, guruhga chiqmay qolgan.
- `rich_send`: rasm bytes/BytesIO/fayl — hammasi `io.BytesIO(raw)` nusxaga (asl obyektga tegilmaydi, zaxira yo'l qayta o'qiy oladi); tayyorlash bosqichidagi HAR QANDAY xato ushlanadi → None (eski formatda yuboriladi). Yangi qoida: rich yo'lidagi xato hech qachon signal postini to'xtatmasligi kerak.
- Sinov: `test_372.py` 18/18 (bytes rasm, noto'g'ri tur → None).

## 382. `/delsig` — takror/xato signallarni izsiz olib tashlash
- Foydalanuvchi: "Guruhga chiqdi lekin menga bittasi kerak, bu yerda 5 ta signal bo'lib ketgan" (381 xatosidan keyingi qayta urinishlar).
- `/delsig` (raqamsiz) — `db.dup_open_signals`: oxirgi 3 kundagi ochiq signallar, bir workspace'da bir xil juftlik/yo'nalish/kirish bilan 2+ ta → ro'yxat va tayyor buyruq (birinchisi qoladi). `/delsig 785 786` — har biri: `cancel_signal(CANCELLED)` + `set_signal_excluded(TRUE)` (statistikaga kirmaydi), guruhdagi posti (`group_msg_id`, `result_msg_id`) o'chiriladi; guruhga «yopildi» xabari yuborilmaydi. Faqat workspace egasi yoki super-admin (`can_manage`).
- Sinov: `test_382.py` 6/6.

## 383. `/repost` — guruhga chiqmay qolgan signalni yuborish
- Foydalanuvchi: "1126 ni Whales Uzb guruhiga postini yubor" (381 xatosidan bazada qolgan, guruhga chiqmagan signal).
- Guruh posti `publish_signal` ichidan `post_group_signal(bot, ws, sig_id, d, uid, username, first_name, post_file_id, photo)` ga ajratildi (rich/oddiy, `group_msg_id` saqlash, widjet) — yangi signal ham, repost ham AYNI kod.
- `/repost <id>`: ochiq (PENDING/ACTIVE, excluded emas), guruh/kanal workspace'i, egasi yoki super-admin. Grafik — `chart_file_id` yoki `chart.setup_chart(..., tf=chart_tf)`; muallif — `author_id` (get_chat). Posti bor bo'lsa faqat `/repost <id> force`.
- Sinov: `test_383.py` 6/6 (oddiy va rich yo'l, takror himoyasi, huquq, yopilgan signal), `test_369/360/app/372/382`.

## 384. Signal grafigi: Volume / Volume Delta — grafikdagi shamlardan
- Foydalanuvchi (XPLUSDT 1h skrinshoti, profil faqat 0.042–0.0455 da): "volume delta va volume profilni tuzatish kerak, umumiy chart datasidan foydalanmayabti".
- Sabab: profil `exchange.volume_delta_profile` — oxirgi 48 soatlik MEXC aggTrades (60 000 tagacha) dan edi; grafik esa 120 sham (1h da 5 kun) — profil narx oralig'ining bir qismini qamrardi.
- Endi `chart.candle_profile(candles, lo, hi, ratios)`: GRAFIKDAGI har sham hajmi uning [low, high] oralig'iga kesishgan ustunlarga ulush bilan taqsimlanadi (hajm saqlanadi). Xarid ulushi — `exchange.taker_buy_ratios` (Binance ommaviy market-data `data-api.binance.vision` klines[9]/klines[5], hudud bo'yicha bloklanmaydi, kalitsiz; sham `open_ms` bo'yicha), Binance'da yo'q bo'lsa — sham shaklidan `(close−low)/(high−low)`. Delta = xarid − sotuv. `setup_chart` va `signal_chart` shamlar va tf'ni uzatadi. «Hajm portlashi» posti (`surge_profile_chart`, aggTrades) o'zgarmagan.
- Sinov: `test_384.py` 6/6 (30 ustundan ≥27 to'ladi, hajm saqlanadi, ulush 1/0 → delta ±hajm, hajmsiz → None, setup_chart tf/oyna), rasm ko'rib chiqildi.

## 385. Grafiklar (matplotlib) — brend palitrasi
- Foydalanuvchi: "Grafik stilini yangicha ranglarga o'tkaz".
- `chart.py` konstantalari Mini App / terminal (Lightweight Charts) ranglariga: BG `#0b0b0c`, GRID `#1d2016`, CARD_BG `#131510`, TXT `#a2a896`, TITLE `#f1f4ea`, GREEN (ko'tarilish/TP/LONG/xarid delta) `#c2f23a`, RED `#ff5c5c`, ACC (kirish) `#e9ece2`, SILVER `#8b9081`, VP_COLOR (hajm profili) `#7f9a2c`. Barcha grafik turlari (signal, natija, News Trade, surge, MACD) shu konstantalarni ishlatadi. `card.py` (PnL kartasi) o'zgarmagan.

## 386. DEX'lar: Hyperliquid, Aster, Lighter — 1-bosqich (ulash va kuzatish)
- Foydalanuvchi: "Dex hamyonlarni ulaydigan qila olamizmi?" → "hyperliquid, aster va lighterni qo'sh".
- Manbalar (DEX API'lari bu muhitdan ochilmaydi — proxy rad etadi): `hyperliquid-python-sdk` 0.24.0, `lighter-sdk` 1.1.8 (PyPI), `github.com/asterdex/api-docs` (V3). Aster 2026-03-25 dan V1 (HMAC) kalitlarini yangidan bermaydi → V3 (API hamyon/agent, EIP-712 imzo).
- `cex.py` (fayl oxirida): `DEX`, `ADDR_ONLY={hyperliquid, lighter}`, `dex_addr_ok`. Saqlash: `key` — asosiy hamyon manzili; HL/Lighter `secret="-"`; Aster `pass` — API hamyon manzili, `secret` — uning maxfiy kaliti (shifrlangan).
  - Hyperliquid (`POST api.hyperliquid.xyz/info`, ochiq): `spotClearinghouseState` (UBTC→BTC, UETH→ETH, USOL→SOL nomlari narx uchun), `clearinghouseState` (eq = marginSummary.accountValue, pozitsiyalar szi/entryPx/positionValue/leverage/liquidationPx), `l2Book` + `allMids` (depth).
  - Lighter (`GET mainnet.zklighter.elliot.ai/api/v1/account?by=l1_address`, ochiq): eng kichik indeksli hisob; spot — `assets` (USDC — garov, fyuchersda), fut eq = collateral + uPnL, pozitsiyalar (sign, position, avg_entry_price, initial_margin_fraction → leveraj), depth — `orderBooks` (symbol→market_id, 1 soat kesh) + `orderBookOrders`.
  - Aster V3: parametrlar + `asterChain=Mainnet, user, signer, nonce(mikrosoniya)` tartibda `k=v&…` → EIP-712 `Message{msg}` (domain AsterSignTransaction v1, chainId 1666) agent kaliti bilan, `&signature=0x…`. `fapi.asterdex.com/fapi/v3/balance|positionRisk`, spot `sapi.asterdex.com/api/v3/account`, depth ochiq `/fapi/v1/depth`, `/api/v1/depth`.
  - `_IMPL`, `DEPTH_EX`, `NAMES`, `EXCHANGES += DEX`. `TRADE_EX` ga KIRMAYDI — savdo 2-bosqichda (agent kalitlari: HL agent EIP-712 + msgpack, Aster V3 order, Lighter — SDK'dagi zk-imzo kutubxonasi).
- `webapp.py api_cexadd`: DEX — manzil `0x`+40 hex; Aster — agent manzili va 64-hex kalit. `requirements.txt` += `eth-account` (relay ham shu repodan). `notify.py` nomlar, `cexrelay._PING` (aster, lighter).
- Ilova: `CEX` ro'yxatiga 3 DEX, `DEXS`; Hyperliquid rasmiy belgisi (`@web3icons` hyper-evm, MIT); Aster va Lighter — harfli belgi (rasmiy logotip foydalanuvchidan kutilmoqda — "logosi bilan qo'sh" qoidasi). Ulash oynasi: DEX'da hamyon manzili (+ Aster: API hamyon manzili, kaliti), `dx_how_*` yo'riqnomalar, `dx_ro` («hozircha kuzatish»), ro'yxatda «DEX · hamyon manzili orqali».
- Real hamyon bilan TEKSHIRILMAGAN (API'larga bu yerdan kirib bo'lmaydi).
- Sinov: `test_386.py` 13/13 (HL/Lighter/Aster snapshot, depth, Aster imzosi agent manziliga qaytadi, agent kalitisiz rad, savdo rad), brauzer `t_dex.py` (ro'yxat, Aster oynasi, noto'g'ri manzil, HL faqat manzil bilan yuboriladi), `test_357/358/370/app`, `t_cxc`.

## 387. Terminal grafigida chizish asboblari (TradingView uslubi)
- `webapp.html`: TF qatori ostida asboblar paneli `drBar(g)` (`#lwtb`) — uchala terminalda (signal, birja, Dip Funded): trend chizig'i, gorizontal chiziq, blok (to'rtburchak), Fibonachchi (0/.236/.382/.5/.618/.786/1, o'ngga cho'zilgan), AVP (anchored volume profile), 🗑.
- Chizish: `LW.sv` (SVG `.lwd`, z 2 — narx yorliqlari ostida) har kadrda `drDraw()` (rAF loop), faqat ko'rinish/narx o'qi/chizmalar o'zgarsa qayta chiziladi. Nuqtalar `{t: soniya, p: narx}`; x — mantiqiy indeks orqali (`drX`, kelajak hududi ham), shuning uchun TF almashsa joyida qoladi.
- Joylashtirish: asbob tanlansa `.lwc` qatlam yoqiladi; 1 nuqtali (gorizontal, AVP) — bosish, 2 nuqtali — bosib tortish yoki ikki nuqtani ketma-ket bosish; magnit (14 px ichida sham OHLC'iga). Joylangach asbob o'chadi va chizma tanlangan bo'ladi.
- Tahrir: chizmani bosish → tanlanadi (ushlagichlar); ushlagichni surish — nuqta, tanasini surish — butun chizma; bo'sh joyni bosish — tanlov bekor. 🗑: tanlangan bo'lsa o'shani, bo'lmasa 2 marta bosib hammasini o'chiradi.
- Saqlash: `localStorage tc_dr` — tanga bo'yicha (`BTCUSDT`/`BTC` bir xil), har biriga 50 tagacha.
- AVP (`drVP`): langar shamidan oxirigacha, 24 narx bo'lagi, hajm shamning H-L oralig'iga teng taqsimlanadi, xarid ulushi = (C-L)/(H-L); POC, 70% qiymat hududi (VAH/VAL). Buning uchun `api_candles`/`api_dfcandles` qatorlariga 6-ustun — hajm qo'shildi.
- i18n: `dr_p1`, `dr_p2`, `dr_tap2`, `dr_clr`.
- Sinov: brauzer `t_dr.py` (5 asbob joylashdi, saqlandi, tanlash, ushlagich surish, TF almashganda saqlanadi, tanlanganni o'chirish).

## 388. Terminal shamlari: zaxira manba (MEXC spot <-> MEXC fyuchers)
- Foydalanuvchi: "TRB nega chiqmayabti?" — log: `MEXC 400: TRBUSDT 1d uchun ma'lumot yo'q`. TRBUSDT MEXC spotda yo'q, fyuchersda bor; `api_dfcandles` faqat spotdan so'rardi → grafik bo'sh.
- `webapp._klines_any(market, pair, start, tf, end)`: bozorning o'z manbai (`tracker.provider`), bo'sh/xato bo'lsa ikkinchisi (crypto/futures uchun). `api_candles` va `api_dfcandles` shundan foydalanadi. Log: "Shamlar zaxira manbadan: …".

## 389. Terminal grafigi — Binance shamlari birinchi
- Foydalanuvchi: "binancedan olsakchi?". `exchange.bn_klines()` — `data-api.binance.vision` (`_bn_data`; api.binance.com Railway'da 451, bu oyna ochiq), har shamga `c.tb` (taker buy hajmi).
- `_klines_any` tartibi: crypto → Binance spot, MEXC spot, MEXC fyuchers; futures → MEXC fyuchers, Binance spot, MEXC spot; boshqalar — o'z provayderi.
- Himoya: Binance oxirgi narxi MEXC narxidan 5% dan ko'p farq qilsa (bir xil tiker — boshqa tanga), Binance tashlanadi.
- Sham qatorlari 7-ustun — taker buy (faqat Binance'dan); AVP (`drVP`) xarid ulushini undan oladi, bo'lmasa (C-L)/(H-L).
- Kuzatuv (tracker, 1m TP/SL) o'zgarmadi — u MEXC'da qoladi.

## 390. Guruh/kanal posti grafigi ham zaxira manbadan
- Foydalanuvchi: TRBUSDT signali kanalga grafiksiz chiqdi. `chart._fetch` faqat `tracker.provider(market)` dan olardi; shamlar bo'sh → `setup_chart` jimgina None.
- `_klines_any` (388/389) `tracker.klines_any(market, pair, start, tf, end, limit=)` ga ko'chirildi; `webapp` (terminal) va `chart._fetch` (post, natija grafigi) shundan foydalanadi.
- `setup_chart` endi shamlar yetmasa log yozadi: "Signal grafigi: shamlar yetarli emas (…)".

## 391. Fyuchers signali grafigida ham Volume / Volume Delta
- Foydalanuvchi: "volume deltani nega olib tashlading?" — `chart._delta_profile` faqat `market == "crypto"` uchun ishlardi (384 dan beri), fyuchers signali (TRB) grafigi profilsiz chiqardi.
- Endi `crypto` va `futures`. Shamlar Binance'dan kelgan bo'lsa (`c.tb`, 389) taker buy ulushi shamdan olinadi, aks holda `exchange.taker_buy_ratios`, u ham bo'lmasa sham shaklidan.

## 392. 1w (haftalik) taymfreym
- Mini App terminali (uchala), yangi signal formasi, bot sehrgari (`TF_CHOICES`), widjet, `webapp._TF_MS`, chizmalar `TFS`.
- Manbalar: MEXC spot `1W`, Binance `1w`, MEXC fyuchers `Week1`. `chart.align` 1w uchun dushanba 00:00 UTC ga tushiradi (epoch — payshanba, +4 kun).
- TF qatori 7 ta bo'lgach ↶ sig'madi — ↶ chizish asboblari qatoriga (🗑 yoniga) ko'chdi.

## 393. Terminal grafigida Volume Delta + Aster/Lighter logolari
- `webapp.html`: LWC'da `LW.vd` — gistogramma (`priceScaleId:'vd'`, pastki ~20%), har sham uchun delta = hajm×(2·ulush−1); ulush — 7-ustun taker buy (Binance, 389), bo'lmasa (C−L)/(H−L). `lwVdRow/lwVdSet/lwVdTog`, asboblar qatorida «VΔ» (yoqish/o'chirish, `localStorage tc_vd`). Yoqiq bo'lsa narx shkalasi pastdan 22% bo'sh.
- Logolar: `CXL.aster/lighter = '<url>/coinx/exaster|exlighter'` — `cexBadge` yangi `<url>` turi (img, yuklanmasa harf). Server: `webapp._CIMG_FIX` — CoinGecko'dagi rasmiy token rasmlari (aniq manzil, LIT tikeri Litentry bilan to'qnashgani uchun qidiruvsiz), `coin_ext` orqali `bot_settings cimg:*` da keshlanadi.

## 394. Top bo'limida «Guruh ulash» / «Kanal ulash»
- `topView`: segment ostida ikki tugma → `topAdd('group'|'channel')` — `t.me/<bot>?startgroup=true` / `?startchannel&admin=post_messages+edit_messages` (`bot.add_to_chat_url` bilan bir xil), `tg.openTelegramLink`. i18n `top_add_g`, `top_add_c`.

## 395. Aster/Lighter logolari harf bo'lib chiqdi — tuzatish
- Server `/coinx/exaster` 200 (25 KB) qaytardi, lekin ilova (Windows, Edge WebView) rasmni o'qiy olmadi → `onerror` harf. Baytlarni bu yerdan ko'rib bo'lmadi (CoinGecko va Railway domeni proksi orqali yopiq).
- `_cimg_fetch`: `Accept: image/png,image/webp…` (CDN AVIF bermasin); `_CIMG_FIX` (birja logolari) har doim Pillow bilan 160px PNG ga o'tkaziladi, log: "Birja logosi …: ct, bayt, boshi". Eski kesh chetlab o'tilishi uchun kalitlar `exaster2`/`exlighter2`.

## 396. Grafik — TradingView uslubidagi to'liq ekran
- Grafikning pastki o'ng burchagida ⛶ (`.lwct .lwfb`) va hozirga qaytish » (`lwRt`, faqat grafik o'tmishga surilganda). `lwCt()` rAF'da joylashtiradi.
- `lwFs(on)`: `#lwfs` (fixed, z 400) — tepada ✕, juftlik, narx, TF (1m…1w); ostida OHLC/Vol/Δ qatori (`lwLeg`, `subscribeCrosshairMove` — barmoq/kursor ostidagi sham); chapda vertikal asboblar ustuni (`drBar(g,true)`: trend, gorizontal, blok, Fib, AVP, VΔ, ↶, 🗑, chiqish). `LW.el` `#lwfsc` ga ko'chadi, chiqishda `#tlw` ga qaytadi; `lwMount` to'liq ekranda shu joyni host qiladi va sarlavhani yangilaydi.
- Telegram 8.0+: `tg.requestFullscreen()`/`exitFullscreen()`, xavfsiz hudud (`safeAreaInset`+`contentSafeAreaInset`) `fullscreenChanged/safeAreaChanged` hodisalarida qayta hisoblanadi. «Orqaga» (`navBack`) avval to'liq ekrandan chiqaradi.
- Bir nechta asboblar paneli: `drTb`, `lwVdTog`, `lwUndoSync` endi `.lwtb [data-t]` / `[data-u]` bo'yicha hammasini yangilaydi.

## 397. Grafik tarixi — chapga surilganda eski shamlar (cheksiz tarix)
- Backend: `api_candles`/`api_dfcandles` bir so'rovda `_CN = 500` sham (avval 160); `before` (ms) berilsa — shundan oldingi 500 tasi (`_before()`), kesh kaliti `(…, tf, before)`, tarix keshi 10 daqiqa.
- Frontend: `termReq(g, before)` — uchala terminal uchun bitta so'rov; `termLoad` yangilanishda `termMerge` bilan yuklangan eski qismni saqlaydi; `termHist(g)` — ko'rinish chap chetga 40 shamdan yaqinlashsa eski 500 tani boshiga qo'shadi (`g.cMore`, bo'sh kelsa `g.cEnd`, 20 000 gacha). Ko'rinish o'ng chetga nisbatan saqlangani uchun (`g.vr.right`) sakramaydi. TF/juftlik almashsa `g.cEnd=0`.
- Diqqat: `termMore` nomi band (signal kartasidagi «ko'proq») — tarix funksiyasi `termHist`.

## 398. 1000 sham + to'liq ekranda grafikni yuklab olish/ulashish
- `_CN = 1000` (bir so'rovda va har tarix sahifasida); `limit=_CN` (Binance/MEXC spot chegarasi 1000).
- To'liq ekranning chap ustunida (faqat u yerda) ⬇ va ➤: `lwShot('dl'|'share')`. `lwShotCanvas` — `LW.ch.takeScreenshot()` + chizmalar SVG'si (hit/ushlagichlarsiz) + sarlavha (juftlik · TF · narx, OHLC/% — sig'masa shrift kichrayadi) + pastda «Trade Controller · t.me/<bot>» va sana. JPEG ≤ ~2.8 MB.
- Server `POST /api/app/chartshot` (initData): Pillow bilan tekshirib JPEG + miniatyura → `share_images` (`/sc/<key>.jpg`, 30 kun); odamga soatiga 30 ta. `mode=share` — `savePreparedInlineMessage` (to'g'ridan Bot API, rasm + «🤖 Trade Controller» tugmasi) → ilovada `tg.shareMessage`; bo'lmasa `t.me/share/url`. Yuklab olish — `tg.downloadFile` (8.0+), brauzerda — `<a download>`.
- `web.py`: `client_max_size=4 MB` (rasm so'rovi uchun).

## 399. Grafik: "real narxga o'xshamaydi, shamlar sakraydi, to'liq ekran buziladi" (GRASS, ACU, SPCXON)
- `tracker.klines_any`: `start_ms` sham chegarasiga tushiriladi (MEXC chegarasiz startTime'ga BO'SH javob beradi → grafik MEXC fyuchers shamlariga o'tib ketardi — Binance'da yo'q tangalarda doim). 1w — dushanbaga.
- Manba yopishqoq: javobda `src` (binance/exchange/futures); ilova `g.src` ni saqlab tarix sahifalarida yuboradi → `only=src`, sahifalar aralashmaydi. Yangilanishda manba o'zgarsa yuklangan tarix tashlanadi (`termMerge`).
- Binance narx tekshiruvi faqat oxirgi sahifada (tarix sahifasida eski shamni joriy narx bilan solishtirib Binance'ni noto'g'ri rad etardi) va chegara 5% → 1.5%.
- To'liq ekran: `tg.requestFullscreen` faqat ios/android (kompyuterda butun oyna to'liq ekranga o'tardi); xavfsiz hudud 350/1000 ms dan keyin qayta hisoblanadi + `env(safe-area-inset-*)`; to'liq ekranda toast ustida.

## 400. Grafik: oxirgi sham tushib qolardi + vaqt UTC edi
- So'rov oynasi `now − (_CN−1)·tf` (sham chegarasiga tushirilgach 1000 tadan oshmaydi). Avval 1001 sham sig'ardi, Binance boshidan 1000 tasini berib JORIY shamni tashlab yuborardi, jonli narx esa oldingi sham ustiga yozilib "sakrardi".
- LWC vaqt o'qi va kursor yorlig'i — mahalliy vaqtda (`lwTimeFmt`, `lwTickFmt`), ma'lumot vaqtlari (UTC soniyalar) o'zgarmagan — chizmalar/AVP joyida.

## 401. GRASS 1h: ~25 eski sham + ulkan qizil sham (skrinshot)
- Sabab: MEXC spot `limit=1000` oynada oynaning BOSHIDAN bir necha shamni qaytardi; jonli narx eski oxirgi sham ustiga yozilib ulkan sham chizildi.
- `exchange.klines`: `limit > 500` va `end_ms` bo'lsa — 500 talik bo'laklarga bo'lib so'raydi.
- `tracker.klines_any`: joriy oyna so'ralganda manba eskirgan shamlar bersa (oxirgisi 3 shamdan ko'p orqada) — keyingi manbaga o'tadi (log "eskirgan shamlar").
- `lwData`: jonli narx faqat oxirgi sham joriy bo'lsa (2 TF ichida) qo'llanadi.

## 402. Grafikda TradingView logosi o'rniga o'zimizning logo
- LWC `layout.attributionLogo:false`; grafikning pastki chap burchagida (vaqt o'qi qatorida, eski TV logosi joyida) `.lwbl` — `/blogo.png`.
- `/blogo.png` (`webapp.bot_logo_png`): botning profil rasmi Bot API orqali (getMe → getUserProfilePhotos → getFile), 128px PNG, xotirada 6 soat (topilmasa 10 daqiqa); topilmasa img olib tashlanadi.
- Litsenziya (LWC, Apache-2.0): logo o'chirilsa TradingView'ga havola sahifada bo'lishi kerak — grafik ostida kichik «Charts by TradingView» (`.lwat`). Olib tashlamang.
- Yuklab olinadigan/ulashiladigan rasm pastida ham shu logo + «Trade Controller».

## 403. TradingView kabi: Visible Range Volume Profile (o'ng tomonda) + Long/Short pozitsiya asbobi
- VPVR (`vprSvg`, `vprOn/vprTog`, `localStorage tc_vpr`, standart yoqiq, «VP» chip): ko'rinayotgan shamlar bo'yicha 20–64 narx bo'lagi (balandlikka qarab), o'ng chetdan chapga (eni ≤30%), xarid (lime)/sotuv (qizil), 70% qiymat hududi yorqinroq, POC — sariq punktir butun eni bo'ylab. `drDraw` ichida chiziladi (ko'rinish o'zgarsa qayta), chizmalar ustida turadi; yuklab olinadigan rasmga ham tushadi.
- Long/Short (`lp`/`sp`): bitta bosish — kirish; TP/SL standart — ko'rinayotgan narx oralig'ining 12%/6%, eni 30 sham. Yashil (foyda) va qizil (zarar) zonalar, yorliqlar: TP/SL narx va %, «LONG/SHORT · R:R». Ushlagichlar: `a` (kirish), `tp`, `sl`, `e` (o'ng chet — davomiylik); tanasini surish — hammasi siljiydi. Saqlash: `{k,a,tp,sl,t2}`.
- Oddiy asboblar qatori gorizontal suriladigan (`overflow-x:auto`).

## 404. Watchlist + qo'shimcha taymfreymlar (TradingView kabi)
- TF: `TFL = 1m 2m 3m 5m 10m 15m 30m 1h 2h 4h 1d 1w 1M` (uchala terminal + to'liq ekran sarlavhasi; qator gorizontal suriladi `.tfrow`). Server: `tracker._AGG` — 2m/3m (1m dan), 10m (5m dan), 2h (1h dan) yig'iladi (asosiy shamlar oxirgi 1000 tasi, `tb` ham yig'iladi); 1M — tabiiy (MEXC `1M`, Binance `1M`, fyuchers `Month1`), oy boshiga tushiriladi; startTime ≥ 2017-01-01. `webapp._TF_MS` ga 2m/3m/10m/30m/2h/1M.
- Watchlist: to'liq ekranda ☰ → o'ng panel (`#lwwl`): tangalar `localStorage tc_wl` (standart BTC ETH SOL BNB XRP DOGE), birinchi qatorda o'z tangasi (•), qo'shish (input + Enter), × o'chirish. Narx/24s % — `POST /api/app/tickers` (`exchange.ticker_map`, MEXC 24hr, 8 s kesh), 6 s da yangilanadi.
- Bosilganda: birja terminalida `cxSym(X+'USDT')` (savdo mumkin); signal/Dip Funded'da `g.view` — faqat ko'rish (dfcandles, signal chiziqlari/belgilari/jonli narx o'chiq, chizmalar shu tanga bo'yicha); • yoki to'liq ekrandan chiqish — o'z tangasiga qaytadi.

## 405. Har bir chizma va indikator uchun sozlamalar menyusi (TradingView kabi)
- Chizma tanlanganda ustida kichik panel (`.drmt`, `drMt`): ⚙ sozlamalar (`drSet`), 🔒 qulf (`d.lk` — surilmaydi, ushlagichlar yo'q), nusxa (`drClone`, +5 sham), 🗑.
- Uslub `d.s` (standartlar `DRDEF`, birlashtirish `drS`): trend — rang, qalinlik, chiziq turi, chapga/o'ngga cho'zish, yorliq (%); gorizontal — rang/qalinlik/tur/narx yorlig'i; blok — + to'ldirish; Fib — darajalar (har biri yoqib/o'chirish), qalinlik/tur, to'ldirish, o'ngga cho'zish, yorliqlar; AVP — qatorlar, eni %, qiymat hududi %, xarid/sotuv rangi, POC, VAH/VAL; Long/Short — ranglar, to'ldirish, yorliqlar. «Koordinatalar» yorlig'i — narxlarni qo'lda kiritish (kirish/TP/SL ham).
- Oyna (`setOpen` — umumiy: yorliqlar, rang palitrasi, qalinlik, chiziq turi, oraliq, almashtirgich, raqam): o'zgarish darhol grafikda; «Bekor qilish» — eski holat, «OK» — saqlash.
- Indikatorlar ⚙ (asboblar qatorida): VP (ko'rinayotgan oraliq) — qatorlar (avto/8–80), eni %, qiymat hududi %, ranglar, POC; VΔ — ranglar, shaffoflik. `localStorage tc_ind` (`indS`).
- Matnlar uz/ru/en — `STL` (JS ichida).

## 406. AVP — boshlanishdan hozirgacha, o'lchami zoom'da o'zgarmaydi; alohida FRVP
- AVP eni endi ekranga emas, vaqtga bog'liq: `(x(oxirgi sham) − x(langar)) × wp%` — zoom/surishda grafik bilan birga masshtablanadi, nisbati o'zgarmaydi; ma'lumot — langardan hozirgi shamgacha (o'zgarmagan).
- FRVP (`fr`, «FRVP» asbobi, 2 nuqta: boshlanish va tugash vaqti): `frVP(t1,t2,N,VA)` — faqat shu oraliq shamlari; quti (oraliq × narx diapazoni), ustunlar qutining chap (yoki «Profil o'ng tomonda») chetidan, eni quti enining wp% i; POC, VAH/VAL. Sozlamalar: qatorlar, eni, qiymat hududi, ranglar, POC, VAH/VAL, yorliqlar, joylashuv, quti rangi/to'ldirish. Koordinatalar yorlig'i yo'q (narx ishlatilmaydi).
- Ko'rinayotgan oraliq VP (VPVR, «VP» chip) — standart O'CHIQ (zoom'da o'zgaradi), `tc_vpr='1'` bo'lsa yoqiq.

## 407. AVP yana grafik chetiga yopishadi
- Foydalanuvchi: "AVP nega chart chetida emas? Avvalgidek qil". `x0 = max(0, x(langar))` — langar ekrandan chapga chiqsa profil grafikning chap chetidan boshlanadi (406 da ekrandan tashqarida qolib ketardi). Eni vaqtga bog'liqligicha qoldi: `(x(oxirgi sham) − x0) × wp%`, kamida 36 px.

## 408. VP (ko'rinayotgan oraliq) olib tashlandi — AVP uning o'rnida (o'ng chetda)
- Foydalanuvchi: "VP ni olib tashla, o'rniga AVP ni joylashtir". `vprOn/vprTog/vprSvg`, «VP» chip va Indikatorlar oynasidagi VP yorlig'i o'chirildi (Indikatorlar — faqat VΔ).
- AVP: ma'lumot — langar shamidan hozirgacha; ustunlar grafikning O'NG chetidan (narx shkalasi yonidan) chapga, eni `P.w × wp%` (standart 30%, 10–60), qatorlar standart 30. POC/VAH/VAL chiziqlari langardan o'ng chetgacha, yorliqlar profil chap chetida. Langar chizig'i (punktir) — ushlagich; langar ekrandan chiqsa — profilning o'zi bosiladi (tanlash/surish).

## 409. Har bir asbobda TradingView kabi to'liq sozlamalar: Kirish · Uslub · Matn · Koordinatalar · Ko'rinish
- AVP/FRVP hisobi bitta `vpCalc` (kesh `LW.vpk`): **Kirish** — qatorlar tartibi (qatorlar soni / tik), qator o'lchami, hajm turi (Up/Down, Jami, Delta), qiymat hududi %. Rivojlanuvchi POC/VA — har sham uchun (`dev`).
- AVP/FRVP **Uslub** (`VPSTY`, chizish `vpSvg`): Volume profile (ko'rsatish), qiymatlar (ustunda hajm), eni %, joylashuv (o'ngda/chapda), xarid/sotuv va qiymat hududi xarid/sotuv ranglari, shaffofliklar, POC/VAH/VAL/rivojlanuvchi POC/rivojlanuvchi VA/gistogramma qutisi — har biri belgi + rang (`setCC`), narx shkalasida yorliqlar.
- **Matn** (trend, gorizontal, blok): matn, rang, shrift o'lchami. Long/Short **Kirish**: hisob hajmi ($), risk % → yorliqlarda Qty, risk $, foyda $.
- **Koordinatalar**: narx + bar raqami (`drIdx`/`drTat`) har nuqta uchun; AVP — #1 bar, FRVP — #1/#2 bar, Long/Short — kirish, TP, SL, oxirgi bar.
- **Ko'rinish**: daqiqalar/soatlar/kunlar/haftalar/oylar — belgi + min–max (`s.vis`, `drVisible`, `tfUnit`) — chizma faqat mos TF da chiziladi.
- Oyna pastida «Standart» (uslubni standartga qaytaradi, ko'rinish saqlanadi). Eski kalitlar (n, vav, pl raqam, lb) `drS` da yangisiga o'tkaziladi.

## 410. Grafikdagi ✕ — bir bosish → «Ha / Yo'q» oynasi
- Avval ✕ ikki marta bosilardi (`g.xarm`, "yana bosing" toast). Endi `cxLineX(k)` / `dfLineX(k)` birinchi bosishda `xAsk(k, item, cb)` — o'z oynasi (`#xask`, z 650 — to'liq ekran ustida): savol (pozitsiyani to'liq yopish / TP / SL olib tashlash / buyurtmani bekor qilish), juftlik va chiziq narxi, «Yo'q» / «Ha» (uz/ru/en — `XQ`).
- «Ha»: pozitsiya ✕ — to'liq yopiladi darhol (birja: `fut_close frac=1`; Dip Funded: `sell fraction=1`), foiz tanlash oynasi chiqmaydi; TP/SL — olib tashlanadi; buyurtma — bekor qilinadi.

## 411. To'liq ekranda limit/TP/SL boshqaruvi grafik oynasining o'zida
- Muammo: to'liq ekranda chiziq surilganda «Saqlash/Bekor» sahifada (grafik ostida, to'liq ekran orqasida) qolardi — saqlash uchun chiqish kerak edi.
- Uchala terminalda pending/qo'shish bloki `#tctl` ichida; `lwFsCtl()` (har `lwFsHdr` da, ya'ni har `termRender` dan keyin) uni `#lwfsf` ga — to'liq ekranning pastki paneliga nusxalaydi: «Limit 100,000 → 100,512 · % · Bekor qilish / Saqlash», pending yo'q bo'lsa «+ TP / + SL / + Limit». Tugmalar o'sha global funksiyalar (`termSave/termCancel/cxAdd`). Ko'rish rejimida (`g.view`) yashirin.
- To'liq ekranda `#sheet`/`#shade` z-index 520/510 — «Keyingi» (yangi limit) oynasi to'liq ekran ustida ochiladi.

## 412. To'liq ekran pastki paneli: keng ekranda cho'zilmaydi + «Saqlash» bosilmasdi
- Panel `max-width:460px`, o'rtada (keng monitorda tugmalar ekran bo'ylab cho'zilardi).
- Xato: bosish animatsiyasi (`tapfx`, `document pointerdown` → `.glass` ichiga span qo'shadi) panelning `:last-child`/flex qoidasini buzib, bosish paytida tugmalar siljirdi → `pointerup` «Bekor qilish»ga tushib, «Saqlash» ishlamasdi (ayniqsa keng ekranda). Endi `.tile2` blok, tugmalar qatori `div[style]` bilan.
- `lwFsCtl`: tugmalar o'zgarmasa faqat `.k/.v` matni yangilanadi (jonli narx har yangilanganda tugma almashmasin). `.toast` yashirin bo'lsa `pointer-events:none`. To'liq ekranda yangi limit «Keyingi» — avval to'liq ekrandan chiqadi.

## 413. Fibonachchi sozlamalari — TradingView kabi
- `fbSvg` + `fbStyle`: trend chizig'i (yoqish, rang, tur), daraja chiziqlari (qalinlik, tur), cho'zish (yo'q/chapga/o'ngga/ikki tomonga), 24 daraja (`s.fl = [[yoqiq, qiymat, rang], …]`, standart 0…1 yoqiq; qiymat va rang tahrirlanadi — `<input type=color>`), bitta rang, fon (shaffoflik), teskari, narxlar, darajalar (qiymat/foiz), yorliqlar joyi (chap/o'rta/o'ng × tepa/o'rta/past), matn (+ joyi), shrift o'lchami.
- Eski `lv/er/lb/fo` `drS` da yangisiga o'tkaziladi. `setInput` — `type=color` qiymatini satr sifatida oladi.

## 414. Dip Funded savdo rad javoblari logga
- Foydalanuvchi: "dipfunded hisoblarda TP/SL o'zgartirib va pozitsiyani yopib bo'lmayapti". Ilova tomoni soxta hisob bilan sinaldi (✕ → Ha → `protect sl=null`; surish → Saqlash → `protect`) — ishlaydi; web loglarida xato yo'q edi, chunki `dipfunded.ApiError` (Dip Funded rad etsa) logga yozilmasdi.
- `dfapp.trade`: ApiError — WARNING "Dip Funded savdosi rad etildi (op sym #acc {sl,tp,...}): code text"; NotLinked — INFO.

## 415. TP/SL/Limit yorliqlarida narx yozilmaydi
- Foydalanuvchi: "narx baribir chetda (narx shkalasida) belgilanadi — ramka kichrayadi". `lwPos`: yorliq matniga narx faqat chiziq ekrandan chiqqanda (▲/▼, shkalada ko'rinmaydi) yoki bajarilgan (✓, shkala yorlig'i o'chiq) bo'lsa qo'shiladi. Masalan: «TP · +$553.97», «SL · −$10.00», «Buy 0.002».

## 416. Shablonlar (TradingView «Template»)
- Sozlamalar oynasi pastida «Shablon ▾» (`tplMenu/tplDraw`): joriy uslubni nom bilan saqlash, ro'yxatdan bosib qo'llash (`SET.tp.put` → jonli), ★ — standart (shu turdagi YANGI chizmalar shu uslub bilan: `drAdd`), ✕ — o'chirish. Har tur alohida (tl, hl, rc, fb, vp, fr, lp, sp, `ind` — indikatorlar). Ko'rinish (`vis`) shablonga kirmaydi.
- Saqlash: `localStorage tc_tpl {tur: {nom: uslub}}`, `tc_tpd {tur: nom}` (faqat shu qurilmada).

## 417. Indikatorlar — bitta «ƒx» tugmasi ichida
- Asboblar ustunidagi «VΔ» va ⚙ o'rniga bitta «ƒx» (`data-t="ind"`, `indSet()`); kamida bittasi yoqilgan bo'lsa yashil. Oynada: yuqorida katalog (+ EMA/SMA/VWAP/Bollinger/RSI/MACD, VΔ o'chirilgan bo'lsa + Volume Delta), pastda ro'yxat: yoqish/o'chirish, ⚙ (sozlamalar ochiladi), ✕. Bir turdan bir nechta (masalan EMA 20 + EMA 200) mumkin. «Shablon» — tur `inds`.
- Saqlash: `localStorage tc_inds [{id,t,on,p}]`; eski `tc_ind.vd` / `tc_vd` birinchi ochilishda ko'chiriladi (`indList`). `lwVdOn/lwVdP` endi shu ro'yxatdan o'qiydi; `INDDEF/indS/lwVdTog` olib tashlandi.
- Hisob (`indCalc`): EMA (SMA bilan boshlanadi), SMA, VWAP (kunlik TF dan kichikda har kuni UTC, aks holda har oy nolga tushadi), Bollinger (SMA ± k·σ), RSI (Wilder), MACD (chiziq, signal, gistogramma ±rang). Oxirgi sham jonli narx (`LW.rlast`) bilan.
- Seriyalar (`indApply`): `lwData` to'liq yuklashda `setData`, tikda faqat oxirgi nuqta `update`; ro'yxat o'zgarsa (kalit `LW.indKey`) hammasi qayta quriladi. Ustma-ust (EMA/SMA/VWAP/BB) — asosiy shkalada; panel (VΔ, RSI 70/30 punktir, MACD) — har biri o'z `priceScaleId`'sida pastdan ketma-ket bandlar (`indLayout`, har biri ≤17%, jami ≤50%), asosiy shkalaning `bottom` margini shunga moslanadi.

## 418. Narx alertlari → Telegram
- Grafik asboblar ustunida 🔔 (`drTool('al')`): grafikda narxni bosish → alert (`alAdd`). Alert — sariq 🔔 chiziq (TP/SL kabi `lwLines` orqali: `alLines`, kalit `al<id>`): ⇕/yorliqdan surish → darhol saqlanadi (`alMove`, «Saqlash» kerak emas), ✕ → o'chirish. Ishlagani 24 soat ✓ bilan kulrang ko'rinadi; surilsa qayta faollashadi. Signal, birja, Dip Funded va watchlist (ko'rish) terminallarida ishlaydi; kalit — juftlik (`BTCUSDT`) + bozor (`crypto`/`futures`), shuning uchun bir tanga alerti hamma terminalda ko'rinadi.
- Backend: jadval `price_alerts` (id, user_id, sym, mkt, price, ref, note, fired_at); `POST /api/app/alerts {op: list|add|move|del}` (foydalanuvchiga ≤50 faol). `ref` — yaratilgan/surilgan paytdagi narx: alert yo'nalishi shundan (ref < price → yuqoriga kesib o'tish).
- Tekshiruv: web servisda `notify.alerts_loop` har 20 s — crypto narxlari bitta `exchange.ticker_map` so'rovidan (topilmasa `tracker.provider(mkt).last_price`), futures — MEXC fyuchers. Kesib o'tsa `db.alert_fire` (atomar, bir marta) → `notify.send` («🔔 BTCUSDT narxi 103,000 dan pastga tushdi · Hozir: …» + «Ilovada ochish»). `ntf_off` alertlarga ta'sir qilmaydi (foydalanuvchi o'zi qo'ygan).

## 419. Long/Short asbobidan to'g'ridan-to'g'ri order
- Long/Short pozitsiya chizmasi tanlansa mini panelda «⚡ Order» (faqat birja **futures** terminali yoki Dip Funded terminalida; `lpCan`). Oyna (`lpOrd/lpDraw`, `sheetOpen`): Risk % (`localStorage tc_risk`, standart 1), Leveraj (birja), Limit/Market; hisob: risk$ = balans × risk%, hajm = risk$ / |kirish − SL|, notional = hajm × kirish, marja = notional / leveraj; R:R; marja mavjud mablag'dan ko'p bo'lsa ogohlantirish.
- Yuborish (tasdiqlash oynasidan keyin): birja — `cextrade fut_order {sym,type,price?,side,lev,margin,tp,sl}` (mavjud savdo yo'li, birja paritetiga mos); Dip Funded — `dfAct {op:'buy', symbol, amount, limit?, tp, sl}` (faqat Long; Short bosilsa xabar). Balans: birja — `info` (avail.quote), DF — `S.dfs.equity/available`. TP/SL kirishning ikki tomonida bo'lmasa — rad.

## 420. Chizmalar, shablonlar va indikatorlar serverda (qurilmalar orasida)
- Jadval `user_chart (user_id, k, v JSONB, at BIGINT ms)`; kalitlar: `dr:<TANGA>` (chizmalar), `tpl`/`tpd` (shablonlar), `inds` (indikatorlar). `POST /api/app/chart {op:'all'}` → `{v:{k:[qiymat, at]}}`; `{op:'put', items:[{k,v,at}]}` — oxirgi yozuv yutadi (`at` katta bo'lsa), `v=null` — o'chirildi (belgi saqlanadi). Qiymat ≤ 64 KB, foydalanuvchiga ≤ 300 kalit, bir so'rovda ≤ 80 ta.
- Ilova: localStorage asosiy (tez, oflayn), `csPush` har yozuvda (`drSave`, `tplPut`, `indLSave`) 1.5 s debounce bilan serverga; xato bo'lsa 15 s dan keyin qayta. `csLoad` (terminal ochilganda, ≤ 1/daqiqa): serverdagi yangiroq qiymatlar mahalliyga yoziladi (`tc_sync` — kalit → at), serverda yo'q yoki eskiroq mahalliylar yuklanadi (birinchi ochilishda eski chizmalar ko'chadi); o'zgarsa grafik qayta chiziladi.

## 421. Grafik turlari va logarifmik shkala
- Asboblar ustunida grafik turi tugmasi (joriy tur belgisi, `ctMenu`): Shamlar, Heikin Ashi, Barlar, Chiziq, Maydon (area) + «Logarifmik shkala» (`priceScale('right').mode=1`). Saqlash: `localStorage tc_ct {t, log}`.
- `ctApply(rows, full)` — `lwData` da `se.setData/update` o'rniga. Asosiy sham seriyasi `LW.se` doim qoladi (narx chiziqlari, koordinata, belgilar, chizmalar unga bog'liq): HA da unga HA qiymatlari (`haRows`) beriladi; bar/chiziq/area da `LW.se` shaffof (oxirgi narx yorlig'i ham o'chiq), ustida alohida seriya `LW.cs` (oxirgi narx yorlig'i va punktir chiziq shunda). Indikatorlar va VΔ har doim haqiqiy shamlardan hisoblanadi.

## 422. Yangi chizish asboblari: nur, strelka, parallel kanal, matn, o'lchov
- Asboblar ustuniga bitta «✎+» tugmasi (`data-t="mo"`, `drMore`) — ichida (`DRX`): Nur (`ry`, trend chizig'i, standart o'ngga davom), Strelka (`ar`, uchida o'q), Parallel kanal (`pc`, 2 nuqta + `d.o` narx siljishi; 3-ushlagich `c` — kanal kengligi; to'ldirish, o'rta punktir, o'ngga davom), Matn (`tx`, bitta nuqta; qo'yilganda sozlamalar «Matn» yorlig'ida ochiladi; fon, rang, o'lcham), O'lchov (`ms`, 2 nuqta: Δnarx, %, shamlar soni, vaqt — `drDur`). Tanlangan qo'shimcha asbob tugmada o'z belgisi bilan yashil ko'rinadi.
- Hammasida sozlamalar (`DRDEF/DRF`), shablonlar, ko'rinish (TF bo'yicha), qulflash/nusxa, server sinxroni (420) — mavjud mexanizmlar orqali.

## 423. Bar Replay
- Asboblar ustunida ▷| (`rpTog`): grafikda sham bosiladi (`drTool('rp')` → `rpStart`) — grafik shu shamgacha qisqaradi (`lwData` boshida `g.rp.t` dan keyingi shamlar kesiladi, jonli narx qo'shilmaydi). Pastdagi panel `.rpui`: ▶/⏸ (`rpPlay`, `setInterval` 1000/tezlik ms), ⏭ bitta sham (`rpStep`), tezlik 1x→3x→10x, sana, ✕ (`rpStop` — to'liq grafikka qaytadi). Indikatorlar, VΔ, chizmalar shu kesilgan ma'lumotdan. `g.rp.t` vaqt bo'yicha — TF almashsa ham davom etadi; oxiriga yetsa to'xtaydi.

## 424. Orderflow indikatorlari: CVD, Open Interest, Long/Short, Funding
- «ƒx» katalogiga: **CVD** (kümülyativ hajm deltasi — VΔ formulasi `lwVdRow` yig'indisi; «Har kuni noldan» ixtiyoriy), **Open Interest** (USD), **Long/Short** (hisoblar nisbati, 1 punktir), **Funding** (% gistogramma, ± rang). Hammasi alohida pastki panel (`indLayout`).
- OI/L-S/Funding — Binance futures ochiq API (`/futures/data/openInterestHist`, `/globalLongShortAccountRatio`, `/fapi/v1/fundingRate`). AQSh'dan 451 bo'lgani uchun `cex` servisi (Singapur) yangi `POST /mkt {kind, sym, period}` orqali (oq ro'yxat: 3 yo'l, `XXXUSDT`, davrlar 5m…1d; `RELAY_TOKEN`). Web: `POST /api/app/orderflow {kind, sym, tf}` — TF → davr (`_OF_P`: 1–5m→5m, 10m→15m, 1w/1M→1d), 60 s kesh; relay URL bo'lmasa to'g'ridan.
- Ilova: `ofNeed(t)` juftlik+TF bo'yicha bir marta so'raydi (`LW.of`, `LW.ofK`), kelgach `indApply(true)`; qiymat shamga: OI/L-S — sham oxirigacha bo'lgan oxirgi nuqta, funding — sham ichidagi to'lovlar yig'indisi. Faqat kripto (futures bozori — MEXC tovarlar — bo'sh). Binance OI tarixi ~30 kun.

## 425. Ko'p grafik va klaviatura tugmalari
- Asboblar ustunida ⊞ (`mcOpen`): shu tanga 4 ta TF da (standart 15m/1h/4h/1d, `localStorage tc_mc`), kompyuterda 2×2, telefonda 1 ustun (aylantiriladi). Har katakda TF qatori, ↗ — asosiy grafik shu TF ga o'tadi (`termTf`). Ochiq turganda har 15 s yangilanadi; «Orqaga»/Esc yopadi. Pastda «Charts by TradingView».
- Klaviatura (terminal ochiq, matn maydonida emas): Del/Backspace — tanlangan chizmani o'chirish; Ctrl/⌘+Z — orqaga (`lwUndo`); Esc — ko'p grafik / sozlamalar / sheet / asbob / tanlov / to'liq ekrandan ketma-ket chiqish; Alt+T trend, Alt+H gorizontal, Alt+R blok, Alt+F Fib, Alt+V AVP, Alt+A alert, Alt+I indikatorlar; Shift+F to'liq ekran; Replay paytida →/Space — bitta sham.

## 426. TradingView kabi joylashuv: asboblar guruhlarda, amallar tepada
- Chizish asboblari guruhlarga (`DRG`): Chiziqlar (trend, nur, strelka, gorizontal), Fib, Shakllar (blok, parallel kanal), Hajm profili (AVP, FRVP), Pozitsiya (Long, Short), Matn, O'lchov. Bir nechta asbobli guruh tugmasida burchakda kichik uchburchak; bosilsa yon menyu (`flyOpen`/`drfly`: to'liq ekranda o'ngga, qatorda pastga), tanlangan asbob guruh tugmasida ko'rinadi (`localStorage tc_drg`). Eski «✎+» (`drMore`) va alohida TF chiplari qatori olib tashlandi.
- Grafik amallari (`drAct`): «4h ▾» TF menyusi (`tfMenu`, 4 ustunli to'r), grafik turi, ƒx, 🔔 alert, Replay, Ko'p grafik, ↶. To'liq ekranda — tepadagi sarlavhada (o'ngda yuklab olish, ulashish, chiqish), chap ustunda faqat chizish asboblari + o'chirish. Oddiy terminalda — bitta qator: amallar | asboblar.
- Tor ekranda (≤640px) Replay, Ko'p grafik, Yuklab olish, Ulashish «⋯» menyusiga yashiriladi (`moreMenu`, `.wd/.nw`).

## 427. Yangi indikatorlar: Supertrend, Ichimoku, Pivot Points, ATR, Stochastic, OBV
- «ƒx» katalogiga: **Supertrend** (ATR davri, ko'paytiruvchi; chiziq rangi trend bo'yicha — LWC nuqta `color`), **Ichimoku** (Tenkan, Kijun, Senkou A/B — Kijun davriga kelajakka surilgan, shuning uchun vaqt shkalasi o'ngga uzayadi), **Pivot Points** (klassik P, R1–R3, S1–S3; kunlik/haftalik/oylik — oldingi davr H/L/C dan, davr chegarasida uziladi; grafik shkalasiga ta'sir qilmaydi — `autoscaleInfoProvider` null), **ATR** (Wilder), **Stochastic** (%K silliqlash, %D, 80/20), **OBV**. Umumiy `iAtr`.

## 428. Chizmalar uchun Undo/Redo
- `drSave` har saqlashda oldingi holatni (`LW.dprev`, JSON) umumiy `g.uh` tarixiga qo'shadi (`{dr, k: tanga}`, ≤50) va ↷ (`g.rh`) ni tozalaydi; `drSave(true)` — tarixsiz (tiklash). `lwUndo`: `dr` yozuvi bo'lsa chizmalar tiklanadi (joriy holat `g.rh` ga), aks holda eski TF/ko'rinish orqaga. `lwRedo` + ↷ tugmasi (`data-r`, faqat redo bo'lsa ko'rinadi). Klaviatura: Ctrl/⌘+Z, Ctrl/⌘+Y yoki Ctrl/⌘+Shift+Z. Boshqa tangaga tegishli yozuv o'tkazib yuboriladi.

## 429. Grafik sozlamalari (⚙)
- Tepadagi amallar qatorida ⚙ (`chSet`; tor ekranda «⋯» ichida): **Shamlar** — o'sish/tushish rangi, piliklar, ramka, oxirgi narx chizig'i; **Ko'rinish** — fon (standart/qora/ko'k-qora/yashil-qora), panjara, kursor (oddiy/magnit); **Vaqt mintaqasi** — qurilma, UTC, UTC+5 Toshkent, +3, +8, −5 (`lwD` — `lwTimeFmt/lwTickFmt` shu orqali). «Standart» — `CSD`.
- Saqlash `localStorage tc_cs` (kesh `CSC`), server sinxroni kaliti `cs` (`_CH_KEY` ga qo'shildi). Qo'llash: `ctApply` grafik turi qayta qurilganda (`LW.cst=null`) `chOpts` + sham ranglari; bar/chiziq/area ham o'sish rangini oladi.

## 430. Indikator to'plamlari — tezkor almashtirish
- «ƒx» oynasi tepasida «To'plamlar:» qatori — `tplAll().inds` dagi saqlangan to'plamlar (masalan «Skalp», «Swing») chip ko'rinishida, bosilsa butun ro'yxat almashadi (`tplApply`). Yaratish/o'chirish/standart — mavjud «Shablon ▾» (416) orqali; server sinxroni (420) bilan qurilmalar orasida.

## 431. Avto Fib va Avto trend chiziqlari
- «ƒx» katalogida: **Auto Fib** — oxirgi `dep` (standart 100) shamdagi eng yuqori va eng past nuqta; past nuqta keyin bo'lsa pastga, aks holda yuqoriga retracement; 7 daraja (`FIBL/FIBC`), o'qda daraja nomi, shkalaga ta'sir qilmaydi. **Auto Trend** — pivot (chuqurlik `dep`, standart 5 sham har tomonda) bo'yicha oxirgi ikki cho'qqi → qarshilik (qizil), oxirgi ikki tub → tayanch (yashil), 10 sham o'ngga davom etadi. Har yangi shamda qayta hisoblanadi.

## 432. Boshqa tanga bilan solishtirish
- «ƒx» → **Compare**: sozlamada tanga (masalan ETH). Uning shamlari `dfcandles` (shu TF) bilan olinadi (`cmpNeed`, 500 ms debounce — yozish paytida har harfga so'rov ketmaydi; topilmasa xabar), yopilish narxi birinchi umumiy shamda asosiy narxga tenglashtiriladi — ikkala tanganing foiz o'zgarishi bir masshtabda ko'rinadi. O'qda tanga nomi bilan yorliq. Kesh `LW.cmpD[sym|tf]`.

## 433. Seans hajm profili (Session Volume Profile)
- «ƒx» → **Session Volume Profile**: ko'rinayotgan har kun (yoki hafta) uchun alohida profil, shu kunning shamlari oralig'ida chapdan (`svpSvg` → mavjud `frVP` + `vpSvg`, POC, qiymat zonasi %). Sozlama: davr (kun/hafta), qatorlar, kenglik %, VA %, ranglar, shaffoflik, POC. Chizmalar SVG qatlamida (`drDraw` boshida) chiziladi; `drDraw` imzosi endi `LW.indKey` ni hisobga oladi. Ko'pi bilan 40 seans.

## 434. Order book devorlari
- «ƒx» → **Order Book**: Binance spot stakani (1000 daraja; `cex` servisi `POST /mkt kind=depth`, web `orderflow kind=depth`, 8 s kesh). Ilova (`obwNeed`, 10 s da) narxni `bin` % (standart 0.1%) oraliqlarga yig'adi, har tomondan eng katta `top` (8) tasini grafik o'ng chetida gorizontal ustun (eni hajmga mutanosib, `wp` %) va $ hajm yorlig'i bilan chizadi (`obwSvg`, SVG qatlam). Yashil — bid, qizil — ask. Faqat kripto.

## 435. Likvidatsiyalar indikatori
- «ƒx» → **Liquidations**: Binance perp likvidatsiyalari (Coinalyze `liquidation-history`, `XXXUSDT_PERP.A`, USD; `webapp._liq_hist`, `orderflow kind=liq`, TF → interval `_LIQ_IV`, oxirgi 1000 interval, 60 s kesh). Pastki panelda: short likvidatsiyasi yuqoriga (yashil), long likvidatsiyasi pastga (qizil), sham ichida yig'iladi.
- Web servisga `COINALYZE_API_KEY` = `${{bot.COINALYZE_API_KEY}}` (Railway reference) qo'shildi; kalit bo'lmasa indikator bo'sh.

## 436. Watchlist: bir nechta ro'yxat, saralash, tartib
- Watchlist sarlavhasi: ro'yxat nomi ▾ (`wlLists` — ro'yxatlar orasida almashish, «+ Yangi ro'yxat» (sheet, nom ≤24), joriyini o'chirish; ≤12 ro'yxat) va saralash tugmasi (`wlSort`: ⇅ qo'lda → %↓ → %↑ → A–Z). Qo'lda tartibda har qatorda ▴ — bir pog'ona yuqoriga (`wlUp`).
- Saqlash `localStorage tc_wls {n, L:{nom:[tangalar]}, so}` (eski `tc_wl` birinchi ochilishda «Watchlist» ro'yxatiga ko'chadi), server sinxroni kaliti `wl` (`_CH_KEY` ga qo'shildi).

## 437. Ijtimoiy: chizmali grafikni ulashish, signalga tahlil, shablon havolasi
- Jadval `chart_share (key, user_id, kind ch|sig|tpl, sym, tf, data JSONB)`; `POST /api/app/chartpub`: `put {sym,tf,d,inds}` → tasodifiy kalit; `sig {sig,d,inds}` — faqat signal egasi/boshqaruvchisi (`_can`), kalit `sig<id>`, `d` bo'sh → o'chirish; `tpl {k,n,v}`; `get {key}`. ≤200 KB, foydalanuvchiga kuniga ≤100 ta.
- **Ulashish**: to'liq ekrandagi «Ulashish» endi avval chizmalar+indikatorlarni `put` qiladi, `chartshot` ga `ck` beriladi → xabarda «📊 Grafikni ochish» (`t.me/<bot>?startapp=ch_<key>`) + «Trade Controller». Ochilganda `chOpenKey` → yangi **«faqat grafik» sahifa** (`chTerm(base, sh, tf)`: istalgan tanga, pozitsiyasiz; `g.ch`, sintetik `g.chi`; `dfcandles`; har 15 s yangilanadi). Ulashilgan chizmalar alohida faqat-ko'rish qatlamida (`shSvg`), pastda karta: «Nusxa olish» (o'z chizmalariga, `shCopy`), «+ Indikatorlar» (`shInds`), «Yashirish».
- **Signal tahlili**: signal terminalida 📎 (`sigAttach`; tor ekranda «⋯» ichida) — joriy chizmalar/indikatorlar signalga biriktiriladi. `api/app/sig` javobida `an`; «Birjamda ochish» oynasida «📊 Signal tahlili» tugmasi → `chOpenKey('sig<id>')`.
- **Shablon havolasi**: shablon ro'yxatida 🔗 (`tplShare`) → `startapp=tp_<key>` havolasini Telegram'da ulashish; ochganda shablon nomi bilan (band bo'lsa «nom 2») qo'shiladi.

## 438. Oxirgi ishlatilgan sozlamalar eslab qolinadi
- Indikator sozlamasi (rang, uzunlik va h.k.) o'zgarsa `tc_indlast[tur]` ga yoziladi; ✕ bilan o'chirib qayta qo'shilganda standart emas, shu sozlamalar bilan qo'shiladi (`indLastP`). Yoqish/o'chirish (toggle) sozlamani o'zgartirmaydi.
- Chizma asbobi sozlamalar oynasida OK bosilsa uslub `tc_drlast[tur]` ga yoziladi (matn `tx` faqat Matn asbobida saqlanadi); shu turdagi yangi chizma shu uslub bilan chiziladi (`drAdd`). Ustuvorlik: ★ standart shablon → oxirgi ishlatilgan → `DRDEF`.
- Ikkalasi server sinxroni bilan (kalitlar `il`, `dl`) — boshqa qurilmada ham.

## 439. Watchlist qidiruvi — ro'yxatda yo'q tokenlar ham
- Watchlist maydoniga yozilganda (`wlFind`, 250 ms debounce) `POST /api/app/wlsearch {q}` — MEXC spot (`exchange.price_list` + `ticker_map` 24s %) va MEXC fyuchers (`futures.price_list`) birlashtirilgan ro'yxatdan: avval nom bilan boshlanadiganlar (hajm tartibida, aniq moslik birinchi), keyin ichida bo'lganlar, ≤30 ta. Faqat fyuchersdagilar «F» belgisi bilan.
- Natija qatorini bosish — grafik shu tangaga o'tadi (`wlGo`), «+» — joriy ro'yxatga qo'shish (`wlAddS`, qo'shilganda ✓); Enter — birinchi natijani qo'shadi; ✕ — qidiruvni tozalash.
- `api/app/tickers`: spot'da topilmagan tangalar narxi MEXC fyuchersdan (24s % siz).

## 440. Yuklamani kamaytirish: qurilmada kesh, siqish, kamroq so'rov
- **Shamlar qurilmada** (IndexedDB `tc` → `c`, kalit `cKey`: `p:<TANGA>|tf` yoki `s:<signal>|tf`, oxirgi 1500 sham, 7 kun): terminal/TF ochilganda avval keshdan darhol chiziladi, keyin serverdan faqat `since` = oxirgi sham vaqtidan boshlab so'raladi. Server (`_since/_inc`, `candles` va `dfcandles`) o'z keshidagi qatorlardan faqat shu vaqtdan keyingilarini `inc:true` bilan qaytaradi (odatda 1–2 sham); manba (`src`) mos kelmasa ilova to'liq qayta yuklaydi. Har 15 s yangilanish ham shu yo'l bilan — trafik ~1000 sham o'rniga 1–2.
- **Ilova sahifasi**: gzip (≈430 KB → ≈180 KB) + `ETag` (`PAGE_VER` + bot), `Cache-Control: no-cache` — o'zgarmagan bo'lsa 304, yangi versiyada darhol yangisi.
- **API javoblari** `/api/*` 1.5 KB dan katta bo'lsa gzip (`web.security_headers` middleware).
- **Watchlist qidiruvi** endi qurilmada: barcha juftliklar `POST /api/app/wllist` bir marta olinib `localStorage tc_wlall` da 1 soat saqlanadi, qidiruv mahalliy; faqat yozish to'xtagandan 600 ms keyin birinchi 12 natija narxi `tickers` bilan yangilanadi. Watchlist narxlari har 12 s (fonda 30 s) — avval 6 s.

## 441. Server yuklamasini kamaytirish: xotira, baza tozalash, moslashuvchan kuzatuv
- **Xotira** (bot o'rtacha 260 MB, cho'qqi 550 MB edi): `lazymp.memtrim()` — `gc.collect()` + glibc `malloc_trim(0)` (15 s da ko'pi bilan bir marta) har grafik (`chart.py`, 5 joy `plt.close` dan keyin) va natija kartasi (`card.py`) chizilgandan keyin — bo'shatilgan xotira OS'ga qaytadi. Railway: bot va web servislariga `MALLOC_ARENA_MAX=2` (glibc arena parchalanishini kamaytiradi).
- **Baza tozalash** (`db.housekeeping`, kunlik): `share_images` >30 kun, `news_share` >60 kun, `chart_share` (ch >90, tpl >365, sig >180 kun), ishlagan `price_alerts` >7 kun, `cex_orders` jurnali >180 kun, `user_chart` o'chirish belgilari >30 kun; natija logda «Kunlik tozalash: …». `share_image_put` endi har yozishda butun jadvalni tozalamaydi.
- **Bildirishnoma kuzatuvi** (`notify`): ochiq pozitsiya va order yo'q birja hisobi / Dip Funded foydalanuvchisi 10 daqiqada bir (`DUE`, `IDLE_SEC`), bor bo'lsa avvalgidek ~2 daqiqa. Ilovadan savdo qilinganda (`api_cextrade` yozuvchi amallar, `dftrade`) shu hisob darhol tez rejimga qaytadi — order bajarilishi xabari kechikmaydi.

## 442. E'lon: grafik yangilanishlari (417–441) + ushlagich xatosi
- `ANNOUNCE_KEY = announce_2026_11_chart`, `announce/2026-11-chart.{png,txt}` (rasm — ilovadan olingan 3 skrinshot (grafik + ƒx + watchlist) bilan 1600×1000 promo, oldingi e'lonlar uslubida); tugma «📈 Grafikni ochish» → `/app?tab=signals` (shaxsiy chatda web_app). Kanal: `ANNOUNCE_CH_KEY = announce_2026_11_chart_ch`, tugma `t.me/<bot>?startapp=<ANNOUNCE_START>` (endi o'zgaruvchi, avval `wallet` qattiq yozilgan edi). Bot deploy bo'lgach 60 s — barcha foydalanuvchilarga broadcast, 90 s — «Mamurjon mt» kanaliga (bir marta, bayroq bilan).
- Xato: grafikdan chiziq (TP/SL/limit/alert) o'chirilganda uning ⇕ ushlagichi (`LW.pl[k].hd`) ekranda qolib ketardi — `lwLines` endi uni ham olib tashlaydi.
- 442 (davomi): foydalanuvchi «bitta emas 4–5 ta rasm» dedi — e'lon birinchi deploy'da ketib qolmasligi uchun bot qayta ishga tushirildi va `ANNOUNCE_HOLD=True` bilan to'xtatildi (hech narsa yuborilmagan). Endi albom: `announce/2026-11-chart/1..5.jpg` (1080×1350: umumiy, ƒx indikatorlar, orderflow, chizish asboblari, savdo/alert/watchlist), `_ann_album/_ann_send` — papka bo'lsa `send_media_group` + ostida matn va tugmali xabar (broadcast `msg_ids` + `after`), bo'lmasa avvalgidek bitta `.png`. Kanalga ham shu albom.

## 443. Sessions — savdo seanslari indikatori
- «ƒx» → **Sessions**: Osiyo/Tokio 00–09, London 07–16, Nyu-York 13–22 (UTC). Har kun uchun seans shamlarining yuqori–past qutisi (`sessSvg`, SVG qatlam, `drDraw` boshida), shaffof fon + punktir ramka, ustida nom (tor bo'lsa TKY/LDN/NY) va keng bo'lsa oraliq %. Sozlama: har seansni yoqish/o'chirish va rangi, shaffoflik, ramka, nom. Faqat kunlikdan kichik TF da (1d+ da yashirin); ko'pi bilan 60 quti.

## 444. Sessions — to'liq sozlamalar (foydalanuvchi yuborgan LuxAlgo Sessions skrinshotlari bo'yicha)
- 4 seans (A–D; standart: New York 13–22, London 07–16, Tokyo 00–09, Sydney 21–06 — o'chiq), har birida: yoqish, nom, soatlar `HH:MM—HH:MM` (yarim tundan o'tishi mumkin — `sessMin`, kun kaliti boshlanish kuniga), Range (quti), Trendline (seans yopilishlari chiziqli regressiyasi), Mean (joriy o'rtacha HLC3, punktir), VWAP (seans VWAP, nuqtali), Max/Min (joriy max/min), rang.
- Umumiy: vaqt mintaqasi UTC ± (`tz`), quti shaffofligi 0–100 (TradingView kabi: 90 = juda shaffof), ramka, yorliq (quti tepasida o'rtada, tor bo'lsa 3 harf, keng bo'lsa oraliq %), chiziq qalinligi; **Dashboard** (burchakdagi jadval: seans, holat ochiq/yopiq, oxirgi seans oralig'i %; «Kengaytirilgan» — o'zgarish % va $ hajm; joyi 4 burchak, o'lcham); **ajratgichlar** — seans boshi (rangli punktir) va kun (punktir + hafta kuni nomi).
- Sozlamalar oynasi maxsus (`sessForm`, bo'limlar `.ish`); eski (443) parametrlar `sessP` bilan standartlarga to'ldiriladi. Chizish `sessSvg` (SVG qatlam), faqat kunlikdan kichik TF.

## 445. Sessions: kunlarni ajratish
- Kun ajratgichi endi standart yoqilgan (`ddv:1`) va yangi «Kunlarni fon bilan ajratish» (`dbg:1`) — juft kunlar och fon bilan; eski sozlamalarda bir marta yoqiladi (`p.v<2` migratsiyasi). Har kun tepasida (y=42, TP/SL yorliqlari ostida) kun nomi va sanasi: keng — «Dushanba 23.11», o'rtacha — «Du 23.11», tor — «Du» (`sessDay/sessDayS`, uz/ru/en). Kun chegarasi vaqt mintaqasi (`tz`) bo'yicha.

## 446. Sessions ichida har seansning o'z Volume profile'i
- Har seans katakchalari qatoriga «Volume profile» (`a_vp..d_vp`, standart o'chiq). Yoqilganda shu seans shamlari bo'yicha profil (`frVP` + `vpSvg`) seans qutisi ichida chapdan, seans rangida (pastga — qizil), POC va VAH/VAL ham seans rangida.
- Umumiy bo'lim «Seans hajm profili»: qatorlar soni (`vrs`, 6–80), kenglik % (`vwp`), hajm turi (o'sish/tushish, jami, delta — `vvt`), POC (`vpoc`), qiymat zonasi (`vva`).

## 447. Ikki marta bosish — pastki indikatorlarni yashirish/ko'rsatish
- Grafik maydonida (narx/vaqt shkalasidan tashqari) ikki marta tez bosish (≤320 ms, ≤30 px, har bosish «tap» — siljimagan) pastki panel indikatorlarini (VΔ, RSI, MACD, CVD, OI, Funding, Likvidatsiyalar va h.k. — `ov:0`) yashiradi (`paneTog`, `localStorage tc_ph`), asosiy grafik to'liq balandlikka yoyiladi; yana ikki marta — qaytadi. Ustki indikatorlar (EMA, Sessions…) va chizmalar ta'sirlanmaydi. Asbob tanlangan, chiziq surilayotgan, yorliq/chizma/mini panel ustida bosilganda ishlamaydi. Holat saqlanadi (`indLayout` har qayta qurishda hisobga oladi).
## 448. Grafik o'z-o'zidan kichrayishi tuzatildi
- (1) Narx shkalasi endi faqat shamlar bo'yicha (overlay indikatorlar — EMA/Supertrend/BB/VWAP va h.k. — `autoscaleInfoProvider:null`); ⚙ «Ko'rinish»da `sco` (Masshtab faqat shamlar bo'yicha, default yoqiq) bilan o'chirsa bo'ladi. (2) se autoscale'da TP/SL/alert chiziqlari uchun zaxira `pad` 1.2→0.3 — uzoqdagi chiziqlar shamlarni siqmaydi (yorliq tepada/pastda ko'rinadi). (3) csLoad (boshqa qurilmadan sozlama sinxroni ~har daqiqa), chSet ap/cancel, ctSet endi `LW.dk=''` qilmaydi — faqat `LW.cst=null;lwData()`; zoom/`g.vr` saqlanadi (replay'da qoldi). (4) ctApply narx shkala `mode`ni faqat o'zgarganda qo'llaydi (`LW.cmode`).

## 449. Grafik foni — o'z rangi va gradient
- ⚙ Grafik sozlamalari → Ko'rinish → Fon: tayyor ranglarga qo'shimcha «O'z rangi» (`bg:'cus'`) va «Gradient» (`bg:'grd'`). `bg1`/`bg2` — 13 ta to'q rang (`BGP`) + «+» (ixtiyoriy rang, `<input type=color>`, setCtl turi `bc`); `gd` yo'nalish v ↓ / h → / d ↘ / u ↗ / r ◎ (radial); `ga` rang kuchi 20–100%.
- `bgCss(K)` CSS fonni `LW.el.style.background`ga qo'yadi, LWC fon shaffof bo'ladi (LWC faqat vertikal gradientni biladi). Sozlama `cs` orqali serverga sinxronlanadi.
- chSet cancel ham endi `LW.dk=''` qilmaydi (zoom saqlanadi).

## 450. Oq va och fonlar
- Fon tanlovida «Oq» (`#ffffff`), rang palitrasi `BGP` boshiga 6 ta och rang (oq, kulrang, och ko'k, krem, och yashil, och pushti).
- `bgLum(K)` — fon yorqinligi (gradientda ikki rang o'rtachasi × rang kuchi); > .45 bo'lsa `LW.lite`: o'q matni to'q, panjara/chegara/kursor qora tusda; standart sham ranglari to'qroq (#089981 / #f23645), foydalanuvchi o'zi tanlagan ranglar o'zgarmaydi.
- Tayyor rangli fonlar ham endi CSS orqali `LW.el`ga (narx/vaqt o'qlari ham bir xil fon).

## 451. Och fonda volume va indikatorlar to'qlashadi
- `lcWrap(ch)` (lwMount'da) chart'ning addLine/Histogram/Area/BaselineSeries'ini o'raydi: `LW.lite` bo'lsa seriya opsiyalaridagi `*Color` va setData/update'dagi har nuqta `color`i `lcol()` orqali o'tadi.
- `lcol(c)`: oq/kulrang (L>.72, past to'yinganlik) → to'q kulrang; yorqin rang (L>.4) → `max(.55,.45/L)` ko'paytma bilan to'qroq, shaffoflari ×1.5 kuchliroq; to'q ranglar o'zgarmaydi. Kesh `LCC`. Qorong'i fonda hech narsa o'zgarmaydi.
- chOpts `LW.lite` o'zgarganda indikatorlarni qayta quradi (`indApply(true)`) va volume'ni yangilaydi.

## 452. Kompyuter ilovasi (Windows / macOS / Linux)
- `desktop/` — Tauri v2 ilova. Oyna `https://<WEB_URL>/app?desk=1` ni ochadi (interfeys serverdan — yangilanish uchun qayta o'rnatish shart emas). Boshqa hostlarga navigatsiya (t.me, birjalar) `on_navigation` da ushlanib tizim brauzerida ochiladi (`tauri-plugin-opener`); `single-instance` — ikkinchi nusxa ochilmaydi, borini oldinga chiqaradi. HOST `src-tauri/src/main.rs` da (web domeni o'zgarsa — shu yerda va `dist/index.html`da).
- Ikonka: `desktop/icon.png` (1024) → `npx tauri icon icon.png` → `src-tauri/icons/` (faqat desktop o'lchamlari saqlangan).
- Yig'ish: `.github/workflows/desktop.yml` (tauri-action) — `desktop/**` o'zgarganda yoki qo'lda; Windows NSIS (.exe, currentUser), macOS universal .dmg, Linux .AppImage/.deb → GitHub Release `desktop-v<versiya>` (repo ochiq — fayllar hammaga ochiq). Yangi reliz: `tauri.conf.json` + `Cargo.toml` + `package.json` versiyasini oshirish. Imzo yo'q: Windows SmartScreen «More info → Run anyway», macOS o'ng tugma → Open / `xattr -cr`.
- Kirish: `POST /api/app/desk` op=start → `{tok, url=t.me/<bot>?start=desk_<tok>}`; bot `/start desk_<tok>` → `db.desk_confirm` (jadval `desk_login`, 15 daqiqa); ilova har 2 s op=poll → `db.desk_take` (bir martalik) → `sid = desk.<uid>.<exp>.<sig>` (`web.desk_sign`, HMAC kaliti BOT_TOKEN'dan, 180 kun). `web.verify_init_data` `desk.` bilan boshlansa `desk_verify` — sid Mini App initData o'rnida ishlaydi (barcha API o'zgarishsiz).
- webapp.html: `DESK` (?desk=1 → localStorage `tc_desk`; Telegram initData bo'lsa o'chiq), sessiya `tc_dsk` {sid,user}. `tg` — shim (confirm/alert, havolalar `deskOpen` → location.href → Tauri tashqariga ochadi, haptic/BackButton bo'sh, `isVersionAtLeast` false, downloadFile → <a download>). Sessiyasiz → `deskLogin()` ekrani; `me` 403 bersa `deskOut()`. Profil: DESK'da «Chiqish», aks holda «💻 Kompyuter uchun ilova» → `/desktop`.
- `/desktop` — yuklab olish sahifasi (GitHub API releases, 10 daqiqa kesh, User-Agent bo'yicha OS birinchi), `/desktop/icon.png`.

## 453. Kompyuter ilovasi — Trade Control logosi
- `desktop/logo.png` — foydalanuvchi bergan rasmiy logo (shamlar + «TRADE CONTROL», qora fon, 512 px). Kirish ekrani (`#dsklog .dlg`) va `/desktop` sahifasida (`/desktop/logo.png`, `mix-blend-mode:screen` — qora fon ko'rinmaydi).
- Ilova ikonkasi `desktop/icon.png` — logodagi shamlar belgisi (matnsiz, kichik o'lchamda o'qilishi uchun) qora yumaloq kvadratda; `npx tauri icon` bilan `src-tauri/icons/`. Versiya 0.1.1 (yangi reliz).
- Repo `.gitignore` `*.png` ni e'tiborsiz qoldiradi — desktop PNG'larini `git add -f` bilan qo'shish kerak.

## 454. Kompyuter ilovasi — keng ekran (TradingView kabi)
- `DESK` va oyna ≥ 1100 px → `html.dwide` (`dwSet()`, resize'da qayta). Chapda doimiy to'liq ekran grafik `#lwfs` (`right:var(--dw)`): yuqorida asboblar, chapda chizma asboblari, o'rtada grafik, o'ngda watchlist (`#lwwl` — dwide'da overlay emas, alohida ustun). O'ngda ilova ustuni `--dw:400px` (body, .nav, .page, .sheet, .toast shu ustunga).
- `deskChart()` — hech qanday sahifa ochiq bo'lmasa oxirgi tanga (`tc_dsym`, chTerm yozadi; default BTC) grafigini ochadi va `lwFs(true)` + watchlist. `pageHide()` dwide'da uni qayta chaqiradi.
- Oddiy grafik terminali (`S.page.ch`) sahifasi o'ng ustunda yashirin (`.page.dhid`, `dwPage()`), signal/birja/Dip Funded terminalida esa o'ng ustunda pozitsiya, TP/SL, savdo formasi; u yerdagi takror `#lwtb`, `#tbox`, `.thint` yashirin.
- dwide'da `lwFs(false)` ishlamaydi, `lwMount` yangi terminalda to'liq ekranni yopmaydi (`LW` qayta yaratilganda fs/wl/wlp saqlanadi, eski `LW.el` olib tashlanadi), `navBack` to'liq ekranni yopmaydi; ✕ va ⛶ tugmalari yashirin.
- `pgOn()` — avtomatik yangilanish shartlarida `!S.page` o'rnida (dwide'da fon grafik terminali «sahifa ochiq» deb hisoblanmaydi).

## 455. Kompyuter ilovasi qobig'i — TradingView Desktop uslubi (`/desk`)
- `desk.html` (alohida fayl, `webapp.desk_page` — gzip+ETag, `__COINS__` qo'yiladi). Bot va Mini App o'zgarmaydi; kompyuterda top-level `/app?desk=1` sessiya bo'lsa `/desk`ga o'tadi (eski ko'rinish: `&m=1`), kirishdan keyin ham `/desk`.
- Yuqorida tablar (`tcd_tabs`, `tcd_act` localStorage; Ctrl+T / Ctrl+W / Ctrl+Tab, o'rta tugma bilan yopish). Tab turlari: `home` (Yangi tab), `chart` (sym), `scr`, `heat`, `cal`, `app` (tab=wallet/signals/top/tour/dip/df).
- Yangi tab: «Trade Controller», tanga qidiruvi (skrinner ma'lumotidan), grafik maketlari (`tcd_rc` — oxirgi 8 grafik, 3 tasi ko'rinadi) + «Yangi grafik», gradient tasma, 10 plitka (Grafiklar, Skrinner, Issiqlik xaritasi, Iqtisodiy taqvim, Birja·Portfel, Signallar, Top, Turnir, DIP, Dip Funded).
- Skrinner: `POST /api/app/screener` (`exchange.ticker_full` — [nom, narx, %, hajm, yuqori, past], 20 s kesh, ≤1500); filtrlar, qidiruv, ustun bo'yicha saralash, diapazon belgisi, 150+200 qator; qatorni bosish → grafik tabi (Ctrl — fonda). 20 s'da yangilanadi (faqat ko'rinayotgan tab).
- Issiqlik xaritasi: o'sha ma'lumot, squarified treemap (o'lcham √hajm, rang 24s %), Top 50/100/200.
- Iqtisodiy taqvim: `POST /api/app/econ` (econcalendar.fetch_week, 10 daqiqa kesh), kunlar bo'yicha, keyingi hodisa ajratilgan, o'zbekcha nom + asl nom.
- Grafik va bo'lim tablari — iframe `/app?desk=1&emb=1` (`EMB`); grafik tabi `&solo=1` (`html.solo` — o'ng ilova ustuni yo'q, grafik butun kenglikda) va `&sym=` (deskChart bir marta oladi). Ichki ilova `deskPost()` bilan qobiqqa `{tc:'sym', sym, px, ch}` yuboradi (tab nomida jonli narx). `dwFs()` — grafik o'rnatilguncha kutib to'liq ekranga o'tkazadi.
- Foydalanuvchi menyusi: til, mobil ko'rinish (app tab), yuklab olish sahifasi, chiqish.

## 456. Kompyuter ilovasi — mobil menyu yo'q, bo'limlar native
- Foydalanuvchi: «bu ko'rinish (mobil Bosh/menyu) ilovada umuman chiqmasin, faqat bot uchun; funksiyalarini ilova ichiga joylashtir». Qobiqda `app` tab turi yo'q (eski saqlangan tablar `APPK` bilan native turlarga o'tadi), foydalanuvchi menyusida «mobil ko'rinish» o'rniga Sozlamalar.
- Plitkalar 12 ta (6 ustun): Grafiklar, Skrinner, Issiqlik xaritasi, Taqvim, Signallar, Statistika, Birja·Portfel, Dip Funded, DIP, Top, Turnir, Sozlamalar. Bo'lim tablari yagona (`topen` ochiq bo'lsa o'shanga o'tadi).
- `sigP` Signallar: guruh tanlash (`tcd_ws`), KPI (ochiq natija %/$, ochiq soni, depozit spot/fut, umumiy statistika), jadval (ID, tanga+yo'nalish+lev, holat, kirish, narx, SL, TP nuqtalari, P&L, $, vaqt), amallar: 📈 (signal grafigi tabi), BE, 50%, Yopish/Bekor, ⋯ (stop, TP, 25/75%, qo'shimcha limit, TP/SL qo'yish, kirish, hajm, limitlarni bekor, ulashish, tarix — `api_act` aynan Mini App amallari). 15 s yangilanadi. «+ Yangi signal» — modal forma (guruh, spot/futures, leveraj, yo'nalish, tanga, bozor/limit, TF, SL, TP, summa) → `newsig` dry (tekshiruv oynasi, foizlar bilan) → Yuborish.
- `statP` (api_period: spot/fut, kun/hafta/oy/yil/hammasi, KPI + tangalar jadvali), `topP` (api_top: guruhlar/kanallar/futures), `tourP` (api_tour: Dip Funded + ichki turnir), `portP` (api_cex: umumiy balans, birja kartalari rasmiy logolar bilan, pozitsiyalar, aktivlar, ulash modal → cexadd, uzish → cexdel), `dipP` (diptop + diptasks: Ochish/Tekshirish → diptask), `dfP` (act dfacc: hisoblar jadvali, sotib olish/bog'lash havolalari), `setP` (hisob, til, bildirishnomalar → api_ntf, yuklab olish, chiqish). Modal/confirm/toast — qobiqning o'zi.
- Birja logolari: `desk_page` Mini App'dagi `var CEX=[` … `var CXN=0;` bo'lagini `__CXL__` o'rniga qo'yadi (cexMeta/cexBadge aynan), `dfLogo` qobiqda.
- Grafik tablari: oddiy — `solo=1`; signal (`sig`,`ws`) va birja/Dip Funded (`cx` → `ws=cx:<ex>&tab=signals`) — `tcol=1`: chapda grafik, o'ngda FAQAT signal boshqaruvi yoki savdo formasi (`html.tcol` — .top, .nav, orqaga tugmasi, fon bezaklari yashirin). Ilova ichida `DQ` (EMB parametrlari): `ws` (raqam yoki `cx:`), `sig` → load'dan keyin `openTerm` + `dwFs`, aks holda `deskChart`.

## 457. Kompyuter ilovasi — Kripto bozori (Coins) va taqvim TradingView kabi, o'ng watchlist
- `POST /api/app/coins` — CoinGecko /coins/markets 1000 tanga (4 sahifa, 2.5 s oraliq, 5 daqiqa kesh, Lock), `price_change_percentage=1h,24h,7d,30d,1y`; qator: [rank, tiker, nom, rasm, narx, 1s, 24s, 7k, 30k, 1y, kap, hajm, aylanmada, maks, ATH, ATH%, 24s yuqori, past, FDV, [kategoriyalar]]; kategoriyalar `CG_CATS` (L1, L2, Meme, AI, DeFi, RWA, Gaming, Stable, CEX, DEX, Privacy, Solana) — har biri category= so'rovi, 6 soat kesh (`_CGC`). `x` — birjada savdodagi tikerlar (ticker_full).
- Skrinner `scrP`: «Kripto bozori / Tangalar ▾» (▾ — «Birja juftliklari» eski rejimi `pairsP`), ro'yxat chiplari (O'suvchilar, Tushuvchilar, Yirik/Kichik kapital, Eng ko'p savdo, volatil, qimmat, ATH ga yaqin/uzoq, Yuqori hajm/kap, Birjada bor) + kategoriya chiplari; tablar Umumiy (reyting, narx, 24s%, kap, hajm, aylanmada, hajm/kap, kategoriya, 24s diapazon) / Natijalar (1s, 24s, 7k, 30k, 1y, ATH, ATH dan) / Ta'minot (kap, FDV, kap/FDV, aylanmada, maks, %); ustun saralash, qidiruv; birjada yo'q tanga bosilsa ogohlantirish.
- Taqvim `calP`: `econcalendar.fetch_all` (thisweek + nextweek bo'lsa, barcha davlatlar va ta'sir), `api_econ` qatorida `c` (valyuta). Bugun/‹/› hafta, 7 kun kartasi (Yuqori/O'rta/jami; bosilsa — faqat shu kun), muhimlik (Hammasi/O'rta+/Yuqori) va davlat chiplari (flagcdn.com bayroqlari) — `tcd_calf`da saqlanadi; jadval: vaqt (takrorlanmaydi), davlat, muhimlik ustunchalari, hodisa (USD — o'zbekcha + asl), haqiqiy, prognoz, oldingi; keyingi hodisa ajratilgan.
- O'ng panel (`#side` 330px + `#rail` 44px ikonkalar: watchlist, skrinner, taqvim, issiqlik, signallar) — faqat grafik bo'lmagan tablarda (grafikda o'z watchlist'i bor). Ro'yxat `tc_wls` (Mini App grafik watchlist'i bilan bir xil, `tc_sync` + `api_chart op:put items` sinxron), narxlar api tickers 10 s; Tanga/Oxirgi/O'zg./%; qatorni bosish — grafik tabi; + qo'shish, × o'chirish, ro'yxatlar menyusi. `tcd_sb` — ochiq/yopiq.
- Tarjima: yangi signal tekshiruv sarlavhasi kaliti `pvw` (taqvimdagi `pv` — «Oldingi» bilan to'qnashmasin).

## 458. Kompyuter ilovasi grafigi — SELL/BUY, birjalar oynasi, pastki savdo paneli (TradingView «Trade» kabi)
- Faqat `DESK && dw() && LW.fs` (`bpOn`). `#bsb` — grafik chap tepasida SELL | spred | BUY narx qutichalari (`bsbDraw`, lwLeg'da yangilanadi). Bosilganda: birja tanlanmagan/ulanmagan bo'lsa — `brkOpen` («Birjangiz bilan savdo»: CEX + DEX + Dip Funded, Mini App'dagi `cexBadge` rasmiy logolar, «● Ulangan»/«Ulash»; ulanmaganida oyna ichida kalit formasi → `cexadd`; Dip Funded → qobiqda DF tabi `postMessage {tc:'open',k:'df'}`); tanlangan bo'lsa — order chiptasi `#ot`.
- `#ot` (o'ng tepada suzuvchi): Long/Short (Buy/Sell), Futures/Spot (hisob `trade` huquqiga qarab), Market/Limit, narx, summa USDT, leveraj 3–50x, TP/SL → tasdiq → `cextrade` `fut_order` {sym, type, side long/short, lev, margin=summa/lev, price?, tp?, sl?} yoki `spot_order` {side, quote, price?} (Mini App `tvGo` bilan bir xil).
- `#lwbp` pastki panel (`#lwfs` ichida, `#lwfsf` oldidan): sarlavha — birja (▾ almashtirish), Balans/Spot/Futures/uPnL, ⟳, ▾ yig'ish (34px), □ kattalashtirish (70%), ✕ yopish; tepasidagi chegara (`.bpd`) sudrab balandlik (120px…). Tablar: Pozitsiyalar (Yopish → fut_close frac 1), Orderlar (fut_open + spot_open, Bekor → *_cancel), Aktivlar, Savdo tarixi (`cextrades`, hozircha Binance). Qatorni bosish → grafik o'sha juftlikka (`wlGo`). 15 s yangilanadi. Holat: `tcd_brk` (birja), `tcd_bp` (ochiq), `tcd_bph` (balandlik).
- CSS to'qnashuvlar: `#lwfsc>div{inset:0}` sababli `#lwfsc>#bsb/#ot` alohida joylashuv; modal klasslari `.bkx`, `.bgr` (`.bk` — orqaga tugmasi, `.bg` band).

## 459. Simulyator (paper trading) va birjalar oynasi tartibi
- «Birjangiz bilan savdo» oynasi tartibi: **Dip Funded → Simulyator → CEX (CEX ro'yxati) → DEX**. Simulyator doim «ulangan» (`con.paper`), belgisi `exB('paper')` (kolba), nomi `exN`.
- Server: jadvallar `paper_acc` (balans, start), `paper_pos`, `paper_ord` (limit, marja band), `paper_hist`; `db.paper_*` funksiyalari (`PAPER_START` = 10 000). `POST /api/app/paper` op: `state` | `order` {sym …USDT, side long/short, type market/limit, price, margin, lev 1–125, tp, sl} | `close` {id, frac} | `cancel` {id} | `tpsl` | `reset` {bal}. Narx — `exchange.ticker_map` (spot). Har `state`da: limit order (long: narx ≤ limit, short: ≥), likvidatsiya (`_paper_liq`: entry·(1∓(1/lev−0.5%))), SL, TP — joriy narx bilan tekshiriladi (sabab: liq/sl/tp/manual). PnL = qty·(narx−kirish)·yo'nalish, zarar marjadan oshmaydi; kapital = balans + marjalar + uPnL.
- Ilova: `BP.ex=='paper'` — order chiptasi (Spot/Futures o'rnida «Simulyator», leveraj 1/5/10/20/50x, summa = pozitsiya hajmi, marja = summa/lev), pastki panel `bpDrawP` (Kapital, Erkin balans, uPnL, Natija %, «Qayta tiklash» → prompt), tablar Pozitsiyalar (50% / Yopish), Orderlar (Bekor), Savdo tarixi (sabab bilan); 10 s yangilanadi.

## 460. Chizma asboblari — TradingView kabi to'liq katalog, ★ sevimlilar va suriladigan panel
- Katalog `GXT` (~75 asbob): qator `[kalit, uz, ru, en, nuqtalar (1–7 | 'm' ko'p nuqta | 'f' erkin chiziq), qisqa tugma]`. Yangi kalitlar `x…` prefiksli, eskilari (`tl ry hl pc fb rc vp fr lp sp tx ms ar`) saqlangan. `GXM[k]={n,p,sc,g}`, bo'limlar `GXS` (guruhlar `ln fib pat fc sh tx`) va sarlavhalar `GXH`. Ikonkalar `GXI` (28×28) `DRI`ga qo'shiladi, `DRG` `GXS`dan qayta quriladi.
- Menyu `gxMenu`: bo'lim sarlavhalari, ikonka, nom, qisqa tugma va ★ (`b.gxf`). Sevimlilar `tc_drfav` (localStorage) + server sinxron `drfav` (`_CH_KEY`, `csPush`).
- Sevimlilar paneli `#gxbar`: chart ustida doim turadi, ⠿ orqali suriladi (`tc_dfpos`), chap paneldagi ★ (`.gxbt`) yoqadi/o'chiradi (`tc_dfbar`).
- Chizish: `gxDown/gxMove/gxUp/gxFin` — 1 nuqta → `drAdd`; 'f' (mo'yqalam) → `LW.fd`; 2 nuqta → `LW.dd`; ≥3 yoki 'm' → `LW.gd` (bosib-bosib; 'm' — ikki marta bosish yoki Enter bilan tugaydi, Esc — bekor). Ko'p nuqtalilar `d.pts`da saqlanadi, chizish `gxOne`, tutqichlar `p<i>`.
- Qisqa tugmalar: Alt+T (trend), Alt+H (gorizontal), Alt+J (gor. nur), Alt+V (vertikal), Alt+C (kesishma), Alt+F (Fib), Alt+Shift+R (to'rtburchak).
- Soddalashtirilganlar: Gann kvadrat yoylari, ichki vilka, ghost feed — taxminiy. Sozlamalardagi koordinatalar faqat birinchi 2 nuqtani o'zgartiradi.

## 461. Kompyuter grafigi — TradingView kabi yuqori qator, ramkasiz asboblar
- `dw()` rejimida `lwFsHdr` → `drActW(g)`: intervallar qatorda (`TFL`, `tfLb`: 1d→D, 1w→W, 1M→M), grafik turi, «ƒx Indikatorlar», «Alert», «Replay» (matnli, `DWL` uz/ru/en), ↶↷ doim ko'rinadi (bo'sh bo'lsa xira, `DWI`), keyin `#gxslot` — sevimli asboblar paneli shu yerda; o'ngda `drActR(g)` (ko'p grafik, sozlamalar, 📎) + yuklab olish/ulashish. Mobil (`drAct`) o'zgarmagan.
- Ramkasiz: `html.dwide` da yuqori qator va chap paneldagi `.chip` lar fon/ramkasiz, faqat hover va faol (lime) fon.
- Sevimlilar paneli rejimi `tc_dfbar`: `'0'` o'chiq, `'f'` grafik ustida suzadi (`tc_dfpos`), boshqa — yuqori qatorga joylashgan (`#gxbar.dock`, `gxDock/gxHost/gxMode`). ⠿ dan tortib chiqarilsa suzuvchi bo'ladi; yuqori qatorga qaytarib tortilsa yoki ⠿ 2 marta bosilsa — joyiga qaytadi. Joy yetmasa `#gxslot` gorizontal suriladi (g'ildirak).

## 462. Birja tanlash — BUY yonida belgi
- `#bsb` ga BUY yonida `.bsx` (`data-bs="ex"`): joriy birja logosi (`exB(BP.ex,22)`), tanlanmagan bo'lsa «+». Bosilganda `bsxMenu` (flyOpen): Dip Funded → Simulyator → ulangan birjalar (`S.cex.acc`, kerak bo'lsa `api('cex')`), «+ Birja ulash» (`brkOpen`), «Savdo paneli — ko'rsatish/yashirish» (`bsxPanel`). Tanlash `bsxPick` — `BP.ex`, panel ochiladi, `bpLoad(1)`.
- Pastki panel ✕ bilan yopilsa ham shu belgidan qayta ochiladi. `bsbDraw` kaliti narx + `BP.ex` + `BP.open`. Matnlar `BSXT` (uz/ru/en).

## 463. Grafikda o'ng tugma menyusi (TradingView kabi)
- `contextmenu` (faqat `pointer:fine`, `LW.el` ichida) → `cmOpen(e)` (flyOpen, `.cmx`): Grafik ko'rinishini tiklash (`cmReset`, Alt+R), Narxni nusxalash (`cmCopy`, clipboard), Chizmani qo'yish (`cmPaste`, Ctrl+V; Ctrl+C — tanlangan chizma `LW.clip`ga), Alert (`cmAlert` → `alAdd`, Alt+A), Sotib olish/Sotish limit va Order qo'shish (`cmOrd` → `OT.type='limit'`, `OT.price`, `bsClick`; faqat `bpOn()`; Alt+Shift+B / Alt+Shift+S / Shift+T), Gorizontal chiziq (`cmHl`), Vertikal chiziqni vaqtga qulflash (`LW.vlk`, `cmVlSvg` drDraw'da), Obyektlar ro'yxati (`cmTree`: chizmalar — tanlash/✕, indikatorlar → indSet), Rasm yuklab olish, Chizmalarni o'chirish (N), Indikatorlarni o'chirish (N, `on=0`), Sozlamalar.
- Qisqa tugmalar kursor narxi bo'yicha ishlaydi (`LW.mxy` — mousemove, `cmPx`). Chizish jarayonida o'ng tugma chizmani bekor qiladi. Matnlar `CMT` (uz/ru/en), ikonkalar `CMI`.

## 464. O'ng burchak ikonkalari va o'ng vertikal panel (TradingView kabi)
- `drActR` (dw): ko'p grafik, 📎 | sozlamalar (`TRI.set`, olti burchak), to'liq ekran (`dtFs` → qobiqqa `{tc:'fs'}` → `requestFullscreen`), kamera (`dtShot`: yuklab olish / rasmni nusxalash `dtCopyImg` / ulashish), lampochka (`dtOpen('sig')`), «Savdo ▾» (`.dtrd`, joriy birja logosi → `bsxMenu`), «Dip Funded» (`.dtpr` → `dtOpen('df')`). Kompyuterda ☰, yuklab olish, ulashish yuqori qatordan olindi.
- O'ng vertikal panel `#lwrail` (`rlDraw`, `lwfsb` ichida, `order:9`): ro'yxat (watchlist, `wlTog`), alertlar (`LW.rp='al'`: joriy tanga alertlari, % masofa, ✕ `alDel`, «+ Alert qo'shish» → `drTool('al')`), obyektlar (`LW.rp='tr'`: chizmalar — tanlash/✕, indikatorlar → `indSet`), savdo paneli (`bsxPanel`/`bsxMenu`). Panel `#lwrp` (`rpDraw`, `rpClick`); bir vaqtda bitta panel. Matnlar `TRT`.
- desk.html: `{tc:'open',k}` (PG dagi sahifa tabini ochadi — Dip Funded uchun ham) va `{tc:'fs'}` qabul qilinadi.

## 465. Kompyuter ilovasida ulashish
- `lwShot('share')` DESK'da → `dshShare()`: o'z oynasi `#dsh` — grafik rasmi (oldindan ko'rish), «Grafik havolasi (chizmalar bilan)» `https://t.me/BOT?startapp=ch_<ck>` (`chartpub`), «Rasm havolasi» (`chartshot` mode='dl'), Nusxalash; Telegram / X / WhatsApp (`window.open`), rasmni nusxalash (`dtCopyImg`), yuklab olish (lokal canvas). `lwShot('dl')` DESK'da — to'g'ridan lokal yuklab olish (iframe rasm sahifasiga o'tib ketmaydi).
- `deskOpen` (tg shim openLink/openTelegramLink): `t.me/share/url?...` → `dshLink(url,text)` umumiy ulashish oynasi (signal, natija kartasi, referal va h.k.); boshqa tashqi havolalar `window.open`. Matnlar `DSH`, ikonkalar `DSHI`.

## 466. Narx shkalasida o'ng tugma menyusi
- `contextmenu` narx shkalasi ustida (`e.clientX > LW.el.right − priceScale('right').width()`) → `psMenu(e,sub)`: Narx shkalasini tiklash (`psReset`), Avto (`psAuto`, autoScale), Faqat narx grafigi bo'yicha (`csG().sco`), Teskari (`ctS().inv` → invertScale, Alt+I), Oddiy / Foiz (Alt+P) / 100 ga indekslangan / Logarifmik (Alt+L) — `ctS().pm` 0..3 (`log` = pm==1, eski `log` bilan mos), Yorliqlar › (oxirgi narx yorlig'i `CSD.lv`), Chiziqlar › (oxirgi narx chizig'i `pl`, panjara `grid`), Boshqa sozlamalar → `chSet`. `psCs` tc_cs ni o'zgartirib `csPush('cs')` qiladi. Matnlar `PST`.
- Qisqa tugmalar to'qnashuvi tuzatildi: eski terminal ishlovchisidagi Alt+T/H/R/F/V/A/I olib tashlandi (Alt+T asbobni yoqib darhol o'chirardi). Indikatorlar — «/».

## 467. Tanga qidiruvi (TradingView «Symbol search»)
- Kompyuter sarlavhasida tanga yumaloq qutichada (`.dsy`: logo + nom + 🔍) → `ssOpen()`; yonida ⊕ (`.dsc`) → `ssOpen('',1)` taqqoslash rejimi. Grafikda harf/raqam yozilsa (modifikatorsiz) oyna shu belgi bilan ochiladi.
- Oyna `#ssm`: katta qidiruv maydoni, toifalar Hammasi/Spot/Futures/Ro'yxatim (`SS.cat`), bo'sh qidiruvda «Oxirgilar» (`tc_ssr`, 8 ta) + ro'yxat; har qatorda logo, juftlik, turi (perpetual/spot), narx, 24s %, + ro'yxatga (`wlAddS`), taqqoslash rejimida ⇄ (`ssCmp` → Compare indikatori). ↑↓ / Enter / Esc. Manba `wlAllList` (tc_wlall), narxlar `api('tickers')` (14 ta, 350 ms kechikish). Tanlash `ssPick` → `wlGo`. Matnlar `SST`.

## 468. OHLC qatori grafik ustida (shaffof)
- Kompyuterda `#lwfso` alohida qator emas: `lwFs` uni `#lwfsc` ichiga ko'chiradi (`#lwfsc>#lwfso` — chap tepada, fonsiz, `pointer-events:none`, matn soyasi). Tanga nomi qo'yilmaydi (sarlavhada bor). SELL/BUY uning ostida (`html.dwide #lwfsc>#bsb` top:30px left:10px). Och fonda `html.lw-lite` (chOpts) — to'q matn.

## 470. Akkaunt avatari (kompyuter ilovasi)
- `user_avatars.own` (yangi ustun): true — foydalanuvchi o'zi yuklagan rasm; `db.set_user_avatar(uid,img,own)` Telegram rasmi (own=False) bilan o'z rasmini almashtirmaydi, rasm o'zgarsa `key` yangilanadi (kesh). `db.user_avatar_info`, `db.clear_own_avatar`. DIP reytingi avatar sikli (`dip_avatar_job`) ham shu qoidaga bo'ysunadi.
- `POST /api/app/avatar` op: `get` (rasm yo'q yoki 24 soatdan eski va o'ziniki emas — `_tg_user_avatar`: Bot API getUserProfilePhotos → 256px kvadrat JPEG), `put` {img data-URL} (`_avatar_jpeg`, own=true), `del` (Telegram rasmiga qaytish). URL `/av/<key>.jpg`.
- desk.html: `AV`, `avLoad`, `avPick` (fayl → 512px kvadrat canvas → put), `avHtml`; o'ng yuqori `#me` da rasm (bo'lmasa harf), menyu: «Rasmni o'zgartirish», «Telegram rasmiga qaytarish» (own bo'lsa); Sozlamalar → Hisob: katta avatar (✎ bosiladi) + tugmalar. Kirishda avtomatik `avLoad()` — Telegram rasmi o'zi yuklanadi.
- Email orqali ro'yxatdan o'tish hozir yo'q (kirish faqat Telegram orqali).

## 471. Tashqi havolalar (Dip Funded «Hisob olish» va h.k.) kompyuter ilovasida
- `extOpen(u)` (desk.html va webapp.html): Tauri ichida (`__TC_DESKTOP` — 0.1.2 dan `initialization_script`, yoki `__TAURI_INTERNALS__`/`__TAURI__`) asosiy oyna (`top.location`) shu manzilga yo'naltiriladi → `on_navigation` uni to'xtatib tizim brauzerida ochadi; oddiy brauzerda `window.open`, bloklansa — shu oynada. `a[target=_blank]` bosilishi ham (capture) shunga o'tadi; `deskOpen`, ulashish tugmalari ham `extOpen`.
- Nomlar `'__TAURI_'+'INTERNALS__'` ko'rinishida bo'lib yozilgan (jscheck `__X__` ni almashtiradi).
- Ilova 0.1.2 (main.rs: `.initialization_script("window.__TC_DESKTOP = 1;")`).

## 472. Akkaunt menyusi (TradingView kabi)
- desk.html `#me` → `amOpen`: katta avatar (✎ — rasm) + ism/@username; Sozlamalar (Ctrl+,), Yangi tab (Ctrl+T), Yopilgan tabni qayta ochish (Ctrl+Shift+T; `CLS` steki — `tclose` yozadi, `treopen`), Buferdagi havolani ochish (`amClip`: tanga nomi → grafik tab, havola → `extOpen`), Masshtab − 100% + (`zmSet`, `tc_zoom`, 50–200%, `html.style.zoom`; Ctrl+= / Ctrl+- / Ctrl+0), Til, Rasmni o'zgartirish / Telegram rasmiga qaytarish, Ilovani yuklab olish, Chiqish. Matnlar `AMT`, ikonkalar `AMI`.
- iframe (grafik) ichida bosilgan Ctrl+, = - 0 T W Tab qobiqqa `{tc:'key'}` bilan uzatiladi (webapp.html, `DESK&&EMB`).
- Mavzu (Tizim/Qorong'i/Yorug') hali yo'q — butun ilova faqat qorong'i.

## 473. Kompyuterda shrift va raqamlar (TradingView kabi tiniq)
- Shrift to'plami `TVF` = -apple-system, BlinkMacSystemFont, "Trebuchet MS", Roboto, Ubuntu, sans-serif (TradingView'niki; Windows'da Trebuchet MS — avval Arial'ga tushib qolardi). `html.dwide` va desk.html'da; `font-variant-numeric:tabular-nums` (raqamlar bir xil kenglikda), `font-feature-settings:normal`.
- Grafik (`chOpts`, faqat dw): shkala/vaqt matni 12px (avval 10), rang `#b2b5be` to'liq (avval 62% shaffof), och fonda `#131722`. Mobil o'zgarmagan.

## 474. Simulyatordan guruh/kanalga signal
- Simulyator order oynasida (`BP.ex=='paper'`) «📣 Guruhga signal ham yuborish» (`OT.sig`) va ulangan guruh/kanallar (`sgWs()` — `S.ws` dan shaxsiy bo'lmaganlari, bir nechtasini tanlash `OT.sws`); holat `tc_otsig`. TP maydoniga bir nechta TP vergul bilan (simulyator pozitsiyasiga birinchisi).
- `otGo`: signal yoqilgan va guruh tanlangan bo'lsa SL + kamida bitta TP majburiy; tasdiqlash oynasida guruhlar ko'rsatiladi. Simulyator order muvaffaqiyatli bo'lgach `otSigSend` har bir guruhga `api('act',{action:'newsig',args:{ws,sym,kind:'fut',lev,side,mode,tf (grafik TF),entry (limit bo'lsa),sl,tps,amount (marja)}})` — odatdagi «Yangi signal» bilan bir xil server yo'li (huquqni bot tekshiradi). Natija har guruh uchun toast. Matnlar `SGT`.

## 475. Yumshoq ochilish/yopilish
- Animatsiyalar (`tcPop`, `tcPopOut`, `tcFade`, `tcFadeOut`, `tcRise`, `tcSlide`; ease cubic-bezier(.22,1,.36,1), 120–240 ms): desk — `.mn` menyular, `#mdl` oynalar (fon + quti), `.pane.on` tab almashishi, `#side`; webapp — `#drfly` (barcha menyular: asboblar, o'ng tugma, shkala, birjalar), `#brk`/`#dsh`/`#ssm` oynalar, `#ot` order chiptasi, `#lwrp`/`#lwwl` o'ng panellar (siljib), `#lwbp`, suzuvchi `#gxbar`; tugmalar hover rangi `transition`.
- Yopish `fadeRm(el,ms)`: elementdan `id` darhol olinadi (shu zahoti qayta ochish mumkin), `.tc-out` animatsiyasidan keyin o'chiriladi — `mclose`, `mdlClose`, `flyClose`, `brkClose`, `dshClose`, `ssClose`.
- `prefers-reduced-motion` da animatsiyalar o'chadi. desk: oyna fokusni yo'qotib iframe'ga o'tsa (grafikka bosish) `.mn` menyu yopiladi.

## 476. Yanada yumshoq + shaffof (shisha) oynalar
- Animatsiyalar uzaytirildi va yumshatildi (ease cubic-bezier(.16,1,.3,1)): menyular `tcPop2` .32s (biroz blurdan ochiladi), oynalar `tcRise2` .42s, fon `tcFade2` .3s, yopilish `tcOut2`/`tcDrop2` .2–.26s (`fadeRm` kechikishlari 200–260 ms), o'ng panellar `tcSlide2` .38s, tab almashishi .32s, hover o'tishlari .25s.
- Shisha: `.mn`, `#mdl .mb`, `#drfly`, `#brk .bkx`, `#dsh .dsx`, `#ssm .ssx`, `#ot`, `#lwset .sbx` — fon rgba(22,23,20,.66) + `backdrop-filter: blur(22px) saturate(160%)`, ichki yorug' chiziq; `#lwrp` .72 + blur(18px). Oyna orqa foni rgba(0,0,0,.32) + blur(3px). Birja kartalari hover'da 2px ko'tariladi.

## 477. Indikator sozlamalari (TradingView kabi)
- `indDlg(id)` — `setOpen` asosida (`.idlg`): sarlavha `indName`, tablar Kirish (INDF dagi int/num/sel/txt/ck — qator: nom + kiritish), Uslub (har rang maydoni: ko'rinish belgisi `p.v_<k>`, rang kvadrati `input[type=color]` + hover'da palitra; qalinlik `w`, chiziq turi `lst`; rg/poc; «Chiqish qiymatlari» — `p.lbl` narx shkalasida yorliq), Ko'rinish (vaqt oraliqlari `p.vt_m/h/d/w/M`). Nomlar `ICN` (Ichimoku: Tenkan/Kijun/Kumo, MACD, Stochastic va h.k.).
- Pastda «Standart ▾» (`indDefMenu`: standartga qaytarish / standart sifatida saqlash → `tc_indlast`), Bekor, OK. Ro'yxatdagi ⚙ va o'ng paneldagi obyektlar ro'yxati shu oynani ochadi (Sessions — eski forma).
- `indApply`: `indTfOk` (joriy TF birligi `indTfU`), `indEff` (yashirilgan rang → shaffof), chiziq `lineStyle:p.lst`, `lastValueVisible:p.lbl`; kalitga TF birligi qo'shildi.

## 478. Indikatorlar oynasi (TradingView «Indicators, metrics and strategies»)
- Kompyuterda `indSet()` → `ibOpen()` (`#ibm`, shisha): qidiruv (nomi/qisqa nomi), chapda SHAXSIY — Sevimlilar (`tc_indfav`, standart: Ichimoku, RSI, MACD, Volume Delta, Sessions, SVP), Grafikda (son bilan), Shablonlar (`tplAll().inds`); ICHKI — Texnik, Hajm va order flow, Derivativ metrikalar, Sessiyalar va profillar, Avtomatik (`IBC`). To'liq nomlar `IBN`, turi (grafik ustida / alohida panel).
- Qatorni bosish — indikator qo'shiladi (oyna ochiq qoladi, qator yonib o'chadi, grafikdagilar ● bilan); ★ — sevimli. «Grafikda»: 👁 yoqish/o'chirish, ⚙ → `indDlg` (Sessions — eski `indSet0`), ✕ o'chirish. Mobil — eski forma (`indSet0`).

## 479. Ichimoku buluti (Kumo) va Chikou
- `ichSvg(P)` (drDraw SVG qatlami): Senkou A ((Tenkan+Kijun)/2) va Senkou B (sb davr o'rtasi) orasi `kj−1` sham oldinga surilgan holda bo'yaladi; A≥B — `p.up`, aks holda `p.dn` rangi, shaffoflik `p.fo` (0.22); belgilar kesishganda poligon kesishish nuqtasida bo'linadi. `p.cf=0` — bo'yamaydi (Uslub tabida «Bulut (Kumo) bo'yash»). TF ko'rinishi (`indTfOk`) hisobga olinadi.
- Chikou (Lagging span) — yangi 5-chiziq `p.lg` (#66bb6a), close `kj−1` sham orqaga. Senkou chiziqlari ham `kj−1` ga surildi (TradingView kabi). INDF ich: lg, cf, fo qo'shildi; ICN nomlari Senkou A/B.

## 480. Kompyuter ilovasi relizi — poyga xatosi tuzatildi
- 0.1.2 da Windows va Linux yig'ildi, lekin uch platforma bir vaqtda «desktop-v0.1.2» relizini yaratmoqchi bo'lib, faqat .dmg qoldi. desktop.yml: avval `release` job (`gh release create`, mavjud bo'lsa tegmaydi) → `id`; `build` jobs `needs: release` va `tauri-action` ga `releaseId` beriladi.

## 481. Kompyuter ilovasi — faqat Windows va macOS
- desktop.yml matritsasidan ubuntu va Linux kutubxonalari olib tashlandi; tauri.conf.json `bundle.targets` = nsis, dmg. `/desktop` sahifasida faqat Windows 10/11 (.exe) va macOS (universal .dmg); qurilma aniqlash mac/win.

## 482. Xavfsizlik: kompyuter ilovasiga kirishni o'g'irlash (login hijack) yopildi
- Avval `/start desk_<tok>` darhol kirishni tasdiqlardi — firibgar o'z kompyuterida havola olib, boshqaga yuborsa, o'sha odam Start bosishi bilan uning akkaunti (birjalar, savdo) 180 kunga firibgarda qolardi.
- Endi bot faqat ogohlantirish + 4 xonali kod (`desk_code(tok)` = sha256 → 4 raqam) va tugmalar yuboradi: «✅ Ha, bu men — kirish» (`dk:y:<tok>` → `db.desk_confirm`) / «❌ Men emasman» (`dk:n`); `on_desk_cb`, faqat shaxsiy chatda. Ilova (`/api/app/desk` op=start → `code`) kirish ekranida shu kodni katta ko'rsatadi — odam solishtiradi. i18n: desk.ask/yes/nobtn/no.

## 483. Barcha qurilmalardan chiqish (kompyuter ilovasi sessiyalari)
- Jadval `desk_revoke(user_id, at)`; `db.desk_revoke`, `db.desk_revokes`. `web.DESK_REV` (xotira, `webapp.desk_rev_sync` 30 s da bir bazadan yangilaydi — `_body` va `api_desk`). `desk_verify`: sessiya berilgan vaqt (exp − DESK_DAYS) ≤ bekor qilingan vaqt bo'lsa — rad (`desk_sign` exp ga +1 s, bir soniyadagi yangi sessiya bekor bo'lmasin).
- `/api/app/desk` op=revoke (har qanday kirish bilan) → hamma kompyuter sessiyalari bekor; chaqiruvchi kompyuterga yangi `sid` qaytadi (qoladi). desk.html: akkaunt menyusi va Sozlamalar → «Barcha qurilmalardan chiqish» (`deskRevoke` → tc_dsk yangilanadi, qayta yuklanadi). Bot: `/desklogout` (desk.ok xabarida eslatiladi).

## 484. O'z domen: tradecontroller.app
- Namecheap'da olingan; Railway web servisiga custom domain (ALIAS @ → exwmrape.up.railway.app, TXT `_railway-verify`), SSL — Railway (VALID). Railway CNAME tekshiruvi «REQUIRES_UPDATE» ko'rsatadi — ALIAS IP qaytargani uchun, ishlashga ta'sir qilmaydi.
- Kompyuter ilovasi 0.1.3: `tradecontroller.app/app?desk=1` ni ochadi; `on_navigation` o'z sayt sifatida `HOSTS` (yangi + eski Railway manzili) ni qabul qiladi. desktop.yml reliz matnida yangi manzil.
- `WEB_URL` (bot va web servislari) hali eski — almashtirish egasi tasdig'idan keyin; config.py standarti ham.

## 485. tradecontroller.app — tanishtiruv sayti (landing)
- `landing/index.html` (+ `hero/drawing/indicators.webp` — ilovaning haqiqiy skrinshotlari). Ranglar o'zimizniki: fon #050506, laym #c2f23a (tugmalar, aksent, porlash), matn #e8ecdf; Inter shrifti; sticky shaffof header, so'z-so'z blurdan chiquvchi sarlavha (`data-split`), scroll'da `reveal` (IntersectionObserver), to'r fon ustidagi nur, birja logolari marquee (Mini App CEX/CXL bo'lagi, `__CXL__`), porlovchi Dip Funded kartasi, aylanuvchi chegara (kompyuter ilovasi), FAQ, `prefers-reduced-motion`.
- Server: `webapp.landing_page` (bot havolasi `__TG__`, reliz fayllari `__WIN__/__MAC__/__VER__` — `_desk_release`, 5 daqiqa kesh), `/l/<nom>.webp`, `/site` (ko'rib chiqish). `web._root`: Host `tradecontroller.app`/`www` bo'lsa landing, aks holda avvalgidek `/app` — bot va eski manzil o'zgarmagan.

## 486. Landing — shisha uslub va jonli illyustratsiyalar (Dip Funded motion uslubida)
- Orqa kataklar va skrinshotlar olib tashlandi (`landing/*.webp` o'chirildi). Fon — sekin suzuvchi yumshoq nurlar (`.bg .a/.b/.c`, laym/ko'k/oq). Hamma kartalar `.glass` (shaffof gradient + `backdrop-filter: blur(22px) saturate(160%)`, ichki yorug' chiziq), `.shine` — ustidan o'tadigan yaltiroq.
- Hero: shisha «terminal» — JS bilan chiziladigan shamlar (`candles()`, ketma-ket paydo bo'ladi), Kumo, MA chizig'i, pulsli oxirgi narx, tirik narx; TP/Kirish/SL chiziqlari sudralib keladi (`tpDrag/slDrag`); suzuvchi shisha kartalar (signal, natija, Telegram alert). Statistika: 75+ asbob (o'suvchi ustunlar), 24 indikator (to'luvchi halqa), `__NEX__` birja (server CEX sonidan), 24/7 (puls) — raqamlar sanaladi.
- Imkoniyatlar kartalarida illyustratsiyalar: Telegram signal chat (xabarlar navbatma-navbat), Ichimoku grafik, birjalar devori (3 ustun yuqoriga/pastga aylanadi, rasmiy logolar), Dip Funded halqa + drawdown/limit, simulyator narx chizig'i TP/SL orasida, oylik PnL ustunlari. Order flow: Session Volume Profile (qatorlar o'sadi/nafas oladi, POC) + shamlar. Bosqichlar chizig'i chiziladi. Ko'rinmagan kartalarda animatsiya pauza.

## 487 — Landing: ilova skrinshotlari (6 ta)
- `landing/s_of|s_der|s_ich|s_mc|s_sim.webp` (2000×1125) va `s_ph.webp` (telefon, 780 kenglik) — `/l/<nom>.webp` orqali beriladi.
- Suratlar soxta (mock) bozor ma'lumotlari bilan Playwright'da olingan: order flow (Session VP, OB heatmap, sessiyalar, VD, CVD), derivativlar (OI, funding, likvidatsiyalar + watchlist), Ichimoku+MACD+RSI, multi-chart (`mcOpen`), simulyator (savdo paneli + pozitsiyalar), telefonda signal terminali.
- `#screens` bo'limi: oyna ramkasidagi galereya (6 s avtomatik almashinadi, tablar progress chizig'i bilan), suzuvchi shisha kartalar; pastida telefon maketi (status-bar + notch) va suzuvchi kartalar. Navbarda «Ekranlar».
- Suratlarni yangilash kerak bo'lsa — xuddi shu nomlar bilan webp almashtiriladi (kesh 1 kun).
- 487b: galereyaga foydalanuvchi bergan haqiqiy skrinshotlar qo'shildi — `landing/r_spx|r_btc|r_sess|r_liq.webp` (2000×1086; Volume Profile, chizmalar, sessiyalar, likvidlik). Mock `s_of/s_der` olib tashlandi; tablar: Volume Profile, Chizmalar, Sessiyalar, Likvidlik, Ichimoku, Multi-chart, Simulyator. Oyna nisbati 2000/1086.
- 487c: skrinshotlar sahifa bo'ylab 5 joyda: hero ostida katta oyna (`.hshot`, r_liq + suzuvchi kartalar), Imkoniyatlar oxirida split (`.split`, r_btc — Chizmalar), Order flow'da stack (r_sess + r_spx; eski `#ill-vp` SVG o'rniga), Kompyuter ilovasi ostida multi-chart (`.dshot`, s_mc), yakuniy CTA fonida r_spx (`.final .bgs`, mask). Umumiy `.win`/`.shot` — scrollda qiyalikdan to'g'rilanadi. Ichimoku skrinshoti (s_ich) foydalanuvchi so'rovi bilan olib tashlandi.
- 487d: landing'da urg'u spotga (foydalanuvchi: «futures materiallaridan kamroq foydalan»). Hero/signal kartalari «BTC/USDT · Spot BUY», foizlar spotga mos (+3.1 / +8.6%), likvidatsiya/funding/OI/leveraj so'zlari matnlardan olib tashlandi; telefon skrinshoti spot signal bilan qayta olindi (LIQ yo'q); futures simulyator skrinshoti (s_sim) galereyadan olib tashlandi. Yangi landing matnida futures terminlarini ishlatmaslik.
- 487e: hero grafigi — EMA va Ichimoku (kumo) olib tashlandi, o'rniga sessiyalar (`opt.sess`: Tokyo/London/New York qutilari, nomlar HTML `.sls .sl` — SVG cho'zilmasin) va o'ng chetda Volume Profile (`opt.vp`: buy/sell ulushi, POC chizig'i). Features kartasidagi `#ill-chart` (Ichimoku) o'zgarmadi.
- 487e: landing 3 tilda (uz/ru/en). Asl matn o'zbekcha HTML'da; oxirgi skriptdagi `D={ru:{uz:ru},en:{uz:en}}` lug'ati matn tugunlarini (trim qilingan asl matn bo'yicha), `alt`/`data-c` atributlarini, `[data-split]` sarlavhani (qayta bo'linadi), title va description'ni almashtiradi. Tanlov: `?lang=` > localStorage `tc_site_lang` > uz. Header'da `.lng` (UZ/RU/EN). Yangi matn qo'shilsa — lug'atga ru/en qatorini qo'shish shart (aks holda o'zbekcha qoladi). Header: ≤1540px «Yuklab olish» tugmasi, ≤1300px «Order flow»/«Qanday ishlaydi» havolalari yashiriladi; telefonda brend matni yashiriladi.
- 487f: til tanlagich — bayroqli dropdown (`.lng-b`: dumaloq bayroq + kod + ▾; `.lng-m`: O'zbekcha/Русский/English, inline SVG bayroqlar) va ☰ tugma (`.burger`, ≤1300px) → `#mnav` panel (bo'limlar + Yuklab olish + Telegram). Telefonda header: logo, til, ☰ (Telegram tugmasi menyu ichida). Header `backdrop-filter`li bo'lgani uchun ichki panellar shaffof emas, to'q fon bilan.
- 487g: hero — o'ng chetdagi umumiy Volume Profile va POC olib tashlandi (`opt.vp` chaqirilmaydi). Har bir sessiya qutisi ichida o'z hajm profili: Row Size 3000 (grafik diapazoni/3000 qadam), qutining chap chetidan, buy (yashil)/sell (qizil) — ikkita path; POC/VAH/VAL chizilmaydi.
- 487h: landing birjalar devori — Dip Funded'ning soxta uchburchak belgisi o'rniga ilovadagi haqiqiy `dfLogo` (webapp.html bilan bir xil); landing'ga `.av` uslubi qo'shildi (avval yo'q edi — logolar kichik/burchakda chiqardi).
- 487i: hero tozalandi — «Yangi signal · BTC/USDT · BUY» suzuvchi kartasi olib tashlandi, kirish yorlig'i faqat «Kirish». Shamlar pastroq (`candles(..., {top:.3})` — yuqorida 30% bo'sh joy), TP chizig'i va yorlig'i hamma shamlar/sessiyalar ustida (`.lvl.tp{top:7%}`), Kirish 58%, SL 86%.
- 487j: Imkoniyatlar kartalaridagi 2 illyustratsiya qayta yozildi. Dip Funded (`#dfx`): haqiqiy logo + «Challenge · $50 000» + «Faza 1», foyda maqsadi progress bar (yaltiroq), kunlik limit bar, equity chizig'i jonli chiziladi va maqsadga yetganda «✓ Faza 1 o'tildi» chiqadi (5.2 s sikl, rAF). Simulyator (`#smx`): virtual balans va pozitsiya PnL, narx har 130 ms yuradi, TP/Kirish/SL chiziqlari va zonalari, TP/SL ishlasa toast + balans o'zgaradi va yangi savdo ochiladi. Ikkalasi faqat ekranda ko'ringanda ishlaydi (IntersectionObserver). Toast matnlari `LT` (uz/ru/en), statik yorliqlar umumiy lug'atda.
- 487k: unumdorlik (telefon qizirdi). Fon nurlaridan `filter:blur(40px)` va `will-change` olib tashlandi; telefonda/sensorli ekranda (`max-width:900px` yoki `pointer:coarse`) fon harakatsiz, `.glass`/header/chip va boshqalarda `backdrop-filter` o'chiq (o'rniga to'q fon), `.shine` yo'q. Ko'rinmayotgan bo'lim/karta/oynalarga `.off` klassi (IntersectionObserver) — barcha CSS animatsiyalar pauza. Galereya ko'rinmasa almashmaydi; Dip Funded rAF ~30 fps; simulyator telefonda 240 ms qadam. DF progress bar klassi `.pbar` (avval `.bar` — `.win .bar` oyna nuqtalarini buzardi).
- 487l: hero ostidagi katta oynada endi multi-chart (`s_mc`, kartalar: «Bir ekranda 4 ta grafik», taymfreymlar, «indikator va chizmalar bilan»); DOGE likvidlik (`r_liq`) kompyuter ilovasi bo'limiga ko'chdi. Telefonda (≤640px) ixcham o'lchamlar: sarlavhalar, statistika kartalari, yuklab olish tugmalari, oyna sarlavhalari kichraytirildi; yuklab olish blokida uzun fayl nomi bo'linadi (`overflow-wrap:anywhere`, `min-width:0`) — avval quti ekrandan chiqib ketardi.
- 487m: SEO. `landing_page` `?lang=uz|ru|en` bo'yicha serverda `<html lang>`, title, description, og/twitter teglari, canonical (`_SEO`, `_SITE`), kesh har til uchun alohida. Head'da hreflang (uz/ru/en/x-default), `robots` meta, keywords, JSON-LD (`_seo_jsonld`: Organization + WebSite + SoftwareApplication, narx 0), `window.__SEO` (JS til almashtirganda title/description shundan). Tasdiqlash meta-teglari env orqali: `GOOGLE_SITE_VERIFICATION`, `YANDEX_VERIFICATION`, `BING_SITE_VERIFICATION`. `/robots.txt` (tradecontroller.app — `/` ochiq, `/app`,`/api/`,`/desk`,`/site`,`/g/` yopiq, Sitemap; boshqa host — `Disallow: /`), `/sitemap.xml` (3 til, hreflang). `/site` va boshqa hostlarda `X-Robots-Tag: noindex`. Ulashish rasmi `landing/og.jpg` (1200×630), `/l/{name}.{webp|jpg}`.
- 487n: 01-karta (Signal boshqaruvi) — premium Telegram kanal lentasi: kanal sarlavhasi (avatar + Telegram belgisi), «Yangi signal» kartasi (Kirish/TP/SL chiplari), TP1/TP2 xabarlari; emoji o'rniga sayt uslubidagi SVG ikonkalar (`.mi`, glow), foiz chiplari (`.pc`), ikonka «pop» animatsiyasi. `.illo.tgi` balandligi 236px.
- 487o: landing fokusi — kompyuter ilovasi (botga emas). Hero: «Bot 24/7» pill olib tashlandi; sarlavha «Kompyuteringiz uchun professional savdo terminali.», asosiy tugma «Bepul yuklab olish» (`#hdl`: OS bo'yicha Windows/macOS fayli, reliz yo'q yoki telefon — `#desktop`), ikkinchi — «Imkoniyatlarni ko'rish». Header/menyu/yakuniy blokda asosiy tugma «Yuklab olish», Telegram — ikkinchi darajali «Telegram Mini App». Imkoniyatlar: 01 «Telegram guruhlarni boshqarish», 06 «Bepul savdo kundaligi». «Qanday ishlaydi»: yuklab olish → Telegram orqali kirish → birja/guruh ulash. FAQ: nima, nima uchun yaratilgan, imkoniyatlar, pullikmi, API xavfsizligi, kirish, Windows ogohlantirishi, telefonda. Bot haqida faqat telefon bo'limi va kirish FAQ'ida. `_SEO` va og.jpg ham ilovaga yo'naltirildi.
- 487p: bot — `/sitepost` (faqat ADMIN_IDS): sayt/kompyuter ilovasi e'loni (`landing/og.jpg` + `_SITEPOST_TEXT` + tugmalar: Yuklab olish → tradecontroller.app/#desktop, Sayt, Telegram Mini App `t.me/<bot>?startapp`). `/sitepost` — namuna o'zingizga, `/sitepost go` — News Trade kanaliga (NEWS_CHANNEL_ID).
- 487q: «Charts by TradingView» yozuvi (`.lwat`) terminal va multi-chart'dan olib tashlandi (foydalanuvchi talabi — hech qayerda bo'lmasin). Lightweight Charts'da `attributionLogo:false` avvaldan. Landing skrinshotlari (s_mc, s_ph) va og.jpg qayta olindi.
- 487r: Dip Funded va Simulyator animatsiyalari silliq: egri chiziq (`sp()` — Catmull-Rom → Bezier path), DF equity — smoothstep + sinus to'lqin, easeInOutCubic, maqsad 8% dan oshmaydi, nuqta `transform` bilan; simulyator narxi — 3 sinus + bo'lakli chiziqli trend (`SG`, o'tmish o'zgarmaydi), oyna uzluksiz suriladi, TP/Kirish/SL va diapazon `lin()` bilan yumshoq ko'chadi, balans yumshoq sanaladi. ~30 fps (telefonda ~25).
- 488: o'rnatish qo'llanmasi videosi (ovozsiz, ekrandagi ko'rsatmalar, 1080p, 81 s) 3 tilda: `landing/guide_{uz,ru,en}.mp4` + muqova `guide_{lang}.jpg`; `/l/{name}.{webp|jpg|mp4}` (mp4 — `video/mp4`, Range FileResponse orqali). Landing: «Kompyuter ilovasi» yuklab olish bloki ostida `#vguide` (`<video preload=none>`), til almashganda manba/poster almashadi. Video manbasi — scratchpad'dagi `vid/guide.html` (`render(t)` + Playwright kadrlar → ffmpeg); SmartScreen/o'rnatuvchi/macOS oynalari chizilgan, sayt/kirish oynasi/bot matni haqiqiy.
- 488b: macOS uchun alohida o'rnatish videosi (80 s, 6 qadam: .dmg yuklash → Applications'ga tortish → «Not Opened» → Done → System Settings › Privacy & Security › Open Anyway (parol/Touch ID) → Telegram orqali kirish → kodni tasdiqlash) 3 tilda: `landing/guide_mac_{uz,ru,en}.mp4/.jpg`. Landing `#vgos` — «Windows / macOS» tanlovi (Mac'da macOS avtomatik), `vgSet()` til × OS bo'yicha manbani almashtiradi. Manba: scratchpad `vid/guide_mac.html`.
- 489: «Kanalga ham qo'shish» (signal nusxasi) grafiksiz chiqardi — ilova/kompyuterdan kelgan grafik bytes holida guruhga yuborilardi, `chart_file_id` esa bazada bo'sh qolardi; `signal_copy_do` faqat `chart_file_id`ni ishlatadi. Endi `post_group_signal` va shaxsiy jurnal yo'li yuborilgan xabardan rasm file_id'sini oladi (`_msg_photo_id`: oddiy `photo` yoki rich javobining `api_kwargs` ichidan eng katta o'lcham) va `db.set_chart_file` bilan saqlaydi (faqat bo'sh bo'lsa). Eski signallar (shu tuzatishdan oldingi) nusxasida grafik bo'lmaydi.
- 490: kompyuter ilovasi kirish ekrani (`deskLogin`) ikki ustunli: chapda sarlavha, aylanuvchi skrinshotlar (`/l/r_spx|r_btc|r_sess|r_liq|s_mc.webp`, 5 s), imkoniyatlar ro'yxati va «Hamkorlar» (Dip Funded, Delta Wear); o'ngda kirish kartasi. ≤980px — faqat karta. Hamkor reklamasi: `ADS` + `adCard(k,L)` + `adGo(k)` (Dip Funded — `S.df` bo'lsa o'sha havola, aks holda dipfunded.com; Delta Wear — deltawear.co; `extOpen`/`openLink` bilan tashqi brauzerda). Grafik chetida (`#lwad`, faqat `dw()`): pastki-chap burchak, Dip Funded ↔ Delta Wear har 25 s, ✕ — 24 soatga yashiriladi (`tc_adx`). `#lwfsc>div{inset:0}` qoidasi bor — `#lwad` `inset` !important bilan.
- 491: chap chizish panelidagi «O'lchovlar» bo'limiga «Drawdown (shamlar pasayishi)» asbobi (`xdd`, 2 nuqta — vaqt oralig'i): oraliqdagi shamlar bo'yicha yugurib boruvchi cho'qqi (high) chizig'i va undan har sham low'igacha bo'lgan pasayish maydoni (qizil), maksimal drawdown cho'qqisi (yashil nuqta) → tubi (qizil strelka), yorliq: «Maks. drawdown −x% (−narx)», cho'qqidan tubgacha shamlar soni va maks. run-up. Sevimlilar standartiga ham qo'shildi (`GXFD`). Yorliq grafik chegarasidan chiqmaydi.
- 491b: skrinner (`/api/app/coins`) sekin/ishlamay qolardi: CoinGecko 4 sahifa + 12 kategoriya so'rov ichida ketma-ket yuklanib, sovuq keshda ~77 s javob yo'q edi, limitda — bo'sh ro'yxat. Endi `_cg_loop` fonda (skrinner oxirgi 30 daqiqada ochilgan bo'lsa) har 4 daqiqada yangilaydi (`_cg_refresh`, 429 da 12 s kutib 1 qayta urinish; yangi ro'yxat eskisining 60% dan kam bo'lsa almashtirilmaydi), kategoriyalar narxlardan keyin alohida, javob paytida `id` bo'yicha qo'shiladi. So'rov faqat ishga tushgandan keyingi 20 s ichida kutadi; CoinGecko bo'lmasa — MEXC `ticker_full` dan zaxira ro'yxat (`fb`:1). Mijoz bo'sh javobda 15 s, zaxirada 30 s da qayta so'raydi.
- 492: Mini App — TradingView mobil uslubidagi Watchlist sahifasi (`wlPage`, `S.page.id='wl'`, yuqori paneldagi ☰ tugma `#wlBtn`). Qator: 44px logo, TIKERUSDT, «Nom / TetherUS», narx (~4 qiymatli raqam, `wpFp`), o'zgarish qiymati va % (24s % dan hisoblanadi), narx o'zgarsa yashil/qizil chaqnaydi. Ro'yxatlar grafikdagi watchlist bilan umumiy (`tc_wls`, sinxron): ▾ — ro'yxat tanlash/yangi/o'chirish, ⇅ — saralash, ✎ — tahrirlash (▴ ×), 🔍 — qidiruv (`wllist`) va «+» qo'shish; qator bosilsa `chTerm` (orqaga — Watchlist'ga). 8 s da yangilanadi. Server: `/api/app/tickers` `nm:1` bilan `n` — to'liq nomlar (`_CGM` qatorlari yoki `_CG_NAMES`; `cg_map` sozlamasida `n` kaliti, eski yozuv bir marta qayta tuziladi).
- 493: indikatorlar «Hajm va order flow» bo'limiga **Footprint** (`fp`) va **Liquidity Heatmap** (`hm`). Ikkalasi canvas'da (`ofCv` → `drDraw` ichida; heatmap `LW.hc2` mix-blend-mode:screen, footprint `LW.hc`). Footprint: `/api/app/footprint` — TF shamlari ichidagi Binance spot kichik TF shamlari (`_FP_SUB`: ≤1h→1m, 2h/4h→5m, 1D→15m, 1W→4h; 1m/2m/1M — yo'q) taker buy/sell hajmi shu sham low–high oralig'idagi narx qatorlariga teng taqsimlanadi (taxminiy, tik ma'lumot emas); qadam `_nice(median diapazon/14)`; mijoz qatorlarni ≥12px ga birlashtiradi, sham ≥26px bo'lsa «sotuv × xarid» kataklari, delta rangi, POC sariq ramka, chapda ingichka sham, ostida Δ va jami; tor bo'lsa faqat POC belgisi. Heatmap: `_hm_loop` order book'ni (`_depth_fetch`, orderflow depth yo'li) har 60 s yozadi — BTC/ETH doim, boshqalari so'ralgandan keyin 1 soat (≤8 ta, 3 soat so'ralmasa o'chiriladi), joriy narxdan ±3%, qadam `_nice(mid×0.0005)`, 24 soat xotirada (Railway qayta ishga tushsa tarix yo'qoladi). `/api/app/heatmap` TF bo'yicha o'rtacha + `live` (joriy book — oxirgi shamdan o'ngga). Rang: ko'rinadigan qismning eng kuchli `ct`% iga me'yorlangan Bookmap palitrasi (`HMR`).
- 494: **Delta Candles** (`dc`, alohida panel, «Hajm va order flow»): har bar — ochilish 0, yuqori/past — bar ichidagi maks/min yig'ilma delta, yopilish — yakuniy delta (xarid − sotuv, taker buy asosida); «Kumulyativ» (`cum`) — CVD shamlari. `/api/app/deltabars` Binance spot kichik TF (`_DB_SUB`: ≤15m→1m, 30m/1h→5m, 2h/4h→15m, 1D→1h, 1W→1D; ≤500 bar, 4000 kichik sham) — `_sub_klines` (footprint bilan umumiy). Server bermagan barlar (eski tarix, 1m) — shamning o'z `tb` ulushidan (`lwVdRow`), soyasiz. `dcNeed` 30 s da yangilaydi. Eslatma: `indCalc` dagi `INDC[t].of` bloki faqat orderflow turlari uchun — yangi tur hisobi undan OLDIN yoziladi.
- 495: **TPO (Market Profile)** (`tpo`, grafik ustida, «Hajm va order flow» va «Sessiyalar va profillar»): `/api/app/tpo` — Binance spot 30m shamlari (≤20 kun, kompyuterda 14, Mini App'da 8), `_sub_klines` orqali. Mijoz (`tpoPaint`, canvas `LW.hc3`): kun (UTC + `sh` soat siljishi) bo'yicha, har 30 daqiqa — harf (A–Z, a–z; rang har 2 soatda `TPOC`), qator qadami ekrandagi `rh` px ga mos `tpoNice`. POC (eng ko'p harf, teng bo'lsa markazga yaqin) — sariq chiziq va harflar; Value Area `va`% (POC dan kattaroq qo'shni qator bilan kengayadi) — VAH/VAL punktir, VA ichidagi harflar yorqin; Initial Balance (birinchi 1 soat) — chapda pushti chiziq; harf sig'masa (<6.5px) — rangli kataklar; `bg` — qatorlar orqasida qora fon (shamlar ustida o'qilishi uchun).
- 496: chizish asboblari «Hajm asosida» bo'limiga **Anchored volume delta** (`xvd`, 1 nuqta — AVP kabi) va **Fixed range volume delta** (`xfd`, 2 nuqta). Ular alohida tur emas: `drCDown` da `vp`/`fr` chizmasi `s0:{vt:'dd',vals:1}` uslubi bilan yaratiladi (`drAdd` `d.s0` ni `o.s` ga qo'shadi), shuning uchun AVP/FRVP ning barcha sozlamalari, surish, shablonlari ishlaydi. Yangi profil turi `vt:'dd'` («Delta ↔», AVP/FRVP sozlamalarida ham tanlanadi): `vpSvg` da har qator deltasi markaziy o'qdan — xarid ko'p o'ngga (up rangi), sotuv ko'p chapga (dn rangi), qiymat yozuvi uchida; ostida jami Δ.
- 497: indikator **Volume + Volume Delta (yon panellar)** (`sdp`, «Hajm va order flow»; bot signal grafigidagi ko'rinish): `sideSvg` (drDraw SVG) o'ng chetda ikki alohida panel — hajm profili (intensivlik bo'yicha shaffoflik, VA ichida yorqinroq, POC sariq) va delta profili (markaziy o'qdan: xarid o'ngga `up`, sotuv chapga `dn`, ostida jami Δ). `vpCalc` bilan, `rng`: ko'rinayotgan shamlar yoki yuklangan hammasi; `rs` qatorlar, `wp` kenglik %. Shamlar panel ostida qolmasligi uchun `timeScale.rightOffset` = panel kengligi / barSpacing (+2) qilinadi (`LW.sideRO`), indikator o'chsa 6 ga qaytadi.
- 498: Mini App (webapp.html) va kompyuter qobig'i (desk.html) dagi rangli emoji ikonkalar (✅ ⚠️ 💡 🔒 🔔 📎 📊 📣 📢 👥 ⏳ ⚡ 🔗 🏦 💻 🏆 ✏️ ⏸ ⏭ 📈 🥇🥈🥉 🏅 ⚔️ 🖼 🚪 🕒 🔍) → tizim uslubidagi SVG: `PI` kutubxonasi (ikkala faylda bir xil; chiziq currentColor 1.9 + yengil to'ldirish 20%, ma'no rangi: ok/urg'u #c2f23a, ogohlantirish #ffc83d, xato #ff5c5c, kanal/guruh #4da3ff), `PI.ic(nom,o'lcham,rang)`, `PI.rank(1..3)` — oltin/kumush/bronza medal. Qidiruv maydonlarida 🔍 o'rniga CSS fon ikonka (`#lwwl .wla input`, desk `.inp.sr`). desk `toast` textContent — ikonkali uchun `toastH` (faqat o'z HTML'imiz). Emoji qoldirilgan joylar (SVG ishlamaydi): Telegram'ga ulashish/nusxa matnlari, confirm matni, `<option>`, grafikdagi alert yorlig'i 🔔, `noEmoji`. ✕ ✓ ★ ↶ ↷ ⇅ kabi bir rangli belgilar o'zgarmadi.
- 498b: foydalanuvchi: «hammasi bir xil rang — oq qora». `PI` ikonkalari endi rangsiz (matn rangi, currentColor), medallar — oq / och kulrang / kulrang (raqam qora). Rang qo'shmang.
- 499: telefonda grafik tiqilib qolardi. `sideSvg` (`sdp`) tor grafikda (P.w<560) ixcham: umumiy kenglik ≤34% (88–150px, avval kamida 150px — telefonda yarmidan ko'pi), panellar orasi 3px, sarlavhasiz (tepani sevimlilar paneli yopadi), rightOffset kichikroq; jami Δ yozuvi har doim profil ostida (pastki tugma ostida qolmasin). Sevimlilar paneli (`gxBarOn`) telefonda standart o'chiq — ★ bilan yoqiladi va eslab qolinadi (`tc_dfbar`); kompyuterda avvalgidek yoqiq.
- 499b: «footprint ham heatmap ham ishlamadi» (telefon, TRB 15m). Footprint ishlagan, lekin sham <26px bo'lgani uchun faqat POC belgisi va tepada (TP yorlig'i ostida) yozuv bor edi. Endi: sham 8–26px — raqamsiz ixcham kataklar (qator ≥4px, delta rangi kuchliroq, POC ramka, ingichka sham chizilmaydi, fon .6); <8px — yozuv pastda. Heatmap: productionda so'rov kelmagan (yoqilmagan yoki ko'rinmagan) — joriy book ustuni endi oxirgi sham yonida tor (≥28px; avval o'ng chetgacha, yon panellar ostida qolardi); pastda holat yozuvi «order book HH:MM dan yozilmoqda» / «yuklanmoqda…» / «olinmadi».
- 500: (foydalanuvchi rasmi: anchor o'qidan chapda delta, o'ngda kulrang hajm, shamlarda raqamlar) 1) AVP/FRVP yangi profil turi `vt:'vdd'` «Hajm + Delta» (`vpSvg`): o'q — chizma nuqtasi (x0), o'ngga kulrang silliq to'ldirilgan hajm profili (path), chapga har qator deltasi yashil/qizil ingichka chiziq (mw×0.75), yuqori/past chegaralar grafik oxirigacha punktir. Asboblar `xvb` (anchored) / `xfb` (fixed range) — `vp`/`fr` chizmasi `VB0` uslubi bilan (rs 220, POC/VA/yorliq/box o'chiq). 2) indikator **Katta hajm belgilari** (`bigv`, SVG `bigvSvg`): ko'rinayotgan shamlardan hajmi (yoki `md:'d'` — |delta|) oldingi `len` sham o'rtachasidan `thr` (2.5) marta katta bo'lganlari — xarid ustun bo'lsa sham tepasida yashil, sotuv — ostida qizil raqam (≥10 butun, ≥1000 K/M).
- 501: Footprint indikatorlar ro'yxatidan olib tashlandi (`INDC`/`INDF`/`IBN`/`IBC` da `fp` yo'q) — endi «Grafik turi» menyusida (`CTI.fp`, `ctS().t=='fp'`, `tc_ct`): seriya oddiy shamlar kabi, ustidan `fpPaint` (`ofOn('fp')` grafik turidan o'qiydi, ranglar standart). Eski saqlangan `fp` indikatori e'tiborsiz qoladi. `ctSet` `LW.dsig` ni tozalaydi.
- 502: indikator **Bubbles** (`bub`, «Hajm va order flow»): `/api/app/bubbles` — Binance spot kichik TF (`_BB_SUB`: ≤1h→1m, 2h/4h→5m, 1D→15m, 1W→4h) shamlaridan hajmi medianadan `thr` (3) marta katta bo'lganlari [vaqt (sham o'rtasi), (h+l+2c)/4, hajm, xarid ulushi], eng kattasi ≤400; 20 s kesh. Mijoz `bubPaint` (canvas `LW.hc4`): doira radiusi eng kichik–eng katta hajm oralig'ida √ bo'yicha (`sz` maks; telefonda bs×1.6+6 bilan cheklanadi), rang — xarid ulushi (yashil/qizil), shaffoflik ustunlik kuchiga qarab, katta doirada hajm yozuvi (`vl`). MUHIM: `drX` — LightweightCharts 4.2 `logicalToCoordinate` kasr logik indeks uchun 0 qaytaradi; endi butun indekslar orasida interpolyatsiya (sham ichidagi vaqtlar uchun). `ofVis(t)` — ko'rinayotgan oraliqdan tashqaridagi vaqtlarni o'tkazib yuboradi (bubbles, footprint, heatmap).
- 503: Long/Short pozitsiya asboblari (`lp`/`sp`) oq/qora: `DRDEF` up `#e8ecdf` (TP zonasi), dn `#8b8f86` (SL zonasi); `drS` da eski standart yashil/qizil (`#c2f23a`/`#ff5c5c`) saqlangan chizmalar ham yangisiga o'tadi (foydalanuvchi o'zi boshqa rang tanlagan bo'lsa — o'zgarmaydi). Panel ikonkalari (`DRI`/`GXI` lp/sp) — rangsiz (TP qismi to'ldirilgan, SL — xira chiziq).
- 504: «yaqinlashtirganda grafik bo'shab qoladi» (telefon pinch, keyin kompyuterda ham; TRB 15m). Sinovda takrorlanmadi; ikki himoya: 1) `lwData` — shamlar vaqt bo'yicha qat'iy o'smasa yoki OHLC son bo'lmasa (tarix `termHist`/jonli birlashishda takror qolishi mumkin) — vaqt bo'yicha takrorsiz saralanadi va `g.c` ga yoziladi (LightweightCharts setData tartibsiz/takror vaqtda xato tashlab, seriya bo'sh qolardi). 2) `subscribeVisibleLogicalRangeChange` — ko'rinayotgan oraliqda birorta sham yo'q bo'lsa (from>n-1 yoki to<0) 700 ms dan keyin oxirgi shamlarga qaytadi (kattalik saqlanadi).
- 505: haqiqiy sabab (foydalanuvchi videosi, PC, QTUM 1h, footprint + yon panellar): `sideSvg` (`sdp`) har chizishda `rightOffset` = W/barSpacing qilib o'rnatardi — masshtab o'zgarganda (g'ildirak/pinch) qiymat sakrab, grafik kelajakka uchib bo'sh qolardi va miltillardi. Endi `rightOffset` faqat 700 ms jimlikdan keyin (`LW.vrT` yo'q), oxirgi sham ko'rinib turgan bo'lsa va farq ≥3 bo'lsa (≤150) qo'yiladi; tarix ko'rilayotganda tegilmaydi. Sinov: 78 ta g'ildirak qadami — bo'sh holat 0.
- 506: grafikda indikatorlar legendasi (`ilgDraw`, `#ilg` — `#lwfsc` ichida; kompyuterda SELL/BUY ostida top:72px, telefonda chap tepada): har indikator nomi (`indName`), yashirilgani xira; ustiga borganda (telefonda doim) ko'z — `on` almashadi, ⚙ — `indDlg` (Sessions — `indSet0`), ✕ — o'chirish (`ilgApply`: indLSave+indApply+lwVdRefresh+indLayout); pastda ^ — yig'ish (`tc_ilgc`, yig'ilganda «yoqilgan/jami»). `lwLeg` va `indChip` dan chaqiriladi, kalit bo'yicha keshlanadi.
- 506b: «ekran qotib qolyapti, boshqarib bo'lmayapti» — `#ilg` `#lwfsc>div{inset:0}` qoidasi tufayli butun grafikni yopib (750×751), sichqoncha/barmoq hodisalarini ushlab qolgan (tortganda grafik surilmay, matn belgilanardi). Endi `inset:auto!important` + o'lcham auto, quti `pointer-events:none`, faqat qatorlar `auto`. Sinov: elementFromPoint markazda CANVAS, tortish 160 sham suradi (oldin 0). QOIDA: `#lwfsc` ga qo'shiladigan har qanday div uchun inset:auto!important.
- 507: footprint keng ko'rinishi (sham ≥26px) ATAS uslubida — `fpWide`: qator balandligi ≥11px ga birlashtiriladi; har qatorda «sotuv; xarid» (monospace, chapdan), orqasida hajm ustuni (uzunlik ∝ qator hajmi/sham ichidagi maks, yashil `#3c9d6a` xarid + qizil `#c8505e` sotuv), POC — oq ramka; chapda ingichka sham; naked POC — POC qatori keyingi shamlar narxi tegmaguncha o'ngga havorang tasma (boshida hajmi); pastda har sham ostida ikki qator: jami hajm (havorang fon) va delta (yashil/qizil). Tor holat (8–26px) va <8px — avvalgidek (499b).
- 508: Bubbles footprint ostida qolib ketardi (canvaslar yaratilish tartibida ustma-ust turardi). `ofCv` oxirida tartib majburiy: heatmap (`hc2`) → TPO (`hc3`) → footprint (`hc`) → bubbles (`hc4`) → chizmalar SVG; tartib to'g'ri bo'lsa DOM o'zgartirilmaydi.
- 509: «delta candles ishlamadi» — server javob bergan (200); ehtimoliy sabab: pastki panellar ikki marta bosish bilan yashirilgan (`tc_ph`=1, videoda «Bottom indicators hidden» toast'i bor). `paneAuto` (indApply boshida): yoqilgan pastki-panel indikatorlari to'plamiga YANGI qo'shilsa va panellar yashirin bo'lsa — ochadi (+toast). Legendada yashirin paneldagi indikator xira va «⤓», ko'z bosilsa avval panellar ochiladi; `paneTog` legendani yangilaydi.
- 510: heatmap juda tor edi — Binance spot depth 1000 daraja (BTC kabi kichik qadamda narxga juda yaqin) va ±3%. Endi `_depth_fetch` relay'ga `period:"big"` yuboradi: `cexrelay.mkt_fetch` spot 5000 daraja + USDⓈ-M futures (fapi) 1000 daraja, bir narx/tomonda qo'shiladi (futures yo'q juftlikda — faqat spot); `_hm_snap` oralig'i ±8%, bin chegarasi 800. Order Book devorlari (`obw`, orderflow depth) — avvalgidek 1000, spot. `cexrelay.py` o'zgarishi `cex` xizmatini qayta deploy qiladi (watchPatterns).
- 511: indikator **DOM Levels (katta limit orderlar)** (`doml`, «Hajm va order flow»; ATAS «DOM Levels» kabi): heatmap yozuvidan (`hmNeed`/`LW.hmD`, alohida server so'rovi yo'q) har sham ustunida o'rtacha (nolmas) bin hajmidan `thr` (4) marta katta darajalar, eng kattasi `mxn` (6) ta; tasma balandligi max(bin px, 9–15px), har sham kengligida — ketma-ket shamlarda bir daraja = uzluksiz tasma; rang eng kattasiga nisbatan: <0.4 havorang, <0.75 yashil, ≥0.75 sariq; sham ≥26px bo'lsa ichida hajm (`un`: tanga = USD/narx yoki $). Oxirgi shamdan o'ngda — joriy book (`live`). Canvas `LW.hc5` (tartib: hc2 heatmap → hc5 → hc3 TPO → hc footprint → hc4 bubbles).
- 512: heatmap/order book juda tor (Binance 5000 daraja BTC'da ~±2%). Relay `cexrelay.depth_wide` (`mkt_fetch` kind `depthw`, period=step): Binance spot 5000 + Binance futures 1000 + OKX spot `books-full` 5000 + Coinbase `level=2` (BASE-USD, to'liq) parallel, `step` bo'yicha yig'iladi, joriy narxdan ±15%, [bin o'rtasi, base hajm, ±1]; javob bermagan manba o'tkaziladi. `_depth_fetch(sym, step)` avval `depthw`, bo'lmasa `depth` big. Heatmap ±15% (600 bin), Order Book indikatori (orderflow depth) ham keng book'dan (kesh 15 s), standart top 14. Heatmap joriy book ustuni kengroq (≥90px).
- 513: indikator **Liquidation Heatmap** (`lqm`; «Hajm va order flow» va «Derivativ metrikalar»; CoinGlass kabi, MODEL — haqiqiy likvidatsiya ma'lumoti emas). `/api/app/liqmap`: Binance futures OI tarixi (`_of_fetch('oi')`, relay, 500 nuqta; davr `_LQ_PER`: ≤15m→5m, 30m/1h→15m, 2h→30m, 4h→1h, 1D→4h, 1W→1D) + shu davr Binance spot shamlari. OI o'sgan davrda yangi pozitsiya o'sha davr shami yopilishida: long/short ulushi — taker buy ulushi, leverage `_LQ_LEV` (10x .30, 25x .25, 50x .25, 100x .20), likvidatsiya narxi long ×(1−1/lev+0.004), short ×(1+1/lev−0.004); OI kamaysa hamma darajalar mutanosib kamayadi; long daraja ≥ low yoki short daraja ≤ high bo'lsa yuviladi; ±25% va <$1 tashlanadi; qadam `_nice(narx×0.001)`; har grafik TF shami oxiridagi holat — ustun (≤300), kesh 90 s. Mijoz: `hmPaint` umumiy (D, rang funksiyasi, holat yozuvlari parametr), Viridis (`virCol`), chiziqli shkala (`lin`), kontrast standart 1%, binafsha fon (`bg`, `bga` .45); canvas `LW.hc6` eng pastda.
- 514: Liquidation Heatmap sozlamalari — palitra (Viridis/Inferno/Heat: `pal`, `INF`, `palCol`), tomon (`sd`: hammasi/long/short, `lqSide`), leverage 10/25/50/100x tanlovi (`l10`..`l100` → server `levs`, og'irliklar qayta normallanadi, kesh kalitida; ustun [t,b0,jami,long]), zaif darajalarni yashirish `mn` (%), shaffoflik `op`, kontrast `ct`. Binafsha fon olib tashlandi — indikator grafik fon rangiga ta'sir qilmaydi.
- 515: DOM Levels va Order Book Heatmap (`obw`) qayta ishlandi. DOM Levels: `pick` faqat mahalliy cho'qqilarni oladi (±2 bin, qo'shni binlar takrorlanmaydi); tarix ATAS kabi — har sham hujayrasi, ketma-ket shamlarda uzluksiz tasma, hajm yozuvi tor shamlarda ham joy yetganda takrorlanadi (yozuvlar ikkinchi o'tishda, `TX`); `D.since` da shtrixli chiziq «DOM yozuvi shu yerdan»; joriy book — oxirgi shamdan o'ng chetgacha tasma + o'ng chetda uzunligi ∝ √hajm DOM ustuni, 11px yozuv, yozuvlar 12px dan yaqin bo'lsa tashlanadi. Server: alt juftliklar oxirgi so'rovdan 24 soat yoziladi (avval 1 soat), ≤12 ta, 26 soatdan keyin o'chiriladi. obw: tasma qalinroq (≥4px), shaffoflik hajmga qarab, kattadan kichikka saralanib yozuvlar ustma-ust tushmaydi.
- 516: DOM Levels «Heatmap» ko'rinishi (standart, `vs:'hm'`; eski bloklar — `vs:'box'` «Bloklar (ATAS)»): tarixda o'rtachadan max(1.2, thr/2) marta katta barcha binlar (`pickA`, ≤mxn×12; mahalliy cho'qqi filtrisiz — qo'shni binlar qalin zona), har bin aniq narx balandligida, sham kengligida tirqishsiz, rang palitradan (`pal`: Heat/Bookmap standart, Viridis, Inferno) — normallash 95-persentil bo'yicha (bitta ulkan devor qolganlarini xiralashtirmaydi), shaffoflik `op`; tarixda yozuv yo'q, o'ng chetdagi joriy DOM ustuni va yozuvlari saqlanadi.
- 517: Liquidity Heatmap (Bookmap, `hm`) foydalanuvchi so'rovi bilan olib tashlandi — DOM Levels heatmap ko'rinishi uning o'rnini bosadi. `INDC.hm` eski ulashilgan tahlillar buzilmasligi uchun qoldirilgan, lekin ro'yxat/qidiruv/«Indikatorlar» yorlig'ida yo'q, `indList` saqlangan `hm` yozuvlarini tashlab yuboradi, `ofCv` uni chizmaydi (`hm=null`). Server `/api/app/heatmap` va yozuvchi DOM Levels uchun qoladi.
- 518: DOM Levels standart ko'rinishi yana «Bloklar (ATAS)» (foydalanuvchi ATAS skrinshoti bo'yicha): `vs` qiymatlari `box` (standart) / `heat` (516 dagi `hm` endi box bo'lib ochiladi); standart `thr` 3, `mxn` 8; rang ATAS kabi to'q havorang → yashil → zaytun → sariq (nisbiy hajm); har hujayrada hajm yozuvi (joy yetsa har shamda, tor bo'lsa oraliq bilan), format 829 / 1.1k (`aK`), oq matn; joriy book oxirgi sham ustuniga hujayra bo'lib yoziladi, o'ng chetdagi DOM ustuni faqat heat rejimida.
- 519: DOM Levels tarixi bazada (ClusterBTC kabi kunlab): jadval `dom_hist(sym, ts, st, d)` — `_hm_loop` har 15 daqiqada (`_dh_save`, deploydan keyingi birinchi to'liq bo'lmagan oraliq yozilmaydi) xotiradagi oxirgi 15 daqiqa o'rtachasidan o'rtachadan 1.2× katta binlarni (≤400) zlib JSON `{m, b:[[bin, usd]]}` qilib yozadi, 30 kundan eskisi 6 soatda bir o'chiriladi. `/api/app/heatmap` `sp:1` — siyrak javob `cols:[[t, o'rtacha, [[bin, usd]...]]]` (≤150), `live` ham shunday; TF ≥15m bo'lsa xotiradan oldingi davr bazadan (`_dh_load`, bin joriy qadamga qayta hisoblanadi, bitta yozuv = 15 snapshot vazni; yig'ilgan qism `_DH_C` da 5 daqiqa kesh). Mijoz `domPaint`: masshtabga qarab guruhlash `k` (`NK` qatori; bir qator ≈11–16px, heat — 4px) — ClusterBTC «narx qadami» kabi; chegara ustun o'rtachasi × k × thr/2 (heat: ×0.6), eng kattasi mxn ta. Eski zich javob (`sp` siz) saqlangan.
- 520: DOM Levels «Bloklar» rejimida daraja faqat «devor» bo'lsa: guruh qiymati atrofidagi ±6 qator medianasidan max(1.3, thr×0.6) marta katta bo'lishi kerak (yo'q qatorlar = o'rtacha×k×0.6) — narx yonidagi zich book oxirgi shamda ustun bo'lib to'planib qolmaydi (foydalanuvchi skrinshoti: 5 ta $16–57M blok ketma-ket), uzoqdagi devorlar ham chiqadi.
- 520b: asl sabab serverda edi — `sp()` va `_dh_save` binlarni global o'rtachadan 1.2× bilan kesardi; narx yonidagi zich book o'rtachani ko'tarib, uzoqdagi devorlar brauzerga ham, bazaga ham yetmasdi (prod javobi BTC uchun ~1KB). Endi `_dom_pick`: atrofidagi ±8 bin o'rtachasidan 1.6× katta (prefiks yig'indi, O(n)) yoki eng katta 40 ta, ≤200/400. Mijozda: mutlaq chegara o'rtacha×k×0.1 (heat 0.3), yo'q qo'shni = o'rtacha×k×0.15, ustundagi eng kattasining 8% (heat 3%) dan kichiklari tashlanadi.
- 521: DOM Levels'ga qo'lda «Narx qadami ($, 0 = avto)» (`ps`; ClusterBTC «Шаг цены»): `gs` = ps yoki avto k×st, guruh `floor((bin+.5)×st/gs)`. `dom_hist` 1 yil saqlanadi (`_dh_compact`, 6 soatda bir): 365 kundan eskisi o'chiriladi, 7 kundan eski 15 daqiqalik yozuvlar 4 soat chegarasigacha (bo'lak bo'linmasin) 4 soatlik bitta yozuvga birlashtiriladi (o'rtacha, ≤300 bin, ustun `w` — birlashgan yozuvlar soni; MIGRATE `ALTER ... ADD COLUMN w`); bir aylanishda ≤20000 qator, chegaradagi oxirgi guruh keyingi safarga qoldiriladi. `_dh_load` `w` qaytaradi, vazn 15×w; 4h dan kichik TF siqilgan yozuvlarni olmaydi. Yuklash oynasi min(365 kun, 400 sham).
- 522: Order Book (`obw`) ClusterBTC DOM ustuni kabi qayta yozildi: o'ng chetda har narx qatorida hajm (tanga, 829 / 1.1k), chiziq o'ng chetdan chapga uzunligi ∝ hajm (eng kattasiga nisbatan, kenglik `wp` 16%); ask (narxdan yuqori) qizil, bid yashil; ≥35% — to'q rang + oq raqam, qolgani och fon + rangli raqam. Qadam: `ps` ($) yoki avto ≈ narx×0.05% (`tpoNice`), qator <2px bo'lsa yiriklashadi; qator <10px bo'lsa (uzoqlashganda) raqamlar yashiriladi. Eski `bin`/`top` parametrlari olib tashlandi; standart ranglar #5fae6e / #e2626b; nom «Order Book (DOM ustuni)».
- 522b: Order Book chiziqlari ingichka — balandligi ≤7px, qator o'rtasida; raqam shrifti ≤9.5px.
- 523: top-100 coin order book tarixi fonda: `dom_bg_loop` (web.py on_startup) har 5 daqiqada CoinGecko reytingidagi birinchi 100 ta coinni (`_bg_syms`, stablecoin/wrapped `_BG_STABLE` siz, ro'yxat 6 soatda, CoinGecko 24 soatdan eski bo'lsa `_cg_refresh`) relay `depthw` **lite** rejimida oladi (`period='<st>|lite'`: Binance spot 1000 + futures 1000, OKX `books` 400, Coinbase; Binance og'irligi ~1400/daq) — 4 parallel; xotirada deque yo'q, 15 daqiqalik yig'indi (`_BG.acc`) to'g'ridan-to'g'ri `dom_hist` ga (`_bg_flush`, `_dom_pick`). Daqiqalik yozilayotgan (ochilgan, BTC/ETH) coinlar o'tkaziladi; book bo'sh qaytgan coin 24 soat o'tkaziladi. Qadam coin bo'yicha birinchi snapshotdan `_nice(mid×0.0005)`.
- 524: Footprint (keng, ATAS uslubi `fpWide`) — diagonal imbalans: xarid[k] ≥ 3×sotuv[k−1] (xarid), sotuv[k] ≥ 3×xarid[k+1] (sotuv), kamida sham eng katta darajasining 4% i; raqam qalin och rangda + katak chetida belgi (sotuv — chapda qizil, xarid — o'ngda yashil). Ketma-ket ≥3 daraja — stacked imbalance: sham o'ng chetida qalin chiziq va narx qaytib tegmaguncha o'ngga uzayadigan och yashil/qizil zona. POC (oq ramka) va naked POC avvaldan bor.
- 525: kursor ostidagi daraja oynasi `ofTip` (`subscribeCrosshairMove`, `#oftip` — `#lwfsc` ichida, left/top `setProperty(...,'important')` chunki `inset:auto!important`): Order Book (`LW.obH`: tomon, narx oralig'i, tanga · $), DOM Levels (`LW.domH`: narx, hajm, «Turgan» — ketma-ket shamlar soni × TF, spoof belgisi), Liquidation Heatmap (`LW.lqD` ustuni: Long $ / Short $). Spoof (DOM Levels «Bloklar»): ≤2 sham turgan, oxirgi 2 ustunda emas, o'sha shamlar narxi tegmagan va nisbiy kattaligi ≥0.3 — och fon + shtrixli ramka, oynada «Ehtimoliy spoof».
- 526: indikator **Time & Sales** (`tns`, «Hajm va order flow»): brauzer to'g'ridan-to'g'ri Binance aggTrade WebSocket'ga ulanadi (`src`: fut — fstream, spot — stream:9443), server ishtirok etmaydi; uzilsa 3 s da qayta ulanadi; `mnu` ($20k) dan kichik savdolar tashlanadi, bir xil narx/tomon/300 ms ichidagilar qo'shiladi; `#tns` panel (`#lwfsc` ichida, o'ngda, Order Book ustunidan chapda, 186/150px), vaqt · narx · hajm, xarid yashil / sotuv qizil, ≥5×mnu to'q fon; `tnsSync` `ofCv` dan chaqiriladi, ko'rsatish 200 ms da bir (`tnsRender`).
- 527: devor xabarlari (bot): jadval `wall_alerts(user_id, sym, min_usd)` (har foydalanuvchiga ≤5 coin, eng eskisi o'chadi; `db.wall_alert_*`), API `/api/app/wallalert` {op: list|set|del, sym, min}. Mijoz: DOM Levels sozlamasi «Bot xabarlari» (`ntf`) + «Devor chegarasi ($, 0 = avto)» (`ntfu`) — `wallSync` (domPaint ichida) holat o'zgarsa set/del. Server `wall_loop` (web.py on_startup, 30 s): obunadagi coinlar `_HM` da daqiqalik yoziladi (`at` yangilanadi), `_wall_scan` har yangi snapshotda ±3% oraliqda narx×0.1% qadamli guruhlar, chegara min_usd yoki avto 8×o'rtacha; voqealar: devor (≥3 snapshot turgan) <35% ga tushsa — narx oralig'i tegmagan bo'lsa «olib tashlandi (ehtimoliy spoof)», tegsa «yeyildi»; narx ≤0.3% yaqinlashsa (0.6% dan uzoqlashganda qayta qurollanadi); yangi devor ≥2× chegara. Xabar `notify.send` (uz/ru/en `_WT`), foydalanuvchi+coin bo'yicha 3 daqiqada ≤1, tugma `/app?sym=`.
- 528: Bubbles — raqamlar sozlamasi (`vl`) aniqroq nom bilan («Raqamlarni ko'rsatish» / «Показывать числа» / «Show numbers», avval «Qiymat yozuvi») va «Kirish» yorlig'ida birinchi qatorga ko'chirildi; o'chirilsa pufakchalar raqamsiz chiziladi.
- 529: **Pro tarif** (foydalanuvchi modeli): bepulda hammasi, lekin cheklovli — grafikka ≤5 indikator (`FREE_IND_MAX`; `proIndOk` — indikator oynasi, qidiruv, Compare qo'shishda), DOM Levels tarixi 5 kun (`FREE_DOM_DAYS`; `api_heatmap` bazadan 5 kundan eski ustunlarni bermaydi, javobda `lim`; grafikda o'sha qism xira + «DOM tarixi 5 kundan eski — Pro»); chizish asboblari cheksiz; avto aysberg va avto tahlil — Pro. Pro = `user_pro.until` > hozir (to'langan; `db.pro_extend`) YOKI Dip Funded'da faol hisob (`dfapp.DF_LIVE`, turnir hisobi hisobga olinmaydi) — hisob yakunlanguncha. `pro_status` 10 daqiqa kesh, DF javob bermasa oldingi holat. `/api/app/me` va `/api/app/pro` ({fresh}) `pro`, `ind_max`, `dom_days` qaytaradi. Mijoz: `isPro()`, `proWall(why)` oynasi (#prow: imkoniyatlar ro'yxati, «Dip Funded hisob olish», «Pro olish» — to'lov hali yo'q, «Holatni yangilash»).
- 530: **real vaqt order flow dvigateli** (relay `cexrelay.py`, `_of_run`): Binance USDⓈ-M futures bitta WebSocket (`<sym>@aggTrade` + `<sym>@depth20@100ms`), juftliklar — 24h hajm bo'yicha top 12 (soatda yangilanadi) + so'ralganlar (2 soat, ≤10); ro'yxat o'zgarsa qayta ulanadi. Har juftlik (`_OS`): haqiqiy daqiqalik footprint (qadam `_of_nice(narx×0.0001)`, [t, b0, sotuv[], xarid[], o, h, l, c], 24 soat); **aysberg** — har tomonda faqat joriy urilayotgan daraja (boshqa narx yoki 20 s tanaffus — qaytadan): bajarilgan ≥4× ko'rinib turgan max (depth20) va ≥max($30k, daqiqalik median hajm×25%) va daraja hali bor → voqea, keyingi har 2× da yangilanadi; **absorbsiya** — daqiqa |delta| ≥3× oxirgi 2 soat medianasi, hajm ≥ median, delta<0 lekin yopilish ≥ ochilish (yoki diapazonning yuqori 40%) → bid absorbsiyasi (eng ko'p sotilgan narxda), teskarisi ask. `/mkt` kind `of` (period = since ms) → {on, st, m, ev}. Web: `of_live(sym)` (15 s kesh, faqat yangi daqiqalar), `/api/app/oflive` (Pro; aks holda {pro:false}). Indikator **Auto Icebergs** (`ice`, canvas `hc7` eng ustda): ◆ aysberg + qisqa chiziq «ICE ×N $usd», ▲/▼ absorbsiya «ABS», sozlamalar mnu/abs/vl/ranglar; Pro bo'lmasa bir marta `proWall('ice')`.
- 531: **Auto Analysis** (Pro) — `oflowai.py` (sof funksiyalar, sinov oson): `zones` — kompozit hajm profili (kichik TF shamlari diapazoniga teng taqsimlangan, TAXMINIY) → POC/VAH/VAL, LVN «ochiq joylar» (silliqlangan profil < median×0.35, 2–10 qator, eng yaqin 3 ta), HVN (≤4), naked POC (sham POC'i, keyin tegilmagan, eng yaqin 4 ta), devorlar (`_oai_walls`: joriy `_HM` snapshot, narx×0.1% guruh, ±5%, ≥5×o'rtacha, ≤5), real aysberglar (≤4); `signals` — oxirgi `SIG_N`=24 shamda (zonalar shu oynadan OLDINGI ma'lumotdan — kelajakka qaralmaydi): sham zonaga tegsa + tasdiq (sham absorbsiyasi: |delta| ≥2.5× median va teskari yopilish/pilik; delta burilishi; CVD divergensiya; o'sha sham vaqtidagi real aysberg/absorbsiya) → ball (ZW og'irliklari + tasdiqlar) ≥3; SL zona chetidan 0.25·ATR, TP — keyingi qarama-qarshi zonalar yoki 2R/3R; `bias` — 20 shamlik VWAP + CVD. Delta haqiqiy (Binance taker buy). Web: `oai_run(sym, tf)` (TF → `_oai_tf`, kichik TF `_OAI_SUB`, 200 sham, 60 s kesh), `/api/app/oai` (Pro) — grafik TF + `mtf` 15m/1h/4h (yo'nalish, oxirgi signal). Indikator `oai` (canvas `hc8`): zonalar (qo'llab-quvvatlash yashil, qarshilik qizil, POC sariq, LVN shtrixli), ▲LONG/▼SHORT + ball, oxirgi signal uchun Kirish/SL/TP chiziqlari, chap pastda taymfreymlar paneli; hover — signal sabablari, zona chegaralari; sozlamalar sg/zn/mt/ms (eng kichik ball).
- 532: **Tariflar va to'lov** (foydalanuvchi narxlari): `config.PRO_PLANS` — Standart 7 kun $4.99, Pro 30 kun $14.99, Trader 90 kun $34.99, Expert 180 kun $64.99, Professional 365 kun $114.99, Full time (umrbod, 36500 kun) $449. To'lov — Telegram Stars: yulduz = ceil(narx / `STAR_USD`) (env, standart 0.013 — dasturchiga tushadigan taxminiy qiymat). `/api/app/pro` {op:'buy', plan} → Bot API `createInvoiceLink` (XTR, payload `pro:<tarif>:<uid>`); mijoz `proBuy`: `Telegram.WebApp.openInvoice` (paid → 2.5 s dan keyin `pro` fresh), Telegram'dan tashqarida havola ochiladi. Bot: `on_pro_precheckout` (group −3, gate'dan oldin; payload/valyuta/summa tekshiriladi) va `on_pro_paid` (`filters.SUCCESSFUL_PAYMENT`) → `db.pro_pay` (jadval `pro_payments`, `charge_id` PK — bir marta; `user_pro` uzaytiriladi, src 'stars') + tasdiq xabari. Alertlar: bepulda `FREE_ALERT_MAX`=10, Pro'da `db.ALERT_MAX`=50 (`alert_add(..., limit)`); limitda `proWall('alert')`. Pro oynasida tariflar ro'yxati (Professional ajratilgan, ★ — monoxrom).
- 533: avto tahlil signallari botga (Pro): Auto Analysis sozlamasi «Bot signallari (15m / 1h / 4h)» (`osg`; `oaiSync` holat o'zgarsa) → `/api/app/oaisub` {op: set|del, sym} (Pro bo'lmasa `proWall('ai')`), jadval `oai_subs(user_id, sym, last JSON)`, ≤10 coin. `oai_loop` (web.py on_startup, 5 daqiqa): faqat Pro foydalanuvchilar, har obuna uchun 15m/1h/4h `oai_run`; oxirgi 3 sham ichidagi va `last[tf]` dan yangi signal — `notify.send` (yo'nalish, ball, kirish, SL, TP, R:R, zonalar, tasdiqlar, «moliyaviy maslahat emas»; uz/ru/en `_OAIT`); obunadan keyingi birinchi aylanish (`_init`) eski signalni yubormaydi.
- 534: Mini App (iPhone/Telegram) indikatorlar oynasi bo'sh ochilardi — `#lwset .sbx` ustunli flex, faqat `max-height:82vh` (balandlik noma'lum), `.sbd{flex:1}` (asos 0%) iOS Safari'da 0 balandlik olardi (Chromium'da ko'rinmaydi). Endi `.sbd{flex:1 1 auto;min-height:0;overflow-y:auto}`. Qoida: noma'lum balandlikdagi ustunda aylantiriladigan qism uchun `flex:1` emas, `flex:1 1 auto;min-height:0`.
- 535: mobilda ham kompyuterdagi indikatorlar oynasi (`indSet()` → har doim `ibOpen`; eski chiplar oynasi `indSet0` faqat Sessions sozlamasi uchun qoldi). `@media (max-width:640px)`: pastdan chiqadigan oyna (100vw × 88vh, `--bot` xavfsiz zona), toifalar tepada gorizontal aylanadigan chiplar (guruh sarlavhalari yashirin), ro'yxat `flex:1 1 auto;min-height:0` bilan ichida aylanadi, «Turi» ustuni 86px; qidiruv maydoniga avtomatik fokus faqat kompyuterda (telefonda klaviatura o'zi ochilmasin); orqa fonga bosish yopadi.
- 536: footprint raqamlari kichikroq (keng ko'rinish: kompyuter 9.5px / telefon 8.5px, tor: 10/9px, naked POC yozuvi ham) va ikkala tomoni 0 bo'lgan qatorlarda (`0; 0`) raqam yozilmaydi; `fpV` |v|<0.0005 ni «0» qaytaradi (avval «0.000»).
- 537: hajmlar USD da va qisqa (`usdK`: 850 · 1.5k · 500k · 1.2m · 1b, $ belgisisiz — zich kataklar uchun; oynalarda $ bilan qoladi). Footprint ma'lumoti grafikda USD ga o'tkaziladi (har narx qatori: hajm × qator narxi — `fpWide` va tor ko'rinish; jami/delta/naked POC ham USD), `fpV` = `usdK` (eski tanga formatlovchi `fpV0`). DOM Levels standart `un:'usd'` (tanlov tartibi USD, Tanga), saqlangan eski «tanga» bir marta USD ga o'tkaziladi (`tc_mig537`). Order Book ustuni, Bubbles, Time & Sales (hajm ustuni), Big Volume yozuvlari ham USD.
- 538: **USDT to'lovi** (Stars bilan birga): qabul manzillari env `USDT_TRC20_ADDR` / `USDT_BEP20_ADDR` (bo'sh bo'lsa tarmoq ko'rinmaydi; `/api/app/pro` javobida `usdt` — mavjud tarmoqlar). Oqim: tarif → usul (`proPick`: Stars / USDT·TRC20 / USDT·BEP20) → `op:'usdt_new'` jadval `usdt_invoices` (noyob summa = narx + 0.0001..0.0999, ochiq hisoblar bilan to'qnashmaydi) → foydalanuvchi TxID kiritadi → `op:'usdt_check'` → `usdtpay.verify`: BEP20 — BSC ochiq RPC (`BSC_RPC`), receipt status 1, USDT kontrakti Transfer logi bizning manzilga, ≥3 tasdiq, blok vaqti; TRC20 — TronGrid `walletsolidity/gettransactioninfobyid` (faqat tasdiqlangan), USDT TRC20 log, manzil base58→hex (`tron_hex`, checksum tekshiriladi), 6 xona. Shartlar: summa ≥ hisob summasi − 0.0001, vaqt ≥ hisob yaratilishi − 10 daqiqa, `pro_pay` charge_id `usdt:<tarmoq>:<tx>` — bir marta. Holatlar: ok/pending/fail/addr/amount/old/used/badtx/error — uz/ru/en matnlar. `pro_pay` `src` (stars/usdt).
- 539: USDT TxID'ni keyinroq ham kiritish: `/api/app/pro` `op:'usdt_open'` — oxirgi to'lanmagan (24 soat) hisob (`db.usdt_invoice_open`); Pro oynasi tariflar tepasida «Kutilayotgan to'lov · summa · tarmoq — TxID kiritish» (`data-pw=uopen` → `proUsdtDraw`); TxID maydoni sarlavhali va kattaroq; `usdtpay.tx_ok` explorer havolasidan (bscscan/tronscan) hashni ajratib oladi. Pro oynasini istalgan payt ochish: grafik panelida «PRO» tugmasi (kompyuter `drActR`, keng `drAct`; Pro faol bo'lsa `on`) va telefonda ⋯ menyusida «Pro»; `proWall('pro')` — Pro faol bo'lsa muddati/manbasi. Railway web: `USDT_BEP20_ADDR` o'rnatildi (foydalanuvchi manzili).
- 540: **USDT to'lovi Dip Funded (`delta-prop/chainpay.py`, faqat o'qildi) kabi**: BEP20 hisobi AYNAN narx (sentsiz), 60 daqiqa taymer (`usdt_invoices`: status pending/paid/review/cancelled, claim_tx, expires). **Skaner** `usdtpay.scan_once` (web `usdt_scan_loop`, har 15 s, faqat `USDT_BEP20_ADDR` bo'lsa): `eth_getLogs` USDT Transfer → bizning manzil, 3 blok tasdiq, holat `bot_settings.bsc_last_block` (birinchi marta 2000 blok orqaga), RPC zaxiralari (`BSC_RPC` + publicnode/1rpc/drpc/blastapi/meowrpc), oraliq xatosida bo'lak kichrayadi. Har o'tkazma bir marta (`chain_payments.ref` = tx:logIndex): AML — Chainalysis sanksiya oracle (BSC `eth_call`, kalitsiz; flagged/error → 'review' + admin); bog'lash — mijoz TxID'si (`claim_tx`), aks holda summaga mos YAGONA hisob (narx ≤ summa < narx+1, avval muddati o'tmaganlar, keyin 48 soat ichidagilar, bir mijozning takroriylari — eng yangisi); topilmasa 'unmatched' + admin (`config.ADMIN_IDS`). `complete` → `pro_pay` (charge `usdt:BEP20:<ref>`, src usdt) + mijozga bot xabari. TxID (`claim`): skanerdagi bog'lanmagan o'tkazmaga darhol, yo'q bo'lsa receipt (`verify`) bo'yicha (ref `<tx>:claim`), skaner keyin ko'rsa 'dup' (ikkinchi marta hisoblanmaydi); pending bo'lsa saqlanadi ('saved'). API: `usdt_status` (5 s so'rov; paid/review/expired), `usdt_cancel`; `_usdt_inv_json` — QR (qrcode SVG), qolgan soniya. Sahifa (`proUsdtDraw`): soat-taymer, tarmoq ogohlantirishi, summa/manzil + Nusxa, QR, 3 qoida (birja fee, bitta o'tkazma, AML), ixtiyoriy TxID, «avtomatik aniqlanadi», Bekor qilish; to'lov bosqichida imkoniyatlar ro'yxati yashiriladi (`.pwb.pay`). TRC20 — avvalgidek noyob summa + TxID (manzil sozlanmagan).
- 541: **Admin doim Pro, Pro indikatorlarga aniq paywall**: `pro_status` — `config.ADMIN_IDS` dagilar keshsiz `{on:true, src:'admin'}` (loyiha egasi Avto tahlil / Avto aysberglarni ko'ra olishi uchun; avval admin Pro emasdi va endpointlar `{pro:false}` qaytarardi). `proIndOk(L,t)` — Pro bo'lmagan foydalanuvchi `oai`/`ice` qo'shmoqchi bo'lsa indikator umuman qo'shilmaydi va darhol mos sabab bilan paywall (`ai`/`ice`) chiqadi (avval indikator qo'shilib, so'ng bo'sh/«Pro» yozuvi ko'rinardi).
- 542: **Tariflar sahifasi yangi ko'rinishda** (`proWall`/`proPlans`, foydalanuvchi namunasi bo'yicha, o'z ranglarimiz — yashil `#c2f23a` → feruza `#2ed3b7` gradient): hero (TRADE CONTROLLER, «Order flow» gradient matn, katta «Pro», oq chip «37% gacha tejash» + holat chipi, paywall sababi), tarif tablari (`PRO_SEL`, standart `y1`, tanlangani markazga suriladi), «Imkoniyatlar | Bepul | Pro» jadvali (`PROX.*.ft`), tanlangan tarif: kun, oyiga narx, oylik tarifga nisbatan chizilgan narx (`proCalc`), to'lov usuli kartalari (`PRO_M`: stars / usdt:<tarmoq>, tanlangani gradient ramka, «Tejash $X» belgisi), pastga yopishgan gradient «Pro olish» tugmasi (`data-pw=go` → `proBuy` yoki `proUsdt`). Mobilda (≤640px) to'liq ekran. To'lov bosqichida hero kichrayadi (`.pwb.pay`). Matnlar `PROX` (uz/ru/en), `PROT` bilan birlashtiriladi.
- 543: **Relay Binance REST himoyasi + aysberg holati**: relay IP'si Binance'dan ban olayotgan edi (`-1003 Way too many requests`, 418/429 e'tiborsiz qolib, ban uzaygan — foydalanuvchi balanslari ham o'qilmagan). `cexrelay.bn_get` — barcha bozor Binance so'rovlari (depth_wide, depth, oi/ls/fund, ticker) shu orqali: 429/418 → Retry-After tugaguncha shu tur (spot/fut) so'rovi yuborilmaydi (`BnBusy`), `x-mbx-used-weight-1m` limitning 60% idan oshsa — keyingi daqiqagacha. `depth_wide` rejimlari: lite (spot 500 + fut 500), mid (spot 1000 + fut 1000), to'liq (spot 5000) — to'liq faqat BTC/ETH (`_HM_ALWAYS`), qolgan heatmap va Order Book — mid (`_depth_fetch(mid=...)`, zaxira «depth big» faqat to'liqda); xom kitoblar 10 s keshlanadi (`_DW_C`). Fon top-100 yozuvi: parallel 4 → 2 + 0.6 s pauza. Aysberg chegarasi: median daqiqa hajmining 25% → 10%. Klient `icePaint`: o'ng yuqorida holat qatori («Aysberglar · 24 soat: N · absorbsiya: M — kuzatilmoqda…»), voqea bo'lmasa ham ishlayotgani ko'rinadi.
- 544: **Avto tahlil va aysberglar — oldinga qaraydigan (hozir/kelajak)**: foydalanuvchi talabi — o'tib ketgan narxdagi signal emas. `oflowai.clusters` — relay'ning real daqiqalik footprint'idan (`of_live` m, st) klaster darajalari: `cpoc` (real savdo hajmi tugunlari ≥2.5× mediana), `dlt` (daraja deltasi ekstremumlari ≥4×), `stk` (stacked imbalans: ≥3 ketma-ket diagonal ≥3×, narx keyin qaytmagan); footprint bo'lmasa — kichik shamlardan taxminiy delta. `oflowai.setups` — narxdan ≤3 ATR zonalar tomon bo'yicha guruhlanadi (bid aysberg/devor/stk — LONG, ask — SHORT, tomonsizlar joylashuvi bo'yicha), konfluensiya balli ≥2: kirish (zona cheti / joriy narx), SL (0.3 ATR tashqari), TP1/TP2 (qarama-qarshi guruhlar ≥1R, yo'q bo'lsa 2R/3R, R:R<0.8 tashlanadi), holat `wait` / `zone` / `go` (narx zonadan ≤0.5 ATR + oxirgi 2 shamda tegish + tasdiq: absorbsiya, delta burilishi, joriy delta `dnow`, real absorbsiya/aysberg); har tomonga ≤2. `oflowai.live` — joriy/oxirgi sham deltasi, 10 sham CVD, soatlik abs/ice soni. `ice_active` — faqat ushlab turgan aysberglar zonaga kiradi. `oai_run` → `setups`, `live`; `mtf[tf].go`. Bot (`oai_loop`) — faqat `go` setup (zona+tomon bir marta, `last.sent`). Klient: setup'lar oxirgi shamdan o'ngda (kelajak) quti + holat yozuvi (fonli) + SL/TP chiziqlari (wait'da yo'q), hover tooltip; o'tgan signallar faqat «O'tgan signallar» (`hs`) yoqilsa; panel: TF bo'yicha «KIRISH/zonada narx» + «Hozir Δ · CVD · ABS». Aysberg: ushlab turganlari (keyin narx 0.08% dan ortiq yormagan) o'ngga cho'ziladi «ushlab turibdi», bir narxdagilar birlashtiriladi; yorilganlari faqat `ob` («Buzilgan aysberglarni ko'rsatish»).
- 545: Avto tahlil setup yozuvlari (▲ LONG · kutish + zona/SL/TP qatori) standart YASHIRIN — sozlama «Setup yozuvlari» (`lb`, standart 0); quti va SL/TP chiziqlari qoladi, tafsilot hover tooltip'da.
- 546: **Turnir vaqtincha yopiq** (`TOUR_OFF=true` — webapp.html va desk.html; yangi turnirda `false` qiling): Mini App — pastki menyudagi «Turnir» va barcha `go('tour')` kartalari xira, bosilmaydi (`html.touroff` CSS), `go('tour')` → «Turnir yakunlandi» toast, `tourView` (havola orqali kirilsa) — «Turnir yakunlandi · yangi turnir shu yerda ochiladi» kartasi; desk — «Turnir» plitkasi olib tashlangan, saqlangan tur tabida API so'ralmaydi, xabar ko'rsatiladi.
- 547: Avto tahlil setup qutilari va SL/TP chiziqlari qisqa: oxirgi shamdan o'ngda 70–130px (`wd`), kelajakda joy bo'lmasa o'ng chetga suriladi; shaffofroq (quti .07/.13/.2, ramka .45–.8, chiziqlar .55); SL/TP yozuvi faqat teg (narx — tooltip'da).
- 548: **Avto tahlil aniqligi — statistika + kontekst filtrlari**. (1) `oai_track` jadvali: `go` setup'lar yoziladi (`db.oai_track_add`, shu zonada ochiq yoki 6 sham ichida bo'lsa takrorlanmaydi); `oai_track_loop` (har 5 daq): asosiy 6 coin + obunalar + oxirgi so'ralganlar (≤20) × 15m/1h/4h `oai_run`, ochiq setup'lar natijasi `oflowai.track_eval` (avval SL yoki TP1, bir shamda ikkalasi — SL; 48 shamda — exp, R joriy narxdan), `oai_stats` — 30 kun: TF va zona turi bo'yicha n / winrate / o'rtacha R; zona turi ≥20 natijada og'irlik ko'paytuvchisi = winrate/umumiy (0.6–1.5) → `setups(..., wmul)`. (2–4) `oflowai.apply_ctx`: OI (3 sham, narx zonaga yaqinlashayotganda OI −0.5% → +1 oi_flush, +1% → −1 oi_build), olomon (funding ≥0.03% yoki L/S ≥2.2 → LONG −1/SHORT +1; ≤−0.01% yoki ≤0.8 — teskari), likvidatsiya to'lqini (oxirgi 2 sham ≥3× mediana → +1), katta TF (`htf_list`, `_htf_bias` 5 daq kesh: mos +1, qarshi −1 va ball<4 bo'lsa tashlanadi), spoof (`_oai_book`: ~10 daq oldingi devor yo'q va narx yaqinlashgan → −1.5), book nomutanosibligi (±0.5% bid/ask ≥1.5 → ±0.5), delta charchashi (+0.5); ball<2 → tashlanadi. `_of_get` — `api_orderflow` dan ajratilgan keshli manba. Klient: tooltip — «Kontekst» (OAIX) va «Statistika (30 kun)»; panel — OI% · funding · L/S va TF statistikasi.
- 549: **Xavfsizlik tekshiruvi tuzatishlari**. (1) USDT TxID «o'zlashtirish» zaifligi: blokcheyn ochiq — birovning TxID'sini kiritib Pro olish mumkin edi (skanerdagi 'unmatched' o'tkazma yoki skanerdan oldin receipt orqali). Endi `usdtpay.claim`: avval `verify` (bizning manzil, summa ≥ hisob, hisob ochilgandan keyin — farq 600 → 60 s), so'ng shu summaga boshqa mijozning ochiq hisobi bo'lsa (`_rivals`) yoki AML shubhali — avtomatik emas, 'review' + admin xabari («Tasdiqlash: /usdtok <id> · Rad: /usdtno <id>»). Bot: `/usdtok` / `/usdtno` (faqat ADMIN_IDS, shaxsiy chat) — `complete` (charge `usdt:BEP20:admin:<id>`) yoki bekor + chain_payments qayta 'unmatched'. (2) `usdt_invoice_new`: bitta mijozga bitta ochiq hisob (eski pending bekor), soatiga ≤10 ta (429) — ko'p hisob ochib boshqalar to'lovini «noaniq» qilib bo'lmasin. (3) `cexrelay._auth` fail-closed: RELAY_TOKEN bo'sh bo'lsa rad (lokal — RELAY_OPEN=1). (4) `cex.unseal` bir nechta kalit: EXCH_ENC_KEY o'rnatilsa yangi yozuvlar u bilan, eski (bot tokenidan olingan) yozuvlar ham ochiladi — EXCH_ENC_KEY hozircha web/bot'da O'RNATILMAGAN (shifr kaliti BOT_TOKEN'dan; token almashtirilsa barcha birja kalitlari ochilmay qoladi). Tekshirildi va muammo topilmadi: initData HMAC + 24 soat, desk sessiya HMAC + bekor qilish, desk kirish (kod + «Ha, bu men», bir martalik 15 daq token), SQL (parametrlangan; f-stringlarda faqat konstantalar), birja kalitlari AES-GCM, cextrade (uid bo'yicha kalit, argumentlar oq ro'yxati, amal limiti), /api/internal (hmac X-Internal), klient `esc()`.
- 550: **EXCH_ENC_KEY joriy qilindi**: web servisiga alohida tasodifiy shifr kaliti (qiymat faqat Railway'da; HECH QACHON o'chirmang yoki o'zgartirmang — birja kalitlari ochilmay qoladi). `webapp.cex_reseal` (web startup): eski (bot tokenidan olingan kalit bilan) shifrlangan `cex_keys` yozuvlarini yangi kalit bilan qayta shifrlaydi (`cex.sealed_with_current`; bir marta, keyin hech narsa qilmaydi). Bot servisi kalitlarni ochmaydi (faqat web), shuning uchun EXCH_ENC_KEY faqat web'da. Bot'dagi `MOVE_DB_TO` va `COPY_LEGACY_FROM` (196-dagi bir martalik baza ko'chirish) bo'sh qilindi — loglarda «Baza ko'chirish/Eski jadvallar» yozuvi yo'q edi, ya'ni ular joriy baza bilan bir xil yoki bo'sh (hech narsa qilmayotgan) edi.
- 551: «Chat not found» to'lqini: `logo_job` (har ishga tushishda 90 s dan keyin) bot chiqarilgan/o'chirilgan guruhlarga har safar `get_chat` yuborardi — muvaffaqiyatsiz urinishda `logo_at` qo'yilmagani uchun ular navbatda qolardi. `db.mark_meta_attempt` endi `logo_at=now()` ham qo'yadi (keyingi urinish 24 soatdan keyin; logotip bayti o'zgarmaydi). `refresh_logo`: «chat not found / kicked / forbidden» — traceback'siz bir qator log.
- 552: **Kanalga nusxada rasm yo'qolardi**: ilovadan (grafik bayt) berilgan signal guruhga rich xabar bilan ketadi, `sendRichMessage` javobida rasm file_id'si yo'q → `chart_file_id` NULL qolib, `signal_copy_do` matnsiz-rasmsiz (faqat matn) yuborardi (loglarda «grafik file_id topilmadi»). Endi: `signal_chart` jadvali (sig_id, png, 45 kun) — `post_group_signal` file_id topilmasa baytlarni saqlaydi (`db.chart_png_put`); nusxa: `chart_file_id` → saqlangan bayt → (eski signallar) `chart.setup_chart` bilan chizilgan grafik; nusxaning o'ziga ham file_id yoki bayt yoziladi; `/repost` ham avval saqlangan baytni oladi.
- 553: **Dip Funded Black Friday 1+1 reklamasi** (ma'lumot delta-prop'dan, faqat o'qildi: `promos.BOGO_WINDOW` = 01.12 00:00 – 04.12 00:00 Toshkent / UTC 30.11 19:00 – 03.12 19:00, `announcements.BOGO` matnlari, xarid — dipfunded.com/account/buy). `BF` + `bfOn()` — faqat shu oraliqda, keyin o'z-o'zidan o'chadi: `adCard('df')` aksiya kartasiga almashadi (pushti→feruza gradient, tugma → `bfGo` = `S.dfbuy`), grafik burchagidagi reklama aylanishida df ikki barobar ko'p (df, df, dw); `bfBan()` — taymerli banner (Black Friday 1+1, «Tugashiga 1k 22:54», «Challenge olish») Mini App bosh sahifasida (`render` — S.tab=='home'), Dip Funded bo'limida (`dfHome`) va `tourAd()` o'rnida; taymer har 30 s yangilanadi, muddat tugasa banner olib tashlanadi.
- 554: **DOM Levels — sham ustidagi darajalar yashirin va blok kengligi sham bilan**: sozlama «Sham ustidagi darajalarni yashirish» (`hc`, standart 1; eski saqlangan sozlamalarda ham yoqiq): har ustunda shu shamning [low − 1 qator, high + 1 qator] oralig'iga tushgan bloklar (joriy ustunda — oxirgi sham) chizilmaydi — narxga yopishib sham ustiga chiqmasin. Blok kengligi `cw` = barSpacing × 0.8 (sham tanasi kabi, zoom bilan ingichkalashadi; heat rejimida — to'liq ustun).
- 555: **DOM Levels — kichik TF'da ham bazadagi tarix**: `api_heatmap` (sp) bazadagi `dom_hist` (15 daqiqalik yozuvlar) ni avval faqat TF ≥ 15m da qo'shardi; 1m/5m da faqat xotira (`_HM`, server qayta ishga tushsa tozalanadi) — ko'p deploydan keyin «DOM yozuvi shu yerdan» chizig'idan oldingi darajalar yo'q edi. Endi TF < 15m da har bir 15 daqiqalik yozuv o'sha oraliqdagi har bir shamga (xotira boshlanishidan oldingilariga) yoyiladi; 400 ustun chegarasi o'zgarmagan.
- 556: **Grafik qidiruvining «Futures» tabi bo'sh edi**: `ssDraw` faqat `r[3]` (faqat-futures, spotda yo'q) juftliklarni ko'rsatardi — BTC/ETH kabi ikkala bozordagilar chiqmasdi. `api_wllist` endi 5-ustun `has_fut` (MEXC futures ro'yxatida bormi) qaytaradi (`v:2`); tab filtri `r[3]||r[4]`; qurilmadagi eski kesh (`tc_wlall`, 4 ustunli) avtomatik yangilanadi.
- 557: **Grafik — spot/futures alohida + AQSh aksiyalari (MEXC)**. (1) Avval qidiruvdan Futures tabidan tanlansa ham grafik spot manbasidan (Binance spot → MEXC spot → MEXC futures) chiqardi. Endi `g.mk='fut'`: `wlGo(s,mk)`, `ssPick(s,mk)` (qator `data-mk`: Futures tabi / faqat-futures juftlik / aksiya futures'i — `ssMk`), `termReq` → `mk:'fut'`, `api_dfcandles` → `klines_any('futures')` (MEXC perpetual birinchi), kesh kaliti `cKey` + '|f', sarlavhada «PERP» belgisi (`.dmk`). (2) «Aksiyalar» tabi (`SS.cat='stk'`, `stkList` → `/api/app/stocks`, qurilmada 30 daq): `_stocks_list` (10 daq kesh) — MEXC spot `exchange.spot_meta` (exchangeInfo fullName): asosi `<TICKER>ON`/`<TICKER>X` (`_STK_NAMES` ~120 AQSh ticker/ETF) yoki to'liq nomda tokenized/xstock/ondo; MEXC futures `futures.contract_meta` (contract/detail): kontrakt ma'lumotida «stock» bo'lsa yoki ticker ro'yxatda (kripto bilan to'qnashadigan qisqalari `_STK_AMBIG` — faqat «stock» belgisi bilan); log: «Aksiyalar (MEXC): spot N, futures M; futures «stock» belgisisiz: …» — ro'yxatni aniqlashtirish uchun. Qator: ticker avatar, «AAPL · Apple», belgi token/perpetual.
- 558: **Time & Sales ishonchliroq**: avval faqat Binance futures WS (`fstream`) — juftlik u yerda bo'lmasa (MEXC tangasi, aksiya tokeni) yoki tarmoq bloklasa, panel abadiy bo'sh qolardi; standart chegara $20k kichik tangalarda hech narsa ko'rsatmasdi. Endi manba zanjiri (`tnsOpen(sym,O,i)`): avto/fut — Binance perp → Binance spot → MEXC perp (`wss://contract.mexc.com/edge`, `sub.deal`, 15 s ping, hajm = v × contractSize — `api_pairs` fut endi 3-element contractSize qaytaradi), spot — bs→bf→mf, mexc — mf→bf→bs; 12 s ichida birorta savdo kelmasa yoki ulanish uzilsa — keyingisi. Grafik PERP (`g.mk='fut'`) bo'lsa futures birinchi. Chegara `tnsMin`: mnu=0 yoki eski standart 20000 → avto (oxirgi 400 savdoning 90-persentili, $500–$50k), boshqa qiymat — qo'lda. Sarlavha: manba (Binance perp/spot, MEXC perp) va ≥$chegara; holat: «Ulanmoqda…», «Savdolar keladi — ≥$X kutilmoqda…», «Bu juftlik uchun savdo oqimi topilmadi». Sozlama: manba Avto/Futures/Spot/MEXC perp (standart avto).
- 559: **Auto Icebergs topilmasdi**: relay chegarasi `usd ≥ max($30k, median daqiqalik hajm × narx × 0.1)` — BTC'da ~$4.5M bitta darajada 20 s ichida (deyarli imkonsiz). Endi × 0.005 (BTC ~$200k, kichik tangalar — $30k pastki chegara), ko'rinib turgan hajmdan ≥4× sharti o'zgarmadi. Klient `icePaint`: kuzatuvda (on) bo'lsa-yu 3 daqiqadan keyin ham daqiqalik ma'lumot (n) yo'q bo'lsa — «bu juftlik Binance futures'da topilmadi» (aysberg dvigateli faqat Binance perp WS).
- 560: **Time & Sales server orqali**: foydalanuvchida (O'zbekiston) brauzerdan Binance va MEXC WebSocket'lari bloklangan — BTC'da ham «savdo oqimi topilmadi». Relay `_OS.tr` (oxirgi 800 savdo ≥$300, Binance futures aggTrade — aysberg dvigatelining o'sha WS'i), `mkt_fetch('tns')` (juftlikni kuzatuvga qo'shadi); web `/api/app/tns` {sym, since} (1 s kesh). Klient manbasi `srv` — har 1.5 s so'rov; tartib: avto/fut — srv → Binance perp → Binance spot → MEXC perp; spot — bs → bf → srv → mf; mexc — mf → srv → bf → bs. Sarlavha «Binance perp · server».
- 561: T&S `srv` manbasi: javobda `on && n>0` (relay juftlikni kuzatyapti, daqiqalik ma'lumot bor) bo'lsa — 20 s savdosiz o'tsa ham boshqa (bloklangan bo'lishi mumkin) manbaga o'tilmaydi; holat «Savdolar keladi…». Faqat relay'da ma'lumot yo'q bo'lsa (Binance futures'da yo'q juftlik) — keyingi manba.
- 562: **Katta reklama oynasi (TradingView upsell kabi)**: `#adm` — tepada rasm (`/l/ad_bf.webp` — Dip Funded Black Friday rasmidan qirqilgan, `/l/ad_pro.webp` — footprint grafik) yoki gradient + logotip, sarlavha, matn, ikki karta («Hozir ✕ / Tavsiya ✓», belgi −37% yoki 1+1), gradient tugma, «Hamkor reklamasi» (Pro'da yo'q). Kampaniyalar (`admList`, og'irlik bilan tasodifiy): bf (faqat `bfOn()`, w3) yoki df (w2), dw (w1), pro (Pro bo'lmaganlarga, w2 → `proWall('pro')`). `admMaybe`: ilova ochilgach 45 s, keyin har 10 daq tekshiradi; kompyuterda 6 soatda, telefonda 12 soatda ≤1 marta (`tc_adm`, desk tablari orasida umumiy); boshqa oyna (prow/ibm/ssm/ppm) ochiq yoki sahifa yashirin bo'lsa — yo'q.
- 563: **Delta Wear katalogi reklamada**: `/api/app/dwcat` (`_dw_catalog`) — deltawear backend'ining ochiq `GET /products` ro'yxati (`DW_API`, standart perpetual-gentleness…railway.app; manba repo whaleuzb/deltawear-webhook), 1 soat kesh; saytdagidek 1-mahsulot (DELTA limited — Oq) chiqarilmaydi, zaxirasi tugaganlar ko'rsatilmaydi. Ochilmasa — `_DW_SEED` (repodagi boshlang'ich 7 mahsulot), 10 daqiqadan keyin qayta urinadi. Rasmlar: ma'lum fayllar `landing/dw_*.webp` (bizdan, fon rangi `_DW_IMG`), yangilari `https://deltawear.co/<fayl>`. Mijoz: `dwCat()` (8 s keyin), `dwPick()`; `#adm` dw kampaniyasi (w2) — tasodifiy mahsulot rasmi (contain, teg va «Δ DELTA WEAR» belgisi), nomi, tavsifi, kartalar «Narxi $ · so'm» va «To'lov: Karta yoki USDT» (`c[2]===2` — belgisiz), «Sotib olish» → deltawear.co/#catalog-browse. Kichik `adCard('dw')` matni — mahsulot nomi va narxi.
- 564: **Qidiruv TradingView kabi (birjalar bo'yicha)**: `xex.py` + relay `mkt_fetch` kind `xsyms` (`_xsyms`: Binance exchangeInfo spot/fapi, Bybit instruments-info, OKX instruments, Bitget symbols/contracts — USDT asoslari, 6 soat kesh) va `xk` (`_xk`: Binance fapi, Bybit v5 kline, OKX history-candles 100 tadan ≤10 sahifa, Bitget spot/mix candles). Web: `/api/app/xsyms`; `api_dfcandles` `ex` (mx → MEXC `only`, bn spot → Binance data-api, bn perp/by/okx/bg → `tracker.klines_any` market `x:<ex>:<s|p>`). Mijoz: `XEN`/`XEO`/`XEI` (monoxrom belgilar), `xsList` (tc_xs 6 soat), `xsIdx`, `xsRows` — so'rov yozilganda har asos uchun avval spot, keyin perpetual qatorlari (Binance, Bybit, OKX, MEXC, Bitget), mos qismi ajratiladi, «SPOT KRIPTO / PERPETUAL KRIPTO» belgisi, o'ngda birja nomi. `wlGo(s,mk,ex)` → `g.ex` (cKey, termReq `ex`, sarlavhada birja belgisi); fullscreen yopilsa mk/ex tozalanadi. Bo'sh so'rovda — avvalgidek (avto manba).
- 565: **Order flow oqimi barqaror (aysberg, T&S)**: relay `_of_run` — bitta doimiy Binance WS (`/stream`), juftliklar `SUBSCRIBE/UNSUBSCRIBE` bilan (avval ro'yxat o'zgarsa har ~30 s qayta ulanib, savdolar va aysberg holati uzilardi); kuzatuv chegarasi top 12 + 30 ta so'ralgan. `_of_split`: Binance futures'da yo'q, Bybit linear'da bor juftliklar — `_of_run_by` (Bybit `publicTrade` + `orderbook.50`, snapshot/delta) o'sha `_OS` ga. `OF.bnf` (fapi 24hr), `OF.byf` (`_xsyms`). `_of_na` → `na` (ikkalasida ham yo'q) — ilova ochiq yozadi. Aysberg chegarasi: `max(daqiqa×0.5%, min($30k, max($2k, median daqiqa×25%)))` (kichik tangalar uchun). T&S: daqiqalik hajm < $200k bo'lsa ≥$20 savdolar ham saqlanadi.
- 566: **Multi-chart qayta yozildi**: `#mcg` — 2/3/4/6/8/9 katak (`MCN`, monoxrom joylashuv belgilari `mcIc`), har katakda o'z tangasi (sarlavha → `ssOpen` + `SS.cb`, qidiruv oynasi z-index 9995), TF (`select`), bozor (`.P`) va birja (`XEN`); 1-katak — doimo joriy grafik. Shamlar `termReq({view,tf,mk,ex})`, jonli har 5 s (`since`, `se.update`), hajm gistogrammasi, narx va % sarlavhada; ↗ — `wlGo` + `termTf`. Sozlama `tc_mc2` {n, c:[{s,tf,mk,ex}]}. Avvalgi versiya `S.page!==MC.g` sababli o'zi yopilib qolardi va faqat bitta tanga edi.
- 567: **Multi-chart 4 tadan ko'pi — Pro**: bepulda 2/3/4 katak; 6/8/9 — `proWall('mc')` (PROT.mc matni), tugmalarda «PRO» belgisi (`.lk`); saqlangan n>4 bo'lsa va Pro bo'lmasa — 4 ga tushiriladi.
- 568: **Multi-chart indikatorlari**: katak sarlavhasida «ƒx» → menyu (`mcFx`/`mcIt`): `MCI` — EMA, SMA, VWAP, Bollinger, Supertrend, Ichimoku, Pivot, Auto Fib, Auto Trend, RSI, MACD, Stochastic, ATR, OBV (narx/hajmdan hisoblanadiganlar; OI/likvidatsiya/order flow — faqat asosiy grafikda), «Asosiy grafik indikatorlari» (nusxa), «Hammasini olib tashlash». Hisob — `indCalc` (vaqtincha `LW.g={tf}` bilan), seriyalar `mcInd`; pastki panellar katak ichida pastdan ustma-ust (`scaleMargins`), hajm ularning ustida. Parametrlar `indLastP` (standart/oxirgi saqlangan). Saqlanadi `tc_mc2` c[i].ind; bepulda katakka `S.indMax` tagacha (ko'pi → `proWall('ind')`). Jonli: `C.raw` (since bilan birlashtiriladi), har yangilanishda qayta hisoblanadi.
- 569: **Multi-chart — asosiy «Indikatorlar» oynasi**: «ƒx» endi o'sha `ibOpen` oynasini ochadi (qidiruv, sevimlilar, «Grafikda», shablonlar, toifalar; sarlavhada katak tangasi va TF), sozlamalar — `indDlg`. Kontekst `IBX={i}`: `indList` → `mcIndL(i)` (katak ro'yxati {id,t,on,p}), `indLSave` → katakka saqlab `mcInd`; `indApply/indLayout/indChip/lwVdRefresh` IBX paytida asosiy grafikka tegmaydi. Ro'yxatda faqat `MCI` indikatorlari. `ibOpen/lwset/drfly` multi-chart ustida (`html.mcon`, z-index 9996). IBX `ibxGc` bilan (ib va lwset yopilgach) va `mcClose` da tozalanadi. 568 dagi oddiy menyu olib tashlandi.
- 570: **Multi-chart kataklari — to'liq grafik (iframe)**: 568/569 (LWC kataklar, IBX) olib tashlandi. Har katak `/app?desk=1&emb=1&solo=1&mc=1&mci=N&sym&tf&mk&ex` — `MCF` rejimi: `DESK` shim'ga ota oynaning `tg.initData`/`initDataUnsafe` (Telegram'da ham, kompyuterda ham auth), `dwSet` majburan keng, `deskChart` tf/mk/ex ni URL'dan, `tc_desk`/`tc_dsym` yozilmaydi, reklama (`admMaybe`, `adMount`), watchlist, `#lwrail`, multi-chart tugmasi yo'q, TF ro'yxati `select.dtfs`. Indikatorlar katakka alohida `tc_inds_mcN` (0-katak birinchi marta asosiy ro'yxatdan), bulutga sinxron yo'q — asosiy grafikdagi BARCHA indikatorlar, chizmalar, order flow ishlaydi. Katak tanga/TF/bozor/birja o'zgarsa `mcPost` → ota `message` → `tc_mc2`. Ota: `mcUrl`, `mcBuild` (iframe), `mcClose`.
- 571: Multi-chart kataklarida o'ng instrumentlar paneli (`#lwrail`: Ro'yxat, Alertlar, Obyektlar, Savdo paneli) ham ko'rinadi (570 da yashirilgan edi); watchlist avtomatik ochilmaydi, tugma bilan.
- 572: **Avto signal → «Ilovada ochish» aynan o'sha tahlilga**: `oai_loop` havolasi `/app?sym=X&tf=1h&oai=side,lo,hi,e,sl,tp1..tp3`. Ilova (`deepChart`, boot'dan keyin, EMB emas): tanga grafigi o'sha TF da to'liq ekranda, Avto tahlil indikatori yoqiladi (setup'lar `sg` yoqiq), `OAF` (global — `LW` grafik o'rnatilganda almashadi) — `oaiFocus`: botga yuborilgan zona oq ramka, «🔔 Bot signali · LONG · 4h», Kirish/SL/TP chiziqlari (shu tanga+TF, 6 soat). Devor xabarlari (`/app?sym=X`) ham endi shu tanga grafigini ochadi.
- 573: **Sham yopilishigacha vaqt (countdown)**: grafik narx shkalasida oxirgi narx yorlig'i ostida (`.lwcd`, `cdTick` har soniya): `1d`dan katta — «Nd HHh», soatdan katta — «HH:MM:SS», aks holda «MM:SS»; 1M — oy oxirigacha (UTC). Rang — sham yo'nalishi (cs up/dn). LWC yorlig'i ko'rinib turgan oxirgi sham narxida bo'lgani uchun hisoblagich ham o'sha narx ostida. Sozlama `cs.cd` (standart yoqiq): narx shkalasi menyusi → Yorliqlar → «Sham yopilishigacha vaqt»; replay, yashirin sahifa yoki narx yorlig'i o'chiq bo'lsa — yo'q.
- 574: **Grafik rasmi (skrinshot/yuklab olish) — barcha yoqilgan indikatorlar**: `lwShotCanvas` endi LWC rasmi ustiga (1) order flow canvas qatlamlarini (`LW.el > canvas`: liquidation/liquidity heatmap, DOM Levels, footprint, TPO, bubbles, aysberg, avto tahlil) ekrandagi tartib va `mixBlendMode` bilan, (2) SVG (sessiyalar, VP, Big Volume, Order Book, yon panellar, Fib, chizmalar; shrift `font-family` bilan), (3) HTML qatlamlarni `shotDom` (fon, ramka, matn; faqat belgi tugmalari tashlanadi) bilan chizadi: indikatorlar legend'i (`#ilg`), Time & Sales (`#tns`), narx/alert/pozitsiya yorliqlari (`LW.ov`), sham hisoblagichi (`.lwcd`). Avval faqat LWC seriyalari va chizmalar chiqardi.
- 575: **Bubbles — Pro**: `api_bubbles` Pro bo'lmasa `{pro:false,b:[]}`; ilovada qo'shishda `proIndOk` → `proWall('bub')` (PROT.bub), avval yoqib qo'yganlarga grafikda «Bubbles — Pro» yozuvi va bir marta Pro oynasi (multi-chart katagida oyna yo'q); tariflar jadvali va Pro imkoniyatlari ro'yxatida «Bubbles».
- 576: **Jonli grafik (kechikish va qotish)**: avval tanga grafigi faqat 15 s da bir to'liq so'rov bilan yangilanardi, server esa `_CANDLES` ni 30 s keshlardi — narx 15–45 s kech. Endi `lvTick` (har 2 s): `termReq` + `g.lvOn` → `dfcandles` `live=1, src=g.src` — server faqat oxirgi 3 shamni o'sha manbadan (`klines_any(..., limit=3, only=src)`), umumiy 1.5 s kesh (`("L",mkt,pair,tf,src)`); mijoz oxirgi shamni almashtiradi/yangisini qo'shadi va `lwData` (inkremental: `se.update` + `indApply(false)`), sarlavha narxi (`#lwfsh .px`). 15 s lik `termLoad` inc birlashmasi jonli yangilangan oxirgi shamni (`g.lvOk` < 6 s) keshdagi eskisi bilan almashtirmaydi. `cdTick` endi `se.data()` (har soniya butun massiv nusxasi — qotishga sabab) o'rniga `LW.rc` dan o'qiydi.
- 577: **Simulyator hisoblari = Shaxsiy + guruh/kanallar; istalgan grafikdan signal**: `BP.sa` ('me' yoki ws id, `tcd_bpsa`), `saWs/saPick/saMenu`. Guruh hisobi: chiptada (`otDraw`) «Hisob: … ▾», depozit (futures/spot), futures/spot, TP (vergul bilan) va SL majburiy; `otGo` → `gaOrder`: depozit belgilanmagan bo'lsa so'raladi (`actWs('fdep'|'dep')`), so'ng `newsig` (summa = marja; spot — faqat LONG), guruhga post. Panel `bpDrawG` (`api('open',{ws})` → `BP.gp`): Pozitsiyalar (ACTIVE) / Limit (PENDING), 50% (`pc 50`), BE, TP/SL (`tpsl` {sl,tps}), Yopish/Bekor (`close`) — botdagi signal amallari, guruhga xabar bilan; «Depozit» tugmasi (`gaDep`). Shaxsiy hisob — avvalgi paper. Eski «Guruhga signal ham yuborish» (474) o'chirildi. Grafik sarlavhasida «📣 Signal» (`sgChart`, kompyuter va telefon; multi-chart katagida yo'q) — chiptani guruh hisobi bilan ochadi.
- 578: **Chatlar ro'yxatidagi «OCHISH» (asosiy Mini App)** — Telegram uni parametrsiz ochadi, shuning uchun avto signal tahliliga olib bormasdi. Endi `oai_loop` va devor xabarlari yuborilganda `bot_settings` `oai_last:<uid>` = {q (havola query), at}; `api_me` 20 daqiqa ichidagisini `oai_last` bilan qaytaradi; ilova (EMB emas, boshqa parametr/start_param yo'q) uni bir marta (`tc_oail` = at) `deepChart` bilan ochadi.
- 579: **Telefonda grafik sahifasi yonga surilmaydi**: suzuvchi sevimli asboblar qatori (`#gxbar`, dock bo'lmaganda) ekrandan keng bo'lib butun sahifani yonga surardi va qatlamlar (hisoblagich va b.) grafikdan tashqarida ko'rinardi. Endi `#gxbar:not(.dock)` max-width 100% − 8px, o'z ichida yon aylanadi; `.page{overflow-x:hidden;overscroll-behavior-x:none}`, `#tbox{overflow:hidden}`, grafik `el` `overflow:hidden`; telefonda qator chapdan 4px.
- 580: **Bot signali zonasi darhol**: `oaiFocus` faqat avto tahlil ma'lumoti (`api_oai`, birinchi hisob ~8 s) kelgandan keyin chizilardi — foydalanuvchi «ishlamadi» deb o'ylardi. Endi `oaiFocusAuto` — ma'lumot yo'q (hisoblanmoqda) yoki Pro emas bo'lsa ham zona/Kirish/SL/TP darhol (setup'lar bilan bir xil joyda); SHORT'da «🔔 Bot signali» yozuvi zona ostida (SL yozuvini yopmasin).
- 581: 578 bekor qilindi (foydalanuvchi: chatlar ro'yxatidagi «OCHISH» — umumiy tugma, oxirgi signalni emas, ilovani odatdagidek ochishi kerak): `oai_last` yozuvi, `api_me.oai_last` va ilovadagi avto-ochish olib tashlandi. Signal tahliliga faqat xabardagi «📱 Ilovada ochish» olib boradi (572).
- 582: **Guruh/kanal signalida TP va SL majburiy emas**: `_app_newsig` — ikkalasi bo'sh bo'lsa `sl=None, tps=[]` (limit sehrgaridagi kabi; tracker `awaiting_tpsl` — faqat likvidatsiya, TP/SL keyin «TP/SL» (`tpsl`) amali bilan), faqat SL — mumkin (`parsing.validate` bo'sh TP bilan ishlaydi), TP bo'lsa SL ham kerak (`app.ns_tp_nosl`). `draft_text`: SL yo'q — market'da `sig.tpsl_none` («keyinroq e'lon qilinadi»), limit'da `sig.tpsl_later`; TP yo'q — R:R qatori yo'q. Ilova: `nsSend` (TP/SL tekshiruvi olib tashlandi), `nsPrev`/`nspChart` SL'siz, simulyator guruh hisobi `gaOrder`. Hajm tasdig'ida (`sl_initial` None) risk 0.
- 583: **Buyurtma oynasi qiymatlari grafikda**: `otLines()` (`lwLines` ga qo'shiladi) — OT ochiq bo'lsa Limit narxi, TP lar (vergul bilan bir nechta), SL va futures'da LIQ chiziqlari; TP/SL yorlig'ida foiz (leverajli ROE, limitdan yoki market'da joriy narxdan) va summa kiritilgan bo'lsa $ (summa × harakat). Chiziqlar surilmaydi; har kiritishda, `otDraw` da va oyna yopilganda yangilanadi. Barcha hisoblar (birjalar, simulyator, guruh hisobi) uchun.
- 584: **Buyurtma oynasida foizlar va tekshiruv**: TP va SL maydonlari ostida (`#ot_tph`, `#ot_slh`, `otHints`) — har TP va SL uchun foiz (leverajli ROE, limit narxidan yoki market'da joriy narxdan) va $ (summa kiritilgan bo'lsa). `otNum` qat'iy son (masalan «11s» — noto'g'ri), `otBad` → maydon qizil (`input.bad`), «Narx noto'g'ri yozilgan», `otGo` yubormaydi. `otLines` ham `otNum` bilan. Birja savdo formasida (`tvView`, `ph`): TP/SL foiz ostida $ (summa/miqdor × harakat), `ph` barcha narx maydonlarida qat'iy son tekshiruvi (`input.bad`, «Narx noto'g'ri yozilgan»), `tvIn` qizil belgi, `tvGo` noto'g'ri summa/narx/TP/SL bilan yubormaydi. Grafikdagi OT oynasi birjalar uchun ham shu (bitta kod).
- 585: Birja futures pozitsiyasi kartasida «Miqdor» → «Miqdor (USDT)» (`t_qty_u`): marja (kirish × miqdor / leveraj), ostida kichik — tanga soni va nomi.
- 586: Birja terminali (cx) — savdo ruxsati yo'q bo'lsa TP/SL/order chiziqlari jim surilmay qolardi (serverga so'rov ham ketmasdi). Endi: `cxCan` `trade===null` (ruxsatni tekshirib bo'lmadi) bo'lsa bloklamaydi — birja o'zi javob beradi; ruxsat yo'q bo'lsa pozitsiya ostida ogohlantirish kartasi (`cxRoTxt`, `cx_ro`/`cx_ro_bn`: Binance — «Enable Futures», kalit fyuchers hisobidan oldin yaratilgan bo'lsa yangi kalit) + «Kalit ruxsatlari» / «Tekshirish»; surilmaydigan chiziq bosilsa (`lwDown`) — shu sabab toast.
- 587: Mobil grafik — barmoq bilan bosib/surilgandan keyin LWC kursor (+) chiziqlari (gorizontal + vertikal, narx/vaqt yorliqlari) grafikda qotib qolardi. `lwMount`da `touchend`/`touchcancel` (capture) dan 1.2 s keyin `ch.clearCrosshairPosition()` + `lwLeg({})`, `ofTip({})`; yangi `touchstart` taymerni bekor qiladi.
- 588: Relay (`cex` servisi, Singapur) uchun Railway Static Outbound IPs yoqildi (Pro, HA, shared): 208.77.246.240 / .241 / .242. Binance savdo ruxsatli kalitni IP cheklovsiz o'chiradi — foydalanuvchi shu IP'larni kalitga yozadi. Ilovada `RIPS` + `ripBox()` (IP'lar + «Copy», `ripCp`) — ulanish oynasida (`cexAdd`, DEX'dan tashqari) va kalit `auth` xatosida (`cexOpen`). `cx_how`/`cx_e_auth` matnlari yangilandi (endi «Unrestricted» emas, IP'larni yozish), `cx_ips`/`cx_ips_cp`. IP'lar o'zgarsa — `RIPS`ni yangilang.
- 589: Binance TP/SL o'zgartirish -4130 («An open stop or take profit order with GTE and closePosition in the direction is existing») bilan rad etilardi: eski TP/SL bekor qilinmasdi, chunki Binance algoId 1e15 dan katta, `_pos(a,'id')` (hi=1e15) uni «bad id» deb rad etardi. Endi Binance cancel/modify'da `_bn_oid` (butun son, float'siz; umumiy `_oid` — matn, boshqa birjalar uchun, nomlar to'qnashmasin); `bn_fut_open` algo `id` — matn (JS'da 2^53 dan katta son aniqligini yo'qotmasin).
- 590: DIP tokenlarni chiqarish chegarasi 3000 → 1000 (`config.DIP_MIN_OUT` standart qiymati; env'da o'rnatilmagan). Ilovadagi `dipOut` zaxira qiymati ham 1000. Matnlar `{min}` orqali avtomatik.
- 591: Dekabr umumiy yangiliklar e'loni — `announce/2026-12-all.png/.txt` (multi-chart, jonli narx, iceberg/T&S, birja bo'yicha qidiruv, Binance TP/SL, signal istalgan grafikdan, skrinshot indikatorlari, DIP 1000), tugma «📈 Ilovani ochish». Kanal endi «Trade Controller» (`_ann_channel`: nom harflari `tradecontroller%`, avval Mamurjon mt edi). `ANNOUNCE_HOLD=True` paytida `announce_preview_job` postni faqat adminlarga bir marta yuboradi (+ foydalanuvchilar soni va topilgan kanal). Tasdiqlangach `ANNOUNCE_HOLD=False` — hammaga va kanalga ketadi. Keyin rasm o‘rniga harakatli grafik: `announce/2026-12-all.mp4` (8 s, canvas animatsiya — jonli shamlar, TP chizig‘i surilishi, iceberg, multi-chart, T&S lentasi, chiplar), `_ann_send` mp4 bo‘lsa `send_animation`. Egasi tasdiqladi — `ANNOUNCE_HOLD=False`.
- 592: Binance Uzbekistan (referal `https://www.binanceuz.co/join?ref=MAMURJON`) reklamalar qatoriga: `ADS.bn` (kichik karta — kirish ekrani `deskLogin`, grafik burchagi aylanishida df/dw/bn), katta oyna `admList` (`k:'bn'`, rasm `landing/ad_bn.webp` (Binance uslubi: qora fon, sariq sovg'a, Binance logotipi, «$100 BONUS»), sariq tugma `.amg.bn`; karta logotipi `bnLogo()` SVG, bozorlar: aksiya va kripto, $100 bonus, «Ro'yxatdan o'tish»). Earn'da ham vazifa: `ensure_bn_task` (kind `link`, 300 DIP — egasi tanladi; ro'yxatdan o'tish tekshirilmaydi, bosish yetarli), logotip `announce/bn_logo.png`, bir martalik bayroq `bn_task_id`.
- 593: Binance UZ Earn vazifasi UID bilan (`kind='bnuid'`, 300 DIP): ro'yxatdan o'tgach foydalanuvchi UID yuboradi (`bnSheet` → `earnCheck(..,buid)` → `_bn_task`): 6–12 raqam, bitta UID — bitta odam (`bnclaim:<UID>`), kutilayotgan `bnpend:<uid>`; adminlarga ✅/❌ tugmali xabar (`on_bn_review`, `^bn(ok|no):`), tasdiqlansa `dip_task_complete` + foydalanuvchiga xabar, rad etilsa UID bo'shatiladi. Avtomatik tekshiruv yo'q — Binance UZ'da referal API ochiq emas; referal kabinetidan UID ro'yxati olinsa avtomatlashtirish mumkin. i18n `bn.*`.
- 594: Broadcast auditoriyasi kengaytirildi (e'lon 893 kishiga ketgan: bot faqat shaxsiy chatni boshlaganlarga yoza oladi). (1) Mini App: `waAsk()` — `allows_write_to_pm` bo'lsa kuniga 1 marta `/api/app/wa`, yo'q bo'lsa 8 s dan keyin `tg.requestWriteAccess` (7 kunda ≤1, desk/multi-chart'da yo'q); `api_wa` → `db.upsert_user(..., private=True)` (dm_ok, blokdan chiqadi). (2) Guruh signali posti: kripto bo'lmasa yoki MAIN_APP o'chiq bo'lsa ham endi tugma bor — «🤖 Botni ishga tushirish» (`?start=grp`, `sig.open_bot`); kripto postlarida «⚡ Chatda savdo» (start=tw_) allaqachon botni boshlaydi.
- 595: Telegram 2026-12-06 dan beri `sendWidget`ni har doim rad etadi (`Input_media_widget_not_allowed`) — widjet menyusi (`on_widgets_cb`) va «⚡ Chatda savdo» (`/start tw_<id>`) har safar xato berardi. Endi `_widget_fallback`: shu xatoda «wg.off» matni + «📱 Ilovada ochish» tugmasi (`?startapp=` — pos→signals, df→wallet, dip/ref→dip, tour→tour, savdo→`sg_<id>`); boshqa xatolarda avvalgidek `wg.fail`. Telegram widjetlarni qayta yoqsa — o'zi ishlaydi.
- 596: Kompyuter ilovasi — oddiy grafikda (`g.ch`) pastki paneldagi birja (`BP.ex`, `bpOn()`) pozitsiyasi chizilmasdi (TP/SL/LIQ faqat birja terminalida — `g.cx`). Endi `chCx(g)` — «virtual cx» kontekst (`g.bxc`: ex, sym=juftlik, fut; pend/drag/xarm g'dan): `termLines` ch uchun `cxLines(cxItem(bc),bc)`; `cxSave(gx)`/`cxLineX` shu kontekst bilan (pend asl sahifada ham tozalanadi, keyin `bpLoad(1)`); ch'da chiziq qo'yib yuborilganda darhol tasdiq oynasi («TP → narx — Saqlash?»); `bpLoad` fyuchers orderlarini `S.cxo[ex]`ga ham yozadi va pozitsiya/order kelganda `lwLines(true)`.
- 597: Watchlist va qidiruv — har birja va spot/fyuchers alohida juftlik (avval «BTC» qo'shilsa barcha birjalardagi BTC ✓ bo'lardi). Kalit: `wlKey(s,mk,ex)` → «BTC» (eski, MEXC), «BTC@bn» (Binance spot), «BTC.P@by» (Bybit fyuchers), «BTC.P» (MEXC fyuchers); `wlPk` (parse), `wlLbl` (BTCUSDT / BTCUSDT.P), `wlExB` (birja belgisi), `wlBs` (tickers uchun bazalar), `wlCurK`, `wlGoK`. Qidiruvda ✓ va «+» shu kalit bo'yicha (`data-ad`=kalit), «So'nggi» va «Watchlist» kategoriyasi ham kalit bilan; yon watchlist (`wlRender`) va mobil sahifa (`wpRow/wpGo/wpDraw`) — yorliq + birja belgisi, bosilsa o'sha birja/bozor grafigi. Grafik sarlavhasida fyuchers — «BTCUSDT.P» (PERP belgisi o'rniga). Eski «BTC» yozuvlari ishlayveradi.
- 598: Birja logotiplari (rasm): qidiruv qatorlarida (`.sxl`), watchlist'da (`wlExB`) — `xeLogo(ex,z)` → `/coinx/ex<nom>2` (bn/by/okx/mx/bg → binance/bybit/okx/mexc/bitget); yuklanmasa eski SVG belgi (`XEI`). Server `_CEX_CG` — CoinGecko exchanges API (binance, bybit_spot, okex, mxc, bitget) `image` → PNG 160px, `cimg:` keshida. `CXL`ga bybit/okx/mexc/bitget ham (`cexBadge` — Birja bo'limi, pastki panel). Birja so'rovi tanga logotiplari bilan bitta navbatda (`_CG_SLOCK`, 2.5 s), 429 da 6 s kutib 2 marta qayta (MEXC/Bitget birinchi urinishda 429 olgandi).
- 599: Bozor indekslari — TOTAL, BTC.D (`BTCD`), USDT.D (`USDTD`), SPX. Server `idx.py`: TOTAL/BTC.D — CoinMarketCap sayt API (`data-api/v3/global-metrics/quotes/historical`, interval 5m/1h/1d), USDT.D — Tether (id 825) kapitali / TOTAL, SPX — Yahoo chart (^GSPC); nuqtalar TF bo'yicha OHLC'ga yig'iladi, 60 s kesh; format kutilmagan bo'lsa jurnalga namuna («Indeks manbasi ... kutilgan formatda emas»). `api_dfcandles` `ex=='ix'` → idx (live ham); `api_tickers` indekslarga oxirgi qiymat va 24s %. Ilova: `XEN.ix`, `IXL` (yorliq, nomi), `ixMatch`; qidiruvda «Hammasi» boshida 4 ta indeks, so'rovda mos kelsa (IDX belgisi, INDEX); watchlist kaliti «BTCD@ix», yorlig'i «BTC.D» + IDX; grafik sarlavhasi «BTC.D · INDEX». Manbalar rasmiy emas — yopilsa grafik bo'sh.
- 600: Kompyuter grafigi + simulyator (`BP.ex=='paper'`): pozitsiya chiziqlari chiqmasdi. `chPp(g)` — guruh/kanal hisobi (`saWs()`): `BP.gp`dagi shu juftlik signali (qator bosilsa `BP.gsel`=id) → `termLines` signal yo'li (kirish, SL, TP1.., LIQ; PENDING'da kirish surish); shaxsiy hisob: `BP.pp` pozitsiyasi (kirish+P&L, TP, SL, LIQ) va limit orderlar (`ppLines`). Qo'yib yuborilganda tasdiq → `ppSave`: guruh — `act` (sl/entry/tps), shaxsiy — `paper` `tpsl`; keyin `bpLoad(1)`. Simulyator ma'lumoti kelganda `lwLines(true)`.
- 601: Indekslar (599) faqat kunlikda chiqardi: CMC bitta so'rovda ≤ 2200 nuqta («Too many items requested. Limit is 2200») — kichik TF'da 1000 sham 5m/1h nuqtada oshib ketardi. `_cmc_rng` oraliqni 2000 nuqtaga qisqartiradi. Shamlar oddiy ko'rinishda chiziqcha edi (bitta nuqta: o=h=l=c, faqat Heikin Ashi'da tana ko'rinardi) — endi ochilish = oldingi sham yopilishi, high/low shunga qarab; jonli so'rovda 12 sham olinib oxirgi 3 tasi qaytadi.
- 602: 596/600 dagi pozitsiya chiziqlari faqat grafikning o'z juftligida chiqardi: pastki panel qatori bosilganda `wlGo` boshqa juftlikni ko'rish rejimiga (`g.view`) o'tkazadi, `lwLines` esa `g.view` bo'lsa `termLines`ni umuman chaqirmasdi. Endi `g.ch` va `chCx/chPp` kontekst bo'lsa chiziladi; `chCx` juftligi `g.view` bo'yicha (USDT bilan). 601 ga qo'shimcha: indeks qurilma keshi kaliti yangilandi (`|ix3`), USDT.D Tether qiymati eng yaqin vaqt bo'yicha.
- 603: G'oyalar (TradingView Ideas kabi). Baza: `ideas` (user, sym, mk, ex, tf, side long/short/neutral, price, title ≤100, body ≤3000, img JPEG), `idea_likes`, `idea_comments`. API: `/api/app/ideas` (shu tanga: g'oyalar + ochiq tasdiqlangan guruh/kanal signallari, 30 s kesh, `mine`), `idea` (tafsilot + izohlar), `ideapost` (kuniga 10 ta, rasm PIL bilan JPEG ≤1400px ga qayta kodlanadi), `idealike`, `ideacmt` (kuniga 60), `ideadel` (egasi/admin — yashiriladi), `/ii/<id>.jpg`. Ilova: grafikda nuqtalar (`idPos`, rAF siklida; sham high ustida qatorlashadi; yashil LONG, qizil SHORT, to'q sariq neytral; signal — halqa), ustiga kelinsa `idTip` (sarlavha, muallif), bosilsa `idOpen` → g'oya oynasi (rasm, juftlik, tavsif, ♥, izohlar, o'chirish) yoki signal (`sgOpen`). Toolbar «G'oyalar» tugmasi (`idMenu`): «G'oya joylash» (`idNew`: LONG/SHORT/Neytral, sarlavha, tavsif, grafik rasmi — `lwShotCanvas`) va ko'rinish Hammasi / Faqat mening / O'chiq (`tc_ideas`, standart — Hammasi).
- 604: Long/Short pozitsiya asbobi (lp/sp) TradingView uslubida: maqsad (yashil #26a69a) va stop (qizil #ef5350) zonalari; kirishdan TP/SL tegishigacha (yoki oxirgi shamgacha) zona to'qroq va punktir narx yo'li; o'ng chetda narx yorliqlari (TP yashil, kirish kulrang, SL qizil); statistika qutilari (TP: narx, %, +$; SL: narx, %, −$; o'rtada ochiq P&L yoki ✓TP/✕SL, R:R, miqdor) — tanlanganda yoki «doim ko'rsatish». Sozlamalar: Kirish — hisob hajmi, risk, risk birligi (%/$), kirish/TP/SL narxi; Uslub — chiziqlar rangi/turi, stop rangi, maqsad rangi, to'ldirish, matn rangi/hajmi, narx yorliqlari (`plb`), statistika (narx,%,$ / % va $ / narx), ixcham statistika, doim ko'rsatish. Qo'yilgach darhol tanlanadi; ushlagichlar — katta oq kvadratlar (28px tegish maydoni). Eski oq/kulrang standartlar yangi ranglarga o'tadi.
- 605: Telefonda to'liq ekran grafik TradingView mobil kabi: yuqori tugmalar qatori (`#lwfsh`) yashirildi, grafik butun ekranda; OHLC qatori (`#lwfso`) grafik ustida bir qatorda, indikator yorliqlari (`#ilg`) uning ostida. Pastda `#lwfsm` (`lwFsMob`): chap guruh — tanga + juftlik (bosilsa qidiruv `ssOpen`) + TF (`tfMenu`); o'ng guruh — ✏ (`lwMDraw`: chizish paneli `#lwfsl` suzuvchi bo'lib chiqadi/yashirinadi, `html.lwdraw`), ƒx (`indSet`), ⋯ (`lwMMore`: grafik turi, Alert, Signal, G'oyalar, Watchlist, Replay, Ko'p grafik, sozlamalar, yuklab olish, ulashish, Pro, Yopish). Kompyuter (`html.dwide`) o'zgarmadi.
- 606: Long/Short statistikasi — yagona «st» tanlovi o'rniga TradingView kabi alohida belgilar (`s_*`): TP narx/foiz/tik farqi, TP summasi, TP PL (hisobdan %), ochiq/yopiq P&L, miqdor, R:R, SL narx/foiz/tik farqi, SL summasi, SL PL. Standart — PL'lardan boshqasi yoqilgan. Tik = 10^-aniqlik (`lwPrec`). Bo'sh quti chizilmaydi; ixcham rejimda har quti bitta qator. $ ishorasi to'g'rilandi (`sg$`).
- 607: Long/Short narx yorliqlari grafik ichida (o'ng chetda alohida) chiqardi — endi TradingView kabi narx shkalasining o'zida: `drDraw` har chizishda `LW.axW` ro'yxatini yig'adi (TP — maqsad rangi, kirish — kulrang, SL — stop rangi), `axSync` LWC price line (lineVisible:false, axisLabelVisible) yaratadi/yangilaydi/o'chiradi (`LW.axP`, seriya almashsa qayta).
- 608: Sevimli asboblar paneli (`#gxbar`, suzuvchi) gorizontalga sig'masa vertikal (`.vt`) bo'ladi; vertikalga ham sig'maganlari «⋯» (`.gxm` → `gxMore`, `LW.gxRest`) ichida, tanlangani «⋯»da belgilanadi. Telefonda to'liq ekranda OHLC qatori (`#lwfso`) butunlay yashirildi.
- 609/610: Long/Short — «TP/SL ramkalari» (`bx`, standart yoqilgan): o'chirilsa faqat ramka (fon) yo'qoladi, raqamlar joyida qoladi — maqsad/stop rangida, qora kontur bilan (`box(...,nb)`); o'rtadagi P&L/R:R qutisi o'zgarmaydi.
- 611: Long/Short statistikasida «Maqsad:», «Stop:», «Summa:», «Ochiq P&L:» so'zlari olib tashlandi — faqat qiymatlar (farq, %, tik, ±$); miqdor va R:R belgilari qoldi.
- 612: Long/Short standart ko'rinishi TradingView kabi: faqat TP va SL foizi (ishorasiz, 3 xona, masalan «23.544%»), TP zonasi tepasida va SL zonasi pastida yumaloq rangli yorliq, doim ko'rinadi (`ast:1`), matn 14; boshqa bandlar (narx/tik farqi, summa, PL, P&L, miqdor, R:R) standart o'chiq — sozlamalardan yoqiladi. `on(k)` endi faqat saqlangan/standart `s_*` qiymatiga qaraydi.
- 613: Long/Short ichidagi narx harakati TradingView kabi: TP/SL'ga tekkan bo'lsa — kirishdan tekkan vaqtgacha to'liq zona balandligi to'q; ochiq bo'lsa — butun eni bo'ylab kirishdan joriy narx darajasigacha to'q (foydada yashil, zararda qizil), punktir — kirish nuqtasidan joriy narxgacha.
- 614: Telefonda chizmalarni barmoq bilan surish 2–3 qadamdan keyin to'xtardi: ushlagich qayta chizilganda brauzer tegishni bekor qilardi (pointercancel) — `.lwd{touch-action:none}` (bo'sh joyda pointer-events:none, grafik surilishiga ta'sir qilmaydi) va `drSDown`da `LW.el.setPointerCapture`. Long/Short: TP/SL kirishning o'z tomonida qoladi (kesib o'tmaydi); tanlangan chizma paneli (`drMt`) Long/Short'da pastki foiz yorlig'i ostida (joy bo'lmasa — yuqori yorliq ustida), foizlarni yopmaydi.
- 615: Kontent mukofoti ($, DIP emas): Instagram/TikTok'da Trade Controller haqida video — 10K→$10, 100K→$100, 500K→$500, 1M→$1000 (`config.UGC_TIERS`). Bitta video eng yuqori bosqich summasini oladi, keyingi bosqichda faqat farqi. Jadval `ugc_videos` (tier, earned, paid, pay_to — karta yoki USDT BEP20). Ilova: DIP → Earn tepasida `ugcCard` (bosqichlar, «Shartlar» `ugcRules`, «Video yuborish» `ugcSheet`, «Mening videolarim», «Qayta tekshirish» kuniga 1 marta) → `act` `ugc` → bot `_app_ugc` (`_ugc_url`: faqat tiktok.com/instagram.com, so'rov qismi olib tashlanadi, havola UNIQUE; ko'rib chiqilayotgani ≤5; rekvizit `ugcpay:<uid>`da eslab qolinadi). Adminlarga `_ugc_admin`: keyingi bosqich tugmalari / «o'zgarmadi» / rad (`on_ugc_review`, `^ugc:(t|no|same|paid):`); bosqich tasdiqlansa foydalanuvchiga +$ xabari va adminga «💸 To'landi» tugmasi (`ugc_mark_paid`, to'lov qo'lda). Ko'rishlar avtomatik tekshirilmaydi (Instagram/TikTok'da ochiq API yo'q). Shu bilan: `/api/app/act` diptask'da `buid` uzatilmasdi — Binance UZ UID vazifasi (593) doim UID so'rab qolardi, tuzatildi.
- 616: Web versiya — ilovaning hamma imkoniyatlari brauzerda (tradecontroller.app). Alohida kod yo'q: kompyuter ilovasi rejimi (`DESK`, Telegram orqali kod bilan kirish, sid initData o'rnida) oddiy brauzerda ishlatiladi. `GET /web` → `/app?desk=1`. `deskHome()`: katta ekran (`screen.width` ≥ 900) yoki Tauri → `/desk` (tablar qobig'i), telefon → `/app?desk=1&m=1` (mobil ko'rinish, Mini App bilan bir xil); `desk.html` ham telefonda shu yerga qaytaradi. `deskTau()` — Tauri ichidami; kirish ekrani sarlavhasi brauzerda «Web versiya» (ilovada «Kompyuter uchun ilova»). Landing: sarlavhada «Web versiya» (`.btn-w`, ≤980 px yashirin — burger menyusida bor), hero «Brauzerda ochish», yuklab olish bo'limida «O'rnatmasdan — Web versiya», yakuniy CTA va FAQ «Brauzerda ishlatsa bo'ladimi?» (ru/en tarjimalari `D` lug'atida). Telegram'ga bog'liq joylar shim orqali: Stars to'lovi bot havolasida ochiladi, ulashish `dshShare`.
- 617: Dekabr e'loni №2 — faqat Web versiya va video mukofoti (egasi: «qolgani shart emas»): albom `announce/2026-12-web/1.png` (brauzer oynasi + telefon, tradecontroller.app/web) va `2.png` (vertikal video, ko'rishlar → $ zinapoyasi), ostida tugmali matn `2026-12-web.txt`. Sarlavha «Video qiling — daromad oling». Kanal @tradecontroller (`ANNOUNCE_CH_CHAT`, `_ann_channel` topmasa) — faqat ingliz tilida: `2026-12-web-en/1.png, 2.png` + `2026-12-web-en.txt`, tugma «📈 Open the app» (`_ann_send(..., name)`); kanal kaliti endi faqat muvaffaqiyatli yuborilgach qo'yiladi. Egasi «ha yubor» — `ANNOUNCE_HOLD=False`. Tugma «📈 Ilovani ochish» → `?tab=dip&seg=earn` (kanalda `startapp=earn`; ilova `sp=='earn'` yoki `seg=earn` → DIP → Earn). Kalitlar `announce_2026_12_web*`. Avval `ANNOUNCE_HOLD=True` — faqat adminlarga ko'rinish; egasi tasdiqlagach False.
- 618: Bosh ekranga qo'shish. (1) Telegram Mini App (Bot API 8.0): profilda «Bosh ekranga qo'shish» → `tg.addToHomeScreen()`; `hsInit` → `checkHomeScreenStatus` ('added'/'unsupported' bo'lsa tugma yo'q), `homeScreenAdded` hodisasi. (2) Web versiya (PWA): `GET /manifest.webmanifest` (start_url `/app?desk=1`, standalone, qora fon) va belgilar `/pwa/{180,192,512,m512}.png` (`_pwa_icon` — `desktop/icon.png` ichki qismi qora fonda, maskable 70%); webapp.html va landing'da `<link rel=manifest>`, apple-touch-icon, apple-mobile-web-app-* meta. Profilda brauzerda (DESK, Tauri emas, o'rnatilmagan) «Ilovani o'rnatish»: Chrome `beforeinstallprompt` bo'lsa `prompt()`, aks holda iOS/Android bo'yicha qadamlar oynasi (`hsAdd`). O'rnatilgan ilovada (`PWA`, display-mode standalone) `--top` = `env(safe-area-inset-top)`. Eslatma: iOS'da o'rnatilgan ilova Safari'dan alohida xotiraga ega — birinchi ochilishda Telegram orqali qayta kirish kerak.
- 619: Binance UZ reklama rasmi (`landing/ad_bn.webp`, 1200×600) yangilandi — «Haqiqiy aksiyalarda savdo qiling»: Binance logotipi, o'suvchi sariq shamlar grafigi, AAPL/TSLA/NVDA/AMZN chiplari, Keyin egasi: «$100 bonusni olib tashla» — rasmda, `ADS.bn`/`ADS` matnlarida (endi «Haqiqiy aksiyalarda savdo qiling», chip «Litsenziya · Qonuniy») va Earn vazifasi izohida (`BN_TASK_NOTE`, mavjud vazifa `bn_task_note2` bilan bir marta yangilanadi) bonus yo'q. Ilovada `?v=3`. So'ng egasi: «alohida reklama bo'lsin, avvalgisi ham chiqaversin, havola o'sha — faqat mavzu 2 xil»: `ad_bn.webp` (sovg'a, $100 BONUS) va `ADS.bn`/`admList` bn matnlari avvalgi holiga qaytarildi (`?v=4`); aksiyalar rasmi endi `landing/ad_bn2.webp` — alohida reklama `k:'bn2'` (katta oyna, kichik karta `ADS.bn2` — `adc bn` uslubi, `bnLogo`), grafik burchagi aylanishi df/dw/bn/bn2. Earn vazifasi izohi neytral qoldi (bonussiz).
- 620: Birja terminalida (`g.cx`, pozitsiya/order sahifasi) ba'zi tangalarda butunlay boshqa grafik chiqardi (foydalanuvchi: Binance futures CCUSDT, IOTX). Sabab: `termReq` cx uchun na `mk=fut`, na `ex` yuborardi — server standart manbadan (spot, avval MEXC) shu nomli boshqa tanganing shamlarini qaytarardi, jonli narx esa pozitsiyadan — oxirgi sham sakrab qolardi. Endi `cxReq(g)`: `cx.mkt=='fut'` → `mk=fut`, `cx.ex` → `ex` (binance→bn, bybit→by, okx, mexc→mx, bitget→bg; boshqasi — avvalgidek). IndexedDB kaliti `cKey` cx uchun `|cx2|f|bn` — eski noto'g'ri kesh ishlatilmaydi.
- 621: XAU (oltin), XAG (kumush), EURUSD — indekslar qatorida (`ex='ix'`). Server `idx.py`: `_YT` Yahoo belgilari, birinchisi bo'sh bo'lsa keyingisi (XAU: XAUUSD=X → GC=F, XAG: XAGUSD=X → SI=F, EURUSD=X), ishlagani `_YOK`da eslab qolinadi; `_yahoo`/`_yq` (SPX ham shu orqali). Ilova `IXL`: XAUUSD / XAGUSD / EURUSD, 3-element turi (METAL/FOREX → `ixTag`; qidiruvda belgi XAU/XAG/FX, watchlist'da MTL/FX), 4-element lotin taxalluslari (OLTIN, KUMUSH, EVRO).
- 622: Indeks/metall/valyuta logotiplari — `IXI` (inline SVG, viewBox 32): XAU (oltin quyma), XAG (kumush quyma), EURUSD (EU bayrog'i + AQSh bayrog'i doiralari), SPX («500»), TOTAL (yashil chiziq), BTC.D (₿ + %), USDT.D (₮ + %); `ixIc(k,z)` (gradient/clip id'lari o'lchamga qarab noyob). Qidiruv qatori, watchlist (yon panel va sahifa — sahifada izoh IXL nomi), kompyuter va telefon grafik sarlavhasi; `coinIc` ix uchun ishlatilmaydi (CoinGecko'dan boshqa «XAU»/«EUR» tangasi chiqmasin).
- 623: Barcha forex juftliklari (48 ta: 7 asosiy, 21 kross, 20 ekzotik — TRY, ZAR, MXN, SGD, HKD, NOK, SEK, DKK, PLN, CNH, CZK, HUF, ILS, INR, KZT, UZS). Server `idx.FX` (CODES ga qo'shilgan), Yahoo `<JUFT>=X`, USD asosli bo'lsa zaxira `<VALYUTA>=X`. Ilova `FXP` (server bilan bir xil ro'yxat), `FXN` valyuta nomlari, `FXU` lotin taxalluslari (evro, funt, iyena, som…) → `IXL`ga avtomatik. Qidiruvda yangi «Forex» tabi (metallar + barcha juftliklar); «Hammasi»da qidiruvsiz faqat `IXD` (indekslar, metallar, EURUSD/GBPUSD/USDJPY). Belgilar: `fxIc` — ikki bayroq doirasi (asos oldinda, kotirovka orqada), `fxFlag(c,x)` 24 valyuta bayrog'i soddalashtirilgan SVG; avvalgi qo'lda yozilgan EURUSD belgisi olib tashlandi.
- 624: Indeks/metall/forex grafiklarida footprint chiqmasdi (foydalanuvchi so'radi). Sabab: footprint, heatmap, TPO, Bubbles, Liq map, Delta candles, T&S, Icebergs va boshqa order flow — Binance kripto savdolaridan (`<SYM>USDT`); XAU/EURUSD uchun bunday ma'lumot yo'q, SPX'da esa Binance'dagi SPX6900 meme tangasining ma'lumoti chizilishi mumkin edi, oldingi tanganing footprint'i (`LW.fpD`) ham yangi grafikda qolib ketardi. Endi `alKey` ix uchun `{s, m:'ix'}` → `m!='crypto'` tekshiruvlari (T&S, icebergs, order book, walls, avto tahlil) o'zi o'tkazib yuboradi; 6 ta `*Need` funksiyasida `ofNa(k)` — keshlangan order flow ma'lumotini tozalaydi va bir marta xabar: «XAUUSD: footprint va order flow faqat kripto juftliklarda ishlaydi — bu bozorda xarid/sotuv savdolari ochiq emas». Oltin uchun haqiqiy order flow kerak bo'lsa — kripto birjadagi oltin tokenlari (PAXG, XAUT) yoki birjalardagi XAUUSDT perpetual (bor bo'lsa) orqali.
- 625: Oltin va kumushda footprint (egasi: «1-yo'lni boshla»). Taker buy faqat Binance shamlarida bor (relay `_xk`: Bybit/OKX/Bitget'da yo'q), shuning uchun Binance USDⓈ-M perpetual XAUUSDT/XAGUSDT: `_ix_of(code)` — relay `xex.syms()` Binance perpetual asoslarida bo'lsa juftlik (jurnalga bir marta «Order flow: Binance perpetual XAUUSDT — bor/yo'q»). Shunda `api_dfcandles` ix XAU/XAG grafigini shu perpetual'dan beradi (`x:bn:p`, hajm + tb — footprint kataklari shamlarga mos), watchlist narxi `_ix_last_of` (o'sha manba); yo'q bo'lsa — avvalgidek Yahoo va order flow o'chiq. `_sub_klines(..., mk)` relay orqali; footprint/deltabars/bubbles `ix=1` + `_of_mk`. Ilova: `ixOF()` (g.ex=='ix' va g.src 'x:bn:p'), `ofNa(k,sup,pf)` — fp/bb/db qo'llab-quvvatlanadi, hm/tpo/lq/T&S/aysberglar yo'q (xabar shuni aytadi); shamlar kelmaguncha xabar chiqmaydi. Narx XAUUSD spot'dan bir necha dollar farq qilishi mumkin (perpetual).
- 626: Telefon uchun foydalanish qo'llanmasi — ilova ichida sahifa (`guideOpen(k)`, `S.page.id='gd'`), 12 bo'lim (asosiy ekran, grafik, to'liq ekran, chizmalar, Long/Short, indikatorlar, ⋯ menyu, qidiruv, watchlist, birja va savdo, DIP/Earn, profil), uz/ru/en matnlari `GD`; har bo'limda haqiqiy ilova ko'rinishidagi rasm `landing/gd_<k>.webp` (soxta ma'lumot bilan Playwright'da olingan, 500 px, jami ~250 KB, lazy) va raqamli qadamlar; tepada bo'limlarga o'tish chiplari (`gdGo`). Kirish joylari: profil «📖 Qo'llanma», grafik ⋯ menyusi (to'liq ekrandan chiqib «To'liq ekran» bo'limiga), bosh sahifada karta (ochilguncha yoki ✕ bosilguncha, `tc_gd`), `startapp=guide` / `?guide=1`. UI o'zgarsa rasmlarni qayta olish kerak.
- 627: «Bosh ekranga qo'shish» video qo'llanmasi — `landing/hs_{uz,ru,en}.mp4` (1080×1920, 44.5 s, ovozsiz, ~2 MB) + muqova `hs_{til}.jpg`. Manba — scratchpad `hv/hv.html` (`render(t)`, `LANG`; sahnalar: sarlavha → 1-usul Telegram: Profil → «Bosh ekranga qo'shish» → Telegram oynasi «Qo'shish» → telefon ekranida belgi → bosilsa ilova ochiladi → 2-usul iPhone Safari: tradecontroller.app/web → Ulashish → «Bosh ekranga qo'shish» → «Qo'shish» → belgi → to'liq ekran → yakun), ilova ekranlari haqiqiy (Playwright, 390×844 @2x, har til), telefon ekrani/Telegram oynasi/Safari menyulari chizilgan; kadrlar Playwright 25 fps → ffmpeg libx264 crf 21. Ilovada: `hsVideo()`/`hsVid()` — qo'llanma sahifasi tepasida, profilda «▶ Qanday qo'shiladi — video», brauzerdagi o'rnatish oynasida (`hsAdd`).
- 628: Bosh ekran yorlig'idan ochilganda Telegram ilovani darhol to'liq ekranda ochadi va «Orqaga» tugmasini ko'rsatmaydi — ilovaning o'z ‹ tugmalari esa `tgb` sababli yashirin edi (foydalanuvchi: «yuqoridagi qaytish tugmasi yo'qolib qoldi»). Endi `bkSync()`: `tg.isFullscreen` va to'liq ekranni ilova o'zi so'ramagan (`!LW.tgfs`) bo'lsa `html.ownbk` — sahifalardagi ‹ (`.ghd>.bk`) ko'rinadi, telefonda to'liq ekran grafikda chap tepada ‹ (`.fsbk` → `navBack()`, grafik 54 px pastga). Init, `fullscreenChanged` va `lwFs` da yangilanadi.
- 629: Sayt (tradecontroller.app) — «Telefon ekraniga qo'shing» bo'limi `#phone` (#desktop va #how orasida, menyuda «Telefon»): matn + 3 usul (Telegram: Profil → «Bosh ekranga qo'shish»; iPhone Safari: Ulashish → «Bosh ekranga qo'shish»; Android Chrome: ⋮ → «Ilovani o'rnatish»), tugmalar «Telegram'da ochish» / «Web versiya», o'ngda vertikal video `hs_{til}.mp4` (`hsSet()` — sayt tili o'zgarganda manba va muqova almashadi, `vgSet` bilan birga chaqiriladi). ru/en matnlari `D` lug'atida.
- 630: 628 yetarli bo'lmadi (foydalanuvchi: «yo'qku haliyam» — bosh ekran yorlig'idan ochilganda to'liq ekran grafikda «Orqaga» yo'q). Ilova to'liq ekranni o'zi so'raganda ham (`LW.tgfs=1`) Telegram bu rejimda BackButton'ni ko'rsatmas ekan. Endi telefonda to'liq ekran grafikning pastki chap paneli boshida doim ‹ (`.fmbk` → `navBack()`, ajratuvchi chiziq bilan; panel `max-width:66%`); 628 dagi tepadagi `.fsbk` ishlatilmaydi. Sahifalardagi ‹ (`ownbk`) — `tg.isFullscreen` bo'lsa har doim (tgfs shartisiz).
- 631: Kompyuterda (foydalanuvchi rasmi: CCUSDT, pastki panelda Binance LONG) grafik MEXC'dagi «CC»dan (0.056), pozitsiya chiziqlari (kirish 0.07182, TP, LIQ) esa Binance futures CCUSDT'dan — boshqa tanga, chiziqlar shamlarga mos kelmasdi. 620 faqat pozitsiya sahifasini (g.cx) tuzatgan edi; oddiy grafik + pastki panel (596, `chCx`) qolgan. Endi `chCxReq(g)`: g.ch (ex tanlanmagan) va pastki panel birjasida shu juftlikda pozitsiya yoki order bo'lsa — shamlar o'sha birja fyuchersidan (`mk=fut`, `ex`); `cKey` ham shunga mos; pozitsiyalar kelgach (`bpLoad` → `chCxChk`) manba o'zgargan bo'lsa grafik qayta yuklanadi. Watchlist'da birja tanlangan qator (masalan «CC.P@bn») — avvalgidek o'z manbasidan.
- 632: Grafik ba'zan butunlay bo'sh qolardi (foydalanuvchi rasmi: CCUSDT, faqat pozitsiya yorliqlari tepada, narx eski manbadan). Sabablar: 631 `chCxChk` manba almashganda `g.c=null` qilib qayta yuklardi; `termLoad` inc javobida manba o'zgarsa ham shamlarni o'chirardi; bo'sh javob (`c:[]`, relay/manba vaqtincha javob bermasa) mavjud shamlar o'rniga yozilardi; xato (`catch`) — jim, qayta urinishsiz. Endi: `chCxChk` — `termReq(g,0,0)` to'liq yuklab, faqat shamlar kelsa almashtiradi, bo'sh/xato bo'lsa `g.cxNo` (shu sahifada oddiy manbada qoladi); inc'da manba o'zgarsa `termFull` (eski shamlar yangisi kelguncha turadi); `termLoad` bo'sh javobda shamlarni saqlaydi va 3 martagacha qayta urinadi (1.2/2.4/3.6 s), chCx manbasi bo'sh bo'lsa oddiy manbaga qaytadi; xatoda ham 3 marta qayta urinish (`g.cErr`).
- 633: Kompyuterda grafik hali ham ikki birja narxini aralashtirardi (foydalanuvchi: CCUSDT tarixi MEXC «CC» 0.055, jonli oxirgi narx va OHLC Binance futures 0.069; «Birja tanlandimi ma'lumot o'sha birjadan olinsin»). Sabab: jonli yangilanish (`lvTick`) manbani faqat ikkalasi ham ma'lum bo'lsa tekshirardi (`d.src&&g.src`), 631 esa `g.src=null` qilardi → Binance shamlari MEXC tarixiga qo'shilib ketdi. Endi: (1) `lvTick` — `d.src` va `g.src` aniq teng bo'lmasa hech narsa qo'shilmaydi, `termFull` bilan to'liq qayta yuklanadi; (2) `chCxReq` — pastki panelda birja tanlangan bo'lsa (bpOn), oddiy grafik (g.ch, birja ko'rsatilmagan) boshidanoq o'sha birjadan: `xsList` (relay xsyms) bo'yicha perpetual bo'lsa fyuchers, bo'lmasa spot, ro'yxatda yo'q bo'lsa — oddiy manba; ro'yxat kelmaguncha faqat pozitsiya/order bo'lsa fyuchers (631). Birja almashtirilganda (`BP.ex=...`) va ro'yxat kelganda `chCxChk`. Sarlavhada manba yorlig'i «BINANCE · PERP/SPOT».
- 634: Qidiruvda CCUSDT.P (Binance) yo'q edi, holbuki foydalanuvchida Binance futures CCUSDT pozitsiyasi bor. Relay `_xsyms` Binance perpetual ro'yxatini `contractType == 'PERPETUAL'` bilan cheklardi — boshqa turdagi kontraktlar (yangi listinglar, TradFi XAUUSDT/XAGUSDT) tushib qolardi. Endi contractType tekshirilmaydi (muddatli kontraktlar `symbol == asos+USDT` sharti bilan baribir chiqmaydi); jurnalga «xsyms Binance: spot N, perpetual M (CC: …, XAU: …)». Ilova keshi kaliti `tc_xs` → `tc_xs2` (eski 6 soatlik ro'yxat ishlatilmasin). 634b: haqiqiy sabab — relay jurnali «Binance: spot 539, perpetual 0»: relay qayta ishga tushganda fapi so'rovi `BnBusy` (og'irlik cheklovi) bilan qaytgan va bo'sh ro'yxat 6 soatga keshlangan (Binance fyuchers qidiruvda umuman yo'q edi). Endi: `_xsyms.js` BnBusy'da cheklov tugashini kutib (≤65 s) bir marta qayta urinadi; ro'yxatning bo'sh qismi eskisi bilan to'ldiriladi; Binance perpetual bo'sh bo'lsa kesh 2 daqiqa (relay va `xex.syms`); ilova `tc_xs2`ga faqat Binance perpetual ro'yxati bor bo'lsa yozadi. 634c: 634 dan keyingi qisqa oraliqda chala ro'yxat `tc_xs2`ga yozilib qolgan edi (foydalanuvchida CCUSDT.P baribir yo'q) — kalit `tc_xs3`, o'qishda Binance perpetual'siz ro'yxat e'tiborsiz.
- 635: Foydalanuvchi: «Nega jurnalda CCUSDT, CCUSDT.P emas — balki muammo shu yerda?» — ha: pastki paneldagi pozitsiya/order qatorini bosish `wlGo(s)` qilardi (birjasiz, bozorsiz «CC» → standart manba MEXC — boshqa tanga). Endi birja hisobi qatorlarida `data-mk` (pozitsiya — `fut`, order — `x.mk`), yozuv «CCUSDT.P»; bosilganda `wlGo(s, mk, birja kodi)` (Binance→bn …). `chCx` endi ko'rinishda (g.view) ham ishlaydi, faqat ko'rinish o'sha birjaning fyuchersi bo'lsa (`g.mk=='fut' && g.ex==kod`) — boshqa birja/spot grafigida pozitsiya chiziqlari chizilmaydi.
- 636: Oldini olish rejasi (egasi: «1 2 3 4 6 7»). (1) Yagona juftlik identifikatori: kuzatuv ro'yxati narxlari endi KALIT bo'yicha (`api_tickers` `keys` → `res.k`; «CC.P@bn» — Binance perp narxi relay `xt` orqali, «BTC@by» — Bybit spot; eski «BTC» — MEXC spot), birja ko'rsatilgan kalitga boshqa birja narxi qo'yilmaydi (`wlPx`); grafikdagi juftlik narxi grafik shamlaridan (`ownTick`); qidiruv, Watchlist sahifasi (`wpRow`, `WP.PK`), kompyuter yon ro'yxati (desk `sbB`/`sbL`, bosilganda `?sym=CC.P@by` → `wlGo` o'sha birja/bozor). Sarlavhada grafik manbasi `srcLbl(g)` (g.src: binance → BINANCE · SPOT, exchange → MEXC · SPOT, futures → MEXC · PERP, x:bn:p → BINANCE · PERP). Footprint/delta/bubbles `src:g.src` yuboradi; server `_of_mk`: x:bn:p → relay perp, Binance/idx → avvalgidek, boshqa birja → `err:'na'` (ilova `ofSrcNa` — ma'lumot tozalanadi, bir marta xabar). (2) Jim o'tish yo'q: chCx manbasi bo'sh bo'lsa boshqa manbaga o'tishda xabar chiqadi. (3) Pozitsiya chiziqlari `chCxL`: grafik manbasi o'sha birja (`srcEx(g.src)`) va oxirgi narx pozitsiya mark narxidan ≤2% (`pxOk`, cx sahifalarida ham) — aks holda chiziqlar chizilmaydi + bir marta ogohlantirish. (4) Kesh: IDB `cSave` faqat `g.src` bor va `cOk` (tartibli, musbat narx) bo'lsa, o'qishda ham tekshiriladi; server `_CANDLES` (live), `_DB_C`, `_FP_C` bo'sh natijani keshlamaydi. Relay `_xt` (bn 30 s, boshqalar 15 s kesh, bo'sh keshlanmaydi), `xex.tickers` (10 s). (6) Staging: `web.py` `STAGING=1` da dom_bg/oai/cex_hist/wall/oai_track/cex_reseal/usdt_scan/notify fon ishlari ishga tushmaydi; `webapp.self_check` (prod'da ham) — 40 s dan keyin `SELFCHECK …` log qatorlari. (7) Reliz tartibi — fayl boshida. 636b: prod'dagi birinchi SELFCHECK — bn/by/okx/bg perp+spot narx va shamlar mos (farq ≤0.24%), Binance perp ro'yxati 776, CC.P bor; faqat «bn spot» 0 sham — tekshiruv relay xk orqali so'ragan, holbuki Binance spot grafigi to'g'ridan-to'g'ri (src binance); tekshiruv shu yo'lga o'tkazildi. Relay `_xk` bn spot so'rovida endi bo'sh qaytaradi (avval perpetual shamlarini qaytarardi — spot deb noto'g'ri belgilanish xavfi).
- 637: Soxta «TP ishladi — CCUSDT LONG yopildi» (19:20) va 12 daqiqadan keyin «yangi pozitsiya — CCUSDT LONG 5,683 @ 0.07182» (19:32) xabarlari. Sabab (relay logi 14:20 UTC): Binance relay IP'si (208.77.246.242) limiti 2400/daq oshdi (-1003); `cex.snapshot` pozitsiyalar xatosida jim `pos=[]` qaytarardi → `notify` «pozitsiya yopildi» (why=tp — upnl/ordersiz), keyingi muvaffaqiyatli o'qishda «yangi». Tuzatish: `snapshot` `pos_err`/`fut_err` belgisi; `bn_pos` ro'yxat bo'lmagan javobda xato; `notify._cex_tick` `pos_err` bo'lsa holatni yangilamaydi (hech qanday xabar yo'q); `webapp` hisob keshi `pos_err`/`fut_err` da oldingi pozitsiya/fyuchers balansini ko'rsatadi; `cex.RATE_HOOK` — hisob so'rovi -1003/-1015 olsa relay ochiq Binance so'rovlarini (`_BN`) 61 s to'xtatadi.
- 638: Binance USDⓈ-M user data stream (WebSocket). Sabab: relay IP limiti (2400/daq) — har hisob uchun har 2 daqiqada `notify` (snapshot: fapi account+positionRisk; fut_open: openOrders ~40 + openAlgoOrders; spot_open) va ochiq birja sahifasida ilova har 15 s `cexLoad(1)`+`cxOrders` (~200/daq bir foydalanuvchiga). Endi `cex._BnStream` (relay'da): listenKey (POST, 30 daqiqada PUT), `wss://fstream.binance.com/ws/<lk>` (`BN_WS`); pozitsiya+ochiq orderlar REST bilan faqat ulanishda, oqim hodisasida (ACCOUNT_UPDATE/ORDER_TRADE_UPDATE/ALGO_UPDATE…, 2 s kechiktirib), o'z savdo amalidan keyin (fut_order/close/cancel/tpsl/modify) va 20 daqiqada; uzilsa `ok=False` (notify o'tkazib yuboradi — soxta xabar yo'q), qayta ulanadi (2→120 s). Mark/PnL — `premiumIndex` (barcha juftliklar, 5 s kesh, `_us_marked`). Yangi oqimlar daqiqasiga ≤30 (`_US_NEW`, qayta ishga tushganda hammasi birdan ochilmasin); 15 daqiqa so'ralmasa yopiladi; fyuchers ruxsati yo'q kalit — `nofut`, eski yo'l. Relay `/ustate` (+`spot:1` — spot balanslar); `notify._cex_tick` Binance uchun ustate, spot ochiq orderlar faqat spot order bor bo'lsa yoki 10 daqiqada. `cex.snapshot` (binance) pozitsiyalarni, `trade fut_open` orderlarni oqimdan oladi (tayyor bo'lsa; aks holda oqimni fonda ochadi). `bn_fut_open` oddiy orderlar xatosida endi xato (avval jim []); `bn_pos` `FAPI` o'zgaruvchisi. Lokal test: soxta Binance (REST+WS) — 1-so'rov REST, keyingilari REST'siz, hodisa → yangilanish, uzilish → ok=False, qayta ulanish; notify: uzilishda xabar yo'q, haqiqiy yopilishda «closed».
- 639: (D) Monitoring: `monitor.py` — `Counter` log handler (WARNING+ va naqshlar: -1003, BnBusy, oqim uzildi, pozitsiyalar o'qilmadi, SELFCHECK xato) web va relay'da; relay `/stats` (token bilan) hisoblagichni beradi; web `monitor.loop` har 15 daqiqada yig'adi, admin'ga (ADMIN_IDS[0]) hisobot 30 daqiqada ko'pi bilan bitta (SELFCHECK xato — darhol, ovozli); STAGING=1 da yuborilmaydi. (B) Eski «BTC» kalitining narxi endi grafik bilan BIR qoidada (`api_tickers`: Binance spot, MEXC'dan 1.5% dan ko'p farq qilsa — MEXC; `res.src[k]`), ro'yxatda o'sha birja logosi (`wlExB` + `LW.wlsrc`); aniq «BTC@mx» — faqat MEXC.
- 640: (C) Avtomatik testlar: `tests/run.sh` (1 Python sintaksis, 2 JS sintaksis `tests/jscheck.py`, 3 `tests/test_backend.py` — soxta Binance REST+WS: oqim holati, REST'siz takroriy so'rov, hodisa → yangilanish, uzilish → ok=False, qayta ulanish; notify: uzilishda va pos_err da soxta xabar yo'q, 4 `tests/smoke.js` — `tests/build_page.py` server kabi yig'gan sahifa (mobil iPhone 13 + kompyuter desk, soxta API): grafik manbasi va sarlavha yorlig'i, birja tanlanganda so'rov o'sha birjaga, pozitsiya chiziqlari (mos/2%/boshqa birja), kuzatuv ro'yxati kalit narxlari (boshqa birja narxi qo'yilmaydi, eski «BTC» server qoidasi), kesh `cOk`, order flow «na», JS xatolari yo'q, desk yon ro'yxat yorlig'i). 17+8 tekshiruv — hammasi o'tdi.
- 641: Prod logi (638–640 deploydan keyin): relay'da -1003 yo'q, oqimlar ochilmoqda. Topilgan ildiz xato: jonli yangilanish (`live`, har 2 s) serverda `src` ni e'tiborsiz qoldirardi (`src = _src(body) if before`) — har so'rovda Binance → MEXC spot → MEXC fyuchers zanjiri aylanardi (NAS100USDT: har 2 s «MEXC 400» ogohlantirishi, ortiqcha yuk; jonli sham boshqa manbadan kelib grafikni qayta yuklatardi). Endi `live` da ham `_src(body)` (dfcandles va signal shamlari). Kompyuter tabi juftlikni to'liq kalit bilan saqlaydi (`deskPost` → `wlKey(view,mk,ex)`; desk `sbL` ix — faqat nom); eski birjasiz tab IXL'dagi kod bo'lsa — indeks sifatida ochiladi.
- 642: Egasi: «boshqa platformalar nomi ishlatilmasligi kerak» (sayt rasmi: «75+ asbob — TradingView'dan qolishmaydi»). landing: sarlavha → «75+ asbob — professional darajada» (ru «профессионального уровня», en «professional grade»), «…TradingView'ga o'xshash qulaylik» → «barchasi bitta qulay oynada», «Nima uchun yaratilgan» — «grafik dasturi», meta keywords'dan TradingView olib tashlandi; ilova «Bloklar (ATAS)» → «Bloklar». `tests/brand_check.py` qo'shildi.
- 643: Egasi: «PC'da yozuv va grafik yonma-yon — mobilda ham shriftlarni kichiklashtirib yonma-yon qilaylik». landing hero: ≤1000px da ham `.hero-grid` ikki ustun (1.05fr 1fr); ≤640px — h1 19–26px, lead 10.5px, tugmalar ustma-ust kichik (11px), grafik kartasi 232px (nuqtalar va faol bo'lmagan TF yashirin, darajalar 7.5px), «Natija» — kartaning yuqori o'ng burchagida, «Narx alerti» — pastda to'liq kenglikda. iPhone SE/13 (uz/ru/en) — tugma matni sig'adi.
- 644: Egasi: «hero yozuvlarini o'zgartirish kerak — faqat PC uchun emas, mobil ham ishlaydi». Sarlavha: «Professional savdo terminali — har qanday qurilmada.» (ru «Профессиональный торговый терминал — на любом устройстве.», en «A professional trading terminal — on any device.»); lead oxiri: «— kompyuterda, telefonda va brauzerda bitta akkaunt bilan.» (ru/en mos); SEO tavsifi (`_SEO`, webapp.py): «Kompyuter (Windows, macOS), telefon va brauzer uchun…». Kompyuterda hero h1 clamp(42px,5.6vw,78px) (uzun sarlavha tugmalarni pastga surmasin).
- 645: Egasi (boshqa sayt namunasi rasmi): «shriftlar mos emas — shunday shriftda; so'zlarni qisqartirish; grafik detallari ko'rinishi uchun kattaroq kvadrat». landing shrifti Inter → Plus Jakarta Sans (Google Fonts, 400–800; lotin/kirill), hero h1 800, letter-spacing −.04em. Sarlavha: «Professional savdo terminali.» (ru «Торговый терминал для профи.», en «Professional trading terminal.»), lead: «Grafik, birjalar va signallar — bitta ilovada. Kompyuter, telefon va brauzerda.» (ru/en mos). Telefonda grid .9fr 1.1fr, grafik kartasi kvadrat (aspect-ratio 1), «Narx alerti» karta ostida. Sarlavha ustunga sig'masa — JS avtomatik kichraytiradi (ResizeObserver + MutationObserver, ≥14px).
- 646: Egasi: «mobilda va webda ochilganda birinchi watchlist ochilsin, botda odatdagidek». `wlFirst(q,sp)`: telefon ko'rinishi (`!dw()`), EMB/MCF emas, havolada tab/sym/g/df/ref va start parametri yo'q bo'lsa — DESK (brauzer /web, /app?desk=1, PWA start_url) yoki PWA standalone yoki `TGFS0` (Telegram bosh ekran yorlig'i: ishga tushishda to'liq ekran — `#tgWebAppFullscreen` yoki `isFullscreen`) → `wlPage()`. Botdan oddiy ochilganda o'zgarmaydi. smoke testlarida 4 holat.
- 647: Foydalanuvchi rasmi: USDT.D tanlansa «USDTDUSDT» bo'sh kripto grafik. Sabab: Watchlist sahifasi `wpGo` — `chTerm(base)` dan keyin 60 ms o'tib `wlGo(s,mk,ex)`; grafik (LW.g) hali tayyor bo'lmasa `wlGo` jim qaytardi va indeks/birja tanlovi yo'qolardi (sekin telefon/web). Endi `wlGoReady` — LW.g===S.page bo'lguncha 100 ms dan kutadi (≤6 s). smoke testi qo'shildi.
- 648: Foydalanuvchi rasmi: Savdo → Spot ostida «Pozitsiyalar (1)» (CCUSDT futures). `tvView` pastki yorliqlari bozorga qarab: Spot — «Ochiq orderlar» + «Aktivlar»; Futures (va Dip Funded) — «Pozitsiyalar» + «Ochiq orderlar»; bozor almashganda (`T.tabK`) o'sha bozorning birinchi yorlig'i (Futures — pozitsiyalar). smoke testi.
- 649: Aksiyalar: relay logi `trade stk_hold rad: -1102 Mandatory parameter 'startTime|endTime'` — `/sapi/v1/equity/trade/history` endi ikkalasini talab qiladi (rasmiy hujjat topilmadi; jamoat PR'i: ikkalasi majburiy, oraliq chegarasi kuzatilmagan). `stk_hold` startTime=2024-01-01, endTime=hozir. Ilova portfel xatosida bo'sh portfel ko'rsatardi.
- 650: Foydalanuvchi rasmi: «Aksiya tanlash» — «coin» qidiruvida «—». `stk_list` endi [tiker, fr, bStock, nom] (exchangeInfo name/companyName yoki token assetName), holat filtri hammasini olib tashlasa — butun ro'yxat; relay logida «Aksiyalar ro'yxati: exchangeInfo N, savdoda M, tokenlar K, holatlar …» (COIN yo'qligi yoki ro'yxat bo'shligini aniqlash uchun). Ilova qidiruvi tiker boshi yoki nom ichida; bo'sh natijada aniq xabar (topilmadi / ro'yxat bo'sh).
- 650 natijasi (prod logi): «exchangeInfo 7963, savdoda 7934, tokenlar 125, holatlar ['BUY_SELL','NONE','OFFMARKET']» — eski `_stk_ok` «BUY_SELL»ni tanimay hammasini chiqarardi (tanlash oynasi bo'sh edi). Egasi tasdiqladi: «aksiyalar chiqdi».
- 651: Aksiya logotiplari: `/stkx/{SYM}` (`stock_logo`) — financialmodelingprep image-stock, zaxira parqet; xotira + db «simg:» kesh (topilmasa 7 kun «none»); ilova `stkIc` → rasm (oq fon), xato bo'lsa `stkIc0` (harfli belgi, `S.skBad`). Sandbox'dan manbalarga ulanib bo'lmadi — prod logida «Aksiya logotipi topilmadi» bo'lsa manbani almashtirish kerak.
- 652: USDT.D hali ham «USDTDUSDT» (647 yordam bermadi). Prod logi: telefon har 2–3 s `USDTDUSDT` kripto so'ragan (MEXC/Binance 400). Asl sabab: `LW.g` faqat birinchi shamlar kelib grafik chizilganda o'rnatiladi; mavjud bo'lmagan kripto juftlikda sham kelmaydi → `wlGo` (LW.g talab qilardi) va 647 `wlGoReady` (LW.g===S.page kutardi) hech qachon bajarilmasdi. Endi `wlGo` LW.g yo'q bo'lsa ochiq term sahifasida (S.page) ishlaydi; `wlGoReady` darhol. Eskirgan javob himoyasi: `termVk(g)` (view|mk|ex|ch) — `termLoad`/`termFull` javobi so'rovdan keyin juftlik/birja almashgan bo'lsa tashlanadi (kripto shamlari indeks grafigiga qo'shilmasin). smoke: soxta server kripto USDTD uchun bo'sh qaytaradi; eski kodda test XATO, yangisida ok (647 testi xatoni ushlamagan edi — kripto uchun ham sham qaytarardi).
- 653: Egasi: USDT.D «chiqdi lekin xato ko'rsatyapti» (rasm: zinapoya, soyasiz shamlar). Sabab: CMC 1h TF uchun soatiga 1 nuqta → har sham faqat «oldingi → yangi». Endi `_CMC_FINE` (1h/2h→5m, 4h/1d→1h, 1w/1M→1d): yaqin davr mayda oraliqdan (CMC ≤2000 nuqta), eski qism TF oralig'idan (`_cmc_pts`, TOTAL/BTC.D/USDT.D uchun umumiy); `_cmc_global/_cmc_usdt` `iv` parametri. Soxta CMC bilan tekshirildi: 300 sham, yangilarida soyalar, tartib to'g'ri. Qiymatning o'zini (masalan 9.93%) boshqa manba bilan solishtirib bo'lmadi (sandbox'dan CMC yopiq).
- 654: Egasi: «aynan brauzerda ochish ishlamayapti». Server sog' (6 soatda 60k so'rov, 5xx yo'q). Topilgan sabab: `deskLogin` tugmasi avval `op:start` so'rardi, keyin `deskOpen(url)` — iPhone Safari foydalanuvchi bosishidan keyin kechikkan `window.open`ni bloklaydi → `extOpen` sahifani t.me'ga almashtirardi → kutayotgan (poll) sahifa yo'qolardi, kirish tugamasdi. Prod logida ham PC'da 76 s poll — tasdiq kelmagan. Endi: kod sahifa ochilganda oldindan (`pre`, 10 daqiqada yangilanadi), bosishda `window.open` darhol (bloklansa `<a target=_blank>`), sahifa joyida poll qiladi; `visibilitychange`/`focus` da darhol tekshiruv; kod yo'q bo'lsa sahifa almashmaydi — bosiladigan havola. smoke testi (Chromium kechikkan oynani bloklamaydi — iPhone holatini to'liq qayta hosil qilmaydi).
- 655: Egasi: Binance futures pozitsiya sahifasida (g.cx) USDT.D tanlansa Binance «USDTDUSDT» ochilardi. Sabab: `wlGo` cx tarmog'i har qanday tanlovni `cxSym(s+'USDT')` ga yuborardi. Endi indeks (ix yoki IXL), boshqa birja yoki spot tanlansa — `navPush` + `chTerm` + `wlGoReady` (oddiy grafik); faqat shu birjaning futures juftligi pozitsiya sahifasida almashadi. Kompyuter (desk solo, `?sym=…@ix`) `qg` ham LW.g emas, `S.page` (term) ni kutadi. smoke: 3 test (cx USDT.D, cx ETH.P@bn, desk iframe) — eski kodda XATO.
- 656: Watchlist «SPX@ix» MEXC'dagi SPX6900 tangasi narxini ko'rsatardi: `api_tickers` ix guruhi `out.get(b0)` (MEXC asosiy narx) bilan boshlanardi, klientda `wlPx` ham MEXC asosiga qaytardi. Endi ix — faqat indeks manbalari (`idx.last`); `wlPx` ix/boshqa birja kalitlari uchun MEXC zaxirasini olmaydi. backend `tickers_test` + smoke.
- 657: Web kirish (`deskLogin`) — oldindan olingan kod 15 daqiqada eskirardi, ochiq sahifada yangilanmasdi → «kirish ishlamayapti». Endi ko'rinib turgan sahifada 3 daqiqadan eski kod yangilanadi (`fresh`, 30 s tekshiruv + `visibilitychange`), yashirin sahifada so'rov yo'q; kutish 14.5 daqiqadan oshsa «Kod eskirdi…» xabari (uz/ru/en). smoke `p.clock` testi.
- 658: notify `_cex_tick` Binance: relay `ustate` spot qismini har tsiklda so'ramaydi (faqat spot order bor bo'lsa yoki 10 daqiqada bir); spot o'qilmasa avvalgi spot orderlar saqlanadi (yolg'on «TP o'chirildi» xabari yo'q); oqim 10 daqiqadan ko'p ishlamasa bir marta WARNING va REST snapshot yo'liga o'tiladi (`US_BAD`/`US_WARN`). backend `notify2_test` (3 tekshiruv).
- 659: Aksiya logotiplari `/stkx/{s}`: vaqtinchalik xato (timeout, 5xx, 429) endi «logo yo'q» deb bazaga yozilmasdi-yu, keshda abadiy qolmasin — `_SimgTemp`, kesh yo'q; bazaga faqat topilgan logolar (eski «none:» yozuvlar e'tiborsiz); topilmaganlar faqat xotirada (`_SIMG`, >3000 da tozalanadi); yangi belgilar uchun tashqi so'rov 10 daqiqada ≤150 (`_SIMG_NEW`). backend `logo_test`.
- 660: Monitoring: `ADMIN_IDS` bo'sh bo'lsa tsikl ishga tushmaydi; hisobot yuborilmasa yig'ilgan xatolar 200 tadan oshmaydi (`monitor.cap`, eng ko'plari qoladi). Yangi `tests/test_units.py` (run.sh'da): 641 jonli shamlar grafik manbasidan, 649 savdo tarixi startTime/endTime, 650 `_stk_ok` va `stk_list` zaxirasi, 653 USDT.D 1h soyalari (soxta CMC) — har biri tuzatish olib tashlanganda XATO beradi (tekshirildi). Bular «oxirgi 3 kun xatolari» ko'rigidan (655–660).
- 661: Egasi: «grafik, footprint, bubbles juda sekin, ba'zilarida umuman ochilmayapti». Prod: footprint/bubbles so'rovi 13-dekabrdan har safar 2.7–4.6 s (oldin keshdan 0.3 s), grafik shamlari (dfcandles) 0.1–0.7 s — server CPU/xotira bo'sh. Sabab: `_sub_klines` 1h grafikda ~4000 ta 1m shamni Binance'dan 4 sahifada KETMA-KET olardi, footprint/bubbles/delta har biri alohida, kesh 20 s — har yangilanishda hammasi qaytadan. Endi umumiy kesh `_SK` (sym, tf, manba): yopilgan shamlar saqlanadi, keyingi so'rovda faqat oxirgi (yopilmagan) qism 1 sahifa; birinchi yuklash sahifalari parallel (≤5); bir kalitga parallel so'rovlar `_SK_L` qulfi bilan birlashadi; bo'sh/xato sahifa bo'lsa keshga yozilmaydi; ≤80 kalit, ≤9000 sham. test_units: parallel (4 sahifa ~0.3 s), keyingi so'rov 1 sahifa, 3 bir vaqtdagi so'rov ≤6 sahifa — eski kodda XATO.
- 662b: notify `need_sp`: `SPOT_AT.get(key, 0)` — monotonic konteyner yoqilgandan sanaladi (test muhitida 298 s), server qayta ishga tushgach 10 daqiqa spot o'qilmasdi; endi kalit yo'q bo'lsa darhol. backend notify2_test shu sababli yiqildi (vaqtga bog'liq) — topildi.
- 662: Monitoring hisobotidan (30 daq). (1) relay `BnBusy` 33 ta: fon so'rovlari (top-100 DOM yozuvi — lite, heatmap `_hm_snap`) va foydalanuvchi so'rovlari bitta 60% og'irlik chegarasida edi — fon limitni yeb, har daqiqa oxirida/har 5 daqiqada foydalanuvchining order book/narx so'rovlari rad etilardi. Endi `bn_get(bg=)`: fon 40% da daqiqa oxirigacha kutadi (`_BN[k]["bg"]`), foydalanuvchi 85% gacha; web `_depth_fetch(bg=True)` relay'ga `depthw` davri oxiriga «|bg» qo'shadi (eski relay e'tiborsiz qoldiradi). (2) MEXC «ma'lumot yo'q» shovqini (ICNT, XAU, GOLD…) — ish stoli tablari har 2 s da Binance/MEXC spotdan bo'sh javob kutib, keyin fyuchersga o'tardi: `tracker._MISS` — bo'sh qaytgan manba (keyingisi ishlagan bo'lsa) shu juftlik/TF uchun 10 daqiqa so'ralmaydi (`only` bilan so'rovlarga ta'sir yo'q). (3) «Pozitsiyalar o'qilmadi» 16 ta — bitta foydalanuvchining MEXC kalitida fyuchers o'qish ruxsati yo'q; `_mx_fut` «read access»/«permission» xabarini endi `perm` deb tasniflaydi (avval `api` → pos_err + monitoring). Ilovada bu holat uchun alohida xabar hali yo'q. test_units: 3+1+1 tekshiruv, eski kodda XATO.
- 663: Egasi: «Avto tahlil natijalarini tekshir». Natijalar (`oai_track`) faqat bazada va xotiradagi `_OAI_ST` da — logda yo'q, Railway agenti SQL ishga tushira olmaydi, sandbox'dan baza/sayt yopiq → tekshirib bo'lmadi (tsiklda xato logi ham yo'q). Endi `oai_report(rows)` — 30 kunlik natija 6 soatda bir (`_OAI_LOG`) INFO logga: jami, TF, yo'nalish, natija turi (tp/sl/exp), ball, zona turi va kontekst (top 15), coin (top 12) — har biri n / winrate / o'rtacha R / jami R. `db.oai_track_closed` endi `score` ham qaytaradi. Relizdan keyin birinchi tsiklda (≈5 daq) logda «AVTO TAHLIL 30 kun». test_units.
- 664: Egasi: «menga keladigan avto tahlilni to'xtat». Obunalar (`oai_subs`, coin bo'yicha ≤10) bazada — sandbox'dan o'chirib bo'lmadi, xabarda o'chirish yo'li yo'q edi (faqat ilovada har coin alohida). Endi bot `/aistop` (`/aioff`) — foydalanuvchining barcha obunalarini o'chiradi (`db.oai_sub_del_all`), javob `oai.stopped` (uz/ru/en, coin soni); har avto tahlil signali oxirida «O'chirish: /aistop» (`_OAIT[..]["off"]`). test_units (bot.py AST bilan — telethon/pyaes sandbox'da o'rnatilmaydi).
- 665: Relizdan keyingi monitoring: relay `BnBusy` 222/130 (30 daq), har 5 daqiqada ~15 s portlash — Binance bani yo'q (429/418/-1003 logi yo'q), bizning himoya. Vaqti avto tahlil kuzatuvi tsikliga (`oai_track_loop`, ~20 coin × 3 TF, OI/LS/funding) mos — u foydalanuvchi so'rovi sifatida limitni to'ldirib rad etilardi (signal tasodifan OI/funding kontekstisiz). Endi `oai_run(bg=)` → `_of_get(bg=)` → relay davr «1h|bg» → `bn_get(bg=True)`; fon so'rovi rad etilsa limit oynasi tugaguncha (≤65 s) kutib bir marta qayta (kontekst yo'qolmasin), web relay timeout bg uchun 90 s. Relay log endi `mkt xato: BnBusy <spot|fut> (<kind>)` — manbani aniqlash uchun. GOLDUSDT (hech bir manbada yo'q) har 2 s da 3 manba × ogohlantirish: `tracker._MISS[("*", pair, tf, market)]` — hammasi bo'sh bo'lsa 2 daqiqa so'ralmaydi. test_units 4 ta.
- 665b: Hisobotdagi GOLDXAUTUSDT 126 ta — ish stoli tabi `sym=GOLDXAUT@mx` (MEXC'da bunday nom yo'q, grafik bo'sh). Ilova bo'sh grafikda qayta urinish taymerlarini to'plardi: har urinish yangi `setTimeout(termLoad, 10000)`, 15 s lik `setInterval` ham har safar yangi zanjir ochardi → 10 daqiqada sekundiga bir necha `dfcandles` (prod logida bir soniyada ~10 ta). Endi `termRetry(g,tf,ms,emp)` — bitta taymer `g.cRT` (clearTimeout), 9+ bo'sh javobdan keyin 30 s; 15 s lik yangilanish `g.cRT` kutilayotganda chaqirilmaydi. Server `api_dfcandles`: bo'sh javob kalit bo'yicha 8 s keshlanadi (`_CEMP`) — manbaga va logga qayta bormaydi. smoke (soxta soat, 10 daqiqa): yangi kod 25 so'rov; eski kodda test so'rovlar ko'pligidan tugamadi.
- 666: Egasi (rasm): grafik surilganda sham yopilishigacha taymer (01:35) narx yorlig'idan ajrab ketadi. Sabab: `cdTick` o'rnini sekundiga bir marta hisoblardi — narx shkalasi tortilganda/grafik surilganda LWC yorlig'i darhol siljiydi, taymer 1 s gacha eski joyda qolardi. Endi matn har soniya (`cdTick`), o'rni `cdPos` — `requestAnimationFrame` tsiklida (`cdRaf`), faqat taymer ko'rinib turganda (`LW.cdOn`; grafik yo'q/yashirin sahifada kadr so'ralmaydi — doimiy tsikl soxta soatli smoke testini osiltirib qo'ygan edi); uslub faqat o'zgarganda yoziladi (`d._cs`). smoke: shkala `scaleMargins` o'zgartirilgach 120 ms da taymer yorliq ostida — eski kodda XATO (145 vs 230 px).
- 667: **Hodisa 15:36–15:56 UTC** (egasi: «umuman ishlamay qoldi»). 665 relizidan keyin qayta ishga tushish yukida relay IP'si Binance'dan ban oldi (spot 418 «IP banned», hisob so'rovlarida -1003, 15:38), web → relay `ConnectTimeout` 166 marta (15:36–15:56) — pozitsiyalar, savdo, bildirishnomalar ~20 daqiqa ishlamadi; 15:56 dan o'zi tiklandi. Sabab (ban): 662 da ochiq so'rovlar chegarasi 60% → 85% ko'tarilgan — `bn_get` faqat ochiq so'rovlar og'irligini ko'radi, foydalanuvchi hisob so'rovlari (cex.py) shu IP'dan alohida; ularga 40% o'rniga 15% qolardi. Endi `_BN_FG, _BN_BG = 0.60, 0.35`. 15:40–15:56 ulanish uzilishi ban tugagandan keyin ham davom etgan — relay HTTP loglari Railway'da yo'q, aniq sababi tasdiqlanmadi (ban yuki yoki tarmoq). Saboq: Binance limitiga oid o'zgarish — faqat ochiq so'rovlarni emas, butun IP yukini hisobga olish; reliz qayta ishga tushirishi o'zi yuk portlashi.
- 668: Barqarorlik rejasi (egasi: «1 2 3 4 5 bosqichma-bosqich»). (2) `.githooks/pre-push` — reliz himoyasi (fayl boshida). (3) Ishga tushish portlashi: og'ir Binance fon ishlari endi `webapp.later(fn, lo, hi)` bilan tasodifiy kechikib boshlanadi (o'z ichki kechikishlariga qo'shimcha): wall +30–90 s, avto tahlil +60–180, cex_hist +60–180, avto tahlil kuzatuvi +120–240, top-100 DOM +150–270 → ~2–7 daqiqaga yoyiladi (avval 45–180 s ichida birdan — 14-dek 15:38 ban). notify/alerts avvalgidek. test_units.
- 668b (4-bosqich, kod qismi): `webapp._relay_url(bg)` — `CEX_RELAY_BG_URL` o'rnatilsa fon so'rovlari (`_of_get(bg=True)` — avto tahlil OI/LS/funding, `_depth_fetch(bg=True)` — top-100 DOM yozuvi, heatmap) alohida relay servisiga (alohida chiquvchi IP); o'rnatilmasa — hozirgidek asosiy relay. Infratuzilma (ikkinchi relay servisi asia-southeast1 da, Static Outbound IP — Pro tarif) egasi qaroriga bog'liq. Railway oddiy holatda umumiy chiquvchi IP beradi (ban xabarida 208.77.246.240) — boshqa mijozlar trafigi ham Binance limitiga tushishi mumkin.
- 668c: **Static IP — ehtiyot!** Ilova foydalanuvchilarga Binance API kalitiga relay IP'larini (208.77.246.240–242 — Railway Singapur umumiy chiquvchi IP'lari, `RIPS` webapp.html) qo'shishni aytadi. Asosiy `cex` relay'ga Static Outbound IP yoqilsa IP o'zgaradi → IP bilan cheklangan kalitlar rad etiladi (barcha savdo to'xtaydi). Shuning uchun Static IP faqat yangi fon relay'iga (`cex-bg`, `RELAY_ROLE=bg` — order flow yig'uvchilari ishga tushmaydi; kalitsiz ochiq ma'lumot) yoqiladi; web `CEX_RELAY_BG_URL` → fon so'rovlari u yerga. Asosiy relay IP'sini almashtirish — faqat foydalanuvchilarni oldindan ogohlantirib, yangi IP'ni ilovada ko'rsatib, o'tish davri bilan.
- 668d: **Staging muhiti yaratildi** (egasi yaratdi, 2026-12-14): Railway `staging` env (335a59e8-cca2-421b-a2f0-c2963c6a45eb) — `web` (sfo) va `cex` (asia-southeast1) `staging` branch'idan avtomatik deploy, alohida `Postgres` (staging), `STAGING=1`, alohida RELAY_TOKEN/EXCH_ENC_KEY (prod sirlari ko'chirilmagan; BOT_TOKEN yo'q — Telegram orqali kirish kerak bo'lsa egasi o'zi qo'shadi), web → relay ichki tarmoq `http://cex.railway.internal:8080`. Domen: web-staging-fa6f75dc.up.railway.app. Birinchi SELFCHECK ok. Bot staging'da yo'q. Staging relay ham Singapur umumiy IP'laridan chiqadi (yengil yuk).
- 668e: **Railway Static Outbound IP — «Shared»** (egasi paneli rasmi): `cex-bg` da yoqilganda ham 208.77.246.240–242 — asosiy `cex` dagi aynan o'sha IP'lar (asosiy relay'da Static IP allaqachon yoqilgan; foydalanuvchilarga shular ko'rsatilgan). Bu IP'lar Singapurdagi boshqa Railway Pro mijozlari bilan UMUMIY → ularning Binance trafigi ham shu IP limitiga tushadi (ban/-1003 ning bir qismi bizdan bo'lmasligi mumkin). Shuning uchun `cex-bg` da Static IP O'CHIQ bo'lishi kerak — oddiy (dinamik) chiquvchi IP orqali fon yuki savdo IP'laridan haqiqatan ajraladi. Kelajak: faqat bizga tegishli (dedicated) IP — Railway support'dan so'rash; IP o'zgarishi faqat foydalanuvchilarni oldindan ogohlantirib.
- 668f: **4-bosqich yakunlandi** (2026-12-14): prod `cex-bg` servisi (c890fe85-90ee-4c12-a5b5-dcd832648455, asia-southeast1, main, `RELAY_ROLE=bg`, `RELAY_TOKEN=${{cex.RELAY_TOKEN}}`, Static IP O'CHIQ — dinamik chiquvchi IP) 21:03 da ishga tushdi; web `CEX_RELAY_BG_URL=http://cex-bg.railway.internal:8080` (23:13 dan) — top-100 DOM, heatmap, avto tahlil OI/LS/funding endi cex-bg orqali; web'da «Depth/Orderflow olinmadi» ko'paymadi. Qolgan muammo: asosiy relay `BnBusy fut (xk)` (foydalanuvchi perp grafigi shamlari) — Binance `x-mbx-used-weight-1m` IP bo'yicha hisoblanadi, 208.77.246.x esa boshqa Railway mijozlari bilan umumiy → ularning yuki ham bizning chegaramizga tushadi. To'liq yechim — faqat bizga tegishli IP (Railway support) yoki perp grafik shamlarini ham cex-bg orqali (kalitsiz ochiq ma'lumot) — keyingi qadam.
- 669: Egasi: «perp shamlarini cex-bg orqali qil». `xex._relay`: `xk` (birja grafik shamlari, jumladan Binance perp — asosiy relay'dagi qolgan `BnBusy fut (xk)` manbai), `xt` (birja narxlari), `xsyms` (juftliklar ro'yxati) — `CEX_RELAY_BG_URL` (cex-bg) orqali; cex-bg istisno/HTTP xato/`{"err"}` qaytarsa — asosiy relay'ga zaxira (log: «Fon relay'i (…) javob bermadi»). Order flow (`of`), savdo, hisob so'rovlari — asosiy relay. Endi `_post` relay `{"err"}` javobida istisno ko'taradi (avval `None`) — uchala chaqiruvchi (`syms`, `kfn`, `tickers`) uni ushlaydi, natija avvalgidek bo'sh. Staging'da `CEX_RELAY_BG_URL` = staging relay'ning o'zi — yangi yo'l haqiqiy relay bilan sinaladi. test_units 3 ta.
- 669b: 669 prod relizi (02:47 UTC, 15-dek): web/bot/cex-bg SUCCESS, asosiy `cex` SKIPPED (watch patterns — fayllari o'zgarmagan), `SELFCHECK YAKUN: ok`; 9 daqiqada `BnBusy`/ban/-1003/ulanish xatosi YO'Q (oldin asosiy relay'da `fut (xk)` portlashlari). Barqarorlik davri uchun shovqin ro'yxati: (a) foydalanuvchining yaroqsiz Binance kaliti (-2015) `_cx_sync` da traceback bilan WARNING — auth/perm xatolari INFO va izsiz bo'lishi kerak, foydalanuvchiga ilovada «kalit yaroqsiz» ko'rsatish; (b) bot Upbit e'lonlari 403 har 90 s traceback; (c) Dip Funded `NotLinked` oqimi.
- 670: Barqarorlik (1). Yaroqsiz kalit (Binance -2015 «Invalid API-key, IP, or permissions») bilan savdo tarixi sinxi har soat traceback bilan WARNING yozardi («Savdo tarixi sinxronlanmadi»). Endi `_cx_sync`: auth/perm → INFO (izsiz), `_CX_AUTH[(uid, ex)] = (vaqt, key_enc)` — 6 soat qayta urinilmaydi, kalit almashtirilsa darhol. Foydalanuvchi xatoni ilovada ko'radi (birja sahifasi «✕ …» + `ripBox` IP ko'rsatmasi — avvaldan bor). test_units 3 ta.
- 670b: Barqarorlik (2–3). **Upbit 403**: xato doim emas — kuniga 960 so'rovdan 0–350 tasi (1–2, 8–10, 14–15-dek), ya'ni Upbit WAF bizning Railway umumiy IP'ni vaqti-vaqti bilan cheklaydi; kod xatosi emas (sandbox'dan pub-info.upbit.com yopiq — javob tafsiloti ko'rilmadi). `listings.upbit_scan`: 403/429/503 → 3→6→12→…≤30 daqiqa kutish (`_UP`), kutishda so'rov yo'q, INFO bitta qator (status + server/cf/cloudfront belgisi), 1 soatdan ortiq uzluksiz bo'lsa bitta WARNING, muvaffaqiyatda tiklanadi; traceback yo'q. **Dip Funded NotLinked**: kuniga ~400 ming — `dfacc` (hisoblar bo'limi) ochilganda ulanmagan foydalanuvchi ham `dfw:` kuzatuviga qo'shilardi va hech qachon chiqarilmasdi, notify har 1–2 daqiqada Dip Funded API'sini so'rardi. Endi `notify._df_tick` NotLinked → `dfw:{uid}`=NULL + `webapp._DFW.discard` + INFO; webapp kuzatuvga faqat `ok` (hisoblar o'qilgan) bo'lsa qo'shadi. test_units 5 ta.
- 671: 670 relizida pre-push hook push'ni RAD ETDI — smoke'da ilova ichida JS xatosi «Cannot read properties of null (reading 'slice')» (`cSave`). Sabab: keshga yozish 0.8 s kechiktirilgan, taymer ichida `g.c.slice` — shu oraliqda juftlik almashsa (`g.c=null`, masalan `wlGo`) taymer yiqilardi (prod'da ham — foydalanuvchi tez juftlik almashtirganda). Vaqtga bog'liq bo'lgani uchun 03:07 da test o'tgan, 04:35 da yiqildi. Endi shamlar va manba taymer qo'yilganda olinadi. Aniq smoke testi (cSave → g.c=null → 1.2 s, pageerror yo'q) — eski kodda XATO. Reliz himoyasi birinchi marta haqiqiy xatoni ushladi.
- 672: `-1003` (asosiy relay, daqiqa oxirida, `trade fut_open`/pozitsiyalar) manbasi: ochiq orderlar allaqachon oqimdan (638), lekin Binance user data oqimi HAR hodisadan (ORDER_TRADE_UPDATE, ACCOUNT_UPDATE…) 2 s keyin pozitsiya+ochiq orderlar+algo orderlarni REST bilan to'liq qayta o'qirdi (≈45+ og'irlik) — faol savdo/bot hodisalarida bitta foydalanuvchi daqiqasiga 1000+ og'irlik. Endi `_US_MIN = 8` s: hodisadan keyingi qayta o'qish `due = max(hodisa+2, oxirgi+8)`, kutish davomida WS o'qilaveradi (uzilish darhol seziladi, `sleep` yo'q), hodisalar bitta o'qishga yig'iladi. Foydalanuvchining o'z amallari (fut_order/close/cancel/tpsl/modify) avvalgidek darhol `st.sync()`. backend stream_test: 4 hodisa / 9 s → ≤2 o'qish (eski kod: 4), uzilish testi o'tadi.
- 674: Barqarorlik. Bot `news_live_job` (har `NEWS_REFRESH_SECONDS`=4 s) — jonli yangilik postlari ko'p bo'lsa bir aylanish 4 s dan uzoq (har post: shamlar + matplotlib rasm + Telegram tahrir, ketma-ket) → apscheduler har 4 s «skipped: maximum number of running instances» WARNING. O'tkazib yuborish zararsiz. Endi `_SkipNewsLive` filtri faqat shu ish uchun bu ogohlantirishni yashiradi (boshqa ishlarniki qoladi); aylanish `_news_live_rows` ga ajratildi, 15 s dan uzoq bo'lsa 10 daqiqada bir INFO «Jonli yangiliklar: N ta post X s da». **Topilma (tuzatilmagan):** `chart.*` (pyplot) bot event loop'ida sinxron chiziladi — rasm chizilayotganda bot boshqa xabarlarga javobni kechiktiradi; to'g'ri yechim — barcha grafiklarni BITTA alohida oqimda (pyplot thread-safe emas) chizish; alohida vazifa.
- 675: Egasi: Telegram Stars faqat bot/Telegram mini-ilovasi ichida; sayt, brauzer, kompyuter/mobil ilovada (`desk.` sessiya) — faqat USDT. Mijoz: `proStars()` (tg.initData bor va DESK emas) — Stars qatori faqat shunda, aks holda standart `usdt:<birinchi tarmoq>`. Server: `api_pro` op `buy` `desk.` sessiyani `{ok:false, err:'tg_only'}` bilan rad etadi. Test: units `pro_tg_only`, smoke 2 ta (TG ichida bor / brauzerda yo'q).
- 676: Egasi so'rovi: Android ilovasi (APK, Play Market'siz). Tauri kodi `desktop/src-tauri/src/lib.rs` ga ko'chdi (`run()`, `mobile_entry_point`), `main.rs` uni chaqiradi; `single-instance` va oyna o'lchamlari faqat kompyuterda (`cfg(desktop)`). Android'da `/app?desk=1&m=1` ochiladi, `window.__TC_MOBILE=1` — `deskHome()` telefonda doim mobil ko'rinish (tablar qobig'i emas), kirish sarlavhasi «Android ilova». CI: `.github/workflows/android.yml` — `tauri android init --ci` + `tauri icon` + `android build --apk --target aarch64 armv7`, zipalign + apksigner. Imzo sirlari `ANDROID_KEYSTORE` (base64 .jks) va `ANDROID_KEYSTORE_PASSWORD` — kalit BIR MARTA, hech qachon almashmaydi (aks holda yangilanish o'rnatilmaydi); sirsiz staging'da vaqtinchalik kalit bilan `-test` APK, main'da xato. main → Release `android-v<versiya>`. Versiya 0.1.4 (kompyuter ilovasi ham qayta yig'iladi). Test: smoke «Android ilova: mobil ko'rinish».
- 677: Barqarorlik. 672 dan keyingi hisobot: -1003 30 daqiqada 21 ta. O'lchov: ~12 tasi relay qayta ishga tushgandagi bir martalik oqimlar to'lqini; qolgani har 2 daqiqada (notify tsikli) bir xil uchlik «fyuchers balansi + pozitsiyalar o'qilmadi + trade fut_open rad» — BITTA fyuchers ruxsatsiz Binance kaliti (oqim `fail`, «kalitda fyuchers ruxsati yo'q» har 30 daq). Bunday kalit notify'da eski snapshot yo'liga o'tib har 2 daqiqada 3 ta keraksiz fapi so'rov yuborardi; umumiy IP band paytida -1003 olardi (672 dan oldin ham bor edi). Endi `cex.snapshot`: oqim ruxsatsizlikni aniqlagan bo'lsa (`fail` < 30 daq, shu kalit) fyuchers balansi/pozitsiyalari so'ralmaydi (perm sifatida), javobda `nofut:1`; `notify._cex_tick` bunday javobda `fut_open` so'ramaydi. Test: units `nofut_snapshot`. Umumiy IP (208.77.246.240, Railway shared) boshqa mijozlar bilan bo'lingani — kod bilan hal bo'lmaydi, alohida IP — backlog.
- 678: Egasi: «shamlar real vaqtda harakat qilmayapti, 1m da hisoblagich 00:00 da qotgan; pozitsiya ham faqat refresh'da to'g'ri». Sabab: `api_dfcandles` jonli (live=1) so'rovi `now - 3×tf` dan `limit=3` so'rardi; `tracker.klines_any` boshlanishni sham chegarasiga tushiradi → oraliqda 4 sham (3 yopilgan + joriy), eskidan beruvchi manbalar (Binance spot data-api, Binance perp relay) birinchi 3 tasini — joriy shamsiz — qaytarardi. Mijoz `lvTick` hech narsa o'zgartirmasdi (yangi sham ham, joriy sham narxi ham); grafik faqat 15 s lik to'liq yangilanishda (30 s server keshi) yoki refresh'da yangilanardi; pozitsiya P&L grafik narxidan (`g.chi.price`) — u ham qotardi. Endi `limit=4` (javob `[-3:]`). SELFCHECK'dagi 1h tekshiruv ham `limit=6` (avval Binance «farq 0.3%» — joriy soat shami yo'q edi, soxta belgi). Mijoz tomoni Playwright'da tekshirildi: server joriy shamni bersa, har daqiqa yangi sham ochiladi va hisoblagich qayta boshlanadi. Test: units `live_current_candle` (Binance kabi eskidan beruvchi soxta manba).
- 679: Egasi (678 dan keyin, rasm): grafik jonli, lekin kirish chizig'idagi pozitsiya yorlig'i («−$10.59 · −42.41%») qotib turibdi. Sabab: `cxItem` P&L'ni server `upnl`/`cxRoi`dan olardi; `S.cex` faqat pastki pozitsiyalar paneli ochiq bo'lsa (`bpLoad` → `BP.open`) 15 s da yangilanadi — panel yopiq bo'lsa sahifa yangilanguncha eski qiymat. Endi `cxItem`: grafikning oxirgi narxi bor bo'lsa (grafik manbasi shu birja — chCxL/pxOk) `upnl = (narx − kirish) × ishorali miqdor`, `upnl_pct = upnl / (kirish × miqdor / leveraj) × 100`, `price` — oxirgi narx (Binance P&L mark narxdan hisoblaydi — ozgina farq bo'lishi mumkin). `lvTick` yangi narxda `lwLines()` chaqiradi (imzo o'zgarmasa qayta chizilmaydi). Pozitsiya hajmi/yopilishi hali ham `S.cex` ga bog'liq (panel yopiq bo'lsa yangilanmaydi) — alohida. Test: smoke «pozitsiya yorlig'i: P&L jonli narxdan».
- 680: Egasi (rasm, NEARUSDT 15M): «bubbles joyida emas». Sabab: pufakcha vaqti — 1m kichik shamning o'rtasi (`api_bubbles`: open + 30 s), `bubPaint` uni `drX` bilan joylashtirardi; `drX` sham ichidagi vaqtni ikki sham orasida chiziqli suradi — 15m da shamning oxiridagi savdo deyarli keyingi sham ustiga (boshqa narx oralig'iga) tushib, pufakcha sham yonida «havoda» ko'rinardi. Endi `drBarX(t)` — vaqt tushgan shamning o'zi (R ichida ikkilik qidiruv; oraliqdan tashqarida drX); pufakchalar shu bilan. Narx (h+l+2c)/4 kichik sham ichida — o'z shami oralig'ida qoladi. Test: smoke «pufakcha: o'z shami ustida».
- 681: Egasi: «TF almashganda avvalgi TF sharchalari qolib ketyapti». Sabab: `termTf` shamlarni bo'shatadi (`g.c=null`), `bubNeed`/`fpNeed`/`dcNeed` esa «shamlar yo'q» deb kalit tekshiruvi va eski ma'lumotni tozalashdan OLDIN chiqib ketardi — yangi TF grafigida eski TF pufakchalari/footprint/delta chizilib qolardi (yangi shamlar kelguncha yoki undan ham uzoq). Endi kalit (juftlik|TF|…|manba) birinchi hisoblanadi; o'zgarsa ma'lumot darhol `null`, so'rov vaqti 0; keyin ofNa/shamlar tekshiruvi. Test: smoke «TF almashganda eski pufakcha/footprint/delta qolmaydi».
- 682: Egasi: «pozitsiya yopilganda chiziq qolishini ham tuzat». Sabab: grafikdagi birja pozitsiyasi chiziqlari `S.cex` dan; u faqat pastki panel ochiq bo'lsa (`bpLoad`) yangilanardi, birja hisobidan ochilgan grafikda (`g.cx`) esa umuman yangilanmasdi — birjada yopilgan pozitsiya chizig'i sahifa yangilanguncha qolardi. Endi `cxLinePoll()` har 15 s: grafik joriy sahifa, ko'rinib turibdi, va (g.cx — panel ochiq bo'lmasa | yoki chCx(g) va panel yopiq) bo'lsa `api('cex')` (server keshi 20 s, panel ochiq paytidagi bilan bir xil yuk) → `S.cex`, `lwLines(true)`. `S.cexL` qulfi — parallel so'rov yo'q. Test: smoke «pozitsiya yopildi (panel yopiq): chiziq yo'qoladi».
- 683: Egasi: Google orqali ro'yxatdan o'tish/kirish (Telegram'siz hisob), keyin ixtiyoriy Telegram ulash; Telegram'da allaqachon hisob bo'lsa — rad (birlashtirish yo'q); kirish tugmalarida xizmat nomi va rangli logotip — ruxsat. Hisob: Telegram'siz ID `ext_uid_seq` dan, 8·10^15+ (`web.EXT_BASE`; Telegram foydalanuvchi/guruh ID'lari bilan to'qnashmaydi, JS'da aniq <2^53), users qatori dm_ok FALSE (broadcast'ga kirmaydi). Jadval `auth_ids(provider, sub, user_id, email)`: 'google' — Google sub; 'tg' — Telegram'siz hisobga ulangan Telegram. Sessiya o'sha `desk.<uid>…` (o'zgarishsiz). Google: tugma `accounts.google.com` ni ochadi (OAuth implicit, response_type=id_token, response_mode=form_post, nonce=HMAC(state)) — boshqa domen, shuning uchun Tauri/Android uni tizim brauzerida ochadi (Google webview'da kirishni bloklaydi); `/auth/google/cb` ID tokenni tekshiradi (RS256, Google JWKS keshi, iss/aud/exp/nonce — `gverify`, yangi kutubxonasiz, cryptography). Kirish: state `t.<tok>` → topilmasa `ext_new` + `auth_link`, `desk_confirm(tok)` → ilova odatdagi op=poll bilan sessiya oladi. Ulash (Sozlamalar → «Kirish usullari»): op glink → state `l.<uid>.<exp>.<sig>` (15 daq). Telegram ulash (faqat Telegram'siz hisob): op tglink (desk tok + bot /start desk_), op tglinkpoll — Telegram users.first_seen ulashdan ≥60 s oldin bo'lsa `tg_exists` (rad), aks holda `auth_ids('tg')`, `web.TG2EXT/EXT2TG` (ishga tushishda `auth_warm`). `verify_init_data`: Telegram ichida ulangan Telegram → o'sha hisob; op=poll ham xaritalaydi. `notify.send`: Telegram'siz hisob → ulangan Telegram'ga, yo'q bo'lsa yuborilmaydi. Stars: Telegram'siz hisobga yopiq (bot to'lovni Telegram ID'ga yozadi) — server `op:buy` rad, `api_pro` `nost`. Muhit: `GOOGLE_CLIENT_ID` (Google Cloud → OAuth client «Web application», redirect URI `https://<domen>/auth/google/cb` — prod, eski railway domeni, staging). Yo'q bo'lsa Google tugmasi ko'rinmaydi. Cheklov: Telegram ulangan Telegram'siz hisobning bot buyruqlari (bot ichidagi ishlar) Telegram ID bilan ishlaydi. Test: units `google_auth` (5), smoke 2.
- 684: Egasi: «hozir qaysi biri tekin bo'lsa shuni» → passkey (WebAuthn; tashqi xizmat/hisob/to'lovsiz). Kirish oynasida «Passkey bilan kirish» (usernameless, discoverable) va «Yangi hisob — passkey bilan» (Telegram'siz hisob, `ext_new`); Profil → Kirish usullari → Passkey «Qo'shish» (mavjud hisobga, Telegram yoki Google). Faqat `pkOk()` (PublicKeyCredential + secure context) bo'lsa ko'rinadi — Telegram webview'larida odatda yo'q. Jadval `passkeys(cred_id b64url, user_id, pub SPKI DER, alg, sign_cnt)`. Server (yangi kutubxonasiz): `cbor()` minimal dekoder, `pk_cose` (ES256 -7, RS256 -257 — Windows Hello), `pk_reg_verify` (clientData type/origin=https://<domen>/challenge, rpIdHash=sha256(domen), UP+AT bayroqlari, attestation 'none'), `pk_login_verify` (imzo authData||sha256(clientDataJSON)). Challenge — `_PKC` xotirada, bir martalik, 5 daq, maqsad (login/reg/add) bilan. api_desk op: pkopts/pkreg/pklogin; auths javobida `pk` (soni). rpId = so'rov domeni: tradecontroller.app'da yaratilgan passkey eski railway domenida ishlamaydi. Test: smoke — Chromium virtual autentifikatori (CDP WebAuthn) bilan haqiqiy ro'yxat+kirish, yuborilgan ma'lumot `tests/pk_check.py` da serverning o'z funksiyalari bilan tekshiriladi (+ boshqa challenge/domen rad); units `passkey_api` (RS256, API oqimi, challenge bir martalik).
- 685: Egasi: «ekranga o'rnatilgan web app ba'zilarda ishlamayapti». Server tomonida xato yo'q (manifest, ikonkalar 200, 5xx yo'q, service worker yo'q, /app no-cache+ETag). Topilgan sabab: iPhone'da o'rnatilgan ilova (alohida xotira — qayta kirish kerak) Telegram/brauzerga o'tilganda ko'pincha qayta yuklanadi; kirish kodi (tok) faqat sahifa xotirasida edi — Telegram'da «Ha, bu men» bosilsa ham ilova bilmasdi, kirish oynasida qolib ketardi (Google kirishida ham). Endi `poll` kutilayotgan kodni `localStorage.tc_dtok` ({tok, code, url, end}) ga yozadi; `deskLogin` ochilganda muddati o'tmagan bo'lsa kod ko'rsatiladi va tekshiruv darhol davom etadi; kirish yoki muddat tugasa o'chiriladi. Test: smoke «o'rnatilgan ilova: qayta yuklangandan keyin kirish o'zi tugaydi». Oq ekran (so'rov serverga yetmagan) — tarmoq tomoni, bu bilan hal bo'lmaydi.
- 686: Egasi (passkey ishladi): «sign up va login alohida bo'lsin». Kirish oynasida tablar «Kirish | Ro'yxatdan o'tish» (`lgMode`): Kirish — Google/Telegram «… orqali kirish» + «Passkey bilan kirish»; Ro'yxat — «… orqali ro'yxatdan o'tish» + alohida «Passkey bilan ro'yxatdan o'tish» tugmasi (avvalgi kichik havola o'rniga), tavsif matni ham almashadi. Google/Telegram oqimi ikkala tabda bir xil (yangi bo'lsa hisob ochiladi). Passkey bilan kirish bo'lmasa (topilmadi/bekor) — xabar va «Ro'yxatdan o'tish» tabiga o'tiladi. Topilma: logotip `.dlg` (margin −52px) ostidagi tablarni bosishni to'sardi — `pointer-events:none`. Test: smoke tablar (haqiqiy bosish bilan), passkey testi ro'yxat tabidan.
- 687: Egasi Google Client ID yaratdi (ilova «Testing» holatida — faqat test foydalanuvchilar; nashr uchun /privacy, /terms kerak). Egasi qarori: yashirin sinov rejimi. `_gon(body)`: GOOGLE_CLIENT_ID bor va (GOOGLE_TESTING≠1 yoki so'rovda `gt`) — op=start `g` va auths `gon` shunga qarab. Mijoz `gtOn()`: `?gt=1` → localStorage `tc_gt` (eslab qoladi), `?gt=0` — o'chiradi; start va auths so'roviga `gt`. Nashrdan keyin GOOGLE_TESTING olib tashlanadi — tugma hammaga. Client secret ishlatilmaydi (implicit id_token oqimi). Staging'da BOT_TOKEN/BOT_USERNAME yo'q — kirish oqimlari u yerda to'liq sinalmaydi. Test: units `google_testing`, smoke «Google sinov belgisi».
- 688: Egasi: Google kirish ishladi; nashr uchun /privacy va /terms («sen tayyorla ikkalasini»). `legal.py` — uz/ru/en matn (kodning haqiqiy xatti-harakatiga mos: birja kalitlari shifrlangan, withdraw ruxsatli kalit rad (birja ko'rsatsa), reklama/kuzatuv skriptlari yo'q (tekshirildi), passkey — faqat ochiq kalit, Stars — Telegram orqali, karta ma'lumoti olinmaydi, o'chirish — aloqa orqali 30 kunda; shartlar: moliyaviy maslahat emas, xavf, kalitlar uchun javobgarlik, «boricha»). `webapp.legal_page` → /privacy, /terms (?lang=, aks holda Accept-Language). Aloqa: bot (BOT_USERNAME) + ixtiyoriy `CONTACT_EMAIL` env. Sayt (landing) pastida Privacy · Terms havolalari. brand_check FILES ga legal.py. Huquqiy matn — egasi tekshiradi (kompaniya nomi ko'rsatilmagan). Test: units `legal_pages`.
- 689: Egasi: «botda murojaat uchun yozish imkoniyati». `/support`, `/start support` (maxfiylik/shartlar sahifasidagi havola t.me/<bot>?start=support), `/help` → «✉️ Murojaat» (callback sup:ask) → `ctx.user_data['sup']`; keyingi shaxsiy xabar (matn/rasm/fayl, 15 daq) barcha ADMIN_IDS ga: sarlavha (ism, @username, `#u<ID>`) + `copy_message` nusxasi; `_SUP_MAP[(admin_chat, msg_id)] -> uid` (+ sarlavhadagi #u<ID> zaxira). Admin shu xabarlardan biriga reply qilsa — «💬 Qo'llab-quvvatlash javobi:» + nusxa foydalanuvchiga, adminga «✅ Yuborildi». `sup_capture` group=-4 (gate va broadcast'dan oldin — obuna bo'lmagan ham yoza oladi; to'lov xabarlariga tegmaydi); murojaat/javob bo'lmasa xabarga tegmaydi. Argumentsiz /cancel — murojaatni bekor qiladi; «/cancel 12» (signal) ga tegmaydi. BOT_COMMANDS ga /support. Test: units `support_flow` (AST, soxta bot).
- 690: Egasi: APK tayyor (GitHub Release android-v0.1.4, doimiy kalit — egasi ANDROID_KEYSTORE/_PASSWORD sirlarini qo'shdi; Actions sirlari bu sessiyadan yozib/o'qib bo'lmaydi — proksi bloklaydi) → «Saytga chiqar». `_desk_release` o'sha GitHub releases ro'yxatidan oxirgi `android-v*` ni ham `_DESK_C['and']` ga saqlaydi (qo'shimcha so'rovsiz). Landing #desktop: uchinchi tugma «Android (APK)» (__AND__/__ANDC__/__ANDS__); hero «Bepul yuklab olish» Android telefonda APK'ni beradi (data-and), iPhone — #desktop. /desktop sahifasi: Android qatori (Android UA'da birinchi) + o'rnatish izohi. Test: units `android_download`.
- 691: Barqarorlik (monitoring 30 daq: MEXC GOLDUSDT «ma'lumot yo'q» 52, fyuchers «Contract not exist» 26, XAUUSDT/XAUUSDUSDT ~25). Sabab: MEXC'da yo'q juftlik har grafik/jonli/kuzatuv so'rovida qayta so'ralar va WARNING yozilardi (tracker _MISS faqat klines_any `only`siz yo'lida). Endi manbaning o'zida: `exchange.klines` — 4xx javobda «invalid symbol» bo'lsa `_NOSYM[symbol]` 10 daq (so'rovsiz [] qaytadi), soatiga bir INFO; boshqa 4xx — WARNING (symbol, interval) bo'yicha soatiga bir. `futures.klines` — `success:false` va message «not exist» bo'lsa `_NOCON[symbol]` 10 daq, soatiga bir INFO. Faqat aniq «yo'q» javobida keshlanadi (kuzatuv boshqa xatoda to'xtamasin). Test: units `mexc_nosym`.
- 692: Android ilova «isn't responding» (ANR) — Telegram/Google kirish tugmasi bosilganda. Sabab: `on_navigation` Android'da UI oqimida (shouldOverrideUrlLoading) chaqiriladi, `opener().open_url` esa `run_mobile_plugin` orqali plagin javobini `rx.recv()` bilan kutadi, plagin ham UI oqimida ishlaydi → qulf. Endi tashqi havola `std::thread::spawn` ichida ochiladi. Versiya 0.1.5 (yangi APK). Test: units `android_nav_anr`.
- 693: Ilovalarda «Yangi versiya mavjud · vX — Yangilash» xabari (foydalanuvchi talabi: har yangilanishda ilovaga xabar). Ilova `window.__TC_VER` (CARGO_PKG_VERSION, INIT skriptida) beradi; 0.1.6 dan eski ilovada yo'q → 0.1.5 deb olinadi. `/upd.js` (webapp.py UPD_JS) webapp.html va desk.html da ulangan, faqat `__TC_DESKTOP` bor va yuqori oynada ishlaydi (iframe/brauzer/Telegram'da emas). `/api/app/ver` — `_desk_release` keshidan desktop (exe/dmg) va android (apk) oxirgi versiyasi. Tugma yuklab olish havolasiga o'tadi (on_navigation → tizim brauzeri). «×» — shu seans uchun yashiradi, keyingi ochilishda yana chiqadi. Versiya 0.1.6. Test: units `app_ver`, smoke 693.
- 694: Saytdagi yuklab olish tugmalari GitHub'ga o'tib ketardi (foydalanuvchi: «saytdan chiqmasdan yuklansin»). Endi `/dl/apk|exe|dmg` — `dl_file` GitHub reliz faylini oqim bilan uzatadi (64 KB bo'laklar, xotirada saqlanmaydi), `Content-Disposition: attachment`, APK uchun `application/vnd.android.package-archive`. Landing (__WIN__/__MAC__/__AND__, data-and) va /desktop shu havolalarda. Ilova ichidagi 693 tugmasi GitHub havolasida qoladi: ilova o'z domenini WebView ichida ochadi va u yerda yuklab olish ishlamaydi, tashqi havola esa tizim brauzerida ochiladi. Test: units `dl_proxy`, `android_download`.
- 695: Barqarorlik — «USDT skaner: BSC RPC'larning hech biri ishlamadi» (monitoring 2/30 daq). Loglar (Railway, 16-dek): asosiy `bsc-dataseed` tez-tez RuntimeError (JSON-RPC xato), ba'zan 6 ta RPC bir soniyada yiqiladi (publicnode ReadTimeout/RuntimeError, 1rpc/drpc/blastapi/meowrpc HTTPStatusError) va keyingi aylanishda tiklanadi. Zarar yo'q: holat `bsc_last_block` faqat muvaffaqiyatda yoziladi, keyingi aylanish (15 s) o'sha bloklarni qayta o'qiydi. Endi `usdt_scan_loop` WARNING faqat `USDT_SCAN_STALE`=300 s birorta muvaffaqiyatli aylanish bo'lmasa (to'lovlar haqiqatan kechikmoqda), 10 daqiqada bir; qolgani INFO. `usdtpay._why` — INFO logda xato matni (160 belgi) yoki HTTP kodi (avval faqat tur — sababni ko'rib bo'lmasdi). Keyingi qadam: yangi loglardan `bsc-dataseed` RuntimeError matnini ko'rib, kerak bo'lsa RPC tartibini o'zgartirish. Test: units `usdt_scan_quiet`.
- 696: BSC asl sababi (695 logidan): `bsc-dataseed` `eth_getLogs` → `-32005 limit exceeded` — chastota chegarasi. `_range_error` uni «oraliq katta» deb bo'lakni 500→25 ga tushirardi (`_S["chunk"][url]` doimiy), so'rovlar 20 barobar ko'payib chegaraga yana urilardi va zaxira RPC'lar ham shu oqimda yiqilardi. Endi «limit exceeded» — oraliq xatosi emas: shu aylanishda keyingi RPC'ga o'tiladi, `_S["pref"]` ishlagan RPC'da qoladi. Haqiqiy oraliq xatolari (`more than 10000 results`, `-32602 block range`) avvalgidek kichraytiradi. Test: units `bsc_rate_limit`.
- 697: BSC ikkinchi sabab (695 logidan): asosiy ishlayotgan `publicnode` `eth_getLogs` → `-32602 block range extends beyond current head block: requested X, head Y` (10–35 blok) — yuk taqsimlagich ortidagi tugunlar bir xil emas, `eth_blockNumber` bergani logni o'qiyotganidan oldinda. `-32602` oraliq xatosi deb bo'lak kichraytirilar, oxiri boshqa RPC'larga o'tilar, ular chastota chegarasi (429/500/limit exceeded) bilan rad etardi → «hech biri ishlamadi». Endi «beyond current head» — `scan_once` o'qilgan joyda to'xtaydi (holat saqlangan, `pref` shu RPC'da), keyingi aylanish (15 s) davom etadi. Test: units `bsc_head_lag`.
- 698: Android ilova (foydalanuvchi guruhidan skrinshot): menyu bosilganda qayta-qayta tizim brauzeri ochilib, Google'da `javascript:window.scrollTo(0,0);` qidirilardi. Bu satr bizning sahifalarda ham, wry/Tauri kodida ham yo'q (manbasi — WebView/qurilma; aniqlanmadi). Sabab: `on_navigation` faqat about/data/blob/tauri ni ichkarida qoldirar, `javascript:` esa tashqi havola deb `opener`ga ketardi. Endi `javascript` sxemasi ham ichkarida (true). Versiya 0.1.7 (eski ilovalarga 693 yangilanish xabari chiqadi). Test: units `android_nav_anr` (698 tekshiruvi).
- 699: «Birjada ochilgan savdo 30–40 daqiqadan keyin xabar va grafikda ko'rinadi» (foydalanuvchi). Sabab: Binance USDⓈ-M fyuchers WS 2026-03-06 da bo'lingan, eski `wss://fstream.binance.com/ws` va `/stream` 2026-04-23 da o'chirilgan — ulanish ochiladi, lekin hodisa kelmaydi. `cex._BnStream` (638) eski `/ws/<listenKey>` da edi → ACCOUNT_UPDATE/ORDER_TRADE_UPDATE kelmas, pozitsiya faqat `_US_RESYNC` (20 daq) zaxira o'qishida yangilanardi (+ bildirishnoma aylanishi). Order flow (`cexrelay._of_run`) ham eski `/stream` da edi — loglarda daqiqasiga bir necha marta «+17 −0» qayta obuna (ulanish uzilib qaytardi). Endi: shaxsiy oqim `wss://fstream.binance.com/private/ws/<listenKey>`; order flow ikkita ulanish — `OF_BN_WS` market (`/market/stream`, `@aggTrade`, `OF["bn"]` shu yerda) va public (`/public/stream`, `@depth20@100ms`); brauzerdagi fyuchers aggTrade `/market/ws/`. Spot (`stream.binance.com:9443`) o'zgarmagan. `_BnStream` birinchi hodisada bir marta INFO «Binance oqimi: birinchi hodisa keldi» — ishlayotganini loglardan ko'rish uchun. Hujjat: developers.binance.com «Important WebSocket Change Notice». Test: units `bn_ws_urls`.
- 700: Admin «💳 To'lovlar» (foydalanuvchi talabi, Dip Funded admin «Kripto to'lovlar» + «Qo'lda hisob berish» kabi): /admin → `adm:pay` (`_admin_pay_view`, `db.pay_admin_view`): tekshiruvdagi USDT hisoblari (`usdt_invoices.status='review'`, ✅/❌ → tasdiq ekrani → `usdt_review` — /usdtok va /usdtno bilan umumiy), bog'lanmagan o'tkazmalar 14 kun (`chain_payments.status='unmatched'`, «🔗 biriktirish» → ID → tarif → tasdiq: `usdt_invoice_manual` (review) + `chain_set matched` + `usdtpay.complete`), oxirgi 10 to'lov (manba: USDT/qo'lda/Stars). «🎁 Qo'lda tarif berish» → ID (`AWAITING_PAY`, `handle_pay_input`; raqam emas — qayta kutadi) → tarif → tasdiq → `pro_pay("manual:<admin>:<uid>:<ts>", src="manual")` + foydalanuvchiga xabar. Har qo'lda amal boshqa adminlarga «🛠 Qo'lda amal» (`_pay_audit`). Tugma ma'lumoti ≤64 bayt: o'tkazma kaliti `tx[2:18]:logIndex` (`db.chain_by_key`). Test: units `admin_payments`.
- 701: Rang tanlash (foydalanuvchi skrinshotlari: «ranglar sozlamasi huddi shunday bo'lsin», «qayerda rang o'zgartirish tugmasi bo'lsa hammasi palitralik bo'lsin — instrument, indikator, shamlar»). `setCtl` 'c'/'bc'/'ca' → `cpBtn` (rang katakchasi, shaffoflik shashka foni). Bosilganda `cpOpen` — `#cpop` (#lwset ichida, fixed, ekranga sig'adi): 10×8 palitra (`CPG` kulranglar, `CPH` asosiy ranglar, `cpRows` — 4 och + 2 to'q tus), «+» tizim rang tanlagichi (`data-cpc`, oxirgi 10 tasi localStorage `tc_cpc`), 'ca' da «Rang kuchi» slayderi (`data-cpa`, qiymat `rgba(...)`, `cpFmt`). `setClick`/`setInput` palitrani avval ushlaydi; tashqariga bosish yopadi. Shamlar tabi: Tana (`bo`), Chegara (`bd`), Pilik (`wk`) — har biri belgi + o'sish/tushish rangi (`up/dn`, `bu/bdn`, `wu/wd`; bo'sh — tana rangi), `ctApply` shularni qo'llaydi (tana o'chsa — shaffof). Indikator ranglari (`.idw`/`.idp` o'rniga) va trend/Fib/«bitta rang» (`.cpk`) ham `setCtl('c')`. `hexA` rgba qabul qiladi, `cpParse` #rrggbbaa ni ham o'qiydi. Test: smoke 701 (skrinshot `.cp.png`), units `color_palette_everywhere`.
- 702: «Dip Funded hisobini boshqarib bo'lmadi» (20-dek loglari): Dip Funded 3 buyruqni rad etgan — `limit_level` (ETH #15, sotib olish limiti 1552.2 ≥ Dip Funded narxi; Dip Funded `place_limit_buy`/`modify_limit` limitni o'z narxidan qat'iy past talab qiladi) va `symbol` (BTC #118 — aksiya hisobi; terminal `dfTerm(acc, sym||'BTC')` yoki asosiy grafik juftligi bilan ochilardi). Rad matni Dip Funded foydalanuvchi tilida (ko'pincha inglizcha) ko'rsatilardi. Endi: `dfSymFix` — juftlik hisobning `prices` (= Dip Funded `symbols_for(market)`) ichida bo'lmasa ochiq pozitsiyadagi/BTC/birinchi mavjudiga o'tadi (`dfTerm` va `dfRefresh` da); `dfBuy` — juftlik yo'q bo'lsa `df_sym_na`, limit ≥ `dfPx` (Dip Funded narxi) bo'lsa `df_lim_hi` va so'rov yuborilmaydi; `dfSave` limitni surishda ham shu tekshiruv. Server `dfapp.df_err_text` — `DF_ERR` kodlari uz/ru/en (parametrli kodlar — Dip Funded matni). Test: units `df_reject_text`, smoke 702.
- 703: «TF almashganda avvalgi indikator va instrumentlar qolib ketyapti» (XRPUSDT 15M, to'liq ekran skrinshoti). 681 faqat pufakcha/footprint/delta keshini tozalagan edi; `hmNeed`/`lqNeed`/`tpoNeed` `ofNa(...)` da kalit taqqoslashdan OLDIN chiqib ketadi, `ofNeed` (aysberg/absorbsiya) va `oaiNeed` eski ma'lumotni yangisi kelguncha ushlab turadi — yangi TF'da qatlam mavjud bo'lmasa (masalan footprint/heatmap 1m–2m) so'rov ketmay eski TF qatlami grafikda qolardi. Endi `termTf` → `tfLayersReset()`: fp/bb/db/hm/lq/oa ma'lumot va kalitlari, `LW.of`/`ofK`, `indKey` nolga, barcha `canvas.lwd` darhol tozalanadi. Takrorlash (1h↔15m↔4h↔5m, to'liq ekran, juftlik almashtirish) grafik nusxasi yoki seriya qoldig'ini ko'rsatmadi — skrinshotdagi aniq holat takrorlanmadi. Chizmalar (instrumentlar) ataylab barcha TF'da ko'rinadi (sozlamada «Ko'rinish» bo'yicha TF tanlanadi). Test: smoke 703.
- 704: **Binance Pay (merchant)** — Pro'ni Binance ilovasida bir bosishda to'lash. Dip Funded (`delta-prop/binancepay.py`, faqat o'qildi) bilan bir xil merchant va sxema; kalitlar Railway web: `BINANCE_PAY_API_KEY`, `BINANCE_PAY_SECRET` (egasi Dip Funded'dan o'zi ko'chirdi; MCP qiymatlarni ko'rsatmaydi). `bpay.py`: HMAC-SHA512 so'rov imzosi, `create` (v3/order, `merchantTradeNo` «TC<hisob>T<vaqt>» — Dip Funded «DF…» bilan to'qnashmaydi, `webhookUrl` har buyurtmada `/api/bpay/webhook`), `query` (v2), `verify` (RSA-SHA256, `certificates-new` 24 soat kesh), `webhook` (PAY_SUCCESS → `mark_paid`; «DF…» — jim ack), `refresh` (zaxira so'rov 10 s da bir), `mark_paid` (summa ≥ hisob, USDT; `pro_pay("bpay:<trade>", src="bpay")` bir marta; bot xabari), `self_check` (ishga tushganda logga «Binance Pay tekshiruvi: OK/XATO»). Hisob — `usdt_invoices` net='BPAY' (`db.bpay_invoice_new` aynan narx, 60 daq, soatiga ≤10; `bpay_invoice_by_trade`), BEP20 skaneriga aralashmaydi. API `/api/app/pro` op `bpay_new` (telefon UA → `universalUrl`, aks holda `checkoutUrl`) / `bpay_status`; javobda `bpay` = `bpay.available(uid)`: `BINANCE_PAY_LIVE=1` bo'lmaguncha faqat `ADMIN_IDS`. Ilova: Pro oynasida «Binance Pay» birinchi usul (`proBpay`: havola ochiladi, 4 s da holat, to'langach Pro yangilanadi). Admin «To'lovlar»da manba «Binance Pay». Test: units `bpay_merchant`, smoke 704.
- 705: Binance Pay admin sinovi (egasi so'rovi «1$ lik test»): Pro oynasida faqat adminlarga «Admin: Binance Pay test · 1 USDT» (`/api/app/pro` javobida `bpay_test`, op `bpay_new` plan `test` — faqat `ADMIN_IDS`, `bpay.TEST_USD`=1). `bpay.mark_paid` plan `test` uchun Pro bermaydi: hisob to'langan + adminga bot xabari «test to'lovi qabul qilindi» (webhook/holat so'rovi ishlayotganini tasdiqlaydi). `bpay.plan_name`. **Binance Pay so'rovlari relay orqali**: 704 deploy'idagi `self_check` «certificates-new: 0 None» — web Railway `sfo` (AQSh), Binance u yerdan «restricted location» (kod 0, `msg`) bilan rad etadi. `bpay.call` endi `CEX_RELAY_URL` bo'lsa Singapur relay `/bpay` (`cexrelay.bpay_fwd`: token, faqat `/binancepay/openapi/` yo'llari, faqat `Content-Type` va `BinancePay-*` sarlavhalari) orqali; imzo va kalit web'da qoladi. Xato matnida HTTP holati va Binance `msg` ham. Test: units `bpay_merchant` (705 tekshiruvi), `bpay_via_relay`, smoke 704.
- 706: To'lov usullari logolari (egasi bergan rasmlar: Binance, Telegram Stars, Tether) — Pro oynasidagi har usul qatorida chapda 38px (`PICO` — 96px webp data URI ~2 KB, `pIco(k)`, `.pwm2 .pwi`). Rangli — kirish tugmalaridagi Google logosi kabi egasi ruxsat bergan istisno. Shu bilan `BINANCE_PAY_LIVE=1` (egasi: «hammaga ochiq qil»; merchant Dip Funded'niki — Binance qoidalari xavfi egasiga aytildi) — Binance Pay hamma foydalanuvchiga. Test: smoke 704 (logolar yuklangan).
- 707: Loglardan (egasi 12 soat yo'q — avtonom kuzatuv): bot «Mini App amali xato (#3531) TypeError: float() … NoneType» — `tracker.close_now` va `partial_close` `float(sig["sl"])` SL'siz signalda (sl=None; tracker 211 SL'siz signallarni qo'llaydi) yiqilardi → foydalanuvchi pozitsiyani yopa olmasdi. Shu bilan `bot.py` boshqaruv oynasidagi «BE ✓» belgisi (`abs(float(sig["sl"]) - entry)`) ham. Endi sl None bo'lsa None/belgisiz. Test: units `close_no_sl`.
- 708: **Yillik sarxisob — 3D rolik** (egasi: «har bir odam uchun yilni qanday yakunlagani, qanday treyder ekani, oxirida Instagram Stories uchun link», «hamma detallar 3D va harakatlanuvchi», «7 ta bo'lim, har birida alohida nom bilan statistika»). Mavsum: 15-dekabr – 31-yanvar (`recap.season`; klientda `yrY`): Bosh sahifa va Profildagi karta, `startapp=recap`. `recap.py` — sof hisob (`build` → `trader_type` 11 tur → `public` → `view`), matnlar uz/ru/en, `story` (PIL, havola prevyusi 1080×1920), `page` (ochiq sahifa). Manba — aralashtirilmaydi: birjalar birga / Dip Funded (faqat o'qish, yiqilgan hisoblar ham) / bitta jurnal — eng ko'p savdoli bittasi; hammasi bo'sh bo'lsa simulyator (`webapp._recap_stats`, 10 daq kesh). 7 bo'lim (`recap.CH`): Boshlanish, 12 sham, Yakun, Sevimli tanga, Eng katta zarba, Ritm (hafta kuni/kun vaqti — Toshkent bo'yicha), Siz kimsiz; savdosi yo'q odamga 2 bo'limli qisqa rolik. `static/recap3d/recap3d.js` (three.js 0.170) — ilova, ochiq sahifa va video uchun bitta kod; har kadr faqat vaqtga bog'liq. 3D harflar `glyphs.json` dan (Unbounded konturlari, ustma-ust konturlar birlashtirilgan) — `TYPES`/`MON`/`WD` ga yangi harf qo'shilsa qayta yasaladi (units `708: 3D harflar`). Video: WebCodecs H.264 → mp4-muxer, telefonda (720×1280, 30 kadr/s, ~29 s, ovozsiz); qo'llanmasa — rasm; tayyor bo'lgach IKKINCHI bosishda ulashiladi (`navigator.share` faqat bosish ichida). Telegram ichida fayl faqat https havoladan saqlanadi → `/api/app/recapfile` → `/rf/…` (vaqtinchalik disk, 1 soat, 12 MB, soatiga 12 ta). Instagram havola stikerini tashqaridan qo'yib bo'lmaydi — havola nusxalanadi, foydalanuvchi stikerga joylaydi. Maxfiylik: `/y/yr…` faqat ulashish/nusxalash bosilganda yaratiladi (`chart_share` kind='yr', kalit — HMAC, bir odam/yil bitta), $ faqat belgilansa; jurnal foizi doim. Test: units `yearly_recap`, smoke 708, `tests/recap_fixture.py`.
- 709: Sarxisob videosi **4K 60 fps** (egasi so'rovi). `recap3d.js` `Q`: 2160×3840@60 (20 Mbit/s, ~70 MB) → 1080×1920@60 → 720×1280@30 — kodlovchi qo'llamasa, xato bersa yoki birinchi 46 kadr bo'yicha tayyorlash 240 s dan (`SLOW`) oshsa keyingisiga tushadi; chiqqan sifat tugmada yoziladi. Rasm (`still`) ham 4K; jonli rolik ekran aniqligida (1080p gacha), sekin telefonda faqat 3D qatlam 0.6×. Chizish mantiqiy 720×1280 da (`size(k)` masshtab), iz (motion blur) kadr tezligiga bog'liq emas. `/api/app/recapfile` diskka oqim bilan yozadi: fayl ≤120 MB, jami ≤2 GB, 1 soat; uzilgan yuklash yarim fayl qoldirmaydi. Instagram Stories'ni o'zi pastroq sifatga siqadi. Test: smoke 709, units `yearly_recap`.
- 710: Sarxisob avtomatik o'tmaydi (egasi: «har bir kadrning oxiri karta sifatida saqlanib tursin, ekranga bosganda keyingi slaydga o'tsin»). `recap3d.js` `stops` — har bo'lim oxiri (yozuvlar so'nishidan oldin); `held` da vaqt to'xtaydi, 3D narsalar joyida sekin harakatlanadi (`idle`/`amp`, yarim kadr tezligi). `next`/`prev`: o'ng 72% — keyingi, chap 28% — orqaga; oxirida bosilsa boshidan. Ochiq sahifada ham shunday. Kamaytirilgan harakat (`calm`) — faqat kartalar. «Rasmni saqlash» — hozir ekrandagi karta (4K). Stories videosi to'xtamasdan ketadi. Test: smoke 710.
- 711: Sarxisob tovushlari (egasi: «skillar orasida bor sfxlar yuklaganman, shundan foydalan»). Manba — delta-prop `.claude/skills/video-sfx` va `ghost-editor` (faqat o'qildi); repo ochiq bo'lgani uchun FAQAT CC0 va Pixabay tovushlari (`static/recap3d/SFX-LICENSES.txt`), Epidemic/ElevenLabs/manbasi noma'lumlari olinmadi. Bitta sprite `sfx.mp3` (~390 KB, faqat tovush yoqilganda yoki video tayyorlanganda yuklanadi), `SFX` xaritasi [boshlanish, uzunlik, cho'qqi, dB]. `CUES` — rolik jadvalidan hisoblanadi, tovush cho'qqisi zarba vaqtiga tushadi, sham ohangi natija bilan ko'tariladi, bo'lim boshidan oldin boshlanmaydi (karta turganda). Ilovada boshida o'chiq (`P.sound`, karnay tugmasi). Video: `P.audio` (OfflineAudioContext) → AAC; qurilma AAC kodlamasa video ovozsiz. Test: smoke 711.
- 712: Guruh va kanal sarxisobi alohida (egasi so'rovi). `api_recap` `ws` — faqat egasi/admin (`_can`); `_recap_ws`: shu ish joyining signallari (%), a'zolar soni, o'rtacha R; `kind` group/channel → `recap.WT` (11 tur, alohida nomlar), `*_ws`/`*_group`/`*_channel` matnlari, 7-bo'lim «Qanday guruh/kanal», yakunda va ochiq sahifada `paymembers.join_url`. Kalit alohida (`recap:<yil>:ws<id>`). Bosh sahifada tanlangan guruh kartasi, profilda har guruh/kanalga karta. Shaxsiy sarxisob endi faqat shaxsiy jurnalni oladi (ilgari egasining guruh signallari ham nomzod edi). Yangi tur nomi → `glyphs.json` qayta yasaladi. Test: units/smoke 712.
- 713: Sarxisob birinchi kirishda **bir marta butun ekranda** o'zi ochiladi (egasi so'rovi), keyin faqat karta-tugmadan. `/api/app/me` `yr` = `_recap_show` (`yrseen:<yil>:<uid>` sozlamasi, server tomonda — qurilmalar o'rtasida ham bir marta; shaxsiy sarxisob ochilganda yoziladi). Aniq havola (tab/g/sym/startapp) yoki kompyuter qobig'i (EMB) ichida ochilmaydi. Reklama oynasi (`admMaybe`) shu payt chiqmaydi. Ilovada (`own`) oxirgi karta — treyder turi («O'z sarxisobingizni ko'ring» kadri faqat video va ochiq sahifada); unda «Ulashish va saqlash» → oddiy ko'rinish. **3-yanvar 00:00 (Toshkent)** dan (`recap.cards_only`) avtomatik: animatsiya, tovush va video yo'q — faqat kartalar (rasm ulashiladi), katta ko'rsatish to'xtaydi, `/rf` dagi videolar o'chiriladi va yangisi qabul qilinmaydi (`recap_sweep_loop`, 10 daqiqada). 31-yanvardan keyin sarxisob yopiladi (708). Test: units/smoke 713.
- 714: 713 katta ko'rsatishi `?tab=home` manzilida ham ochiladi — bu tabni ilovaning o'zi (`saveNav`) manzilga yozadi, aniq havola emas. Test: smoke 713.
- 715: **Ovozli xabarlar** (egasi: «TP/SL va limitga tekkanda, pozitsiya yopilganda, alertga tekkanda ovoz chiqarsin — "order filled" kabi»). `static/voice/ev.js` — ilova va kompyuter qobig'i (`desk.html`) uchun bitta skript: `/api/app/ev` long-poll (25 s), `ev-<til>-<ovoz>.mp3` spritelar — 10 ta to'plam, odam o'zi tanlaydi (`tc_voice_p`; faqat tanlangani yuklanadi). **Standart doim egasining ovozi** («Asosiy»: `uz-m`/`en-m`, tili ilova tilidan; ovoz uning ruxsati bilan). ElevenLabs: «Dilzoda» `uz-f`, «Mia» `en-f`; Kokoro-82M (Apache 2.0): `en-1..6` Luna/Sky/Emma/Bella/Nora/Michael, xabar oynasi. O'zimizning ichki freymlar jim, bir nechta oynadan bittasi gapiradi (`navigator.locks`), birinchi bosishgacha brauzer ovozga ruxsat bermaydi. Sozlama qurilmada (`tc_voice`, standart yoqilgan): Profil → «Sozlamalar» oynasi (`apSet` — ilova tili ham shu yerda) va kompyuter Sozlamalari. Server `notify.py`: `ev_push` faqat ilovasi ochiq (`LIVE`, 40 s) odamga; `live_loop` (2 s) — Binance oqim xotirasidan (REST yo'q; mark narx 20 s kesh — IP limiti ≤30 weight/daq), boshqa birjalar va Dip Funded ochiq pozitsiya/order bo'lsa 15 s, jurnal signallari 5 s (`db.signals_recent`; qo'lda yopish TP/SL deyilmaydi — narx darajaga solishtiriladi), simulyator 8 s (`webapp.paper_check` — panel yopiq bo'lsa ham). Alert 8 s. `_cex_tick` hisob bo'yicha qulf bilan (tez va oddiy aylanish ikki marta xabar yubormasin); tez rejimda o'zgarish 1.2 s dan keyin qayta o'qiladi (TP order/pozitsiya hodisalari alohida keladi). Telegram xabari avvalgidek va ilova ochiq bo'lsa tezroq. Ilova yopiq/telefon qulflangan bo'lsa ovoz yo'q — Telegram xabari. Test: units `voice_events`, smoke 715. Yo'l-yo'lakay: `webapp.html`da bir xil nomli ikki funksiya jim bosib ketardi — indikator sozlamalarida G'oyalar yozuvlari chiqardi (`idT` ×2 → `isT`); endi `jscheck.py` takror nomni rad etadi.
- 716: **Replay kelajakni ko'rsatmaydi**. `indApply`/`lwVdRefresh`/`ichSvg` shamlarni `g.c`dan (to'liq) olardi — kechikib kelgan javobda kelajak chizilardi; TPO, footprint, bubbles, DOM Levels, likvidatsiya xaritasi, aysberg qatlamlari replay vaqtini umuman bilmasdi. Endi: `rpC(g)` — shamlar, `rpD(D, dur)` — server qatlami, `rpEnd(g)` — to'xtagan sham yopilishi. **Yangi indikator qo'shilsa shu uchtasidan foydalansin** (`g.c`/`LW.xxD` to'g'ridan emas). «Hozir» holati (order book, T&S, avto tahlil) replay'da yashirin; savdo belgilari va g'oyalar ham vaqt bo'yicha.
- 717: Sarxisob **har birja uchun alohida** (egasi so'rovi; ilgari birjalar bitta sonda qo'shilardi). `_recap_stats` → `all` {birja | dipfunded | journal | paper: statistika}, `alts` [kalit, savdo soni]; ochilganda eng ko'p savdoli manba. `api_recap` `ex` — bitta manba, havola kaliti ham alohida (`recap:<yil>:<uid>:<ex>`; `ex` siz — eski kalit). Ilovada rolik ostida `yrAlts` tugmalari; Bosh sahifada birja tanlangan bo'lsa «Binance sarxisobi» kartasi. Birja nomi salom qatorida (`public.ex` → `view.hello`). Test: units/smoke 717.
- 718: Sarxisob videosi Telegram'da GIF bo'lib qolardi — iPhone brauzeri AAC kodlay olmaydi (`AudioEncoder` yo'q), tovushsiz MP4'ni esa Telegram GIF'ga aylantiradi. `P.track`: qurilma AAC → server (`/api/app/recapaac`, PCM → ADTS, `imageio-ffmpeg`, bir vaqtda 2 ta) → jim yo'lak; **MP4 da tovush yo'lagi har doim bor**. «Asl sifatda fayl qilib olish» (`yrFile`): `recapfile` + `X-Send: 1` → `_recap_doc` bot chatiga hujjat (`disable_content_type_detection`, 49 MB gacha), bo'lmasa `downloadFile`; Telegram'dan tashqarida oddiy yuklab olish. Shu chegaraga sig'ishi uchun 4K 20 → 12.5 Mbit/s (~45 MB; SSIM 0.9982 / 0.9988). SELFCHECK ffmpeg'ni ham tekshiradi. Test: units/smoke 718.
- 719: Video tovushi **butunlay serverda** yig'iladi (iPhone'da 718 dan keyin ham jim edi: brauzerning `OfflineAudioContext`/`AudioEncoder` yo'li ishonchsiz — server so'rovi umuman kelmagan). `recap3d.js` `P.cues` (hodisalar ro'yxati) → `/api/app/recapaac` {len, cues} → `webapp.recap_aac` (numpy + ffmpeg, `sfx.mp3` dan; ~1.5 s) → ADTS. Telefon tovush KODLAMAYDI — bu yo'lni qaytarmang. Olinmasa bir marta qayta, keyin jim yo'lak va ogohlantirish (`nosnd`). Yuklangan video logda: «Sarxisob videosi: N MB, tovush=ha/yoq». `CUES`/`SFX` o'zgarsa ikkala tomon bir xil sprite'dan foydalanadi. Test: units/smoke 718.
- 720: Sarxisob fayli **bo'laklab** yuklanadi (egasida 42 MB bitta so'rov sekin internetda 15–18 MB da uzilib, bekor bo'lardi). `yrUp`: 1 MB bo'laklar, `X-Up`/`X-Off`/`X-Len`; server `{have}` qaytaradi, uzilsa 8 martagacha o'zi urinadi, keyingi bosishda qolgan joyidan davom etadi; tugmada foiz. Bo'lak faqat to'liq kelganda yoziladi; yakuniy ish (`_recap_done`, botga yuborish) alohida vazifa (`_RF_DONE`) — aloqa uzilsa ham fayl BIR marta yuboriladi. Birja tugmalari (`yrTo`) tarixga yozilmaydi: ✕ yopadi. Test: units/smoke 718.
- 721: Hajm profili ko'rinishi **«Odamchalar»** (egasining «Hajm profili» videosidagidek: ustun o'rniga odamchalar). `vt:'ppl'` → `vpPpl`: qatordagi son ∝ hajm (hajm bor joyda kamida 1), xaridor/sotuvchi ulushi rangda va aralash, value area tashqarisi xira. Ingichka qatorlar birlashadi, balandlari safga bo'linadi; jami `S2.cap` (900; seans profilida 1500/seanslar) — 4 ta `path.vpp`, <1 ms. Qayerda: AVP/FRVP «Hajm» sozlamasi, Sessions VP, `svp` indikatori (yangi `vt` maydoni), chizish asboblari `xpp`/`xfp`. Odamcha — hajm ulushi, haqiqiy odamlar soni emas. Test: smoke 721.
- 722: «Odamchalar» **taxminsiz** (egasi: «hammasi aniq bo'lsin, tahmin bo'lmasin»). 721 da sham hajmi narx bo'yicha teng taqsimlanardi. Endi `trprof.py` — Binance spot'ning har bir bitimi (`data-api` aggTrades; soni `l-f+1`, tomoni `m`), 1000 talik o'zgarmas sahifalar (id bo'yicha, LRU 1500), `/api/app/ppl`. Yopilgan qism birja shamlari yig'indisiga (bitim soni, hajm, taker xarid) solishtiriladi — mos kelmasa `mis`, chizilmaydi. Chegaralar: `MAX_PAGES` (katta oraliq → `big` + bitim soni), `W_MAX` 3000/daq (Binance chegarasi 6000; IP grafik shamlari bilan umumiy). Ilovada `ppNeed`/`ppPump` (bitta so'rov, 400 ms jimlik, ochiq oraliq 15 s da), `vpPpl` — xaridor va sotuvchi alohida, «1 odamcha = N bitim», har qatorda ikkala aniq son; ingichka qatorlar faqat butunligicha qo'shiladi; POC/VA ham shu bitimlardan. Binance spot bo'lmagan grafikda odamcha yo'q, sababi yoziladi. Odam soni emas — bitim soni (birja kimligini bermaydi). Futures — 2-bosqich (jonli oqimdan yozib borish kerak). Test: units `exact_people`, smoke 722, SELFCHECK bitimlar.
- 723: «Odamchalar» oralig'i 31 kungacha. Tugagan UTC kunlar — Binance kunlik arxividan (`data.binance.vision/data/spot/daily/aggTrades`, so'rov limitisiz): `trprof._day` → diskka oqim bilan → `trparse.py` **alohida jarayonda** (~1 s / 1 mln qator, veb to'xtamaydi) → `.npy` (`_DIR`, 2 GB, LRU; deployda o'chadi). Bugun va hali chiqmagan kun — aggTrades sahifalari; ulanish bitim id'si bo'yicha, uzilish mumkin emas; butun oraliq shamlarga solishtiriladi. Yuklash fonda (`_J`): 8 s da tugamasa `part` + foiz, mijoz 1.5 s da qayta so'raydi, 60 s so'ralmasa bekor. `W_MAX` ga yetsa kutadi. 404 — 30 daqiqa qayta so'ralmaydi. Test: units (arxiv + sahifa), smoke 722 (43%).
- 724: Order book devorlari bot xabarlari **sukut bo'yicha o'chiq** (egasi: «o'chirib qo'yaylik, keyin o'chirib yoqadigan funksiya»). Sabab: DOM Levels «Bot xabarlari» belgisi indikator sozlamasi — bir coinda yoqilsa ochilgan har coin (5 tagacha) o'zi obuna bo'lardi (`wallSync`), umumiy o'chirgich yo'q edi. Endi bosh o'chirgich `bot_settings` `wall_on:<uid>`: `db.wall_alerts_all` faqat yoqilganlarni oladi (coin obunalari o'chmaydi). Yoqish joyi: Profil → Sozlamalar (`wallRow`), kompyuter Sozlamalari, yoki coin belgisini qo'lda yoqish (`set`+`on`); grafik ochilishidagi avtomatik `set` yoqmaydi. `_wall_scan` 10 daqiqadan uzoq tanaffusda holatni yangidan boshlaydi (soxta «olib tashlandi» bo'lmasin). Test: units/smoke 724.
- 725: Admin'ga **davriy «Server hisoboti» yo'q** — xabar faqat haqiqiy nosozlikda (egasi: «30 daqiqalik hisobotni to'xtatib, faqat xatolik bo'lganda»). `monitor.py`: `_PAT` = Binance IP bloki (418 / «banned until»), hisob oqimi 10 daqiqadan beri ishlamayapti, SELFCHECK xato; ERROR darajasidagi yozuvlar (mijoz aloqani uzgani — `aiohttp.server` + ConnectionError — kirmaydi); relay `/stats` ketma-ket 3 daqiqa javob bermasa. BnBusy, daqiqalik -1003/429, oddiy WARNING — faqat logda. Tekshiruv har daqiqada, bir xil xato soatiga ko'pi bilan bir marta. 21–28 dekabr loglarida bu qoidaga faqat bitta hodisa tushadi: 27-dek 15:32–15:47 UTC Binance fyuchers IP bloki. `cex` xizmatining watch patterns'ida `monitor.py` yo'q — monitor o'zgarsa `cexrelay.py` ham o'zgarishi kerak. SELFCHECK narx/shamda xato deyishdan oldin 15 s dan keyin bir marta qayta urinadi (staging'da soat almashganda Bybit ETH shami bir marta bo'sh kelgan). Bot servisi loglari kuzatilmaydi. Test: backend, units 725.
- 726: **Binance fyuchers IP bloki (418)**: 27-dek 15:32 UTC (16 daq) va 28-dek 12:53 UTC (44 daq). O'lchov (relay, daqiqama-daqiqa): ikkala blokdan oldin bizning yuk o'smagan — kirish trafigi 7–18 MB/daq bir tekis, yangi HTTPS ulanishlar 28-dekda ~36–62/daq, 27-dekda ~92–123/daq, `fapi` DNS so'rovlari ham bir tekis. 208.77.246.240 Railway'ning umumiy IP'si (668e) → limitni boshqa mijozlar to'ldirgan bo'lishi ehtimoli katta (og'irlik bo'yicha isboti yo'q). **Bizning xato**: 429/418 dan keyin ham hisob so'rovlari va oqim qayta ulanishlari yuborilaverardi — 636c dagi `RATE_HOOK` HTTP 429/418 da chaqirilmasdi (`_req` undan oldin xato berardi). Endi `cex._req`: 429 (−1015 dan tashqari — bitta hisobning order limiti) / 418 da `bn_hold` Retry-After muddatini qo'yadi, shu vaqtgacha GET va listenKey yuborilmaydi (o'sha -1003 xatosi — `pos_err` yo'li o'zgarmagan), order yuborish/bekor qilish to'xtatilmaydi; `cexrelay.bn_get` bilan ikki tomonlama. Jurnalda «oxirgi 60 s da bizdan N so'rov» — keyingi blokda yuk kimniki ekani shundan ko'rinadi. To'liq yechim — faqat bizga tegishli chiquvchi IP (egasi qarori, foydalanuvchilar kalitidagi IP ro'yxati o'zgaradi). Test: units `bn_hold_stop`.
- 727: **Binance uchun alohida chiquvchi IP (o'chiq turibdi, `BN_PROXY_URL` berilguncha hech narsa o'zgarmaydi)**. Sabab: 726 — Railway IP'si umumiy, hujjati alohida IP'ni kafolatlamaydi. `tools/bnproxy.sh` — Singapurdagi kichik Ubuntu serverda squid: faqat CONNECT `*.binance.com:443`, parol + faqat asosiy relay IP'laridan (`RELAY_IPS`), jurnalsiz; TLS uchma-uch — kalitlar serverda ko'rinmaydi. `cex._px_send`: hisob/savdo so'rovlari avval yangi IP'dan; kalitning IP ro'yxatida u yo'q bo'lsa (-2015) — eski IP, soatiga bir marta o'qish so'rovi bilan qayta tekshiriladi (`_PX_OLD`, faqat xotirada); server ishlamasa 60 s eski IP. **Order ikki marta ketmaydi**: eski IP'dan faqat birinchisi aniq bajarilmaganda (ulanish/proksi rad etgan yoki -2015/451); javob yo'qolsa (ReadTimeout) — xato. Kalit faqat yangi IP'da bo'lib server o'chsa — `net` (kalit «buzilgan» deb belgilanmaydi). 726 limit hisobi har IP uchun alohida (`fut@px`). Ochiq bozor so'rovlari (`cexrelay.bn_get`) eski IP'da qoladi. Yoqish: `cex` → `BN_PROXY_URL` (maxfiy), `web` → `BN_PROXY_IP` (ulanish oynasida Binance uchun birinchi ko'rsatiladi, eski IP'lar qoladi); relay jurnalida «binance-fut@yangi-ip=200». Test: units `bn_proxy`, smoke 727; squid sozlamasi lokal haqiqiy squid bilan sinalgan.
- 728: Yillik sarxisob **PDF** — har foydalanuvchiga bot chatiga (egasi so'rovi). `recap_pdf.py` (matplotlib, A4 vektor): har manbaga 2 sahifa, savdosizga 1; $ ko'rsatiladi (fayl faqat egasiga boradi). `webapp.recap_pdf_loop` (stagingda yo'q), holat `recappdf:<yil>`: yo'q → adminga haqiqiy namuna + «Hammaga yuborish» tugmasi → `go` → `done` va hisobot. Har odamga bir marta (`yrpdf:<yil>:<uid>`, belgi yuborishdan oldin; qayta ishga tushsa davom etadi). Manba — bazadagi tarix, birjaga so'rov yo'q; Dip Funded javob bermasa (`miss`) 10 daqiqadan keyin qayta; birja ulangan, lekin savdosi topilmagan odamga yuborilmaydi («savdo qilmadingiz» yolg'on bo'lishi mumkin). Test: units `728`.
- 729: Dip Funded Yangi yil aksiyasi posti bot foydalanuvchilariga (egasi so'rovi). Rasm va matnlar delta-prop `NEW_YEAR_GIFTS` dan aynan (`announce/2027-01-dipfunded/`), tugma → dipfunded.com/gifts. `bot.dfny_preview_job` — avval adminga uch tilda ko'rinish va «Hammaga yuborish»; `adm:dfny` → `run_broadcast` (`dfny` — har kimga o'z tilida). Bir marta (`dfny_2027`), 8-yanvar 00:00 (Toshkent) dan keyin yuborilmaydi. Test: units `729`.
- 730: Dip Funded Yangi yil aksiyasi ilova va botda (egasi: «tugmasiga joylashtir, reklamani ham joriy qil, ko'proq ko'rinsin»). 553 dagi Black Friday bloki (`BF`, muddati o'tgan) Yangi yilga almashtirildi: bosh sahifa va Dip Funded bo'limida rasmli banner (`bfBan`, `landing/ad_ny_{uz,ru,en}.webp` — delta-prop og-gift), Dip Funded tugmalarida «5 ta sovg'a» belgisi (`bfTag`), katta reklama oynasida ulushi ≥60% (w 12 / qolgani 8) va aksiya davomida kompyuterda 3, telefonda 4 soatda 1 marta (odatda 6/12), grafik chetida har ikkinchisi. Banner/oynada «Sovg'ani ochish» — 1-quti shu yerning o'zida ochiladi (`bfTap`, 1,000 DIP — hamma uchun bir xil, nygift.PRIZES[1]), keyingi bosish Dip Funded'ga olib boradi: hisobga yozish faqat u yerda, tashqi API yo'q. Bot: `df_btn_text` (menyu tugmasi), `_df_open` (to'liq matn + «Sovg'ani ochish»). Hammasi 8-yanvar 00:00 (Toshkent) da o'zi yo'qoladi (`BF.e`, `DFNY_END`). Test: units/smoke 730.
- 731: Ommaviy xabarlar ilovalarda ham (egasi: «pc va mobil app web app ga ham xabar boradigan qilaylik»). Bot tarqatganda (`adm:bcgo`, `_dfny_go`) xabar `app_msgs` jadvaliga ham yoziladi (`_bc_app_take/_bc_app_save`: matn, 1-rasm, 1-https havola; 3 kun; matnsiz video — yozilmaydi). Ilova: `static/voice/ev.js` `msgs()` — `/app` va `desk.html` uchun bitta; ochilganda va 5 daqiqada bir `/api/app/msgs`, karta `#tcmsg`; yopilsa `app_msg_seen` (boshqa qurilmada qayta chiqmaydi). Boshqa oyna ochiq bo'lsa kutadi, `admMaybe` ham uni kutadi. Yangi installer/APK kerak emas. Ilova YOPIQ bo'lsa telefon/kompyuterga push bormaydi — buning uchun Firebase va yangi APK kerak. Test: units/smoke 731.
- 732: Dip Funded'dagi AQSh aksiyalari grafigi bo'sh edi (egasi: AALUS skrinshoti). Sabab: 17.12 dan Dip Funded haqiqiy aksiyalarni tiker + «US» belgisi bilan beradi (AAL → AALUS), biz esa shamni MEXC/Binance'dan `AALUSUSDT` deb so'rardik. Endi `dfcandles` `df:1` va «…US» — `dipfunded.eq_klines` (Dip Funded'ning ochiq `/account/trade/market/klines`, kalitsiz, faqat o'qish): 30 s kesh, jonli 5 s, 10m/30m/2h/1w/1M yig'iladi. Cheklovlar manbadan: eng kichik sham 5 daqiqa (1m/2m/3m da ham 5 daqiqalik), hajm yo'q, tarix ≤500 sham. 400 — aksiya emas → oddiy yo'l. Test: units 732.
- 733: Narx alertlari Dip Funded aksiyalarida va indekslarda ishlamasdi. Aksiya: «AALUSUSDT · crypto» bo'lib saqlanar, birjada narx yo'q — hech qachon ishlamasdi. Indeks: ilova `mkt:'ix'` yuborardi, server o'qimay «SPX» ni `SPXUSDT` (boshqa token!) qilardi. Endi `price_alerts.mkt` = `dfs` (Dip Funded hisobi va narx `dipfunded.eq_klines` da bor; `alReq` yuboradi, `alKey.m` o'zgarmaydi — order flow unga tayanadi) yoki `ix` (`_ix_price`, 60 s kesh). Eski `crypto` yozuvli aksiya alertlari: birjada topilmasa narx Dip Funded'dan. Test: units 733.
- 734: Aktiv almashganda grafik ko'rinmay qolardi (egasi: BTC 49500 dan keyin DASH). Sabab: narx o'qi qo'lda surilsa grafik `autoScale:false` bo'ladi va bu holat shu sahifadagi keyingi aktivga o'tib ketardi. Endi `lwData` yangi aktivning birinchi shamlari kelganda `psReset()` (barcha yo'llar: wlGo, cxSym, dfSym). TF almashganda qo'lda qo'yilgan shkala saqlanadi. Test: smoke 734 (haqiqiy surish, telefon va kompyuter).
