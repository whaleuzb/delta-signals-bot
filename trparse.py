"""723: Binance kunlik bitimlar arxivi (zip → CSV) → ixcham .npy. Alohida jarayon: `python trparse.py zip chiqish_prefiksi` —
katta kunda (BTC ~1 mln qator) veb-server to'xtab qolmasin. Chiqish kodi 3 — id'larda uzilish (arxiv to'liq emas)."""
import io
import os
import sys
import zipfile

import numpy as np

DT = np.dtype([("T", "<i8"), ("P", "<f8"), ("Q", "<f8"), ("N", "<i4"), ("M", "?")])


def parse(zp: str, pre: str) -> bool:
    with zipfile.ZipFile(zp) as zf:
        raw = zf.read(zf.namelist()[0])
    low = raw[:200].lower()
    if not low[:1].isdigit():                          # sarlavhali fayl
        raw = raw[raw.index(b"\n") + 1:]
    raw = raw.replace(b"True", b"1").replace(b"False", b"0").replace(b"true", b"1").replace(b"false", b"0")
    d = np.loadtxt(io.BytesIO(raw), delimiter=",", usecols=range(7), ndmin=1,      # id, narx, miqdor, f, l, vaqt, m
                   dtype=[("a", "i8"), ("p", "f8"), ("q", "f8"), ("f", "i8"), ("l", "i8"), ("t", "i8"), ("m", "i1")])
    a = d["a"]
    if not len(a) or (np.diff(a) != 1).any():
        return False
    o = np.empty(len(a), DT)
    o["T"] = np.where(d["t"] > 10 ** 14, d["t"] // 1000, d["t"])        # 2025 dan spot arxivida mikrosekund
    o["P"], o["Q"], o["M"] = d["p"], d["q"], d["m"] == 1
    o["N"] = np.where(d["f"] >= 0, d["l"] - d["f"] + 1, 0)
    np.save(pre + ".tmp.npy", o)
    os.replace(pre + ".tmp.npy", f"{pre}-{a[0]}.npy")
    return True


if __name__ == "__main__":
    sys.exit(0 if parse(sys.argv[1], sys.argv[2]) else 3)
