"""728: yillik sarxisobning PDF nusxasi (A4, vektor). Hisob va matnlar `recap` dan — bu yerda faqat chizish.

Har manba (birja / Dip Funded / jurnal / simulyator) alohida 2 sahifa; savdosi yo'q odamga bitta sahifa.
Fayl faqat odamning o'z bot chatiga ketadi, shuning uchun $ summalar ko'rsatiladi."""
import io
import os
from datetime import datetime, timezone

import matplotlib
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle

import recap as R

W, H, P = 595, 842, 46                                      # A4, punktda; P — chet
BG, CARD, GRID = "#0B0C0A", "#161814", "#2A2D27"
T = {"mon": ("Oylar natijasi", "Результат по месяцам", "Result by month"), "wd": ("Hafta kunlari", "Дни недели", "Days of the week"),
     "top": ("Eng ko'p savdo qilingan juftliklar", "Самые частые пары", "Most traded pairs"), "hit": ("Eng katta savdolar", "Самые крупные сделки", "Biggest trades"),
     "title": ("Yillik sarxisob", "Итоги года", "Year in review")}
_F = {}
matplotlib.rcParams["pdf.fonttype"] = 42                  # TrueType: matnni nusxalash va qidirish mumkin


def _font(name: str):
    if name not in _F:
        _F[name] = FontProperties(fname=os.path.join(R._FD, "Unbounded_800ExtraBold.ttf" if name == "h" else "Inter_600SemiBold.ttf"))
    return _F[name]


def _w(s: str, name: str, px: float) -> float:
    return R._f(name, 100).getlength(s) * px / 100


class _Page:
    """Nuqta (0, 0) — chap yuqori burchak, birlik — punkt."""

    def __init__(self):
        self.fig = Figure(figsize=(W / 72, H / 72), facecolor=BG)

    def _y(self, y):
        return 1 - y / H

    def text(self, x, y, s, name="t", px=11, col=R.INK, ha="left", w=None, lo=7):
        """Sig'masa shrift kichrayadi (`lo` gacha)."""
        while w and px > lo and _w(s, name, px) > w:
            px -= .5
        # «$» matplotlib'da formula belgisi — parse_math o'chiq
        self.fig.text(x / W, self._y(y), s, fontproperties=_font(name), fontsize=px, color=col, ha=ha, va="baseline", parse_math=False)
        return px

    def para(self, x, y, s, px, w, lead=1.45, col=R.INK):
        cur, out = "", []
        for word in s.split():
            t = f"{cur} {word}".strip()
            if cur and _w(t, "t", px) > w:
                out.append(cur)
                cur = word
            else:
                cur = t
        for q in out + [cur]:
            self.text(x, y, q, px=px, col=col)
            y += px * lead
        return y

    def rect(self, x, y, w, h, col):
        self.fig.add_artist(Rectangle((x / W, self._y(y + h)), w / W, h / H, facecolor=col, lw=0, transform=self.fig.transFigure))

    def card(self, x, y, w, h):
        self.fig.add_artist(FancyBboxPatch((x / W, self._y(y + h)), w / W, h / H, boxstyle="round,pad=0,rounding_size=.017", mutation_aspect=W / H,
                                           facecolor=CARD, lw=0, transform=self.fig.transFigure))

    def line(self, x0, y0, x1, y1, col, lw=1.0, dash=False):
        self.fig.add_artist(Line2D([x0 / W, x1 / W], [self._y(y0), self._y(y1)], color=col, lw=lw, ls=(0, (3, 3)) if dash else "-"))


def _head(g, p, i, left):
    g.text(P, 58, left, px=11, col=R.MUT, w=360)
    g.text(W - P, 58, str(p["y"]), "h", 13, ha="right")


def _foot(g, n, total):
    g.text(P, H - 34, "Trade Controller · tradecontroller.app", px=9, col=R.MUT)
    g.text(W - P, H - 34, f"{n} / {total}", px=9, col=R.MUT, ha="right")


