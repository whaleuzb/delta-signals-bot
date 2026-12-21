"""704: Binance Pay (merchant) — Pro tarifini Binance ilovasida bir bosishda to'lash.

Dip Funded (delta-prop/binancepay.py) bilan bir xil merchant va bir xil sxema:
  * So'rov imzosi: HMAC-SHA512(secret, "timestamp\\nnonce\\nbody\\n") — katta harfli hex;
    sarlavhalar BinancePay-Timestamp / -Nonce / -Certificate-SN (API kalit) / -Signature.
  * Buyurtma: POST /binancepay/openapi/v3/order → checkoutUrl (kompyuter, QR) / universalUrl (telefon, ilova).
    merchantTradeNo «TC<hisob>T<vaqt>» — Dip Funded buyurtmalari («DF…») bilan to'qnashmaydi; webhookUrl har buyurtmada.
  * Webhook: RSA-SHA256 (base64), ochiq kalit — /binancepay/openapi/certificates-new (serial bo'yicha, 24 soat kesh).
    Javob {"returnCode": "SUCCESS"}.
  * Zaxira: mijoz sahifasi holatni so'raganda Binance'dan ham so'raladi (/v2/order/query, hisobga 10 s da bir).

Kalitlar Railway web: BINANCE_PAY_API_KEY, BINANCE_PAY_SECRET. BINANCE_PAY_LIVE=1 bo'lmaguncha usul faqat adminlarga
ko'rinadi. Hisob — usdt_invoices (net='BPAY', claim_tx = merchantTradeNo). Kalit qiymatlari logga yozilmaydi.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import string
import time
from decimal import Decimal

import config

log = logging.getLogger("bpay")
HOST = "https://bpay.binanceapi.com"
NET = "BPAY"
TTL = 3600
TEST_PLAN, TEST_USD = "test", 1.0     # 705: admin sinovi — 1 USDT, Pro berilmaydi (ulanishni tekshirish)


def plan_name(plan: str) -> str:
    return "Binance Pay test" if plan == TEST_PLAN else config.PRO_PLANS[plan][0]
_certs: dict = {"at": 0.0, "keys": {}}
_checked: dict = {}


def _key() -> str:
    return (os.environ.get("BINANCE_PAY_API_KEY") or "").strip()


def _secret() -> str:
    return (os.environ.get("BINANCE_PAY_SECRET") or "").strip()


def enabled() -> bool:
    return bool(_key() and _secret())


def live() -> bool:
    return os.environ.get("BINANCE_PAY_LIVE", "").strip().lower() in ("1", "true", "on")


def available(uid: int) -> bool:
    """To'lov usuli kimga ko'rinadi: BINANCE_PAY_LIVE=1 bo'lmaguncha faqat adminlarga (avval kichik haqiqiy to'lov)."""
    return enabled() and (live() or uid in config.ADMIN_IDS)


def sign(ts: str, nonce: str, body: str, secret: str) -> str:
    return hmac.new(secret.encode(), f"{ts}\n{nonce}\n{body}\n".encode(), hashlib.sha512).hexdigest().upper()


def _nonce() -> str:
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))


async def call(path: str, data: dict) -> dict:
    """Imzolangan so'rov; muvaffaqiyatli bo'lsa `data` ni qaytaradi, aks holda RuntimeError."""
    import aiohttp
    body = json.dumps(data, separators=(",", ":"))
    ts, nonce = str(int(time.time() * 1000)), _nonce()
    hdr = {"Content-Type": "application/json", "BinancePay-Timestamp": ts, "BinancePay-Nonce": nonce,
           "BinancePay-Certificate-SN": _key(), "BinancePay-Signature": sign(ts, nonce, body, _secret())}
    relay = os.getenv("CEX_RELAY_URL", "").rstrip("/")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
        if relay:      # 705: Singapur relay orqali — web AQSh mintaqasida, Binance u yerdan rad etadi (kod 0, restricted location)
            async with s.post(relay + "/bpay", json={"path": path, "h": hdr, "body": body},
                              headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")}) as r:
                if r.status != 200:
                    raise RuntimeError(f"Binance Pay relay: HTTP {r.status}")
                rr = await r.json()
            status, text = rr.get("status"), rr.get("text") or ""
        else:
            async with s.post(HOST + path, data=body.encode(), headers=hdr) as r:
                status, text = r.status, await r.text()
    try:
        j = json.loads(text)
    except ValueError:
        raise RuntimeError(f"Binance Pay: HTTP {status}")
    if not isinstance(j, dict) or j.get("status") != "SUCCESS":
        j = j if isinstance(j, dict) else {}
        raise RuntimeError(f"Binance Pay {path}: HTTP {status} {j.get('code')} {j.get('errorMessage') or j.get('msg') or ''}"[:300])
    return j.get("data") or {}


def trade_no(iid: int) -> str:
    return f"TC{iid}T{int(time.time())}"


def invoice_id_of(trade: str):
    try:
        return int(trade[2:].split("T", 1)[0]) if trade.startswith("TC") else None
    except ValueError:
        return None


async def create(inv: dict, return_url: str, webhook_url: str) -> dict:
    title = f"Trade Controller {plan_name(inv['plan'])}"
    data = {"env": {"terminalType": "WEB"}, "merchantTradeNo": trade_no(inv["id"]),
            "orderAmount": f"{Decimal(str(inv['amount'])):.2f}", "currency": "USDT", "description": title,
            "goodsDetails": [{"goodsType": "02", "goodsCategory": "Z000", "referenceGoodsId": f"pro{inv['id']}",
                              "goodsName": title}],
            "returnUrl": return_url, "cancelUrl": return_url, "webhookUrl": webhook_url,
            "orderExpireTime": int((time.time() + TTL) * 1000)}
    res = await call("/binancepay/openapi/v3/order", data)
    res["merchantTradeNo"] = data["merchantTradeNo"]
    return res


async def query(trade: str) -> dict:
    return await call("/binancepay/openapi/v2/order/query", {"merchantTradeNo": trade})


async def mark_paid(inv, paid: Decimal, currency: str, ref: str) -> bool:
    """To'lov tasdiqlandi: summa va valyuta tekshiriladi, Pro bir marta beriladi, mijozga bot xabari."""
    import db
    import i18n
    import notify
    if currency != "USDT" or paid < Decimal(str(inv["amount"])):
        log.warning("Binance Pay: summa/valyuta mos emas (hisob #%s: %s %s, kerak %s USDT)", inv["id"], paid, currency, inv["amount"])
        return False
    if inv["plan"] == TEST_PLAN:          # 705: sinov — faqat hisob to'langan, Pro yo'q; adminga xabar
        from datetime import datetime, timezone
        await db.usdt_invoice_update(inv["id"], status="paid", paid_at=datetime.now(timezone.utc), tx=ref[:120])
        try:
            await notify.send(inv["user_id"], f"✅ Binance Pay test to'lovi qabul qilindi: {paid} USDT (hisob #{inv['id']}). "
                                              "Webhook/holat so'rovi ishlayapti.", "uz", "/app")
        except Exception:
            pass
        log.info("Binance Pay: TEST hisob #%s to'landi (%s USDT, uid=%s)", inv["id"], paid, inv["user_id"])
        return True
    name, days, _usd = config.PRO_PLANS[inv["plan"]]
    until = await db.pro_pay(f"bpay:{inv['claim_tx'] or inv['id']}", inv["user_id"], inv["plan"], int(paid * 100), days, "bpay")
    if until is None:
        return False
    from datetime import datetime, timezone
    await db.usdt_invoice_update(inv["id"], status="paid", paid_at=datetime.now(timezone.utc), tx=ref[:120])
    lang = i18n.normalize(await db.get_user_lang(inv["user_id"]))
    life = inv["plan"] == "life"
    txt = {"uz": f"✅ Binance Pay to'lovi qabul qilindi — {name} " + ("umrbod faollashtirildi" if life else f"faol: {until:%d.%m.%Y} gacha"),
           "ru": f"✅ Оплата Binance Pay получена — {name} " + ("активирован навсегда" if life else f"активен до {until:%d.%m.%Y}"),
           "en": f"✅ Binance Pay payment received — {name} " + ("lifetime activated" if life else f"active until {until:%d.%m.%Y}")}
    try:
        await notify.send(inv["user_id"], txt.get(lang, txt["en"]), lang, "/app")
    except Exception:
        pass
    log.info("Binance Pay: hisob #%s to'landi (%s USDT, uid=%s, %s)", inv["id"], paid, inv["user_id"], inv["plan"])
    return True


