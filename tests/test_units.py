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


async def exact_people():
    """722: «Odamchalar» — har bir bitimdan aniq sonlar; birja shamiga mos kelmasa javob yo'q; keyingi so'rov keshdan."""
    import random
    import trprof
    rnd = random.Random(7)
    M = 60_000
    t0 = (int(time.time() * 1000) // 3_600_000 - 5) * 3_600_000
    tr, f = [], 50
    for i in range(7300):                              # id 700 dan; 2 soatga yoyilgan
        k = rnd.choice((1, 1, 1, 3))
        tr.append({"a": 700 + i, "p": str(round(100 + rnd.random() * 10, 2)), "q": str(round(rnd.random() * 5, 3)), "f": f, "l": f + k - 1,
                   "T": t0 + i * 1000 - 50_000, "m": rnd.random() < .4})
        f += k
    calls, brk = [], [0]

    class R:
        status_code = 200
        headers = {}

        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    async def get(path, params):
        calls.append(path)
        n = params["limit"]
        if path.endswith("aggTrades"):
            if "fromId" in params:
                x = [z for z in tr if z["a"] >= params["fromId"]]
                if params["fromId"] < 700:             # haqiqiy birjada id 0 dan uzluksiz
                    x = [dict(tr[0], a=i, T=0) for i in range(params["fromId"], 700)] + x
                return R(x[:n])
            if "startTime" in params:
                return R([z for z in tr if z["T"] >= params["startTime"]][:n])
            return R(tr[-n:])
        out = []
        for o in range(params["startTime"], params["endTime"] + 1, M):
            z = [q for q in tr if o <= q["T"] < o + M]
            out.append([o, "0", "0", "0", "0", str(sum(float(q["q"]) for q in z)), 0, "0",
                        sum(q["l"] - q["f"] + 1 for q in z) + brk[0], str(sum(float(q["q"]) for q in z if not q["m"])), "0", "0"])
        return R(out[:n])

    class C:
        pass
    old, exchange._bn_data = exchange._bn_data, C()
    exchange._bn_data.get = get
    try:
        t2 = t0 + 90 * M - 1
        d = await trprof.profile("AAAUSDT", t0, t2, 24)
        W = [z for z in tr if t0 <= z["T"] <= t2]
        c = lambda m, lo, hi: sum(z["l"] - z["f"] + 1 for z in W if z["m"] == m and lo <= float(z["p"]) < hi)
        rows = [(c(False, d["lo"] + d["st"] * i, d["lo"] + d["st"] * (i + 1) + (i == 23)),
                 c(True, d["lo"] + d["st"] * i, d["lo"] + d["st"] * (i + 1) + (i == 23))) for i in range(24)]
        check(f"722: har qatorda xarid/sotuv bitimlari soni aniq ({d['n']} bitim)", rows == [(b[0], b[1]) for b in d["B"]]
              and abs(sum(b[2] for b in d["B"]) - sum(float(z["q"]) for z in W if not z["m"])) < 1e-3)
        n1 = len(calls)
        await trprof.profile("AAAUSDT", t0, t2, 40)
        check(f"722: qayta so'rov sahifalarni keshdan oladi ({n1} → {len(calls) - n1})", n1 >= 8 and len(calls) - n1 <= 1)
        brk[0] = 1
        e = ""
        try:
            await trprof.profile("BBBUSDT", t0, t2, 24)
        except trprof.Err as x:
            e = x.args[0]
        brk[0] = 0
        check("722: birja shamiga mos kelmasa ko'rsatilmaydi", e == "mis")
        o, trprof.MAX_PAGES = trprof.MAX_PAGES, 2
        try:
            await trprof.profile("CCCUSDT", t0, t2, 24)
        except trprof.Err as x:
            e = x.args
        trprof.MAX_PAGES = o
        check("722: katta oraliq — yuklanmaydi, bitim soni qaytadi", e[0] == "big" and e[1] == len(W))
        o, trprof.W_MAX = trprof.W_MAX, trprof.used() + 5
        try:
            await trprof.profile("DDDUSDT", t0, t2, 24, wait=.3)
        except trprof.Err as x:
            e = x.args
        check(f"722: Binance sarfi chegarasida so'rov kutadi, foiz qaytadi {e}", e[0] == "part" and trprof.used() <= trprof.W_MAX)
        trprof.W_MAX = o
        d = await trprof.profile("DDDUSDT", t0, t2, 24)
        check("723: ish fonda davom etib tugaydi", d["n"] == sum(b[0] + b[1] for b in d["B"]))
        # 723: kunlik arxiv (mikrosekund) + arxivda hali yo'q kun sahifalardan — ulanish joyi id bo'yicha
        import io
        import shutil
        import tempfile
        import zipfile
        D = 86_400_000
        d0 = int(time.time() * 1000) // D - 2
        tr[:] = [dict(z, T=d0 * D - 600_000 + i * 20_000) for i, z in enumerate(tr)]
        got = []

        class S:
            def __init__(self, url):
                got.append(url)
                x = [z for z in tr if d0 * D <= z["T"] < (d0 + 1) * D]
                self.status_code = 200 if time.strftime("%Y-%m-%d", time.gmtime(d0 * 86400)) in url else 404
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as zf:
                    zf.writestr("a.csv", "\n".join(f"{z['a']},{z['p']},{z['q']},{z['f']},{z['l']},{z['T']}123,{z['m']},True" for z in x))
                self.b = buf.getvalue()

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                pass

            async def aiter_bytes(self, n):
                yield self.b
        ax, dr, mn = trprof._arx, trprof._DIR, trprof.ARX_MIN
        trprof._arx, trprof._DIR, trprof.ARX_MIN = C(), tempfile.mkdtemp(), 0
        trprof._arx.stream = lambda m, url: S(url)
        try:
            t1, t2 = d0 * D + 3_600_000, (d0 + 1) * D + 7_200_000 - 1
            d = await trprof.profile("EEEUSDT", t1, t2, 24, wait=60)
            W = [z for z in tr if t1 <= z["T"] <= t2]
            sm = lambda m: sum(z["l"] - z["f"] + 1 for z in W if z["m"] == m)
            check(f"723: arxiv + sahifalar uzilishsiz ({d['days']} kun + {d['miss']} sahifa, {d['n']} bitim)", d["days"] == 1 and 0 < d["miss"] < 4
                  and (sum(b[0] for b in d["B"]), sum(b[1] for b in d["B"])) == (sm(False), sm(True)))
            g = len(got)
            await trprof.profile("EEEUSDT", t1, t2, 30, wait=60)
            check("723: arxiv kuni diskdan, qayta yuklanmaydi", len(got) == g == 2)
        finally:
            shutil.rmtree(trprof._DIR, True)
            trprof._arx, trprof._DIR, trprof.ARX_MIN = ax, dr, mn
    finally:
        exchange._bn_data = old
        trprof._USED.clear()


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


async def bn_weight():
    """662: Binance og'irligi — fon so'rovlari 40% da to'xtaydi, foydalanuvchiniki 85% gacha ishlaydi; depthw «bg» belgisi."""
    import cexrelay

    class R:
        def __init__(self, w): self.status_code, self.headers = 200, {"x-mbx-used-weight-1m": str(w)}

    class C:
        def __init__(self, w): self.w = w
        async def get(self, url, params=None): return R(self.w)
    for k in cexrelay._BN.values():
        k.update(until=0.0, bg=0.0, w=0)
    u = "https://api.binance.com/api/v3/depth"
    await cexrelay.bn_get(C(2700), u, {})            # 45%: fon to'xtaydi, foydalanuvchi ishlaydi
    try:
        await cexrelay.bn_get(C(2700), u, {}); fg = True
    except cexrelay.BnBusy:
        fg = False
    try:
        await cexrelay.bn_get(C(2700), u, {}, bg=True); bgok = True
    except cexrelay.BnBusy:
        bgok = False
    check("662: 45% og'irlikda foydalanuvchi so'rovi o'tadi", fg)
    check("662: 45% og'irlikda fon so'rovi to'xtaydi", not bgok)
    await cexrelay.bn_get(C(3700), u, {})
    try:
        await cexrelay.bn_get(C(3700), u, {}); fg2 = True
    except cexrelay.BnBusy:
        fg2 = False
    check("667: 62% da foydalanuvchi so'rovi ham kutadi — hisob so'rovlariga 40% joy (ban oldini olish)", not fg2)
    for k in cexrelay._BN.values():
        k.update(until=0.0, bg=0.0, w=0)
    seen = []
    o = cexrelay.depth_wide

    async def dw(sym, st, lite=False, mode="", bg=False): seen.append((lite, mode, bg)); return []
    cexrelay.depth_wide = dw
    try:
        for per in ("0|lite|bg", "0|mid|bg", "0||bg", "0|mid", "0"):
            await cexrelay.mkt_fetch("depthw", "BTCUSDT", per)
    finally:
        cexrelay.depth_wide = o
    check("662: depthw belgilari to'g'ri o'qiladi", seen == [(True, "", True), (False, "mid", True), (False, "", True),
                                                          (False, "mid", False), (False, "", False)])


async def miss_cache():
    """662: bo'sh qaytgan manba (ICNT: Binance va MEXC spotda yo'q) 10 daqiqa so'ralmaydi, keyingi manbadan darhol."""
    import futures
    n = {"bn": 0, "mx": 0, "fu": 0}

    async def bn(*a, **k): n["bn"] += 1; return []
    async def mx(*a, **k): n["mx"] += 1; return []
    async def fu(pair, s, limit=200, tf="1m", end_ms=None):
        n["fu"] += 1
        return [exchange.Candle(s, 1, 1, 1, 1, s + 59999, 1)]
    o = (exchange.bn_klines, exchange.klines, futures.klines)
    exchange.bn_klines, exchange.klines, futures.klines = bn, mx, fu
    tracker._MISS.clear()
    try:
        now = int(time.time() * 1000)
        inf = {}
        for _ in range(3):
            cs = await tracker.klines_any("crypto", "ICNTUSDT", now - 3_600_000, "1m", None, info=inf)
        other = await tracker.klines_any("crypto", "ICNTUSDT", now - 3_600_000, "5m", None)
    finally:
        exchange.bn_klines, exchange.klines, futures.klines = o
        tracker._MISS.clear()
    check("662: bo'sh manbalar bir marta so'raladi, keyin to'g'ridan fyuchers", n["bn"] == 2 and n["mx"] == 2 and n["fu"] == 4
          and cs and inf.get("src") == "futures")


async def mexc_perm():
    """662: MEXC «read access is required» — ruxsat yo'q (perm), «pozitsiyalar o'qilmadi» xatosi emas."""
    async def g(url, h, q): return {"success": False, "code": 10072, "message": "Trading information read access is required"}
    o = cex._get
    cex._get = g
    try:
        try:
            await cex._mx_fut({"key": "k", "secret": "s"}, "/api/v1/private/position/open_positions")
            code = None
        except cex.ApiErr as e:
            code = e.code
    finally:
        cex._get = o
    check("662: MEXC fyuchers o'qish ruxsati yo'q → perm", code == "perm")


async def oai_report_log():
    """663: Avto tahlil 30 kunlik natijalari logga yoziladi (6 soatda bir)."""
    rows = [{"sym": "BTCUSDT", "tf": "1h", "side": "long", "kinds": "wall,poc", "ctx": "oi_flush", "st": "tp", "r": 1.5, "score": 5},
            {"sym": "ETHUSDT", "tf": "15m", "side": "short", "kinds": "wall", "ctx": "", "st": "sl", "r": -1.0, "score": 3}]
    async def closed(_s): return rows
    o = db.oai_track_closed
    db.oai_track_closed = closed
    got = []
    oi = webapp.log.info
    webapp.log.info = lambda *a, **k: got.append(a[0] % a[1:] if len(a) > 1 else a[0])
    webapp._OAI_LOG["at"] = 0.0
    try:
        await webapp.oai_stats(fresh=True)
        await webapp.oai_stats(fresh=True)
    finally:
        db.oai_track_closed = o
        webapp.log.info = oi
    txt = [x for x in got if "AVTO TAHLIL" in x]
    check("663: avto tahlil hisobot logda (bir marta, wr va R bilan)", len(txt) == 1 and "n=2 wr=50%" in txt[0]
          and "wall: n=2" in txt[0] and "1h: n=1 wr=100%" in txt[0])


async def aistop():
    """664: /aistop — barcha avto tahlil obunalari o'chiriladi (bot.py og'ir bog'liqliklar sababli AST bilan tekshiriladi)."""
    import ast, i18n
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    fn = next((n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "cmd_aistop"), None)
    body = ast.unparse(fn) if fn else ""
    reg = "CommandHandler(['aistop', 'aioff'], cmd_aistop)" in ast.unparse(tree)
    check("664: /aistop ro'yxatda va barcha obunalarni o'chiradi", bool(fn) and reg and "db.oai_sub_del_all(uid)" in body
          and "private" in body)
    check("664: javob matni (uz/ru/en) coin sonini ko'rsatadi",
          all("3" in i18n.t("oai.stopped", l, n=3) for l in ("uz", "ru", "en")) and "3 ta coin" in i18n.t("oai.stopped", "uz", n=3))
    check("664: signal matnida o'chirish yo'li", all("/aistop" in webapp._OAIT[l]["off"] for l in ("uz", "ru", "en")))

async def bg_and_allmiss():
    """665: avto tahlil fon tsikli OI/LS/funding so'rovlari «bg» (limitning 40% i); hech bir manbada yo'q juftlik 2 daqiqa so'ralmaydi."""
    import cexrelay, futures
    seen = []

    async def bng(c, url, params=None, bg=False):
        seen.append((params.get("period"), bg))
        class R:
            status_code = 400
        return R()
    o = cexrelay.bn_get
    cexrelay.bn_get = bng
    try:
        await cexrelay.mkt_fetch("oi", "BTCUSDT", "1h|bg")
        await cexrelay.mkt_fetch("oi", "BTCUSDT", "1h")
    finally:
        cexrelay.bn_get = o
    check("665: relay oi «1h|bg» — fon so'rovi, davr 1h", seen == [("1h", True), ("1h", False)])
    # fon so'rovi limit oynasida — kutib qayta uriniladi (rad etilmaydi)
    calls = []

    async def busy_once(c, url, params=None, bg=False):
        calls.append(bg)
        if len(calls) == 1:
            raise cexrelay.BnBusy("fut")
        class R:
            status_code = 400
        return R()
    cexrelay.bn_get = busy_once
    cexrelay._BN["fut"].update(bg=time.time() + 0.3)
    try:
        r = await cexrelay.mkt_fetch("ls", "BTCUSDT", "1h|bg")
    finally:
        cexrelay.bn_get = o
        cexrelay._BN["fut"].update(bg=0.0, until=0.0)
    check("665: fon so'rovi limit oynasi tugashini kutib qayta uriniladi", calls == [True, True] and r == [])
    got = []

    async def mf(kind, sym, period): got.append(period); return [[1, 2.0]]
    o2 = (cexrelay.mkt_fetch, os.environ.get("CEX_RELAY_URL"))
    cexrelay.mkt_fetch = mf
    os.environ["CEX_RELAY_URL"] = ""
    webapp._OF_C.clear()
    try:
        await webapp._of_get("oi", "ETHUSDT", "1h", bg=True)
        webapp._OF_C.clear()
        await webapp._of_get("oi", "ETHUSDT", "1h")
    finally:
        cexrelay.mkt_fetch = o2[0]
        webapp._OF_C.clear()
    check("665: web _of_get(bg=True) relay'ga «|bg» yuboradi", len(got) == 2 and got[0].endswith("|bg") and not got[1].endswith("|bg"))
    n = {"c": 0}

    async def none(*a, **k): n["c"] += 1; return []
    o3 = (exchange.bn_klines, exchange.klines, futures.klines)
    exchange.bn_klines, exchange.klines, futures.klines = none, none, none
    tracker._MISS.clear()
    try:
        now = int(time.time() * 1000)
        for _ in range(4):
            await tracker.klines_any("futures", "GOLDUSDT", now - 3_600_000, "1m", None)
    finally:
        exchange.bn_klines, exchange.klines, futures.klines = o3
        tracker._MISS.clear()
    check(f"665: hech bir manbada yo'q juftlik — bir marta so'raladi ({n['c']} so'rov)", n["c"] == 3)


async def startup_spread():
    """668: og'ir fon ishlari ishga tushishda kechiktiriladi (birdan emas)."""
    import ast
    t0, ran = time.monotonic(), []

    async def job(app): ran.append(time.monotonic() - t0)
    await webapp.later(job, 0.2, 0.3)(None)
    early = list(ran)
    await asyncio.sleep(0.4)
    check("668: later() — fon ishi darhol emas, kechikish bilan boshlanadi", not early and len(ran) == 1 and 0.19 <= ran[0] <= 0.35)
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web.py"), encoding="utf-8").read()
    code = ast.unparse(ast.parse(src))
    heavy = ("dom_bg_loop", "oai_loop", "cex_hist_loop", "wall_loop", "oai_track_loop")
    check("668: web.py — og'ir fon ishlari later() orqali", all(f"webapp.later(webapp.{f}," in code for f in heavy)
          and not any(f"app.on_startup.append(webapp.{f})" in code for f in heavy))


async def bg_relay_route():
    """668 (4): CEX_RELAY_BG_URL berilsa fon so'rovlari alohida relay'ga, foydalanuvchiniki — asosiyga; berilmasa — asosiy."""
    o = (os.environ.get("CEX_RELAY_URL"), os.environ.get("CEX_RELAY_BG_URL"))
    try:
        os.environ["CEX_RELAY_URL"] = "https://main.x/"
        os.environ.pop("CEX_RELAY_BG_URL", None)
        a = (webapp._relay_url(True), webapp._relay_url(False))
        os.environ["CEX_RELAY_BG_URL"] = "https://bg.x"
        b = (webapp._relay_url(True), webapp._relay_url(False))
    finally:
        for k, v in zip(("CEX_RELAY_URL", "CEX_RELAY_BG_URL"), o):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check("668: fon relay manzili — berilmasa asosiy, berilsa alohida", a == ("https://main.x", "https://main.x")
          and b == ("https://bg.x", "https://main.x"))


async def relay_role_bg():
    """668c: RELAY_ROLE=bg — ikkinchi relay order flow yig'uvchilarini ishga tushirmaydi."""
    import cexrelay
    o = os.environ.get("RELAY_ROLE")
    try:
        os.environ["RELAY_ROLE"] = "bg"
        a = cexrelay._of_start in list(cexrelay.build().on_startup)
        os.environ.pop("RELAY_ROLE", None)
        b = cexrelay._of_start in list(cexrelay.build().on_startup)
    finally:
        if o is None:
            os.environ.pop("RELAY_ROLE", None)
        else:
            os.environ["RELAY_ROLE"] = o
    check("668c: fon relay'da order flow yig'uvchilari yo'q, asosiyda bor", not a and b)


async def xex_bg_route():
    """669: perp shamlari/narxlar/juftliklar cex-bg orqali; cex-bg xato bersa — asosiy relay (zaxira); boshqa turlar — asosiy."""
    import xex
    calls = []
    st = {"bg_fail": False}

    async def post(url, kind, sym, period):
        calls.append((url, kind))
        if url == "https://bg.x" and st["bg_fail"]:
            raise RuntimeError("down")
        return [[1, 2, 3, 4, 5, 6]]
    o = (xex._post, os.environ.get("CEX_RELAY_URL"), os.environ.get("CEX_RELAY_BG_URL"))
    xex._post = post
    os.environ["CEX_RELAY_URL"], os.environ["CEX_RELAY_BG_URL"] = "https://main.x", "https://bg.x"
    try:
        await xex._relay("xk", "bn:p:BTCUSDT", "1h,0,0,1000")
        a = list(calls); calls.clear()
        st["bg_fail"] = True
        r = await xex._relay("xk", "bn:p:BTCUSDT", "1h,0,0,1000")
        b = list(calls); calls.clear()
        await xex._relay("of", "BTCUSDT", "0")
        c = list(calls)
    finally:
        xex._post = o[0]
        for k, v in zip(("CEX_RELAY_URL", "CEX_RELAY_BG_URL"), o[1:]):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check("669: perp shamlari cex-bg orqali", a == [("https://bg.x", "xk")])
    check("669: cex-bg xato bersa — asosiy relay'ga zaxira", b == [("https://bg.x", "xk"), ("https://main.x", "xk")] and r)
    check("669: boshqa turlar (order flow) — asosiy relay", c == [("https://main.x", "of")])


async def cx_sync_auth():
    """670: yaroqsiz kalit (-2015) — savdo tarixi traceback'siz INFO, 6 soat qayta urinilmaydi; kalit almashsa — darhol."""
    import cex
    n, warns = {"c": 0}, []

    async def call(op, ex, k, extra=None):
        n["c"] += 1
        raise cex.ApiErr("auth", '{"code": -2015, "msg": "Invalid API-key, IP, or permissions for action"}')
    async def sg(uid, ex): return {}
    async def sp(uid, ex, st): pass
    o = (webapp._cx_call, db.cex_sync_get, db.cex_sync_put, webapp._cex_keys, webapp.log.warning)
    webapp._cx_call, db.cex_sync_get, db.cex_sync_put = call, sg, sp
    webapp._cex_keys = lambda r: {"key": "k", "secret": "s"}
    webapp.log.warning = lambda *a, **k: warns.append(a[0])
    webapp._CX_AUTH.clear()
    try:
        row = {"user_id": 1, "exchange": "binance", "key_enc": "A"}
        await webapp._cx_sync(1, "binance", row)
        c1 = n["c"]
        await webapp._cx_sync(1, "binance", row)
        c2 = n["c"]
        await webapp._cx_sync(1, "binance", dict(row, key_enc="B"))
        c3 = n["c"]
    finally:
        webapp._cx_call, db.cex_sync_get, db.cex_sync_put, webapp._cex_keys, webapp.log.warning = o
        webapp._CX_AUTH.clear()
    check("670: yaroqsiz kalit — WARNING/traceback yo'q", not warns and c1 == 1)
    check("670: yaroqsiz kalit 6 soat qayta so'ralmaydi", c2 == c1)
    check("670: kalit almashtirilsa — darhol qayta uriniladi", c3 == c2 + 1)


async def upbit_backoff():
    """670: Upbit 403 — traceback'siz, 3→6→… daqiqa kutish, kutish davrida so'rov yo'q, muvaffaqiyatda tiklanadi."""
    import listings
    from datetime import datetime, timezone, timedelta
    st = {"code": 403, "n": 0}
    warns = []

    class R:
        def __init__(self, c): self.status_code, self.headers = c, {"server": "CloudFront", "x-amz-cf-id": "x"}
        def raise_for_status(self): pass
        def json(self): return {"data": {"notices": []}}

    class C:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, params=None): st["n"] += 1; return R(st["code"])
    o = (listings.httpx.AsyncClient, listings.log.warning, listings.time.monotonic)
    T = {"t": 1000.0}
    listings.httpx.AsyncClient = C
    listings.log.warning = lambda *a, **k: warns.append(a[0])
    listings.time.monotonic = lambda: T["t"]
    listings._UP.update(n=0, since=0.0, until=0.0, warned=False)
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    try:
        await listings.upbit_scan(since)                       # 403 → 3 daq
        u1 = listings._UP["until"] - T["t"]
        T["t"] += 60; await listings.upbit_scan(since)         # kutish ichida — so'rov yo'q
        n1 = st["n"]
        T["t"] += 200; await listings.upbit_scan(since)        # 403 → 6 daq
        u2 = listings._UP["until"] - T["t"]
        w0 = list(warns)
        T["t"] += 4000; await listings.upbit_scan(since)       # >1 soat — bitta WARNING
        w1 = list(warns)
        T["t"] += 2000; st["code"] = 200; await listings.upbit_scan(since)
        ok = listings._UP["n"] == 0
    finally:
        listings.httpx.AsyncClient, listings.log.warning, listings.time.monotonic = o
        listings._UP.update(n=0, since=0.0, until=0.0, warned=False)
    check("670: Upbit 403 — kutish 3 → 6 daqiqa, kutishda so'rov yo'q", u1 == 180 and n1 == 1 and u2 == 360)
    check("670: Upbit — WARNING faqat 1 soatdan keyin, bir marta", not w0 and len(w1) == 1)
    check("670: Upbit — muvaffaqiyatda holat tiklanadi", ok)


