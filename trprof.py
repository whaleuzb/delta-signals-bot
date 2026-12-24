"""722: «Odamchalar» profili — Binance spot'ning HAR BIR bitimidan (aggTrades), taxminsiz.
Qator = narx oralig'i: market xarid / market sotuv bitimlari soni va hajmi. Bitimlar soni — `l - f + 1`
(birja shamidagi «number of trades» bilan bir xil birlik); tomoni — `m` (true: sotuvchi bosgan).
Yopilgan qism birja shamlari yig'indisiga (bitim soni, hajm, xarid hajmi) solishtiriladi: mos kelmasa javob berilmaydi.
723: tugagan kunlar — Binance kunlik arxividan (data.binance.vision, so'rov limitisiz), diskda ixcham saqlanadi;
arxivda hali yo'q qismi (bugun, ba'zan kecha) — aggTrades sahifalaridan. Uzilishsizligi bitim id'lari bo'yicha."""
import asyncio
import collections
import logging
import os
import sys
import tempfile
import time

import httpx

import numpy as np

import exchange
from trparse import DT as _DT

log = logging.getLogger("trprof")

MAX_PAGES = 1500       # bitta oraliqda arxivdan tashqari: 1500 sahifa × 1000 yig'ma bitim (BTC ~2 kun)
MAX_DAYS = 31
ARX_MIN = 30_000       # shundan kam bitim — arxivsiz ham tez
DISK = 2_000_000_000   # arxiv kunlari (diskda, eng eskisi o'chadi)
KEEP = 3000            # xotirada to'liq sahifalar (≈33 KB dan)
W_AGG, W_K = 4, 2      # Binance so'rov og'irligi
W_MAX = 3000           # daqiqasiga (Binance chegarasi — 6000): shu IP'dan grafik shamlari ham olinadi
_IV = [("1m", 60_000), ("5m", 300_000), ("15m", 900_000), ("1h", 3_600_000), ("4h", 14_400_000), ("1d", 86_400_000)]

_P: "collections.OrderedDict" = collections.OrderedDict()   # (sym, sahifa) -> (T, P, Q, N, M)
_ID: dict = {}         # (sym, t1) -> birinchi bitim id
_OK: dict = {}         # (sym, t1) -> qayergacha solishtirilgan (ms)
_LK: dict = {}
_J: dict = {}          # so'rov kaliti -> {t: task, seen, at, done, need}
_NO: dict = {}         # (sym, kun) -> shu vaqtgacha arxiv qayta so'ralmaydi
_DIR = os.path.join(tempfile.gettempdir(), "trprof")
_DAY = 86_400_000
_arx = httpx.AsyncClient(base_url="https://data.binance.vision", timeout=60)
_jsem = asyncio.Semaphore(4)
_dsem = asyncio.Semaphore(3)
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
    while used() + w > W_MAX:                          # daqiqalik sarf bo'shaguncha kutiladi
        await asyncio.sleep(1)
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


def _arr(rows: list) -> np.ndarray:
    return np.array([(x["T"], float(x["p"]), float(x["q"]), x["l"] - x["f"] + 1 if x["f"] >= 0 else 0, bool(x["m"])) for x in rows], _DT)


async def _fetch_day(sym: str, day: int, iso: str) -> str:
    """Arxivni diskka oqim bilan yuklab, alohida jarayonda o'qiydi. "" — tayyor, aks holda sababi."""
    os.makedirs(_DIR, exist_ok=True)
    pre = os.path.join(_DIR, f"{sym}-{day}")
    try:
        with open(pre + ".zip", "wb") as fh:
            async with _arx.stream("GET", f"/data/spot/daily/aggTrades/{sym}/{sym}-aggTrades-{iso}.zip") as r:
                if r.status_code != 200:
                    return f"HTTP {r.status_code}"
                async for b in r.aiter_bytes(1 << 20):
                    fh.write(b)
        p = await asyncio.create_subprocess_exec(sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trparse.py"),
                                                 pre + ".zip", pre)
        try:
            rc = await p.wait()
        except BaseException:
            p.kill()
            raise
        return "" if rc == 0 else f"o'qilmadi ({rc})"
    finally:
        os.remove(pre + ".zip")


