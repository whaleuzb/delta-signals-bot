"""640: Binance user data stream (638) va bildirishnomalar (637/638) — soxta Binance (REST + WebSocket) bilan."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from aiohttp import web
import cex, notify, webapp

FAIL = []


def check(name, cond):
    print(("  ok   " if cond else "  XATO ") + name)
    if not cond:
        FAIL.append(name)


POS = {"amt": "5683"}
CALLS, WSS = [], []


async def lk(r): CALLS.append("lk"); return web.json_response({"listenKey": "abc"})
async def pr(r):
    CALLS.append("pos")
    return web.json_response([{"symbol": "CCUSDT", "positionAmt": POS["amt"], "entryPrice": "0.07182", "markPrice": "0.07",
                               "unRealizedProfit": "-5", "leverage": "20", "liquidationPrice": "0.06", "positionSide": "BOTH"}])
async def oo(r): CALLS.append("oo"); return web.json_response([])
async def ao(r): return web.json_response([])
async def pi(r): return web.json_response([{"symbol": "CCUSDT", "markPrice": "0.0700"}])
async def ws(r):
    w = web.WebSocketResponse(); await w.prepare(r); WSS.append(w)
    async for _ in w:
        pass
    return w


async def stream_test():
    app = web.Application()
    app.add_routes([web.post('/fapi/v1/listenKey', lk), web.put('/fapi/v1/listenKey', lk),
                    web.get('/fapi/v2/positionRisk', pr), web.get('/fapi/v1/openOrders', oo),
                    web.get('/fapi/v1/openAlgoOrders', ao), web.get('/fapi/v1/premiumIndex', pi), web.get('/ws/{k}', ws)])
    rn = web.AppRunner(app); await rn.setup(); await web.TCPSite(rn, '127.0.0.1', 18777).start()
    cex.FAPI = "http://127.0.0.1:18777"; cex.BN_WS = "ws://127.0.0.1:18777/ws/"
    import httpx; cex._http = httpx.AsyncClient(trust_env=False)
    k = {"key": "K", "secret": "S"}
    cex._US_MIN = 2.0                 # eski tez rejim (pastda 672 alohida tekshiriladi)
    s1 = await cex.bn_ustate(k)
    check("oqim: birinchi so'rovda holat tayyor", s1["ok"] and s1["pos"] and s1["pos"][0]["qty"] == 5683)
    check("oqim: PnL joriy mark narxidan qayta hisoblanadi", abs(s1["pos"][0]["upnl"] - (0.07 - 0.07182) * 5683) < 1e-6)
    n = len(CALLS)
    await cex.bn_ustate(k); await cex.trade("binance", k, "fut_open", {})
    check("oqim: keyingi so'rovlar Binance REST'siz", len(CALLS) == n)
    POS["amt"] = "0"
    await WSS[0].send_str(json.dumps({"e": "ACCOUNT_UPDATE"}))
    await asyncio.sleep(3.5)
    check("oqim: hodisa kelganda holat yangilanadi", (await cex.bn_ustate(k))["pos"] == [])
    # 672: faol savdo — hodisalar ketma-ket kelsa, qayta o'qishlar orasida ≥ _US_MIN s (Binance IP limiti -1003)
    cex._US_MIN = 6.0
    n0 = CALLS.count("oo")
    for _ in range(4):
        await WSS[0].send_str(json.dumps({"e": "ORDER_TRADE_UPDATE"}))
        await asyncio.sleep(1.5)
    await asyncio.sleep(3)
    nsync = CALLS.count("oo") - n0
    check(f"oqim: ketma-ket hodisalarda qayta o'qish siyrak ({nsync} marta / 9 s, ≤2)", 1 <= nsync <= 2)
    cex._US_MIN = 2.0
    await WSS[0].close(); await asyncio.sleep(0.5)
    check("oqim: uzilganda ok=False (soxta «yopildi» yo'q)", not (await cex.bn_ustate(k))["ok"])
    await asyncio.sleep(3)
    check("oqim: qayta ulanadi", (await cex.bn_ustate(k))["ok"])
    for st in cex._US.values():
        st.task.cancel()
    await rn.cleanup()


async def notify_test():
    SEQ, EM = [], []
    P = [{"sym": "CCUSDT", "side": "long", "qty": 5683, "entry": 0.07182, "mark": 0.07, "upnl": -10, "lev": 20, "ps": "BOTH"}]

    async def cx(op, ex, k, extra=None):
        if op == "ustate":
            return SEQ.pop(0)
        if op == "snapshot":
            return SEQ.pop(0)
        return []
    webapp._cx_call = cx
    webapp._cex_keys = lambda r: {"key": "k", "secret": "s"}

    async def emit(uid, evs, src, path): EM.append([e[0] for e in evs])
    notify._emit = emit
    row = {"user_id": 1, "exchange": "binance"}
    for us in [{"ok": True, "pos": P, "ord": []}, {"ok": True, "pos": P, "ord": []}, {"ok": False},
               {"ok": True, "pos": P, "ord": []}, {"ok": True, "pos": [], "ord": []}]:
        SEQ.append(us); await notify._cex_tick(row)
    check("bildirishnoma: uzilishda xabar yo'q, haqiqiy yopilishda «closed»", EM == [[], [], ["closed"]])
    EM.clear(); notify.STATE.clear()
    row = {"user_id": 2, "exchange": "bybit"}
    for sn in [{"pos": [dict(P[0])]}, {"pos": [], "pos_err": 1}, {"pos": [dict(P[0])]}]:
        SEQ.append(sn); await notify._cex_tick(row)
    check("bildirishnoma: pos_err (IP limiti) — soxta «yopildi/ochildi» yo'q", all(not e for e in EM))


async def notify2_test():
    """658: spot so'rovlari kamaygan, spot xatosida fyuchers orderlari saqlanadi, oqim uzoq ishlamasa REST yo'li."""
    import time as _t
    EM, CALLS = [], []
    P = [{"sym": "CCUSDT", "side": "long", "qty": 5683, "entry": 0.07182, "mark": 0.075, "upnl": 18, "lev": 20, "ps": "BOTH"}]
    TP = {"sym": "CCUSDT", "id": "77", "side": "sell", "type": "take_profit_market", "price": 0, "qty": 5683, "trigger": 0.08}
    ST = {"us": [], "spot_fail": False}

    async def cx(op, ex, k, extra=None):
        CALLS.append((op, (extra or {}).get("op") or (extra or {}).get("spot")))
        if op == "ustate":
            return ST["us"].pop(0)
        if op == "trade" and (extra or {}).get("op") == "spot_open":
            if ST["spot_fail"]:
                raise RuntimeError("spot")
            return []
        if op == "snapshot":
            return {"pos": P}
        return []
    webapp._cx_call = cx
    webapp._cex_keys = lambda r: {"key": "k", "secret": "s"}

    async def emit(uid, evs, src, path): EM.append([(e[0], e[1].get("why")) for e in evs])
    notify._emit = emit
    notify.STATE.clear(); notify.SPOT_AT.clear(); notify.US_BAD.clear()
    row = {"user_id": 9, "exchange": "binance"}
    ST["us"] = [{"ok": True, "pos": P, "ord": [TP], "assets": []}]
    await notify._cex_tick(row)                                   # 1: spot o'qiladi (birinchi marta)
    n_sp1 = sum(1 for c in CALLS if c == ("trade", "spot_open"))
    ST["us"] = [{"ok": True, "pos": P, "ord": [TP]}]
    await notify._cex_tick(row)                                   # 2: 10 daqiqa o'tmagan, spot order yo'q — spot so'ralmaydi
    n_sp2 = sum(1 for c in CALLS if c == ("trade", "spot_open"))
    check("bildirishnoma: spot so'rovi har tickda emas (10 daqiqada / spot order bo'lsa)", n_sp1 == 1 and n_sp2 == 1)
    notify.SPOT_AT.clear(); ST["spot_fail"] = True
    ST["us"] = [{"ok": True, "pos": [], "ord": []}]
    await notify._cex_tick(row)                                   # 3: TP ishladi, spot o'qishda xato
    check("bildirishnoma: spot xatosida ham TP sababi aniqlanadi (fyuchers orderlari saqlanadi)", EM[-1] == [("closed", "tp")])
    notify.STATE.clear(); row2 = {"user_id": 10, "exchange": "binance"}; CALLS.clear()
    notify.US_BAD[(10, "binance")] = _t.monotonic() - 700
    ST["us"] = [{"ok": False}]
    await notify._cex_tick(row2)
    check("bildirishnoma: oqim 10+ daqiqa ishlamasa REST yo'li (snapshot)", ("snapshot", None) in CALLS)


async def logo_test():
    """659: aksiya logotipi — vaqtinchalik xato keshlanmaydi, «yo'q» bazaga yozilmaydi, topilgani yoziladi."""
    from aiohttp import web as _w
    import db
    W = []

    class Rq:
        def __init__(self, s): self.match_info = {"s": s}

    async def gs(k): return None
    async def ss(k, v): W.append(k)
    o = (db.get_setting, db.set_setting, webapp._simg_fetch)
    db.get_setting, db.set_setting = gs, ss
    webapp._SIMG.clear(); webapp._SIMG_NEW.clear()
    try:
        async def tmp(sym): raise webapp._SimgTemp("timeout")
        webapp._simg_fetch = tmp
        try:
            await webapp.stock_logo(Rq("AAPL")); st = 200
        except _w.HTTPNotFound:
            st = 404
        check("logo: vaqtinchalik xato — 404, keshlanmaydi", st == 404 and "AAPL" not in webapp._SIMG and not W)
        async def none(sym): return None
        webapp._simg_fetch = none
        try:
            await webapp.stock_logo(Rq("ZZZZ1"))
        except _w.HTTPNotFound:
            pass
        check("logo: topilmagani bazaga yozilmaydi", not W and webapp._SIMG.get("ZZZZ1") is False)
        import base64
        async def ok(sym): return ("image/png", base64.b64encode(b"x" * 400).decode())
        webapp._simg_fetch = ok
        r = await webapp.stock_logo(Rq("AAPL"))
        check("logo: topilgani bazaga yoziladi", r.status == 200 and W == ["simg:AAPL"])
    finally:
        db.get_setting, db.set_setting, webapp._simg_fetch = o


