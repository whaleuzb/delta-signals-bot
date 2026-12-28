"""326: birja so'rovlari servisi (Railway `cex`, Singapur hududi).

Bot, web va baza AQShda (sfo) — Binance u yerdan 451 qaytaradi, birja
serverlari esa asosan Osiyoda. Shu sabab birjaga boradigan so'rovlar shu
kichik servis orqali Singapurdan yuboriladi.

Xavfsizlik:
  - Servisning OMMAVIY MANZILI YO'Q — faqat Railway ichki tarmog'i
    (`cex.railway.internal`), ya'ni faqat shu loyihaning servislari ulana oladi.
  - Qo'shimcha: `RELAY_TOKEN` berilgan bo'lsa, har so'rovda `X-Relay-Token`
    sarlavhasi tekshiriladi.
  - Kalitlar bu yerda SAQLANMAYDI va logga yozilmaydi — so'rov bilan keladi,
    javobdan keyin unutiladi. Bazaga ulanmaydi.

API (POST, JSON):
  /verify   {"ex", "k": {"key","secret","pass"}} -> {"ok": true} | {"err": code}
  /snapshot {"ex", "k": {...}}                    -> {"snap": {...}} | {"err": code}
"""
import hmac
import logging
import os
import time as _time

from aiohttp import web

# `config` DATABASE_URL'ni talab qiladi — bu servis bazaga ULANMAYDI (ataylab
# berilmaydi), shuning uchun bo'sh qiymat.
os.environ.setdefault("DATABASE_URL", "")
import cex  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
import monitor  # noqa: E402  — 639: xato hisoblagichi (/stats)
monitor.install()
log = logging.getLogger("cexrelay")
# httpx har so'rov URL'ini INFO'da yozadi — imzolangan so'rovlar logga tushmasin.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


def _auth(request) -> bool:
    tok = os.getenv("RELAY_TOKEN", "")
    # 549: token sozlanmagan bo'lsa — rad (avval hammaga ochiq edi: begona odam relay orqali Binance'ga so'rov yuborib
    # IP'ni ban qildirishi yoki kalitlar bilan so'rov o'tkazishi mumkin edi). Lokal test: RELAY_OPEN=1.
    if not tok:
        return os.getenv("RELAY_OPEN") == "1"
    return hmac.compare_digest(request.headers.get("X-Relay-Token", ""), tok)


async def _args(request):
    if not _auth(request):
        raise web.HTTPForbidden()
    try:
        b = await request.json()
    except Exception:
        raise web.HTTPBadRequest()
    ex, k = b.get("ex"), b.get("k")
    if ex not in cex.EXCHANGES or not isinstance(k, dict):
        raise web.HTTPBadRequest()
    return ex, {"key": str(k.get("key") or ""), "secret": str(k.get("secret") or ""),
                "pass": str(k.get("pass") or "")}


async def verify(request):
    ex, k = await _args(request)
    try:
        await cex.verify(ex, k)
    except cex.ApiErr as e:
        # Birja javobi (kalitsiz) — sababni ko'rish uchun logga va foydalanuvchiga.
        log.info("verify rad (%s): %s — %s", ex, e.code, e.text[:200])
        return web.json_response({"err": e.code, "msg": e.text[:200]})
    except Exception:
        log.warning("verify xato (%s)", ex, exc_info=True)
        return web.json_response({"err": "api"})
    return web.json_response({"ok": True})


async def snapshot(request):
    ex, k = await _args(request)
    try:
        return web.json_response({"snap": await cex.snapshot(ex, k)})
    except cex.ApiErr as e:
        log.info("snapshot xato (%s): %s — %s", ex, e.code, e.text[:200])
        return web.json_response({"err": e.code, "msg": e.text[:200]})
    except Exception:
        log.warning("snapshot xato (%s)", ex, exc_info=True)
        return web.json_response({"err": "api"})


async def stats(request):
    """639: monitoring — oxirgi so'rovdan beri xatolar hisobi (web har daqiqada oladi; 725: faqat haqiqiy nosozliklar, `monitor._PAT`)."""
    if not _auth(request):
        return web.json_response({"err": "auth"}, status=403)
    import monitor
    return web.json_response({"c": monitor.H.take()})


async def ustate(request):
    """638: Binance fyuchers pozitsiyalari/orderlari — WebSocket oqimi holatidan (REST limitini tejaydi)."""
    ex, k = await _args(request)
    if ex != "binance":
        return web.json_response({"err": "ex"})
    try:
        b = await request.json()
        us = await cex.bn_ustate(k, min(60.0, float(b.get("ttl") or 5)))
        if b.get("spot"):      # bildirishnomalar: spot balanslar (spot limiti alohida)
            try:
                us["assets"] = [{"a": a, "q": q} for a, q in (await cex.bn_spot(k)).items() if q > 0]
            except Exception:
                us["ok"] = False
        return web.json_response({"us": us})
    except Exception as e:
        log.info("ustate xato: %s", type(e).__name__)
        return web.json_response({"err": "api"})


async def history(request):
    ex, k = await _args(request)
    try:
        return web.json_response({"hist": await cex.history(ex, k)})
    except cex.ApiErr as e:
        log.info("history xato (%s): %s — %s", ex, e.code, e.text[:200])
        return web.json_response({"err": e.code, "msg": e.text[:200]})
    except Exception:
        log.warning("history xato (%s)", ex, exc_info=True)
        return web.json_response({"err": "api"})


async def trades(request):
    ex, k = await _args(request)
    try:
        return web.json_response({"trades": await cex.trades(ex, k)})
    except cex.ApiErr as e:
        log.info("trades xato (%s): %s — %s", ex, e.code, e.text[:200])
        return web.json_response({"err": e.code, "msg": e.text[:200]})
    except Exception:
        log.warning("trades xato (%s)", ex, exc_info=True)
        return web.json_response({"err": "api"})


async def trade(request):
    ex, k = await _args(request)
    try:
        b = await request.json()
    except Exception:
        raise web.HTTPBadRequest()
    op, a = str(b.get("op") or ""), b.get("a") or {}
    if not isinstance(a, dict):
        raise web.HTTPBadRequest()
    try:
        return web.json_response({"r": await cex.trade(ex, k, op, a)})
    except cex.ApiErr as e:
        log.info("trade %s rad (%s): %s — %s", op, ex, e.code, e.text[:200])
        return web.json_response({"err": e.code, "msg": e.text[:200]})
    except Exception:
        log.warning("trade %s xato (%s)", op, ex, exc_info=True)
        return web.json_response({"err": "api"})


