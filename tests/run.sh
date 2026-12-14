#!/usr/bin/env bash
# 640: reliz oldidan avtomatik tekshiruv (egasi qarori: kam va tekshirilgan relizlar).
#   bash tests/run.sh   — hammasi o'tsa «HAMMASI O'TDI», aks holda chiqish kodi 1 (relizga chiqarilmaydi)
set -u
cd "$(dirname "$0")/.."
export DATABASE_URL=${DATABASE_URL:-postgres://x} BOT_TOKEN=${BOT_TOKEN:-1:x} RELAY_OPEN=1
T=$(mktemp -d)
fail=0
echo "== 1. Python sintaksis"
python3 -c "
import ast,glob,sys
e=0
for f in glob.glob('*.py')+glob.glob('tests/*.py'):
    try: ast.parse(open(f,encoding='utf-8').read())
    except SyntaxError as x: print(f,x); e=1
print('ok' if not e else 'XATO'); sys.exit(e)
" || fail=1
echo "== 2. JS sintaksis (webapp.html, desk.html)"
python3 tests/jscheck.py webapp.html desk.html || fail=1
echo "== 2b. Boshqa platformalar nomi (foydalanuvchiga ko'rinadigan matnlarda yo'q)"
python3 tests/brand_check.py || fail=1
echo "== 3. Backend: Binance oqimi va bildirishnomalar"
python3 tests/test_backend.py || fail=1
python3 tests/test_units.py || fail=1
echo "== 4. Ilova (brauzer): grafik, manba, kuzatuv ro'yxati, pozitsiya chiziqlari, kompyuter versiyasi"
python3 tests/build_page.py "$T/page.html" && node tests/smoke.js "$T/page.html" || fail=1
rm -rf "$T"
if [ $fail = 0 ]; then echo "HAMMASI O'TDI"; else echo "XATO BOR — relizga chiqarilmasin"; exit 1; fi
