"""352: Telegram bildirishnomalar (web servis fonida) — birja va Dip Funded hisoblari.
Har ~2 daqiqada holat oldingisi bilan solishtiriladi:
  - limit order bajarildi (order yo'qoldi + pozitsiya/aktiv o'zgardi; faqat yo'qolgani — bekor, xabarsiz);
  - pozitsiya yopildi (TP / SL / boshqa), yangi pozitsiya ochildi, pozitsiya qisman yopildi/kattalashdi;
  - Dip Funded: kunlik yoki maksimal zarar limitining 80% ishlatildi (kuniga/hisobga bir marta).
Holat xotirada: qayta ishga tushgandan keyingi birinchi aylanish faqat bazani yozadi (xabarsiz).
O'chirish: `bot_settings` `ntf_off:<uid>` (ilovada Birja bo'limida)."""
import asyncio
import html
import logging
import time
from datetime import datetime, timezone

import config
import db
import i18n

log = logging.getLogger("notify")
EPS = 1e-9
STATE: dict = {}          # (uid, ex) -> holat
RISK_SENT: dict = {}      # (uid, acc, turi) -> sana / bayroq
# 441: moslashuvchan tekshiruv — ochiq pozitsiya/order yo'q hisob 10 daqiqada bir (bor bo'lsa ~2 daqiqa)
DUE: dict = {}            # (uid, ex | 'df') -> keyingi tekshiruv (monotonic)
IDLE_SEC = 600
SPOT_AT: dict = {}
US_BAD: dict = {}           # 658: (uid, ex) -> oqim ok bo'lmagan birinchi vaqt
US_WARN: dict = {}         # 638: (uid, ex) -> spot ochiq orderlar oxirgi o'qilgan vaqt


# 715: ilova ichidagi ovozli xabarlar — hodisalar navbati (xotirada). LIVE — ilovasi hozir ochiq odam: ular tez-tez tekshiriladi
EV: dict = {}             # uid -> [hodisa]
EV_WAIT: dict = {}        # uid -> asyncio.Event
LIVE: dict = {}           # uid -> oxirgi so'rov (monotonic)
LIVE_SEC = 40
_LK: dict = {}            # hisob -> Lock: tez va oddiy aylanish bir holatni birga o'qib, xabarni ikki marta yubormasin
_EV_ID = 0


def lock(key) -> asyncio.Lock:
    return _LK.setdefault(key, asyncio.Lock())


def is_live(uid: int) -> bool:
    return time.monotonic() - LIVE.get(uid, -1e9) < LIVE_SEC


def ev_push(uid: int, kind: str, sym: str, src: str = "", val: str = "") -> None:
    global _EV_ID
    if not is_live(uid):                      # ilovasi yopiq — ovoz kerak emas (Telegram xabari baribir boradi)
        return
    _EV_ID = max(_EV_ID + 1, int(time.time() * 1000))
    EV[uid] = (EV.get(uid) or [])[-19:] + [{"i": _EV_ID, "k": kind, "s": sym, "x": src, "v": val}]
    if uid in EV_WAIT:
        EV_WAIT[uid].set()


async def ev_wait(uid: int, since: int, hold: float = 25) -> dict:
    """`since` dan keyingi hodisalar; bo'lmasa `hold` soniyagacha kutadi. since=0 — ulanish: eskilar o'qilmaydi."""
    LIVE[uid] = time.monotonic()
    now = max(_EV_ID, int(time.time() * 1000) - 1)
    if not since:
        return {"ev": [], "now": now}
    end = time.monotonic() + hold
    while True:
        out = [e for e in EV.get(uid) or [] if e["i"] > since]
        left = end - time.monotonic()
        if out or left <= 0:
            LIVE[uid] = time.monotonic()
            return {"ev": out, "now": out[-1]["i"] if out else since}
        w = EV_WAIT.setdefault(uid, asyncio.Event())
        w.clear()
        try:
            await asyncio.wait_for(w.wait(), left)
        except asyncio.TimeoutError:
            pass