# 424: grafik orderflow — Binance futures ochiq ma'lumotlari (kalitsiz). Faqat oq ro'yxatdagi yo'llar va parametrlar.
_MKT = {"oi": "/futures/data/openInterestHist", "ls": "/futures/data/globalLongShortAccountRatio", "fund": "/fapi/v1/fundingRate"}
_MKT_P = {"5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d"}


# 543: Binance REST himoyasi — relay IP'si ko'p so'rovdan ban olgan edi (418/429 e'tiborsiz qoldirilib, ban uzaygan).
# 429/418 kelsa Retry-After tugaguncha shu turdagi (spot / futures) Binance so'rovlari yuborilmaydi;
# daqiqalik og'irlik limitning 60% idan oshsa — keyingi daqiqagacha kutiladi (foydalanuvchi savdosi uchun zaxira qoladi).
# 662: fon so'rovlari (top-100 DOM yozuvi, heatmap) — og'irlik 40% dan oshsa daqiqa oxirigacha kutadi («bg»);
# foydalanuvchi so'rovlari (order book, narxlar) — 85% gacha. Avval hammasi 60% da to'xtardi: fon yozuvi limitni yeb,
# har daqiqa oxirida va har 5 daqiqada foydalanuvchilarning order book/narx so'rovlari BnBusy bilan rad etilardi.
_BN = {"spot": {"until": 0.0, "bg": 0.0, "w": 0}, "fut": {"until": 0.0, "bg": 0.0, "w": 0}}
# 667: FG yana 60% — 85% da hisob so'rovlariga (cex.py: pozitsiya/savdo, bu hisobga kirmaydi) limitning atigi 15% i qolardi;
# 665 relizidan keyin qayta ishga tushish yukida relay IP'si Binance'dan 418 ban oldi (15:38) va ~20 daqiqa birja qismi ishlamadi
_BN_FG, _BN_BG = 0.60, 0.35
_BN_LIM = {"spot": 6000, "fut": 2400}
# 636c: foydalanuvchi hisobi so'rovlari (cex.py) Binance IP limitiga (429/418) urilsa — ochiq bozor so'rovlari ham to'xtaydi
# 726: 636c dagi ilgak HTTP 429/418 da chaqirilmasdi (`_req` undan oldin xato berardi) — endi `_req` ning o'zida
cex.RATE_HOOK = lambda k, until: _BN[k].update(until=max(_BN[k]["until"], until))


class BnBusy(Exception):
    pass


def bn_free(kind: str) -> bool:
    return _time.time() >= _BN[kind]["until"]


async def bn_get(c, url: str, params: dict | None = None, bg: bool = False):
    k = "fut" if "fapi.binance.com" in url else "spot"
    now = _time.time()
    if now < (max(_BN[k]["until"], _BN[k]["bg"]) if bg else _BN[k]["until"]):
        raise BnBusy(k)
    cex._BN_SENT[k].append(now)
    r = await c.get(url, params=params)
    if r.status_code in (418, 429):
        _BN[k]["until"] = max(_BN[k]["until"], cex.bn_hold(k, r.status_code, r.headers.get("retry-after")))   # 726: hisob so'rovlari ham
        raise BnBusy(k)
    try:
        w = int(r.headers.get("x-mbx-used-weight-1m") or 0)
    except ValueError:
        w = 0
    _BN[k]["w"] = w
    nxt = now + (60 - now % 60) + 1
    if w > _BN_LIM[k] * _BN_FG:
        _BN[k]["until"] = nxt
    if w > _BN_LIM[k] * _BN_BG:
        _BN[k]["bg"] = nxt
    return r


_DW_C: dict = {}      # 543: depth_wide xom kitoblari keshi (sym, rejim) → (vaqt, books), 10 s


