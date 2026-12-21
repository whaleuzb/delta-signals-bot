"""Signal kuzatuvchi dvigatel.

Har bir ochiq signal uchun oxirgi tekshiruvdan beri kelgan 1m shamlarni ketma-ket
"qayta o'ynatadi". Shu sabab bot 45 soniya uxlagan bo'lsa ham hech bir teginish
o'tkazib yuborilmaydi.
"""
import logging
import time
from datetime import datetime, timedelta, timezone

import config
import db
import exchange
import futures
import parsing

log = logging.getLogger(__name__)



class _Offline:
    """308: Twelve Data olib tashlandi. Eski `forex`/`stock` bozorli yozuvlar uchun
    jim zaxira — shamlar bo'sh, narx yo'q (hech kim tarmoqqa chiqmaydi, chaqiruvchilar
    bo'sh javobni allaqachon to'g'ri qayta ishlaydi)."""
    @staticmethod
    async def klines(*_a, **_k):
        return []

    @staticmethod
    async def last_price(*_a, **_k):
        return None


_offline = _Offline()


def provider(market: str):
    """market bo'yicha narx manbai: fyuchers — MEXC kontraktlari (198), aks holda
    MEXC spot. Eski forex/aksiya (Twelve Data, 308 da olib tashlandi) — `_offline`."""
    if market in ("forex", "stock"):
        return _offline
    if market == "futures":
        return futures
    return exchange


_AGG = {"2m": ("1m", 2), "3m": ("1m", 3), "10m": ("5m", 2), "2h": ("1h", 2)}
_BASE_MS = {"1m": 60_000, "5m": 300_000, "1h": 3_600_000}


_MISS: dict = {}     # 662: (manba, juftlik, tf) -> bo'sh qaytgan vaqt (monotonic)


async def klines_any(market: str, pair: str, start_ms: int, tf: str, end_ms: int | None,
                     limit: int = 200, only: str | None = None, info: dict | None = None) -> list:
    """388-390/399: grafiklar uchun (terminal, guruh posti) shamlar — bozorning o'z manbaidan, bo'sh kelsa keyingisidan.
    crypto: Binance spot -> MEXC spot -> MEXC fyuchers; futures: MEXC fyuchers -> Binance -> MEXC spot.
    `only` — faqat shu manba (grafik tarixi sahifalari birinchi sahifa manbaidan chiqmasin: aralashsa
    shamlar "sakraydi"); `info["src"]` — qaysi manba ishlatilgani.
    399: `start_ms` sham chegarasiga tushiriladi — MEXC chegarada bo'lmagan startTime ga BO'SH javob beradi
    va grafik boshqa bozor shamlariga o'tib ketardi (GRASS, ACU, SPCXON: "real grafikka o'xshamaydi")."""
    import exchange as _ex
    import futures as _fu
    if tf in _AGG:
        # 404: birjada yo'q TF (2m, 3m, 10m, 2h) — kichigidan yig'iladi; asosiy shamlar oxirgi 1000 tasi bilan cheklanadi
        base, k = _AGG[tf]
        bms = _BASE_MS[base]
        if end_ms is not None:
            start_ms = max(start_ms, end_ms - 999 * bms)
        cs = await klines_any(market, pair, start_ms, base, end_ms, limit=1000, only=only, info=info)
        out, cur = [], None
        for c in cs:
            b = c.open_ms - c.open_ms % (k * bms)
            if cur is None or cur.open_ms != b:
                cur = exchange.Candle(b, c.open, c.high, c.low, c.close, b + k * bms - 1, c.volume)
                cur.tb = getattr(c, "tb", None)
                out.append(cur)
            else:
                cur.high, cur.low, cur.close = max(cur.high, c.high), min(cur.low, c.low), c.close
                cur.volume += c.volume
                cur.tb = cur.tb + c.tb if cur.tb is not None and getattr(c, "tb", None) is not None else None
        return out[-limit:]
    start_ms = max(start_ms, 1_483_228_800_000)      # 2017-01-01 — juda eski startTime'ni birjalar rad etadi
    if tf == "1M":
        # oylik sham oy boshida (UTC) ochiladi
        d = datetime.fromtimestamp(start_ms / 1000, timezone.utc)
        start_ms = int(datetime(d.year, d.month, 1, tzinfo=timezone.utc).timestamp() * 1000)
    step = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000, "1h": 3_600_000,
            "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000, "1M": 2_592_000_000}.get(tf, 60_000)
    off = 4 * 86_400_000 if tf == "1w" else 0          # haftalik sham dushanba 00:00 UTC
    if tf != "1M":
        start_ms = start_ms - ((start_ms - off) % step)
    first = provider(market)
    if market == "crypto":
        order = [(_ex.bn_klines, "binance"), (_ex.klines, "exchange"), (_fu.klines, "futures")]
    elif market == "futures":
        order = [(_fu.klines, "futures"), (_ex.bn_klines, "binance"), (_ex.klines, "exchange")]
    elif market.startswith("x:"):                       # 564: tanlangan birja (relay orqali)
        import xex
        order = [(xex.kfn(market), market)]
    else:
        order = [(first.klines, getattr(first, "__name__", "?"))]
    if only:
        order = [o for o in order if o[1] == only] or order[:1]
    elif len(order) > 1:
        # 665: hech bir manbada yo'q juftlik (GOLDUSDT) — 2 daqiqa qayta so'ralmaydi (har 2 s da 3 manba × ogohlantirish edi)
        if time.monotonic() - _MISS.get(("*", pair, tf, market), -1e9) < 120:
            return []
        # 662: shu juftlik/TF uchun yaqinda bo'sh qaytgan manba (keyingisi ishlagan) 10 daqiqa so'ralmaydi — jonli
        # yangilanish har 2 s da MEXC/Binance'dan bo'sh javob kutmaydi (loglarda «ma'lumot yo'q» shovqini ham yo'qoladi)
        nowm = time.monotonic()
        keep = [o for o in order if nowm - _MISS.get((o[1], pair, tf), -1e9) > 600]
        order = keep or order
    tried = []
    for i, (fn, name) in enumerate(order):
        try:
            cs = await fn(pair, start_ms, limit=limit, tf=tf, end_ms=end_ms)
        except Exception:
            log.warning("Grafik shamlari olinmadi (%s %s, %s)", pair, tf, name, exc_info=True)
            cs = []
        if cs and end_ms is not None and not only and len(order) > 1 and end_ms - cs[-1].open_ms > 3 * step \
                and end_ms > int(time.time() * 1000) - 2 * step:
            # 401: joriy oyna so'ralgan, lekin manba eskirgan shamlar berdi (oxirgisi 3 shamdan ko'p orqada) — keyingisi
            log.info("Grafik: %s %s (%s) eskirgan shamlar (oxirgisi %s) — keyingi manba", pair, tf, name, cs[-1].open_ms)
            cs = []
        if cs and name == "binance" and not only and len(order) > 1:
            # bir xil tiker Binance va MEXC'da boshqa tanga bo'lishi mumkin — joriy narx 1.5% dan ko'p farq qilsa
            # (bir xil tangada farq odatda 0.1-0.3%) Binance ishlatilmaydi. Faqat oxirgi shamlar sahifasida.
            fresh = end_ms is None or end_ms - cs[-1].open_ms <= 3 * step
            try:
                ref = await (_fu if market == "futures" else _ex).last_price(pair) if fresh else None
            except Exception:
                ref = None
            if ref and abs(cs[-1].close - ref) / ref > 0.015:
                log.info("Binance %s narxi mos emas (%s vs %s) — MEXC ishlatiladi", pair, cs[-1].close, ref)
                cs = []
        if not cs:
            tried.append(name)
            continue
        if cs:
            if tried and not only:
                if len(_MISS) > 3000:
                    _MISS.clear()
                for nm in tried:
                    _MISS[(nm, pair, tf)] = time.monotonic()
            if i:
                log.info("Shamlar zaxira manbadan: %s %s <- %s", pair, tf, name)
            if info is not None:
                info["src"] = name
            return cs
    if not only and len(order) > 1 and len(tried) == len(order):
        _MISS[("*", pair, tf, market)] = time.monotonic()
    return []