def voice(ev: tuple) -> tuple | None:
    """Hodisa → (ovoz turi, juftlik, qiymat). Faqat bajarilish va yopilish; ochilish/o'zgarishda ovoz yo'q."""
    kind, d = ev
    if kind == "filled":
        return "filled", str(d.get("sym") or ""), fp(d.get("price"))
    if kind == "closed":
        return d.get("why") if d.get("why") in ("tp", "sl") else "closed", str(d.get("sym") or ""), money(d.get("upnl"))
    return None


def _idle(st: dict | None) -> bool:
    return bool(st) and not st.get("pos") and not st.get("ord")


def _f(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def fp(x) -> str:
    x = _f(x)
    if x == 0:
        return "0"
    if abs(x) >= 1000:
        return f"{x:,.2f}".rstrip("0").rstrip(".")
    if abs(x) >= 1:
        return f"{x:.4f}".rstrip("0").rstrip(".")
    return f"{x:.8f}".rstrip("0").rstrip(".")


def money(x) -> str:
    x = _f(x)
    return f"{'+' if x >= 0 else '−'}${abs(x):,.2f}"


# ───────────────────────── holat (birja) ─────────────────────────

def cex_state(snap: dict, orders: list | None) -> dict:
    pos = {}
    for p in (snap or {}).get("pos") or []:
        k = f"{p.get('sym')}:{p.get('ps') or 'BOTH'}:{p.get('side')}"
        pos[k] = {"sym": p.get("sym"), "side": p.get("side"), "qty": _f(p.get("qty")), "entry": _f(p.get("entry")),
                  "mark": _f(p.get("mark")), "upnl": _f(p.get("upnl")), "lev": p.get("lev")}
    ords = {}
    for o in orders or []:
        ords[str(o.get("id"))] = {"sym": o.get("sym"), "side": o.get("side"), "type": str(o.get("type") or ""),
                                  "price": _f(o.get("price")), "qty": _f(o.get("qty")),
                                  "trigger": _f(o.get("trigger")) or None, "mkt": o.get("mkt")}
    assets = {a.get("a"): _f(a.get("q")) for a in (snap or {}).get("assets") or []}
    return {"pos": pos, "ord": ords, "assets": assets}


def _base(sym: str) -> str:
    for q in ("USDT", "USDC", "FDUSD"):
        if sym and sym.endswith(q) and len(sym) > len(q):
            return sym[:-len(q)]
    return sym or ""


def cex_events(prev: dict, cur: dict) -> list:
    """Ikki holat farqi → [(tur, ma'lumot)]."""
    ev, filled_syms = [], set()
    pp, cp = prev["pos"], cur["pos"]
    # 1) yo'qolgan limit orderlar: bajarilganmi?
    for oid, o in prev["ord"].items():
        if oid in cur["ord"] or o["trigger"] or "limit" not in o["type"]:
            continue
        sym = o["sym"]
        if o.get("mkt") == "spot":
            b = _base(sym)
            d = cur["assets"].get(b, 0) - prev["assets"].get(b, 0)
            hit = d > EPS if o["side"] == "buy" else d < -EPS
        else:
            def tot(P):
                return sum(x["qty"] for x in P.values() if x["sym"] == sym)
            hit = abs(tot(cp) - tot(pp)) > EPS or any(
                (x["sym"] == sym) != (k in pp) for k, x in cp.items() if x["sym"] == sym)
        if hit:
            ev.append(("filled", o))
            filled_syms.add(sym)
    # 2) yopilgan pozitsiyalar
    for k, p in pp.items():
        if k in cp:
            continue
        gone = [o for oid, o in prev["ord"].items() if oid not in cur["ord"] and o["sym"] == p["sym"] and o["trigger"]]
        tp = any("take_profit" in o["type"] for o in gone)
        sl = any("stop" in o["type"] for o in gone)
        why = "tp" if tp and not sl else "sl" if sl and not tp else ("tp" if p["upnl"] >= 0 else "sl") if gone else ""
        ev.append(("closed", dict(p, why=why)))
    # 3) yangi / o'zgargan pozitsiyalar
    for k, p in cp.items():
        if k not in pp:
            if p["sym"] not in filled_syms:
                ev.append(("opened", p))
        else:
            dq = p["qty"] - pp[k]["qty"]
            if abs(dq) > max(EPS, pp[k]["qty"] * 1e-6) and p["sym"] not in filled_syms:
                ev.append(("grew" if dq > 0 else "part", dict(p, dq=abs(dq))))
    return ev


# ───────────────────────── holat (Dip Funded) ─────────────────────────

def df_state(st: dict) -> dict:
    pos = {p["symbol"]: {"sym": p["symbol"] + "USDT", "side": "long", "qty": _f(p.get("qty")), "entry": _f(p.get("avg")),
                         "mark": _f(p.get("price")), "upnl": _f(p.get("upnl")), "sl": p.get("sl"), "tp": p.get("tp")}
           for p in st.get("positions") or []}
    ords = {str(o["id"]): {"sym": o["symbol"] + "USDT", "side": "buy", "type": "limit", "price": _f(o.get("limit")),
                           "qty": _f(o.get("amount")) / _f(o.get("limit")) if _f(o.get("limit")) else 0,
                           "amount": _f(o.get("amount")), "trigger": None, "mkt": "df"}
            for o in st.get("orders") or []}
    return {"pos": pos, "ord": ords}


def df_events(prev: dict, cur: dict) -> list:
    ev, filled = [], set()
    pp, cp = prev["pos"], cur["pos"]
    for oid, o in prev["ord"].items():
        if oid in cur["ord"]:
            continue
        b = _base(o["sym"])
        if cp.get(b, {}).get("qty", 0) - pp.get(b, {}).get("qty", 0) > EPS:
            ev.append(("filled", o))
            filled.add(b)
    for b, p in pp.items():
        if b not in cp:
            m = p["mark"]
            why = ""
            if p.get("tp") and m and m >= _f(p["tp"]) * 0.995:
                why = "tp"
            elif p.get("sl") and m and m <= _f(p["sl"]) * 1.005:
                why = "sl"
            ev.append(("closed", dict(p, why=why)))
        elif cp[b]["qty"] < p["qty"] - max(EPS, p["qty"] * 1e-6):
            ev.append(("part", dict(cp[b], dq=p["qty"] - cp[b]["qty"])))
    for b, p in cp.items():
        if b not in pp and b not in filled:
            ev.append(("opened", p))
    return ev


def df_risk(uid: int, acc: int, st: dict, today: str) -> list:
    out = []
    for kind in ("daily", "max"):
        r = st.get(kind) or {}
        used = _f(r.get("used_pct"))
        key = (uid, acc, kind)
        if used >= 80:
            mark = today if kind == "daily" else "1"
            if RISK_SENT.get(key) != mark:
                RISK_SENT[key] = mark
                out.append(("risk_" + kind, {"used": used, "left": _f(r.get("left"))}))
        elif kind == "max" and used < 60:
            RISK_SENT.pop(key, None)
    return out


# ───────────────────────── xabar matni ─────────────────────────

def text(ev: tuple, src: str, lang: str) -> str:
    kind, d = ev
    side = "LONG" if d.get("side") in ("long", "buy") else "SHORT"
    sym = html.escape(str(d.get("sym") or ""))
    s = html.escape(src)
    if kind == "filled":
        return i18n.t("ntf.filled", lang, src=s, side=str(d.get("side") or "").upper(), sym=sym,
                      qty=fp(d.get("qty")), price=fp(d.get("price")))
    if kind == "closed":
        k = {"tp": "ntf.closed_tp", "sl": "ntf.closed_sl"}.get(d.get("why"), "ntf.closed")
        return i18n.t(k, lang, src=s, sym=sym, side=side, pnl=money(d.get("upnl")), price=fp(d.get("mark")))
    if kind == "opened":
        return i18n.t("ntf.opened", lang, src=s, sym=sym, side=side, qty=fp(d.get("qty")), price=fp(d.get("entry")))
    if kind in ("part", "grew"):
        return i18n.t("ntf." + kind, lang, src=s, sym=sym, side=side, qty=fp(d.get("dq")), left=fp(d.get("qty")))
    if kind in ("risk_daily", "risk_max"):
        return i18n.t("ntf." + kind, lang, src=s, used=f"{d['used']:.0f}", left=f"${d['left']:,.2f}")
    return ""


async def send(uid: int, msg: str, lang: str, path: str = "/app") -> bool:
    import httpx
    import web as _w
    if uid >= _w.EXT_BASE:              # 683: Telegram'siz hisob — ulangan Telegram'ga, ulanmagan bo'lsa yuborilmaydi
        uid = _w.EXT2TG.get(uid)
        if not uid:
            return False
    kb = {"inline_keyboard": [[{"text": i18n.t("ntf.btn", lang), "web_app": {"url": config.WEB_URL + path}}]]}
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage",
                             json={"chat_id": uid, "text": msg, "parse_mode": "HTML",
                                   "disable_web_page_preview": True, "reply_markup": kb})
        return r.status_code == 200
    except Exception as e:
        log.info("Bildirishnoma yuborilmadi (uid=%s): %s", uid, type(e).__name__)
        return False


