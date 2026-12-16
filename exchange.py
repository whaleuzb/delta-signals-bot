"""MEXC Spot public API. API key kerak emas.

Binance Futures (fapi.binance.com) Railway serverining hududini 451 bilan
bloklagani uchun MEXC'ga o'tildi. MEXC'ning /api/v3 spot API'si Binance
spot API bilan deyarli bir xil shaklda javob beradi (klines, exchangeInfo,
ticker/price) — shu sabab bu fayl tuzilishi saqlanib qoldi.
"""
import time
import logging
from dataclasses import dataclass

import httpx
import config

log = logging.getLogger(__name__)
_NOSYM: dict = {}       # 691: MEXC spot'da yo'q juftlik -> aniqlangan vaqt
_NOLOG: dict = {}
NOSYM_TTL = 600
_client = httpx.AsyncClient(base_url=config.EXCHANGE_BASE, timeout=15)
# Faqat `volume_ticker_24hr()` uchun — Binance Futures (fapi.binance.com)
# ilgari Railway hududini 451 bilan bloklagan edi (yuqoridagi izohga
# qarang), lekin bu SPOT API (api.binance.com), boshqa domen — foydalanuvchi
# so'rovi bilan sinaladi ("Binance'da pul ko'p aylanadi" — savdo hajmi
# portlashini Binance ma'lumotidan aniqlash MEXC'dan ancha aniqroq).
_binance_client = httpx.AsyncClient(base_url="https://api.binance.com", timeout=15)
_binance_blocked_until = 0.0

_symbols: set[str] = set()
_symbols_ts: float = 0.0
# Online, lekin `isSpotTradingAllowed=False` juftliklar ham kiradi (188).
# MEXC RealStocks tokenlarini (MRNAONUSDT, AAPLONUSDT…) shunday belgilaydi:
# API orqali savdo yopiq, ilovada esa oddiy savdo qilinadi, narx va shamlar
# API'da bor (187-banddagi log: status='1', isSpotTradingAllowed=False).
_online: set[str] = set()


@dataclass
class Candle:
    open_ms: int
    open: float
    high: float
    low: float
    close: float
    close_ms: int
    volume: float = 0.0


async def valid_symbols() -> set[str]:
    """exchangeInfo 1 soatga keshlanadi."""
    global _symbols, _symbols_ts
    if _symbols and time.time() - _symbols_ts < 3600:
        return _symbols
    global _online
    r = await _client.get("/api/v3/exchangeInfo")
    r.raise_for_status()
    _online = {
        s["symbol"] for s in r.json()["symbols"]
        if str(s.get("status", "")).upper() in ("1", "ENABLED", "TRADING")
    }
    # status: MEXC "1" qaytaradi, lekin hujjatlarda "ENABLED" ham uchraydi —
    # ikkalasini ham qabul qilamiz. Agar bir kun yozilishi yana o'zgarsa,
    # butun ro'yxat bo'shab qolib BARCHA signallar rad etilishi mumkin edi;
    # asosiy shart baribir isSpotTradingAllowed.
    _symbols = {
        s["symbol"] for s in r.json()["symbols"]
        if s.get("isSpotTradingAllowed")
        and str(s.get("status", "")).upper() in ("1", "ENABLED", "TRADING")
    }
    _symbols_ts = time.time()
    return _symbols