def _stat(g, x, y, w, label, val, px=17, col=R.INK):
    g.card(x, y, w, 62)
    g.text(x + 14, y + 29, val, "h", px, col, w=w - 28)
    g.text(x + 14, y + 48, label, px=9.5, col=R.MUT, w=w - 28)


def _val(c):
    return c[1] if c[1] else f"{c[2]}{c[3]}"


def _cover(g, s, p, i, lang):
    x = p["x"]
    _head(g, p, i, x["hello"])
    g.text(P, 110, p["name"], px=20, w=W - 2 * P)
    g.text(P, 140, R.tx("tt", lang), px=11, col=R.MUT)
    px = g.text(P - 1, 184, x["type"], "h", 42, R.LIME, w=W - 2 * P, lo=20)
    y = g.para(P, 184 + px * .3 + 20, x["desc"], 13, W - 2 * P)
    if not p["n"]:
        return y
    y += 14
    acc = R.LIME if p["up"] else R.RED
    g.text(P, y + 20, R.amount(p["net"], p["unit"]), "h", 30, acc, w=W - 2 * P)
    sub = x["head"] + (f" · {R.tx('net', lang)}" if s["costs"] else "") + (f" · {x['note']}" if x["note"] else "")
    g.text(P, y + 40, sub, px=11, col=R.MUT, w=W - 2 * P)
    # 12 sham: har oy — jamlangan natijaning harakati
    y0, y1, x0 = y + 74, 594, P
    Y, step = (lambda v: y1 - v * (y1 - y0)), (W - 2 * P) / 12
    g.line(x0, Y(p["z"]), W - P, Y(p["z"]), "#4A4D46", .8, True)
    for m, c in enumerate(p["c"]):
        cx = x0 + step * (m + .5)
        g.text(cx, y1 + 20, x["mon"][m], px=9.5, col=R.INK if c else "#6D7168", ha="center")
        if c:
            o, hi, lo, cl = c
            col = R.LIME if cl >= o else R.RED
            g.line(cx, Y(hi), cx, Y(lo), col, 2)
            a, b = Y(max(o, cl)), Y(min(o, cl))
            if b - a < 3:
                a, b = (a + b) / 2 - 1.5, (a + b) / 2 + 1.5
            g.rect(cx - 10, a, 20, b - a, col)
    ch = {k: v for k, _, v in x["ch"]}
    cells = (ch["in"] + ch["res"] + [c for c in ch["hit"] if c[0] == R.tx("streak", lang)] + ch["top"][2:] + [c for c in ch["rit"] if c[0] == R.tx("pw", lang)])[:6]
    cw = (W - 2 * P - 2 * 10) / 3
    for k, c in enumerate(cells):
        _stat(g, P + (cw + 10) * (k % 3), 630 + 72 * (k // 3), cw, c[0], _val(c))
    return y


def _detail(g, s, p, i, lang):
    x, ch = p["x"], {k: v for k, _, v in p["x"]["ch"]}
    _head(g, p, i, x["hello"])
    # Oylar: ishorali summa yozilgani uchun faqat rangga tayanilmaydi
    d = [c[3] - c[0] if c else None for c in s["months"]]
    top, zero, full, step = 118, 200, 62, (W - 2 * P) / 12
    g.text(P, 92, f'{T["mon"][i]}, {p["unit"]}', "h", 14)
    mx = max((abs(v) for v in d if v is not None), default=0) or 1
    g.line(P, zero, W - P, zero, GRID, 1)
    for m, v in enumerate(d):
        cx = P + step * (m + .5)
        g.text(cx, 290, x["mon"][m], px=9.5, col=R.INK if v is not None else "#6D7168", ha="center")
        if v is None:
            continue
        h = max(1.5, abs(v) / mx * full)
        up = v >= 0
        g.rect(cx - 12, zero - h if up else zero, 24, h, R.LIME if up else R.RED)
        g.text(cx, zero - h - 5 if up else zero + h + 11, R.amount(v, p["unit"]).replace("$", "").replace("%", ""), px=8, ha="center", w=step - 2, lo=5)
    half = (W - 2 * P - 10) / 2
    third = (W - 2 * P - 20) / 3
    for k, c in enumerate(ch["run"][:3]):
        _stat(g, P + (third + 10) * k, 308, third, c[0], _val(c), 14)
    # Juftliklar
    g.text(P, 408, T["top"][i], "h", 14)
    for k, (sym, n) in enumerate(p["top"]):
        y = 434 + 26 * k
        g.text(P, y, R.pair(sym), px=11, w=86)
        g.rect(P + 95, y - 9, 290 * n / p["top"][0][1], 11, R.LIME if not k else "#7D8F45")
        g.text(W - P, y, f"{n} · {n / p['n'] * 100:.0f}%", px=11, ha="right")
    # Savdolar
    g.text(P, 532, T["hit"][i], "h", 14)
    for k, (key, e, col) in enumerate((("best", s["best"], R.LIME), ("worst", s["worst"], R.RED))):
        gx = P + (half + 10) * k
        g.card(gx, 546, half, 66)
        g.text(gx + 14, 574, R.amount(e[1], p["unit"]) if e else "—", "h", 16, col if e else R.MUT, w=half - 28)
        g.text(gx + 14, 596, R.tx(key, lang) + (f" · {R.pair(e[0])}, {e[2]} {x['mon'][e[3]]}" if e else ""), px=9.5, col=R.MUT, w=half - 28)
    # Ritm va maslahat
    g.text(P, 650, T["wd"][i], "h", 14, w=half)
    wm, bw = max(p["wd"]) or 1, half / 7
    for k, n in enumerate(p["wd"]):
        h = max(1, 62 * n / wm)
        g.rect(P + bw * k + 4, 742 - h, bw - 8, h, R.LIME if n == wm else "#7D8F45")
        g.text(P + bw * (k + .5), 737 - h, str(n), px=8, ha="center", w=bw)
        g.text(P + bw * (k + .5), 756, x["wd"][k], px=9.5, col=R.MUT, ha="center")
    gx = P + half + 10
    g.text(gx + 6, 650, R.tx("adv", lang), "h", 14, w=half - 6)
    g.para(gx + 6, 676, R.ttype(p, i)[2], 11.5, half - 6)


def pdf(stats: list, lang: str) -> bytes:
    """stats: `recap.build` natijalari (+ manba maydonlari), eng ko'p savdoli birinchi."""
    i, buf = R.LI[lang], io.BytesIO()
    total = sum(2 if s["n"] else 1 for s in stats)
    with PdfPages(buf, metadata={"Title": f"{T['title'][i]} {stats[0]['y']}", "Author": "Trade Controller"}) as out:
        k = 0
        for s in stats:
            p = R.view(R.public(s, s["name"], lang, True))
            for draw in (_cover, _detail) if s["n"] else (_cover,):
                g, k = _Page(), k + 1
                y = draw(g, s, p, i, lang)
                if not s["n"]:
                    if p.get("joined"):
                        _stat(g, P, y + 20, 200, R.tx("since", lang), R.tx("dn", lang, n=p["joined"]))
                    g.text(P, y + 130, R.tx("adv", lang), "h", 14)
                    g.para(P, y + 156, R.ttype(p, i)[2], 13, W - 2 * P)
                elif draw is _cover and s["first"]:
                    d = datetime.fromtimestamp(s["first"] / 1000, timezone.utc) + R.LOCAL
                    src = s.get("ex") or R.tx(s["src"], lang)
                    g.text(P, H - 50, f"{R.tx('src', lang)}: {src} · {R.tx('from', lang, d=d.strftime('%d.%m.%Y'))}", px=9, col=R.MUT)
                _foot(g, k, total)
                out.savefig(g.fig, facecolor=BG)
    return buf.getvalue()