async def _emit(uid: int, evs: list, src: str, path: str):
    for e in evs:
        v = voice(e)
        if v:
            ev_push(uid, v[0], v[1], src, v[2])
    if not evs or await db.get_setting(f"ntf_off:{uid}"):
        return
    lang = i18n.normalize(await db.get_user_lang(uid))
    for e in evs[:6]:
        m = text(e, src, lang)
        if m:
            await send(uid, m, lang, path)


# ───────────────────────── aylanish ─────────────────────────

def _shape(st: dict) -> tuple:
    return sorted((k, p["qty"]) for k, p in st["pos"].items()), sorted(k for k, o in st["ord"].items() if o.get("mkt") != "spot")


async def _cex_tick(row, fast: bool = False):
    async with lock((row["user_id"], row["exchange"])):
        await _cex_tick0(row, fast)


async def _cex_tick0(row, fast: bool = False):
    """`fast` (715) — ilovasi ochiq odam: Binance'da faqat oqim xotirasidan (REST yo'q), spot orderi bor bo'lsa u 20 s da bir."""
    import webapp
    import cex
    uid, ex = row["user_id"], row["exchange"]
    k = webapp._cex_keys(row)
    key = (uid, ex)
    us = None
    prev0 = STATE.get(key)
    old_sp = [dict(o, id=oid) for oid, o in (prev0["ord"] if prev0 else {}).items() if o.get("mkt") == "spot"]
    # 658: spot (balans + ochiq orderlar) — og'ir REST; faqat spot order bor bo'lsa yoki 10 daqiqada bir
    # 662b: hali o'qilmagan bo'lsa — darhol (avval `.get(key, 0)`: monotonic konteyner yoqilganidan sanaladi, server qayta
    # ishga tushgach 10 daqiqa spot o'qilmasdi, keyin mavjud spot orderlar «yangi» bo'lib ko'rinishi mumkin edi)
    need_sp = bool(old_sp) or key not in SPOT_AT or time.monotonic() - SPOT_AT[key] > 600
    if fast and need_sp and key in SPOT_AT:
        need_sp = time.monotonic() - SPOT_AT[key] > 20
    if ex == "binance":
        # 638: fyuchers pozitsiya/orderlari WebSocket oqimidan (REST limitini to'ldirmaydi)
        us = await webapp._cx_call("ustate", ex, k, {"spot": 1 if need_sp else 0, **({"ttl": 20} if fast else {})})
        if fast and not (us or {}).get("ok"):
            return
        if (us or {}).get("nofut"):
            us = None                         # fyuchers ruxsati yo'q kalit — eski yo'l (snapshot) quyida
            US_BAD.pop(key, None)
        elif not (us or {}).get("ok"):
            # 658: oqim tayyor emas — qisqa uzilishda o'tkaziladi; 10 daqiqadan oshsa REST yo'liga (pos_err himoyasi bilan)
            t0 = US_BAD.setdefault(key, time.monotonic())
            if time.monotonic() - t0 < 600:
                return
            if not US_WARN.get(key):
                US_WARN[key] = 1
                log.warning("Binance oqimi 10 daqiqadan beri ishlamayapti (uid=%s) — REST yo'liga o'tildi", uid)
            us = None
        else:
            US_BAD.pop(key, None)
            US_WARN.pop(key, None)
    if us is not None:
        orders = [dict(o, mkt="fut") for o in us.get("ord") or []]
        sp_ok = True
        if need_sp:
            try:
                orders += [dict(o, mkt="spot") for o in await webapp._cx_call("trade", ex, k, {"op": "spot_open", "a": {}}) or []]
                SPOT_AT[key] = time.monotonic()
            except Exception:
                sp_ok = False
        if not need_sp or not sp_ok:
            orders += old_sp                  # 658: spot o'qilmadi — oldingi spot orderlar qoladi, fyuchers orderlari saqlanadi
        assets = us.get("assets") if need_sp and sp_ok and us.get("assets") is not None else \
            [{"a": a, "q": q} for a, q in ((prev0 or {}).get("assets") or {}).items()]
        cur = cex_state({"pos": us.get("pos") or [], "assets": assets}, orders)
        if fast and prev0 is not None and _shape(cur) != _shape(prev0):
            # birja pozitsiya va order o'zgarishini alohida yuboradi: orasida o'qilsa TP «oddiy yopilish», limit «bekor» bo'lib ko'rinadi
            await asyncio.sleep(1.2)
            u2 = await webapp._cx_call("ustate", ex, k, {"spot": 0, "ttl": 20})
            if not (u2 or {}).get("ok"):
                return
            cur = cex_state({"pos": u2.get("pos") or [], "assets": assets},
                            [dict(o, mkt="fut") for o in u2.get("ord") or []] + [o for o in orders if o.get("mkt") == "spot"])
        STATE[key] = cur
        if prev0 is None:
            return
        await _emit(uid, cex_events(prev0, cur), webapp_name(ex), "/app")
        return
    snap = await webapp._cx_call("snapshot", ex, k)
    orders = None
    if ex in cex.TRADE_EX:
        orders = []
        for op, mkt in (("fut_open", "fut"), ("spot_open", "spot")):
            if op == "fut_open" and (snap or {}).get("nofut"):
                continue          # 677: kalitda fyuchers ruxsati yo'q — fyuchers orderlari so'ralmaydi (har 2 daq -1003)
            try:
                for o in await webapp._cx_call("trade", ex, k, {"op": op, "a": {}}) or []:
                    orders.append(dict(o, mkt=mkt))
            except Exception:
                orders = None     # orderlar o'qilmadi — bu safar order hodisalari yo'q
                break
    key = (uid, ex)
    if (snap or {}).get("pos_err"):
        # 636c: pozitsiyalar o'qilmadi (Binance IP limiti va h.k.) — holat yangilanmaydi; aks holda «yopildi» va
        # keyin «yangi pozitsiya» degan soxta xabarlar ketardi (CCUSDT LONG, 2026-12-10)
        return
    cur = cex_state(snap, orders)
    prev = STATE.get(key)
    STATE[key] = cur
    if _idle(cur) and orders is not None:
        DUE[key] = time.monotonic() + IDLE_SEC
    if prev is None:
        return
    if orders is None:            # order ma'lumoti yo'q — faqat pozitsiyalar
        prev = dict(prev, ord={})
        cur = dict(cur, ord={})
    await _emit(uid, cex_events(prev, cur), webapp_name(ex), "/app")


