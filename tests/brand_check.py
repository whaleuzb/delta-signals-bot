"""642: foydalanuvchiga ko'rinadigan matnlarda boshqa platformalar nomi bo'lmasin (egasi qoidasi).
Izohlar (/* */, <!-- -->, # ...) va CSS selektor ichidagi href naqshi hisobga olinmaydi."""
import re, sys
BAD = r'(?i)tradingview|trading view|bookmap|coinglass|exocharts|tradinglite|tensorcharts|coinalyze|hyblock|\batas\b'
FILES = ['webapp.html', 'desk.html', 'landing/index.html', 'i18n.py', 'bot.py', 'guide.py', 'legal.py']
bad = 0
for f in FILES:
    s = open(f, encoding='utf-8').read()
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    if f.endswith('.py'):
        s = re.sub(r'(?m)^\s*#.*$|  # .*$', '', s)
    s = re.sub(r'a\[href\*="tradingview"\]', '', s)
    for m in re.finditer(BAD, s):
        print('  XATO', f, '…' + s[max(0, m.start() - 50):m.end() + 30].replace('\n', ' ') + '…')
        bad += 1
print('brend tekshiruvi:', 'OK' if not bad else f'XATO {bad}')
sys.exit(1 if bad else 0)
