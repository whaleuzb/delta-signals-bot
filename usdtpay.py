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