async def df_notlinked():
    """670: Dip Funded'ga ulanmagan foydalanuvchi bildirishnoma kuzatuvidan chiqariladi (avval kuniga ~400 ming NotLinked)."""
    import dipfunded, notify, ast
    sets = []

    async def gs(k): return None
    async def ss(k, v): sets.append((k, v))
    async def acc(uid): raise dipfunded.NotLinked("not_linked")
    o = (db.get_setting, db.set_setting, dipfunded.accounts)
    db.get_setting, db.set_setting, dipfunded.accounts = gs, ss, acc
    webapp._DFW.add(77)
    try:
        await notify._df_tick(77)
        err = None
    except Exception as e:
        err = e
    finally:
        db.get_setting, db.set_setting, dipfunded.accounts = o
    check("670: NotLinked — kuzatuvdan chiqariladi, xato ko'tarilmaydi", err is None and sets == [("dfw:77", None)] and 77 not in webapp._DFW)
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "webapp.py"), encoding="utf-8").read()
    code = ast.unparse(ast.parse(src))
    check("670: kuzatuvga faqat Dip Funded hisoblari o'qilganda qo'shiladi", "if act == 'dfacc' and ok and (uid not in _DFW):" in code)


async def news_live_filter():
    """674: news_live_job «skipped» ogohlantirishi filtrlanadi, boshqa ishlarniki qoladi; aylanish alohida funksiyada."""
    import ast, logging
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "_SkipNewsLive")
    ns = {"logging": logging}
    exec(compile(ast.Module([cls], []), "bot.py", "exec"), ns)
    f = ns["_SkipNewsLive"]()
    mk = lambda m: logging.LogRecord("apscheduler.scheduler", logging.WARNING, "", 0, m, None, None)
    a = f.filter(mk('Execution of job "news_live_job (trigger: interval[0:00:04])" skipped: maximum number of running instances reached (1)'))
    b = f.filter(mk('Execution of job "news_scan_job (trigger: interval[0:01:30])" skipped: maximum number of running instances reached (1)'))
    code = ast.unparse(tree)
    check("674: news_live_job «skipped» filtrlanadi, boshqa ishlar ogohlantirishi qoladi", not a and b
          and "logging.getLogger('apscheduler.scheduler').addFilter(_SkipNewsLive())" in code)


async def pro_tg_only():
    """675: Stars hisob-fakturasi faqat Telegram sessiyasiga; desk. sessiyasi tg_only bilan rad etiladi."""
    import json
    o = webapp._body
    async def fake(_r):
        return {"op": "buy", "plan": "m1", "initData": "desk.abc"}, 5
    webapp._body = fake
    try:
        r = await webapp.api_pro(None)
        d = json.loads(r.text)
    finally:
        webapp._body = o
    check("675: kompyuter/mobil ilova (desk.) — Stars rad etiladi (tg_only)", d == {"ok": False, "err": "tg_only"})


async def nofut_snapshot():
    """677: fyuchers ruxsati yo'q Binance kaliti — snapshot fapi so'ramaydi, notify fut_open so'ramaydi."""
    import ast, types
    calls = []
    async def spot(_k):
        calls.append("spot"); return {"USDT": 50.0}
    async def fut(_k):
        calls.append("fut"); return (0.0, 0.0)
    async def pos(_k):
        calls.append("pos"); return []
    async def perms(_k):
        return {}
    async def px():
        return {}
    k = {"key": "kk677", "secret": "ss"}
    o = (cex._IMPL["binance"], cex._prices, cex.TRADE_PERMS.get("binance"))
    cex._IMPL["binance"] = (spot, fut, pos, perms)
    cex._prices = px
    cex.TRADE_PERMS["binance"] = perms
    h = cex._us_key(k)
    cex._US[h] = types.SimpleNamespace(fail=time.time(), k=dict(k), ok=False, at=0, used=time.time(),
                                       task=types.SimpleNamespace(done=lambda: True))
    try:
        out = await cex.snapshot("binance", k)
    finally:
        cex._IMPL["binance"], cex._prices = o[0], o[1]
        cex.TRADE_PERMS["binance"] = o[2]
        cex._US.pop(h, None)
    check("677: ruxsatsiz kalit — fyuchers balansi/pozitsiyalari so'ralmaydi, xato belgisi yo'q",
          calls == ["spot"] and out.get("nofut") == 1 and "pos_err" not in out and "fut_err" not in out and out["fut"] is None)
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notify.py"), encoding="utf-8").read()
    code = ast.unparse(ast.parse(src))
    check("677: notify — nofut kalitda fut_open so'ralmaydi", "if op == 'fut_open' and (snap or {}).get('nofut'):" in code)


async def live_current_candle():
    """678: jonli so'rov (live=1) eskidan beruvchi manbada ham joriy shamni qaytaradi."""
    import json
    async def fake_bn(sym, start, limit=500, tf="1m", end_ms=None):
        # Binance kabi: startTime dan boshlab, eskisidan, `limit` ta
        out, t = [], start
        while t <= end_ms and len(out) < limit:
            out.append(exchange.Candle(t, 1.0, 1.0, 1.0, 1.0, t + 59_999, 1.0))
            t += 60_000
        return out
    async def body(_r):
        return {"sym": "LIVEX", "tf": "1m", "live": 1, "src": "binance"}, 5
    o = (exchange.bn_klines, webapp._body)
    exchange.bn_klines, webapp._body = fake_bn, body
    try:
        webapp._CANDLES.clear()
        d = json.loads((await webapp.api_dfcandles(None)).text)
    finally:
        exchange.bn_klines, webapp._body = o
    now = int(time.time() * 1000)
    check("678: jonli javobda joriy (ochiq) sham bor", bool(d["c"]) and d["c"][-1][0] == now - now % 60_000 and len(d["c"]) == 3)