def allocation(n: int) -> list[float]:
    """TP soniga qarab ulushlarni normallashtirish."""
    base = config.TP_ALLOCATION[:n] or [1.0]
    if len(base) < n:
        base = base + [base[-1]] * (n - len(base))
    total = sum(base)
    return [x / total for x in base]


def pnl_at(side: str, entry: float, price: float) -> float:
    """Spot uchun toza foiz (1x, leverage yo'q)."""
    if side == "LONG":
        return (price - entry) / entry * 100
    return (entry - price) / entry * 100


def base_units(sig) -> float:
    """Pozitsiyaning joriy jami hajmi (190). Birlik: depozit rejimida $
    (`alloc_amount`), aks holda boshlang'ich pozitsiya = 1."""
    if sig["units"] is not None:
        return float(sig["units"])
    if sig["alloc_amount"] is not None:
        return float(sig["alloc_amount"])
    return 1.0


def first_units(sig) -> float:
    return float(sig["units_first"]) if sig["units_first"] is not None else base_units(sig)


def avg_entry(entry: float, units: float, price: float, add: float) -> float:
    """Qo'shimcha kirishdan keyingi o'rtacha narx — MIQDOR bo'yicha (birjadagi
    kabi): jami hajm / jami miqdor. Oddiy o'rtacha emas: shunda
    `pnl_at(o'rtacha) × jami hajm` har bir kirishning pul natijasi
    yig'indisiga ANIQ teng bo'ladi (LONG ham, SHORT ham)."""
    return (units + add) / (units / entry + add / price)


