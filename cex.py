"""324: birja hisoblarini ulash — MEXC, Bitget, BingX, Binance (1-bosqich: FAQAT O'QISH).

Foydalanuvchi Mini App'dagi Wallet bo'limida o'z API kalitini kiritadi; bot
spot balans, fyuchers balansi va ochiq fyuchers pozitsiyalarini ko'rsatadi.
Savdo QILINMAYDI — bu modulda faqat GET (o'qish) so'rovlari bor.

Xavfsizlik:
  - Kalit va maxfiy kalit bazada AES-GCM bilan shifrlangan (`seal`/`unseal`).
    Shifr kaliti `EXCH_ENC_KEY` (bo'lmasa BOT_TOKEN'dan hosil qilinadi) —
    baza sizib chiqsa ham kalitlar o'qilmaydi.
  - Kalitlar brauzerga HECH QACHON qaytarilmaydi (faqat niqoblangan ko'rinish).
  - Pul yechish ruxsati bor kalit qabul qilinmaydi (birja buni ko'rsatsa:
    Binance `apiRestrictions`, Bitget `authorities`); MEXC/BingX'da
    API buni ko'rsatmaydi — ilovada "faqat o'qish" ko'rsatmasi beriladi..
  - Logga kalit/imzo yozilmaydi.

Railway serveri AQShda — Binance u yerdan 451 (hudud bloki) qaytaradi.
Bu holat `ApiErr("geo")` bo'lib foydalanuvchiga tushunarli xabar chiqadi.
"""
import asyncio
import base64
import hashlib
import hmac
import json
import re
import logging
import os
import time
from collections import deque
from urllib.parse import urlencode

import httpx

import config

log = logging.getLogger("cex")

EXCHANGES = ("mexc", "bitget", "bingx", "binance", "bitunix", "bybit")
NAMES = {"mexc": "MEXC", "bitget": "Bitget", "bingx": "BingX", "binance": "Binance"}
NEEDS_PASS = {"bitget"}
STABLE = {"USDT", "USDC", "FDUSD", "BUSD", "TUSD", "USDE", "DAI", "USD"}

_http = httpx.AsyncClient(timeout=12, headers={"User-Agent": "Mozilla/5.0"})
# 727: Binance so'rovlari uchun faqat bizga tegishli chiquvchi IP (tools/bnproxy.sh). O'zgaruvchi berilmasa — hammasi avvalgidek
BN_PROXY = os.getenv("BN_PROXY_URL", "").strip()
_http_px = httpx.AsyncClient(timeout=httpx.Timeout(12, connect=4), headers={"User-Agent": "Mozilla/5.0"},
                             proxy=BN_PROXY) if BN_PROXY else None


class ApiErr(Exception):
    """code: auth | perm | withdraw | geo | net | api"""

    def __init__(self, code: str, text: str = ""):
        super().__init__(f"{code}: {text}")
        self.code = code
        self.text = text


# ─────────────────────────── shifrlash ───────────────────────────

def _aes_key() -> bytes:
    raw = os.getenv("EXCH_ENC_KEY") or ("tc-cex-v1:" + config.BOT_TOKEN)
    return hashlib.sha256(raw.encode()).digest()


def _aes_keys() -> list:
    """549: ochish uchun kalitlar — joriy (EXCH_ENC_KEY bo'lsa u), keyin eski (bot tokenidan). EXCH_ENC_KEY o'rnatilgach
    eski yozuvlar ham ochiladi va keyingi saqlashda yangi kalit bilan qayta shifrlanadi (`needs_reseal`)."""
    ks = [_aes_key()]
    if os.getenv("EXCH_ENC_KEY") and config.BOT_TOKEN:
        ks.append(hashlib.sha256(("tc-cex-v1:" + config.BOT_TOKEN).encode()).digest())
    return ks


def sealed_with_current(blob: str) -> bool:
    """549: yozuv joriy kalit bilan shifrlanganmi (eski kalitdagilarni qayta shifrlash uchun)."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = base64.b64decode(blob)
    try:
        AESGCM(_aes_key()).decrypt(raw[:12], raw[12:], b"cex")
        return True
    except InvalidTag:
        return False


def seal(text: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    ct = AESGCM(_aes_key()).encrypt(nonce, text.encode(), b"cex")
    return base64.b64encode(nonce + ct).decode()


def unseal(blob: str) -> str:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = base64.b64decode(blob)
    err = None
    for k in _aes_keys():
        try:
            return AESGCM(k).decrypt(raw[:12], raw[12:], b"cex").decode()
        except InvalidTag as e:
            err = e
    raise err


def mask(key: str) -> str:
    return (key[:4] + "…" + key[-4:]) if len(key) > 10 else "…"


# ─────────────────────────── umumiy so'rov ───────────────────────────

async def _get(url: str, headers: dict, params: str = "") -> object:
    return await _req("GET", url, headers, params)


# 726: Binance 429/418 dan keyin o'qish so'rovlari (hisob, oqim kaliti) ko'rsatilgan vaqtgacha yuborilmaydi — 429 ustiga yana
# so'rov yuborish IP blokiga (418) olib keladi, blok ichida takrorlash uni uzaytirishi mumkin. Order yuborish/bekor qilish to'xtatilmaydi.
_BN_HOLD = {"spot": 0.0, "fut": 0.0, "spot@px": 0.0, "fut@px": 0.0}      # @px — 727: alohida IP
_BN_SENT = {k: deque(maxlen=5000) for k in _BN_HOLD}      # oxirgi so'rovlar vaqti — «yuk bizdanmi» degan savolga o'lchov
RATE_HOOK = None      # 636c: cexrelay o'rnatadi (tur, until) — ochiq bozor so'rovlari ham to'xtasin


def _bn_kind(url: str) -> str | None:
    if "fapi.binance.com" in url or url.startswith(FAPI):
        return "fut"
    return "spot" if "api.binance.com/api/" in url else None


def bn_sent(kind: str) -> int:
    """Oxirgi 60 s da shu relay'dan ketgan so'rovlar soni."""
    now = time.time()
    return sum(1 for t in _BN_SENT[kind] if now - t < 60)


def bn_hold(kind: str, status: int, retry_after) -> float:
    """429/418: to'xtash muddatini qo'yadi va qaytaradi (Retry-After; bo'lmasa 429 — 60 s, 418 — 300 s)."""
    try:
        ra = int(retry_after or 0)
    except ValueError:
        ra = 0
    until = time.time() + min(ra or (300 if status == 418 else 60), 6 * 3600)
    if until > _BN_HOLD[kind] + 2:
        log.warning("Binance %s %s — %d s so'rov to'xtatildi (oxirgi 60 s da bizdan %d so'rov)",
                    kind, status, until - time.time(), bn_sent(kind))
    _BN_HOLD[kind] = max(_BN_HOLD[kind], until)
    return _BN_HOLD[kind]


async def _send(client, sfx: str, method: str, url: str, full: str, headers: dict, body):
    """Bitta so'rov; Binance limiti har chiquvchi IP (`sfx`) uchun alohida hisoblanadi."""
    bn = _bn_kind(url)
    if bn:
        w = _BN_HOLD[bn + sfx] - time.time()
        if w > 0 and (method == "GET" or "listenKey" in url):
            raise ApiErr("api", json.dumps({"code": -1003, "msg": f"Binance request limit, retry in {int(w) + 1} s"}))
        _BN_SENT[bn + sfx].append(time.time())
    r = await client.request(method, full, headers=headers, content=body)
    if bn and (r.status_code == 418 or r.status_code == 429 and "-1015" not in r.text):   # -1015 — bitta hisobning order limiti
        until = bn_hold(bn + sfx, r.status_code, r.headers.get("retry-after"))
        if RATE_HOOK and not sfx:
            RATE_HOOK(bn, until)
    return r


def _geo(r) -> bool:
    return r.status_code == 451 or (r.status_code == 403 and "restricted" in r.text.lower())


_PX_OLD: dict = {}        # kalit xeshi → vaqt: kalitning IP ro'yxatida yangi IP yo'q (soatiga bir marta qayta tekshiriladi)
_PX_DOWN = [0.0]          # yangi IP ishlamayapti — shu vaqtgacha eski IP
_PX_RECHECK = 3600


def _px_down(why: str, sec: int) -> None:
    _PX_DOWN[0] = time.time() + sec
    log.warning("Binance alohida IP ishlamadi (%s) — %d s eski IP orqali", why, sec)


async def _px_send(method: str, url: str, full: str, headers: dict, body):
    """727: avval yangi IP; kalit uni tanimasa (-2015) yoki server ishlamasa — eski IP. O'zgartiruvchi so'rov (order) eski IP'dan
    faqat birinchisi aniq bajarilmagan bo'lsa qayta yuboriladi: ulanish o'rnatilmagan yoki Binance o'zi rad etgan."""
    h = hashlib.sha256((headers.get("X-MBX-APIKEY") or "").encode()).hexdigest()[:24]
    write = method != "GET" and "listenKey" not in url
    now = time.time()
    old = h in _PX_OLD and (write or now - _PX_OLD[h] < _PX_RECHECK)
    denied = False
    if not old and now >= _PX_DOWN[0]:
        try:
            r = await _send(_http_px, "@px", method, url, full, headers, body)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ProxyError) as e:
            _px_down(type(e).__name__, 60)
        except (httpx.TimeoutException, httpx.TransportError):
            if write:
                raise                       # javob yo'qolgan bo'lishi mumkin — order ikki marta ketmasin
        else:
            if _geo(r):
                _px_down("hudud cheklovi", 600)
            elif "-2015" in r.text and r.status_code >= 400:
                denied = True
            else:
                _PX_OLD.pop(h, None)
                return r
    r = await _send(_http, "", method, url, full, headers, body)
    if denied and r.status_code < 400:
        if h not in _PX_OLD:
            log.info("Binance: kalitda yangi IP yo'q — eski IP orqali (jami %d ta)", len(_PX_OLD) + 1)
        _PX_OLD[h] = now
    elif not old and not denied and "-2015" in r.text:
        raise ApiErr("net", "proxy")        # yangi IP vaqtincha o'chiq, eskisini kalit tanimaydi — kalit buzilgan emas
    return r


async def _req(method: str, url: str, headers: dict, params: str = "", body: str | None = None) -> object:
    full = url + ("?" + params if params else "")
    try:
        if _http_px is not None and (_bn_kind(url) or url.startswith(SAPI)):
            r = await _px_send(method, url, full, headers, body)
        else:
            r = await _send(_http, "", method, url, full, headers, body)
    except (httpx.TimeoutException, httpx.TransportError) as e:
        raise ApiErr("net", type(e).__name__)
    if _geo(r):
        raise ApiErr("geo", r.text[:200])
    try:
        data = r.json()
    except ValueError:
        if r.status_code in (401, 403):
            raise ApiErr("auth", r.text[:200])
        raise ApiErr("api", f"HTTP {r.status_code}")
    if r.status_code in (401, 403):
        raise ApiErr("auth", json.dumps(data)[:200])
    if r.status_code >= 400:
        raise ApiErr("api", json.dumps(data)[:200])
    return data