async def google_auth():
    """683: Google ID token tekshiruvi, Google bilan yangi hisob, Telegram ulash qoidasi, initData xaritasi, bildirishnoma himoyasi."""
    import base64, json as _j, types
    from datetime import datetime, timezone
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    import web as W
    import notify
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pn = key.public_key().public_numbers()
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    i2b = lambda i: i.to_bytes((i.bit_length() + 7) // 8, "big")
    jwk = {"kid": "k1", "n": b64(i2b(pn.n)), "e": b64(i2b(pn.e))}
    def mk(**c):
        cl = {"iss": "https://accounts.google.com", "aud": "cid", "exp": time.time() + 600, "nonce": "N", "sub": "g123",
              "email": "a@b.c", "name": "Ali"}
        cl.update(c)
        h = b64(_j.dumps({"alg": "RS256", "kid": "k1"}).encode()) + "." + b64(_j.dumps(cl).encode())
        return h + "." + b64(key.sign(h.encode(), padding.PKCS1v15(), hashes.SHA256()))
    ok = webapp.gverify(mk(), jwk, "cid", "N")
    bad = [webapp.gverify(mk(aud="x"), jwk, "cid", "N"), webapp.gverify(mk(nonce="z"), jwk, "cid", "N"),
           webapp.gverify(mk(exp=time.time() - 900), jwk, "cid", "N"), webapp.gverify(mk(iss="evil"), jwk, "cid", "N"),
           webapp.gverify(mk()[:-4] + "AAAA", jwk, "cid", "N")]
    check("683: Google token — to'g'risi qabul, aud/nonce/muddat/iss/imzo xatosi rad", bool(ok) and ok["sub"] == "g123" and not any(bad))
    # Google bilan kirish — yangi Telegram'siz hisob, desk_login qatori shu hisobga
    calls = {}
    o = (db.auth_find, db.ext_new, db.auth_link, db.desk_confirm, webapp._gkeys, os.environ.get("GOOGLE_CLIENT_ID"))
    async def af(p, s): return None
    async def en(n): calls["new"] = n; return W.EXT_BASE + 7
    async def al(p, s, u, e=None): calls["link"] = (p, s, u); return True
    async def dc(t, u, n, un): calls["conf"] = (t, u); return True
    async def gk(k): return jwk
    db.auth_find, db.ext_new, db.auth_link, db.desk_confirm, webapp._gkeys = af, en, al, dc, gk
    os.environ["GOOGLE_CLIENT_ID"] = "cid"
    try:
        st = "t.tokABC"
        class R:
            async def post(self): return {"state": st, "id_token": mk(nonce=webapp._hm("n" + st))}
        r = await webapp.auth_google_cb(R())
    finally:
        db.auth_find, db.ext_new, db.auth_link, db.desk_confirm, webapp._gkeys = o[:5]
        if o[5] is None:
            os.environ.pop("GOOGLE_CLIENT_ID", None)
        else:
            os.environ["GOOGLE_CLIENT_ID"] = o[5]
    check("683: Google bilan kirish — yangi hisob (≥8e15), Google ulanadi, kirish kodi tasdiqlanadi",
          "✓" in r.text and calls.get("new") == "Ali" and calls.get("link") == ("google", "g123", W.EXT_BASE + 7)
          and calls.get("conf") == ("tokABC", W.EXT_BASE + 7))
    # Telegram ulash: botdan avval foydalangan Telegram — rad; yangi — ulanadi
    ext = W.EXT_BASE + 9
    o2 = (webapp._verify, db.desk_take, db.user_first_seen, db.auth_link, webapp.desk_rev_sync)
    async def nop(): return None
    res = []
    for fs in (datetime(2020, 1, 1, tzinfo=timezone.utc), datetime.now(timezone.utc)):
        webapp._TGL["tk"] = (ext, time.time())
        async def dt(t): return {"user_id": 555}
        async def ufs(u, fs=fs): return fs
        async def al2(*a, **k): return True
        webapp._verify, db.desk_take, db.user_first_seen, db.auth_link, webapp.desk_rev_sync = (lambda i: ext), dt, ufs, al2, nop
        class Q:
            app = {"bot_username": "b"}
            async def json(self): return {"op": "tglinkpoll", "tok": "tk", "initData": "x"}
        try:
            res.append(_j.loads((await webapp.api_desk(Q())).text))
        finally:
            webapp._verify, db.desk_take, db.user_first_seen, db.auth_link, webapp.desk_rev_sync = o2
    mapped = W.TG2EXT.get(555) == ext and W.EXT2TG.get(ext) == 555
    check("683: Telegram ulash — oldin hisobi bor Telegram rad, yangisi ulanadi", res[0] == {"ok": False, "err": "tg_exists"} and res[1] == {"ok": True} and mapped)
    # Telegram ichida (initData) — ulangan Telegram o'z Telegram'siz hisobiga kiradi
    import hashlib, hmac as _hm2
    from urllib.parse import urlencode
    pr = {"auth_date": str(int(time.time())), "user": _j.dumps({"id": 555})}
    chk = "\n".join(f"{k}={pr[k]}" for k in sorted(pr))
    sec = _hm2.new(b"WebAppData", b"1:x", hashlib.sha256).digest()
    idata = urlencode({**pr, "hash": _hm2.new(sec, chk.encode(), hashlib.sha256).hexdigest()})
    check("683: Telegram ichida — ulangan Telegram o'z hisobiga (initData xaritasi)", W.verify_init_data(idata, "1:x") == ext)
    # bildirishnoma: Telegram ulanmagan Telegram'siz hisobga — yuborilmaydi (HTTP so'rovsiz)
    sent = await notify.send(W.EXT_BASE + 99, "x", "uz")
    W.TG2EXT.pop(555, None); W.EXT2TG.pop(ext, None)
    check("683: Telegram ulanmagan hisobga bildirishnoma yuborilmaydi", sent is False)


async def passkey_api():
    """684: passkey — RS256 (Windows Hello) ro'yxat va kirish; API: noto'g'ri challenge rad, yangi hisob, kirish."""
    import base64, hashlib, json as _j
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    import web as W
    def ce(v):                                   # minimal CBOR kodlovchi (test uchun)
        def hd(mt, n):
            if n < 24: return bytes([mt << 5 | n])
            for ai, k in ((24, 1), (25, 2), (26, 4), (27, 8)):
                if n < 1 << (8 * k): return bytes([mt << 5 | ai]) + n.to_bytes(k, "big")
        if isinstance(v, bool): return bytes([0xF5 if v else 0xF4])
        if isinstance(v, int): return hd(0, v) if v >= 0 else hd(1, -1 - v)
        if isinstance(v, bytes): return hd(2, len(v)) + v
        if isinstance(v, str): return hd(3, len(v.encode())) + v.encode()
        if isinstance(v, dict): return hd(5, len(v)) + b"".join(ce(k) + ce(x) for k, x in v.items())
        if isinstance(v, list): return hd(4, len(v)) + b"".join(ce(x) for x in v)
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    host, key = "x.test", rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pn = key.public_key().public_numbers()
    i2b = lambda i: i.to_bytes((i.bit_length() + 7) // 8, "big")
    cid = b"cred-rs256-1"
    rph = hashlib.sha256(host.encode()).digest()
    ad_reg = rph + bytes([0x45]) + (0).to_bytes(4, "big") + bytes(16) + len(cid).to_bytes(2, "big") + cid + ce({1: 3, 3: -257, -1: i2b(pn.n), -2: i2b(pn.e)})
    att = ce({"fmt": "none", "attStmt": {}, "authData": ad_reg})
    store, calls = {}, {}
    o = (db.ext_new, db.pk_add, db.pk_get, db.pk_used, db.user_name)
    async def en(n): calls["new"] = 1; return W.EXT_BASE + 5
    async def pa(c, u, pub, alg, cnt): store[c] = {"cred_id": c, "user_id": u, "pub": pub, "alg": alg, "sign_cnt": cnt}; return True
    async def pg(c): return store.get(c)
    async def pu(c, n): calls["used"] = n
    async def un(u): return {"first_name": "Trader", "username": None}
    db.ext_new, db.pk_add, db.pk_get, db.pk_used, db.user_name = en, pa, pg, pu, un
    ds0, webapp.DESK_SIGN = webapp.DESK_SIGN, W.desk_sign
    def Q(body):
        class R:
            app = {"bot_username": "b"}
            host = "x.test"
            async def json(self): return body
        return R()
    try:
        o1 = _j.loads((await webapp.api_desk(Q({"op": "pkopts", "mode": "reg"}))).text)
        bad = _j.loads((await webapp.api_desk(Q({"op": "pkreg", "mode": "reg", "chal": "nope", "cd": "", "att": ""}))).text)
        cd = _j.dumps({"type": "webauthn.create", "challenge": o1["challenge"], "origin": "https://x.test"}).encode()
        r1 = _j.loads((await webapp.api_desk(Q({"op": "pkreg", "mode": "reg", "chal": o1["challenge"], "cd": b64(cd), "att": b64(att)}))).text)
        o2 = _j.loads((await webapp.api_desk(Q({"op": "pkopts", "mode": "login"}))).text)
        cd2 = _j.dumps({"type": "webauthn.get", "challenge": o2["challenge"], "origin": "https://x.test"}).encode()
        ad2 = rph + bytes([0x05]) + (7).to_bytes(4, "big")
        sig = key.sign(ad2 + hashlib.sha256(cd2).digest(), padding.PKCS1v15(), hashes.SHA256())
        r2 = _j.loads((await webapp.api_desk(Q({"op": "pklogin", "chal": o2["challenge"], "id": b64(cid), "cd": b64(cd2), "ad": b64(ad2), "sig": b64(sig)}))).text)
        r3 = _j.loads((await webapp.api_desk(Q({"op": "pklogin", "chal": o2["challenge"], "id": b64(cid), "cd": b64(cd2), "ad": b64(ad2), "sig": b64(sig)}))).text)
    finally:
        db.ext_new, db.pk_add, db.pk_get, db.pk_used, db.user_name = o
        webapp.DESK_SIGN = ds0
    check("684: passkey API — noto'g'ri challenge rad, RS256 ro'yxat yangi hisob, kirish, challenge bir martalik",
          bad.get("err") == "chal" and r1.get("ok") and r1["user"]["id"] == W.EXT_BASE + 5 and str(W.EXT_BASE + 5) in r1["sid"]
          and r2.get("ok") and calls.get("used") == 7 and r3.get("err") == "chal")


async def google_testing():
    """687: GOOGLE_TESTING=1 — Google havolasi faqat gt belgili so'rovga; o'chiq bo'lsa hammaga; Client ID yo'q — hech kimga."""
    o = (os.environ.get("GOOGLE_CLIENT_ID"), os.environ.get("GOOGLE_TESTING"))
    try:
        os.environ["GOOGLE_CLIENT_ID"] = "cid"
        os.environ["GOOGLE_TESTING"] = "1"
        a, b = webapp._gon({}), webapp._gon({"gt": 1})
        os.environ["GOOGLE_TESTING"] = ""
        c = webapp._gon({})
        os.environ["GOOGLE_CLIENT_ID"] = ""
        d = webapp._gon({"gt": 1})
    finally:
        for k, v in zip(("GOOGLE_CLIENT_ID", "GOOGLE_TESTING"), o):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check("687: Google sinov rejimi — faqat ?gt=1 qurilmada; o'chiq — hammaga; ID yo'q — hech kimga", (a, b, c, d) == (False, True, True, False))


async def legal_pages():
    """688: /privacy va /terms — uch tilda, aloqa (bot, CONTACT_EMAIL), sayt pastida havolalar."""
    import legal
    o = os.environ.get("CONTACT_EMAIL")
    os.environ["CONTACT_EMAIL"] = "help@example.org"
    try:
        class R:
            path = "/privacy"
            query = {"lang": "ru"}
            headers = {}
            app = {"bot_username": "tcbot"}
        r = await webapp.legal_page(R())
        ok_all = all("<h1>" in legal.render(k, l, "b") for k in ("privacy", "terms") for l in ("uz", "ru", "en"))
    finally:
        if o is None:
            os.environ.pop("CONTACT_EMAIL", None)
        else:
            os.environ["CONTACT_EMAIL"] = o
    land = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "landing", "index.html"), encoding="utf-8").read()
    check("688: maxfiylik/shartlar sahifalari — 3 til, aloqa (bot + email), saytda havolalar",
          ok_all and r.status == 200 and "Политика конфиденциальности" in r.text and "@tcbot" in r.text and "help@example.org" in r.text
          and 'href="/privacy?lang=__LANG__"' in land and 'href="/terms?lang=__LANG__"' in land)


async def support_flow():
    """689: murojaat — /support so'raydi, keyingi xabar adminlarga (sarlavha + nusxa), admin reply — foydalanuvchiga; /cancel 12 ga tegmaydi."""
    import ast, html as _html, re as _re, types
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    want = {"_sup_uid", "sup_ask", "sup_capture"}
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in want]
    class Stop(Exception):
        pass
    sent = []
    class Bot:
        mid = 100
        async def send_message(self, chat, text, parse_mode=None):
            Bot.mid += 1; sent.append(("msg", chat, text)); return types.SimpleNamespace(message_id=Bot.mid)
        async def copy_message(self, chat, from_chat, mid, reply_to_message_id=None):
            Bot.mid += 1; sent.append(("copy", chat, from_chat, mid)); return types.SimpleNamespace(message_id=Bot.mid)
    async def ul(uid): return "uz"
    import i18n
    ns = {"time": time, "re": _re, "html": _html, "i18n": i18n, "user_lang": ul, "ApplicationHandlerStop": Stop,
          "ParseMode": types.SimpleNamespace(HTML="HTML"), "config": types.SimpleNamespace(ADMIN_IDS=[900]),
          "log": types.SimpleNamespace(warning=lambda *a, **k: None), "_SUP_MAP": {}, "SUP_WAIT": 900,
          "Update": object, "ContextTypes": types.SimpleNamespace(DEFAULT_TYPE=object)}
    exec(compile(ast.Module(nodes, []), "bot.py", "exec"), ns)
    replies = []
    def mk(uid, text=None, reply_to=None, chat=None, mid=1):
        m = types.SimpleNamespace(text=text, caption=None, chat_id=chat or uid, message_id=mid, reply_to_message=reply_to)
        async def rt(x, **k): replies.append((uid, x))
        m.reply_text = rt
        u = types.SimpleNamespace(id=uid, full_name="Ali Vali", username="ali")
        return types.SimpleNamespace(effective_message=m, effective_user=u)
    ctx = types.SimpleNamespace(user_data={}, bot=Bot())
    async def run(upd, c=ctx):
        try:
            await ns["sup_capture"](upd, c); return "pass"
        except Stop:
            return "stop"
    r1 = await run(mk(5, "/support"))
    r2 = await run(mk(5, "Kirisholmayapman", mid=7))
    hdr = [x for x in sent if x[0] == "msg" and x[1] == 900]
    cp = [x for x in sent if x[0] == "copy" and x[1] == 900]
    head_mid = next(k[1] for k, v in ns["_SUP_MAP"].items() if v == 5)
    admin_ctx = types.SimpleNamespace(user_data={}, bot=ctx.bot)
    r3 = await run(mk(900, "Qayta kiring", reply_to=types.SimpleNamespace(chat_id=900, message_id=head_mid, text="", caption=None), mid=50), admin_ctx)
    to_user = [x for x in sent if x[1] == 5]
    ctx2 = types.SimpleNamespace(user_data={"sup": time.time()}, bot=ctx.bot)
    r4 = await run(mk(6, "/cancel 12"), ctx2)
    r5 = await run(mk(6, "salom"), ctx2)
    check("689: murojaat — so'rov, adminga sarlavha+nusxa, admin reply foydalanuvchiga, «/cancel 12» signalga qoladi",
          (r1, r2, r3, r4, r5) == ("stop", "stop", "stop", "pass", "pass") and hdr and "#u5" in hdr[0][2] and cp and cp[0][3] == 7
          and any(x[0] == "copy" and x[3] == 50 for x in to_user) and "sup" not in ctx2.user_data)


async def android_download():
    """690: saytda va /desktop'da Android APK (android-v* reliz) — Android telefonda birinchi; reliz bo'lmasa — «off»."""
    apk = {"name": "TradeController-0.1.4.apk", "size": 8608510, "browser_download_url": "https://x/TradeController-0.1.4.apk"}
    async def fake_rel():
        webapp._DESK_C["and"] = {"tag_name": "android-v0.1.4", "assets": [apk]}
        return {"tag_name": "desktop-v0.1.4", "assets": [{"name": "a_x64-setup.exe", "size": 1, "browser_download_url": "https://x/a.exe"}]}
    o = (webapp._desk_release, dict(webapp._DESK_C))
    webapp._desk_release = fake_rel
    webapp._LAND_C.clear()
    class R:
        def __init__(self, ua): self.headers = {"User-Agent": ua, "Accept-Encoding": ""}
        query = {}
        path = "/site"
        host = "tradecontroller.app"
        app = {"bot_username": "b"}
    try:
        land = await webapp.landing_page(R("x"))
        dsk = await webapp.desktop_page(R("Mozilla/5.0 (Linux; Android 14)"))
    finally:
        webapp._desk_release = o[0]
        webapp._DESK_C.clear(); webapp._DESK_C.update(o[1])
        webapp._LAND_C.clear()
    import gzip
    body = land.body if isinstance(land.body, bytes) else b""
    if land.headers.get("Content-Encoding") == "gzip":
        body = gzip.decompress(body)
    lt = body.decode("utf-8", "ignore") or land.text
    dt = dsk.text
    check("690: Android APK — saytda havola va data-and, /desktop'da Android telefonda birinchi",
          'href="/dl/apk"' in lt and 'data-and="/dl/apk"' in lt
          and "__AND" not in lt and 'href="/dl/apk"' in dt and dt.find("Android (APK)") < dt.find("Windows 10 / 11") and "8.2 MB" in dt)