async def depth_wide(sym: str, step: float, lite: bool = False, mode: str = "", bg: bool = False) -> list:
    """512: keng order book — Binance spot (5000) + Binance USDⓈ-M futures (1000) + OKX spot (books-full 5000) +
    Coinbase (level2, to'liq; BASE-USD). `step` narx qadamiga yig'iladi, joriy narxdan ±15%: [[bin o'rtasi, base hajm, 1/-1], ...]."""
    import asyncio
    import math
    import httpx
    base = sym[:-4]
    # 523: lite — fonda 100 ta coin yozish uchun yengil (Binance og'irligi 250 → 50; OKX 400 qator)
    # 543: lite — spot 500 (og'irlik 25) + futures 500 (10); mid — spot 1000 (50) + futures 1000 (20); to'liq — spot 5000 (250)
    mode = "lite" if lite else (mode or "full")
    srcs = [("https://api.binance.com/api/v3/depth", {"symbol": sym, "limit": {"lite": 500, "mid": 1000}.get(mode, 5000)}, "bn"),
            ("https://fapi.binance.com/fapi/v1/depth", {"symbol": sym, "limit": 500 if lite else 1000}, "bn"),
            ("https://www.okx.com/api/v5/market/books" if lite else "https://www.okx.com/api/v5/market/books-full",
             {"instId": f"{base}-USDT", "sz": 400 if lite else 5000}, "okx"),
            (f"https://api.exchange.coinbase.com/products/{base}-USD/book", {"level": 2}, "cb")]
    hit = _DW_C.get((sym, mode))
    if hit and _time.time() - hit[0] < 10:
        books = hit[1]
    else:
        books = None
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "tc-relay"}) as c:
        async def one(u, q, kind):
            try:
                r = await (bn_get(c, u, q, bg=bg) if kind == "bn" else c.get(u, params=q))
                if r.status_code != 200:
                    return None
                j = r.json() or {}
                if kind == "okx":
                    d = (j.get("data") or [{}])[0]
                    return {"bids": [x[:2] for x in d.get("bids") or []], "asks": [x[:2] for x in d.get("asks") or []]}
                return {"bids": [x[:2] for x in j.get("bids") or []], "asks": [x[:2] for x in j.get("asks") or []]}
            except Exception:
                return None
        if books is None:
            books = [b for b in await asyncio.gather(*[one(*x) for x in srcs]) if b]
            _DW_C[(sym, mode)] = (_time.time(), books)
            if len(_DW_C) > 300:
                for k_ in sorted(_DW_C, key=lambda k_: _DW_C[k_][0])[:100]:
                    _DW_C.pop(k_, None)
    if not books:
        return []
    bb = max((float(b["bids"][0][0]) for b in books if b["bids"]), default=0)
    aa = min((float(b["asks"][0][0]) for b in books if b["asks"]), default=0)
    if not bb or not aa:
        return []
    mid = (bb + aa) / 2
    if not step or step <= 0 or not math.isfinite(step):
        step = mid * 0.0005
    lo, hi = mid * 0.85, mid * 1.15
    agg: dict = {}
    for b in books:
        for side, sg in (("bids", 1), ("asks", -1)):
            for p, q in b[side]:
                try:
                    p, q = float(p), float(q)
                except (TypeError, ValueError):
                    continue
                if lo <= p <= hi and q > 0:
                    k = (int(p // step), sg)
                    agg[k] = agg.get(k, 0.0) + q
    return [[(i + 0.5) * step, round(q, 6), sg] for (i, sg), q in agg.items()]


# 564: grafik qidiruvi TradingView kabi — bir juftlik bir nechta birjada (Binance, Bybit, OKX, Bitget; spot va perpetual).
# xsyms — birjalarning USDT juftliklari (asos nomlari), 6 soat kesh; xk — tanlangan birja shamlari [[t,o,h,l,c,v,(tb)],...].
_XS: dict = {"at": 0.0, "d": None}
_XK_TF = {"by": {"1m": "1", "5m": "5", "15m": "15", "30m": "30", "1h": "60", "4h": "240", "1d": "D", "1w": "W", "1M": "M"},
          "okx": {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1H", "4h": "4H", "1d": "1Dutc", "1w": "1Wutc",
                  "1M": "1Mutc"},
          "bgs": {"1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min", "1h": "1h", "4h": "4h", "1d": "1day",
                  "1w": "1week", "1M": "1M"},
          "bgp": {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1H", "4h": "4H", "1d": "1D", "1w": "1W",
                  "1M": "1M"}}


async def _xsyms() -> dict:
    import asyncio
    import httpx
    if _XS["d"] is not None and _time.time() - _XS["at"] < 21600:
        return _XS["d"]
    out: dict = {}
    async with httpx.AsyncClient(timeout=25, headers={"User-Agent": "tc-relay"}) as c:
        async def js(u, q=None, bn=False):
            for _try in range(2):
                try:
                    r = await (bn_get(c, u, q) if bn else c.get(u, params=q))
                    return r.json() if r.status_code == 200 else None
                except BnBusy as e:
                    # 634b: Binance vaqtincha cheklagan (og'irlik/429) — kutib bir marta qayta (avval darhol bo'sh ro'yxat 6 soatga qolardi)
                    k = str(e) if str(e) in _BN else ("fut" if "fapi" in u else "spot")
                    w = max(1.0, min(65.0, _BN[k]["until"] - _time.time() + 1))
                    if _try:
                        return None
                    await asyncio.sleep(w)
                except Exception:
                    return None
            return None

        async def bn():
            a = await js("https://api.binance.com/api/v3/exchangeInfo", {"permissions": "SPOT", "symbolStatus": "TRADING"}, True)
            b = await js("https://fapi.binance.com/fapi/v1/exchangeInfo", None, True)
            sp = [x["baseAsset"] for x in (a or {}).get("symbols") or [] if x.get("quoteAsset") == "USDT"
                  and x.get("status") == "TRADING"]
            # 634: contractType tekshirilmaydi — yangi turlar (masalan CCUSDT, TradFi XAUUSDT) ham perpetual; muddatli
            # kontraktlar (BTCUSDT_250328) `symbol == asos+USDT` sharti bilan baribir tushib qoladi
            pp = [x["baseAsset"] for x in (b or {}).get("symbols") or [] if x.get("quoteAsset") == "USDT"
                  and x.get("status") == "TRADING" and x.get("symbol") == x.get("baseAsset", "") + "USDT"]
            log.info("xsyms Binance: spot %d, perpetual %d (CC: %s, XAU: %s)", len(sp), len(pp), "CC" in pp, "XAU" in pp)
            return "bn", sp, pp

        async def by():
            a = await js("https://api.bybit.com/v5/market/instruments-info", {"category": "spot", "limit": 1000})
            sp = [x["baseCoin"] for x in ((a or {}).get("result") or {}).get("list") or []
                  if x.get("quoteCoin") == "USDT" and x.get("status") == "Trading" and x.get("symbol") == x.get("baseCoin", "") + "USDT"]
            pp, cur = [], ""
            for _ in range(5):
                q = {"category": "linear", "limit": 1000}
                if cur:
                    q["cursor"] = cur
                b = ((await js("https://api.bybit.com/v5/market/instruments-info", q)) or {}).get("result") or {}
                pp += [x["baseCoin"] for x in b.get("list") or [] if x.get("quoteCoin") == "USDT"
                       and x.get("contractType") == "LinearPerpetual" and x.get("status") == "Trading"
                       and x.get("symbol") == x.get("baseCoin", "") + "USDT"]
                cur = b.get("nextPageCursor") or ""
                if not cur:
                    break
            return "by", sp, pp

        async def okx():
            a = await js("https://www.okx.com/api/v5/public/instruments", {"instType": "SPOT"})
            b = await js("https://www.okx.com/api/v5/public/instruments", {"instType": "SWAP"})
            sp = [x["baseCcy"] for x in (a or {}).get("data") or [] if x.get("quoteCcy") == "USDT" and x.get("state") == "live"]
            pp = [x["instId"].split("-")[0] for x in (b or {}).get("data") or [] if x.get("settleCcy") == "USDT"
                  and x.get("state") == "live" and str(x.get("instId", "")).endswith("-USDT-SWAP")]
            return "okx", sp, pp

        async def bg():
            a = await js("https://api.bitget.com/api/v2/spot/public/symbols")
            b = await js("https://api.bitget.com/api/v2/mix/market/contracts", {"productType": "USDT-FUTURES"})
            sp = [x["baseCoin"] for x in (a or {}).get("data") or [] if x.get("quoteCoin") == "USDT"
                  and x.get("status") == "online" and x.get("symbol") == x.get("baseCoin", "") + "USDT"]
            pp = [x["baseCoin"] for x in (b or {}).get("data") or [] if x.get("quoteCoin") == "USDT"
                  and x.get("symbolStatus") == "normal" and x.get("symbol") == x.get("baseCoin", "") + "USDT"]
            return "bg", sp, pp

        for r in await asyncio.gather(bn(), by(), okx(), bg(), return_exceptions=True):
            if isinstance(r, tuple):
                ex, sp, pp = r
                sp, pp = sorted({b.upper() for b in sp if b}), sorted({b.upper() for b in pp if b})
                if sp or pp:
                    out[ex] = [sp, pp]
                log.info("Birja juftliklari %s: spot %s, perpetual %s", ex, len(sp), len(pp))
            else:
                log.info("Birja juftliklari olinmadi: %s", type(r).__name__)
    old = _XS["d"] or {}
    for ex, v in old.items():           # bitta birja javob bermasa — eskisi qoladi
        out.setdefault(ex, v)
        if len(v) > 1 and len(out[ex]) > 1:   # 634b: ro'yxatning bir qismi (masalan perpetual) bo'sh kelsa — eskisi
            out[ex] = [out[ex][0] or v[0], out[ex][1] or v[1]]
    bnp = len((out.get("bn") or [[], []])[1]) if len(out.get("bn") or []) > 1 else 0
    full = len(out) >= 3 and bnp > 0
    # to'liq bo'lmasa — 2 daqiqadan keyin qayta yig'iladi (avval 6 soatga qolib ketardi)
    _XS["d"], _XS["at"] = out, _time.time() if full else _time.time() - 21600 + 120
    return out


async def _xk(ex: str, mk: str, pair: str, tf: str, start: int, end: int, limit: int) -> list:
    import httpx
    base = pair[:-4]
    end = end or int(_time.time() * 1000)
    rows: list = []
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "tc-relay"}) as c:
        if ex == "bn" and mk != "p":                       # 636b: spot so'ralsa perpetual shamlari qaytmasin
            return []
        if ex == "bn":                                     # faqat perpetual (spot — web servisda data-api orqali)
            r = await bn_get(c, "https://fapi.binance.com/fapi/v1/klines",
                             {"symbol": pair, "interval": tf, "startTime": start, "endTime": end, "limit": min(limit, 1000)})
            if r.status_code == 200:
                rows = [[int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]), float(k[9])]
                        for k in r.json() or []]
        elif ex == "by":
            r = await c.get("https://api.bybit.com/v5/market/kline",
                            params={"category": "linear" if mk == "p" else "spot", "symbol": pair,
                                    "interval": _XK_TF["by"][tf], "start": start, "end": end, "limit": min(limit, 1000)})
            if r.status_code == 200:
                rows = [[int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])]
                        for k in ((r.json() or {}).get("result") or {}).get("list") or []]
        elif ex == "okx":
            inst, after = base + "-USDT" + ("-SWAP" if mk == "p" else ""), end + 1
            for _ in range(min(10, max(1, (limit + 99) // 100))):
                r = await c.get("https://www.okx.com/api/v5/market/history-candles",
                                params={"instId": inst, "bar": _XK_TF["okx"][tf], "after": after, "limit": 100})
                d = (r.json() or {}).get("data") or [] if r.status_code == 200 else []
                if not d:
                    break
                vi = 6 if mk == "p" else 5                  # swap: vol — kontrakt, volCcy — tanga
                rows += [[int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[vi])] for k in d]
                after = int(d[-1][0])
                if after <= start or len(d) < 100:
                    break
        elif ex == "bg":
            if mk == "p":
                u, q = "https://api.bitget.com/api/v2/mix/market/candles", {"symbol": pair, "productType": "USDT-FUTURES",
                                                                            "granularity": _XK_TF["bgp"][tf]}
            else:
                u, q = "https://api.bitget.com/api/v2/spot/market/candles", {"symbol": pair, "granularity": _XK_TF["bgs"][tf]}
            q.update({"endTime": end, "limit": min(limit, 1000)})
            r = await c.get(u, params=q)
            if r.status_code == 200:
                rows = [[int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])]
                        for k in (r.json() or {}).get("data") or []]
            else:
                log.info("Bitget shamlari %s %s: %s", pair, tf, r.text[:200])
    rows = sorted({x[0]: x for x in rows if start <= x[0] <= end}.values())
    return rows[-limit:]


