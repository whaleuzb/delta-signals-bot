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


asyncio.run(stream_test())
asyncio.run(tickers_test())
asyncio.run(notify_test())
print("backend:", "OK" if not FAIL else f"XATO {len(FAIL)}")
sys.exit(1 if FAIL else 0)
