"""Mini App sahifasini server qanday tayyorlasa shunday yig'adi (tarjimalar, versiya, tangalar)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import webapp
open(sys.argv[1], "w", encoding="utf-8").write(webapp.PAGE.replace("__BOT__", json.dumps("tradecontroller_bot")))
# kompyuter qobig'i (desk_page bilan bir xil almashtirishlar) — <sahifa>.desk.html
raw = open(webapp._DESK_HTML, encoding="utf-8").read().replace("__COINS__", json.dumps(webapp.COINS))
i, j = webapp.PAGE.find("var CEX=["), webapp.PAGE.find("var CXN=0;")
raw = raw.replace("__CXL__", webapp.PAGE[i:j] + "var CXN=0;" if 0 <= i < j else "")
open(sys.argv[1] + ".desk.html", "w", encoding="utf-8").write(raw)