# 636: birja bo'yicha narxlar (watchlist har juftlik o'z birjasidan): {asos: [oxirgi narx, 24s %]}, 15 s kesh.
_XT: dict = {}


async def _xt(ex: str, mk: str) -> dict:
    import httpx
    hit = _XT.get((ex, mk))
    if hit and _time.time() - hit[0] < (30 if ex == "bn" else 15):   # Binance og'irligini tejash
        return hit[1]
    out: dict = {}

    def f(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "tc-relay"}) as c:
        try:
            if ex == "bn":
                u = "https://fapi.binance.com/fapi/v1/ticker/24hr" if mk == "p" else "https://api.binance.com/api/v3/ticker/24hr"
                r = await bn_get(c, u, None if mk == "p" else {"type": "MINI"})
                for x in (r.json() if r.status_code == 200 else []) or []:
                    sy = x.get("symbol") or ""
                    if sy.endswith("USDT"):
                        lp, op = f(x.get("lastPrice")), f(x.get("openPrice"))
                        pc = f(x.get("priceChangePercent"))
                        if pc is None and lp and op:
                            pc = (lp / op - 1) * 100
                        if lp:
                            out[sy[:-4]] = [lp, round(pc, 2) if pc is not None else None]
            elif ex == "by":
                r = await c.get("https://api.bybit.com/v5/market/tickers", params={"category": "linear" if mk == "p" else "spot"})
                for x in ((r.json() or {}).get("result") or {}).get("list") or []:
                    sy = x.get("symbol") or ""
                    lp, pc = f(x.get("lastPrice")), f(x.get("price24hPcnt"))
                    if sy.endswith("USDT") and lp:
                        out[sy[:-4]] = [lp, round(pc * 100, 2) if pc is not None else None]
            elif ex == "okx":
                r = await c.get("https://www.okx.com/api/v5/market/tickers", params={"instType": "SWAP" if mk == "p" else "SPOT"})
                suf = "-USDT-SWAP" if mk == "p" else "-USDT"
                for x in (r.json() or {}).get("data") or []:
                    iid = x.get("instId") or ""
                    lp, op = f(x.get("last")), f(x.get("sodUtc0") or x.get("open24h"))
                    if iid.endswith(suf) and iid.count("-") == suf.count("-") and lp:
                        o24 = f(x.get("open24h"))
                        out[iid[:-len(suf)]] = [lp, round((lp / o24 - 1) * 100, 2) if o24 else None]
            elif ex == "bg":
                if mk == "p":
                    r = await c.get("https://api.bitget.com/api/v2/mix/market/tickers", params={"productType": "USDT-FUTURES"})
                else:
                    r = await c.get("https://api.bitget.com/api/v2/spot/market/tickers")
                for x in (r.json() or {}).get("data") or []:
                    sy = x.get("symbol") or ""
                    lp, pc = f(x.get("lastPr")), f(x.get("change24h"))
                    if sy.endswith("USDT") and lp:
                        out[sy[:-4]] = [lp, round(pc * 100, 2) if pc is not None else None]
        except Exception as e:
            log.info("Narxlar (%s %s) olinmadi: %s", ex, mk, type(e).__name__)
    if out:                                        # 4-qoida: bo'sh natija keshlanmaydi
        _XT[(ex, mk)] = (_time.time(), out)
    elif hit:
        return hit[1]
    return out


