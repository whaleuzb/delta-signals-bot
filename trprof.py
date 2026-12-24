"""722: «Odamchalar» profili — Binance spot'ning HAR BIR bitimidan (aggTrades), taxminsiz.
Qator = narx oralig'i: market xarid / market sotuv bitimlari soni va hajmi. Bitimlar soni — `l - f + 1`
(birja shamidagi «number of trades» bilan bir xil birlik); tomoni — `m` (true: sotuvchi bosgan).
Yopilgan qism birja shamlari yig'indisiga (bitim soni, hajm, xarid hajmi) solishtiriladi: mos kelmasa javob berilmaydi."""
import asyncio
import collections
import logging
import time

import numpy as np

import exchange

log = logging.getLogger("trprof")

MAX_PAGES = 300        # bitta oraliq: 300 sahifa × 1000 yig'ma bitim
KEEP = 1500            # xotirada to'liq sahifalar (≈33 KB dan)
W_AGG, W_K = 4, 2      # Binance so'rov og'irligi
W_MAX = 3000           # daqiqasiga (Binance chegarasi — 6000): shu IP'dan grafik shamlari ham olinadi
_IV = [("1m", 60_000), ("5m", 300_000), ("15m", 900_000), ("1h", 3_600_000), ("4h", 14_400_000), ("1d", 86_400_000)]

_P: "collections.OrderedDict" = collections.OrderedDict()   # (sym, sahifa) -> (T, P, Q, N, M)
_ID: dict = {}         # (sym, t1) -> birinchi bitim id
_OK: dict = {}         # (sym, t1) -> qayergacha solishtirilgan (ms)
_LK: dict = {}
_USED: "collections.deque" = collections.deque()
_HDR = [0.0, 0]        # Binance aytgan sarf (vaqti, og'irlik)
_sem = asyncio.Semaphore(8)


class Err(Exception):
    """args[0]: busy | src | mis | big | none"""


def used() -> int:
    now = time.monotonic()
    while _USED and now - _USED[0][0] > 60:
        _USED.popleft()
    return max(sum(w for _, w in _USED), _HDR[1] if now - _HDR[0] < 60 else 0)


async def _get(path: str, w: int, **q):
    if used() + w > W_MAX:
        raise Err("busy")
    async with _sem:
        _USED.append((time.monotonic(), w))
        try:
            r = await exchange._bn_data.get(path, params=q)
        except Exception as e:
            log.info("bitimlar olinmadi (%s): %s", q.get("symbol"), type(e).__name__)
            raise Err("src")
    h = r.headers.get("x-mbx-used-weight-1m")
    if h and h.isdigit():
        _HDR[:] = [time.monotonic(), int(h)]
    if r.status_code in (418, 429):
        _HDR[:] = [time.monotonic(), 10 ** 6]          # 60 s hech narsa so'ralmaydi
        log.warning("bitimlar: Binance %s", r.status_code)
        raise Err("busy")
    if r.status_code != 200:
        raise Err("na" if r.status_code == 400 else "src")
    return r.json()


def _arr(rows: list) -> tuple:
    return (np.array([x["T"] for x in rows], np.int64), np.array([float(x["p"]) for x in rows]),
            np.array([float(x["q"]) for x in rows]),
            np.array([x["l"] - x["f"] + 1 if x["f"] >= 0 else 0 for x in rows], np.int32),
            np.array([bool(x["m"]) for x in rows]))


async def _page(sym: str, k: int, need: int) -> tuple:
    """k-sahifa: id [1000k, 1000k+999]. need — shu sahifadan kamida nechta bitim kelishi shart."""
    hit = _P.get((sym, k))
    if hit:
        _P.move_to_end((sym, k))
        return hit
    rows = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, fromId=k * 1000, limit=1000)
    if len(rows) < need or any(x["a"] != k * 1000 + i for i, x in enumerate(rows)):
        raise Err("mis")                               # id'larda uzilish — to'liq emas
    a = _arr(rows)
    if len(rows) == 1000:
        _P[(sym, k)] = a
        while len(_P) > KEEP:
            _P.popitem(last=False)
    return a