async def process(sig) -> list[dict]:
    """Bitta signalni yangilaydi. Yuz bergan hodisalar ro'yxatini qaytaradi."""
    symbol = sig["symbol"]
    side = sig["side"]
    entry = float(sig["entry"])
    # `sl` (demak `sl_initial`/`tps` ham) NULL bo'lishi mumkin — foydalanuvchi
    # "avval faqat limit, TP/SL limit aktivlashgandan keyin" so'ragan (limit
    # sehrgar oqimi endi shunday ishlaydi). Bunday holda TP/SL HALI UMUMAN
    # MAVJUD EMAS, shuning uchun ularni "tegdi" deb hisoblashning iloji yo'q —
    # bu signal #126/#127'dagi "hali limitga kelmagandi ham TP bilan yopildi"
    # muammosining eng ISHONCHLI, tub yechimi.
    awaiting_tpsl = sig["sl"] is None
    # Kuzatuv ISHNI BOSHLAGAN paytdagi qator versiyasi. Oxirida
    # `save_progress()` shuni tekshiradi: odam orada stop ko'chirgan yoki
    # pozitsiyaning bir qismini yopgan bo'lsa, kuzatuvning eskirgan
    # natijasi YOZILMAYDI (`db.save_progress` izohiga qarang).
    rev_prev = sig["rev"]
    sl = float(sig["sl"]) if sig["sl"] is not None else None
    sl_init = float(sig["sl_initial"]) if sig["sl_initial"] is not None else None
    tps = [float(x) for x in sig["tps"]] if sig["tps"] else []
    alloc = allocation(len(tps)) if tps else []

    tp_hit = sig["tp_hit"]
    filled = float(sig["filled_pct"])
    realized = float(sig["realized_pct"])
    status = sig["status"]
    ambiguous = sig["ambiguous"]

    is_first_poll = sig["last_checked_ms"] is None
    start_ms = sig["last_checked_ms"] or int(sig["created_at"].timestamp() * 1000)
    # 308: eski forex/aksiya signali (MEXC ekvivalenti topilmagan) — kuzatilmaydi.
    if sig["market"] in ("forex", "stock"):
        return []
    # `end_ms` — MAJBURIY. MEXC (va forex/aksiya provayderlari, bir xil
    # imzo) FAQAT `startTime` berilganda (`endTime`siz) uni DEYARLI E'TIBORGA
    # OLMAYDI — o'rniga eng SO'NGGI `limit` (standart 500) shamni, HOZIRDAN
    # orqaga sanab, qaytaradi (bu allaqachon #47/#50'da GRAFIK chizish uchun
    # hujjatlashtirilgan, lekin o'sha yerda "Kuzatuv bunga duch kelmaydi,
    # u doim 'hozirgacha' o'qiydi" deb NOTO'G'RI taxmin qilingan edi).
    # YANGI signalning ENG BIRINCHI tekshiruvida `start_ms` (`created_at`)
    # HAM "hozir"ga teng — demak kutilgan oyna DEYARLI BO'SH (bir necha
    # soniya), lekin MEXC baribir OXIRGI 500 DAQIQALIK (8+ soatlik!) tarixni
    # qaytaradi — kuzatuv bu butun eski tarixni "signal yaratilgandan
    # keyin sodir bo'lgan" deb NOTO'G'RI "qayta o'ynatib", entry/TP/SL'ni
    # SOATLAB OLDINGI narxlarga nisbatan "tegdi" deb hisoblardi (signal
    # #133'da aniq kuzatildi va Railway logi bilan ISBOTLANDI: "TP tegdi"
    # deb hisoblangan sham signal yaratilishidan 6 soat 14 daqiqa OLDIN
    # edi). `end_ms` berilsa MEXC oynani ANIQ `[start_ms, end_ms]`ga
    # cheklaydi — bu butun toifadagi xatoni ILDIZIDAN yo'q qiladi (#129'dagi
    # "bitta chegarasiz shamni o'tkazib yuborish" — bu YETARLI EMAS edi,
    # chunki butun QAYTGAN massiv, faqat birinchi shami emas, eski edi).
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    prov = provider(sig["market"])
    if sig.get("backfill"):
        # Eski signal (197): oyna 500 daqiqadan uzun — MEXC endTime berilganda
        # ham oynaning OXIRIDAGI 500 shamni qaytarishi mumkin, o'rtadagi tarix
        # o'tkazib yuborilardi. Shu sabab bo'laklab: har siklda keyingi 500
        # sham. 1m tarix shuncha orqaga saqlanmagan bo'lishi mumkin (#489,
        # MEXC fyuchers 48 kun oldin uchun bo'sh qaytardi) — shunda o'sha
        # oyna 15m, keyin 1h shamlar bilan (teginish baribir low/high'dan
        # aniqlanadi; bir shamda ham TP, ham SL bo'lsa — odatdagi `ambiguous`).
        candles = []
        for tf, dur in (("1m", 60_000), ("15m", 900_000), ("1h", 3_600_000)):
            candles = await prov.klines(symbol, start_ms + 1, tf=tf,
                                        end_ms=min(now_ms, start_ms + 500 * dur))
            if candles:
                if tf != "1m":
                    log.info("Eski signal #%s %s: 1m yo'q, %s shamlar ishlatildi",
                             sig["id"], symbol, tf)
                break
    else:
        candles = await prov.klines(symbol, start_ms + 1, end_ms=now_ms)
    # Oxirgi qaytgan sham hali TO'LIQ YOPILMAGAN bo'lishi mumkin — MEXC
    # (va forex/aksiya provayderlari) joriy shakllanayotgan (hali davom
    # etayotgan) shamni ham qaytaradi, `close_ms`si hozirdan KEYIN bo'lsa
    # ham. Bunday shamning low/high'i HALI YAKUNIY EMAS — signal #134'da
    # ANIQ kuzatildi: entry narxga sham shakllanishining KEYINGI (hali
    # so'ralmagan) qismida tegib, lekin poll o'sha ONDA shamni "tekshirdim"
    # deb `last_checked_ms`ni uning to'liq close_ms'iga o'rnatib qo'ygan —
    # keyingi pollarda bu sham QAYTA SO'RALMAGANI uchun HAQIQIY teginish
    # ABADIY yo'qolib qolgan (signal butun umri davomida PENDING qolib
    # ketgan, garchi narx bir necha marta entryga tegib o'tgan bo'lsa ham).
    # Shu sabab HALI yopilmagan oxirgi sham(lar) BUTUNLAY tashlab
    # yuboriladi — keyingi pollda (u haqiqatan yopilgach, YAKUNIY low/high
    # bilan) qaytadan so'raladi.
    while candles and candles[-1].close_ms > now_ms:
        candles = candles[:-1]
    if not candles:
        if sig.get("backfill"):
            # Bo'lakni o'tkazib yubormaymiz (429/uzilish ham bo'sh qaytaradi —
            # tarix yo'qolardi); keyingi siklda shu joydan qayta so'raladi.
            log.warning("Eski signal #%s %s: %s dan sham kelmadi — qayta urinamiz",
                        sig["id"], symbol, start_ms)
        return []

    events: list[dict] = []
    # Qo'shimcha limitlar (190) — faqat to'liq ochiq pozitsiyada to'ladi.
    pend = []
    if status == "ACTIVE" and filled == 0:
        pend = [dict(a) for a in await db.signal_adds(sig["id"], "PENDING")]
    units_now = base_units(sig)
    units0 = first_units(sig)
    entry_first = float(sig["entry_first"]) if sig["entry_first"] is not None else entry
    alloc_delta = 0.0
    filled_ids: list[int] = []
    opened_at = sig["opened_at"]
    closed_at = None
    exit_price = None
    last_ms = start_ms

    for idx, c in enumerate(candles):
        last_ms = c.close_ms

        # Signalning ENG BIRINCHI (hali hech qachon tekshirilmagan) sikli —
        # `start_ms` (`created_at`) 1 daqiqalik shamlar chegarasiga DEYARLI
        # HECH QACHON to'liq tushmaydi (signal tasodifiy soniyada yaratiladi).
        # MEXC bunday holda so'ralgan vaqtni O'Z ICHIGA olgan TO'LIQ (boshidan)
        # shamni qaytaradi — ya'ni SIGNAL YARATILISHIDAN OLDINGI narx harakati
        # ham shu shamning high/low'iga kirib qolishi mumkin. Shu shamga
        # ishonib entry/SL/TP tekshirish signal HALI MAVJUD BO'LMAGAN paytdagi
        # narxni "tegdi" deb noto'g'ri hisoblashi mumkin edi (foydalanuvchi:
        # "hali limitga kelmagandi ham, qanday TP bilan yopildi?" — signal
        # #126'da kuzatilgan naqsh). Shu sabab BITTA — ENG BIRINCHI va
        # chegaraga to'liq tushmagan — sham xavfsizlik uchun UTKAZIB
        # YUBORILADI (`last_ms` baribir yangilanadi — qayta so'ralmaydi);
        # tekshiruv KEYINGI, signal yaratilgandan keyin TO'LIQ boshlangan
        # shamdan davom etadi. Keyingi barcha chaqiriqlarda `start_ms`
        # (`last_checked_ms`) doim aynan bir shamning `close_ms`'idan
        # olinadi — shu sabab chegaraga TUSHGAN bo'ladi, bu muammo faqat
        # signalning ENG BIRINCHI tekshiruvida yuz beradi.
        if idx == 0 and is_first_poll and c.open_ms < start_ms:
            log.info(
                "Signal #%s %s: ENG BIRINCHI sham (open=%s) yaratilishdan (created=%s) "
                "OLDIN boshlangani uchun O'TKAZIB YUBORILDI (low=%.10g high=%.10g)",
                sig["id"], symbol, c.open_ms, start_ms, c.low, c.high)
            continue

        # --- 1. Entryga tegdimi ---
        if status == "PENDING":
            if c.low <= entry <= c.high:
                status = "ACTIVE"
                opened_at = datetime.fromtimestamp(c.open_ms / 1000, timezone.utc)
                events.append({"type": "OPEN", "price": entry, "needs_tpsl": awaiting_tpsl})
                log.info(
                    "Signal #%s %s: ENTRY TO'LDI @ %.10g — sham open=%s close=%s "
                    "(low=%.10g high=%.10g), signal yaratilgan=%s, entry=%.10g",
                    sig["id"], symbol, entry, c.open_ms, c.close_ms, c.low, c.high,
                    start_ms, entry)
            else:
                # Diagnostika (#134 shikoyati: "limitga keldi lekin
                # aktivlashmadi"; muammo hal qilingan — endi DEBUG, 191) — PENDING holatda TEGMAGAN har bir shamni
                # ham yozadi, entry qanchaga yetmay qolganini ko'rsatish
                # uchun. Faqat entryga YAQIN (0.5% ichida) shamlar uchun —
                # aks holda log haddan tashqari ko'payib ketardi.
                near = min(abs(c.low - entry), abs(c.high - entry)) / entry
                if near < 0.005:
                    log.debug(
                        "Signal #%s %s: PENDING, entryga TEGMADI — sham "
                        "open=%s close=%s (low=%.10g high=%.10g), entry=%.10g "
                        "(farq=%.4f%%)",
                        sig["id"], symbol, c.open_ms, c.close_ms, c.low, c.high,
                        entry, near * 100)
            # Entry TO'LGAN shamning O'ZIDA SL/TP TEKSHIRILMAYDI — Market
            # order (ACTIVE holatda BOSHLANADI, "kirish shami" degan tushuncha
            # umuman yo'q) bilan IZCHIL xatti-harakat uchun. Sabab: "low<=
            # entry<=high" sharti bajarilgan BITTA shamning ICHIDA SL (yoki
            # TP) ham tegib qolishi mumkin (masalan kirish narxiga yaqin —
            # kichik % — stopda oddiy narx shovqinining o'zi yetadi), lekin
            # OHLC'dan ICHKI tartibni (avval kirdimi, keyin tegdimi, yoki
            # aksincha) BILIB BO'LMAYDI. Foydalanuvchi: "kichik foizlarda
            # stop qo'yilsa, kirish bilan bir vaqtda zumda yopilib
            # qolyapti" — keyingi shamdan tekshirish shu muammoni yo'qotadi.
            continue

        if status != "ACTIVE":
            break

        if awaiting_tpsl:
            # 225: futures — TP/SL hali yo'q bo'lsa ham likvidatsiya bor:
            # narx likvidatsiya narxiga tegsa pozitsiya yopiladi (-100%).
            liq = parsing.liq_price(side, entry, sig["leverage"] if "leverage" in sig.keys() else None)
            if liq is not None and ((c.low <= liq) if side == "LONG" else (c.high >= liq)):
                rest = max(0.0, 1.0 - filled)
                realized += rest * pnl_at(side, entry, liq)
                filled = 1.0
                exit_price = liq
                status = "SL"
                closed_at = datetime.fromtimestamp(c.close_ms / 1000, timezone.utc)
                events.append({"type": "STOP", "price": liq, "was_be": False, "liq": True})
                log.info("Signal #%s %s: likvidatsiya @ %.10g (x%s)", sig["id"], symbol,
                         liq, sig["leverage"])
                break
            # Kirish to'ldi, lekin TP/SL hali kiritilmagan (foydalanuvchi
            # javob berishi kutilmoqda — bot.py AWAITING_TPSL orqali) —
            # SL/TP HALI MAVJUD EMAS, shuning uchun tekshirishning ma'nosi
            # yo'q. Foydalanuvchi javob bergach (`db.set_tp_sl`), keyingi
            # pollda `sig["sl"]` endi NULL bo'lmaydi va odatdagidek davom
            # etadi.
            continue

        # --- 1b. Qo'shimcha limitlar (190) ---
        # Limit stop bilan joriy narx orasida qo'yiladi (bot tekshiradi),
        # ya'ni narx stopga borguncha avval limitdan o'tadi — shu sabab
        # to'lish SL tekshiruvidan OLDIN. TP esa bu shamda TEKSHIRILMAYDI:
        # sham ichida avval pastga (limit) keyin tepaga (TP) bordimi yoki
        # aksincha — OHLC'dan bilib bo'lmaydi (1-qadamdagi "kirish shami"
        # qoidasi bilan bir xil konservativ yondashuv).
        add_filled_now = False
        if pend and filled == 0:
            for a in sorted(pend, key=lambda x: -float(x["price"]) if side == "LONG"
                            else float(x["price"])):
                p = float(a["price"])
                if (c.low <= p) if side == "LONG" else (c.high >= p):
                    u = float(a["units"])
                    entry = avg_entry(entry, units_now, p, u)
                    units_now += u
                    if a["usd"]:
                        alloc_delta += u
                    filled_ids.append(a["id"])
                    pend.remove(a)
                    add_filled_now = True
                    events.append({"type": "ADD", "price": p, "avg": entry,
                                   "ratio": u / units0})
                    log.info("Signal #%s %s: qo'shimcha limit to'ldi @ %.10g, o'rtacha %.10g",
                             sig["id"], symbol, p, entry)

        # --- 2. Shu shamda SL va TP holati ---
        sl_touched = (c.low <= sl) if side == "LONG" else (c.high >= sl)
        nxt = tps[tp_hit] if tp_hit < len(tps) else None
        tp_touched = (not add_filled_now and nxt is not None
                      and ((c.high >= nxt) if side == "LONG" else (c.low <= nxt)))

        if sl_touched or tp_touched:
            log.info(
                "Signal #%s %s: sham open=%s close=%s (low=%.10g high=%.10g) — "
                "sl_touched=%s(%.10g) tp_touched=%s(%s), entry to'lgan vaqt=%s",
                sig["id"], symbol, c.open_ms, c.close_ms, c.low, c.high,
                sl_touched, sl, tp_touched, nxt, opened_at)

        if sl_touched and tp_touched:
            ambiguous = True
            # OCO order'lardagi kabi — TAXMIN qilish o'rniga (faqat kripto
            # uchun, forex/aksiyada bunday ochiq individual savdo ma'lumoti
            # yo'q) HAQIQIY savdolarni (`exchange.resolve_touch_order()`)
            # ko'rib, qaysi biri chindan OLDIN tegilganini aniqlashga
            # harakat qilamiz. Aniq javob topilmasa (savdo yo'q, tarmoq
            # xatosi, yoki bitta savdoning o'zi ikkalasini ham "tegdi" deb
            # ko'rsatsa) — ESKI konservativ (SL birinchi) taxminga qaytadi.
            resolved = None
            if sig["market"] == "crypto":
                try:
                    resolved = await exchange.resolve_touch_order(
                        symbol, c.open_ms, c.close_ms, side, sl, nxt)
                except Exception:
                    log.warning("Sham ichidagi tartibni aniqlashda xato (#%s %s)",
                               sig["id"], symbol, exc_info=True)
                    resolved = None
            if resolved == "TP":
                # HAQIQIY savdolar TP ANIQ oldin tegilganini ko'rsatdi — SL
                # bekor qilinadi (pastdagi "--- 3. SL ---" bloki `sl_touched`
                # ga qaraydi, `tp_touched`ga EMAS, shuning uchun aynan shu
                # bayroqni o'chirish SHART — aks holda quyidagi tekshiruv
                # baribir SL sifatida yopib qo'yardi).
                sl_touched = False
            elif config.CONSERVATIVE_SAME_CANDLE:
                tp_touched = False

        # --- 3. SL ---
        if sl_touched:
            rest = max(0.0, 1.0 - filled)
            realized += rest * pnl_at(side, entry, sl)
            filled = 1.0
            exit_price = sl
            status = "BREAKEVEN" if abs(sl - entry) < 1e-12 else ("TP" if tp_hit else "SL")
            closed_at = datetime.fromtimestamp(c.close_ms / 1000, timezone.utc)
            events.append({"type": "STOP", "price": sl, "was_be": abs(sl - entry) < 1e-12})
            break

        # --- 4. TP lar (bitta shamda bir nechtasi tegishi mumkin) ---
        while tp_touched:
            price = tps[tp_hit]
            # Ulush qolgan to'ldirilmagan qism bilan cheklanadi. Qo'lda QISMAN
            # yopish qo'shilgach bu shart bo'ldi: aks holda filled_pct 1 dan
            # oshib, foiz ikki marta hisoblanardi. Qo'lda aralashuv bo'lmasa
            # min() hech narsani o'zgartirmaydi (alloc yig'indisi aynan 1).
            share = min(alloc[tp_hit], max(0.0, 1.0 - filled))
            realized += share * pnl_at(side, entry, price)
            filled += share
            tp_hit += 1
            events.append({"type": "TP", "n": tp_hit, "price": price,
                           "share": share, "running": realized, "at_ms": c.close_ms})

            # `tp_hit < len(tps)` SHART: aks holda YAGONA (yoki oxirgi) TP
            # TP1'ning o'zida bajarilganda ham (pozitsiya SHU YERDA 100%
            # yopilayotgan bo'lsa ham) keraksiz "stop breakeven'ga
            # ko'chirildi" xabari yuborilardi — mantiqsiz, chunki yopilgan
            # pozitsiyaning stopi endi umuman ahamiyatsiz.
            if (tp_hit == 1 and config.MOVE_SL_TO_BE_AFTER_TP1 and sl != entry
                    and tp_hit < len(tps)):
                sl = entry
                events.append({"type": "BE", "price": entry})

            if tp_hit >= len(tps):
                status = "TP"
                filled = 1.0
                exit_price = price
                closed_at = datetime.fromtimestamp(c.close_ms / 1000, timezone.utc)
                break

            nxt = tps[tp_hit]
            tp_touched = (c.high >= nxt) if side == "LONG" else (c.low <= nxt)

        if status == "TP":
            break

    # --- 5. Muddati o'tgan PENDING ---
    if status == "PENDING":
        age = datetime.now(timezone.utc) - sig["created_at"]
        if age > timedelta(days=config.EXPIRE_DAYS):
            status = "EXPIRED"
            closed_at = datetime.now(timezone.utc)
            events.append({"type": "EXPIRED"})

    # --- 6. Yakuniy hisob ---
    pnl = r = None
    if status in ("TP", "SL", "BREAKEVEN"):
        pnl = round(realized, 4)
        # 225: likvidatsiyada TP/SL bo'lmagan bo'lishi mumkin (sl_init None).
        risk = abs(entry - sl_init) / entry * 100 if sl_init is not None else 0
        r = round(pnl / risk, 3) if risk > 0 else None

    avg = None
    if filled_ids:
        avg = {"entry": entry, "units": units_now, "units_first": units0,
               "entry_first": entry_first, "alloc_delta": alloc_delta,
               "filled_ids": filled_ids}
    saved = await db.save_progress(sig["id"], {
        "sl": sl, "rev_prev": rev_prev, "tp_hit": tp_hit, "filled_pct": round(filled, 6),
        "realized_pct": round(realized, 4), "status": status,
        "opened_at": opened_at, "closed_at": closed_at, "exit_price": exit_price,
        "pnl_pct": pnl, "r_multiple": r, "last_checked_ms": last_ms,
        "ambiguous": ambiguous, "avg": avg,
        # Pozitsiya yopildi yoki qismi yopildi — kutayotgan limitlar endi
        # ma'nosiz (o'rtachalash faqat to'liq ochiq pozitsiyaga).
        "cancel_adds": status not in ("PENDING", "ACTIVE") or filled > 0,
    })
    if not saved:
        # Qator orada o'zgargan — hech narsa yozilmadi, hodisalar ham
        # yuborilmasin (keyingi siklda yangi holat bilan qaytadan).
        return []
    # 320: TP tegishlari — grafikda sotuv belgisi (vaqt va narx)
    for e in events:
        if e.get("type") == "TP" and e.get("share", 0) > 0:
            try:
                await db.add_fill(sig["id"], datetime.fromtimestamp(e["at_ms"] / 1000, timezone.utc),
                                  float(e["price"]), float(e["share"]), "tp")
            except Exception:
                log.warning("TP belgisi yozilmadi (#%s)", sig["id"], exc_info=True)
    # 228: likvidatsiya alohida belgilanadi (hisobotlarda "💥 Likvidatsiya").
    if any(e.get("liq") for e in events):
        await db.mark_liquidated(sig["id"])

    for e in events:
        e["signal_id"] = sig["id"]
        e["workspace_id"] = sig["workspace_id"]
        e["symbol"] = symbol
        e["final_pnl"] = pnl
        e["r"] = r
        e["closes"] = False
    if events and status in ("TP", "SL", "BREAKEVEN"):
        events[-1]["closes"] = True
    return events