async def mexc_nosym():
    """691: MEXC'da yo'q juftlik (spot «Invalid symbol», fyuchers «Contract not exist») — 10 daq qayta so'ralmaydi, WARNING yo'q."""
    import logging, types
    import futures
    calls = {"s": 0, "f": 0}
    class S:
        async def get(self, url, params=None):
            calls["s"] += 1
            return types.SimpleNamespace(status_code=400, text='{"code":-1121,"msg":"Invalid symbol."}')
    class F:
        async def get(self, url, params=None):
            calls["f"] += 1
            return types.SimpleNamespace(status_code=200, json=lambda: {"success": False, "code": 1001, "message": "Contract not exist!"},
                                         raise_for_status=lambda: None)
    o = (exchange._client, futures._client)
    exchange._client, futures._client = S(), F()
    exchange._NOSYM.pop("NOPEUSDT", None); futures._NOCON.pop("NOPE_USDT", None); futures._NOCON.pop("NOPEUSDT", None)
    warns = []
    h = logging.Handler(); h.emit = lambda r: warns.append(r) if r.levelno >= logging.WARNING else None
    for lg in (exchange.log, futures.log):
        lg.addHandler(h)
    try:
        a = await exchange.klines("NOPEUSDT", 0, limit=5, tf="1m")
        b = await exchange.klines("NOPEUSDT", 0, limit=5, tf="1h")
        c = await futures.klines("NOPEUSDT", 0, limit=5, tf="1m")
        d = await futures.klines("NOPEUSDT", 0, limit=5, tf="15m")
    finally:
        exchange._client, futures._client = o
        for lg in (exchange.log, futures.log):
            lg.removeHandler(h)
        exchange._NOSYM.pop("NOPEUSDT", None); futures._NOCON.pop("NOPEUSDT", None)
    check("691: MEXC'da yo'q juftlik — bitta so'rov, keyin 10 daq so'ralmaydi, WARNING yo'q",
          (a, b, c, d) == ([], [], [], []) and calls == {"s": 1, "f": 1} and not warns)


async def android_nav_anr():
    """692: tashqi havola UI oqimida ochilmasin (Android'da opener javobini kutib qulf → ANR)."""
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "desktop", "src-tauri", "src", "lib.rs"), encoding="utf-8").read()
    i = src.index("on_navigation"); body = src[i:src.index("false\n", i)]
    sp = body.find("std::thread::spawn"); op = body.find("open_url")
    check("692: Android — tashqi havola alohida oqimda ochiladi (UI oqimi bloklanmaydi)", sp != -1 and op > sp)
    check("698: ilova `javascript:` havolasini tashqi brauzerga yubormaydi", '| "javascript")' in body)


async def app_ver():
    """693: /api/app/ver — oxirgi desktop/android versiya va havolalar; ilova sahifalarida /upd.js ulangan."""
    async def fake_rel():
        webapp._DESK_C["and"] = {"tag_name": "android-v0.1.6", "assets": [{"name": "T-0.1.6.apk", "browser_download_url": "https://x/a.apk"}]}
        return {"tag_name": "desktop-v0.1.6", "assets": [{"name": "a_x64-setup.exe", "browser_download_url": "https://x/a.exe"},
                                                        {"name": "a_universal.dmg", "browser_download_url": "https://x/a.dmg"}]}
    o = (webapp._desk_release, dict(webapp._DESK_C))
    webapp._desk_release = fake_rel
    try:
        r = await webapp.api_app_ver(None)
    finally:
        webapp._desk_release = o[0]
        webapp._DESK_C.clear(); webapp._DESK_C.update(o[1])
    d = json.loads(r.text)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    inc = all('<script src="/upd.js"' in open(os.path.join(root, f), encoding="utf-8").read() for f in ("webapp.html", "desk.html"))
    rs = open(os.path.join(root, "desktop", "src-tauri", "src", "lib.rs"), encoding="utf-8").read()
    check("693: /api/app/ver — versiyalar va havolalar; sahifalarda /upd.js; ilova __TC_VER beradi",
          d == {"d": {"v": "0.1.6", "u": "https://x/a.exe", "mac": "https://x/a.dmg"}, "a": {"v": "0.1.6", "u": "https://x/a.apk"}}
          and inc and rs.count("window.__TC_VER = ") == 2)


async def dl_proxy():
    """694: /dl/apk — fayl o'z domenimizdan (GitHub'dan oqim), attachment nomi bilan; yo'q fayl — 404."""
    from aiohttp import web as W
    from aiohttp.test_utils import TestServer, TestClient
    data = os.urandom(200000)
    gh = W.Application(); gh.router.add_get("/f.apk", lambda r: W.Response(body=data))
    gs = TestServer(gh); await gs.start_server()
    async def fake_rel():
        webapp._DESK_C["and"] = {"tag_name": "android-v0.1.6", "assets": [{"name": "TradeController-0.1.6.apk", "browser_download_url": str(gs.make_url("/f.apk"))}]}
        return {"tag_name": "desktop-v0.1.6", "assets": []}
    o = (webapp._desk_release, dict(webapp._DESK_C))
    webapp._desk_release = fake_rel
    app = W.Application(); app.router.add_get(r"/dl/{k:(apk|exe|dmg)}", webapp.dl_file)
    c = TestClient(TestServer(app)); await c.start_server()
    try:
        r = await c.get("/dl/apk"); body = await r.read(); cd = r.headers.get("Content-Disposition", ""); ct = r.headers.get("Content-Type", "")
        r2 = await c.get("/dl/exe")
    finally:
        await c.close(); await gs.close()
        webapp._desk_release = o[0]
        webapp._DESK_C.clear(); webapp._DESK_C.update(o[1])
    check("694: /dl/apk — o'z domenimizdan to'liq fayl, attachment; exe yo'q → 404",
          r.status == 200 and body == data and 'filename="TradeController-0.1.6.apk"' in cd and "android.package" in ct and r2.status == 404)


async def usdt_scan_quiet():
    """695: BSC skaneri — vaqti-vaqti bilan yiqilishi WARNING emas (keyingi aylanish qayta o'qiydi); uzoq uzilishda bitta WARNING."""
    import logging, usdtpay, config
    async def run(pattern, secs):
        recs = []
        class H(logging.Handler):
            def emit(self, r): recs.append(r)
        h = H(); webapp.log.addHandler(h)
        o = (usdtpay.scan_once, config.USDT_BEP20_ADDR, webapp.USDT_SCAN_STALE, webapp.USDT_SCAN_SLEEP)
        t0 = time.time()
        async def fake():
            if pattern(time.time() - t0):
                raise RuntimeError("BSC RPC'larning hech biri ishlamadi: RuntimeError")
            return 0
        usdtpay.scan_once, config.USDT_BEP20_ADDR = fake, "0x" + "1" * 40
        webapp.USDT_SCAN_STALE, webapp.USDT_SCAN_SLEEP = 0.3, 0.02
        before = set(asyncio.all_tasks())
        try:
            await webapp.usdt_scan_loop()
            await asyncio.sleep(secs)
        finally:
            for t in set(asyncio.all_tasks()) - before:
                t.cancel()
            await asyncio.sleep(0)
            usdtpay.scan_once, config.USDT_BEP20_ADDR, webapp.USDT_SCAN_STALE, webapp.USDT_SCAN_SLEEP = o
            webapp.log.removeHandler(h)
        return [r for r in recs if r.levelno >= logging.WARNING and "USDT skaner" in r.getMessage()]
    flaky = await run(lambda t: int(t * 10) % 2 == 0, 1.0)      # 0.1 s yiqilish / 0.1 s ishlash
    down = await run(lambda t: True, 1.0)                          # to'liq uzilish
    check(f"695: USDT skaner — vaqtinchalik yiqilish WARNING emas ({len(flaky)}), uzoq uzilish — bitta WARNING ({len(down)})",
          len(flaky) == 0 and len(down) == 1 and "ishlamayapti" in down[0].getMessage())


async def bsc_rate_limit():
    """696: «limit exceeded» (-32005) — chastota chegarasi: bo'lak kichraytirilmaydi; haqiqiy oraliq xatolari — kichraytiriladi."""
    import usdtpay
    rl = RuntimeError("eth_getLogs: {'code': -32005, 'message': 'limit exceeded'}")
    rg = RuntimeError("eth_getLogs: {'code': -32005, 'message': 'query returned more than 10000 results'}")
    rg2 = RuntimeError("eth_getLogs: {'code': -32602, 'message': 'exceed maximum block range: 5000'}")
    check("696: BSC «limit exceeded» — keyingi RPC'ga o'tiladi, oraliq xatosida bo'lak kichrayadi",
          not usdtpay._range_error(rl) and usdtpay._range_error(rg) and usdtpay._range_error(rg2))


async def bsc_head_lag():
    """697: «block range extends beyond current head» — tugun orqada: shu RPC'da o'qilgan joyda to'xtaydi, boshqa RPC'ga o'tmaydi."""
    import usdtpay, config
    calls, st = [], {}
    async def fake_call(c, url, method, params):
        calls.append((url, method))
        if method == "eth_blockNumber":
            return hex(10_000)
        lo = int(params[0]["fromBlock"], 16)
        if lo > 9_000:
            raise RuntimeError("eth_getLogs: {'code': -32602, 'message': 'block range extends beyond current head block: requested 9600, head 9590'}")
        return []
    async def gs(k): return st.get(k, "8496")
    async def ss(k, v): st[k] = v
    o = (usdtpay._call, db.get_setting, db.set_setting, config.USDT_BEP20_ADDR, dict(usdtpay._S), usdtpay.rpc_urls)
    usdtpay._call, db.get_setting, db.set_setting, config.USDT_BEP20_ADDR = fake_call, gs, ss, "0x" + "1" * 40
    usdtpay._S.update(pref=0, chunk={})
    usdtpay.rpc_urls = lambda: ["https://a.test", "https://b.test"]
    try:
        n = await usdtpay.scan_once()
        err = None
    except Exception as e:
        n, err = None, e
    finally:
        usdtpay._call, db.get_setting, db.set_setting, config.USDT_BEP20_ADDR = o[:4]
        usdtpay._S.clear(); usdtpay._S.update(o[4]); usdtpay.rpc_urls = o[5]
    check(f"697: BSC tugun orqada — xatosiz to'xtaydi, holat {st.get(usdtpay.STATE_KEY)}, boshqa RPC'ga o'tilmaydi",
          err is None and n == 0 and st.get(usdtpay.STATE_KEY) == "9496" and all(u == "https://a.test" for u, _ in calls)
          and usdtpay._S["chunk"].get("https://a.test", usdtpay.CHUNK) == usdtpay.CHUNK)


async def bn_ws_urls():
    """699: Binance fyuchers WS — 2026-04-23 dan eski /ws va /stream ishlamaydi: shaxsiy oqim /private, savdolar /market, stakan /public."""
    import re, cex, cexrelay
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    legacy = []
    for f in ("cex.py", "cexrelay.py", "webapp.py", "webapp.html", "desk.html", "xex.py", "exchange.py", "futures.py"):
        p = os.path.join(root, f)
        if os.path.exists(p):
            legacy += [f for _ in re.findall(r"fstream\.binance\.com/(?:ws|stream)\b", open(p, encoding="utf-8").read())]
    m = cexrelay.OF_BN_WS
    check(f"699: Binance fyuchers WS yangi manzillarda (eski: {legacy or 'yo‘q'})",
          not legacy and cex.BN_WS == "wss://fstream.binance.com/private/ws/"
          and m["market"] == ("wss://fstream.binance.com/market/stream", "@aggTrade")
          and m["public"] == ("wss://fstream.binance.com/public/stream", "@depth20@100ms"))


async def admin_payments():
    """700: admin «To'lovlar»: ro'yxat (tugmalar ≤64 bayt), qo'lda tarif (manual, foydalanuvchiga xabar, boshqa adminga audit),
    bog'lanmagan USDT'ni biriktirish (hisob + matched + complete), ID o'rniga matn — qayta kutadi."""
    import ast, html as _html, types, datetime as _dt
    from decimal import Decimal
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    import i18n, usdtpay, notify
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot.py"), encoding="utf-8").read()
    want = {"usdt_review", "_pay_audit", "_pay_src", "_admin_pay_view", "_pay_plan_kb", "_pay_user_line",
            "handle_pay_input", "_admin_pay_action"}
    tree = ast.parse(src)
    nodes = [n for n in tree.body if (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in want)
             or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_PAY_SRC" for t in n.targets))]
    now = _dt.datetime(2026, 12, 21, 9, 0, tzinfo=_dt.timezone.utc)
    calls = []
    tx = "0x" + "ab" * 32
    class DB:
        async def pay_admin_view(self):
            return {"rev": [{"id": 7, "user_id": 5, "plan": "m1", "net": "BEP20", "amount": Decimal("14.99"), "created": now, "claim_tx": tx}],
                    "un": [{"ref": tx + ":12", "tx": tx, "sender": "0x" + "c" * 40, "amount": Decimal("34.99"), "aml": "ok", "at": now}],
                    "last": [{"charge_id": "usdt:BEP20:x", "user_id": 5, "plan": "m1", "stars": 1499, "at": now},
                             {"charge_id": "stxABC", "user_id": 6, "plan": "w1", "stars": 384, "at": now}]}
        async def user_name(self, uid): return {"first_name": "Ali", "username": "ali"}
        async def pro_get(self, uid): return None
        async def pro_pay(self, *a): calls.append(("pro_pay",) + a); return now
        async def chain_by_key(self, key): return {"ref": tx + ":12", "tx": tx, "amount": Decimal("34.99")} if key == tx[2:18] + ":12" else None
        async def usdt_invoice_manual(self, uid, plan, amount): calls.append(("inv", uid, plan)); return {"id": 44, "user_id": uid, "plan": plan, "amount": amount}
        async def chain_set(self, ref, st, iid): calls.append(("chain_set", ref, st, iid))
        async def get_user_lang(self, uid): return "uz"
    sent = []
    class Bot:
        async def send_message(self, chat, text, parse_mode=None): sent.append((chat, text))
    ns = {"db": DB(), "config": types.SimpleNamespace(ADMIN_IDS=[900, 901], PRO_PLANS={"w1": ("Standart", 7, 4.99), "m1": ("Pro", 30, 14.99), "life": ("Full time", 36500, 449.0)}),
          "html": _html, "i18n": i18n, "ParseMode": types.SimpleNamespace(HTML="HTML"), "AWAITING_PAY": {},
          "InlineKeyboardButton": InlineKeyboardButton, "InlineKeyboardMarkup": InlineKeyboardMarkup,
          "Update": object, "ContextTypes": types.SimpleNamespace(DEFAULT_TYPE=object)}
    exec(compile(ast.Module(nodes, []), "bot.py", "exec"), ns)
    txt, kb = await ns["_admin_pay_view"]()
    cbs = [b.callback_data for r in kb.inline_keyboard for b in r]
    v_ok = ("#7" in txt and "34.99 USDT" in txt and "Stars" in txt and "adm:payok:7" in cbs and f"adm:pl:{tx[2:18]}:12" in cbs
            and "adm:grant" in cbs and all(len(c.encode()) <= 64 for c in cbs))
    edits = []
    class Q:
        from_user = types.SimpleNamespace(id=900, full_name="Admin")
        async def edit_message_text(self, t, **k): edits.append(t)
    ctx = types.SimpleNamespace(user_data={}, bot=Bot())
    ns_sent = []
    o = (notify.send, usdtpay.complete)
    async def fsend(uid, m, lang, path="/app"): ns_sent.append((uid, m)); return True
    async def fcomplete(inv, ref, amount): calls.append(("complete", inv["id"], ref, amount)); return True
    notify.send, usdtpay.complete = fsend, fcomplete
    try:
        await ns["_admin_pay_action"](Q(), ctx, "gc:g:5:m1")
        g_ok = (any(c[0] == "pro_pay" and c[1].startswith("manual:900:5:") and c[6] == "manual" for c in calls)
                and any(u == 5 and "Pro" in m for u, m in ns_sent) and any(ch == 901 and "Qo'lda amal" in t for ch, t in sent)
                and not any(ch == 900 for ch, _ in sent))
        await ns["_admin_pay_action"](Q(), ctx, f"pl:{tx[2:18]}:12")
        waiting = ns["AWAITING_PAY"].get(900)
        replies = []
        async def rt(t, **k): replies.append(t)
        upd = types.SimpleNamespace(effective_message=types.SimpleNamespace(text="abc", reply_text=rt), effective_user=types.SimpleNamespace(id=900))
        await ns["handle_pay_input"](upd, ctx, ns["AWAITING_PAY"].pop(900))
        re_wait = ns["AWAITING_PAY"].get(900) == waiting
        upd.effective_message.text = "77"
        await ns["handle_pay_input"](upd, ctx, ns["AWAITING_PAY"].pop(900))
        await ns["_admin_pay_action"](Q(), ctx, "gc:l:77:m3" if False else "gc:l:77:m1")
        l_ok = (waiting == {"stage": "link", "key": tx[2:18] + ":12"} and re_wait and ("inv", 77, "m1") in calls
                and ("chain_set", tx + ":12", "matched", 44) in calls and ("complete", 44, tx + ":12", Decimal("34.99")) in calls)
    finally:
        notify.send, usdtpay.complete = o
    check(f"700: admin To'lovlar — ro'yxat {v_ok}, qo'lda tarif {g_ok}, biriktirish {l_ok}", v_ok and g_ok and l_ok)


async def color_palette_everywhere():
    """701: hamma rang tanlash joyi — bitta palitra oynasi (cpBtn); tizim rang tanlagichi faqat palitradagi «+» da."""
    import re
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "webapp.html"), encoding="utf-8").read()
    n = len(re.findall(r'type="color"', src))
    check(f"701: rang tanlash hamma joyda palitra orqali (type=color: {n}, PAL qatorlari yo'q)",
          n == 1 and 'data-cpc' in src and "class=\"idp\"" not in src and 'class="cpk"' not in src)