async def refresh(inv) -> bool:
    """Zaxira: webhook kelmagan bo'lsa — Binance'dan holat (hisobga 10 s da bir). To'langan bo'lsa True."""
    if inv["paid_at"] or not inv["claim_tx"] or not enabled():
        return bool(inv["paid_at"])
    now = time.monotonic()
    if now - _checked.get(inv["id"], 0) < 10:
        return False
    _checked[inv["id"]] = now
    try:
        d = await query(inv["claim_tx"])
    except Exception as e:
        log.info("Binance Pay: holat so'rovi ishlamadi (hisob #%s): %s", inv["id"], str(e)[:200])
        return False
    if d.get("status") == "PAID":
        return await mark_paid(inv, Decimal(str(d.get("orderAmount") or "0")), str(d.get("currency") or ""),
                               f"bpay:{d.get('transactionId') or ''}")
    return False


def _load_public(text: str):
    from cryptography.hazmat.primitives.serialization import load_der_public_key, load_pem_public_key
    text = (text or "").strip()
    return load_pem_public_key(text.encode()) if "BEGIN" in text else load_der_public_key(base64.b64decode(text))


async def public_key(serial: str):
    """certPublic shu serial uchun; noma'lum serialda ro'yxat ko'pi bilan daqiqasiga bir yangilanadi."""
    fresh = time.time() - _certs["at"] < 86400
    if fresh and serial in _certs["keys"]:
        return _certs["keys"][serial]
    if time.time() - _certs["at"] < 60:
        return None
    rows = await call("/binancepay/openapi/certificates-new", {})
    keys = {}
    for row in rows if isinstance(rows, list) else []:
        try:
            keys[str(row.get("certSerial"))] = _load_public(row.get("certPublic"))
        except Exception:
            log.warning("Binance Pay: sertifikatni o'qib bo'lmadi (serial=%s)", row.get("certSerial"))
    _certs.update(at=time.time(), keys=keys)
    return keys.get(serial)


