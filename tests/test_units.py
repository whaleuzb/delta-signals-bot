"""660: avvalgi tuzatishlar uchun yetishmagan testlar (641, 649, 650, 653) — tarmoqsiz, soxta manbalar bilan."""
import asyncio, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cex, db, exchange, idx, tracker, webapp

FAIL = []


def check(name, cond):
    print(("  ok   " if cond else "  XATO ") + name)
    if not cond:
        FAIL.append(name)


async def candles_live_src():
    """641: jonli yangilanish (live=1) ham grafik ochilgan manbadan olinadi — zanjir boshqa birjaga aylanmaydi."""
    got = []

    async def body(_r): return {"sig": 1, "tf": "1h", "live": 1, "src": "futures"}, 7
    async def sig(_i): return {"id": 1, "workspace_id": 1, "market": "BTC", "symbol": "BTCUSDT", "chart_tf": "1h"}
    async def wsp(_i): return {"id": 1}
    async def kl(*a, only=None, info=None, **k): got.append(only); return []
    async def adds(*a): return []
    o = (webapp._body, db.get_signal, db.get_workspace, webapp._can, tracker.klines_any, db.signal_adds)
    webapp._body, db.get_signal, db.get_workspace, webapp._can, tracker.klines_any, db.signal_adds = \
        body, sig, wsp, (lambda w, u: True), kl, adds
    webapp._CANDLES.clear()
    try:
        await webapp.api_candles(None)
    finally:
        webapp._body, db.get_signal, db.get_workspace, webapp._can, tracker.klines_any, db.signal_adds = o
    check("641: jonli shamlar grafik manbasidan (only=futures)", got == ["futures"])


async def stocks():
    """649: savdo tarixi so'rovida startTime/endTime bor; 650: BUY_SELL/TRADABLE savdoda, to'xtatilganlar yo'q,
    holat nomlari notanish bo'lsa ro'yxat bo'sh qolmaydi."""
    sent = []

    async def send(k, base, path, method, params):
        sent.append((path, dict(params)))
        return {"rows": [], "total": 0}
    async def bal(k): return {}
    o = (cex._bn_send, cex._stk_quote_bal)
    cex._bn_send, cex._stk_quote_bal = send, bal
    try:
        try:
            await cex.stk_hold({})
        except Exception:
            pass
    finally:
        cex._bn_send, cex._stk_quote_bal = o
    p = next((p for path, p in sent if path.endswith("/equity/trade/history")), {})
    check("649: portfel tarixi startTime va endTime bilan so'raladi", "startTime" in p and "endTime" in p)
    check("650: BUY_SELL, TRADING, TRADABLE_24H — savdoda", all(cex._stk_ok(x) for x in ("BUY_SELL", "TRADING", "TRADABLE_24H")))
    check("650: NONE, HALT, DELISTED, NOT_TRADABLE — chiqarilmaydi",
          not any(cex._stk_ok(x) for x in ("NONE", "HALT", "DELISTED", "NOT_TRADABLE")))

    async def rules(k): return {"AAPL": {"tr": "NONE", "fr": True}, "TSLA": {"tr": "HALT", "fr": False}}
    async def toks(k): return {}
    o = (cex._stk_rules, cex._stk_tokens)
    cex._stk_rules, cex._stk_tokens = rules, toks
    try:
        r = await cex.stk_list({})
    finally:
        cex._stk_rules, cex._stk_tokens = o
    check("650: hamma holat «to'xtatilgan» ko'rinsa ham ro'yxat bo'sh emas", r["n"] == 2)


async def cmc_wicks():
    """653: USDT.D 1h shamlari mayda (5m) nuqtalardan — yuqori/past soyalar bor, «zinapoya» emas."""
    H = 3_600_000
    end = (int(time.time() * 1000) // H) * H
    start = end - 10 * H
    calls = []

    async def pts(code, s, e, tf_ms, iv):
        calls.append(iv)
        step = idx._IV_MS[iv]
        t0 = (s // step) * step
        return [(t, 5.0 + (0.05 if (t // step) % 2 else -0.05)) for t in range(t0, e, step)]
    o = idx._cmc_pts
    idx._cmc_pts = pts
    try:
        cs = await idx.klines("USDTD", "1h", H, start, end, limit=10)
    finally:
        idx._cmc_pts = o
    check("653: 1h uchun mayda oraliq ham so'raladi", "5m" in calls)
    check("653: shamlarda soya bor (high > low)", bool(cs) and all(c.high > c.low for c in cs[:-1]))


async def sub_klines_cache():
    """661: footprint/bubbles/delta shamlari — yopilganlari keshda, keyingi so'rovda faqat oxirgi qism; sahifalar parallel."""
    calls = []
    M = 60_000

    async def fake(sym, t, limit=1000, tf="1m", end_ms=None):
        calls.append((t, end_ms))
        await asyncio.sleep(0.3)               # Binance javobi ~0.3 s
        end_ms = end_ms or t + limit * M
        out = []
        for o in range(t - t % M if t % M == 0 else t - t % M + M, min(end_ms, t + limit * M - 1) + 1, M):
            c = exchange.Candle(o, 1.0, 1.0, 1.0, 1.0, o + M - 1, 1.0)
            c.tb = 0.5
            out.append(c)
        return out
    o = exchange.bn_klines
    exchange.bn_klines = fake
    webapp._SK.clear()
    try:
        now = int(time.time() * 1000)
        start = now - now % 3_600_000 - 65 * 3_600_000
        t0 = time.monotonic()
        a = await webapp._sub_klines("BTCUSDT", "1m", start, now)
        d1 = time.monotonic() - t0
        n1 = len(calls)
        t0 = time.monotonic()
        b = await webapp._sub_klines("BTCUSDT", "1m", start + 3_600_000, now + 1000)
        d2 = time.monotonic() - t0
        n2 = len(calls) - n1
        # bir vaqtda 3 ta so'rov (footprint + bubbles + delta) — bitta kesh
        calls.clear()
        await asyncio.gather(*(webapp._sub_klines("ETHUSDT", "1m", start, now) for _ in range(3)))
        n3 = len(calls)
    finally:
        exchange.bn_klines = o
        webapp._SK.clear()
    check(f"661: birinchi yuklash sahifalari parallel ({d1:.1f} s, {n1} sahifa)", d1 < 0.8 and n1 >= 4 and len(a) > 3900)
    check(f"661: keyingi so'rov faqat oxirgi qismni oladi ({n2} sahifa, {d2:.1f} s)", n2 == 1 and len(b) > 3800
          and b[0].open_ms >= start + 3_600_000)
    check(f"661: bir vaqtdagi 3 so'rov bir marta yuklanadi ({n3} sahifa)", n3 <= 6)
    check("661: shamlar tartibli va takrorsiz", [x.open_ms for x in a] == sorted({x.open_ms for x in a}))


async def main():
    await candles_live_src()
    await stocks()
    await cmc_wicks()
    await sub_klines_cache()


asyncio.run(main())
print("units:", "OK" if not FAIL else f"XATO {len(FAIL)}")
sys.exit(1 if FAIL else 0)