def _f(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _hex(secret: str, msg: str) -> str:
    return hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()


def _ms() -> int:
    return int(time.time() * 1000)


# Har birja: spot(k) -> {asset: qty}, fut(k) -> (equity, upnl) | None,
# pos(k) -> [pozitsiya], perms(k) -> withdraw ruxsati bormi (None = noma'lum).
# k = {"key","secret","pass"}.

# ─────────────────────────── Binance ───────────────────────────

async def _bn(k, base, path, extra=None):
    q = urlencode({**(extra or {}), "recvWindow": 10000, "timestamp": _ms()})
    q += "&signature=" + _hex(k["secret"], q)
    d = await _get(base + path, {"X-MBX-APIKEY": k["key"]}, q)
    if isinstance(d, dict) and isinstance(d.get("code"), int) and d["code"] < 0:
        code = d["code"]
        raise ApiErr("auth" if code in (-2014, -2015, -1022, -2008) else "api", d.get("msg", ""))
    return d


async def bn_spot(k):
    d = await _bn(k, "https://api.binance.com", "/api/v3/account", {"omitZeroBalances": "true"})
    return {b["asset"]: _f(b["free"]) + _f(b["locked"]) for b in d.get("balances", [])}


async def bn_fut(k):
    d = await _bn(k, "https://fapi.binance.com", "/fapi/v2/account")
    return _f(d.get("totalMarginBalance")), _f(d.get("totalUnrealizedProfit"))


async def bn_pos(k):
    d = await _bn(k, FAPI, "/fapi/v2/positionRisk")
    if not isinstance(d, list):                       # 636c: noto'g'ri javob — «pozitsiya yo'q» emas, xato
        raise ApiErr("api", "positionRisk")
    out = []
    for p in d if isinstance(d, list) else []:
        amt = _f(p.get("positionAmt"))
        if not amt:
            continue
        out.append({"sym": p["symbol"], "side": "long" if amt > 0 else "short", "qty": abs(amt),
                    "entry": _f(p.get("entryPrice")), "mark": _f(p.get("markPrice")),
                    "upnl": _f(p.get("unRealizedProfit")), "lev": _f(p.get("leverage")),
                    "liq": _f(p.get("liquidationPrice")) or None,
                    "ps": p.get("positionSide") or "BOTH"})
    return out


async def bn_perms(k):
    d = await _bn(k, "https://api.binance.com", "/sapi/v1/account/apiRestrictions")
    return bool(d.get("enableWithdrawals"))


# ─────────────────────────── MEXC ───────────────────────────

async def _mx_spot(k, path, extra=None):
    q = urlencode({**(extra or {}), "recvWindow": 10000, "timestamp": _ms()})
    q += "&signature=" + _hex(k["secret"], q)
    d = await _get("https://api.mexc.com" + path, {"X-MEXC-APIKEY": k["key"]}, q)
    if isinstance(d, dict) and d.get("code") not in (None, 0, 200) and "balances" not in d:
        code = d.get("code")
        raise ApiErr("auth" if code in (700002, 700003, 10072, 700001) else "api", str(d.get("msg", "")))
    return d


async def _mx_fut(k, path, params=None):
    q = urlencode(sorted((params or {}).items()))
    ts = str(_ms())
    sign = _hex(k["secret"], k["key"] + ts + q)
    d = await _get("https://contract.mexc.com" + path,
                   {"ApiKey": k["key"], "Request-Time": ts, "Signature": sign,
                    "Content-Type": "application/json"}, q)
    if not isinstance(d, dict) or not d.get("success"):
        code = d.get("code") if isinstance(d, dict) else None
        msg = str(d.get("message", "") if isinstance(d, dict) else d)
        # 662: «Please enable API Key read access» / «Trading information read access is required» — kalitda
        # fyuchers o'qish ruxsati yo'q (foydalanuvchi sozlamasi). Avval «api» edi: har 2 daqiqada «pozitsiyalar o'qilmadi»
        # deb belgilanib, admin monitoringiga xato bo'lib tushardi.
        perm = "read access" in msg.lower() or "permission" in msg.lower()
        raise ApiErr("auth" if code in (401, 402, 406, 602) else "perm" if perm else "api", msg)
    return d.get("data")


_mx_csize: dict[str, float] = {}
_mx_csize_at = 0.0


async def _mx_contract_size(sym: str) -> float:
    global _mx_csize_at
    if not _mx_csize or time.time() - _mx_csize_at > 3600:
        try:
            d = await _get("https://contract.mexc.com/api/v1/contract/detail", {})
            for c in d.get("data") or []:
                _mx_csize[c["symbol"]] = _f(c.get("contractSize")) or 1.0
            _mx_csize_at = time.time()
        except ApiErr:
            pass
    return _mx_csize.get(sym, 1.0)


async def mx_spot(k):
    d = await _mx_spot(k, "/api/v3/account")
    return {b["asset"]: _f(b["free"]) + _f(b["locked"]) for b in d.get("balances", [])}


async def mx_fut(k):
    d = await _mx_fut(k, "/api/v1/private/account/assets") or []
    for a in d:
        if a.get("currency") == "USDT":
            return _f(a.get("equity")), _f(a.get("unrealized"))
    return 0.0, 0.0


async def mx_pos(k):
    d = await _mx_fut(k, "/api/v1/private/position/open_positions") or []
    out = []
    marks = {}
    for p in d:
        vol = _f(p.get("holdVol"))
        if not vol:
            continue
        sym = p["symbol"]
        if sym not in marks:
            try:
                t = await _get("https://contract.mexc.com/api/v1/contract/ticker", {}, "symbol=" + sym)
                marks[sym] = _f((t.get("data") or {}).get("fairPrice") or (t.get("data") or {}).get("lastPrice"))
            except ApiErr:
                marks[sym] = 0.0
        cs = await _mx_contract_size(sym)
        qty = vol * cs
        side = "long" if p.get("positionType") == 1 else "short"
        entry, mark = _f(p.get("holdAvgPrice") or p.get("openAvgPrice")), marks[sym]
        upnl = (mark - entry) * qty * (1 if side == "long" else -1) if mark else 0.0
        out.append({"sym": sym.replace("_", ""), "side": side, "qty": qty, "entry": entry,
                    "mark": mark or None, "upnl": upnl, "lev": _f(p.get("leverage")),
                    "liq": _f(p.get("liquidatePrice")) or None})
    return out


async def mx_perms(k):
    # `/api/v3/account`dagi `canWithdraw` HISOB holati (kalit ruxsati emas) —
    # unga qarab rad etilsa, faqat-o'qish kaliti ham rad bo'lardi. Noma'lum.
    return None


# ─────────────────────────── Bitget (v2) ───────────────────────────

async def _bg(k, path, params=None):
    q = urlencode(params or {})
    ts = str(_ms())
    pre = ts + "GET" + path + ("?" + q if q else "")
    sign = base64.b64encode(hmac.new(k["secret"].encode(), pre.encode(), hashlib.sha256).digest()).decode()
    d = await _get("https://api.bitget.com" + path,
                   {"ACCESS-KEY": k["key"], "ACCESS-SIGN": sign, "ACCESS-TIMESTAMP": ts,
                    "ACCESS-PASSPHRASE": k.get("pass") or "", "Content-Type": "application/json",
                    "locale": "en-US"}, q)
    if not isinstance(d, dict) or d.get("code") != "00000":
        code = str(d.get("code")) if isinstance(d, dict) else ""
        raise ApiErr("auth" if code in ("40006", "40009", "40012", "40037", "40038") else "api",
                     str(d.get("msg", "") if isinstance(d, dict) else d))
    return d.get("data")


async def bg_spot(k):
    d = await _bg(k, "/api/v2/spot/account/assets") or []
    return {b["coin"].upper(): _f(b.get("available")) + _f(b.get("frozen")) + _f(b.get("locked"))
            for b in d}


async def bg_fut(k):
    d = await _bg(k, "/api/v2/mix/account/accounts", {"productType": "USDT-FUTURES"}) or []
    eq = sum(_f(a.get("usdtEquity") or a.get("accountEquity")) for a in d)
    up = sum(_f(a.get("unrealizedPL")) for a in d)
    return eq, up


async def bg_pos(k):
    d = await _bg(k, "/api/v2/mix/position/all-position",
                  {"productType": "USDT-FUTURES", "marginCoin": "USDT"}) or []
    out = []
    for p in d:
        qty = _f(p.get("total"))
        if not qty:
            continue
        out.append({"sym": p["symbol"].upper(), "side": "long" if p.get("holdSide") == "long" else "short",
                    "qty": qty, "entry": _f(p.get("openPriceAvg")), "mark": _f(p.get("markPrice")) or None,
                    "upnl": _f(p.get("unrealizedPL")), "lev": _f(p.get("leverage")),
                    "liq": _f(p.get("liquidationPrice")) or None,
                    "ps": str(p.get("holdSide") or "").upper() if p.get("posMode") == "hedge_mode" else "BOTH"})
    return out


async def bg_perms(k):
    d = await _bg(k, "/api/v2/spot/account/info") or {}
    auth = [str(a).lower() for a in (d.get("authorities") or [])]
    if not auth:
        return None
    return any("withdraw" in a for a in auth)


# ─────────────────────────── BingX ───────────────────────────

async def _bx(k, path, params=None):
    q = urlencode({**(params or {}), "timestamp": _ms(), "recvWindow": 10000})
    q += "&signature=" + _hex(k["secret"], q)
    d = await _get("https://open-api.bingx.com" + path, {"X-BX-APIKEY": k["key"]}, q)
    if not isinstance(d, dict) or d.get("code") not in (0, "0"):
        code = d.get("code") if isinstance(d, dict) else None
        raise ApiErr("auth" if code in (100001, 100413, 100419, 100410) else "api",
                     str(d.get("msg", "") if isinstance(d, dict) else d))
    return d.get("data")


async def bx_spot(k):
    d = await _bx(k, "/openApi/spot/v1/account/balance") or {}
    return {b["asset"].upper(): _f(b.get("free")) + _f(b.get("locked")) for b in d.get("balances") or []}


async def bx_fut(k):
    d = await _bx(k, "/openApi/swap/v2/user/balance") or {}
    b = d.get("balance") if isinstance(d, dict) else None
    if isinstance(b, list):
        b = next((x for x in b if x.get("asset") == "USDT"), b[0] if b else {})
    b = b or {}
    return _f(b.get("equity")), _f(b.get("unrealizedProfit"))


async def bx_pos(k):
    d = await _bx(k, "/openApi/swap/v2/user/positions") or []
    out = []
    for p in d:
        qty = abs(_f(p.get("positionAmt")))
        if not qty:
            continue
        out.append({"sym": p["symbol"].replace("-", "").upper(),
                    "side": "long" if str(p.get("positionSide")).upper() == "LONG" else "short",
                    "qty": qty, "entry": _f(p.get("avgPrice")), "mark": _f(p.get("markPrice")) or None,
                    "upnl": _f(p.get("unrealizedProfit")), "lev": _f(p.get("leverage")),
                    "liq": _f(p.get("liquidationPrice")) or None,
                    "ps": str(p.get("positionSide") or "BOTH").upper()})
    return out


async def bx_perms(k):
    return None


_IMPL = {
    "binance": (bn_spot, bn_fut, bn_pos, bn_perms),
    "mexc": (mx_spot, mx_fut, mx_pos, mx_perms),
    "bitget": (bg_spot, bg_fut, bg_pos, bg_perms),
    "bingx": (bx_spot, bx_fut, bx_pos, bx_perms),
}       # 357: bitunix — pastda (funksiyalar fayl oxirida), `_IMPL["bitunix"]`


# ─────────────────────────── yuqori daraja ───────────────────────────

async def _prices() -> dict[str, float]:
    import exchange
    try:
        return dict(await exchange.price_list())
    except Exception:
        return {}


async def verify(ex: str, k: dict) -> None:
    """Ulashdan oldin: kalit ishlaydimi (spot balans o'qiladi) va pul yechish ruxsati yo'qmi."""
    spot, _fut, _pos, perms = _IMPL[ex]
    await spot(k)
    try:
        wd = await perms(k)
    except ApiErr as e:
        if e.code in ("auth", "geo"):
            raise
        wd = None
    if wd:
        raise ApiErr("withdraw")


async def snapshot(ex: str, k: dict) -> dict:
    """Spot aktivlar ($ bilan), fyuchers balansi va ochiq pozitsiyalar.
    Spot o'qilmasa — xato (kalit ishlamayapti); fyuchers ixtiyoriy."""
    spot_f, fut_f, pos_f, _ = _IMPL[ex]
    nofut = False
    if ex == "binance":                                # 638: pozitsiyalar oqimdan (tayyor bo'lsa), aks holda oqim ochiladi
        st = _us_live(k)
        _st = _US.get(_us_key(k))
        # 677: kalitda fyuchers ruxsati yo'q (oqim aniqlagan, 30 daq) — fyuchers balansi/pozitsiyalari so'ralmaydi.
        # Avval har 2 daqiqada ruxsatsiz kalit bilan 2 ta fapi so'rov ketardi; umumiy IP band paytida -1003 olardi
        nofut = bool(_st is not None and _st.fail and time.time() - _st.fail < 1800 and _st.k.get("secret") == k.get("secret"))
        if nofut:
            async def fut_f(_k):
                raise ApiErr("perm", "fyuchers ruxsati yo'q")

            async def pos_f(_k):
                raise ApiErr("perm", "fyuchers ruxsati yo'q")
        elif st is not None:
            _p = await _us_marked(st.pos)

            async def pos_f(_k, _p=_p):
                return _p
        else:
            _us_touch(k)
    spot_r, fut_r, pos_r, px = await asyncio.gather(
        spot_f(k), fut_f(k), pos_f(k), _prices(), return_exceptions=True)
    if isinstance(spot_r, BaseException):
        if isinstance(spot_r, ApiErr):
            raise spot_r
        log.warning("%s spot o'qilmadi: %s", ex, type(spot_r).__name__)
        raise ApiErr("api", type(spot_r).__name__)
    px = px if isinstance(px, dict) else {}
    assets = []
    for a, q in spot_r.items():
        if q <= 0:
            continue
        usd = q if a in STABLE else (q * px[a] if a in px else None)
        if usd is not None and usd < 1:
            continue
        assets.append({"a": a, "q": q, "usd": usd})
    assets.sort(key=lambda x: -(x["usd"] or 0))
    spot_usd = sum(x["usd"] or 0 for x in assets)
    fut = None
    if not isinstance(fut_r, BaseException):
        fut = {"eq": fut_r[0], "upnl": fut_r[1]}
    elif not (isinstance(fut_r, ApiErr) and fut_r.code in ("auth", "perm")):
        log.info("%s fyuchers balansi o'qilmadi: %s", ex, fut_r)
    pos = pos_r if not isinstance(pos_r, BaseException) else []
    out = {"ex": ex, "spot_usd": spot_usd, "assets": assets[:40], "fut": fut, "pos": pos,
           "total": spot_usd + (fut["eq"] if fut else 0)}
    # 636c: pozitsiyalar o'qilmadi (masalan Binance IP limiti -1003) — bu «pozitsiya yopildi» EMAS; belgi qo'yiladi,
    # bildirishnoma va ilova oldingi holatni saqlaydi
    if isinstance(pos_r, BaseException) and not (isinstance(pos_r, ApiErr) and pos_r.code in ("auth", "perm")):
        out["pos_err"] = 1
        log.info("%s pozitsiyalar o'qilmadi: %s", ex, pos_r)
    if isinstance(fut_r, BaseException) and not (isinstance(fut_r, ApiErr) and fut_r.code in ("auth", "perm")):
        out["fut_err"] = 1
    if nofut:
        out["nofut"] = 1                           # 677: chaqiruvchi fyuchers orderlarini ham so'ramasin
    if ex in TRADE_EX:
        try:
            out["trade"] = await (TRADE_PERMS.get(ex) or bn_trade_perms)(k)
        except ApiErr:
            out["trade"] = None
    return out


# ─────────────────────────── 328: balans tarixi ───────────────────────────

async def bn_history(k, days: int = 30) -> list:
    """Binance kunlik hisob suratlari (`/sapi/v1/accountSnapshot`, 30 kungacha):
    spot `totalAssetOfBtc` × o'sha kungi BTC narxi (MEXC kunlik shami) + fyuchers
    stable aktivlar `marginBalance`. Natija: [(ts_ms, total, spot, fut)]."""
    import exchange
    days = max(7, min(30, days))
    spot_r, fut_r = await asyncio.gather(
        _bn(k, "https://api.binance.com", "/sapi/v1/accountSnapshot", {"type": "SPOT", "limit": days}),
        _bn(k, "https://api.binance.com", "/sapi/v1/accountSnapshot", {"type": "FUTURES", "limit": days}),
        return_exceptions=True)
    if isinstance(spot_r, BaseException):
        raise spot_r
    spot_btc = {int(v["updateTime"]): _f((v.get("data") or {}).get("totalAssetOfBtc"))
                for v in spot_r.get("snapshotVos") or []}
    fut = {}
    if not isinstance(fut_r, BaseException):
        for v in fut_r.get("snapshotVos") or []:
            fut[int(v["updateTime"]) // 86_400_000] = sum(
                _f(a.get("marginBalance") or a.get("walletBalance"))
                for a in (v.get("data") or {}).get("assets") or [] if a.get("asset") in STABLE)
    if not spot_btc:
        return []
    t0 = min(spot_btc) - 2 * 86_400_000
    try:
        cs = await exchange.klines("BTCUSDT", t0, limit=40, tf="1d", end_ms=max(spot_btc) + 86_400_000)
        btc = {c.open_ms // 86_400_000: float(c.close) for c in cs}
    except Exception:
        btc = {}
    out = []
    for ts, b in sorted(spot_btc.items()):
        day = ts // 86_400_000
        px = btc.get(day) or btc.get(day - 1)
        if px is None and b > 0:
            continue
        sp = b * (px or 0)
        fu = fut.get(day, 0.0)
        out.append((ts, sp + fu, sp, fu))
    return out


async def history(ex: str, k: dict) -> list:
    """Birjaning o'z tarixi (hozircha faqat Binance beradi); qolganlari — bo'sh."""
    if ex == "binance":
        return await bn_history(k)
    return []


# ─────────────────────────── 329: savdolar tarixi ───────────────────────────
QUOTES = ("USDT", "FDUSD", "USDC")


async def bn_fut_trades(k, days: int = 180) -> dict:
    """Fyuchers yopilgan savdolari — `/fapi/v1/income` (REALIZED_PNL, COMMISSION,
    FUNDING_FEE), 7 kunlik oynalar bilan `days` kungacha. Bir yopilishning bir
    nechta fill'i (60 s ichida, bir juftlik) bitta qatorga birlashtiriladi."""
    now = _ms()
    wins = []
    t = now - days * 86_400_000
    while t < now:
        wins.append((t, min(t + 7 * 86_400_000 - 1, now)))
        t += 7 * 86_400_000
    sem = asyncio.Semaphore(4)

    async def one(a, b):
        out, start = [], a
        async with sem:
            for _ in range(5):
                try:
                    d = await _bn(k, "https://fapi.binance.com", "/fapi/v1/income",
                                  {"startTime": start, "endTime": b, "limit": 1000})
                except ApiErr as e:
                    if e.code == "auth":
                        raise
                    return out
                if not isinstance(d, list) or not d:
                    break
                out += d
                if len(d) < 1000:
                    break
                start = int(d[-1]["time"]) + 1
        return out

    res = await asyncio.gather(*(one(a, b) for a, b in wins), return_exceptions=True)
    for r in res:
        if isinstance(r, ApiErr) and r.code == "auth":
            raise r
    rows = [x for r in res if isinstance(r, list) for x in r]
    rows.sort(key=lambda x: int(x.get("time") or 0))
    events, by_trade, funding = [], {}, 0.0
    for x in rows:
        typ, sym, tm = x.get("incomeType"), x.get("symbol") or "", int(x.get("time") or 0)
        val = _f(x.get("income"))
        if typ == "FUNDING_FEE":
            funding += val
        elif typ == "REALIZED_PNL":
            ev = events[-1] if events else None
            if not (ev and ev["sym"] == sym and tm - ev["t"] <= 60_000):
                ev = {"sym": sym, "t": tm, "pnl": 0.0, "fee": 0.0, "n": 0}
                events.append(ev)
            ev["pnl"] += val
            ev["n"] += 1
            ev["t"] = tm
            if x.get("tradeId"):
                by_trade[(sym, str(x["tradeId"]))] = ev
    for x in rows:
        if x.get("incomeType") == "COMMISSION":
            ev = by_trade.get((x.get("symbol") or "", str(x.get("tradeId") or "")))
            if ev is not None:
                ev["fee"] += _f(x.get("income"))
    events.reverse()
    pnl = sum(e["pnl"] for e in events)
    fees = sum(_f(x.get("income")) for x in rows if x.get("incomeType") == "COMMISSION")
    wins_n = sum(1 for e in events if e["pnl"] > 0)
    return {"items": events[:500], "pnl": pnl, "fees": fees, "funding": funding,
            "n": len(events), "wins": wins_n, "days": days}


async def bn_spot_trades(k) -> dict:
    """Spot savdolar — `/api/v3/myTrades` faqat juftlik bo'yicha. Nomzodlar: hozirgi
    va oxirgi 30 kun ichida hisobda bo'lgan aktivlar × USDT/FDUSD/USDC.
    Fill'lar `orderId` bo'yicha bitta qatorga birlashtiriladi."""
    assets = set()
    try:
        for a, q in (await bn_spot(k)).items():
            if q > 0:
                assets.add(a)
    except ApiErr as e:
        if e.code == "auth":
            raise
    try:
        snap = await _bn(k, "https://api.binance.com", "/sapi/v1/accountSnapshot",
                         {"type": "SPOT", "limit": 30})
        for v in snap.get("snapshotVos") or []:
            for b in (v.get("data") or {}).get("balances") or []:
                if _f(b.get("free")) + _f(b.get("locked")) > 0:
                    assets.add(b.get("asset"))
    except ApiErr:
        pass
    assets = {a for a in assets if a and a not in STABLE and a not in ("BNB_OLD",)}
    pairs = [a + q for a in sorted(assets)[:40] for q in QUOTES]
    sem = asyncio.Semaphore(5)

    async def one(sym):
        async with sem:
            try:
                return await _bn(k, "https://api.binance.com", "/api/v3/myTrades",
                                 {"symbol": sym, "limit": 1000})
            except ApiErr as e:
                if e.code == "auth":
                    raise
                return []
    res = await asyncio.gather(*(one(p) for p in pairs), return_exceptions=True)
    for r in res:
        if isinstance(r, ApiErr) and r.code == "auth":
            raise r
    orders = {}
    for r in res:
        if not isinstance(r, list):
            continue
        for x in r:
            key = (x.get("symbol"), x.get("orderId"))
            o = orders.get(key)
            if o is None:
                o = orders[key] = {"sym": x.get("symbol"), "side": "buy" if x.get("isBuyer") else "sell",
                                   "qty": 0.0, "quote": 0.0, "t": 0, "fee": 0.0, "fee_a": x.get("commissionAsset")}
            o["qty"] += _f(x.get("qty"))
            o["quote"] += _f(x.get("quoteQty"))
            o["fee"] += _f(x.get("commission"))
            o["t"] = max(o["t"], int(x.get("time") or 0))
    items = sorted(orders.values(), key=lambda o: -o["t"])
    for o in items:
        o["price"] = o["quote"] / o["qty"] if o["qty"] else 0.0
    return {"items": items[:500], "n": len(items), "pairs": len(pairs)}


async def trades(ex: str, k: dict) -> dict | None:
    """Savdolar tarixi (hozircha faqat Binance). None — birja qo'llab-quvvatlanmaydi."""
    if ex != "binance":
        return None
    fut, spot = await asyncio.gather(bn_fut_trades(k), bn_spot_trades(k), return_exceptions=True)
    for r in (fut, spot):
        if isinstance(r, ApiErr) and r.code in ("auth", "geo"):
            raise r
    return {"fut": fut if isinstance(fut, dict) else None,
            "spot": spot if isinstance(spot, dict) else None}


# ─────────────────────────── 330: savdo (Binance Spot + USDT-M Futures) ───────────────────────────
# Real pul. Har amal: ruxsat tekshiruvi (apiRestrictions), birja filtrlari bo'yicha
# yaxlitlash (LOT_SIZE/PRICE_FILTER), xatoda birjaning o'z xabari qaytariladi.
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

TRADE_EX = ("binance", "bitget", "bingx", "mexc", "bitunix", "bybit")   # 355: hammasida savdo
SAPI = "https://api.binance.com"
FAPI = "https://fapi.binance.com"


async def _bn_send(k, base, path, method, params) -> object:
    q = urlencode({**params, "recvWindow": 10000, "timestamp": _ms()})
    q += "&signature=" + _hex(k["secret"], q)
    d = await _req(method, base + path, {"X-MBX-APIKEY": k["key"]}, q)
    if isinstance(d, dict) and isinstance(d.get("code"), int) and d["code"] < 0:
        raise ApiErr("auth" if d["code"] in (-2014, -2015, -1022, -2008) else "api",
                     json.dumps(d)[:200])
    return d


async def bn_trade_perms(k) -> dict:
    d = await _bn(k, SAPI, "/sapi/v1/account/apiRestrictions")
    return {"spot": bool(d.get("enableSpotAndMarginTrading")), "fut": bool(d.get("enableFutures"))}


def _dec(x) -> Decimal:
    return Decimal(str(x))


def _floor(x, step) -> Decimal:
    st = _dec(step)
    if st <= 0:
        return _dec(x)
    return (_dec(x) / st).to_integral_value(ROUND_DOWN) * st


def _round(x, step) -> Decimal:
    st = _dec(step)
    if st <= 0:
        return _dec(x)
    return (_dec(x) / st).to_integral_value(ROUND_HALF_UP) * st


def _s(d: Decimal) -> str:
    t = format(d.normalize(), "f")
    return t if t not in ("-0",) else "0"


_FX: dict = {}           # (mkt, sym) -> (ts, filters)
_FX_FUT_AT = 0.0


def _parse_filters(sym_info: dict) -> dict:
    out = {"step": 0.0, "min_qty": 0.0, "mstep": 0.0, "tick": 0.0, "min_notional": 0.0,
           "base": sym_info.get("baseAsset"), "quote": sym_info.get("quoteAsset"),
           "status": sym_info.get("status")}
    for f in sym_info.get("filters") or []:
        t = f.get("filterType")
        if t == "LOT_SIZE":
            out["step"], out["min_qty"] = _f(f.get("stepSize")), _f(f.get("minQty"))
        elif t == "MARKET_LOT_SIZE":
            out["mstep"] = _f(f.get("stepSize"))
        elif t == "PRICE_FILTER":
            out["tick"] = _f(f.get("tickSize"))
        elif t in ("MIN_NOTIONAL", "NOTIONAL"):
            out["min_notional"] = _f(f.get("minNotional") or f.get("notional"))
    if not out["mstep"]:
        out["mstep"] = out["step"]
    return out


async def bn_filters(mkt: str, sym: str) -> dict:
    global _FX_FUT_AT
    now = time.time()
    hit = _FX.get((mkt, sym))
    if hit and now - hit[0] < 3600:
        return hit[1]
    if mkt == "spot":
        d = await _get(SAPI + "/api/v3/exchangeInfo", {}, "symbol=" + sym)
        lst = d.get("symbols") or []
        if not lst:
            raise ApiErr("api", f"{sym}: Binance Spot'da bunday juftlik yo'q")
        fx = _parse_filters(lst[0])
        _FX[(mkt, sym)] = (now, fx)
        return fx
    if now - _FX_FUT_AT > 3600 or not any(k[0] == "fut" for k in _FX):
        d = await _get(FAPI + "/fapi/v1/exchangeInfo", {})
        for si in d.get("symbols") or []:
            _FX[("fut", si["symbol"])] = (now, _parse_filters(si))
        _FX_FUT_AT = now
    hit = _FX.get(("fut", sym))
    if not hit:
        raise ApiErr("api", f"{sym}: Binance Futures'da bunday juftlik yo'q")
    return hit[1]


async def _bn_price(mkt: str, sym: str) -> float:
    if mkt == "spot":
        d = await _get(SAPI + "/api/v3/ticker/price", {}, "symbol=" + sym)
        return _f(d.get("price"))
    d = await _get(FAPI + "/fapi/v1/premiumIndex", {}, "symbol=" + sym)
    return _f(d.get("markPrice"))


async def _bn_dual(k) -> bool:
    d = await _bn(k, FAPI, "/fapi/v1/positionSide/dual")
    return bool(d.get("dualSidePosition"))


def _sym(a) -> str:
    s = str(a.get("sym") or "").upper().replace("/", "").replace("-", "")
    if not s.isascii() or not s.isalnum() or not (1 <= len(s) <= 20):
        raise ApiErr("bad", "symbol")
    s = s if s.endswith(("USDT", "USDC", "FDUSD")) and len(s) > 5 else s + "USDT"
    if len(s) > 24:
        raise ApiErr("bad", "symbol")
    return s


def _bn_oid(a) -> int:
    """589: order/algo ID — butun son, float'siz (Binance algoId 1e15 dan katta bo'lishi mumkin;
    avval `_pos` (hi=1e15) rad etardi va eski TP/SL bekor qilinmay -4130 chiqardi)."""
    v = str(a.get("id") or "").strip()
    if not v.isdigit() or len(v) > 20 or int(v) <= 0:
        raise ApiErr("bad", "id")
    return int(v)


def _pos(a, key, required=True, lo=0.0, hi=1e15) -> float | None:
    v = a.get(key)
    if v in (None, ""):
        if required:
            raise ApiErr("bad", key)
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ApiErr("bad", key)
    if not (lo < x <= hi):
        raise ApiErr("bad", key)
    return x


def _need(perms: dict, mkt: str):
    if not perms.get(mkt):
        raise ApiErr("noperm", mkt)


async def bn_info(k, a) -> dict:
    """Savdo formasi uchun: narx, filtrlar, mavjud mablag', joriy leveraj, rejim."""
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    fx, px, perms = await asyncio.gather(bn_filters(mkt, sym), _bn_price(mkt, sym), bn_trade_perms(k))
    out = {"mkt": mkt, "sym": sym, "price": px, "fx": fx, "perm": perms}
    if mkt == "spot":
        bal = await bn_spot(k)
        out["avail"] = {"quote": bal.get(fx["quote"], 0.0), "base": bal.get(fx["base"], 0.0)}
    else:
        acc, pr, dual = await asyncio.gather(
            _bn(k, FAPI, "/fapi/v2/account"),
            _bn(k, FAPI, "/fapi/v2/positionRisk", {"symbol": sym}),
            _bn_dual(k))
        out["avail"] = {"quote": _f(acc.get("availableBalance"))}
        out["lev"] = int(_f((pr[0] if isinstance(pr, list) and pr else {}).get("leverage")) or 0) or None
        out["dual"] = dual
    return out


async def bn_spot_order(k, a) -> dict:
    _need(await bn_trade_perms(k), "spot")
    sym = _sym(a)
    side = "BUY" if a.get("side") == "buy" else "SELL"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    fx = await bn_filters("spot", sym)
    p = {"symbol": sym, "side": side, "type": typ, "newOrderRespType": "RESULT"}
    if typ == "LIMIT":
        price = _round(_pos(a, "price"), fx["tick"])
        p["price"], p["timeInForce"] = _s(price), "GTC"
        if side == "BUY" and a.get("qty") in (None, ""):
            qty = _floor(_dec(_pos(a, "quote")) / price, fx["step"])
        else:
            qty = _floor(_pos(a, "qty"), fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        p["quantity"] = _s(qty)
    elif side == "BUY" and a.get("qty") in (None, ""):
        p["quoteOrderQty"] = _s(_floor(_pos(a, "quote"), "0.01"))
    else:
        qty = _floor(_pos(a, "qty"), fx["mstep"] or fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        p["quantity"] = _s(qty)
    d = await _bn_send(k, SAPI, "/api/v3/order", "POST", p)
    return {"id": d.get("orderId"), "status": d.get("status"), "filled": _f(d.get("executedQty")),
            "quote": _f(d.get("cummulativeQuoteQty")), "sym": sym, "side": side.lower(), "type": typ.lower()}


async def bn_spot_open(k, a=None) -> list:
    d = await _bn(k, SAPI, "/api/v3/openOrders")
    return [{"sym": o["symbol"], "id": o["orderId"], "side": o["side"].lower(), "type": o["type"].lower(),
             "price": _f(o.get("price")), "qty": _f(o.get("origQty")), "filled": _f(o.get("executedQty")),
             "t": int(o.get("time") or 0)} for o in (d if isinstance(d, list) else [])]


async def bn_spot_cancel(k, a) -> dict:
    sym = _sym(a)
    oid = _bn_oid(a)
    d = await _bn_send(k, SAPI, "/api/v3/order", "DELETE", {"symbol": sym, "orderId": oid})
    return {"id": d.get("orderId"), "status": d.get("status")}


async def _bn_cond(k, sym, side_close, typ, trigger, ps=None) -> dict:
    """Shartli yopish orderi (TP/SL, closePosition). 2025-12 dan Binance shartli
    orderlarni Algo API'ga ko'chirgan — avval o'sha, endpoint bo'lmasa eski usul."""
    p = {"algoType": "CONDITIONAL", "symbol": sym, "side": side_close, "type": typ,
         "triggerPrice": trigger, "closePosition": "true", "workingType": "MARK_PRICE"}
    if ps and ps != "BOTH":
        p["positionSide"] = ps
    try:
        return await _bn_send(k, FAPI, "/fapi/v1/algoOrder", "POST", p)
    except ApiErr as e:
        if e.code == "auth" or not ("404" in e.text or "Not Found" in e.text or "-1102" in e.text
                                    or "-1100" in e.text):
            raise
    p2 = {"symbol": sym, "side": side_close, "type": typ, "stopPrice": trigger,
          "closePosition": "true", "workingType": "MARK_PRICE"}
    if ps and ps != "BOTH":
        p2["positionSide"] = ps
    return await _bn_send(k, FAPI, "/fapi/v1/order", "POST", p2)


async def _bn_set_tpsl(k, sym, side, tp, sl, ps, fx) -> list:
    """side — pozitsiya tomoni (long/short). Xatolar ro'yxat bo'lib qaytadi (asosiy order bekor bo'lmaydi)."""
    close = "SELL" if side == "long" else "BUY"
    warn = []
    for typ, val in (("TAKE_PROFIT_MARKET", tp), ("STOP_MARKET", sl)):
        if val is None:
            continue
        try:
            await _bn_cond(k, sym, close, typ, _s(_round(val, fx["tick"])), ps)
        except ApiErr as e:
            warn.append(("TP" if typ.startswith("TAKE") else "SL") + ": " + e.text[:120])
    return warn


async def bn_fut_order(k, a) -> dict:
    _need(await bn_trade_perms(k), "fut")
    sym = _sym(a)
    side = "long" if a.get("side") == "long" else "short"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    margin = _pos(a, "margin")
    lev = int(_pos(a, "lev", hi=125))
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    fx, dual = await asyncio.gather(bn_filters("fut", sym), _bn_dual(k))
    await _bn_send(k, FAPI, "/fapi/v1/leverage", "POST", {"symbol": sym, "leverage": lev})
    if typ == "LIMIT":
        price = _round(_pos(a, "price"), fx["tick"])
    else:
        price = _dec(await _bn_price("fut", sym))
    if price <= 0:
        raise ApiErr("api", "price")
    qty = _floor(_dec(margin) * lev / price, fx["mstep"] if typ == "MARKET" else fx["step"])
    if qty <= 0 or float(qty) < fx["min_qty"]:
        raise ApiErr("small", f"min {fx['min_qty']}")
    ps = ("LONG" if side == "long" else "SHORT") if dual else None
    p = {"symbol": sym, "side": "BUY" if side == "long" else "SELL", "type": typ,
         "quantity": _s(qty), "newOrderRespType": "RESULT"}
    if typ == "LIMIT":
        p["price"], p["timeInForce"] = _s(price), "GTC"
    if ps:
        p["positionSide"] = ps
    d = await _bn_send(k, FAPI, "/fapi/v1/order", "POST", p)
    warn = await _bn_set_tpsl(k, sym, side, tp, sl, ps or "BOTH", fx) if (tp or sl) else []
    return {"id": d.get("orderId"), "status": d.get("status"), "qty": float(qty),
            "avg": _f(d.get("avgPrice")), "sym": sym, "side": side, "type": typ.lower(),
            "lev": lev, "warn": warn}


async def _bn_position(k, sym, ps=None) -> dict | None:
    pr = await _bn(k, FAPI, "/fapi/v2/positionRisk", {"symbol": sym})
    for p in pr if isinstance(pr, list) else []:
        if _f(p.get("positionAmt")) and (not ps or ps == "BOTH" or p.get("positionSide") == ps):
            return p
    return None


async def bn_fut_close(k, a) -> dict:
    _need(await bn_trade_perms(k), "fut")
    sym = _sym(a)
    frac = _pos(a, "frac", hi=1.0)
    ps = str(a.get("ps") or "BOTH").upper()
    p = await _bn_position(k, sym, ps)
    if p is None:
        raise ApiErr("nopos", sym)
    amt = _dec(p["positionAmt"])
    fx = await bn_filters("fut", sym)
    qty = abs(amt) if frac >= 0.999 else _floor(abs(amt) * _dec(frac), fx["mstep"])
    if qty <= 0:
        raise ApiErr("small", "qty")
    o = {"symbol": sym, "side": "SELL" if amt > 0 else "BUY", "type": "MARKET",
         "quantity": _s(qty), "newOrderRespType": "RESULT"}
    pps = p.get("positionSide") or "BOTH"
    if pps != "BOTH":
        o["positionSide"] = pps
    else:
        o["reduceOnly"] = "true"
    d = await _bn_send(k, FAPI, "/fapi/v1/order", "POST", o)
    return {"id": d.get("orderId"), "status": d.get("status"), "qty": float(qty),
            "avg": _f(d.get("avgPrice")), "sym": sym}


async def bn_fut_open(k, a=None) -> list:
    reg, alg = await asyncio.gather(_bn(k, FAPI, "/fapi/v1/openOrders"),
                                    _bn(k, FAPI, "/fapi/v1/openAlgoOrders"), return_exceptions=True)
    if isinstance(reg, BaseException):               # 638: orderlar o'qilmadi — «order yo'q» emas, xato
        raise reg if isinstance(reg, ApiErr) else ApiErr("api", type(reg).__name__)
    out = []
    for o in reg if isinstance(reg, list) else []:
        out.append({"sym": o["symbol"], "id": o["orderId"], "algo": False, "side": o["side"].lower(),
                    "type": o.get("type", "").lower(), "price": _f(o.get("price")),
                    "trigger": _f(o.get("stopPrice")) or None, "qty": _f(o.get("origQty")),
                    "close": bool(o.get("closePosition")), "ps": o.get("positionSide") or "BOTH",
                    "t": int(o.get("time") or 0)})
    lst = alg if isinstance(alg, list) else (alg.get("orders") or alg.get("data") or []) if isinstance(alg, dict) else []
    for o in lst:
        out.append({"sym": o.get("symbol"), "id": str(o.get("algoId")), "algo": True,   # 589: JS'da aniqlik yo'qolmasin
                    "side": str(o.get("side") or "").lower(),
                    "type": str(o.get("orderType") or o.get("type") or "").lower(),
                    "price": _f(o.get("price")), "trigger": _f(o.get("triggerPrice") or o.get("stopPrice")) or None,
                    "qty": _f(o.get("quantity")), "close": str(o.get("closePosition")).lower() == "true",
                    "ps": o.get("positionSide") or "BOTH", "t": int(o.get("createTime") or 0)})
    out.sort(key=lambda x: -x["t"])
    return out


async def bn_fut_cancel(k, a) -> dict:
    sym = _sym(a)
    oid = _bn_oid(a)
    if a.get("algo"):
        d = await _bn_send(k, FAPI, "/fapi/v1/algoOrder", "DELETE", {"algoId": oid})
    else:
        d = await _bn_send(k, FAPI, "/fapi/v1/order", "DELETE", {"symbol": sym, "orderId": oid})
    return {"id": oid, "status": (d or {}).get("status") if isinstance(d, dict) else None}


async def bn_fut_tpsl(k, a) -> dict:
    """Pozitsiya TP/SL: eski TP/SL (closePosition shartli orderlar) bekor qilinadi,
    berilganlari yangidan qo'yiladi. Bo'sh — olib tashlanadi."""
    _need(await bn_trade_perms(k), "fut")
    sym = _sym(a)
    ps = str(a.get("ps") or "BOTH").upper()
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    p = await _bn_position(k, sym, ps)
    if p is None:
        raise ApiErr("nopos", sym)
    side = "long" if _f(p["positionAmt"]) > 0 else "short"
    pps = p.get("positionSide") or "BOTH"
    for o in await bn_fut_open(k):
        if o["sym"] == sym and o["trigger"] and (o["close"] or o["type"] in ("take_profit_market", "stop_market")) \
                and (pps == "BOTH" or o["ps"] == pps):
            try:
                await bn_fut_cancel(k, {"sym": sym, "id": o["id"], "algo": o["algo"]})
            except ApiErr as e:
                log.info("Eski TP/SL bekor qilinmadi (%s): %s", sym, e.text[:120])
    fx = await bn_filters("fut", sym)
    warn = await _bn_set_tpsl(k, sym, side, tp, sl, pps, fx)
    return {"sym": sym, "tp": tp, "sl": sl, "warn": warn}


async def bn_depth(k, a) -> dict:
    """339: order book (10 daraja) + 24 soatlik o'zgarish — ochiq ma'lumot, imzosiz."""
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    if mkt == "spot":
        d, t = await asyncio.gather(_get(SAPI + "/api/v3/depth", {}, f"symbol={sym}&limit=10"),
                                    _get(SAPI + "/api/v3/ticker/24hr", {}, f"symbol={sym}"))
    else:
        d, t = await asyncio.gather(_get(FAPI + "/fapi/v1/depth", {}, f"symbol={sym}&limit=10"),
                                    _get(FAPI + "/fapi/v1/ticker/24hr", {}, f"symbol={sym}"))
    cv = lambda L: [[_f(x[0]), _f(x[1])] for x in (L or [])[:10]]
    return {"sym": sym, "mkt": mkt, "bids": cv(d.get("bids")), "asks": cv(d.get("asks")),
            "last": _f(t.get("lastPrice")), "chg": _f(t.get("priceChangePercent"))}


async def bn_fut_modify(k, a) -> dict:
    """342: futures limit order narxini o'zgartirish (grafikda chiziqni surish) — PUT /fapi/v1/order."""
    _need(await bn_trade_perms(k), "fut")
    sym = _sym(a)
    oid = _bn_oid(a)
    fx = await bn_filters("fut", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    o = await _bn(k, FAPI, "/fapi/v1/order", {"symbol": sym, "orderId": oid})
    if str(o.get("type")).upper() != "LIMIT":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    d = await _bn_send(k, FAPI, "/fapi/v1/order", "PUT", {
        "symbol": sym, "orderId": oid, "side": o["side"], "quantity": o["origQty"], "price": price})
    return {"id": oid, "price": _f(price), "status": (d or {}).get("status") if isinstance(d, dict) else None}


async def bn_spot_modify(k, a) -> dict:
    """342: spot limit order narxini o'zgartirish — cancelReplace (bekor qilish + yangi, bir so'rovda)."""
    _need(await bn_trade_perms(k), "spot")
    sym = _sym(a)
    oid = _bn_oid(a)
    fx = await bn_filters("spot", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    o = await _bn(k, SAPI, "/api/v3/order", {"symbol": sym, "orderId": oid})
    if str(o.get("type")).upper() not in ("LIMIT", "LIMIT_MAKER"):
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    qty = _floor(_f(o.get("origQty")) - _f(o.get("executedQty")), fx["step"])
    if qty <= 0:
        raise ApiErr("small", sym)
    d = await _bn_send(k, SAPI, "/api/v3/order/cancelReplace", "POST", {
        "symbol": sym, "side": o["side"], "type": "LIMIT", "timeInForce": "GTC",
        "cancelReplaceMode": "STOP_ON_FAILURE", "cancelOrderId": oid,
        "quantity": _s(qty), "price": price})
    nr = (d or {}).get("newOrderResponse") or {} if isinstance(d, dict) else {}
    return {"id": nr.get("orderId"), "price": _f(price), "status": nr.get("status")}


# ─── 343: boshqa birjalar order book'i (ochiq, imzosiz) — Savdo ekrani uchun ───
def _lv(L, mul=1.0) -> list:
    out = []
    for x in L or []:
        try:
            p, q = float(x[0]), float(x[1]) * mul
        except (TypeError, ValueError, IndexError):
            continue
        if p > 0:
            out.append([p, q])
    return out


def _book(sym, mkt, bids, asks, last, chg) -> dict:
    bids = sorted(bids, key=lambda x: -x[0])[:10]
    asks = sorted(asks, key=lambda x: x[0])[:10]
    if not last and bids and asks:
        last = (bids[0][0] + asks[0][0]) / 2
    return {"sym": sym, "mkt": mkt, "bids": bids, "asks": asks, "last": last, "chg": round(chg or 0.0, 2)}


def _chg(last, opn, ratio=None) -> float:
    last, opn = _f(last), _f(opn)
    if last and opn:
        return (last / opn - 1) * 100
    return _f(ratio) * 100 if ratio is not None else 0.0


def _data(d):
    return d.get("data") if isinstance(d, dict) else None


def _first(x):
    return (x[0] if x else {}) if isinstance(x, list) else (x or {})


BGAPI, MXAPI, MXFAPI, BXAPI = ("https://api.bitget.com", "https://api.mexc.com",
                               "https://contract.mexc.com", "https://open-api.bingx.com")


async def bg_depth(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    if mkt == "spot":
        d, t = await asyncio.gather(_get(BGAPI + "/api/v2/spot/market/orderbook", {}, f"symbol={sym}&type=step0&limit=15"),
                                    _get(BGAPI + "/api/v2/spot/market/tickers", {}, f"symbol={sym}"))
    else:
        q = f"symbol={sym}&productType=USDT-FUTURES"
        d, t = await asyncio.gather(_get(BGAPI + "/api/v2/mix/market/merge-depth", {}, q + "&limit=15"),
                                    _get(BGAPI + "/api/v2/mix/market/ticker", {}, q))
    b, tk = _data(d) or {}, _first(_data(t))
    if not b:
        raise ApiErr("api", json.dumps(d)[:200])
    return _book(sym, mkt, _lv(b.get("bids")), _lv(b.get("asks")), _f(tk.get("lastPr")),
                 _chg(tk.get("lastPr"), tk.get("open") or tk.get("open24h"), tk.get("change24h")))


async def mx_depth(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    if mkt == "spot":
        d, t = await asyncio.gather(_get(MXAPI + "/api/v3/depth", {}, f"symbol={sym}&limit=10"),
                                    _get(MXAPI + "/api/v3/ticker/24hr", {}, f"symbol={sym}"))
        if not isinstance(d, dict) or "bids" not in d:
            raise ApiErr("api", json.dumps(d)[:200])
        return _book(sym, mkt, _lv(d.get("bids")), _lv(d.get("asks")), _f(t.get("lastPrice")),
                     _chg(t.get("lastPrice"), t.get("openPrice"), t.get("priceChangePercent")))
    cs = sym[:-4] + "_USDT"
    d, t = await asyncio.gather(_get(MXFAPI + "/api/v1/contract/depth/" + cs, {}, "limit=10"),
                                _get(MXFAPI + "/api/v1/contract/ticker", {}, "symbol=" + cs))
    b, tk = _data(d) or {}, _first(_data(t))
    if not b:
        raise ApiErr("api", json.dumps(d)[:200])
    m = await _mx_contract_size(cs)
    return _book(sym, mkt, _lv(b.get("bids"), m), _lv(b.get("asks"), m), _f(tk.get("lastPrice")),
                 _chg(None, None, tk.get("riseFallRate")))


async def bx_depth(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    bs = sym[:-4] + "-" + sym[-4:]
    ts = f"&timestamp={_ms()}"
    if mkt == "spot":
        d, t = await asyncio.gather(_get(BXAPI + "/openApi/spot/v1/market/depth", {}, f"symbol={bs}&limit=10" + ts),
                                    _get(BXAPI + "/openApi/spot/v1/ticker/24hr", {}, f"symbol={bs}" + ts))
    else:
        d, t = await asyncio.gather(_get(BXAPI + "/openApi/swap/v2/quote/depth", {}, f"symbol={bs}&limit=10" + ts),
                                    _get(BXAPI + "/openApi/swap/v2/quote/ticker", {}, f"symbol={bs}" + ts))
    b, tk = _data(d) or {}, _first(_data(t))
    if not b:
        raise ApiErr("api", json.dumps(d)[:200])
    pc = str(tk.get("priceChangePercent") or "").rstrip("%")
    return _book(sym, mkt, _lv(b.get("bids")), _lv(b.get("asks")), _f(tk.get("lastPrice")),
                 _chg(tk.get("lastPrice"), tk.get("openPrice"), (_f(pc) / 100) if pc else None))


DEPTH_EX = {"binance": None, "bitget": bg_depth, "mexc": mx_depth, "bingx": bx_depth}   # + bitunix (357)


# ═══════════════════ 355: Bitget, BingX, MEXC — ilova ichida savdo (Binance bilan teng) ═══════════════════
# Javob shakllari Binance'nikidek: info {mkt,sym,price,fx,perm,avail,lev,dual}, order {id,status,...,warn},
# open [{sym,id,algo,side,type,price,trigger,qty,close,ps,t,filled}]. Order ID — MATN (Bitget/BingX 19 xonali).

def _oid(a) -> str:
    v = str(a.get("id") or "").strip()
    if not v or len(v) > 40 or not all(ch.isalnum() or ch in "_-" for ch in v) or not v.isascii():
        raise ApiErr("bad", "id")
    return v


def _prec_step(p) -> float:
    """Aniqlik (xonalar soni) → qadam: 4 → 0.0001."""
    try:
        n = int(float(p))
    except (TypeError, ValueError):
        return 0.0
    return 10 ** (-n) if n >= 0 else 0.0


async def _xprice(ex: str, mkt: str, sym: str) -> float:
    d = await DEPTH_EX[ex](None, {"mkt": mkt, "sym": sym})
    return _f(d.get("last"))


# ─────────────── Bitget v2 (yozish: JSON body bilan imzo) ───────────────

async def _bg_send(k, path, body: dict | None = None, method="POST", params: dict | None = None):
    q = urlencode(params or {})
    raw = json.dumps(body or {}, separators=(",", ":")) if method != "GET" else ""
    ts = str(_ms())
    pre = ts + method + path + ("?" + q if q else "") + raw
    sign = base64.b64encode(hmac.new(k["secret"].encode(), pre.encode(), hashlib.sha256).digest()).decode()
    d = await _req(method, "https://api.bitget.com" + path,
                   {"ACCESS-KEY": k["key"], "ACCESS-SIGN": sign, "ACCESS-TIMESTAMP": ts,
                    "ACCESS-PASSPHRASE": k.get("pass") or "", "Content-Type": "application/json",
                    "locale": "en-US"}, q, raw or None)
    if not isinstance(d, dict) or d.get("code") != "00000":
        code = str(d.get("code")) if isinstance(d, dict) else ""
        raise ApiErr("auth" if code in ("40006", "40009", "40012", "40037", "40038", "40014") else "api",
                     json.dumps(d)[:200] if isinstance(d, dict) else str(d)[:200])
    return d.get("data")


_BG_PT = {"productType": "USDT-FUTURES"}


async def bg_trade_perms(k) -> dict:
    try:
        d = await _bg(k, "/api/v2/spot/account/info") or {}
    except ApiErr as e:
        if e.code == "auth":
            raise
        return {"spot": True, "fut": True}
    auth = [str(a).lower() for a in (d.get("authorities") or [])]
    if not auth:
        return {"spot": True, "fut": True}
    spot = any(a in ("stow", "trade", "spot_trade") or a.startswith("stow") for a in auth)
    fut = any(a in ("coow", "trade", "contract_trade", "mix_trade") or a.startswith("coow") for a in auth)
    return {"spot": spot, "fut": fut}


async def bg_filters(mkt: str, sym: str) -> dict:
    hit = _FX.get(("bg" + mkt, sym))
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    if mkt == "spot":
        d = await _get("https://api.bitget.com/api/v2/spot/public/symbols", {}, "symbol=" + sym)
        lst = d.get("data") or []
        if not lst:
            raise ApiErr("api", f"{sym}: Bitget Spot'da bunday juftlik yo'q")
        s = lst[0]
        fx = {"step": _prec_step(s.get("quantityPrecision")), "tick": _prec_step(s.get("pricePrecision")),
              "min_qty": _f(s.get("minTradeAmount")), "min_notional": _f(s.get("minTradeUSDT")),
              "base": s.get("baseCoin"), "quote": s.get("quoteCoin")}
    else:
        d = await _get("https://api.bitget.com/api/v2/mix/market/contracts", {},
                       urlencode({**_BG_PT, "symbol": sym}))
        lst = d.get("data") or []
        if not lst:
            raise ApiErr("api", f"{sym}: Bitget Futures'da bunday juftlik yo'q")
        s = lst[0]
        mult = _f(s.get("sizeMultiplier")) or _prec_step(s.get("volumePlace"))
        fx = {"step": mult, "tick": _prec_step(s.get("pricePlace")) * (_f(s.get("priceEndStep")) or 1),
              "min_qty": _f(s.get("minTradeNum")), "min_notional": _f(s.get("minTradeUSDT")),
              "base": s.get("baseCoin"), "quote": "USDT"}
    fx["mstep"] = fx["step"]
    _FX[("bg" + mkt, sym)] = (time.time(), fx)
    return fx


async def _bg_facc(k, sym) -> dict:
    return await _bg(k, "/api/v2/mix/account/account", {**_BG_PT, "symbol": sym, "marginCoin": "USDT"}) or {}


async def bg_info(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    fx, px, perms = await asyncio.gather(bg_filters(mkt, sym), _xprice("bitget", mkt, sym), bg_trade_perms(k))
    out = {"mkt": mkt, "sym": sym, "price": px, "fx": fx, "perm": perms}
    if mkt == "spot":
        bal = await bg_spot(k)
        out["avail"] = {"quote": bal.get(fx["quote"] or "USDT", 0.0), "base": bal.get(fx["base"] or "", 0.0)}
    else:
        acc = await _bg_facc(k, sym)
        out["avail"] = {"quote": _f(acc.get("crossedMaxAvailable") or acc.get("available"))}
        out["lev"] = int(_f(acc.get("crossedMarginLeverage") or acc.get("fixedLongLeverage"))) or None
        out["dual"] = acc.get("posMode") == "hedge_mode"
    return out


async def bg_spot_order(k, a) -> dict:
    _need(await bg_trade_perms(k), "spot")
    sym = _sym(a)
    side = "buy" if a.get("side") == "buy" else "sell"
    typ = "limit" if a.get("type") == "limit" else "market"
    fx = await bg_filters("spot", sym)
    b = {"symbol": sym, "side": side, "orderType": typ, "force": "gtc"}
    if typ == "limit":
        price = _round(_pos(a, "price"), fx["tick"])
        qty = (_floor(_dec(_pos(a, "quote")) / price, fx["step"]) if side == "buy" and a.get("qty") in (None, "")
               else _floor(_pos(a, "qty"), fx["step"]))
        if qty <= 0:
            raise ApiErr("small", "qty")
        b["price"], b["size"] = _s(price), _s(qty)
    elif side == "buy" and a.get("qty") in (None, ""):
        b["size"] = _s(_floor(_pos(a, "quote"), "0.01"))         # market buy — USDT summasi
    else:
        qty = _floor(_pos(a, "qty"), fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        b["size"] = _s(qty)
    d = await _bg_send(k, "/api/v2/spot/trade/place-order", b) or {}
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "sym": sym, "side": side, "type": typ}


async def bg_spot_open(k, a=None) -> list:
    d = await _bg(k, "/api/v2/spot/trade/unfilled-orders") or []
    return [{"sym": o.get("symbol"), "id": str(o.get("orderId")), "side": str(o.get("side") or "").lower(),
             "type": str(o.get("orderType") or "").lower(), "price": _f(o.get("priceAvg") or o.get("price")),
             "qty": _f(o.get("size")), "filled": _f(o.get("baseVolume")), "t": int(_f(o.get("cTime")))}
            for o in (d if isinstance(d, list) else [])]


async def bg_spot_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    await _bg_send(k, "/api/v2/spot/trade/cancel-order", {"symbol": sym, "orderId": oid})
    return {"id": oid, "status": "CANCELED"}


async def bg_spot_modify(k, a) -> dict:
    _need(await bg_trade_perms(k), "spot")
    sym, oid = _sym(a), _oid(a)
    fx = await bg_filters("spot", sym)
    o = next((x for x in await bg_spot_open(k) if x["id"] == oid), None)
    if o is None:
        raise ApiErr("bad", "order")
    qty = _floor(o["qty"] - o["filled"], fx["step"])
    if qty <= 0:
        raise ApiErr("small", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    d = await _bg_send(k, "/api/v2/spot/trade/cancel-replace-order",
                       {"symbol": sym, "orderId": oid, "price": price, "size": _s(qty)}) or {}
    return {"id": str(d.get("orderId") or oid), "price": _f(price), "status": "NEW"}


async def _bg_position(k, sym, ps=None) -> dict | None:
    d = await _bg(k, "/api/v2/mix/position/single-position", {**_BG_PT, "symbol": sym, "marginCoin": "USDT"}) or []
    for p in d if isinstance(d, list) else []:
        if _f(p.get("total")) and (not ps or ps == "BOTH" or str(p.get("holdSide")).upper() == ps):
            return p
    return None


async def bg_fut_order(k, a) -> dict:
    _need(await bg_trade_perms(k), "fut")
    sym = _sym(a)
    side = "long" if a.get("side") == "long" else "short"
    typ = "limit" if a.get("type") == "limit" else "market"
    margin, lev = _pos(a, "margin"), int(_pos(a, "lev", hi=125))
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    fx, acc = await asyncio.gather(bg_filters("fut", sym), _bg_facc(k, sym))
    hedge = acc.get("posMode") == "hedge_mode"
    await _bg_send(k, "/api/v2/mix/account/set-leverage",
                   {**_BG_PT, "symbol": sym, "marginCoin": "USDT", "leverage": str(lev)})
    price = _round(_pos(a, "price"), fx["tick"]) if typ == "limit" else _dec(await _xprice("bitget", "fut", sym))
    if price <= 0:
        raise ApiErr("api", "price")
    qty = _floor(_dec(margin) * lev / price, fx["step"])
    if qty <= 0 or float(qty) < fx["min_qty"]:
        raise ApiErr("small", f"min {fx['min_qty']}")
    b = {**_BG_PT, "symbol": sym, "marginMode": "crossed", "marginCoin": "USDT", "size": _s(qty),
         "side": "buy" if side == "long" else "sell", "orderType": typ, "force": "gtc"}
    if hedge:
        b["tradeSide"] = "open"
    if typ == "limit":
        b["price"] = _s(price)
    if tp:
        b["presetStopSurplusPrice"] = _s(_round(tp, fx["tick"]))
    if sl:
        b["presetStopLossPrice"] = _s(_round(sl, fx["tick"]))
    d = await _bg_send(k, "/api/v2/mix/order/place-order", b) or {}
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "qty": float(qty), "sym": sym, "side": side,
            "type": typ, "lev": lev, "warn": []}


async def bg_fut_close(k, a) -> dict:
    _need(await bg_trade_perms(k), "fut")
    sym = _sym(a)
    frac = _pos(a, "frac", hi=1.0)
    ps = str(a.get("ps") or "BOTH").upper()
    p = await _bg_position(k, sym, ps)
    if p is None:
        raise ApiErr("nopos", sym)
    hold = str(p.get("holdSide") or "long").lower()
    if frac >= 0.999:
        b = {**_BG_PT, "symbol": sym}
        if p.get("posMode") == "hedge_mode":
            b["holdSide"] = hold
        await _bg_send(k, "/api/v2/mix/order/close-positions", b)
        return {"id": "", "status": "FILLED", "qty": _f(p.get("total")), "sym": sym}
    fx = await bg_filters("fut", sym)
    qty = _floor(_dec(p.get("total")) * _dec(frac), fx["step"])
    if qty <= 0:
        raise ApiErr("small", "qty")
    b = {**_BG_PT, "symbol": sym, "marginMode": p.get("marginMode") or "crossed", "marginCoin": "USDT",
         "size": _s(qty), "orderType": "market"}
    if p.get("posMode") == "hedge_mode":
        b.update(side="buy" if hold == "long" else "sell", tradeSide="close")
    else:
        b.update(side="sell" if hold == "long" else "buy", reduceOnly="YES")
    d = await _bg_send(k, "/api/v2/mix/order/place-order", b) or {}
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "qty": float(qty), "sym": sym}


async def bg_fut_open(k, a=None) -> list:
    reg, plan = await asyncio.gather(
        _bg(k, "/api/v2/mix/order/orders-pending", dict(_BG_PT)),
        _bg(k, "/api/v2/mix/order/orders-plan-pending", {**_BG_PT, "planType": "profit_loss"}),
        return_exceptions=True)
    out = []
    for o in ((reg or {}).get("entrustedList") or []) if isinstance(reg, dict) else []:
        out.append({"sym": o.get("symbol"), "id": str(o.get("orderId")), "algo": False,
                    "side": str(o.get("side") or "").lower(), "type": str(o.get("orderType") or "").lower(),
                    "price": _f(o.get("price")), "trigger": None, "qty": _f(o.get("size")),
                    "close": False, "ps": str(o.get("posSide") or "BOTH").upper() if o.get("tradeSide") else "BOTH",
                    "t": int(_f(o.get("cTime")))})
    for o in ((plan or {}).get("entrustedList") or []) if isinstance(plan, dict) else []:
        pt = str(o.get("planType") or "")
        typ = "take_profit_market" if "profit" in pt else "stop_market" if "loss" in pt else pt
        out.append({"sym": o.get("symbol"), "id": str(o.get("orderId")), "algo": True,
                    "side": str(o.get("side") or "").lower(), "type": typ, "price": _f(o.get("executePrice")),
                    "trigger": _f(o.get("triggerPrice")) or None, "qty": _f(o.get("size")),
                    "close": pt.startswith("pos_"), "ps": str(o.get("posSide") or "BOTH").upper(),
                    "plan": pt, "t": int(_f(o.get("cTime")))})
    out.sort(key=lambda x: -x["t"])
    return out


async def bg_fut_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    if a.get("algo"):
        await _bg_send(k, "/api/v2/mix/order/cancel-plan-order",
                       {**_BG_PT, "symbol": sym, "marginCoin": "USDT", "orderIdList": [{"orderId": oid}]})
    else:
        await _bg_send(k, "/api/v2/mix/order/cancel-order", {**_BG_PT, "symbol": sym, "orderId": oid})
    return {"id": oid, "status": "CANCELED"}


async def bg_fut_tpsl(k, a) -> dict:
    _need(await bg_trade_perms(k), "fut")
    sym = _sym(a)
    ps = str(a.get("ps") or "BOTH").upper()
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    p = await _bg_position(k, sym, ps)
    if p is None:
        raise ApiErr("nopos", sym)
    hold = str(p.get("holdSide") or "long").lower()
    for o in await bg_fut_open(k):
        if o["sym"] == sym and o["algo"] and o.get("plan") in ("pos_profit", "pos_loss", "profit_plan", "loss_plan") \
                and (o["ps"] in ("BOTH", hold.upper()) or not o["ps"]):
            try:
                await bg_fut_cancel(k, {"sym": sym, "id": o["id"], "algo": True})
            except ApiErr as e:
                log.info("Bitget eski TP/SL bekor qilinmadi (%s): %s", sym, e.text[:120])
    fx = await bg_filters("fut", sym)
    warn = []
    if tp or sl:
        b = {**_BG_PT, "symbol": sym, "marginCoin": "USDT", "holdSide": hold}
        if tp:
            b.update(stopSurplusTriggerPrice=_s(_round(tp, fx["tick"])), stopSurplusTriggerType="mark_price")
        if sl:
            b.update(stopLossTriggerPrice=_s(_round(sl, fx["tick"])), stopLossTriggerType="mark_price")
        try:
            await _bg_send(k, "/api/v2/mix/order/place-pos-tpsl", b)
        except ApiErr as e:
            warn.append("TP/SL: " + e.text[:120])
    return {"sym": sym, "tp": tp, "sl": sl, "warn": warn}


async def bg_fut_modify(k, a) -> dict:
    _need(await bg_trade_perms(k), "fut")
    sym, oid = _sym(a), _oid(a)
    fx = await bg_filters("fut", sym)
    o = next((x for x in await bg_fut_open(k) if x["id"] == oid and not x["algo"]), None)
    if o is None or o["type"] != "limit":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    await _bg_send(k, "/api/v2/mix/order/modify-order",
                   {**_BG_PT, "symbol": sym, "marginCoin": "USDT", "orderId": oid,
                    "newClientOid": "tc" + str(_ms()), "newPrice": price, "newSize": _s(_dec(o["qty"]))})
    return {"id": oid, "price": _f(price), "status": "NEW"}


# ─────────────── BingX (yozish: imzolangan query, POST/DELETE) ───────────────

async def _bx_send(k, path, params: dict, method="POST"):
    q = urlencode({**params, "timestamp": _ms(), "recvWindow": 10000})
    q += "&signature=" + _hex(k["secret"], q)
    d = await _req(method, "https://open-api.bingx.com" + path, {"X-BX-APIKEY": k["key"]}, q)
    if not isinstance(d, dict) or d.get("code") not in (0, "0"):
        code = d.get("code") if isinstance(d, dict) else None
        raise ApiErr("auth" if code in (100001, 100413, 100419, 100410) else "api",
                     json.dumps(d)[:200] if isinstance(d, dict) else str(d)[:200])
    return d.get("data")


def _bxs(sym: str) -> str:
    return sym[:-4] + "-" + sym[-4:] if sym.endswith("USDT") else sym


async def bx_trade_perms(k) -> dict:
    try:
        d = await _bx(k, "/openApi/v1/account/apiPermissions") or {}
    except ApiErr as e:
        if e.code == "auth":
            raise
        return {"spot": True, "fut": True}
    perms = [str(x).lower() for x in (d.get("permissions") or [])] if isinstance(d, dict) else []
    if not perms:
        return {"spot": True, "fut": True}
    # BingX ruxsat kodlari: 1 — spot savdo, 2 — o'qish, 3 — perpetual savdo, ...
    return {"spot": any(x in ("1", "spot", "spot_trade") for x in perms),
            "fut": any(x in ("3", "perpetual", "swap", "futures") for x in perms)}


async def bx_filters(mkt: str, sym: str) -> dict:
    hit = _FX.get(("bx" + mkt, sym))
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    if mkt == "spot":
        d = await _get("https://open-api.bingx.com/openApi/spot/v1/common/symbols", {},
                       f"symbol={_bxs(sym)}&timestamp={_ms()}")
        lst = (d.get("data") or {}).get("symbols") or []
        if not lst:
            raise ApiErr("api", f"{sym}: BingX Spot'da bunday juftlik yo'q")
        s = lst[0]
        fx = {"step": _f(s.get("stepSize")), "tick": _f(s.get("tickSize")), "min_qty": _f(s.get("minQty")),
              "min_notional": _f(s.get("minNotional")), "base": sym[:-4], "quote": "USDT"}
    else:
        d = await _get("https://open-api.bingx.com/openApi/swap/v2/quote/contracts", {}, f"timestamp={_ms()}")
        s = next((x for x in (d.get("data") or []) if x.get("symbol") == _bxs(sym)), None)
        if not s:
            raise ApiErr("api", f"{sym}: BingX Futures'da bunday juftlik yo'q")
        fx = {"step": _prec_step(s.get("quantityPrecision")), "tick": _prec_step(s.get("pricePrecision")),
              "min_qty": _f(s.get("tradeMinQuantity")), "min_notional": _f(s.get("tradeMinUSDT")),
              "base": sym[:-4], "quote": "USDT"}
    fx["mstep"] = fx["step"]
    _FX[("bx" + mkt, sym)] = (time.time(), fx)
    return fx


async def _bx_dual(k) -> bool:
    try:
        d = await _bx(k, "/openApi/swap/v1/positionSide/dual") or {}
        return str(d.get("dualSidePosition")).lower() == "true"
    except ApiErr:
        return True        # BingX standarti — hedge rejim


async def bx_info(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    fx, px, perms = await asyncio.gather(bx_filters(mkt, sym), _xprice("bingx", mkt, sym), bx_trade_perms(k))
    out = {"mkt": mkt, "sym": sym, "price": px, "fx": fx, "perm": perms}
    if mkt == "spot":
        bal = await bx_spot(k)
        out["avail"] = {"quote": bal.get("USDT", 0.0), "base": bal.get(fx["base"], 0.0)}
    else:
        bal, lv, dual = await asyncio.gather(_bx(k, "/openApi/swap/v2/user/balance"),
                                             _bx(k, "/openApi/swap/v2/trade/leverage", {"symbol": _bxs(sym)}),
                                             _bx_dual(k), return_exceptions=True)
        b = bal.get("balance") if isinstance(bal, dict) else None
        if isinstance(b, list):
            b = next((x for x in b if x.get("asset") == "USDT"), b[0] if b else {})
        out["avail"] = {"quote": _f((b or {}).get("availableMargin"))}
        out["lev"] = int(_f(lv.get("longLeverage"))) or None if isinstance(lv, dict) else None
        out["dual"] = dual if isinstance(dual, bool) else True
    return out


async def bx_spot_order(k, a) -> dict:
    _need(await bx_trade_perms(k), "spot")
    sym = _sym(a)
    side = "BUY" if a.get("side") == "buy" else "SELL"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    fx = await bx_filters("spot", sym)
    p = {"symbol": _bxs(sym), "side": side, "type": typ}
    if typ == "LIMIT":
        price = _round(_pos(a, "price"), fx["tick"])
        qty = (_floor(_dec(_pos(a, "quote")) / price, fx["step"]) if side == "BUY" and a.get("qty") in (None, "")
               else _floor(_pos(a, "qty"), fx["step"]))
        if qty <= 0:
            raise ApiErr("small", "qty")
        p.update(price=_s(price), quantity=_s(qty), timeInForce="GTC")
    elif side == "BUY" and a.get("qty") in (None, ""):
        p["quoteOrderQty"] = _s(_floor(_pos(a, "quote"), "0.01"))
    else:
        qty = _floor(_pos(a, "qty"), fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        p["quantity"] = _s(qty)
    d = await _bx_send(k, "/openApi/spot/v1/trade/order", p) or {}
    return {"id": str(d.get("orderId") or ""), "status": d.get("status"), "filled": _f(d.get("executedQty")),
            "sym": sym, "side": side.lower(), "type": typ.lower()}


async def bx_spot_open(k, a=None) -> list:
    d = await _bx(k, "/openApi/spot/v1/trade/openOrders") or {}
    return [{"sym": str(o.get("symbol") or "").replace("-", ""), "id": str(o.get("orderId")),
             "side": str(o.get("side") or "").lower(), "type": str(o.get("type") or "").lower(),
             "price": _f(o.get("price")), "qty": _f(o.get("origQty")), "filled": _f(o.get("executedQty")),
             "t": int(_f(o.get("time")))} for o in (d.get("orders") or [] if isinstance(d, dict) else [])]


async def bx_spot_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    await _bx_send(k, "/openApi/spot/v1/trade/cancel", {"symbol": _bxs(sym), "orderId": oid})
    return {"id": oid, "status": "CANCELED"}


async def bx_spot_modify(k, a) -> dict:
    """BingX'da spot o'zgartirish yo'q — bekor qilib, qolgan miqdor bilan yangi narxda qo'yiladi."""
    _need(await bx_trade_perms(k), "spot")
    sym, oid = _sym(a), _oid(a)
    o = next((x for x in await bx_spot_open(k) if x["id"] == oid), None)
    if o is None or o["type"] != "limit":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    fx = await bx_filters("spot", sym)
    qty = _floor(o["qty"] - o["filled"], fx["step"])
    if qty <= 0:
        raise ApiErr("small", sym)
    await bx_spot_cancel(k, {"sym": sym, "id": oid})
    r = await bx_spot_order(k, {"sym": sym, "side": o["side"], "type": "limit", "price": _pos(a, "price"),
                                "qty": float(qty)})
    return {"id": r["id"], "price": _pos(a, "price"), "status": "NEW"}


def _bx_cond(kind: str, price) -> str:
    return json.dumps({"type": "TAKE_PROFIT_MARKET" if kind == "tp" else "STOP_MARKET",
                       "stopPrice": float(price), "price": float(price), "workingType": "MARK_PRICE"},
                      separators=(",", ":"))


async def bx_fut_order(k, a) -> dict:
    _need(await bx_trade_perms(k), "fut")
    sym = _sym(a)
    side = "long" if a.get("side") == "long" else "short"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    margin, lev = _pos(a, "margin"), int(_pos(a, "lev", hi=125))
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    fx, dual = await asyncio.gather(bx_filters("fut", sym), _bx_dual(k))
    ps = ("LONG" if side == "long" else "SHORT") if dual else "BOTH"
    await _bx_send(k, "/openApi/swap/v2/trade/leverage", {"symbol": _bxs(sym), "side": ps, "leverage": lev})
    price = _round(_pos(a, "price"), fx["tick"]) if typ == "LIMIT" else _dec(await _xprice("bingx", "fut", sym))
    if price <= 0:
        raise ApiErr("api", "price")
    qty = _floor(_dec(margin) * lev / price, fx["step"])
    if qty <= 0 or float(qty) < fx["min_qty"]:
        raise ApiErr("small", f"min {fx['min_qty']}")
    p = {"symbol": _bxs(sym), "side": "BUY" if side == "long" else "SELL", "positionSide": ps,
         "type": typ, "quantity": _s(qty)}
    if typ == "LIMIT":
        p["price"] = _s(price)
    if tp:
        p["takeProfit"] = _bx_cond("tp", _round(tp, fx["tick"]))
    if sl:
        p["stopLoss"] = _bx_cond("sl", _round(sl, fx["tick"]))
    d = await _bx_send(k, "/openApi/swap/v2/trade/order", p) or {}
    o = d.get("order") if isinstance(d, dict) else {}
    return {"id": str((o or {}).get("orderId") or ""), "status": (o or {}).get("status"), "qty": float(qty),
            "sym": sym, "side": side, "type": typ.lower(), "lev": lev, "warn": []}


async def _bx_position(k, sym, ps=None) -> dict | None:
    d = await _bx(k, "/openApi/swap/v2/user/positions", {"symbol": _bxs(sym)}) or []
    for p in d if isinstance(d, list) else []:
        if _f(p.get("positionAmt")) and (not ps or ps == "BOTH" or str(p.get("positionSide")).upper() == ps):
            return p
    return None


async def bx_fut_close(k, a) -> dict:
    _need(await bx_trade_perms(k), "fut")
    sym = _sym(a)
    frac = _pos(a, "frac", hi=1.0)
    ps = str(a.get("ps") or "BOTH").upper()
    p = await _bx_position(k, sym, ps)
    if p is None:
        raise ApiErr("nopos", sym)
    pps = str(p.get("positionSide") or "BOTH").upper()
    amt = abs(_dec(p.get("positionAmt")))
    long_ = pps == "LONG" or (pps == "BOTH" and _f(p.get("positionAmt")) > 0)
    fx = await bx_filters("fut", sym)
    qty = amt if frac >= 0.999 else _floor(amt * _dec(frac), fx["step"])
    if qty <= 0:
        raise ApiErr("small", "qty")
    o = {"symbol": _bxs(sym), "side": "SELL" if long_ else "BUY", "positionSide": pps, "type": "MARKET",
         "quantity": _s(qty)}
    if pps == "BOTH":
        o["reduceOnly"] = "true"
    d = await _bx_send(k, "/openApi/swap/v2/trade/order", o) or {}
    oo = d.get("order") if isinstance(d, dict) else {}
    return {"id": str((oo or {}).get("orderId") or ""), "status": (oo or {}).get("status"), "qty": float(qty), "sym": sym}


async def bx_fut_open(k, a=None) -> list:
    d = await _bx(k, "/openApi/swap/v2/trade/openOrders") or {}
    out = []
    for o in (d.get("orders") or []) if isinstance(d, dict) else []:
        typ = str(o.get("type") or "").lower()
        trig = _f(o.get("stopPrice")) or None
        out.append({"sym": str(o.get("symbol") or "").replace("-", ""), "id": str(o.get("orderId")),
                    "algo": False, "side": str(o.get("side") or "").lower(), "type": typ,
                    "price": _f(o.get("price")), "trigger": trig if typ not in ("limit", "market") else None,
                    "qty": _f(o.get("origQty")), "close": bool(o.get("closePosition")) or typ in (
                        "take_profit_market", "stop_market"),
                    "ps": str(o.get("positionSide") or "BOTH").upper(), "t": int(_f(o.get("time")))})
    out.sort(key=lambda x: -x["t"])
    return out


async def bx_fut_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    await _bx_send(k, "/openApi/swap/v2/trade/order", {"symbol": _bxs(sym), "orderId": oid}, method="DELETE")
    return {"id": oid, "status": "CANCELED"}


async def bx_fut_tpsl(k, a) -> dict:
    _need(await bx_trade_perms(k), "fut")
    sym = _sym(a)
    ps = str(a.get("ps") or "BOTH").upper()
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    p = await _bx_position(k, sym, ps)
    if p is None:
        raise ApiErr("nopos", sym)
    pps = str(p.get("positionSide") or "BOTH").upper()
    long_ = pps == "LONG" or (pps == "BOTH" and _f(p.get("positionAmt")) > 0)
    for o in await bx_fut_open(k):
        if o["sym"] == sym and o["trigger"] and o["type"] in ("take_profit_market", "stop_market") \
                and o["ps"] == pps:
            try:
                await bx_fut_cancel(k, {"sym": sym, "id": o["id"]})
            except ApiErr as e:
                log.info("BingX eski TP/SL bekor qilinmadi (%s): %s", sym, e.text[:120])
    fx = await bx_filters("fut", sym)
    warn = []
    for kind, val in (("tp", tp), ("sl", sl)):
        if val is None:
            continue
        o = {"symbol": _bxs(sym), "side": "SELL" if long_ else "BUY", "positionSide": pps,
             "type": "TAKE_PROFIT_MARKET" if kind == "tp" else "STOP_MARKET",
             "stopPrice": _s(_round(val, fx["tick"])), "workingType": "MARK_PRICE", "closePosition": "true"}
        try:
            await _bx_send(k, "/openApi/swap/v2/trade/order", o)
        except ApiErr as e:
            warn.append(kind.upper() + ": " + e.text[:120])
    return {"sym": sym, "tp": tp, "sl": sl, "warn": warn}


async def bx_fut_modify(k, a) -> dict:
    """BingX: limitni o'zgartirish — bekor qilib, o'sha miqdor/tomon bilan yangi narxda."""
    _need(await bx_trade_perms(k), "fut")
    sym, oid = _sym(a), _oid(a)
    o = next((x for x in await bx_fut_open(k) if x["id"] == oid), None)
    if o is None or o["type"] != "limit":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    fx = await bx_filters("fut", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    await bx_fut_cancel(k, {"sym": sym, "id": oid})
    d = await _bx_send(k, "/openApi/swap/v2/trade/order",
                       {"symbol": _bxs(sym), "side": o["side"].upper(), "positionSide": o["ps"], "type": "LIMIT",
                        "quantity": _s(_dec(o["qty"])), "price": price}) or {}
    oo = d.get("order") if isinstance(d, dict) else {}
    return {"id": str((oo or {}).get("orderId") or ""), "price": _f(price), "status": "NEW"}


# ─────────────── MEXC — Spot (Binance v3 ga o'xshash). Futures buyurtma API'si oddiy foydalanuvchilarga yopiq ───────────────

async def _mx_send(k, path, params: dict, method="POST"):
    q = urlencode({**params, "recvWindow": 10000, "timestamp": _ms()})
    q += "&signature=" + _hex(k["secret"], q)
    d = await _req(method, "https://api.mexc.com" + path,
                   {"X-MEXC-APIKEY": k["key"], "Content-Type": "application/json"}, q)
    if isinstance(d, dict) and d.get("code") not in (None, 0, 200) and "orderId" not in d:
        code = d.get("code")
        raise ApiErr("auth" if code in (700002, 700003, 10072, 700001) else "api", json.dumps(d)[:200])
    return d


async def mx_trade_perms(k) -> dict:
    d = await _mx_spot(k, "/api/v3/account")
    return {"spot": bool(d.get("canTrade", True)), "fut": False}


async def mx_filters(mkt: str, sym: str) -> dict:
    if mkt != "spot":
        raise ApiErr("noperm", "fut")
    hit = _FX.get(("mxspot", sym))
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    d = await _get("https://api.mexc.com/api/v3/exchangeInfo", {}, "symbol=" + sym)
    lst = d.get("symbols") or []
    if not lst:
        raise ApiErr("api", f"{sym}: MEXC Spot'da bunday juftlik yo'q")
    s = lst[0]
    fx = {"step": _f(s.get("baseSizePrecision")) or _prec_step(s.get("baseAssetPrecision")),
          "tick": _prec_step(s.get("quotePrecision")), "min_qty": 0.0,
          "min_notional": _f(s.get("quoteAmountPrecision")), "base": s.get("baseAsset"), "quote": s.get("quoteAsset")}
    fx["mstep"] = fx["step"]
    _FX[("mxspot", sym)] = (time.time(), fx)
    return fx


async def mx_info(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    perms = await mx_trade_perms(k)
    if mkt == "fut":
        return {"mkt": mkt, "sym": sym, "price": await _xprice("mexc", "fut", sym), "fx": {}, "perm": perms,
                "avail": {"quote": 0.0}, "lev": None, "dual": False, "note": "mexc_fut"}
    fx, px = await asyncio.gather(mx_filters("spot", sym), _xprice("mexc", "spot", sym))
    bal = await mx_spot(k)
    return {"mkt": mkt, "sym": sym, "price": px, "fx": fx, "perm": perms,
            "avail": {"quote": bal.get(fx["quote"] or "USDT", 0.0), "base": bal.get(fx["base"] or "", 0.0)}}


async def mx_spot_order(k, a) -> dict:
    _need(await mx_trade_perms(k), "spot")
    sym = _sym(a)
    side = "BUY" if a.get("side") == "buy" else "SELL"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    fx = await mx_filters("spot", sym)
    p = {"symbol": sym, "side": side, "type": typ}
    if typ == "LIMIT":
        price = _round(_pos(a, "price"), fx["tick"])
        qty = (_floor(_dec(_pos(a, "quote")) / price, fx["step"]) if side == "BUY" and a.get("qty") in (None, "")
               else _floor(_pos(a, "qty"), fx["step"]))
        if qty <= 0:
            raise ApiErr("small", "qty")
        p.update(price=_s(price), quantity=_s(qty))
    elif side == "BUY" and a.get("qty") in (None, ""):
        p["quoteOrderQty"] = _s(_floor(_pos(a, "quote"), "0.01"))
    else:
        qty = _floor(_pos(a, "qty"), fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        p["quantity"] = _s(qty)
    d = await _mx_send(k, "/api/v3/order", p)
    return {"id": str(d.get("orderId") or ""), "status": d.get("status") or "NEW", "sym": sym,
            "side": side.lower(), "type": typ.lower()}


async def mx_spot_open(k, a=None) -> list:
    """MEXC openOrders juftlik talab qiladi — balansdagi coinlar va asosiy juftliklar bo'yicha."""
    bal = await mx_spot(k)
    syms = {c + "USDT" for c, q in bal.items() if q > 0 and c not in STABLE}
    if a and a.get("sym"):
        syms.add(_sym(a))
    out = []
    for sym in list(syms)[:15]:
        try:
            d = await _mx_spot(k, "/api/v3/openOrders", {"symbol": sym})
        except ApiErr:
            continue
        for o in d if isinstance(d, list) else []:
            out.append({"sym": o.get("symbol"), "id": str(o.get("orderId")), "side": str(o.get("side") or "").lower(),
                        "type": str(o.get("type") or "").lower(), "price": _f(o.get("price")),
                        "qty": _f(o.get("origQty")), "filled": _f(o.get("executedQty")), "t": int(_f(o.get("time")))})
    return out


async def mx_spot_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    await _mx_send(k, "/api/v3/order", {"symbol": sym, "orderId": oid}, method="DELETE")
    return {"id": oid, "status": "CANCELED"}


async def mx_spot_modify(k, a) -> dict:
    _need(await mx_trade_perms(k), "spot")
    sym, oid = _sym(a), _oid(a)
    o = next((x for x in await mx_spot_open(k, {"sym": sym}) if x["id"] == oid), None)
    if o is None or o["type"] != "limit":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    fx = await mx_filters("spot", sym)
    qty = _floor(o["qty"] - o["filled"], fx["step"])
    if qty <= 0:
        raise ApiErr("small", sym)
    await mx_spot_cancel(k, {"sym": sym, "id": oid})
    r = await mx_spot_order(k, {"sym": sym, "side": o["side"], "type": "limit", "price": _pos(a, "price"),
                                "qty": float(qty)})
    return {"id": r["id"], "price": _pos(a, "price"), "status": "NEW"}


async def _mx_fut_closed(k, a):
    raise ApiErr("noperm", "fut")


async def _no_open(k, a=None) -> list:
    return []


# ═══════════════════ 357: Bitunix (futures: fapi.bitunix.com, spot: openapi.bitunix.com) ═══════════════════
# Imzo: digest = sha256(nonce + timestamp + apiKey + queryParams + body), sign = sha256(digest + secret);
# queryParams — kalitlar bo'yicha saralangan "kalitqiymat" ketma-ketligi, body — bo'shliqsiz JSON.
BUF = "https://fapi.bitunix.com"
BUS = "https://openapi.bitunix.com"


def _bu_sign(k, ts: str, nonce: str, params: dict, body: str) -> str:
    qp = "".join(f"{key}{params[key]}" for key in sorted(params))
    digest = hashlib.sha256((nonce + ts + k["key"] + qp + body).encode()).hexdigest()
    return hashlib.sha256((digest + k["secret"]).encode()).hexdigest()


async def _bu(k, base, path, params: dict | None = None, body: dict | None = None, method=None):
    params = {key: v for key, v in (params or {}).items() if v is not None}
    raw = json.dumps(body, separators=(",", ":")) if body is not None else ""
    method = method or ("POST" if body is not None else "GET")
    ts, nonce = str(_ms()), os.urandom(16).hex()
    h = {"api-key": k["key"], "nonce": nonce, "timestamp": ts, "sign": _bu_sign(k, ts, nonce, params, raw),
         "language": "en-US", "Content-Type": "application/json"}
    d = await _req(method, base + path, h, urlencode(params), raw or None)
    if not isinstance(d, dict) or d.get("code") not in (0, "0"):
        code = d.get("code") if isinstance(d, dict) else None
        raise ApiErr("auth" if code in (10003, 10004, 10005, 10007, 403, "10003", "10004", "10005", "10007") else "api",
                     json.dumps(d)[:200] if isinstance(d, dict) else str(d)[:200])
    return d.get("data")


async def bu_spot(k):
    try:
        d = await _bu(k, BUS, "/api/spot/v1/user/account") or []
    except ApiErr as e:          # spot API ochilmasa — kalitni fyuchers orqali tekshiramiz
        if e.code == "auth":
            raise
        log.info("Bitunix spot o'qilmadi: %s", e.text[:120])
        await _bu_acc(k)
        return {}
    lst = d if isinstance(d, list) else (d.get("list") or d.get("assets") or []) if isinstance(d, dict) else []
    return {str(b.get("coin") or b.get("asset") or "").upper(): _f(b.get("balance") or b.get("available"))
            + _f(b.get("balanceLocked") or b.get("frozen")) for b in lst if (b.get("coin") or b.get("asset"))}


async def _bu_acc(k) -> dict:
    d = await _bu(k, BUF, "/api/v1/futures/account", {"marginCoin": "USDT"}) or {}
    return d[0] if isinstance(d, list) and d else d if isinstance(d, dict) else {}


async def bu_fut(k):
    a = await _bu_acc(k)
    up = _f(a.get("crossUnrealizedPNL")) + _f(a.get("isolationUnrealizedPNL"))
    eq = _f(a.get("available")) + _f(a.get("frozen")) + _f(a.get("margin")) + up
    return eq, up


async def bu_pos(k):
    d = await _bu(k, BUF, "/api/v1/futures/position/get_pending_positions") or []
    out = []
    for p in d if isinstance(d, list) else []:
        qty = abs(_f(p.get("qty")))
        if not qty:
            continue
        side = "long" if str(p.get("side")).upper() in ("LONG", "BUY") else "short"
        entry = _f(p.get("avgOpenPrice")) or (_f(p.get("entryValue")) / qty if qty else 0)
        out.append({"sym": str(p.get("symbol") or "").upper(), "side": side, "qty": qty, "entry": entry,
                    "mark": _f(p.get("markPrice")) or None, "upnl": _f(p.get("unrealizedPNL")),
                    "lev": _f(p.get("leverage")), "liq": _f(p.get("liqPrice")) or None,
                    "ps": side.upper() if str(p.get("positionMode")).upper() == "HEDGE" else "BOTH",
                    "pid": str(p.get("positionId") or "")})
    if out:   # belgi narxi pozitsiyada bo'lmasa — tickerdan
        try:
            t = await _get(BUF + "/api/v1/futures/market/tickers", {},
                           "symbols=" + ",".join(sorted({x["sym"] for x in out})))
            mk = {x.get("symbol"): _f(x.get("markPrice") or x.get("lastPrice")) for x in (t.get("data") or [])}
            for x in out:
                x["mark"] = x["mark"] or mk.get(x["sym"]) or None
        except ApiErr:
            pass
    return out


async def bu_perms(k):
    return None        # Bitunix kalit ruxsatlarini so'rash API'si yo'q


async def bu_depth(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    if mkt == "fut":
        d, t = await asyncio.gather(_get(BUF + "/api/v1/futures/market/depth", {}, f"symbol={sym}&limit=15"),
                                    _get(BUF + "/api/v1/futures/market/tickers", {}, f"symbols={sym}"))
        tk = _first(_data(t))
        b = _data(d) or {}
        return _book(sym, mkt, _lv(b.get("bids")), _lv(b.get("asks")), _f(tk.get("lastPrice") or tk.get("last")),
                     _chg(tk.get("lastPrice") or tk.get("last"), tk.get("open")))
    d, t = await asyncio.gather(_get(BUS + "/api/spot/v1/market/depth", {}, f"symbol={sym}&precision=0"),
                                _get(BUS + "/api/spot/v1/market/last_price", {}, f"symbol={sym}"),
                                return_exceptions=True)
    b = (_data(d) or {}) if isinstance(d, dict) else {}
    last = _f(_data(t)) if isinstance(t, dict) and not isinstance(_data(t), dict) else _f((_data(t) or {}).get("price")) if isinstance(t, dict) else 0
    return _book(sym, mkt, _lv(b.get("bids") or b.get("bid")), _lv(b.get("asks") or b.get("ask")), last, 0)


async def bu_trade_perms(k) -> dict:
    await _bu_acc(k)             # kalit ishlaydimi (auth bo'lsa xato)
    return {"spot": True, "fut": True}


async def bu_filters(mkt: str, sym: str) -> dict:
    hit = _FX.get(("bu" + mkt, sym))
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    if mkt == "fut":
        d = await _get(BUF + "/api/v1/futures/market/trading_pairs", {}, "symbols=" + sym)
        s = next((x for x in (d.get("data") or []) if x.get("symbol") == sym), None)
        if not s:
            raise ApiErr("api", f"{sym}: Bitunix Futures'da bunday juftlik yo'q")
        fx = {"step": _prec_step(s.get("basePrecision")), "tick": _prec_step(s.get("quotePrecision")),
              "min_qty": _f(s.get("minTradeVolume")), "min_notional": 0.0, "base": s.get("base"), "quote": "USDT"}
    else:
        d = await _get(BUS + "/api/spot/v1/common/coin_pair/list", {})
        s = next((x for x in (d.get("data") or []) if str(x.get("symbol")).upper() == sym), None)
        if not s:
            raise ApiErr("api", f"{sym}: Bitunix Spot'da bunday juftlik yo'q")
        fx = {"step": _prec_step(s.get("basePrecision")), "tick": _prec_step(s.get("quotePrecision")),
              "min_qty": _f(s.get("minVolume")), "min_notional": 0.0, "base": s.get("base") or sym[:-4],
              "quote": "USDT"}
    fx["mstep"] = fx["step"]
    _FX[("bu" + mkt, sym)] = (time.time(), fx)
    return fx


async def bu_info(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    fx, book = await asyncio.gather(bu_filters(mkt, sym), bu_depth(None, {"mkt": mkt, "sym": sym}))
    out = {"mkt": mkt, "sym": sym, "price": book.get("last"), "fx": fx, "perm": {"spot": True, "fut": True}}
    if mkt == "spot":
        bal = await bu_spot(k)
        out["avail"] = {"quote": bal.get("USDT", 0.0), "base": bal.get(fx["base"] or "", 0.0)}
    else:
        acc = await _bu_acc(k)
        out["avail"] = {"quote": _f(acc.get("available"))}
        out["dual"] = str(acc.get("positionMode")).upper() == "HEDGE"
        lv = acc.get("leverage")
        out["lev"] = int(_f(lv)) or None if lv is not None else None
    return out


async def _bu_position(k, sym, ps=None) -> dict | None:
    for p in await bu_pos(k):
        if p["sym"] == sym and (not ps or ps == "BOTH" or p["ps"] in ("BOTH", ps)):
            return p
    return None


async def bu_fut_order(k, a) -> dict:
    sym = _sym(a)
    side = "long" if a.get("side") == "long" else "short"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    margin, lev = _pos(a, "margin"), int(_pos(a, "lev", hi=200))
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    fx = await bu_filters("fut", sym)
    await _bu(k, BUF, "/api/v1/futures/account/change_leverage", body={"symbol": sym, "leverage": lev, "marginCoin": "USDT"})
    price = _round(_pos(a, "price"), fx["tick"]) if typ == "LIMIT" else _dec((await bu_depth(None, {"mkt": "fut", "sym": sym}))["last"] or 0)
    if price <= 0:
        raise ApiErr("api", "price")
    qty = _floor(_dec(margin) * lev / price, fx["step"])
    if qty <= 0 or float(qty) < fx["min_qty"]:
        raise ApiErr("small", f"min {fx['min_qty']}")
    b = {"symbol": sym, "qty": _s(qty), "side": "BUY" if side == "long" else "SELL", "tradeSide": "OPEN",
         "orderType": typ, "effect": "GTC"}
    if typ == "LIMIT":
        b["price"] = _s(price)
    if tp:
        b.update(tpPrice=_s(_round(tp, fx["tick"])), tpStopType="MARK_PRICE", tpOrderType="MARKET")
    if sl:
        b.update(slPrice=_s(_round(sl, fx["tick"])), slStopType="MARK_PRICE", slOrderType="MARKET")
    d = await _bu(k, BUF, "/api/v1/futures/trade/place_order", body=b) or {}
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "qty": float(qty), "sym": sym, "side": side,
            "type": typ.lower(), "lev": lev, "warn": []}


async def bu_fut_close(k, a) -> dict:
    sym = _sym(a)
    frac = _pos(a, "frac", hi=1.0)
    p = await _bu_position(k, sym, str(a.get("ps") or "BOTH").upper())
    if p is None:
        raise ApiErr("nopos", sym)
    if frac >= 0.999 and p.get("pid"):
        await _bu(k, BUF, "/api/v1/futures/trade/flash_close_position", body={"positionId": p["pid"]})
        return {"id": "", "status": "FILLED", "qty": p["qty"], "sym": sym}
    fx = await bu_filters("fut", sym)
    qty = _floor(_dec(p["qty"]) * _dec(frac), fx["step"])
    if qty <= 0:
        raise ApiErr("small", "qty")
    b = {"symbol": sym, "qty": _s(qty), "side": "SELL" if p["side"] == "long" else "BUY", "tradeSide": "CLOSE",
         "positionId": p.get("pid"), "orderType": "MARKET", "reduceOnly": True}
    d = await _bu(k, BUF, "/api/v1/futures/trade/place_order", body=b) or {}
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "qty": float(qty), "sym": sym}


async def bu_fut_open(k, a=None) -> list:
    reg, tps = await asyncio.gather(_bu(k, BUF, "/api/v1/futures/trade/get_pending_orders"),
                                    _bu(k, BUF, "/api/v1/futures/tpsl/get_pending_orders"),
                                    return_exceptions=True)
    out = []
    lst = (reg.get("orderList") or []) if isinstance(reg, dict) else reg if isinstance(reg, list) else []
    for o in lst:
        out.append({"sym": str(o.get("symbol") or "").upper(), "id": str(o.get("orderId")), "algo": False,
                    "side": str(o.get("side") or "").lower(), "type": str(o.get("orderType") or "").lower(),
                    "price": _f(o.get("price")), "trigger": None, "qty": _f(o.get("qty")),
                    "filled": _f(o.get("tradeQty")), "close": str(o.get("tradeSide")).upper() == "CLOSE",
                    "ps": "BOTH", "t": int(_f(o.get("ctime")))})
    tl = tps if isinstance(tps, list) else (tps.get("orderList") or tps.get("list") or []) if isinstance(tps, dict) else []
    for o in tl:
        for kind, key in (("take_profit_market", "tpPrice"), ("stop_market", "slPrice")):
            if _f(o.get(key)):
                out.append({"sym": str(o.get("symbol") or "").upper(), "id": str(o.get("id") or o.get("orderId")),
                            "algo": True, "side": str(o.get("side") or "").lower(), "type": kind, "price": 0.0,
                            "trigger": _f(o.get(key)), "qty": _f(o.get("tpQty") or o.get("slQty")), "close": True,
                            "ps": "BOTH", "pid": str(o.get("positionId") or ""), "t": int(_f(o.get("ctime")))})
    out.sort(key=lambda x: -x["t"])
    return out


async def bu_fut_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    if a.get("algo"):
        await _bu(k, BUF, "/api/v1/futures/tpsl/cancel_order", body={"symbol": sym, "orderId": oid})
    else:
        await _bu(k, BUF, "/api/v1/futures/trade/cancel_orders", body={"symbol": sym, "orderList": [{"orderId": oid}]})
    return {"id": oid, "status": "CANCELED"}


async def bu_fut_tpsl(k, a) -> dict:
    sym = _sym(a)
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    p = await _bu_position(k, sym, str(a.get("ps") or "BOTH").upper())
    if p is None:
        raise ApiErr("nopos", sym)
    seen = set()
    for o in await bu_fut_open(k):
        if o["sym"] == sym and o["algo"] and o["id"] not in seen and (not o.get("pid") or o["pid"] == p.get("pid")):
            seen.add(o["id"])
            try:
                await bu_fut_cancel(k, {"sym": sym, "id": o["id"], "algo": True})
            except ApiErr as e:
                log.info("Bitunix eski TP/SL bekor qilinmadi (%s): %s", sym, e.text[:120])
    warn = []
    if tp or sl:
        fx = await bu_filters("fut", sym)
        b = {"symbol": sym, "positionId": p.get("pid")}
        if tp:
            b.update(tpPrice=_s(_round(tp, fx["tick"])), tpStopType="MARK_PRICE")
        if sl:
            b.update(slPrice=_s(_round(sl, fx["tick"])), slStopType="MARK_PRICE")
        try:
            await _bu(k, BUF, "/api/v1/futures/tpsl/position/place_order", body=b)
        except ApiErr as e:
            warn.append("TP/SL: " + e.text[:120])
    return {"sym": sym, "tp": tp, "sl": sl, "warn": warn}


async def bu_fut_modify(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    o = next((x for x in await bu_fut_open(k) if x["id"] == oid and not x["algo"]), None)
    if o is None or o["type"] != "limit":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    fx = await bu_filters("fut", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    await _bu(k, BUF, "/api/v1/futures/trade/modify_order",
              body={"orderId": oid, "qty": _s(_dec(o["qty"])), "price": price})
    return {"id": oid, "price": _f(price), "status": "NEW"}


async def bu_spot_order(k, a) -> dict:
    sym = _sym(a)
    side = "buy" if a.get("side") == "buy" else "sell"
    typ = "limit" if a.get("type") == "limit" else "market"
    fx = await bu_filters("spot", sym)
    b = {"symbol": sym, "side": 2 if side == "buy" else 1, "type": 1 if typ == "limit" else 2}
    if typ == "limit":
        price = _round(_pos(a, "price"), fx["tick"])
        qty = (_floor(_dec(_pos(a, "quote")) / price, fx["step"]) if side == "buy" and a.get("qty") in (None, "")
               else _floor(_pos(a, "qty"), fx["step"]))
        if qty <= 0:
            raise ApiErr("small", "qty")
        b.update(price=_s(price), volume=_s(qty))
    elif side == "buy" and a.get("qty") in (None, ""):
        b["volume"] = _s(_floor(_pos(a, "quote"), "0.01"))        # market buy — USDT summasi
    else:
        qty = _floor(_pos(a, "qty"), fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        b["volume"] = _s(qty)
    d = await _bu(k, BUS, "/api/spot/v1/order/place_order", body=b) or {}
    oid = d.get("orderId") if isinstance(d, dict) else d
    return {"id": str(oid or ""), "status": "NEW", "sym": sym, "side": side, "type": typ}


async def bu_spot_open(k, a=None) -> list:
    d = await _bu(k, BUS, "/api/spot/v1/order/pending/list", body={}) or []
    lst = d if isinstance(d, list) else (d.get("data") or d.get("list") or []) if isinstance(d, dict) else []
    return [{"sym": str(o.get("symbol") or "").upper(), "id": str(o.get("orderId")),
             "side": "buy" if str(o.get("side")) in ("2", "BUY", "buy") else "sell",
             "type": "limit" if str(o.get("type")) in ("1", "LIMIT", "limit") else "market",
             "price": _f(o.get("price")), "qty": _f(o.get("volume")), "filled": _f(o.get("dealVolume")),
             "t": int(_f(o.get("ctime")))} for o in lst]


async def bu_spot_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    await _bu(k, BUS, "/api/spot/v1/order/cancel", body={"orderIdList": [{"orderId": oid, "symbol": sym}]})
    return {"id": oid, "status": "CANCELED"}


async def bu_spot_modify(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    o = next((x for x in await bu_spot_open(k) if x["id"] == oid), None)
    if o is None or o["type"] != "limit":
        raise ApiErr("bad", "faqat LIMIT orderni surish mumkin")
    fx = await bu_filters("spot", sym)
    qty = _floor(o["qty"] - o["filled"], fx["step"])
    if qty <= 0:
        raise ApiErr("small", sym)
    await bu_spot_cancel(k, {"sym": sym, "id": oid})
    r = await bu_spot_order(k, {"sym": sym, "side": o["side"], "type": "limit", "price": _pos(a, "price"),
                                "qty": float(qty)})
    return {"id": r["id"], "price": _pos(a, "price"), "status": "NEW"}


async def bu_hist(k, a) -> dict:
    """Futures yopilgan pozitsiyalar tarixi (sahifalab) — statistika uchun."""
    since, errs, inc = int(a.get("since") or 0), [], []
    try:
        skip = 0
        for _ in range(60):
            d = await _bu(k, BUF, "/api/v1/futures/position/get_history_positions",
                          {"startTime": since or None, "endTime": _ms(), "skip": skip, "limit": 100}) or {}
            lst = d.get("positionList") or [] if isinstance(d, dict) else []
            for x in lst:
                pid, t = str(x.get("positionId") or ""), int(_f(x.get("mtime") or x.get("ctime")))
                sym = str(x.get("symbol") or "").upper()
                inc.append({"key": "u" + pid, "type": "REALIZED_PNL", "sym": sym, "amt": _f(x.get("realizedPNL")),
                            "asset": "USDT", "t": t, "trade": pid})
                if _f(x.get("fee")):
                    inc.append({"key": "uf" + pid, "type": "COMMISSION", "sym": sym, "amt": -abs(_f(x.get("fee"))),
                                "asset": "USDT", "t": t, "trade": pid})
                if _f(x.get("funding")):
                    inc.append({"key": "uu" + pid, "type": "FUNDING_FEE", "sym": sym, "amt": _f(x.get("funding")),
                                "asset": "USDT", "t": t, "trade": ""})
            skip += len(lst)
            if len(lst) < 100:
                break
    except ApiErr as e:
        if e.code == "auth":
            raise
        errs.append("fut: " + e.text[:120])
    return {"inc": inc, "spot": [], "spot_t": dict(a.get("spot_t") or {}), "errs": errs, "depth": "Bitunix"}


# ═══════════════════ 358: Bybit (V5, api.bybit.com) ═══════════════════
# Imzo: HMAC-SHA256(secret, ts + apiKey + recvWindow + (GET: query | POST: JSON body)), hex.
# Yagona hisob (UTA): spot = barcha tangalar (walletBalance), futures = ochiq pozitsiyalar uPnL
# (alohida futures balansi yo'q — umumiy jami ikki marta sanalmaydi). Klassik hisob: SPOT + CONTRACT.
BB = "https://api.bybit.com"
_BB_AUTH = {10003, 10004, 10007, 33004, 10010}


async def _bb(k, path, params: dict | None = None, body: dict | None = None):
    params = {key: v for key, v in (params or {}).items() if v is not None}
    q = urlencode(params)
    raw = json.dumps(body, separators=(",", ":")) if body is not None else ""
    ts, rw = str(_ms()), "10000"
    h = {"X-BAPI-API-KEY": k["key"], "X-BAPI-TIMESTAMP": ts, "X-BAPI-RECV-WINDOW": rw,
         "X-BAPI-SIGN": _hex(k["secret"], ts + k["key"] + rw + (raw if body is not None else q)),
         "Content-Type": "application/json"}
    try:
        d = await _req("POST" if body is not None else "GET", BB + path, h, q, raw or None)
    except ApiErr as e:
        if "cloudfront" in e.text.lower() or "country" in e.text.lower():
            raise ApiErr("geo", e.text[:200])
        raise
    if not isinstance(d, dict):
        raise ApiErr("api", str(d)[:200])
    rc = d.get("retCode")
    if rc not in (0, "0"):
        rc = int(_f(rc))
        code = "auth" if rc in _BB_AUTH else "noperm" if rc == 10005 else "api"
        raise ApiErr(code, f"{rc}: {str(d.get('retMsg'))[:180]}")
    return d.get("result") or {}


async def _bb_pub(path, params: dict) -> dict:
    d = await _get(BB + path, {}, urlencode(params))
    if not isinstance(d, dict) or d.get("retCode") not in (0, "0"):
        raise ApiErr("api", json.dumps(d)[:200] if isinstance(d, dict) else str(d)[:200])
    return d.get("result") or {}


async def _bb_wallet(k) -> tuple[str, dict]:
    """("UNIFIED"|"CLASSIC", hisob). Klassik hisobda UNIFIED so'rovi xato qaytaradi."""
    try:
        d = await _bb(k, "/v5/account/wallet-balance", {"accountType": "UNIFIED"})
        return "UNIFIED", _first(d.get("list"))
    except ApiErr as e:
        if e.code in ("auth", "geo", "net"):
            raise
        return "CLASSIC", {}


async def bb_spot(k):
    kind, acc = await _bb_wallet(k)
    if kind == "CLASSIC":
        acc = _first((await _bb(k, "/v5/account/wallet-balance", {"accountType": "SPOT"})).get("list"))
    return {str(c.get("coin")).upper(): _f(c.get("walletBalance")) for c in acc.get("coin") or [] if c.get("coin")}


async def bb_fut(k):
    kind, acc = await _bb_wallet(k)
    if kind == "UNIFIED":
        up = _f(acc.get("totalPerpUPL"))
        return up, up
    acc = _first((await _bb(k, "/v5/account/wallet-balance", {"accountType": "CONTRACT"})).get("list"))
    usdt = next((c for c in acc.get("coin") or [] if c.get("coin") == "USDT"), {})
    return _f(usdt.get("equity")), _f(usdt.get("unrealisedPnl"))


def _bb_ps(idx) -> str:
    return {1: "LONG", 2: "SHORT"}.get(int(_f(idx)), "BOTH")


async def _bb_poslist(k, sym=None) -> list:
    d = await _bb(k, "/v5/position/list", {"category": "linear", "symbol": sym,
                                           "settleCoin": None if sym else "USDT", "limit": 200})
    return d.get("list") or []


async def bb_pos(k):
    out = []
    for p in await _bb_poslist(k):
        qty = _f(p.get("size"))
        if not qty:
            continue
        out.append({"sym": str(p.get("symbol")).upper(), "side": "long" if p.get("side") == "Buy" else "short",
                    "qty": qty, "entry": _f(p.get("avgPrice")), "mark": _f(p.get("markPrice")) or None,
                    "upnl": _f(p.get("unrealisedPnl")), "lev": _f(p.get("leverage")),
                    "liq": _f(p.get("liqPrice")) or None, "ps": _bb_ps(p.get("positionIdx")),
                    "tp": _f(p.get("takeProfit")) or None, "sl": _f(p.get("stopLoss")) or None})
    return out


async def _bb_key(k) -> dict:
    return await _bb(k, "/v5/user/query-api")


async def bb_perms(k):
    p = (await _bb_key(k)).get("permissions") or {}
    return bool(p.get("Withdraw"))


async def bb_trade_perms(k) -> dict:
    d = await _bb_key(k)
    if int(_f(d.get("readOnly"))) == 1:
        return {"spot": False, "fut": False}
    p = d.get("permissions") or {}
    return {"spot": "SpotTrade" in (p.get("Spot") or []),
            "fut": bool(set(p.get("ContractTrade") or []) | set(p.get("Derivatives") or []))}


async def bb_depth(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym, cat = _sym(a), ("linear" if a.get("mkt") == "fut" else "spot")
    d, t = await asyncio.gather(_bb_pub("/v5/market/orderbook", {"category": cat, "symbol": sym, "limit": 50}),
                                _bb_pub("/v5/market/tickers", {"category": cat, "symbol": sym}))
    tk = _first(t.get("list"))
    return _book(sym, mkt, _lv(d.get("b")), _lv(d.get("a")), _f(tk.get("lastPrice")),
                 _chg(tk.get("lastPrice"), tk.get("prevPrice24h")))


async def bb_filters(mkt: str, sym: str) -> dict:
    hit = _FX.get(("bb" + mkt, sym))
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    d = await _bb_pub("/v5/market/instruments-info", {"category": "linear" if mkt == "fut" else "spot", "symbol": sym})
    s = _first(d.get("list"))
    if not s or s.get("symbol") != sym:
        raise ApiErr("api", f"{sym}: Bybit {'Futures' if mkt == 'fut' else 'Spot'}'da bunday juftlik yo'q")
    lot, pf = s.get("lotSizeFilter") or {}, s.get("priceFilter") or {}
    if mkt == "fut":
        fx = {"step": _f(lot.get("qtyStep")), "min_qty": _f(lot.get("minOrderQty")),
              "min_notional": _f(lot.get("minNotionalValue")), "max_lev": _f((s.get("leverageFilter") or {}).get("maxLeverage"))}
    else:
        fx = {"step": _f(lot.get("basePrecision")), "min_qty": _f(lot.get("minOrderQty")),
              "min_notional": _f(lot.get("minOrderAmt")), "qstep": _f(lot.get("quotePrecision"))}
    fx.update(tick=_f(pf.get("tickSize")), base=s.get("baseCoin"), quote=s.get("quoteCoin") or "USDT")
    fx["mstep"] = fx["step"]
    _FX[("bb" + mkt, sym)] = (time.time(), fx)
    return fx


async def bb_info(k, a) -> dict:
    mkt = "fut" if a.get("mkt") == "fut" else "spot"
    sym = _sym(a)
    fx, book, perms = await asyncio.gather(bb_filters(mkt, sym), bb_depth(None, {"mkt": mkt, "sym": sym}),
                                           bb_trade_perms(k))
    out = {"mkt": mkt, "sym": sym, "price": book.get("last"), "fx": fx, "perm": perms}
    kind, acc = await _bb_wallet(k)
    coins = {c.get("coin"): c for c in acc.get("coin") or []}
    free = lambda c: max(0.0, _f(c.get("walletBalance")) - _f(c.get("locked")) - _f(c.get("totalOrderIM"))
                         - _f(c.get("totalPositionIM")))
    if mkt == "spot":
        if kind == "CLASSIC":
            acc = _first((await _bb(k, "/v5/account/wallet-balance", {"accountType": "SPOT"})).get("list"))
            coins = {c.get("coin"): c for c in acc.get("coin") or []}
        out["avail"] = {"quote": free(coins.get(fx["quote"]) or {}), "base": free(coins.get(fx["base"]) or {})}
    else:
        if kind == "UNIFIED":
            out["avail"] = {"quote": _f(acc.get("totalAvailableBalance"))}
        else:
            acc = _first((await _bb(k, "/v5/account/wallet-balance", {"accountType": "CONTRACT"})).get("list"))
            u = next((c for c in acc.get("coin") or [] if c.get("coin") == "USDT"), {})
            out["avail"] = {"quote": _f(u.get("availableToWithdraw")) or free(u)}
        pl = await _bb_poslist(k, sym)
        out["dual"] = any(int(_f(p.get("positionIdx"))) in (1, 2) for p in pl)
        out["lev"] = int(_f(_first(pl).get("leverage"))) or None
    return out


async def _bb_order(k, b: dict) -> dict:
    return await _bb(k, "/v5/order/create", body=b)


async def bb_fut_order(k, a) -> dict:
    _need(await bb_trade_perms(k), "fut")
    sym = _sym(a)
    side = "long" if a.get("side") == "long" else "short"
    typ = "Limit" if a.get("type") == "limit" else "Market"
    margin, lev = _pos(a, "margin"), int(_pos(a, "lev", hi=200))
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    fx = await bb_filters("fut", sym)
    try:
        await _bb(k, "/v5/position/set-leverage", body={"category": "linear", "symbol": sym,
                                                         "buyLeverage": str(lev), "sellLeverage": str(lev)})
    except ApiErr as e:
        if "110043" not in e.text:          # leveraj o'zgarmagan — xato emas
            raise
    price = _round(_pos(a, "price"), fx["tick"]) if typ == "Limit" else _dec(await _xprice("bybit", "fut", sym) or 0)
    if price <= 0:
        raise ApiErr("api", "price")
    qty = _floor(_dec(margin) * lev / price, fx["step"])
    if qty <= 0 or float(qty) < fx["min_qty"] or float(qty * price) < fx["min_notional"]:
        raise ApiErr("small", f"min {fx['min_qty']}")
    b = {"category": "linear", "symbol": sym, "side": "Buy" if side == "long" else "Sell", "orderType": typ,
         "qty": _s(qty), "positionIdx": 0}
    if typ == "Limit":
        b.update(price=_s(price), timeInForce="GTC")
    if tp or sl:
        b["tpslMode"] = "Full"
    if tp:
        b.update(takeProfit=_s(_round(tp, fx["tick"])), tpTriggerBy="MarkPrice")
    if sl:
        b.update(stopLoss=_s(_round(sl, fx["tick"])), slTriggerBy="MarkPrice")
    try:
        d = await _bb_order(k, b)
    except ApiErr as e:
        if "position idx" not in e.text.lower():
            raise
        b["positionIdx"] = 1 if side == "long" else 2      # hedge rejimi
        d = await _bb_order(k, b)
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "qty": float(qty), "sym": sym, "side": side,
            "type": typ.lower(), "lev": lev, "warn": []}


async def _bb_position(k, sym, ps=None) -> dict | None:
    for p in await bb_pos(k):
        if p["sym"] == sym and (not ps or ps == "BOTH" or p["ps"] in ("BOTH", ps)):
            return p
    return None


async def bb_fut_close(k, a) -> dict:
    sym = _sym(a)
    frac = _pos(a, "frac", hi=1.0)
    p = await _bb_position(k, sym, str(a.get("ps") or "BOTH").upper())
    if p is None:
        raise ApiErr("nopos", sym)
    fx = await bb_filters("fut", sym)
    qty = _dec(p["qty"]) if frac >= 0.999 else _floor(_dec(p["qty"]) * _dec(frac), fx["step"])
    if qty <= 0:
        raise ApiErr("small", "qty")
    d = await _bb_order(k, {"category": "linear", "symbol": sym, "side": "Sell" if p["side"] == "long" else "Buy",
                            "orderType": "Market", "qty": _s(qty), "reduceOnly": True,
                            "positionIdx": {"LONG": 1, "SHORT": 2}.get(p["ps"], 0)})
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "qty": float(qty), "sym": sym}


def _bb_ord_row(o: dict, fut: bool) -> dict:
    st = str(o.get("stopOrderType") or "")
    algo = fut and st in ("TakeProfit", "StopLoss", "PartialTakeProfit", "PartialStopLoss", "Stop", "TrailingStop")
    typ = ("take_profit_market" if "TakeProfit" in st else "stop_market") if algo else str(o.get("orderType")).lower()
    return {"sym": str(o.get("symbol")).upper(), "id": str(o.get("orderId")), "algo": algo,
            "side": str(o.get("side")).lower(), "type": typ, "price": _f(o.get("price")) if not algo else 0.0,
            "trigger": _f(o.get("triggerPrice")) or None, "qty": _f(o.get("qty")), "filled": _f(o.get("cumExecQty")),
            "close": bool(o.get("reduceOnly")) or algo, "ps": _bb_ps(o.get("positionIdx")), "kind": st,
            "t": int(_f(o.get("createdTime")))}


async def _bb_open(k, cat: str) -> list:
    out, cur = [], None
    for _ in range(5):
        d = await _bb(k, "/v5/order/realtime", {"category": cat, "settleCoin": "USDT" if cat == "linear" else None,
                                                "limit": 50, "cursor": cur})
        out += [_bb_ord_row(o, cat == "linear") for o in d.get("list") or []]
        cur = d.get("nextPageCursor")
        if not cur:
            break
    out.sort(key=lambda x: -x["t"])
    return out


async def bb_fut_open(k, a=None) -> list:
    return await _bb_open(k, "linear")


async def bb_spot_open(k, a=None) -> list:
    return [{x_: v for x_, v in o.items() if x_ not in ("algo", "close", "ps", "kind", "trigger")}
            for o in await _bb_open(k, "spot")]


async def bb_fut_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    o = next((x for x in await bb_fut_open(k) if x["id"] == oid), None) if a.get("algo") else None
    if o and o["kind"] in ("TakeProfit", "StopLoss"):     # pozitsiya TP/SL — trading-stop orqali olinadi
        b = {"category": "linear", "symbol": sym, "tpslMode": "Full",
             "positionIdx": {"LONG": 1, "SHORT": 2}.get(o["ps"], 0)}
        b["takeProfit" if o["kind"] == "TakeProfit" else "stopLoss"] = "0"
        await _bb(k, "/v5/position/trading-stop", body=b)
    else:
        await _bb(k, "/v5/order/cancel", body={"category": "linear", "symbol": sym, "orderId": oid})
    return {"id": oid, "status": "CANCELED"}


async def bb_fut_tpsl(k, a) -> dict:
    sym = _sym(a)
    tp, sl = _pos(a, "tp", False), _pos(a, "sl", False)
    p = await _bb_position(k, sym, str(a.get("ps") or "BOTH").upper())
    if p is None:
        raise ApiErr("nopos", sym)
    fx = await bb_filters("fut", sym)
    b = {"category": "linear", "symbol": sym, "tpslMode": "Full", "positionIdx": {"LONG": 1, "SHORT": 2}.get(p["ps"], 0),
         "takeProfit": _s(_round(tp, fx["tick"])) if tp else "0", "stopLoss": _s(_round(sl, fx["tick"])) if sl else "0",
         "tpTriggerBy": "MarkPrice", "slTriggerBy": "MarkPrice"}
    warn = []
    try:
        await _bb(k, "/v5/position/trading-stop", body=b)
    except ApiErr as e:
        if "34040" not in e.text:           # "not modified" — o'zgarish yo'q
            warn.append("TP/SL: " + e.text[:120])
    return {"sym": sym, "tp": tp, "sl": sl, "warn": warn}


async def bb_fut_modify(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    fx = await bb_filters("fut", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    await _bb(k, "/v5/order/amend", body={"category": "linear", "symbol": sym, "orderId": oid, "price": price})
    return {"id": oid, "price": _f(price), "status": "NEW"}


async def bb_spot_order(k, a) -> dict:
    _need(await bb_trade_perms(k), "spot")
    sym = _sym(a)
    side = "buy" if a.get("side") == "buy" else "sell"
    typ = "limit" if a.get("type") == "limit" else "market"
    fx = await bb_filters("spot", sym)
    b = {"category": "spot", "symbol": sym, "side": "Buy" if side == "buy" else "Sell",
         "orderType": "Limit" if typ == "limit" else "Market"}
    if typ == "limit":
        price = _round(_pos(a, "price"), fx["tick"])
        qty = (_floor(_dec(_pos(a, "quote")) / price, fx["step"]) if side == "buy" and a.get("qty") in (None, "")
               else _floor(_pos(a, "qty"), fx["step"]))
        if qty <= 0 or float(qty) < fx["min_qty"]:
            raise ApiErr("small", f"min {fx['min_qty']}")
        b.update(price=_s(price), qty=_s(qty), timeInForce="GTC")
    elif side == "buy" and a.get("qty") in (None, ""):
        b.update(qty=_s(_floor(_pos(a, "quote"), fx.get("qstep") or "0.01")), marketUnit="quoteCoin")
    else:
        qty = _floor(_pos(a, "qty"), fx["step"])
        if qty <= 0:
            raise ApiErr("small", "qty")
        b.update(qty=_s(qty), marketUnit="baseCoin")
    d = await _bb_order(k, b)
    return {"id": str(d.get("orderId") or ""), "status": "NEW", "sym": sym, "side": side, "type": typ}


async def bb_spot_cancel(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    await _bb(k, "/v5/order/cancel", body={"category": "spot", "symbol": sym, "orderId": oid})
    return {"id": oid, "status": "CANCELED"}


async def bb_spot_modify(k, a) -> dict:
    sym, oid = _sym(a), _oid(a)
    fx = await bb_filters("spot", sym)
    price = _s(_round(_pos(a, "price"), fx["tick"]))
    await _bb(k, "/v5/order/amend", body={"category": "spot", "symbol": sym, "orderId": oid, "price": price})
    return {"id": oid, "price": _f(price), "status": "NEW"}


async def _bb_windows(k, path, cat, t_from, t_to, row) -> list:
    """Bybit tarix so'rovlari bir martada ≤ 7 kun: oraliq bo'laklarga bo'linadi, 6 tadan parallel."""
    W, wins, t0 = 7 * 86_400_000 - 1000, [], t_from
    while t0 < t_to:
        wins.append((t0, min(t_to, t0 + W)))
        t0 += W
    sem = asyncio.Semaphore(6)

    async def one(a, b):
        out, cur = [], None
        async with sem:
            for _ in range(20):
                d = await _bb(k, path, {"category": cat, "startTime": a, "endTime": b, "limit": 100, "cursor": cur})
                out += [r for x in d.get("list") or [] for r in row(x)]
                cur = d.get("nextPageCursor")
                if not cur:
                    break
        return out
    res = await asyncio.gather(*(one(a, b) for a, b in wins))
    return [r for part in res for r in part]


def _bb_pnl_rows(x) -> list:
    oid, t = str(x.get("orderId")), int(_f(x.get("updatedTime") or x.get("createdTime")))
    sym, fee = str(x.get("symbol")).upper(), _f(x.get("openFee")) + _f(x.get("closeFee"))
    out = [{"key": "b" + oid, "type": "REALIZED_PNL", "sym": sym, "amt": _f(x.get("closedPnl")) + fee,
            "asset": "USDT", "t": t, "trade": oid}]
    if fee:
        out.append({"key": "bf" + oid, "type": "COMMISSION", "sym": sym, "amt": -fee, "asset": "USDT", "t": t,
                    "trade": oid})
    return out


def _bb_exec_rows(x) -> list:
    return [_spot_row("b" + str(x.get("execId")), str(x.get("symbol")).upper(), str(x.get("orderId")),
                      "buy" if x.get("side") == "Buy" else "sell", _f(x.get("execQty")), _f(x.get("execValue")),
                      abs(_f(x.get("execFee"))), str(x.get("feeCurrency") or ""), int(_f(x.get("execTime"))))]


async def bb_hist(k, a) -> dict:
    """Futures yopilgan PnL (`closed-pnl`) + spot savdolar (`execution/list`), 2 yilgacha."""
    now = _ms()
    lim = now - 729 * 86_400_000
    since = max(int(a.get("since") or 0), lim)
    spot_t = dict(a.get("spot_t") or {})
    s0 = max(int(spot_t.get("_all") or 0) - 60_000, int(a.get("year_from") or since), lim)
    fut, spot = await asyncio.gather(
        _bb_windows(k, "/v5/position/closed-pnl", "linear", since, now, _bb_pnl_rows),
        _bb_windows(k, "/v5/execution/list", "spot", s0, now, _bb_exec_rows), return_exceptions=True)
    errs = []
    for name, r in (("fut", fut), ("spot", spot)):
        if isinstance(r, ApiErr) and r.code == "auth":
            raise r
        if isinstance(r, BaseException):
            errs.append(name + ": " + (r.text[:120] if isinstance(r, ApiErr) else type(r).__name__))
    if not isinstance(spot, BaseException):
        spot_t["_all"] = now
    return {"inc": fut if isinstance(fut, list) else [], "spot": spot if isinstance(spot, list) else [],
            "spot_t": spot_t, "errs": errs, "depth": "Bybit: 2 yilgacha"}


# ─────────────── birja → amallar ───────────────

TRADE_IMPL = {
    "bitget": {"info": bg_info, "spot_order": bg_spot_order, "spot_open": bg_spot_open, "spot_cancel": bg_spot_cancel,
               "spot_modify": bg_spot_modify, "fut_order": bg_fut_order, "fut_close": bg_fut_close,
               "fut_open": bg_fut_open, "fut_cancel": bg_fut_cancel, "fut_tpsl": bg_fut_tpsl,
               "fut_modify": bg_fut_modify},
    "bingx": {"info": bx_info, "spot_order": bx_spot_order, "spot_open": bx_spot_open, "spot_cancel": bx_spot_cancel,
              "spot_modify": bx_spot_modify, "fut_order": bx_fut_order, "fut_close": bx_fut_close,
              "fut_open": bx_fut_open, "fut_cancel": bx_fut_cancel, "fut_tpsl": bx_fut_tpsl,
              "fut_modify": bx_fut_modify},
    "mexc": {"info": mx_info, "spot_order": mx_spot_order, "spot_open": mx_spot_open, "spot_cancel": mx_spot_cancel,
             "spot_modify": mx_spot_modify, "fut_order": _mx_fut_closed, "fut_close": _mx_fut_closed,
             "fut_open": _no_open, "fut_cancel": _mx_fut_closed, "fut_tpsl": _mx_fut_closed,
             "fut_modify": _mx_fut_closed},
}
TRADE_IMPL["bitunix"] = {"info": bu_info, "spot_order": bu_spot_order, "spot_open": bu_spot_open,
                         "spot_cancel": bu_spot_cancel, "spot_modify": bu_spot_modify, "fut_order": bu_fut_order,
                         "fut_close": bu_fut_close, "fut_open": bu_fut_open, "fut_cancel": bu_fut_cancel,
                         "fut_tpsl": bu_fut_tpsl, "fut_modify": bu_fut_modify}
TRADE_IMPL["bybit"] = {"info": bb_info, "spot_order": bb_spot_order, "spot_open": bb_spot_open,
                       "spot_cancel": bb_spot_cancel, "spot_modify": bb_spot_modify, "fut_order": bb_fut_order,
                       "fut_close": bb_fut_close, "fut_open": bb_fut_open, "fut_cancel": bb_fut_cancel,
                       "fut_tpsl": bb_fut_tpsl, "fut_modify": bb_fut_modify}
TRADE_PERMS = {"binance": None, "bitget": bg_trade_perms, "bingx": bx_trade_perms, "mexc": mx_trade_perms,
               "bitunix": bu_trade_perms, "bybit": bb_trade_perms}


# ═══════════════════ 370: Binance Stocks — haqiqiy AQSh aksiyalari / ETF (+ bStocks token) ═══════════════════
# Rasmiy SDK (`binance-sdk-stocks` 1.8.1 / `@binance/stocks`) bo'yicha: `/sapi/v1/equity/*`, oddiy Binance
# kaliti va HMAC imzosi, parametrlar camelCase, POST ham query bilan. Narx AQSh dollarida, kotirovka USDC
# (standart). BUY MARKET — `notional`; LIMIT — price (2 xona) + quantity + tradingSession (RTH/EXTENDED/24H);
# SELL MARKET — quantity. Ulushli aksiya: quantity kasr yoki notional; GTC kasr bo'lsa — EXTENDED/24H.
# `tokenize` (standart true) — tokenlash yoqilgan aksiya sotib olinganda bStock tokeniga aylanadi.
# Qoldiqlar uchun alohida endpoint YO'Q — portfel savdo tarixidan (xarid − sotuv) yig'iladi.
_STK: dict = {}          # kesh: "list", "tok" -> (ts, data)


async def _stk_pub(k, path, params=None):
    """MARKET_DATA — faqat API kaliti sarlavhada (imzosiz)."""
    d = await _req("GET", SAPI + path, {"X-MBX-APIKEY": k["key"]}, urlencode(params or {}))
    if isinstance(d, dict) and isinstance(d.get("code"), int) and d["code"] < 0:
        raise ApiErr("auth" if d["code"] in (-2014, -2015, -1022, -2008) else "api", json.dumps(d)[:200])
    return d


def _stk_sym(a) -> str:
    s = str(a.get("sym") or "").upper().strip()
    if not s or len(s) > 12 or not all(ch.isalnum() or ch in ".-" for ch in s) or not s.isascii():
        raise ApiErr("bad", "symbol")
    return s


async def _stk_rules(k) -> dict:
    hit = _STK.get("list")
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    d = await _stk_pub(k, "/sapi/v1/equity/market/exchangeInfo") or {}
    rules = {}
    for x in d.get("symbols") or []:
        if not x.get("symbol"):
            continue
        rules[str(x["symbol"]).upper()] = {
            "tr": str(x.get("tradability") or ""), "fr": bool(x.get("fractionable")),
            "ext": bool(x.get("extendedSession")), "on": bool(x.get("overnightSupported")),
            "step": _f(x.get("stepSize")) or 1e-9, "min_qty": _f(x.get("minQty")),
            "max_qty": _f(x.get("maxQty")), "min_notional": _f(x.get("minNotional")),
            "max_notional": _f(x.get("maxNotional")),
            "name": str(x.get("name") or x.get("companyName") or x.get("securityName") or x.get("description") or "")[:60]}
    _STK["list"] = (time.time(), rules)
    return rules


async def _stk_tokens(k) -> dict:
    """aksiya -> bStock token kodi (tokenlash yoqilganlari)."""
    hit = _STK.get("tok")
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    d = await _stk_pub(k, "/sapi/v1/equity/market/tokenized-assets") or []
    rows = d if isinstance(d, list) else (d.get("rows") or d.get("data") or [])
    tok = {str(x.get("underlyingEquitySymbol") or "").upper(): {"code": x.get("assetCode"), "name": x.get("assetName"),
                                                                 "mul": _f(x.get("multiplier")) or 1.0}
           for x in rows if x.get("underlyingEquitySymbol") and x.get("assetCode")}
    _STK["tok"] = (time.time(), tok)
    return tok


def _stk_ok(tr: str) -> bool:
    # 650: Binance holat nomlari oldindan ma'lum emas (masalan TRADABLE_24H) — faqat aniq to'xtatilganlar chiqariladi
    t = tr.upper()
    return not any(x in t for x in ("NON", "NOT", "HALT", "SUSPEND", "DELIST", "CLOSE", "DISABLE", "BREAK"))


async def stk_list(k, a=None) -> dict:
    """Savdo qilinadigan aksiyalar (ixcham): [ticker, fractionable, tokenlanadimi]."""
    rules, tok = await asyncio.gather(_stk_rules(k), _stk_tokens(k), return_exceptions=True)
    if isinstance(rules, BaseException):
        raise rules
    tok = tok if isinstance(tok, dict) else {}
    ok = {s: r for s, r in rules.items() if _stk_ok(r["tr"])}
    if rules and not ok:                 # 650: holat nomlari kutilganidan boshqa — hammasi ko'rsatiladi (bo'sh ro'yxat emas)
        ok = rules
    out = [[s, 1 if r["fr"] else 0, 1 if s in tok else 0, r.get("name") or (tok.get(s) or {}).get("name") or ""]
           for s, r in ok.items()]
    out.sort(key=lambda x: (-x[2], x[0]))
    log.info("Aksiyalar ro'yxati: exchangeInfo %s ta, savdoda %s ta, tokenlar %s ta, holatlar: %s", len(rules), len(ok), len(tok),
             sorted({r["tr"] for r in rules.values()})[:6])
    return {"s": out, "n": len(out)}


async def stk_quote(k, a) -> dict:
    sym = _stk_sym(a)
    d = await _stk_pub(k, "/sapi/v1/equity/market/quote", {"symbol": sym}) or {}
    bid, ask = _f(d.get("bidPrice")), _f(d.get("askPrice"))
    last = (bid + ask) / 2 if bid and ask else (bid or ask)
    return {"sym": sym, "bid": bid, "ask": ask, "last": last}


async def _stk_quote_bal(k) -> dict:
    d = await _bn(k, SAPI, "/api/v3/account", {"omitZeroBalances": "true"})
    return {b["asset"]: _f(b["free"]) for b in d.get("balances", [])}


async def stk_hold(k, a=None) -> dict:
    """Portfel: savdo tarixidan (xarid − sotuv, o'rtacha narx) + spotdagi bStock tokenlar; joriy narx kotirovkadan."""
    pos: dict = {}
    page = 1
    for _ in range(20):
        # 649: startTime va endTime majburiy (aks holda -1102); aksiyalar savdosi 2024 dan keyin boshlangan
        d = await _bn_send(k, SAPI, "/sapi/v1/equity/trade/history", "GET",
                           {"current": page, "size": 100, "startTime": 1704067200000, "endTime": _ms()}) or {}
        rows = d.get("rows") or d.get("data") or (d if isinstance(d, list) else [])
        for r in rows:
            s = str(r.get("symbol") or "").upper()
            q, tot = _f(r.get("qty")), _f(r.get("total")) or _f(r.get("qty")) * _f(r.get("price"))
            p = pos.setdefault(s, {"qty": 0.0, "cost": 0.0, "real": 0.0})
            if str(r.get("side")).upper() == "BUY":
                p["qty"] += q
                p["cost"] += tot
            elif p["qty"] > 0:
                avg = p["cost"] / p["qty"]
                sold = min(q, p["qty"])
                p["real"] += tot - avg * sold
                p["cost"] -= avg * sold
                p["qty"] -= sold
        total = int(_f(d.get("total"))) if isinstance(d, dict) else 0
        if len(rows) < 100 or (total and page * 100 >= total):
            break
        page += 1
    tok = {}
    try:
        tok = await _stk_tokens(k)
    except ApiErr:
        pass
    bal = await _stk_quote_bal(k)
    held = [s for s, p in pos.items() if p["qty"] > 1e-9]
    out = []
    quotes = await asyncio.gather(*(stk_quote(k, {"sym": s}) for s in held[:25]), return_exceptions=True)
    qm = {q["sym"]: q["last"] for q in quotes if isinstance(q, dict)}
    for s in held:
        p = pos[s]
        avg = p["cost"] / p["qty"] if p["qty"] else 0
        px = qm.get(s)
        t = tok.get(s)
        out.append({"sym": s, "qty": round(p["qty"], 9), "avg": avg, "price": px,
                    "val": px * p["qty"] if px else None, "upnl": (px - avg) * p["qty"] if px else None,
                    "real": p["real"], "tok": (t or {}).get("code"), "tok_qty": bal.get((t or {}).get("code") or "", 0.0)})
    out.sort(key=lambda x: -(x["val"] or 0))
    return {"pos": out, "cash": {"USDC": bal.get("USDC", 0.0), "USDT": bal.get("USDT", 0.0)}}


async def stk_info(k, a) -> dict:
    sym = _stk_sym(a)
    rules, q, bal = await asyncio.gather(_stk_rules(k), stk_quote(k, {"sym": sym}), _stk_quote_bal(k))
    r = rules.get(sym)
    if not r:
        raise ApiErr("api", f"{sym}: Binance Stocks'da bunday aksiya yo'q")
    tok = {}
    try:
        tok = await _stk_tokens(k)
    except ApiErr:
        pass
    return {"sym": sym, "price": q["last"], "bid": q["bid"], "ask": q["ask"], "fx": r,
            "avail": {"quote": bal.get("USDC", 0.0), "usdt": bal.get("USDT", 0.0)},
            "tok": (tok.get(sym) or {}).get("code"), "mkt": "stk", "perm": {"stk": True}}


async def stk_order(k, a) -> dict:
    sym = _stk_sym(a)
    side = "BUY" if a.get("side") == "buy" else "SELL"
    typ = "LIMIT" if a.get("type") == "limit" else "MARKET"
    r = (await _stk_rules(k)).get(sym)
    if not r:
        raise ApiErr("api", f"{sym}: Binance Stocks'da bunday aksiya yo'q")
    p = {"symbol": sym, "side": side, "orderType": typ, "walletType": "MAIN"}
    if typ == "MARKET" and side == "BUY":
        notional = _floor(_pos(a, "quote"), "0.01")
        if r["min_notional"] and float(notional) < r["min_notional"]:
            raise ApiErr("small", f"min ${r['min_notional']}")
        p["notional"] = _s(notional)
    else:
        q0 = _pos(a, "qty")
        if not r["fr"] and q0 != int(q0):
            raise ApiErr("bad", f"{sym}: ulushli (kasr) miqdor ruxsat etilmagan")
        qty = _floor(q0, r["step"])
        if qty <= 0 or (r["min_qty"] and float(qty) < r["min_qty"]):
            raise ApiErr("small", f"min {r['min_qty']}")
        p["quantity"] = _s(qty)
    if typ == "LIMIT":
        p["price"] = _s(_round(_pos(a, "price"), "0.01"))
        ses = str(a.get("session") or "RTH").upper()
        p["tradingSession"] = ses if ses in ("RTH", "EXTENDED", "24H") else "RTH"
        tif = str(a.get("tif") or "DAY").upper()
        p["timeInForce"] = tif if tif in ("DAY", "GTC") else "DAY"
        if p["timeInForce"] == "GTC" and "." in p["quantity"] and p["tradingSession"] == "RTH":
            p["tradingSession"] = "EXTENDED"         # kasr GTC — faqat EXTENDED/24H
    if a.get("tok") is not None:
        p["tokenize"] = "true" if a.get("tok") in (True, 1, "1", "true") else "false"
    d = await _bn_send(k, SAPI, "/sapi/v1/equity/order/place", "POST", p) or {}
    return {"id": str(d.get("orderId") or ""), "status": d.get("status") or "NEW", "sym": sym,
            "side": side.lower(), "type": typ.lower()}


async def stk_open(k, a=None) -> list:
    d = await _bn_send(k, SAPI, "/sapi/v1/equity/order/open-orders", "GET", {}) or []
    rows = d if isinstance(d, list) else (d.get("rows") or d.get("data") or [])
    return [{"id": str(o.get("orderId")), "sym": str(o.get("symbol") or "").upper(), "side": str(o.get("side")).lower(),
             "type": str(o.get("orderType")).lower(), "price": _f(o.get("limitPrice")), "qty": _f(o.get("qty")),
             "notional": _f(o.get("notional")), "filled": _f(o.get("filledQty")), "session": o.get("session"),
             "status": o.get("status"), "t": int(_f(o.get("createdAt")))} for o in rows]


async def stk_cancel(k, a) -> dict:
    oid = _oid(a)
    await _bn_send(k, SAPI, "/sapi/v1/equity/order/cancel", "POST", {"orderId": oid})
    return {"id": oid, "status": "CANCELED"}


async def stk_disc(k, a=None) -> dict:
    """AQSh aksiyalari shartlarini qabul qilish (bir marta, kalit egasining hisobi uchun)."""
    d = await _bn_send(k, SAPI, "/sapi/v1/equity/account/disclaimer", "POST", {}) or {}
    return {"ok": True, "r": d}


async def stk_mint(k, a) -> dict:
    """Aksiya → bStock token (1:1)."""
    sym = _stk_sym(a)
    qty = _floor(_pos(a, "qty"), "0.00000001")
    d = await _bn_send(k, SAPI, "/sapi/v1/equity/tokenized/mint", "POST",
                       {"underlyingAsset": sym, "underlyingAssetAmount": _s(qty)}) or {}
    return {"id": str(d.get("issuerRequestId") or d.get("requestId") or ""), "status": d.get("status") or "PENDING"}


async def stk_redeem(k, a) -> dict:
    """bStock token → aksiya."""
    asset = _stk_sym({"sym": a.get("asset") or a.get("sym")})
    qty = _floor(_pos(a, "qty"), "0.00000001")
    d = await _bn_send(k, SAPI, "/sapi/v1/equity/tokenized/redeem", "POST",
                       {"tokenizedAsset": asset, "tokenizedAssetAmount": _s(qty)}) or {}
    return {"id": str(d.get("issuerRequestId") or d.get("requestId") or ""), "status": d.get("status") or "PENDING"}


STK_OPS = {"stk_list": stk_list, "stk_quote": stk_quote, "stk_info": stk_info, "stk_hold": stk_hold,
           "stk_order": stk_order, "stk_open": stk_open, "stk_cancel": stk_cancel, "stk_disc": stk_disc,
           "stk_mint": stk_mint, "stk_redeem": stk_redeem}


TRADE_OPS = {
    "depth": bn_depth,
    "info": bn_info, "spot_order": bn_spot_order, "spot_open": bn_spot_open,
    "spot_cancel": bn_spot_cancel, "fut_order": bn_fut_order, "fut_close": bn_fut_close,
    "fut_open": bn_fut_open, "fut_cancel": bn_fut_cancel, "fut_tpsl": bn_fut_tpsl,
    "fut_modify": bn_fut_modify, "spot_modify": bn_spot_modify,
    **STK_OPS,                       # 370: Binance Stocks (faqat Binance)
}
TRADE_READ = ("info", "spot_open", "fut_open", "depth", "stk_list", "stk_quote", "stk_info", "stk_hold", "stk_open")


async def trade(ex: str, k: dict, op: str, a: dict):
    if op == "hist_sync":                       # 335: boshqa birjalar tarixi (statistika)
        if ex not in HIST_EX:
            raise ApiErr("noex", ex)
        return await HIST_EX[ex](k, a or {})
    if op == "depth" and ex != "binance" and DEPTH_EX.get(ex):   # 343: ochiq order book
        return await DEPTH_EX[ex](k, a or {})
    if op in STK_OPS and ex != "binance":                     # 370: aksiyalar — faqat Binance
        raise ApiErr("bad", "stocks: faqat Binance")
    if ex != "binance" and op in TRADE_IMPL.get(ex, {}):      # 355: boshqa birjalar savdosi
        return await TRADE_IMPL[ex][op](k, a or {})
    if ex not in TRADE_EX:
        raise ApiErr("noex", ex)
    f = TRADE_OPS.get(op) or HIST_OPS.get(op)
    if f is None:
        raise ApiErr("bad", op)
    if ex == "binance" and op == "fut_open":          # 638: oqim tayyor bo'lsa — REST so'rovsiz (og'irligi 40+)
        st = _us_live(k)
        if st is not None:
            return list(st.ord)
        _us_touch(k)
    r = await f(k, a or {})
    if ex == "binance" and op in ("fut_order", "fut_close", "fut_cancel", "fut_tpsl", "fut_modify"):
        st = _us_live(k)                               # 638: o'z amalidan keyin holat darhol yangilanadi
        if st is not None:
            try:
                await st.sync()
            except Exception:
                st.dirty.set()
    return r


# ─────────────────────────── 334: savdo tarixi sinxronizatsiyasi (bazaga) ───────────────────────────
# Binance futures `income` oddiy API ~3 oy beradi; undan eskisi — asinxron yuklab olish
# (`/fapi/v1/income/asyn`, oyiga 5 so'rov, 1 yilgacha oraliq) → CSV havola.

async def bn_income_raw(k, a) -> list:
    """[start, end] (ms) oralig'idagi income yozuvlari, 7 kunlik oynalar, xom ko'rinishda."""
    start, end = int(a["start"]), int(a["end"])
    out, t = [], start
    while t < end:
        b = min(t + 7 * 86_400_000 - 1, end)
        s2 = t
        for _ in range(10):
            d = await _bn(k, FAPI, "/fapi/v1/income", {"startTime": s2, "endTime": b, "limit": 1000})
            if not isinstance(d, list) or not d:
                break
            out += d
            if len(d) < 1000:
                break
            s2 = int(d[-1]["time"]) + 1
        t = b + 1
    return [{"key": "i" + str(x.get("tranId") or ""), "type": x.get("incomeType"), "sym": x.get("symbol") or "",
             "amt": _f(x.get("income")), "asset": x.get("asset"), "t": int(x.get("time") or 0),
             "trade": str(x.get("tradeId") or "")} for x in out if x.get("tranId")]


async def bn_income_async_req(k, a) -> dict:
    d = await _bn(k, FAPI, "/fapi/v1/income/asyn", {"startTime": int(a["start"]), "endTime": int(a["end"])})
    return {"id": str(d.get("downloadId") or "")}


async def bn_income_async_get(k, a) -> dict:
    d = await _bn(k, FAPI, "/fapi/v1/income/asyn/id", {"downloadId": str(a["id"])})
    return {"status": str(d.get("status") or ""), "url": d.get("url") or d.get("s3Link") or "",
            "expired": bool(d.get("isExpired"))}


def _norm(h: str) -> str:
    return "".join(ch for ch in str(h).lower() if ch.isalnum())


def _parse_income_csv(raw: bytes) -> list:
    """Binance income CSV (zip ichida bo'lishi mumkin) → xom yozuvlar. Ustun nomlari
    moslashuvchan aniqlanadi (time/date, type, amount/income, symbol, asset, tranId)."""
    import csv, io, zipfile, hashlib as _h
    from datetime import datetime, timezone
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            name = next((n for n in z.namelist() if n.lower().endswith(".csv")), z.namelist()[0])
            raw = z.read(name)
    text = raw.decode("utf-8-sig", errors="replace")
    rd = csv.reader(io.StringIO(text))
    rows = list(rd)
    if not rows:
        return []
    hdr = [_norm(h) for h in rows[0]]

    def col(*names):
        for n in names:
            if n in hdr:
                return hdr.index(n)
        for i, h in enumerate(hdr):
            if any(n in h for n in names):
                return i
        return None
    ct, cy, ca = col("time", "date", "dateutc", "timeutc"), col("incometype", "type"), col("income", "amount", "change")
    cs, cas, cid = col("symbol", "pair", "contract"), col("asset", "coin"), col("tranid", "transactionid", "id")
    ctr = col("tradeid")
    if ct is None or cy is None or ca is None:
        log.warning("Income CSV ustunlari tanilmadi: %s", rows[0][:12])
        return []
    out = []
    for r in rows[1:]:
        if len(r) <= max(ct, cy, ca):
            continue
        tv = r[ct].strip()
        try:
            tm = int(float(tv)) if tv.replace(".", "").isdigit() else int(
                datetime.strptime(tv[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp() * 1000)
        except ValueError:
            continue
        ty = r[cy].strip().upper().replace(" ", "_")
        if "REALIZED" in ty:
            ty = "REALIZED_PNL"
        elif "FUNDING" in ty:
            ty = "FUNDING_FEE"
        elif "COMMISSION" in ty or ty in ("FEE", "TRADING_FEE"):
            ty = "COMMISSION"
        sym = r[cs].strip().upper() if cs is not None and cs < len(r) else ""
        tid = r[cid].strip() if cid is not None and cid < len(r) else ""
        key = "i" + tid if tid else "h" + _h.sha1(f"{tm}|{ty}|{sym}|{r[ca]}".encode()).hexdigest()[:20]
        out.append({"key": key, "type": ty, "sym": sym, "amt": _f(r[ca]),
                    "asset": r[cas].strip() if cas is not None and cas < len(r) else "",
                    "t": tm, "trade": r[ctr].strip() if ctr is not None and ctr < len(r) else ""})
    log.info("Income CSV: %s qator, ustunlar %s", len(out), rows[0][:10])
    return out


async def bn_income_async_fetch(k, a) -> list:
    url = str(a.get("url") or "")
    if not url.startswith("https://"):
        raise ApiErr("bad", "url")
    try:
        r = await _http.get(url, timeout=60)
    except (httpx.TimeoutException, httpx.TransportError) as e:
        raise ApiErr("net", type(e).__name__)
    if r.status_code >= 400:
        raise ApiErr("api", f"HTTP {r.status_code}")
    return _parse_income_csv(r.content)


async def bn_spot_candidates(k, a=None) -> list:
    """Spot savdo bo'lishi mumkin bo'lgan juftliklar: hozirgi + 30 kunlik suratlar aktivlari × kotirovkalar."""
    assets = set()
    try:
        for x, q in (await bn_spot(k)).items():
            if q > 0:
                assets.add(x)
    except ApiErr as e:
        if e.code == "auth":
            raise
    try:
        snap = await _bn(k, SAPI, "/sapi/v1/accountSnapshot", {"type": "SPOT", "limit": 30})
        for v in snap.get("snapshotVos") or []:
            for b in (v.get("data") or {}).get("balances") or []:
                if _f(b.get("free")) + _f(b.get("locked")) > 0:
                    assets.add(b.get("asset"))
    except ApiErr:
        pass
    assets = {x for x in assets if x and x not in STABLE}
    return [x + q for x in sorted(assets)[:40] for q in QUOTES]


async def bn_spot_mytrades(k, a) -> list:
    """Bitta juftlik savdolari `from_id` dan (eskidan yangiga), 1000 tagacha."""
    sym = _sym(a)
    p = {"symbol": sym, "limit": 1000}
    if a.get("from_id") is not None:
        p["fromId"] = int(a["from_id"])
    try:
        d = await _bn(k, SAPI, "/api/v3/myTrades", p)
    except ApiErr as e:
        if e.code == "auth":
            raise
        return []
    return [{"key": f"s{sym}:{x.get('id')}", "id": int(x.get("id") or 0), "sym": sym, "oid": x.get("orderId"),
             "side": "buy" if x.get("isBuyer") else "sell", "qty": _f(x.get("qty")), "quote": _f(x.get("quoteQty")),
             "price": _f(x.get("price")), "fee": _f(x.get("commission")), "fee_a": x.get("commissionAsset"),
             "t": int(x.get("time") or 0)} for x in (d if isinstance(d, list) else [])]


async def bn_spot_sync(k, a) -> dict:
    """Ko'p juftlik bir so'rovda: {syms: {SYM: from_id}} → savdolar (eskidan yangiga, juftlikka 5×1000 gacha),
    yangi kursorlar va mavjud bo'lmagan juftliklar (bad)."""
    cur = {str(x).upper(): (int(v) if v is not None else None) for x, v in (a.get("syms") or {}).items()}
    rows, cursors, bad = [], {}, []
    sem = asyncio.Semaphore(5)

    async def one(sym, fid):
        async with sem:
            got = []
            for _ in range(5):
                p = {"symbol": sym, "limit": 1000, "fromId": fid if fid is not None else 0}
                try:
                    d = await _bn(k, SAPI, "/api/v3/myTrades", p)
                except ApiErr as e:
                    if e.code == "auth":
                        raise
                    if "-1121" in e.text or "Invalid symbol" in e.text:
                        bad.append(sym)
                    return got
                lst = d if isinstance(d, list) else []
                got += lst
                if len(lst) < 1000:
                    break
                fid = int(lst[-1]["id"]) + 1
            return got
    res = await asyncio.gather(*(one(sy, fi) for sy, fi in cur.items()), return_exceptions=True)
    for (sy, fi), r in zip(cur.items(), res):
        if isinstance(r, ApiErr) and r.code == "auth":
            raise r
        if not isinstance(r, list):
            continue
        last = fi - 1 if fi else None
        for x in r:
            rows.append({"key": f"s{sy}:{x.get('id')}", "sym": sy, "oid": str(x.get("orderId")),
                         "side": "buy" if x.get("isBuyer") else "sell", "qty": _f(x.get("qty")),
                         "quote": _f(x.get("quoteQty")), "fee": _f(x.get("commission")),
                         "fee_a": x.get("commissionAsset"), "t": int(x.get("time") or 0)})
            last = max(last or 0, int(x.get("id") or 0))
        if last is not None:
            cursors[sy] = last
    return {"rows": rows, "cursors": cursors, "bad": bad}


HIST_OPS = {
    "spot_sync": bn_spot_sync,
    "inc_raw": bn_income_raw, "inc_async_req": bn_income_async_req, "inc_async_get": bn_income_async_get,
    "inc_async_fetch": bn_income_async_fetch, "spot_cands": bn_spot_candidates, "spot_mytrades": bn_spot_mytrades,
}


# ─────────────────────────── 335: MEXC / Bitget / BingX savdo tarixi ───────────────────────────
# Natija Binance bilan bir xil ko'rinishda: inc — REALIZED_PNL / COMMISSION / FUNDING_FEE yozuvlari,
# spot — fill'lar. Har birja o'zi bergancha (ko'pincha ~90 kun) — keyin har soat bazaga yig'iladi.
# Har qadam alohida try: bitta endpoint ishlamasa qolganlari baribir saqlanadi, xato `errs` da.
_DAY = 86_400_000


async def _spot_cands_generic(spot_fn, k) -> list:
    try:
        bal = await spot_fn(k)
    except ApiErr as e:
        if e.code == "auth":
            raise
        return []
    return sorted(a for a, q in bal.items() if q > 0 and a not in STABLE)[:30]


def _spot_row(key, sym, oid, side, qty, quote, fee, fee_a, t):
    return {"key": key, "sym": sym, "oid": str(oid or ""), "side": side, "qty": qty, "quote": quote,
            "fee": abs(fee), "fee_a": fee_a, "t": int(t)}


async def mx_hist(k, a) -> dict:
    since, now, errs = int(a.get("since") or 0), _ms(), []
    ys = int(a.get("year_from") or since)        # spot: yangi juftlik — davr boshidan
    inc, spot, spot_t = [], [], dict(a.get("spot_t") or {})
    try:
        for page in range(1, 51):
            d = await _mx_fut(k, "/api/v1/private/position/list/history_positions",
                              {"page_num": page, "page_size": 100})
            lst = d if isinstance(d, list) else ((d or {}).get("resultList") or (d or {}).get("list") or [])
            old = False
            for p in lst:
                t = int(p.get("updateTime") or p.get("createTime") or 0)
                if t < since:
                    old = True
                    continue
                pid = str(p.get("positionId") or "")
                inc.append({"key": "m" + pid, "type": "REALIZED_PNL", "sym": str(p.get("symbol", "")).replace("_", ""),
                            "amt": _f(p.get("realised")), "asset": "USDT", "t": t, "trade": pid})
            if old or len(lst) < 100:
                break
    except ApiErr as e:
        if e.code == "auth":
            raise
        errs.append("fut: " + e.text[:120])
    for base in await _spot_cands_generic(mx_spot, k):
        sym = base + "USDT"
        # 337: avval davr boshidan (since) so'raladi — birja rad etsa so'nggi 29 kun
        st = max(int(spot_t.get(sym) or 0) + 1, ys)
        d = None
        for st_try in (st, max(st, now - 29 * _DAY)):
            try:
                d = await _mx_spot(k, "/api/v3/myTrades", {"symbol": sym, "startTime": st_try, "limit": 1000})
                break
            except ApiErr as e:
                if e.code == "auth":
                    raise
                d = None
        for x in d if isinstance(d, list) else []:
            t = int(x.get("time") or 0)
            spot.append(_spot_row(f"m{sym}:{x.get('id')}", sym, x.get("orderId"), "buy" if x.get("isBuyer") else "sell",
                                  _f(x.get("qty")), _f(x.get("quoteQty")), _f(x.get("commission")),
                                  x.get("commissionAsset"), t))
            spot_t[sym] = max(int(spot_t.get(sym) or 0), t)
    return {"inc": inc, "spot": spot, "spot_t": spot_t, "errs": errs, "depth": "MEXC: spot ~30 kun"}


async def bg_hist(k, a) -> dict:
    since, now, errs = int(a.get("since") or 0), _ms(), []
    ys = int(a.get("year_from") or since)        # spot: yangi juftlik — davr boshidan
    inc, spot, spot_t = [], [], dict(a.get("spot_t") or {})
    t_end = now
    try:
        while t_end > since:
            t_start = max(since, t_end - 89 * _DAY)
            cursor = None
            for _ in range(30):
                p = {"productType": "USDT-FUTURES", "startTime": t_start, "endTime": t_end, "limit": 100}
                if cursor:
                    p["idLessThan"] = cursor
                try:
                    d = await _bg(k, "/api/v2/mix/position/history-position", p) or {}
                except ApiErr as e:
                    if e.code == "auth":
                        raise
                    errs.append("fut: " + e.text[:120])
                    t_start = since          # eski oraliq qo'llab-quvvatlanmaydi — to'xtash
                    break
                lst = d.get("list") or []
                for x in lst:
                    pid, t = str(x.get("positionId") or ""), int(x.get("utime") or x.get("ctime") or 0)
                    sym = str(x.get("symbol") or "").upper()
                    inc.append({"key": "b" + pid, "type": "REALIZED_PNL", "sym": sym, "amt": _f(x.get("pnl")),
                                "asset": "USDT", "t": t, "trade": pid})
                    fee = abs(_f(x.get("openFee"))) + abs(_f(x.get("closeFee")))
                    if fee:
                        inc.append({"key": "bf" + pid, "type": "COMMISSION", "sym": sym, "amt": -fee,
                                    "asset": "USDT", "t": t, "trade": pid})
                    if _f(x.get("totalFunding")):
                        inc.append({"key": "bu" + pid, "type": "FUNDING_FEE", "sym": sym,
                                    "amt": _f(x.get("totalFunding")), "asset": "USDT", "t": t, "trade": ""})
                if len(lst) < 100 or not d.get("endId"):
                    break
                cursor = d.get("endId")
            t_end = t_start - 1
    except ApiErr as e:
        if e.code == "auth":
            raise
        errs.append("fut: " + e.text[:120])
    for base in await _spot_cands_generic(bg_spot, k):
        sym = base + "USDT"
        # 337: 89 kunlik oynalar bilan ortga — davr boshigacha yoki birja rad etguncha; oyna ichida idLessThan
        lo = max(int(spot_t.get(sym) or 0) + 1, ys)
        d, we = [], now
        while we > lo:
            ws = max(lo, we - 89 * _DAY)
            cur_id, stop = None, False
            for _ in range(20):
                p = {"symbol": sym, "startTime": ws, "endTime": we, "limit": 100}
                if cur_id:
                    p["idLessThan"] = cur_id
                try:
                    part = await _bg(k, "/api/v2/spot/trade/fills", p)
                except ApiErr as e:
                    if e.code == "auth":
                        raise
                    stop = True
                    break
                part = part if isinstance(part, list) else []
                d += part
                if len(part) < 100:
                    break
                cur_id = part[-1].get("tradeId")
            if stop:
                break
            we = ws - 1
        for x in d:
            t = int(x.get("cTime") or 0)
            fd = x.get("feeDetail") or {}
            spot.append(_spot_row(f"b{sym}:{x.get('tradeId')}", sym, x.get("orderId"),
                                  "buy" if str(x.get("side")).lower() == "buy" else "sell", _f(x.get("size")),
                                  _f(x.get("amount")), _f(fd.get("totalFee")), fd.get("feeCoin"), t))
            spot_t[sym] = max(int(spot_t.get(sym) or 0), t)
    return {"inc": inc, "spot": spot, "spot_t": spot_t, "errs": errs, "depth": "Bitget: ~90 kun"}


async def bx_hist(k, a) -> dict:
    since, now, errs = int(a.get("since") or 0), _ms(), []
    ys = int(a.get("year_from") or since)        # spot: yangi juftlik — davr boshidan
    inc, spot, spot_t = [], [], dict(a.get("spot_t") or {})
    t, empty_old = max(since, now - 365 * _DAY), 0
    while t < now:
        b = min(t + 7 * _DAY - 1, now)
        s2 = t
        try:
            for _ in range(10):
                d = await _bx(k, "/openApi/swap/v2/user/income", {"startTime": s2, "endTime": b, "limit": 1000}) or []
                lst = d if isinstance(d, list) else []
                for x in lst:
                    ty = str(x.get("incomeType") or "").upper()
                    ty = "COMMISSION" if ty in ("TRADING_FEE", "COMMISSION") else ty
                    inc.append({"key": "x" + str(x.get("tranId") or f"{x.get('time')}{ty}{x.get('symbol')}"),
                                "type": ty, "sym": str(x.get("symbol") or "").replace("-", "").upper(),
                                "amt": _f(x.get("income")), "asset": x.get("asset"), "t": int(x.get("time") or 0),
                                "trade": str(x.get("tradeId") or "")})
                if len(lst) < 1000:
                    break
                s2 = int(lst[-1].get("time") or b) + 1
        except ApiErr as e:
            if e.code == "auth":
                raise
            if b > now - 85 * _DAY:
                errs.append("fut: " + e.text[:120])
        t = b + 1
    for base in await _spot_cands_generic(bx_spot, k):
        sym = base + "-USDT"
        # 337: davr boshidan 7 kunlik oynalar — eski oyna rad etilsa keyingisiga o'tiladi (yangi oynalar baribir so'raladi)
        st0 = max(int(spot_t.get(base + "USDT") or 0) + 1, ys)
        w = st0
        while w < now:
            we = min(w + 7 * _DAY - 1, now)
            try:
                d = await _bx(k, "/openApi/spot/v1/trade/myTrades", {"symbol": sym, "startTime": w, "endTime": we, "limit": 500}) or {}
            except ApiErr as e:
                if e.code == "auth":
                    raise
                w = we + 1
                continue
            lst = d.get("fills") if isinstance(d, dict) else d
            for x in lst or []:
                tt = int(x.get("time") or 0)
                spot.append(_spot_row(f"x{base}USDT:{x.get('id')}", base + "USDT", x.get("orderId"),
                                      "buy" if x.get("isBuyer") else "sell", _f(x.get("qty")), _f(x.get("quoteQty")),
                                      _f(x.get("commission")), x.get("commissionAsset"), tt))
                spot_t[base + "USDT"] = max(int(spot_t.get(base + "USDT") or 0), tt)
            w = we + 1
    return {"inc": inc, "spot": spot, "spot_t": spot_t, "errs": errs, "depth": "BingX: spot ~30 kun"}


HIST_EX = {"mexc": mx_hist, "bitget": bg_hist, "bingx": bx_hist}   # + bitunix (357)


# 357: Bitunix ro'yxatlarga (funksiyalar yuqorida, savdo blokida)
_IMPL["bitunix"] = (bu_spot, bu_fut, bu_pos, bu_perms)
DEPTH_EX["bitunix"] = bu_depth
HIST_EX["bitunix"] = bu_hist
# 358: Bybit
_IMPL["bybit"] = (bb_spot, bb_fut, bb_pos, bb_perms)
DEPTH_EX["bybit"] = bb_depth
HIST_EX["bybit"] = bb_hist


# ═══════════════ 386: DEX'lar — Hyperliquid, Aster, Lighter (1-bosqich: ulash va kuzatish) ═══════════════
# Foydalanuvchi: "hyperliquid, aster va lighterni qo'sh". Hammasida savdo hamyon imzosi (agent/API hamyon)
# bilan ishlaydi, shuning uchun 1-bosqich — o'qish: balans, spot aktivlar, perp hisobi, pozitsiyalar,
# order book. Saqlash: k["key"] — asosiy hamyon manzili (0x…). Hyperliquid va Lighter'da o'qish OCHIQ
# (manzil yetadi, secret — "-"). Aster V3 da o'qish ham imzoli: k["pass"] — API hamyon (agent) manzili,
# k["secret"] — uning maxfiy kaliti (agentga pul yechish ruxsati berilmaydi). Rasmiy SDK/hujjatlar:
# hyperliquid-python-sdk 0.24.0, lighter-sdk 1.1.8, github.com/asterdex/api-docs (V3).
DEX = ("hyperliquid", "aster", "lighter")
ADDR_ONLY = {"hyperliquid", "lighter"}
_ADDR_RX = re.compile(r"^0x[0-9a-fA-F]{40}$")


def dex_addr_ok(s: str) -> bool:
    return bool(_ADDR_RX.match(s or ""))


def _dex_sym(coin: str) -> str:
    """Perp tangasi → ilovadagi juftlik (grafik va narxlar USDT juftliklari bo'yicha)."""
    c = str(coin or "").upper().split(":")[-1]
    return c if c.endswith(("USDT", "USDC")) else c + "USDT"


# ── Hyperliquid (POST https://api.hyperliquid.xyz/info, ochiq) ──
HLI = "https://api.hyperliquid.xyz/info"
_HL_ALIAS = {"UBTC": "BTC", "UETH": "ETH", "USOL": "SOL", "UFART": "FARTCOIN", "UPUMP": "PUMP", "USDT0": "USDT"}


async def _hl(body: dict):
    return await _req("POST", HLI, {"Content-Type": "application/json"}, body=json.dumps(body))


async def hl_spot(k):
    d = await _hl({"type": "spotClearinghouseState", "user": k["key"]}) or {}
    out: dict = {}
    for b in d.get("balances") or []:
        c = str(b.get("coin") or "").upper()
        c = _HL_ALIAS.get(c, c)
        q = _f(b.get("total"))
        if c and q:
            out[c] = out.get(c, 0.0) + q
    return out


async def _hl_state(k) -> dict:
    return await _hl({"type": "clearinghouseState", "user": k["key"]}) or {}


async def hl_fut(k):
    d = await _hl_state(k)
    ms = d.get("marginSummary") or {}
    up = sum(_f((p.get("position") or {}).get("unrealizedPnl")) for p in d.get("assetPositions") or [])
    return _f(ms.get("accountValue")), up


async def hl_pos(k):
    d = await _hl_state(k)
    out = []
    for x in d.get("assetPositions") or []:
        p = x.get("position") or {}
        szi = _f(p.get("szi"))
        if not szi:
            continue
        qty = abs(szi)
        lev = p.get("leverage") or {}
        out.append({"sym": _dex_sym(p.get("coin")), "side": "long" if szi > 0 else "short", "qty": qty,
                    "entry": _f(p.get("entryPx")), "mark": (_f(p.get("positionValue")) / qty) or None,
                    "upnl": _f(p.get("unrealizedPnl")), "lev": _f(lev.get("value")),
                    "liq": _f(p.get("liquidationPx")) or None, "ps": "BOTH", "coin": p.get("coin")})
    return out


async def hl_depth(k, a) -> dict:
    sym = _sym(a)
    coin = re.sub(r"(USDT|USDC)$", "", sym)
    d, m = await asyncio.gather(_hl({"type": "l2Book", "coin": coin}), _hl({"type": "allMids"}),
                                return_exceptions=True)
    lv = (d.get("levels") or [[], []]) if isinstance(d, dict) else [[], []]
    row = lambda L: [[x.get("px"), x.get("sz")] for x in L or [] if isinstance(x, dict)]
    last = _f((m or {}).get(coin)) if isinstance(m, dict) else 0
    return _book(sym, "fut", _lv(row(lv[0])), _lv(row(lv[1] if len(lv) > 1 else [])), last, 0)


# ── Lighter (GET https://mainnet.zklighter.elliot.ai/api/v1/…, hisob o'qish ochiq) ──
LTB = "https://mainnet.zklighter.elliot.ai"
_LT_MK: dict = {}


async def _lt_acc(k) -> dict:
    d = await _get(LTB + "/api/v1/account", {}, urlencode({"by": "l1_address", "value": k["key"]})) or {}
    accs = d.get("accounts") or []
    if not accs:
        raise ApiErr("auth", "Lighter: bu manzilda hisob topilmadi")
    # asosiy hisob (sub-hisoblar emas) — eng kichik indeks
    return sorted(accs, key=lambda a: int(_f(a.get("index") or a.get("account_index"))))[0]


async def lt_spot(k):
    a = await _lt_acc(k)
    out: dict = {}
    for s in a.get("assets") or []:
        c = str(s.get("symbol") or "").upper()
        q = _f(s.get("balance")) + _f(s.get("locked_balance"))
        if c and q and c != "USDC":          # USDC — perp garovi (fyuchers hisobida ko'rsatiladi)
            out[c] = out.get(c, 0.0) + q
    return out


async def lt_fut(k):
    a = await _lt_acc(k)
    up = sum(_f(p.get("unrealized_pnl")) for p in a.get("positions") or [])
    col = _f(a.get("collateral"))
    return (col + up) if col else _f(a.get("total_asset_value")), up


async def lt_pos(k):
    a = await _lt_acc(k)
    out = []
    for p in a.get("positions") or []:
        qty = abs(_f(p.get("position")))
        if not qty:
            continue
        imf = _f(p.get("initial_margin_fraction"))
        lev = (100 / imf if imf > 1 else 1 / imf) if imf else 0
        sign = int(_f(p.get("sign")) or 1)
        out.append({"sym": _dex_sym(p.get("symbol")), "side": "long" if sign > 0 else "short", "qty": qty,
                    "entry": _f(p.get("avg_entry_price")), "mark": (_f(p.get("position_value")) / qty) or None,
                    "upnl": _f(p.get("unrealized_pnl")), "lev": round(lev, 1),
                    "liq": _f(p.get("liquidation_price")) or None, "ps": "BOTH", "mid": p.get("market_id")})
    return out


async def _lt_market(sym: str):
    hit = _LT_MK.get("m")
    if not hit or time.time() - hit[0] > 3600:
        d = await _get(LTB + "/api/v1/orderBooks", {}) or {}
        m = {str(x.get("symbol") or "").upper(): x.get("market_id") for x in d.get("order_books") or []}
        _LT_MK["m"] = hit = (time.time(), m)
    return hit[1].get(re.sub(r"(USDT|USDC)$", "", sym))


async def lt_depth(k, a) -> dict:
    sym = _sym(a)
    mid = await _lt_market(sym)
    if mid is None:
        raise ApiErr("api", f"Lighter: {sym} topilmadi")
    d = await _get(LTB + "/api/v1/orderBookOrders", {}, f"market_id={mid}&limit=15") or {}
    row = lambda L: [[x.get("price"), x.get("remaining_base_amount") or x.get("size")] for x in L or []]
    return _book(sym, "fut", _lv(row(d.get("bids"))), _lv(row(d.get("asks"))), 0, 0)


# ── Aster V3 (API hamyon / agent imzosi, EIP-712 "Message{msg}", chainId 1666) ──
ASF, ASS = "https://fapi.asterdex.com", "https://sapi.asterdex.com"
_AS_N = {"t": 0, "i": 0}


def _as_nonce() -> str:
    s = int(time.time())
    if s == _AS_N["t"]:
        _AS_N["i"] += 1
    else:
        _AS_N["t"], _AS_N["i"] = s, 0
    return str(s * 1_000_000 + _AS_N["i"])


def _as_sign(priv: str, msg: str) -> str:
    from eth_account import Account
    from eth_account.messages import encode_typed_data
    data = {"types": {"EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                                       {"name": "chainId", "type": "uint256"},
                                       {"name": "verifyingContract", "type": "address"}],
                      "Message": [{"name": "msg", "type": "string"}]},
            "primaryType": "Message",
            "domain": {"name": "AsterSignTransaction", "version": "1", "chainId": 1666,
                       "verifyingContract": "0x0000000000000000000000000000000000000000"},
            "message": {"msg": msg}}
    sig = Account.sign_message(encode_typed_data(full_message=data), private_key=priv).signature.hex()
    return sig if sig.startswith("0x") else "0x" + sig


async def _as(k, base: str, path: str, params: dict | None = None, method: str = "GET"):
    if not k.get("pass") or not dex_addr_ok(k.get("pass")) or not k.get("secret") or k["secret"] == "-":
        raise ApiErr("auth", "Aster: API hamyon manzili va kaliti kerak")
    p = {kk: str(v) for kk, v in (params or {}).items()}
    p.update({"asterChain": "Mainnet", "user": k["key"], "signer": k["pass"], "nonce": _as_nonce()})
    msg = "&".join(f"{a}={b}" for a, b in p.items())
    try:
        sig = _as_sign(k["secret"], msg)
    except Exception as e:
        raise ApiErr("auth", f"Aster: kalit noto'g'ri ({type(e).__name__})")
    d = await _req(method, base + path, {"Content-Type": "application/x-www-form-urlencoded"},
                   msg + "&signature=" + sig)
    if isinstance(d, dict) and isinstance(d.get("code"), int) and d["code"] < 0:
        raise ApiErr("auth" if d["code"] in (-1022, -2014, -2015, -1000) else "api", json.dumps(d)[:200])
    return d


async def as_spot(k):
    try:
        d = await _as(k, ASS, "/api/v3/account") or {}
    except ApiErr as e:
        if e.code == "auth":
            raise
        log.info("Aster spot o'qilmadi: %s", e.text[:120])
        return {}
    return {str(b.get("asset") or "").upper(): _f(b.get("free")) + _f(b.get("locked"))
            for b in d.get("balances") or [] if b.get("asset")}


async def as_fut(k):
    d = await _as(k, ASF, "/fapi/v3/balance") or []
    eq = up = 0.0
    for b in d if isinstance(d, list) else []:
        if str(b.get("asset")).upper() in STABLE or str(b.get("asset")).upper() == "USDF":
            u = _f(b.get("crossUnPnl"))
            eq += _f(b.get("balance")) + u
            up += u
    return eq, up


async def as_pos(k):
    d = await _as(k, ASF, "/fapi/v3/positionRisk") or []
    out = []
    for p in d if isinstance(d, list) else []:
        amt = _f(p.get("positionAmt"))
        if not amt:
            continue
        out.append({"sym": str(p.get("symbol") or "").upper(), "side": "long" if amt > 0 else "short",
                    "qty": abs(amt), "entry": _f(p.get("entryPrice")), "mark": _f(p.get("markPrice")) or None,
                    "upnl": _f(p.get("unRealizedProfit")), "lev": _f(p.get("leverage")),
                    "liq": _f(p.get("liquidationPrice")) or None, "ps": p.get("positionSide") or "BOTH"})
    return out


async def as_depth(k, a) -> dict:
    sym = _sym(a)
    fut = a.get("mkt") == "fut"
    base, path = (ASF, "/fapi/v1/depth") if fut else (ASS, "/api/v1/depth")
    d = await _get(base + path, {}, f"symbol={sym}&limit=20") or {}
    return _book(sym, "fut" if fut else "spot", _lv(d.get("bids")), _lv(d.get("asks")), 0, 0)


async def dex_perms(k):
    return None          # DEX'da kalit ruxsatlari so'ralmaydi (agentga pul yechish huquqi berilmaydi)


EXCHANGES = EXCHANGES + DEX
NAMES.update({"hyperliquid": "Hyperliquid", "aster": "Aster", "lighter": "Lighter"})
_IMPL["hyperliquid"] = (hl_spot, hl_fut, hl_pos, dex_perms)
_IMPL["lighter"] = (lt_spot, lt_fut, lt_pos, dex_perms)
_IMPL["aster"] = (as_spot, as_fut, as_pos, dex_perms)
DEPTH_EX.update({"hyperliquid": hl_depth, "lighter": lt_depth, "aster": as_depth})


# ───────────────────── 638: Binance USDⓈ-M user data stream (WebSocket) ─────────────────────
# Har 2 daqiqada har hisob uchun positionRisk + openOrders (og'irligi ~50) so'rash relay IP limitini (2400/daq)
# to'ldirardi (-1003) va soxta «yopildi/ochildi» xabarlariga olib kelardi. Endi har hisob uchun bitta WS oqimi:
# holat (pozitsiyalar + ochiq orderlar) REST bilan faqat ulanishda, oqimda hodisa kelganda (2 s kechiktirib)
# va har 20 daqiqada yangilanadi. `bn_ustate(k)` — tayyor holat ({"ok", "pos", "ord", "at"}); oqim hali
# tayyor bo'lmasa yoki uzilgan bo'lsa ok=False (chaqiruvchi «pozitsiya yo'q» deb o'ylamasin).
import hashlib as _hashlib

_US: dict = {}
_US_NEW: list = []      # oxirgi daqiqada ochilgan oqimlar
_US_IDLE = 15 * 60          # shuncha vaqt so'ralmasa oqim yopiladi
_US_RESYNC = 20 * 60
_US_MIN = 8.0               # 672: hodisadan keyingi qayta o'qishlar orasidagi eng kam oraliq (s)
BN_WS = "wss://fstream.binance.com/private/ws/"     # 699: 2026-04-23 dan shaxsiy oqim /private da (eski /ws hodisa yubormaydi)


class _BnStream:
    def __init__(self, k: dict):
        self.k = dict(k)
        self.ok = False
        self.pos: list = []
        self.ord: list = []
        self.at = 0.0
        self.fail = 0.0        # kalitda fyuchers ruxsati yo'q (auth/perm) — oqim ochilmaydi
        self.used = time.time()
        self.dirty = asyncio.Event()
        self.task = asyncio.get_running_loop().create_task(self.run())

    async def _lk(self, method: str, lk: str = "") -> str:
        d = await _req(method, FAPI + "/fapi/v1/listenKey", {"X-MBX-APIKEY": self.k["key"]},
                       ("listenKey=" + lk) if lk else "")
        if isinstance(d, dict) and isinstance(d.get("code"), int) and d["code"] < 0:
            raise ApiErr("auth" if d["code"] in (-2014, -2015, -1022, -2008) else "api", json.dumps(d)[:200])
        return (d or {}).get("listenKey") or lk if isinstance(d, dict) else lk

    async def sync(self) -> None:
        pos, ords = await asyncio.gather(bn_pos(self.k), bn_fut_open(self.k))
        self.pos, self.ord, self.at = pos, ords, time.time()

    async def run(self) -> None:
        import aiohttp
        back = 2
        while time.time() - self.used < _US_IDLE:
            ws_ok = False
            try:
                lk = await self._lk("POST")
                async with aiohttp.ClientSession() as s:
                    async with s.ws_connect(BN_WS + lk, heartbeat=60) as ws:
                        await self.sync()
                        self.ok, ws_ok, back = True, True, 2
                        last_ka = last_sync = time.time()
                        due = 0.0               # 672: rejalashtirilgan qayta o'qish vaqti (0 — yo'q)
                        while time.time() - self.used < _US_IDLE:
                            try:
                                m = await ws.receive(timeout=max(0.2, min(5.0, due - time.time())) if due else 5)
                            except asyncio.TimeoutError:
                                m = None
                            if m is not None:
                                if m.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR,
                                              aiohttp.WSMsgType.CLOSING):
                                    break
                                if m.type == aiohttp.WSMsgType.TEXT:
                                    e = (json.loads(m.data) or {}).get("e")
                                    if e == "listenKeyExpired":
                                        break
                                    if e in ("ACCOUNT_UPDATE", "ORDER_TRADE_UPDATE", "ALGO_UPDATE",
                                             "CONDITIONAL_ORDER_TRIGGER_REJECT", "STRATEGY_UPDATE"):
                                        if not self.dirty.is_set() and not getattr(self, "seen", 0):
                                            self.seen = 1       # 699: oqim hodisa olayotganini loglardan ko'rish uchun (bir marta)
                                            log.info("Binance oqimi: birinchi hodisa keldi (%s)", e)
                                        self.dirty.set()
                            now = time.time()
                            if self.dirty.is_set() and not due:
                                # 672: ketma-ket qayta o'qishlar orasida ≥ _US_MIN s — faol savdo/bot hodisalarida har 2 s da
                                # pozitsiya+orderlar REST (≈45+ og'irlik) Binance IP limitini to'ldirardi (-1003, daqiqa oxirida).
                                # Kutish davomida oqim o'qilaveradi (uzilish darhol seziladi), hodisalar bitta o'qishga yig'iladi
                                due = max(now + 2.0, last_sync + _US_MIN)
                            if due and now >= due:
                                due = 0.0
                                self.dirty.clear()
                                await self.sync()
                                last_sync = time.time()
                            elif now - last_sync > _US_RESYNC:
                                await self.sync()
                                last_sync = now
                            if now - last_ka > 30 * 60:
                                await self._lk("PUT", lk)
                                last_ka = now
            except ApiErr as e:
                if e.code in ("auth", "perm"):
                    log.info("Binance oqimi: kalitda fyuchers ruxsati yo'q — to'xtatildi")
                    self.ok, self.fail = False, time.time()
                    break
                log.info("Binance oqimi xato: %s", e)
            except Exception as e:
                log.info("Binance oqimi uzildi: %s", type(e).__name__)
            self.ok = False
            if ws_ok:
                back = 2
            await asyncio.sleep(back)
            back = min(back * 2, 120)
        self.ok = False


_MK = {"at": 0.0, "d": {}}


async def _us_marked(pos: list, ttl: float = 5) -> list:
    """Oqim pozitsiyalari — joriy mark narxi va PnL bilan (premiumIndex, barcha juftliklar bitta so'rovda, 5 s kesh)."""
    if not pos:
        return []
    if time.time() - _MK["at"] > ttl:
        try:
            d = await _get(FAPI + "/fapi/v1/premiumIndex", {})
            if isinstance(d, list) and d:
                _MK["d"] = {x.get("symbol"): _f(x.get("markPrice")) for x in d}
                _MK["at"] = time.time()
        except Exception:
            pass
    out = []
    for p in pos:
        m = _MK["d"].get(p.get("sym"))
        if m:
            q, e = _f(p.get("qty")), _f(p.get("entry"))
            p = dict(p, mark=m, upnl=(m - e) * q * (1 if p.get("side") == "long" else -1))
        out.append(p)
    return out


def _us_live(k: dict):
    st = _US.get(_us_key(k))
    if st is not None and st.ok and st.at and not st.task.done() and st.k.get("secret") == k.get("secret"):
        st.used = time.time()
        return st
    return None


def _us_touch(k: dict) -> None:
    """Oqimni fonda ochish (kutmasdan) — ilova/bildirishnoma keyingi safar undan foydalanadi."""
    h = _us_key(k)
    st = _US.get(h)
    if st is not None and st.k.get("secret") == k.get("secret") and (
            not st.task.done() or (st.fail and time.time() - st.fail < 1800)):
        st.used = time.time()
        return
    now = time.time()
    _US_NEW[:] = [t for t in _US_NEW if now - t < 60]
    if len(_US_NEW) >= 30:
        return
    _US_NEW.append(now)
    if st is not None and not st.task.done():
        st.task.cancel()
    _US[h] = _BnStream(k)


def _us_key(k: dict) -> str:
    return _hashlib.sha256((k.get("key") or "").encode()).hexdigest()[:24]


async def bn_ustate(k: dict, ttl: float = 5) -> dict:
    """Binance fyuchers pozitsiyalari va ochiq orderlari — oqim holatidan (REST so'rovsiz)."""
    h = _us_key(k)
    st = _US.get(h)
    if st is not None and st.fail and time.time() - st.fail < 1800 and st.k.get("secret") == k.get("secret"):
        return {"ok": False, "nofut": True, "pos": [], "ord": [], "at": 0}
    if st is None or st.task.done() or st.k.get("secret") != k.get("secret"):
        now = time.time()
        _US_NEW[:] = [t for t in _US_NEW if now - t < 60]
        if len(_US_NEW) >= 30:                   # qayta ishga tushganda hammasi birdan ochilmasin (IP limiti)
            return {"ok": False, "pos": [], "ord": [], "at": 0}
        _US_NEW.append(now)
        if st is not None and not st.task.done():
            st.task.cancel()
        st = _US[h] = _BnStream(k)
        for _ in range(40):                     # birinchi so'rov — oqim va REST holati tayyor bo'lishini kutadi (≤8 s)
            if st.ok or st.task.done():
                break
            await asyncio.sleep(0.2)
    st.used = time.time()
    for x in [x for x, v in _US.items() if v.task.done() and not (v.fail and time.time() - v.fail < 1800)]:
        _US.pop(x, None)
    if st.fail:
        return {"ok": False, "nofut": True, "pos": [], "ord": [], "at": 0}
    return {"ok": bool(st.ok and st.at), "pos": await _us_marked(st.pos, ttl), "ord": st.ord, "at": st.at}