def webapp_name(ex: str) -> str:
    return {"binance": "Binance", "bitget": "Bitget", "mexc": "MEXC", "bingx": "BingX", "bitunix": "Bitunix", "bybit": "Bybit",
            "hyperliquid": "Hyperliquid", "aster": "Aster", "lighter": "Lighter"}.get(ex, ex)


async def _df_tick(uid: int):
    async with lock((uid, "df")):
        await _df_tick0(uid)


async def _df_tick0(uid: int):
    import dipfunded
    if await db.get_setting(f"dfoff:{uid}"):
        return
    try:
        data = await dipfunded.accounts(uid)
    except dipfunded.NotLinked as e:
        # 670: Dip Funded'ga ulanmagan — kuzatuvdan chiqariladi (avval har 1–2 daqiqada so'ralardi: kuniga ~400 ming
        # NotLinked va hamkor API'siga keraksiz so'rov). Ulangach Dip Funded bo'limi ochilganda qayta qo'shiladi.
        await db.set_setting(f"dfw:{uid}", None)
        try:
            import webapp
            webapp._DFW.discard(uid)
        except Exception:
            pass
        log.info("Dip Funded kuzatuvi: uid=%s ulanmagan (%s) — ro'yxatdan chiqarildi", uid, e.code)
        return
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    busy = False
    for a in data.get("accounts") or []:
        if a.get("status") not in ("active", "funded"):
            continue
        st = (await dipfunded.account(uid, a["id"])).get("state") or {}
        cur = df_state({"positions": [{"symbol": p["symbol"], "qty": p.get("qty"), "avg": p.get("avg_price"),
                                       "price": p.get("price"), "upnl": p.get("upnl"), "sl": p.get("sl"), "tp": p.get("tp")}
                                      for p in st.get("positions") or []],
                        "orders": st.get("orders") or []})
        key = (uid, f"df{a['id']}")
        prev = STATE.get(key)
        STATE[key] = cur
        busy = busy or not _idle(cur)
        evs = (df_events(prev, cur) if prev is not None else []) + df_risk(uid, a["id"], st, today)
        await _emit(uid, evs, f"Dip Funded #{a['id']}", f"/app?df=1&acc={a['id']}")
    if not busy:
        DUE[(uid, "df")] = time.monotonic() + IDLE_SEC