def _trim() -> None:
    fs = sorted((os.path.join(_DIR, x) for x in os.listdir(_DIR) if x.endswith(".npy") and ".tmp" not in x), key=os.path.getmtime)
    tot = sum(map(os.path.getsize, fs))
    while tot > DISK and len(fs) > 1:
        tot -= os.path.getsize(fs[0])
        os.remove(fs.pop(0))


def _day_file(sym: str, day: int):
    pre = f"{sym}-{day}-"
    try:
        x = next((x for x in os.listdir(_DIR) if x.startswith(pre)), None)
        if not x:
            return None
        p = os.path.join(_DIR, x)
        os.utime(p)
        return int(x[len(pre):-4]), np.load(p, mmap_mode="r")
    except (OSError, ValueError):
        return None


async def _day(sym: str, day: int):
    """UTC kun (epoch kunlari) arxivi → (birinchi id, massiv) yoki None (hali chiqmagan / yo'q)."""
    d = _day_file(sym, day)
    if d or time.time() < _NO.get((sym, day), 0):
        return d
    iso = time.strftime("%Y-%m-%d", time.gmtime(day * 86400))
    async with _dsem:
        t0 = time.monotonic()
        try:
            why = await _fetch_day(sym, day, iso)
        except Exception as e:
            why = type(e).__name__
    if why:
        log.info("bitimlar arxivi yo'q: %s %s (%s)", sym, iso, why)
        if len(_NO) > 5000:
            _NO.clear()
        _NO[(sym, day)] = time.time() + 1800
        return None
    _trim()
    log.info("bitimlar arxivi: %s %s — %.1f s", sym, iso, time.monotonic() - t0)
    return _day_file(sym, day)


async def _page(sym: str, k: int, need: int) -> np.ndarray:
    """k-sahifa: id [1000k, 1000k+999]. need — shu sahifadan kamida nechta bitim kelishi shart."""
    hit = _P.get((sym, k))
    if hit is not None:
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


async def _verify(sym: str, t1: int, end: int, parts: list) -> None:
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

    def tot():
        r = [0, 0.0, 0.0]
        for x in parts:
            x = x[x["T"] < te]
            r = [r[0] + int(x["N"].sum()), r[1] + float(x["Q"].sum()), r[2] + float(x["Q"][~x["M"]].sum())]
        return r
    n2, v2, b2 = await asyncio.to_thread(tot)
    if n2 != int(n) or abs(v2 - v) > 1e-6 * max(v, 1e-9) or abs(b2 - b) > 1e-6 * max(v, 1e-9):
        log.warning("bitimlar mos kelmadi %s %d–%d: soni %d/%d, hajm %.6g/%.6g, xarid %.6g/%.6g", sym, t1, te, n2, n, v2, v, b2, b)
        raise Err("mis")
    if len(_OK) > 3000:
        _OK.clear()
    _OK[(sym, t1)] = te


def _bins(parts: list, n: int, st: float) -> dict:
    lo, hi = min(float(x["P"].min()) for x in parts), max(float(x["P"].max()) for x in parts)
    if st > 0:
        lo = float(np.floor(lo / st + 1e-9) * st)
        n = int((hi - lo) / st + 1e-9) + 1
    if st <= 0 or n > 400:
        n = min(max(n, 2), 400)
        st = (hi - lo) / n or hi * 1e-6
    B = np.zeros((4, n))
    for x in parts:
        ix = np.minimum(((x["P"] - lo) / st + 1e-9).astype(np.int64), n - 1) + n * x["M"]      # ikkinchi yarmi — sotuv
        B[:2] += np.bincount(ix, x["N"], 2 * n).reshape(2, n)
        B[2:] += np.bincount(ix, x["Q"], 2 * n).reshape(2, n)
    return {"lo": lo, "st": st, "n": int(B[:2].sum()),
            "B": [[int(a), int(b), float(f"{c:.8g}"), float(f"{d:.8g}")] for a, b, c, d in B.T]}


