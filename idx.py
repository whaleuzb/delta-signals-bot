"""599: bozor indekslari grafigi — TOTAL (kripto bozori kapitallashuvi), BTC.D (Bitcoin ulushi),
USDT.D (Tether ulushi), SPX (S&P 500); 621: XAU (oltin), XAG (kumush), EURUSD.

Manbalar (kalitsiz):
  TOTAL, BTC.D — CoinMarketCap sayt API'si (`data-api/v3/global-metrics/quotes/historical`);
  USDT.D       — Tether (id 825) kapitallashuvi (`data-api/v3/cryptocurrency/historical`) / TOTAL;
  SPX          — Yahoo Finance chart API (^GSPC);
  XAU, XAG     — Yahoo XAUUSD=X / XAGUSD=X (bo'lmasa GC=F / SI=F — COMEX fyuchersi);
  EURUSD       — Yahoo EURUSD=X.
CMC va Yahoo endpoint'lari rasmiy emas — format o'zgarsa yoki yopilsa bo'sh qaytadi (jurnalga namuna yoziladi).
Manbalar nuqtalar (vaqt, qiymat) beradi — grafik TF bo'yicha OHLC sham qilib yig'iladi. 60 s kesh."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

import aiohttp

import exchange

log = logging.getLogger(__name__)

# 623: barcha asosiy, kross va ekzotik forex juftliklari (Yahoo `<JUFT>=X`; USD asosli bo'lsa zaxira `<VALYUTA>=X`)
FX = ("EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD", "EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "EURNZD", "GBPJPY", "GBPCHF", "GBPAUD", "GBPCAD", "GBPNZD", "AUDJPY", "AUDCHF", "AUDCAD", "AUDNZD", "CADJPY", "CADCHF", "CHFJPY", "NZDJPY", "NZDCHF", "NZDCAD", "USDTRY", "USDZAR", "USDMXN", "USDSGD", "USDHKD", "USDNOK", "USDSEK", "USDDKK", "USDPLN", "USDCNH", "USDCZK", "USDHUF", "USDILS", "USDINR", "USDKZT", "USDUZS", "EURTRY", "EURNOK", "EURSEK", "EURPLN")
CODES = ("TOTAL", "BTCD", "USDTD", "SPX", "XAU", "XAG") + FX
# 621: Yahoo Finance belgilari (birinchisi bo'sh qaytsa — keyingisi): oltin/kumush spot, bo'lmasa COMEX fyuchersi
_YT = {"SPX": ("^GSPC",), "XAU": ("XAUUSD=X", "GC=F"), "XAG": ("XAGUSD=X", "SI=F"),
       **{p: (p + "=X",) + ((p[3:] + "=X",) if p.startswith("USD") else ()) for p in FX}}
_YOK: dict = {}      # ishlagan belgi eslab qolinadi
_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/124.0 Safari/537.36", "Accept": "application/json"}
_CMC = "https://api.coinmarketcap.com/data-api/v3"
_C: dict = {}
_LOCK = asyncio.Lock()
_SAMPLE: set = set()


def is_idx(code: str) -> bool:
    return code in CODES


def _ts(v) -> int | None:
    """ISO matn yoki sekund/millisekund → ms."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v if v > 1e12 else v * 1000)
    try:
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None


def _sample(tag: str, j) -> None:
    if tag not in _SAMPLE:
        _SAMPLE.add(tag)
        log.warning("Indeks manbasi (%s) kutilgan formatda emas: %s", tag, str(j)[:400])


async def _get(url: str, params: dict) -> dict | None:
    key = (url, tuple(sorted(params.items())))
    hit = _C.get(key)
    if hit and time.monotonic() - hit[0] < 60:
        return hit[1]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20), headers=_UA) as s:
        async with s.get(url, params=params) as r:
            if r.status != 200:
                log.info("Indeks manbasi %s: HTTP %s", url.split("/")[2], r.status)
                return None
            j = await r.json(content_type=None)
    if len(_C) > 200:
        _C.clear()
    _C[key] = (time.monotonic(), j)
    return j


def _cmc_iv(tf_ms: int) -> str:
    return "5m" if tf_ms < 3_600_000 else "1h" if tf_ms < 86_400_000 else "1d"


_IV_MS = {"5m": 300_000, "1h": 3_600_000, "1d": 86_400_000}


def _cmc_rng(start_ms: int, end_ms: int, tf_ms: int) -> int:
    """600-2: CMC bitta so'rovda ≤ 2200 nuqta beradi («Too many items requested. Limit is 2200») —
    oraliq 2000 nuqtaga qisqartiriladi (aks holda kunlikdan kichik TF'larda grafik bo'sh edi)."""
    return max(start_ms, end_ms - 2000 * _IV_MS[_cmc_iv(tf_ms)])