# ───────────────────────── 418: narx alertlari ─────────────────────────

_IX_PX: dict = {}        # 733: indeks kodi -> (monotonic, narx) — 60 s (manba shuncha yangilanadi)


async def _df_price(b: str) -> float | None:
    """733: Dip Funded'dagi AQSh aksiyasi (AALUS) narxi; aksiya bo'lmasa None."""
    import dipfunded
    rows = await dipfunded.eq_klines(b, "5m", 2, 15) if b.endswith("US") else None
    return rows[-1][4] if rows else None


async def _ix_price(code: str) -> float | None:
    """733: indeks/metall/forex — grafik va watchlist bilan bir manbadan."""
    hit = _IX_PX.get(code)
    if hit and time.monotonic() - hit[0] < 60:
        return hit[1]
    import idx
    import webapp
    v = (await webapp._ix_last_of(code) if code in webapp._OFX else None) or await idx.last(code)
    p = v[0] if v else None
    if not p:                                # dam olish kunlari: oxirgi yopilish narxi
        now = int(time.time() * 1000)
        cs = await idx.klines(code, "1d", 86_400_000, now - 7 * 86_400_000, now, limit=8)
        p = float(cs[-1].close) if cs else None
    _IX_PX[code] = (time.monotonic(), p)
    return p