async def close_now(sig_id: int) -> dict | None:
    """Ochiq signalni joriy bozor narxida qo'lda (TP/SL kutmasdan) yopadi."""
    sig = await db.get_signal(sig_id)
    if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
        return None

    if sig["status"] == "PENDING":
        await db.cancel_signal(sig_id, "CANCELLED")
        return {"type": "MANUAL_CLOSE", "signal_id": sig_id, "workspace_id": sig["workspace_id"],
                "symbol": sig["symbol"], "status": "CANCELLED", "pnl": None, "r": None,
                "price": None}

    # fresh=True — bu narx savdoning YAKUNIY natijasi sifatida bazaga yoziladi,
    # shuning uchun ko'rsatuv uchun mo'ljallangan qisqa keshdan olinmaydi.
    # Xato bo'lsa None qaytaramiz: chaqiruvchi buni allaqachon "narx olinmadi"
    # deb aniq xabar qiladi, umumiy xato ekranidan ko'ra tushunarliroq.
    # Signal ochiqligicha qoladi — hech narsa buzilmaydi, qayta urinsa bo'ladi.
    try:
        price = await provider(sig["market"]).last_price(sig["symbol"], fresh=True)
    except Exception:
        log.warning("Qo'lda yopishda narx olinmadi (#%s %s)", sig_id, sig["symbol"],
                     exc_info=True)
        return None
    if not price:
        return None

    entry = float(sig["entry"])
    sl_init = float(sig["sl_initial"]) if sig["sl_initial"] is not None else None
    filled = float(sig["filled_pct"])
    realized = float(sig["realized_pct"])
    rest = max(0.0, 1.0 - filled)
    pnl = round(realized + rest * pnl_at(sig["side"], entry, price), 4)
    risk = abs(entry - sl_init) / entry * 100 if sl_init is not None else 0
    r = round(pnl / risk, 3) if risk > 0 else None
    status = "BREAKEVEN" if abs(pnl) < 1e-9 else ("TP" if pnl > 0 else "SL")

    # `rev_prev` ATAYLAB berilmaydi: bu odamning ANIQ "to'liq yopish"
    # buyrug'i — u kuzatuvning oraliqdagi yozuvidan qat'i nazar bajarilishi
    # kerak (`db.save_progress` qulfni `rev_prev` yo'q bo'lganda o'tkazadi).
    await db.save_progress(sig_id, {
        "cancel_adds": True,   # yopildi — kutayotgan qo'shimcha limitlar (190) bekor
        "sl": float(sig["sl"]) if sig["sl"] is not None else None, "tp_hit": sig["tp_hit"], "filled_pct": 1.0,
        "realized_pct": pnl, "status": status,
        "opened_at": sig["opened_at"], "closed_at": datetime.now(timezone.utc),
        "exit_price": price, "pnl_pct": pnl, "r_multiple": r,
        "last_checked_ms": sig["last_checked_ms"], "ambiguous": sig["ambiguous"],
    })
    return {"type": "MANUAL_CLOSE", "signal_id": sig_id, "workspace_id": sig["workspace_id"],
            "symbol": sig["symbol"], "status": status, "pnl": pnl, "r": r, "price": price}


