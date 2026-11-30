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

from aiohttp import web

# `config` DATABASE_URL'ni talab qiladi — bu servis bazaga ULANMAYDI (ataylab
# berilmaydi), shuning uchun bo'sh qiymat.
os.environ.setdefault("DATABASE_URL", "")
import cex  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("cexrelay")
# httpx har so'rov URL'ini INFO'da yozadi — imzolangan so'rovlar logga tushmasin.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


def _auth(request) -> bool:
    tok = os.getenv("RELAY_TOKEN", "")
    return not tok or hmac.compare_digest(request.headers.get("X-Relay-Token", ""), tok)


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


async def depth_wide(sym: str, step: float, lite: bool = False) -> list:
    """512: keng order book — Binance spot (5000) + Binance USDⓈ-M futures (1000) + OKX spot (books-full 5000) +
    Coinbase (level2, to'liq; BASE-USD). `step` narx qadamiga yig'iladi, joriy narxdan ±15%: [[bin o'rtasi, base hajm, 1/-1], ...]."""
    import asyncio
    import math
    import httpx
    base = sym[:-4]
    # 523: lite — fonda 100 ta coin yozish uchun yengil (Binance og'irligi 250 → 50; OKX 400 qator)
    srcs = [("https://api.binance.com/api/v3/depth", {"symbol": sym, "limit": 1000 if lite else 5000}, "bn"),
            ("https://fapi.binance.com/fapi/v1/depth", {"symbol": sym, "limit": 1000}, "bn"),
            ("https://www.okx.com/api/v5/market/books" if lite else "https://www.okx.com/api/v5/market/books-full",
             {"instId": f"{base}-USDT", "sz": 400 if lite else 5000}, "okx"),
            (f"https://api.exchange.coinbase.com/products/{base}-USD/book", {"level": 2}, "cb")]
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "tc-relay"}) as c:
        async def one(u, q, kind):
            try:
                r = await c.get(u, params=q)
                if r.status_code != 200:
                    return None
                j = r.json() or {}
                if kind == "okx":
                    d = (j.get("data") or [{}])[0]
                    return {"bids": [x[:2] for x in d.get("bids") or []], "asks": [x[:2] for x in d.get("asks") or []]}
                return {"bids": [x[:2] for x in j.get("bids") or []], "asks": [x[:2] for x in j.get("asks") or []]}
            except Exception:
                return None
        books = [b for b in await asyncio.gather(*[one(*x) for x in srcs]) if b]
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


async def mkt_fetch(kind: str, sym: str, period: str) -> list:
    import re
    import httpx
    if kind == "depthw":
        if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
            raise ValueError("bad")
        ps = str(period or "").split("|")
        try:
            st = float(ps[0] or 0)
        except ValueError:
            st = 0.0
        return await depth_wide(sym, st, lite=len(ps) > 1 and ps[1] == "lite")
    if kind == "depth":
        # 434: order book (spot, 1000 daraja) — grafikdagi «devorlar» uchun
        if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
            raise ValueError("bad")
        # 510: period="big" — heatmap uchun chuqurroq: spot 5000 daraja + USDⓈ-M futures 1000 daraja (bir narxda qo'shiladi)
        big = period == "big"
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get("https://api.binance.com/api/v3/depth", params={"symbol": sym, "limit": 5000 if big else 1000})
            rf = None
            if big:
                try:
                    rf = await c.get("https://fapi.binance.com/fapi/v1/depth", params={"symbol": sym, "limit": 1000})
                except httpx.HTTPError:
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
    if kind not in _MKT or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym) or (kind != "fund" and period not in _MKT_P):
        raise ValueError("bad")
    q = {"symbol": sym, "limit": 1000} if kind == "fund" else {"symbol": sym, "period": period, "limit": 500}
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get("https://fapi.binance.com" + _MKT[kind], params=q)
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


async def mkt(request):
    if not _auth(request):
        raise web.HTTPForbidden()
    try:
        b = await request.json()
        return web.json_response({"d": await mkt_fetch(str(b.get("kind")), str(b.get("sym")), str(b.get("period")))})
    except ValueError:
        raise web.HTTPBadRequest()
    except Exception as e:
        log.info("mkt xato: %s", type(e).__name__)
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
    log.info("Birjalarga ulanish tekshiruvi: %s", " ".join(out))


async def _start_check(app):
    import asyncio
    app["chk"] = asyncio.create_task(_selfcheck(app))


def build() -> web.Application:
    app = web.Application(client_max_size=64 * 1024)
    app.on_startup.append(_start_check)
    app.add_routes([web.post("/verify", verify), web.post("/snapshot", snapshot),
                    web.post("/history", history),
                    web.post("/trades", trades),
                    web.post("/trade", trade),
                    web.post("/mkt", mkt),
                    web.get("/healthz", health)])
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