async def alert_price(sym: str, mkt: str, tmap: dict | None = None) -> float | None:
    """Joriy narx: crypto — MEXC spot tickerlari (bitta so'rov), topilmasa exchange.last_price; futures — MEXC fyuchers;
    733: dfs — Dip Funded aksiyasi, ix — indeks/metall/forex."""
    b = sym[: -len(config.QUOTE)] if sym.endswith(config.QUOTE) else sym
    try:
        if mkt == "dfs":
            return await _df_price(b)
        if mkt == "ix":
            return await _ix_price(sym)
        import tracker
        if mkt != "futures" and tmap and b in tmap:
            return tmap[b][0]
        p = await tracker.provider(mkt).last_price(sym)
    except Exception:
        p = None
    # 733 dan oldin qo'yilgan aksiya alertlari «AALUSUSDT · crypto» bo'lib saqlangan — birjada yo'q, narxi Dip Funded'dan
    return p or (await _df_price(b) if mkt == "crypto" and tmap else None)


def alert_hit(price: float, ref: float | None, cur: float) -> bool:
    """Kesib o'tish: yaratilgandagi (yoki oxirgi) narx alert narxidan pastda bo'lsa — cur ≥ price, yuqorida bo'lsa — cur ≤ price."""
    if ref is None or ref == price:
        return False
    return cur >= price if ref < price else cur <= price