async def partial_close(sig_id: int, portion: float, _retry: bool = False) -> dict | None:
    """Ochiq pozitsiyaning bir QISMINI joriy narxda yopadi (masalan 50%).

    TP tegishi bilan bir xil hisob: ulush * shu narxdagi foiz `realized_pct` ga
    qo'shiladi, `filled_pct` oshadi. Qolgan qism odatdagidek kuzatilaveradi —
    TP/SL o'z ishini davom ettiradi.

    Ulush qolgan qismdan oshib ketsa (yoki unga teng bo'lsa) signal to'liq
    yopiladi, chunki yopilmagan hech narsa qolmaydi."""
    sig = await db.get_signal(sig_id)
    if not sig or sig["status"] != "ACTIVE":
        return None

    filled = float(sig["filled_pct"])
    rest = max(0.0, 1.0 - filled)
    share = min(max(0.0, portion), rest)
    if share <= 1e-9:
        return None

    # fresh=True — bu narx natijaga yoziladi, ko'rsatuv keshidan olinmaydi.
    try:
        price = await provider(sig["market"]).last_price(sig["symbol"], fresh=True)
    except Exception:
        log.warning("Qisman yopishda narx olinmadi (#%s %s)", sig_id, sig["symbol"],
                     exc_info=True)
        return None
    if not price:
        return None

    entry = float(sig["entry"])
    sl_init = float(sig["sl_initial"]) if sig["sl_initial"] is not None else None
    realized = float(sig["realized_pct"]) + share * pnl_at(sig["side"], entry, price)
    new_filled = filled + share
    closes = new_filled >= 1.0 - 1e-9

    pnl = r = None
    status = sig["status"]
    closed_at = None
    exit_price = None
    if closes:
        new_filled = 1.0
        pnl = round(realized, 4)
        # 225: likvidatsiyada TP/SL bo'lmagan bo'lishi mumkin (sl_init None).
        risk = abs(entry - sl_init) / entry * 100 if sl_init is not None else 0
        r = round(pnl / risk, 3) if risk > 0 else None
        status = "BREAKEVEN" if abs(pnl) < 1e-9 else ("TP" if pnl > 0 else "SL")
        closed_at = datetime.now(timezone.utc)
        exit_price = price

    ok = await db.save_progress(sig_id, {
        "cancel_adds": True,   # qismi yopildi — o'rtachalash endi yo'q (190)
        "sl": float(sig["sl"]) if sig["sl"] is not None else None, "rev_prev": sig["rev"], "tp_hit": sig["tp_hit"],
        "filled_pct": round(new_filled, 6), "realized_pct": round(realized, 4),
        "status": status, "opened_at": sig["opened_at"], "closed_at": closed_at,
        "exit_price": exit_price, "pnl_pct": pnl, "r_multiple": r,
        "last_checked_ms": sig["last_checked_ms"], "ambiguous": sig["ambiguous"],
    })
    if not ok:
        # Kuzatuv aynan shu daqiqada qatorni yangilagan (masalan TP tegdi).
        # Bir marta QAYTA urinamiz — endi yangi holat bilan, ya'ni qolgan
        # ulush to'g'ri hisoblanadi. Ikkinchi marta ham bo'lmasa, tugma
        # "yopib bo'lmadi" deydi va odam qaytadan bosadi (jimgina noto'g'ri
        # ish qilishdan ko'ra shunisi xavfsiz).
        if _retry:
            log.warning("Qisman yopish yozilmadi (#%s) — qator band", sig_id)
            return None
        log.info("Qisman yopish paytida qator o'zgargan (#%s) — qayta urinamiz", sig_id)
        return await partial_close(sig_id, portion, _retry=True)

    try:   # 320: qo'lda qisman yopish — grafikda sotuv belgisi
        await db.add_fill(sig_id, datetime.now(timezone.utc), float(price), float(share), "manual")
    except Exception:
        log.warning("Qisman yopish belgisi yozilmadi (#%s)", sig_id, exc_info=True)
    return {"type": "PARTIAL_CLOSE", "signal_id": sig_id,
            "workspace_id": sig["workspace_id"], "symbol": sig["symbol"],
            "share": share, "price": price, "running": round(realized, 4),
            "filled": round(new_filled, 6), "closes": closes,
            "status": status, "pnl": pnl, "r": r}