async def _verify(sym: str, t1: int, end: int, A: tuple) -> None:
    """[t1, te) — yopilgan shamlar yig'indisi bitimlar yig'indisiga teng bo'lishi shart."""
    iv = next(((n, ms) for n, ms in _IV if t1 % ms == 0 and (end - t1) / ms <= 5000), None)
    if not iv:
        raise Err("mis")
    te = end - end % iv[1]
    if te <= t1 or te - _OK.get((sym, t1), t1) < min(600_000, te - t1):
        return                                         # yopilgan sham hali yo'q yoki yaqinda solishtirilgan
    n = v = b = 0.0
    cur = t1
    while cur < te:
        rows = await _get("/api/v3/klines", W_K, symbol=sym, interval=iv[0], startTime=cur, endTime=te - 1, limit=1000)
        for x in rows:
            n, v, b = n + int(x[8]), v + float(x[5]), b + float(x[9])
        if len(rows) < 1000:
            break
        cur = int(rows[-1][0]) + iv[1]
    T, _p, Q, N, M = A
    s = T < te
    n2, v2, b2 = int(N[s].sum()), float(Q[s].sum()), float(Q[s & ~M].sum())
    if n2 != int(n) or abs(v2 - v) > 1e-6 * max(v, 1e-9) or abs(b2 - b) > 1e-6 * max(v, 1e-9):
        log.warning("bitimlar mos kelmadi %s %d–%d: soni %d/%d, hajm %.6g/%.6g, xarid %.6g/%.6g", sym, t1, te, n2, n, v2, v, b2, b)
        raise Err("mis")
    if len(_OK) > 3000:
        _OK.clear()
    _OK[(sym, t1)] = te


async def profile(sym: str, t1: int, t2: int, n: int = 24, st: float = 0.0) -> dict:
    """[t1, t2] (ms, ikkalasi ham kiradi) → {lo, st, B: [[xarid soni, sotuv soni, xarid hajmi, sotuv hajmi]…], n}."""
    if len(_LK) > 500:
        for k in [k for k, v in _LK.items() if not v.locked()]:
            _LK.pop(k)
    async with _LK.setdefault(sym, asyncio.Lock()):
        now = int(time.time() * 1000)
        a = _ID.get((sym, t1))
        if a is None:
            r = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, startTime=t1, limit=1)
            if not r or r[0]["T"] > t2:
                raise Err("none")
            if len(_ID) > 5000:
                _ID.clear()
            a = _ID[(sym, t1)] = r[0]["a"]
        r = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, limit=1, **({} if t2 >= now else {"startTime": t2 + 1}))
        if not r:                                      # oraliqdan keyin bitim bo'lmagan
            r = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, limit=1)
        z = r[0]["a"] - (r[0]["T"] > t2)
        if z < a:
            raise Err("none")
        ks = range(a // 1000, z // 1000 + 1)
        if len(ks) > MAX_PAGES:
            raise Err("big", z - a + 1)
        miss = sum((sym, k) not in _P for k in ks)
        if used() + miss * W_AGG + 20 > W_MAX:
            raise Err("busy")
        ts = [asyncio.ensure_future(_page(sym, k, min(999, z - k * 1000) + 1)) for k in ks]
        try:
            pg = await asyncio.gather(*ts)
        except BaseException:
            for x in ts:
                x.cancel()
            await asyncio.gather(*ts, return_exceptions=True)
            raise
        i, j = a - ks[0] * 1000, z - ks[0] * 1000 + 1
        A = tuple(np.concatenate(c)[i:j] for c in zip(*pg))
        await _verify(sym, t1, min(t2 + 1, int(A[0][-1])), A)
    _t, P, Q, N, M = A
    lo, hi = float(P.min()), float(P.max())
    if st > 0:
        lo = float(np.floor(lo / st + 1e-9) * st)
        n = int((hi - lo) / st + 1e-9) + 1
    if st <= 0 or n > 400:
        n = min(max(n, 2), 400)
        st = (hi - lo) / n or hi * 1e-6
    ix = np.minimum(((P - lo) / st + 1e-9).astype(np.int64), n - 1)
    f = lambda s, w: np.bincount(ix[s], weights=w[s], minlength=n)
    B = [[int(x), int(y), float(f"{u:.8g}"), float(f"{v:.8g}")] for x, y, u, v in zip(f(~M, N), f(M, N), f(~M, Q), f(M, Q))]
    return {"lo": lo, "st": st, "B": B, "n": int(N.sum()), "miss": miss}
