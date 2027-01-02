"""Trade Controller Mini App (238) — 1-bosqich: bosh sahifa + ochiq signallar.

Tuzilishi (foydalanuvchi ko'rsatgan namuna bo'yicha): tepada workspace
tanlovi va "Bot" havolasi, o'rtada logo, ostida katta kartalar, pastda
suzuvchi bo'limlar paneli.

Xavfsizlik:
  - Har so'rovda Telegram imzolagan `initData` tekshiriladi
    (`web.verify_init_data`) — id'ni brauzer o'zi yozib yubora olmaydi.
  - O'qish: faqat odam EGASI bo'lgan workspace (yoki super-admin).
  - Yozish (BE, stop, qisman/to'liq yopish) veb servisda BAJARILMAYDI —
    `app_actions` navbatiga yoziladi, bot uni botdagi tugma bilan AYNI
    funksiya orqali bajaradi va huquqni o'zi qayta tekshiradi.
"""
import asyncio
import io
import json
import re
import time
import logging
import os
import tempfile

from aiohttp import web

import config
import db
import i18n
import dfapp
import tracker

log = logging.getLogger("webapp")

NO_CACHE = {"Cache-Control": "no-store, max-age=0"}
ACTIONS = ("be", "sl", "pc", "close", "tps", "entry", "tpsl", "add", "lim", "limx", "size", "tf", "limmv", "share", "rcard", "copy")
WS_ACTIONS = ("dep", "fdep", "df", "dfacc", "dfone", "dfstats", "newsig", "ref", "refcode", "refshare", "dipout", "diplook", "diptask", "dipapply", "ugc", "dftrade", "newsshare", "cxshare")       # 254: signalga emas, workspace/odamga


# `web.build_app` o'rnatadi (aylanma importsiz): web.verify_init_data.
VERIFY = None
DESK_SIGN = None


def _verify(init_data: str) -> int | None:
    return VERIFY(init_data) if VERIFY else None


_DREV = {"at": 0.0}


async def desk_rev_sync(force: bool = False) -> None:
    """483: bekor qilingan kompyuter sessiyalari ro'yxati (web.DESK_REV) — 30 s da bir yangilanadi (bir nechta nusxa bo'lsa ham)."""
    if not force and time.time() - _DREV["at"] < 30:
        return
    _DREV["at"] = time.time()
    try:
        import web as _w
        _w.DESK_REV.clear()
        _w.DESK_REV.update(await db.desk_revokes())
    except Exception as ex:
        log.info("desk_revoke o'qilmadi: %s", ex)


async def _body(request) -> tuple[dict, int]:
    await desk_rev_sync()
    try:
        body = await request.json()
    except Exception:
        raise web.HTTPBadRequest()
    uid = _verify(str(body.get("initData") or ""))
    if uid is None:
        raise web.HTTPForbidden()
    return body, uid


def _can(ws, uid: int) -> bool:
    return bool(ws) and (ws["owner_id"] == uid or uid in config.ADMIN_IDS)


def _f(x):
    return float(x) if x is not None else None


# 529: Pro holati — to'langan muddat (user_pro) yoki Dip Funded'da faol hisob (turnir hisobidan tashqari; hisob
# yakunlanguncha). 10 daqiqa kesh; Dip Funded javob bermasa — oldingi holat saqlanadi.
FREE_IND_MAX = 5
FREE_DOM_DAYS = 5
_PRO_C: dict = {}


async def pro_status(uid: int, fresh: bool = False) -> dict:
    if uid in config.ADMIN_IDS:                    # 541: admin (loyiha egasi) — doim Pro
        return {"on": True, "src": "admin", "until": None}
    hit = _PRO_C.get(uid)
    if hit and not fresh and time.time() - hit[0] < 600:
        return hit[1]
    st = {"on": False, "src": None, "until": None}
    try:
        row = await db.pro_get(uid)
        if row and row["until"].timestamp() > time.time():
            st = {"on": True, "src": row["src"] or "paid", "until": int(row["until"].timestamp())}
    except Exception:
        log.info("Pro holati o'qilmadi", exc_info=True)
    if not st["on"]:
        import dipfunded
        import dfapp
        if dipfunded.enabled():
            try:
                data = await dipfunded.accounts(uid)
                live = [x for x in (data.get("accounts") or []) if x.get("status") in dfapp.DF_LIVE and not x.get("tournament")]
                if live:
                    st = {"on": True, "src": "df", "until": None}
            except dipfunded.NotLinked:
                pass
            except Exception:
                if hit:
                    return hit[1]
    _PRO_C[uid] = (time.time(), st)
    return st


# 530: real vaqt order flow (relay WebSocket dvigateli): daqiqalik haqiqiy footprint va voqealar (aysberg, absorbsiya).
# Kesh: juftlik bo'yicha, 15 s da bir marta yangilanadi (faqat oxirgi daqiqadan keyingisi so'raladi).
_OFL: dict = {}


async def of_live(sym: str) -> dict:
    h = _OFL.get(sym)
    if h and time.time() - h["at"] < 15:
        return h
    url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
    since = (max(h["m"]) if h and h["m"] else int(time.time() * 1000) - 86_400_000)
    try:
        if url:
            import httpx
            async with httpx.AsyncClient(timeout=20) as c:
                r_ = await c.post(f"{url}/mkt", json={"kind": "of", "sym": sym, "period": str(since)},
                                  headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
            d = r_.json().get("d") or {}
        else:
            import cexrelay
            d = await cexrelay.mkt_fetch("of", sym, str(since))
    except Exception as e:
        log.info("Order flow (relay) olinmadi (%s): %s", sym, type(e).__name__)
        if h:
            h["at"] = time.time()
            return h
        d = {}
    if h is None or (d.get("st") and h.get("st") and d["st"] != h["st"]):
        h = _OFL[sym] = {"at": 0.0, "m": {}, "ev": [], "st": d.get("st") or 0, "on": False}
    for rec in d.get("m") or []:
        h["m"][rec[0]] = rec
    cut = int(time.time() * 1000) - 86_400_000
    for t in [t for t in h["m"] if t < cut]:
        h["m"].pop(t, None)
    seen = {(e["k"], e["t"], e["p"], e.get("x")) for e in h["ev"]}
    for e in d.get("ev") or []:
        if (e["k"], e["t"], e["p"], e.get("x")) not in seen:
            h["ev"].append(e)
    h["ev"] = [e for e in h["ev"] if e["t"] >= cut][-500:]
    h["st"] = d.get("st") or h["st"]
    h["on"] = bool(d.get("on"))
    h["na"] = 1 if d.get("na") else 0
    h["at"] = time.time()
    if len(_OFL) > 40:
        for k in sorted(_OFL, key=lambda k: _OFL[k]["at"])[:10]:
            _OFL.pop(k, None)
    return h


_TNS_C: dict = {}


async def api_tns(request):
    """560: Time & Sales server orqali — relay'ning Binance futures savdo oqimidan (O'zbekistonda brauzerdan Binance/MEXC
    bloklangan bo'lishi mumkin). {sym, since} → {on, n, tr: [[T, narx, miqdor, xarid 1/0], ...]}; 1 s kesh."""
    body, _uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    try:
        since = int(body.get("since") or 0)
    except (TypeError, ValueError):
        since = 0
    hit = _TNS_C.get(sym)
    if not hit or time.monotonic() - hit[0] > 1.0:
        url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
        try:
            if url:
                import httpx
                async with httpx.AsyncClient(timeout=10) as c:
                    r_ = await c.post(f"{url}/mkt", json={"kind": "tns", "sym": sym, "period": "0"},
                                      headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
                d = r_.json().get("d") or {}
            else:
                import cexrelay
                d = await cexrelay.mkt_fetch("tns", sym, "0")
        except Exception as e:
            log.info("T&S (relay) olinmadi (%s): %s", sym, type(e).__name__)
            d = {}
        hit = _TNS_C[sym] = (time.monotonic(), d)
        if len(_TNS_C) > 200:
            for k in sorted(_TNS_C, key=lambda k: _TNS_C[k][0])[:50]:
                _TNS_C.pop(k, None)
    d = hit[1]
    return web.json_response({"on": bool(d.get("on")), "n": d.get("n") or 0, "tr": [x for x in d.get("tr") or [] if x[0] > since]},
                             headers=NO_CACHE)


async def api_oflive(request):
    """530: avtomatik aysberglar va absorbsiya voqealari (Pro). {sym}"""
    body, uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    if not (await pro_status(uid))["on"]:
        return web.json_response({"pro": False}, headers=NO_CACHE)
    h = await of_live(sym)
    return web.json_response({"pro": True, "on": h["on"], "ev": h["ev"], "n": len(h["m"]), "na": h.get("na", 0)}, headers=NO_CACHE)


# 531: avtomatik order flow tahlili (Pro) — oflowai.py modeli; har (juftlik, TF) 60 s kesh.
_OAI_SUB = {"5m": "1m", "15m": "5m", "30m": "5m", "1h": "15m", "4h": "1h", "1d": "4h"}
_OAI_C: dict = {}
OAI_MTF = ("15m", "1h", "4h")


def _oai_tf(tf: str) -> str:
    return tf if tf in _OAI_SUB else ("5m" if tf in ("1m", "2m", "3m") else "15m" if tf == "10m" else "1h" if tf == "2h" else "1d")


async def _oai_walls(sym: str) -> list:
    """Joriy order book devorlari: [(narx, usd, tomon)] — narx×0.1% qadamda, ±5% oraliqda o'rtachadan ≥5×, eng kattasi 8 ta."""
    h = _HM.get(sym)
    if not h or not h["S"]:
        return []
    ts, b0, v, mid = h["S"][-1]
    st = h["step"]
    gs = _nice(mid * 0.001)
    G: dict = {}
    for i, x in enumerate(v):
        if x:
            p_ = (b0 + i + .5) * st
            if abs(p_ - mid) <= mid * 0.05:
                g = int(p_ // gs)
                G[g] = G.get(g, 0.0) + x
    if not G:
        return []
    mean = sum(G.values()) / len(G)
    W = sorted(((g, x) for g, x in G.items() if x >= 5 * mean), key=lambda z: -z[1])[:5]
    return [((g + .5) * gs, x, "bid" if (g + .5) * gs < mid else "ask") for g, x in W]


def _book_walls(snap, st: float) -> list:
    ts, b0, v, mid = snap
    gs = _nice(mid * 0.001)
    G: dict = {}
    for i, x in enumerate(v):
        if x:
            p_ = (b0 + i + .5) * st
            if abs(p_ - mid) <= mid * 0.05:
                g = int(p_ // gs)
                G[g] = G.get(g, 0.0) + x
    if not G:
        return []
    mean = sum(G.values()) / len(G)
    return [((g + .5) * gs, x, "bid" if (g + .5) * gs < mid else "ask") for g, x in G.items() if x >= 5 * mean]


def _oai_book(sym: str) -> tuple:
    """548: (spoof, nomutanosiblik): ~10 daqiqa oldingi devor hozir yo'q va narx unga yaqinlashgan — spoof;
    bid/ask USD nisbati joriy narxdan ±0.5% ichida. DOM yozuvi bo'lmasa — ([], None)."""
    h = _HM.get(sym)
    if not h or len(h["S"]) < 3:
        return [], None
    st = h["step"]
    now_s, old_s = h["S"][-1], h["S"][-min(11, len(h["S"]))]
    mid = now_s[3]
    gs = _nice(mid * 0.001)
    nw = _book_walls(now_s, st)
    sp = []
    for p_, x, sd in _book_walls(old_s, st):
        if not any(abs(q - p_) <= gs * 1.01 and sd2 == sd for q, _x, sd2 in nw) and abs(mid - p_) < abs(old_s[3] - p_):
            sp.append((p_, sd))
    ts, b0, v, _m = now_s
    bid = ask = 0.0
    for i, x in enumerate(v):
        if x:
            p_ = (b0 + i + .5) * st
            if mid * 0.995 <= p_ < mid:
                bid += x
            elif mid < p_ <= mid * 1.005:
                ask += x
    return sp, (bid / ask if ask > 0 and bid > 0 else None)


_HTF_C: dict = {}


async def _htf_bias(sym: str, tf: str) -> str:
    import oflowai
    hit = _HTF_C.get((sym, tf))
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    tms = _TF_MS[tf]
    now = int(time.time() * 1000)
    bk = await _sub_klines(sym, tf, now - now % tms - 59 * tms, now)
    b = oflowai.bias([(c.open_ms, c.open, c.high, c.low, c.close, c.volume, getattr(c, "tb", c.volume / 2)) for c in bk])
    _HTF_C[(sym, tf)] = (time.time(), b)
    if len(_HTF_C) > 400:
        _HTF_C.clear()
    return b


# 548: statistika (oxirgi 30 kun yopilgan setup'lar) — TF bo'yicha va zona turi bo'yicha; og'irlik ko'paytuvchilari
_OAI_ST: dict = {"at": 0.0, "tf": {}, "k": {}, "w": {}}


def oai_report(rows: list) -> str:
    """663: Avto tahlil natijalari (30 kun) — logga matn: umumiy, TF, yo'nalish, natija turi, ball, zona/kontekst turlari.
    Avval natijalar faqat bazada edi — tekshirib bo'lmasdi."""
    def g(L):
        if not L:
            return "0"
        w = sum(1 for x in L if (x["r"] or 0) > 0)
        return f"n={len(L)} wr={round(100 * w / len(L))}% avgR={sum(x['r'] or 0 for x in L) / len(L):+.2f} sumR={sum(x['r'] or 0 for x in L):+.1f}"

    def by(f, L, top=0):
        G: dict = {}
        for x in L:
            for k in f(x):
                G.setdefault(k, []).append(x)
        items = sorted(G.items(), key=lambda kv: -len(kv[1]))
        return "; ".join(f"{k}: {g(v)}" for k, v in (items[:top] if top else items))
    return "\n".join([
        f"AVTO TAHLIL 30 kun — jami: {g(rows)}",
        "TF: " + by(lambda x: [x["tf"]], rows),
        "Yo'nalish: " + by(lambda x: [x["side"]], rows),
        "Natija: " + by(lambda x: [x["st"]], rows),
        "Ball: " + by(lambda x: [f"{min(int(x.get('score') or 0), 6)}"], rows),
        "Zona turi: " + by(lambda x: [k for k in (x["kinds"] or "").split(",") if k], rows, 15),
        "Kontekst: " + by(lambda x: [k for k in (x["ctx"] or "").split(",") if k], rows, 15),
        "Coin (top): " + by(lambda x: [x["sym"]], rows, 12),
    ])


_OAI_LOG = {"at": 0.0}


async def oai_stats(fresh: bool = False) -> dict:
    if not fresh and time.time() - _OAI_ST["at"] < 1800:
        return _OAI_ST
    try:
        rows = await db.oai_track_closed(int(time.time() * 1000) - 30 * 86_400_000)
    except Exception:
        log.info("oai statistika", exc_info=True)
        return _OAI_ST
    agg = lambda L: {"n": len(L), "wr": round(100 * sum(1 for x in L if (x["r"] or 0) > 0) / len(L)), "ar": round(sum(x["r"] or 0 for x in L) / len(L), 2)} if L else None
    T: dict = {}
    K: dict = {}
    for x in rows:
        T.setdefault(x["tf"], []).append(x)
        for k in filter(None, (x["kinds"] or "").split(",")):
            K.setdefault(k, []).append(x)
    allwr = (sum(1 for x in rows if (x["r"] or 0) > 0) / len(rows)) if rows else 0
    W = {}
    for k, L in K.items():
        if len(L) >= 20 and allwr > 0:
            wr = sum(1 for x in L if (x["r"] or 0) > 0) / len(L)
            W[k] = round(min(1.5, max(0.6, wr / allwr)), 2)
    _OAI_ST.update(at=time.time(), tf={t: agg(L) for t, L in T.items()}, k={k: agg(L) for k, L in K.items()}, w=W,
                   all=agg(rows))
    if fresh and time.time() - _OAI_LOG["at"] > 6 * 3600:       # 663: 6 soatda bir — logda tekshirish uchun
        _OAI_LOG["at"] = time.time()
        try:
            log.info("%s", oai_report(rows))
        except Exception:
            log.info("oai hisobot", exc_info=True)
    return _OAI_ST


async def oai_run(sym: str, tf: str, bg: bool = False) -> dict:
    import oflowai
    tf = _oai_tf(tf)
    key = (sym, tf)
    hit = _OAI_C.get(key)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    tms, sub = _TF_MS[tf], _OAI_SUB[tf]
    now = int(time.time() * 1000)
    start = now - now % tms - 199 * tms
    bk = await _sub_klines(sym, tf, start, now)
    sk = await _sub_klines(sym, sub, start, now)
    bars = [(c.open_ms, c.open, c.high, c.low, c.close, c.volume, getattr(c, "tb", c.volume / 2)) for c in bk]
    subs = [(c.open_ms, c.open, c.high, c.low, c.close, c.volume, getattr(c, "tb", c.volume / 2)) for c in sk]
    walls = await _oai_walls(sym)
    try:
        hl = await of_live(sym)
        ev, mins, fst = hl["ev"], sorted(hl["m"].values()), hl.get("st") or 0
    except Exception:
        ev, mins, fst = [], [], 0
    # 544: faqat ushlab turgan aysberglar; klaster darajalari (real footprint) + oldinga qaraydigan setup'lar
    eva = [e for e in ev if e.get("k") != "ice"] + oflowai.ice_active(ev, bars)
    sig, Z = oflowai.signals(bars, subs, walls, eva, tf) if bars else ([], [])
    stp, lv = [], {}
    if len(bars) > 30:
        try:
            _z, step = oflowai.zones(bars, subs, walls, eva)
            atr = oflowai._atr(bars[:-1]) or bars[-1][4] * 0.003
            Z = Z + oflowai.clusters(bars, [m for m in mins if m[0] >= bars[0][0]], fst, subs, step, bars[-1][4], atr)
            ST = await oai_stats()
            stp = oflowai.setups(bars, Z, eva, ST.get("w"))
            # 548: kontekst — OI, L/S, funding, likvidatsiyalar, katta TF, spoof, book nomutanosibligi
            ctx: dict = {}
            for kd in ("oi", "ls", "fund", "liq"):
                try:
                    ctx[kd] = await _of_get(kd, sym, tf, bg=bg) or []   # 665: fon tsikllari — bg
                except Exception:
                    ctx[kd] = []
            hb = {}
            for ht in oflowai.htf_list(tf):
                try:
                    hb[ht] = await _htf_bias(sym, ht)
                except Exception:
                    pass
            ctx["htf"] = hb
            ctx["spoof"], ctx["imb"] = _oai_book(sym)
            stp = oflowai.apply_ctx(stp, bars, ctx)
            for x in stp:
                x["stat"] = ST.get("tf", {}).get(tf)
            lv = oflowai.live(bars, ev)
            lv["htf"] = hb
            lv["fund"] = ctx["fund"][-1][1] if ctx["fund"] else None
            lv["ls"] = ctx["ls"][-1][1] if ctx["ls"] else None
            if ctx["oi"] and len(ctx["oi"]) >= 4 and ctx["oi"][-4][1]:
                lv["oi"] = round((ctx["oi"][-1][1] / ctx["oi"][-4][1] - 1) * 100, 2)
            for x in stp:
                if x["st"] == "go":
                    try:
                        await db.oai_track_add(sym, tf, x, bars[-1][0], tms)
                    except Exception:
                        log.info("oai_track yozilmadi", exc_info=True)
        except Exception:
            log.info("Avto tahlil setup (%s %s)", sym, tf, exc_info=True)
    res = {"tf": tf, "sig": sig, "zones": Z, "setups": stp, "live": lv, "bias": oflowai.bias(bars), "px": bars[-1][4] if bars else None,
           "stat": (_OAI_ST.get("tf") or {}).get(tf)}
    _OAI_C[key] = (time.time(), res)
    if len(_OAI_C) > 200:
        for k in sorted(_OAI_C, key=lambda k: _OAI_C[k][0])[:50]:
            _OAI_C.pop(k, None)
    return res


async def api_oai(request):
    """531: avto tahlil (Pro): {sym, tf} → grafik TF zonalari va signallari + 15m/1h/4h yo'nalishi va oxirgi signallari."""
    body, uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    if not (await pro_status(uid))["on"]:
        return web.json_response({"pro": False}, headers=NO_CACHE)
    tf = str(body.get("tf") or "1h")
    if tf not in _TF_MS:
        raise web.HTTPBadRequest()
    main = await oai_run(sym, tf)
    mtf = {}
    for t2 in OAI_MTF:
        try:
            r2 = main if t2 == main["tf"] else await oai_run(sym, t2)
            sp = r2.get("setups") or []
            mtf[t2] = {"bias": r2["bias"], "last": r2["sig"][-1] if r2["sig"] else None,
                       "go": next((x for x in sp if x["st"] == "go"), None) or next((x for x in sp if x["st"] == "zone"), None)}
        except Exception:
            log.info("Avto tahlil (%s %s)", sym, t2, exc_info=True)
    return web.json_response({"pro": True, **main, "mtf": mtf}, headers=NO_CACHE)


async def api_oaisub(request):
    """533: avto tahlil signallarini botga yuborish obunasi (Pro): {op: set|del, sym}. Har foydalanuvchiga ≤10 coin."""
    body, uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    if body.get("op") == "del":
        await db.oai_sub_del(uid, sym)
        return web.json_response({"ok": True}, headers=NO_CACHE)
    if not (await pro_status(uid))["on"]:
        return web.json_response({"ok": False, "pro": False}, headers=NO_CACHE)
    await db.oai_sub_set(uid, sym)
    return web.json_response({"ok": True}, headers=NO_CACHE)


_OAIT = {
    "uz": {"h": "<b>{s}</b> · avto tahlil · {tf}", "e": "Kirish", "z": "Zonalar", "c": "Tasdiq", "sc": "ball",
           "abs": "absorbsiya", "div": "delta divergensiya", "flip": "delta burilishi", "ice": "aysberg", "rabs": "real absorbsiya",
           "lvn": "ochiq joy (LVN)", "wall": "devor", "cpoc": "klaster POC", "dlt": "daraja deltasi", "stk": "stacked imbalans",
           "dnow": "joriy delta", "zn": "Zona (hozir narx shu yerda)", "note": "Bu moliyaviy maslahat emas — order flow modeli signali.", "off": "O'chirish: /aistop"},
    "ru": {"h": "<b>{s}</b> · автоанализ · {tf}", "e": "Вход", "z": "Зоны", "c": "Подтверждение", "sc": "балл",
           "abs": "абсорбция", "div": "дельта-дивергенция", "flip": "разворот дельты", "ice": "айсберг", "rabs": "реальная абсорбция",
           "lvn": "пустота (LVN)", "wall": "стена", "cpoc": "кластерный POC", "dlt": "дельта уровня", "stk": "stacked-имбаланс",
           "dnow": "текущая дельта", "zn": "Зона (цена сейчас здесь)", "note": "Не финансовый совет — сигнал модели ордер-флоу.", "off": "Отключить: /aistop"},
    "en": {"h": "<b>{s}</b> · auto analysis · {tf}", "e": "Entry", "z": "Zones", "c": "Confirmation", "sc": "score",
           "abs": "absorption", "div": "delta divergence", "flip": "delta flip", "ice": "iceberg", "rabs": "real absorption",
           "lvn": "gap (LVN)", "wall": "wall", "cpoc": "cluster POC", "dlt": "level delta", "stk": "stacked imbalance",
           "dnow": "current delta", "zn": "Zone (price is here now)", "note": "Not financial advice — order flow model signal.", "off": "Turn off: /aistop"},
}


async def oai_loop(_app=None):
    """533: har 5 daqiqada obuna bo'lingan coinlar uchun 15m/1h/4h avto tahlil; yangi signal (oxirgi 2 sham ichida, avval
    yuborilmagan) — botga. Faqat Pro foydalanuvchilar (Pro tugasa — yuborilmaydi)."""
    import notify

    async def run():
        await asyncio.sleep(120)
        while True:
            try:
                rows = await db.oai_subs_all()
                langs: dict = {}
                for row in rows:
                    uid, sym = row["user_id"], row["sym"]
                    if not (await pro_status(uid))["on"]:
                        continue
                    try:
                        last = json.loads(row["last"] or "{}")
                    except ValueError:
                        last = {}
                    changed = False
                    for tf in OAI_MTF:
                        try:
                            res = await oai_run(sym, tf, bg=True)
                        except Exception:
                            log.info("Avto tahlil (fon) %s %s", sym, tf, exc_info=True)
                            continue
                        # 544: botga — o'tgan signal emas, HOZIR tasdiqlangan setup (narx zonada + absorbsiya/delta)
                        sent = last.get("sent") or []
                        fresh = [x for x in res.get("setups") or [] if x["st"] == "go" and f"{tf}:{x['side']}:{x['lo']:.6g}" not in sent]
                        if not fresh:
                            continue
                        s_ = fresh[0]
                        last["sent"] = (sent + [f"{tf}:{s_['side']}:{s_['lo']:.6g}"])[-40:]
                        changed = True
                        if not last.get("_init"):
                            continue                  # obunadan keyingi birinchi aylanish — eski signal yuborilmaydi
                        if uid not in langs:
                            langs[uid] = i18n.normalize(await db.get_user_lang(uid))
                        T = _OAIT.get(langs[uid], _OAIT["en"])
                        f8 = lambda v: f"{v:,.8g}".replace(",", " ")
                        msg = "\n".join([
                            T["h"].format(s=sym[:-4], tf=tf) + f" · <b>{'LONG' if s_['side'] == 'long' else 'SHORT'}</b> · {T['sc']} {s_['score']}",
                            f"{T['zn']}: {f8(s_['lo'])} – {f8(s_['hi'])}",
                            f"{T['e']}: {f8(s_['e'])}", f"SL: {f8(s_['sl'])}",
                            "TP: " + " / ".join(f8(v) for v in s_["tp"]) + f"  (R:R {s_['rr']})",
                            f"{T['z']}: " + ", ".join(T.get(z, z.upper()) for z in s_["why"]),
                            f"{T['c']}: " + ", ".join(T.get(c, c) for c in s_["conf"]),
                            f"<i>{T['note']}</i>", T["off"]])
                        # 572: «Ilovada ochish» — aynan shu tahlil: tanga, TF va setup (zona/kirish/SL/TP) havolada
                        g8 = lambda v: f"{v:.8g}"
                        oq = ",".join([s_["side"], g8(s_["lo"]), g8(s_["hi"]), g8(s_["e"]), g8(s_["sl"])] + [g8(v) for v in s_["tp"][:3]])
                        await notify.send(uid, msg, langs[uid], f"/app?sym={sym[:-4]}&tf={tf}&oai={oq}")
                    if not last.get("_init"):
                        last["_init"] = 1
                        changed = True
                    if changed:
                        await db.oai_sub_last(uid, sym, json.dumps(last))
            except Exception:
                log.info("Avto tahlil signallari", exc_info=True)
            await asyncio.sleep(300)
    asyncio.get_running_loop().create_task(run())


async def cex_reseal(_app=None):
    """549: EXCH_ENC_KEY o'rnatilgan bo'lsa — eski (bot tokenidan olingan kalit bilan) shifrlangan birja kalitlarini
    yangi kalit bilan qayta shifrlaydi (bir marta; keyingi ishga tushishda hammasi yangi — hech narsa qilmaydi)."""
    import cex
    if not os.getenv("EXCH_ENC_KEY"):
        return
    n = bad = 0
    try:
        async with db.pool().acquire() as c:
            rows = await c.fetch("SELECT user_id, exchange, key_enc, secret_enc, pass_enc FROM cex_keys")
            for r_ in rows:
                if cex.sealed_with_current(r_["key_enc"]):
                    continue
                try:
                    k, sc = cex.unseal(r_["key_enc"]), cex.unseal(r_["secret_enc"])
                    p_ = cex.unseal(r_["pass_enc"]) if r_["pass_enc"] else None
                except Exception:
                    bad += 1
                    continue
                await c.execute("UPDATE cex_keys SET key_enc=$3, secret_enc=$4, pass_enc=$5 WHERE user_id=$1 AND exchange=$2 "
                                "AND key_enc=$6", r_["user_id"], r_["exchange"], cex.seal(k), cex.seal(sc),
                                cex.seal(p_) if p_ else None, r_["key_enc"])
                n += 1
        log.warning("Birja kalitlari yangi shifr kaliti bilan qayta shifrlandi: %s ta, ochilmadi: %s ta", n, bad)
    except Exception:
        log.exception("cex_reseal")


_TRACK_SYMS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")


async def oai_track_loop(_app=None):
    """548: har 5 daqiqada — asosiy coinlar + obunalar + oxirgi so'ralganlar uchun 15m/1h/4h avto tahlil (tasdiqlangan
    setup'lar oai_track'ga yoziladi); ochiq setup'lar natijasi (SL / TP1 / muddat) tekshiriladi; statistika yangilanadi."""
    import oflowai

    async def run():
        await asyncio.sleep(180)
        while True:
            try:
                syms = list(_TRACK_SYMS)
                try:
                    syms += [r_["sym"] for r_ in await db.oai_subs_all()]
                except Exception:
                    pass
                syms += [k[0] for k in list(_OAI_C)]
                seen = []
                for sy in syms:
                    if sy not in seen:
                        seen.append(sy)
                for sy in seen[:20]:
                    for tf in OAI_MTF:
                        try:
                            await oai_run(sy, tf, bg=True)
                        except Exception:
                            log.info("oai_track run %s %s", sy, tf, exc_info=True)
                        await asyncio.sleep(0.5)
                now = int(time.time() * 1000)
                for row in await db.oai_track_open():
                    try:
                        tms = _TF_MS[row["tf"]]
                        bk = await _sub_klines(row["sym"], row["tf"], row["t0"], now)
                        bars = [(c.open_ms, c.open, c.high, c.low, c.close, c.volume, 0.0) for c in bk]
                        res = oflowai.track_eval(row, bars)
                        if res is None and now - row["t0"] > 60 * tms:
                            res = ("exp", 0.0, now)
                        if res:
                            await db.oai_track_close(row["id"], res[0], res[1], res[2])
                    except Exception:
                        log.info("oai_track baho %s", row.get("id"), exc_info=True)
                await oai_stats(fresh=True)
            except Exception:
                log.info("oai_track_loop", exc_info=True)
            await asyncio.sleep(300)
    asyncio.get_running_loop().create_task(run())


def _usdt_inv_json(inv) -> dict:
    """540: to'lov sahifasi ma'lumoti — summa, manzil, QR (SVG), muddat (soniya)."""
    import io
    import qrcode
    import qrcode.image.svg
    addr = config.USDT_TRC20_ADDR if inv["net"] == "TRC20" else config.USDT_BEP20_ADDR
    buf = io.BytesIO()
    qrcode.make(addr, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=1).save(buf)
    ks = set(inv.keys())
    g = lambda k, d=None: inv[k] if k in ks else d   # noqa: E731 — dict ham, asyncpg Record ham
    exp = g("expires")
    return {"ok": True, "id": inv["id"], "amount": float(inv["amount"]), "net": inv["net"], "plan": inv["plan"], "addr": addr,
            "qr": buf.getvalue().decode(), "left": max(0, int(exp.timestamp() - time.time())) if exp else 3600, "total": 3600,
            "st": g("status", "pending"), "claim": g("claim_tx")}


USDT_SCAN_STALE, USDT_SCAN_SLEEP = 300, 15


async def usdt_scan_loop(_app=None):
    """540: BSC skaneri — har 15 s (Dip Funded risk worker kabi). Manzil sozlanmagan bo'lsa ishlamaydi."""
    import usdtpay

    async def run():
        await asyncio.sleep(USDT_SCAN_SLEEP * 2)
        warned, ok_at = 0.0, time.time()
        while True:
            if config.USDT_BEP20_ADDR:
                try:
                    n = await usdtpay.scan_once()
                    ok_at = time.time()
                    if n:
                        log.info("USDT skaner: %s ta o'tkazma", n)
                except Exception as e:
                    # 695: bitta aylanish yiqilsa keyingisi o'sha bloklarni qayta o'qiydi (to'lov yo'qolmaydi) —
                    # ogohlantirish faqat 5 daqiqa birorta muvaffaqiyatli aylanish bo'lmasa (to'lovlar kechikmoqda)
                    if time.time() - ok_at > USDT_SCAN_STALE and time.time() - warned > 600:
                        warned = time.time()
                        log.warning("USDT skaner: %d daqiqa ishlamayapti — %s", (time.time() - ok_at) // 60, e)
                    else:
                        log.info("USDT skaner: %s", e)
            await asyncio.sleep(USDT_SCAN_SLEEP)
    asyncio.get_running_loop().create_task(run())


async def api_pro(request):
    """529: Pro holati va bepul tarif cheklovlari. 532: {op: "buy", plan} — Telegram Stars hisob-faktura havolasi."""
    body, uid = await _body(request)
    plans = [{"code": k, "name": v[0], "days": v[1], "usd": v[2], "stars": config.plan_stars(k)} for k, v in config.PRO_PLANS.items()]
    nets = [n for n, a in (("TRC20", config.USDT_TRC20_ADDR), ("BEP20", config.USDT_BEP20_ADDR)) if a]
    if body.get("op") == "usdt_new":                       # 538: USDT hisob-fakturasi (noyob summa)
        code, net = str(body.get("plan") or ""), str(body.get("net") or "")
        if code not in config.PRO_PLANS or net not in nets:
            raise web.HTTPBadRequest()
        try:
            inv = await db.usdt_invoice_new(uid, code, net, config.PRO_PLANS[code][2])
        except ValueError:
            return web.json_response({"ok": False, "err": "rate"}, status=429, headers=NO_CACHE)
        return web.json_response(_usdt_inv_json(dict(inv, net=net, status="pending", plan=code)), headers=NO_CACHE)
    if body.get("op") in ("usdt_status", "usdt_cancel"):   # 540: holat (so'rovli kuzatuv) / bekor qilish
        try:
            inv = await db.usdt_invoice_get(int(body.get("id") or 0), uid)
        except (TypeError, ValueError):
            inv = None
        if not inv:
            raise web.HTTPNotFound()
        if body.get("op") == "usdt_cancel" and not inv["paid_at"]:
            await db.usdt_invoice_update(inv["id"], status="cancelled")
            return web.json_response({"ok": True, "st": "cancelled"}, headers=NO_CACHE)
        st = "paid" if inv["paid_at"] else inv["status"]
        if st == "pending" and inv["expires"] and inv["expires"].timestamp() < time.time():
            st = "expired"
        return web.json_response({"ok": True, "st": st}, headers=NO_CACHE)
    if body.get("op") in ("bpay_new", "bpay_status"):      # 704: Binance Pay (merchant)
        import bpay
        if body.get("op") == "bpay_status":
            try:
                inv = await db.usdt_invoice_get(int(body.get("id") or 0), uid)
            except (TypeError, ValueError):
                inv = None
            if not inv or inv["net"] != bpay.NET:
                raise web.HTTPNotFound()
            if not inv["paid_at"] and inv["status"] == "pending" and await bpay.refresh(inv):
                inv = await db.usdt_invoice_get(inv["id"], uid)
            st = "paid" if inv["paid_at"] else inv["status"]
            if st == "pending" and inv["expires"] and inv["expires"].timestamp() < time.time():
                st = "expired"
            if st == "paid":
                _PRO_C.pop(uid, None)
            return web.json_response({"ok": True, "st": st}, headers=NO_CACHE)
        code = str(body.get("plan") or "")
        test = code == bpay.TEST_PLAN                       # 705: admin sinovi 1 USDT
        if not test and code not in config.PRO_PLANS or test and uid not in config.ADMIN_IDS:
            raise web.HTTPBadRequest()
        if not bpay.available(uid):
            return web.json_response({"ok": False, "err": "off"}, headers=NO_CACHE)
        try:
            inv = await db.bpay_invoice_new(uid, code, bpay.TEST_USD if test else config.PRO_PLANS[code][2])
        except ValueError:
            return web.json_response({"ok": False, "err": "rate"}, status=429, headers=NO_CACHE)
        try:
            res = await bpay.create(inv, _SITE + "/app", _SITE + "/api/bpay/webhook")
        except Exception as e:
            log.warning("Binance Pay: buyurtma yaratilmadi (hisob #%s): %s", inv["id"], str(e)[:300])
            await db.usdt_invoice_update(inv["id"], status="cancelled")
            return web.json_response({"ok": False, "err": "provider"}, headers=NO_CACHE)
        await db.usdt_invoice_update(inv["id"], claim_tx=res["merchantTradeNo"])
        ua = request.headers.get("User-Agent", "").lower()
        mob = any(k in ua for k in ("iphone", "ipad", "android", "mobile"))
        url = (res.get("universalUrl") if mob else None) or res.get("checkoutUrl") or res.get("universalUrl") or ""
        return web.json_response({"ok": bool(url), "id": inv["id"], "url": url, "amount": float(inv["amount"])}, headers=NO_CACHE)
    if body.get("op") == "usdt_open":                      # 539: kutilayotgan (to'lanmagan) hisob — TxID keyinroq kiritiladi
        inv = await db.usdt_invoice_open(uid)
        if not inv or inv["net"] not in nets:
            return web.json_response({"ok": False}, headers=NO_CACHE)
        return web.json_response(_usdt_inv_json(inv), headers=NO_CACHE)
    if body.get("op") == "usdt_check":                     # 538: tx hash bo'yicha blokcheynda tekshirish
        import usdtpay
        try:
            inv = await db.usdt_invoice_get(int(body.get("id") or 0), uid)
        except (TypeError, ValueError):
            inv = None
        if not inv:
            raise web.HTTPNotFound()
        if inv["paid_at"]:
            return web.json_response({"ok": True, "st": "ok", "done": True}, headers=NO_CACHE)
        tx = usdtpay.tx_ok(inv["net"], str(body.get("tx") or ""))
        if not tx:
            return web.json_response({"ok": False, "st": "badtx"}, headers=NO_CACHE)
        if inv["net"] == "BEP20":                          # 540: Dip Funded kabi — skaner bilan bog'lash / receipt
            st = await usdtpay.claim(inv, tx)
            if st == "ok":
                _PRO_C.pop(uid, None)
            return web.json_response({"ok": st == "ok", "st": st}, headers=NO_CACHE)
        addr = config.USDT_TRC20_ADDR if inv["net"] == "TRC20" else config.USDT_BEP20_ADDR
        st, info = await usdtpay.verify(inv["net"], tx, addr, float(inv["amount"]), inv["created"].timestamp() - 600)
        if st != "ok":
            return web.json_response({"ok": False, "st": st, "got": info.get("got")}, headers=NO_CACHE)
        name, days, _usd = config.PRO_PLANS[inv["plan"]]
        until = await db.pro_pay(f"usdt:{inv['net']}:{tx}", uid, inv["plan"], int(round(float(inv["amount"]) * 100)), days)
        if until is None:
            return web.json_response({"ok": False, "st": "used"}, headers=NO_CACHE)
        await db.usdt_invoice_paid(inv["id"], tx)
        _PRO_C.pop(uid, None)
        log.info("USDT to'lovi: uid=%s tarif=%s %s %.4f", uid, inv["plan"], inv["net"], info.get("got") or 0)
        return web.json_response({"ok": True, "st": "ok", "until": int(until.timestamp())}, headers=NO_CACHE)
    if body.get("op") == "buy":
        # 675: Telegram Stars — faqat Telegram ichida (bot / mini-ilova). Sayt, brauzer va kompyuter/mobil ilova
        # (`desk.` sessiyasi) — faqat USDT (egasi qarori; do'kon qoidalari ham tashqi raqamli to'lovni cheklaydi)
        import web as _w
        # 683: Telegram'siz hisob (Telegram ulangan bo'lsa ham) — Stars to'lovini bot Telegram ID'ga yozadi, hisobga emas
        if str(body.get("initData") or "").startswith("desk.") or uid >= _w.EXT_BASE:
            return web.json_response({"ok": False, "err": "tg_only"}, headers=NO_CACHE)
        code = str(body.get("plan") or "")
        if code not in config.PRO_PLANS:
            raise web.HTTPBadRequest()
        name, days, usd = config.PRO_PLANS[code]
        lang = i18n.normalize(await db.get_user_lang(uid))
        dur = {"uz": f"{days} kun", "ru": f"{days} дн.", "en": f"{days} days"}.get(lang, f"{days} days") if code != "life" else \
            {"uz": "umrbod", "ru": "навсегда", "en": "lifetime"}.get(lang, "lifetime")
        import httpx
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r_ = await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/createInvoiceLink", json={
                    "title": f"Trade Controller {name}", "description": f"{name} — {dur} (${usd:g})",
                    "payload": f"pro:{code}:{uid}", "currency": "XTR",
                    "prices": [{"label": f"{name} ({dur})", "amount": config.plan_stars(code)}]})
            j = r_.json()
        except Exception as e:
            log.warning("Stars hisob-fakturasi yaratilmadi: %s", type(e).__name__)
            return web.json_response({"ok": False}, headers=NO_CACHE)
        return web.json_response({"ok": bool(j.get("ok")), "url": j.get("result")}, headers=NO_CACHE)
    st = await pro_status(uid, fresh=bool(body.get("fresh")))
    return web.json_response({**st, "ind_max": FREE_IND_MAX, "dom_days": FREE_DOM_DAYS, "alert_max": config.FREE_ALERT_MAX,
                              "plans": plans, "usdt": nets, "nost": uid >= _EXT0,
                              "bpay": __import__("bpay").available(uid),
                              "bpay_test": __import__("bpay").enabled() and uid in config.ADMIN_IDS}, headers=NO_CACHE)


async def bpay_webhook(request):
    """704: Binance Pay → biz (imzo RSA-SHA256, Binance sertifikati bilan tekshiriladi)."""
    import bpay
    status, out = await bpay.webhook(request.headers, await request.read())
    return web.json_response(out, status=status)


async def api_me(request):
    _, uid = await _body(request)
    rows = await db.user_manage_workspaces(uid)
    lang = i18n.normalize(await db.get_user_lang(uid))
    out = []
    for w in rows:
        n = len(await db.live_signals(w["id"]))
        out.append({
            "id": w["id"], "name": w["name"], "type": w["type"],
            "channel": bool(w["is_channel"]), "open": n,
            "deposit": _f(w["deposit"]), "fut_deposit": _f(w["fut_deposit"]),
            "page": (f"/g/{w['id']}" if w["type"] == "group" and w["public"]
                     and w["public_approved"] else None),
        })
    import dipfunded
    return web.json_response({"uid": uid, "lang": lang, "ws": out,
                              "bot": request.app["bot_username"],
                              # 256: veb servisda Dip Funded kaliti yo'q (enabled() False) —
                              # havolalar faqat sayt manziliga bog'liq, hisoblarni bot beradi.
                              "df": dipfunded.site_url("/") if config.DIPFUNDED_URL else None,
                              "df_buy": dipfunded.site_url("/account/buy") if config.DIPFUNDED_URL else None,
                              "df_link": dipfunded.site_url("/account/telegram/link") if config.DIPFUNDED_URL else None,
                              # 346: Dip Funded birjalar qatorida — foydalanuvchi "uzgan"mi
                              "df_off": bool(await db.get_setting(f"dfoff:{uid}")),
                              "ntf_off": bool(await db.get_setting(f"ntf_off:{uid}")),
                              "wall_on": bool(await db.get_setting(f"wall_on:{uid}")),
                              "yr": await _recap_show(uid),
                              "rip": os.getenv("BN_PROXY_IP", "").strip() or None,      # 727: Binance uchun alohida IP
                              "pro": await pro_status(uid), "ind_max": FREE_IND_MAX, "dom_days": FREE_DOM_DAYS},
                             headers=NO_CACHE)


async def _price(r):
    try:
        return await tracker.provider(r["market"]).last_price(r["symbol"])
    except Exception:
        return None


async def api_open(request):
    body, uid = await _body(request)
    try:
        ws = await db.get_workspace(int(body.get("ws")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    rows = await db.live_signals(ws["id"])
    prices = await asyncio.gather(*(_price(r) for r in rows))
    # 360: guruh ↔ kanal — egasining ikkinchi workspace'i (signalni u yerda ham sanash)
    cp_ws = []
    if ws["type"] == "group" and ws["owner_id"] == uid:
        try:
            cp_ws = [w for w in await db.get_owned_group_workspaces(uid) if w["id"] != ws["id"]]
        except Exception:
            log.warning("Nusxa manzillari olinmadi (ws#%s)", ws["id"], exc_info=True)
    out = []
    for r, price in zip(rows, prices):
        L = r["leverage"] or 1
        entry = float(r["entry"])
        filled = float(r["filled_pct"] or 0)
        realized = float(r["realized_pct"] or 0)
        live = unreal = None
        if price and r["status"] == "ACTIVE":
            unreal = max(0.0, 1 - filled) * tracker.pnl_at(r["side"], entry, price) * L
            live = realized * L + unreal
        alloc = _f(r["alloc_amount"])
        adds = await db.signal_adds(r["id"], "PENDING")
        dep_k = ws["fut_deposit"] if (r["leverage"] or 1) > 1 else ws["deposit"]
        cp = None
        if cp_ws and r["copied_from"] is None:
            done = await db.signal_copies(r["id"])
            w = next((w for w in cp_ws if w["id"] not in done), None)
            cp = {"ws": w["id"], "name": w["name"], "ch": bool(w["is_channel"])} if w else None
        out.append({
            "cp": cp,
            "adds": [float(a["price"]) for a in adds],
            "usd": alloc is not None, "can_size": alloc is None and dep_k is not None,
            "id": r["id"], "symbol": r["symbol"], "side": r["side"], "lev": L,
            "status": r["status"], "market": r["market"], "tf": r["chart_tf"],
            "entry": entry, "sl": _f(r["sl"]),
            "tps": [float(t) for t in (r["tps"] or [])], "tp_hit": r["tp_hit"] or 0,
            "price": price, "live": live, "alloc": alloc,
            "money": (live / 100 * alloc) if (live is not None and alloc) else None,
            "filled": filled,
            # 297: birjadagidek — ochiq qism (unrealized) va qisman yopilgan qism (realized), % (leverajli)
            "unreal": unreal, "real": realized * L if r["status"] == "ACTIVE" else 0.0,
            "opened": r["opened_at"].isoformat() if r["opened_at"] else None,
            "entry_first": float(r["entry_first"]) if r["entry_first"] is not None else None,
            "marks": [{"t": _iso(m["at"]), "p": m["price"], "k": m["kind"]} for m in await db.signal_marks(r["id"])],
        })
    return web.json_response({"ws": ws["id"], "items": out}, headers=NO_CACHE)


# 241: kartadagi kichik grafik. Shamlar (market, juftlik, tf) bo'yicha
# keshlanadi — kripto 2 daqiqa, forex/aksiya 10 daqiqa (Twelve Data limiti).
_SPARK: dict[tuple, tuple[float, list]] = {}
_SPARK_SEM = asyncio.Semaphore(3)
_TFS = (("5m", 300_000), ("15m", 900_000), ("1h", 3_600_000),
        ("4h", 14_400_000), ("1d", 86_400_000))
# 281: signalga taymfreym tanlangan bo'lsa (`chart_tf`) — kichik grafik shu taymda.
_TF_MS = {"1m": 60_000, **dict(_TFS), "1w": 604_800_000,   # 392: 1w
          "2m": 120_000, "3m": 180_000, "10m": 600_000, "30m": 1_800_000, "2h": 7_200_000, "1M": 2_592_000_000}   # 404


def _spark_tf(start_ms: int, now_ms: int) -> tuple[str, int]:
    span = max(now_ms - start_ms, 3 * 3_600_000) * 1.25
    for tf, ms in _TFS:
        if span / ms <= 110:
            return tf, int(now_ms - span)
    return "1d", int(now_ms - 110 * 86_400_000)


async def _spark(r) -> list | None:
    import time as _t
    now = int(_t.time() * 1000)
    t0 = r["opened_at"] or r["created_at"]
    tf = r.get("chart_tf") if hasattr(r, "get") else None
    if tf in _TF_MS:
        begin = now - 110 * _TF_MS[tf]
    else:
        tf, begin = _spark_tf(int(t0.timestamp() * 1000), now)
    key = (r["market"], r["symbol"], tf)
    ttl = 120 if r["market"] in ("crypto", "futures", None) else 600
    hit = _SPARK.get(key)
    if hit and _t.monotonic() - hit[0] < ttl:
        return hit[1]
    async with _SPARK_SEM:
        hit = _SPARK.get(key)
        if hit and _t.monotonic() - hit[0] < ttl:
            return hit[1]
        try:
            cs = await tracker.provider(r["market"]).klines(
                r["symbol"], begin, limit=200, tf=tf, end_ms=now)
            data = [round(float(c.close), 10) for c in cs][-120:]
            mark = None
            if r["opened_at"]:
                om = int(r["opened_at"].timestamp() * 1000)
                for k, c in enumerate(cs[-120:]):
                    if c.open_ms >= om:
                        mark = k
                        break
            out = [data, mark]
        except Exception:
            log.warning("Kichik grafik shamlari olinmadi (%s)", r["symbol"], exc_info=True)
            out = None
        if out is not None:
            if len(_SPARK) > 500:
                _SPARK.clear()
            _SPARK[key] = (_t.monotonic(), out)
        return out


async def api_sighist(request):
    """300: signal tarixi — yaratildi/ochildi + guruhga ketgan hodisalar (egasi)."""
    body, uid = await _body(request)
    try:
        sig = await db.get_signal(int(body.get("sig")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    ev = [{"at": _iso(r["at"]), "text": r["text"]} for r in await db.signal_events(sig["id"])]
    return web.json_response({"created": _iso(sig["created_at"]), "opened": _iso(sig["opened_at"]),
                              "events": ev}, headers=NO_CACHE)


_CANDLES: dict = {}


# 397/398: grafik tarixi — bir so'rovda 1000 sham (Binance/MEXC spot chegarasi); `before` (ms) berilsa shundan oldingi 1000 tasi
_CN = 1000


def _src(body) -> str | None:
    """399: tarix sahifasi birinchi sahifa manbaidan olinadi (aralashmasin)."""
    v = body.get("src")
    return v if v in ("binance", "exchange", "futures") else None


def _since(body) -> int:
    """440: faqat shu vaqtdan (ms) boshlab ochilgan shamlar — ilova qolganini qurilmadagi keshdan oladi."""
    try:
        v = int(body.get("since") or 0)
    except (TypeError, ValueError):
        return 0
    return v if v > 946684800000 else 0


def _inc(rows: list, since: int) -> tuple[list, bool]:
    if since and rows and rows[0][0] <= since:
        return [r for r in rows if r[0] >= since], True
    return rows, False


def _before(body) -> int:
    try:
        b = int(body.get("before") or 0)
    except (TypeError, ValueError):
        return 0
    return b if b > 946684800000 else 0      # 2000-yildan keyingi ms


async def api_tickers(request):
    """404: watchlist — so'ralgan tangalar (asosiy nom, ≤60 ta) uchun oxirgi narx va 24 soatlik %. MEXC spot, 8 s kesh."""
    import exchange as _ex
    body, _uid = await _body(request)
    syms = body.get("syms") if isinstance(body.get("syms"), list) else []
    syms = [re.sub(r"[^A-Z0-9]", "", str(x).upper()) for x in syms[:60]]
    try:
        m = await _ex.ticker_map()
    except Exception:
        log.info("Watchlist narxlari olinmadi", exc_info=True)
        m = {}
    out = {}
    miss = []
    for b in syms:
        b0 = re.sub(r"(USDT|USDC)$", "", b) or b
        if b0 in m:
            out[b0] = [m[b0][0], round(m[b0][1], 2)]
        else:
            miss.append(b0)
    import idx as _idx
    for b0 in [x for x in miss if _idx.is_idx(x)]:    # 599: indekslar
        try:
            v = await _ix_last_of(b0) if b0 in _OFX else None    # 625: grafik bilan bir manbadan
            v = v or await _idx.last(b0)
        except Exception:
            v = None
        if v:
            out[b0] = [v[0], v[1]]
    miss = [x for x in miss if not _idx.is_idx(x)]
    if miss:                                    # 439: faqat fyuchersda bor tangalar — MEXC fyuchers narxi (24s % siz)
        fm = await _wl_fut()
        for b0 in miss:
            if b0 in fm:
                out[b0] = [fm[b0], None]
    res = {"t": out}
    # 636: juftlik kalitlari (watchlist: «CC.P@bn», «BTC@by», «XAU@ix», eski «BTC» — MEXC) — har biri o'z birjasidan;
    # birja aniq bo'lsa boshqa manba narxi qo'yilmaydi (yo'q bo'lsa — kalit javobda bo'lmaydi)
    keys = body.get("keys") if isinstance(body.get("keys"), list) else []
    if keys:
        import xex
        kout, groups = {}, {}
        for k in keys[:80]:
            m_ = re.fullmatch(r"([A-Z0-9]{1,20})(\.P)?(?:@([a-z]{2,3}))?", str(k))
            if not m_:
                continue
            b0, fut, ex = m_.group(1), bool(m_.group(2)), m_.group(3)
            groups.setdefault((ex or "mx", "p" if fut else "s"), []).append((str(k), b0))
        for (ex, mk), lst in groups.items():
            if ex == "ix":
                for k, b0 in lst:
                    # 656: indeks narxi faqat indeks manbaidan — `out` MEXC'dan (u yerda «SPX» = SPX6900 tangasi bor)
                    v = None
                    if _idx.is_idx(b0):
                        try:
                            v = await _ix_last_of(b0) if b0 in _OFX else None
                            v = v or await _idx.last(b0)
                        except Exception:
                            v = None
                    if v:
                        kout[k] = [v[0], v[1]]
                continue
            if ex == "mx" and mk == "s" and any("@" not in k for k, _ in lst):
                # 639: eski «BTC» kaliti — grafik bilan bir xil qoida (tracker.klines_any: Binance spot, narxi MEXC'dan
                # 1.5% dan ko'p farq qilsa — MEXC); qaysi manba ekani ham qaytariladi (ro'yxatda yorliq)
                bs = await xex.tickers("bn", "s")
                srcs = res.setdefault("src", {})
                for k, b0 in lst:
                    v, mv = bs.get(b0), m.get(b0)
                    if "@" in k:                         # aniq «BTC@mx» — faqat MEXC
                        if mv:
                            kout[k] = [mv[0], round(mv[1], 2)]
                        continue
                    if v and v[0] and (not mv or not mv[0] or abs(v[0] / mv[0] - 1) <= 0.015):
                        kout[k] = [v[0], round(v[1], 2) if v[1] is not None else None]
                        srcs[k] = "bn"
                    elif mv:
                        kout[k] = [mv[0], round(mv[1], 2)]
                        srcs[k] = "mx"
                continue
            if ex == "mx":
                src = m if mk == "s" else {b: [p, None] for b, p in (await _wl_fut()).items()}
            elif ex in ("bn", "by", "okx", "bg"):
                src = await xex.tickers(ex, mk)
            else:
                src = {}
            for k, b0 in lst:
                v = src.get(b0)
                if v:
                    kout[k] = [v[0], round(v[1], 2) if v[1] is not None else None]
        res["k"] = kout
    if body.get("nm"):                          # 492: Watchlist sahifasi — tangalarning to'liq nomlari
        nmap = {}
        for r in _CGM["r"] or []:
            if r[1] and r[2] and r[1] not in nmap:
                nmap[r[1]] = r[2]
        res["n"] = {b: nmap.get(b) or _CG_NAMES.get(b.lower()) for b in out if nmap.get(b) or _CG_NAMES.get(b.lower())}
    return web.json_response(res, headers=NO_CACHE)


async def _wl_fut() -> dict:
    import futures as _fu
    try:
        return {s: p for s, p in await _fu.price_list()}
    except Exception:
        return {}


# 457: kripto bozori (TradingView «Crypto market → Coins» kabi) — CoinGecko /coins/markets, 1000 tanga, 5 daqiqa kesh;
# kategoriyalar (Memes, AI, DeFi, L1, L2, RWA, Gaming, Stablecoins, ...) — har biri alohida so'rov, 6 soat kesh.
_CGM = {"at": 0.0, "r": None, "task": None, "ev": None, "used": 0.0, "t0": 0.0}
_CGC = {"at": 0.0, "m": {}}
CG_CATS = [("layer-1", "L1"), ("layer-2", "L2"), ("meme-token", "Meme"), ("artificial-intelligence", "AI"),
           ("decentralized-finance-defi", "DeFi"), ("real-world-assets-rwa", "RWA"), ("gaming", "Gaming"),
           ("stablecoins", "Stable"), ("exchange-based-tokens", "CEX"), ("decentralized-exchange", "DEX"),
           ("privacy-coins", "Privacy"), ("solana-ecosystem", "Solana")]


async def _cg_cats(cs) -> dict:
    if _CGC["m"] and time.time() - _CGC["at"] < 6 * 3600:
        return _CGC["m"]
    m: dict = {}
    for cid, lbl in CG_CATS:
        try:
            async with cs.get("https://api.coingecko.com/api/v3/coins/markets",
                              params={"vs_currency": "usd", "category": cid, "order": "market_cap_desc", "per_page": 250, "page": 1}) as r:
                if r.status != 200:
                    await asyncio.sleep(10)
                    continue
                for x in await r.json() or []:
                    m.setdefault(x.get("id"), []).append(lbl)
        except Exception:
            pass
        await asyncio.sleep(2.5)
    if m:
        _CGC.update(at=time.time(), m=m)
    else:
        _CGC["at"] = time.time() - 6 * 3600 + 900
    return _CGC["m"]


async def _cg_get(cs, params: dict):
    """CoinGecko /coins/markets — 429 (limit) bo'lsa bir marta kutib qayta urinadi; xato — None."""
    import aiohttp
    for k in range(2):
        try:
            async with cs.get("https://api.coingecko.com/api/v3/coins/markets", params=params) as r:
                if r.status == 200:
                    return await r.json() or []
                if r.status != 429 or k:
                    log.warning("CoinGecko %s (%s)", r.status, params.get("category") or params.get("page"))
                    return None
        except (aiohttp.ClientError, asyncio.TimeoutError):
            if k:
                return None
        await asyncio.sleep(12)
    return None


async def _cg_refresh() -> None:
    """491: bozor ro'yxati fonda yangilanadi (so'rov kutmaydi). Avval narxlar (4 sahifa), keyin — eskirgan bo'lsa — kategoriyalar."""
    import aiohttp
    rows: list = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as cs:
        for pg in range(1, 5):
            part = await _cg_get(cs, {"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250, "page": pg,
                                      "price_change_percentage": "1h,24h,7d,30d,1y"})
            if not part:
                break
            rows += part
            if len(part) < 250:
                break
            await asyncio.sleep(2)
        old = _CGM["r"] or []
        if rows and (len(rows) >= len(old) * 0.6 or time.time() - _CGM["at"] > 1800):
            f = lambda v: round(float(v), 8) if v is not None else None
            _CGM["r"] = [[x.get("market_cap_rank"), str(x.get("symbol") or "").upper(), x.get("name"), x.get("image"),
                          f(x.get("current_price")), f(x.get("price_change_percentage_1h_in_currency")),
                          f(x.get("price_change_percentage_24h_in_currency")), f(x.get("price_change_percentage_7d_in_currency")),
                          f(x.get("price_change_percentage_30d_in_currency")), f(x.get("price_change_percentage_1y_in_currency")),
                          f(x.get("market_cap")), f(x.get("total_volume")), f(x.get("circulating_supply")),
                          f(x.get("max_supply")), f(x.get("ath")), f(x.get("ath_change_percentage")),
                          f(x.get("high_24h")), f(x.get("low_24h")), f(x.get("fully_diluted_valuation")), x.get("id")] for x in rows]
            _CGM["at"] = time.time()
        if _CGM["r"] is not None and _CGM["ev"]:
            _CGM["ev"].set()                    # kutayotgan so'rov kategoriyalarni kutmaydi
        if _CGM["r"] and time.time() - _CGC["at"] >= 6 * 3600:
            await _cg_cats(cs)


async def _cg_loop() -> None:
    """Fon: oxirgi 30 daqiqada skrinner ochilgan bo'lsa (yoki hali ma'lumot yo'q bo'lsa) — har 4 daqiqada yangilash."""
    while True:
        if _CGM["r"] is None or time.time() - _CGM["used"] < 1800:
            try:
                await _cg_refresh()
            except Exception:
                log.warning("CoinGecko bozor ma'lumoti olinmadi", exc_info=True)
        await asyncio.sleep(240 if _CGM["r"] else 60)


async def _cg_markets() -> list:
    """Keshdagi ro'yxat (kategoriyalar javob paytida qo'shiladi). Birinchi marta — fon yuklashini ≤20 s kutadi."""
    _CGM["used"] = time.time()
    if _CGM["task"] is None or _CGM["task"].done():
        _CGM["ev"] = asyncio.Event()
        _CGM["task"] = asyncio.get_running_loop().create_task(_cg_loop())
        _CGM["t0"] = time.time()
    left = 20 - (time.time() - _CGM["t0"])      # faqat ishga tushgandan keyingi dastlabki 20 s kutiladi
    if _CGM["r"] is None and left > 0:
        try:
            await asyncio.wait_for(_CGM["ev"].wait(), left)
        except asyncio.TimeoutError:
            pass
    cats = _CGC["m"]
    return [r[:19] + [cats.get(r[19], [])] for r in (_CGM["r"] or [])]


async def api_coins(request):
    """457: [[rank, tiker, nom, rasm, narx, 1s%, 24s%, 7k%, 30k%, 1y%, kapitalizatsiya, hajm, aylanmada, maks,
    ATH, ATH%, 24s yuqori, 24s past, FDV, [kategoriyalar]], ...] + `x` — birjada savdo qilinadigan tikerlar.
    491: CoinGecko hali/umuman javob bermasa — birja (MEXC) 24 soatlik ma'lumotidan zaxira ro'yxat (`fb`: 1)."""
    import exchange as _ex
    await _body(request)
    rows = await _cg_markets()
    try:
        tf = await _ex.ticker_full()
    except Exception:
        tf = []
    fb = 0
    if not rows and tf:
        fb = 1
        rows = [[None, t[0], None, None, t[1], None, t[2], None, None, None, None, t[3], None, None, None, None, t[4], t[5], None, []]
                for t in tf[:1000]]
    return web.json_response({"r": rows, "x": [r[0] for r in tf], "fb": fb},
                             headers={"Cache-Control": "private, max-age=" + ("15" if fb else "60")})


_PAPER_SYM = re.compile(r"^[A-Z0-9]{1,20}USDT$")


async def _paper_px() -> dict:
    import exchange as _ex
    try:
        return {k + "USDT": v[0] for k, v in (await _ex.ticker_map()).items()}
    except Exception:
        log.warning("Simulyator narxlari olinmadi", exc_info=True)
        return {}


def _paper_liq(side: str, entry: float, lev: int) -> float:
    # marja (izolyatsiya) to'liq yo'qolganda: ~1/lev harakat (texnik marja 0.5% hisobga)
    k = max(0.0, 1.0 / lev - 0.005)
    return entry * (1 - k) if side == "long" else entry * (1 + k)


async def paper_check(uid: int, px: dict | None = None) -> bool:
    """Simulyator: limit orderlar, TP/SL, likvidatsiya — joriy narx bilan. O'zgarish bo'lsa True (715: ovozli xabar ham shu yerdan)."""
    import notify
    async with notify.lock((uid, "paper")):
        px = px if px is not None else await _paper_px()
        pos, ords, _h = await db.paper_rows(uid)              # qulf ichida qayta o'qiladi: bir order ikki marta bajarilmasin
        ch = filled = False
        for o in ords:
            c = px.get(o["sym"])
            if c and ((o["side"] == "long" and c <= o["price"]) or (o["side"] == "short" and c >= o["price"])):
                await db.paper_fill(uid, o["id"])
                notify.ev_push(uid, "filled", o["sym"], "Paper", notify.fp(o["price"]))
                ch = filled = True
        if filled:
            pos, ords, _h = await db.paper_rows(uid)
        for p in pos:
            c = px.get(p["sym"])
            if not c:
                continue
            lg = p["side"] == "long"
            liq = _paper_liq(p["side"], p["entry"], p["lev"])
            why = None
            if (lg and c <= liq) or (not lg and c >= liq):
                why, c = "liq", liq
            elif p["sl"] and ((lg and c <= p["sl"]) or (not lg and c >= p["sl"])):
                why, c = "sl", p["sl"]
            elif p["tp"] and ((lg and c >= p["tp"]) or (not lg and c <= p["tp"])):
                why, c = "tp", p["tp"]
            if why:
                pnl = await db.paper_close(uid, p["id"], c, 1.0, why)
                if pnl is not None:
                    notify.ev_push(uid, why, p["sym"], "Paper", notify.money(pnl))
                ch = True
        return ch


async def api_ev(request):
    """715: ovozli xabarlar oqimi (long-poll, 25 s)."""
    import notify
    body, uid = await _body(request)
    try:
        since = int(body.get("since") or 0)
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    return web.json_response(await notify.ev_wait(uid, since), headers=NO_CACHE)


async def api_msgs(request):
    """731: ommaviy xabar ilovada. {seen: id} — yopildi; javob — navbatdagi ko'rilmagan xabar yoki null."""
    body, uid = await _body(request)
    if isinstance(body.get("seen"), int) and 0 < body["seen"] < 2 ** 62:
        await db.app_msg_seen(uid, body["seen"])
    r = await db.app_msg_next(uid)
    if not r:
        return web.json_response({"m": None}, headers=NO_CACHE)
    L = body.get("lang") if body.get("lang") in ("uz", "ru", "en") else "uz"
    pk = lambda s: (lambda d: d.get(L) or d.get("*") or d.get("uz") or "")(json.loads(s))
    return web.json_response({"m": {"id": r["id"], "t": pk(r["tx"]), "b": pk(r["btn"]), "u": r["url"],
                                    "img": f"/msgimg/{r['id']}" if r["pic"] else r["img"].replace("{lang}", L)}}, headers=NO_CACHE)


async def msg_img(request):
    b = await db.app_msg_img(int(request.match_info["id"]))
    if not b:
        raise web.HTTPNotFound()
    return web.Response(body=bytes(b), content_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"})


async def voice_file(request):
    name = request.match_info["name"]
    return web.FileResponse(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "voice", name),
                            headers={"Cache-Control": "no-cache" if name.endswith("js") else "public, max-age=604800"})


async def api_paper(request):
    """459: simulyator (paper trading). op: state | order {sym, side long/short, type market/limit, price?, margin, lev, tp?, sl?}
    | close {id, frac} | cancel {id} | tpsl {id, tp, sl} | reset {bal}. Har `state`da narx bo'yicha limit orderlar,
    TP/SL va likvidatsiya tekshiriladi (joriy narx bilan)."""
    body, uid = await _body(request)
    op = str(body.get("op") or "state")
    if op != "state" and not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    fl = lambda k: (float(body[k]) if body.get(k) not in (None, "") else None)
    px = await _paper_px()
    msg = ""
    try:
        if op == "order":
            sym = str(body.get("sym") or "").upper()
            side = "short" if body.get("side") in ("short", "sell") else "long"
            lev, margin = max(1, min(int(body.get("lev") or 1), 125)), fl("margin") or 0
            tp, sl, price = fl("tp"), fl("sl"), fl("price")
            if not _PAPER_SYM.match(sym) or not (0 < margin < 1e9):
                raise web.HTTPBadRequest()
            cur = px.get(sym)
            if not cur:
                return web.json_response({"ok": False, "msg": "no price"}, headers=NO_CACHE)
            await db.paper_acc(uid)
            if body.get("type") == "limit":
                if not price or price <= 0:
                    raise web.HTTPBadRequest()
                ok = await db.paper_limit(uid, sym, side, price, lev, margin, tp, sl)
            else:
                ok = await db.paper_open(uid, sym, side, cur, lev, margin, tp, sl)
            if not ok:
                return web.json_response({"ok": False, "msg": "balance"}, headers=NO_CACHE)
        elif op == "close":
            pos, _o, _h = await db.paper_rows(uid)
            p = next((x for x in pos if x["id"] == int(body.get("id"))), None)
            if p and px.get(p["sym"]):
                await db.paper_close(uid, p["id"], px[p["sym"]], float(body.get("frac") or 1), "manual")
        elif op == "cancel":
            await db.paper_cancel(uid, int(body.get("id")))
        elif op == "tpsl":
            await db.paper_tpsl(uid, int(body.get("id")), fl("tp"), fl("sl"))
        elif op == "reset":
            await db.paper_reset(uid, max(100.0, min(fl("bal") or db.PAPER_START, 10_000_000.0)))
        elif op != "state":
            raise web.HTTPBadRequest()
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    acc = await db.paper_acc(uid)
    pos, ords, hist = await db.paper_rows(uid)
    if await paper_check(uid, px):
        acc = await db.paper_acc(uid)
        pos, ords, hist = await db.paper_rows(uid)
    P, up, mg = [], 0.0, 0.0
    for p in pos:
        c = px.get(p["sym"]) or p["entry"]
        u = p["qty"] * (c - p["entry"]) * (1 if p["side"] == "long" else -1)
        up += u
        mg += p["margin"]
        P.append({"id": p["id"], "sym": p["sym"], "side": p["side"], "qty": p["qty"], "entry": p["entry"], "mark": c,
                  "lev": p["lev"], "margin": p["margin"], "upnl": u, "roi": u / p["margin"] * 100 if p["margin"] else 0,
                  "liq": _paper_liq(p["side"], p["entry"], p["lev"]), "tp": p["tp"], "sl": p["sl"], "t": int(p["at"].timestamp() * 1000)})
    om = sum(o["margin"] for o in ords)
    eq = acc["balance"] + mg + om + up
    return web.json_response({
        "ok": True, "msg": msg,
        "acc": {"bal": acc["balance"], "eq": eq, "upnl": up, "start": acc["start"], "pnl": eq - acc["start"], "used": mg + om},
        "pos": P,
        "ord": [{"id": o["id"], "sym": o["sym"], "side": o["side"], "price": o["price"], "lev": o["lev"], "margin": o["margin"],
                 "tp": o["tp"], "sl": o["sl"], "t": int(o["at"].timestamp() * 1000)} for o in ords],
        "hist": [{"sym": h["sym"], "side": h["side"], "qty": h["qty"], "entry": h["entry"], "exit": h["exit"], "lev": h["lev"],
                  "pnl": h["pnl"], "why": h["reason"], "t": int(h["at"].timestamp() * 1000)} for h in hist],
    }, headers=NO_CACHE)


async def api_screener(request):
    """455: kompyuter ilovasi — skrinner va issiqlik xaritasi: [[nom, narx, %, hajm, yuqori, past], ...] (≤1500)."""
    import exchange as _ex
    await _body(request)
    try:
        rows = await _ex.ticker_full()
    except Exception:
        log.warning("Skrinner ma'lumoti olinmadi", exc_info=True)
        rows = []
    return web.json_response({"r": rows[:1500]}, headers={"Cache-Control": "private, max-age=15"})


_ECON = {"at": 0.0, "r": None}


async def api_econ(request):
    """455: kompyuter ilovasi — AQSH iqtisodiy taqvimi (Forex Factory, High/Medium), 10 daqiqa kesh."""
    import econcalendar
    await _body(request)
    if _ECON["r"] is None or time.time() - _ECON["at"] > 600:
        ev = await econcalendar.fetch_all()          # 457: hamma davlatlar va ta'sir darajalari (ilova filtrlaydi)
        if ev or _ECON["r"] is None:
            _ECON["r"] = [{"t": e["title"], "tu": econcalendar.title_uz(e["title"]), "at": int(e["when"].timestamp() * 1000),
                           "c": e["country"], "f": e["forecast"], "p": e["previous"], "a": e["actual"], "im": e["impact"]} for e in ev]
        _ECON["at"] = time.time()
    return web.json_response({"r": _ECON["r"]}, headers=NO_CACHE)


_DESK_HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desk.html")
_DESK_PC: dict = {}


# 618: Web versiya — telefon/kompyuterga ilova sifatida o'rnatish (PWA): manifest va belgilar
_PWA_ICONS: dict = {}


def _pwa_icon(name: str) -> bytes | None:
    """`desktop/icon.png` dan: 180 (iOS), 192, 512 va m512 (maskable — to'q fonda 78%)."""
    if name in _PWA_ICONS:
        return _PWA_ICONS[name]
    sz = {"180": 180, "192": 192, "512": 512, "m512": 512}.get(name)
    if not sz:
        return None
    from PIL import Image
    import io as _io
    src = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "desktop", "icon.png")).convert("RGBA")
    src = src.crop((212, 212, 812, 812))    # ichki qism (yumaloq ramkasiz) — tizim o'zi yumaloqlaydi
    bg = Image.new("RGBA", (sz, sz), (0, 0, 0, 255))
    k = int(sz * (0.7 if name == "m512" else 0.84))
    ic = src.resize((k, k), Image.LANCZOS)
    bg.alpha_composite(ic, ((sz - k) // 2, (sz - k) // 2))
    out = _io.BytesIO()
    bg.convert("RGB").save(out, "PNG", optimize=True)
    _PWA_ICONS[name] = out.getvalue()
    return _PWA_ICONS[name]


async def pwa_icon(request):
    b = _pwa_icon(request.match_info["name"])
    if not b:
        raise web.HTTPNotFound()
    return web.Response(body=b, content_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


async def pwa_manifest(request):
    m = {"name": "Trade Controller", "short_name": "Trade Controller", "id": "/app?desk=1",
         "description": "Grafik, birjalar, signallar, DIP va Dip Funded — bitta ilovada",
         "start_url": "/app?desk=1", "scope": "/", "display": "standalone", "orientation": "any",
         "background_color": "#050506", "theme_color": "#050506", "lang": "uz",
         "icons": [{"src": "/pwa/192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                   {"src": "/pwa/512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                   {"src": "/pwa/m512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}
    return web.json_response(m, content_type="application/manifest+json", headers={"Cache-Control": "public, max-age=3600"})


async def web_entry(request):
    """616: Web versiya — brauzerda to'liq ilova (kompyuter ilovasi bilan bir xil sessiya: Telegram orqali kod bilan kirish).
    Katta ekranda /desk (tablar), telefonda mobil ko'rinish — buni sahifaning o'zi hal qiladi."""
    raise web.HTTPFound("/app?desk=1")


async def desk_page(request):
    """455: kompyuter ilovasi qobig'i — tablar, bosh sahifa (plitkalar), skrinner, issiqlik xaritasi, taqvim;
    grafik va ilova bo'limlari tab ichida /app?desk=1&emb=1 (iframe)."""
    import gzip as _gz
    st = os.stat(_DESK_HTML).st_mtime
    c = _DESK_PC.get("c")
    if not c or c[0] != st:
        with open(_DESK_HTML, "rb") as fh:
            raw = fh.read().replace(b"__COINS__", json.dumps(COINS).encode())
        # 456: birja logolari (rasmiy belgilar) — Mini App'dagi CEX/CXL/cexMeta/cexBadge bo'lagi aynan qo'yiladi
        i, j = PAGE.find("var CEX=["), PAGE.find("var CXN=0;")
        raw = raw.replace(b"__CXL__", (PAGE[i:j] + "var CXN=0;" if 0 <= i < j else "").encode())
        c = _DESK_PC["c"] = (st, raw, _gz.compress(raw, 6), '"d%d"' % int(st))
    hdr = {"Cache-Control": "no-cache", "ETag": c[3], "Vary": "Accept-Encoding"}
    if c[3] in request.headers.get("If-None-Match", ""):
        return web.Response(status=304, headers=hdr)
    if "gzip" in request.headers.get("Accept-Encoding", ""):
        return web.Response(body=c[2], content_type="text/html", charset="utf-8", headers={**hdr, "Content-Encoding": "gzip"})
    return web.Response(body=c[1], content_type="text/html", charset="utf-8", headers=hdr)


async def api_wllist(request):
    """440: watchlist qidiruvi uchun barcha USDT juftliklari bitta ro'yxatda — ilova 1 soat qurilmada saqlab, o'zi qidiradi.
    [[nom, narx, 24s %|null, faqat_fyuchers 0/1], ...] hajm tartibida."""
    import exchange as _ex
    await _body(request)
    try:
        sp = await _ex.price_list()
    except Exception:
        sp = []
    try:
        tm = await _ex.ticker_map()
    except Exception:
        tm = {}
    fu = await _wl_fut()
    out, seen = [], set()
    # 556: 5-ustun — futures'da ham bormi (Futures tabi faqat «faqat futures» emas, BARCHA perpetual juftliklarni ko'rsatsin)
    for s_, p_ in sp:
        if s_ not in seen:
            seen.add(s_)
            out.append([s_, tm[s_][0] if s_ in tm else p_, round(tm[s_][1], 2) if s_ in tm else None, 0, 1 if s_ in fu else 0])
    for s_, p_ in fu.items():
        if s_ not in seen:
            seen.add(s_)
            out.append([s_, p_, None, 1, 1])
    return web.json_response({"r": out, "v": 2}, headers={"Cache-Control": "private, max-age=600"})


# 557: AQSh aksiyalari (MEXC) — spot: tokenlashtirilgan (Ondo «…ON», xStocks «…X»), futures: aksiya perpetual kontraktlari.
_STK_NAMES = {
    "AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA", "AMZN": "Amazon", "GOOGL": "Alphabet (Google)", "GOOG": "Alphabet (Google)",
    "META": "Meta Platforms", "TSLA": "Tesla", "AVGO": "Broadcom", "NFLX": "Netflix", "AMD": "AMD", "PLTR": "Palantir",
    "COIN": "Coinbase", "MSTR": "Strategy", "HOOD": "Robinhood", "CRCL": "Circle", "ORCL": "Oracle", "INTC": "Intel",
    "MU": "Micron", "TSM": "TSMC", "ARM": "Arm Holdings", "QCOM": "Qualcomm", "SMCI": "Super Micro", "ADBE": "Adobe",
    "CRM": "Salesforce", "UBER": "Uber", "SHOP": "Shopify", "PYPL": "PayPal", "SQ": "Block", "XYZ": "Block", "BABA": "Alibaba",
    "JPM": "JPMorgan Chase", "BAC": "Bank of America", "GS": "Goldman Sachs", "V": "Visa", "MA": "Mastercard",
    "WMT": "Walmart", "COST": "Costco", "KO": "Coca-Cola", "PEP": "PepsiCo", "MCD": "McDonald's", "NKE": "Nike",
    "DIS": "Disney", "BA": "Boeing", "XOM": "Exxon Mobil", "CVX": "Chevron", "JNJ": "Johnson & Johnson", "PFE": "Pfizer",
    "LLY": "Eli Lilly", "UNH": "UnitedHealth", "NVO": "Novo Nordisk", "MRNA": "Moderna", "IBM": "IBM", "CSCO": "Cisco",
    "MRVL": "Marvell", "ASML": "ASML", "SNOW": "Snowflake", "NET": "Cloudflare", "CRWD": "CrowdStrike", "PANW": "Palo Alto",
    "RDDT": "Reddit", "RBLX": "Roblox", "ABNB": "Airbnb", "SPOT": "Spotify", "SBUX": "Starbucks", "GME": "GameStop",
    "AMC": "AMC", "RIVN": "Rivian", "LCID": "Lucid", "NIO": "NIO", "F": "Ford", "GM": "General Motors", "BRK.B": "Berkshire Hathaway",
    "BRKB": "Berkshire Hathaway", "SPCX": "SpaceX", "IONQ": "IonQ", "RGTI": "Rigetti", "QBTS": "D-Wave", "OKLO": "Oklo",
    "BE": "Bloom Energy", "VST": "Vistra", "CEG": "Constellation Energy", "ETN": "Eaton", "MP": "MP Materials",
    "APP": "AppLovin", "DELL": "Dell", "ANET": "Arista", "TXN": "Texas Instruments", "LRCX": "Lam Research", "AMAT": "Applied Materials",
    "SPY": "S&P 500 ETF", "QQQ": "Nasdaq-100 ETF", "IWM": "Russell 2000 ETF", "DIA": "Dow Jones ETF", "GLD": "Gold ETF",
    "SLV": "Silver ETF", "TLT": "20+Y Treasury ETF", "IBIT": "iShares Bitcoin ETF", "SOXX": "Semiconductor ETF", "SMH": "Semiconductor ETF",
    "VOO": "Vanguard S&P 500", "VTI": "Vanguard Total Market", "ARKK": "ARK Innovation", "CIRCLE": "Circle", "SNDK": "SanDisk",
    "WDC": "Western Digital", "STX": "Seagate", "CRWV": "CoreWeave", "NBIS": "Nebius", "SOFI": "SoFi", "GLXY": "Galaxy Digital",
    "BMNR": "BitMine", "SBET": "SharpLink", "MARA": "MARA Holdings", "RIOT": "Riot Platforms", "CLSK": "CleanSpark",
}
# kripto tokenlari bilan to'qnashadigan qisqa tickerlar — futures'da faqat kontrakt ma'lumotida «stock» bo'lsa olinadi
_STK_AMBIG = {"V", "F", "BE", "MA", "GS", "MU", "AI", "ARM", "APP", "NET", "MP", "GM", "KO", "BA", "COIN", "META", "SPOT", "NIO",
              "AMC", "IBM", "DIS", "XYZ", "SQ", "ETN", "VST", "PEP", "CEG", "STX", "SOFI"}
_STK_C: dict = {"at": 0.0, "r": None}


async def _stocks_list() -> list:
    """[[sym (grafik asosi), ticker, nom, 'spot'|'fut', narx], ...] — 10 daqiqa kesh."""
    import exchange as _ex
    import futures as _fu
    if _STK_C["r"] is not None and time.time() - _STK_C["at"] < 600:
        return _STK_C["r"]
    out, unk = [], []
    try:
        sm = await _ex.spot_meta()
    except Exception:
        sm = {}
    try:
        sp = dict(await _ex.price_list())
    except Exception:
        sp = {}
    for b, full in sm.items():
        fl = full.lower()
        tk = None
        for suf in ("ON", "X"):
            if b.endswith(suf) and b[: -len(suf)] in _STK_NAMES:
                tk = b[: -len(suf)]
                break
        tokenized = any(w in fl for w in ("tokenized", "xstock", "ondo"))
        if tk is None and tokenized:
            tk = b[:-2] if b.endswith("ON") else b[:-1] if b.endswith("X") else b
        if tk is None:
            continue
        out.append([b, tk, _STK_NAMES.get(tk) or re.sub(r"(?i)\s*\(?(ondo )?tokeni[sz]ed( stock)?\)?|xstock", "", full).strip() or tk,
                    "spot", sp.get(b)])
    try:
        cm = await _fu.contract_meta()
    except Exception:
        cm = {}
    try:
        fp = dict(await _fu.price_list())
    except Exception:
        fp = {}
    for b, d in cm.items():
        blob = json.dumps(d, ensure_ascii=False).lower()
        st = "stock" in blob
        tk = b[:-5] if b.endswith("STOCK") else b
        if not (st or (tk in _STK_NAMES and tk not in _STK_AMBIG)):
            continue
        out.append([b, tk, _STK_NAMES.get(tk) or str(d.get("displayNameEn") or d.get("displayName") or tk), "fut", fp.get(b)])
        if not st:
            unk.append(b)
    out.sort(key=lambda r: (r[1], r[3]))
    _STK_C["at"], _STK_C["r"] = time.time(), out
    log.info("Aksiyalar (MEXC): spot %s, futures %s; futures «stock» belgisisiz: %s",
             sum(1 for r in out if r[3] == "spot"), sum(1 for r in out if r[3] == "fut"), ",".join(unk[:30]) or "—")
    return out


async def api_stocks(request):
    """557: grafik qidiruvining «Aksiyalar» tabi."""
    await _body(request)
    try:
        r = await _stocks_list()
    except Exception:
        log.info("Aksiyalar ro'yxati", exc_info=True)
        r = []
    return web.json_response({"r": r}, headers={"Cache-Control": "private, max-age=300"})


# 563: Delta Wear katalogi — reklama oynasi uchun. Manba: deltawear backend'ining ochiq /products ro'yxati
# (whaleuzb/deltawear-webhook); 1 soat kesh. Ochilmasa — repodagi boshlang'ich katalog (rasmlari landing/dw_*.webp).
_DW_API = os.getenv("DW_API", "https://perpetual-gentleness-production-2e17.up.railway.app").rstrip("/")
_DW_SITE = "https://deltawear.co"
# sayt rasmi -> (bizdagi nusxa, fon rangi): rasm butun ko'rinishi uchun (contain) fon rasm chetiga mos
_DW_IMG = {"hoodie-1.jpg": ("dw_hd", "#fefefe"), "sweatshirt-1.jpg": ("dw_sw", "#c3c2c3"), "p2.png": ("dw_p2", "#b8b9bc"),
           "p3.jpeg": ("dw_p3", "#b3afb0"), "p4.jpeg": ("dw_p4", "#a8a3a2"), "p8.jpeg": ("dw_p8", "#fefefe"),
           "p9.jpeg": ("dw_p9", "#fefefe")}
_DW_SEED = [
    ("Delta Hoodie — Binary", "Yuvilgan qora xudi. Orqada DELTAWEAR ikkilik kodi.", "hoodie-1.jpg", 36.49, 459000, "New", "hoodie"),
    ("Delta Sweatshirt — Yuvilgan", "Yuvilgan qora svitshot. Yengda Δ logo.", "sweatshirt-1.jpg", 31.49, 399000, "New", "sweatshirt"),
    ("Buy the dip — Yuvilgan", "Orqada BITCOIN BUY THE DIP print.", "p2.png", 24.99, 299000, "Bitcoin Drop", "tshirt"),
    ("Buy the dip — Oq", "Oq oversized tee. Ayollar uchun.", "p3.jpeg", 24.99, 299000, "Genesis", "tshirt"),
    ("Buy the dip — Qora", "Qora oversized. Ayollar uchun.", "p4.jpeg", 24.99, 299000, "Core", "tshirt"),
    ("Buy the dip — Oq", "Oq premium oversized.", "p8.jpeg", 24.99, 299000, "New", "tshirt"),
    ("Buy the dip — Qora", "Qora premium oversized.", "p9.jpeg", 24.99, 299000, "Core", "tshirt"),
]
_DW_C: dict = {"at": 0.0, "r": None}


def _dw_row(name, desc, img, usd, uzs, tag, cat, stock=1):
    img = str(img or "").strip()
    loc = _DW_IMG.get(img.rsplit("/", 1)[-1]) if img else None
    if loc:
        u, bg = "/l/" + loc[0] + ".webp", loc[1]
    elif img.startswith("https://"):
        u, bg = img, "#eeeeec"
    elif img and re.fullmatch(r"[\w .()-]{1,80}\.(?:png|jpe?g|webp)", img, re.I):
        u, bg = _DW_SITE + "/" + img.replace(" ", "%20"), "#eeeeec"
    else:
        return None
    try:
        usd, uzs = round(float(usd or 0), 2), int(uzs or 0)
    except (TypeError, ValueError):
        usd, uzs = 0.0, 0
    return {"n": str(name or "")[:60], "d": str(desc or "")[:140], "img": u, "bg": bg, "usd": usd, "uzs": uzs,
            "tag": str(tag or "")[:20], "cat": str(cat or "tshirt")[:20], "st": 1 if stock else 0}


async def _dw_catalog():
    if _DW_C["r"] is not None and time.time() - _DW_C["at"] < 3600:
        return _DW_C["r"]
    import aiohttp
    out = []
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as cs:
            async with cs.get(_DW_API + "/products") as r:
                data = await r.json(content_type=None) if r.status == 200 else None
        for p in data if isinstance(data, list) else []:
            if not isinstance(p, dict) or not p.get("active", 1):
                continue
            if int(p.get("id") or 0) == 1 and p.get("name") == "DELTA limited — Oq":
                continue  # saytda ham ko'rsatilmaydi
            st = sum(int(p.get(k) or 0) for k in ("stock_m", "stock_l", "stock_xl", "stock_xxl"))
            row = _dw_row(p.get("name"), p.get("description"), p.get("image_url"), p.get("price_usdt"),
                          p.get("price_uzs"), p.get("tag"), p.get("category"), st)
            if row:
                out.append(row)
        log.info("Delta Wear katalogi: %s ta mahsulot", len(out))
    except Exception as e:
        log.info("Delta Wear katalogi olinmadi: %s", e)
    if not out:
        out = [r for r in (_dw_row(*x) for x in _DW_SEED) if r]
        _DW_C["at"] = time.time() - 3000  # zaxira — 10 daqiqadan keyin qayta urinadi
    else:
        _DW_C["at"] = time.time()
    _DW_C["r"] = out
    return out


async def api_xsyms(request):
    """564: grafik qidiruvi — Binance/Bybit/OKX/Bitget USDT juftliklari (spot, perpetual)."""
    import xex
    await _body(request)
    return web.json_response({"d": await xex.syms()}, headers={"Cache-Control": "private, max-age=3600"})


async def api_dwcat(request):
    """563: Delta Wear mahsulotlari (reklama oynasi va reklama kartasi uchun)."""
    r = await _dw_catalog()
    return web.json_response({"r": [x for x in r if x["st"]] or r, "u": _DW_SITE},
                             headers={"Cache-Control": "public, max-age=1800"})


async def api_wlsearch(request):
    """439: watchlist qidiruvi — barcha USDT juftliklari (MEXC spot + fyuchers) ichidan: avval nom bilan boshlanadiganlar
    (hajm bo'yicha), keyin ichida bo'lganlari; ≤30 ta. [nom, narx, 24s %, faqat_fyuchers]."""
    import exchange as _ex
    body, _uid = await _body(request)
    q = re.sub(r"[^A-Z0-9]", "", str(body.get("q") or "").upper())[:15]
    q = re.sub(r"(USDT|USDC)$", "", q) or q
    if not q:
        return web.json_response({"r": []}, headers=NO_CACHE)
    try:
        sp = await _ex.price_list()
    except Exception:
        sp = []
    try:
        tm = await _ex.ticker_map()
    except Exception:
        tm = {}
    fu = await _wl_fut()
    order, seen = [], set()
    for s_, _p in sp:
        if s_ not in seen:
            seen.add(s_)
            order.append(s_)
    for s_ in fu:
        if s_ not in seen:
            seen.add(s_)
            order.append(s_)
    pre = [x for x in order if x.startswith(q)]
    mid = [x for x in order if q in x and not x.startswith(q)]
    if q in seen and pre and pre[0] != q:
        pre.remove(q)
        pre.insert(0, q)
    spm = dict(sp)
    res = []
    for x in (pre + mid)[:30]:
        if x in tm:
            res.append([x, tm[x][0], round(tm[x][1], 2), 0])
        else:
            res.append([x, spm.get(x) or fu.get(x), None, 0 if x in spm else 1])
    return web.json_response({"r": res}, headers=NO_CACHE)


_OF_P = {"1m": "5m", "2m": "5m", "3m": "5m", "5m": "5m", "10m": "15m", "15m": "15m", "30m": "30m", "1h": "1h", "2h": "2h",
         "4h": "4h", "1d": "1d", "1w": "1d", "1M": "1d"}
_OF_C: dict = {}


_LIQ_IV = {"1m": ("1min", 60), "2m": ("1min", 60), "3m": ("1min", 60), "5m": ("5min", 300), "10m": ("15min", 900), "15m": ("15min", 900),
           "30m": ("30min", 1800), "1h": ("1hour", 3600), "2h": ("2hour", 7200), "4h": ("4hour", 14400), "1d": ("daily", 86400),
           "1w": ("daily", 86400), "1M": ("daily", 86400)}


async def _liq_hist(sym: str, tf: str) -> list | None:
    """435: likvidatsiyalar tarixi — Coinalyze (Binance perp, `XXXUSDT_PERP.A`), USD: [[ms, long, short], ...]. Kalit yo'q bo'lsa None."""
    import httpx
    import liquidations
    if not config.COINALYZE_API_KEY:
        return None
    iv, sec = _LIQ_IV.get(tf, ("1hour", 3600))
    now = int(time.time())
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(f"{liquidations.BASE_URL}/liquidation-history",
                        params={"symbols": f"{sym}_PERP.A", "interval": iv, "from": now - 1000 * sec, "to": now,
                                "convert_to_usd": "true", "api_key": config.COINALYZE_API_KEY})
    if r.status_code != 200:
        raise RuntimeError(f"Coinalyze HTTP {r.status_code}")   # URL'da kalit bor — matnga kirmasin
    out = []
    for e in r.json() or []:
        for b in e.get("history") or []:
            lo, sh = liquidations._bucket_sides(b)
            try:
                out.append([int(b.get("t")) * 1000, lo, sh])
            except (TypeError, ValueError):
                continue
    return out


async def api_orderflow(request):
    """424: OI (USD), Long/Short nisbati, funding (%) — Binance futures ochiq API, Singapur `cex` servisi orqali (AQSh'dan 451). 60 s kesh."""
    body, _uid = await _body(request)
    kind = str(body.get("kind") or "")
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    period = _OF_P.get(str(body.get("tf") or ""), "1h")
    if kind not in ("oi", "ls", "fund", "depth", "liq") or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    d = await _of_get(kind, sym, str(body.get("tf") or "1h"))
    if d is None:
        return web.json_response({"d": [], "err": 1}, headers=NO_CACHE)
    return web.json_response({"d": d}, headers=NO_CACHE)


async def _of_get(kind: str, sym: str, tf: str, bg: bool = False):
    """548: OI / L-S / funding / depth / likvidatsiya — 60 s (depth 15 s) kesh bilan; avto tahlil ham ishlatadi. Xato → None."""
    period = _OF_P.get(tf, "1h")
    key = (kind, sym, period if kind not in ("fund", "depth") else "")
    hit = _OF_C.get(key)
    if hit and time.monotonic() - hit[0] < (15 if kind == "depth" else 60):
        return hit[1]
    url = _relay_url(bg)
    try:
        if kind == "liq":
            d = await _liq_hist(sym, tf)
        elif kind == "depth":                     # 512: Order Book indikatori ham keng book'dan
            d = await _depth_fetch(sym, 0.0, mid=sym not in _HM_ALWAYS)
        elif url:
            import httpx
            async with httpx.AsyncClient(timeout=90 if bg else 20) as c:
                r = await c.post(f"{url}/mkt", json={"kind": kind, "sym": sym, "period": period + ("|bg" if bg else "")},
                                 headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
            r.raise_for_status()
            d = r.json().get("d")
        else:
            import cexrelay
            d = await cexrelay.mkt_fetch(kind, sym, period + ("|bg" if bg else ""))
    except Exception as e:
        log.info("Orderflow olinmadi (%s %s): %s", kind, sym, type(e).__name__)
        d = None
    if d is None:
        return None
    if len(_OF_C) > 500:
        _OF_C.clear()
    _OF_C[key] = (time.monotonic(), d)
    return d


# ===== 493: Footprint va likvidlik heatmap'i =====
def _nice(x: float) -> float:
    """1, 2, 2.5, 5 × 10^k ga yaxlitlash (narx qadami)."""
    import math
    if x <= 0:
        return 1.0
    e = 10 ** math.floor(math.log10(x))
    for m in (1, 2, 2.5, 5, 10):
        if x <= m * e:
            return m * e
    return 10 * e


def _relay_url(bg: bool = False) -> str:
    """668 (4-bosqich): fon so'rovlari (top-100 DOM, heatmap, avto tahlil konteksti) `CEX_RELAY_BG_URL` berilgan bo'lsa
    alohida relay'ga (alohida chiquvchi IP) — foydalanuvchi savdo/pozitsiya so'rovlari IP'si fon yukidan xoli. Berilmasa — asosiy."""
    if bg:
        u = os.getenv("CEX_RELAY_BG_URL", "").rstrip("/")
        if u:
            return u
    return os.getenv("CEX_RELAY_URL", "").rstrip("/")


async def _depth_fetch(sym: str, step: float = 0.0, lite: bool = False, mid: bool = False, bg: bool = False) -> list | None:
    """512: keng order book (relay `depthw`: Binance spot+futures, OKX, Coinbase; `step` bo'yicha yig'ilgan, ±15%).
    Relay eski bo'lsa yoki bo'sh qaytsa — Binance spot 5000 + futures 1000 (`depth` big)."""
    url = _relay_url(bg)
    # 543: mid — spot 1000 (BTC/ETH dan boshqalar), Binance og'irligi 5 barobar kam; zaxira «depth big» faqat to'liq rejimda
    # 662: bg — fon yozuvi (relay Binance limitining kichikroq ulushida ishlaydi, foydalanuvchilarga joy qoladi)
    t = "|bg" if bg else ""
    plan = ((("depthw", f"{step:.10g}|lite{t}"),) if lite else (("depthw", f"{step:.10g}|mid{t}"),) if mid
            else (("depthw", f"{step:.10g}||bg" if bg else f"{step:.10g}"),) + ((("depth", "big"),) if not bg else ()))
    for kind, per in plan:
        try:
            if url:
                import httpx
                async with httpx.AsyncClient(timeout=25) as c:
                    r = await c.post(f"{url}/mkt", json={"kind": kind, "sym": sym, "period": per},
                                     headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
                if r.status_code >= 400:
                    continue
                d = r.json().get("d")
            else:
                import cexrelay
                d = await cexrelay.mkt_fetch(kind, sym, per)
            if d:
                return d
        except Exception as e:
            log.info("Depth olinmadi (%s %s): %s", kind, sym, type(e).__name__)
    return None


# Footprint: tanlangan TF shamlari ichidagi kichik TF (Binance spot) shamlarining taker buy / sell hajmi
# shu kichik shamning narx oralig'iga teng taqsimlanadi -> har sham uchun narx darajalari bo'yicha [sotuv, xarid].
_FP_SUB = {"3m": "1m", "5m": "1m", "10m": "1m", "15m": "1m", "30m": "1m", "1h": "1m", "2h": "5m", "4h": "5m",
           "1d": "15m", "1w": "4h"}
_FP_C: dict = {}


# 625: oltin/kumush order flow — Binance USDⓈ-M perpetual (relay orqali; taker buy faqat Binance shamlarida bor).
# Juftlik Binance'da bo'lsagina (relay xsyms — perpetual asoslari) ishlatiladi, aks holda grafik Yahoo'dan va order flow yo'q.
_OFX = {"XAU": "XAUUSDT", "XAG": "XAGUSDT"}
_OFX_MK = "x:bn:p"
_OFX_LOG: dict = {}


async def _ix_last_of(code: str):
    """625: XAU/XAG Binance perpetual'dan — oxirgi narx va 24 soatlik % (watchlist grafik bilan bir xil manba)."""
    pair = await _ix_of(code)
    if not pair:
        return None
    import tracker
    now = int(time.time() * 1000)
    try:
        cs = await tracker.klines_any(_OFX_MK, pair, now - 25 * 3_600_000, "1h", now, limit=26, only=_OFX_MK)
    except Exception:
        return None
    if not cs:
        return None
    c = float(cs[-1].close)
    ref = next((float(x.close) for x in cs if x.open_ms >= now - 24 * 3_600_000), None)
    return c, (round((c / ref - 1) * 100, 2) if ref else None)


async def _ix_of(code: str) -> str | None:
    pair = _OFX.get(re.sub(r"USDT$", "", str(code or "").upper()))
    if not pair:
        return None
    import xex
    try:
        d = await xex.syms()
    except Exception:
        return None
    bn = (d or {}).get("bn") or []
    ok = len(bn) > 1 and pair[:-4] in set(bn[1] or [])
    if bn and _OFX_LOG.get(pair) != ok:
        _OFX_LOG[pair] = ok
        log.info("Order flow: Binance perpetual %s — %s", pair, "bor (grafik va footprint shundan)" if ok else "yo'q (Yahoo grafigi)")
    return pair if ok else None


async def _of_mk(body: dict, sym: str) -> str | None:
    """footprint/deltabars/bubbles: ilova `ix=1` yuborsa va juftlik Binance perpetual'da bo'lsa — relay manbasi."""
    src = str(body.get("src") or "")
    # 636: grafik qaysi manbadan chizilgan bo'lsa order flow ham o'shandan; boshqa birja (MEXC, Bybit, OKX, Bitget) —
    # taker xarid hajmi yo'q, Binance ma'lumoti boshqa birja grafigiga qo'yilmaydi → "na"
    if src == "x:bn:p":
        return "x:bn:p"
    if src and src not in ("binance", "ofp", "idx"):
        return "na"
    return _OFX_MK if body.get("ix") and await _ix_of(sym) else None


_SK: dict = {}       # 661: (sym, tf, mk) -> {"c": {open_ms: Candle}, "lo": ms, "fin": ms, "at": monotonic}
_SK_L: dict = {}     # bir xil kalitga parallel so'rovlar bitta Binance so'roviga birlashadi
_SK_MAX = 80         # kalitlar soni (eng uzoq ishlatilmaganlari tashlanadi)
_SK_ROWS = 9000      # bitta kalitda shamlar chegarasi


async def _sk_fetch(fn, sym: str, sub: str, a: int, b: int) -> tuple[list, bool]:
    """[a, b] oralig'i — 1000 talik sahifalar parallel (≤5). (shamlar, to'liqmi)."""
    sms = _TF_MS[sub]
    pages = list(range(a, b + 1, 1000 * sms))[:5]
    if not pages:
        return [], True
    res = await asyncio.gather(*(fn(sym, t, limit=1000, tf=sub, end_ms=min(b, t + 1000 * sms - 1)) for t in pages),
                               return_exceptions=True)
    out, ok = [], True
    for r in res:
        if isinstance(r, BaseException) or not r:
            ok = False          # bo'sh sahifa: juftlik yo'q yoki vaqtinchalik xato — keshga yozilmaydi
            continue
        out += r
    return out, ok


async def _sub_klines(sym: str, sub: str, start: int, end: int, mk: str | None = None) -> list:
    """Binance spot kichik TF shamlari (taker buy `tb` bilan), ≤4200 ta. 625: mk — relay (Binance perpetual).
    661: yopilgan shamlar keshlanadi — keyingi so'rovda faqat oxirgi (yopilmagan) qism olinadi; sahifalar parallel.
    Avval har footprint/bubbles/delta so'rovi 4 sahifani ketma-ket qayta yuklardi (1h grafikda ~3–4 s)."""
    import exchange as _ex
    fn = _ex.bn_klines
    if mk:
        import xex
        fn = xex.kfn(mk)
    sms = _TF_MS[sub]
    start = max(start, end - 4200 * sms)
    key = (sym, sub, mk or "")
    lock = _SK_L.get(key)
    if lock is None:
        if len(_SK_L) > 400:
            for k in [k for k, v in _SK_L.items() if k not in _SK and not v.locked()]:
                _SK_L.pop(k, None)
        lock = _SK_L[key] = asyncio.Lock()
    async with lock:
        e = _SK.get(key)
        inc = bool(e) and e["lo"] <= start <= e["fin"] and end - e["fin"] <= 4000 * sms
        got, ok = await _sk_fetch(fn, sym, sub, e["fin"] if inc else start, end)
        if inc:
            if not ok and e["fin"] <= end:
                old = [x for t, x in e["c"].items() if start <= t < e["fin"]]
                return sorted(old + got, key=lambda x: x.open_ms)
            c, lo = dict(e["c"]), e["lo"]
        else:
            if not ok:
                return sorted(got, key=lambda x: x.open_ms)
            c, lo = {}, start
        for x in got:
            c[x.open_ms] = x
        now = int(time.time() * 1000)
        closed = [t for t in c if t + sms <= now - 2000]      # yopilgan — boshqa o'zgarmaydi
        fin = max(closed) + sms if closed else lo
        if len(c) > _SK_ROWS:
            for t in sorted(c)[:len(c) - _SK_ROWS]:
                del c[t]
            lo = min(c)
        _SK[key] = {"c": c, "lo": lo, "fin": max(fin, lo), "at": time.monotonic()}
        if len(_SK) > _SK_MAX:
            for k in sorted(_SK, key=lambda k: _SK[k]["at"])[:len(_SK) - _SK_MAX]:
                _SK.pop(k, None)
        return [c[t] for t in sorted(c) if start <= t <= end]


# 494: Delta shamlari — har bar ichida kichik TF shamlari bo'yicha yig'ilib boruvchi delta (xarid − sotuv):
# [bar vaqti, maks, min, yakuniy]. Ochilish doim 0 (TradingView «Volume Delta» kabi).
_DB_SUB = {"2m": "1m", "3m": "1m", "5m": "1m", "10m": "1m", "15m": "1m", "30m": "5m", "1h": "5m", "2h": "15m",
           "4h": "15m", "1d": "1h", "1w": "1d"}
_DB_C: dict = {}


async def api_deltabars(request):
    body, _uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    tf = str(body.get("tf") or "")
    sub = _DB_SUB.get(tf)
    if not sub or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        return web.json_response({"d": [], "err": "tf"}, headers=NO_CACHE)
    tms, sms = _TF_MS[tf], _TF_MS[sub]
    ratio = max(1, tms // sms)
    n = max(10, min(int(body.get("n") or 300), 500, 4000 // ratio))
    now = int(time.time() * 1000)
    off = 4 * 86_400_000 if tf == "1w" else 0
    last_open = now - (now - off) % tms
    start = last_open - (n - 1) * tms
    mk = await _of_mk(body, sym)
    if mk == "na":
        return web.json_response({"d": [], "err": "na"}, headers=NO_CACHE)
    key = (sym, tf, n, last_open, mk)
    hit = _DB_C.get(key)
    if hit and time.monotonic() - hit[0] < 20:
        return web.json_response(hit[1], headers=NO_CACHE)
    subs = await _sub_klines(sym, sub, start, now, mk)
    if not subs or getattr(subs[0], "tb", None) is None:
        return web.json_response({"d": [], "err": "src"}, headers=NO_CACHE)
    out, cur = [], None
    for c in subs:
        b = c.open_ms - (c.open_ms - off) % tms
        d = 2 * (c.tb or 0.0) - c.volume
        if cur is None or cur[0] != b:
            cur = [b, 0.0, 0.0, 0.0]
            out.append(cur)
        cur[3] += d
        cur[1] = max(cur[1], cur[3])
        cur[2] = min(cur[2], cur[3])
    f = lambda v: float(f"{v:.5g}")
    res = {"d": [[x[0], f(x[1]), f(x[2]), f(x[3])] for x in out]}
    if len(_DB_C) > 200:
        _DB_C.clear()
    if out:                                      # 636: bo'sh natija keshlanmaydi
        _DB_C[key] = (time.monotonic(), res)
    return web.json_response(res, headers=NO_CACHE)


async def api_ppl(request):
    """722: «Odamchalar» profili — Binance spot bitimlaridan aniq sonlar (trprof). Boshqa manba — "na"."""
    import trprof
    body, uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    try:
        t1, t2, n, st = int(body["t1"]), int(body["t2"]), int(body.get("n") or 24), float(body.get("st") or 0)
    except (KeyError, TypeError, ValueError, OverflowError):
        raise web.HTTPBadRequest()
    if body.get("src") != "binance" or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        return web.json_response({"err": "na"}, headers=NO_CACHE)
    if not (0 < t1 < t2 < 4e12 and 0 <= st < 1e12):
        raise web.HTTPBadRequest()
    t0 = time.monotonic()
    try:
        d = await trprof.profile(sym, t1, t2, n, st)
    except trprof.Err as e:
        d = {"err": e.args[0], "max": trprof.MAX_DAYS}
        if len(e.args) > 1:
            d["n"] = e.args[1]
    if d.get("err") != "part":
        log.info("Odamchalar: %s %.1f soat — %s, %.1f s, sarf %d", sym, (t2 - t1) / 3.6e6, d.get("err")
                 or f"{d['n']} bitim, arxiv {d['days']} kun + {d['miss']} sahifa", time.monotonic() - t0, trprof.used())
    return web.json_response(d, headers=NO_CACHE)


async def api_footprint(request):
    import exchange as _ex
    body, _uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    tf = str(body.get("tf") or "")
    sub = _FP_SUB.get(tf)
    if not sub or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        return web.json_response({"c": [], "err": "tf"}, headers=NO_CACHE)
    tms, sms = _TF_MS[tf], _TF_MS[sub]
    ratio = max(1, tms // sms)
    n = max(5, min(int(body.get("n") or 60), 150, 4000 // ratio))
    now = int(time.time() * 1000)
    end = int(body.get("to") or 0) or now
    end = min(end, now)
    last_open = end - end % tms if tf != "1w" else end - (end - 4 * 86_400_000) % tms
    start = last_open - (n - 1) * tms
    mk = await _of_mk(body, sym)
    if mk == "na":
        return web.json_response({"c": [], "err": "na"}, headers=NO_CACHE)
    key = (sym, tf, start, n, mk)
    hit = _FP_C.get(key)
    if hit and time.monotonic() - hit[0] < (20 if last_open + tms > now else 3600):
        return web.json_response(hit[1], headers=NO_CACHE)
    subs = await _sub_klines(sym, sub, start, last_open + tms - 1, mk)
    if not subs or getattr(subs[0], "tb", None) is None:
        return web.json_response({"c": [], "err": "src"}, headers=NO_CACHE)
    groups: dict = {}
    for c in subs:
        b = c.open_ms - (c.open_ms - (4 * 86_400_000 if tf == "1w" else 0)) % tms
        groups.setdefault(b, []).append(c)
    rng = sorted(max(c.high for c in g) - min(c.low for c in g) for g in groups.values())
    med = rng[len(rng) // 2] if rng else 0
    px = subs[-1].close or 1
    step = _nice(max(med / 14, px * 0.00005))
    out = []
    for b in sorted(groups):
        g = groups[b]
        lo_i = int(min(c.low for c in g) // step)
        hi_i = int(max(c.high for c in g) // step)
        if hi_i - lo_i > 400:
            continue
        cells = [[0.0, 0.0] for _ in range(hi_i - lo_i + 1)]
        for c in g:
            a, z = int(c.low // step), int(c.high // step)
            k = z - a + 1
            buy = (c.tb or 0.0) / k
            sell = max(0.0, c.volume - (c.tb or 0.0)) / k
            for i in range(a - lo_i, z - lo_i + 1):
                cells[i][0] += sell
                cells[i][1] += buy
        f = lambda v: float(f"{v:.4g}")
        out.append([b, lo_i, [[f(x), f(y)] for x, y in cells]])
    res = {"step": step, "sub": sub, "c": out}
    if len(_FP_C) > 200:
        _FP_C.clear()
    if out:
        _FP_C[key] = (time.monotonic(), res)
    return web.json_response(res, headers=NO_CACHE)


# Heatmap: order book har 60 s da yoziladi (BTC, ETH doim; boshqalari — oxirgi 24 soatda so'ralgan bo'lsa, ≤12 ta),
# narx qadami bo'yicha (joriy narxdan ±3%) USD hajm; 24 soat xotirada. Javob — TF shamlari bo'yicha o'rtacha.
_HM: dict = {}
_HM_T = {"task": None}
_HM_ALWAYS = ("BTCUSDT", "ETHUSDT")


async def _hm_snap(sym: str) -> None:
    import array
    from collections import deque
    h0 = _HM.get(sym)
    d = await _depth_fetch(sym, h0["step"] if h0 else 0.0, mid=sym not in _HM_ALWAYS, bg=True)
    if not d:
        return
    bids = [r for r in d if r[2] > 0]
    asks = [r for r in d if r[2] < 0]
    if not bids or not asks:
        return
    mid = (max(r[0] for r in bids) + min(r[0] for r in asks)) / 2
    h = _HM.get(sym)
    if h is None:
        h = _HM[sym] = {"step": _nice(mid * 0.0005), "S": deque(maxlen=1440), "at": 0.0}
    st = h["step"]
    lo, hi = mid * 0.85, mid * 1.15                 # 512: ±15% (OKX/Coinbase chuqur book bilan)
    b0, b1 = int(lo // st), int(hi // st)
    if b1 - b0 > 800:
        return
    v = array.array("f", bytes(4 * (b1 - b0 + 1)))
    for p_, q_, _s in d:
        if lo <= p_ <= hi:
            v[int(p_ // st) - b0] += p_ * q_
    h["S"].append((int(time.time() * 1000), b0, v, mid))


_DH = {"last": 0, "clean": 0.0}


def _dom_pick(m: dict, cap: int = 250) -> tuple:
    """520b: «devor» binlar — atrofidagi ±8 bin o'rtachasidan 1.6× katta (narxdan uzoqdagi devorlar ham qoladi;
    global o'rtachadan kesish narx yonidagi zich book tufayli ularni yo'qotardi) + eng katta 40 ta. → (o'rtacha, [[bin, usd], ...])"""
    if not m:
        return 0.0, []
    lo = min(m)
    n = max(m) - lo + 1
    if n > 20000:
        return 0.0, []
    arr = [0.0] * n
    for k, x in m.items():
        arr[k - lo] = x
    pre = [0.0]
    for x in arr:
        pre.append(pre[-1] + x)
    nz = sum(1 for x in arr if x)
    mean = pre[-1] / max(1, nz)
    keep = {}
    for i, x in enumerate(arr):
        if not x or x < mean * 0.05:
            continue
        a, b = max(0, i - 8), min(n, i + 9)
        loc = (pre[b] - pre[a] - x) / max(1, b - a - 1)
        if x >= loc * 1.6:
            keep[lo + i] = x
    for i in sorted(range(n), key=lambda j: -arr[j])[:40]:
        if arr[i]:
            keep[lo + i] = arr[i]
    big = sorted(keep.items(), key=lambda z: -z[1])[:cap]
    return round(mean, 2), [[k, round(x)] for k, x in big]

_DH_C: dict = {}


async def _dh_save() -> None:
    """519: har 15 daqiqada xotiradagi oxirgi 15 daqiqa o'rtachasini bazaga yozadi (o'rtachadan 1.2× katta binlar, ≤400 ta)."""
    import zlib
    now = int(time.time() * 1000)
    q = now - now % 900_000
    if _DH["last"] == q:
        return
    first = _DH["last"] == 0
    _DH["last"] = q
    if first:                                   # deploydan keyingi birinchi aylanish — to'liq bo'lmagan oraliq yozilmaydi
        return
    t0 = q - 900_000
    for sym, h in list(_HM.items()):
        st = h["step"]
        acc: dict = {}
        n = 0
        for ts, b0, v, _m in h["S"]:
            if t0 <= ts < q:
                n += 1
                for i, x in enumerate(v):
                    if x:
                        acc[b0 + i] = acc.get(b0 + i, 0.0) + x
        if n < 5 or not acc:
            continue
        mean, big = _dom_pick({k: x / n for k, x in acc.items()}, 400)
        blob = zlib.compress(json.dumps({"m": mean, "b": big}, separators=(",", ":")).encode())
        try:
            async with db.pool().acquire() as c:
                await c.execute("INSERT INTO dom_hist (sym, ts, st, d) VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING", sym, t0, st, blob)
        except Exception:
            log.info("dom_hist yozilmadi (%s)", sym, exc_info=True)
    if time.time() - _DH["clean"] > 6 * 3600:
        _DH["clean"] = time.time()
        try:
            await _dh_compact(now)
        except Exception:
            log.info("dom_hist siqilmadi", exc_info=True)


async def _dh_compact(now: int) -> None:
    """521: serverga yuk bo'lmasligi uchun — 1 yildan eskisi o'chiriladi; 7 kundan eski 15 daqiqalik yozuvlar
    4 soatlik bitta yozuvga birlashtiriladi (o'rtacha, eng katta 300 bin; w — birlashgan yozuvlar soni)."""
    import zlib
    async with db.pool().acquire() as c:
        await c.execute("DELETE FROM dom_hist WHERE ts < $1", now - 365 * 86_400_000)
        cut = now - 7 * 86_400_000
        cut -= cut % 14_400_000                  # 4 soat chegarasiga — bo'lak ikkiga bo'linib, yarmi keyin ustidan yozilmasin
        rows = await c.fetch("SELECT sym, ts, st, d, w FROM dom_hist WHERE w = 1 AND ts < $1 ORDER BY sym, ts LIMIT 20000", cut)
    G: dict = {}
    for rw in rows:
        k = (rw["sym"], rw["ts"] - rw["ts"] % 14_400_000)
        G.setdefault(k, []).append(rw)
    if len(rows) >= 20000 and rows:              # chegaraga tushgan oxirgi guruh to'liq bo'lmasligi mumkin — keyingi safar
        G.pop((rows[-1]["sym"], rows[-1]["ts"] - rows[-1]["ts"] % 14_400_000), None)
    for (sym, t4), rs in G.items():
        st = rs[-1]["st"]
        acc: dict = {}
        ms = 0.0
        for rw in rs:
            j = json.loads(zlib.decompress(rw["d"]))
            ms += j.get("m") or 0
            for bi, x in j.get("b") or []:
                q = int((bi + .5) * rw["st"] // st)
                acc[q] = acc.get(q, 0.0) + x
        n = len(rs)
        big = sorted(((q, x / n) for q, x in acc.items()), key=lambda z: -z[1])[:300]
        blob = zlib.compress(json.dumps({"m": round(ms / n, 2), "b": [[q, round(x)] for q, x in big]}, separators=(",", ":")).encode())
        async with db.pool().acquire() as c:
            async with c.transaction():
                await c.execute("DELETE FROM dom_hist WHERE sym=$1 AND ts=ANY($2::bigint[])", sym, [rw["ts"] for rw in rs])
                await c.execute("INSERT INTO dom_hist (sym, ts, st, d, w) VALUES ($1,$2,$3,$4,$5) "
                                "ON CONFLICT (sym, ts) DO UPDATE SET st=EXCLUDED.st, d=EXCLUDED.d, w=EXCLUDED.w", sym, t4, st, blob, n)


async def _dh_load(sym: str, since: int, until: int) -> list:
    """519: bazadagi yozuvlar [(ts, st, mean, [[bin, usd], ...], w), ...] (w>1 — 4 soatlik siqilgan) — 5 daqiqa kesh."""
    import zlib
    key = (sym, since // 300_000, until // 300_000)
    hit = _DH_C.get(key)
    if hit and time.monotonic() - hit[0] < 300:
        return hit[1]
    out = []
    try:
        async with db.pool().acquire() as c:
            rows = await c.fetch("SELECT ts, st, d, w FROM dom_hist WHERE sym=$1 AND ts >= $2 AND ts < $3 ORDER BY ts", sym, since, until)
        for rw in rows:
            j = json.loads(zlib.decompress(rw["d"]))
            out.append((rw["ts"], rw["st"], j.get("m") or 0, j.get("b") or [], rw["w"] or 1))
    except Exception:
        log.info("dom_hist o'qilmadi (%s)", sym, exc_info=True)
    if len(_DH_C) > 60:
        _DH_C.clear()
    _DH_C[key] = (time.monotonic(), out)
    return out


# 523: top-100 coin (CoinGecko reytingi, stablecoinlarsiz) order book'i fonda har 5 daqiqada (yengil book) yoziladi —
# xotirada saqlanmaydi, 15 daqiqalik yig'indi to'g'ridan-to'g'ri dom_hist ga. Ochilgan (daqiqalik yozilayotgan) coinlar o'tkazib yuboriladi.
_BG = {"syms": [], "at": 0.0, "acc": {}, "st": {}, "bad": {}}
_BG_STABLE = {"USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "USDS", "PYUSD", "USDD", "BUSD", "USD1", "RLUSD", "USDX", "SUSDE",
              "USDTB", "USDF", "USDG", "EURC", "XAUT", "PAXG", "BSC-USD", "WBTC", "WETH", "STETH", "WSTETH", "WEETH", "CBBTC", "BTCB",
              "WBETH", "RETH", "METH", "LBTC", "SOLVBTC", "JITOSOL", "MSOL", "BNSOL", "WBNB", "TBTC", "LSETH", "EZETH", "RSETH", "OSETH"}


async def _bg_syms() -> list:
    if _CGM["r"] is None or time.time() - _CGM["at"] > 86400:
        try:
            await _cg_refresh()
        except Exception:
            log.info("Top-100 ro'yxati yangilanmadi", exc_info=True)
    out: list = []
    for x in sorted((x for x in (_CGM["r"] or []) if x[0]), key=lambda x: x[0]):
        b = str(x[1] or "").upper()
        if not re.fullmatch(r"[A-Z0-9]{2,15}", b) or b in _BG_STABLE:
            continue
        sy = b + "USDT"
        if sy not in out:
            out.append(sy)
        if len(out) >= 100:
            break
    return out


async def _bg_flush(sym: str, a: dict) -> None:
    import zlib
    if not a["n"] or not a["m"]:
        return
    mean, big = _dom_pick({k: x / a["n"] for k, x in a["m"].items()}, 400)
    if not big:
        return
    blob = zlib.compress(json.dumps({"m": mean, "b": big}, separators=(",", ":")).encode())
    async with db.pool().acquire() as c:
        await c.execute("INSERT INTO dom_hist (sym, ts, st, d) VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING", sym, a["q"], a["st"], blob)


async def _bg_snap(sym: str, q: int) -> None:
    st0 = _BG["st"].get(sym, 0.0)
    d = await _depth_fetch(sym, st0, lite=True, bg=True)
    if not d:
        _BG["bad"][sym] = time.time()
        return
    bids = [r_[0] for r_ in d if r_[2] > 0]
    asks = [r_[0] for r_ in d if r_[2] < 0]
    if not bids or not asks:
        return
    mid = (max(bids) + min(asks)) / 2
    st = _BG["st"].setdefault(sym, _nice(mid * 0.0005))
    a = _BG["acc"].get(sym)
    if a is None or a["q"] != q:
        a = _BG["acc"][sym] = {"q": q, "st": st, "m": {}, "n": 0}
    m = a["m"]
    for p_, q_, _s in d:
        if mid * 0.85 <= p_ <= mid * 1.15:
            k = int(p_ // st)
            m[k] = m.get(k, 0.0) + p_ * q_
    a["n"] += 1


async def dom_bg_loop(_app=None):
    async def run():
        await asyncio.sleep(90)
        while True:
            t0 = time.time()
            try:
                if not _BG["syms"] or time.time() - _BG["at"] > 6 * 3600:
                    _BG["syms"] = await _bg_syms() or _BG["syms"]
                    _BG["at"] = time.time()
                now = int(time.time() * 1000)
                q = now - now % 900_000
                for sym, a in list(_BG["acc"].items()):
                    if a["q"] < q:
                        _BG["acc"].pop(sym, None)
                        try:
                            await _bg_flush(sym, a)
                        except Exception:
                            log.info("dom_hist (fon) yozilmadi (%s)", sym, exc_info=True)
                sem = asyncio.Semaphore(2)              # 543: Binance og'irligini daqiqaga yoyish

                async def one(sy):
                    async with sem:
                        await asyncio.sleep(0.6)
                        try:
                            await _bg_snap(sy, q)
                        except Exception:
                            log.info("Fon order book olinmadi (%s)", sy, exc_info=True)
                hot = {s for s, h in _HM.items() if s in _HM_ALWAYS or t0 - h["at"] < 24 * 3600}
                todo = [s for s in _BG["syms"] if s not in hot and time.time() - _BG["bad"].get(s, 0) > 86400]
                await asyncio.gather(*[one(s) for s in todo])
                log.info("DOM fon yozuvi: %s ta coin, %.0f s", len(todo), time.time() - t0)
            except Exception:
                log.info("DOM fon yozuvi", exc_info=True)
            await asyncio.sleep(max(30.0, 300 - (time.time() - t0)))
    asyncio.get_running_loop().create_task(run())


async def _hm_loop() -> None:
    while True:
        t0 = time.time()
        try:
            await _dh_save()
        except Exception:
            log.info("dom_hist", exc_info=True)
        live = [s for s, h in _HM.items() if s in _HM_ALWAYS or t0 - h["at"] < 24 * 3600]   # 515: 24 soat
        for s in set(live) | set(_HM_ALWAYS):
            try:
                await _hm_snap(s)
            except Exception:
                log.info("Heatmap yozilmadi (%s)", s, exc_info=True)
        for s in [s for s, h in _HM.items() if s not in _HM_ALWAYS and t0 - h["at"] > 26 * 3600]:
            _HM.pop(s, None)                     # 26 soat so'ralmagan — xotiradan o'chiriladi
        await asyncio.sleep(max(5.0, 60 - (time.time() - t0)))


async def api_heatmap(request):
    body, _uid = await _body(request)
    pro = (await pro_status(_uid))["on"]
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    tf = str(body.get("tf") or "1h")
    if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym) or tf not in _TF_MS:
        raise web.HTTPBadRequest()
    if _HM_T["task"] is None or _HM_T["task"].done():
        _HM_T["task"] = asyncio.get_running_loop().create_task(_hm_loop())
    h = _HM.get(sym)
    if h is None:
        if sum(1 for s in _HM if s not in _HM_ALWAYS) >= 12:
            old = min((s for s in _HM if s not in _HM_ALWAYS), key=lambda s: _HM[s]["at"])
            _HM.pop(old, None)
        await _hm_snap(sym)
        h = _HM.get(sym)
        if h is None:
            return web.json_response({"cols": [], "err": 1}, headers=NO_CACHE)
    h["at"] = time.time()
    tms = _TF_MS[tf]
    off = 4 * 86_400_000 if tf == "1w" else 0
    B: dict = {}
    for ts, b0, v, _m in h["S"]:
        k = ts - (ts - off) % tms
        a = B.get(k)
        if a is None:
            a = B[k] = [{}, 0]
        a[1] += 1
        m = a[0]
        for i, x in enumerate(v):
            if x:
                m[b0 + i] = m.get(b0 + i, 0.0) + x
    cols = []
    for k in sorted(B)[-400:]:
        m, cnt = B[k]
        if not m:
            continue
        lo_i, hi_i = min(m), max(m)
        cols.append([k, lo_i, [round(m.get(i, 0.0) / cnt) for i in range(lo_i, hi_i + 1)]])
    ts, b0, v, mid = h["S"][-1]
    if not body.get("sp"):
        live = [ts, b0, [round(x) for x in v]]
        return web.json_response({"step": h["step"], "cols": cols, "live": live, "since": h["S"][0][0]}, headers=NO_CACHE)
    # 519: siyrak javob — har ustun [t, o'rtacha (nolmas bin), [[bin, usd], ...]] (o'rtachadan 1.2× katta, ≤150 ta);
    # 15m va kattaroq TF uchun xotiradan oldingi davr bazadan (dom_hist, 1 yilgacha; 7 kundan eskisi 4 soatlik) qo'shiladi
    st = h["step"]

    def sp(m: dict, cnt: int):
        if not m:
            return None
        r_ = _dom_pick({k: x / cnt for k, x in m.items()}, 200)
        return r_ if r_[1] else None

    S0 = h["S"][0][0]
    U: dict = {}                                 # k -> [bin yig'indisi, snapshot soni, o'rtacha yig'indisi]
    for k, (m, cnt) in B.items():
        r_ = sp(m, cnt)
        if r_:
            U[k] = [{j: x * cnt for j, x in r_[1]}, cnt, r_[0] * cnt]
    lim = 0 if pro else int(time.time() * 1000) - FREE_DOM_DAYS * 86_400_000   # 529: bepulda 5 kundan eski tarix yo'q
    if True:
        # 555: kichik TF (<15m) ham — bazadagi 15 daqiqalik yozuv o'sha oraliqdagi har bir shamga yoyiladi (avval faqat
        # xotira ishlatilardi: server qayta ishga tushsa «DOM yozuvi shu yerdan» chizig'idan oldingi tarix yo'qolardi)
        # bazadagi qism TF shamlari bo'yicha bir marta yig'iladi va 5 daqiqa keshlanadi (har so'rovda qayta hisoblanmaydi)
        ck = ("agg", sym, tf, st, S0, int(time.time()) // 300)
        hit = _DH_C.get(ck)
        if hit:
            DA = hit[1]
        else:
            DA = {}
            for t, st0, mean0, bb, w in await _dh_load(sym, int(time.time() * 1000) - min(365 * 86_400_000, 400 * tms), S0):
                wt = 15 * w                      # bitta yozuv ≈ 15 ta daqiqalik snapshot (siqilgan — w marta ko'p)
                if tms < 14_400_000 and w > 1:   # 4 soatlik siqilgan yozuv kichik TF ustunlariga to'g'ri kelmaydi
                    continue
                ks = [t - (t - off) % tms] if tms >= 900_000 else [t + i * tms for i in range(900_000 // tms) if t + i * tms < S0]
                for k in ks:
                    a = DA.setdefault(k, [{}, 0, 0.0])
                    a[1] += wt
                    a[2] += mean0 * wt
                    m = a[0]
                    for bi, x in bb:
                        j = int((bi + .5) * st0 // st)
                        m[j] = m.get(j, 0.0) + x * wt
            for k in DA:                         # har ustunda eng kattalari (≤300) qoladi
                m = DA[k][0]
                if len(m) > 300:
                    DA[k][0] = dict(sorted(m.items(), key=lambda z: -z[1])[:300])
            _DH_C[ck] = (time.monotonic(), DA)
        for k, (m, cnt, ms) in DA.items():
            a = U.setdefault(k, [{}, 0, 0.0])
            a[1] += cnt
            a[2] += ms
            for j, x in m.items():
                a[0][j] = a[0].get(j, 0.0) + x
    out = []
    for k in sorted(U)[-400:]:
        if k < lim:
            continue
        m, cnt, ms = U[k]
        big = sorted(((j, x / cnt) for j, x in m.items()), key=lambda z: -z[1])[:200]
        out.append([k, round(ms / cnt, 2), [[j, round(x)] for j, x in big]])
    out = out[-400:]
    lm = {b0 + i: x for i, x in enumerate(v) if x}
    lr = sp(lm, 1) or (0, [])
    since = out[0][0] if out else S0
    return web.json_response({"step": st, "sp": 1, "cols": out, "live": [ts, lr[0], lr[1]], "since": min(since, S0),
                              "lim": lim or None}, headers=NO_CACHE)


# 495: TPO (Market Profile) — Binance spot 30 daqiqalik shamlari (oxirgi ≤20 kun): [[ochilish ms, yuqori, past], ...].
_TPO_C: dict = {}


async def api_tpo(request):
    body, _uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    if not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    days = max(2, min(int(body.get("days") or 12), 20))
    now = int(time.time() * 1000)
    start = now - now % 86_400_000 - (days - 1) * 86_400_000
    key = (sym, days)
    hit = _TPO_C.get(key)
    if hit and time.monotonic() - hit[0] < 30:
        return web.json_response(hit[1], headers=NO_CACHE)
    subs = await _sub_klines(sym, "30m", start, now)
    if not subs:
        return web.json_response({"c": [], "err": "src"}, headers=NO_CACHE)
    res = {"c": [[c.open_ms, c.high, c.low] for c in subs]}
    if len(_TPO_C) > 200:
        _TPO_C.clear()
    _TPO_C[key] = (time.monotonic(), res)
    return web.json_response(res, headers=NO_CACHE)


# 502: Bubbles — kichik TF (Binance spot) shamlaridan hajmi medianadan `thr` marta katta bo'lganlari:
# [vaqt ms, narx (o'rtacha: (h+l+2c)/4), hajm, xarid ulushi 0..1]. Eng kattasi ≤400 ta.
_BB_SUB = {"1m": "1m", "2m": "1m", "3m": "1m", "5m": "1m", "10m": "1m", "15m": "1m", "30m": "1m", "1h": "1m",
           "2h": "5m", "4h": "5m", "1d": "15m", "1w": "4h"}
_BB_C: dict = {}


async def api_bubbles(request):
    body, _uid = await _body(request)
    if not (await pro_status(_uid))["on"]:          # 575: Bubbles — Pro
        return web.json_response({"pro": False, "b": []}, headers=NO_CACHE)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    tf = str(body.get("tf") or "")
    sub = _BB_SUB.get(tf)
    if not sub or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        return web.json_response({"b": [], "err": "tf"}, headers=NO_CACHE)
    try:
        thr = max(1.5, min(float(body.get("thr") or 3), 20))
    except (TypeError, ValueError):
        thr = 3.0
    tms, sms = _TF_MS[tf], _TF_MS[sub]
    ratio = max(1, tms // sms)
    n = max(10, min(int(body.get("n") or 120), 500, 4000 // ratio))
    now = int(time.time() * 1000)
    start = now - now % tms - (n - 1) * tms
    mk = await _of_mk(body, sym)
    if mk == "na":
        return web.json_response({"b": [], "err": "na"}, headers=NO_CACHE)
    key = (sym, tf, n, thr, now // 20000, mk)
    hit = _BB_C.get(key)
    if hit:
        return web.json_response(hit, headers=NO_CACHE)
    subs = await _sub_klines(sym, sub, start, now, mk)
    if not subs or getattr(subs[0], "tb", None) is None:
        return web.json_response({"b": [], "err": "src"}, headers=NO_CACHE)
    vols = sorted(c.volume for c in subs if c.volume > 0)
    if not vols:
        return web.json_response({"b": []}, headers=NO_CACHE)
    med = vols[len(vols) // 2]
    big = [c for c in subs if c.volume >= med * thr]
    big.sort(key=lambda c: -c.volume)
    f = lambda v: float(f"{v:.5g}")
    out = [[c.open_ms + sms // 2, f((c.high + c.low + 2 * c.close) / 4), f(c.volume),
            round(max(0.0, min(1.0, (c.tb or 0) / c.volume)), 3)] for c in big[:400]]
    out.sort(key=lambda r: r[0])
    res = {"b": out, "sub": sub, "med": f(med)}
    if len(_BB_C) > 200:
        _BB_C.clear()
    _BB_C[key] = res
    return web.json_response(res, headers=NO_CACHE)


# ===== 513: Likvidatsiya heatmap'i (model, CoinGlass kabi) =====
# Binance futures OI tarixi (sumOpenInterestValue, USD) va shu davr shamlari: OI o'sgan davrda yangi pozitsiyalar sham yopilish
# narxida ochilgan deb olinadi; long/short ulushi — taker buy ulushi; leverage taqsimoti _LQ_LEV. Likvidatsiya narxi:
# long = narx×(1−1/lev+0.004), short = narx×(1+1/lev−0.004). OI kamaysa — barcha darajalar mutanosib kamayadi; narx darajadan
# o'tsa (long: low ≤ daraja, short: high ≥ daraja) — daraja yuviladi. Har grafik TF shami oxiridagi holat — ustun.
_LQ_LEV = ((10, 0.30), (25, 0.25), (50, 0.25), (100, 0.20))
_LQ_PER = {"1m": "5m", "2m": "5m", "3m": "5m", "5m": "5m", "10m": "5m", "15m": "5m", "30m": "15m", "1h": "15m",
           "2h": "30m", "4h": "1h", "1d": "4h", "1w": "1d"}
_LQ_C: dict = {}


async def _of_fetch(kind: str, sym: str, period: str):
    url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
    if url:
        import httpx
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{url}/mkt", json={"kind": kind, "sym": sym, "period": period},
                             headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
        r.raise_for_status()
        return r.json().get("d")
    import cexrelay
    return await cexrelay.mkt_fetch(kind, sym, period)


async def api_liqmap(request):
    body, _uid = await _body(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT"
    tf = str(body.get("tf") or "1h")
    per = _LQ_PER.get(tf)
    if not per or not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        return web.json_response({"cols": [], "err": "tf"}, headers=NO_CACHE)
    # 514: tanlangan leverage'lar (vaznlar qayta me'yorlanadi)
    try:
        lv = sorted({int(x) for x in (body.get("levs") or []) if int(x) in (10, 25, 50, 100)})
    except (TypeError, ValueError):
        lv = []
    LEV = [(l, w) for l, w in _LQ_LEV if not lv or l in lv]
    ws = sum(w for _l, w in LEV) or 1
    LEV = [(l, w / ws) for l, w in LEV]
    key = (sym, tf, tuple(l for l, _w in LEV))
    hit = _LQ_C.get(key)
    if hit and time.monotonic() - hit[0] < 90:
        return web.json_response(hit[1], headers=NO_CACHE)
    try:
        oi = await _of_fetch("oi", sym, per)
    except Exception as e:
        log.info("Liq heatmap OI olinmadi (%s): %s", sym, type(e).__name__)
        oi = None
    if not oi or len(oi) < 10:
        return web.json_response({"cols": [], "err": "oi"}, headers=NO_CACHE)
    oi = sorted((int(t), float(v)) for t, v in oi)
    pms = _TF_MS[per]
    ks = await _sub_klines(sym, per, oi[0][0], int(time.time() * 1000))
    K = {c.open_ms: c for c in ks}
    if not K:
        return web.json_response({"cols": [], "err": "src"}, headers=NO_CACHE)
    last = ks[-1].close
    st = _nice(last * 0.001)
    tms = _TF_MS.get(tf, 3_600_000)
    off = 4 * 86_400_000 if tf == "1w" else 0
    LG: dict = {}
    SH: dict = {}
    cols = []
    prev = None
    cur_b = None
    snap = None
    for t, v in oi:
        tb0 = t - t % pms
        c = K.get(tb0 - pms) or K.get(tb0)            # OI — davr oxiridagi holat: o'sha davr shami
        if c is None:
            prev = v
            continue
        if prev is not None and prev > 0:
            d = v - prev
            if d > 0:
                br = max(0.05, min(0.95, (c.tb or c.volume / 2) / c.volume)) if c.volume else 0.5
                px = c.close
                for lev, w in LEV:
                    lp = px * (1 - 1 / lev + 0.004)
                    sp = px * (1 + 1 / lev - 0.004)
                    LG[int(lp // st)] = LG.get(int(lp // st), 0.0) + d * br * w
                    SH[int(sp // st)] = SH.get(int(sp // st), 0.0) + d * (1 - br) * w
            elif d < 0:
                f = max(0.0, 1 + d / prev)
                for M in (LG, SH):
                    for k in list(M):
                        M[k] *= f
        prev = v
        lo_i, hi_i = int(c.low // st), int(c.high // st)
        for k in [k for k in LG if k >= lo_i]:
            del LG[k]
        for k in [k for k in SH if k <= hi_i]:
            del SH[k]
        for M in (LG, SH):                       # juda kichik va juda uzoq (±25%) darajalar tashlanadi
            for k in [k for k, x in M.items() if x < 1 or abs(k * st - c.close) > c.close * 0.25]:
                del M[k]
        b = t - (t - off) % tms
        if cur_b is not None and b != cur_b and snap:
            cols.append(snap)
        cur_b = b
        allk = set(LG) | set(SH)
        if allk:
            lo, hi = min(allk), max(allk)
            snap = [b, lo, [round(LG.get(i, 0.0) + SH.get(i, 0.0)) for i in range(lo, hi + 1)],
                    [round(LG.get(i, 0.0)) for i in range(lo, hi + 1)]]
        else:
            snap = None
    live = None
    if snap:
        live = [snap[0], snap[1], snap[2], snap[3]]
        cols.append(snap)
    # 514: har ustun [vaqt, b0, jami, long] — mijoz long/short ni ajrata oladi (short = jami − long)
    res = {"step": st, "cols": cols[-300:], "live": live, "per": per}
    if len(_LQ_C) > 100:
        _LQ_C.clear()
    _LQ_C[key] = (time.monotonic(), res)
    return web.json_response(res, headers=NO_CACHE)


_PUB_KEY = re.compile(r"^[A-Za-z0-9_-]{4,40}$")


# ===== 683: Google orqali kirish / ulash; Telegram'siz hisoblar =====
# Tugma to'g'ridan-to'g'ri accounts.google.com ni ochadi (OAuth, response_type=id_token, response_mode=form_post) — boshqa
# domen bo'lgani uchun kompyuter/Android ilovasi uni tizim brauzerida ochadi (Google ilova ichidagi webview'da kirishni
# bloklaydi). Google natijani /auth/google/cb ga POST qiladi; kirishda state="t.<tok>" — desk_login qatori to'ldiriladi
# va ilova Telegram kirishidagi kabi op=poll bilan sessiya oladi; ulashda state="l.<uid>.<exp>.<sig>". Client secret kerak emas.
_GJ = {"at": 0.0, "k": {}}
_EXT0 = 8_000_000_000_000_000   # = web.EXT_BASE (webapp web'ni import qilmaydi)
_TGL: dict = {}          # Telegram ulash: tok -> (hisob, yaratilgan vaqt)


def _gcid() -> str:
    return os.getenv("GOOGLE_CLIENT_ID", "").strip()


def _gon(body) -> bool:
    """687: Google tugmasi ko'rinadimi. GOOGLE_TESTING=1 (Google ilovasi «Testing» — faqat test foydalanuvchilar kira oladi)
    bo'lsa faqat ?gt=1 bilan belgilangan qurilmada; aks holda boshqalar Google'ning «Access blocked» xatosini ko'rardi."""
    return bool(_gcid()) and (os.getenv("GOOGLE_TESTING", "") != "1" or bool(body.get("gt")))


def _hm(msg: str) -> str:
    import hashlib as _hl
    import hmac as _hmac
    return _hmac.new(_hl.sha256(b"auth683" + config.BOT_TOKEN.encode()).digest(), msg.encode(), _hl.sha256).hexdigest()[:32]


def _gurl(request, state: str) -> str:
    from urllib.parse import urlencode
    q = {"client_id": _gcid(), "redirect_uri": f"https://{request.host}/auth/google/cb", "response_type": "id_token",
         "response_mode": "form_post", "scope": "openid email profile", "state": state, "nonce": _hm("n" + state),
         "prompt": "select_account"}
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(q)


def _b64u(x: str) -> bytes:
    import base64
    return base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))


async def _gkeys(kid: str) -> dict:
    if kid not in _GJ["k"] and time.time() - _GJ["at"] > 60:
        import httpx
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get("https://www.googleapis.com/oauth2/v3/certs")
        r.raise_for_status()
        _GJ["k"], _GJ["at"] = {k["kid"]: k for k in r.json().get("keys") or []}, time.time()
    return _GJ["k"].get(kid) or {}


def gverify(tok: str, jwk: dict, aud: str, nonce: str, now: float | None = None) -> dict | None:
    """Google ID token (RS256) — imzo, iss, aud, muddat, nonce. To'g'ri bo'lsa claims, aks holda None."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    try:
        h64, p64, s64 = tok.split(".")
        hd, cl = json.loads(_b64u(h64)), json.loads(_b64u(p64))
        if hd.get("alg") != "RS256" or not jwk.get("n"):
            return None
        pub = rsa.RSAPublicNumbers(int.from_bytes(_b64u(jwk["e"]), "big"), int.from_bytes(_b64u(jwk["n"]), "big")).public_key()
        pub.verify(_b64u(s64), f"{h64}.{p64}".encode(), padding.PKCS1v15(), hashes.SHA256())
    except Exception:
        return None
    now = time.time() if now is None else now
    if cl.get("iss") not in ("https://accounts.google.com", "accounts.google.com") or cl.get("aud") != aud \
            or float(cl.get("exp") or 0) < now - 60 or cl.get("nonce") != nonce or not cl.get("sub"):
        return None
    return cl


def _apage(ok: bool, msg: str) -> web.Response:
    import html as _h
    col = "#c2f23a" if ok else "#ff5c5c"
    body = (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Trade Controller</title><body style="margin:0;background:#050506;color:#e8ecdf;font-family:sans-serif;'
            f'display:grid;place-items:center;min-height:100vh;text-align:center;padding:24px;box-sizing:border-box">'
            f'<div><div style="font-size:42px;color:{col}">{"✓" if ok else "✕"}</div><p style="font-size:17px;max-width:420px">'
            f'{_h.escape(msg)}</p></div><script>setTimeout(function(){{try{{window.close()}}catch(e){{}}}},1500)</script>')
    return web.Response(text=body, content_type="text/html", headers=NO_CACHE)


async def auth_google_cb(request):
    """683: Google javobi (form_post) — kirish (state t.) yoki mavjud hisobga ulash (state l.)."""
    d = await request.post()
    st, idt = str(d.get("state") or ""), str(d.get("id_token") or "")
    ok_t = "Tayyor — ilovaga qayting. / Готово — вернитесь в приложение. / Done — return to the app."
    if not idt or not _gcid():
        return _apage(False, "Kirish bekor qilindi. / Вход отменён. / Sign-in cancelled.")
    try:
        hd = json.loads(_b64u(idt.split(".")[0]))
        cl = gverify(idt, await _gkeys(str(hd.get("kid") or "")), _gcid(), _hm("n" + st))
    except Exception:
        log.warning("Google kirishi: token tekshirilmadi", exc_info=True)
        cl = None
    if not cl:
        return _apage(False, "Google javobi tasdiqlanmadi — qayta urinib ko'ring. / Try again.")
    sub, email = str(cl["sub"]), str(cl.get("email") or "")
    name = str(cl.get("name") or email.split("@")[0] or "Trader")
    if st.startswith("t."):
        uid = await db.auth_find("google", sub)
        if uid is None:
            uid = await db.ext_new(name)
            await db.auth_link("google", sub, uid, email)
            log.info("Google: yangi hisob %s", uid)
        if not await db.desk_confirm(st[2:], uid, name, ""):
            return _apage(False, "Kirish kodi eskirdi — ilovada qayta bosing. / The code expired — try again in the app.")
        return _apage(True, ok_t)
    p = st.split(".")
    if len(p) == 4 and p[0] == "l" and p[1].isdigit() and p[2].isdigit() and int(p[2]) > time.time() \
            and _hm(f"{p[1]}.{p[2]}") == p[3]:
        if not await db.auth_link("google", sub, int(p[1]), email):
            return _apage(False, "Bu Google hisobi boshqa hisobga ulangan. / This Google account is linked to another account.")
        return _apage(True, ok_t)
    return _apage(False, "Havola yaroqsiz. / Invalid link.")


# ===== 684: passkey (WebAuthn) — tekin, tashqi xizmatsiz. Attestation 'none' (qurilma tasdig'i talab qilinmaydi),
# kalit qurilmada/hisob menejerida (iCloud, Google) sinxron. rpId — so'rov domeni (passkey shu domenda ishlaydi).
# Tekshiruv: challenge (bir martalik, 5 daq), origin == https://<domen>, rpIdHash, UP bayrog'i; kirishda imzo
# authData || sha256(clientDataJSON) ustida saqlangan ochiq kalit bilan (ES256 / RS256). Yangi kutubxonasiz (cryptography).
_PKC: dict = {}           # challenge -> (maqsad, hisob|None, vaqt)


def cbor(b: bytes, i: int = 0):
    """Minimal CBOR (WebAuthn attestationObject / COSE kalit uchun): butun, bayt, matn, massiv, map, true/false/null."""
    ib = b[i]
    mt, ai = ib >> 5, ib & 31
    i += 1
    if ai < 24:
        n = ai
    elif ai in (24, 25, 26, 27):
        k = 1 << (ai - 24)
        n = int.from_bytes(b[i:i + k], "big")
        i += k
    else:
        raise ValueError("cbor")
    if mt == 0:
        return n, i
    if mt == 1:
        return -1 - n, i
    if mt == 2:
        return b[i:i + n], i + n
    if mt == 3:
        return b[i:i + n].decode(), i + n
    if mt == 4:
        out = []
        for _ in range(n):
            v, i = cbor(b, i)
            out.append(v)
        return out, i
    if mt == 5:
        out = {}
        for _ in range(n):
            k_, i = cbor(b, i)
            v, i = cbor(b, i)
            out[k_] = v
        return out, i
    if mt == 7 and ai in (20, 21, 22):
        return {20: False, 21: True, 22: None}[ai], i
    raise ValueError("cbor")


def _b64e(b: bytes) -> str:
    import base64
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def pk_cose(cose: dict):
    """COSE kalit -> (SPKI DER, alg). ES256 (-7) va RS256 (-257)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    alg = cose.get(3)
    if alg == -7 and cose.get(1) == 2 and cose.get(-1) == 1:
        k = ec.EllipticCurvePublicNumbers(int.from_bytes(cose[-2], "big"), int.from_bytes(cose[-3], "big"), ec.SECP256R1()).public_key()
    elif alg == -257 and cose.get(1) == 3:
        k = rsa.RSAPublicNumbers(int.from_bytes(cose[-2], "big"), int.from_bytes(cose[-1], "big")).public_key()
    else:
        raise ValueError("alg")
    return k.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo), alg


def _pk_cd(cdj: bytes, typ: str, host: str) -> str | None:
    """clientDataJSON — tur, origin; challenge qaytariladi (tekshiruv chaqiruvchida)."""
    try:
        cd = json.loads(cdj)
    except Exception:
        return None
    if cd.get("type") != typ or cd.get("origin") != f"https://{host}":
        return None
    return str(cd.get("challenge") or "")


def pk_reg_verify(cdj: bytes, att: bytes, host: str, chal: str):
    """Ro'yxat: (cred_id b64url, SPKI DER, alg, signCount) yoki None."""
    import hashlib as _hl
    if _pk_cd(cdj, "webauthn.create", host) != chal:
        return None
    try:
        ao, _ = cbor(att)
        ad = ao["authData"]
        if ad[:32] != _hl.sha256(host.encode()).digest() or not ad[32] & 0x01 or not ad[32] & 0x40:
            return None
        cnt = int.from_bytes(ad[33:37], "big")
        ln = int.from_bytes(ad[53:55], "big")
        cid = ad[55:55 + ln]
        cose, _ = cbor(ad, 55 + ln)
        pub, alg = pk_cose(cose)
    except Exception:
        return None
    return _b64e(cid), pub, alg, cnt


def pk_login_verify(cdj: bytes, ad: bytes, sig: bytes, host: str, chal: str, pub: bytes, alg: int):
    """Kirish: imzo to'g'ri bo'lsa signCount, aks holda None."""
    import hashlib as _hl
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec, padding
    if _pk_cd(cdj, "webauthn.get", host) != chal or len(ad) < 37:
        return None
    if ad[:32] != _hl.sha256(host.encode()).digest() or not ad[32] & 0x01:
        return None
    try:
        k = serialization.load_der_public_key(pub)
        msg = ad + _hl.sha256(cdj).digest()
        if alg == -7:
            k.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
        else:
            k.verify(sig, msg, padding.PKCS1v15(), hashes.SHA256())
    except Exception:
        return None
    return int.from_bytes(ad[33:37], "big")


def _pk_chal(purpose: str, uid=None) -> str:
    import secrets
    now = time.time()
    for k in [k for k, v in _PKC.items() if now - v[2] > 300]:
        _PKC.pop(k, None)
    if len(_PKC) > 5000:
        _PKC.clear()
    c = _b64e(secrets.token_bytes(32))
    _PKC[c] = (purpose, uid, now)
    return c


def _pk_take(c: str, purpose: str):
    v = _PKC.pop(c, None)
    if not v or v[0] != purpose or time.time() - v[2] > 300:
        return False, None
    return True, v[1]


async def auth_warm(_app=None):
    """683: Telegram -> Telegram'siz hisob xaritasi (initData tekshiruvi va bildirishnomalar uchun)."""
    import web as _w
    try:
        for r in await db.auth_tg_all():
            _w.TG2EXT[int(r["sub"])] = r["user_id"]
            _w.EXT2TG[r["user_id"]] = int(r["sub"])
    except Exception:
        log.warning("Ulangan Telegram ro'yxati olinmadi", exc_info=True)


async def api_desk(request):
    """452: kompyuter ilovasiga Telegram orqali kirish.
    op=start -> {tok, url (t.me/<bot>?start=desk_<tok>)}; op=poll {tok} -> {ok:false} yoki {ok, sid, user}.
    sid = `desk.<uid>.<exp>.<sig>` — ilova uni initData o'rnida yuboradi (web.desk_verify)."""
    import secrets
    try:
        body = await request.json()
    except Exception:
        body = {}
    op = str(body.get("op") or "")
    bot = request.app["bot_username"] or ""
    if op == "start":
        tok = secrets.token_urlsafe(18)
        if not bot or not await db.desk_new(tok):
            raise web.HTTPServiceUnavailable()
        import hashlib as _hl
        code = f"{int(_hl.sha256(tok.encode()).hexdigest()[:8], 16) % 10000:04d}"     # 482: botdagi kod bilan bir xil
        out = {"tok": tok, "code": code, "url": f"https://t.me/{bot}?start=desk_{tok}"}
        if _gon(body):
            out["g"] = _gurl(request, "t." + tok)        # 683: Google orqali kirish — o'sha tok bilan (poll bir xil)
        return web.json_response(out, headers=NO_CACHE)
    if op == "poll":
        tok = str(body.get("tok") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,40}", tok):
            raise web.HTTPBadRequest()
        r = await db.desk_take(tok)
        if not r or not DESK_SIGN:
            return web.json_response({"ok": False}, headers=NO_CACHE)
        import web as _w
        uid = _w.TG2EXT.get(r["user_id"], r["user_id"])     # 683: Telegram'siz hisobga ulangan Telegram bilan kirish
        return web.json_response({"ok": True, "sid": DESK_SIGN(uid),
                                  "user": {"id": uid, "first_name": r["name"] or "", "username": r["uname"] or ""}},
                                 headers=NO_CACHE)
    if op == "revoke":
        # 483: barcha kompyuter sessiyalarini bekor qilish; chaqirgan kompyuterga yangi sessiya qaytariladi (u chiqib ketmaydi)
        await desk_rev_sync()
        idata = str(body.get("initData") or "")
        uid = _verify(idata)
        if uid is None:
            raise web.HTTPForbidden()
        import web as _w
        _w.DESK_REV[uid] = await db.desk_revoke(uid)
        sid = DESK_SIGN(uid) if (DESK_SIGN and idata.startswith("desk.") and body.get("keep") is not False) else None
        return web.json_response({"ok": True, "sid": sid}, headers=NO_CACHE)
    if op in ("pkopts", "pkreg", "pklogin"):
        # 684: passkey — kirish (login), yangi Telegram'siz hisob (reg), mavjud hisobga qo'shish (add, kirgan bo'lish kerak)
        import base64
        host = request.host.split(":")[0]
        mode = str(body.get("mode") or "login")
        uid = None
        if mode == "add" or (op == "pkreg" and mode == "add"):
            await desk_rev_sync()
            uid = _verify(str(body.get("initData") or ""))
            if uid is None:
                raise web.HTTPForbidden()
        d64 = lambda k: base64.urlsafe_b64decode(str(body.get(k) or "") + "=" * (-len(str(body.get(k) or "")) % 4))
        if op == "pkopts":
            if mode not in ("login", "reg", "add"):
                raise web.HTTPBadRequest()
            out = {"challenge": _pk_chal(mode, uid), "rpId": host}
            if mode != "login":
                import secrets
                out["user"] = {"id": _b64e(str(uid).encode() if uid else secrets.token_bytes(16)),
                               "name": "Trade Controller", "displayName": "Trade Controller"}
                if uid:
                    out["exclude"] = [r["cred_id"] for r in await db.pk_of(uid)]
            return web.json_response(out, headers=NO_CACHE)
        chal = str(body.get("chal") or "")
        try:
            cdj = d64("cd")
        except Exception:
            raise web.HTTPBadRequest()
        if op == "pkreg":
            ok, cuid = _pk_take(chal, mode)
            if not ok or (mode == "add" and cuid != uid) or mode not in ("reg", "add"):
                return web.json_response({"ok": False, "err": "chal"}, headers=NO_CACHE)
            try:
                rv = pk_reg_verify(cdj, d64("att"), host, chal)
            except Exception:
                rv = None
            if not rv:
                return web.json_response({"ok": False, "err": "verify"}, headers=NO_CACHE)
            cid, pub, alg, cnt = rv
            if mode == "reg":
                uid = await db.ext_new("Trader")
                log.info("Passkey: yangi hisob %s", uid)
            if not await db.pk_add(cid, uid, pub, alg, cnt):
                return web.json_response({"ok": False, "err": "dup"}, headers=NO_CACHE)
            if mode == "add":
                return web.json_response({"ok": True}, headers=NO_CACHE)
            return web.json_response({"ok": True, "sid": DESK_SIGN(uid), "user": {"id": uid, "first_name": "Trader", "username": ""}},
                                     headers=NO_CACHE)
        ok, _ = _pk_take(chal, "login")
        row = await db.pk_get(str(body.get("id") or "")) if ok else None
        if not row:
            return web.json_response({"ok": False, "err": "unknown" if ok else "chal"}, headers=NO_CACHE)
        try:
            cnt = pk_login_verify(cdj, d64("ad"), d64("sig"), host, chal, bytes(row["pub"]), row["alg"])
        except Exception:
            cnt = None
        if cnt is None:
            return web.json_response({"ok": False, "err": "verify"}, headers=NO_CACHE)
        await db.pk_used(row["cred_id"], cnt)
        uid = row["user_id"]
        nm = await db.user_name(uid)
        return web.json_response({"ok": True, "sid": DESK_SIGN(uid), "user": {"id": uid, "first_name": (nm and nm["first_name"]) or "Trader",
                                                                              "username": (nm and nm["username"]) or ""}}, headers=NO_CACHE)
    if op in ("auths", "glink", "tglink", "tglinkpoll"):
        # 683: kirish usullari — holat, Google'ni ulash, Telegram'siz hisobga Telegram'ni ulash
        await desk_rev_sync()
        uid = _verify(str(body.get("initData") or ""))
        if uid is None:
            raise web.HTTPForbidden()
        import web as _w
        ext = uid >= _w.EXT_BASE
        if op == "auths":
            g = [r["email"] or "Google" for r in await db.auth_of(uid) if r["provider"] == "google"]
            return web.json_response({"ext": ext, "tg": (not ext) or uid in _w.EXT2TG, "google": g[0] if g else None,
                                      "gon": _gon(body), "pk": len(await db.pk_of(uid))}, headers=NO_CACHE)
        if op == "glink":
            if not _gcid():
                raise web.HTTPServiceUnavailable()
            exp = int(time.time()) + 900
            return web.json_response({"url": _gurl(request, f"l.{uid}.{exp}.{_hm(f'{uid}.{exp}')}")}, headers=NO_CACHE)
        if not ext:
            raise web.HTTPBadRequest()
        if op == "tglink":
            tok = secrets.token_urlsafe(18)
            if not bot or not await db.desk_new(tok):
                raise web.HTTPServiceUnavailable()
            now = time.time()
            for k in [k for k, v in _TGL.items() if now - v[1] > 1000]:
                _TGL.pop(k, None)
            _TGL[tok] = (uid, now)
            import hashlib as _hl
            code = f"{int(_hl.sha256(tok.encode()).hexdigest()[:8], 16) % 10000:04d}"
            return web.json_response({"tok": tok, "code": code, "url": f"https://t.me/{bot}?start=desk_{tok}"}, headers=NO_CACHE)
        tok = str(body.get("tok") or "")
        pend = _TGL.get(tok)
        if not pend or pend[0] != uid:
            raise web.HTTPBadRequest()
        r = await db.desk_take(tok)
        if not r:
            return web.json_response({"ok": False}, headers=NO_CACHE)
        _TGL.pop(tok, None)
        tg = int(r["user_id"])
        # egasi qarori: shu Telegram'da allaqachon hisob bo'lsa (botdan ulashdan oldin foydalangan) — rad, hisoblar aralashmaydi
        fs = await db.user_first_seen(tg)
        if tg in _w.TG2EXT or tg >= _w.EXT_BASE or (fs is not None and fs.timestamp() < pend[1] - 60):
            return web.json_response({"ok": False, "err": "tg_exists"}, headers=NO_CACHE)
        if not await db.auth_link("tg", str(tg), uid):
            return web.json_response({"ok": False, "err": "tg_exists"}, headers=NO_CACHE)
        _w.TG2EXT[tg], _w.EXT2TG[uid] = uid, tg
        log.info("Telegram ulandi: hisob %s", uid)
        return web.json_response({"ok": True}, headers=NO_CACHE)
    if op == "me":
        await desk_rev_sync()
        uid = _verify(str(body.get("initData") or ""))
        if uid is None:
            raise web.HTTPForbidden()
        return web.json_response({"ok": True, "id": uid}, headers=NO_CACHE)
    raise web.HTTPBadRequest()


async def api_chartpub(request):
    """437: ulashish. op=put {sym, tf, d (chizmalar), inds} -> {key} (startapp=ch_<key>);
    op=sig {sig, d, inds} — signal muallifi tahlilni biriktiradi (kalit 'sig<id>', d bo'sh — o'chirish);
    op=tpl {k, n, v} -> {key} (startapp=tp_<key>); op=get {key} -> {kind, sym, tf, data}. Hajm ≤ 200 KB, kuniga ≤ 100 ta."""
    import json as _json
    import secrets
    body, uid = await _body(request)
    op = str(body.get("op") or "")
    if op == "get":
        key = str(body.get("key") or "")
        if not _PUB_KEY.match(key):
            raise web.HTTPBadRequest()
        r = await db.chart_share_get(key)
        if not r:
            return web.json_response({"ok": False}, headers=NO_CACHE)
        return web.json_response({"ok": True, "kind": r["kind"], "sym": r["sym"], "tf": r["tf"], "data": _json.loads(r["data"]),
                                  "mine": r["user_id"] == uid}, headers=NO_CACHE)
    if await db.chart_share_count(uid) >= 100:
        raise web.HTTPTooManyRequests()
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())[:20] or None
    tf = body.get("tf") if body.get("tf") in _TF_MS else None
    if op == "tpl":
        k = str(body.get("k") or "")
        if not re.fullmatch(r"[a-z]{2,6}", k):
            raise web.HTTPBadRequest()
        data = {"k": k, "n": str(body.get("n") or "")[:40], "v": body.get("v")}
        kind, key = "tpl", secrets.token_urlsafe(9)
    else:
        d = body.get("d") if isinstance(body.get("d"), list) else []
        inds = body.get("inds") if isinstance(body.get("inds"), list) else []
        data = {"d": d[:80], "inds": inds[:20]}
        if op == "sig":
            try:
                sig = await db.get_signal(int(body.get("sig")))
            except (TypeError, ValueError):
                raise web.HTTPBadRequest()
            ws = await db.get_workspace(sig["workspace_id"]) if sig else None
            if not _can(ws, uid):
                raise web.HTTPForbidden()
            key, kind, sym = f"sig{sig['id']}", "sig", sig["symbol"]
            if not d:
                await db.chart_share_del(key)
                return web.json_response({"ok": True, "key": None}, headers=NO_CACHE)
        elif op == "put":
            kind, key = "ch", secrets.token_urlsafe(9)
        else:
            raise web.HTTPBadRequest()
    js = _json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if len(js) > 200_000:
        raise web.HTTPRequestEntityTooLarge(max_size=200_000, actual_size=len(js))
    await db.chart_share_put(key, uid, kind, sym, tf, js)
    return web.json_response({"ok": True, "key": key}, headers=NO_CACHE)


_CH_KEY = re.compile(r"^(dr:[A-Z0-9]{1,20}|tpl|tpd|inds|cs|wl|il|dl|drfav)$")


async def api_chart(request):
    """420: grafik sozlamalari sinxroni. {op:'all'} -> {v: {k: [qiymat, at]}}; {op:'put', items:[{k, v, at}]} — oxirgi yozuv yutadi.
    Kalit: dr:<TANGA> (chizmalar), tpl/tpd (shablonlar), inds (indikatorlar). Har qiymat ≤ 64 KB, foydalanuvchiga ≤ 300 kalit."""
    import json as _json
    body, uid = await _body(request)
    if body.get("op") == "put":
        now = int(time.time() * 1000)
        items = []
        for it in (body.get("items") if isinstance(body.get("items"), list) else [])[:80]:
            if not isinstance(it, dict):
                continue
            k = str(it.get("k") or "")
            if not _CH_KEY.match(k):
                continue
            v = it.get("v")
            vt = None if v is None else _json.dumps(v, ensure_ascii=False, separators=(",", ":"))
            if vt is not None and len(vt) > 65536:
                continue
            try:
                at = min(int(it.get("at") or 0), now + 60000)
            except (TypeError, ValueError):
                continue
            if at > 0:
                items.append((k, vt, at))
        n = await db.chart_put(uid, items) if items else 0
        return web.json_response({"ok": True, "n": n}, headers=NO_CACHE)
    rows = await db.chart_all(uid)
    return web.json_response({"ok": True, "v": {r["k"]: [None if r["v"] is None else _json.loads(r["v"]), r["at"]] for r in rows}},
                             headers=NO_CACHE)


_AL_SYM = re.compile(r"^[A-Z0-9]{1,20}$")


async def api_alerts(request):
    """418: narx alertlari — {op: list|add|move|del, sym, mkt, price, id, note}. Ro'yxat — shu tanga bo'yicha (sym berilsa)."""
    import notify
    body, uid = await _body(request)
    op = str(body.get("op") or "list")
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    import idx
    ix = body.get("mkt") == "ix" and idx.is_idx(sym)           # 733: SPX indeksi «SPXUSDT» tokeniga aylanib ketardi
    if sym and not ix and not sym.endswith(config.QUOTE):
        sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + config.QUOTE
    mkt = "ix" if ix else "futures" if body.get("mkt") == "futures" else "crypto"
    try:
        price = float(body.get("price") or 0)
        aid = int(body.get("id") or 0)
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    if op in ("add", "move"):
        if not (price > 0 and price < 1e12):
            raise web.HTTPBadRequest()
    if op == "add":
        if not _AL_SYM.match(sym):
            raise web.HTTPBadRequest()
        ref = None
        if body.get("mkt") == "dfs":                           # 733: Dip Funded hisobi — aksiya bo'lsa narx ham o'sha yerdan
            ref = await notify.alert_price(sym, "dfs")
            mkt = "dfs" if ref else mkt
        ref = ref or await notify.alert_price(sym, mkt)
        note = str(body.get("note") or "").strip()[:120] or None
        lim = db.ALERT_MAX if (await pro_status(uid))["on"] else config.FREE_ALERT_MAX    # 532: bepulda 10 ta
        nid = await db.alert_add(uid, sym, mkt, price, ref, note, lim)
        if nid is None:
            return web.json_response({"ok": False, "err": "max", "max": lim, "pro": lim < db.ALERT_MAX}, headers=NO_CACHE)
    elif op == "move":
        cur = await db.alert_list(uid)
        a = next((x for x in cur if x["id"] == aid), None)
        if not a:
            raise web.HTTPNotFound()
        await db.alert_move(uid, aid, price, await notify.alert_price(a["sym"], a["mkt"]))
    elif op == "del":
        await db.alert_del(uid, aid)
    rows = await db.alert_list(uid, sym if _AL_SYM.match(sym or "-") else None)
    return web.json_response({"ok": True, "a": [{"id": r["id"], "sym": r["sym"], "mkt": r["mkt"], "p": r["price"], "ref": r["ref"],
                                                  "note": r["note"], "hit": bool(r["fired_at"])} for r in rows]}, headers=NO_CACHE)


async def api_wallalert(request):
    """527: devor xabarlari obunasi — {op: list|set|del|on, sym, min, on}. min — $ (0 = avto: atrofidagi o'rtachadan 8×).
    724: op=on — bosh o'chirgich (`wall_on:<uid>`); set + on — coin belgisini foydalanuvchining o'zi bosgan."""
    body, uid = await _body(request)
    op = str(body.get("op") or "list")
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC|FDUSD)$", "", sym) + "USDT" if sym else ""
    if op in ("set", "del") and not re.fullmatch(r"[A-Z0-9]{2,20}USDT", sym):
        raise web.HTTPBadRequest()
    if op == "set":
        try:
            mn = max(0.0, min(1e10, float(body.get("min") or 0)))
        except (TypeError, ValueError):
            mn = 0.0
        await db.wall_alert_set(uid, sym, mn)
    elif op == "del":
        await db.wall_alert_del(uid, sym)
    if op == "on" or (op == "set" and body.get("on")):
        await db.set_setting(f"wall_on:{uid}", "1" if body.get("on") else None)
    rows = await db.wall_alert_list(uid)
    return web.json_response({"ok": True, "a": [{"sym": r_["sym"], "min": r_["min_usd"]} for r_ in rows], "max": db.WALL_MAX,
                              "on": bool(await db.get_setting(f"wall_on:{uid}"))},
                             headers=NO_CACHE)


# 527: devorlarni kuzatish — obuna bo'lingan coinlar daqiqalik yoziladi (_HM), har yangi snapshotda ±3% oraliqdagi
# devorlar (narx×0.1% qadamda) oldingisi bilan solishtiriladi: olib tashlandi (narx tegmagan — ehtimoliy spoof) / yeyildi /
# narx yaqinlashdi (≤0.3%) / yangi katta devor (≥2× chegara). Foydalanuvchi + coin bo'yicha 3 daqiqada ≤1 xabar.
_WS: dict = {}
_WS_CD: dict = {}
_WT = {
    "uz": {"h": "<b>{s}</b> — order book devorlari", "pull": "{p} dagi {u} {sd} devori olib tashlandi — narx tegmadi (ehtimoliy spoof)",
           "eat": "{p} dagi {u} {sd} devori yeyildi", "near": "Narx {p} dagi {u} {sd} devoriga yaqinlashdi ({d}%)",
           "new": "{p} da yangi katta {sd} devori: {u}", "bid": "xarid", "ask": "sotuv"},
    "ru": {"h": "<b>{s}</b> — стены в стакане", "pull": "Стена {sd} {u} на {p} снята — цена не дошла (возможный спуфинг)",
           "eat": "Стена {sd} {u} на {p} съедена", "near": "Цена подошла к стене {sd} {u} на {p} ({d}%)",
           "new": "Новая крупная стена {sd} на {p}: {u}", "bid": "покупки", "ask": "продажи"},
    "en": {"h": "<b>{s}</b> — order book walls", "pull": "{sd} wall {u} at {p} pulled — price never touched (possible spoof)",
           "eat": "{sd} wall {u} at {p} eaten", "near": "Price approaching {sd} wall {u} at {p} ({d}%)",
           "new": "New large {sd} wall at {p}: {u}", "bid": "Bid", "ask": "Ask"},
}


def _wall_scan(sym: str, h: dict, thr0: float) -> list:
    """Oxirgi snapshot bo'yicha voqealar: [(tur, narx, usd, tomon, masofa%), ...]. Holat _WS[sym] da."""
    ts, b0, v, mid = h["S"][-1]
    st = h["step"]
    gs = _nice(mid * 0.001)
    G: dict = {}
    for i, x in enumerate(v):
        if x:
            p_ = (b0 + i + .5) * st
            if abs(p_ - mid) <= mid * 0.03:
                g = int(p_ // gs)
                G[g] = G.get(g, 0.0) + x
    if not G:
        return []
    thr = thr0 if thr0 > 0 else 8 * sum(G.values()) / len(G)
    W = {g: x for g, x in G.items() if x >= thr}
    S = _WS.get(sym)
    if S and ts - S["ts"] > 600_000:                 # 724: kuzatuv to'xtab qayta yoqilgan — eski devorlar «olib tashlandi» emas
        S = _WS.pop(sym) and None
    if S is None or S.get("ts") == ts:
        if S is None:
            _WS[sym] = {"ts": ts, "mid": mid, "w": {g: [x, 1] for g, x in W.items()}, "near": set(), "thr": thr}
        return []
    ev = []
    pm = S["mid"]
    lo_m, hi_m = min(pm, mid), max(pm, mid)
    neww: dict = {}
    for g, (x0, n) in S["w"].items():
        lo, hi = g * gs, (g + 1) * gs
        cur = G.get(g, 0.0)
        if cur >= x0 * 0.35:
            neww[g] = [cur, n + 1]
            continue
        if n < 3:
            continue
        touched = lo_m <= hi and hi_m >= lo
        ev.append(("eat" if touched else "pull", (g + .5) * gs, x0, "bid" if (g + .5) * gs < mid else "ask", 0))
    for g, x in W.items():
        if g not in neww:
            neww[g] = [x, 1]
            if x >= 2 * thr:
                ev.append(("new", (g + .5) * gs, x, "bid" if (g + .5) * gs < mid else "ask", 0))
    near = S["near"]
    for g, (x, n) in neww.items():
        c = (g + .5) * gs
        d = abs(c - mid) / mid
        if d <= 0.003 and g not in near and n >= 3:
            near.add(g)
            ev.append(("near", c, x, "bid" if c < mid else "ask", round(d * 100, 2)))
        elif d > 0.006:
            near.discard(g)
    near.intersection_update(neww.keys())
    S.update(ts=ts, mid=mid, w=neww, thr=thr)
    return ev


async def wall_loop(_app=None):
    import notify

    async def run():
        await asyncio.sleep(45)
        langs: dict = {}
        while True:
            try:
                rows = await db.wall_alerts_all()
                by: dict = {}
                for r_ in rows:
                    by.setdefault(r_["sym"], []).append(r_)
                if by and (_HM_T["task"] is None or _HM_T["task"].done()):
                    _HM_T["task"] = asyncio.get_running_loop().create_task(_hm_loop())
                for sym, subs in by.items():
                    h = _HM.get(sym)
                    if h is None:
                        try:
                            await _hm_snap(sym)
                        except Exception:
                            pass
                        h = _HM.get(sym)
                        if h is None:
                            continue
                    h["at"] = time.time()                # yozuv to'xtamasin
                    if not h["S"]:
                        continue
                    for thr0 in sorted({float(x["min_usd"] or 0) for x in subs}):
                        key = f"{sym}|{thr0}"
                        ev = _wall_scan(key, h, thr0)
                        if not ev:
                            continue
                        for sub in subs:
                            if float(sub["min_usd"] or 0) != thr0:
                                continue
                            uid = sub["user_id"]
                            ck = (uid, sym)
                            if time.time() - _WS_CD.get(ck, 0) < 180:
                                continue
                            if uid not in langs:
                                langs[uid] = i18n.normalize(await db.get_user_lang(uid))
                            T = _WT.get(langs[uid], _WT["en"])
                            lines = [T["h"].format(s=sym[:-4])]
                            for kind, p_, u, sd, d in ev[:5]:
                                lines.append("• " + T[kind].format(p=f"{p_:,.8g}".replace(",", " "), u="$" + _fk(u), sd=T[sd], d=d))
                            _WS_CD[ck] = time.time()
                            await notify.send(uid, "\n".join(lines), langs[uid], "/app?sym=" + sym[:-4])
            except Exception:
                log.info("Devor xabarlari", exc_info=True)
            await asyncio.sleep(30)
    asyncio.get_running_loop().create_task(run())


def _fk(v: float) -> str:
    return f"{v / 1e9:.2f}B" if v >= 1e9 else f"{v / 1e6:.2f}M" if v >= 1e6 else f"{v / 1e3:.0f}k" if v >= 1e3 else f"{v:.0f}"


async def _tg_user_avatar(uid: int) -> bytes | None:
    """470: foydalanuvchining Telegram profil rasmi — 256px kvadrat JPEG (Bot API). Yo'q/yashirin bo'lsa None."""
    import aiohttp
    from PIL import Image
    api = f"https://api.telegram.org/bot{config.BOT_TOKEN}"
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as cs:
        async with cs.get(api + "/getUserProfilePhotos", params={"user_id": uid, "limit": 1}) as r:
            ph = (await r.json()).get("result") or {}
        sizes = (ph.get("photos") or [[]])[0]
        if not sizes:
            return None
        fid = next((x for x in sizes if x.get("width", 0) >= 256), sizes[-1])["file_id"]
        async with cs.get(api + "/getFile", params={"file_id": fid}) as r:
            path = (await r.json())["result"]["file_path"]
        async with cs.get(f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{path}") as r:
            raw = await r.read()
    return _avatar_jpeg(raw)


def _avatar_jpeg(raw: bytes) -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(raw))
    if im.width * im.height > 40_000_000:
        raise ValueError("katta")
    im = im.convert("RGB")
    side = min(im.size)
    l, t = (im.width - side) // 2, (im.height - side) // 2
    im = im.crop((l, t, l + side, t + side)).resize((256, 256))
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=88)
    return out.getvalue()


async def api_avatar(request):
    """470: akkaunt avatari. op=get -> {url|null, own} (rasm yo'q yoki 24 soatdan eski bo'lsa — Telegram profil rasmi
    avtomatik olinadi; o'zi yuklagan rasm tegilmaydi); op=put {img: data-URL} -> o'z rasmi (256px JPEG);
    op=del -> o'z rasmini olib tashlab Telegram rasmiga qaytish. URL: /av/<key>.jpg"""
    import base64
    body, uid = await _body(request)
    op = body.get("op") or "get"
    if op == "put":
        raw = str(body.get("img") or "")
        if raw.startswith("data:image/"):
            raw = raw.split(",", 1)[-1]
        if not raw or len(raw) > 7_000_000:
            raise web.HTTPBadRequest()
        try:
            data = _avatar_jpeg(base64.b64decode(raw))
        except Exception:
            raise web.HTTPBadRequest()
        await db.set_user_avatar(uid, data, own=True)
    elif op == "del":
        await db.clear_own_avatar(uid)
    a = await db.user_avatar_info(uid)
    if not a or (not a["own"] and (a["age_h"] or 0) > 24) or (a and not a["own"] and not a["has"] and (a["age_h"] or 0) > 1):
        try:
            data = await _tg_user_avatar(uid)
        except Exception as ex:
            log.info("Avatar olinmadi (%s): %s", uid, ex)
            data = None
        await db.set_user_avatar(uid, data)
        a = await db.user_avatar_info(uid)
    url = f"/av/{a['key']}.jpg" if a and a["has"] else None
    return web.json_response({"url": url, "own": bool(a and a["own"])}, headers=NO_CACHE)


_BLOGO: dict = {"at": 0.0, "data": None}


async def bot_logo_png(request):
    """402: botning profil rasmi (Trade Controller logosi) — grafik burchagidagi belgi (TradingView logosi o'rniga).
    Bot API: getMe -> getUserProfilePhotos -> getFile; topilsa 6 soat, topilmasa 10 daqiqa xotirada."""
    import aiohttp
    from PIL import Image
    ttl = 6 * 3600 if _BLOGO["data"] else 600
    if time.time() - _BLOGO["at"] > ttl:
        _BLOGO["at"] = time.time()
        api = f"https://api.telegram.org/bot{config.BOT_TOKEN}"
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as cs:
                async with cs.get(api + "/getMe") as r:
                    me = (await r.json())["result"]["id"]
                async with cs.get(api + "/getUserProfilePhotos", params={"user_id": me, "limit": 1}) as r:
                    ph = (await r.json()).get("result") or {}
                sizes = (ph.get("photos") or [[]])[0]
                if sizes:
                    fid = next((x for x in sizes if x.get("width", 0) >= 160), sizes[-1])["file_id"]
                    async with cs.get(api + "/getFile", params={"file_id": fid}) as r:
                        path = (await r.json())["result"]["file_path"]
                    async with cs.get(f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{path}") as r:
                        raw = await r.read()
                    im = Image.open(io.BytesIO(raw)).convert("RGB")
                    im.thumbnail((128, 128))
                    out = io.BytesIO()
                    im.save(out, "PNG")
                    _BLOGO["data"] = out.getvalue()
        except Exception as ex:
            log.info("Bot logosi olinmadi: %s", ex)
    if not _BLOGO["data"]:
        raise web.HTTPNotFound(headers={"Cache-Control": "public, max-age=600"})
    return web.Response(body=_BLOGO["data"], content_type="image/png", headers={"Cache-Control": "public, max-age=21600"})


_SHOT_RL: dict = {}


async def api_chartshot(request):
    """398: to'liq ekran grafigining rasmi (ilova canvas'da chizadi, JPEG data-URL). Rasm Pillow bilan tekshirilib
    qayta saqlanadi (`share_images`, /sc/<key>.jpg, 30 kun). mode='dl' — havola (tg.downloadFile);
    mode='share' — `savePreparedInlineMessage` (rasm + «Trade Controller» tugmasi) → ilovada `shareMessage`."""
    import base64
    import secrets
    import aiohttp
    from PIL import Image
    body, uid = await _body(request)
    now = time.time()                                   # suiiste'mol: odamga soatiga 30 ta rasm
    q = [x for x in _SHOT_RL.get(uid, []) if now - x < 3600]
    if len(q) >= 30:
        raise web.HTTPTooManyRequests()
    _SHOT_RL[uid] = q + [now]
    raw = str(body.get("img") or "")
    if raw.startswith("data:image/"):
        raw = raw.split(",", 1)[-1]
    if not raw or len(raw) > 3_000_000:
        raise web.HTTPBadRequest()
    try:
        im = Image.open(io.BytesIO(base64.b64decode(raw)))
        if im.width * im.height > 12_000_000:
            raise ValueError("katta")
        im = im.convert("RGB")
    except Exception:
        raise web.HTTPBadRequest()
    key = secrets.token_urlsafe(10)
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=90, optimize=True, progressive=True)
    th = im.copy()
    th.thumbnail((360, 360 * im.height // max(1, im.width)))
    tout = io.BytesIO()
    th.save(tout, format="JPEG", quality=80)
    await db.share_image_put(key, out.getvalue())
    await db.share_image_put(key + "t", tout.getvalue())
    base = f"{config.WEB_URL}/sc/{key}"
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())[:24] or "chart"
    tf = str(body.get("tf") or "")[:4]
    res = {"url": base + ".jpg", "name": f"{sym}_{tf}_{time.strftime('%Y%m%d_%H%M')}.jpg"}
    if body.get("mode") == "share":
        bot = request.app["bot_username"]
        link = f"https://t.me/{bot}" if bot else config.WEB_URL
        r = {"type": "photo", "id": secrets.token_hex(16), "photo_url": base + ".jpg", "thumbnail_url": base + "t.jpg",
             "photo_width": im.width, "photo_height": im.height,
             "caption": f"📊 #{sym} · {tf}",
             "reply_markup": {"inline_keyboard": [[{"text": "🤖 Trade Controller", "url": link}]]}}
        ck = str(body.get("ck") or "")
        if bot and _PUB_KEY.match(ck):     # 437: chizmali grafikni ilovada ochish
            r["reply_markup"]["inline_keyboard"].insert(0, [{"text": "📊 Grafikni ochish", "url": f"https://t.me/{bot}?startapp=ch_{ck}"}])
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as cs:
                async with cs.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/savePreparedInlineMessage",
                                   json={"user_id": uid, "result": r, "allow_user_chats": True,
                                         "allow_group_chats": True, "allow_channel_chats": True}) as resp:
                    d = await resp.json()
            if d.get("ok"):
                res["id"] = d["result"]["id"]
            else:
                log.warning("Grafik ulashish tayyorlanmadi: %s", d.get("description"))
        except Exception as ex:
            log.warning("Grafik ulashish tayyorlanmadi: %s", ex)
    return web.json_response(res, headers=NO_CACHE)


async def api_candles(request):
    """289: signal terminali — shamlar (egasi/boshqaruvchisi). 30 soniya kesh."""
    import time as _t
    body, uid = await _body(request)
    try:
        sig = await db.get_signal(int(body.get("sig")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    tf = body.get("tf") if body.get("tf") in _TF_MS else (sig["chart_tf"] if sig["chart_tf"] in _TF_MS else "1h")
    before = _before(body)
    src = _src(body) if before or body.get("live") else None   # 641: jonli yangilanish ham grafik manbasidan (zanjir aylanmaydi)
    key = (sig["market"], sig["symbol"], tf, before, src)
    hit = _CANDLES.get(key)
    if hit and _t.monotonic() - hit[0] < (600 if before else 30):
        rows, used = hit[1], hit[2]
    else:
        now = before - 1 if before else int(_t.time() * 1000)
        inf = {}
        cs = await tracker.klines_any(sig["market"], sig["symbol"], now - (_CN - 1) * _TF_MS[tf], tf, now, limit=_CN,
                                      only=src, info=inf)
        rows = [[c.open_ms, float(c.open), float(c.high), float(c.low), float(c.close),
                 float(getattr(c, "volume", 0) or 0)]
                + ([float(c.tb)] if getattr(c, "tb", None) is not None else []) for c in cs if not before or c.open_ms < before][-_CN:]   # 387: hajm; 389: taker buy; 397: tarix
        if rows:
            if len(_CANDLES) > 300:
                _CANDLES.clear()
            _CANDLES[key] = (_t.monotonic(), rows, inf.get("src"))
        used = inf.get("src")
    adds = await db.signal_adds(sig["id"], "PENDING")
    rows, inc = _inc(rows, 0 if before else _since(body))
    return web.json_response({"tf": tf, "c": rows, "src": used, "inc": inc,
                              "adds": [float(a["price"]) for a in adds if a["kind"] == "LIMIT"]},
                             headers=NO_CACHE)


_CEMP: dict = {}     # 665: dfcandles — bo'sh javob vaqti (kalit bo'yicha), 8 s qayta so'ralmaydi


_DF_SYM = __import__("re").compile(r"^[A-Z0-9]{1,15}$")


async def api_dfcandles(request):
    """310: Dip Funded terminali — juftlik shamlari MEXC'dan (BTC -> BTCUSDT, AAPLON ->
    AAPLONUSDT). Ochiq bozor ma'lumoti, faqat initData kerak. 30 soniya kesh."""
    import time as _t
    body, _uid = await _body(request)
    sym = str(body.get("sym") or "").upper()
    if not _DF_SYM.match(sym):
        raise web.HTTPBadRequest()
    tf = body.get("tf") if body.get("tf") in _TF_MS else "1h"
    if body.get("df") and sym.endswith("US"):                  # 732: Dip Funded'dagi AQSh aksiyasi
        import dipfunded
        live = body.get("live") and not body.get("before")
        rows = await dipfunded.eq_klines(sym, tf, 60, 5) if live else await dipfunded.eq_klines(sym, tf)
        if rows is not None:
            if live:
                return web.json_response({"tf": tf, "c": rows[-3:], "src": "df", "inc": True, "live": 1}, headers=NO_CACHE)
            rows, inc = ([], False) if body.get("before") else _inc(rows, _since(body))      # undan eski tarix berilmaydi
            return web.json_response({"tf": tf, "c": rows, "src": "df", "inc": inc}, headers=NO_CACHE)
    pair = sym if sym.endswith(config.QUOTE) else sym + config.QUOTE
    before = _before(body)
    src = _src(body) if before or body.get("live") else None   # 641: jonli yangilanish ham grafik manbasidan (zanjir aylanmaydi)
    # 557: mk=fut — futures grafigi (MEXC perpetual birinchi); avval spot va futures bir xil manbadan (Binance spot) chiqardi
    mkt = "futures" if body.get("mk") == "fut" else "crypto"
    # 564: tanlangan birja (qidiruvdagi qator): mx — MEXC, bn spot — Binance data-api, qolgani relay orqali
    ex = body.get("ex")
    ofp = await _ix_of(sym) if ex == "ix" else None
    if ofp:
        # 625: oltin/kumush — Binance perpetual (hajm va taker buy bilan: footprint va delta shu shamlarga mos tushadi)
        ex, pair, mkt, src = None, ofp, _OFX_MK, None
    if ex == "ix":
        # 599: bozor indekslari (TOTAL, BTC.D, USDT.D, SPX) — idx moduli (CMC / Yahoo), 60 s kesh o'zida
        import idx
        if not idx.is_idx(sym):
            raise web.HTTPBadRequest()
        now = before - 1 if before else int(_t.time() * 1000)
        n = 12 if body.get("live") and not before else _CN      # jonli: 12 ta olinadi (birinchi sham ochilishi to'g'ri bo'lsin), 3 tasi qaytadi
        cs = await idx.klines(sym, tf, _TF_MS[tf], now - (n - 1) * _TF_MS[tf], now, limit=n)
        rows = [[c.open_ms, float(c.open), float(c.high), float(c.low), float(c.close), float(c.volume or 0)]
                for c in cs if not before or c.open_ms < before]
        if body.get("live") and not before:
            return web.json_response({"tf": tf, "c": rows[-3:], "src": "idx", "inc": True, "live": 1}, headers=NO_CACHE)
        rows, inc = _inc(rows, 0 if before else _since(body))
        return web.json_response({"tf": tf, "c": rows, "src": "idx", "inc": inc}, headers=NO_CACHE)
    if ex == "mx":
        src = "futures" if mkt == "futures" else "exchange"
    elif ex == "bn" and mkt == "crypto":
        src = "binance"
    elif ex in ("bn", "by", "okx", "bg"):
        mkt, src = "x:%s:%s" % (ex, "p" if mkt == "futures" else "s"), None
    elif ofp:
        src = None
    if body.get("live") and not before:
        # 576: jonli yangilanish — faqat oxirgi 3 sham, o'sha manbadan; 1.5 s kesh (barcha foydalanuvchilar uchun umumiy).
        # Avval grafik 15 s da bir to'liq so'rov (+30 s kesh) bilan yangilanardi — narx 15–45 s kechikardi
        lk = ("L", mkt, pair, tf, src)
        hit = _CANDLES.get(lk)
        if hit and _t.monotonic() - hit[0] < 1.5:
            rows, used = hit[1], hit[2]
        else:
            now = int(_t.time() * 1000)
            inf = {}
            # 678: boshlanish sham chegarasiga tushiriladi — oraliqda 4 ta sham (3 ta yopilgan + joriy). Avval limit=3: eskidan
            # beruvchi manbalar (Binance spot/perp) joriy shamni tashlab qoldirardi — jonli yangilanish hech narsa o'zgartirmas,
            # grafik va P&L sahifa yangilanguncha qotib, hisoblagich 00:00 da turardi
            cs = await tracker.klines_any(mkt, pair, now - 3 * _TF_MS[tf], tf, now, limit=4, only=src, info=inf)
            rows = [[c.open_ms, float(c.open), float(c.high), float(c.low), float(c.close), float(getattr(c, "volume", 0) or 0)]
                    + ([float(c.tb)] if getattr(c, "tb", None) is not None else []) for c in cs][-3:]
            used = inf.get("src")
            if rows:                                # 636: bo'sh javob keshlanmaydi
                _CANDLES[lk] = (_t.monotonic(), rows, used)
        return web.json_response({"tf": tf, "c": rows, "src": used, "inc": True, "live": 1}, headers=NO_CACHE)
    key = (mkt, pair, tf, before, src)
    hit = _CANDLES.get(key)
    if hit and _t.monotonic() - hit[0] < (600 if before else 30):
        rows, used = hit[1], hit[2]
    elif _t.monotonic() - _CEMP.get(key, -1e9) < 8:
        rows, used = [], None                  # 665: yaqinda bo'sh qaytgan — manbaga qayta bormaydi (8 s)
    else:
        now = before - 1 if before else int(_t.time() * 1000)
        inf = {}
        cs = await tracker.klines_any(mkt, pair, now - (_CN - 1) * _TF_MS[tf], tf, now, limit=_CN, only=src, info=inf)
        rows = [[c.open_ms, float(c.open), float(c.high), float(c.low), float(c.close),
                 float(getattr(c, "volume", 0) or 0)]
                + ([float(c.tb)] if getattr(c, "tb", None) is not None else []) for c in cs if not before or c.open_ms < before][-_CN:]   # 387: hajm; 389: taker buy; 397: tarix
        if rows:
            if len(_CANDLES) > 300:
                _CANDLES.clear()
            _CANDLES[key] = (_t.monotonic(), rows, inf.get("src"))
        else:
            if len(_CEMP) > 2000:
                _CEMP.clear()
            _CEMP[key] = _t.monotonic()
        used = inf.get("src")
    rows, inc = _inc(rows, 0 if before else _since(body))
    return web.json_response({"tf": tf, "c": rows, "src": used, "inc": inc}, headers=NO_CACHE)


async def api_sig(request):
    """353: "Birjamda ochish" — signal parametrlari (kirish, SL, TP, leveraj) va joriy narx.
    Signal guruh postida ochiq ko'rinadi — shu sababli istalgan ilova foydalanuvchisiga."""
    body, _uid = await _body(request)
    try:
        sig = await db.get_signal(int(body.get("id")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    if not sig or sig["market"] not in ("crypto", "futures"):
        raise web.HTTPNotFound()
    ws = await db.get_workspace(sig["workspace_id"])
    try:
        price = await tracker.provider(sig["market"]).last_price(sig["symbol"])
    except Exception:
        price = None
    tps = [float(x) for x in (sig["tps"] or [])]
    hit = int(sig["tp_hit"] or 0)
    return web.json_response({
        "id": sig["id"], "sym": sig["symbol"], "side": sig["side"], "market": sig["market"],
        "entry": float(sig["entry"]), "sl": float(sig["sl"]) if sig["sl"] is not None else None,
        "tps": tps, "tp_next": tps[min(hit, len(tps) - 1)] if tps and hit < len(tps) else None,
        "lev": int(sig["leverage"]) if sig["leverage"] else None, "status": sig["status"],
        "ws": ws["name"] if ws else "", "price": float(price) if price else None,
        "an": bool(await db.chart_share_get(f"sig{sig['id']}"))}, headers=NO_CACHE)


async def api_pairs(request):
    """313: juftlik tanlash oynasi — MEXC spot yoki fyuchers juftliklari (hajm bo'yicha)."""
    body, _uid = await _body(request)
    kind = "fut" if body.get("kind") == "fut" else "spot"
    import exchange as _ex
    import futures as _fu
    try:
        rows = await (_fu if kind == "fut" else _ex).price_list()
    except Exception:
        log.warning("Juftliklar ro'yxati olinmadi (%s)", kind, exc_info=True)
        rows = []
    cs = {}
    if kind == "fut":                            # 558: kontrakt hajmi (MEXC futures savdo oqimi — kontrakt soni → tanga)
        try:
            cs = {b: float(d.get("contractSize") or 0) for b, d in (await _fu.contract_meta()).items()}
        except Exception:
            cs = {}
    return web.json_response({"kind": kind, "p": [[s, p] + ([cs[s]] if cs.get(s) else []) for s, p in rows[:2500]]},
                             headers={"Cache-Control": "private, max-age=30"})


async def api_spark(request):
    body, uid = await _body(request)
    try:
        ws = await db.get_workspace(int(body.get("ws")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    rows = await db.live_signals(ws["id"])
    res = await asyncio.gather(*(_spark(r) for r in rows))
    return web.json_response(
        {str(r["id"]): {"c": v[0], "m": v[1]} for r, v in zip(rows, res) if v and v[0]},
        headers=NO_CACHE)


async def _wait_action(aid: int):
    for _ in range(50):
        await asyncio.sleep(0.5)
        a = await db.app_action_get(aid)
        if a and a["status"] in ("ok", "fail", "stale"):
            return web.json_response({"ok": a["status"] == "ok",
                                      "msg": a["result"] or ""}, headers=NO_CACHE)
    return web.json_response({"ok": False, "pending": True, "msg": ""}, headers=NO_CACHE)


async def _ws_act(body, uid: int, act: str):
    """254: depozit o'rnatish (spot/futures) va Dip Funded menyusini botda
    ochish — bot bajaradi (`app_action_job`), sig_id=0."""
    arg = None
    if act == "newsig":
        # 258: yangi signal — forma maydonlari JSON'da; huquqni bot tekshiradi
        # (`can_submit_signal`), bu yerda faqat workspace egaligi.
        f = body.get("args")
        try:
            ws = await db.get_workspace(int((f or {}).get("ws")))
        except (TypeError, ValueError, AttributeError):
            raise web.HTTPBadRequest()
        if not _can(ws, uid):
            raise web.HTTPForbidden()
        aid = await db.app_action_add(uid, 0, act, None, json.dumps(f)[:2000])
        return await _wait_action(aid)
    if act == "cxshare":
        # 351: birja/Dip Funded pozitsiyasi kartasi — faqat sonlar va qisqa matnlar (bot chizadi).
        f = body.get("args") if isinstance(body.get("args"), dict) else {}
        clean = {}
        try:
            sym = str(f.get("sym") or "").upper().replace("/", "")
            if not _DF_SYM.match(sym.replace("USDT", "") or "X") or len(sym) > 24:
                raise ValueError
            clean = {"sym": sym, "side": "SHORT" if f.get("side") == "SHORT" else "LONG",
                     "lev": max(1, min(int(f.get("lev") or 1), 200)), "fut": bool(f.get("fut")),
                     "src": str(f.get("src") or "")[:30]}
            for k in ("entry", "price"):
                clean[k] = float(f[k])
                if not (0 < clean[k] < 1e12):
                    raise ValueError
            for k in ("roi", "upnl", "sl", "tp", "liq"):
                if f.get(k) not in (None, ""):
                    v = float(f[k])
                    if v != v or abs(v) > 1e12:
                        raise ValueError
                    clean[k] = v
        except (TypeError, ValueError, KeyError):
            raise web.HTTPBadRequest()
        aid = await db.app_action_add(uid, 0, act, None, json.dumps(clean))
        return await _wait_action(aid)
    if act == "newsshare":
        # 315: News Trade postini ulashish — faqat post raqami.
        f = body.get("args") if isinstance(body.get("args"), dict) else {}
        try:
            m = int(f.get("m"))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest()
        aid = await db.app_action_add(uid, 0, act, None, json.dumps({"m": m}))
        return await _wait_action(aid)
    if act == "dftrade":
        # 310: Dip Funded savdosi (ilova terminali) — huquqni Dip Funded tekshiradi
        # (hisob shu Telegram akkauntiga tegishlimi); bu yerda faqat shakl va chegaralar.
        f = body.get("args") if isinstance(body.get("args"), dict) else {}
        op = str(f.get("op") or "")
        if op not in ("buy", "sell", "protect", "cancel", "modify"):
            raise web.HTTPBadRequest()
        import notify
        notify.DUE.pop((uid, "df"), None)          # 441
        clean = {"op": op}
        for k in ("acc", "order_id"):
            if f.get(k) is not None:
                try:
                    clean[k] = int(f[k])
                except (TypeError, ValueError):
                    raise web.HTTPBadRequest()
        if "acc" not in clean:
            raise web.HTTPBadRequest()
        if f.get("symbol") is not None:
            sym = str(f["symbol"]).upper()
            if not _DF_SYM.match(sym):
                raise web.HTTPBadRequest()
            clean["symbol"] = sym
        for k in ("amount", "limit", "sl", "tp", "fraction"):
            if k in f:
                v = f[k]
                if v is None or v == "":
                    clean[k] = None
                    continue
                try:
                    x = float(v)
                except (TypeError, ValueError):
                    raise web.HTTPBadRequest()
                if not (x > 0) or x != x or x > 1e12:
                    raise web.HTTPBadRequest()
                clean[k] = x
        if _df_direct():
            ok, res = await dfapp.trade(uid, i18n.normalize(await db.get_user_lang(uid)), clean)
            return web.json_response({"ok": ok, "msg": res}, headers=NO_CACHE)
        aid = await db.app_action_add(uid, 0, act, None, json.dumps(clean))
        return await _wait_action(aid)
    if act in ("diptask", "dipapply"):
        # 282: Earn — vazifani tekshirish / joylashtirish arizasi (bot bajaradi).
        f = body.get("args") if isinstance(body.get("args"), dict) else {}
        args = json.dumps({"id": int(f.get("id") or 0),
                           # 354: Delta Wear — buyurtma raqami va telefon (ixtiyoriy)
                           "order": int(f["order"]) if str(f.get("order") or "").isdigit() else None,
                           "phone": "".join(ch for ch in str(f.get("phone") or "") if ch.isdigit())[:15] or None,
                           # 614: Binance UZ UID (avval bu yerda tushib qolardi — vazifa doim UID so'rardi)
                           "buid": "".join(ch for ch in str(f.get("buid") or "") if ch.isdigit())[:12] or None}
                          if act == "diptask" else
                          {"kind": str(f.get("kind") or "")[:10], "target": str(f.get("target") or "")[:120],
                           "note": str(f.get("note") or "")[:300]})
        aid = await db.app_action_add(uid, 0, act, None, args)
        return await _wait_action(aid)
    if act == "ugc":
        # 615: Kontent mukofoti — video havolasi + to'lov rekviziti yoki qayta tekshirish (id)
        f = body.get("args") if isinstance(body.get("args"), dict) else {}
        args = json.dumps({"url": str(f.get("url") or "")[:300], "pay": str(f.get("pay") or "")[:120],
                           "id": int(f["id"]) if str(f.get("id") or "").isdigit() else 0})
        aid = await db.app_action_add(uid, 0, act, None, args)
        return await _wait_action(aid)
    if act in ("ref", "refcode", "refshare", "dipout", "diplook"):
        f = body.get("args") if isinstance(body.get("args"), dict) else {}
        args = json.dumps({"code": str(f.get("code") or "")[:20]}) if act == "refcode" else \
            json.dumps({"dest": str(f.get("dest") or "")[:8], "net": str(f.get("net") or "")[:8],
                        "addr": str(f.get("addr") or "")[:80]}) if act == "dipout" else \
            json.dumps({"to": str(f.get("to") or "")[:40]}) if act == "diplook" else None
        aid = await db.app_action_add(uid, 0, act, None, args)
        return await _wait_action(aid)
    if act in ("dfone", "dfstats"):
        try:
            arg = float(int(body.get("arg")))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest()
    if act not in ("df", "dfacc", "dfone", "dfstats"):
        try:
            ws = await db.get_workspace(int(body.get("ws")))
            arg = float(body.get("arg"))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest()
        if not _can(ws, uid) or not (arg > 0):
            raise web.HTTPForbidden()
        args = json.dumps({"ws": ws["id"]})
    else:
        args = None
    if act in ("dfacc", "dfone", "dfstats") and _df_direct():
        # 350: web'da Dip Funded kaliti bor — navbatsiz, to'g'ridan-to'g'ri (2–3 s tezroq)
        lang = i18n.normalize(await db.get_user_lang(uid))
        ok, res = (await dfapp.accounts(uid, lang) if act == "dfacc" else
                   await dfapp.account(uid, int(arg), lang) if act == "dfone" else
                   await dfapp.stats(uid, int(arg)))
        if act == "dfacc" and ok and uid not in _DFW:     # 352: bildirishnomalar kuzatuvi; 670: faqat ulangan (hisoblar o'qildi)
            _DFW.add(uid)
            await db.set_setting(f"dfw:{uid}", "1")
        return web.json_response({"ok": ok, "msg": res}, headers=NO_CACHE)
    aid = await db.app_action_add(uid, 0, act, arg, args)
    return await _wait_action(aid)


_DFW: set = set()


def _df_direct() -> bool:
    import dipfunded
    return dipfunded.enabled()


async def api_period(request):
    """254: davr bo'yicha statistika (bot "📊 Statistika"dagi kabi) — faqat egasi."""
    from datetime import datetime, timedelta
    import stats as _st
    body, uid = await _body(request)
    try:
        ws = await db.get_workspace(int(body.get("id")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    kind = "fut" if body.get("kind") == "fut" else "spot"
    p = str(body.get("p") or "all")
    now = datetime.now(_st.TZ)
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    since = {"d": day0, "w": day0 - timedelta(days=day0.weekday()),
             "m": day0.replace(day=1), "y": day0.replace(month=1, day=1)}.get(p)
    with db.stats_kind(kind):
        r = await db.period_stats(ws["id"], since)
        syms = await db.top_symbols(ws["id"], since, None, limit=50)
    total = r["total"] or 0
    return web.json_response({
        "n": total, "wins": r["wins"] or 0, "losses": r["losses"] or 0, "be": r["be"] or 0,
        "sum": float(r["sum_pct"] or 0), "avg_win": float(r["avg_win"] or 0),
        "avg_loss": float(r["avg_loss"] or 0), "avg_r": float(r["avg_r"] or 0),
        "liqs": r["liqs"] or 0,
        "money": float(r["real_pnl_money"]) if r["real_pnl_money"] is not None else None,
        "wr": (r["wins"] / total * 100) if total else 0,
        "syms": [{"s": x["symbol"], "n": x["closed"], "w": x["wins"], "sum": float(x["sum_pct"])}
                 for x in syms],
    }, headers=NO_CACHE)


# 307: amallar navbatini to'ldirib yuborishdan himoya — har bir odamga daqiqasiga
# 30 ta amal (oddiy foydalanishda bunga hech qachon yetilmaydi). Har amal botda
# ish qiladi (ba'zilari rasm chizadi), cheksiz bo'lsa bitta odam botni band qiladi.
_ACT_LIMIT, _ACT_WINDOW = 30, 60.0
_act_hits: dict[int, list[float]] = {}


def _act_allowed(uid: int) -> bool:
    now = time.monotonic()
    hits = [t for t in _act_hits.get(uid, ()) if now - t < _ACT_WINDOW]
    if len(hits) >= _ACT_LIMIT:
        _act_hits[uid] = hits
        return False
    hits.append(now)
    _act_hits[uid] = hits
    if len(_act_hits) > 5000:          # eski yozuvlar xotirani yemasin
        for k in [k for k, v in _act_hits.items() if not v or now - v[-1] > _ACT_WINDOW]:
            _act_hits.pop(k, None)
    return True


async def api_act(request):
    body, uid = await _body(request)
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    act = str(body.get("action") or "")
    if act in WS_ACTIONS:
        return await _ws_act(body, uid, act)
    if act not in ACTIONS:
        raise web.HTTPBadRequest()
    try:
        sid = int(body.get("sig"))
        arg = float(body["arg"]) if body.get("arg") not in (None, "") else None
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    sig = await db.get_signal(sid)
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    args = body.get("args")
    if args is not None:
        if not isinstance(args, (list, dict)):
            raise web.HTTPBadRequest()
        args = json.dumps(args)[:2000]
    aid = await db.app_action_add(uid, sid, act, arg, args)
    # Bot navbatni ~2 soniyada oladi; natijani 25 soniyagacha kutamiz.
    for _ in range(50):
        await asyncio.sleep(0.5)
        a = await db.app_action_get(aid)
        if a and a["status"] in ("ok", "fail", "stale"):
            return web.json_response({"ok": a["status"] == "ok",
                                      "msg": a["result"] or ""}, headers=NO_CACHE)
    return web.json_response({"ok": False, "pending": True, "msg": ""}, headers=NO_CACHE)


# ─────────────── 244: ochiq sahifa, reyting va turnir — Mini App ichida ───────────────
# Hisob-kitob web.py'dagi funksiyalardan (sahifa va JSON bir xil son bersin).
W = None            # web moduli (build_app o'rnatadi)


def _iso(d):
    return d.isoformat() if d else None


async def _uid_opt(request) -> tuple[dict, int | None]:
    try:
        body = await request.json()
    except Exception:
        body = {}
    return body, _verify(str(body.get("initData") or ""))


async def api_top(request):
    body, _uid = await _uid_opt(request)

    def item(r, fut=False):
        total = r["total"] or 0
        return {"id": r["id"], "name": r["name"], "channel": bool(r["is_channel"]),
                "username": r["username"], "logo": bool(r["has_logo"]),
                "net": round(float(r["sum_pct"]) if fut else W.net_result(r), 2),
                "total": total, "wr": round((r["wins"] / total * 100) if total else 0, 1),
                "last": _iso(r["last_closed"]), "open": r["n_open"] or 0,
                "lev": int(r["avg_lev"]) if fut and r.get("avg_lev") else None}
    rows = await db.public_workspaces()
    try:
        futs = list(await db.public_futures_workspaces())
    except Exception:
        log.exception("Mini App: futures reytingi o'qilmadi")
        futs = []
    key = lambda x: -x["net"]
    return web.json_response({
        "groups": sorted((item(r) for r in rows if not r["is_channel"]), key=key),
        "channels": sorted((item(r) for r in rows if r["is_channel"]), key=key),
        "futures": sorted((item(r, True) for r in futs), key=key),
    }, headers=NO_CACHE)


async def api_wa(request):
    """594: Mini App'da «botdan xabar olish» ruxsati (`requestWriteAccess` yoki `allows_write_to_pm`) —
    foydalanuvchi broadcast ro'yxatiga qo'shiladi (havola orqali kirganlar ham; avval ularga yozib bo'lmasdi)."""
    body, uid = await _body(request)
    if not body.get("ok"):
        return web.json_response({"ok": False}, headers=NO_CACHE)
    from urllib.parse import parse_qs
    try:
        u = json.loads((parse_qs(str(body.get("initData") or "")).get("user") or ["{}"])[0])
    except Exception:
        u = {}
    if not isinstance(u, dict) or int(u.get("id") or 0) != uid:
        u = {}
    await db.upsert_user(uid, (u.get("username") or None), (u.get("first_name") or None), private=True)
    return web.json_response({"ok": True}, headers=NO_CACHE)


# ─────────────── 603: G'oyalar (TradingView Ideas kabi) ───────────────
_IDEA_C: dict = {}
_IDEA_SIDES = ("long", "short", "neutral")


def _idea_nm(first, username):
    n = (first or "").strip().split()
    return (n[0][:24] if n else None) or (username or "Trader")


async def api_ideas(request):
    """Grafik uchun: shu tanga bo'yicha g'oyalar (foydalanuvchilar) va ochiq guruh/kanal signallari. 30 s kesh."""
    body, uid = await _uid_opt(request)
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC)$", "", sym) or sym
    if not sym or len(sym) > 15:
        raise web.HTTPBadRequest()
    mine = bool(body.get("mine")) and uid is not None
    now = int(time.time() * 1000)
    try:
        since = max(0, int(body.get("since") or 0)) or now - 365 * 86_400_000
    except (TypeError, ValueError):
        since = now - 365 * 86_400_000
    key = (sym, since // 3_600_000, uid if mine else None)
    hit = _IDEA_C.get(key)
    if hit and time.monotonic() - hit[0] < 30:
        return web.json_response(hit[1], headers=NO_CACHE)
    rows, sig = await db.ideas_for(sym, since, now, uid, mine)
    out = [{"k": "i", "id": r["id"], "t": int(r["t"]), "p": float(r["price"]) if r["price"] is not None else None,
            "side": r["side"], "title": r["title"], "tf": r["tf"], "likes": r["likes"],
            "a": _idea_nm(r["first_name"], r["username"]), "img": bool(r["has_img"])} for r in rows]
    for r in sig:
        st = r["status"]
        out.append({"k": "s", "id": r["id"], "t": int(r["t"]), "p": float(r["entry"]),
                    "side": "long" if r["side"] == "LONG" else "short",
                    "title": ("LONG " if r["side"] == "LONG" else "SHORT ") + sym + "USDT" + (" · " + str(r["chart_tf"]) if r["chart_tf"] else ""),
                    "a": r["name"], "ws": r["ws"], "logo": bool(r["has_logo"]), "ch": bool(r["is_channel"]),
                    "st": st, "pnl": float(r["pnl_pct"]) if r["pnl_pct"] is not None else None})
    res = {"r": out}
    if len(_IDEA_C) > 500:
        _IDEA_C.clear()
    _IDEA_C[key] = (time.monotonic(), res)
    return web.json_response(res, headers=NO_CACHE)


async def api_idea(request):
    body, uid = await _uid_opt(request)
    try:
        iid = int(body.get("id"))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    r, cm = await db.idea_get(iid, uid)
    if not r or (r["hidden"] and uid != r["user_id"] and uid not in config.ADMIN_IDS):
        raise web.HTTPNotFound()
    return web.json_response({
        "id": r["id"], "sym": r["sym"], "mk": r["mk"], "ex": r["ex"], "tf": r["tf"], "side": r["side"],
        "price": float(r["price"]) if r["price"] is not None else None, "title": r["title"], "body": r["body"],
        "likes": r["likes"], "liked": bool(r["liked"]), "img": bool(r["has_img"]), "t": int(r["created_at"].timestamp() * 1000),
        "a": _idea_nm(r["first_name"], r["username"]), "own": uid == r["user_id"], "adm": uid in config.ADMIN_IDS,
        "cm": [{"id": c["id"], "a": _idea_nm(c["first_name"], None), "b": c["body"],
                "t": int(c["created_at"].timestamp() * 1000), "own": c["user_id"] == uid} for c in cm]}, headers=NO_CACHE)


def _idea_img(data: str) -> bytes | None:
    """data:image/...;base64 → tozalangan JPEG (≤1400 px, sifat 82). Boshqa narsa — None."""
    import base64
    m = re.match(r"^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)$", data or "")
    if not m or len(m.group(2)) > 3_000_000:
        return None
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(base64.b64decode(m.group(2))))
        im = im.convert("RGB")
        im.thumbnail((1400, 1400))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=82, optimize=True)
        return out.getvalue()
    except Exception:
        return None


async def api_ideapost(request):
    body, uid = await _body(request)
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    sym = re.sub(r"[^A-Z0-9]", "", str(body.get("sym") or "").upper())
    sym = re.sub(r"(USDT|USDC)$", "", sym) or sym
    title = re.sub(r"\s+", " ", str(body.get("title") or "")).strip()[:100]
    text = str(body.get("body") or "").strip()[:3000]
    side = body.get("side") if body.get("side") in _IDEA_SIDES else "neutral"
    if not sym or len(sym) > 15 or len(title) < 3:
        return web.json_response({"ok": False, "err": "bad"}, headers=NO_CACHE)
    if await db.ideas_today(uid) >= (30 if uid in config.ADMIN_IDS else 10):
        return web.json_response({"ok": False, "err": "limit"}, headers=NO_CACHE)
    img = _idea_img(str(body.get("img") or "")) if body.get("img") else None
    try:
        price = float(body.get("price")) if body.get("price") is not None else None
    except (TypeError, ValueError):
        price = None
    ex = body.get("ex") if body.get("ex") in ("bn", "by", "okx", "mx", "bg", "ix") else None
    tf = body.get("tf") if body.get("tf") in _TF_MS else None
    iid = await db.idea_add(uid, sym, "fut" if body.get("mk") == "fut" else "spot", ex, tf, side, price, title, text, img)
    for k in [k for k in _IDEA_C if k[0] == sym]:
        _IDEA_C.pop(k, None)
    log.info("G'oya joylandi #%s: %s %s uid=%s", iid, sym, side, uid)
    return web.json_response({"ok": True, "id": iid}, headers=NO_CACHE)


async def api_idealike(request):
    body, uid = await _body(request)
    try:
        iid = int(body.get("id"))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    on, n = await db.idea_like(iid, uid)
    return web.json_response({"ok": True, "liked": on, "likes": n}, headers=NO_CACHE)


async def api_ideacmt(request):
    body, uid = await _body(request)
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    try:
        iid = int(body.get("id"))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    text = str(body.get("b") or "").strip()[:500]
    if not text:
        return web.json_response({"ok": False, "err": "bad"}, headers=NO_CACHE)
    if await db.idea_comments_today(uid) >= 60:
        return web.json_response({"ok": False, "err": "limit"}, headers=NO_CACHE)
    await db.idea_comment(iid, uid, text)
    return web.json_response({"ok": True}, headers=NO_CACHE)


async def api_ideadel(request):
    body, uid = await _body(request)
    try:
        iid = int(body.get("id"))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    ok = await db.idea_hide(iid, uid, uid in config.ADMIN_IDS)
    _IDEA_C.clear()
    return web.json_response({"ok": ok}, headers=NO_CACHE)


async def idea_img(request):
    try:
        iid = int(request.match_info["id"])
    except ValueError:
        raise web.HTTPNotFound()
    b = await db.idea_img(iid)
    if not b:
        raise web.HTTPNotFound()
    return web.Response(body=b, content_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


async def api_diptasks(request):
    """282: DIP Earn — faol vazifalar (bajarilganlari belgilangan) va joylashtirish
    arizasi uchun auditoriya ma'lumoti."""
    _body, uid = await _uid_opt(request)
    rows = await db.dip_tasks_for(uid)
    aud = await db.audience_stats()
    return web.json_response({
        "tasks": [{"id": r["id"], "kind": r["kind"], "title": r["title"], "url": r["url"],
                   "note": r["note"], "logo": r["has_logo"],
                   "reward": float(r["reward"]), "verified": r["verified"], "done": r["done"], "n": r["n"]}
                  for r in rows],
        "aud": aud, "price": config.DIP_PLACE_PRICE, "days": config.DIP_PLACE_DAYS,
        # 615: Kontent mukofoti — bosqichlar va foydalanuvchining videolari
        "ugc": {"tiers": [[v, d] for v, d in config.UGC_TIERS],
                "pay": (await db.get_setting(f"ugcpay:{uid}")) if uid else None,
                "mine": [{"id": r["id"], "pl": r["platform"], "url": r["url"], "st": r["status"], "tier": r["tier"],
                          "earned": float(r["earned"]), "paid": float(r["paid"]), "re": bool(r["can_re"])}
                         for r in (await db.ugc_for(uid) if uid else [])]}}, headers=NO_CACHE)


async def api_diptop(request):
    """268: DIP reytingi (ochiq) — ism faqat birinchi so'z, username ko'rsatilmaydi."""
    _body, uid = await _uid_opt(request)
    rows = await db.dip_top(50, uid)

    def nm(r):
        n = (r["first_name"] or "").strip().split()
        return (n[0][:18] if n else None) or "Trader"
    out = [{"rank": r["rank"], "name": nm(r), "dip": round(float(r["earned"]), 2), "refs": r["refs"],
            "av": r["av"], "me": bool(uid) and r["user_id"] == uid} for r in rows]
    top = [x for x in out if x["rank"] <= 50]
    mine = next((x for x in out if x["me"]), None)
    return web.json_response({"top": top, "me": mine}, headers=NO_CACHE)


def _curve(rows, deposit, net) -> list:
    pts, acc = [], 0.0
    weighted = bool(deposit) and any(r["alloc_amount"] is not None for r in rows)
    for r in rows:
        if r["pnl_pct"] is None:
            continue
        v = float(r["pnl_pct"])
        if weighted:
            if r["alloc_amount"] is None:
                continue
            v = v * float(r["alloc_amount"]) / float(deposit)
        acc += v
        pts.append(acc)
    if pts and abs(pts[-1]) > 1e-9:
        k = net / pts[-1]
        pts = [x * k for x in pts]
    return [round(x, 2) for x in pts][-300:]


async def api_hstat(request):
    """279: Bosh sahifa kartalari uchun kichik grafiklar — spot/futures natija
    egri chizig'i, oxirgi natijalar va win-rate (faqat egasi)."""
    body, uid = await _body(request)
    try:
        ws = await db.get_workspace(int(body.get("id")))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    if not _can(ws, uid):
        raise web.HTTPForbidden()
    out = {}
    for kind in ("spot", "fut"):
        with db.stats_kind(kind):
            eq = await db.equity_series(ws["id"])
        vals = [float(r["pnl_pct"]) for r in eq if r["pnl_pct"] is not None]
        if not vals:
            continue
        dep = ws["fut_deposit"] if kind == "fut" else ws["deposit"]
        net = sum(vals)
        wins = sum(1 for v in vals if v > 0)
        out[kind] = {"curve": _curve(eq, dep, net)[-60:], "last": [round(v, 2) for v in vals[-14:]],
                     "n": len(vals), "wr": round(wins / len(vals) * 100, 1)}
    return web.json_response(out, headers=NO_CACHE)


async def api_group(request):
    body, uid = await _uid_opt(request)
    try:
        wid = int(body.get("id"))
    except (TypeError, ValueError):
        raise web.HTTPBadRequest()
    ws = await db.public_workspace(wid)
    owner = False
    if not ws and uid is not None:
        w2 = await db.get_workspace(wid)
        if _can(w2, uid):
            ws, owner = w2, True
    if not ws:
        raise web.HTTPNotFound()
    lang = i18n.normalize(body.get("lang"))
    out = {"id": ws["id"], "name": ws["name"], "channel": bool(ws["is_channel"]),
           "logo": bool(ws["logo"]), "public": not owner,
           "join": __import__("paymembers").join_url(ws) or None,
           "mine": uid is not None and _can(ws, uid), "personal": ws["type"] == "personal"}
    for kind in ("spot", "fut"):
        n = await W._group_numbers(ws, lang, kind)
        if kind == "fut" and not n["total"]:
            continue
        with db.stats_kind(kind):
            eq = await db.equity_series(ws["id"])
            months = await db.monthly_breakdown(ws["id"], limit=12)
        dep = ws["fut_deposit"] if kind == "fut" else ws["deposit"]
        liqs = next((v for k, v, c in n["tiles"][4:]), None)
        with db.stats_kind(kind):
            syms = await db.top_symbols(ws["id"], limit=50)
        out[kind] = {
            # 283: juftliklar ochiq sahifada ko'rsatilmaydi — faqat egasiga.
            "syms": [{"s": x["symbol"], "n": x["closed"], "w": x["wins"], "sum": float(x["sum_pct"])}
                     for x in syms] if out["mine"] else [],
            "n": n["total"], "wr": round(n["winrate"], 1), "avg_r": round(n["avg_r"], 2),
            "liqs": liqs,
            "net": round(n["net"], 2),
            "curve": _curve(eq, dep, n["net"]),
            "months": [{"y": r["month"].year, "m": r["month"].month, "n": r["total"],
                        "wr": round(r["wins"] / r["total"] * 100) if r["total"] else 0,
                        "sum": float(r["sum_pct"])} for r in months],
        }
    # Ochiq pozitsiyalar: kanalda — juftlik bilan; yopiq guruhda faqat
    # egasi/a'zo (213) ko'radi, boshqalarga "Pozitsiya N".
    reveal = bool(ws["is_channel"]) or owner or (
        uid is not None and ws["group_chat_id"] and await W.is_member(ws, uid))
    live = [r for r in await db.live_signals(ws["id"]) if r["status"] == "ACTIVE"]
    prices = await asyncio.gather(*(_price(r) for r in live))
    opens = []
    for k, (r, p) in enumerate(zip(live, prices), 1):
        L = r["leverage"] or 1
        pnl = tracker.pnl_at(r["side"], float(r["entry"]), p) * L if p else None
        opens.append({"n": k, "symbol": r["symbol"] if reveal else None,
                      "side": r["side"] if reveal else None, "lev": L,
                      "entry": float(r["entry"]) if reveal else None, "pnl": pnl,
                      "since": _iso(r["opened_at"]),
                      "url": W.post_url(ws, r["group_msg_id"],
                                        members_only=not ws["is_channel"])})
    out["opens"] = opens
    out["reveal"] = reveal
    trades = []
    for r in (await db.closed_for_months(ws["id"]))[:400]:
        L = r["leverage"] or 1
        trades.append({"id": r["id"], "symbol": r["symbol"], "side": r["side"], "lev": L,
                       "entry": float(r["entry"]),
                       "exit": float(r["exit_price"]) if r["exit_price"] is not None else None,
                       "pnl": float(r["pnl_pct"]) * L if r["pnl_pct"] is not None else 0.0,
                       "closed": _iso(r["closed_at"]),
                       "url": W.post_url(ws, r["result_msg_id"] or r["group_msg_id"])})
    out["trades"] = trades
    return web.json_response(out, headers=NO_CACHE)


_TSPARK: dict[int, list] = {}


async def _tspark(sig) -> list | None:
    """Yopilgan savdo grafigi (o'zgarmaydi — doimiy kesh)."""
    if sig["id"] in _TSPARK:
        return _TSPARK[sig["id"]]
    t0 = sig["opened_at"] or sig["created_at"]
    t1 = sig["closed_at"]
    if not t0 or not t1:
        return None
    a, b = int(t0.timestamp() * 1000), int(t1.timestamp() * 1000)
    span = max(b - a, 3_600_000)
    a, b = a - span // 5, b + span // 10
    tf = next((tf for tf, ms in _TFS if (b - a) / ms <= 80), "1d")
    async with _SPARK_SEM:
        try:
            cs = await tracker.provider(sig["market"]).klines(sig["symbol"], a, limit=120, tf=tf, end_ms=b)
        except Exception:
            return None
    data = [round(float(c.close), 10) for c in cs]
    if len(_TSPARK) > 3000:
        _TSPARK.clear()
    if len(data) >= 2:
        _TSPARK[sig["id"]] = data
    return data


async def api_tspark(request):
    body, uid = await _uid_opt(request)
    ids = [int(x) for x in (body.get("ids") or [])[:30] if str(x).isdigit()]
    ok_ws: dict[int, bool] = {}
    out = {}

    async def one(i):
        sig = await db.get_signal(i)
        if not sig or sig["status"] not in ("TP", "SL", "BREAKEVEN"):
            return
        w = sig["workspace_id"]
        if w not in ok_ws:
            ws = await db.public_workspace(w)
            ok_ws[w] = bool(ws) or (uid is not None and _can(await db.get_workspace(w), uid))
        if not ok_ws[w]:
            return
        d = await _tspark(sig)
        if d:
            out[str(i)] = {"c": d, "e": float(sig["entry"]),
                           "x": float(sig["exit_price"]) if sig["exit_price"] is not None else None}
    for i in ids:                      # ketma-ket: ok_ws keshi ishlasin
        await one(i)
    return web.json_response(out, headers=NO_CACHE)


async def api_tour(request):
    import dipfunded
    import tournament
    d = await dipfunded.cached_tour()
    df = {"state": d["state"], "starts": _iso(d["starts"]), "ends": _iso(d["ends"]),
          "prizes": [int(x) for x in (d.get("prizes") or dipfunded.TOUR_PRIZES)],
          "count": int(d.get("count") or 0), "url": dipfunded.tour_url(),
          "board": [{"rank": r.get("rank"), "name": r.get("name"), "pct": float(r.get("pct") or 0),
                     "out": bool(r.get("out"))} for r in (d.get("board") or [])[:50]]}
    own = None
    try:
        t = await tournament.latest()
    except Exception:
        log.exception("Mini App: turnir o'qilmadi")
        t = None
    if t:
        dep = float(t["deposit"])
        st = await tournament.standings(t["id"], limit=50)
        rows = []
        for pos, r in enumerate(st, 1):
            eq = float(r["equity"]) if r["equity"] is not None else dep
            rows.append({"rank": r["rank"] or pos, "name": tournament.display_name(r),
                         "eq": eq, "ret": (eq / dep - 1) * 100, "trades": r["trades"],
                         "wr": (r["wins"] / r["trades"] * 100) if r["trades"] else None})
        opens = []
        if t["status"] == "ACTIVE":
            for r in await tournament.open_positions(t["id"]):
                opens.append({"name": tournament.display_name(r), "symbol": r["symbol"],
                              "side": r["side"], "amount": float(r["amount"]),
                              "status": r["status"],
                              "pnl": float(r["live_pct"]) if r["live_pct"] is not None else None})
        own = {"id": t["id"], "status": t["status"], "deposit": dep,
               "ends": _iso(t["ends_at"]), "rows": rows, "opens": opens}
    return web.json_response({"df": df, "own": own}, headers=NO_CACHE)


_INVITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "invite.jpg")


# 452: kompyuter ilovasini yuklab olish sahifasi — GitHub Release (ochiq repo) dan oxirgi desktop-v* reliz fayllari.
_DESK_REPO = "whaleuzb/delta-signals-bot"
_DESK_C = {"at": 0.0, "rel": None}
_DESK_ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desktop", "src-tauri", "icons", "128x128@2x.png")
_DESK_LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desktop", "logo.png")   # 453: Trade Control logosi (512, qora fon)


async def _desk_release():
    import aiohttp
    if time.time() - _DESK_C["at"] < 600 and _DESK_C["rel"] is not None:
        return _DESK_C["rel"]
    rel = _DESK_C["rel"]
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as s:
            async with s.get(f"https://api.github.com/repos/{_DESK_REPO}/releases?per_page=20",
                             headers={"Accept": "application/vnd.github+json", "User-Agent": "trade-controller"}) as r:
                if r.status == 200:
                    js = await r.json()
                    rel = next((x for x in js if str(x.get("tag_name", "")).startswith("desktop-v")
                                and not x.get("draft")), None) or {}
                    # 690: Android APK (android-v*) — o'sha ro'yxatdan, alohida so'rovsiz
                    _DESK_C["and"] = next((x for x in js if str(x.get("tag_name", "")).startswith("android-v")
                                           and not x.get("draft")), None) or {}
    except Exception:
        log.warning("Desktop reliz ro'yxati olinmadi", exc_info=True)
    _DESK_C.update(at=time.time(), rel=rel if rel is not None else {})
    return _DESK_C["rel"]


def _desk_pick(assets, *ends):
    for e in ends:
        for a in assets:
            if a.get("name", "").lower().endswith(e):
                return a
    return None


# 693: ilovalar (Android/kompyuter) yangilanish xabari — ilova versiyasini (__TC_VER) oxirgi reliz bilan solishtiradi.
# __TC_VER 0.1.6 dan boshlab bor; undan eskisida yo'q → 0.1.5 deb olinadi. Faqat ilovaning yuqori oynasida (iframe emas).
UPD_JS = r"""(function(){try{if(!window.__TC_DESKTOP||window.top!==window)return}catch(e){return}
var v=window.__TC_VER||'0.1.5',m=window.__TC_MOBILE?1:0;
function cmp(a,b){a=String(a).split('.');b=String(b).split('.');for(var i=0;i<3;i++){var x=+a[i]||0,y=+b[i]||0;if(x!=y)return x>y?1:-1}return 0}
fetch('/api/app/ver').then(function(r){return r.json()}).then(function(d){var n=m?d.a:d.d;if(!n||!n.v||cmp(n.v,v)<=0)return;
var u=!m&&/Mac/i.test(navigator.platform||'')?n.mac:n.u;if(!u)return;var k='tc_upd_'+n.v;try{if(sessionStorage.getItem(k))return}catch(e){}
var L='uz';try{L=localStorage.getItem('tc_lang')||L}catch(e){}
var T=({uz:['Yangi versiya mavjud','Yangilash'],ru:['Доступна новая версия','Обновить'],en:['A new version is available','Update']})[L]||['A new version is available','Update'];
var b=document.createElement('div');b.id='tcupd';b.setAttribute('style','position:fixed;left:50%;bottom:calc(14px + env(safe-area-inset-bottom));transform:translateX(-50%);z-index:2147483000;display:flex;align-items:center;gap:10px;padding:10px 10px 10px 14px;border-radius:14px;background:rgba(20,22,28,.96);border:1px solid rgba(255,255,255,.14);color:#fff;font:500 14px/1.3 system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.5);max-width:calc(100vw - 24px)');
b.innerHTML='<span></span><button style="border:0;border-radius:10px;padding:8px 14px;background:#fff;color:#000;font:600 14px system-ui,sans-serif;cursor:pointer"></button><button aria-label="x" style="border:0;background:none;color:#aaa;font-size:20px;line-height:1;cursor:pointer;padding:0 4px">×</button>';
b.children[0].textContent=T[0]+' · v'+n.v;b.children[1].textContent=T[1];
b.children[1].onclick=function(){location.href=u};b.children[2].onclick=function(){try{sessionStorage.setItem(k,'1')}catch(e){}b.remove()};
document.body.appendChild(b)}).catch(function(){})})();"""


async def upd_js(request):
    return web.Response(text=UPD_JS, content_type="application/javascript", headers={"Cache-Control": "no-cache"})


async def api_app_ver(request):
    """693: oxirgi ilova versiyalari va yuklab olish havolalari (GitHub reliz, 10 daq kesh)."""
    rel = await _desk_release() or {}
    A = rel.get("assets") or []
    win, mac = _desk_pick(A, "-setup.exe", ".exe"), _desk_pick(A, "universal.dmg", ".dmg")
    an = _DESK_C.get("and") or {}
    apk = _desk_pick(an.get("assets") or [], ".apk")
    u = lambda a: a["browser_download_url"] if a else ""
    d = {"v": str(rel.get("tag_name", "")).replace("desktop-v", ""), "u": u(win), "mac": u(mac)} if win or mac else {}
    a = {"v": str(an.get("tag_name", "")).replace("android-v", ""), "u": u(apk)} if apk else {}
    return web.json_response({"d": d, "a": a}, headers={"Cache-Control": "public, max-age=300"})


# 694: ilova fayllari o'z domenimizdan (/dl/apk|exe|dmg) — sayt GitHub'ga o'tib ketmaydi. Fayl GitHub relizidan
# oqim bilan uzatiladi (xotirada saqlanmaydi). Ilova ichidagi yangilanish tugmasi (693) GitHub havolasida qoladi:
# u baribir tizim brauzerida ochiladi, o'z domenimiz esa ilova oynasida ochilib yuklanmay qolardi.
_DL_EXT = {"win": "exe", "mac": "dmg", "and": "apk"}
_DL_CT = {"apk": "application/vnd.android.package-archive", "exe": "application/vnd.microsoft.portable-executable",
          "dmg": "application/x-apple-diskimage"}


async def dl_file(request):
    import aiohttp
    k = request.match_info["k"]
    rel = await _desk_release() or {}
    A = rel.get("assets") or []
    a = {"apk": _desk_pick((_DESK_C.get("and") or {}).get("assets") or [], ".apk"),
         "exe": _desk_pick(A, "-setup.exe", ".exe", ".msi"), "dmg": _desk_pick(A, "universal.dmg", ".dmg")}.get(k)
    if not a:
        raise web.HTTPNotFound()
    name = re.sub(r'[^A-Za-z0-9._+-]', "_", a.get("name") or f"TradeController.{k}")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=600, sock_connect=15)) as s:
        async with s.get(a["browser_download_url"], headers={"User-Agent": "trade-controller"}) as r:
            if r.status != 200:
                log.warning("dl %s: GitHub %s", k, r.status)
                raise web.HTTPBadGateway()
            resp = web.StreamResponse(headers={"Content-Type": _DL_CT.get(k, "application/octet-stream"),
                                               "Content-Disposition": f'attachment; filename="{name}"',
                                               "Cache-Control": "no-cache"})
            if r.content_length:
                resp.content_length = r.content_length
            await resp.prepare(request)
            async for ch in r.content.iter_chunked(65536):
                await resp.write(ch)
            await resp.write_eof()
            return resp


_LAND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "landing")
_LAND_C: dict = {}
LAND_HOSTS = ("tradecontroller.app", "www.tradecontroller.app")


# 487m: qidiruv tizimlari (SEO) — har til uchun sarlavha/tavsif serverda (Google/Yandex JS'siz ham ko'radi)
_SEO = {
    "uz": ("Trade Controller — treyderlar uchun savdo terminali: grafik, birjalar, Telegram guruhlar",
           "Kompyuter (Windows, macOS), telefon va brauzer uchun bepul savdo terminali: Volume Profile va 75+ chizma asbobli grafik, Binance, Bybit va boshqa birjalarda savdo, Dip Funded, simulyator, Telegram guruhlarni boshqarish va bepul savdo kundaligi.",
           "uz_UZ"),
    "ru": ("Trade Controller — торговый терминал для трейдеров: график, биржи, Telegram-группы",
           "Бесплатный торговый терминал для компьютера (Windows, macOS), телефона и браузера: график с Volume Profile и 75+ инструментами, торговля на Binance, Bybit и других биржах, Dip Funded, симулятор, управление Telegram-группами и бесплатный дневник сделок.",
           "ru_RU"),
    "en": ("Trade Controller — trading terminal for traders: charts, exchanges, Telegram groups",
           "A free trading terminal for desktop (Windows, macOS), mobile and the web: charting with Volume Profile and 75+ drawing tools, trading on Binance, Bybit and more, Dip Funded, a simulator, Telegram group management and a free trading journal.",
           "en_US"),
}
_SITE = "https://tradecontroller.app"


def _seo_verify() -> str:
    """Search Console / Yandex Webmaster / Bing tasdiqlash meta-teglari — env orqali (kod o'zgarmasdan)."""
    import html as _h
    out = ""
    for env, name in (("GOOGLE_SITE_VERIFICATION", "google-site-verification"), ("YANDEX_VERIFICATION", "yandex-verification"),
                      ("BING_SITE_VERIFICATION", "msvalidate.01")):
        v = os.getenv(env, "").strip()
        if v:
            out += f'<meta name="{name}" content="{_h.escape(v)}">\n'
    return out


def _seo_jsonld(lang: str, bot: str) -> str:
    t, d, _ = _SEO[lang]
    tg = f"https://t.me/{bot}" if bot else ""
    g = [
        {"@type": "Organization", "@id": _SITE + "/#org", "name": "Trade Controller", "url": _SITE + "/",
         "logo": _SITE + "/desktop/icon.png", **({"sameAs": [tg]} if tg else {})},
        {"@type": "WebSite", "@id": _SITE + "/#site", "url": _SITE + "/", "name": "Trade Controller",
         "inLanguage": ["uz", "ru", "en"], "publisher": {"@id": _SITE + "/#org"}},
        {"@type": "SoftwareApplication", "name": "Trade Controller", "description": d, "url": _SITE + "/",
         "applicationCategory": "FinanceApplication", "operatingSystem": "Windows, macOS, Telegram",
         "image": _SITE + "/l/og.jpg", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "publisher": {"@id": _SITE + "/#org"}},
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False).replace("</", "<\\/")


async def landing_page(request):
    """485: tradecontroller.app — tanishtiruv sayti (landing/index.html). Bot havolasi, kompyuter ilovasi fayllari
    (GitHub reliz) va birja logolari (Mini App CEX/CXL bo'lagi) serverda qo'yiladi. 5 daqiqa kesh."""
    import gzip as _gz
    import html as _h
    p = os.path.join(_LAND_DIR, "index.html")
    st = os.stat(p).st_mtime
    lang = request.query.get("lang", "uz")
    lang = lang if lang in _SEO else "uz"
    c = _LAND_C.get(lang)
    if not c or c[0] != st or time.time() - c[4] > 300:
        rel = await _desk_release() or {}
        A = rel.get("assets") or []
        win, mac = _desk_pick(A, "-setup.exe", ".exe"), _desk_pick(A, "universal.dmg", ".dmg")
        apk = _desk_pick((_DESK_C.get("and") or {}).get("assets") or [], ".apk")     # 690
        sz = lambda a: f"{_h.escape(a['name'])} · {a.get('size', 0) / 1048576:.1f} MB" if a else "tayyorlanmoqda…"
        bot = request.app.get("bot_username") or ""
        with open(p, "r", encoding="utf-8") as fh:
            raw = fh.read()
        i, j = PAGE.find("var CEX=["), PAGE.find("var CXN=0;")
        rep = {"__TG__": f"https://t.me/{bot}" if bot else "#", "__VER__": _h.escape(str(rel.get("tag_name", "")).replace("desktop-v", "v")),
               "__WIN__": "/dl/exe" if win else "#", "__WINC__": "" if win else "off", "__WINS__": sz(win),
               "__MAC__": "/dl/dmg" if mac else "#", "__MACC__": "" if mac else "off", "__MACS__": sz(mac),
               "__AND__": "/dl/apk" if apk else "#", "__ANDC__": "" if apk else "off", "__ANDS__": sz(apk),
               "__CXL__": (PAGE[i:j] + "var CXN=0;") if 0 <= i < j else "",
               "__NEX__": str(len(re.findall(r"\[\s*'([a-z0-9]+)'", PAGE[i:PAGE.find("];", i)])) if i >= 0 else 9),
               "__LANG__": lang, "__TITLE__": _h.escape(_SEO[lang][0]), "__DESC__": _h.escape(_SEO[lang][1]),
               "__TITLE_UZ__": _h.escape(_SEO["uz"][0]), "__DESC_UZ__": _h.escape(_SEO["uz"][1]), "__OGLOC__": _SEO[lang][2],
               "__CANON__": _SITE + "/" + ("" if lang == "uz" else "?lang=" + lang), "__VERIFY__": _seo_verify(),
               "__JSONLD__": _seo_jsonld(lang, bot),
               "__SEOJS__": json.dumps({k: {"t": v[0], "d": v[1]} for k, v in _SEO.items()}, ensure_ascii=False).replace("</", "<\\/")}
        for k, v in rep.items():
            raw = raw.replace(k, v)
        b = raw.encode()
        c = _LAND_C[lang] = (st, b, _gz.compress(b, 6), '"l%s%d-%d"' % (lang, int(st), len(b)), time.time())
    hdr = {"Cache-Control": "public, max-age=300", "ETag": c[3], "Vary": "Accept-Encoding"}
    if request.path == "/site" or request.host.split(":")[0].lower() not in LAND_HOSTS:
        hdr["X-Robots-Tag"] = "noindex"  # 487m: ko'rib chiqish nusxasi qidiruvda dublikat bo'lmasin
    if c[3] in request.headers.get("If-None-Match", ""):
        return web.Response(status=304, headers=hdr)
    if "gzip" in request.headers.get("Accept-Encoding", ""):
        return web.Response(body=c[2], content_type="text/html", charset="utf-8", headers={**hdr, "Content-Encoding": "gzip"})
    return web.Response(body=c[1], content_type="text/html", charset="utf-8", headers=hdr)


async def landing_file(request):
    """485: landing rasmlari (/l/<nom>.webp; 487m: og.jpg ham)."""
    n, ext = request.match_info["name"], request.match_info.get("ext", "webp")
    p = os.path.join(_LAND_DIR, n + "." + ext)
    if ext not in ("webp", "jpg", "mp4") or not re.fullmatch(r"[a-z0-9_-]{1,40}", n) or not os.path.isfile(p):
        raise web.HTTPNotFound()
    ct = {"jpg": "image/jpeg", "mp4": "video/mp4"}.get(ext, "image/" + ext)  # 488: o'rnatish videosi (Range — FileResponse)
    return web.FileResponse(p, headers={"Cache-Control": "public, max-age=86400", "Content-Type": ct})


async def robots_txt(request):
    """487m: tradecontroller.app — indekslash ochiq (ilova/API yopiq); boshqa manzillar (Railway) — butunlay yopiq."""
    if request.host.split(":")[0].lower() in LAND_HOSTS:
        t = ("User-agent: *\nAllow: /$\nAllow: /l/\nAllow: /desktop/icon.png\nDisallow: /app\nDisallow: /api/\n"
             "Disallow: /desk\nDisallow: /site\nDisallow: /g/\n\nHost: tradecontroller.app\nSitemap: " + _SITE + "/sitemap.xml\n")
    else:
        t = "User-agent: *\nDisallow: /\n"
    return web.Response(text=t, content_type="text/plain", headers={"Cache-Control": "public, max-age=3600"})


async def sitemap_xml(request):
    """487m: sayt xaritasi — 3 til (hreflang bilan)."""
    import datetime as _dt
    p = os.path.join(_LAND_DIR, "index.html")
    lm = _dt.datetime.utcfromtimestamp(os.stat(p).st_mtime).strftime("%Y-%m-%d")
    alt = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{_SITE}/{"" if l == "uz" else "?lang=" + l}"/>' for l in ("uz", "ru", "en"))
    alt += f'<xhtml:link rel="alternate" hreflang="x-default" href="{_SITE}/"/>'
    urls = "".join(f'<url><loc>{_SITE}/{"" if l == "uz" else "?lang=" + l}</loc><lastmod>{lm}</lastmod><changefreq>weekly</changefreq>'
                   f'<priority>{"1.0" if l == "uz" else "0.9"}</priority>{alt}</url>' for l in ("uz", "ru", "en"))
    x = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
         'xmlns:xhtml="http://www.w3.org/1999/xhtml">' + urls.replace("?lang=", "?lang=") + "</urlset>\n")
    return web.Response(text=x, content_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


async def desktop_page(request):
    import html as _h
    rel = await _desk_release() or {}
    A = rel.get("assets") or []
    ua = request.headers.get("User-Agent", "")
    me = "and" if "Android" in ua else "mac" if "Mac OS" in ua or "Macintosh" in ua else "win"      # 481; 690: Android
    rows = [("win", "Windows 10 / 11", _desk_pick(A, "-setup.exe", ".exe", ".msi")),
            ("mac", "macOS (Intel + Apple Silicon)", _desk_pick(A, "universal.dmg", ".dmg")),
            ("and", "Android (APK)", _desk_pick((_DESK_C.get("and") or {}).get("assets") or [], ".apk"))]
    rows.sort(key=lambda r: r[0] != me)
    ver = _h.escape(str(rel.get("tag_name", "")).replace("desktop-v", "v"))
    btn = "".join(
        f'<a class="b{" p" if i == 0 else ""}" href="/dl/{_DL_EXT[k]}"><b>{n}</b>'
        f'<span>{_h.escape(a["name"])} · {a.get("size", 0) / 1048576:.1f} MB</span></a>' if a else
        f'<div class="b off"><b>{n}</b><span>tayyorlanmoqda…</span></div>'
        for i, (k, n, a) in enumerate(rows))
    page = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Trade Controller — kompyuter uchun</title><link rel="icon" href="/desktop/icon.png"><style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:radial-gradient(ellipse at 50% 20%,rgba(194,242,58,.10),transparent 60%),#050506;color:#e8ecdf;font:15px/1.5 -apple-system,BlinkMacSystemFont,Inter,Roboto,sans-serif;padding:16px;box-sizing:border-box}}
.c{{width:min(520px,100%);text-align:center}}.lg{{display:block;width:240px;height:240px;margin:-34px auto -54px;mix-blend-mode:screen}}h1{{margin:10px 0 2px;font-size:26px;letter-spacing:-.02em}}.m{{color:rgba(232,236,223,.55);font-size:13px}}
.b{{display:flex;flex-direction:column;align-items:flex-start;gap:2px;margin:10px 0;padding:14px 18px;border-radius:14px;border:1px solid rgba(255,255,255,.10);background:rgba(255,255,255,.04);color:inherit;text-decoration:none}}
.b span{{font-size:12px;color:rgba(232,236,223,.55)}}.b.p{{background:rgba(194,242,58,.14);border-color:rgba(194,242,58,.5)}}.b.p b{{color:#c2f23a}}.b.off{{opacity:.45}}
.n{{text-align:left;margin-top:22px;font-size:13px;color:rgba(232,236,223,.7)}}.n b{{color:#e8ecdf}}</style></head><body><div class="c">
<img class="lg" src="/desktop/logo.png" alt="Trade Control"><div class="m">Kompyuter uchun ilova {ver}</div><div style="margin-top:18px">{btn}</div>
<div class="n"><p><b>Kirish:</b> ilovani oching → «Telegram orqali kirish» → Telegram'da botda «Start» bosing. Ilova o'zi ochiladi.</p>
<p><b>Windows:</b> «Windows protected your PC» chiqsa — «More info» → «Run anyway» (ilova hali raqamli imzolanmagan).</p>
<p><b>macOS:</b> birinchi marta Finder'da ilovani o'ng tugma → «Open» bilan oching. «Damaged» desa, Terminal'da:<br><code>xattr -cr "/Applications/Trade Controller.app"</code></p>
<p><b>Android:</b> APK'ni oching → «noma'lum manbalardan o'rnatish»ga ruxsat bering → Install. Play Protect ogohlantirsa — «Baribir o'rnatish».</p>
<p><b>Yangilanishlar</b> — interfeys serverdan yuklanadi, shuning uchun yangi funksiyalar qayta o'rnatmasdan keladi.</p></div></div></body></html>"""
    return web.Response(text=page, content_type="text/html", headers={"Cache-Control": "no-cache"})


async def desktop_logo(request):
    with open(_DESK_LOGO, "rb") as fh:
        return web.Response(body=fh.read(), content_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


async def desktop_icon(request):
    with open(_DESK_ICON, "rb") as fh:
        return web.Response(body=fh.read(), content_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


async def invite_jpg(request):
    """259: taklif posti rasmi (Telegram `InlineQueryResultPhoto` — faqat JPEG URL)."""
    with open(_INVITE, "rb") as fh:
        return web.Response(body=fh.read(), content_type="image/jpeg",
                            headers={"Cache-Control": "public, max-age=86400"})


# 298: tanga belgilari (Dip Funded'dan, CC0/MIT — static/coins/LICENSE.md).
_COIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "coins")
_COINS_LOCAL = {f[:-4] for f in os.listdir(_COIN_DIR) if f.endswith(".svg")} if os.path.isdir(_COIN_DIR) else set()
# 374: qo'shimcha ~1800 tanga belgisi — "@web3icons/core" 4.0.59 tokens/branded (MIT), bitta gz JSON
# {TICKER: svg}. Avval faqat 115 ta bor edi — qolganlarida harf chiqardi ("tokenlar logolari ko'rinmayabti").
try:
    import gzip as _gz
    with open(os.path.join(_COIN_DIR, "w3i.json.gz"), "rb") as _fh:
        _W3I = {k.lower(): v for k, v in json.loads(_gz.decompress(_fh.read())).items()}
except Exception:
    _W3I = {}
COINS = sorted(_COINS_LOCAL | set(_W3I))


# 374-2: to'plamda yo'q token (SPCXON, MEGA, ...) — logotip CoinGecko'dan (search → bir xil tikerlilardan
# bozor qiymati bo'yicha eng yuqorisi → "large" rasm), bir marta yuklanib bazada (bot_settings "cimg:<tiker>")
# saqlanadi: deploy'dan keyin ham qayta so'ralmaydi. Topilmasa — "none:<ts>", 3 kundan keyin qayta urinadi.
_CIMG: dict = {}
_CIMG_LOCK = asyncio.Lock()


# 374-3: birdan ~50 token so'ralganda CoinGecko bepul limiti (429) ko'plarini rad etdi (TRUMP, ZRO, WIF...).
# Endi: `/coins/markets` (250 tadan, 8 sahifa → eng yirik ~2000 tanga) bilan tiker → rasm URL xaritasi bir
# marta tuziladi (bazada `cg_map`, 1 kun), rasmlar CDN'dan (assets.coingecko.com — API limiti yo'q).
# Xaritada yo'qlari uchun `search` — navbat bilan (2.5 s oraliq), navbat 6 tadan oshsa darhol 404 (keshlanmaydi).
_CG_MAP: dict = {}
_CG_NAMES: dict = {}                            # 492: tiker (kichik harf) → to'liq nom (Watchlist uchun)
_CG_MAP_AT = 0.0
_CG_MAP_LOCK = asyncio.Lock()
_CG_Q = {"n": 0, "last": 0.0}
_CG_SLOCK = asyncio.Lock()


async def _cg_map(cs) -> dict:
    global _CG_MAP, _CG_MAP_AT
    if _CG_MAP and time.time() - _CG_MAP_AT < 86400:
        return _CG_MAP
    async with _CG_MAP_LOCK:
        if _CG_MAP and time.time() - _CG_MAP_AT < 86400:
            return _CG_MAP
        try:
            v = await db.get_setting("cg_map")
            if v:
                d = json.loads(v)
                if time.time() - d.get("t", 0) < 86400 and d.get("n"):
                    _CG_MAP, _CG_MAP_AT = d["m"], d["t"]
                    _CG_NAMES.update(d["n"])
                    return _CG_MAP
        except Exception:
            pass
        m: dict = {}
        nm: dict = {}
        for pg in range(1, 9):
            try:
                async with cs.get("https://api.coingecko.com/api/v3/coins/markets",
                                  params={"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250,
                                          "page": pg}) as r:
                    if r.status != 200:
                        break
                    rows = await r.json()
            except Exception:
                break
            for x in rows or []:
                sy = str(x.get("symbol") or "").lower()
                if sy and x.get("image") and sy not in m:
                    m[sy] = x["image"].replace("/small/", "/large/").replace("/thumb/", "/large/")
                if sy and x.get("name") and sy not in nm:
                    nm[sy] = str(x["name"])[:40]
            if len(rows or []) < 250:
                break
            await asyncio.sleep(2.5)
        if m:
            _CG_MAP, _CG_MAP_AT = m, time.time()
            _CG_NAMES.update(nm)
            try:
                await db.set_setting("cg_map", json.dumps({"t": _CG_MAP_AT, "m": m, "n": nm}))
            except Exception:
                pass
        else:
            _CG_MAP_AT = time.time() - 86400 + 600          # 10 daqiqadan keyin qayta urinadi
        return _CG_MAP


async def cg_map_warm(_app=None):
    """374-3: ishga tushganda xaritani fonda tayyorlab qo'yadi (birinchi ochishda kutish bo'lmasin)."""
    async def run():
        import aiohttp
        await asyncio.sleep(20)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40)) as cs:
                m = await _cg_map(cs)
            log.info("CoinGecko logotip xaritasi: %s ta", len(m))
        except Exception:
            log.warning("CoinGecko xaritasi tuzilmadi", exc_info=True)
    asyncio.get_running_loop().create_task(run())


# 393: birja logolari (rasmiy token belgisi, CoinGecko) — aniq rasm manzili, tiker bo'yicha qidirilmaydi
# (LIT tikeri Litentry bilan to'qnashadi). Ilovada /coinx/exaster, /coinx/exlighter.
_CIMG_FIX = {
    "exaster2": "https://coin-images.coingecko.com/coins/images/69040/large/_ASTER.png",
    "exlighter2": "https://coin-images.coingecko.com/coins/images/71121/large/lighter.png",
}
# 598: qidiruv va watchlist'dagi birja logolari — CoinGecko exchanges API'dagi rasmiy rasm (id → image)
_CEX_CG = {"exbinance2": "binance", "exbybit2": "bybit_spot", "exokx2": "okex", "exmexc2": "mxc", "exbitget2": "bitget"}


async def _cimg_fetch(c: str):
    import aiohttp
    import base64
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40)) as cs:
        url = _CIMG_FIX.get(c)
        if not url and c in _CEX_CG:
            # 598: tanga logotiplari bilan bir navbatda (2.5 s oraliq) — aks holda CoinGecko 429 qaytaradi;
            # 429 bo'lsa 6 s kutib 2 marta qayta urinadi. Topilgan manzil keshda (db) saqlanadi.
            for att in range(3):
                async with _CG_SLOCK:
                    w = _CG_Q["last"] + 2.5 - time.time()
                    if w > 0:
                        await asyncio.sleep(w)
                    _CG_Q["last"] = time.time()
                    async with cs.get(f"https://api.coingecko.com/api/v3/exchanges/{_CEX_CG[c]}",
                                      headers={"accept": "application/json"}) as r:
                        st = r.status
                        if st == 200:
                            url = (await r.json()).get("image")
                if st == 200:
                    break
                if st != 429 or att == 2:
                    raise RuntimeError(f"cg ex {st}")
                await asyncio.sleep(6)
            log.info("Birja logosi manzili %s: %s", c, url)
            if not url:
                return None
        if not url:
            url = (await _cg_map(cs)).get(c)
        if not url:
            if _CG_Q["n"] >= 6:
                raise RuntimeError("navbat to'la")
            _CG_Q["n"] += 1
            try:
                async with _CG_SLOCK:
                    w = _CG_Q["last"] + 2.5 - time.time()
                    if w > 0:
                        await asyncio.sleep(w)
                    _CG_Q["last"] = time.time()
                    async with cs.get("https://api.coingecko.com/api/v3/search", params={"query": c},
                                      headers={"accept": "application/json"}) as r:
                        if r.status != 200:
                            raise RuntimeError(f"cg {r.status}")
                        d = await r.json()
            finally:
                _CG_Q["n"] -= 1
            L = [x for x in d.get("coins") or [] if str(x.get("symbol") or "").lower() == c and x.get("large")]
            if not L:
                return None
            L.sort(key=lambda x: x.get("market_cap_rank") or 10 ** 9)
            url = L[0]["large"]
        # 395: Accept — CDN AVIF/boshqa format bermasin (ilovada birja logolari harf bo'lib qoldi)
        async with cs.get(url, headers={"Accept": "image/png,image/webp;q=0.9,image/*;q=0.5"}) as r:
            if r.status != 200:
                return None
            ct = r.headers.get("Content-Type", "image/png").split(";")[0]
            body = await r.read()
        if c in _CIMG_FIX or c in _CEX_CG:
            # birja logosi — har doim PNG ga o'tkaziladi (format/sarlavha qanday bo'lmasin brauzer o'qiydi)
            log.info("Birja logosi %s: %s, %s bayt, boshi %r", c, ct, len(body), body[:12])
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(body)).convert("RGBA")
                im.thumbnail((160, 160))
                out = io.BytesIO()
                im.save(out, "PNG")
                return "image/png", base64.b64encode(out.getvalue()).decode()
            except Exception as ex:
                log.warning("Birja logosi %s o'qilmadi: %s", c, ex)
                return None
        if not ct.startswith("image/") or len(body) > 300_000:
            return None
        return ct, base64.b64encode(body).decode()


# 651: aksiya logotiplari (Binance Stocks) — server orqali, keshlanadi (xotira + db «simg:»); topilmasa 404 → ilova harf
_SIMG: dict = {}
_SIMG_SRC = ("https://financialmodelingprep.com/image-stock/{s}.png",
             "https://assets.parqet.com/logos/symbol/{s}?format=png")


class _SimgTemp(Exception):
    """Manbalar vaqtincha javob bermadi (timeout, 5xx, 429) — natija keshlanmaydi."""


_SIMG_NEW: list = []          # 659: oxirgi 10 daqiqada tashqi manbadan so'ralgan yangi belgilar (vaqtlari)


async def _simg_fetch(sym: str):
    import aiohttp
    import base64
    last, definitive = None, False
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as cs:
        for u in _SIMG_SRC:
            try:
                async with cs.get(u.format(s=sym), headers={"User-Agent": "Mozilla/5.0"}) as r:
                    ct = (r.headers.get("Content-Type") or "").split(";")[0]
                    body = await r.read() if r.status == 200 else b""
                if r.status == 200 and ct.startswith("image/") and len(body) > 300:
                    return (ct, base64.b64encode(body).decode())
                if r.status < 500 and r.status != 429:
                    definitive = True               # manba aniq javob berdi: bunday logo yo'q
                last = f"{r.status} {ct} {len(body)}"
            except Exception as e:
                last = type(e).__name__
    if not definitive:
        raise _SimgTemp(last)
    log.info("Aksiya logotipi topilmadi (%s): %s", sym, last)
    return None


async def stock_logo(request):
    """659: bazaga faqat topilgan logolar yoziladi (cheklangan to'plam); «yo'q» — faqat xotirada (cheklangan);
    vaqtinchalik xato keshlanmaydi; tashqi so'rovlar 10 daqiqada ≤150 ta yangi belgi."""
    import base64
    sym = request.match_info["s"].upper()
    hit = _SIMG.get(sym)
    if hit is None:
        v = None
        try:
            v = await db.get_setting("simg:" + sym)
        except Exception:
            pass
        if v and not v.startswith("none:"):
            ct, b64 = v.split("|", 1)
            hit = (ct, base64.b64decode(b64))
        else:
            now = time.time()
            _SIMG_NEW[:] = [t for t in _SIMG_NEW if now - t < 600]
            if len(_SIMG_NEW) >= 150:
                raise web.HTTPNotFound()                  # chegaradan oshdi — keshlamasdan
            _SIMG_NEW.append(now)
            try:
                r = await _simg_fetch(sym)
            except Exception:
                raise web.HTTPNotFound()                  # vaqtinchalik — keyingi safar qayta uriniladi
            if r:
                try:
                    await db.set_setting("simg:" + sym, f"{r[0]}|{r[1]}")
                except Exception:
                    pass
            hit = (r[0], base64.b64decode(r[1])) if r else False
        if len(_SIMG) > 3000:
            _SIMG.clear()
        _SIMG[sym] = hit
    if not hit:
        raise web.HTTPNotFound(headers={"Cache-Control": "public, max-age=86400"})
    return web.Response(body=hit[1], content_type=hit[0], headers={"Cache-Control": "public, max-age=604800"})


async def coin_ext(request):
    import base64
    c = request.match_info["c"].lower()
    hit = _CIMG.get(c)
    if hit is None:
        v = None
        try:
            v = await db.get_setting("cimg:" + c)
        except Exception:
            pass
        if v and v.startswith("none:") and time.time() - float(v[5:]) < 3 * 86400:
            hit = False
        elif v and not v.startswith("none:"):
            ct, b64 = v.split("|", 1)
            hit = (ct, base64.b64decode(b64))
        else:
            try:
                r = await _cimg_fetch(c)
            except Exception as ex:
                log.info("Tanga logotipi olinmadi (%s): %s", c, ex)
                raise web.HTTPNotFound()          # vaqtinchalik xato — keshlamaymiz
            try:
                await db.set_setting("cimg:" + c, f"{r[0]}|{r[1]}" if r else f"none:{time.time()}")
            except Exception:
                pass
            hit = (r[0], base64.b64decode(r[1])) if r else False
        _CIMG[c] = hit
    if not hit:
        raise web.HTTPNotFound(headers={"Cache-Control": "public, max-age=86400"})
    return web.Response(body=hit[1], content_type=hit[0], headers={"Cache-Control": "public, max-age=604800"})


_LWC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "vendor", "lightweight-charts", "lightweight-charts-4.2.3.js")


async def lwc_js(request):
    """367: TradingView Lightweight Charts 4.2.3 (Apache-2.0, LICENSE yonida) — terminal grafigi."""
    with open(_LWC, "rb") as fh:
        return web.Response(body=fh.read(), content_type="application/javascript",
                            headers={"Cache-Control": "public, max-age=2592000"})


async def coin_svg(request):
    name = request.match_info["c"].lower()
    if name in _COINS_LOCAL:
        with open(os.path.join(_COIN_DIR, name + ".svg"), "rb") as fh:
            body = fh.read()
    elif name in _W3I:
        body = _W3I[name].encode()
    else:
        raise web.HTTPNotFound()
    return web.Response(body=body, content_type="image/svg+xml",
                        headers={"Cache-Control": "public, max-age=604800"})


# ─────────────── 324: birja hisoblari (faqat o'qish) ───────────────
_CEX_CACHE: dict[tuple, tuple[float, dict]] = {}
_CEX_TTL = 20.0


async def _cx_call(op: str, ex: str, k: dict, extra: dict | None = None):
    """326: `CEX_RELAY_URL` bo'lsa — Singapurdagi `cex` servisi orqali (ichki tarmoq),
    bo'lmasa — shu yerdan to'g'ridan-to'g'ri (`cex` moduli)."""
    import cex
    url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
    if not url:
        if op == "trade":
            return await cex.trade(ex, k, (extra or {}).get("op"), (extra or {}).get("a"))
        if op == "ustate":
            us = await cex.bn_ustate(k, float((extra or {}).get("ttl") or 5))
            if (extra or {}).get("spot"):
                try:
                    us["assets"] = [{"a": a, "q": q} for a, q in (await cex.bn_spot(k)).items() if q > 0]
                except Exception:
                    us["ok"] = False
            return us
        f = {"verify": cex.verify, "snapshot": cex.snapshot, "history": cex.history,
             "trades": cex.trades}[op]
        return await f(ex, k)
    import httpx
    try:
        async with httpx.AsyncClient(timeout=90 if op in ("trades", "trade") else 30) as c:
            r = await c.post(f"{url}/{op}", json={"ex": ex, "k": k, **(extra or {})},
                             headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
        r.raise_for_status()
        d = r.json()
    except Exception as e:
        log.warning("cex servisiga ulanib bo'lmadi (%s): %s", op, type(e).__name__)
        raise cex.ApiErr("net", type(e).__name__)
    if d.get("err"):
        raise cex.ApiErr(d["err"], str(d.get("msg") or ""))
    return {"history": d.get("hist"), "trades": d.get("trades"), "trade": d.get("r"), "ustate": d.get("us")}.get(op, d.get("snap"))


async def cex_relay_check(_app=None):
    """Ishga tushganda: Singapurdagi `cex` servisiga ichki tarmoq orqali ulanish bormi (logga)."""
    url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
    if not url:
        return
    import httpx

    async def run():
        for k in range(6):
            try:
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(url + "/healthz")
                log.info("cex servisi (Singapur): ulanish bor — HTTP %s", r.status_code)
                return
            except Exception as e:
                last = type(e).__name__
            await asyncio.sleep(15)
        log.warning("cex servisiga ulanib bo'lmadi (%s) — birja hisoblari ishlamaydi", last)
    _CEX_BG.add(asyncio.get_running_loop().create_task(run()))


async def self_check(_app=None):
    """636: deploydan keyin o'z-o'zini tekshirish — har bir birja/bozor uchun BTC, ETH, CC: narx (relay «xt»),
    1h shamlar (manba aynan o'sha birja), juftliklar ro'yxati (Binance perpetual bo'sh emas). Natija logga
    «SELFCHECK …» qatorlari bilan; oxirida «SELFCHECK YAKUN: ok/xato N». Staging'da ishga tushirib tekshiriladi."""
    async def run():
        import xex
        import tracker
        import exchange as _ex
        await asyncio.sleep(40)
        bad = 0
        try:
            X = await xex.syms()
        except Exception as e:
            X = {}
            log.warning("SELFCHECK juftliklar ro'yxati olinmadi: %s", type(e).__name__)
        bn = (X or {}).get("bn") or [[], []]
        ok_l = len(bn) > 1 and len(bn[1] or []) > 100 and "CC" in (bn[1] or [])
        bad += 0 if ok_l else 1
        log.info("SELFCHECK ro'yxat: Binance spot %s, perpetual %s, CC.P %s — %s", len(bn[0] or []),
                 len(bn[1] or []) if len(bn) > 1 else 0, "bor" if ok_l else "YO'Q", "ok" if ok_l else "XATO")
        now = int(time.time() * 1000)
        for ex in ("bn", "by", "okx", "bg"):
            for mk in ("p", "s"):
                t = await xex.tickers(ex, mk)
                parts = []
                for b in ("BTC", "ETH", "CC"):
                    for n in (0, 1):                           # 725: xato endi darhol admin'ga boradi — bir martalik uzilish xato emas
                        v = t.get(b)
                        cs = []
                        if b != "CC" or v:
                            try:
                                # 636b: Binance spot grafigi relay emas, to'g'ridan-to'g'ri (src «binance») — shu yo'l tekshiriladi
                                mkt = ("crypto", "binance") if (ex, mk) == ("bn", "s") else (f"x:{ex}:{mk}", None)
                                cs = await tracker.klines_any(mkt[0], b + "USDT", now - 5 * 3_600_000, "1h", now, limit=6,   # 678: 6 — joriy sham ham
                                                              only=mkt[1])
                            except Exception:
                                cs = []
                        d = abs(cs[-1].close / v[0] - 1) * 100 if cs and v and v[0] else None
                        good = bool(v) and (b == "CC" or (bool(cs) and d is not None and d < 1.5))
                        if good or n:
                            break
                        await asyncio.sleep(15)
                        t = await xex.tickers(ex, mk)
                    if b != "CC" and not good:
                        bad += 1
                    parts.append(f"{b}: narx {v[0] if v else '—'}, sham {len(cs)}" + (f", farq {d:.2f}%" if d is not None else ""))
                log.info("SELFCHECK %s %s — %s", ex, "perp" if mk == "p" else "spot", "; ".join(parts))
        try:
            m = await _ex.ticker_map()
            ok_m = bool(m.get("BTC")) and bool(m.get("ETH"))
        except Exception:
            ok_m = False
        bad += 0 if ok_m else 1
        log.info("SELFCHECK mexc spot — BTC/ETH %s", "ok" if ok_m else "XATO")
        try:                                                   # 718: sarxisob tovushi (ffmpeg) shu serverda ishlaydimi
            aac = await asyncio.to_thread(recap_aac, 2.0, [[.1, .1, 1.5, -9, 1, 0]])
        except Exception as e:
            log.warning("SELFCHECK AAC: %s", type(e).__name__)
            aac = None
        bad += not aac
        log.info("SELFCHECK AAC — %s", "ok" if aac else "XATO")
        import dipfunded                                       # 732: Dip Funded aksiya shamlari (boshqa sayt — YAKUN'ga xato qo'shmaydi)
        eq = {k: await dipfunded.eq_klines("AALUS", k) or [] for k in ("1h", "15m", "1d")}
        log.info("SELFCHECK Dip Funded aksiya — AALUS: %s", "; ".join(f"{k} {len(v)} ta, narx {v[-1][4] if v else '—'}" for k, v in eq.items()))
        import notify                                          # 733: alert narxlari
        al = {k: await notify.alert_price(*k) for k in (("AALUSUSDT", "dfs"), ("SPX", "ix"), ("EURUSD", "ix"), ("XAU", "ix"), ("BTCUSDT", "crypto"))}
        log.info("SELFCHECK alert narxlari — %s", "; ".join(f"{k[0]} {v if v else '—'}" for k, v in al.items()))
        import trprof                                          # 722: bitimlar birja shamlariga aynan tengmi
        now = int(time.time() * 1000) // 300_000 * 300_000
        tr = []
        for b, m in (("BTC", 15), ("STRK", 60)) + ((("STRK", 12 * 1440), ("ETH", 3 * 1440), ("BTC", 1440), ("BTC", 12 * 1440))
                                                              if os.getenv("RAILWAY_ENVIRONMENT_NAME") == "staging" else ()):
            t0 = time.monotonic()
            try:
                d = await trprof.profile(b + "USDT", now - m * 60_000, now - 1, wait=240)
                tr.append(f"{b} {m} daq: {d['n']} bitim, arxiv {d['days']} kun + {d['miss']} sahifa, {time.monotonic() - t0:.1f} s")
            except trprof.Err as e:
                tr.append(f"{b} {m} daq: {e.args}")
                bad += e.args[0] == "mis"
        log.info("SELFCHECK bitimlar — %s; sarf %d (Binance: %d)", "; ".join(tr), trprof.used(), trprof._HDR[1])
        (log.info if not bad else log.warning)("SELFCHECK YAKUN: %s", "ok" if not bad else f"xato {bad}")
    _CEX_BG.add(asyncio.get_running_loop().create_task(run()))


def _cex_keys(row) -> dict:
    import cex
    return {"key": cex.unseal(row["key_enc"]), "secret": cex.unseal(row["secret_enc"]),
            "pass": cex.unseal(row["pass_enc"]) if row["pass_enc"] else ""}


async def _cex_one(uid: int, row, fresh: bool) -> dict:
    import cex
    ex = row["exchange"]
    ck = (uid, ex)
    hit = _CEX_CACHE.get(ck)
    if hit and not fresh and time.monotonic() - hit[0] < _CEX_TTL:
        return hit[1]
    base = {"ex": ex, "name": cex.NAMES.get(ex, ex), "mask": row["key_mask"]}
    try:
        k = _cex_keys(row)
    except Exception:
        # Shifr kaliti o'zgargan (EXCH_ENC_KEY/BOT_TOKEN) — qayta ulash kerak.
        res = {**base, "err": "reconnect"}
    else:
        try:
            res = {**base, **await _cx_call("snapshot", ex, k)}
            if hit and not hit[1].get("err"):           # 636c: pozitsiya/fyuchers o'qilmadi — oldingisi ko'rsatiladi (bo'sh emas)
                if res.get("pos_err"):
                    res["pos"] = hit[1].get("pos") or []
                if res.get("fut_err") and hit[1].get("fut"):
                    res["fut"] = hit[1]["fut"]
                    res["total"] = res.get("spot_usd", 0) + (res["fut"].get("eq") or 0)
        except cex.ApiErr as e:
            res = {**base, "err": e.code}
        except Exception:
            log.warning("Birja hisobi o'qilmadi (%s)", ex, exc_info=True)
            res = {**base, "err": "api"}
    if len(_CEX_CACHE) > 2000:
        _CEX_CACHE.clear()
    _CEX_CACHE[ck] = (time.monotonic(), res)
    if not res.get("err"):
        try:
            await _cex_rec(uid, ex, res)
        except Exception:
            log.warning("Balans tarixi yozilmadi (%s)", ex, exc_info=True)
    return res


# 328: balans tarixi — har hisob uchun soatiga ko'pi bilan bitta yozuv.
_CEX_REC: dict[tuple, float] = {}
_CEX_BG: set = set()          # fon vazifalari (GC ularni yo'qotmasin)


def later(fn, lo: float, hi: float):
    """668: ishga tushishda fon ishini tasodifiy kechikish bilan boshlash (on_startup o'rami). Avval barcha og'ir fon
    tsikllari ishga tushgach 45–180 s ichida birdan boshlanardi — reliz qayta ishga tushirishida Binance IP bani (14-dek 15:38)."""
    async def start(app=None):
        import random

        async def go():
            await asyncio.sleep(random.uniform(lo, hi))
            try:
                await fn(app)
            except Exception:
                log.warning("Fon ishi ishga tushmadi: %s", getattr(fn, "__name__", fn), exc_info=True)
        _CEX_BG.add(asyncio.get_running_loop().create_task(go()))
    start.__name__ = "later_" + getattr(fn, "__name__", "fn")
    return start
_CEX_REC_GAP = 50 * 60


async def _cex_rec(uid: int, ex: str, res: dict) -> None:
    from datetime import datetime, timezone
    key = (uid, ex)
    now = time.time()
    last = _CEX_REC.get(key)
    if last is None:
        at = await db.cex_hist_last_at(uid, ex)
        last = at.timestamp() if at else 0.0
    if now - last < _CEX_REC_GAP:
        _CEX_REC[key] = last
        return
    fut = (res.get("fut") or {}).get("eq")
    await db.cex_hist_add(uid, ex, datetime.now(timezone.utc), float(res.get("total") or 0),
                          float(res.get("spot_usd") or 0), float(fut) if fut is not None else None)
    _CEX_REC[key] = now


async def _cex_backfill(uid: int, ex: str, k: dict) -> None:
    """Ulanganda: birja o'zi bergan o'tmish (Binance — 30 kun kunlik)."""
    from datetime import datetime, timezone
    try:
        rows = await _cx_call("history", ex, k) or []
    except Exception as e:
        log.info("Balans o'tmishi olinmadi (%s): %s", ex, e)
        return
    n = await db.cex_hist_add_many(uid, ex, [
        (datetime.fromtimestamp(r[0] / 1000, timezone.utc), float(r[1]), float(r[2]), float(r[3]))
        for r in rows])
    if n:
        log.info("Balans o'tmishi yuklandi (%s, uid=%s): %s kun", ex, uid, n)


async def cex_hist_loop(_app=None):
    """Har soat: barcha ulangan hisoblar balansi tarixga (ilova ochilmasa ham)."""
    async def backfill_old():
        # Funksiyadan oldin ulangan (o'tmishi yuklanmagan) Binance hisoblari.
        from datetime import datetime, timezone, timedelta
        for r in await db.cex_all():
            if r["exchange"] != "binance":
                continue
            first = await db.cex_hist_first_at(r["user_id"], r["exchange"])
            if first is None or first > datetime.now(timezone.utc) - timedelta(days=2):
                try:
                    await _cex_backfill(r["user_id"], r["exchange"], _cex_keys(r))
                except Exception:
                    log.warning("Balans o'tmishi yuklanmadi", exc_info=True)

    async def run():
        await asyncio.sleep(20)
        try:
            await backfill_old()
        except Exception:
            log.warning("Balans o'tmishi tekshiruvi xato", exc_info=True)
        await asyncio.sleep(100)
        while True:
            try:
                rows = await db.cex_all()
                sem = asyncio.Semaphore(3)

                async def one(r):
                    async with sem:
                        await _cex_one(r["user_id"], r, True)
                await asyncio.gather(*(one(r) for r in rows), return_exceptions=True)
                for r in rows:                      # 334/335: savdo tarixi (statistika uchun) — barcha birjalar
                    await _cx_sync(r["user_id"], r["exchange"], r)
            except Exception:
                log.warning("Balans tarixi tsikli xato", exc_info=True)
            await asyncio.sleep(3600)
    t = asyncio.get_running_loop().create_task(run())
    _CEX_BG.add(t)


async def api_cex(request):
    body, uid = await _body(request)
    rows = await db.cex_list(uid)
    fresh = bool(body.get("fresh")) and _act_allowed(uid)
    res = await asyncio.gather(*(_cex_one(uid, r, fresh) for r in rows))
    return web.json_response({"acc": list(res)}, headers=NO_CACHE)


def _cx_msg(text: str) -> str:
    """Birja javobidan foydalanuvchiga ko'rsatiladigan qisqa matn (JSON bo'lsa — `msg`)."""
    t = (text or "").strip()
    try:
        d = json.loads(t)
        if isinstance(d, dict):
            t = str(d.get("msg") or d.get("message") or t)
    except ValueError:
        pass
    return t[:160]


async def api_cexadd(request):
    import cex
    body, uid = await _body(request)
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    ex = str(body.get("ex") or "")
    key = str(body.get("key") or "").strip()
    sec = str(body.get("secret") or "").strip()
    pas = str(body.get("pass") or "").strip()
    if ex in getattr(cex, "DEX", ()):
        # 386: DEX — asosiy hamyon manzili; Hyperliquid/Lighter faqat manzil (o'qish ochiq),
        # Aster — qo'shimcha API hamyon (agent) manzili + maxfiy kaliti (pul yechish huquqisiz)
        if not cex.dex_addr_ok(key):
            return web.json_response({"ok": False, "err": "bad", "msg": "0x… manzil"}, headers=NO_CACHE)
        if ex in cex.ADDR_ONLY:
            sec, pas = "-", ""
        elif not cex.dex_addr_ok(pas) or not re.fullmatch(r"(0x)?[0-9a-fA-F]{64}", sec):
            return web.json_response({"ok": False, "err": "bad"}, headers=NO_CACHE)
    elif ex not in cex.EXCHANGES or not (8 <= len(key) <= 200) or not (8 <= len(sec) <= 200) \
            or len(pas) > 100 or (ex in cex.NEEDS_PASS and not pas):
        return web.json_response({"ok": False, "err": "bad"}, headers=NO_CACHE)
    k = {"key": key, "secret": sec, "pass": pas}
    try:
        await _cx_call("verify", ex, k)
    except cex.ApiErr as e:
        log.info("Birja kaliti rad etildi (%s, uid=%s): %s — %s", ex, uid, e.code, e.text[:200])
        return web.json_response({"ok": False, "err": e.code, "msg": _cx_msg(e.text)},
                                 headers=NO_CACHE)
    except Exception:
        log.warning("Birja kalitini tekshirishda xato (%s)", ex, exc_info=True)
        return web.json_response({"ok": False, "err": "api"}, headers=NO_CACHE)
    await db.cex_put(uid, ex, cex.seal(key), cex.seal(sec), cex.seal(pas) if pas else None,
                     cex.mask(key))
    _CEX_CACHE.pop((uid, ex), None)
    _CEX_REC.pop((uid, ex), None)
    log.info("Birja hisobi ulandi (%s, uid=%s)", ex, uid)
    t = asyncio.get_running_loop().create_task(_cex_backfill(uid, ex, k))
    _CEX_BG.add(t)
    t.add_done_callback(_CEX_BG.discard)
    row = next((r for r in await db.cex_list(uid) if r["exchange"] == ex), None)
    if row is not None:
        t2 = asyncio.get_running_loop().create_task(_cx_sync(uid, ex, row))
        _CEX_BG.add(t2)
        t2.add_done_callback(_CEX_BG.discard)
    return web.json_response({"ok": True}, headers=NO_CACHE)


async def api_cexhist(request):
    """328: balans tarixi grafigi. ex bo'lmasa — barcha hisoblar yig'indisi.
    7 kungacha — soatlik, undan ko'p — kunlik nuqtalar; har hisob oxirgi
    ma'lum qiymati bilan davom ettiriladi (carry forward)."""
    from datetime import datetime, timezone, timedelta
    body, uid = await _body(request)
    ex = body.get("ex") or None
    import cex
    if ex is not None and ex not in cex.EXCHANGES:
        raise web.HTTPBadRequest()
    try:
        days = int(body.get("days") or 30)
    except (TypeError, ValueError):
        days = 30
    days = days if days in (7, 30, 90, 365) else 30
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    rows = await db.cex_hist_rows(uid, since, ex)
    step = 3600 if days <= 7 else 86400
    by = {}
    for r in sorted(rows, key=lambda r: r["at"]):
        by.setdefault(r["exchange"], []).append((r["at"].timestamp(), float(r["total"])))
    pts = []
    t = (since.timestamp() // step + 1) * step
    end = now.timestamp()
    idx = {e: 0 for e in by}
    cur = {}
    while True:
        tt = min(t, end)
        for e, lst in by.items():
            i = idx[e]
            while i < len(lst) and lst[i][0] <= tt:
                cur[e] = lst[i][1]
                i += 1
            idx[e] = i
        if cur:
            pts.append([int(tt * 1000), round(sum(cur.values()), 2)])
        if t >= end:
            break
        t += step
    return web.json_response({"days": days, "p": pts}, headers=NO_CACHE)


_CEX_TR: dict[tuple, tuple[float, dict]] = {}
_CEX_TR_TTL = 600.0


async def api_cextrades(request):
    """329: savdolar tarixi (Binance: fyuchers yopilishlari + spot orderlar), 10 daq kesh."""
    import cex
    body, uid = await _body(request)
    ex = str(body.get("ex") or "")
    if ex not in cex.EXCHANGES:
        raise web.HTTPBadRequest()
    key = (uid, ex)
    hit = _CEX_TR.get(key)
    fresh = bool(body.get("fresh"))
    if hit and time.monotonic() - hit[0] < (_CEX_TR_TTL if not fresh else 60):
        return web.json_response(hit[1], headers=NO_CACHE)
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    row = next((r for r in await db.cex_list(uid) if r["exchange"] == ex), None)
    if row is None:
        raise web.HTTPNotFound()
    try:
        res = {"ok": True, "tr": await _cx_call("trades", ex, _cex_keys(row))}
    except cex.ApiErr as e:
        return web.json_response({"ok": False, "err": e.code, "msg": _cx_msg(e.text)}, headers=NO_CACHE)
    except Exception:
        log.warning("Savdolar tarixi olinmadi (%s)", ex, exc_info=True)
        return web.json_response({"ok": False, "err": "api"}, headers=NO_CACHE)
    if len(_CEX_TR) > 500:
        _CEX_TR.clear()
    _CEX_TR[key] = (time.monotonic(), res)
    return web.json_response(res, headers=NO_CACHE)


# ─────────────── 334: savdo tarixi sinxronizatsiyasi va statistika ───────────────
_CX_SYNC_RUN: set = set()
_CX_SYNC_GAP = 600          # ilova so'raganda — ko'pi bilan 10 daqiqada bir marta


def _year_start_ms() -> int:
    from datetime import datetime, timezone
    n = datetime.now(timezone.utc)
    return int(datetime(n.year, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


def _dt(ms: int):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def _inc_rows(lst: list) -> list:
    return [{"key": x["key"], "kind": "inc", "typ": x.get("type"), "sym": x.get("sym") or "", "t": _dt(int(x["t"])),
             "amt": float(x.get("amt") or 0), "fee_a": x.get("asset"), "ref": x.get("trade") or None}
            for x in lst if x.get("t")]


_CX_AUTH: dict = {}      # 670: (uid, birja) -> kalit yaroqsiz (auth/perm) aniqlangan vaqt


async def _cx_sync(uid: int, ex: str, row) -> None:
    """Binance savdo tarixini bazaga: futures income (so'nggi ~85 kun oddiy API, undan eski —
    yil boshigacha asinxron CSV) va spot fill'lari (juftlik kursorlari bilan)."""
    if (uid, ex) in _CX_SYNC_RUN:
        return
    # 670: kalit yaroqsiz (masalan -2015: IP/ruxsat) — 6 soat qayta urinilmaydi; foydalanuvchi ilovada kalit xatosini ko'radi
    # (birja sahifasi «✕ …» + IP ko'rsatmasi). Kalit almashtirilsa (`row["key_enc"]` o'zgaradi) — darhol qayta.
    ka = _CX_AUTH.get((uid, ex))
    if ka and ka[1] == str(row.get("key_enc") if hasattr(row, "get") else "") and time.time() - ka[0] < 6 * 3600:
        return
    _CX_SYNC_RUN.add((uid, ex))
    try:
        k = _cex_keys(row)
        st = await db.cex_sync_get(uid, ex)
        now = int(time.time() * 1000)
        if ex != "binance":
            await _cx_sync_other(uid, ex, k, st, now)
            return
        if not st.get("cutoff"):
            st["year_from"] = _year_start_ms()
            st["cutoff"] = max(st["year_from"], now - 85 * 86_400_000)
        call = lambda op, a: _cx_call("trade", ex, k, {"op": op, "a": a})
        # 1) futures — oddiy API (cutoff dan hozirgacha, oxirgi sinxdan 1 soat ustma-ust)
        try:
            start = max(st["cutoff"], int(st.get("fut_last") or 0) - 3_600_000)
            rows = await call("inc_raw", {"start": start, "end": now})
            await db.cex_tr_add(uid, ex, _inc_rows(rows or []))
            st["fut_last"] = now
            st.pop("fut_err", None)
        except cex_mod().ApiErr as e:
            if e.code == "auth":
                raise
            st["fut_err"] = _cx_msg(e.text) or e.code
        # 2) futures — yil boshidan cutoff gacha (asinxron yuklab olish, oyiga 5 ta limit)
        asy = st.get("async") or {}
        if st["year_from"] < st["cutoff"] and asy.get("status") not in ("done", "fail"):
            try:
                if not asy.get("id"):
                    if int(asy.get("tries") or 0) >= 2:
                        asy["status"] = "fail"
                    else:
                        r = await call("inc_async_req", {"start": st["year_from"], "end": st["cutoff"] - 1})
                        asy.update({"id": r.get("id"), "status": "pending", "req_at": now,
                                    "tries": int(asy.get("tries") or 0) + 1})
                else:
                    r = await call("inc_async_get", {"id": asy["id"]})
                    if r.get("expired"):
                        asy.update({"id": None, "status": "none"})
                    elif str(r.get("status")).lower() == "completed" and r.get("url"):
                        lst = await call("inc_async_fetch", {"url": r["url"]}) or []
                        lst = [x for x in lst if st["year_from"] <= int(x["t"]) < st["cutoff"]]
                        await db.cex_tr_add(uid, ex, _inc_rows(lst))
                        asy.update({"status": "done", "n": len(lst)})
                    elif now - int(asy.get("req_at") or now) > 2 * 86_400_000:
                        asy.update({"status": "fail", "err": "timeout"})
            except cex_mod().ApiErr as e:
                if e.code == "auth":
                    raise
                asy.update({"status": "fail", "err": _cx_msg(e.text) or e.code})
                log.info("Futures eski tarixi olinmadi (uid=%s): %s", uid, asy["err"])
            st["async"] = asy
        # 3) spot fill'lari
        try:
            sp = st.get("spot") or {}
            bad = set(st.get("spot_bad") or [])
            if now - int(st.get("spot_cands_at") or 0) > 6 * 3_600_000:
                for sy in await call("spot_cands", {}) or []:
                    if sy not in sp and sy not in bad:
                        sp[sy] = None
                st["spot_cands_at"] = now
            for sy in await db.cex_tr_spot_syms(uid, ex):
                sp.setdefault(sy, None)
            todo = {sy: (None if v is None else int(v) + 1) for sy, v in sp.items() if sy not in bad}
            if todo:
                r = await call("spot_sync", {"syms": todo})
                await db.cex_tr_add(uid, ex, [{"key": x["key"], "kind": "spot", "typ": x["side"], "sym": x["sym"],
                                               "t": _dt(int(x["t"])), "qty": x["qty"], "quote": x["quote"],
                                               "fee": x["fee"], "fee_a": x.get("fee_a"), "ref": x.get("oid")}
                                              for x in r.get("rows") or []])
                for sy, last in (r.get("cursors") or {}).items():
                    sp[sy] = last
                for sy in r.get("bad") or []:
                    bad.add(sy)
                    sp.pop(sy, None)
            st["spot"], st["spot_bad"] = sp, sorted(bad)
            st.pop("spot_err", None)
        except cex_mod().ApiErr as e:
            if e.code == "auth":
                raise
            st["spot_err"] = _cx_msg(e.text) or e.code
        st["synced_at"] = int(time.time() * 1000)
        await db.cex_sync_put(uid, ex, st)
        _CX_AUTH.pop((uid, ex), None)
    except Exception as e:
        if isinstance(e, cex_mod().ApiErr) and e.code in ("auth", "perm"):
            # 670: foydalanuvchi kaliti muammosi — server xatosi emas (avval har soat traceback bilan WARNING)
            _CX_AUTH[(uid, ex)] = (time.time(), str(row.get("key_enc") if hasattr(row, "get") else ""))
            log.info("Savdo tarixi: %s kaliti yaroqsiz (uid=%s): %s — 6 soat qayta urinilmaydi", ex, uid, (e.text or e.code)[:120])
        else:
            log.warning("Savdo tarixi sinxronlanmadi (%s uid=%s)", ex, uid, exc_info=True)
    finally:
        _CX_SYNC_RUN.discard((uid, ex))


async def _cx_sync_other(uid: int, ex: str, k: dict, st: dict, now: int) -> None:
    """335: MEXC / Bitget / BingX — bitta relay chaqiruvi (`hist_sync`): birja bergancha tarix
    (odatda ~90 kun, spot ~30 kun), keyin har soat qo'shilib boradi."""
    if not st.get("year_from"):
        st["year_from"] = _year_start_ms()
        st["cutoff"] = st["year_from"]          # asinxron yuklab olish yo'q
    if not st.get("v337"):
        # 337: spot endi yil boshidan so'raladi — eski (qisqa oraliqli) kursorlar bir marta tashlanadi
        st.pop("spot_t", None)
        st["v337"] = 1
    since = max(st["year_from"], int(st.get("fut_last") or 0) - 3_600_000)
    try:
        r = await _cx_call("trade", ex, k, {"op": "hist_sync", "a": {"since": since, "year_from": st["year_from"], "spot_t": st.get("spot_t") or {}}}) or {}
    except cex_mod().ApiErr as e:
        if e.code == "auth":
            raise
        st["fut_err"] = _cx_msg(e.text) or e.code
        st["synced_at"] = now
        await db.cex_sync_put(uid, ex, st)
        return
    await db.cex_tr_add(uid, ex, _inc_rows(r.get("inc") or []))
    await db.cex_tr_add(uid, ex, [{"key": x["key"], "kind": "spot", "typ": x["side"], "sym": x["sym"],
                                   "t": _dt(int(x["t"])), "qty": x["qty"], "quote": x["quote"], "fee": x["fee"],
                                   "fee_a": x.get("fee_a"), "ref": x.get("oid")} for x in r.get("spot") or []])
    st["spot_t"] = r.get("spot_t") or st.get("spot_t") or {}
    st["fut_last"] = now
    st["depth"] = r.get("depth")
    errs = r.get("errs") or []
    if errs:
        st["fut_err"] = "; ".join(errs)[:200]
        log.info("%s tarixi qisman olindi (uid=%s): %s", ex, uid, st["fut_err"])
    else:
        st.pop("fut_err", None)
    st["synced_at"] = int(time.time() * 1000)
    await db.cex_sync_put(uid, ex, st)


def cex_mod():
    import cex
    return cex


def _cx_summary(ev: list) -> dict:
    from datetime import datetime, timezone
    ev = sorted(ev, key=lambda e: e["t"])
    n = len(ev)
    wins = [e["pnl"] for e in ev if e["pnl"] > 0]
    loss = [e["pnl"] for e in ev if e["pnl"] < 0]
    cum, curve, months, syms = 0.0, [], {}, {}
    for e in ev:
        cum += e["pnl"]
        curve.append([e["t"], round(cum, 2)])
        m = datetime.fromtimestamp(e["t"] / 1000, timezone.utc).strftime("%Y-%m")
        months[m] = months.get(m, 0.0) + e["pnl"]
        s = syms.setdefault(e["sym"], [0.0, 0])
        s[0] += e["pnl"]
        s[1] += 1
    if len(curve) > 200:
        step = len(curve) / 200
        curve = [curve[int(i * step)] for i in range(200)] + [curve[-1]]
    return {"n": n, "pnl": round(sum(e["pnl"] for e in ev), 2), "wins": len(wins), "losses": len(loss),
            "wr": (len(wins) / n * 100) if n else 0.0,
            "avg_win": (sum(wins) / len(wins)) if wins else 0.0, "avg_loss": (sum(loss) / len(loss)) if loss else 0.0,
            "pf": (sum(wins) / -sum(loss)) if loss else None,
            "best": max((e["pnl"] for e in ev), default=0.0), "worst": min((e["pnl"] for e in ev), default=0.0),
            "curve": curve, "months": sorted([[k, round(v, 2)] for k, v in months.items()]),
            "syms": sorted([[k, round(v[0], 2), v[1]] for k, v in syms.items()], key=lambda x: -abs(x[1]))[:15]}


def _cx_events(rows, since_ms: int) -> tuple:
    """(futures yopilishlari, spot sotishlari, komissiya jami, funding jami, [(t, komissiya/funding)]).
    Saqlangan tarixdan: futures yopilishlari (REALIZED_PNL, 60 s ichidagi fill'lar bitta),
    komissiya/funding; spot — o'rtacha tannarx bo'yicha realizatsiya qilingan PnL."""
    fut, by_trade, fees, funding, costs = [], {}, 0.0, 0.0, []
    spot_orders = {}
    for r in rows:
        tm = int(r["t"].timestamp() * 1000)
        if r["kind"] == "inc":
            typ, sym, amt = r["typ"], r["sym"] or "", float(r["amt"] or 0)
            if typ == "REALIZED_PNL":
                e = fut[-1] if fut else None
                if not (e and e["sym"] == sym and tm - e["t"] <= 60_000):
                    e = {"sym": sym, "t": tm, "pnl": 0.0, "fee": 0.0, "mkt": "fut"}
                    fut.append(e)
                e["pnl"] += amt
                e["t"] = tm
                if r["ref"]:
                    by_trade[(sym, r["ref"])] = e
            elif typ == "FUNDING_FEE" and tm >= since_ms:
                funding += amt
                costs.append((tm, amt))
        elif r["kind"] == "spot":
            key = (r["sym"], r["ref"] or str(tm))
            o = spot_orders.get(key)
            if o is None:
                o = spot_orders[key] = {"sym": r["sym"], "side": r["typ"], "qty": 0.0, "quote": 0.0, "t": tm}
            o["qty"] += float(r["qty"] or 0)
            o["quote"] += float(r["quote"] or 0)
            o["t"] = max(o["t"], tm)
    for r in rows:
        if r["kind"] == "inc" and r["typ"] == "COMMISSION":
            tm = int(r["t"].timestamp() * 1000)
            e = by_trade.get((r["sym"] or "", r["ref"]))
            if e is not None:
                e["fee"] += float(r["amt"] or 0)
            if tm >= since_ms:
                fees += float(r["amt"] or 0)
                costs.append((tm, float(r["amt"] or 0)))
    spot_ev, held = [], {}
    for o in sorted(spot_orders.values(), key=lambda o: o["t"]):
        h = held.setdefault(o["sym"], [0.0, 0.0])
        if o["side"] == "buy":
            h[0] += o["qty"]
            h[1] += o["quote"]
        elif o["qty"] > 0 and h[0] > 0:
            sold = min(o["qty"], h[0])
            avg = h[1] / h[0]
            pnl = o["quote"] * (sold / o["qty"]) - avg * sold
            h[0] -= sold
            h[1] -= avg * sold
            spot_ev.append({"sym": o["sym"], "t": o["t"], "pnl": pnl, "mkt": "spot"})
    fut_p = [e for e in fut if e["t"] >= since_ms]
    spot_p = [e for e in spot_ev if e["t"] >= since_ms]
    return fut_p, spot_p, fees, funding, costs


def _cx_stats(rows, since_ms: int) -> dict:
    fut_p, spot_p, fees, funding, _ = _cx_events(rows, since_ms)
    f = _cx_summary(fut_p)
    f.update({"fees": round(fees, 2), "funding": round(funding, 2), "net": round(f["pnl"] + fees + funding, 2)})
    sp = _cx_summary(spot_p)
    al = _cx_summary(fut_p + spot_p)
    al["net"] = round(al["pnl"] + fees + funding, 2)
    return {"all": al, "fut": f, "spot": sp,
            "first": int(rows[0]["t"].timestamp() * 1000) if rows else None}


# ─────────────── 708: yillik sarxisob ───────────────
_RECAP_C: dict = {}          # uid -> (vaqt, stat)
_RECAP_IMG: dict = {}        # (key, at) -> JPEG


def _recap_ev(r) -> dict:
    return {"sym": r["symbol"], "t": int(r["closed_at"].timestamp() * 1000), "pnl": float(r["pnl"])}


async def _recap_ws(ws, y: int) -> dict:
    """712: guruh yoki kanal yili — faqat o'z signallari (foizda)."""
    import paymembers
    import recap
    from datetime import datetime, timezone
    a, b = recap.bounds(y)
    now = datetime.now(timezone.utc)
    rows = await db.recap_signals(ws["id"], a, b)
    st = recap.build([_recap_ev(r) for r in rows], [], y, now)
    rs = [float(r["r_multiple"]) for r in rows if r["r_multiple"] is not None]
    st.update({"kind": "channel" if ws["is_channel"] else "group", "src": "journal", "srcs": [ws["name"]], "unit": "%", "costs": False, "name": ws["name"],
               "mem": ws["member_count"], "avg_r": round(sum(rs) / len(rs), 2) if rs else None, "join": paymembers.join_url(ws) or None,
               "joined": max(1, (min(now, b) - max(a, ws["created_at"])).days) if ws["created_at"] < b else None})
    return st


async def _recap_stats(uid: int, y: int) -> dict:
    """Har manba alohida: har bir birja / Dip Funded / shaxsiy jurnal (717). Qaytadi — eng ko'p savdoli manba (hammasi bo'sh bo'lsa
    simulyator), `all` — hammasi {kalit: statistika}, `alts` — savdosi borlari [kalit, soni].
    Aralashtirilmaydi: birlik har xil ($ va %) va bir savdo ham birjada, ham jurnalda bo'lishi mumkin."""
    import notify
    import recap
    from datetime import datetime, timezone
    a, b = recap.bounds(y)
    since, until, now = int(a.timestamp() * 1000), int(b.timestamp() * 1000), datetime.now(timezone.utc)
    miss = False                                           # 728: Dip Funded (to'liq) olinmadi
    cand = []                                              # (manba, nom, birlik, savdolar, xarajatlar)
    for r in await db.cex_list(uid):
        rows = [x for x in await db.cex_tr_rows(uid, r["exchange"]) if x["t"] < b]
        f, s, _, _, c = _cx_events(rows, since)
        cand.append(("cex", [r["exchange"]], "$", f + s, c))
    if _df_direct() and not await db.get_setting(f"dfoff:{uid}"):
        import dipfunded
        try:                                               # yiqilgan hisoblar ham: faqat faollari olinsa natija bo'yab ko'rsatiladi
            ev = []
            for x in ((await dipfunded.accounts(uid)).get("accounts") or [])[:12]:
                ok, res = await dfapp.stats(uid, x["id"])
                miss = miss or not ok
                for q in (json.loads(res).get("trades") or []) if ok else []:
                    t = datetime.strptime(str(q["t"]), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    ev.append({"sym": str(q.get("sym") or ""), "t": int(t.timestamp() * 1000), "pnl": float(q.get("pnl") or 0)})
            cand.append(("df", ["dipfunded"], "$", [e for e in ev if since <= e["t"] < until], []))
        except dipfunded.NotLinked:
            pass
        except Exception as e:
            miss = True
            log.warning("Sarxisob: Dip Funded olinmadi: %s", e)
    jw = await db.get_personal_workspace(uid)                # 712: guruh/kanal signallari shaxsiy yilga qo'shilmaydi — ularning o'z sarxisobi bor
    if jw:
        cand.append(("journal", [jw["name"]], "%", [_recap_ev(r) for r in await db.recap_signals(jw["id"], a, b)], []))
    if not any(c[3] for c in cand):
        cand.append(("paper", [], "$", [{"sym": r["sym"], "t": int(r["at"].timestamp() * 1000), "pnl": float(r["pnl"])}
                                   for r in await db.recap_paper(uid, a, b)], []))
    u = await db.get_user(uid)
    al = {}
    for src, srcs, unit, ev, costs in cand:
        k = srcs[0] if src in ("cex", "df") else src
        st = al[k] = recap.build(ev, costs, y, now)
        st.update({"src": src, "srcs": srcs, "key": k, "unit": unit, "costs": bool(costs), "name": (u["first_name"] if u else "") or "",
                   "ex": "Dip Funded" if src == "df" else notify.webapp_name(k) if src == "cex" else None,
                   "joined": max(1, (min(now, b) - max(a, u["first_seen"])).days) if u and u["first_seen"] < b else None})
    alts = [[k, s["n"]] for k, s in sorted(al.items(), key=lambda x: -x[1]["n"]) if s["n"]]
    for s in al.values():
        s["alts"] = alts
    best = al[alts[0][0] if alts else "paper"]
    return {**best, "all": al, "miss": miss}


async def _recap_show(uid: int) -> bool:
    """713: ilovaga kirganda sarxisob butun ekranda ochilsinmi — odamga yilda bir marta, 3-yanvargacha."""
    import recap
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    y = recap.season(now)
    return bool(y and not recap.cards_only(now) and not await db.get_setting(f"yrseen:{y}:{uid}"))


def recap_sweep(now=None) -> int:
    """Vaqtinchalik fayllar: 1 soatdan eskisi; 713: 3-yanvardan barcha videolar."""
    import recap
    from datetime import datetime, timezone
    now = now or datetime.now(timezone.utc)
    n = 0
    if os.path.isdir(_RF_DIR):
        for f in os.scandir(_RF_DIR):
            try:
                if now.timestamp() - f.stat().st_mtime > 3600 or recap.cards_only(now) and not f.name.endswith(".jpg"):
                    os.remove(f.path)
                    n += 1
            except FileNotFoundError:
                pass
    return n


async def recap_sweep_loop(_app=None):
    async def go():
        while True:
            try:
                n = await asyncio.to_thread(recap_sweep)
                if n:
                    log.info("Sarxisob: %s ta vaqtinchalik fayl o'chirildi", n)
            except Exception:
                log.warning("Sarxisob fayllari tozalanmadi", exc_info=True)
            await asyncio.sleep(600)
    _CEX_BG.add(asyncio.get_running_loop().create_task(go()))


_RPDF_TX = {"uz": "{y}-yilgi savdolaringiz sarxisobi tayyor. Fayl faqat sizga yuborildi.",
            "ru": "Итоги вашей торговли за {y} год готовы. Файл отправлен только вам.",
            "en": "Your {y} trading recap is ready. This file was sent only to you."}


async def _recap_pdf(uid: int, y: int) -> tuple:
    """728: (holat, PDF, til). Holat: ok | skip (ko'rsatadigan narsa yo'q) | later (Dip Funded hozir javob bermadi)."""
    import i18n
    import recap_pdf
    st = await _recap_stats(uid, y)
    lang = i18n.normalize(await db.get_user_lang(uid))
    if st["miss"]:
        return "later", None, lang
    ls = [st["all"][k] for k, _ in st["alts"]]
    if not ls:
        # Birja/prop hisob ulangan, lekin savdo topilmadi: kalit eskirgan yoki 2027 da ulangan bo'lishi mumkin — «savdo qilmadingiz» deb yozilmaydi
        if any(s["src"] in ("cex", "df") for s in st["all"].values()) or not st["joined"]:
            return "skip", None, lang
        ls = [st]
    return "ok", await asyncio.to_thread(recap_pdf.pdf, ls, lang), lang


async def _recap_pdf_send(uid: int, pdf: bytes, lang: str, y: int) -> str:
    """sent | blocked | fail. 429 da kutib qayta uriniladi; tarmoq uzilsa — yo'q (yetib borgan bo'lishi mumkin, ikki marta ketmasin)."""
    import httpx
    for _ in range(3):
        try:
            async with httpx.AsyncClient(timeout=60) as c:
                r = (await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendDocument",
                                  data={"chat_id": str(uid), "caption": _RPDF_TX[lang].format(y=y)},
                                  files={"document": (f"trade-controller-{y}.pdf", pdf, "application/pdf")})).json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Sarxisob PDF yuborilmadi (%s): %s", uid, type(e).__name__)
            return "fail"
        if r.get("ok"):
            return "sent"
        if r.get("error_code") == 429:
            await asyncio.sleep(int((r.get("parameters") or {}).get("retry_after") or 5) + 1)
            continue
        if r.get("error_code") == 403:
            await db.mark_blocked(uid)
            return "blocked"
        if "chat not found" in str(r.get("description")).lower():
            await db.mark_unreachable(uid)
            return "blocked"
        log.warning("Sarxisob PDF yuborilmadi (%s): %s", uid, str(r.get("description"))[:120])
        return "fail"
    return "fail"


async def recap_pdf_run(y: int, rounds: int = 3, pause: float = 600) -> dict:
    """Hammaga, bittadan. Har odamga bir marta: belgi yuborishdan OLDIN qo'yiladi, server qayta ishga tushsa qolganidan davom etadi."""
    cnt = {"sent": 0, "blocked": 0, "fail": 0, "skip": 0, "later": 0}
    done = set(await db.setting_users(f"yrpdf:{y}:"))
    todo = [u for u in await db.broadcast_targets() if u < _EXT0 and u not in done]
    for i in range(rounds):
        later = []
        for uid in todo:
            t = time.monotonic()
            try:
                res, pdf, lang = await _recap_pdf(uid, y)
                if res == "ok":
                    if not await db.setting_claim(f"yrpdf:{y}:{uid}"):
                        continue
                    res = await _recap_pdf_send(uid, pdf, lang, y)
            except Exception:
                log.warning("Sarxisob PDF xatosi (%s)", uid, exc_info=True)
                res = "fail"
            if res == "later":
                later.append(uid)
            else:
                cnt[res] += 1
            await asyncio.sleep(max(.05, time.monotonic() - t))   # protsessor vaqtining yarmi ilovaga qoladi
        todo = later
        if not todo:
            break
        if i + 1 < rounds:
            await asyncio.sleep(pause)
    cnt["later"] = len(todo)
    return cnt


async def _recap_pdf_step(y: int) -> None:
    """Holat `recappdf:<yil>`: yo'q — adminga namuna va tugma; go — bot tugmasi bosildi (bot.py `adm:rpdf`); done — tugadi."""
    import httpx

    async def say(text, kb=None):
        async with httpx.AsyncClient(timeout=30) as c:
            await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage",
                         json={"chat_id": min(config.ADMIN_IDS), "text": text, **({"reply_markup": {"inline_keyboard": kb}} if kb else {})})
    k = f"recappdf:{y}"
    v = await db.get_setting(k)
    if v is None and config.ADMIN_IDS and await db.setting_claim(k):
        adm = min(config.ADMIN_IDS)
        res, pdf, lang = await _recap_pdf(adm, y)
        if res == "ok":
            res = await _recap_pdf_send(adm, pdf, lang, y)
        n = len(await db.broadcast_targets())
        await say(f"👀 {y}-yil sarxisobi PDF: namuna — sizning hisobingiz ({res}). Hali hech kimga yuborilmadi.\nQabul qiluvchilar: {n} tagacha.",
                  [[{"text": "Hammaga yuborish", "callback_data": f"adm:rpdf:{y}"}]])
    elif v == "go":
        log.info("Sarxisob PDF: yuborish boshlandi")
        c = await recap_pdf_run(y)
        await db.set_setting(k, "done")
        log.info("Sarxisob PDF tugadi: %s", c)
        await say(f"✅ Sarxisob PDF: yuborildi {c['sent']}, bloklagan {c['blocked']}, o'tkazildi {c['skip']} (ulangan hisobida {y}-yil savdosi topilmadi yoki {y}-yildan keyin kelgan), "
                  f"xato {c['fail']}, Dip Funded javob bermadi {c['later']}.")


async def recap_pdf_loop(_app=None):
    import recap
    from datetime import datetime, timezone

    async def go():
        await asyncio.sleep(120)
        while True:
            try:
                y = recap.season(datetime.now(timezone.utc))
                if y and y < datetime.now(timezone.utc).year:      # yil tugagach
                    await _recap_pdf_step(y)
            except Exception:
                log.warning("Sarxisob PDF tsikli xato", exc_info=True)
            await asyncio.sleep(20)
    _CEX_BG.add(asyncio.get_running_loop().create_task(go()))


def _recap_base(request) -> str:
    return _SITE if os.getenv("STAGING") != "1" else f"https://{request.host}"


async def api_recap(request):
    """op: get — rolik ma'lumoti va matnlar; share — ochiq havola yaratiladi/yangilanadi (shungacha hech narsa ochiq emas)."""
    import hashlib
    import hmac
    import recap
    from datetime import datetime, timezone
    body, uid = await _body(request)
    lang = body.get("lang") if body.get("lang") in recap.LI else "uz"
    now = datetime.now(timezone.utc)
    y = recap.season(now)
    if y is None:
        return web.json_response({"ok": False, "msg": recap.tx("off", lang)}, headers=NO_CACHE)
    wid, ws = body.get("ws"), None
    if wid:                                                  # 712: guruh/kanal sarxisobi — faqat egasi (yoki admin) ochadi va e'lon qiladi
        try:
            ws = await db.get_workspace(int(wid))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest()
        if not _can(ws, uid) or ws["type"] != "group":
            raise web.HTTPForbidden()
    ck = (uid, ws["id"] if ws else 0)
    hit = _RECAP_C.get(ck)
    if not hit or time.monotonic() - hit[0] > 600 or hit[1]["y"] != y:
        if not _act_allowed(uid):
            raise web.HTTPTooManyRequests()
        if len(_RECAP_C) > 1000:
            _RECAP_C.clear()
        hit = _RECAP_C[ck] = (time.monotonic(), await (_recap_ws(ws, y) if ws else _recap_stats(uid, y)))
    st, op, ex = hit[1], body.get("op") or "get", body.get("ex")
    if ex and not ws:                                        # 717: bitta birja (yoki jurnal) sarxisobi
        st = st["all"].get(str(ex))
        if not st:                                           # ulanmagan yoki hozir olinmadi (Dip Funded)
            _RECAP_C.pop(ck, None)
            return web.json_response({"ok": False, "msg": recap.tx("err", lang)}, headers=NO_CACHE)
    key = "yr" + hmac.new(config.BOT_TOKEN.encode(), (f"recap:{y}:ws{ws['id']}" if ws else f"recap:{y}:{uid}" + (f":{st['key']}" if ex else "")).encode(), hashlib.sha256).hexdigest()[:18]
    url = f"{_recap_base(request)}/y/{key}"
    if op == "get":
        if not ws:                                           # 713: bir martalik katta ko'rsatish tugadi
            await db.set_setting(f"yrseen:{y}:{uid}", "1")
        return web.json_response(recap.payload(st, lang, url, now.year == y, recap.cards_only(now)), headers=NO_CACHE)
    if op != "share":
        raise web.HTTPBadRequest()
    p = recap.public(st, st["name"], lang, bool(body.get("money")))
    await db.chart_share_put(key, uid, "yr", None, None, json.dumps(p, ensure_ascii=False))
    return web.json_response({"ok": True, "url": url, "img": f"{url}.jpg?v={int(time.time())}"}, headers=NO_CACHE)


_RF_DIR = os.path.join(tempfile.gettempdir(), "tc_recap")
_RF_MAX = 120 * 1024 * 1024      # 709: 4K 60 fps ~70 MB
_RF_TOTAL = 2 * 1024 ** 3         # diskdagi jami — oshsa eng eskisi o'chiriladi
_RF_RL: dict = {}
_RF_PART = 3 * 1024 * 1024
_RF_DONE: dict = {}                # 720: yuklash raqami -> (vaqt, yakuniy vazifa)
_AAC_SEM = asyncio.Semaphore(2)


_SFX: dict = {}


def _ff(args: list, data: bytes) -> bytes:
    import subprocess
    import imageio_ffmpeg
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", *args], input=data, capture_output=True, timeout=30)
    if r.returncode or not r.stdout:
        raise RuntimeError(r.stderr.decode(errors="replace")[:200] or "bo'sh")
    return r.stdout


def recap_aac(length: float, cues: list) -> bytes:
    """719: rolik tovushi. cues: [boshlanish s, sprite'dagi joyi s, uzunlik s, dB, tezlik, chap/o'ng] (recap3d.js `P.cues`) → AAC (ADTS, 48 kHz stereo).
    Zanjir ilovadagi `bus` kabi: ostida past bas, ×2.1, kompressor."""
    import numpy as np
    sr = 48000
    if "a" not in _SFX:
        with open(os.path.join(_R3_DIR, "sfx.mp3"), "rb") as fh:
            raw = _ff(["-i", "-", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"], fh.read())
        _SFX["a"] = np.frombuffer(raw, np.float32).reshape(-1, 2)
    src, n = _SFX["a"], round(length * sr)
    t = np.arange(n) / sr
    out = np.repeat(sum(v * np.sin(2 * np.pi * h * t) for h, v in ((55, 1), (82.4, .5), (110.3, .25)))[:, None] * .014, 2, 1)
    for at, off, ln, g, r, p in cues:
        a, m = round(at * sr), int(ln / r * sr)
        m = min(m, n - a)
        x = off * sr + np.arange(max(0, m)) * r                 # qayta o'qish tezligi — ohang
        x = x[x < len(src) - 1]
        if not len(x):
            continue
        i = x.astype(int)
        w = src[i] + (src[i + 1] - src[i]) * (x - i)[:, None]
        w = w * (10 ** (g / 20) * np.minimum(1, np.arange(len(x)) / 288))[:, None]      # 6 ms kirish
        out[a:a + len(x)] += w * [1 - max(p, 0), 1 + min(p, 0)]
    return _ff(["-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-", "-af", "volume=2.1,acompressor=threshold=-9dB:ratio=12:attack=2:release=120:knee=4:makeup=2.1,alimiter=limit=0.95:level=0",
                "-c:a", "aac", "-b:a", "160k", "-f", "adts", "-"], out.astype(np.float32).tobytes())


async def api_recapaac(request):
    """719: {len, cues} → rolik tovushi (AAC). Telefon tovush kodlamaydi — iPhone'da video ovozsiz chiqardi."""
    import math
    from urllib.parse import unquote
    uid = _verify(unquote(request.headers.get("X-Init", "")))
    if uid is None:
        raise web.HTTPForbidden()
    try:
        d = await request.json()
        ln, cues = float(d["len"]), [[float(v) for v in q] for q in d["cues"]]
        ok = 1 <= ln <= 45 and len(cues) <= 200 and all(
            len(q) == 6 and all(map(math.isfinite, q)) and 0 <= q[0] < ln and 0 <= q[1] < 60 and 0 < q[2] <= 5 and -60 <= q[3] <= 12 and .25 <= q[4] <= 4 and -1 <= q[5] <= 1
            for q in cues)
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        raise web.HTTPBadRequest()
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    try:
        async with _AAC_SEM:
            out = await asyncio.to_thread(recap_aac, ln, cues)
    except Exception as e:
        log.warning("Sarxisob tovushi yasalmadi: %s: %s", type(e).__name__, e)
        raise web.HTTPServiceUnavailable()
    return web.Response(body=out, content_type="audio/aac", headers=NO_CACHE)


async def _recap_doc(uid: int, path: str, name: str) -> bool:
    """718: faylni bot chatiga hujjat qilib yuborish — Telegram siqmaydi va GIF qilmaydi (Bot API chegarasi 50 MB)."""
    import httpx
    if uid >= _EXT0 or os.path.getsize(path) > 49_000_000:
        return False
    try:
        with open(path, "rb") as fh:
            async with httpx.AsyncClient(timeout=180) as c:
                r = (await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendDocument",
                                  data={"chat_id": str(uid), "disable_content_type_detection": "true"},
                                  files={"document": (name, fh, "application/octet-stream")})).json()
        if not r.get("ok"):
            log.info("Sarxisob fayli yuborilmadi (%s): %s", uid, str(r.get("description"))[:120])
        return bool(r.get("ok"))
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Sarxisob fayli yuborilmadi (%s): %s", uid, type(e).__name__)
        return False


async def _recap_done(request, uid: int, tmp: str, n: int, send: bool, snd: str) -> dict:
    """Yuklangan fayl to'liq: turi tekshiriladi, nom oladi, so'ralsa bot chatiga yuboriladi."""
    import secrets
    import recap
    from datetime import datetime, timezone
    with open(tmp, "rb") as fh:
        head = fh.read(12)
    ext = "mp4" if head[4:8] == b"ftyp" else "jpg" if head[:3] == b"\xff\xd8\xff" else None
    if not ext or ext == "mp4" and recap.cards_only(datetime.now(timezone.utc)):
        os.remove(tmp)
        raise web.HTTPGone() if ext else web.HTTPBadRequest()
    name = f"{secrets.token_urlsafe(16)}.{ext}"
    path = os.path.join(_RF_DIR, name)
    os.replace(tmp, path)
    if ext == "mp4":
        log.info("Sarxisob videosi: %.1f MB, tovush=%s", n / 1e6, re.sub(r"[^a-z]", "", snd)[:8] or "?")
    sent = send and await _recap_doc(uid, path, f"trade-controller-recap.{ext}")
    return {"ok": True, "sent": sent, "url": f"{_recap_base(request)}/rf/{name}"}


async def api_recapfile(request):
    """Telegram ichida fayl faqat https havoladan saqlanadi: telefonda tayyorlangan video/rasm 1 soatga vaqtinchalik diskka yoziladi.
    720: bo'laklab (X-Up — yuklash raqami, X-Off — o'rni, X-Len — jami): javob {have} — nechta bayt bor; aloqa uzilsa shu joydan davom etadi.
    shortcut: bitta nusxa (replica) uchun, web ko'paytirilsa umumiy xotiraga o'tkazish."""
    from urllib.parse import unquote
    H = request.headers
    uid = _verify(unquote(H.get("X-Init", "")))
    if uid is None:
        raise web.HTTPForbidden()
    try:
        up, off, total = H["X-Up"], int(H["X-Off"]), int(H["X-Len"])
    except (KeyError, ValueError):
        raise web.HTTPBadRequest()
    if not re.fullmatch(r"[a-z0-9]{8,40}", up) or not 12 <= total or not 0 <= off < total:
        raise web.HTTPBadRequest()
    if total > _RF_MAX:
        raise web.HTTPRequestEntityTooLarge(max_size=_RF_MAX, actual_size=total)
    now, key = time.time(), f"{uid}_{up}"
    for k in [k for k, v in _RF_DONE.items() if now - v[0] > 3600]:
        del _RF_DONE[k]
    tmp = os.path.join(_RF_DIR, f"up_{key}")
    have = lambda: os.path.getsize(tmp) if os.path.exists(tmp) else 0
    if key not in _RF_DONE:
        if not have() and off == 0:                              # yangi yuklash
            hits = [x for x in _RF_RL.get(uid, []) if now - x < 3600]
            if len(hits) >= 12:
                raise web.HTTPTooManyRequests()
            _RF_RL[uid] = hits + [now]
            os.makedirs(_RF_DIR, exist_ok=True)
            left = _RF_TOTAL - total
            for f in sorted((x for x in os.scandir(_RF_DIR)), key=lambda x: -x.stat().st_mtime):      # yangisidan eskisiga: 1 soat va jami hajm chegarasi
                left -= f.stat().st_size
                if left < 0 or now - f.stat().st_mtime > 3600:
                    os.remove(f.path)
        part = bytearray()
        async for b in request.content.iter_chunked(262144):
            part += b
            if len(part) > _RF_PART or off + len(part) > total:
                raise web.HTTPRequestEntityTooLarge(max_size=_RF_PART, actual_size=len(part))
        if key not in _RF_DONE:
            if off == have() and part:                           # bo'lak to'liq kelgandagina yoziladi; takror kelgani tashlanadi
                with open(tmp, "ab") as fh:
                    fh.write(part)
            if have() < total:
                return web.json_response({"have": have()}, headers=NO_CACHE)
            _RF_DONE[key] = (now, asyncio.create_task(_recap_done(request, uid, tmp, total, H.get("X-Send") == "1", H.get("X-Snd", ""))))
    # oxirgi bo'lak: ish alohida vazifada — shu payt aloqa uzilsa ham fayl bir marta yuboriladi, qayta so'rov tayyor javobni oladi
    try:
        return web.json_response(await asyncio.shield(_RF_DONE[key][1]), headers=NO_CACHE)
    except web.HTTPException:
        _RF_DONE.pop(key, None)
        raise


async def recap_file(request):
    name = request.match_info["name"]
    f = os.path.join(_RF_DIR, name)
    if not os.path.isfile(f):
        raise web.HTTPNotFound()
    return web.FileResponse(f, headers={"Cache-Control": "private, no-store", "Content-Type": "video/mp4" if name.endswith("mp4") else "image/jpeg",
                                        "Content-Disposition": f'attachment; filename="trade-controller-recap{name[-4:]}"'})


_R3_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "recap3d")
_R3_T = {".js": "text/javascript", ".json": "application/json", ".woff2": "font/woff2", ".mp3": "audio/mpeg"}
_R3_C: dict = {}


async def recap_static(request):
    """3D rolik fayllari (three.js ~690 KB) — siqilgan nusxasi xotirada."""
    import gzip
    name = request.match_info["name"]
    f, t = os.path.join(_R3_DIR, name), _R3_T.get(os.path.splitext(name)[1])
    if not t or not os.path.isfile(f):
        raise web.HTTPNotFound()
    if name not in _R3_C:
        with open(f, "rb") as fh:
            raw = fh.read()
        _R3_C[name] = (raw, raw if t in ("font/woff2", "audio/mpeg") else gzip.compress(raw, 6))
    raw, gz = _R3_C[name]
    hdr = {"Cache-Control": "public, max-age=86400", "Vary": "Accept-Encoding"}
    if gz is not raw and "gzip" in request.headers.get("Accept-Encoding", ""):
        return web.Response(body=gz, content_type=t, headers={**hdr, "Content-Encoding": "gzip"})
    return web.Response(body=raw, content_type=t, headers=hdr)


async def _recap_row(request):
    r = await db.chart_share_get(request.match_info["key"])
    if not r or r["kind"] != "yr":
        raise web.HTTPNotFound()
    return r


async def recap_page(request):
    import recap
    from datetime import datetime, timezone
    r = await _recap_row(request)
    return web.Response(text=recap.page(json.loads(r["data"]), r["key"], int(r["at"].timestamp()), _recap_base(request),
                                        request.app.get("bot_username") or "", recap.cards_only(datetime.now(timezone.utc))), content_type="text/html",
                        headers={"Cache-Control": "public, max-age=60"})


async def recap_jpg(request):
    import recap
    r = await _recap_row(request)
    k = (r["key"], r["at"])
    if k not in _RECAP_IMG:
        if len(_RECAP_IMG) > 100:
            _RECAP_IMG.clear()
        _RECAP_IMG[k] = await asyncio.to_thread(recap.story, json.loads(r["data"]))
    return web.Response(body=_RECAP_IMG[k], content_type="image/jpeg", headers={"Cache-Control": "public, max-age=300"})


async def api_ntf(request):
    """352: birja / Dip Funded bildirishnomalarini yoqish/o'chirish."""
    body, uid = await _body(request)
    await db.set_setting(f"ntf_off:{uid}", "1" if body.get("off") else None)
    return web.json_response({"ok": True}, headers=NO_CACHE)


async def api_dfoff(request):
    """346: Dip Funded'ni ilovada uzish/ulash (Dip Funded akkaunti o'zgarmaydi — faqat
    bu ilovada ko'rinmaydi). Ulash: Telegram Dip Funded'ga ulangan bo'lsa darhol ko'rinadi."""
    body, uid = await _body(request)
    await db.set_setting(f"dfoff:{uid}", "1" if body.get("off") else None)
    return web.json_response({"ok": True}, headers=NO_CACHE)


async def _df_stats(uid: int, acc: int, per: str) -> dict:
    """346: Dip Funded statistikasi birjalar formatida (spot). Savdolarni bot oladi (kalit botda)."""
    from datetime import datetime, timezone
    if _df_direct():
        ok_, res_ = await dfapp.stats(uid, acc)
        a = {"status": "ok" if ok_ else "fail", "result": res_}
    else:
        aid = await db.app_action_add(uid, 0, "dfstats", float(acc), None)
        a = None
        for _ in range(60):
            await asyncio.sleep(0.5)
            a = await db.app_action_get(aid)
            if a and a["status"] in ("ok", "fail", "stale"):
                break
    try:
        d = json.loads((a or {})["result"] or "null") if a else None
    except (ValueError, KeyError, TypeError):
        d = None
    if not a or a["status"] != "ok" or not isinstance(d, dict):
        return {"supported": True, "err": (d or {}).get("code") if isinstance(d, dict) else "unavailable",
                "all": _cx_summary([]), "spot": _cx_summary([]), "fut": _cx_summary([])}
    now = int(time.time() * 1000)
    since = {"30d": now - 30 * 86_400_000, "90d": now - 90 * 86_400_000,
             "ytd": _year_start_ms(), "all": 0}[per]
    ev = []
    for x in d.get("trades") or []:
        try:
            tm = int(datetime.strptime(str(x["t"]), "%Y-%m-%d %H:%M:%S")
                     .replace(tzinfo=timezone.utc).timestamp() * 1000)
            ev.append({"sym": str(x.get("sym") or "") + "USDT", "t": tm, "pnl": float(x.get("pnl") or 0),
                       "mkt": "spot"})
        except (ValueError, KeyError, TypeError):
            continue
    first = min((e["t"] for e in ev), default=None)
    sp = _cx_summary([e for e in ev if e["t"] >= since])
    return {"supported": True, "per": per, "since": since, "all": sp, "spot": sp, "fut": _cx_summary([]),
            "first": first, "df": True, "starting": d.get("starting"),
            "sync": {"running": False, "at": now, "old": "done"}}


async def api_cexstats(request):
    """334: birja statistikasi — davr: 30d | 90d | ytd | all. Kerak bo'lsa fonda sinxronizatsiya."""
    import cex
    body, uid = await _body(request)
    ex = str(body.get("ex") or "")
    if ex not in cex.EXCHANGES and ex != "dipfunded":
        raise web.HTTPBadRequest()
    per = body.get("per") if body.get("per") in ("30d", "90d", "ytd", "all") else "ytd"
    if ex == "dipfunded":
        try:
            acc = int(body.get("acc"))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest()
        return web.json_response(await _df_stats(uid, acc, per), headers=NO_CACHE)
    row = next((r for r in await db.cex_list(uid) if r["exchange"] == ex), None)
    if row is None:
        raise web.HTTPNotFound()
    st = await db.cex_sync_get(uid, ex)
    now = int(time.time() * 1000)
    if (not st.get("synced_at") or now - int(st["synced_at"]) > _CX_SYNC_GAP * 1000
            or (bool(body.get("fresh")) and now - int(st["synced_at"]) > 60_000)) and (uid, ex) not in _CX_SYNC_RUN:
        t = asyncio.get_running_loop().create_task(_cx_sync(uid, ex, row))
        _CEX_BG.add(t)
        t.add_done_callback(_CEX_BG.discard)
    since = {"30d": now - 30 * 86_400_000, "90d": now - 90 * 86_400_000,
             "ytd": _year_start_ms(), "all": 0}[per]
    rows = await db.cex_tr_rows(uid, ex)
    res = _cx_stats(rows, since)
    asy = st.get("async") or {}
    res.update({"supported": True, "per": per, "since": since,
                "sync": {"running": (uid, ex) in _CX_SYNC_RUN, "at": st.get("synced_at"),
                         "old": asy.get("status") or ("done" if st.get("year_from") and st.get("year_from") >= st.get("cutoff", 0) else "none"),
                         "old_err": asy.get("err"), "year_from": st.get("year_from"), "cutoff": st.get("cutoff"),
                         "err": st.get("fut_err") or st.get("spot_err"), "depth": st.get("depth")}})
    return web.json_response(res, headers=NO_CACHE)


_DEPTH: dict = {}
_TRADE_ARGS = {"mkt", "sym", "side", "type", "price", "quote", "qty", "margin", "lev",
               "tp", "sl", "frac", "ps", "id", "algo", "session", "tif", "tok", "asset"}   # 370: aksiyalar


async def api_cextrade(request):
    """330: ilovadan savdo (hozircha Binance Spot + Futures). O'qish amallari
    (info/open) — jurnalsiz; o'zgartiruvchilar `cex_orders`ga yoziladi."""
    import cex
    body, uid = await _body(request)
    ex, op = str(body.get("ex") or ""), str(body.get("op") or "")
    a = body.get("a") or {}
    if ex == "dipfunded" and op == "depth":         # 346: Dip Funded narxlari MEXC'dan
        ex = "mexc"
    if (ex not in cex.TRADE_EX and not (op == "depth" and ex in cex.DEPTH_EX)) \
            or op not in cex.TRADE_OPS or not isinstance(a, dict) \
            or not set(a) <= _TRADE_ARGS or len(json.dumps(a)) > 1000:
        raise web.HTTPBadRequest()
    if op == "depth":
        # 339: order book — tez-tez so'raladi (3 s), umumiy amal limitiga kirmaydi; 1.5 s kesh
        ck = (ex, str(a.get("mkt")), str(a.get("sym")).upper())
        hit = _DEPTH.get(ck)
        if hit and time.monotonic() - hit[0] < 1.5:
            return web.json_response(hit[1], headers=NO_CACHE)
    elif not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    row = next((r for r in await db.cex_list(uid) if r["exchange"] == ex), None)
    if row is None and op != "depth":
        raise web.HTTPNotFound()
    write = op not in cex.TRADE_READ
    if write:                                       # 441: savdo qilindi — bildirishnoma kuzatuvi darhol tez rejimga
        import notify
        notify.DUE.pop((uid, ex), None)
    try:
        r = await _cx_call("trade", ex, _cex_keys(row) if row else {"key": "", "secret": "", "pass": ""},
                           {"op": op, "a": a})
        res = {"ok": True, "r": r}
    except cex.ApiErr as e:
        res = {"ok": False, "err": e.code, "msg": _cx_msg(e.text)}
    except Exception:
        log.warning("Savdo amali xato (%s %s)", ex, op, exc_info=True)
        res = {"ok": False, "err": "api"}
    if op == "depth" and res.get("ok"):
        if len(_DEPTH) > 500:
            _DEPTH.clear()
        _DEPTH[(ex, str(a.get("mkt")), str(a.get("sym")).upper())] = (time.monotonic(), res)
    if write:
        log.info("Savdo: %s %s uid=%s %s → %s", ex, op, uid, json.dumps(a)[:200],
                 "ok" if res["ok"] else f"{res.get('err')} {res.get('msg', '')}")
        try:
            await db.cex_order_log(uid, ex, op, a, res["ok"], res.get("r") if res["ok"] else res)
        except Exception:
            log.warning("Savdo jurnali yozilmadi", exc_info=True)
        _CEX_CACHE.pop((uid, ex), None)
        _CEX_TR.pop((uid, ex), None)
    return web.json_response(res, headers=NO_CACHE)


async def api_wtrade(request):
    """363: chat widjeti (bot → web, ichki): signalni ulangan birjada ochish. Kalitlar va relay shu
    servisda. `op=i` — bo'sh summa va narx; `op=o` — market order: bo'sh summaning pct%i
    (futures — marja, signal leveraji, SL va keyingi TP bilan; spot — USDT summasi)."""
    import hmac
    import cex
    import widgets
    if not hmac.compare_digest(request.headers.get("X-Internal", ""), widgets.internal_token()):
        raise web.HTTPForbidden()
    try:
        b = await request.json()
        uid, sid, ex, op = int(b["uid"]), int(b["sid"]), str(b["ex"]), str(b["op"])
        pct = int(b.get("pct") or 0)
    except Exception:
        raise web.HTTPBadRequest()
    mkt = "fut" if b.get("m") == "fut" else "spot"
    L = T.get(i18n.normalize(b.get("lang")), T["uz"])
    sig = await db.get_signal(sid)
    if not sig or sig["market"] not in ("crypto", "futures") or ex not in cex.TRADE_EX or op not in ("i", "o"):
        return web.json_response({"ok": False, "m": L.get("cx_e_api")})
    if mkt == "spot" and sig["side"] == "SHORT":
        mkt = "fut"
    row = next((r for r in await db.cex_list(uid) if r["exchange"] == ex), None)
    if row is None:
        return web.json_response({"ok": False, "m": L.get("cx_e_reconnect")})
    k = _cex_keys(row)
    sym = sig["symbol"]

    def _err(e):
        msg = L.get("cx_e_" + e.code) or L.get("cx_e_api")
        extra = _cx_msg(e.text)
        return web.json_response({"ok": False, "m": (msg + (": " + extra if extra else ""))[:250]})
    try:
        info = await _cx_call("trade", ex, k, {"op": "info", "a": {"mkt": mkt, "sym": sym}})
    except cex.ApiErr as e:
        return _err(e)
    av = float(((info or {}).get("avail") or {}).get("quote") or 0)
    px = (info or {}).get("price")
    base = {"ok": True, "av": round(av, 2), "px": px}
    if op == "i":
        return web.json_response(base)
    if pct not in (10, 25, 50, 100):
        raise web.HTTPBadRequest()
    if not ((info or {}).get("perm") or {}).get(mkt):
        return web.json_response({**base, "ok": False, "m": L.get("tr_noperm_fut" if mkt == "fut" else "tr_noperm_spot")})
    if not _act_allowed(uid):
        raise web.HTTPTooManyRequests()
    # 100% da komissiya/sirpanish uchun 2% zaxira — aks holda birja "mablag' yetmaydi" deydi
    amt = int(av * pct * (0.98 if pct == 100 else 1)) / 100
    if amt <= 0:
        return web.json_response({**base, "ok": False, "m": L.get("tr_need_amt")})
    tps = [float(x) for x in (sig["tps"] or [])]
    hit = int(sig["tp_hit"] or 0)
    tp = tps[min(hit, len(tps) - 1)] if tps and hit < len(tps) else None
    if mkt == "fut":
        a = {"sym": sym, "type": "market", "side": "long" if sig["side"] == "LONG" else "short",
             "lev": int(sig["leverage"] or (info or {}).get("lev") or 10), "margin": amt}
        if sig["sl"] is not None:
            a["sl"] = float(sig["sl"])
        if tp:
            a["tp"] = tp
        top = "fut_order"
    else:
        a, top = {"sym": sym, "type": "market", "side": "buy", "quote": amt}, "spot_order"
    try:
        r = await _cx_call("trade", ex, k, {"op": top, "a": a})
        res = {"ok": True, "r": r}
    except cex.ApiErr as e:
        res = {"ok": False, "err": e.code, "msg": _cx_msg(e.text)}
    log.info("Widjet savdosi: %s %s uid=%s sig=%s %s → %s", ex, top, uid, sid, json.dumps(a)[:200],
             "ok" if res["ok"] else f"{res.get('err')} {res.get('msg', '')}")
    try:
        await db.cex_order_log(uid, ex, top, {**a, "via": "widget", "sig": sid}, res["ok"], res.get("r") if res["ok"] else res)
    except Exception:
        log.warning("Savdo jurnali yozilmadi", exc_info=True)
    _CEX_CACHE.pop((uid, ex), None)
    _CEX_TR.pop((uid, ex), None)
    if not res["ok"]:
        return web.json_response({**base, "ok": False,
                                  "m": ((L.get("cx_e_" + res["err"]) or L.get("cx_e_api")) + (": " + res["msg"] if res.get("msg") else ""))[:250]})
    warn = "; ".join((r or {}).get("warn") or [])
    return web.json_response({**base, "m": "✅ " + L.get("tr_sent", "OK") + f" · ${amt:,.2f}" + (" · " + warn if warn else "")})


async def api_cexdel(request):
    import cex
    body, uid = await _body(request)
    ex = str(body.get("ex") or "")
    if ex not in cex.EXCHANGES:
        raise web.HTTPBadRequest()
    ok = await db.cex_del(uid, ex)
    _CEX_CACHE.pop((uid, ex), None)
    _CEX_REC.pop((uid, ex), None)
    _CEX_TR.pop((uid, ex), None)
    return web.json_response({"ok": ok}, headers=NO_CACHE)


_PAGE_C: dict = {}


async def app_page(request):
    # 252: bot nomi sahifaga yoziladi — Telegram tashqarisida (brauzer,
    # to'lov boti) ochilganda ham "Botni ochish" havolasi ishlasin.
    # 440: gzip (≈430 KB → ≈100 KB) + ETag: o'zgarmagan sahifa qayta yuklanmaydi (304), yangi versiyada ETag o'zgaradi.
    import gzip as _gz
    bot = request.app["bot_username"] or ""
    c = _PAGE_C.get(bot)
    if not c:
        raw = PAGE.replace("__BOT__", json.dumps(bot)).encode()
        c = _PAGE_C[bot] = (raw, _gz.compress(raw, 6), '"%s-%s"' % (PAGE_VER, _hl.sha1(bot.encode()).hexdigest()[:6]))
    hdr = {"Cache-Control": "no-cache", "ETag": c[2], "Vary": "Accept-Encoding"}
    if c[2] in request.headers.get("If-None-Match", ""):
        return web.Response(status=304, headers=hdr)
    if "gzip" in request.headers.get("Accept-Encoding", ""):
        return web.Response(body=c[1], content_type="text/html", charset="utf-8", headers={**hdr, "Content-Encoding": "gzip"})
    return web.Response(body=c[0], content_type="text/html", charset="utf-8", headers=hdr)


async def legal_page(request):
    """688: /privacy va /terms (uz/ru/en; ?lang=). Google kirish ilovasini nashr qilish uchun kerak."""
    import legal
    kind = request.path.strip("/")
    lang = request.query.get("lang") or ("ru" if "ru" in request.headers.get("Accept-Language", "")[:2] else
                                         "en" if request.headers.get("Accept-Language", "")[:2] == "en" else "uz")
    return web.Response(text=legal.render(kind, lang, request.app.get("bot_username") or ""), content_type="text/html",
                        headers={"Cache-Control": "public, max-age=600"})


async def api_ver(request):
    return web.json_response({"v": PAGE_VER}, headers=NO_CACHE)


def routes() -> list:
    return [
        web.get("/app", app_page),
        web.post("/api/app/recap", api_recap),
        web.post("/api/app/recapfile", api_recapfile),
        web.post("/api/app/recapaac", api_recapaac),
        web.get(r"/rf/{name:[A-Za-z0-9_-]{16,40}\.(?:mp4|jpg)}", recap_file),
        web.get(r"/r3/{name:[A-Za-z0-9_.-]+}", recap_static),
        web.get(r"/y/{key:yr[0-9a-f]{18}}", recap_page),
        web.get(r"/y/{key:yr[0-9a-f]{18}}.jpg", recap_jpg),
        web.get("/api/app/ver", api_ver),
        web.get("/invite.jpg", invite_jpg),
        web.get("/desktop", desktop_page),
        web.get("/site", landing_page),
        web.get("/privacy", legal_page),
        web.get("/terms", legal_page),
        web.get(r"/l/{name}.{ext:(webp|jpg|mp4)}", landing_file),
        web.get("/robots.txt", robots_txt),
        web.get("/sitemap.xml", sitemap_xml),
        web.get("/desk", desk_page),
        web.get("/upd.js", upd_js),
        web.post("/api/app/ev", api_ev),
        web.post("/api/app/msgs", api_msgs),
        web.get(r"/msgimg/{id:\d{1,12}}", msg_img),
        web.get(r"/voice/{name:(?:ev\.js|ev-(?:en-[fm1-6]|uz-[fm])\.mp3)}", voice_file),
        web.get(r"/dl/{k:(apk|exe|dmg)}", dl_file),
        web.get("/api/app/ver", api_app_ver),
        web.get("/web", web_entry),
        web.get("/manifest.webmanifest", pwa_manifest),
        web.get("/pwa/{name}.png", pwa_icon),
        web.post("/api/app/screener", api_screener),
        web.post("/api/app/econ", api_econ),
        web.post("/api/app/coins", api_coins),
        web.post("/api/app/footprint", api_footprint),
        web.post("/api/app/ppl", api_ppl),
        web.post("/api/app/heatmap", api_heatmap),
        web.post("/api/app/deltabars", api_deltabars),
        web.post("/api/app/tpo", api_tpo),
        web.post("/api/app/bubbles", api_bubbles),
        web.post("/api/app/liqmap", api_liqmap),
        web.post("/api/app/paper", api_paper),
        web.get("/desktop/icon.png", desktop_icon),
        web.get("/desktop/logo.png", desktop_logo),
        web.get("/lwc.js", lwc_js),
        web.get(r"/coins/{c:[a-z0-9]{1,12}}.svg", coin_svg),
        web.get(r"/coinx/{c:[a-z0-9]{1,15}}", coin_ext),
        web.get(r"/stkx/{s:[A-Za-z0-9.\-]{1,12}}", stock_logo),
        web.post("/api/app/me", api_me),
        web.post("/api/app/open", api_open),
        web.post("/api/app/act", api_act),
        web.post("/api/app/spark", api_spark),
        web.post("/api/app/candles", api_candles),
        web.post("/api/app/chartshot", api_chartshot),
        web.get("/blogo.png", bot_logo_png),
        web.post("/api/app/tickers", api_tickers),
        web.post("/api/app/wlsearch", api_wlsearch),
        web.post("/api/app/wllist", api_wllist),
        web.post("/api/app/stocks", api_stocks),
        web.get("/api/app/dwcat", api_dwcat),
        web.post("/api/app/xsyms", api_xsyms),
        web.post("/api/app/alerts", api_alerts),
        web.post("/api/app/wallalert", api_wallalert),
        web.post("/api/app/pro", api_pro),
        web.post("/api/app/oflive", api_oflive),
        web.post("/api/app/tns", api_tns),
        web.post("/api/app/oai", api_oai),
        web.post("/api/app/oaisub", api_oaisub),
        web.post("/api/app/chart", api_chart),
        web.post("/api/app/chartpub", api_chartpub),
        web.post("/api/app/desk", api_desk),
        web.post("/api/bpay/webhook", bpay_webhook),
        web.post("/auth/google/cb", auth_google_cb),
        web.post("/api/app/avatar", api_avatar),
        web.post("/api/app/orderflow", api_orderflow),
        web.post("/api/app/dfcandles", api_dfcandles),
        web.post("/api/app/pairs", api_pairs),
        web.post("/api/app/sighist", api_sighist),
        web.post("/api/app/top", api_top),
        web.post("/api/app/diptop", api_diptop),
        web.post("/api/app/diptasks", api_diptasks),
        web.post("/api/app/ideas", api_ideas),
        web.post("/api/app/idea", api_idea),
        web.post("/api/app/ideapost", api_ideapost),
        web.post("/api/app/idealike", api_idealike),
        web.post("/api/app/ideacmt", api_ideacmt),
        web.post("/api/app/ideadel", api_ideadel),
        web.get(r"/ii/{id:\d+}.jpg", idea_img),
        web.post("/api/app/wa", api_wa),
        web.post("/api/app/hstat", api_hstat),
        web.post("/api/app/period", api_period),
        web.post("/api/app/group", api_group),
        web.post("/api/app/tour", api_tour),
        web.post("/api/app/tspark", api_tspark),
        web.post("/api/app/cex", api_cex),
        web.post("/api/app/cexadd", api_cexadd),
        web.post("/api/app/cexdel", api_cexdel),
        web.post("/api/app/cexhist", api_cexhist),
        web.post("/api/app/cextrades", api_cextrades),
        web.post("/api/app/cextrade", api_cextrade),
        web.post("/api/internal/wtrade", api_wtrade),
        web.post("/api/app/cexstats", api_cexstats),
        web.post("/api/app/dfoff", api_dfoff),
        web.post("/api/app/ntf", api_ntf),
        web.post("/api/app/sig", api_sig),
    ]


T = {
    "uz": {
        "bot": "Bot", "open": "Ochiq signallar", "open_sub": "Jonli boshqaruv",
        "deposit": "Depozit", "spot": "Spot", "fut": "Futures", "stats": "Statistika",
        "stats_sub": "Natijalar", "tour": "Turnir", "tour_sub": "Oylik musobaqa",
        "df": "Dip Funded", "df_sub": "Prop hisoblar", "journals": "Jurnallarim", "lang": "Til", "back_bot": "Botga qaytish", "ui_lang": "Ilova tili",
        "top": "Top", "top_sub": "Reyting", "groups": "Guruhlar", "channels": "Kanallar",
        "top_empty": "Hozircha reytingda hech kim yo'q", "top_add_g": "Guruh ulash", "top_add_c": "Kanal ulash", "sig_w": "signal", "welcome": "Xush kelibsiz",
        "t_live": "Davom etmoqda", "t_soon": "Boshlanishiga", "t_df_sub": "Sovrinli turnir",
        "t_players": "qatnashchi", "t_place": "o'rin", "t_join": "Qatnashish", "t_board": "Reyting",
        "t_own": "TC turniri", "t_empty": "Hali qatnashchi yo'q",
        "not_public": "Sahifa ochiq emas", "subscribe": "Obuna bo'lish", "join": "Qo'shilish",
        "equity": "Dinamika", "position": "Pozitsiya",
        "hidden_note": "Juftliklar — faqat a'zolarga", "no_closed": "Hali yopilgan signal yo'q",
        "s_sig": "Signal", "s_wr": "Winrate", "s_net": "Natija", "s_r": "O'rtacha R", "s_liq": "Likvidatsiya",
        "months": "Oylar", "history": "Tarix", "open_s": "Ochiq",
        "tp_btn": "TP", "tps_title": "Maqsadlar (TP)", "tps_hint": "Bo'sh joy bilan: 110 120 130",
        "entry_btn": "Kirish", "entry_title": "Yangi kirish narxi", "tpsl_btn": "TP/SL qo'yish",
        "sl_l": "Stop (SL)", "add_btn": "Qo'shish", "add_title": "Pozitsiyaga qo'shish",
        "now": "Hozirgi narx", "lim": "Limit", "size_usd": "Summa, $", "size_x": "Hajm (1 = boshlang'ich)",
        "prices": "Limit narxlari (5 tagacha)", "lims": "Limitlar", "size_btn": "Summa", "cp_ch": "📢 Kanalga ham qo'shish", "cp_gr": "👥 Guruhga ham qo'shish", "cp_q": "#{id} «{name}» natijasiga ham qo'shilsinmi? U yerga ham post chiqadi.",
        "size_title": "Pozitsiya summasi",
        "join_setup": "Qo'shilish havolasi ulanmagan — botda ulash",
        "p_d": "Bugun", "p_w": "Hafta", "p_m": "Oy", "p_y": "Yil", "p_all": "Hammasi",
        "money": "Pul natija", "wl": "Foyda / zarar", "avg_wl": "O'rtacha foyda / zarar",
        "dep_title": "Depozit", "dep_spot": "Spot depozit", "dep_fut": "Futures depozit",
        "busy_l": "Pozitsiyalarda", "free_l": "Bo'sh", "dep_l": "Depozit", "new_val": "Yangi qiymat, $",
        "df_open": "Dip Funded botda ochildi", "df_site": "Saytni ochish", "df_acc": "Hisoblarim (botda)",
        "df_title": "Dip Funded", "df_txt": "Prop hisoblar: savdo, sotish va hisob holati botda. Turnir — Turnir bo'limida.",
        "df_buy": "Prop hisob olish", "df_accs": "Prop hisoblar", "df_none": "Hali prop hisob yo'q",
        "df_nolink": "Telegram Dip Funded akkauntiga ulanmagan", "df_link_btn": "Akkauntni ulash",
        "df_unav": "Dip Funded hozir javob bermayapti", "df_balance": "Balans",
        "df_free": "Bo'sh", "df_lim_note": "Dip Funded qoidasi: {s} uchun hisobning {p}% gacha (pozitsiya + ochiq limitlar bilan). 100% — shu chegaragacha.", "df_daily": "Kunlik limit", "df_maxdd": "Maks. zarar", "df_target": "Maqsad",
        "df_days": "Savdo kunlari", "df_pos": "Pozitsiyalar", "df_orders": "Limit buyruqlar",
        "df_term": "Savdo terminali", "df_avg": "O'rtacha narx", "df_market": "Market", "df_limit_p": "Limit narx", "df_lim_hi": "Sotib olish limiti joriy narxdan ({p}) past bo'lishi kerak", "df_sym_na": "Bu hisobda {s} bilan savdo qilib bo'lmaydi", "df_amount": "Summa, USDT", "df_sl_opt": "SL (ixtiyoriy)", "df_tp_opt": "TP (ixtiyoriy)", "df_qty": "Miqdor", "df_tpsl_hint": "Bo'sh qoldirilsa — olib tashlanadi", "df_pick": "Juftlikni tanlang", "df_pos1": "Pozitsiya", "df_mark": "Joriy narx", "df_value": "Qiymat", "df_no_pos": "Bu juftlikda pozitsiya yo'q — BUY bilan oching", "df_trades": "So'nggi savdolar", "pp_typed": "shu nom bilan", "pp_choose": "Juftlikni tanlang", "df_share": "Hisobdagi ulush", "df_equity2": "Equity", "nws_prep": "Ulashish tayyorlanmoqda…", "wallet": "Birja", "w_soon": "Tez orada", "w_sub": "Birja", "w_txt": "DIP, USDT va Dip Funded balanslaringiz bir joyda — bo'lim tayyorlanmoqda.", "df_inbot": "Botda boshqarish",
        "ns_title": "Yangi signal", "ns_btn": "Yangi signal", "ns_pair": "Juftlik (masalan BTC)",
        "ns_kind": "Turi", "ns_lev": "Leveraj", "ns_side": "Yo'nalish", "ns_entry_mode": "Kirish",
        "ns_market": "Bozor narxi", "ns_limit": "Limit", "ns_entry": "Kirish narxi", "ns_tf": "Taymfreym (grafik)", "term_hint": "Grafikni suring, ikki barmoq bilan kattalashtiring · narxlar ustida yuqoriga-pastga torting — vertikal masshtab (2 marta bosish — qaytarish) · chiziqni ⇕ yoki yorlig'idan bosib, so'ng surib saqlang", "lw_armed": "Chiziq tanlandi — endi surib qo'ying", "rp_p": "Replay boshlanadigan shamni bosing", "al_p": "Alert narxini grafikda bosing", "al_ok": "🔔 Alert qo'yildi — narx yetganda Telegram'ga xabar keladi", "al_max": "Alertlar ko'p (maks. 50)", "al_del": "Alert o'chirildi", "dr_p1": "Grafikda nuqtani bosing", "dr_p2": "Boshlanish nuqtasini bosib torting (yoki ikki nuqtani ketma-ket bosing)", "dr_tap2": "Endi ikkinchi nuqtani bosing", "dr_clr": "Barcha chizmalarni o'chirish uchun yana bosing", "ns_sl": "Stop (SL)",
        "ns_tps": "Maqsadlar (TP) — bo'sh joy bilan", "ns_amount": "Summa, $ (ixtiyoriy)",
        "ns_send": "Signal berish", "nsp_check": "Tekshirish", "nsp_title": "Signalni tekshiring", "nsp_edit": "Tahrirlash", "nsp_risk": "Risk", "ph_px": "joriy narxdan", "ns_where": "Qayerga",
        "ref_title": "Taklif qilish", "ref_sub": "Do'stlaringizni taklif qiling — DIP yig'ing", "ref_code": "Taklif kodingiz",
        "ref_link": "Shaxsiy havola", "ref_count": "Siz orqali kelganlar", "ref_copy": "Nusxa olish",
        "ref_share": "Ulashish", "ref_copied": "Nusxa olindi", "ref_pick": "O'z kodimni tanlash",
        "ref_need": "Yana {n} ta odam taklif qilsangiz, o'z kodingizni tanlay olasiz",
        "ref_new": "Yangi kod ({mn}–{mx} belgi)", "ref_share_txt": "Trade Controller — signallar natijasini kuzatish boti",
        "man_fill": "Juftlik, stop va TP ni to'ldiring",
        "pairs": "Juftliklar",
        "dip_out": "Tokenlarni chiqarish", "dip_out_lock": "{min} DIP dan ochiladi · yana {n} DIP", "dip_out_pend": "So'rov ko'rib chiqilmoqda: {n} DIP", "dip_to_df": "Dip Funded hisobiga", "dip_to_df_s": "Komissiyasiz · darhol o'tadi", "dip_to_usdt": "USDT qilib hamyonga", "dip_fee_s": "Komissiya {p}% ({n} DIP)", "dip_get": "Siz olasiz", "dip_net": "Tarmoq: faqat BEP20 (BNB Smart Chain)", "dip_addr": "USDT hamyon manzili", "dip_send": "So'rov yuborish", "dip_move": "O'tkazish", "dip_to_other": "Kimgadir o'tkazish", "dip_to_ph": "Dip Funded ID yoki @username", "dip_to_ask": "{name} ({id}) ga {n} DIP o'tkazilsinmi?", "dip_nouser": "Bunday foydalanuvchi topilmadi", "dip": "DIP", "dip_rank": "Reyting", "dip_rank_sub": "Eng ko'p DIP yig'ganlar", "dip_refs": "taklif", "dip_you": "Siz", "dip_empty": "Hali hech kim DIP yig'magan", "dip_invite": "Do'st taklif qilish", "earn_title": "DIP Earn", "earn_sub": "Vazifalarni bajaring — har biri uchun DIP oling. Obuna bot orqali tekshiriladi va 3, 7 kundan keyin qayta tekshiriladi: chiqib ketsangiz DIP qaytarib olinadi.", "earn_done": "Bajarildi", "earn_check": "Tekshirish", "earn_go": "Bajarish", "earn_people": "kishi", "earn_verified": "tekshiriladi", "earn_empty": "Hozircha vazifalar yo'q", "earn_apply_btn": "Hamkor bo'lish", "earn_apply_title": "Hamkor bo'lish", "earn_apply_sub": "Kanalingiz, guruhingiz yoki botingiz barcha foydalanuvchilarga DIP vazifasi sifatida ko'rinadi.", "earn_price": "Joylashtirish narxi", "earn_once": "1 oy", "earn_aud": "Auditoriya (jonli raqamlar)", "earn_a_users": "Foydalanuvchilar", "earn_a_m30": "30 kunda faol", "earn_a_d7": "7 kunda faol", "earn_a_d1": "Bugun faol", "earn_a_groups": "Signal guruhlari", "earn_a_dip": "DIP yig'uvchilar", "earn_f1": "Hammasi jonli auditoriya — botlar emas, Telegram'dagi haqiqiy treyderlar", "earn_f2": "DIP faqat obuna bo'lgandan keyin beriladi — bot har birini tekshiradi", "earn_f3": "Auditoriya: kripto va forex treyderlar, signal guruhlari egalari va a'zolari", "earn_f4": "Vazifa DIP bo'limida 1 oy davomida barcha foydalanuvchilarga ko'rinadi", "earn_k_channel": "Kanal", "earn_k_group": "Guruh", "earn_note": "Izoh yoki aloqa (ixtiyoriy)", "earn_send": "Ariza yuborish", "earn_need": "Manzilni kiriting", "earn_def_channel": "Kanalga obuna bo'ling va obunani saqlang", "earn_def_group": "Guruhga qo'shiling", "earn_def_bot": "Botni oching va /start bosing", "earn_def_link": "Saytga kiring va tanishib chiqing", "ugc_t": "Video uchun $ mukofot", "ugc_s": "Instagram yoki TikTok'da Trade Controller haqida video qiling — ko'rishlar uchun dollar oling", "ugc_views": "ko'rish", "ugc_send": "Video yuborish", "ugc_rules": "Shartlar", "ugc_r1": "Video Trade Controller haqida: ilova ekrani va funksiyalari ko'rinsin", "ugc_r2": "Tavsif yoki izohda bot havolasi bo'lsin", "ugc_r3": "Video o'z akkauntingizda va ochiq bo'lsin, kamida 30 kun o'chirilmasin", "ugc_r4": "Sotib olingan yoki soxta ko'rishlar — rad etiladi", "ugc_r5": "Bitta video eng yuqori bosqich summasini oladi: keyingi bosqichda faqat farqi qo'shiladi (100K → 1M: yana $900)", "ugc_r6": "Ko'rishlar oshsa «Qayta tekshirish»ni bosing (kuniga 1 marta). Admin qo'lda tekshiradi", "ugc_link": "Video havolasi", "ugc_pay": "To'lov: karta raqami yoki USDT (BEP20) manzili", "ugc_mine": "Mening videolarim", "ugc_pend": "Tekshirilmoqda", "ugc_no": "Rad etildi", "ugc_wait": "10K ga yetmagan", "ugc_re": "Qayta tekshirish", "ugc_paid": "to'landi", "ugc_owe": "to'lanadi", "t_rpnl": "Realized PnL", "t_margin": "Marja", "t_notional": "Pozitsiya hajmi", "t_qty": "Miqdor", "t_qty_u": "Miqdor (USDT)", "t_liq": "Likvidatsiya", "t_closed": "Yopilgan qism", "t_opened": "Ochilgan", "t_risk": "SL'da", "t_reward": "Keyingi TP'da", "t_rr": "R:R", "t_nosize": "Summa kiritilmagan — natija faqat % da. $ uchun «Hajm»ni kiriting", "t_total": "Jami natija", "t_tab_pos": "Pozitsiya", "t_tab_ord": "Buyurtmalar", "t_more": "Batafsil", "t_vol": "Hajm (USDT)", "t_entry_px": "Kirish narxi", "t_now": "Joriy narx", "t_pnl": "P&L (USDT)", "t_roi": "ROI", "t_no_ord": "Kutilayotgan buyurtma yo'q", "t_lim_add": "Limit (qo'shimcha kirish)", "t_entry_ord": "Limit kirish", "t_tab_hist": "Tarix", "t_created": "Signal yaratildi", "t_open_ev": "Pozitsiya ochildi", "t_no_hist": "Hozircha hodisa yo'q", "t_share": "Ulashish", "dip_bal": "DIP balans", "dip_per": "Har bir taklif uchun +{n} DIP", "dip_note": "1000 DIP = $10 · Dip Funded hisobiga yoki USDT qilib hamyonga chiqarish mumkin",
        "home": "Bosh", "signals": "Signallar", "profile": "Profil",
        "none": "Ochiq signal yo'q", "entry": "Kirish", "stop": "Stop", "price": "Narx",
        "be": "BE", "close": "Yopish", "cancel": "Bekor qilish", "newstop": "Yangi stop narxi",
        "confirm_close": "Pozitsiyani to'liq yopasizmi?", "confirm_cancel": "Limitni bekor qilasizmi?",
        "confirm_pc": "{p}% qismini yopasizmi?", "wait": "Bajarilmoqda…", "shot_err": "Rasm tayyorlanmadi, qayta urinib ko'ring",
        "nows": "Sizda hali jurnal yo'q. Botda /start bosing.",
        "personal": "Shaxsiy jurnal",
        "channel": "Kanal", "group": "Guruh", "slow": "Bot hozir band — birozdan keyin qayta urinib ko'ring.", "rc_share": "Ulashish", "rc_post": "Postni ochish",
        "pnl_total": "Ochiq natija", "open_n": "{n} ta ochiq",
        "invested": "Summa", "limit": "Limit",
        "save": "Saqlash", "spot_dep": "Spot depozit", "fut_dep": "Futures depozit",
        "best": "Eng yaxshi pozitsiya", "busy": "Band summa",
    },
    "ru": {
        "bot": "Бот", "open": "Открытые сигналы", "open_sub": "Живое управление",
        "deposit": "Депозит", "spot": "Спот", "fut": "Фьючерсы", "stats": "Статистика",
        "stats_sub": "Результаты", "tour": "Турнир", "tour_sub": "Ежемесячный конкурс",
        "df": "Dip Funded", "df_sub": "Проп-счета", "journals": "Мои журналы", "lang": "Язык", "back_bot": "Вернуться в бот", "ui_lang": "Язык приложения",
        "top": "Топ", "top_sub": "Рейтинг", "groups": "Группы", "channels": "Каналы",
        "top_empty": "В рейтинге пока никого", "top_add_g": "Подключить группу", "top_add_c": "Подключить канал", "sig_w": "сигн.", "welcome": "Добро пожаловать",
        "t_live": "Идёт", "t_soon": "До начала", "t_df_sub": "Турнир с призами",
        "t_players": "участн.", "t_place": "место", "t_join": "Участвовать", "t_board": "Рейтинг",
        "t_own": "Турнир TC", "t_empty": "Пока нет участников",
        "not_public": "Страница не открыта", "subscribe": "Подписаться", "join": "Вступить",
        "equity": "Динамика", "position": "Позиция",
        "hidden_note": "Пары — только участникам", "no_closed": "Пока нет закрытых сигналов",
        "s_sig": "Сигналы", "s_wr": "Винрейт", "s_net": "Итог", "s_r": "Средний R", "s_liq": "Ликвидации",
        "months": "Месяцы", "history": "История", "open_s": "Открытые",
        "tp_btn": "TP", "tps_title": "Цели (TP)", "tps_hint": "Через пробел: 110 120 130",
        "entry_btn": "Вход", "entry_title": "Новая цена входа", "tpsl_btn": "Поставить TP/SL",
        "sl_l": "Стоп (SL)", "add_btn": "Добавить", "add_title": "Добавить к позиции",
        "now": "По рынку", "lim": "Лимит", "size_usd": "Сумма, $", "size_x": "Объём (1 = исходный)",
        "prices": "Цены лимитов (до 5)", "lims": "Лимиты", "size_btn": "Сумма", "cp_ch": "📢 Добавить и в канал", "cp_gr": "👥 Добавить и в группу", "cp_q": "Добавить #{id} и в результаты «{name}»? Туда тоже уйдёт пост.",
        "size_title": "Сумма позиции",
        "join_setup": "Ссылка для вступления не подключена — подключить в боте",
        "p_d": "Сегодня", "p_w": "Неделя", "p_m": "Месяц", "p_y": "Год", "p_all": "Всё",
        "money": "Результат в $", "wl": "Прибыль / убыток", "avg_wl": "Средняя прибыль / убыток",
        "dep_title": "Депозит", "dep_spot": "Спот депозит", "dep_fut": "Фьючерс депозит",
        "busy_l": "В позициях", "free_l": "Свободно", "dep_l": "Депозит", "new_val": "Новое значение, $",
        "df_open": "Dip Funded открыт в боте", "df_site": "Открыть сайт", "df_acc": "Мои счета (в боте)",
        "df_title": "Dip Funded", "df_txt": "Проп-счета: торговля и состояние счёта в боте. Турнир — во вкладке Турнир.",
        "df_buy": "Купить проп-счёт", "df_accs": "Проп-счета", "df_none": "Пока нет проп-счетов",
        "df_nolink": "Telegram не привязан к Dip Funded", "df_link_btn": "Привязать аккаунт",
        "df_unav": "Dip Funded сейчас не отвечает", "df_balance": "Баланс",
        "df_free": "Свободно", "df_lim_note": "Правило Dip Funded: на {s} — до {p}% счёта (с позицией и открытыми лимитами). 100% — до этого лимита.", "df_daily": "Дневной лимит", "df_maxdd": "Макс. просадка", "df_target": "Цель",
        "df_days": "Торговые дни", "df_pos": "Позиции", "df_orders": "Лимитные ордера",
        "df_term": "Терминал", "df_avg": "Средняя цена", "df_market": "Рынок", "df_limit_p": "Лимит-цена", "df_lim_hi": "Лимит на покупку должен быть ниже текущей цены ({p})", "df_sym_na": "На этом счёте нельзя торговать {s}", "df_amount": "Сумма, USDT", "df_sl_opt": "SL (необяз.)", "df_tp_opt": "TP (необяз.)", "df_qty": "Количество", "df_tpsl_hint": "Пустое поле — удалить", "df_pick": "Выберите пару", "df_pos1": "Позиция", "df_mark": "Текущая цена", "df_value": "Стоимость", "df_no_pos": "По этой паре позиции нет — откройте через BUY", "df_trades": "Последние сделки", "pp_typed": "как введено", "pp_choose": "Выберите пару", "df_share": "Доля счёта", "df_equity2": "Equity", "nws_prep": "Готовим к отправке…", "wallet": "Биржа", "w_soon": "Скоро", "w_sub": "Биржа", "w_txt": "DIP, USDT и балансы Dip Funded в одном месте — раздел готовится.", "df_inbot": "Управлять в боте",
        "ns_title": "Новый сигнал", "ns_btn": "Новый сигнал", "ns_pair": "Пара (например BTC)",
        "ns_kind": "Тип", "ns_lev": "Плечо", "ns_side": "Направление", "ns_entry_mode": "Вход",
        "ns_market": "По рынку", "ns_limit": "Лимит", "ns_entry": "Цена входа", "ns_tf": "Таймфрейм (график)", "term_hint": "Двигайте график, масштаб — двумя пальцами · по ценам вверх-вниз — вертикальный масштаб (двойное нажатие — сброс) · линию — нажмите ⇕ или ярлык, затем перетащите и сохраните", "lw_armed": "Линия выбрана — теперь перетащите", "rp_p": "Нажмите свечу, с которой начать Replay", "al_p": "Нажмите цену алерта на графике", "al_ok": "🔔 Алерт установлен — придёт сообщение в Telegram", "al_max": "Слишком много алертов (макс. 50)", "al_del": "Алерт удалён", "dr_p1": "Нажмите точку на графике", "dr_p2": "Нажмите и потяните от начальной точки (или нажмите две точки подряд)", "dr_tap2": "Теперь нажмите вторую точку", "dr_clr": "Нажмите ещё раз, чтобы удалить все рисунки", "ns_sl": "Стоп (SL)",
        "ns_tps": "Цели (TP) — через пробел", "ns_amount": "Сумма, $ (необязательно)",
        "ns_send": "Отправить сигнал", "nsp_check": "Проверить", "nsp_title": "Проверьте сигнал", "nsp_edit": "Изменить", "nsp_risk": "Риск", "ph_px": "от текущей цены", "ns_where": "Куда",
        "ref_title": "Пригласить", "ref_sub": "Приглашайте друзей — копите DIP", "ref_code": "Ваш код",
        "ref_link": "Личная ссылка", "ref_count": "Пришли по вашей ссылке", "ref_copy": "Копировать",
        "ref_share": "Поделиться", "ref_copied": "Скопировано", "ref_pick": "Выбрать свой код",
        "ref_need": "Пригласите ещё {n} — и сможете выбрать свой код",
        "ref_new": "Новый код ({mn}–{mx} символов)", "ref_share_txt": "Trade Controller — бот для учёта результатов сигналов",
        "man_fill": "Заполните пару, стоп и TP",
        "pairs": "Пары",
        "dip_out": "Вывести токены", "dip_out_lock": "Доступно от {min} DIP · ещё {n} DIP", "dip_out_pend": "Заявка рассматривается: {n} DIP", "dip_to_df": "На счёт Dip Funded", "dip_to_df_s": "Без комиссии · сразу", "dip_to_usdt": "В USDT на кошелёк", "dip_fee_s": "Комиссия {p}% ({n} DIP)", "dip_get": "Вы получите", "dip_net": "Сеть: только BEP20 (BNB Smart Chain)", "dip_addr": "Адрес USDT-кошелька", "dip_send": "Отправить заявку", "dip_move": "Перевести", "dip_to_other": "Перевести другому", "dip_to_ph": "ID Dip Funded или @username", "dip_to_ask": "Перевести {n} DIP пользователю {name} ({id})?", "dip_nouser": "Пользователь не найден", "dip": "DIP", "dip_rank": "Рейтинг", "dip_rank_sub": "Больше всего DIP", "dip_refs": "пригл.", "dip_you": "Вы", "dip_empty": "Пока никто не собрал DIP", "dip_invite": "Пригласить друга", "earn_title": "DIP Earn", "earn_sub": "Выполняйте задания — за каждое DIP. Подписка проверяется ботом и повторно через 3 и 7 дней: при отписке DIP списываются.", "earn_done": "Выполнено", "earn_check": "Проверить", "earn_go": "Выполнить", "earn_people": "чел.", "earn_verified": "с проверкой", "earn_empty": "Пока заданий нет", "earn_apply_btn": "Стать партнёром", "earn_apply_title": "Стать партнёром", "earn_apply_sub": "Ваш канал, группа или бот будет виден всем пользователям как DIP-задание.", "earn_price": "Цена размещения", "earn_once": "1 месяц", "earn_aud": "Аудитория (живые цифры)", "earn_a_users": "Пользователи", "earn_a_m30": "Активны 30 дн.", "earn_a_d7": "Активны 7 дн.", "earn_a_d1": "Активны сегодня", "earn_a_groups": "Сигнальные группы", "earn_a_dip": "Собирают DIP", "earn_f1": "Только живая аудитория — не боты, реальные трейдеры в Telegram", "earn_f2": "DIP даются только после подписки — бот проверяет каждого", "earn_f3": "Аудитория: крипто- и форекс-трейдеры, владельцы и участники сигнальных групп", "earn_f4": "Задание видно всем в разделе DIP в течение 1 месяца", "earn_k_channel": "Канал", "earn_k_group": "Группа", "earn_note": "Комментарий или контакт (необяз.)", "earn_send": "Отправить заявку", "earn_need": "Укажите адрес", "earn_def_channel": "Подпишитесь на канал и оставайтесь подписаны", "earn_def_group": "Вступите в группу", "earn_def_bot": "Откройте бота и нажмите /start", "earn_def_link": "Перейдите на сайт и ознакомьтесь", "ugc_t": "$ за видео", "ugc_s": "Снимите видео о Trade Controller в Instagram или TikTok — получайте доллары за просмотры", "ugc_views": "просм.", "ugc_send": "Отправить видео", "ugc_rules": "Условия", "ugc_r1": "Видео о Trade Controller: показан экран приложения и функции", "ugc_r2": "В описании или комментарии — ссылка на бота", "ugc_r3": "Видео на вашем аккаунте, открытое, не удалять минимум 30 дней", "ugc_r4": "Купленные или накрученные просмотры — отказ", "ugc_r5": "Одно видео получает сумму высшего порога: на следующем пороге доплачивается разница (100K → 1M: ещё $900)", "ugc_r6": "Просмотров стало больше — нажмите «Перепроверить» (раз в сутки). Проверяет админ", "ugc_link": "Ссылка на видео", "ugc_pay": "Выплата: номер карты или адрес USDT (BEP20)", "ugc_mine": "Мои видео", "ugc_pend": "На проверке", "ugc_no": "Отклонено", "ugc_wait": "Меньше 10K", "ugc_re": "Перепроверить", "ugc_paid": "выплачено", "ugc_owe": "к выплате", "t_rpnl": "Реализ. PnL", "t_margin": "Маржа", "t_notional": "Размер позиции", "t_qty": "Кол-во", "t_qty_u": "Кол-во (USDT)", "t_liq": "Ликвидация", "t_closed": "Закрыто", "t_opened": "Открыта", "t_risk": "На SL", "t_reward": "На след. TP", "t_rr": "R:R", "t_nosize": "Сумма не указана — результат только в %. Для $ укажите «Объём»", "t_total": "Итог", "t_tab_pos": "Позиция", "t_tab_ord": "Ордера", "t_more": "Подробнее", "t_vol": "Объём (USDT)", "t_entry_px": "Цена входа", "t_now": "Текущая цена", "t_pnl": "P&L (USDT)", "t_roi": "ROI", "t_no_ord": "Нет ожидающих ордеров", "t_lim_add": "Лимит (доп. вход)", "t_entry_ord": "Лимитный вход", "t_tab_hist": "История", "t_created": "Сигнал создан", "t_open_ev": "Позиция открыта", "t_no_hist": "Пока событий нет", "t_share": "Поделиться", "dip_bal": "Баланс DIP", "dip_per": "+{n} DIP за каждое приглашение", "dip_note": "1000 DIP = $10 · можно вывести на счёт Dip Funded или в USDT на кошелёк",
        "home": "Главная", "signals": "Сигналы", "profile": "Профиль",
        "none": "Нет открытых сигналов", "entry": "Вход", "stop": "Стоп", "price": "Цена",
        "be": "БУ", "close": "Закрыть", "cancel": "Отменить", "newstop": "Новая цена стопа",
        "confirm_close": "Закрыть позицию полностью?", "confirm_cancel": "Отменить лимит?",
        "confirm_pc": "Закрыть {p}%?", "wait": "Выполняется…", "shot_err": "Не удалось подготовить изображение",
        "nows": "У вас ещё нет журнала. Нажмите /start в боте.",
        "personal": "Личный журнал",
        "channel": "Канал", "group": "Группа", "slow": "Бот занят — попробуйте чуть позже.", "rc_share": "Поделиться", "rc_post": "Открыть пост",
        "pnl_total": "Открытый результат", "open_n": "{n} открыто",
        "invested": "Сумма", "limit": "Лимит",
        "save": "Сохранить", "spot_dep": "Спот депозит", "fut_dep": "Фьючерс депозит",
        "best": "Лучшая позиция", "busy": "В позициях",
    },
    "en": {
        "bot": "Bot", "open": "Open signals", "open_sub": "Live controls",
        "deposit": "Deposit", "spot": "Spot", "fut": "Futures", "stats": "Statistics",
        "stats_sub": "Results", "tour": "Tournament", "tour_sub": "Monthly contest",
        "df": "Dip Funded", "df_sub": "Prop accounts", "journals": "My journals", "lang": "Language", "back_bot": "Back to bot", "ui_lang": "App language",
        "top": "Top", "top_sub": "Ranking", "groups": "Groups", "channels": "Channels",
        "top_empty": "Nobody in the ranking yet", "top_add_g": "Connect group", "top_add_c": "Connect channel", "sig_w": "signals", "welcome": "Welcome",
        "t_live": "Live", "t_soon": "Starts in", "t_df_sub": "Prize tournament",
        "t_players": "players", "t_place": "place", "t_join": "Join", "t_board": "Leaderboard",
        "t_own": "TC tournament", "t_empty": "No players yet",
        "not_public": "Page is not public", "subscribe": "Subscribe", "join": "Join",
        "equity": "Equity", "position": "Position",
        "hidden_note": "Pairs — members only", "no_closed": "No closed signals yet",
        "s_sig": "Signals", "s_wr": "Winrate", "s_net": "Result", "s_r": "Avg R", "s_liq": "Liquidations",
        "months": "Months", "history": "History", "open_s": "Open",
        "tp_btn": "TP", "tps_title": "Targets (TP)", "tps_hint": "Space-separated: 110 120 130",
        "entry_btn": "Entry", "entry_title": "New entry price", "tpsl_btn": "Set TP/SL",
        "sl_l": "Stop (SL)", "add_btn": "Add", "add_title": "Add to position",
        "now": "Market", "lim": "Limit", "size_usd": "Size, $", "size_x": "Size (1 = initial)",
        "prices": "Limit prices (up to 5)", "lims": "Limits", "size_btn": "Size", "cp_ch": "📢 Add to the channel too", "cp_gr": "👥 Add to the group too", "cp_q": "Add #{id} to “{name}” results too? A post goes there as well.",
        "size_title": "Position size",
        "join_setup": "Join link not connected — set it in the bot",
        "p_d": "Today", "p_w": "Week", "p_m": "Month", "p_y": "Year", "p_all": "All",
        "money": "Result $", "wl": "Wins / losses", "avg_wl": "Avg win / loss",
        "dep_title": "Deposit", "dep_spot": "Spot deposit", "dep_fut": "Futures deposit",
        "busy_l": "In positions", "free_l": "Free", "dep_l": "Deposit", "new_val": "New value, $",
        "df_open": "Dip Funded opened in the bot", "df_site": "Open website", "df_acc": "My accounts (bot)",
        "df_title": "Dip Funded", "df_txt": "Prop accounts: trading and status in the bot. Tournament — in the Tournament tab.",
        "df_buy": "Get a prop account", "df_accs": "Prop accounts", "df_none": "No prop accounts yet",
        "df_nolink": "Telegram is not linked to Dip Funded", "df_link_btn": "Link account",
        "df_unav": "Dip Funded is not responding", "df_balance": "Balance",
        "df_free": "Free", "df_lim_note": "Dip Funded rule: {s} up to {p}% of equity (incl. position and open limits). 100% fills up to this cap.", "df_daily": "Daily limit", "df_maxdd": "Max loss", "df_target": "Target",
        "df_days": "Trading days", "df_pos": "Positions", "df_orders": "Limit orders",
        "df_term": "Trading terminal", "df_avg": "Avg price", "df_market": "Market", "df_limit_p": "Limit price", "df_lim_hi": "A buy limit must be below the current price ({p})", "df_sym_na": "{s} can't be traded on this account", "df_amount": "Amount, USDT", "df_sl_opt": "SL (optional)", "df_tp_opt": "TP (optional)", "df_qty": "Quantity", "df_tpsl_hint": "Leave empty to remove", "df_pick": "Choose a pair", "df_pos1": "Position", "df_mark": "Mark price", "df_value": "Value", "df_no_pos": "No position in this pair — open one with BUY", "df_trades": "Recent trades", "pp_typed": "as typed", "pp_choose": "Choose a pair", "df_share": "Share of account", "df_equity2": "Equity", "nws_prep": "Preparing to share…", "wallet": "Exchange", "w_soon": "Coming soon", "w_sub": "Exchange", "w_txt": "Your DIP, USDT and Dip Funded balances in one place — this section is on its way.", "df_inbot": "Manage in bot",
        "ns_title": "New signal", "ns_btn": "New signal", "ns_pair": "Pair (e.g. BTC)",
        "ns_kind": "Type", "ns_lev": "Leverage", "ns_side": "Direction", "ns_entry_mode": "Entry",
        "ns_market": "Market", "ns_limit": "Limit", "ns_entry": "Entry price", "ns_tf": "Timeframe (chart)", "term_hint": "Pan the chart, pinch to zoom · drag up/down on the prices for vertical scale (double-tap to reset) · tap ⇕ or a line label, then drag and save", "lw_armed": "Line selected — now drag it", "rp_p": "Tap the bar to start Replay from", "al_p": "Tap the alert price on the chart", "al_ok": "🔔 Alert set — you'll get a Telegram message", "al_max": "Too many alerts (max 50)", "al_del": "Alert deleted", "dr_p1": "Tap a point on the chart", "dr_p2": "Press and drag from the start point (or tap two points)", "dr_tap2": "Now tap the second point", "dr_clr": "Tap again to delete all drawings", "ns_sl": "Stop (SL)",
        "ns_tps": "Targets (TP) — space-separated", "ns_amount": "Size, $ (optional)",
        "ns_send": "Send signal", "nsp_check": "Review", "nsp_title": "Review the signal", "nsp_edit": "Edit", "nsp_risk": "Risk", "ph_px": "from current price", "ns_where": "Where",
        "ref_title": "Invite", "ref_sub": "Invite friends — earn DIP", "ref_code": "Your code",
        "ref_link": "Personal link", "ref_count": "Joined through you", "ref_copy": "Copy",
        "ref_share": "Share", "ref_copied": "Copied", "ref_pick": "Pick my own code",
        "ref_need": "Invite {n} more to pick your own code",
        "ref_new": "New code ({mn}–{mx} chars)", "ref_share_txt": "Trade Controller — signal results tracking bot",
        "man_fill": "Fill in pair, stop and TP",
        "pairs": "Pairs",
        "dip_out": "Withdraw tokens", "dip_out_lock": "Unlocks at {min} DIP · {n} DIP to go", "dip_out_pend": "Request under review: {n} DIP", "dip_to_df": "To Dip Funded account", "dip_to_df_s": "No fee · instant", "dip_to_usdt": "As USDT to a wallet", "dip_fee_s": "Fee {p}% ({n} DIP)", "dip_get": "You receive", "dip_net": "Network: BEP20 (BNB Smart Chain) only", "dip_addr": "USDT wallet address", "dip_send": "Send request", "dip_move": "Transfer", "dip_to_other": "Send to someone", "dip_to_ph": "Dip Funded ID or @username", "dip_to_ask": "Send {n} DIP to {name} ({id})?", "dip_nouser": "User not found", "dip": "DIP", "dip_rank": "Ranking", "dip_rank_sub": "Most DIP collected", "dip_refs": "invites", "dip_you": "You", "dip_empty": "No one has collected DIP yet", "dip_invite": "Invite a friend", "earn_title": "DIP Earn", "earn_sub": "Complete tasks — earn DIP for each. Subscriptions are checked by the bot and again after 3 and 7 days: leave and the DIP is taken back.", "earn_done": "Done", "earn_check": "Check", "earn_go": "Start", "earn_people": "people", "earn_verified": "verified", "earn_empty": "No tasks yet", "earn_apply_btn": "Become a partner", "earn_apply_title": "Become a partner", "earn_apply_sub": "Your channel, group or bot is shown to every user as a DIP task.", "earn_price": "Listing price", "earn_once": "1 month", "earn_aud": "Audience (live numbers)", "earn_a_users": "Users", "earn_a_m30": "Active 30d", "earn_a_d7": "Active 7d", "earn_a_d1": "Active today", "earn_a_groups": "Signal groups", "earn_a_dip": "DIP collectors", "earn_f1": "100% live audience — not bots, real traders on Telegram", "earn_f2": "DIP is given only after subscribing — the bot checks everyone", "earn_f3": "Audience: crypto & forex traders, signal group owners and members", "earn_f4": "The task is visible to everyone in the DIP section for 1 month", "earn_k_channel": "Channel", "earn_k_group": "Group", "earn_note": "Note or contact (optional)", "earn_send": "Send application", "earn_need": "Enter the address", "earn_def_channel": "Subscribe to the channel and stay subscribed", "earn_def_group": "Join the group", "earn_def_bot": "Open the bot and press /start", "earn_def_link": "Visit the website and explore it", "ugc_t": "$ for videos", "ugc_s": "Make a video about Trade Controller on Instagram or TikTok — earn dollars for views", "ugc_views": "views", "ugc_send": "Submit video", "ugc_rules": "Rules", "ugc_r1": "The video is about Trade Controller: show the app screen and features", "ugc_r2": "Put the bot link in the description or a comment", "ugc_r3": "Posted on your own public account, kept for at least 30 days", "ugc_r4": "Bought or fake views are rejected", "ugc_r5": "One video gets the amount of its highest tier: the next tier pays only the difference (100K → 1M: +$900)", "ugc_r6": "Views grew? Tap «Re-check» (once a day). An admin checks manually", "ugc_link": "Video link", "ugc_pay": "Payout: card number or USDT (BEP20) address", "ugc_mine": "My videos", "ugc_pend": "Under review", "ugc_no": "Rejected", "ugc_wait": "Below 10K", "ugc_re": "Re-check", "ugc_paid": "paid", "ugc_owe": "to pay", "t_rpnl": "Realized PnL", "t_margin": "Margin", "t_notional": "Position size", "t_qty": "Qty", "t_qty_u": "Qty (USDT)", "t_liq": "Liquidation", "t_closed": "Closed part", "t_opened": "Opened", "t_risk": "At SL", "t_reward": "At next TP", "t_rr": "R:R", "t_nosize": "No amount set — result in % only. Set «Size» for $", "t_total": "Total", "t_tab_pos": "Position", "t_tab_ord": "Orders", "t_more": "Details", "t_vol": "Size (USDT)", "t_entry_px": "Entry price", "t_now": "Last price", "t_pnl": "P&L (USDT)", "t_roi": "ROI", "t_no_ord": "No pending orders", "t_lim_add": "Limit (add entry)", "t_entry_ord": "Limit entry", "t_tab_hist": "History", "t_created": "Signal created", "t_open_ev": "Position opened", "t_no_hist": "No events yet", "t_share": "Share", "dip_bal": "DIP balance", "dip_per": "+{n} DIP per invite", "dip_note": "1000 DIP = $10 · withdraw to Dip Funded or as USDT to a wallet",
        "home": "Home", "signals": "Signals", "profile": "Profile",
        "none": "No open signals", "entry": "Entry", "stop": "Stop", "price": "Price",
        "be": "BE", "close": "Close", "cancel": "Cancel", "newstop": "New stop price",
        "confirm_close": "Close the whole position?", "confirm_cancel": "Cancel the limit order?",
        "confirm_pc": "Close {p}%?", "wait": "Working…", "shot_err": "Could not prepare the image",
        "nows": "No journal yet. Press /start in the bot.",
        "personal": "Personal journal",
        "channel": "Channel", "group": "Group", "slow": "Bot is busy — try again shortly.", "rc_share": "Share", "rc_post": "Open post",
        "pnl_total": "Open result", "open_n": "{n} open",
        "invested": "Size", "limit": "Limit",
        "save": "Save", "spot_dep": "Spot deposit", "fut_dep": "Futures deposit",
        "best": "Best position", "busy": "In positions",
    },
}


# 324: Wallet — birja hisoblari
T["uz"].update({
    "cx_trade_tab": "Savdo", "tv_price": "Narx (USDT)", "tv_mkt_price": "Bozor narxida", "tv_amount": "Miqdor ({b})", "tv_total": "Jami (USDT)", "tv_avbl": "Mavjud", "tv_max": "Maks.", "tv_orders": "Ochiq orderlar", "tv_pos": "Pozitsiyalar", "tv_hold": "Aktivlar", "tv_no_orders": "Ochiq order yo'q", "tv_filled": "bajarildi", "tv_price_s": "Narx", "tv_qty_s": "Miqdor", "tv_only_bn": "Bot ichidan savdo hozircha faqat Binance'da. Pozitsiyalar va aktivlar pastda ko'rinadi.",
    "cx_ok_conn": "Ulanish ishlayapti", "cx_checked": "Tekshirildi", "cx_perm": "Kalit ruxsatlari", "cx_p_read": "O'qish (balans, tarix)", "cx_recheck": "Tekshirish", "cx_open_ws": "Birjani ochish",
    "cx_st_depth": "{e} API orqali eng eski savdo: {d}. Undan oldingi tarixni birja API orqali bermaydi — yangi savdolar har soat saqlanib, yillik statistika to\'lib boradi.",
    "cx_tr_cnt": "{n} ta savdo", "cx_margin": "Marja",
    "cx_pos_open": "{n} ta ochiq", "cx_st_ytd": "Yil boshidan", "cx_acc": "Hisob", "cx_assets_n": "aktiv", "cx_no_pos": "Ochiq pozitsiya yo'q", "cx_ro": "Savdo o'chiq: API kalitda «{p}» ruxsati yo'q, shuning uchun TP/SL va orderlarni boshqarib bo'lmaydi.", "cx_ro_bn": "Binance'da API Management → kalitni tahrirlang → «Enable Futures»ni yoqing. Yoqilmasa — kalit fyuchers hisobi ochilishidan oldin yaratilgan: yangi kalit yaratib ulang. So'ng «Tekshirish».", "cx_drag": "TP, SL va limit chiziqlarini grafikda surib o'zgartiring. ✕ (ikki marta) — bekor qilish. «+ TP/SL» — yo'q bo'lsa qo'shish, «+ Limit» — yangi limit narxini grafikda tanlash.", "cx_per_ytd": "{y} yil boshidan", "cx_st_all": "Hammasi", "cx_st_net": "Sof natija", "cx_st_pf": "Profit factor", "cx_st_avg": "O'rtacha foyda / zarar", "cx_st_best": "Eng yaxshi savdo", "cx_st_worst": "Eng yomon savdo", "cx_st_months": "Oylar bo'yicha", "cx_st_syms": "Juftliklar bo'yicha", "cx_st_sync": "Savdo tarixi Binance'dan yuklanmoqda…", "cx_st_old_pending": "{y} yil boshidan to'liq futures tarixi Binance'dan yuklab olinmoqda — bir necha daqiqadan bir necha soatgacha. Hozircha so'nggi ~3 oy ko'rinadi.", "cx_st_old_fail": "{y} yil boshidagi eski futures tarixi olinmadi — so'nggi ~3 oy ko'rsatilmoqda. {e}", "cx_st_only": "Statistika hozircha faqat Binance uchun.", "cx_st_empty": "Bu davrda yopilgan savdo yo'q", "cx_st_synced": "Yangilangan", "cx_st_from": "tarix",
    "tr_trade": "savdo", "tr_enable": "Bot ichidan savdo qilish uchun Binance kalitida «Enable Spot & Margin Trading» va/yoki «Enable Futures» ruxsatini yoqing (pul yechish — yoqilmaydi), so'ng «Kalitni yangilash».", "tr_noperm_spot": "Kalitda Spot savdo ruxsati yo'q — Binance'da «Enable Spot & Margin Trading»ni yoqing.", "tr_noperm_fut": "Kalitda Futures ruxsati yo'q — Binance'da «Enable Futures»ni yoqing.", "tr_lev": "Leveraj", "cx_pmode": "Rejim", "tv_mexc_fut": "MEXC Futures buyurtma API'sini oddiy foydalanuvchilarga yopib qo'ygan — bu yerda faqat ko'rish. Spot savdo ishlaydi.", "tv_mexc_fut_s": "MEXC yopgan", "dw_order": "Buyurtma raqami", "dw_phone": "Buyurtmadagi telefon raqam", "earn_def_dw": "Delta Wear'dan kiyim xarid qiling", "sg_btn": "Birjamda ochish", "sg_where": "Qayerda ochamiz", "sg_margin": "Marja (USDT)", "sg_none": "Signal topilmadi", "sg_closed": "Bu signal allaqachon yopilgan.", "sg_nodest": "Ochish uchun savdo ruxsati bor Binance kaliti yoki Dip Funded hisobini ulang.", "sg_nodest_s": "SHORT signal uchun savdo ruxsati bor Binance Futures kaliti kerak.", "sg_spot_note": "Spot'da TP/SL qo'yilmaydi — xariddan keyin grafikda yoki Savdo ekranida boshqaring.", "ntf_title": "Bildirishnomalar", "ntf_sub": "Order bajarilsa, TP/SL ishlasa, Dip Funded limitiga yaqinlashsa — botdan xabar", "ntf_on": "Yoqilgan", "ntf_off": "O'chirilgan", "dfx_link_txt": "Dip Funded hisoblari Telegram orqali ulanadi: Dip Funded saytida Profil → Telegram'ni ulash. Ulangach shu yerga qaytib «Tekshirish»ni bosing.", "dfx_auto": "Telegram akkauntingiz orqali ulangan — kalit kerak emas", "dfx_site": "Saytni ochish", "dfx_accs": "Hisoblarim", "dfx_chart": "Grafik", "dfx_share": "Hisobdagi ulush", "dfx_off_q": "Dip Funded ilovadan uzilsinmi? Hisoblaringiz va savdolaringiz Dip Funded'da qoladi, istalgan vaqt qayta ulash mumkin.", "dfx_off_ok": "Dip Funded uzildi", "dfx_ro": "Prop hisoblar — savdo, grafik, statistika", "dfx_sell_note": "Sotish — bozor narxida, pozitsiyaning ulushi (25/50/75/100%).", "tv_book_err": "Order book yuklanmadi — bu juftlik birjada bo'lmasligi mumkin", "cx_x_again": "Tasdiqlash uchun ✕ ni yana bosing", "cx_nl_go": "Narx formaga qo'yildi — miqdorni kiriting", "cx_lim_ok": "Limit narxi o'zgartirildi", "cx_nl_next": "Davom etish", "cx_closepos": "pozitsiyani yopadi", "cx_drag_spot": "Limit chiziqlarini grafikda surib narxini o'zgartiring. «+ Limit» — yangi limit narxini grafikda tanlash.", "cx_lim_new": "Yangi limit narxi", "tr_margin": "Marja, USDT", "tr_qty": "Miqdor", "tr_size": "Pozitsiya", "tr_open": "Ochiq orderlar", "tr_need_amt": "Summani kiriting", "tr_confirm": "Real order yuboriladi. Tasdiqlaysizmi?", "tr_sent": "Order yuborildi", "dx_addr": "Hamyon manzili (0x…)", "dx_sub": "DEX · hamyon manzili orqali", "dx_agent": "API hamyon manzili (0x…)", "dx_agent_key": "API hamyon maxfiy kaliti", "dx_bad": "Manzil 0x bilan boshlanib, 42 belgidan iborat bo'lsin; Aster uchun API hamyon manzili va kaliti ham kerak", "dx_ro": "DEX hozircha kuzatish rejimida: balans, pozitsiyalar, order book. Ilova ichidan savdo — keyingi bosqichda (agent kaliti orqali).", "dx_how_hyperliquid": "Hyperliquid hamyoningiz manzilini kiriting — kalit kerak emas, ma'lumotlar ochiq o'qiladi (spot va perps balans, pozitsiyalar).", "dx_how_lighter": "Lighter'ga ulangan hamyon (L1) manzilini kiriting — kalit kerak emas, hisob ma'lumotlari ochiq o'qiladi.", "dx_how_aster": "Aster V3 o'qish uchun ham imzo talab qiladi. asterdex.com → API Wallet (Pro API) bo'limida yangi API hamyon (agent) yarating — pul yechish ruxsatini YOQMANG. Asosiy hamyon manzili, API hamyon manzili va uning maxfiy kalitini kiriting. Kalit shifrlangan holda saqlanadi.", "stk_tab": "Aksiya", "stk_qty": "Miqdor (dona)", "stk_frac": "kasr mumkin", "stk_ses": "Savdo sessiyasi", "stk_amt": "Summa (USDC)", "stk_tok": "Sotib olgach {t} (bStock) tokeniga aylantirish", "stk_note": "Binance Stocks — AQSh birjasidagi haqiqiy aksiya va ETF. Narxlar USD, to'lov spot hamyondagi USDC'dan. RTH — oddiy savdo soatlari (09:30–16:00 ET); Extended — undan oldin/keyin; 24H — tun bo'yi.", "stk_port": "Aksiya portfeli", "stk_none": "Hali aksiya xarid qilinmagan", "stk_pick": "Aksiya tanlash", "stk_mint_q": "{q} dona {s} aksiyasi bStock tokeniga aylantirilsinmi?", "stk_redeem_q": "{q} {s} tokeni haqiqiy aksiyaga qaytarilsinmi?", "stk_conv_ok": "So'rov yuborildi — bir necha daqiqada bajariladi", "stk_disc_t": "Aksiya savdosi shartlari", "stk_disc_s": "Binance'da AQSh aksiyalari bilan savdo qilish uchun bir martalik risk ogohlantirishini (disclaimer) qabul qilish kerak. Aksiyalar faqat ruxsat etilgan mamlakatlar foydalanuvchilariga ochiq.", "stk_disc_btn": "Shartlarni qabul qilish", "tr_cancel_q": "Orderni bekor qilasizmi?", "tr_cancelled": "Order bekor qilindi", "tr_close": "Yopish", "tr_close_txt": "Pozitsiyaning qancha qismi bozor narxida yopilsin?", "tr_close_q": "{s} pozitsiyasining {p}% bozor narxida yopiladi. Tasdiqlaysizmi?", "tr_closed": "Pozitsiya yopildi", "tr_tpsl_ok": "TP/SL saqlandi", "cx_e_noperm": "Kalitda bu savdo ruxsati yo'q", "cx_e_small": "Summa juda kichik (birja minimumidan kam)", "cx_e_nopos": "Bu juftlikda ochiq pozitsiya yo'q", "cx_e_noex": "Bu birjada savdo hozircha yo'q",
    "cx_trades": "Savdolar tarixi", "cx_tr_load": "Binance'dan yuklanmoqda — 10–20 soniya…", "cx_tr_only": "Savdolar tarixi hozircha faqat Binance uchun.", "cx_tr_n": "Savdolar", "cx_tr_fee": "Komissiya", "cx_tr_days": "oxirgi {n} kun", "cx_tr_none": "Savdolar topilmadi", "cx_tr_orders": "ta order", "cx_tr_spot_note": "hozirgi va oxirgi 30 kundagi coinlar bo'yicha", "cx_tr_refresh": "Yangilash",
    "cx_hist": "Balans tarixi", "cx_hist_empty": "Tarix to'planmoqda — balans har soat yozib boriladi", "cx_dn": "{n} kun",
    "loading": "Yuklanmoqda…", "cx_sub": "Birja hisoblaringiz bir joyda", "cx_total": "Umumiy balans",
    "cx_n": "ta birja", "cx_mine": "Ulangan birjalar", "cx_connect": "Birjani ulash", "cx_more": "Yana ulash",
    "cx_intro": "Birja hisobingizni ulang — balans, aktivlar va ochiq fyuchers pozitsiyalaringiz shu yerda ko'rinadi.",
    "cx_ro": "Faqat o'qish kaliti", "cx_link": "Ulash", "cx_pos_n": "pozitsiya", "cx_pos": "Ochiq pozitsiyalar",
    "cx_assets": "Spot aktivlar", "cx_entry": "Kirish", "cx_empty": "Hisobda aktiv yoki pozitsiya yo'q.",
    "cx_rekey": "Kalitni yangilash", "cx_del": "Uzish", "cx_del_q": "Birja hisobini uzasizmi? Kalit bazadan o'chiriladi.",
    "cx_deleted": "Hisob uzildi, kalit o'chirildi", "cx_upd": "Yangilanmoqda…",
    "cx_how": "Birjada yangi API kalit yarating. Faqat ko'rish uchun — «O'qish» (Read) ruxsati yetarli. Bot ichidan savdo uchun — «Spot & Margin Trading» va «Futures»ni ham yoqing. IP cheklovi: «Restrict access to trusted IPs» ni tanlab, pastdagi barcha IP'larni yozing (savdo ruxsati bo'lsa Binance buni talab qiladi). Binance'da kalit turi — «System generated». Pul yechish ruxsatini HECH QACHON yoqmang. Kalitlar shifrlangan holda saqlanadi.",
    "cx_fill": "Barcha maydonlarni to'ldiring", "cx_check": "Tekshirilmoqda…", "cx_ok": "Birja hisobi ulandi ✅",
    "cx_safe": "Bot pul yecha olmaydi — pul yechish ruxsati bor kalit qabul qilinmaydi. Savdo faqat siz tasdiqlagan orderlar bilan. Kalitlar shifrlangan, istalgan payt uzishingiz mumkin.",
    "cx_ips": "Kalitning IP ro'yxatiga qo'shing", "cx_ips_cp": "IP'lar nusxalandi", "cx_e_auth": "Birja kalitni qabul qilmadi. Tekshiring: kalitning IP ro'yxatida bizning barcha IP'lar bor (pastda), kalit turi «System generated» (HMAC), API Key va Secret to'liq nusxalangan", "cx_e_withdraw": "Bu kalitda pul yechish ruxsati bor — xavfsizlik uchun qabul qilinmaydi. Faqat o'qish kalitini yarating.",
    "cx_e_geo": "Birja server hududidan so'rovni blokladi — tez orada tuzatiladi", "cx_e_net": "Birja javob bermadi, keyinroq urinib ko'ring",
    "cx_e_api": "Birjadan ma'lumot olinmadi", "cx_e_bad": "Kalit formati noto'g'ri", "cx_e_reconnect": "Kalitni qayta ulang",
    "cx_e_rate": "Juda ko'p urinish — bir daqiqadan keyin", "cx_e_perm": "Kalitda o'qish ruxsati yo'q",
})
T["ru"].update({
    "cx_trade_tab": "Торговля", "tv_price": "Цена (USDT)", "tv_mkt_price": "По рынку", "tv_amount": "Кол-во ({b})", "tv_total": "Итого (USDT)", "tv_avbl": "Доступно", "tv_max": "Макс.", "tv_orders": "Открытые ордера", "tv_pos": "Позиции", "tv_hold": "Активы", "tv_no_orders": "Нет открытых ордеров", "tv_filled": "исполнено", "tv_price_s": "Цена", "tv_qty_s": "Кол-во", "tv_only_bn": "Торговля из бота пока только на Binance. Позиции и активы — ниже.",
    "cx_ok_conn": "Подключение работает", "cx_checked": "Проверено", "cx_perm": "Права ключа", "cx_p_read": "Чтение (баланс, история)", "cx_recheck": "Проверить", "cx_open_ws": "Открыть биржу",
    "cx_st_depth": "Самая ранняя сделка, доступная через API {e}: {d}. Более раннюю историю биржа по API не отдаёт — новые сделки сохраняются каждый час, и годовая статистика будет накапливаться.",
    "cx_tr_cnt": "сделок: {n}", "cx_margin": "Маржа",
    "cx_pos_open": "{n} открыто", "cx_st_ytd": "С начала года", "cx_acc": "Счёт", "cx_assets_n": "активов", "cx_no_pos": "Нет открытых позиций", "cx_ro": "Торговля выключена: у API-ключа нет права «{p}», поэтому управлять TP/SL и ордерами нельзя.", "cx_ro_bn": "В Binance: API Management → изменить ключ → включите «Enable Futures». Если не включается — ключ создан до открытия фьючерсного счёта: создайте новый ключ и подключите. Затем «Проверить».", "cx_drag": "Перетаскивайте линии TP, SL и лимитов на графике, ✕ (дважды) — отменить. «+ TP/SL» — добавить, если нет; «+ Limit» — выбрать цену нового лимита на графике.", "cx_per_ytd": "С начала {y}", "cx_st_all": "Всё", "cx_st_net": "Чистый результат", "cx_st_pf": "Profit factor", "cx_st_avg": "Средняя прибыль / убыток", "cx_st_best": "Лучшая сделка", "cx_st_worst": "Худшая сделка", "cx_st_months": "По месяцам", "cx_st_syms": "По парам", "cx_st_sync": "Загружаем историю сделок с Binance…", "cx_st_old_pending": "Полная история фьючерсов с начала {y} года загружается с Binance — от нескольких минут до нескольких часов. Пока показаны последние ~3 месяца.", "cx_st_old_fail": "Старую историю фьючерсов с начала {y} получить не удалось — показаны последние ~3 месяца. {e}", "cx_st_only": "Статистика пока только для Binance.", "cx_st_empty": "За этот период закрытых сделок нет", "cx_st_synced": "Обновлено", "cx_st_from": "история с",
    "tr_trade": "торговля", "tr_enable": "Чтобы торговать из бота, включите в ключе Binance «Enable Spot & Margin Trading» и/или «Enable Futures» (вывод — не включать), затем «Обновить ключ».", "tr_noperm_spot": "У ключа нет права Spot-торговли — включите «Enable Spot & Margin Trading» на Binance.", "tr_noperm_fut": "У ключа нет права Futures — включите «Enable Futures» на Binance.", "tr_lev": "Плечо", "cx_pmode": "Режим", "tv_mexc_fut": "MEXC закрыла API ордеров Futures для обычных пользователей — здесь только просмотр. Спот-торговля работает.", "tv_mexc_fut_s": "закрыто MEXC", "dw_order": "Номер заказа", "dw_phone": "Телефон из заказа", "earn_def_dw": "Купите одежду в Delta Wear", "sg_btn": "Открыть на бирже", "sg_where": "Где открыть", "sg_margin": "Маржа (USDT)", "sg_none": "Сигнал не найден", "sg_closed": "Этот сигнал уже закрыт.", "sg_nodest": "Подключите ключ Binance с правом торговли или счёт Dip Funded.", "sg_nodest_s": "Для SHORT-сигнала нужен ключ Binance Futures с правом торговли.", "sg_spot_note": "На споте TP/SL не ставятся — после покупки управляйте на графике или в экране «Торговля».", "ntf_title": "Уведомления", "ntf_sub": "Исполнение ордера, срабатывание TP/SL, приближение к лимиту Dip Funded — сообщение от бота", "ntf_on": "Включены", "ntf_off": "Выключены", "dfx_link_txt": "Счета Dip Funded подключаются через Telegram: на сайте Dip Funded Профиль → Подключить Telegram. Затем вернитесь сюда и нажмите «Проверить».", "dfx_auto": "Подключено через ваш Telegram — ключ не нужен", "dfx_site": "Открыть сайт", "dfx_accs": "Мои счета", "dfx_chart": "График", "dfx_share": "Доля счёта", "dfx_off_q": "Отключить Dip Funded в приложении? Счета и сделки останутся в Dip Funded, подключить снова можно в любой момент.", "dfx_off_ok": "Dip Funded отключён", "dfx_ro": "Проп-счета — торговля, график, статистика", "dfx_sell_note": "Продажа — по рынку, долей позиции (25/50/75/100%).", "tv_book_err": "Стакан не загрузился — возможно, этой пары нет на бирже", "cx_x_again": "Нажмите ✕ ещё раз для подтверждения", "cx_nl_go": "Цена подставлена в форму — укажите количество", "cx_lim_ok": "Цена лимита изменена", "cx_nl_next": "Продолжить", "cx_closepos": "закрывает позицию", "cx_drag_spot": "Перетаскивайте линии лимитов на графике, чтобы изменить цену. «+ Limit» — выбрать цену нового лимита на графике.", "cx_lim_new": "Новая цена лимита", "tr_margin": "Маржа, USDT", "tr_qty": "Количество", "tr_size": "Позиция", "tr_open": "Открытые ордера", "tr_need_amt": "Введите сумму", "tr_confirm": "Будет отправлен реальный ордер. Подтверждаете?", "tr_sent": "Ордер отправлен", "dx_addr": "Адрес кошелька (0x…)", "dx_sub": "DEX · по адресу кошелька", "dx_agent": "Адрес API-кошелька (0x…)", "dx_agent_key": "Приватный ключ API-кошелька", "dx_bad": "Адрес должен начинаться с 0x и содержать 42 символа; для Aster нужны также адрес и ключ API-кошелька", "dx_ro": "DEX пока в режиме просмотра: баланс, позиции, стакан. Торговля из приложения — на следующем этапе (через агент-ключ).", "dx_how_hyperliquid": "Введите адрес кошелька Hyperliquid — ключ не нужен, данные читаются открыто (спот и перпы, позиции).", "dx_how_lighter": "Введите адрес кошелька (L1), подключённого к Lighter — ключ не нужен, данные счёта открыты.", "dx_how_aster": "Aster V3 требует подпись даже для чтения. На asterdex.com → API Wallet (Pro API) создайте API-кошелёк (агент) БЕЗ права вывода. Введите адрес основного кошелька, адрес API-кошелька и его приватный ключ. Ключ хранится в зашифрованном виде.", "stk_tab": "Акции", "stk_qty": "Количество (шт.)", "stk_frac": "дробные", "stk_ses": "Торговая сессия", "stk_amt": "Сумма (USDC)", "stk_tok": "После покупки превратить в токен {t} (bStock)", "stk_note": "Binance Stocks — реальные акции и ETF с биржи США. Цены в USD, оплата из USDC спот-кошелька. RTH — основные часы (09:30–16:00 ET); Extended — до/после; 24H — ночная сессия.", "stk_port": "Портфель акций", "stk_none": "Акций пока нет", "stk_pick": "Выбор акции", "stk_mint_q": "Превратить {q} шт. {s} в токен bStock?", "stk_redeem_q": "Вернуть {q} токена {s} в реальную акцию?", "stk_conv_ok": "Запрос отправлен — выполнится в течение нескольких минут", "stk_disc_t": "Условия торговли акциями", "stk_disc_s": "Для торговли акциями США на Binance нужно один раз принять предупреждение о рисках (disclaimer). Доступно только пользователям из разрешённых стран.", "stk_disc_btn": "Принять условия", "tr_cancel_q": "Отменить ордер?", "tr_cancelled": "Ордер отменён", "tr_close": "Закрыть", "tr_close_txt": "Какую часть позиции закрыть по рынку?", "tr_close_q": "Будет закрыто {p}% позиции {s} по рынку. Подтверждаете?", "tr_closed": "Позиция закрыта", "tr_tpsl_ok": "TP/SL сохранены", "cx_e_noperm": "У ключа нет права на эту торговлю", "cx_e_small": "Сумма слишком мала (меньше минимума биржи)", "cx_e_nopos": "По этой паре нет открытой позиции", "cx_e_noex": "Торговля на этой бирже пока недоступна",
    "cx_trades": "История сделок", "cx_tr_load": "Загружаем с Binance — 10–20 секунд…", "cx_tr_only": "История сделок пока только для Binance.", "cx_tr_n": "Сделки", "cx_tr_fee": "Комиссия", "cx_tr_days": "за {n} дн", "cx_tr_none": "Сделок не найдено", "cx_tr_orders": "ордеров", "cx_tr_spot_note": "по текущим монетам и монетам за 30 дней", "cx_tr_refresh": "Обновить",
    "cx_hist": "История баланса", "cx_hist_empty": "История собирается — баланс записывается каждый час", "cx_dn": "{n} дн",
    "loading": "Загрузка…", "cx_sub": "Ваши биржевые счета в одном месте", "cx_total": "Общий баланс",
    "cx_n": "бирж", "cx_mine": "Подключённые биржи", "cx_connect": "Подключить биржу", "cx_more": "Подключить ещё",
    "cx_intro": "Подключите биржевой счёт — баланс, активы и открытые фьючерсные позиции будут видны здесь.",
    "cx_ro": "Ключ только для чтения", "cx_link": "Подключить", "cx_pos_n": "поз.", "cx_pos": "Открытые позиции",
    "cx_assets": "Спот-активы", "cx_entry": "Вход", "cx_empty": "На счёте нет активов и позиций.",
    "cx_rekey": "Обновить ключ", "cx_del": "Отключить", "cx_del_q": "Отключить биржевой счёт? Ключ будет удалён.",
    "cx_deleted": "Счёт отключён, ключ удалён", "cx_upd": "Обновляем…",
    "cx_how": "Создайте на бирже новый API-ключ. Для просмотра достаточно права «Чтение» (Read). Для торговли из бота включите также «Spot & Margin Trading» и «Futures». Ограничение по IP: выберите «Restrict access to trusted IPs» и впишите все IP ниже (при праве торговли Binance этого требует). На Binance тип ключа — «System generated». НИКОГДА не включайте вывод средств. Ключи хранятся в зашифрованном виде.",
    "cx_fill": "Заполните все поля", "cx_check": "Проверяем…", "cx_ok": "Биржевой счёт подключён ✅",
    "cx_safe": "Бот только читает баланс и позиции — не торгует и не может выводить средства. Ключи зашифрованы, отключить можно в любой момент.",
    "cx_ips": "Добавьте в список IP ключа", "cx_ips_cp": "IP скопированы", "cx_e_auth": "Биржа не приняла ключ. Проверьте: в списке IP ключа есть все наши IP (ниже), тип ключа «System generated» (HMAC), API Key и Secret скопированы полностью", "cx_e_withdraw": "У ключа есть право вывода — из соображений безопасности не принимается. Создайте ключ только для чтения.",
    "cx_e_geo": "Биржа блокирует регион сервера — скоро исправим", "cx_e_net": "Биржа не ответила, попробуйте позже",
    "cx_e_api": "Не удалось получить данные биржи", "cx_e_bad": "Неверный формат ключа", "cx_e_reconnect": "Подключите ключ заново",
    "cx_e_rate": "Слишком много попыток — через минуту", "cx_e_perm": "У ключа нет права чтения",
})
T["en"].update({
    "cx_trade_tab": "Trade", "tv_price": "Price (USDT)", "tv_mkt_price": "Market price", "tv_amount": "Amount ({b})", "tv_total": "Total (USDT)", "tv_avbl": "Avbl", "tv_max": "Max", "tv_orders": "Open orders", "tv_pos": "Positions", "tv_hold": "Holdings", "tv_no_orders": "No open orders", "tv_filled": "filled", "tv_price_s": "Price", "tv_qty_s": "Amount", "tv_only_bn": "In-bot trading is Binance-only for now. Positions and holdings are below.",
    "cx_ok_conn": "Connection works", "cx_checked": "Checked", "cx_perm": "Key permissions", "cx_p_read": "Read (balance, history)", "cx_recheck": "Check", "cx_open_ws": "Open exchange",
    "cx_st_depth": "Earliest trade available via the {e} API: {d}. The exchange does not provide older history via API — new trades are saved every hour, so the yearly stats will build up.",
    "cx_tr_cnt": "{n} trades", "cx_margin": "Margin",
    "cx_pos_open": "{n} open", "cx_st_ytd": "Year to date", "cx_acc": "Account", "cx_assets_n": "assets", "cx_no_pos": "No open positions", "cx_ro": "Trading is off: the API key lacks the «{p}» permission, so TP/SL and orders can't be managed.", "cx_ro_bn": "On Binance: API Management → edit the key → enable «Enable Futures». If it can't be enabled, the key was created before the futures account — create a new key and connect it. Then tap «Check».", "cx_drag": "Drag TP, SL and limit lines on the chart, ✕ (twice) cancels. «+ TP/SL» adds a missing one; «+ Limit» picks a new limit price on the chart.", "cx_per_ytd": "Since start of {y}", "cx_st_all": "All", "cx_st_net": "Net result", "cx_st_pf": "Profit factor", "cx_st_avg": "Avg win / loss", "cx_st_best": "Best trade", "cx_st_worst": "Worst trade", "cx_st_months": "By month", "cx_st_syms": "By pair", "cx_st_sync": "Loading trade history from Binance…", "cx_st_old_pending": "Full futures history since the start of {y} is being downloaded from Binance — from a few minutes to a few hours. The last ~3 months are shown meanwhile.", "cx_st_old_fail": "Older futures history since the start of {y} could not be fetched — showing the last ~3 months. {e}", "cx_st_only": "Statistics are available for Binance only for now.", "cx_st_empty": "No closed trades in this period", "cx_st_synced": "Updated", "cx_st_from": "history from",
    "tr_trade": "trade", "tr_enable": "To trade from the bot, enable «Enable Spot & Margin Trading» and/or «Enable Futures» on your Binance key (never withdrawals), then «Update key».", "tr_noperm_spot": "The key has no Spot trading permission — enable «Enable Spot & Margin Trading» on Binance.", "tr_noperm_fut": "The key has no Futures permission — enable «Enable Futures» on Binance.", "tr_lev": "Leverage", "cx_pmode": "Mode", "tv_mexc_fut": "MEXC has closed its Futures order API to regular users — view only here. Spot trading works.", "tv_mexc_fut_s": "closed by MEXC", "dw_order": "Order number", "dw_phone": "Phone used in the order", "earn_def_dw": "Buy clothing from Delta Wear", "sg_btn": "Open on my exchange", "sg_where": "Where to open", "sg_margin": "Margin (USDT)", "sg_none": "Signal not found", "sg_closed": "This signal is already closed.", "sg_nodest": "Connect a Binance key with trading permission or a Dip Funded account.", "sg_nodest_s": "A SHORT signal needs a Binance Futures key with trading permission.", "sg_spot_note": "Spot orders get no TP/SL — manage them on the chart or the Trade screen after buying.", "ntf_title": "Notifications", "ntf_sub": "Order filled, TP/SL hit, close to a Dip Funded limit — a message from the bot", "ntf_on": "On", "ntf_off": "Off", "dfx_link_txt": "Dip Funded accounts connect via Telegram: on the Dip Funded site go to Profile → Connect Telegram. Then come back and tap «Check».", "dfx_auto": "Connected via your Telegram — no key needed", "dfx_site": "Open website", "dfx_accs": "My accounts", "dfx_chart": "Chart", "dfx_share": "Share of account", "dfx_off_q": "Disconnect Dip Funded from the app? Your accounts and trades stay on Dip Funded; you can reconnect any time.", "dfx_off_ok": "Dip Funded disconnected", "dfx_ro": "Prop accounts — trading, chart, stats", "dfx_sell_note": "Sell — at market, as a share of the position (25/50/75/100%).", "tv_book_err": "Order book failed to load — this pair may not exist on the exchange", "cx_x_again": "Tap ✕ again to confirm", "cx_nl_go": "Price set in the form — enter the amount", "cx_lim_ok": "Limit price changed", "cx_nl_next": "Continue", "cx_closepos": "closes position", "cx_drag_spot": "Drag limit lines on the chart to change their price. «+ Limit» — pick a new limit price on the chart.", "cx_lim_new": "New limit price", "tr_margin": "Margin, USDT", "tr_qty": "Quantity", "tr_size": "Position", "tr_open": "Open orders", "tr_need_amt": "Enter an amount", "tr_confirm": "A real order will be sent. Confirm?", "tr_sent": "Order sent", "dx_addr": "Wallet address (0x…)", "dx_sub": "DEX · by wallet address", "dx_agent": "API wallet address (0x…)", "dx_agent_key": "API wallet private key", "dx_bad": "The address must start with 0x and be 42 characters; Aster also needs the API wallet address and key", "dx_ro": "DEX is view-only for now: balance, positions, order book. In-app trading comes in the next stage (via an agent key).", "dx_how_hyperliquid": "Enter your Hyperliquid wallet address — no key needed, data is public (spot and perps balances, positions).", "dx_how_lighter": "Enter the wallet (L1) address connected to Lighter — no key needed, account data is public.", "dx_how_aster": "Aster V3 requires a signature even for reading. On asterdex.com → API Wallet (Pro API) create an API wallet (agent) WITHOUT withdrawal permission. Enter your main wallet address, the API wallet address and its private key. The key is stored encrypted.", "stk_tab": "Stocks", "stk_qty": "Quantity (shares)", "stk_frac": "fractional", "stk_ses": "Trading session", "stk_amt": "Amount (USDC)", "stk_tok": "Convert to {t} token (bStock) after buying", "stk_note": "Binance Stocks — real US-listed stocks and ETFs. Prices in USD, paid from USDC in your spot wallet. RTH — regular hours (09:30–16:00 ET); Extended — pre/after-market; 24H — overnight.", "stk_port": "Stock portfolio", "stk_none": "No stocks bought yet", "stk_pick": "Choose a stock", "stk_mint_q": "Convert {q} {s} shares into a bStock token?", "stk_redeem_q": "Redeem {q} {s} tokens into real shares?", "stk_conv_ok": "Request sent — completes within a few minutes", "stk_disc_t": "Stock trading terms", "stk_disc_s": "To trade US stocks on Binance you must accept a one-time risk disclaimer. Available only to users in eligible countries.", "stk_disc_btn": "Accept terms", "tr_cancel_q": "Cancel this order?", "tr_cancelled": "Order cancelled", "tr_close": "Close", "tr_close_txt": "How much of the position to close at market?", "tr_close_q": "{p}% of the {s} position will be closed at market. Confirm?", "tr_closed": "Position closed", "tr_tpsl_ok": "TP/SL saved", "cx_e_noperm": "The key has no permission for this trade", "cx_e_small": "Amount too small (below exchange minimum)", "cx_e_nopos": "No open position in this pair", "cx_e_noex": "Trading on this exchange is not available yet",
    "cx_trades": "Trade history", "cx_tr_load": "Loading from Binance — 10–20 seconds…", "cx_tr_only": "Trade history is available for Binance only for now.", "cx_tr_n": "Trades", "cx_tr_fee": "Fees", "cx_tr_days": "last {n} days", "cx_tr_none": "No trades found", "cx_tr_orders": "orders", "cx_tr_spot_note": "for current coins and coins held in the last 30 days", "cx_tr_refresh": "Refresh",
    "cx_hist": "Balance history", "cx_hist_empty": "Collecting history — the balance is recorded every hour", "cx_dn": "{n}d",
    "loading": "Loading…", "cx_sub": "All your exchange accounts in one place", "cx_total": "Total balance",
    "cx_n": "exchanges", "cx_mine": "Connected exchanges", "cx_connect": "Connect an exchange", "cx_more": "Connect more",
    "cx_intro": "Connect your exchange account — balance, assets and open futures positions will show up here.",
    "cx_ro": "Read-only key", "cx_link": "Connect", "cx_pos_n": "positions", "cx_pos": "Open positions",
    "cx_assets": "Spot assets", "cx_entry": "Entry", "cx_empty": "No assets or positions on this account.",
    "cx_rekey": "Update key", "cx_del": "Disconnect", "cx_del_q": "Disconnect this exchange? The key will be deleted.",
    "cx_deleted": "Disconnected, key deleted", "cx_upd": "Refreshing…",
    "cx_how": "Create a new API key. Read permission is enough for viewing. To trade from the bot, also enable «Spot & Margin Trading» and «Futures». IP restriction: choose «Restrict access to trusted IPs» and enter all the IPs below (Binance requires this when trading is enabled). On Binance choose the «System generated» key type. NEVER enable withdrawals. Keys are stored encrypted.",
    "cx_fill": "Fill in all fields", "cx_check": "Checking…", "cx_ok": "Exchange connected ✅",
    "cx_safe": "The bot only reads balances and positions — it cannot trade or withdraw. Keys are encrypted and you can disconnect any time.",
    "cx_ips": "Add to the key's IP list", "cx_ips_cp": "IPs copied", "cx_e_auth": "The exchange rejected the key. Check: all our IPs (below) are in the key's IP list, key type is «System generated» (HMAC), API Key and Secret are copied in full", "cx_e_withdraw": "This key can withdraw funds — rejected for safety. Create a read-only key.",
    "cx_e_geo": "The exchange blocks the server region — fix coming soon", "cx_e_net": "The exchange did not respond, try later",
    "cx_e_api": "Could not load exchange data", "cx_e_bad": "Invalid key format", "cx_e_reconnect": "Please reconnect the key",
    "cx_e_rate": "Too many attempts — try in a minute", "cx_e_perm": "The key has no read permission",
})

# 240: sahifa alohida faylda (webapp.html) — JS'ni Python satri ichida
# ekranlash shart bo'lmasin. __T__ — tarjimalar.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "webapp.html"),
          encoding="utf-8") as _fh:
    PAGE = _fh.read().replace("__T__", json.dumps(T, ensure_ascii=False))
# 273: sahifa versiyasi — Telegram yig'ib qo'ygan (minimize) eski oynani
# qaytarganda ilova yangi versiya chiqqanini bilib, o'zini qayta yuklaydi.
import hashlib as _hl
PAGE_VER = _hl.sha1(PAGE.encode()).hexdigest()[:12]
PAGE = PAGE.replace("__VER__", PAGE_VER)
PAGE = PAGE.replace("__COINS__", json.dumps(COINS))