def normalize(raw: str) -> str:
    """btc, Btc, BTC/USDT, "BTC USDT", BTC_USDT, BTCUSDT.P -> BTCUSDT

    Ajratgichlar (bo'sh joy, _, /, -, :) tashlanadi — odamlar juftlikni
    juda xilma-xil yozadi va ularning hammasi bir xil narsani bildiradi."""
    s = raw.upper().strip()
    for ch in ("/", "-", ":", "_", " ", "\t", " "):
        s = s.replace(ch, "")
    for suf in (".P", "PERP"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    if not s.endswith(config.QUOTE):
        s += config.QUOTE
    return s


# Umumiy ro'yxatda YO'Q, lekin alohida tekshiruvdan o'tgan juftliklar
# (187). Qiymat — tekshirilgan vaqt; salbiy natija qisqa muddat eslanadi,
# shunda bir xil noto'g'ri nom har safar birjaga so'rov yubormaydi.
_probed_ok: dict[str, float] = {}
_probed_no: dict[str, float] = {}
_PROBE_OK_TTL = 3600.0
_PROBE_NO_TTL = 600.0


async def _probe(symbol: str) -> bool:
    """Umumiy `exchangeInfo` ro'yxatidan tushib qolgan juftlikni ALOHIDA
    tekshiradi (187).

    Foydalanuvchi: "ba'zi aktivlar MEXC'da bor, lekin botda chiqmayapti"
    (masalan MRNAONUSDT — RealStocks bo'limidagi tokenlashgan aksiya,
    ilovada savdo qilinadi). Umumiy ro'yxat `isSpotTradingAllowed` va
    `status` bo'yicha filtrlanadi; bunday tokenlarda bu maydonlar boshqacha
    bo'lishi mumkin. Bot uchun haqiqiy shart esa bitta: juftlik bo'yicha
    NARX va SHAMLAR olinadimi (kuzatuv `klines` bilan ishlaydi). Shu ikkisi
    bo'lsa — qabul qilinadi. Umumiy ro'yxat nega uni o'tkazib yuborgani
    logga yoziladi (keyinchalik filtrni aniqlashtirish uchun)."""
    now = time.time()
    if now - _probed_ok.get(symbol, 0) < _PROBE_OK_TTL:
        return True
    if now - _probed_no.get(symbol, 0) < _PROBE_NO_TTL:
        return False
    try:
        price = await last_price(symbol, fresh=True)
        ok = bool(price and price > 0)
        if ok:
            now_ms = int(now * 1000)
            ok = bool(await klines(symbol, now_ms - 7 * 86_400_000, limit=5, tf="1h"))
        if ok:
            try:
                r = await _client.get("/api/v3/exchangeInfo", params={"symbol": symbol})
                info = next((x for x in (r.json().get("symbols") or [])
                             if x.get("symbol") == symbol), None) if r.status_code == 200 else None
            except Exception:
                info = None
            log.info("MEXC: %s umumiy ro'yxatda yo'q, lekin narx va shamlar bor — qabul "
                     "qilindi (status=%r, isSpotTradingAllowed=%r, permissions=%r)",
                     symbol, info and info.get("status"),
                     info and info.get("isSpotTradingAllowed"),
                     info and info.get("permissions"))
    except Exception:
        # Tarmoq xatosi — "yo'q" deb eslab qolmaymiz, keyingi urinishda qayta.
        log.warning("MEXC: %s alohida tekshirilmadi", symbol, exc_info=True)
        return False
    (_probed_ok if ok else _probed_no)[symbol] = now
    return ok


async def resolve(raw: str, probe: bool = False) -> str | None:
    """`probe=True` — umumiy ro'yxatda bo'lmasa alohida tekshiruv (`_probe`).
    Standart holatda O'CHIQ: har bir notanish so'z birjaga so'rov
    yubormasin; chaqiruvchi uni faqat boshqa manbalar topolmaganda yoqadi."""
    s = normalize(raw)
    if s in await valid_symbols():
        return s
    if not probe:
        return None
    # Ro'yxatda online turibdi (RealStocks tokeni) — alohida so'rov kerak emas.
    if s in _online:
        return s
    return s if await _probe(s) else None


# Metallar (189): MEXC spotda oltin/kumush tokenlari. Ilovada "GOLD(XAUT)",
# "SILVER(XAG)" deb ko'rinadi, API'dagi nomi esa boshqacha bo'lishi mumkin —
# shu sabab bir nechta nomzod, `_online` ro'yxatida BIRINCHI mavjudi olinadi.
_METAL_ALIASES = {
    "XAU": ("XAUTUSDT", "GOLDUSDT", "PAXGUSDT"),
    "GOLD": ("XAUTUSDT", "GOLDUSDT", "PAXGUSDT"),
    "XAG": ("XAGUSDT", "SILVERUSDT", "XAGTUSDT"),
    "SILVER": ("XAGUSDT", "SILVERUSDT", "XAGTUSDT"),
}
_metal_logged = False


def _metal_key(raw: str) -> str:
    s = raw.upper().strip().lstrip("#$")
    for ch in ("/", "-", ":", "_", " ", "\t"):
        s = s.replace(ch, "")
    for suf in ("USDT", "USD"):
        if s.endswith(suf) and len(s) > len(suf):
            s = s[: -len(suf)]
            break
    return s


async def resolve_metal(raw: str) -> str | None:
    """`XAU`/`XAUUSD`/`GOLD` -> MEXC'dagi oltin tokeni, `XAG`/`SILVER` ->
    kumush (189). Foydalanuvchi: "XAU, XAG deb so'raganda avtomatik
    topadigan qila olasanmi?" — MEXC ilovasida GOLD(XAUT), SILVER(XAG).
    Topilmasa None — chaqiruvchi Twelve Data (forex) ga o'tadi."""
    global _metal_logged
    cands = _METAL_ALIASES.get(_metal_key(raw))
    if not cands:
        return None
    await valid_symbols()
    for c in cands:
        if c in _online:
            return c
    if not _metal_logged:
        # Nomzodlarning hech biri yo'q — MEXC'dagi haqiqiy nomlarni bir marta
        # logga yozamiz (keyin nomzodlar ro'yxatini to'g'rilash uchun).
        _metal_logged = True
        near = sorted(x for x in _online
                      if x.startswith(("XAU", "XAG", "PAXG")) or "GOLD" in x or "SILVER" in x)
        log.info("MEXC: metall tokeni topilmadi (%s); o'xshash juftliklar: %s",
                 raw, near[:40])
    return None


async def resolve_stock_token(raw: str) -> str | None:
    """Aksiya tikeri -> MEXC'dagi tokenlashgan aksiya (188).

    Foydalanuvchi: "ON qo'shib yozmasa ham chiqadigan qilsak bo'ladimi?
    Shunda bizda aksiyalar bazasidagi muammo hal bo'lardi." Ya'ni `MRNA`
    yozilsa `MRNAONUSDT`. Bunday aksiya MEXC orqali kuzatiladi (bozor
    `crypto`) — narx va shamlar birjadan, Twelve Data limitlarisiz.
    Faqat keshdagi ro'yxatda qidiruv, tarmoq so'rovi yo'q."""
    s = normalize(raw)
    base = s[: -len(config.QUOTE)]
    if not base or base.endswith("ON"):
        return None
    await valid_symbols()
    cand = f"{base}ON{config.QUOTE}"
    return cand if cand in _online else None


# Ichki timeframe kodi -> MEXC interval nomi. MEXC 1 soatni "60m" deb ataydi.
_INTERVALS = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
              "1h": "60m", "4h": "4h", "1d": "1d", "1w": "1W", "1M": "1M"}   # 392: MEXC haftani "1W" deydi