async def _cmc_global(start_ms: int, end_ms: int, tf_ms: int, iv: str | None = None) -> list[tuple[int, float, float]]:
    """[(ms, total_mcap, btc_dominance%)]"""
    iv = iv or _cmc_iv(tf_ms)
    start_ms = max(start_ms, end_ms - 2000 * _IV_MS[iv])
    j = await _get(f"{_CMC}/global-metrics/quotes/historical",
                   {"format": "chart_crypto_details", "interval": iv,
                    "timeStart": start_ms // 1000, "timeEnd": end_ms // 1000})
    out = []
    qs = ((j or {}).get("data") or {}).get("quotes") if isinstance(j, dict) else None
    for q in qs or []:
        if not isinstance(q, dict):
            continue
        qq = q.get("quote")
        qq = qq[0] if isinstance(qq, list) and qq else qq if isinstance(qq, dict) else {}
        t = _ts(q.get("timestamp") or qq.get("timestamp"))
        tot = qq.get("totalMarketCap")
        btc = q.get("btcDominance")
        if t and tot:
            out.append((t, float(tot), float(btc) if btc is not None else None))
    if not out and j is not None:
        _sample("cmc-global", j)
    return out


async def _cmc_usdt(start_ms: int, end_ms: int, tf_ms: int, iv: str | None = None) -> list[tuple[int, float]]:
    """[(ms, usdt_mcap)]"""
    iv = iv or _cmc_iv(tf_ms)
    start_ms = max(start_ms, end_ms - 2000 * _IV_MS[iv])
    j = await _get(f"{_CMC}/cryptocurrency/historical",
                   {"id": 825, "convertId": 2781, "interval": iv,
                    "timeStart": start_ms // 1000, "timeEnd": end_ms // 1000})
    out = []
    qs = ((j or {}).get("data") or {}).get("quotes") if isinstance(j, dict) else None
    for q in qs or []:
        if not isinstance(q, dict):
            continue
        qq = q.get("quote") if isinstance(q.get("quote"), dict) else {}
        t = _ts(qq.get("timestamp") or q.get("timeClose") or q.get("timeOpen"))
        mc = qq.get("marketCap")
        if t and mc:
            out.append((t, float(mc)))
    if not out and j is not None:
        _sample("cmc-usdt", j)
    return out


_YIV = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "60m", "4h": "60m",
        "1d": "1d", "1w": "1wk", "1M": "1mo"}
_YMAX = {"1m": 7, "5m": 59, "15m": 59, "30m": 59, "60m": 720}


async def _yahoo(code: str, start_ms: int, end_ms: int, tf: str) -> list[tuple[int, float, float, float, float, float]]:
    """599/621: Yahoo chart — SPX, XAU, XAG, EURUSD. Zaxira belgilar ketma-ket sinaladi."""
    names = _YT[code]
    if code in _YOK:
        names = (_YOK[code],) + tuple(n for n in names if n != _YOK[code])
    for n in names:
        out = await _yq(n, start_ms, end_ms, tf)
        if out:
            if _YOK.get(code) != n:
                log.info("Indeks %s: Yahoo %s", code, n)
            _YOK[code] = n
            return out
    return []


async def _yq(ticker: str, start_ms: int, end_ms: int, tf: str) -> list[tuple[int, float, float, float, float, float]]:
    from urllib.parse import quote
    iv = _YIV.get(tf, "60m" if tf.endswith("h") else "5m" if tf.endswith("m") else "1d")
    lim = _YMAX.get(iv)
    if lim:
        start_ms = max(start_ms, end_ms - lim * 86_400_000)
    j = await _get("https://query1.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe=""),
                   {"interval": iv, "period1": start_ms // 1000, "period2": end_ms // 1000 + 60})
    out = []
    try:
        r = j["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        for i, t in enumerate(r.get("timestamp") or []):
            o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
            if None in (o, h, l, c):
                continue
            out.append((int(t) * 1000, float(o), float(h), float(l), float(c), float(q.get("volume", [0])[i] or 0)))
    except (KeyError, IndexError, TypeError):
        if j is not None:
            _sample("yahoo", j)
    return out


def _bucket(points, tf_ms: int, tf: str):
    """(ms, qiymat) yoki (ms, o, h, l, c, v) → TF shamlari."""
    out, cur = [], None
    for p in sorted(points):
        t = p[0]
        if tf == "1M":
            d = datetime.fromtimestamp(t / 1000, timezone.utc)
            b = int(datetime(d.year, d.month, 1, tzinfo=timezone.utc).timestamp() * 1000)
        elif tf == "1w":
            b = t - (t - 345_600_000) % 604_800_000          # dushanba 00:00 UTC
        else:
            b = t - t % tf_ms
        if len(p) == 2:
            c = p[1]
            o = out[-1].close if out and (cur is None or cur.open_ms != b) else c
            h, l, v = max(o, c), min(o, c), 0.0
        else:
            o, h, l, c, v = p[1], p[2], p[3], p[4], p[5]
        if cur is None or cur.open_ms != b:
            cur = exchange.Candle(b, o, h, l, c, b + tf_ms - 1, v)
            out.append(cur)
        else:
            cur.high, cur.low, cur.close = max(cur.high, h), min(cur.low, l), c
            cur.volume += v
    return out


_CMC_FINE = {"1h": "5m", "2h": "5m", "4h": "1h", "1d": "1h", "1w": "1d", "1M": "1d"}


async def _cmc_pts(code: str, start_ms: int, end_ms: int, tf_ms: int, iv: str) -> list:
    """(ms, qiymat) nuqtalari — TOTAL, BTC.D yoki USDT.D (Tether kapitali / TOTAL)."""
    if code in ("TOTAL", "BTCD"):
        g = await _cmc_global(start_ms, end_ms, tf_ms, iv)
        return sorted((t, tot if code == "TOTAL" else btc) for t, tot, btc in g if (tot if code == "TOTAL" else btc))
    g, u = await asyncio.gather(_cmc_global(start_ms, end_ms, tf_ms, iv), _cmc_usdt(start_ms, end_ms, tf_ms, iv))
    # eng yaqin vaqtdagi Tether qiymati (yarim qadam ichida) — CMC kunlik nuqtalari 00:00 va 23:59 bo'lishi
    # mumkin, aniq kalit bo'yicha moslashtirish bo'shliqlar qoldirardi
    import bisect
    step = _IV_MS[iv]
    u.sort()
    ut = [t for t, _v in u]
    pts = []
    for t, tot, _b in g:
        j = bisect.bisect_left(ut, t)
        best = None
        for k in (j - 1, j):
            if 0 <= k < len(u) and abs(ut[k] - t) <= step * 0.6 and (best is None or abs(ut[k] - t) < abs(ut[best] - t)):
                best = k
        if best is not None and tot:
            pts.append((t, u[best][1] / tot * 100))
    return sorted(pts)


async def klines(code: str, tf: str, tf_ms: int, start_ms: int, end_ms: int | None, limit: int = 300) -> list:
    end_ms = end_ms or int(time.time() * 1000)
    start_ms = max(start_ms, end_ms - (limit + 2) * tf_ms)
    try:
        async with _LOCK:
            if code in _YT:
                pts = await _yahoo(code, start_ms, end_ms, tf)
            elif code in ("TOTAL", "BTCD", "USDTD"):
                # 653: har sham ichida bir nechta nuqta (soyalar — haqiqiy yuqori/past): yaqin davr mayda oraliqdan
                # (CMC ≤2000 nuqta), qolgani avvalgidek TF oralig'idan. Avval 1h grafikda soatiga 1 nuqta — «zinapoya».
                cv = _cmc_iv(tf_ms)
                fv = _CMC_FINE.get(tf, cv)
                ivs = [fv] if fv == cv else [fv, cv]
                pts, fine0 = [], None
                for iv in ivs:
                    part = await _cmc_pts(code, start_ms, end_ms, tf_ms, iv)
                    if fine0 is not None:
                        part = [p for p in part if p[0] < fine0]
                    elif part:
                        fine0 = part[0][0]
                    pts += part
            else:
                return []
    except Exception as e:
        log.info("Indeks %s olinmadi: %s", code, e)
        return []
    return [c for c in _bucket(pts, tf_ms, tf) if c.open_ms >= start_ms - tf_ms][-limit:]


async def last(code: str) -> tuple[float, float | None] | None:
    """Watchlist uchun: oxirgi qiymat va 24 soatlik %."""
    now = int(time.time() * 1000)
    cs = await klines(code, "1h", 3_600_000, now - 26 * 3_600_000, now, limit=30)
    if not cs:
        return None
    c = cs[-1].close
    ref = next((x.close for x in cs if x.open_ms >= now - 24 * 3_600_000), None)
    return c, (round((c / ref - 1) * 100, 2) if ref else None)
