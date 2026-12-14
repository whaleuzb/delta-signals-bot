"""639: monitoring — server xatolari admin'ga Telegram orqali (mijozdan oldin bilish uchun).

Web servisda va cex relay'da bir xil `Counter` log handler'i ulanadi: WARNING va undan yuqori yozuvlar hamda
muhim INFO naqshlari (Binance IP limiti -1003, BnBusy, oqim uzilishi, pozitsiyalar o'qilmadi) sanaladi.
Web har 15 daqiqada o'zinikini va relay `/stats` ni yig'ib, biror narsa bo'lsa admin'ga qisqa hisobot yuboradi
(30 daqiqada ko'pi bilan bitta; `SELFCHECK YAKUN: xato` — darhol). STAGING=1 da yuborilmaydi.
"""
import asyncio
import html
import logging
import os
import re
import time

log = logging.getLogger("monitor")

_PAT = [("-1003", "Binance IP limiti (-1003)"), ("BnBusy", "Binance ochiq so'rovlari to'xtatilgan (BnBusy)"),
        ("oqimi uzildi", "Binance oqimi uzildi"), ("pozitsiyalar o'qilmadi", "Pozitsiyalar o'qilmadi"),
        ("SELFCHECK YAKUN: xato", "SELFCHECK xato")]
_SKIP = ("aiohttp.access",)


class Counter(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.INFO)
        self.c: dict = {}
        self.urgent = False

    def emit(self, r: logging.LogRecord) -> None:
        try:
            if r.name in _SKIP or r.name == "monitor":
                return
            msg = r.getMessage()
            key = None
            for p, title in _PAT:
                if p in msg:
                    key = title
                    break
            if key is None and r.levelno >= logging.WARNING:
                key = f"{r.name}: " + re.sub(r"\d+(\.\d+)?", "N", msg.splitlines()[0])[:90]
                if r.exc_info and r.exc_info[0] is not None:
                    key += f" [{r.exc_info[0].__name__}]"
            if key is None:
                return
            self.c[key] = self.c.get(key, 0) + 1
            if "SELFCHECK" in key:
                self.urgent = True
        except Exception:
            pass

    def take(self) -> dict:
        c, self.c = self.c, {}
        return c


H = Counter()


def install() -> None:
    root = logging.getLogger()
    if H not in root.handlers:
        root.addHandler(H)


ACC_MAX = 200


def cap(acc: dict, n: int = ACC_MAX) -> dict:
    """660: yuborilmagan hisobot uzoq turib qolsa xotira cheksiz o'smasin — eng ko'p uchraganlari qoladi."""
    if len(acc) <= n:
        return acc
    return dict(sorted(acc.items(), key=lambda x: -x[1])[:n])


async def loop(_app=None):
    install()
    if os.getenv("STAGING") == "1":
        return

    async def run():
        import config
        import httpx
        # 660: admin yo'q bo'lsa hisobot yuboradigan joy ham yo'q — tsikl umuman ishlamaydi
        if not list(getattr(config, "ADMIN_IDS", []) or []):
            log.info("Monitoring: ADMIN_IDS bo'sh — hisobotlar o'chirilgan")
            return
        last_sent = 0.0
        acc: dict = {}
        await asyncio.sleep(120)
        while True:
            for k, v in H.take().items():
                acc[k] = acc.get(k, 0) + v
            url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
            if url:
                try:
                    async with httpx.AsyncClient(timeout=10) as c:
                        r = await c.get(url + "/stats", headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
                    for k, v in ((r.json() or {}).get("c") or {}).items():
                        acc["relay · " + k] = acc.get("relay · " + k, 0) + int(v)
                except Exception:
                    pass
            now = time.time()
            # shovqin emas: bir martalik ogohlantirishlar yig'ilib boradi, hisobot 30 daqiqada (SELFCHECK — darhol)
            if acc and (H.urgent or now - last_sent > 1800):
                rows = sorted(acc.items(), key=lambda x: -x[1])[:12]
                txt = "⚠️ <b>Server hisoboti</b>" + (f" · oxirgi {round((now - last_sent) / 60)} daq" if last_sent else "")
                txt += "\n" + "\n".join(f"• {html.escape(k)} — {v}" for k, v in rows)
                if len(acc) > len(rows):
                    txt += f"\n… yana {len(acc) - len(rows)} xil"
                ok = False
                for aid in list(config.ADMIN_IDS)[:1]:
                    try:
                        async with httpx.AsyncClient(timeout=15) as c:
                            r = await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage",
                                             json={"chat_id": aid, "text": txt[:3900], "parse_mode": "HTML",
                                                   "disable_web_page_preview": True, "disable_notification": not H.urgent})
                        ok = r.status_code == 200
                    except Exception as e:
                        log.info("Monitoring hisobot yuborilmadi: %s", type(e).__name__)
                if ok:
                    acc, last_sent, H.urgent = {}, now, False
                else:
                    acc = cap(acc)
            await asyncio.sleep(900)
    import webapp
    webapp._CEX_BG.add(asyncio.get_running_loop().create_task(run()))