async def df_reject_text():
    """702: Dip Funded rad kodlari ilova tilida; noma'lum/parametrli kod — Dip Funded matni."""
    import dfapp
    a = dfapp.df_err_text("limit_level", "The buy limit price must be below the current price.", "uz")
    b = dfapp.df_err_text("symbol", "This pair cannot be traded.", "ru")
    c = dfapp.df_err_text("insufficient", "Not enough cash: 12.00", "uz")
    check("702: Dip Funded rad javobi o'zbekcha/ruscha, parametrli kod o'zgarmaydi",
          "past bo'lishi kerak" in a and "нельзя торговать" in b and c == "Not enough cash: 12.00")


async def bpay_merchant():
    """704: Binance Pay — so'rov imzosi, webhook RSA imzosi (to'g'ri/buzilgan), «DF…» buyurtmasiga tegmaydi, faqat adminga (LIVE yo'q)."""
    import base64, hashlib, hmac, json as _j, bpay, config
    from decimal import Decimal
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    from cryptography.hazmat.primitives import hashes
    s_ok = bpay.sign("1", "n", "{}", "k") == hmac.new(b"k", b"1\nn\n{}\n", hashlib.sha512).hexdigest().upper()
    pk = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    o = (bpay.public_key, bpay._key, bpay._secret, bpay.mark_paid, db.bpay_invoice_by_trade, config.ADMIN_IDS, os.environ.get("BINANCE_PAY_LIVE"))
    async def fpk(serial): return pk.public_key() if serial == "S1" else None
    paid = []
    async def fmark(inv, amount, cur, ref): paid.append((inv["id"], amount, cur)); return True
    async def fby(trade): return {"id": 9, "paid_at": None, "amount": Decimal("14.99"), "claim_tx": trade} if trade == "TC9T1" else None
    bpay.public_key, bpay._key, bpay._secret, bpay.mark_paid, db.bpay_invoice_by_trade = fpk, (lambda: "K"), (lambda: "S"), fmark, fby
    config.ADMIN_IDS = [900]; os.environ.pop("BINANCE_PAY_LIVE", None)
    def hook(trade, fee="14.99", tamper=False):
        body = _j.dumps({"bizType": "PAY", "bizStatus": "PAY_SUCCESS",
                         "data": _j.dumps({"merchantTradeNo": trade, "totalFee": fee, "currency": "USDT", "transactionId": "X"})}).encode()
        sig = base64.b64encode(pk.sign(b"1\nn\n" + body + b"\n", padding.PKCS1v15(), hashes.SHA256())).decode()
        return {"BinancePay-Timestamp": "1", "BinancePay-Nonce": "n", "BinancePay-Certificate-SN": "S1", "BinancePay-Signature": sig}, body + (b" " if tamper else b"")
    try:
        h, b = hook("TC9T1"); r1 = await bpay.webhook(h, b)
        h, b = hook("TC9T1", tamper=True); r2 = await bpay.webhook(h, b)
        h, b = hook("DF55T1"); r3 = await bpay.webhook(h, b)
        av = (bpay.available(900), bpay.available(5))
    finally:
        bpay.public_key, bpay._key, bpay._secret, bpay.mark_paid, db.bpay_invoice_by_trade, config.ADMIN_IDS = o[:6]
        if o[6] is not None:
            os.environ["BINANCE_PAY_LIVE"] = o[6]
    # 705: admin sinovi (plan test, 1 USDT) — hisob to'langan, Pro berilmaydi, adminga xabar
    import notify as _nt
    calls5 = []
    o5 = (db.pro_pay, db.usdt_invoice_update, _nt.send, db.get_user_lang)
    async def fpp(*a): calls5.append("pro_pay"); return None
    async def fupd(iid, **kw): calls5.append(("upd", iid, kw.get("status")))
    async def fsend(uid, m, lang, path="/app"): calls5.append(("msg", uid, "test" in m)); return True
    async def flang(uid): return "uz"
    db.pro_pay, db.usdt_invoice_update, _nt.send, db.get_user_lang = fpp, fupd, fsend, flang
    try:
        ok5 = await bpay.mark_paid({"id": 3, "plan": "test", "amount": Decimal("1.00"), "user_id": 900, "claim_tx": "TC3T1"},
                                   Decimal("1.00"), "USDT", "bpay:X")
    finally:
        db.pro_pay, db.usdt_invoice_update, _nt.send, db.get_user_lang = o5
    check(f"705: Binance Pay test (1 USDT) — Pro berilmaydi, hisob to'langan, adminga xabar ({calls5})",
          ok5 and "pro_pay" not in calls5 and ("upd", 3, "paid") in calls5 and ("msg", 900, True) in calls5 and bpay.plan_name("test") == "Binance Pay test")
    check(f"704: Binance Pay — imzo {s_ok}, webhook {r1[0]}/{r2[0]}/{r3[0]}, to'lov {paid}, ko'rinish {av}",
          s_ok and r1[0] == 200 and r2[0] == 401 and r3 == (200, {"returnCode": "SUCCESS", "returnMessage": None})
          and paid == [(9, Decimal("14.99"), "USDT")] and av == (True, False) and bpay.invoice_id_of("TC12T3") == 12)


async def bpay_via_relay():
    """705: Binance Pay so'rovi relay orqali (web AQShda — Binance rad etadi): imzolangan sarlavhalar va token uzatiladi;
    relay faqat /binancepay/openapi/ yo'llarini o'tkazadi; xato xabarida Binance «msg» ham ko'rinadi."""
    import json as _j, bpay, cexrelay
    from aiohttp import web as W
    from aiohttp.test_utils import TestServer, TestClient
    got = []
    async def fake(req):
        d = await req.json(); got.append((req.headers.get("X-Relay-Token"), d["path"], sorted(d["h"]), d["body"]))
        if d["path"].endswith("bad"):
            return W.json_response({"status": 451, "text": _j.dumps({"code": 0, "msg": "Service unavailable from a restricted location"})})
        return W.json_response({"status": 200, "text": _j.dumps({"status": "SUCCESS", "code": "000000", "data": [1, 2]})})
    app = W.Application(); app.router.add_post("/bpay", fake)
    srv = TestServer(app); await srv.start_server()
    o = (os.environ.get("CEX_RELAY_URL"), os.environ.get("RELAY_TOKEN"), bpay._key, bpay._secret)
    os.environ["CEX_RELAY_URL"] = str(srv.make_url("")).rstrip("/"); os.environ["RELAY_TOKEN"] = "tok"
    bpay._key, bpay._secret = (lambda: "K"), (lambda: "S")
    try:
        d = await bpay.call("/binancepay/openapi/certificates-new", {})
        try:
            await bpay.call("/binancepay/openapi/bad", {}); err = ""
        except RuntimeError as e:
            err = str(e)
    finally:
        await srv.close()
        for k, v in (("CEX_RELAY_URL", o[0]), ("RELAY_TOKEN", o[1])):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        bpay._key, bpay._secret = o[2], o[3]
    rapp = W.Application(); rapp.router.add_post("/bpay", cexrelay.bpay_fwd)
    c = TestClient(TestServer(rapp)); await c.start_server()
    try:
        os.environ["RELAY_OPEN"] = "1"
        r1 = await c.post("/bpay", json={"path": "/api/v3/account", "h": {}, "body": "{}"})
        r2 = await c.post("/bpay", json={"path": "/binancepay/openapi/../x", "h": {}, "body": "{}"})
    finally:
        await c.close()
    hdr = got[0][2] if got else []
    check(f"705: Binance Pay relay orqali — javob {d}, sarlavhalar {hdr}, xato «{err[:60]}», begona yo'l {r1.status}/{r2.status}",
          d == [1, 2] and got[0][0] == "tok" and got[0][1] == "/binancepay/openapi/certificates-new"
          and hdr == ["BinancePay-Certificate-SN", "BinancePay-Nonce", "BinancePay-Signature", "BinancePay-Timestamp", "Content-Type"]
          and "restricted location" in err and "451" in err and r1.status == 400 and r2.status == 400)


async def close_no_sl():
    """707: SL'siz signal (sl=None) — to'liq va qisman yopish yiqilmaydi (avval float(None) → «Mini App amali xato»)."""
    import tracker, types
    sig = {"id": 1, "status": "ACTIVE", "market": "crypto", "symbol": "BTCUSDT", "side": "LONG", "entry": 100.0, "sl": None,
           "sl_initial": None, "filled_pct": 0.0, "realized_pct": 0.0, "tp_hit": 0, "opened_at": None, "last_checked_ms": 0,
           "ambiguous": False, "workspace_id": 7, "rev": 1}
    saved = []
    class P:
        async def last_price(self, sym, fresh=False): return 110.0
    o = (db.get_signal, db.save_progress, tracker.provider)
    async def gs(i): return dict(sig)
    async def sp(i, f): saved.append(f); return True
    db.get_signal, db.save_progress, tracker.provider = gs, sp, (lambda m: P())
    try:
        a = await tracker.close_now(1)
        b = await tracker.partial_close(1, 0.5)
    finally:
        db.get_signal, db.save_progress, tracker.provider = o
    check(f"707: SL'siz signalni yopish — to'liq {a and a.get('status')}, qisman {bool(b)}",
          a and a["status"] == "TP" and b is not None and len(saved) == 2 and all(f["sl"] is None for f in saved))