async def _run(j: dict, sym: str, t1: int, t2: int, n: int, st: float) -> dict:
    async with _jsem, _LK.setdefault(sym, asyncio.Lock()):
        now = int(time.time() * 1000)
        a = _ID.get((sym, t1))
        if a is None:
            r = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, startTime=t1, limit=1)
            if not r or r[0]["T"] > t2:
                raise Err("none")
            if len(_ID) > 5000:
                _ID.clear()
            a = _ID[(sym, t1)] = (r[0]["a"], r[0]["T"])
        a, ta = a
        r = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, limit=1, **({} if t2 >= now else {"startTime": t2 + 1}))
        if not r:                                      # oraliqdan keyin bitim bo'lmagan
            r = await _get("/api/v3/aggTrades", W_AGG, symbol=sym, limit=1)
        z = r[0]["a"] - (r[0]["T"] > t2)
        if z < a:
            raise Err("none")
        end = min(t2, now)
        if end - ta > MAX_DAYS * _DAY:
            raise Err("big", z - a + 1)
        days = [] if z - a < ARX_MIN else [d for d in range(ta // _DAY, end // _DAY + 1) if (d + 1) * _DAY < now]
        j["need"] = 10 * len(days) + 1

        async def day(d):
            x = await _day(sym, d)
            j["done"] += 10
            return x
        arx = await _all([day(d) for d in days])
        parts, cur, pages, arch = [], a, [], 0
        for x in [x for x in arx if x] + [None]:
            f, rows = x if x else (z + 1, ())
            if min(f, z + 1) > cur:                    # arxivda yo'q bo'lak
                pages.append((len(parts), cur, min(f, z + 1) - 1))
                parts.append(None)
                cur = min(f, z + 1)
            if f <= cur < f + len(rows) and cur <= z:
                parts.append(rows[cur - f:z - f + 1])
                cur, arch = f + len(rows), arch + 1
        cnt = sum(q // 1000 - p // 1000 + 1 for _, p, q in pages)
        if cnt > MAX_PAGES:
            raise Err("big", z - a + 1)
        j["need"] += cnt

        async def page(k, need):
            x = await _page(sym, k, need)
            j["done"] += 1
            return x
        for i, p, q in pages:
            g = await _all([page(k, min(999, q - k * 1000) + 1) for k in range(p // 1000, q // 1000 + 1)])
            parts[i] = np.concatenate(g)[p % 1000:q - p // 1000 * 1000 + 1]
        await _verify(sym, t1, min(t2 + 1, int(parts[-1]["T"][-1])), parts)
        d = await asyncio.to_thread(_bins, parts, n, st)
        return {**d, "days": arch, "miss": cnt}


async def _all(cs: list) -> list:
    ts = [asyncio.ensure_future(c) for c in cs]
    try:
        return await asyncio.gather(*ts)
    except BaseException:
        for x in ts:
            x.cancel()
        await asyncio.gather(*ts, return_exceptions=True)
        raise


async def profile(sym: str, t1: int, t2: int, n: int = 24, st: float = 0.0, wait: float = 8.0) -> dict:
    """[t1, t2] (ms, ikkalasi ham kiradi) → {lo, st, B: [[xarid soni, sotuv soni, xarid hajmi, sotuv hajmi]…], n}.
    Uzoq yuklansa Err("part", foiz) — ish fonda davom etadi, mijoz qayta so'raydi; 60 s so'ralmasa bekor bo'ladi."""
    key, m = (sym, t1, t2, n, st), time.monotonic()
    for k, x in list(_J.items()):
        if m - x["seen"] > 60 and not x["t"].done():
            x["t"].cancel()
        if x["t"].done() and m - x["seen"] > 60 or x["fin"] and m - x["fin"] > 10:
            _J.pop(k)
    if len(_LK) > 500:
        for k in [k for k, v in _LK.items() if not v.locked()]:
            _LK.pop(k)
    j = _J.get(key)
    if not j:
        if sum(not x["t"].done() for x in _J.values()) >= 30:
            raise Err("busy")
        j = _J[key] = {"seen": m, "fin": 0, "done": 0, "need": 1}
        j["t"] = asyncio.ensure_future(_run(j, sym, t1, t2, n, st))
        j["t"].add_done_callback(lambda t: (j.update(fin=time.monotonic()), t.cancelled() or t.exception()))
    j["seen"] = m
    await asyncio.wait({j["t"]}, timeout=wait)
    if not j["t"].done():
        raise Err("part", min(99, int(100 * j["done"] / j["need"])))
    if j["t"].cancelled():
        raise Err("busy")
    return j["t"].result()
