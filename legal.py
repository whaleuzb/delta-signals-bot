"""688: /privacy va /terms — maxfiylik siyosati va foydalanish shartlari (uz/ru/en). Google kirish ilovasini nashr qilish
uchun talab qilinadi. Matn kodning haqiqiy xatti-harakatiga mos (birja kalitlari shifrlangan, pul chiqarish ruxsatli kalit
qabul qilinmaydi, reklama/kuzatuv skriptlari yo'q, passkey — faqat ochiq kalit). Aloqa: bot (BOT_USERNAME) va CONTACT_EMAIL."""
import html
import os

UPDATED = "2026-12-16"

T = {
    "privacy": {
        "uz": ("Maxfiylik siyosati", [
            ("Umumiy", "Trade Controller (keyingi o'rinlarda — «xizmat») — grafiklar, birjalar bilan savdo, signallar va savdo kundaligi uchun ilova: Telegram mini-ilovasi, veb-sayt (tradecontroller.app), kompyuter va Android ilovalari. Bu siyosat qaysi ma'lumotlarni yig'ishimiz, ulardan qanday foydalanishimiz va ularni qanday o'chirishingiz mumkinligini tushuntiradi."),
            ("Qaysi ma'lumotlarni saqlaymiz", "• Hisob: Telegram orqali kirsangiz — Telegram ID, ism va foydalanuvchi nomi; Google orqali kirsangiz — Google hisob identifikatori, email va ism; passkey bilan kirsangiz — faqat passkey'ning ochiq kaliti (barmoq izi, yuz tasviri va boshqa biometrik ma'lumotlar qurilmangizdan chiqmaydi va bizga kelmaydi).\n• Birja API kalitlari — siz ulasangiz. Ular serverda shifrlangan holda saqlanadi va faqat siz so'ragan amallar uchun (balans, pozitsiyalar, buyurtmalar, savdo tarixi) ishlatiladi. Pul chiqarish (withdraw) ruxsati bor kalitlar qabul qilinmaydi (birja ruxsatlarni tekshirishga imkon bergan hollarda).\n• Xizmatdagi ma'lumotlaringiz: kuzatuv ro'yxatlari, grafik chizmalari, narx ogohlantirishlari, sozlamalar, savdo kundaligi va signallar.\n• To'lovlar: USDT to'lovlarida tarmoq, summa va tranzaksiya xeshi; Telegram Stars to'lovlari Telegram orqali o'tadi. Bank kartasi ma'lumotlarini olmaymiz.\n• Texnik ma'lumotlar: server jurnallarida IP manzil va brauzer turi qisqa muddat saqlanadi (xavfsizlik va nosozliklarni tuzatish uchun).\n• Qurilmangizda (brauzer xotirasida) sessiya va sozlamalar saqlanadi. Reklama yoki kuzatuv cookie'lari va uchinchi tomon analitika skriptlarini ishlatmaymiz."),
            ("Ma'lumotlardan foydalanish", "Ma'lumotlar faqat xizmatni ko'rsatish uchun ishlatiladi: hisobga kirish, grafik va birja funksiyalari, bot bildirishnomalari (Telegram ulangan bo'lsa), Pro obunani yuritish, xavfsizlik va qo'llab-quvvatlash. Ma'lumotlaringizni sotmaymiz va reklama uchun ishlatmaymiz."),
            ("Uchinchi tomonlar", "• Telegram — kirish va bot xabarlari.\n• Google — «Google orqali kirish» (faqat identifikator, email va ism olinadi).\n• Birjalar — siz ulagan birjaga so'rovlar sizning kalitingiz bilan bizning serverlarimiz orqali yuboriladi.\n• Xosting provayderi — serverlar va ma'lumotlar bazasi.\n• Blokcheyn — USDT tranzaksiyalari blokcheynda ochiq ko'rinadi.\nQonun talab qilgan hollardan tashqari ma'lumotlaringizni boshqa hech kimga bermaymiz."),
            ("Saqlash muddati va o'chirish", "Ma'lumotlar hisobingiz mavjud ekan saqlanadi. Birja kalitlarini ilovada istalgan vaqtda o'chirishingiz mumkin. Hisobni va unga tegishli barcha ma'lumotlarni o'chirish uchun bizga quyidagi aloqa orqali yozing — so'rov 30 kun ichida bajariladi."),
            ("Xavfsizlik", "Ulanishlar HTTPS orqali shifrlanadi, birja kalitlari bazada shifrlangan holda saqlanadi, sessiyalar imzolanadi. Hech bir tizim 100% himoyalangan emas — kalitlaringizga faqat kerakli ruxsatlarni bering."),
            ("Yosh chegarasi", "Xizmat 18 yoshdan kichiklar uchun mo'ljallanmagan."),
            ("O'zgarishlar", "Siyosat yangilanishi mumkin; sahifadagi sana oxirgi o'zgarishni ko'rsatadi."),
        ]),
        "ru": ("Политика конфиденциальности", [
            ("Общее", "Trade Controller (далее — «сервис») — приложение для графиков, торговли на биржах, сигналов и дневника сделок: мини-приложение Telegram, веб-сайт (tradecontroller.app), приложения для компьютера и Android. Эта политика объясняет, какие данные мы собираем, как используем и как их удалить."),
            ("Какие данные мы храним", "• Аккаунт: при входе через Telegram — Telegram ID, имя и имя пользователя; через Google — идентификатор аккаунта Google, email и имя; с passkey — только открытый ключ passkey (отпечаток пальца, изображение лица и другие биометрические данные не покидают ваше устройство и к нам не поступают).\n• API-ключи бирж — если вы их подключили. Хранятся на сервере в зашифрованном виде и используются только для запрошенных вами действий (баланс, позиции, ордера, история сделок). Ключи с правом вывода средств (withdraw) не принимаются (когда биржа позволяет проверить права).\n• Ваши данные в сервисе: списки наблюдения, рисунки на графиках, ценовые оповещения, настройки, дневник сделок и сигналы.\n• Платежи: для USDT — сеть, сумма и хеш транзакции; оплата Telegram Stars проходит через Telegram. Данные банковских карт мы не получаем.\n• Технические данные: IP-адрес и тип браузера кратковременно хранятся в журналах сервера (для безопасности и устранения сбоев).\n• На вашем устройстве (в памяти браузера) хранятся сессия и настройки. Мы не используем рекламные или отслеживающие cookie и сторонние скрипты аналитики."),
            ("Использование данных", "Данные используются только для работы сервиса: вход в аккаунт, функции графиков и бирж, уведомления бота (если Telegram привязан), ведение подписки Pro, безопасность и поддержка. Мы не продаём ваши данные и не используем их для рекламы."),
            ("Третьи стороны", "• Telegram — вход и сообщения бота.\n• Google — «Вход через Google» (только идентификатор, email и имя).\n• Биржи — запросы к подключённой вами бирже отправляются с вашим ключом через наши серверы.\n• Хостинг-провайдер — серверы и база данных.\n• Блокчейн — транзакции USDT публично видны в блокчейне.\nКроме случаев, требуемых законом, мы не передаём ваши данные никому."),
            ("Срок хранения и удаление", "Данные хранятся, пока существует ваш аккаунт. API-ключи бирж можно удалить в приложении в любое время. Чтобы удалить аккаунт и все связанные данные, напишите нам по контактам ниже — запрос выполняется в течение 30 дней."),
            ("Безопасность", "Соединения шифруются по HTTPS, API-ключи хранятся в базе в зашифрованном виде, сессии подписываются. Ни одна система не защищена на 100% — давайте ключам только необходимые права."),
            ("Возраст", "Сервис не предназначен для лиц младше 18 лет."),
            ("Изменения", "Политика может обновляться; дата на странице указывает последнее изменение."),
        ]),
        "en": ("Privacy Policy", [
            ("General", "Trade Controller (the “service”) is an app for charts, exchange trading, signals and a trading journal: a Telegram mini app, a website (tradecontroller.app), and desktop and Android apps. This policy explains what data we collect, how we use it and how you can delete it."),
            ("Data we store", "• Account: if you sign in with Telegram — your Telegram ID, name and username; with Google — your Google account identifier, email and name; with a passkey — only the passkey's public key (fingerprints, face images and other biometric data never leave your device and are never sent to us).\n• Exchange API keys — if you connect them. They are stored encrypted on our servers and used only for actions you request (balances, positions, orders, trade history). Keys with withdrawal permission are not accepted (where the exchange lets us check permissions).\n• Your data in the service: watchlists, chart drawings, price alerts, settings, trading journal and signals.\n• Payments: for USDT — network, amount and transaction hash; Telegram Stars payments are processed by Telegram. We never receive bank card details.\n• Technical data: IP address and browser type are kept briefly in server logs (for security and troubleshooting).\n• Your session and settings are stored on your device (browser storage). We do not use advertising or tracking cookies or third-party analytics scripts."),
            ("How we use data", "Data is used only to provide the service: signing in, chart and exchange features, bot notifications (if Telegram is linked), managing the Pro subscription, security and support. We do not sell your data or use it for advertising."),
            ("Third parties", "• Telegram — sign-in and bot messages.\n• Google — “Sign in with Google” (only the identifier, email and name are received).\n• Exchanges — requests to the exchange you connect are sent with your key through our servers.\n• Hosting provider — servers and database.\n• Blockchain — USDT transactions are publicly visible on the blockchain.\nExcept where required by law, we do not share your data with anyone else."),
            ("Retention and deletion", "Data is kept while your account exists. You can remove exchange API keys in the app at any time. To delete your account and all related data, contact us using the details below — requests are completed within 30 days."),
            ("Security", "Connections are encrypted with HTTPS, API keys are stored encrypted in the database and sessions are signed. No system is 100% secure — give your keys only the permissions you need."),
            ("Age", "The service is not intended for anyone under 18."),
            ("Changes", "This policy may be updated; the date on this page shows the latest change."),
        ]),
    },
    "terms": {
        "uz": ("Foydalanish shartlari", [
            ("Xizmat", "Trade Controller — grafiklar, bozor ma'lumotlari, signallar, savdo kundaligi va siz ulagan birjalar bilan savdo qilish vositasi. Xizmatdan foydalanib, siz ushbu shartlarga rozilik bildirasiz."),
            ("Moliyaviy maslahat emas", "Xizmatdagi grafiklar, indikatorlar, signallar, tahlillar va boshqa ma'lumotlar faqat axborot uchun — ular investitsiya yoki moliyaviy maslahat emas. Kriptovalyuta va boshqa aktivlar savdosi yuqori xavfli, mablag'ingizning bir qismini yoki hammasini yo'qotishingiz mumkin. Savdo qarorlari va natijalari uchun o'zingiz javobgarsiz."),
            ("Hisob va kalitlar", "Hisobingiz, qurilmangiz va birja API kalitlaringiz xavfsizligi uchun o'zingiz javobgarsiz. Kalitlarga faqat kerakli ruxsatlarni bering. Xizmat orqali berilgan buyurtmalar siz ulagan birjada sizning nomingizdan bajariladi."),
            ("Uchinchi tomon xizmatlari", "Birjalar, Telegram, Google va bozor ma'lumotlari manbalari mustaqil xizmatlar. Ularning ishlashi, narxlari, uzilishlari yoki qarorlari uchun javob bermaymiz."),
            ("Pro obuna", "Pro imkoniyatlari USDT yoki Telegram Stars (Telegram ichida) orqali to'lanadi va tanlangan muddat davomida amal qiladi. To'lov bo'yicha savollar uchun quyidagi aloqa orqali murojaat qiling."),
            ("Ruxsat etilmagan foydalanish", "Xizmatni buzishga, boshqalarning hisoblariga kirishga, ortiqcha yuklama yaratishga yoki qonunga zid maqsadlarda ishlatishga ruxsat yo'q. Qoidalar buzilganda hisob cheklanishi yoki yopilishi mumkin."),
            ("Kafolat va javobgarlik", "Xizmat «boricha» taqdim etiladi; uzluksiz va xatosiz ishlashi kafolatlanmaydi. Qonun ruxsat bergan darajada xizmatdan foydalanish natijasida yuzaga kelgan bevosita yoki bilvosita zararlar uchun javobgar emasmiz."),
            ("O'zgarishlar", "Shartlar yangilanishi mumkin; yangilangandan keyin xizmatdan foydalanishni davom ettirish yangi shartlarga rozilikni bildiradi."),
        ]),
        "ru": ("Условия использования", [
            ("Сервис", "Trade Controller — инструмент для графиков, рыночных данных, сигналов, дневника сделок и торговли на подключённых вами биржах. Пользуясь сервисом, вы соглашаетесь с этими условиями."),
            ("Не финансовый совет", "Графики, индикаторы, сигналы, аналитика и другие материалы сервиса носят информационный характер и не являются инвестиционной или финансовой рекомендацией. Торговля криптовалютой и другими активами сопряжена с высоким риском — вы можете потерять часть или все средства. За торговые решения и их результаты отвечаете вы."),
            ("Аккаунт и ключи", "Вы отвечаете за безопасность своего аккаунта, устройства и API-ключей бирж. Давайте ключам только необходимые права. Ордера, отправленные через сервис, исполняются на подключённой бирже от вашего имени."),
            ("Сторонние сервисы", "Биржи, Telegram, Google и источники рыночных данных — независимые сервисы. Мы не отвечаем за их работу, цены, сбои или решения."),
            ("Подписка Pro", "Возможности Pro оплачиваются в USDT или Telegram Stars (внутри Telegram) и действуют в течение выбранного срока. По вопросам оплаты обращайтесь по контактам ниже."),
            ("Недопустимое использование", "Запрещено нарушать работу сервиса, получать доступ к чужим аккаунтам, создавать чрезмерную нагрузку или использовать сервис в незаконных целях. При нарушениях аккаунт может быть ограничен или закрыт."),
            ("Гарантии и ответственность", "Сервис предоставляется «как есть»; бесперебойная и безошибочная работа не гарантируется. В пределах, допускаемых законом, мы не несём ответственности за прямые или косвенные убытки от использования сервиса."),
            ("Изменения", "Условия могут обновляться; продолжая пользоваться сервисом после обновления, вы принимаете новые условия."),
        ]),
        "en": ("Terms of Service", [
            ("The service", "Trade Controller is a tool for charts, market data, signals, a trading journal and trading on exchanges you connect. By using the service you agree to these terms."),
            ("Not financial advice", "Charts, indicators, signals, analysis and other content in the service are for information only and are not investment or financial advice. Trading crypto and other assets is high-risk — you may lose some or all of your funds. You are responsible for your trading decisions and their results."),
            ("Account and keys", "You are responsible for the security of your account, device and exchange API keys. Give keys only the permissions you need. Orders placed through the service are executed on the exchange you connect, on your behalf."),
            ("Third-party services", "Exchanges, Telegram, Google and market data sources are independent services. We are not responsible for their operation, prices, outages or decisions."),
            ("Pro subscription", "Pro features are paid in USDT or Telegram Stars (inside Telegram) and are active for the chosen period. For payment questions, contact us using the details below."),
            ("Acceptable use", "You may not disrupt the service, access other people's accounts, create excessive load or use the service for unlawful purposes. Violations may lead to the account being limited or closed."),
            ("Warranty and liability", "The service is provided “as is”; uninterrupted or error-free operation is not guaranteed. To the extent permitted by law, we are not liable for direct or indirect losses arising from use of the service."),
            ("Changes", "These terms may be updated; continuing to use the service after an update means you accept the new terms."),
        ]),
    },
}

