"""531: avtomatik order flow tahlili (Pro) — zonalar va signallar.

Kirish (faqat ochiq ma'lumot):
  bars  — tanlangan TF shamlari: [(t, o, h, l, c, v, tb)], tb — taker buy hajmi (Binance) => delta = 2·tb − v (haqiqiy);
  subs  — kichikroq TF shamlari (hajm profili uchun: hajm sham diapazoniga teng taqsimlanadi — taxminiy);
  walls — order book devorlari [(narx, usd, "bid"|"ask")] (DOM yozuvidan);
  ev    — real vaqt voqealari (relay: aysberg "ice", absorbsiya "abs") — [{"k","t","p","sd","usd",...}].

Zonalar:
  poc / vah / val — kompozit hajm profili (oxirgi ~SIG_N shamdan oldingi qismi);
  lvn  — «ochiq joylar»: qiymat hududidagi past hajmli bo'shliqlar (narx tez o'tadi, qaytib to'ldirishi mumkin);
  hvn  — yuqori hajmli tugunlar;
  npoc — naked POC: sham POC'i, keyin narx tegmagan (magnit daraja);
  wall — katta limit orderlar (likvidlik);
  ice  — aysberg (real savdolar), absb/abss — absorbsiya.

Signal (har TF uchun, oxirgi SIG_N shamda): sham qo'llab-quvvatlash zonasiga tegsa (LONG) / qarshilikka tegsa (SHORT) va
tasdiq bo'lsa — absorbsiya (sham: kuchli teskari delta, narx teskari yopildi), delta burilishi, delta divergensiyasi
yoki o'sha paytdagi real aysberg/absorbsiya. Ball = zona og'irliklari + tasdiqlar; ball ≥ 3 — signal.
SL — zona chetidan 0.25·ATR tashqarida, TP1/TP2 — keyingi qarama-qarshi zonalar (yo'q bo'lsa 2R / 3R).
"""
from __future__ import annotations

import math

SIG_N = 24
ZW = {"poc": 1.5, "vah": 1.0, "val": 1.0, "hvn": 1.0, "lvn": 0.8, "npoc": 1.5, "wall": 1.5, "ice": 2.0, "absb": 1.0, "abss": 1.0}


def _nice(x: float) -> float:
    if not x > 0:
        return 1.0
    e = 10 ** math.floor(math.log10(x))
    for m in (1, 2, 2.5, 5, 10):
        if x <= m * e:
            return m * e
    return 10 * e


def _atr(bars: list, n: int = 14) -> float:
    tr = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i][2], bars[i][3], bars[i - 1][4]
        tr.append(max(h - l, abs(h - pc), abs(l - pc)))
    tr = tr[-n:]
    return sum(tr) / len(tr) if tr else 0.0