async def _alerts_tick():
    rows = await db.alerts_live()
    if not rows:
        return
    tmap = None
    if any(r["mkt"] != "futures" for r in rows):
        try:
            import exchange
            tmap = await exchange.ticker_map()
        except Exception:
            tmap = None
    px: dict = {}
    langs: dict = {}
    for r in rows:
        k = (r["sym"], r["mkt"])
        if k not in px:
            px[k] = await alert_price(r["sym"], r["mkt"], tmap)
        cur = px[k]
        if not cur or cur <= 0:
            continue
        if r["ref"] is None or r["ref"] == r["price"]:
            await db.alert_set_ref(r["id"], cur)
            continue
        if not alert_hit(r["price"], r["ref"], cur) or not await db.alert_fire(r["id"]):
            continue
        uid = r["user_id"]
        if uid not in langs:
            langs[uid] = i18n.normalize(await db.get_user_lang(uid))
        lang = langs[uid]
        up = r["ref"] < r["price"]
        nm = r["sym"][: -len(config.QUOTE)] if r["mkt"] == "dfs" else r["sym"]
        ev_push(uid, "alert", nm, "", fp(r["price"]))
        msg = i18n.t("ntf.alert_up" if up else "ntf.alert_dn", lang, sym=html.escape(nm), price=fp(r["price"]), cur=fp(cur))
        if r["note"]:
            msg += "\n📝 " + html.escape(r["note"])
        await send(uid, msg, lang, "/app")


async def alerts_loop(_app=None):
    async def run():
        await asyncio.sleep(20)
        while True:
            try:
                await _alerts_tick()
            except Exception:
                log.warning("Narx alertlari aylanishi xato", exc_info=True)
            await asyncio.sleep(8 if any(is_live(u) for u in list(LIVE)) else 20)        # 8 s — narxlar keshi bilan bir xil
    import webapp
    t = asyncio.get_running_loop().create_task(run())
    webapp._CEX_BG.add(t)


# ───────────────────────── 715: ilovasi ochiq odamlar — tez aylanish ─────────────────────────
SIG_SEEN: dict = {}       # uid -> {(signal, tur)}


def sig_kinds(r) -> list:
    """Jurnal signali qatori → ovoz turlari. Qo'lda yopilgani ham TP/SL holatida saqlanadi — chiqish narxi darajaga mosligi tekshiriladi."""
    out = []
    near = lambda a, b: a is not None and b is not None and abs(float(a) - float(b)) <= abs(float(b)) * 5e-4
    if r["opened"]:
        out.append("filled")
    if r["closed"]:
        if r["liquidated"]:
            out.append("liq")
        elif r["status"] == "TP" and any(near(r["exit_price"], t) for t in r["tps"] or []):
            out.append("tp")
        elif near(r["exit_price"], r["sl"]):
            out.append("sl")
        else:
            out.append("closed")
    elif r["tp_fills"]:
        out.append(f"tp{r['tp_fills']}")
    return out


