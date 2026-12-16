"""684: brauzer (virtual autentifikator) yaratgan passkey'ni serverning o'z funksiyalari bilan tekshirish (smoke.js chaqiradi).
Argument: JSON fayl {host, reg: {chal, cd, att}, login: {chal, id, cd, ad, sig}}. Chiqish: «PK OK» yoki xato sababi."""
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import webapp

d64 = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
j = json.load(open(sys.argv[1]))
h, r, lg = j["host"], j["reg"], j["login"]
rv = webapp.pk_reg_verify(d64(r["cd"]), d64(r["att"]), h, r["chal"])
if not rv:
    print("PK XATO: ro'yxat tasdiqlanmadi"); sys.exit(1)
cid, pub, alg, _ = rv
if cid != lg["id"]:
    print("PK XATO: kalit ID mos emas"); sys.exit(1)
cnt = webapp.pk_login_verify(d64(lg["cd"]), d64(lg["ad"]), d64(lg["sig"]), h, lg["chal"], pub, alg)
bad = webapp.pk_login_verify(d64(lg["cd"]), d64(lg["ad"]), d64(lg["sig"]), h, "boshqa", pub, alg)
bad2 = webapp.pk_login_verify(d64(lg["cd"]), d64(lg["ad"]), d64(lg["sig"]), "evil.test", lg["chal"], pub, alg)
if cnt is None or bad is not None or bad2 is not None:
    print("PK XATO: kirish imzosi", cnt, bad, bad2); sys.exit(1)
print("PK OK", alg)
