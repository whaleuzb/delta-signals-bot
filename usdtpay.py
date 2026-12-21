"""538: USDT to'lovini blokcheynda tekshirish (BEP20 — BSC ochiq RPC, TRC20 — TronGrid).

verify(net, tx, addr, amount, not_before) -> (holat, ma'lumot):
  "ok"       — tasdiqlangan, `addr` ga ≥ amount USDT o'tkazilgan, vaqti ≥ not_before;
  "pending"  — tranzaksiya hali tasdiqlanmagan / topilmadi (keyinroq qayta tekshirish mumkin);
  "fail"     — tranzaksiya muvaffaqiyatsiz; "addr" — bu manzilga USDT o'tkazmasi yo'q;
  "amount"   — summa kam; "old" — hisob-fakturadan oldin yuborilgan; "error" — tarmoq xatosi.
"""
from __future__ import annotations

import re

import httpx

import config

USDT_BSC = "0x55d398326f99059ff775485246999027b3197955"          # 18 xona
USDT_TRON_HEX = "a614f803b6fd780986a42c78ec9c7f77e6ded13c"         # TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t, 6 xona
TRANSFER = "ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def tron_hex(addr: str) -> str | None:
    """Tron base58 manzil (T...) → 20 baytli hex (41 prefiksisiz)."""
    try:
        n = 0
        for ch in addr:
            n = n * 58 + _B58.index(ch)
        raw = n.to_bytes(25, "big")
    except (ValueError, OverflowError):
        return None
    if raw[0] != 0x41:
        return None
    import hashlib
    if hashlib.sha256(hashlib.sha256(raw[:21]).digest()).digest()[:4] != raw[21:]:
        return None
    return raw[1:21].hex()


def tx_ok(net: str, tx: str) -> str | None:
    """539: TxID yoki explorer havolasi (bscscan.com/tx/0x…, tronscan…/#/transaction/…) — hash ajratib olinadi."""
    tx = (tx or "").strip()
    m = re.search(r"(0x)?[0-9a-fA-F]{64}", tx)
    if m:
        tx = m.group(0)
    if net == "BEP20":
        return tx.lower() if re.fullmatch(r"0x[0-9a-fA-F]{64}", tx) else None
    if net == "TRC20":
        tx = tx[2:] if tx.lower().startswith("0x") else tx
        return tx.lower() if re.fullmatch(r"[0-9a-fA-F]{64}", tx) else None
    return None