async def _sig_tick(uids: list):
    new = [u for u in uids if u not in SIG_SEEN]
    for r in await db.signals_recent(uids):
        seen = SIG_SEEN.setdefault(r["owner_id"], set())
        for k in sig_kinds(r):
            if (r["id"], k) in seen:
                continue
            seen.add((r["id"], k))
            if r["owner_id"] not in new:       # birinchi qarash — faqat eslab qolinadi
                pct = r["pnl"]
                ev_push(r["owner_id"], "tp" if k.startswith("tp") else k, r["symbol"], r["name"],
                        f"{float(pct):+.2f}%" if r["closed"] and pct is not None else "")
    for u in uids:
        SIG_SEEN.setdefault(u, set())


async def _live_tick(at: dict):
    """Binance — har aylanish (oqim xotirasi); boshqa birjalar va Dip Funded — ochiq pozitsiya/order bo'lsa 15 s; jurnal 5 s; simulyator 8 s."""
    import webapp
    now = time.monotonic()
    for u in [u for u in LIVE if not is_live(u)]:
        for d in (LIVE, EV, EV_WAIT, SIG_SEEN):
            d.pop(u, None)
    uids = list(LIVE)
    if not uids:
        return

    def due(k, sec):
        if now - at.get(k, -1e9) < sec:
            return False
        at[k] = now
        return True
    if due("rows", 20):
        at["cex"] = await db.cex_all()
    jobs = []
    for r in at.get("cex") or []:
        k = (r["user_id"], r["exchange"])
        if is_live(k[0]) and (k[1] == "binance" or k in STATE and not _idle(STATE[k]) and due(k, 15)):
            jobs.append(_cex_tick(r, True))
    for u in uids:
        if any(k[0] == u and str(k[1]).startswith("df") and not _idle(v) for k, v in STATE.items()) and due((u, "df"), 15):
            jobs.append(_df_tick(u))
    if due("sig", 5):
        jobs.append(_sig_tick(uids))
    if due("paper", 8):
        jobs += [webapp.paper_check(u) for u in await db.paper_users(uids)]
    sem = asyncio.Semaphore(4)

    async def one(c):
        async with sem:
            try:
                await asyncio.wait_for(c, 30)
            except Exception as e:
                log.info("Tez tekshiruv xato: %s", type(e).__name__)
    await asyncio.gather(*(one(c) for c in jobs))


async def live_loop(_app=None):
    async def run():
        at: dict = {}
        while True:
            try:
                await _live_tick(at)
            except Exception:
                log.warning("Tez aylanish xato", exc_info=True)
            await asyncio.sleep(2)
    import webapp
    webapp._CEX_BG.add(asyncio.get_running_loop().create_task(run()))


async def loop(_app=None):
    async def run():
        await asyncio.sleep(60)
        while True:
            t0 = time.monotonic()
            try:
                sem = asyncio.Semaphore(3)

                async def one(coro):
                    async with sem:
                        try:
                            await coro
                        except Exception as e:
                            log.info("Bildirishnoma tekshiruvi xato: %s", type(e).__name__)
                now = time.monotonic()
                jobs = [one(_cex_tick(r)) for r in await db.cex_all() if DUE.get((r["user_id"], r["exchange"]), 0) <= now]
                import dipfunded
                if dipfunded.enabled():
                    jobs += [one(_df_tick(u)) for u in await db.setting_users("dfw:") if DUE.get((u, "df"), 0) <= now]
                await asyncio.gather(*jobs)
            except Exception:
                log.warning("Bildirishnomalar aylanishi xato", exc_info=True)
            await asyncio.sleep(max(30, 120 - (time.monotonic() - t0)))
    import webapp
    t = asyncio.get_running_loop().create_task(run())
    webapp._CEX_BG.add(t)
