"""708: brauzer testlari uchun sarxisob javobi — haqiqiy `recap` hisobi (soxta savdolar bilan)."""
import json, os, random, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import recap


def fixture(n=140, wr=.42, win=90, loss=42, lang="uz", name="Jasur", money=False, seed=4, typ=None, kind=None):
    r = random.Random(seed)
    t0 = int(datetime(2026, 1, 5, tzinfo=timezone.utc).timestamp() * 1000)
    ev = [{"sym": r.choice(["BTCUSDT", "ETHUSDT", "SOLUSDT", "BTCUSDT", "XRPUSDT", "BTCUSDT"]), "t": t0 + int(r.random() * 350 * 864e5),
           "pnl": r.random() * win if r.random() < wr else -r.random() * loss} for _ in range(n)]
    s = recap.build(ev, [], 2026, datetime(2026, 12, 22, tzinfo=timezone.utc))
    s.update(src="cex", srcs=["binance"], key="binance", ex="Binance", alts=[["binance", n], ["bybit", 31], ["journal", 12]], unit="$", costs=True, name=name, joined=214)
    if kind:                                             # 712: guruh / kanal
        s.update(kind=kind, src="journal", srcs=[name], unit="%", costs=False, key=None, ex=None, alts=[], mem=1240, avg_r=0.42, join="https://t.me/x")
    s["type"] = typ or s["type"]
    return s, recap.view(recap.public(s, name, lang, money))


if __name__ == "__main__":
    s, p = fixture()
    print(json.dumps({**recap.payload(s, "uz", "http://x.test/y/yr0", True), "by": recap.payload({**s, "key": "bybit", "srcs": ["bybit"], "ex": "Bybit"}, "uz", "http://x.test/y/yr2", True), "grp": recap.payload(fixture(kind="channel", name="Delta")[0], "uz", "http://x.test/y/yr1", True)}) if len(sys.argv) < 2 else json.dumps(fixture(**json.loads(sys.argv[1]))[1]))