async def _bsc(c: httpx.AsyncClient, method: str, params: list):
    r = await c.post(config.BSC_RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    return r.json().get("result")


async def verify(net: str, tx: str, addr: str, amount: float, not_before: float) -> tuple[str, dict]:
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            if net == "BEP20":
                rc = await _bsc(c, "eth_getTransactionReceipt", [tx])
                if not rc:
                    return "pending", {}
                if rc.get("status") != "0x1":
                    return "fail", {}
                to = "0x" + "0" * 24 + addr.lower()[2:]
                got = 0.0
                for lg in rc.get("logs") or []:
                    tp = lg.get("topics") or []
                    if (lg.get("address", "").lower() == USDT_BSC and len(tp) == 3 and tp[0].lower() == "0x" + TRANSFER
                            and tp[2].lower() == to):
                        got += int(lg.get("data") or "0x0", 16) / 1e18
                if got <= 0:
                    return "addr", {}
                bn = int(rc["blockNumber"], 16)
                head = int(await _bsc(c, "eth_blockNumber", []), 16)
                if head - bn < 3:
                    return "pending", {"got": got}
                blk = await _bsc(c, "eth_getBlockByNumber", [rc["blockNumber"], False])
                ts = int(blk["timestamp"], 16)
            elif net == "TRC20":
                r = await c.post(config.TRONGRID + "/walletsolidity/gettransactioninfobyid", json={"value": tx})
                info = r.json() or {}
                if not info.get("id"):
                    return "pending", {}
                if (info.get("receipt") or {}).get("result") != "SUCCESS":
                    return "fail", {}
                to = tron_hex(addr)
                got = 0.0
                for lg in info.get("log") or []:
                    tp = lg.get("topics") or []
                    if (lg.get("address", "").lower() == USDT_TRON_HEX and len(tp) == 3 and tp[0].lower() == TRANSFER
                            and to and tp[2].lower().endswith(to)):
                        got += int(lg.get("data") or "0", 16) / 1e6
                if got <= 0:
                    return "addr", {}
                ts = int(info.get("blockTimeStamp") or 0) / 1000
            else:
                return "error", {}
    except Exception as e:
        return "error", {"e": type(e).__name__}
    if ts < not_before:
        return "old", {"got": got}
    if got + 1e-4 < amount:
        return "amount", {"got": got}
    return "ok", {"got": got, "ts": ts}


# ═════════════════ 540: BSC skaneri — Dip Funded `chainpay.py` kabi (vositachisiz, TxID shart emas) ═════════════════
# Har ~15 s: hamyonga kelgan USDT Transfer loglari (eth_getLogs, 3 blok tasdiq). Har o'tkazma bir marta (tx:logIndex):
#   - yuboruvchi AML — Chainalysis sanksiya oracle'i (BSC kontrakti, kalitsiz); shubhali/tekshirib bo'lmadi → 'review' (admin);
#   - mijoz kiritgan TxID bo'yicha hisob, aks holda summaga mos YAGONA hisob (narx ≤ summa < narx+1; avval muddati
#     o'tmaganlar, keyin 48 soat ichidagilar; bir mijozning takroriy hisoblari — eng yangisi) → Pro yoqiladi;
#   - mos hisob yo'q / bir necha mijoz bir xil summada → 'unmatched' (admin, mijoz TxID kiritsa bog'lanadi).
import logging as _logging
from decimal import Decimal

_log = _logging.getLogger("usdtpay")
FALLBACK_RPCS = ("https://bsc-rpc.publicnode.com", "https://1rpc.io/bnb", "https://bsc.drpc.org",
                 "https://bsc-mainnet.public.blastapi.io", "https://bsc.meowrpc.com")
CONFIRMATIONS = 3
FIRST_LOOKBACK = 2000          # birinchi ishga tushishda orqaga (≈100 daqiqa)
MAX_SCAN = 20000
CHUNK, MIN_CHUNK = 500, 25
OVERPAY = Decimal("1")
SANCTIONS_ORACLE = "0x40c57923924b5c5c5455c48d93317139addac8fb"
IS_SANCTIONED = "0xdf592f7d"
STATE_KEY = "bsc_last_block"
_S = {"pref": 0, "chunk": {}}


def rpc_urls() -> list:
    urls = [u.strip() for u in (config.BSC_RPC or "").split(",") if u.strip()]
    return urls + [u for u in FALLBACK_RPCS if u not in urls]


async def _call(c: httpx.AsyncClient, url: str, method: str, params: list):
    r = await c.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if r.status_code >= 400:
        raise httpx.HTTPStatusError(f"{r.status_code}", request=r.request, response=r)
    j = r.json()
    if j.get("error"):
        raise RuntimeError(f"{method}: {j['error']}")
    return j["result"]


def _range_error(e: Exception) -> bool:
    resp = getattr(e, "response", None)
    if resp is not None and resp.status_code in (400, 403, 413):
        return True
    t = str(e).lower()
    if "limit exceeded" in t:
        # 696: bsc-dataseed «-32005 limit exceeded» — so'rovlar chastotasi chegarasi, oraliq emas. Avval bo'lak
        # kichraytirilardi (500 → 25) va so'rovlar ko'payib chegaraga yana urilardi; endi keyingi RPC'ga o'tiladi.
        return False
    return any(w in t for w in ("range", "limit", "too many blocks", "-32602", "-32005"))


async def aml_check(c: httpx.AsyncClient, url: str, address: str) -> tuple:
    """(ok | flagged | unchecked | error, izoh)."""
    if not re.fullmatch(r"0x[0-9a-f]{40}", address or ""):
        return "error", "manzil noto'g'ri"
    try:
        res = await _call(c, url, "eth_call", [{"to": SANCTIONS_ORACLE, "data": IS_SANCTIONED + address[2:].rjust(64, "0")}, "latest"])
    except Exception as e:
        return "error", f"sanksiya oracle javob bermadi ({type(e).__name__})"
    if not res or res == "0x":
        return "unchecked", "sanksiya oracle topilmadi"
    return ("flagged", "Chainalysis sanksiya ro'yxati") if int(res, 16) else ("ok", "Chainalysis oracle")


def _pick(rows: list):
    if len(rows) == 1:
        return rows[0]
    if rows and len({r["user_id"] for r in rows}) == 1:
        return max(rows, key=lambda r: (r["created"], r["id"]))
    return None


async def match_invoice(amount: Decimal):
    """Summaga mos hisob va (topilmasa) sabab."""
    import db
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    rows = [r for r in await db.usdt_invoices_matchable() if Decimal(r["amount"]) <= amount < Decimal(r["amount"]) + OVERPAY]
    if not rows:
        return None, f"shu summaga (−0…+{OVERPAY} USDT) ochiq hisob yo'q"
    live = [r for r in rows if r["expires"] is None or r["expires"] > now]
    for g in (live, rows):
        if not g:
            continue
        exact = [r for r in g if Decimal(r["amount"]) == amount]
        inv = _pick(exact) or _pick(g)
        if inv is not None:
            return inv, ""
        if live:
            break
    who = ", ".join(f"#{r['id']} (user {r['user_id']})" for r in (live or rows)[:5])
    return None, f"bir xil summali bir nechta mijoz hisobi: {who} — mijoz TxID kiritsin"


async def complete(inv, ref: str, amount: Decimal) -> bool:
    """Hisobni to'langan qiladi (bir marta) va Pro muddatini uzaytiradi; mijozga bot xabari."""
    import db
    import i18n
    import notify
    name, days, _usd = config.PRO_PLANS[inv["plan"]]
    until = await db.pro_pay(f"usdt:BEP20:{ref}", inv["user_id"], inv["plan"], int(amount * 100), days, "usdt")
    if until is None:
        return False
    from datetime import datetime, timezone
    await db.usdt_invoice_update(inv["id"], status="paid", paid_at=datetime.now(timezone.utc), tx=ref.split(":")[0])
    lang = i18n.normalize(await db.get_user_lang(inv["user_id"]))
    life = inv["plan"] == "life"
    txt = {"uz": f"✅ USDT to'lovi qabul qilindi — {name} " + ("umrbod faollashtirildi" if life else f"faol: {until:%d.%m.%Y} gacha"),
           "ru": f"✅ Оплата USDT получена — {name} " + ("активирован навсегда" if life else f"активен до {until:%d.%m.%Y}"),
           "en": f"✅ USDT payment received — {name} " + ("lifetime activated" if life else f"active until {until:%d.%m.%Y}")}
    try:
        await notify.send(inv["user_id"], txt.get(lang, txt["en"]), lang, "/app")
    except Exception:
        pass
    _log.info("BSC: hisob #%s to'landi (%s USDT, %s)", inv["id"], amount, ref)
    return True


async def _admin(kind: str, amount, sender: str, tx: str, why: str, iid=None) -> None:
    import notify
    t = {"review": "⚠️ USDT to'lovi qo'lda ko'rib chiqilishi kerak (AML yoki TxID egasi aniq emas)", "unmatched": "⚠️ USDT to'lovi hech bir hisobga bog'lanmadi"}[kind]
    msg = (f"{t}\nSumma: {amount} USDT\nYuboruvchi: <code>{sender}</code>\nHisob: {'#' + str(iid) if iid else '—'}\n"
           f"Sabab: {why or '—'}\nhttps://bscscan.com/tx/{tx}"
           + (f"\n\nTasdiqlash: /usdtok {iid}\nRad etish: /usdtno {iid}" if iid else "")
           + "\n\n/admin → 💳 To'lovlar")                         # 700
    for a in config.ADMIN_IDS:
        try:
            await notify.send(a, msg, "uz", "/app")
        except Exception:
            pass


async def handle(c: httpx.AsyncClient, url: str, item: dict) -> bool:
    import db
    tp = item.get("topics") or []
    if len(tp) != 3 or tp[0].lower() != "0x" + TRANSFER or item.get("removed"):
        return False
    if (item.get("address") or "").lower() != USDT_BSC:
        return False
    to = "0x" + tp[2][-40:].lower()
    if to != config.USDT_BEP20_ADDR.lower():
        return False
    tx = item["transactionHash"].lower()
    ref = f"{tx}:{int(item['logIndex'], 16)}"
    if await db.chain_seen(ref):
        return False
    sender = "0x" + tp[1][-40:].lower()
    amount = Decimal(int(item.get("data") or "0x0", 16)) / Decimal(10) ** 18
    if any(cp["status"] in ("matched", "review") for cp in await db.chain_by_tx(tx)):
        # mijoz TxID'si orqali allaqachon qabul qilingan — ikkinchi marta hisoblanmasin
        await db.chain_add(ref, tx, sender, amount, int(item["blockNumber"], 16), "ok", "TxID orqali qabul qilingan", "dup", None)
        return False
    aml, detail = await aml_check(c, url, sender)
    inv = await db.usdt_invoice_by_claim(tx)
    why = ""
    if inv is None:
        inv, why = await match_invoice(amount)
    if inv is not None and amount < Decimal(inv["amount"]):
        inv, why = None, "summa kam"
    if inv is None:
        await db.chain_add(ref, tx, sender, amount, int(item["blockNumber"], 16), aml, detail, "unmatched", None)
        await _admin("unmatched", amount, sender, tx, why)
        return True
    if aml in ("flagged", "error"):
        await db.chain_add(ref, tx, sender, amount, int(item["blockNumber"], 16), aml, detail, "review", inv["id"])
        await db.usdt_invoice_update(inv["id"], status="review")
        await _admin("review", amount, sender, tx, f"{aml}: {detail}", inv["id"])
        return True
    await db.chain_add(ref, tx, sender, amount, int(item["blockNumber"], 16), aml, detail, "matched", inv["id"])
    if not await complete(inv, ref, amount):
        await db.chain_set(ref, "unmatched", None)
        await _admin("unmatched", amount, sender, tx, f"hisob #{inv['id']} allaqachon to'langan")
    return True


def _why(e: Exception) -> str:
    """695: xato turi + qisqa matn / HTTP kodi (avval faqat tur yozilardi — sababni bilib bo'lmasdi)."""
    resp = getattr(e, "response", None)
    if resp is not None:
        return f"HTTP {resp.status_code}"
    return f"{type(e).__name__}: {str(e)[:160]}" if str(e) else type(e).__name__


async def scan_once() -> int:
    """Yangi bloklarni o'qiydi (bitta aylanish bitta RPC bilan; ishlamasa — keyingisi). Qayta ishlangan o'tkazmalar soni."""
    import db
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", config.USDT_BEP20_ADDR or ""):
        return 0
    urls = rpc_urls()
    err = None
    async with httpx.AsyncClient(timeout=20) as c:
        for i in range(len(urls)):
            idx = (_S["pref"] + i) % len(urls)
            url = urls[idx]
            try:
                head = int(await _call(c, url, "eth_blockNumber", []), 16) - CONFIRMATIONS
                last = await db.get_setting(STATE_KEY)
                start = int(last) + 1 if last else max(0, head - FIRST_LOOKBACK)
                end = min(head, start + MAX_SCAN - 1)
                n = 0
                size = _S["chunk"].get(url, CHUNK)
                lo, budget = start, 80
                to_topic = "0x" + "0" * 24 + config.USDT_BEP20_ADDR.lower()[2:]
                while lo <= end and budget > 0:
                    hi = min(end, lo + size - 1)
                    budget -= 1
                    try:
                        logs = await _call(c, url, "eth_getLogs", [{"fromBlock": hex(lo), "toBlock": hex(hi), "address": USDT_BSC,
                                                                     "topics": ["0x" + TRANSFER, None, to_topic]}])
                    except Exception as e:
                        if "beyond current head" in str(e).lower():
                            # 697: RPC tugunlari bir xil emas — blok raqamini bergan tugundan loglarni o'qiyotgani orqada.
                            # Xato emas: o'qilgan joyda to'xtab, keyingi aylanishda (15 s) davom etiladi.
                            break
                        if size > MIN_CHUNK and _range_error(e):
                            size = _S["chunk"][url] = max(MIN_CHUNK, min(size // 2, 50) if size <= 100 else size // 5)
                            continue
                        raise
                    for it in sorted(logs, key=lambda x: (int(x["blockNumber"], 16), int(x["logIndex"], 16))):
                        if await handle(c, url, it):
                            n += 1
                    await db.set_setting(STATE_KEY, str(hi))
                    lo = hi + 1
                _S["pref"] = idx
                return n
            except Exception as e:
                err = e
                _log.info("BSC RPC %s ishlamadi: %s", url.split("/")[2], _why(e))
    raise RuntimeError(f"BSC RPC'larning hech biri ishlamadi: {type(err).__name__}")


async def _rivals(inv, amount: Decimal) -> list:
    """549: shu summaga mos boshqa mijozlarning to'lanmagan hisoblari (48 soat ichida) — bo'lsa, TxID kim to'laganini
    isbotlamaydi (blokcheyn ochiq: birovning TxID'sini kiritish mumkin) → avtomatik emas, admin ko'rib chiqadi."""
    import db
    async with db.pool().acquire() as c:
        rows = await c.fetch("SELECT id, user_id, amount FROM usdt_invoices WHERE net='BEP20' AND paid_at IS NULL "
                             "AND status IN ('pending','review') AND created > now() - interval '48 hours' AND user_id <> $1 AND id <> $2",
                             inv["user_id"], inv["id"])
    return [r for r in rows if Decimal(r["amount"]) <= amount < Decimal(r["amount"]) + OVERPAY]


async def claim(inv, tx: str) -> str:
    """Mijoz TxID kiritdi. 549 (xavfsizlik): TxID to'lovchini isbotlamaydi — shuning uchun avtomatik bog'lash faqat:
    o'tkazma bizning manzilga, summa ≥ hisob, hisob ochilgandan KEYIN (≤60 s farq) va shu summaga boshqa mijozning ochiq
    hisobi yo'q bo'lsa. Aks holda — 'review' (admin tasdiqlaydi). Skanerda 'unmatched' bo'lgan o'tkazmaga ham shu qoida."""
    import db
    await db.usdt_invoice_update(inv["id"], claim_tx=tx)
    for cp in await db.chain_by_tx(tx):
        if cp["status"] in ("matched", "review", "dup"):
            if cp.get("invoice_id") == inv["id"]:
                return "review" if cp["status"] == "review" else "ok"
            return "used"
    st, info = await verify("BEP20", tx, config.USDT_BEP20_ADDR, float(inv["amount"]), inv["created"].timestamp() - 60)
    if st != "ok":
        return "saved" if st == "pending" else st
    amount = Decimal(str(info["got"]))
    async with httpx.AsyncClient(timeout=20) as c:
        rc = await _call(c, rpc_urls()[0], "eth_getTransactionReceipt", [tx])
        sender = "0x" + (rc.get("from") or "0x" + "0" * 40)[-40:].lower()
        aml, detail = await aml_check(c, rpc_urls()[0], sender)
    riv = await _rivals(inv, amount)
    if aml in ("flagged", "error") or riv:
        why = f"{aml}: {detail}" if aml in ("flagged", "error") else \
            "TxID kiritildi, lekin shu summada boshqa mijoz hisobi ham ochiq: " + ", ".join(f"#{r['id']} (user {r['user_id']})" for r in riv[:5])
        un = [cp for cp in await db.chain_by_tx(tx) if cp["status"] == "unmatched"]
        if un:
            await db.chain_set(un[0]["ref"], "review", inv["id"])
        else:
            ref = f"{tx}:claim"
            if await db.chain_seen(ref):
                return "used"
            await db.chain_add(ref, tx, sender, amount, 0, aml, detail, "review", inv["id"])
        await db.usdt_invoice_update(inv["id"], status="review")
        await _admin("review", amount, sender, tx, why, inv["id"])
        return "review"
    un = [cp for cp in await db.chain_by_tx(tx) if cp["status"] == "unmatched"]
    if un:
        await db.chain_set(un[0]["ref"], "matched", inv["id"])
        return "ok" if await complete(inv, un[0]["ref"], Decimal(un[0]["amount"])) else "used"
    ref = f"{tx}:claim"
    if await db.chain_seen(ref):
        return "used"
    await db.chain_add(ref, tx, sender, amount, 0, aml, detail, "matched", inv["id"])
    return "ok" if await complete(inv, ref, amount) else "used"