async def mkt_fetch(kind: str, sym: str, period: str) -> list:
    import asyncio
    import re
    import httpx
    if kind == "xsyms":
        return await _xsyms()
    if kind == "xt":
        m_ = re.fullmatch(r"(bn|by|okx|bg):([sp])", sym)
        if not m_:
            raise ValueError("bad")
        return await _xt(m_.group(1), m_.group(2))
    if kind == "xk":
        m_ = re.fullmatch(r"(bn|by|okx|bg):([sp]):([A-Z0-9]{1,20}USDT)", sym)
        try:
            tf_, st_, en_, li_ = str(period).split(",")
            st_, en_, li_ = int(st_), int(en_), max(1, min(1000, int(li_)))
        except ValueError:
            raise ValueError("bad")
        if not m_ or tf_ not in _XK_TF["by"] or (m_.group(1) == "bn" and m_.group(2) == "s"):
            raise ValueError("bad")
        return await _xk(m_.group(1), m_.group(2), m_.group(3), tf_, st_, en_, li_)
    if kind == "tns":                              # 560: Time & Sales (brauzer Binance/MEXC'ga ulana olmasa — server orqali)
        if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
            raise ValueError("bad")
        try:
            since = int(float(period or 0))
        except ValueError:
            since = 0
        OF["want"][sym] = _time.time() + 7200
        S = OF["syms"].get(sym)
        tr = [list(x) for x in S.tr if x[0] > since][-400:] if S is not None else []
        return {"on": sym in OF["conn"], "n": len(S.mins) if S is not None else 0, "tr": tr}
    if kind == "of":                               # 530: real vaqt order flow
        if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
            raise ValueError("bad")
        try:
            since = int(float(period or 0))
        except ValueError:
            since = 0
        return of_data(sym, since)
    if kind == "depthw":
        if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
            raise ValueError("bad")
        ps = str(period or "").split("|")
        try:
            st = float(ps[0] or 0)
        except ValueError:
            st = 0.0
        md = ps[1] if len(ps) > 1 else ""
        return await depth_wide(sym, st, lite=md == "lite", mode=md if md == "mid" else "", bg="bg" in ps[2:])
    if kind == "depth":
        # 434: order book (spot, 1000 daraja) — grafikdagi «devorlar» uchun
        if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
            raise ValueError("bad")
        # 510: period="big" — heatmap uchun chuqurroq: spot 5000 daraja + USDⓈ-M futures 1000 daraja (bir narxda qo'shiladi)
        big = period == "big"
        async with httpx.AsyncClient(timeout=15) as c:
            r = await bn_get(c, "https://api.binance.com/api/v3/depth", {"symbol": sym, "limit": 5000 if big else 1000})
            rf = None
            if big:
                try:
                    rf = await bn_get(c, "https://fapi.binance.com/fapi/v1/depth", {"symbol": sym, "limit": 1000})
                except (httpx.HTTPError, BnBusy):
                    rf = None
        if r.status_code == 400 and not (rf is not None and rf.status_code == 200):
            return []
        books = [r.json() or {}] if r.status_code == 200 else []
        if r.status_code not in (200, 400):
            r.raise_for_status()
        if rf is not None and rf.status_code == 200:
            books.append(rf.json() or {})
        if len(books) == 1:
            j = books[0]
            return [[float(p), float(q), 1] for p, q in j.get("bids") or []] + [[float(p), float(q), -1] for p, q in j.get("asks") or []]
        agg: dict = {}
        for j in books:
            for side, sg in (("bids", 1), ("asks", -1)):
                for p, q in j.get(side) or []:
                    k = (float(p), sg)
                    agg[k] = agg.get(k, 0.0) + float(q)
        return [[p, q, sg] for (p, sg), q in agg.items()]
    bg = False
    if isinstance(period, str) and period.endswith("|bg"):       # 665: avto tahlil fon tsikli — limitning kichik ulushida
        period, bg = period[:-3], True
    if kind not in _MKT or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym) or (kind != "fund" and period not in _MKT_P):
        raise ValueError("bad")
    q = {"symbol": sym, "limit": 1000} if kind == "fund" else {"symbol": sym, "period": period, "limit": 500}
    async with httpx.AsyncClient(timeout=15) as c:
        try:
            r = await bn_get(c, "https://fapi.binance.com" + _MKT[kind], q, bg=bg)
        except BnBusy:
            # 665: fon so'rovi rad etilmaydi — limit oynasi tugaguncha (≤65 s) kutib bir marta qayta; kontekstsiz signal chiqmasin
            w = max(_BN["fut"]["until"], _BN["fut"]["bg"]) - _time.time()
            if not bg or w > 65:
                raise
            await asyncio.sleep(max(0.5, w + 0.5))
            r = await bn_get(c, "https://fapi.binance.com" + _MKT[kind], q, bg=bg)
    if r.status_code == 400:
        return []          # bu juftlik futures'da yo'q
    r.raise_for_status()
    out = []
    for x in r.json() or []:
        try:
            if kind == "oi":
                out.append([int(x["timestamp"]), float(x["sumOpenInterestValue"])])
            elif kind == "ls":
                out.append([int(x["timestamp"]), float(x["longShortRatio"])])
            else:
                out.append([int(x["fundingTime"]), float(x["fundingRate"]) * 100])
        except (KeyError, TypeError, ValueError):
            continue
    return out


# ===== 530: real vaqt order flow dvigateli — Binance USDⓈ-M futures WebSocket (aggTrade + depth20@100ms) =====
# Kuzatiladigan juftliklar: 24 soatlik hajm bo'yicha top 12 + so'ralganlar (2 soat, ≤10). Har juftlik uchun:
#   - haqiqiy daqiqalik footprint (narx qadami ≈ narx×0.01%): [t, b0, sotuv[], xarid[], o, h, l, c], 24 soat xotirada;
#   - aysberg: eng yaxshi bid/ask darajasida bajarilgan hajm ko'rinib turgan (depth20) eng katta hajmdan ≥4× (≥$30k va daqiqalik
#     median hajmning ≥25%) va daraja turibdi;
#   - absorbsiya: daqiqa deltasi oxirgi 2 soat medianasidan ≥3× katta, lekin narx teskari yopilgan.
# Voqealar (≤300) — [{"k": "ice"|"abs", "t", "p", "sd": "bid"|"ask", "q", "usd", ...}].
import array as _array
import asyncio as _aio
import collections as _col
import json as _json
import math as _math
import time as _time

OF: dict = {"syms": {}, "want": {}, "top": [], "top_at": 0.0, "conn": (), "task": None, "msgs": 0,
            "bnf": set(), "byf": set(), "bn": (), "by": (), "task2": None}


def _of_nice(x: float) -> float:
    if not x > 0:
        return 1.0
    e = 10 ** _math.floor(_math.log10(x))
    for m in (1, 2, 2.5, 5, 10):
        if x <= m * e:
            return m * e
    return 10 * e


