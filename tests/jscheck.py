import re, subprocess, sys, tempfile
ok = True
for f in sys.argv[1:]:
    s = open(f, encoding="utf-8").read()
    js = re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', s, re.S)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as t:
        t.write("\n;\n".join(js))
    r = subprocess.run(["node", "--check", t.name], capture_output=True, text=True)
    print(f, "ok" if r.returncode == 0 else "XATO\n" + r.stderr[:600])
    ok &= r.returncode == 0
    # 715: bir xil nomli ikki funksiya — keyingisi oldingisini jim bosib ketadi (setOpen: grafik sozlamalari buzilgan edi)
    n = re.findall(r"^function (\w+)\(", s, re.M); d = {x for x in n if n.count(x) > 1}
    if d:
        print(f, "XATO takror funksiya:", d); ok = False
sys.exit(0 if ok else 1)
