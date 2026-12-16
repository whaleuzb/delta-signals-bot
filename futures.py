"""MEXC fyuchers (USDT-M perpetual) narx manbasi (198).

Spot'da YO'Q, lekin fyuchersda savdo qilinadigan juftliklar uchun (masalan
TRBUSDT — MEXC spot'dan chiqarilgan, fyuchersda bor). Bot ichida juftlik
nomi odatdagidek `TRBUSDT`, bozor `futures`; API'da `TRB_USDT`.

Interfeys `exchange`/`forex`/`stocks` bilan bir xil: `resolve`, `klines`,
`last_price`, `close` — `tracker.provider()` shu modulni qaytaradi.

API (contract.mexc.com, kalitsiz):
  /api/v1/contract/detail                 — barcha kontraktlar (state 0 = ochiq)
  /api/v1/contract/ticker?symbol=TRB_USDT — data.lastPrice
  /api/v1/contract/kline/TRB_USDT?interval=Min1&start=<s>&end=<s>
      — data: {time:[s..], open:[..], high:[..], low:[..], close:[..], vol:[..]}
"""
import logging
import time

import httpx

import config
from exchange import Candle, normalize

log = logging.getLogger(__name__)

BASE = "https://contract.mexc.com"
_client = httpx.AsyncClient(base_url=BASE, timeout=15)

_INTERVALS = {"1m": "Min1", "5m": "Min5", "15m": "Min15", "30m": "Min30",
              "1h": "Min60", "4h": "Hour4", "1d": "Day1", "1w": "Week1", "1M": "Month1"}
_TF_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
          "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000,
          "1M": 2_592_000_000}

_symbols: set[str] = set()      # bot ko'rinishida: TRBUSDT
_symbols_ts = 0.0
_price_cache: dict[str, tuple[float, float]] = {}
_PRICE_TTL = 5.0


def api_symbol(symbol: str) -> str:
    """TRBUSDT -> TRB_USDT."""
    q = config.QUOTE
    return f"{symbol[:-len(q)]}_{q}" if symbol.endswith(q) else symbol


async def valid_symbols() -> set[str]:
    """Ochiq (state 0) USDT kontraktlari, 1 soat kesh."""
    global _symbols, _symbols_ts
    if _symbols and time.time() - _symbols_ts < 3600:
        return _symbols
    r = await _client.get("/api/v1/contract/detail")
    r.raise_for_status()
    data = r.json().get("data") or []
    q = "_" + config.QUOTE
    _symbols = {
        d["symbol"].replace("_", "") for d in data
        if isinstance(d, dict) and str(d.get("symbol", "")).endswith(q)
        and d.get("state", 0) == 0
    }
    _symbols_ts = time.time()
    return _symbols


async def resolve(raw: str) -> str | None:
    s = normalize(raw)
    return s if s in await valid_symbols() else None


_nodata_logged: dict[tuple, float] = {}
_NOCON: dict = {}        # 691: MEXC fyuchers'da yo'q kontrakt -> aniqlangan vaqt


