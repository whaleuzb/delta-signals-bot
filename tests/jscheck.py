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
sys.exit(0 if ok else 1)
