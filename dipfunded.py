"""Dip Funded (whaleuzb/delta-prop, dipfunded.com) bilan ulanish.

NEGA: egasining talabi — "tradecontrbot ga ham ulaylik. Hisobni boshqarish
imkoniyati va bot ichidagi imkoniyatlar". Foydalanuvchi shu botning
o'zidan Dip Funded challenge hisoblarini ko'radi va savdo qiladi (market/
limit xarid, sotish, SL/TP, limitni bekor qilish).

Dip Funded tomonida `/api/tc/*` (tcapi.py). Kalit — `config.DIPFUNDED_API_KEY`
(Dip Funded'dagi `TC_API_KEY` bilan bir xil). Foydalanuvchi Telegram id
bo'yicha topiladi: u Telegram'ini dipfunded.com kabinetida (Dip Funded
boti orqali) ULAGAN bo'lishi shart — boshqa yo'l bilan begona hisobga
yetib bo'lmaydi.

Uch xil xato ATAYLAB ajratilgan (paymembers.py andozasi):
  * `NotLinked`   — Dip Funded "bu Telegram bizda ulanmagan" dedi;
  * `ApiError`    — amal rad etildi (kod + foydalanuvchi tilidagi matn);
  * `Unavailable` — javob olinmadi (tarmoq, kalit, 5xx).
"""
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx

import config

log = logging.getLogger("dipfunded")

# ── Dip Funded turniri (215) ──
# Jadval delta-prop/tournament.py bilan AYNI: birinchisi 27.10.2026 21:00
# Toshkent (16:00 UTC), keyin har 14 kunda. Sovrinlar va hisob hajmi ham o'sha
# fayldagi doimiylar. Dip Funded'da turnir uchun ochiq API yo'q — shu sabab
# bu yerda faqat jadval va qoidalar, reyting dipfunded.com/tournament da.
TOUR_FIRST = datetime(2026, 10, 27, 16, 0, tzinfo=timezone.utc)
TOUR_PERIOD = timedelta(days=14)
TOUR_PRIZES = (100_000, 50_000, 25_000)


def tour_window(now: datetime | None = None) -> tuple[str, datetime, datetime]:
    """(holat, boshlanish, tugash): holat 'upcoming' yoki 'live'."""
    now = now or datetime.now(timezone.utc)
    if now < TOUR_FIRST:
        return "upcoming", TOUR_FIRST, TOUR_FIRST + TOUR_PERIOD
    n = (now - TOUR_FIRST) // TOUR_PERIOD
    start = TOUR_FIRST + n * TOUR_PERIOD
    return "live", start, start + TOUR_PERIOD


def tour_url() -> str:
    return site_url("/tournament")


TOUR_KEY = "df_tour"     # bot_settings: oxirgi olingan turnir/reyting (JSON)


async def fetch_tour(limit: int = 20) -> dict:
    """216: Dip Funded `/api/tc/tournament` — joriy turnir va reyting."""
    if not enabled():
        raise Unavailable("DIPFUNDED_API_KEY sozlanmagan")
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(f"{config.DIPFUNDED_URL}/api/tc/tournament",
                            params={"limit": limit},
                            headers={"X-Api-Key": config.DIPFUNDED_API_KEY})
    except httpx.HTTPError as e:
        raise Unavailable(f"tarmoq xatosi: {type(e).__name__}") from e
    if r.status_code != 200:
        raise Unavailable(f"HTTP {r.status_code}")
    data = r.json()
    if not data.get("ok"):
        raise Unavailable("javob ok emas")
    return data


# 732: Dip Funded'dagi haqiqiy AQSh aksiyalari (tiker + «US»: AAL -> AALUS) — birjalarda bunday juftlik yo'q, shamlar faqat
# Dip Funded'ning ochiq `/account/trade/market/klines` idan (eng kichigi 5 daqiqa). TF -> (so'raladigan, yig'iladigan qadam ms; None — oy)
_EQ_TF = {"1m": ("5m", 300_000), "2m": ("5m", 300_000), "3m": ("5m", 300_000), "5m": ("5m", 300_000), "10m": ("5m", 600_000),
          "15m": ("15m", 900_000), "30m": ("15m", 1_800_000), "1h": ("1h", 3_600_000), "2h": ("1h", 7_200_000),
          "4h": ("4h", 14_400_000), "1d": ("1d", 86_400_000), "1w": ("1d", 604_800_000), "1M": ("1d", None)}