async def yearly_recap():
    """708: yillik sarxisob — mavsum, hisob, tur, maxfiylik ($ faqat ruxsat bilan), manba tanlash, rasm va sahifa."""
    import json
    from datetime import datetime, timezone
    import recap
    import webapp
    D = lambda m, d, y=2026: datetime(y, m, d, 12, tzinfo=timezone.utc)
    ms = lambda x: int(x.timestamp() * 1000)
    now = D(12, 22)
    check("708: mavsum 15-dekabr – 31-yanvar", [recap.season(x) for x in (D(12, 14), D(12, 15), D(1, 31, 2027), D(2, 1, 2027))] == [None, 2026, 2026, None])
    E = lambda m, d, p, s="BTCUSDT", y=2026: {"sym": s, "t": ms(D(m, d, y)), "pnl": p}
    s = recap.build([E(12, 31, 999, y=2025), E(1, 5, 10), E(1, 6, -4), E(3, 1, 6, "ETHUSDT"), E(1, 1, 999, y=2027)], [(ms(D(3, 2)), -1.0)], 2026, now)
    check(f"708: faqat shu yil, komissiya ayriladi, shamlar uzluksiz ({s['n']}, {s['net']})",
          s["n"] == 3 and s["net"] == 11 and s["months"][0] == [0, 10, 0, 6] and s["months"][1] is None and s["months"][2] == [6, 12, 6, 11]
          and s["bm"] == 0 and s["sym"] == "BTCUSDT" and s["streak"] == 1 and s["type"] == "rookie")
    P = lambda **k: recap.trader_type({"n": 40, "net": 5, "wr": 60, "rr": 1.2, "per_week": 1, "months": [[0, 0, 0, 1], [1, 1, 0, 0]], **k})
    dn = [[0, 0, -9, -9], [-9, -9, -12, -12], [-12, -8, -12, -8], [-8, -5, -8, -5]]
    got = [P(n=0), P(n=4), P(), P(per_week=9), P(wr=40, rr=2.5), P(wr=52), P(months=[[0, 1, 0, 1]] * 4), P(net=-5, months=dn), P(net=-5, per_week=30),
           P(net=-5, rr=.5), P(net=-5, wr=30)]
    check(f"708: treyder turlari ({','.join(got)})", got == ["observer", "rookie", "sniper", "machine", "hunter", "strategist", "marathon", "comeback",
                                                          "adrenaline", "believer", "resilient"] and set(got) == set(recap.TYPES))
    s.update(unit="$", src="cex", joined=10)
    p, q = recap.public(s, "Ali <b>\U0001F680", "uz", False), recap.public(s, "Ali", "uz", True)
    check("708: ochiq nusxada $ faqat ruxsat bilan, shamlar nisbiy, ism tozalangan", p["net"] is None and q["net"] == 11 and p["name"] == "Ali b"
          and all(0 <= v <= 1 for c in p["c"] if c for v in c) and p["best"][1] is None and q["best"][1] == 10
          and "$" not in json.dumps(recap.view(p)["x"]) and "$" in json.dumps(recap.view(q)["x"]))
    v = {lang: recap.view({**p, "lang": lang})["x"]["ch"] for lang in recap.LI}
    check(f"708: 7 ta nomli bo'lim, har birida statistika ({', '.join(c[1] for c in v['uz'])})",
          all([c[0] for c in x] == list(recap.CH) and all(c[2] for c in x[:-1]) for x in v.values()))
    z = recap.build([], [], 2026, now)
    z.update(unit="$", src="paper", joined=10)
    check("708: savdosi yo'q odam — bo'sh bo'limlar o'rniga qisqa rolik", [c[0] for c in recap.view(recap.public(z, "", "uz", False))["x"]["ch"]] == ["in", "typ"])
    # 728: PDF — har manbaga 2 sahifa, savdosizga 1; hammaga faqat tugmadan keyin, har odamga bir marta
    import recap_pdf
    s.update(name="Ali", srcs=["binance"], ex="Binance", costs=True)
    z.update(name="Ali", srcs=[], costs=False)
    pg_ = lambda b: b.count(b"/Type /Page\n") or b.count(b"/Type /Page ")
    got = [pg_(recap_pdf.pdf(a, la)) for a, la in (([s, s], "uz"), ([s], "ru"), ([z], "en"))]
    check(f"728: PDF sahifalari {got}", got == [4, 2, 1])
    S_, calls, names = {}, [], ("get_setting", "set_setting", "setting_claim", "setting_users", "broadcast_targets", "get_user_lang")
    old, os1, os2 = {n: getattr(db, n) for n in names}, webapp._recap_stats, webapp._recap_pdf_send
    async def claim(k): return S_.setdefault(k, "1") == "1" and not calls.append(("claim", k))
    async def users(pf): return [int(k[len(pf):]) for k in S_ if k.startswith(pf)]
    async def targets(): return [1, 2, 3, 4, 5]
    async def val(x=None): return x
    async def stats_(u, y):
        b = {1: s, 2: z, 3: {**z, "src": "cex"}, 4: s, 5: s}[u]
        return {**b, "all": {"k": b}, "alts": [["k", b["n"]]] if b["n"] else [], "miss": u == 4}
    async def send_(u, b, la, y): calls.append(("send", u)); return "sent"
    try:
        db.get_setting, db.setting_claim, db.setting_users, db.broadcast_targets, db.get_user_lang = (lambda k: val(S_.get(k))), claim, users, targets, (lambda u: val())
        webapp._recap_stats, webapp._recap_pdf_send = stats_, send_
        S_["yrpdf:2026:5"] = "1"
        c1 = await webapp.recap_pdf_run(2026, 2, 0)
        c2 = await webapp.recap_pdf_run(2026, 1, 0)
    finally:
        for n, f_ in old.items():
            setattr(db, n, f_)
        webapp._recap_stats, webapp._recap_pdf_send = os1, os2
    check(f"728: bir marta, belgi yuborishdan oldin; topilmagan birja va olinmagan prop hisob haqida yolg'on yozilmaydi ({c1}, {c2})",
          calls == [("claim", "yrpdf:2026:1"), ("send", 1), ("claim", "yrpdf:2026:2"), ("send", 2)] and (c1["sent"], c1["skip"], c1["later"], c2["sent"]) == (2, 1, 1, 0))
    G = json.load(open(os.path.join(os.path.dirname(recap.__file__), "static/recap3d/glyphs.json"), encoding="utf-8"))
    miss = {ch for a in ([x for ty in recap.TYPES.values() for x in ty[0]], [x for ty in recap.WT.values() for y in ty[:2] for x in y], *recap.MON, *recap.WD) for w in a for ch in w} - set(G)
    check(f"708: 3D harflar to'liq (yetishmaydi: {miss or '-'})", not miss)
    from PIL import Image
    import io
    ok = True
    for i, ty in enumerate(recap.TYPES):
        im = Image.open(io.BytesIO(recap.story({**p, "lang": list(recap.LI)[i % 3], "type": ty, "n": 0 if ty == "observer" else 9})))
        ok = ok and im.size == (1080, 1920)
    check("708: Stories rasmi 1080x1920, barcha tur va tillar", ok)
    h = recap.page({**p, "name": 'x"><script>'}, "yr0", 1, "https://t.test", "b")
    check("708: ochiq sahifa: havola, og:image, HTML ekranlangan", "startapp=recap" in h and "https://t.test/y/yr0.jpg?v=1" in h and "/r3/recap3d.js?v=" in h and h.count("<script") == 2)
    # 713: 3-yanvar 00:00 Toshkentdan faqat kartalar; videolar diskdan o'chadi, rasm qoladi; katta ko'rsatish odamga bir marta
    U = lambda m, d, h, y=2027: datetime(y, m, d, h, tzinfo=timezone.utc)
    gate = [recap.cards_only(x) for x in (U(12, 31, 23, 2026), U(1, 2, 18), U(1, 2, 19), U(1, 20, 5))]
    import tempfile
    od_, webapp._RF_DIR = webapp._RF_DIR, tempfile.mkdtemp()
    try:
        for n in ("a.mp4", "b.jpg", "yarim"):
            open(os.path.join(webapp._RF_DIR, n), "w").close()
        nw = datetime.fromtimestamp(time.time(), timezone.utc)
        k0 = webapp.recap_sweep(nw)
        oc, recap.cards_only = recap.cards_only, lambda x: True
        try:
            webapp.recap_sweep(nw)
        finally:
            recap.cards_only = oc
        kept = os.listdir(webapp._RF_DIR)
    finally:
        webapp._RF_DIR = od_
    pg = recap.page(p, "yr0", 1, "", "b", True)
    check(f"713: 3-yanvardan faqat kartalar ({gate}), qolgan fayl {kept}", gate == [False, False, True, True] and k0 == 0 and kept == ["b.jpg"] and "calm:true||" in pg and "calm:false||" in recap.page(p, "yr0", 1, "", "b"))
    st_, ogs = {}, db.get_setting
    async def gs(k): return st_.get(k)
    db.get_setting, os_, oc = gs, recap.season, recap.cards_only
    try:
        recap.season, recap.cards_only = (lambda n: 2026), (lambda n: False)
        a1 = await webapp._recap_show(5)
        st_["yrseen:2026:5"] = "1"
        a2 = await webapp._recap_show(5), await webapp._recap_show(6)
        recap.cards_only = lambda n: True
        a3 = await webapp._recap_show(6)
    finally:
        db.get_setting, recap.season, recap.cards_only = ogs, os_, oc
    check("713: katta ko'rsatish — bir marta, 3-yanvardan keyin yo'q", (a1, a2, a3) == (True, (False, True), False))
    # Vaqtinchalik fayl: imzosiz rad, faqat MP4/JPEG, hajm chegarasi (yarim fayl qolmaydi), https havoladan yuklab olinadi
    from aiohttp import web as aw
    from aiohttp.test_utils import TestClient, TestServer
    ov = webapp.VERIFY
    webapp.VERIFY = lambda x: 5 if x == "ok ў" else None
    app = aw.Application()
    app.add_routes([x for x in webapp.routes() if "/rf/" in x.path or "/recapfile" in x.path or "/recapaac" in x.path or "/r3/" in x.path])
    try:
        async with TestClient(TestServer(app)) as c:
            H = {"X-Init": "ok%20%D1%9E"}
            mp4 = b"\0\0\0\x20ftypisom" + b"x" * 5_000_000
            async def go(m, u, **k):
                async with c.request(m, u, **k) as x:
                    return x.status, x.headers, await x.read()
            om, webapp._RF_MAX = webapp._RF_MAX, 6_000_000
            nup = [0]
            async def up(data, h, lose=()):                      # 720: bo'laklab yuborish; lose — javobi yo'qolgan bo'laklar (qayta yuboriladi)
                nup[0] += 1
                off, i, h = 0, 0, {**h, "X-Up": f"testup{nup[0]:04d}", "X-Len": str(len(data))}
                while True:
                    c, _, b = await go("POST", "/api/app/recapfile", data=data[off:off + 2_000_000], headers={**h, "X-Off": str(off)})
                    i += 1
                    if i in lose:
                        continue
                    q = json.loads(b) if c == 200 else {}
                    if c != 200 or q.get("ok"):
                        return c, i, q
                    off = q["have"]
            st = [(await up(b, h2))[0] for b, h2 in ((mp4[:900], {}), (b"<html>" * 9, H), (mp4 + b"x" * 3_000_000, H))]
            webapp._RF_MAX = om
            left = [f for f in os.listdir(webapp._RF_DIR) if "." not in f and "testup" in f]
            j = (await up(mp4, H))[2]
            # 719: rolik tovushi serverda yig'iladi (hodisalar → ADTS); 718: fayl bot chatiga hujjat — hajm va hisob chegarasi bilan
            import httpx
            Q = lambda *q, ln=1: json.dumps({"len": ln, "cues": q})
            ac = [await go("POST", "/api/app/recapaac", data=b, headers=h2) for b, h2 in (
                (Q([.2, .1, 2.6, -9, 1, -.5]), H), ("{}", {}), ("", H), (Q([.2, .1, 2.6, -9, 0, 0]), H), (Q([.2, .1, float("nan"), -9, 1, 0]), H), (Q(ln=90), H))]
            fr, a, k = 0, ac[0][2], 0
            while k + 7 < len(a) and a[k] == 255:
                k += (a[k + 3] & 3) << 11 | a[k + 4] << 3 | a[k + 5] >> 5
                fr += 1
            docs, op = [], httpx.AsyncClient.post
            async def fake(self, u, **q):
                docs.append((u.rsplit("/", 1)[1], q["data"], q["files"]["document"][0], len(q["files"]["document"][1].read())))
                return httpx.Response(200, json={"ok": len(docs) < 2, "description": "blocked"})
            httpx.AsyncClient.post = fake
            try:
                X = {**H, "X-Send": "1"}
                r1 = await up(mp4, X, lose=(1, 3, 4))          # javob yo'qoldi: birinchi va oxirgi bo'lak (ikki marta) — fayl baribir bir marta yuboriladi
                sd = [r1[2], (await up(mp4, X))[2]]
                sd.append(await webapp._recap_doc(webapp._EXT0 + 1, __file__, "x"))
            finally:
                httpx.AsyncClient.post = op
            check(f"718: AAC {[x[0] for x in ac]}, {fr} kadr; hujjat {docs[0][:3]}, {[x['sent'] for x in sd[:2]]}", [x[0] for x in ac] == [200, 403, 400, 400, 400, 400] and 46 <= fr <= 50 and k == len(a)
                  and docs[0] == ("sendDocument", {"chat_id": "5", "disable_content_type_detection": "true"}, "trade-controller-recap.mp4", len(mp4)) and sd[0]["sent"] and not sd[1]["sent"] and sd[1]["url"] and sd[2] is False and len(docs) == 2 and r1[1] > 4)
            gs, gh, body = await go("GET", "/rf/" + j["url"].split("/rf/")[1])
            s3 = [(await go("GET", "/r3/" + n))[0] for n in ("recap3d.js", "three-0.170.0.min.js", "glyphs.json", "unbounded.woff2", "LICENSE-three", "..%2F..%2Fconfig.py")]
    finally:
        webapp.VERIFY = ov
    check(f"708: video fayli {st}, {gs} {gh['Content-Type']}, statik {s3}", st == [403, 400, 413] and not left and gs == 200 and body == mp4
          and gh["Content-Type"] == "video/mp4" and "attachment" in gh["Content-Disposition"] and s3 == [200, 200, 200, 200, 404, 404])
    # Manba: eng ko'p savdoli bitta joy; real savdo bo'lsa simulyator olinmaydi
    async def ret(v): return v
    names = ("cex_list", "cex_tr_rows", "recap_signals", "recap_paper", "get_user", "get_setting", "get_personal_workspace", "get_workspace")
    old, od = {n: getattr(db, n) for n in names}, webapp._df_direct
    inc = lambda d, a, ref: {"kind": "inc", "typ": "REALIZED_PNL", "sym": "BTCUSDT", "t": d, "amt": a, "qty": None, "quote": None, "ref": ref}
    J = [{"symbol": "SOLUSDT", "closed_at": D(5, i + 1), "pnl": 2.0, "r_multiple": 1.5} for i in range(3)]
    asked, oSS = [], db.set_setting
    try:
        webapp._df_direct = lambda: False
        db.cex_list = lambda uid: ret([{"exchange": "binance"}])
        db.cex_tr_rows = lambda uid, ex: ret([inc(D(2, 1), 5.0, "1"), inc(D(2, 2), 5.0, "2"), {**inc(D(2, 2), -1.0, "2"), "typ": "COMMISSION"}, inc(D(1, 1, 2027), 5.0, "3")])
        db.get_personal_workspace = lambda uid: ret({"id": 1, "name": "J"})
        db.recap_signals = lambda wid, *a: (asked.append(wid), ret(J))[1]
        db.recap_paper = lambda *a: ret([{"sym": "X", "at": D(6, 1), "pnl": 1.0}])
        db.get_user = lambda uid: ret({"first_name": "Ali", "first_seen": D(1, 1)})
        db.get_setting = lambda k: ret(None)
        a = await webapp._recap_stats(1, 2026)
        db.recap_signals = lambda *x: ret(J[:1])
        b = await webapp._recap_stats(1, 2026)
        # 717: ikki birja qo'shilmaydi — har biri alohida (natija, komissiya, nom, havola kaliti)
        db.cex_list = lambda uid: ret([{"exchange": "binance"}, {"exchange": "bybit"}, {"exchange": "mexc"}])
        ob = db.cex_tr_rows
        db.cex_tr_rows = lambda uid, ex: ob(uid, ex) if ex == "binance" else ret([inc(D(3, i), -2.0, str(i)) for i in range(1, 6)] if ex == "bybit" else [])
        e = await webapp._recap_stats(1, 2026)
        bv = recap.view(recap.public(e["all"]["binance"], "Ali", "uz", False))
        keys, oB, oP, oS, oA = [], webapp._body, db.__dict__.get("chart_share_put"), recap.season, webapp._act_allowed
        try:
            recap.season, webapp._act_allowed, db.set_setting = (lambda n: 2026), (lambda u: True), (lambda *a: ret(None))
            db.chart_share_put = lambda k, *a: (keys.append(k), ret(None))[1]
            webapp._RECAP_C.clear(); js = []
            for q in ({"ex": "binance"}, {"ex": "bybit"}, {}, {"ex": "bybit", "op": "share"}, {"ex": "binance", "op": "share"}, {"op": "share"}, {"ex": "okx"}):
                webapp._body = lambda r, q=q: ret((q, 1))
                js.append(json.loads((await webapp.api_recap(type("R", (), {"host": "x"})())).text))
        finally:
            webapp._body, db.chart_share_put, recap.season, webapp._act_allowed = oB, oP, oS, oA
            db.set_setting = oSS
            webapp._RECAP_C.clear()
        check(f"717: har birja alohida — {e['alts']}, {[j.get('key') for j in js]}, salom «{bv['x']['hello']}»",
              e["alts"] == [["bybit", 5], ["binance", 2], ["journal", 1]] and e["key"] == "bybit" and e["net"] == -10 and not e["costs"]
              and e["all"]["binance"]["net"] == 9 and e["all"]["binance"]["costs"] and e["all"]["mexc"]["n"] == 0 and bv["x"]["hello"].endswith(" · Binance")
              and [j.get("key") for j in js[:3]] == ["binance", "bybit", "bybit"] and len(set(keys)) == 3 and not js[6]["ok"])
        db.cex_tr_rows = ob
        db.recap_signals, db.cex_list = (lambda *x: ret([])), (lambda uid: ret([]))
        c = await webapp._recap_stats(1, 2026)
        only = asked == [1]                                  # 712: shaxsiy yil — faqat shaxsiy jurnal
        db.recap_signals = lambda wid, *a: ret(J)
        W = {"id": 7, "type": "group", "owner_id": 1, "name": "Delta", "is_channel": True, "member_count": 1200, "created_at": D(1, 1), "username": "delta", "public": True, "public_approved": True, "join_mode": None}
        import paymembers
        oj, paymembers.join_url = paymembers.join_url, lambda x: "https://t.me/delta"
        try:
            g = {k: recap.view(recap.public(await webapp._recap_ws({**W, "is_channel": k == "channel"}, 2026), "Delta", "uz", False)) for k in ("group", "channel")}
        finally:
            paymembers.join_url = oj
    finally:
        webapp._df_direct = od
        for n, f in old.items():
            setattr(db, n, f)
    txt = {k: json.dumps(v["x"], ensure_ascii=False) for k, v in g.items()}
    check(f"712: shaxsiy yilga guruh signallari qo'shilmaydi; guruh «{g['group']['x']['ch'][-1][1]}», kanal «{g['channel']['x']['ch'][-1][1]}»", only
          and "Qanday guruh" in txt["group"] and "A'zolar" in txt["group"] and "Qanday kanal" in txt["channel"] and "Obunachilar" in txt["channel"] and "+1.50R" in txt["group"]
          and all("Signal" in x and "treyder" not in x.lower() for x in txt.values()) and g["group"]["x"]["type"] != "" and g["channel"]["join"] == "https://t.me/delta")
    check("712: guruh/kanal matnlari barcha tur va tillarda", set(recap.WT) == set(recap.TYPES) and all(len(q) == 3 and all(q) for v in recap.WT.values() for q in v))
    h = recap.page(recap.public({**z, "kind": "channel", "join": "https://t.me/delta", "unit": "%", "src": "journal"}, "Delta", "uz", False), "yr0", 1, "https://t.test", "b")
    check("712: kanal ochiq sahifasi obuna havolasiga olib boradi", 'href="https://t.me/delta"' in h and "Kanalga obuna" in h)
    check(f"708: manba — {a['src']}/{b['src']}/{c['src']}, birja natijasi {b['net']}", (a["src"], a["unit"], a["n"]) == ("journal", "%", 3)
          and (b["src"], b["n"], b["net"], b["srcs"]) == ("cex", 2, 9, ["binance"]) and c["src"] == "paper")