def profile(subs: list, step: float) -> dict:
    """Hajm profili: {bin: hajm} — sham hajmi uning [low, high] diapazoniga teng taqsimlanadi."""
    P: dict = {}
    for s in subs:
        lo, hi, v = s[3], s[2], s[5]
        a, b = int(lo // step), int(hi // step)
        n = b - a + 1
        if n <= 0 or v <= 0 or n > 2000:
            continue
        x = v / n
        for k in range(a, b + 1):
            P[k] = P.get(k, 0.0) + x
    return P


def _va(P: dict, pct: float = 0.7) -> tuple:
    ks = sorted(P)
    if not ks:
        return None, None, None
    poc = max(ks, key=lambda k: P[k])
    tot = sum(P.values())
    lo = hi = poc
    acc = P[poc]
    while acc < tot * pct and (lo > ks[0] or hi < ks[-1]):
        up = P.get(hi + 1, 0.0) if hi < ks[-1] else -1
        dn = P.get(lo - 1, 0.0) if lo > ks[0] else -1
        if up >= dn:
            hi += 1
            acc += max(up, 0)
        else:
            lo -= 1
            acc += max(dn, 0)
    return poc, lo, hi


def zones(bars: list, subs: list, walls: list, ev: list, cut_t: int | None = None) -> tuple[list, float]:
    """Zonalar (cut_t dan oldingi ma'lumotdan — signal tekshiruvida kelajakka qaralmasin). → (zonalar, qadam)."""
    if not bars:
        return [], 1.0
    px = bars[-1][4]
    hist = [b for b in bars if cut_t is None or b[0] < cut_t]
    sh = [s for s in subs if cut_t is None or s[0] < cut_t]
    if len(hist) < 20 or not sh:
        return [], 1.0
    rng = max(b[2] for b in hist) - min(b[3] for b in hist)
    step = _nice(max(rng / 120, px * 0.0002))
    P = profile(sh, step)
    Z: list = []
    poc, vl, vh = _va(P)
    if poc is None:
        return [], step
    Z.append({"k": "poc", "lo": poc * step, "hi": (poc + 1) * step})
    Z.append({"k": "vah", "lo": vh * step, "hi": (vh + 1) * step})
    Z.append({"k": "val", "lo": vl * step, "hi": (vl + 1) * step})
    # LVN («ochiq joylar») va HVN — qiymat hududi atrofida (±25% kengaytirib), silliqlangan profil bo'yicha
    span = max(1, vh - vl)
    a, b = vl - span // 4, vh + span // 4
    sm = {k: sum(P.get(k + d, 0.0) for d in (-1, 0, 1)) / 3 for k in range(a, b + 1)}
    vals = sorted(v for v in sm.values() if v > 0)
    if vals:
        med = vals[len(vals) // 2]
        run: list = []
        for k in range(a, b + 2):
            if k <= b and sm.get(k, 0) < med * 0.35:
                run.append(k)
            else:
                if 2 <= len(run) <= 10:
                    Z.append({"k": "lvn", "lo": run[0] * step, "hi": (run[-1] + 1) * step})
                run = []
        loc = [k for k in range(a + 2, b - 1) if sm.get(k, 0) >= med * 1.6 and sm[k] == max(sm.get(k + d, 0) for d in range(-2, 3))]
        for k in sorted(loc, key=lambda k: -sm[k])[:4]:
            if k != poc:
                Z.append({"k": "hvn", "lo": k * step, "hi": (k + 1) * step})
    # naked POC — har sham POC'i (o'sha sham ichidagi kichik shamlardan), keyingi shamlar tegmagan
    tf = (hist[1][0] - hist[0][0]) if len(hist) > 1 else 0
    by: dict = {}
    for s in sh:
        if tf:
            by.setdefault(s[0] - (s[0] - hist[0][0]) % tf, []).append(s)
    later_lo, later_hi = math.inf, -math.inf
    np_: list = []
    for bar in reversed(hist[-150:]):
        g = by.get(bar[0])
        if g:
            Pb = profile(g, step)
            if Pb:
                k = max(Pb, key=lambda q: Pb[q])
                p = (k + .5) * step
                if not (later_lo <= p <= later_hi) and bar[0] < hist[-1][0]:
                    np_.append({"k": "npoc", "lo": k * step, "hi": (k + 1) * step, "t": bar[0]})
        later_lo, later_hi = min(later_lo, bar[3]), max(later_hi, bar[2])
    np_.sort(key=lambda z: abs((z["lo"] + z["hi"]) / 2 - px))
    Z += np_[:4]
    lv = sorted((z for z in Z if z["k"] == "lvn"), key=lambda z: abs((z["lo"] + z["hi"]) / 2 - px))
    Z = [z for z in Z if z["k"] != "lvn"] + lv[:3]
    # likvidlik — devorlar
    for p, u, sd in walls[:8]:
        Z.append({"k": "wall", "lo": p - step / 2, "hi": p + step / 2, "usd": u, "side": sd})
    # real voqealar: aysberglar (oxirgi 24 soat), absorbsiya
    for e in ev:
        if cut_t is not None and e["t"] >= cut_t:
            continue
        if e["k"] == "ice":
            Z.append({"k": "ice", "lo": e["p"] - step / 2, "hi": e["p"] + step / 2, "usd": e.get("usd"), "side": e.get("sd"), "t": e["t"]})
    ic = sorted((z for z in Z if z["k"] == "ice"), key=lambda z: -(z.get("usd") or 0))[:4]
    Z = [z for z in Z if z["k"] != "ice"] + ic
    return Z, step


def _bar_absorption(bars: list, i: int, md: float) -> int:
    """+1 — xarid absorbsiyasi (kuchli sotuv, narx yuqorida yopildi), −1 — sotuv absorbsiyasi, 0 — yo'q."""
    t, o, h, l, c, v, tb = bars[i]
    d = 2 * tb - v
    r = max(h - l, 1e-12)
    if md <= 0 or abs(d) < 2.5 * md:
        return 0
    if d < 0 and (c - l) / r >= 0.55 and (min(o, c) - l) / r >= 0.35:
        return 1
    if d > 0 and (h - c) / r >= 0.55 and (h - max(o, c)) / r >= 0.35:
        return -1
    return 0


def _divergence(bars: list, i: int) -> int:
    """Swing (3 sham) bo'yicha: narx yangi past, kumulyativ delta yuqoriroq → +1; narx yangi yuqori, CVD pastroq → −1."""
    if i < 12:
        return 0
    cvd, acc = [], 0.0
    for b in bars[:i + 1]:
        acc += 2 * b[6] - b[5]
        cvd.append(acc)
    lows = [j for j in range(i - 30 if i > 30 else 2, i - 1) if bars[j][3] <= min(bars[k][3] for k in range(j - 2, j + 3) if k <= i)]
    highs = [j for j in range(i - 30 if i > 30 else 2, i - 1) if bars[j][2] >= max(bars[k][2] for k in range(j - 2, j + 3) if k <= i)]
    if lows and bars[i][3] < bars[lows[-1]][3] and cvd[i] > cvd[lows[-1]] and bars[i][4] > bars[i][1]:
        return 1
    if highs and bars[i][2] > bars[highs[-1]][2] and cvd[i] < cvd[highs[-1]] and bars[i][4] < bars[i][1]:
        return -1
    return 0


def signals(bars: list, subs: list, walls: list, ev: list, tf: str) -> tuple[list, list]:
    """→ (signallar, joriy zonalar). Signallar faqat oxirgi SIG_N shamda; zonalar signal oynasidan oldingi ma'lumotdan."""
    if len(bars) < SIG_N + 30:
        return [], zones(bars, subs, walls, ev)[0]
    cut = bars[-SIG_N][0]
    Z, step = zones(bars, subs, walls, ev, cut_t=cut)
    atr = _atr(bars[:-SIG_N]) or step
    dl = [abs(2 * b[6] - b[5]) for b in bars[-120:-SIG_N]]
    md = sorted(dl)[len(dl) // 2] if dl else 0
    tfms = bars[1][0] - bars[0][0]
    out: list = []
    for i in range(len(bars) - SIG_N, len(bars) - 1):           # oxirgi (yopilmagan) sham signal bermaydi
        t, o, h, l, c, v, tb = bars[i]
        d = 2 * tb - v
        pd = 2 * bars[i - 1][6] - bars[i - 1][5]
        ab = _bar_absorption(bars, i, md)
        dv = _divergence(bars, i)
        evb = [e for e in ev if t <= e["t"] < t + tfms]
        for side in (1, -1):
            touch = [z for z in Z if (side == 1 and z["lo"] - 0.1 * atr <= l <= z["hi"] + 0.1 * atr and c > z["lo"])
                     or (side == -1 and z["lo"] - 0.1 * atr <= h <= z["hi"] + 0.1 * atr and c < z["hi"])]
            if side == 1:
                touch = [z for z in touch if z["k"] != "wall" or z.get("side") != "ask"]
            else:
                touch = [z for z in touch if z["k"] != "wall" or z.get("side") != "bid"]
            if not touch:
                continue
            why = sorted({z["k"] for z in touch})
            sc = sum(ZW.get(k, 1) for k in why)
            conf = []
            if ab == side:
                conf.append("abs")
                sc += 1.5
            if dv == side:
                conf.append("div")
                sc += 1.5
            if (side == 1 and d > 0 > pd and c > o) or (side == -1 and d < 0 < pd and c < o):
                conf.append("flip")
                sc += 1.0
            for e in evb:
                if (e["sd"] == "bid") == (side == 1) and abs(e["p"] - (l if side == 1 else h)) <= atr:
                    conf.append("ice" if e["k"] == "ice" else "rabs")
                    sc += 2.0 if e["k"] == "ice" else 1.5
                    break
            if not conf or sc < 3:
                continue
            zlo = min(z["lo"] for z in touch)
            zhi = max(z["hi"] for z in touch)
            sl = (min(zlo, l) - 0.25 * atr) if side == 1 else (max(zhi, h) + 0.25 * atr)
            risk = abs(c - sl)
            if risk <= 0:
                continue
            opp = sorted((z for z in Z if (side == 1 and z["lo"] > c + 0.5 * risk) or (side == -1 and z["hi"] < c - 0.5 * risk)),
                         key=lambda z: abs((z["lo"] + z["hi"]) / 2 - c))
            tps = [((z["lo"] if side == 1 else z["hi"])) for z in opp[:2]]
            while len(tps) < 2:
                tps.append(c + side * risk * (2 if not tps else 3))
            out.append({"t": t, "tf": tf, "side": "long" if side == 1 else "short", "p": c, "sl": sl, "tp": tps[:2],
                        "score": round(sc, 1), "zones": why, "conf": conf, "rr": round(abs(tps[0] - c) / risk, 2)})
    # bir xil yo'nalishdagi ketma-ket signallardan faqat birinchisi (3 sham ichida)
    res: list = []
    for s in out:
        if res and res[-1]["side"] == s["side"] and s["t"] - res[-1]["t"] <= 3 * tfms:
            if s["score"] > res[-1]["score"] + 1:
                res[-1] = s
            continue
        res.append(s)
    Zc, _ = zones(bars, subs, walls, ev)
    return res, Zc


def bias(bars: list) -> str:
    """Taymfreym yo'nalishi: narx 20 shamlik VWAP ustida va CVD (20) o'sayotgan → bull; teskari → bear; aks holda — neutral."""
    if len(bars) < 22:
        return "neutral"
    w = bars[-20:]
    vw = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in w) / max(sum(b[5] for b in w), 1e-12)
    cvd = sum(2 * b[6] - b[5] for b in w)
    c = bars[-1][4]
    if c > vw and cvd > 0:
        return "bull"
    if c < vw and cvd < 0:
        return "bear"
    return "neutral"


# ===== 544: klaster darajalari va oldinga qaraydigan setup'lar =====
# Foydalanuvchi talabi: o'tib ketgan narxdagi signal emas — HOZIR va KELAJAKDA qayerda, qanday shart bilan kirish.
# Klasterlar relay'ning haqiqiy daqiqalik footprint'idan (har narxda sotuv/xarid): cpoc — real savdo hajmi tugunlari,
# dlt — daraja deltasi ekstremumlari (agressiv xarid/sotuv to'plangan narx), stk — stacked imbalans (≥3 ketma-ket
# diagonal ≥3× ustunlik; narx keyin qaytmagan — «himoyalangan» zona). Footprint bo'lmasa — kichik shamlardan taxmin (dlt).
ZW.update({"cpoc": 1.5, "dlt": 1.2, "stk": 1.5})


def _fp_bins(mins: list, st: float, step: float, t1: int | None = None) -> dict:
    F: dict = {}
    for m in mins:
        if t1 is not None and m[0] >= t1:
            continue
        b0, sl, by = m[1], m[2], m[3]
        for i in range(min(len(sl), len(by))):
            s_, b_ = sl[i], by[i]
            if not (s_ or b_):
                continue
            k = int((b0 + i + 0.5) * st // step)
            v = F.get(k)
            if v is None:
                v = F[k] = [0.0, 0.0]
            v[0] += s_
            v[1] += b_
    return F


def clusters(bars: list, mins: list, st: float, subs: list, step: float, px: float, atr: float) -> list:
    """→ klaster zonalari [{k: cpoc|dlt|stk, lo, hi, usd?, d?, side?, t?}] — joriy narxdan ±4 ATR ichida."""
    Z: list = []
    real = bool(mins and st)
    if real:
        F = _fp_bins(mins, st, step)
    else:
        F = {}
        for s in subs[-400:]:
            lo, hi, v, tb = s[3], s[2], s[5], s[6]
            a, b = int(lo // step), int(hi // step)
            n = b - a + 1
            if n <= 0 or n > 500 or v <= 0:
                continue
            for k in range(a, b + 1):
                x = F.setdefault(k, [0.0, 0.0])
                x[0] += (v - tb) / n
                x[1] += tb / n
    if not F or not atr:
        return Z
    near = lambda k: abs((k + 0.5) * step - px) <= 4 * atr
    vol = {k: v[0] + v[1] for k, v in F.items()}
    vs = sorted(vol.values())
    med = vs[len(vs) // 2]
    if real:
        loc = [k for k in vol if near(k) and vol[k] >= med * 2.5 and vol[k] == max(vol.get(k + d, 0.0) for d in range(-2, 3))]
        for k in sorted(loc, key=lambda k: -vol[k])[:4]:
            p = (k + 0.5) * step
            Z.append({"k": "cpoc", "lo": k * step, "hi": (k + 1) * step, "usd": round(vol[k] * p), "d": round((F[k][1] - F[k][0]) * p)})
    dl = {k: F[k][1] - F[k][0] for k in F}
    ad = sorted(abs(v) for v in dl.values())
    mdd = ad[len(ad) // 2] if ad else 0.0
    cand = [k for k in dl if near(k) and mdd > 0 and abs(dl[k]) >= 4 * mdd
            and abs(dl[k]) == max(abs(dl.get(k + d, 0.0)) for d in (-1, 0, 1))]
    for k in sorted(cand, key=lambda k: -abs(dl[k]))[:4]:
        p = (k + 0.5) * step
        Z.append({"k": "dlt", "lo": k * step, "hi": (k + 1) * step, "d": round(dl[k] * p)})
    if real and len(bars) > 2:
        tf = bars[1][0] - bars[0][0]
        g: dict = {}
        for m in mins:
            g.setdefault(m[0] - (m[0] - bars[0][0]) % tf, []).append(m)
        stacks = []
        for i, bar in enumerate(bars[-60:-1]):
            mm = g.get(bar[0])
            if not mm:
                continue
            Fb = _fp_bins(mm, st, step)
            ks = sorted(Fb)
            if len(ks) < 4:
                continue
            mv = sorted(Fb[k][0] + Fb[k][1] for k in ks)[len(ks) // 2]
            for sd in (1, -1):
                run: list = []
                for k in range(ks[0], ks[-1] + 2):
                    ok = False
                    if k in Fb:
                        num = Fb[k][1] if sd == 1 else Fb[k][0]
                        den = Fb.get(k - 1, [0.0, 0.0])[0] if sd == 1 else Fb.get(k + 1, [0.0, 0.0])[1]
                        ok = num >= 0.3 * mv and num >= 3 * den
                    if ok:
                        run.append(k)
                    else:
                        if len(run) >= 3:
                            stacks.append((bar[0], len(bars) - 60 + i if len(bars) > 60 else i, sd, run[0], run[-1]))
                        run = []
        for t, i, sd, a, b in stacks:
            lo, hi = a * step, (b + 1) * step
            later = bars[i + 1:-1]
            if sd == 1 and hi < px + atr and all(x[3] > hi for x in later):
                Z.append({"k": "stk", "lo": lo, "hi": hi, "side": "bid", "t": t})
            elif sd == -1 and lo > px - atr and all(x[2] < lo for x in later):
                Z.append({"k": "stk", "lo": lo, "hi": hi, "side": "ask", "t": t})
        sk = sorted((z for z in Z if z["k"] == "stk"), key=lambda z: abs((z["lo"] + z["hi"]) / 2 - px))
        Z = [z for z in Z if z["k"] != "stk"] + [z for z in sk if z["side"] == "bid"][:3] + [z for z in sk if z["side"] == "ask"][:3]
    return Z


def live(bars: list, ev: list) -> dict:
    """Hozirgi holat: joriy va oxirgi yopilgan sham deltasi (USD), 10 shamlik CVD, oxirgi soatdagi absorbsiya/aysberglar."""
    if len(bars) < 12:
        return {}
    px = bars[-1][4]
    dd = lambda b: (2 * b[6] - b[5]) * px
    t1 = bars[-1][0] - 3_600_000
    rec = [e for e in ev if e["t"] >= t1]
    return {"d0": round(dd(bars[-1])), "d1": round(dd(bars[-2])), "cvd": round(sum(dd(b) for b in bars[-10:])),
            "ab": sum(1 for e in rec if e["k"] == "abs" and e.get("sd") == "bid"), "as": sum(1 for e in rec if e["k"] == "abs" and e.get("sd") == "ask"),
            "ib": sum(1 for e in rec if e["k"] == "ice" and e.get("sd") == "bid"), "ia": sum(1 for e in rec if e["k"] == "ice" and e.get("sd") == "ask")}


def setups(bars: list, Z: list, ev: list, wmul: dict | None = None) -> list:
    """Oldinga qaraydigan savdo rejalari: joriy narxga yaqin (≤3 ATR) zonalar birlashtiriladi (konfluensiya), har biri —
    LONG (narx ostida) yoki SHORT (ustida): kirish (zona cheti yoki joriy narx), SL (zonadan 0.3 ATR tashqari), TP1/TP2
    (keyingi qarama-qarshi zonalar, yo'q bo'lsa 2R/3R). Holat: wait — narx zonagacha kelmagan; zone — narx zonada,
    tasdiq kutilmoqda; go — zonada + tasdiq (absorbsiya / delta burilishi / real absorbsiya yoki aysberg) — HOZIR kirish."""
    if len(bars) < 30 or not Z:
        return []
    px = bars[-1][4]
    atr = _atr(bars[:-1]) or px * 0.003
    dl = [abs(2 * b[6] - b[5]) for b in bars[-120:-1]]
    md = sorted(dl)[len(dl) // 2] if dl else 0.0
    tfms = bars[1][0] - bars[0][0]
    # tomon bo'yicha alohida guruhlar: bid aysberg/devor/stacked — doim qo'llab-quvvatlash (LONG), ask — qarshilik (SHORT);
    # tomonsiz zonalar narxga nisbatan joylashuvi bo'yicha (narx atrofidagilar ikkala tomonga ham)
    def _grp(side):
        G: list = []
        for z in sorted(Z, key=lambda z: z["lo"]):
            m = (z["lo"] + z["hi"]) / 2
            if abs(m - px) > 3 * atr:
                continue
            zs = z.get("side")
            if zs:
                if zs != ("bid" if side == 1 else "ask"):
                    continue
            elif (side == 1 and m > px + 0.15 * atr) or (side == -1 and m < px - 0.15 * atr):
                continue
            if G and z["lo"] <= G[-1]["hi"] + 0.25 * atr and z["hi"] - G[-1]["lo"] <= 1.2 * atr:
                G[-1]["hi"] = max(G[-1]["hi"], z["hi"])
                G[-1]["z"].append(z)
            else:
                G.append({"lo": z["lo"], "hi": z["hi"], "z": [z], "s": side})
        return G
    GS = {1: _grp(1), -1: _grp(-1)}
    i1, i0 = len(bars) - 2, len(bars) - 1
    d1, d2 = 2 * bars[i1][6] - bars[i1][5], 2 * bars[i1 - 1][6] - bars[i1 - 1][5]
    d0 = 2 * bars[i0][6] - bars[i0][5]
    lo2 = min(bars[i1][3], bars[i0][3])
    hi2 = max(bars[i1][2], bars[i0][2])
    rec = [e for e in ev if e["t"] >= bars[i1][0] - tfms]
    out: list = []
    for g in GS[1] + GS[-1]:
        lo, hi = g["lo"], g["hi"]
        side = g["s"]
        comp = g["z"]
        ks = sorted({z["k"] for z in comp})
        sc = sum(ZW.get(k, 1) * (wmul or {}).get(k, 1.0) for k in ks)      # 548: statistikadan moslashgan og'irlik
        if sc < 2.0:
            continue
        inside = lo - 0.15 * atr <= px <= hi + 0.15 * atr
        near = lo - 0.5 * atr <= px <= hi + 0.5 * atr          # narx zonadan uzoqlashgan bo'lsa — signal o'tib ketgan
        touched = near and ((lo2 <= hi + 0.1 * atr) if side == 1 else (hi2 >= lo - 0.1 * atr))
        entry = px if inside else (hi if side == 1 else lo)
        sl = lo - 0.3 * atr if side == 1 else hi + 0.3 * atr
        if (side == 1 and px < sl) or (side == -1 and px > sl):
            continue
        risk = abs(entry - sl)
        if risk <= 0:
            continue
        conf: list = []
        if touched:
            for i in (i1, i0):
                if _bar_absorption(bars, i, md) == side:
                    conf.append("abs")
                    break
            if (side == 1 and d1 > 0 > d2 and bars[i1][4] > bars[i1][1]) or (side == -1 and d1 < 0 < d2 and bars[i1][4] < bars[i1][1]):
                conf.append("flip")
            if md and ((side == 1 and d0 > 1.5 * md) or (side == -1 and d0 < -1.5 * md)):
                conf.append("dnow")
            for e in rec:
                if (e.get("sd") == "bid") == (side == 1) and lo - 0.3 * atr <= e["p"] <= hi + 0.3 * atr:
                    conf.append("ice" if e["k"] == "ice" else "rabs")
                    break
        opp = sorted((x for x in GS[-side] if (side == 1 and x["lo"] >= entry + risk) or (side == -1 and x["hi"] <= entry - risk)),
                     key=lambda x: abs((x["lo"] + x["hi"]) / 2 - entry))
        tps = [(x["lo"] if side == 1 else x["hi"]) for x in opp[:2]]
        while len(tps) < 2:
            tps.append(entry + side * risk * (2 if not tps else 3))
        st = "go" if touched and conf else "zone" if (inside or touched) else "wait"
        if abs(tps[0] - entry) / risk < 0.8:
            continue
        out.append({"side": "long" if side == 1 else "short", "lo": lo, "hi": hi, "e": entry, "sl": sl, "tp": tps[:2],
                    "rr": round(abs(tps[0] - entry) / risk, 2), "score": round(sc + 1.2 * len(conf), 1), "why": ks, "conf": conf,
                    "st": st, "dist": round((px - entry) / px * 100 * side, 2)})
    rank = {"go": 0, "zone": 1, "wait": 2}
    res: list = []
    for sd in ("long", "short"):
        c = sorted((s for s in out if s["side"] == sd), key=lambda s: (rank[s["st"]], abs(s["dist"]) - s["score"] * 0.15))
        res += c[:2]
    return res


def ice_active(ev: list, bars: list) -> list:
    """544: faqat hali «ushlab turgan» aysberglar — voqeadan keyin narx darajani 0.08% dan ortiq yorib o'tmagan."""
    if not bars:
        return []
    tf = (bars[1][0] - bars[0][0]) if len(bars) > 1 else 60_000
    out = []
    for e in ev:
        if e.get("k") != "ice":
            continue
        later = [b for b in bars if b[0] + tf > e["t"] + 60_000]
        p = e["p"]
        if e.get("sd") == "bid":
            ok = all(b[3] >= p * (1 - 0.0008) for b in later)
        else:
            ok = all(b[2] <= p * (1 + 0.0008) for b in later)
        if ok:
            out.append(e)
    return out



# ===== 548: kontekst filtrlari — OI, funding, long/short, likvidatsiyalar, katta TF, spoofing, book nomutanosibligi,
# delta charchashi. Har biri setup balliga +/− qo'shadi (ctx ro'yxatida sababi bilan); ball < 2 yoki katta TF qarshi va
# ball < 4 bo'lsa — setup tashlanadi. =====
def apply_ctx(stp: list, bars: list, ctx: dict) -> list:
    if not stp or len(bars) < 6:
        return stp
    out = []
    oi, ls, fu, lq = ctx.get("oi") or [], ctx.get("ls") or [], ctx.get("fund") or [], ctx.get("liq") or []
    H = ctx.get("htf") or {}
    for s in stp:
        side = 1 if s["side"] == "long" else -1
        adj: list = []
        # OI: zonaga yaqinlashish (oxirgi 3 sham) davomida OI kamaysa — pozitsiyalar yopilmoqda (qaytish ehtimoli),
        # o'ssa — teskari pozitsiyalar yig'ilmoqda (zona yorilishi xavfi)
        if len(oi) >= 4:
            pc = bars[-1][4] - bars[-4][4]
            o0, o1 = oi[-4][1], oi[-1][1]
            ch = (o1 - o0) / o0 if o0 else 0.0
            if pc * side < 0:
                if ch <= -0.005:
                    adj.append(["oi_flush", 1.0])
                elif ch >= 0.01:
                    adj.append(["oi_build", -1.0])
        # olomon: funding va long/short nisbati — olomonga qarshi tomonga bonus
        f = fu[-1][1] if fu else None
        r = ls[-1][1] if ls else None
        crl = (f is not None and f >= 0.03) or (r is not None and r >= 2.2)
        crs = (f is not None and f <= -0.01) or (r is not None and r <= 0.8)
        if crl:
            adj.append(["crowd_long", -1.0 if side == 1 else 1.0])
        elif crs:
            adj.append(["crowd_short", 1.0 if side == 1 else -1.0])
        # likvidatsiya to'lqini — zona tomonidagilar «tozalangan» bo'lsa, qaytish ehtimoli
        if len(lq) >= 12:
            col = 1 if side == 1 else 2
            hist = sorted(x[col] for x in lq[-60:-2])
            med = hist[len(hist) // 2] if hist else 0.0
            rec = sum(x[col] for x in lq[-2:])
            if rec > 0 and rec >= 3 * max(med, 1.0):
                adj.append(["liq_flush", 1.0])
        # katta taymfreym yo'nalishi
        want = "bull" if side == 1 else "bear"
        bad = "bear" if side == 1 else "bull"
        ag = sum(1 for b in H.values() if b == want)
        ad = sum(1 for b in H.values() if b == bad)
        if ag and not ad:
            adj.append(["htf_with", 1.0])
        elif ad and not ag:
            adj.append(["htf_against", -1.0])
        # spoofing: zonadagi devor narx yaqinlashganda yo'qolgan
        for p, sd in ctx.get("spoof") or []:
            if s["lo"] - (s["hi"] - s["lo"]) <= p <= s["hi"] + (s["hi"] - s["lo"]) and sd == ("bid" if side == 1 else "ask"):
                adj.append(["spoof", -1.5])
                break
        # order book nomutanosibligi (narxdan ±0.5%)
        im = ctx.get("imb")
        if im:
            if (side == 1 and im >= 1.5) or (side == -1 and im <= 1 / 1.5):
                adj.append(["imb", 0.5])
            elif (side == 1 and im <= 1 / 1.5) or (side == -1 and im >= 1.5):
                adj.append(["imb_neg", -0.5])
        # delta charchashi: zonaga yaqinlashayotgan 3 yopilgan shamda teskari delta kamayib boradi
        d = [2 * b[6] - b[5] for b in bars[-4:-1]]
        if all(x * side < 0 for x in d) and abs(d[0]) > abs(d[1]) > abs(d[2]):
            adj.append(["exh", 0.5])
        sc = round(s["score"] + sum(a[1] for a in adj), 1)
        if sc < 2.0 or (any(a[0] == "htf_against" for a in adj) and sc < 4.0):
            continue
        out.append({**s, "score": sc, "ctx": adj})
    return out


def htf_list(tf: str) -> list:
    return {"5m": ["15m", "1h"], "15m": ["1h", "4h"], "30m": ["1h", "4h"], "1h": ["4h", "1d"], "4h": ["1d"]}.get(tf, [])


def track_eval(row: dict, bars: list) -> tuple | None:
    """548: setup natijasi — kirishdan keyingi shamlarda avval SL yoki TP1 (bir shamda ikkalasi — SL, ehtiyotkor).
    48 shamda hech biri bo'lmasa — 'exp', natija joriy narx bo'yicha R. → (holat, R, vaqt) yoki None (hali ochiq)."""
    side = 1 if row["side"] == "long" else -1
    e, sl, tp = row["e"], row["sl"], row["tp1"]
    risk = abs(e - sl) or 1e-12
    later = [b for b in bars if b[0] > row["t0"]]
    for i, b in enumerate(later):
        hit_sl = b[3] <= sl if side == 1 else b[2] >= sl
        hit_tp = b[2] >= tp if side == 1 else b[3] <= tp
        if hit_sl:
            return "sl", -1.0, b[0]
        if hit_tp:
            return "tp1", round(abs(tp - e) / risk, 2), b[0]
        if i >= 47:
            return "exp", round((b[4] - e) * side / risk, 2), b[0]
    return None