_EQ_C: dict = {}          # (sym, tf, limit) -> (monotonic, shamlar)


async def eq_klines(sym: str, tf: str, limit: int = 500, age: float = 30) -> list | None:
    """[[ochilish_ms, o, h, l, c, 0], ...]. None — Dip Funded'da bunday aksiya yo'q (oddiy kripto juftlik). Xatoda oxirgi ma'lum shamlar."""
    iv, step = _EQ_TF.get(tf) or _EQ_TF["1h"]
    key, now = (sym, tf, limit), time.monotonic()
    hit = _EQ_C.get(key)
    if hit and now - hit[0] < age:
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"{config.DIPFUNDED_URL}/account/trade/market/klines", params={"symbol": sym, "interval": iv, "limit": limit})
        raw = r.json().get("klines") or [] if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError, AttributeError):
        raw = r = None
    if raw is None:
        if r is not None and r.status_code == 400:
            _EQ_C[key] = (now + 600, None)
            return None
        log.warning("Dip Funded shamlari (%s %s) olinmadi: %s", sym, iv, r.status_code if r is not None else "tarmoq xatosi")
        rows = hit[1] if hit else []
        _EQ_C[key] = (now - age + 5, rows)           # 5 s dan keyin qayta uriniladi
        return rows
    rows = []
    for x in raw:
        t, o, h, l, cl = int(x[0]), *map(float, x[1:5])
        if step:
            off = 345_600_000 if tf == "1w" else 0   # hafta dushanbadan
            b = t - (t - off) % step
        else:
            b = int(datetime.fromtimestamp(t / 1000, timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
        if rows and rows[-1][0] == b:
            k = rows[-1]
            k[2], k[3], k[4] = max(k[2], h), min(k[3], l), cl
        else:
            rows.append([b, o, h, l, cl, 0])
    if len(_EQ_C) > 400:
        _EQ_C.clear()
    _EQ_C[key] = (now, rows)
    return rows


async def cached_tour() -> dict:
    """Bot davriy yozib boradigan nusxa (veb servisda Dip Funded kaliti yo'q).
    Bo'lmasa — mahalliy jadval, reytingsiz."""
    import json
    import db
    try:
        raw = await db.get_setting(TOUR_KEY)
        if raw:
            d = json.loads(raw)
            d["starts"] = datetime.fromisoformat(d["starts_at"].replace("Z", "+00:00"))
            d["ends"] = datetime.fromisoformat(d["ends_at"].replace("Z", "+00:00"))
            if d["ends"] > datetime.now(timezone.utc):
                return d
    except Exception:
        pass
    st, start, end = tour_window()
    return {"state": st, "starts": start, "ends": end, "prizes": list(TOUR_PRIZES),
            "count": 0, "board": None}


class Unavailable(Exception):
    """Dip Funded'dan aniq javob olinmadi."""


class NotLinked(Exception):
    """Telegram Dip Funded akkauntiga ulanmagan (yoki profil to'liq emas)."""

    def __init__(self, code: str = "not_linked"):
        super().__init__(code)
        self.code = code


class ApiError(Exception):
    def __init__(self, code: str, text: str):
        super().__init__(code)
        self.code = code
        self.text = text


def enabled() -> bool:
    return bool(config.DIPFUNDED_API_KEY)


def site_url(path: str = "") -> str:
    return f"{config.DIPFUNDED_URL}{path}"


async def _req(method: str, path: str, tg_id: int, body: dict | None = None) -> dict:
    if not enabled():
        raise Unavailable("DIPFUNDED_API_KEY sozlanmagan")
    url = f"{config.DIPFUNDED_URL}/api/tc{path}"
    headers = {"X-Api-Key": config.DIPFUNDED_API_KEY}
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            if method == "GET":
                r = await c.get(url, params={"tg_id": tg_id}, headers=headers)
            else:
                r = await c.post(url, json={**(body or {}), "tg_id": tg_id}, headers=headers)
    except httpx.HTTPError as e:
        raise Unavailable(f"tarmoq xatosi: {type(e).__name__}") from e
    return _result(r)


def _result(r: httpx.Response) -> dict:
    try:
        data = r.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise Unavailable(f"HTTP {r.status_code}")
    if data.get("ok"):
        return data
    code = str(data.get("code") or "")
    if code in ("not_linked", "profile"):
        raise NotLinked(code)
    if data.get("error"):
        raise ApiError(code, str(data["error"]))
    if code:
        raise ApiError(code, "")
    raise Unavailable(f"HTTP {r.status_code}")


async def dip_credit(tg_id: int, ref: int, dip: float, to: str | None = None) -> dict:
    """264: TC'da yig'ilgan DIP'ni Dip Funded DIP balansiga o'tkazish.
    `ref` — TC chiqarish so'rovi raqami (DF tomonda idempotent).
    265: `to` — boshqa odamning Dip Funded ID'si yoki username'i."""
    body = {"ref": ref, "dip": dip}
    if to:
        body["to"] = to
    return await _req("POST", "/dip/credit", tg_id, body)


async def dip_lookup(to: str) -> dict:
    """265: qabul qiluvchi (ochiq ism + ID). Topilmasa ApiError('no_user')."""
    if not enabled():
        raise Unavailable("DIPFUNDED_API_KEY sozlanmagan")
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(f"{config.DIPFUNDED_URL}/api/tc/dip/lookup", params={"to": to},
                            headers={"X-Api-Key": config.DIPFUNDED_API_KEY})
    except httpx.HTTPError as e:
        raise Unavailable(f"tarmoq xatosi: {type(e).__name__}") from e
    return _result(r)


async def accounts(tg_id: int) -> dict:
    return await _req("GET", "/accounts", tg_id)


async def account(tg_id: int, acc_id: int) -> dict:
    return await _req("GET", f"/accounts/{acc_id}", tg_id)


async def buy(tg_id: int, acc_id: int, symbol: str, amount: float,
              limit: float | None = None, sl: float | None = None,
              tp: float | None = None) -> dict:
    body = {"symbol": symbol, "amount": str(amount)}
    for k, v in (("limit", limit), ("sl", sl), ("tp", tp)):
        if v is not None:
            body[k] = str(v)
    return await _req("POST", f"/accounts/{acc_id}/buy", tg_id, body)


async def sell(tg_id: int, acc_id: int, symbol: str, fraction: float) -> dict:
    return await _req("POST", f"/accounts/{acc_id}/sell", tg_id,
                      {"symbol": symbol, "fraction": str(fraction)})


async def protect(tg_id: int, acc_id: int, symbol: str, changes: dict) -> dict:
    """`changes`: {"sl": narx | None, "tp": ...} — kalit yo'q = o'zgarmaydi,
    None = olib tashlash."""
    body = {"symbol": symbol}
    for k in ("sl", "tp"):
        if k in changes:
            body[k] = None if changes[k] is None else str(changes[k])
    return await _req("POST", f"/accounts/{acc_id}/protect", tg_id, body)


async def cancel(tg_id: int, acc_id: int, order_id: int) -> dict:
    return await _req("POST", f"/accounts/{acc_id}/cancel", tg_id, {"order_id": order_id})


async def modify(tg_id: int, acc_id: int, order_id: int, changes: dict) -> dict:
    """Limit buyurtma: {"limit": narx, "sl": narx | None, "tp": ...}."""
    body: dict = {"order_id": order_id}
    for k in ("limit", "sl", "tp"):
        if k in changes:
            body[k] = None if changes[k] is None else str(changes[k])
    return await _req("POST", f"/accounts/{acc_id}/modify", tg_id, body)


async def card(tg_id: int, acc_id: int, trade_id: int, theme: str = "classic",
               fmt: str = "post") -> bytes:
    """Yopilgan savdoning PnL kartasi — saytdagi bilan bir xil (Dip Funded
    serverida chiziladi: delta-prop `sharecard.py`). PNG baytlari."""
    if not enabled():
        raise Unavailable("DIPFUNDED_API_KEY sozlanmagan")
    url = f"{config.DIPFUNDED_URL}/api/tc/accounts/{acc_id}/card/{trade_id}"
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(url, params={"tg_id": tg_id, "theme": theme, "fmt": fmt},
                            headers={"X-Api-Key": config.DIPFUNDED_API_KEY})
    except httpx.HTTPError as e:
        raise Unavailable(f"tarmoq xatosi: {type(e).__name__}") from e
    if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/png"):
        return r.content
    _result(r)  # xato javobi — NotLinked / ApiError / Unavailable
    raise Unavailable(f"HTTP {r.status_code}")


async def stats(tg_id: int, acc_id: int, limit: int = 20, offset: int = 0) -> dict:
    if not enabled():
        raise Unavailable("DIPFUNDED_API_KEY sozlanmagan")
    url = f"{config.DIPFUNDED_URL}/api/tc/accounts/{acc_id}/stats"
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(url, params={"tg_id": tg_id, "limit": limit, "offset": offset},
                            headers={"X-Api-Key": config.DIPFUNDED_API_KEY})
    except httpx.HTTPError as e:
        raise Unavailable(f"tarmoq xatosi: {type(e).__name__}") from e
    return _result(r)


# ─────────────────────────── Matnni o'qish ───────────────────────────

def _num(raw: str) -> float | None:
    raw = raw.strip().replace(",", ".").lstrip("$").rstrip("$")
    try:
        v = float(raw)
    except ValueError:
        return None
    return v if v > 0 and v == v and v != float("inf") else None


def symbol(raw: str) -> str | None:
    s = raw.strip().upper().lstrip("#$").replace("/", "").replace("_", "").replace("-", "")
    if s.endswith("USDT") and len(s) > 4:
        s = s[:-4]
    return s if s.isalnum() and 1 <= len(s) <= 12 else None


def level(raw: str, kind: str, ref: float | None = None) -> float | None:
    """Bitta daraja: aniq narx yoki `ref`ga nisbatan foiz.
    SL uchun "3%" / "-3%" -> ref × 0.97; TP uchun "5%" / "+5%" -> ref × 1.05.
    (Spot, faqat long — SL doim pastda, TP doim yuqorida.)"""
    raw = raw.strip()
    if raw.endswith("%"):
        if not ref:
            return None
        num = _num(raw[:-1].lstrip("+-"))
        if num is None or num >= 100:
            return None
        return ref * (1 - num / 100) if kind == "sl" else ref * (1 + num / 100)
    return _num(raw)


def parse_protect(text: str, ref: float | None = None, allow_limit: bool = False) -> dict | None:
    """"sl 58000 tp 70000"; "sl -3% tp 5%" (`ref`ga nisbatan); "-" yoki "0" —
    olib tashlash ("sl -"). `allow_limit` — limit buyurtmani tahrirlashda
    "limit 2750" ham. Qaytaradi: {"sl": float|None, ...} (faqat berilganlar)."""
    tokens = text.split()
    if not tokens or len(tokens) % 2:
        return None
    keys = {"sl": "sl", "stop": "sl", "tp": "tp", "take": "tp"}
    if allow_limit:
        keys.update({"limit": "limit", "l": "limit", "lmt": "limit"})
    out: dict = {}
    for k, v in zip(tokens[::2], tokens[1::2]):
        key = keys.get(k.lower().rstrip(":"))
        if key is None or key in out:
            return None
        if key != "limit" and v.strip() in ("-", "0", "—", "off"):
            out[key] = None
            continue
        base = out.get("limit") or ref
        num = _num(v) if key == "limit" else level(v, key, base)
        if num is None:
            return None
        out[key] = num
    return out or None
