"""564: boshqa birjalar (Binance perpetual, Bybit, OKX, Bitget) juftliklari va shamlari — Singapurdagi relay orqali
(Railway web servisi AQShda: Binance/Bybit u yerdan yopiq). Grafik qidiruvi TradingView kabi har birja alohida qator."""
import logging
import os
import time

import exchange

log = logging.getLogger(__name__)
_SYMS: dict = {"at": 0.0, "d": None}


_BG_KINDS = ("xk", "xt", "xsyms")     # 669: kalitsiz ochiq ma'lumot — fon relay'i (cex-bg) orqali


async def _post(url: str, kind: str, sym: str, period: str):
    import httpx
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(f"{url}/mkt", json={"kind": kind, "sym": sym, "period": period},
                         headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
    r.raise_for_status()
    j = r.json() or {}
    if j.get("err"):
        raise RuntimeError(str(j.get("err")))
    return j.get("d")


async def _relay(kind: str, sym: str, period: str):
    """669: grafik shamlari/narxlar/juftliklar `CEX_RELAY_BG_URL` (cex-bg, alohida chiquvchi IP) orqali — asosiy relay IP'si
    (foydalanuvchilar savdosi, Railway'ning boshqa mijozlari bilan umumiy) yengillashadi. cex-bg xato bersa — asosiy relay'ga
    zaxira (yangi servis yangi uzilish nuqtasi bo'lmasin)."""
    url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
    bg = os.getenv("CEX_RELAY_BG_URL", "").rstrip("/") if kind in _BG_KINDS else ""
    if bg:
        try:
            return await _post(bg, kind, sym, period)
        except Exception as e:
            log.info("Fon relay'i (%s) javob bermadi: %s — asosiy relay", kind, type(e).__name__)
    if url:
        return await _post(url, kind, sym, period)
    import cexrelay
    return await cexrelay.mkt_fetch(kind, sym, period)


async def syms() -> dict:
    """{birja: [[spot asoslari], [perpetual asoslari]]} — 6 soat kesh (xato bo'lsa 10 daqiqadan keyin qayta)."""
    if _SYMS["d"] is not None and time.time() - _SYMS["at"] < 21600:
        return _SYMS["d"]
    try:
        d = await _relay("xsyms", "", "")
    except Exception as e:
        log.info("Birja juftliklari (relay) olinmadi: %s", type(e).__name__)
        d = None
    if isinstance(d, dict) and d:
        bn = d.get("bn") or []
        full = len(bn) > 1 and bool(bn[1])        # 634b: Binance perpetual ro'yxati bo'sh bo'lsa — 2 daqiqada qayta
        _SYMS["d"], _SYMS["at"] = d, time.time() if full else time.time() - 21600 + 120
    else:
        _SYMS["d"], _SYMS["at"] = _SYMS["d"] or {}, time.time() - 20999
    return _SYMS["d"]


def kfn(market: str):
    """market 'x:<birja>:<s|p>' -> tracker.klines_any uchun shamlar funksiyasi."""
    _, ex, mk = market.split(":")

    async def fn(pair: str, start_ms: int, limit: int = 500, tf: str = "1m", end_ms: int | None = None):
        try:
            rows = await _relay("xk", f"{ex}:{mk}:{pair}", f"{tf},{start_ms},{end_ms or 0},{min(limit, 1000)}")
        except Exception as e:
            log.info("Shamlar (relay %s %s %s) olinmadi: %s", ex, pair, tf, type(e).__name__)
            return []
        dur = exchange._TF_MS.get(tf, 60_000)
        out = []
        for k in rows if isinstance(rows, list) else []:
            try:
                c = exchange.Candle(int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), int(k[0]) + dur - 1,
                                    float(k[5]))
                if len(k) > 6:
                    c.tb = float(k[6])
            except (TypeError, ValueError, IndexError):
                continue
            out.append(c)
        return out
    return fn


_XT: dict = {}


async def tickers(ex: str, mk: str) -> dict:
    """636: birja/bozor bo'yicha narxlar {asos: [narx, 24s %]} (relay), 10 s kesh; xato — bo'sh (boshqa birjaga o'tilmaydi)."""
    k = (ex, mk)
    hit = _XT.get(k)
    if hit and time.time() - hit[0] < 10:
        return hit[1]
    try:
        d = await _relay("xt", f"{ex}:{mk}", "")
    except Exception as e:
        log.info("Narxlar (relay %s %s) olinmadi: %s", ex, mk, type(e).__name__)
        d = None
    if isinstance(d, dict) and d:
        _XT[k] = (time.time(), d)
        return d
    return hit[1] if hit else {}