async def voice_events():
    """715: ovozli xabarlar — navbat, tez aylanish, TP/SL/limit/alert/jurnal/simulyator."""
    import notify
    import webapp
    from decimal import Decimal as Dc
    for d in (notify.EV, notify.LIVE, notify.EV_WAIT, notify.STATE, notify.SIG_SEEN, notify._LK):
        d.clear()
    notify.ev_push(1, "tp", "BTCUSDT")
    a = await notify.ev_wait(1, 0)
    check("715: ilova yopiq bo'lsa yig'ilmaydi, ulanishda eskilar o'qilmaydi", not notify.EV and a["ev"] == [] and a["now"] > 0)
    w = asyncio.create_task(notify.ev_wait(1, a["now"], 5))
    w2 = asyncio.create_task(notify.ev_wait(1, a["now"], 5))
    await asyncio.sleep(0.02)
    t0 = time.monotonic()
    notify.ev_push(1, "filled", "ETHUSDT", "Binance", "1500")
    b, b2 = await w, await w2
    c = await notify.ev_wait(1, b["now"], 0.05)
    check("715: kutayotgan ilovalar (ikki qurilma) darhol oladi, bir hodisa bir marta", time.monotonic() - t0 < 1 and [e["k"] for e in b["ev"]] == ["filled"] == [e["k"] for e in b2["ev"]] and c["ev"] == [])
    v = notify.voice
    check("715: ovoz turlari", [v(("closed", {"sym": "A", "upnl": 5, "why": x}))[0] for x in ("tp", "sl", "")] == ["tp", "sl", "closed"] and v(("filled", {"sym": "A", "price": 2}))[0] == "filled" and v(("opened", {})) is None)
    # Binance oqimi: pozitsiya yopilgan, TP order hali ro'yxatda — 1.2 s dan keyin qayta o'qilib «tp» deyiladi (REST yo'q)
    P = {"sym": "BTCUSDT", "side": "long", "qty": 1, "entry": 100, "mark": 110, "upnl": 10}
    T = {"id": 5, "sym": "BTCUSDT", "side": "sell", "type": "take_profit_market", "trigger": 110}
    seq, calls = [{"ok": True, "pos": [P], "ord": [T], "assets": []}, {"ok": True, "pos": [], "ord": [T]}, {"ok": True, "pos": [], "ord": []}, {"ok": False}], []
    async def cx(op, ex, k, extra=None):
        calls.append(op)
        return seq.pop(0) if op == "ustate" else []
    o = (webapp._cx_call, webapp._cex_keys, db.get_setting, asyncio.sleep, notify.send)
    async def gs(k): return "1"                       # Telegram xabarlari o'chirilgan — ovoz baribir ishlaydi
    async def nosleep(x): await o[3](0)
    try:
        webapp._cx_call, webapp._cex_keys, db.get_setting, asyncio.sleep = cx, (lambda r: {}), gs, nosleep
        R = {"user_id": 1, "exchange": "binance"}
        for _ in range(3):
            await notify._cex_tick(R, True)
    finally:
        webapp._cx_call, webapp._cex_keys, db.get_setting, asyncio.sleep, notify.send = o
    got = [(e["k"], e["v"]) for e in notify.EV[1]][1:]
    check(f"715: Binance TP {got}, so'rovlar {calls}", got == [("tp", "+$10.00")] and calls.count("snapshot") == 0)
    # jurnal: qo'lda yopilgan (narx darajaga mos emas) — «closed»; birinchi qarashdagi eskilar aytilmaydi
    S = lambda i, st, ex, **k: {"id": i, "owner_id": 1, "name": "J", "symbol": "SOLUSDT", "status": st, "exit_price": ex and Dc(str(ex)), "sl": Dc("90"), "tps": [Dc("110"), Dc("120")],
                                "liquidated": False, "pnl": Dc("4"), "closed": ex is not None, "opened": None, "tp_fills": 0, **k}
    rows = [S(1, "TP", 120)]
    async def rec(u): return rows
    o = db.signals_recent
    try:
        db.signals_recent = rec
        await notify._sig_tick([1])
        n0 = len(notify.EV[1])
        rows += [S(2, "TP", 104), S(3, "SL", 90), S(4, "TP", 120), S(5, "ACTIVE", None, opened=True), S(6, "ACTIVE", None, tp_fills=1), S(7, "SL", 80, liquidated=True)]
        await notify._sig_tick([1])
        await notify._sig_tick([1])
    finally:
        db.signals_recent = o
    ks = [e["k"] for e in notify.EV[1][n0:]]
    check(f"715: jurnal {ks}", ks == ["closed", "sl", "tp", "filled", "tp", "liq"])
    # simulyator: ikki parallel tekshiruv — bitta bajarilish
    st = {"ord": [{"id": 1, "sym": "XUSDT", "side": "long", "price": 10}], "pos": []}
    async def rowsf(u): await asyncio.sleep(0); return list(st["pos"]), list(st["ord"]), []
    async def fill(u, i): await asyncio.sleep(0); st["ord"].clear(); st["pos"].append({"id": 9, "sym": "XUSDT", "side": "long", "entry": 10, "lev": 2, "tp": 9.5, "sl": None})
    async def close(u, i, p, f, w): st["pos"].clear(); return 7.0
    o = (db.paper_rows, db.paper_fill, db.paper_close)
    n0 = len(notify.EV[1])
    try:
        db.paper_rows, db.paper_fill, db.paper_close = rowsf, fill, close
        await asyncio.gather(webapp.paper_check(1, {"XUSDT": 9.9}), webapp.paper_check(1, {"XUSDT": 9.9}))
    finally:
        db.paper_rows, db.paper_fill, db.paper_close = o
    ks = [e["k"] for e in notify.EV[1][n0:]]
    check(f"715: simulyator {ks}", ks == ["filled", "tp"])
    js = open(os.path.join(os.path.dirname(webapp.__file__), "static/voice/ev.js"), encoding="utf-8").read()
    M = json.loads(__import__("re").search(r"var M=(.*?);", js).group(1))
    vd = os.path.join(os.path.dirname(webapp.__file__), "static/voice")
    check("715: har til/ovozda har hodisa yozuvi va fayli bor", set(M) == {"uz-m", "uz-f", "en-m", "en-f"} | {f"en-{i}" for i in range(1, 7)} and all(
        set(v) == {"filled", "tp", "sl", "closed", "alert", "liq"} and os.path.getsize(f"{vd}/ev-{k}.mp3") > 50_000 for k, v in M.items()))
    for d in (notify.EV, notify.LIVE, notify.EV_WAIT, notify.STATE, notify.SIG_SEEN):
        d.clear()


async def wall_switch():
    """724: devor xabarlari — sukut bo'yicha o'chiq; faqat bosh o'chirgich yoki coin belgisini qo'lda yoqish ochadi; tanaffusdan keyin soxta hodisa yo'q."""
    st, subs, req = {}, {}, {}

    async def body(_r): return dict(req), 7
    async def ws(u, s, m): subs[s] = m
    async def wd(u, s): subs.pop(s, None)
    async def wl(u): return [{"sym": s, "min_usd": m} for s, m in subs.items()]
    async def gs(k): return st.get(k)
    async def ss(k, v): st[k] = v
    o = (webapp._body, db.wall_alert_set, db.wall_alert_del, db.wall_alert_list, db.get_setting, db.set_setting)
    webapp._body, db.wall_alert_set, db.wall_alert_del, db.wall_alert_list, db.get_setting, db.set_setting = body, ws, wd, wl, gs, ss

    async def call(**k):
        req.clear(); req.update(k)
        return json.loads((await webapp.api_wallalert(None)).body)
    try:
        a = await call(op="set", sym="BTCUSDT", min=0, on=0)      # grafik ochilishidagi avtomatik obuna
        b = await call(op="on", on=True)
        c = await call(op="on", on=False)
        d = await call(op="set", sym="ETHUSDT", min=0, on=1)
        e = await call(op="del", sym="ETHUSDT")
    finally:
        webapp._body, db.wall_alert_set, db.wall_alert_del, db.wall_alert_list, db.get_setting, db.set_setting = o
    check("724: devor xabarlari sukut bo'yicha o'chiq, o'chirgich yoqadi/o'chiradi, coinlar saqlanadi",
          [x["on"] for x in (a, b, c, d, e)] == [False, True, False, True, True] and len(c["a"]) == 1 and st == {"wall_on:7": "1"})

    def snap(ts, wall): return {"step": 1.0, "S": [(ts, 990, [1.0] * 10 + ([500.0] if wall else [1.0]) + [1.0] * 9, 1000.0)]}
    webapp._WS.pop("T", None)
    for i in range(4):
        webapp._wall_scan("T", snap(i * 60_000, True), 100)
    old = dict(webapp._WS["T"], w={k: list(v) for k, v in webapp._WS["T"]["w"].items()}, near=set())
    live = webapp._wall_scan("T", snap(240_000, False), 100)
    webapp._WS["T"] = old
    gap = webapp._wall_scan("T", snap(5_000_000, False), 100)
    check("724: tanaffusdan keyin eski devor «olib tashlandi» deb yozilmaydi", len(live) == 1 and gap == [])


async def bn_hold_stop():
    """726: hisob so'rovi 429/418 olsa — keyingi o'qishlar yuborilmaydi, order yuboriladi, ochiq so'rovlar ham to'xtaydi."""
    import httpx
    import cexrelay
    sent, resp = [], {}
    k = {"key": "k", "secret": "s"}

    class H:
        async def request(self, m, url, headers=None, content=None):
            sent.append((m, url.split("?")[0]))
            return httpx.Response(resp["st"], json=resp["js"], headers=resp.get("h") or {})

    async def rd(path="/fapi/v2/positionRisk", base=None):
        try:
            await cex._bn(k, base or cex.FAPI, path)
            return "ok"
        except cex.ApiErr as e:
            return e.code
    o, b0 = cex._http, {x: dict(v) for x, v in cexrelay._BN.items()}
    cex._http = H()
    try:
        resp.update(st=429, js={"code": -1015, "msg": "Too many new orders"})
        await rd(); await rd()
        check("726: -1015 (bitta hisob order limiti) hammani to'xtatmaydi", len(sent) == 2)
        sent.clear()
        resp.update(st=418, js={"code": -1003, "msg": "banned until 1"}, h={"retry-after": "900"})
        check("726: birinchi so'rov", await rd() == "api" and len(sent) == 1)
        check("726: blok ichida so'rov yuborilmaydi", await rd() == "api" and len(sent) == 1)
        check("726: ochiq so'rovlar ham to'xtaydi", 800 < cexrelay._BN["fut"]["until"] - time.time() <= 901)
        resp.update(st=200, js={"orderId": 1}, h={})
        await cex._bn_send(k, cex.FAPI, "/fapi/v1/order", "DELETE", {})
        check("726: order bekor qilish to'xtatilmaydi", sent[-1][0] == "DELETE")
        check("726: fyuchers bloki spotni to'xtatmaydi", await rd("/api/v3/account", "https://api.binance.com") == "ok")
        cex._BN_HOLD["fut"] = 0.0
        check("726: muddat tugagach tiklanadi", await rd() == "ok")

        class C:
            async def get(self, url, params=None): return httpx.Response(429, json={}, headers={"retry-after": "30"})
        cexrelay._BN["fut"]["until"] = 0.0
        try:
            await cexrelay.bn_get(C(), "https://fapi.binance.com/fapi/v1/klines")
            check("726: BnBusy kutilgan", False)
        except cexrelay.BnBusy:
            pass
        n = len(sent)
        check("726: ochiq so'rov 429 olganda hisob so'rovlari ham to'xtaydi", await rd() == "api" and len(sent) == n)
    finally:
        cex._http = o
        cex._BN_HOLD.update(spot=0.0, fut=0.0)
        for x, v in b0.items():
            cexrelay._BN[x].update(v)


async def bn_proxy():
    """727: Binance alohida IP — tanimagan kalit va o'chgan server eski IP'ga qaytadi, order hech qachon ikki marta ketmaydi."""
    import httpx
    k, sent = {"key": "k727", "secret": "s"}, []
    J = httpx.Response
    ok_ = lambda: J(200, json=[])
    deny = lambda: J(401, json={"code": -2015, "msg": "Invalid API-key, IP, or permissions for action."})

    class H:
        def __init__(self, n): self.n, self.f = n, ok_
        async def request(self, m, url, headers=None, content=None):
            sent.append(self.n)
            r = self.f()
            if isinstance(r, Exception): raise r
            return r
    px, old = H("px"), H("old")

    async def go(m="GET", new=ok_, prev=ok_, reset=True):
        sent.clear(); px.f, old.f = new, prev
        if reset: cex._PX_OLD.clear(); cex._PX_DOWN[0] = 0.0
        try:
            await (cex._bn(k, cex.FAPI, "/x") if m == "GET" else cex._bn_send(k, cex.FAPI, "/fapi/v1/order", m, {}))
            e = "ok"
        except cex.ApiErr as x:
            e = x.code
        return e, "+".join(sent)
    o = (cex._http, cex._http_px)
    cex._http, cex._http_px = old, px
    try:
        check("727: odatda faqat yangi IP", await go() == ("ok", "px"))
        check("727: kalitda yangi IP yo'q — eski IP", await go(new=deny) == ("ok", "px+old"))
        check("727: keyingi so'rov to'g'ridan eski IP'dan", await go(new=deny, reset=False) == ("ok", "old"))
        for h in cex._PX_OLD: cex._PX_OLD[h] -= cex._PX_RECHECK + 1
        check("727: order qayta tekshiruvga ishlatilmaydi", await go("POST", reset=False) == ("ok", "old"))
        check("727: foydalanuvchi IP qo'shdi — yangi IP'ga o'tadi", await go(reset=False) == ("ok", "px") and not cex._PX_OLD)
        check("727: buzilgan kalit — auth", await go(new=deny, prev=deny) == ("auth", "px+old"))
        dn = lambda: httpx.ConnectError("x")
        check("727: server o'chiq — order eski IP'dan bir marta", await go("POST", new=dn) == ("ok", "px+old"))
        check("727: server o'chiqligi eslab qolinadi", await go(reset=False) == ("ok", "old"))
        check("727: server o'chiq, kalit faqat yangi IP'da — «kalit buzilgan» emas", await go(new=dn, prev=deny) == ("net", "px+old"))
        to = lambda: httpx.ReadTimeout("x")
        check("727: javobi yo'qolgan order takrorlanmaydi", await go("POST", new=to) == ("net", "px"))
        check("727: javobi yo'qolgan bekor qilish takrorlanmaydi", await go("DELETE", new=to) == ("net", "px"))
        check("727: javobi yo'qolgan o'qish eski IP'dan", await go(new=to) == ("ok", "px+old"))
        check("727: hudud cheklovi — eski IP", await go("POST", new=lambda: J(451, text="restricted location")) == ("ok", "px+old"))
        import cexrelay
        b0 = cexrelay._BN["fut"]["until"]
        r = await go(new=lambda: J(429, json={"code": -1003}, headers={"retry-after": "30"}))
        check("727: yangi IP limiti eski IP va ochiq so'rovlarni to'xtatmaydi",
              r == ("api", "px") and cex._BN_HOLD["fut"] < time.time() and cexrelay._BN["fut"]["until"] == b0)
    finally:
        cex._http, cex._http_px = o
        cex._PX_OLD.clear(); cex._PX_DOWN[0] = 0.0
        for x in cex._BN_HOLD: cex._BN_HOLD[x] = 0.0