async def reopen_signal(sig_id: int) -> dict | None:
    """Xato sabab (masalan jonli narxni tekshirmasdan qo'lda kiritilgan,
    allaqachon "tegilgan" stop — #121'dagi holat) bir zumda yopilib qolgan
    signalni ACTIVE holatiga qaytaradi.

    `filled_pct`/`realized_pct` qo'lda kiritilmaydi — yopilishdan OLDIN
    HAQIQATAN tegilgan TP'lar asosida (`tp_hit`/`tps`/`entry`/`side`dan)
    qat'iy QAYTA hisoblanadi, xato yopilishning o'zi hissasi butunlay olib
    tashlanadi (`cmd_tuzat`dagi bilan bir xil falsafa — statistika hech kim
    tekshira olmaydigan qo'lyozmaga aylanmasligi kerak). `sl` xavfsiz
    `sl_initial`ga qaytariladi (aynan shu yopilishga sabab bo'lgan xato
    stopni saqlab qolish ma'nosiz). `last_checked_ms` HOZIRGA o'rnatiladi —
    aks holda keyingi tekshiruvda ESKI (allaqachon "tegilgan" holatni
    ko'rsatuvchi) shamlar qayta o'ynatilib, signal yana zumda yopilib
    qolardi.

    Faqat YOPIQ (TP/SL/BREAKEVEN) signal uchun ishlaydi — aks holda `None`
    (allaqachon ochiq yoki topilmagan signalni "qaytarish" ma'nosiz)."""
    sig = await db.get_signal(sig_id)
    if not sig or sig["status"] not in ("TP", "SL", "BREAKEVEN"):
        return None

    entry = float(sig["entry"])
    sl_init = float(sig["sl_initial"]) if sig["sl_initial"] is not None else None
    side = sig["side"]
    tps = [float(x) for x in sig["tps"]]
    tp_hit = sig["tp_hit"]
    alloc = allocation(len(tps))

    filled_before = sum(alloc[:tp_hit]) if tp_hit else 0.0
    realized_before = sum(alloc[i] * pnl_at(side, entry, tps[i]) for i in range(tp_hit))

    prev_pnl = sig["pnl_pct"]
    prev_alloc_amount = sig["alloc_amount"]

    await db.save_progress(sig_id, {
        "cancel_adds": True,   # yopildi — kutayotgan qo'shimcha limitlar (190) bekor
        "sl": sl_init, "tp_hit": tp_hit, "filled_pct": round(filled_before, 6),
        "realized_pct": round(realized_before, 4), "status": "ACTIVE",
        "opened_at": sig["opened_at"], "closed_at": None, "exit_price": None,
        "pnl_pct": None, "r_multiple": None,
        "last_checked_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
        "ambiguous": False,
    })
    await db.mark_liquidated(sig_id, False)     # 228: qayta ochildi
    return {"type": "REOPEN", "signal_id": sig_id, "workspace_id": sig["workspace_id"],
            "symbol": sig["symbol"],
            "prev_pnl": float(prev_pnl) if prev_pnl is not None else None,
            "alloc_amount": float(prev_alloc_amount) if prev_alloc_amount is not None else None,
            "leverage": sig["leverage"]}


async def run_once() -> list[dict]:
    out = []
    # Ro'yxat bir marta olinadi, LEKIN har bir signal ishlashdan oldin
    # QAYTA o'qiladi. Sabab: bitta siklda o'nlab signal bo'lishi va har biri
    # birjaga chiqishi mumkin — oxirgisiga navbat kelganda snapshotdagi
    # ma'lumot o'nlab soniya eskirgan bo'ladi. Shu orada odam stop
    # ko'chirgan yoki TP/SL kiritgan bo'lsa, kuzatuv eski holat bilan
    # ishlab, xulosani ham eski stop bo'yicha chiqarardi.
    for row in await db.live_signals():  # barcha workspace'lar
        try:
            sig = await db.get_signal(row["id"])
            if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
                continue          # oraliqda qo'lda yopilgan/bekor qilingan
            out += await process(sig)
        except Exception:
            log.exception("Signal #%s kuzatuvida xato", row["id"])
    return out