_UI = {"uz": ("Yangilangan", "Aloqa", "Telegram bot", "Maxfiylik siyosati", "Foydalanish shartlari", "Bosh sahifa"),
       "ru": ("Обновлено", "Контакты", "Telegram-бот", "Политика конфиденциальности", "Условия использования", "Главная"),
       "en": ("Updated", "Contact", "Telegram bot", "Privacy Policy", "Terms of Service", "Home")}


def render(kind: str, lang: str, bot: str = "") -> str:
    lang = lang if lang in ("uz", "ru", "en") else "uz"
    title, secs = T[kind][lang]
    ui = _UI[lang]
    e = html.escape
    body = "".join(f"<h2>{e(h)}</h2>" + "".join(f"<p>{e(x)}</p>" for x in t.split("\n")) for h, t in secs)
    email = os.getenv("CONTACT_EMAIL", "").strip()
    cont = []
    if bot:
        cont.append(f'{e(ui[2])}: <a href="https://t.me/{e(bot)}?start=support">@{e(bot)}</a> — /support')   # 689
    if email:
        cont.append(f'Email: <a href="mailto:{e(email)}">{e(email)}</a>')
    langs = " · ".join(f'<a href="/{kind}?lang={k}"{" class=on" if k == lang else ""}>{k.upper()}</a>' for k in ("uz", "ru", "en"))
    other = "terms" if kind == "privacy" else "privacy"
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(title)} — Trade Controller</title><meta name="description" content="{e(title)} — Trade Controller">'
            '<style>body{margin:0;background:#050506;color:#e8ecdf;font:15px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}'
            '.w{max-width:760px;margin:0 auto;padding:28px 18px 60px}a{color:#c2f23a}h1{font-size:28px;margin:18px 0 4px;letter-spacing:-.02em}'
            'h2{font-size:17px;margin:28px 0 6px}p{margin:6px 0;color:rgba(232,236,223,.85)}.m{color:rgba(232,236,223,.55);font-size:13px}'
            '.top{display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:13px}.top a{text-decoration:none}.on{font-weight:800;color:#e8ecdf}'
            '.c{margin-top:34px;padding:16px;border:1px solid rgba(255,255,255,.1);border-radius:14px}</style></head><body><div class="w">'
            f'<div class="top"><a href="/">← Trade Controller</a><span>{langs}</span></div>'
            f'<h1>{e(title)}</h1><div class="m">{e(ui[0])}: {UPDATED}</div>{body}'
            f'<div class="c"><h2 style="margin-top:0">{e(ui[1])}</h2><p>{"<br>".join(cont) or "—"}</p></div>'
            f'<p class="m" style="margin-top:22px"><a href="/{other}?lang={lang}">{e(ui[3] if other == "privacy" else ui[4])}</a></p>'
            '</div></body></html>')