async def verify(headers, body: bytes) -> bool:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    ts, nonce = headers.get("BinancePay-Timestamp") or "", headers.get("BinancePay-Nonce") or ""
    new = headers.get("BinancePay-Certificate-SN-New")
    serial = new or headers.get("BinancePay-Certificate-SN") or ""
    sig = headers.get("BinancePay-Signature-New") if new else headers.get("BinancePay-Signature")
    if not (ts and nonce and serial and sig):
        return False
    try:
        key = await public_key(serial)
    except Exception as e:
        log.warning("Binance Pay: sertifikatlar olinmadi: %s", str(e)[:200])
        return False
    if key is None:
        return False
    try:
        key.verify(base64.b64decode(sig), f"{ts}\n{nonce}\n".encode() + body + b"\n", padding.PKCS1v15(), hashes.SHA256())
        return True
    except (InvalidSignature, ValueError):
        return False


async def webhook(headers, body: bytes) -> tuple[int, dict]:
    """Binance → biz. (HTTP holat, javob)."""
    import db
    ack = {"returnCode": "SUCCESS", "returnMessage": None}
    if not enabled():
        return 404, {"returnCode": "FAIL", "returnMessage": None}
    if not await verify(headers, body):
        log.warning("Binance Pay webhook: imzo noto'g'ri")
        return 401, {"returnCode": "FAIL", "returnMessage": None}
    try:
        msg = json.loads(body)
        data = msg.get("data")
        data = json.loads(data) if isinstance(data, str) else (data or {})
    except ValueError:
        return 400, {"returnCode": "FAIL", "returnMessage": None}
    if msg.get("bizType") != "PAY" or msg.get("bizStatus") != "PAY_SUCCESS":
        return 200, ack                      # PAY_CLOSED va boshqalar — hisob o'z muddati bilan tugaydi
    trade = str(data.get("merchantTradeNo") or "")
    inv = await db.bpay_invoice_by_trade(trade)
    if inv is None:
        if trade.startswith("TC"):
            log.warning("Binance Pay webhook: hisob topilmadi (%s)", trade)
        return 200, ack                      # «DF…» — Dip Funded buyurtmasi (bir xil merchant), bizga tegishli emas
    if inv["paid_at"]:
        return 200, ack
    try:
        paid = Decimal(str(data.get("totalFee") or "0"))
    except Exception:
        paid = Decimal("0")
    await mark_paid(inv, paid, str(data.get("currency") or ""), f"bpay:{data.get('transactionId') or ''}")
    return 200, ack


async def self_check(_app=None) -> None:
    """Ishga tushganda (fonda): kalit va imzo to'g'rimi — sertifikatlar so'raladi, natija logga."""
    import asyncio
    log.info("Binance Pay: key=%s secret=%s live=%d", "set" if _key() else "MISSING", "set" if _secret() else "MISSING", int(live()))
    if not enabled():
        return

    async def run():
        await asyncio.sleep(20)
        try:
            rows = await call("/binancepay/openapi/certificates-new", {})
            log.info("Binance Pay tekshiruvi: OK — kalit va imzo ishlayapti (%d ta sertifikat)", len(rows) if isinstance(rows, list) else 0)
        except Exception as e:
            log.warning("Binance Pay tekshiruvi: XATO — %s", str(e)[:300])
    asyncio.get_running_loop().create_task(run())