class _OS:
    __slots__ = ("st", "mins", "cur", "bids", "asks", "ice", "ev", "absd", "absv", "tr")

    def __init__(self):
        self.st = 0.0
        self.mins = _col.deque(maxlen=1440)
        self.cur = None            # [t, {bin: [sotuv, xarid]}, o, h, l, c]
        self.bids: dict = {}
        self.asks: dict = {}
        self.ice: dict = {}        # "bid"/"ask" -> [narx, bajarilgan, ko'ringan max, t0, oxirgi, yuborilgan daraja]
        self.ev = _col.deque(maxlen=300)
        self.absd = _col.deque(maxlen=120)
        self.absv = _col.deque(maxlen=120)
        self.tr = _col.deque(maxlen=800)   # 560: Time & Sales — oxirgi savdolar (≥$300) [T, narx, miqdor, xarid?]


def _of_roll(S: _OS) -> None:
    c = S.cur
    if not c or not c[1]:
        return
    ks = sorted(c[1])
    b0 = ks[0]
    n = ks[-1] - b0 + 1
    if n > 4000:
        return
    sl = _array.array("f", bytes(4 * n))
    by = _array.array("f", bytes(4 * n))
    for k, (a, b) in c[1].items():
        sl[k - b0] = a
        by[k - b0] = b
    S.mins.append((c[0], b0, sl, by, c[2], c[3], c[4], c[5]))
    # absorbsiya
    ts, tb = sum(sl), sum(by)
    d = tb - ts
    vol = ts + tb
    if len(S.absd) >= 30:
        md = sorted(S.absd)[len(S.absd) // 2]
        mv = sorted(S.absv)[len(S.absv) // 2]
        rng = max(c[3] - c[4], 1e-12)
        if md > 0 and abs(d) >= 3 * md and vol >= mv:
            if d < 0 and (c[5] >= c[2] or (c[5] - c[4]) / rng >= 0.6):
                i = max(range(n), key=lambda j: sl[j])
                S.ev.append({"k": "abs", "t": c[0], "p": (b0 + i + .5) * S.st, "sd": "bid", "q": round(-d, 4), "usd": round(-d * c[5])})
            elif d > 0 and (c[5] <= c[2] or (c[3] - c[5]) / rng >= 0.6):
                i = max(range(n), key=lambda j: by[j])
                S.ev.append({"k": "abs", "t": c[0], "p": (b0 + i + .5) * S.st, "sd": "ask", "q": round(d, 4), "usd": round(d * c[5])})
    S.absd.append(abs(d))
    S.absv.append(vol)


def _of_trade(S: _OS, d: dict) -> None:
    try:
        p, q, T, sell = float(d["p"]), float(d["q"]), int(d["T"]), bool(d["m"])
    except (KeyError, TypeError, ValueError):
        return
    # 565: kichik tangalarda (daqiqalik hajm < $200k) mayda savdolar ham — aks holda T&S deyarli bo'sh
    if p * q >= (300 if not S.absv or S.absv[-1] * p >= 200000 else 20):
        S.tr.append((T, p, q, 0 if sell else 1))
    if not S.st:
        S.st = _of_nice(p * 0.0001)
    t = T - T % 60000
    c = S.cur
    if c is None or c[0] != t:
        if c is not None and t > c[0]:
            _of_roll(S)
        c = S.cur = [t, {}, p, p, p, p]
    k = int(p // S.st)
    v = c[1].get(k)
    if v is None:
        v = c[1][k] = [0.0, 0.0]
    v[0 if sell else 1] += q
    c[3] = max(c[3], p)
    c[4] = min(c[4], p)
    c[5] = p
    # aysberg: sotuvchi tashabbusi — bid darajasiga uriladi, xaridor — ask. Har tomonda faqat joriy (urilayotgan) daraja
    # kuzatiladi: boshqa narxda savdo bo'lsa yoki 20 s savdo bo'lmasa — hisob yangidan boshlanadi.
    sd = "bid" if sell else "ask"
    book = S.bids if sell else S.asks
    e = S.ice.get(sd)
    if e is None or e[0] != p or T - e[4] > 20000:
        e = S.ice[sd] = [p, 0.0, book.get(p, 0.0), T, T, 0]
    e[1] += q
    e[2] = max(e[2], book.get(p, 0.0))
    e[4] = T
    mult = e[1] / max(e[2], 1e-12)
    mv = sorted(S.absv)[len(S.absv) // 2] if len(S.absv) >= 10 else 0.0
    usd = e[1] * p
    # 565: chegara tanga hajmiga mos: katta tangalarda daqiqalik hajmning 0.5%, kichiklarida median daqiqaning 25% ($2k–$30k)
    thr = max(mv * p * 0.005, min(30000.0, max(2000.0, mv * p * 0.25))) if mv > 0 else 30000.0
    if mult >= 4 and usd >= thr and book.get(p, 0.0) > 0:   # 559: daqiqalik hajmning 10% → 0.5% (BTC'da ~$4.5M talab qilinib, aysberg deyarli topilmasdi)
        lvl = int(_math.log2(mult / 4)) + 1
        if lvl > e[5]:
            e[5] = lvl
            S.ev.append({"k": "ice", "t": T, "t0": e[3], "p": p, "sd": sd, "q": round(e[1], 4), "disp": round(e[2], 4),
                         "usd": round(usd), "x": round(mult, 1)})


def _of_depth(S: _OS, d: dict) -> None:
    try:
        S.bids = {float(a): float(b) for a, b in d.get("b") or []}
        S.asks = {float(a): float(b) for a, b in d.get("a") or []}
    except (TypeError, ValueError):
        pass


def _of_wanted() -> list:
    now = _time.time()
    for k in [k for k, v in OF["want"].items() if v < now]:
        OF["want"].pop(k, None)
    w = list(OF["top"]) + sorted(OF["want"], key=lambda k: -OF["want"][k])[:30]
    out = []
    for x in w:
        if x not in out:
            out.append(x)
    return sorted(out)


async def _of_top() -> None:
    import httpx
    if _time.time() - OF["top_at"] < 3600 and OF["top"]:
        return
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await bn_get(c, "https://fapi.binance.com/fapi/v1/ticker/24hr")
            rows = [x for x in r.json() if str(x.get("symbol", "")).endswith("USDT")]
        rows.sort(key=lambda x: -float(x.get("quoteVolume") or 0))
        OF["top"] = [x["symbol"] for x in rows[:12]]
        OF["bnf"] = {x["symbol"] for x in rows}
        OF["top_at"] = _time.time()
        try:
            OF["byf"] = {b + "USDT" for b in ((await _xsyms()).get("by") or [[], []])[1]}
        except Exception:
            pass
    except Exception as e:
        log.info("Order flow top ro'yxati olinmadi: %s", type(e).__name__)
        OF["top_at"] = _time.time() - 3000


def _of_split() -> tuple:
    """565: Binance futures'da borlari — Binance oqimiga, yo'qlari (Bybit linear'da bo'lsa) — Bybit oqimiga."""
    w = _of_wanted()
    bnf, byf = OF["bnf"], OF["byf"]
    bn = [x for x in w if not bnf or x in bnf]
    by = [x for x in w if bnf and x not in bnf and x in byf]
    return bn, by


# 699: Binance fyuchers WS 2026-04-23 dan yangi manzillarda — eski /ws va /stream hech narsa yubormaydi (ulanib uziladi).
# aggTrade — /market, depth — /public: ikkita ulanish, bir xil juftliklar ro'yxati bilan.
OF_BN_WS = {"market": ("wss://fstream.binance.com/market/stream", "@aggTrade"),
            "public": ("wss://fstream.binance.com/public/stream", "@depth20@100ms")}


async def _of_run(kind: str = "market") -> None:
    """565: bitta doimiy ulanish, juftliklar SUBSCRIBE/UNSUBSCRIBE bilan qo'shiladi/olinadi — ro'yxat o'zgarganda qayta
    ulanmaydi (avval har ~30 s qayta ulanib, savdolar oqimi va aysberg holati uzilardi). 699: `kind` — market (savdolar,
    ro'yxat holati OF["bn"] shu ulanishda) yoki public (stakan)."""
    import aiohttp
    url, suf = OF_BN_WS[kind]
    main = kind == "market"
    while True:
        await _of_top()
        cur: set = set()
        rid = 0
        try:
            async with aiohttp.ClientSession() as cs:
                async with cs.ws_connect(url, heartbeat=30, max_msg_size=0) as ws:
                    async def sync():
                        nonlocal cur, rid
                        want = set(_of_split()[0])
                        add, rem = sorted(want - cur), sorted(cur - want)
                        for lst, meth in ((rem, "UNSUBSCRIBE"), (add, "SUBSCRIBE")):
                            for i in range(0, len(lst), 50):
                                rid += 1
                                prm = [f"{x.lower()}{suf}" for x in lst[i:i + 50]]
                                await ws.send_str(_json.dumps({"method": meth, "params": prm, "id": rid}))
                                await _aio.sleep(0.3)          # Binance: ≤10 xabar/s
                        cur = want
                        if main:
                            OF["bn"] = tuple(sorted(cur))
                            OF["conn"] = tuple(sorted(set(OF["bn"]) | set(OF["by"])))
                        if add or rem:
                            log.info("Order flow WS (Binance %s): %s ta juftlik (+%s −%s)", kind, len(cur), len(add), len(rem))
                    await sync()
                    t_chk = _time.time()
                    async for msg in ws:
                        if msg.type != aiohttp.WSMsgType.TEXT:
                            break
                        j = _json.loads(msg.data)
                        stn = j.get("stream")
                        if stn:
                            sym = stn.split("@", 1)[0].upper()
                            S = OF["syms"].get(sym)
                            if S is None:
                                S = OF["syms"][sym] = _OS()
                            if "@aggTrade" in stn:
                                _of_trade(S, j.get("data") or {})
                            else:
                                _of_depth(S, j.get("data") or {})
                            OF["msgs"] += 1
                        if _time.time() - t_chk > 10:
                            t_chk = _time.time()
                            await _of_top()
                            await sync()
        except Exception as e:
            log.info("Order flow WS (Binance %s) uzildi: %s", kind, type(e).__name__)
        if main:
            OF["bn"] = ()
        await _aio.sleep(2)


async def _of_run_by() -> None:
    """565: Binance futures'da yo'q juftliklar — Bybit linear (publicTrade + orderbook.50) — o'sha _OS hisobiga."""
    import aiohttp
    while True:
        if not _of_split()[1]:
            OF["by"] = ()
            await _aio.sleep(10)
            continue
        cur: set = set()
        try:
            async with aiohttp.ClientSession() as cs:
                async with cs.ws_connect("wss://stream.bybit.com/v5/public/linear", heartbeat=None, max_msg_size=0) as ws:
                    async def sync():
                        nonlocal cur
                        want = set(_of_split()[1])
                        add, rem = sorted(want - cur), sorted(cur - want)
                        for lst, op in ((rem, "unsubscribe"), (add, "subscribe")):
                            for i in range(0, len(lst), 5):
                                a_ = [f"publicTrade.{x}" for x in lst[i:i + 5]] + [f"orderbook.50.{x}" for x in lst[i:i + 5]]
                                await ws.send_str(_json.dumps({"op": op, "args": a_}))
                                await _aio.sleep(0.2)
                        cur = want
                        OF["by"] = tuple(sorted(cur))
                        OF["conn"] = tuple(sorted(set(OF["bn"]) | set(OF["by"])))
                        if add or rem:
                            log.info("Order flow WS (Bybit): %s ta juftlik (+%s −%s)", len(cur), len(add), len(rem))
                    await sync()
                    t_chk = t_ping = _time.time()
                    while True:
                        try:
                            msg = await ws.receive(timeout=5)
                        except _aio.TimeoutError:
                            msg = None
                        if msg is not None:
                            if msg.type != aiohttp.WSMsgType.TEXT:
                                break
                            j = _json.loads(msg.data)
                            tp = j.get("topic") or ""
                            if tp.startswith("publicTrade."):
                                S = OF["syms"].get(tp[12:])
                                if S is None:
                                    S = OF["syms"][tp[12:]] = _OS()
                                for x in j.get("data") or []:
                                    _of_trade(S, {"p": x.get("p"), "q": x.get("v"), "T": x.get("T"), "m": x.get("S") == "Sell"})
                                OF["msgs"] += 1
                            elif tp.startswith("orderbook.50."):
                                S = OF["syms"].get(tp[13:])
                                if S is None:
                                    S = OF["syms"][tp[13:]] = _OS()
                                d = j.get("data") or {}
                                try:
                                    if j.get("type") == "snapshot":
                                        S.bids = {float(a): float(b) for a, b in d.get("b") or []}
                                        S.asks = {float(a): float(b) for a, b in d.get("a") or []}
                                    else:
                                        for side, bk in (("b", S.bids), ("a", S.asks)):
                                            for a, b in d.get(side) or []:
                                                a, b = float(a), float(b)
                                                if b > 0:
                                                    bk[a] = b
                                                else:
                                                    bk.pop(a, None)
                                except (TypeError, ValueError):
                                    pass
                        now = _time.time()
                        if now - t_ping > 20:
                            t_ping = now
                            await ws.send_str('{"op":"ping"}')
                        if now - t_chk > 10:
                            t_chk = now
                            await sync()
                            if not cur:
                                break
        except Exception as e:
            log.info("Order flow WS (Bybit) uzildi: %s", type(e).__name__)
        OF["by"] = ()
        OF["conn"] = tuple(sorted(set(OF["bn"])))
        await _aio.sleep(3)


def _of_na(sym: str) -> int:
    """565: juftlik Binance futures'da ham, Bybit linear'da ham yo'q (ro'yxatlar ma'lum bo'lsa)."""
    return 1 if OF["bnf"] and OF["byf"] and sym not in OF["bnf"] and sym not in OF["byf"] else 0


def of_data(sym: str, since: int) -> dict:
    """Web uchun: daqiqalik footprint (since dan keyin) + voqealar. So'ralgan juftlik 2 soat kuzatiladi."""
    new = sym not in OF["conn"] and sym not in OF["want"]
    OF["want"][sym] = _time.time() + 7200
    S = OF["syms"].get(sym)
    if S is None:
        return {"on": False, "new": new, "st": 0, "m": [], "ev": [], "na": _of_na(sym)}
    m = [[t, b0, [round(x, 4) for x in sl], [round(x, 4) for x in by], o, h, l, c]
         for t, b0, sl, by, o, h, l, c in S.mins if t >= since]
    ev = [e for e in S.ev if e["t"] >= since]
    return {"on": sym in OF["conn"], "st": S.st, "m": m, "ev": ev, "na": _of_na(sym)}


async def _of_start(app):
    OF["task"] = _aio.create_task(_of_run("market"))
    OF["task3"] = _aio.create_task(_of_run("public"))      # 699: stakan alohida ulanishda
    OF["task2"] = _aio.create_task(_of_run_by())


async def mkt(request):
    if not _auth(request):
        raise web.HTTPForbidden()
    try:
        b = await request.json()
        return web.json_response({"d": await mkt_fetch(str(b.get("kind")), str(b.get("sym")), str(b.get("period")))})
    except ValueError:
        raise web.HTTPBadRequest()
    except Exception as e:
        # 665: qaysi so'rov va qaysi limit (spot/fut) — avval faqat «BnBusy» edi, manbani aniqlab bo'lmasdi
        log.info("mkt xato: %s %s (%s)", type(e).__name__, str(e)[:20], str(b.get("kind"))[:12] if isinstance(b, dict) else "?")
        return web.json_response({"err": "api"})


async def health(_request):
    return web.Response(text="ok")


_PING = {
    "binance": "https://api.binance.com/api/v3/time",
    "binance-fut": "https://fapi.binance.com/fapi/v1/time",
    "mexc": "https://api.mexc.com/api/v3/time",
    "mexc-fut": "https://contract.mexc.com/api/v1/contract/ping",
    "bitget": "https://api.bitget.com/api/v2/public/time",
    "bingx": "https://open-api.bingx.com/openApi/swap/v2/server/time",
    "bitunix": "https://fapi.bitunix.com/api/v1/futures/market/tickers?symbols=BTCUSDT",
    "bybit": "https://api.bybit.com/v5/market/time",
    "aster": "https://fapi.asterdex.com/fapi/v1/time",
    "lighter": "https://mainnet.zklighter.elliot.ai/api/v1/status",
}


async def _selfcheck(_app):
    """Ishga tushganda: har birjaning ochiq API'si shu hududdan ochiladimi (451 = hudud bloki)."""
    import httpx
    out = []
    async with httpx.AsyncClient(timeout=10) as c:
        for name, url in _PING.items():
            try:
                r = await c.get(url)
                out.append(f"{name}={r.status_code}")
            except Exception as e:
                out.append(f"{name}={type(e).__name__}")
    if cex._http_px is not None:              # 727
        for name in ("binance", "binance-fut"):
            try:
                out.append(f"{name}@yangi-ip={(await cex._http_px.get(_PING[name])).status_code}")
            except Exception as e:
                out.append(f"{name}@yangi-ip={type(e).__name__}")
    log.info("Birjalarga ulanish tekshiruvi: %s", " ".join(out))


async def bpay_fwd(request):
    """705: Binance Pay so'rovlari Singapur IP'sidan (web AQSh mintaqasida — Binance «restricted location», kod 0).
    Imzo va kalit web servisda; relay faqat imzolangan so'rovni uzatadi — faqat /binancepay/openapi/ yo'llari."""
    if not _auth(request):
        raise web.HTTPForbidden()
    import aiohttp
    try:
        d = await request.json()
        path, body = str(d.get("path") or ""), str(d.get("body") or "")
        hdr = {k: str(v) for k, v in (d.get("h") or {}).items() if k == "Content-Type" or k.startswith("BinancePay-")}
    except Exception:
        raise web.HTTPBadRequest()
    if not path.startswith("/binancepay/openapi/") or ".." in path:
        raise web.HTTPBadRequest()
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as s:
            async with s.post("https://bpay.binanceapi.com" + path, data=body.encode(), headers=hdr) as r:
                return web.json_response({"status": r.status, "text": (await r.text())[:200000]})
    except Exception as e:
        return web.json_response({"status": 0, "text": "", "err": type(e).__name__})


async def _start_check(app):
    import asyncio
    app["chk"] = asyncio.create_task(_selfcheck(app))


def build() -> web.Application:
    app = web.Application(client_max_size=64 * 1024)
    app.on_startup.append(_start_check)
    # 668c: RELAY_ROLE=bg — faqat fon ochiq ma'lumot so'rovlari uchun ikkinchi relay (alohida Static IP): order flow
    # yig'uvchilari (Binance WS + top juftliklar) bu yerda ishga tushmaydi — asosiy relay bilan takroriy yuk bo'lmasin
    if os.getenv("RELAY_ROLE") != "bg":
        app.on_startup.append(_of_start)
    app.add_routes([web.post("/verify", verify), web.post("/snapshot", snapshot), web.post("/ustate", ustate),
                    web.post("/history", history),
                    web.post("/trades", trades),
                    web.post("/trade", trade),
                    web.post("/mkt", mkt),
                    web.post("/bpay", bpay_fwd),
                    web.get("/healthz", health), web.get("/stats", stats)])
    return app


def _hosts() -> list[str]:
    """IPv4 (Railway sog'lik tekshiruvi, yangi ichki tarmoq) + IPv6 (eski ichki tarmoq).
    `asyncio` "::" ni IPV6_V6ONLY bilan ochadi — shu sabab ikkalasi alohida.
    IPv6 yo'q muhitda (lokal sinov) — faqat "0.0.0.0"."""
    import socket
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as t:
            t.bind(("::", 0))
        return ["0.0.0.0", "::"]
    except OSError:
        return ["0.0.0.0"]


if __name__ == "__main__":
    web.run_app(build(), host=_hosts(), port=int(os.getenv("PORT", "8080")))
