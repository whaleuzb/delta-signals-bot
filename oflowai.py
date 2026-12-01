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
