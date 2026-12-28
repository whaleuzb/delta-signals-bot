"""639: monitoring — server xatolari admin'ga Telegram orqali (mijozdan oldin bilish uchun).

725: davriy hisobot yo'q — xabar faqat haqiqiy nosozlikda (`_PAT` va ERROR yozuvlari), 1 daqiqa ichida; bir xil xato
soatiga ko'pi bilan bir marta. O'zi tiklanadigan ogohlantirishlar (BnBusy, daqiqalik -1003, oqim uzilishi) faqat logda.
Web servisda va cex relay'da bir xil `Counter` ulanadi; web har daqiqada o'zinikini va relay `/stats` ni oladi.
STAGING=1 da yuborilmaydi.
"""
import asyncio
import html
import logging
import os
import re
import time

log = logging.getLogger("monitor")

BAN = "Binance server IP'sini vaqtincha blokladi"
_PAT = [("banned until", BAN), (" 418 ", BAN),
        ("oqimi 10 daqiqadan beri ishlamayapti", "Binance hisob oqimi 10 daqiqadan beri ishlamayapti"),
        ("SELFCHECK YAKUN: xato", "Server o'z tekshiruvidan o'tmadi (SELFCHECK)")]
_SKIP = ("aiohttp.access",)


class Counter(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.INFO)
        self.c: dict = {}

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
            if key is None and r.levelno >= logging.ERROR:
                et = r.exc_info[0] if r.exc_info else None
                if r.name == "aiohttp.server" and et and issubclass(et, ConnectionError):
                    return                                 # mijoz aloqani uzgan — server xatosi emas
                key = f"{r.name}: " + re.sub(r"\d+(\.\d+)?", "N", msg.splitlines()[0])[:90]
                if et:
                    key += f" [{et.__name__}]"
            if key is None:
                return
            self.c[key] = self.c.get(key, 0) + 1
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


DOWN_N = 3
MUTE = 3600


def pick(new: dict, acc: dict, sent: dict, now: float) -> None:
    """725: yangi xatolarni yuborish uchun yig'adi; oxirgi soatda xabar berilgani takrorlanmaydi."""
    for k, v in new.items():
        if now - sent.get(k, 0) >= MUTE:
            acc[k] = acc.get(k, 0) + v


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
        acc: dict = {}
        sent: dict = {}
        down = 0
        await asyncio.sleep(120)
        while True:
            new = H.take()
            url = os.getenv("CEX_RELAY_URL", "").rstrip("/")
            if url:
                try:
                    async with httpx.AsyncClient(timeout=10) as c:
                        r = await c.get(url + "/stats", headers={"X-Relay-Token": os.getenv("RELAY_TOKEN", "")})
                    r.raise_for_status()
                    for k, v in ((r.json() or {}).get("c") or {}).items():
                        new["relay · " + k] = int(v)
                    down = 0
                except Exception:
                    down += 1
                    if down >= DOWN_N:                     # relizda qayta ishga tushish ~1 daqiqa — u xato emas
                        new[f"Birja servisi (relay) {DOWN_N} daqiqadan beri javob bermayapti"] = 1
            pick(new, acc, sent, time.time())
            if acc:
                txt = "🚨 <b>Serverda xatolik</b>\n" + "\n".join(
                    f"• {html.escape(k)}" + (f" — {v} marta" if v > 1 else "") for k, v in sorted(acc.items(), key=lambda x: -x[1])[:12])
                ok = False
                for aid in list(config.ADMIN_IDS)[:1]:
                    try:
                        async with httpx.AsyncClient(timeout=15) as c:
                            r = await c.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage",
                                             json={"chat_id": aid, "text": txt[:3900], "parse_mode": "HTML",
                                                   "disable_web_page_preview": True})
                        ok = r.status_code == 200
                    except Exception as e:
                        log.info("Monitoring xabari yuborilmadi: %s", type(e).__name__)
                if ok:
                    sent.update(dict.fromkeys(acc, time.time()))
                    acc = {}
                else:
                    acc = cap(acc)
            await asyncio.sleep(60)
    import webapp
    webapp._CEX_BG.add(asyncio.get_running_loop().create_task(run()))