async def selfcheck_retry():
    """725: SELFCHECK — bir martalik bo'sh sham xato emas (qayta uriniladi); doimiysi — xato."""
    import logging
    import trprof
    import xex
    real, out, miss = asyncio.sleep, [], {}

    class Cd: close = 100.0
    async def syms(): return {"bn": [["X"], ["CC"] + ["A"] * 200]}
    async def tk(ex, mk): return {"BTC": [100.0], "ETH": [100.0], "CC": [100.0]}
    async def kl(m, p, *a, **k):
        if m == "x:by:p" and p == "ETHUSDT" and miss["n"] > 0:
            miss["n"] -= 1
            return []
        return [Cd()] * 6
    async def tm(): return {"BTC": 1, "ETH": 1}
    async def pf(*a, **k): return {"n": 1, "days": 0, "miss": 0}
    async def slp(_s): await real(0)

    class Hd(logging.Handler):
        def emit(self, r):
            if "YAKUN" in r.getMessage(): out.append(r.getMessage())
    h, lg = Hd(), logging.getLogger("webapp")
    o = (xex.syms, xex.tickers, tracker.klines_any, exchange.ticker_map, webapp.recap_aac, trprof.profile, asyncio.sleep, lg.level)
    xex.syms, xex.tickers, tracker.klines_any, exchange.ticker_map, webapp.recap_aac, trprof.profile, asyncio.sleep = \
        syms, tk, kl, tm, (lambda *a: b"x"), pf, slp
    lg.addHandler(h); lg.setLevel(logging.INFO)
    try:
        for n in (1, 9):
            miss["n"] = n
            b4 = set(webapp._CEX_BG)
            await webapp.self_check()
            await asyncio.wait(set(webapp._CEX_BG) - b4, timeout=10)
    finally:
        xex.syms, xex.tickers, tracker.klines_any, exchange.ticker_map, webapp.recap_aac, trprof.profile, asyncio.sleep = o[:7]
        lg.removeHandler(h); lg.setLevel(o[7])
    check(f"725: SELFCHECK bir martalik uzilishda ok, doimiysida xato ({out})", out == ["SELFCHECK YAKUN: ok", "SELFCHECK YAKUN: xato 1"])


async def df_equity():
    """732: Dip Funded'dagi AQSh aksiyasi shamlari — Dip Funded'dan, birjadan emas; jonli va to'liq javob bir manba."""
    import httpx, types
    import dipfunded
    import webapp
    H, calls, mode = 3_600_000, [], {"s": 200}
    t0 = 1_798_761_600_000                                   # 2027-01-01 00:00 UTC
    def h(r):
        q = dict(r.url.params); calls.append((r.url.path, q["symbol"], q["interval"]))
        if q["symbol"] == "PLUS":
            return httpx.Response(400)
        if mode["s"] != 200:
            return httpx.Response(mode["s"], text="<html>")
        st = {"1h": H, "1d": 24 * H}[q["interval"]]
        return httpx.Response(200, json={"ok": True, "klines": [[t0 + i * st, str(10 + i), str(12 + i), str(9 + i), str(11 + i), "0"] for i in range(4)]})
    old, ob, ok = dipfunded.httpx, webapp._body, webapp.tracker.klines_any
    async def body(r): return r, 1
    async def kl(mk, pair, *a, **k): calls.append(("birja", pair)); return []
    async def get(**b): return json.loads((await webapp.api_dfcandles({"tf": "1h", "df": 1, **b})).text)
    try:
        dipfunded.httpx = types.SimpleNamespace(HTTPError=httpx.HTTPError, AsyncClient=lambda **k: httpx.AsyncClient(transport=httpx.MockTransport(h)))
        webapp._body, webapp.tracker.klines_any = body, kl
        dipfunded._EQ_C.clear()
        a = await get(sym="AALUS")
        lv = await get(sym="AALUS", live=1)
        h2 = await dipfunded.eq_klines("AALUS", "2h")
        wk = await dipfunded.eq_klines("AALUS", "1w")
        mo = await dipfunded.eq_klines("AALUS", "1M")
        bf = await get(sym="AALUS", before=t0)
        n0 = len(calls)
        await get(sym="PLUS"); await get(sym="BTC")
        p = calls[n0:]
        mode["s"] = 503
        dipfunded._EQ_C[("AALUS", "1h", 500)] = (-1e9, a["c"])
        er = await get(sym="AALUS")
    finally:
        dipfunded.httpx, webapp._body, webapp.tracker.klines_any = old, ob, ok
        dipfunded._EQ_C.clear()
    check(f"732: AALUS shamlari Dip Funded'dan ({len(a['c'])} ta, {calls[0]})", len(a["c"]) == 4 and a["src"] == lv["src"] == "df" and lv["c"] == a["c"][-3:] and a["c"][0] == [t0, 10, 12, 9, 11, 0]
          and ("birja", "AALUSUSDT") not in calls and bf["c"] == [] and er["c"] == a["c"])
    check(f"732: TF yig'ish 2h/1w/1M ({h2[0]}, {len(wk)}, {len(mo)})", h2 == [[t0, 10, 13, 9, 12, 0], [t0 + 2 * H, 12, 15, 11, 14, 0]] and [x[0] for x in wk] == [t0 - 96 * H, t0 + 72 * H] and len(mo) == 1 and mo[0][0] == t0)
    check(f"732: aksiya bo'lmagan juftlik oddiy yo'ldan ({p})", p == [("/account/trade/market/klines", "PLUS", "1h"), ("birja", "PLUSUSDT"), ("birja", "BTCUSDT")])


async def eq_alerts():
    """733: Dip Funded aksiyasi va indeks alertlari — to'g'ri manbadan narx, kesib o'tsa bitta xabar; kripto yo'li o'zgarmagan."""
    import types
    import dipfunded, exchange, idx, notify, webapp
    px = {"AALUS": 11.93}
    rows, sent, fired, evs = [], [], [], []
    async def eq(sym, tf, limit=500, age=30): return [[0, 1, 1, 1, px[sym], 0]] if sym in px else None
    async def tmap(*a): return {"BTC": (100.0, 1), "ZEUS": (5.0, 1), "SPX": (0.9, 1)}
    async def last(sym):
        if sym == "BTCUSDT": return 100.0
        raise RuntimeError("yo'q")
    async def ixlast(code): return None            # bozor yopiq
    async def ixkl(*a, **k): return [types.SimpleNamespace(close=6900.0)]
    async def live(): return [r for r in rows if r["id"] not in fired]
    async def fire(i): fired.append(i); return True
    async def setref(i, v): next(r for r in rows if r["id"] == i)["ref"] = v
    async def add(uid, sym, mkt, price, ref, note, lim=0):
        rows.append({"id": len(rows) + 1, "user_id": uid, "sym": sym, "mkt": mkt, "price": price, "ref": ref, "note": note, "fired_at": None}); return len(rows)
    async def lst(uid, sym=None): return [r for r in rows if sym in (None, r["sym"])]
    async def send(uid, msg, *a): sent.append(msg)
    async def lang(uid): return "uz"
    async def pro(uid): return {"on": True}
    async def body(r): return r, 1
    patch = [(dipfunded, "eq_klines", eq), (exchange, "ticker_map", tmap), (webapp.tracker, "provider", lambda m: types.SimpleNamespace(last_price=last)), (idx, "last", ixlast), (idx, "klines", ixkl),
             (notify.db, "alerts_live", live), (notify.db, "alert_fire", fire), (notify.db, "alert_set_ref", setref), (notify.db, "alert_add", add),
             (notify.db, "alert_list", lst), (notify.db, "get_user_lang", lang), (notify, "send", send), (notify, "ev_push", lambda *a: evs.append(a)),
             (webapp, "pro_status", pro), (webapp, "_body", body)]
    old = [(o, n, getattr(o, n)) for o, n, _ in patch]
    async def post(**b): return json.loads((await webapp.api_alerts(b)).text)["a"]
    try:
        for o, n, v in patch: setattr(o, n, v)
        notify._IX_PX.clear()
        a = await post(op="add", sym="AALUSUSDT", mkt="dfs", price=12)
        b = await post(op="add", sym="BTCUSDT", mkt="dfs", price=110)
        z = await post(op="add", sym="ZEUSUSDT", mkt="dfs", price=6)
        s = await post(op="add", sym="SPX", mkt="ix", price=7000)
        rows.append({"id": 5, "user_id": 1, "sym": "AALUSUSDT", "mkt": "crypto", "price": 12.5, "ref": None, "note": None, "fired_at": None})   # eski yozuv
        await notify._alerts_tick()
        quiet = not sent and rows[4]["ref"] == 11.93
        px["AALUS"] = 12.1
        await notify._alerts_tick(); await notify._alerts_tick()
        one = list(sent)
        px["AALUS"] = 12.6
        await notify._alerts_tick()
    finally:
        for o, n, v in old: setattr(o, n, v)
        notify._IX_PX.clear()
    check(f"733: aksiya alerti saqlanishi {a}", a[0]["mkt"] == "dfs" and a[0]["ref"] == 11.93 and a[0]["sym"] == "AALUSUSDT")
    check(f"733: Dip Funded kripto va indeks {b[0]['mkt'], b[0]['ref'], z[0]['mkt'], s}", b[0]["mkt"] == z[0]["mkt"] == "crypto" and b[0]["ref"] == 100 and s[0]["sym"] == "SPX" and s[0]["mkt"] == "ix" and s[0]["ref"] == 6900)
    check(f"733: kesib o'tsa bitta xabar, eski yozuv ham ishlaydi {sent}", quiet and len(one) == 1 and "AALUS<" in one[0] and evs[0][2] == "AALUS" and fired == [1, 5])


async def dfny_post():
    """729: Dip Funded posti — avval adminga, hammaga faqat tugmadan keyin va bir marta, har kimga o'z tilida."""
    import types
    import bot
    S, sent, jobs = {}, [], []
    names = ("get_setting", "set_setting", "setting_claim", "broadcast_targets", "mark_blocked", "app_msg_add")
    app = []
    old, ol, oe, oa = {n: getattr(db, n) for n in names}, bot.user_lang, bot.DFNY_END, bot.config.ADMIN_IDS
    async def get(k): return S.get(k)
    async def put(k, v): S[k] = v
    async def claim(k): return k not in S and not S.update({k: "1"})
    async def targets(): return [1, 2, 3]
    async def lang(u): return {1: "uz", 2: "ru", 3: "en"}.get(u, "uz")
    class B:
        async def send_photo(self, c, ph, caption, reply_markup, **k):
            b = reply_markup.inline_keyboard[0][0]
            sent.append((c, ph if isinstance(ph, str) else "fayl", caption.split("\n")[0][-8:], b.text, b.url))
            return types.SimpleNamespace(photo=[types.SimpleNamespace(file_id="F")])
        async def send_message(self, c, *a, **k): sent.append((c, "matn"))
    ctx = types.SimpleNamespace(bot=B(), job_queue=types.SimpleNamespace(run_once=lambda f, w, data: jobs.append((f, data))))
    try:
        db.get_setting, db.set_setting, db.setting_claim, db.broadcast_targets = get, put, claim, targets
        async def add(key, tx, until, btn=None, url="", img="", img_b=None): app.append((key, tx, url, img, img_b))
        db.app_msg_add = add
        bot.user_lang, bot.config.ADMIN_IDS = lang, {9}
        bot.DFNY_END = bot.datetime(2100, 1, 1, tzinfo=bot.timezone.utc)
        await bot.dfny_preview_job(ctx)
        await bot.dfny_preview_job(ctx)
        prev, sent[:] = list(sent), []
        a0 = len(app)
        r1, r2 = await bot._dfny_go(ctx, 9), await bot._dfny_go(ctx, 9)
        ctx.job = types.SimpleNamespace(data=jobs[0][1])
        await jobs[0][0](ctx)
        await bot.dfny_preview_job(ctx)                  # 731: qayta ishga tushganda ham ilovaga yoziladi (kalit bitta)
        keys = [x[0] for x in app]
        E = lambda t, u=None: type("E", (), {"type": t, "url": u})()
        M = lambda ids=0, text=None, cap=None, ph=(), te=None, ce=None: types.SimpleNamespace(text=text, caption=cap, photo=ph, parse_entities=lambda: te or {}, parse_caption_entities=lambda: ce or {})
        P = lambda w: types.SimpleNamespace(width=w, file_id=f"p{w}")
        class F:
            async def download_as_bytearray(self): return bytearray(b"jpg")
        async def gf(fid): app.append(("fayl", fid)); return F()
        bt = types.SimpleNamespace(get_file=gf)
        bot._bc_app_take(5, M(ph=(P(320), P(1280), P(2560))))                 # albom: 1-qism rasm, 2-qismda matn va havola
        bot._bc_app_take(5, M(cap="Salom", ce={E("url"): "http://a.b", E("text_link", "https://c.d/"): "bu"}))
        await bot._bc_app_save(bt, 5, "bc:1:2")
        bot._bc_app_take(5, M())
        await bot._bc_app_save(bt, 5, "bc:1:3")                                # matnsiz — ilovaga yozilmaydi
        bc = app[-2:]
        bot.DFNY_END = bot.datetime(2020, 1, 1, tzinfo=bot.timezone.utc)
        r3 = await bot._dfny_go(ctx, 9)
        bot.config.WEB_URL, ow = "https://x.test", bot.config.WEB_URL
        t0, k0 = await bot._df_open(1, "ru")
        b0 = bot.df_btn_text("ru")
        bot.DFNY_END = bot.datetime(2100, 1, 1, tzinfo=bot.timezone.utc)
        t1, k1 = await bot._df_open(1, "ru")
        b1 = bot.df_btn_text("ru")
        bot.config.WEB_URL = ow
    finally:
        for n, f in old.items():
            setattr(db, n, f)
        bot.user_lang, bot.DFNY_END, bot.config.ADMIN_IDS = ol, oe, oa
    check(f"729: ko'rinish faqat adminga, bir marta ({len(prev)} xabar)", [x[:2] for x in prev] == [(9, "fayl"), (9, "F"), (9, "F"), (9, "matn")])
    check(f"731: ommaviy xabar ilovaga ham yoziladi — tugmagacha yo'q ({keys}, {bc[1][0]})", a0 == 0 and keys == [bot.DFNY_KEY] * 2 and set(app[0][1]) == {"uz", "ru", "en"}
          and bc == [("fayl", "p1280"), ("bc:1:2", {"*": "Salom"}, "https://c.d/", "", b"jpg")])
    check(f"730: bot Dip Funded tugmasi va xabari aksiya bilan, tugagach avvalgidek ({b1} / {b0})", "5 подарков" in b1 and "5" not in b0 and len(k0.inline_keyboard) == 1
          and k1.inline_keyboard[0][0].url == bot.DFNY_URL and len(k1.inline_keyboard) == 2 and "Коробка 5" in t1 and "Коробка" not in t0)
    check(f"729: tugmadan keyin bir marta, o'z tilida ({[x[3] for x in sent if len(x) > 2]})", len(jobs) == 1 and r1 != r2 and "tugagan" in r3
          and [(x[0], x[3]) for x in sent if len(x) > 2] == [(1, bot.DFNY_BTN["uz"]), (2, bot.DFNY_BTN["ru"]), (3, bot.DFNY_BTN["en"])]
          and all(x[4] == "https://dipfunded.com/gifts" for x in sent if len(x) > 2))


async def main():
    await candles_live_src()
    await stocks()
    await cmc_wicks()
    await sub_klines_cache()
    await bn_weight()
    await miss_cache()
    await mexc_perm()
    await oai_report_log()
    await aistop()
    await bg_and_allmiss()
    await startup_spread()
    await bg_relay_route()
    await relay_role_bg()
    await xex_bg_route()
    await cx_sync_auth()
    await upbit_backoff()
    await df_notlinked()
    await news_live_filter()
    await pro_tg_only()
    await nofut_snapshot()
    await live_current_candle()
    await google_auth()
    await passkey_api()
    await google_testing()
    await legal_pages()
    await support_flow()
    await android_download()
    await mexc_nosym()
    await android_nav_anr()
    await app_ver()
    await dl_proxy()
    await usdt_scan_quiet()
    await bsc_rate_limit()
    await bsc_head_lag()
    await bn_ws_urls()
    await admin_payments()
    await color_palette_everywhere()
    await df_reject_text()
    await bpay_merchant()
    await bpay_via_relay()
    await close_no_sl()
    await yearly_recap()
    await df_equity()
    await eq_alerts()
    await dfny_post()
    await voice_events()
    await exact_people()
    await wall_switch()
    await selfcheck_retry()
    await bn_hold_stop()
    await bn_proxy()


asyncio.run(main())
print("units:", "OK" if not FAIL else f"XATO {len(FAIL)}")
sys.exit(1 if FAIL else 0)