async def klines(symbol: str, start_ms: int, limit: int = 500,
                 tf: str = "1m", end_ms: int | None = None) -> list[Candle]:
    """`exchange.klines` bilan bir xil shart: [start_ms, end_ms] oynasidan
    BOSHIDAN ko'pi bilan `limit` ta sham. API soniyalarda ishlaydi va bir
    so'rovda 2000 tagacha qaytaradi — oyna shunga qarab cheklanadi."""
    interval = _INTERVALS.get(tf, "Min1")
    dur = _TF_MS.get(tf, 60_000)
    limit = min(limit, 2000)
    last_allowed = start_ms + limit * dur
    end = min(end_ms, last_allowed) if end_ms is not None else last_allowed
    if time.time() - _NOCON.get(symbol, -1e9) < 600:
        return []                       # 691: MEXC'da bunday fyuchers kontrakt yo'q (yaqinda aytgan) — qayta so'ralmaydi
    params = {"interval": interval, "start": start_ms // 1000, "end": end // 1000}
    r = await _client.get(f"/api/v1/contract/kline/{api_symbol(symbol)}", params=params)
    if r.status_code == 429:
        log.warning("MEXC fyuchers rate limit — kutamiz")
        return []
    if 400 <= r.status_code < 500:
        # 307: bir xil juftlik har 45 s da shu xatoni yozardi — soatiga bir marta yetadi.
        k = (symbol, interval)
        if time.time() - _nodata_logged.get(k, 0) > 3600:
            _nodata_logged[k] = time.time()
            log.warning("MEXC fyuchers %s: %s %s uchun ma'lumot yo'q", r.status_code, symbol, interval)
        return []
    r.raise_for_status()
    body = r.json()
    d = body.get("data") or {}
    if not body.get("success", True) or not isinstance(d, dict):
        if "not exist" in str(body.get("message") or "").lower():
            # 691: «Contract not exist» — kontrakt yo'q (GOLDUSDT…): kutilgan holat. 10 daqiqa qayta so'ralmaydi, soatiga bir INFO
            _NOCON[symbol] = time.time()
            if time.time() - _nodata_logged.get((symbol, "nc"), 0) > 3600:
                _nodata_logged[(symbol, "nc")] = time.time()
                log.info("MEXC fyuchers'da %s kontrakti yo'q — 10 daqiqa so'ralmaydi", symbol)
            return []
        log.warning("MEXC fyuchers %s: kutilmagan javob (%s)", symbol, str(body)[:200])
        return []
    t, o, h, lo, c = (d.get(k) or [] for k in ("time", "open", "high", "low", "close"))
    vol = d.get("vol") or []
    out = []
    for i in range(min(len(t), len(o), len(h), len(lo), len(c))):
        open_ms = int(t[i]) * 1000
        # Oynadan tashqaridagi (start'dan oldingi) shamni ham tracker o'zi
        # hisobga oladi (birinchi sham qoidasi) — bu yerda faqat tartib.
        out.append(Candle(open_ms, float(o[i]), float(h[i]), float(lo[i]), float(c[i]),
                          open_ms + dur - 1, float(vol[i]) if i < len(vol) else 0.0))
    out.sort(key=lambda x: x.open_ms)
    if not out:
        # Tashxis (#489): bo'sh javob nimaligini ko'rish uchun — 10 daqiqada
        # bir marta (har 45 soniyada log to'lmasin).
        key = (symbol, interval)
        if time.time() - _empty_logged.get(key, 0) > 600:
            _empty_logged[key] = time.time()
            log.warning("MEXC fyuchers %s %s [%s..%s]: bo'sh javob: %s",
                        symbol, interval, params["start"], params["end"], str(body)[:300])
    return out[:limit]


_empty_logged: dict[tuple[str, str], float] = {}


_plist: tuple[float, list] = (0.0, [])


async def price_list() -> list[tuple[str, float]]:
    """313: fyuchers kontraktlari (asosiy nom, narx) 24 soatlik hajm bo'yicha. 60 s kesh."""
    global _plist
    if _plist[1] and time.monotonic() - _plist[0] < 60:
        return _plist[1]
    r = await _client.get("/api/v1/contract/ticker")
    r.raise_for_status()
    q = "_" + config.QUOTE
    rows = []
    for d in r.json().get("data") or []:
        s = str(d.get("symbol", "")) if isinstance(d, dict) else ""
        if not s.endswith(q):
            continue
        try:
            px, vol = float(d["lastPrice"]), float(d.get("amount24") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if px > 0:
            rows.append((vol, s[: -len(q)], px))
    rows.sort(reverse=True)
    _plist = (time.monotonic(), [(s, p) for _v, s, p in rows])
    return _plist[1]


async def last_price(symbol: str, fresh: bool = False) -> float | None:
    """Joriy narx. MEXC fyuchers vaqti-vaqti bilan 403 yoki 510 ("Requests
    are too frequent") qaytaradi — shunda oxirgi ma'lum narx (1 soatgacha)
    qaytariladi: aks holda Mini App ochiq pozitsiyani ro'yxatdan jimgina
    tushirib qoldirardi (#489 TRBUSDT)."""
    hit = _price_cache.get(symbol)
    if not fresh and hit and (time.monotonic() - hit[0]) < _PRICE_TTL:
        return hit[1]
    price = None
    why = ""
    try:
        r = await _client.get("/api/v1/contract/ticker",
                              params={"symbol": api_symbol(symbol)})
        if r.status_code != 200:
            why = f"HTTP {r.status_code}"
        else:
            body = r.json()
            d = body.get("data") or {}
            if isinstance(d, list):
                d = d[0] if d else {}
            p = d.get("lastPrice") if isinstance(d, dict) else None
            if p is None:
                why = str(body)[:200]
            else:
                price = float(p)
    except httpx.HTTPError as ex:
        why = type(ex).__name__
    if price is not None:
        _price_cache[symbol] = (time.monotonic(), price)
        return price
    if time.time() - _price_fail_logged.get(symbol, 0) > 600:
        _price_fail_logged[symbol] = time.time()
        log.warning("MEXC fyuchers narxi olinmadi (%s): %s", symbol, why)
    if hit and (time.monotonic() - hit[0]) < _PRICE_STALE:
        return hit[1]
    return None


_price_fail_logged: dict[str, float] = {}
_PRICE_STALE = 3600.0


async def close() -> None:
    await _client.aclose()



_META = [0.0, {}]


async def contract_meta() -> dict:
    """557: ochiq USDT kontraktlari tafsiloti {asosiy nom: detail dict} — aksiya kontraktlarini aniqlash uchun, 1 soat kesh."""
    if _META[1] and time.time() - _META[0] < 3600:
        return _META[1]
    r = await _client.get("/api/v1/contract/detail")
    r.raise_for_status()
    q = "_" + config.QUOTE
    m = {}
    for d in r.json().get("data") or []:
        if isinstance(d, dict) and str(d.get("symbol", "")).endswith(q) and d.get("state", 0) == 0:
            m[d["symbol"][: -len(q)]] = d
    _META[0], _META[1] = time.time(), m
    return m