async def tickers_test():
    """656: «SPX@ix» — indeks narxi (MEXC'dagi SPX6900 tangasi emas)."""
    import exchange, idx, xex
    body = {"syms": ["SPX"], "keys": ["SPX@ix", "SPX"]}

    async def xt(ex, mk): return {}

    async def fbody(_r): return body, 1
    async def tmap(): return {"SPX": [1.05, 3.0]}
    async def ilast(code): return (6012.5, 0.4) if code == "SPX" else None
    o = (webapp._body, exchange.ticker_map, idx.last, xex.tickers)
    webapp._body, exchange.ticker_map, idx.last, xex.tickers = fbody, tmap, ilast, xt
    try:
        r = await webapp.api_tickers(None)
        d = json.loads(r.text)
    finally:
        webapp._body, exchange.ticker_map, idx.last, xex.tickers = o
    check("watchlist: SPX@ix — indeks narxi (MEXC nomdosh tanga emas)", d["k"].get("SPX@ix", [None])[0] == 6012.5)


async def monitor_test():
    """660: ADMIN_IDS bo'sh — monitoring tsikli ishlamaydi; yuborilmagan hisobot cheksiz o'smaydi."""
    import config, monitor
    o = getattr(config, "ADMIN_IDS", None)
    config.ADMIN_IDS = []
    n0 = len(webapp._CEX_BG)
    try:
        await monitor.loop()
        new = [t for t in list(webapp._CEX_BG)][n0:] or list(webapp._CEX_BG)
        await asyncio.sleep(0.05)
        check("monitor: admin yo'q — tsikl darhol tugaydi", all(t.done() for t in new))
    finally:
        config.ADMIN_IDS = o
    acc = {f"k{i}": i for i in range(500)}
    c = monitor.cap(acc)
    check("monitor: yig'ilgan xatolar 200 tadan oshmaydi, eng ko'plari qoladi", len(c) == 200 and "k499" in c and "k0" not in c)
    # 725: davriy hisobot yo'q — ogohlantirishlar sanalmaydi, haqiqiy nosozlik darhol, takrori soatiga bir marta
    import logging, sys, httpx
    h = monitor.Counter()

    def rec(name, lvl, msg, exc=None):
        ei = None
        if exc:
            try:
                raise exc
            except Exception:
                ei = sys.exc_info()
        h.emit(logging.LogRecord(name, lvl, "", 0, msg, None, ei))
    W, I, E_ = logging.WARNING, logging.INFO, logging.ERROR
    rec("cexrelay", I, "mkt xato: BnBusy fut (oi)"); rec("cexrelay", W, "Binance fut 429 — 17 s so'rov to'xtatildi")
    rec("cex", I, 'Binance oqimi xato: api: {"code": -1003, "msg": "Too many requests"}'); rec("futures", W, "MEXC narxi olinmadi")
    rec("aiohttp.server", E_, "Error handling request", ConnectionResetError("x"))
    quiet = h.take()
    rec("cexrelay", W, "Binance fut 418 — 957 s so'rov to'xtatildi"); rec("cex", I, "IP(1.2.3.4) banned until 1798386479182.")
    rec("aiohttp.server", E_, "Error handling request", KeyError("a")); rec("webapp", W, "SELFCHECK YAKUN: xato 2")
    loud = h.take()
    check("725: monitoring — ogohlantirishlar jim, haqiqiy nosozliklar sanaladi", quiet == {} and loud.get(monitor.BAN) == 2
          and loud.get("aiohttp.server: Error handling request [KeyError]") == 1 and len(loud) == 3)
    posts, st, real = [], {"n": 0, "c": {}, "down": False}, asyncio.sleep

    class C:
        def __init__(self, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def get(self, u, **k):
            if st["down"]: raise httpx.ConnectError("x")
            c, st["c"] = st["c"], {}
            return httpx.Response(200, json={"c": c}, request=httpx.Request("GET", u))
        async def post(self, u, json=None, **k):
            posts.append(json); return httpx.Response(200 if len(posts) > 1 else 500, request=httpx.Request("POST", u))
    plan = {1: lambda: None, 2: lambda: st.update(c={monitor.BAN: 5}), 4: lambda: st.update(c={monitor.BAN: 9}), 5: lambda: st.update(down=True)}

    async def slp(s):                                              # har aylanish — bir «daqiqa»
        if s < 60: return await real(s)
        st["n"] += 1
        if st["n"] > 12: raise asyncio.CancelledError
        plan.get(st["n"], lambda: None)()
    o2, os.environ["CEX_RELAY_URL"] = os.environ.get("CEX_RELAY_URL"), "http://r"
    oc, httpx.AsyncClient, config.ADMIN_IDS, asyncio.sleep = httpx.AsyncClient, C, [1], slp
    monitor.H.take(); lvl = logging.getLogger("httpx").level
    try:
        b4 = set(webapp._CEX_BG)
        await monitor.loop()
        t = (set(webapp._CEX_BG) - b4).pop()
        await asyncio.wait({t}, timeout=5)
    finally:
        httpx.AsyncClient, config.ADMIN_IDS, asyncio.sleep = oc, o, real
        os.environ.pop("CEX_RELAY_URL") if o2 is None else os.environ.update(CEX_RELAY_URL=o2)
    tx = [p["text"] for p in posts]
    check(f"725: xato yo'q — xabar yo'q; yuborilmasa qayta, takror jim, relay o'chsa bitta xabar ({len(tx)})",
          len(tx) == 3 and "5 marta" in tx[0] and tx[0] == tx[1] and "javob bermayapti" in tx[2] and "blok" not in tx[2])


asyncio.run(stream_test())
asyncio.run(tickers_test())
asyncio.run(notify2_test())
asyncio.run(logo_test())
asyncio.run(monitor_test())
asyncio.run(notify_test())
print("backend:", "OK" if not FAIL else f"XATO {len(FAIL)}")
sys.exit(1 if FAIL else 0)