# Sham davomiyligi (ms) — close_ms ni hisoblash uchun.
_TF_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
          "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000,
          "1M": 2_592_000_000}


async def klines(symbol: str, start_ms: int, limit: int = 500,
                  tf: str = "1m", end_ms: int | None = None) -> list[Candle]:
    """Shamlar. Standart 1m — KUZATUV (tracker.py) aynan shuni ishlatadi va
    o'zgartirilmasligi kerak: 1m'dan yirikroq shamda TP/SL teginishi sham
    ichida yashirinib qolishi mumkin. tf faqat KO'RSATISH (grafik) uchun.

    end_ms — oynaning oxiri. MUHIM: MEXC faqat `startTime` berilganda
    oraliqning BOSHIDAN emas, OXIRIDAN `limit` ta sham qaytaradi (Binance'dan
    farqi shu). Ya'ni o'tmishdagi savdo uchun so'ralgan oyna o'rniga eng
    so'nggi shamlar kelib qolardi va grafik chizilmasdi. `endTime` berilsa
    oyna aniq cheklanadi. Kuzatuv buni sezmaydi — u doim "hozirgacha"
    o'qiydi, shuning uchun end_ms'siz ham to'g'ri ishlaydi."""
    interval = _INTERVALS.get(tf, "1m")
    dur = _TF_MS.get(tf, 60_000)
    if limit > 500 and end_ms is not None:
        # 401: MEXC spot katta oynada (1000 sham) oynaning BOSHIDAN bir necha shamni qaytarib qo'yardi (GRASS 1h:
        # ~25 eski sham, keyin bo'shliq). 500 talik bo'laklarga bo'lib olinadi (MEXC'ning standart limiti).
        out: list[Candle] = []
        cur = start_ms
        while cur <= end_ms and len(out) < limit:
            ce = min(end_ms, cur + 500 * dur - 1)
            part = await klines(symbol, cur, limit=500, tf=tf, end_ms=ce)
            out.extend(c for c in part if not out or c.open_ms > out[-1].open_ms)
            cur = ce + 1
        return out[:limit]
    if time.time() - _NOSYM.get(symbol, -1e9) < NOSYM_TTL:
        return []                       # 691: MEXC'da bunday juftlik yo'q (yaqinda aytgan) — qayta so'ralmaydi
    params = {"symbol": symbol, "interval": interval, "startTime": start_ms,
              "limit": limit}
    if end_ms is not None:
        params["endTime"] = end_ms
    r = await _client.get("/api/v3/klines", params=params)
    if r.status_code == 429:
        log.warning("MEXC rate limit — kutamiz")
        return []
    if 400 <= r.status_code < 500:
        # Odatda juftlik ro'yxatdan chiqarilgan yoki nomi o'zgargan. Bu xato
        # emas, ma'lumot yo'q — traceback ko'tarish o'rniga bo'sh ro'yxat
        # qaytaramiz. Chaqiruvchilar buni allaqachon to'g'ri ishlatadi.
        # 691: «Invalid symbol» — juftlik MEXC'da yo'q (GOLDUSDT, XAUUSDT…): kutilgan holat, xato emas. 10 daqiqa qayta
        # so'ralmaydi, soatiga bir marta INFO. Avval har grafik/jonli so'rovda WARNING (30 daqiqada 50+) va keraksiz so'rov edi
        if "invalid symbol" in r.text.lower():
            _NOSYM[symbol] = time.time()
            if time.time() - _NOLOG.get(symbol, 0) > 3600:
                _NOLOG[symbol] = time.time()
                log.info("MEXC spot'da %s yo'q — %d daqiqa so'ralmaydi", symbol, NOSYM_TTL // 60)
            return []
        k = (symbol, interval)
        if time.time() - _NOLOG.get(k, 0) > 3600:
            _NOLOG[k] = time.time()
            log.warning("MEXC %s: %s %s uchun ma'lumot yo'q", r.status_code, symbol, interval)
        return []
    r.raise_for_status()
    out = []
    for k in r.json():
        open_ms = int(k[0])
        # k[5] — sham hajmi (baza aktivda, masalan BTC, USDT'da emas). Hajm
        # profili (Anchored Volume Profile) uchun ishlatiladi — narx emas,
        # shuning uchun MEXC/Binance formatidagi joylashuvi barqaror.
        volume = float(k[5]) if len(k) > 5 else 0.0
        out.append(Candle(open_ms, float(k[1]), float(k[2]), float(k[3]), float(k[4]),
                          open_ms + dur - 1, volume))
    return out


_PRICE_TTL = 5.0
_price_cache: dict[str, tuple[float, float]] = {}


async def last_price(symbol: str, fresh: bool = False) -> float | None:
    """Qisqa muddatli (5 s) kesh. Sabab: /stats, /symbols, /open kabi buyruqlar
    HAR ochiq signal uchun alohida so'rov yuboradi — 20 ta ochiq signal bo'lsa
    bitta tugma bosilishi 20 ta so'rov demak. Foydalanuvchi buyruqni tez-tez
    bossa MEXC IP bo'yicha rate-limit qo'yadi va bu kuzatuv siklini
    (poll_job → klines) ham buzadi. Kesh shu portlashni bitta so'rovga
    yig'adi, ko'rsatiladigan narx esa eng ko'pi bilan 5 s eskiradi.

    fresh=True — keshni chetlab o'tish; qo'lda yopishda (tracker.close_now)
    ishlatiladi, chunki u yerda narx savdoning YAKUNIY natijasiga yoziladi."""
    if not fresh:
        hit = _price_cache.get(symbol)
        if hit and (time.monotonic() - hit[0]) < _PRICE_TTL:
            return hit[1]
    r = await _client.get("/api/v3/ticker/price", params={"symbol": symbol})
    if r.status_code != 200:
        return None
    price = float(r.json()["price"])
    _price_cache[symbol] = (time.monotonic(), price)
    return price


def _parse_ticker_24hr(data: list) -> dict[str, float]:
    """MEXC va Binance spot API'lari `/api/v3/ticker/24hr` uchun bir xil
    maydon nomlarini (`symbol`/`quoteVolume`) qaytaradi — shu sabab ikkalasi
    ham shu bitta funksiyadan foydalanadi."""
    out: dict[str, float] = {}
    for t in data:
        sym = t.get("symbol", "")
        if not sym.endswith(config.QUOTE):
            continue
        try:
            out[sym] = float(t["quoteVolume"])
        except (KeyError, TypeError, ValueError):
            continue
    return out


async def ticker_24hr() -> dict[str, float]:
    """BARCHA USDT juftliklarining 24 soatlik savdo hajmi (USDT'da),
    BITTA so'rovda — MEXC'dan. Hajm portlashini kuzatish uchun — minglab
    juftlikning har biriga alohida so'rov yubormaslik kerak."""
    r = await _client.get("/api/v3/ticker/24hr")
    r.raise_for_status()
    return _parse_ticker_24hr(r.json())


_plist: tuple[float, list] = (0.0, [])


async def price_list() -> list[tuple[str, float]]:
    """313: ilovadagi juftlik tanlash oynasi — barcha faol USDT spot juftliklari
    (asosiy nom, narx) 24 soatlik hajm bo'yicha kamayib. Bitta so'rov, 60 s kesh."""
    global _plist
    if _plist[1] and time.monotonic() - _plist[0] < 60:
        return _plist[1]
    r = await _client.get("/api/v3/ticker/24hr")
    r.raise_for_status()
    ok = await valid_symbols()
    rows = []
    for t in r.json():
        sym = t.get("symbol", "")
        if not sym.endswith(config.QUOTE) or sym not in ok:
            continue
        try:
            px, vol = float(t["lastPrice"]), float(t.get("quoteVolume") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if px > 0:
            rows.append((vol, sym[: -len(config.QUOTE)], px))
    rows.sort(reverse=True)
    _plist = (time.monotonic(), [(s, p) for _v, s, p in rows])
    return _plist[1]


_tfull: tuple[float, list] = (0.0, [])


async def ticker_full() -> list[list]:
    """455: kompyuter ilovasi skrinneri / issiqlik xaritasi — barcha USDT spot juftliklari
    [nom, narx, 24s %, 24s hajm (USDT), 24s yuqori, 24s past] hajm bo'yicha kamayib. Bitta so'rov, 20 s kesh."""
    global _tfull
    if _tfull[1] and time.monotonic() - _tfull[0] < 20:
        return _tfull[1]
    r = await _client.get("/api/v3/ticker/24hr")
    r.raise_for_status()
    rows = []
    for t in r.json():
        sym = t.get("symbol", "")
        if not sym.endswith(config.QUOTE):
            continue
        try:
            last = float(t["lastPrice"])
            op = float(t.get("openPrice") or t.get("prevClosePrice") or 0)
            qv = float(t.get("quoteVolume") or 0)
            hi, lo = float(t.get("highPrice") or 0), float(t.get("lowPrice") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if last > 0 and qv > 0:
            rows.append([sym[: -len(config.QUOTE)], last, round((last - op) / op * 100, 2) if op > 0 else 0.0, round(qv), hi, lo])
    rows.sort(key=lambda x: -x[3])
    _tfull = (time.monotonic(), rows)
    return rows


_tmap: tuple[float, dict] = (0.0, {})


async def ticker_map() -> dict[str, tuple[float, float]]:
    """404: watchlist — barcha USDT spot juftliklari: asosiy nom -> (oxirgi narx, 24 soatlik o'zgarish %).
    Bitta so'rov, 8 s kesh. % = (last − open) / open (MEXC/Binance priceChangePercent birligi har xil)."""
    global _tmap
    if _tmap[1] and time.monotonic() - _tmap[0] < 8:
        return _tmap[1]
    r = await _client.get("/api/v3/ticker/24hr")
    r.raise_for_status()
    out = {}
    for t in r.json():
        sym = t.get("symbol", "")
        if not sym.endswith(config.QUOTE):
            continue
        try:
            last = float(t["lastPrice"])
            op = float(t.get("openPrice") or t.get("prevClosePrice") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if last > 0:
            out[sym[: -len(config.QUOTE)]] = (last, (last - op) / op * 100 if op > 0 else 0.0)
    _tmap = (time.monotonic(), out)
    return out


async def volume_ticker_24hr() -> dict[str, float]:
    """Hajm portlashini kuzatish (`surge_scan_job`) uchun — imkon qadar
    Binance'dan (dunyodagi eng katta savdo hajmi — "pul qayerda ko'p
    aylanishi" shu yerda eng aniq ko'rinadi). Binance so'rovi
    muvaffaqiyatsiz bo'lsa (masalan Railway hududi 451 bilan bloklasa —
    Futures API'da bu ilgari tasdiqlangan, Spot API boshqa domen bo'lgani
    uchun alohida sinaladi) — MEXC'ga jimgina qaytadi, hech narsa
    to'xtamaydi."""
    global _binance_blocked_until
    if time.time() >= _binance_blocked_until:
        try:
            r = await _binance_client.get("/api/v3/ticker/24hr")
            if r.status_code == 451:
                # Hudud bloki (Railway) — doimiy holat. Har 15 daqiqada qayta
                # urinib, har gal traceback bilan logni to'ldirish o'rniga
                # 24 soatga to'xtatiladi (191).
                _binance_blocked_until = time.time() + 86400
                log.info("Binance hududni bloklagan (451) — 24 soat MEXC ishlatiladi")
            else:
                r.raise_for_status()
                return _parse_ticker_24hr(r.json())
        except Exception as e:
            log.warning("Binance hajm surati olinmadi (%s), MEXC'ga qaytilmoqda",
                        type(e).__name__)
    return await ticker_24hr()


# --- Xarid/sotuv (Volume Delta) profili haqiqiy savdolardan ---
# Shamlarning umumiy hajmi (Candle.volume) xarid va sotuvni AJRATMAYDI —
# buning uchun har bir savdoning "agressor tomoni" kerak, bu faqat
# individual savdolar (`/aggTrades`) darajasida bor. MUHIM CHEKLOV:
# MEXC bir so'rovda MAKSIMUM 1000 ta savdo qaytaradi — likvid tangada
# 30 kun (foydalanuvchi avval so'ragan) MINGLAB so'rov (yuz minglab-
# millionlab savdo) talab qilardi, bu IMKONSIZ (MEXC IP tezlik
# chegarasiga zarba berib, botning boshqa qismlarini — narx kuzatuvi,
# signal skaneri — buzib qo'yardi). Shu sabab foydalanuvchi bilan
# kelishilgan holda oyna 48 SOATGA cheklandi (portlash nomzodlari
# odatda kichikroq hajmli tangalar bo'lgani uchun bu amalda ham
# yetarlicha tez). `max_trades` — qo'shimcha xavfsizlik devori.
AGG_TRADES_MAX = 60_000
# Binance (MEXC shu API'ni oynaydi) `/api/v3/aggTrades`: `startTime` VA
# `endTime` ikkalasi ham berilsa, ular orasidagi farq 1 SOATDAN KICHIK
# bo'lishi SHART (aks holda so'rov bo'sh natija/xato bilan qaytadi).
# Foydalanuvchi "portlash postlarida Delta chiqmayapti, avvalgidek
# (profilsiz) keladi" deb topgach aniqlandi: 48 soatlik oyna BUTUNLIGICHA
# (`endTime=end_ms` o'zgarmas, faqat `startTime` surilardi) bitta so'rovda
# yuborilardi — MEXC buni HAR DOIM rad etib, `volume_delta_profile()`
# doim `None` qaytarardi (fallback — eski, profilsiz `news_chart()`).
AGG_TRADES_WINDOW_MS = 55 * 60_000   # 55 daqiqa — 1 soatlik chegaradan xavfsiz zaxira


async def _agg_trades(symbol: str, start_ms: int, end_ms: int) -> list[dict]:
    """`start_ms`/`end_ms` oralig'idagi BARCHA agregatsiyalangan
    savdolarni oladi — TASHQI tsikl `AGG_TRADES_WINDOW_MS` (< 1 soat)
    dan katta bo'lmagan oynalarga bo'lib-bo'lib so'raydi (yuqoridagi
    izohga qarang), ICHKI tsikl esa har bir oyna ICHIDA (agar 1000 tadan
    ko'p savdo bo'lsa) `startTime`ni oxirgi olingan savdodan keyingiga
    surib sahifalaydi. Tarmoq xatosi, tezlik chegarasi (429) yoki
    `AGG_TRADES_MAX`ga yetish — QISMAN natija bilan JIMGINA to'xtaydi
    (chaqiruvchi buni "yetarli" deb hisoblaydi, xato emas)."""
    out: list[dict] = []
    win_start = start_ms
    while win_start < end_ms and len(out) < AGG_TRADES_MAX:
        win_end = min(end_ms, win_start + AGG_TRADES_WINDOW_MS)
        cur_start = win_start
        while cur_start < win_end and len(out) < AGG_TRADES_MAX:
            try:
                r = await _client.get("/api/v3/aggTrades", params={
                    "symbol": symbol, "startTime": cur_start, "endTime": win_end,
                    "limit": 1000,
                })
            except Exception:
                log.warning("MEXC aggTrades so'rovi xato (%s)", symbol, exc_info=True)
                return out
            if r.status_code == 429:
                log.warning("MEXC rate limit (aggTrades, %s) — %d savdo bilan to'xtatildi",
                           symbol, len(out))
                return out
            if 400 <= r.status_code < 500:
                log.warning("MEXC aggTrades %d (%s, oyna %d-%d)",
                           r.status_code, symbol, cur_start, win_end)
                break   # shu oynada muammo — keyingi oynaga o'tamiz, butunlay to'xtamaymiz
            r.raise_for_status()
            batch = r.json()
            if not batch:
                break   # bu oynada savdo yo'q — keyingi oynaga o'tamiz
            out.extend(batch)
            try:
                last_ts = int(batch[-1]["T"])
            except (KeyError, TypeError, ValueError):
                break
            if last_ts < cur_start:
                break   # kutilmagan/orqaga ketuvchi vaqt — cheksiz halqadan himoya
            cur_start = last_ts + 1
            if len(batch) < 1000:
                break   # bu oynaning oxirgi sahifasi
        win_start = win_end
    return out


async def resolve_touch_order(symbol: str, start_ms: int, end_ms: int, side: str,
                              sl: float, tp: float) -> str | None:
    """SL VA TP bir shamning ICHIDA tegilgan (`tracker.py`dagi noaniq holat)
    — real birjalardagi OCO order (bitta ikkinchisini bekor qiladi, ANIQ
    savdo tartibi bo'yicha) g'oyasidan foydalanib, TAXMIN qilish o'rniga
    HAQIQIY individual savdolarni (`_agg_trades()`, vaqt tartibida) ko'rib,
    qaysi biri chindan OLDIN tegilganini aniqlaydi.

    Natija: `"SL"` yoki `"TP"` — ANIQ qaysi biri oldin tegilgan bo'lsa;
    `None` — savdo topilmadi, YOKI bitta savdoning o'zi ikkalasini ham
    "tegdi" deb ko'rsatdi (masalan narxlar bir-biriga juda yaqin —
    baribir aniqlik yo'q). `None` holatida chaqiruvchi ESKI konservativ
    taxminga (`CONSERVATIVE_SAME_CANDLE`) qaytishi kerak — bu funksiya
    hech qachon "noaniq"likni o'zi hal qilib qo'ymaydi, faqat aniq
    bo'lgandagina javob beradi."""
    try:
        trades = await _agg_trades(symbol, start_ms, end_ms)
    except Exception:
        log.warning("Savdo tartibini aniqlashda xato (%s)", symbol, exc_info=True)
        return None
    if not trades:
        return None
    try:
        trades_sorted = sorted(trades, key=lambda t: int(t["T"]))
    except (KeyError, TypeError, ValueError):
        return None
    for t in trades_sorted:
        try:
            price = float(t["p"])
        except (KeyError, TypeError, ValueError):
            continue
        sl_hit = (price <= sl) if side == "LONG" else (price >= sl)
        tp_hit = (price >= tp) if side == "LONG" else (price <= tp)
        if sl_hit and tp_hit:
            return None   # bitta savdoning o'zida ikkalasi ham -- baribir aniq emas
        if sl_hit:
            return "SL"
        if tp_hit:
            return "TP"
    return None   # savdolar orasida hech biri ANIQ tegilmadi


# 384: grafik shamlari bo'yicha xaridor tashabbusidagi (taker buy) hajm ulushi — Binance'ning ommaviy
# market-data oynasidan (data-api.binance.vision: hudud bo'yicha bloklanmaydi, kalit kerak emas).
# klines[9] = taker buy base volume, klines[5] = jami hajm. Juftlik Binance'da bo'lmasa — None.
_bn_data = httpx.AsyncClient(base_url="https://data-api.binance.vision", timeout=12)


_BN_TF = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1h", "4h": "4h", "1d": "1d", "1w": "1w", "1M": "1M"}


async def bn_klines(symbol: str, start_ms: int, limit: int = 500,
                    tf: str = "1m", end_ms: int | None = None) -> list[Candle]:
    """389: Binance spot shamlari (data-api.binance.vision — Railway'da ham ochiq, kalitsiz).
    Terminal grafigining birinchi manbai. Har shamga `tb` (taker buy base hajmi) atributi
    qo'shiladi — AVP xarid/sotuv ulushi shundan. Juftlik yo'q / xato bo'lsa — bo'sh ro'yxat."""
    interval = _BN_TF.get(tf, "1m")
    dur = _TF_MS.get(tf, 60_000)
    params = {"symbol": symbol, "interval": interval, "startTime": start_ms, "limit": min(limit, 1000)}
    if end_ms is not None:
        params["endTime"] = end_ms
    try:
        r = await _bn_data.get("/api/v3/klines", params=params)
    except Exception:
        log.info("Binance shamlari olinmadi (%s %s)", symbol, tf)
        return []
    if r.status_code != 200:
        log.info("Binance %s: %s %s uchun sham yo'q", r.status_code, symbol, tf)
        return []
    out = []
    for k in r.json() or []:
        try:
            o = int(k[0])
            c = Candle(o, float(k[1]), float(k[2]), float(k[3]), float(k[4]), o + dur - 1, float(k[5]))
            c.tb = float(k[9])
        except (IndexError, TypeError, ValueError):
            continue
        out.append(c)
    return out


async def taker_buy_ratios(symbol: str, start_ms: int, end_ms: int, tf: str) -> dict[int, float] | None:
    out: dict[int, float] = {}
    cur = start_ms
    for _ in range(3):                                # 1000 × 3 — grafik shamlari uchun yetarli
        try:
            r = await _bn_data.get("/api/v3/klines", params={
                "symbol": symbol, "interval": tf, "startTime": cur, "endTime": end_ms, "limit": 1000})
        except Exception:
            log.info("Binance taker hajmi olinmadi (%s)", symbol)
            break
        if r.status_code != 200:
            break
        rows = r.json() or []
        for k in rows:
            try:
                v, tb = float(k[5]), float(k[9])
            except (IndexError, TypeError, ValueError):
                continue
            if v > 0:
                out[int(k[0])] = max(0.0, min(1.0, tb / v))
        if len(rows) < 1000:
            break
        cur = int(rows[-1][0]) + 1
    return out or None


async def volume_delta_profile(symbol: str, start_ms: int, end_ms: int,
                               lo: float, hi: float,
                               n_bins: int = 40) -> tuple[list[float], list[float]] | None:
    """Narx darajasi (`lo`..`hi`, `n_bins` ustunga bo'lingan) bo'yicha
    HAQIQIY xarid/sotuv hajmi profili. `aggTrades`ning `m` maydoni
    (`isBuyerMaker`) — Binance/MEXC standart konventsiyasi: `True` bo'lsa
    xaridor MARKET-MAKER, ya'ni bu savdoni SOTUVCHI boshlagan (bozor
    sotuvi); `False` bo'lsa xaridor boshlagan (bozor xaridi). Natija:
    `(vol_bins, delta_bins)` — ikkalasi ham `n_bins` uzunlikda,
    `delta_bins[i] = xarid_hajmi[i] - sotuv_hajmi[i]`. Savdo topilmasa
    yoki oraliq noto'g'ri (`hi <= lo`) bo'lsa `None`."""
    if hi <= lo:
        return None
    trades = await _agg_trades(symbol, start_ms, end_ms)
    if not trades:
        return None
    bin_size = (hi - lo) / n_bins
    vol_bins = [0.0] * n_bins
    delta_bins = [0.0] * n_bins
    for t in trades:
        try:
            price = float(t["p"])
            qty = float(t["q"])
            is_sell = bool(t["m"])
        except (KeyError, TypeError, ValueError):
            continue
        idx = int((price - lo) / bin_size)
        idx = max(0, min(n_bins - 1, idx))
        vol_bins[idx] += qty
        delta_bins[idx] += -qty if is_sell else qty
    if not any(vol_bins):
        return None
    return vol_bins, delta_bins


async def close() -> None:
    await _binance_client.aclose()
    await _bn_data.aclose()
    await _client.aclose()



_SMETA = [0.0, {}]


async def spot_meta() -> dict:
    """557: MEXC spot USDT juftliklari {asosiy nom: to'liq nom (fullName)} — tokenlashtirilgan aksiyalarni aniqlash uchun, 1 soat."""
    if _SMETA[1] and time.time() - _SMETA[0] < 3600:
        return _SMETA[1]
    r = await _client.get("/api/v3/exchangeInfo")
    r.raise_for_status()
    q = config.QUOTE
    m = {}
    for x in r.json().get("symbols") or []:
        sym = str(x.get("symbol", ""))
        if sym.endswith(q) and str(x.get("status", "")).upper() in ("1", "ENABLED", "TRADING"):
            m[sym[: -len(q)]] = str(x.get("fullName") or x.get("baseAssetFullName") or "")
    _SMETA[0], _SMETA[1] = time.time(), m
    return m
