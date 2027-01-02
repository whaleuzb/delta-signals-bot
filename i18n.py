"""Ko'p tillilik — o'zbek, rus, ingliz.

Ikki xil til bor va ular ATAYLAB ajratilgan:

  * `users.lang`      — odamning SHAXSIY menyusi tili (bot bilan yozishma).
  * `workspaces.lang` — GURUHGA ketadigan xabarlar tili. Guruh posti
                        hammaga BITTA ketadi, shuning uchun uni har bir
                        odamga o'z tilida yuborib bo'lmaydi — tilni
                        guruhning o'zi tanlaydi.

Tarjima kalitlari `nuqta.bilan.ajratilgan` — qaysi ekranga tegishli
ekani nomidan ko'rinib tursin. Kalit topilmasa yoki tarjima yozilmagan
bo'lsa o'zbekchaga qaytadi (ekran hech qachon bo'sh qolmaydi), buni
`missing()` bilan tekshirib turish mumkin.
"""
from __future__ import annotations

DEFAULT_LANG = "uz"

# Kod -> menyuda ko'rsatiladigan nom (o'z tilida yozilgan — odam o'z
# tilini tanigan holda tanlashi uchun).
LANGS: dict[str, str] = {
    "uz": "🇺🇿 O'zbekcha",
    "ru": "🇷🇺 Русский",
    "en": "🇬🇧 English",
}


def normalize(lang: str | None) -> str:
    """Noma'lum/bo'sh qiymat standart tilga tushadi (bazadagi eski
    qatorlarda `lang` NULL bo'ladi — ular o'zbekcha ko'rishda davom
    etadi, hech narsa buzilmaydi)."""
    return lang if lang in LANGS else DEFAULT_LANG


STRINGS: dict[str, dict[str, str]] = {
    # --- Til tanlash ---
    "lang.choose": {
        "uz": "🌐 Tilni tanlang:",
        "ru": "🌐 Выберите язык:",
        "en": "🌐 Choose your language:",
    },
    # Birinchi marta — uchala tilda, chunki odam qaysi tilni tushunishini
    # hali bilmaymiz.
    "lang.choose_first": {
        "uz": "🌐 Tilni tanlang / Выберите язык / Choose language:",
        "ru": "🌐 Tilni tanlang / Выберите язык / Choose language:",
        "en": "🌐 Tilni tanlang / Выберите язык / Choose language:",
    },
    "lang.saved": {
        "uz": "✅ Til o'zgartirildi.",
        "ru": "✅ Язык изменён.",
        "en": "✅ Language changed.",
    },
    "lang.choose_group": {
        "uz": "🌐 Guruhga ketadigan xabarlar tilini tanlang:",
        "ru": "🌐 Выберите язык сообщений для группы:",
        "en": "🌐 Choose the language for group messages:",
    },
    "lang.group_saved": {
        "uz": "✅ Guruh xabarlari tili o'zgartirildi.",
        "ru": "✅ Язык сообщений группы изменён.",
        "en": "✅ Group message language changed.",
    },

    # --- Sehrgar (yangi signal) ---
    "wiz.cancel_btn": {
        "uz": "❌ Bekor qilish", "ru": "❌ Отмена", "en": "❌ Cancel",
    },
    "wiz.mode_market": {
        "uz": "🎯 Oddiy (darhol)", "ru": "🎯 Обычный (сразу)", "en": "🎯 Market (now)",
    },
    "wiz.mode_limit": {
        "uz": "⏳ Limit (narxni kutadi)", "ru": "⏳ Лимит (ждёт цену)",
        "en": "⏳ Limit (waits for price)",
    },
    "wiz.dm_only": {
        "uz": "Iltimos, botga shaxsiy xabar (DM) yozib, shu yerda qayta urining.",
        "ru": "Напишите боту в личные сообщения и повторите там.",
        "en": "Please message the bot privately (DM) and try again there.",
    },
    "wiz.no_right": {
        "uz": "Sizda bu joy uchun signal kiritish huquqi yo'q.",
        "ru": "У вас нет прав добавлять сигналы в этом рабочем месте.",
        "en": "You don't have permission to add signals here.",
    },
    "wiz.step_symbol": {
        "uz": "1/6 — Juftlik nomini yozing (masalan BTCUSDT):",
        "ru": "1/6 — Напишите название пары (например BTCUSDT):",
        "en": "1/6 — Type the pair name (e.g. BTCUSDT):",
    },
    "wiz.lost": {
        "uz": "Sehrgar bekor qilingan. Qaytadan boshlash uchun /new yozing.",
        "ru": "Мастер отменён. Чтобы начать заново, напишите /new.",
        "en": "The wizard was cancelled. Type /new to start again.",
    },
    "wiz.symbol_not_found": {
        "uz": "❌ <code>{raw}</code> topilmadi (kripto, forex yoki aksiya). Qayta yozing:",
        "ru": "❌ <code>{raw}</code> не найдено (крипто, форекс или акции). Напишите ещё раз:",
        "en": "❌ <code>{raw}</code> not found (crypto, forex or stocks). Type it again:",
    },
    "wiz.checking": {
        "uz": "🔎 Juftlikni tekshiryapman…", "ru": "🔎 Проверяю пару…",
        "en": "🔎 Checking the pair…",
    },
    "wiz.step_mode": {
        "uz": "2/6 — {sym}: qanday kirasiz?\n\n🎯 <b>Oddiy</b> — signal darhol \"ochiq\" deb hisoblanadi (xuddi shu narxda allaqachon kirgandek).\n⏳ <b>Limit</b> — narx kirish darajasiga tegmaguncha kutadi (standart).",
        "ru": "2/6 — {sym}: как входите?\n\n🎯 <b>Обычный</b> — сигнал сразу считается \"открытым\" (как будто вы уже вошли по этой цене).\n⏳ <b>Лимит</b> — ждёт, пока цена дойдёт до уровня входа (по умолчанию).",
        "en": "2/6 — {sym}: how do you enter?\n\n🎯 <b>Market</b> — the signal counts as \"open\" right away (as if you already entered at this price).\n⏳ <b>Limit</b> — waits until price reaches the entry level (default).",
    },
    "wiz.mode_picked": {
        "uz": "2/6 — Kirish rejimi: {label}", "ru": "2/6 — Режим входа: {label}",
        "en": "2/6 — Entry mode: {label}",
    },
    "wiz.step_side": {
        "uz": "3/6 — Yo'nalishni tanlang:", "ru": "3/6 — Выберите направление:",
        "en": "3/6 — Choose the direction:",
    },
    "wiz.side_picked": {
        "uz": "3/6 — Yo'nalish: {side}", "ru": "3/6 — Направление: {side}",
        "en": "3/6 — Direction: {side}",
    },
    "wiz.entry_auto": {
        "uz": "4/6 — Entry avtomatik: <b>{p}</b> (joriy bozor narxi)\n\n5/6 — TP narx(lar)ini kiriting (bir nechta bo'lsa bo'sh joy bilan ajrating, masalan: 67000 68500):",
        "ru": "4/6 — Вход автоматически: <b>{p}</b> (текущая рыночная цена)\n\n5/6 — Введите цену(ы) TP (несколько — через пробел, например: 67000 68500):",
        "en": "4/6 — Entry set automatically: <b>{p}</b> (current market price)\n\n5/6 — Enter the TP price(s) (separate several with spaces, e.g. 67000 68500):",
    },
    "wiz.entry_auto_failed": {
        "uz": "⚠️ Joriy bozor narxini olib bo'lmadi — entryni qo'lda kiriting:",
        "ru": "⚠️ Не удалось получить рыночную цену — введите вход вручную:",
        "en": "⚠️ Couldn't fetch the market price — enter the entry manually:",
    },
    "wiz.step_entry": {
        "uz": "4/6 — Entry (limit) narxini kiriting.\nTP/SL narx to'lgach so'raladi:",
        "ru": "4/6 — Введите цену входа (лимит).\nTP/SL спросим после исполнения:",
        "en": "4/6 — Enter the (limit) entry price.\nTP/SL will be asked once it fills:",
    },
    "wiz.step_tp": {
        "uz": "5/6 — TP narx(lar)ini kiriting (bir nechta bo'lsa bo'sh joy bilan ajrating, masalan: 67000 68500):",
        "ru": "5/6 — Введите цену(ы) TP (несколько — через пробел, например: 67000 68500):",
        "en": "5/6 — Enter the TP price(s) (separate several with spaces, e.g. 67000 68500):",
    },
    "wiz.step_sl": {
        "uz": "6/6 — SL (stop-loss) narxini kiriting:",
        "ru": "6/6 — Введите цену SL (стоп-лосс):",
        "en": "6/6 — Enter the SL (stop-loss) price:",
    },
    "wiz.bad_number": {
        "uz": "Noto'g'ri raqam. Qayta kiriting:", "ru": "Неверное число. Введите ещё раз:",
        "en": "Invalid number. Enter it again:",
    },
    "wiz.bad_format": {
        "uz": "Noto'g'ri format. Qayta kiriting:", "ru": "Неверный формат. Введите ещё раз:",
        "en": "Invalid format. Enter it again:",
    },
    "wiz.cancelled": {
        "uz": "❌ Bekor qilindi.", "ru": "❌ Отменено.", "en": "❌ Cancelled.",
    },
    "side.long": {"uz": "🟢 LONG", "ru": "🟢 LONG", "en": "🟢 LONG"},
    "side.short": {"uz": "🔴 SHORT", "ru": "🔴 SHORT", "en": "🔴 SHORT"},

    # --- Guruhga ketadigan signal xabarlari (workspaces.lang bo'yicha) ---
    "ev.open": {
        "uz": "▶️ <b>#{sid} {sym}</b> — pozitsiya ochildi @ <b>{p}</b>",
        "ru": "▶️ <b>#{sid} {sym}</b> — позиция открыта @ <b>{p}</b>",
        "en": "▶️ <b>#{sid} {sym}</b> — position opened @ <b>{p}</b>",
    },
    "ev.tp": {
        "uz": "✅ <b>#{sid} {sym}</b> — TP{n} bajarildi @ <b>{p}</b>  ({share:.0%} sotildi)\nJoriy natija: <b>{run:+.2f}%</b>",
        "ru": "✅ <b>#{sid} {sym}</b> — TP{n} исполнен @ <b>{p}</b>  (продано {share:.0%})\nТекущий результат: <b>{run:+.2f}%</b>",
        "en": "✅ <b>#{sid} {sym}</b> — TP{n} filled @ <b>{p}</b>  ({share:.0%} sold)\nRunning result: <b>{run:+.2f}%</b>",
    },
    "ev.be": {
        "uz": "🛡 <b>#{sid} {sym}</b> — stop breakeven'ga ko'chirildi",
        "ru": "🛡 <b>#{sid} {sym}</b> — стоп перенесён в безубыток",
        "en": "🛡 <b>#{sid} {sym}</b> — stop moved to breakeven",
    },
    "ev.expired": {
        "uz": "⌛️ <b>#{sid} {sym}</b> — entryga tegmadi, bekor qilindi",
        "ru": "⌛️ <b>#{sid} {sym}</b> — вход не сработал, отменён",
        "en": "⌛️ <b>#{sid} {sym}</b> — entry never filled, cancelled",
    },
    "ev.tp_closes": {
        "uz": "\n🏁 Signal yopildi: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
        "ru": "\n🏁 Сигнал закрыт: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
        "en": "\n🏁 Signal closed: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
    },
    "ev.stop_be": {
        "uz": "🛡 <b>#{sid} {sym}</b> — breakeven'da yopildi ({pnl:+.2f}%)",
        "ru": "🛡 <b>#{sid} {sym}</b> — закрыт в безубыток ({pnl:+.2f}%)",
        "en": "🛡 <b>#{sid} {sym}</b> — closed at breakeven ({pnl:+.2f}%)",
    },
    "ev.stop_win": {
        "uz": "✅ <b>#{sid} {sym}</b> — stopda yopildi\nYakuniy: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
        "ru": "✅ <b>#{sid} {sym}</b> — закрыт по стопу\nИтог: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
        "en": "✅ <b>#{sid} {sym}</b> — closed at stop\nFinal: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
    },
    "ev.stop_loss": {
        "uz": "❌ <b>#{sid} {sym}</b> — stop loss @ <b>{p}</b>\nYakuniy: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
        "ru": "❌ <b>#{sid} {sym}</b> — стоп-лосс @ <b>{p}</b>\nИтог: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
        "en": "❌ <b>#{sid} {sym}</b> — stop loss @ <b>{p}</b>\nFinal: <b>{pnl:+.2f}%</b> ({r:+.2f}R)",
    },
    "ev.manual_close": {
        "uz": "{icon} <b>#{sid} {sym}</b> — vaqtidan oldin yopildi @ <b>{p}</b>\nYakuniy: <b>{pnl:+.2f}%</b>{rtxt}",
        "ru": "{icon} <b>#{sid} {sym}</b> — закрыт досрочно @ <b>{p}</b>\nИтог: <b>{pnl:+.2f}%</b>{rtxt}",
        "en": "{icon} <b>#{sid} {sym}</b> — closed early @ <b>{p}</b>\nFinal: <b>{pnl:+.2f}%</b>{rtxt}",
    },
    "ev.partial_rest": {
        "uz": "{icon} <b>#{sid} {sym}</b> — qolgan qism yopildi @ <b>{p}</b>\nYakuniy: <b>{pnl:+.2f}%</b>{rtxt}",
        "ru": "{icon} <b>#{sid} {sym}</b> — остаток закрыт @ <b>{p}</b>\nИтог: <b>{pnl:+.2f}%</b>{rtxt}",
        "en": "{icon} <b>#{sid} {sym}</b> — remainder closed @ <b>{p}</b>\nFinal: <b>{pnl:+.2f}%</b>{rtxt}",
    },
    "ev.partial": {
        "uz": "✂️ <b>#{sid} {sym}</b> — pozitsiyaning <b>{pct}%</b> i yopildi @ <b>{p}</b>\nJoriy natija: <b>{run:+.2f}%</b> (qolgan {rest:.0f}%)",
        "ru": "✂️ <b>#{sid} {sym}</b> — закрыто <b>{pct}%</b> позиции @ <b>{p}</b>\nТекущий результат: <b>{run:+.2f}%</b> (осталось {rest:.0f}%)",
        "en": "✂️ <b>#{sid} {sym}</b> — <b>{pct}%</b> of the position closed @ <b>{p}</b>\nRunning result: <b>{run:+.2f}%</b> ({rest:.0f}% left)",
    },
    "ev.stop_moved": {
        "uz": "🛡 <b>#{sid} {sym}</b> — stop <b>{p}</b> ga ko'chirildi",
        "ru": "🛡 <b>#{sid} {sym}</b> — стоп перенесён на <b>{p}</b>",
        "en": "🛡 <b>#{sid} {sym}</b> — stop moved to <b>{p}</b>",
    },
    "ev.be_moved": {
        "uz": "🛡 <b>#{sid} {sym}</b> — stop breakeven'ga ko'chirildi (<b>{p}</b>)",
        "ru": "🛡 <b>#{sid} {sym}</b> — стоп перенесён в безубыток (<b>{p}</b>)",
        "en": "🛡 <b>#{sid} {sym}</b> — stop moved to breakeven (<b>{p}</b>)",
    },
    "ev.tps_changed": {
        "uz": "🎯 <b>#{sid} {sym}</b> — maqsadlar yangilandi: {tps}",
        "ru": "🎯 <b>#{sid} {sym}</b> — цели обновлены: {tps}",
        "en": "🎯 <b>#{sid} {sym}</b> — targets updated: {tps}",
    },
    "ev.tpsl_placed": {
        "uz": "📐 <b>#{sid} {sym}</b> — TP/SL joylashtirildi:\n{body}",
        "ru": "📐 <b>#{sid} {sym}</b> — TP/SL установлены:\n{body}",
        "en": "📐 <b>#{sid} {sym}</b> — TP/SL placed:\n{body}",
    },
    "ev.entry_changed": {
        "uz": "✏️ <b>#{sid} {sym}</b> — kirish narxi <b>{p}</b> ga o'zgartirildi",
        "ru": "✏️ <b>#{sid} {sym}</b> — цена входа изменена на <b>{p}</b>",
        "en": "✏️ <b>#{sid} {sym}</b> — entry price changed to <b>{p}</b>",
    },

    # --- Signal kartasi (guruhga ham, shaxsiy ko'rikka ham shu matn ketadi) ---
    "sig.entry": {
        "uz": "Kirish", "ru": "Вход", "en": "Entry",
    },
    "sig.entry_now": {
        "uz": " <i>(🎯 darhol kirilgan)</i>",
        "ru": " <i>(🎯 вход сразу)</i>",
        "en": " <i>(🎯 entered at market)</i>",
    },
    "sig.tpsl_none": {
        "uz": "<i>TP/SL — keyinroq e'lon qilinadi.</i>",
        "ru": "<i>TP/SL — сообщим позже.</i>",
        "en": "<i>TP/SL will be announced later.</i>",
    },
    "sig.tpsl_later": {
        "uz": "<i>TP/SL — limit to'lgandan keyin so'raladi.</i>",
        "ru": "<i>TP/SL — спросим после исполнения лимита.</i>",
        "en": "<i>TP/SL will be asked once the limit fills.</i>",
    },
    "sig.stop": {
        "uz": "Stop", "ru": "Стоп", "en": "Stop",
    },
    "sig.rr": {
        "uz": "Risk/Reward", "ru": "Риск/Прибыль", "en": "Risk/Reward",
    },
    "sig.author": {
        "uz": "👤 Signal berdi: {who}",
        "ru": "👤 Сигнал дал: {who}",
        "en": "👤 Signal by: {who}",
    },
    "sig.accepted": {
        "uz": "✅ Signal <code>#{sid}</code> qabul qilindi.",
        "ru": "✅ Сигнал <code>#{sid}</code> принят.",
        "en": "✅ Signal <code>#{sid}</code> accepted.",
    },

    # --- Ko'rik (preview) ---
    "prev.checking": {
        "uz": "🔎 Juftlikni tekshiryapman…",
        "ru": "🔎 Проверяю пару…",
        "en": "🔎 Checking the pair…",
    },
    "prev.not_found": {
        "uz": ("❌ <code>{sym}</code> topilmadi (kripto, forex yoki aksiya).\n"
               "Nomni tekshiring — masalan <code>BTCUSDT</code>, <code>btc</code>, "
               "<code>EURUSD</code>, <code>TSLA</code>."),
        "ru": ("❌ <code>{sym}</code> не найден (крипто, форекс или акции).\n"
               "Проверьте название — например <code>BTCUSDT</code>, <code>btc</code>, "
               "<code>EURUSD</code>, <code>TSLA</code>."),
        "en": ("❌ <code>{sym}</code> not found (crypto, forex or stocks).\n"
               "Check the name — e.g. <code>BTCUSDT</code>, <code>btc</code>, "
               "<code>EURUSD</code>, <code>TSLA</code>."),
    },
    "prev.warn_short_spot": {
        "uz": "⚠️ SPOT rejimida SHORT savdo qilinmaydi — statistikaga kirmaydi.",
        "ru": "⚠️ В режиме SPOT шорт не торгуется — в статистику не войдёт.",
        "en": "⚠️ SHORT is not traded in SPOT mode — it will not count in the stats.",
    },
    "prev.warn_market": {
        "uz": "🎯 Oddiy rejim — tasdiqlansa signal darhol \"ochiq\" deb belgilanadi.",
        "ru": "🎯 Обычный режим — после подтверждения сигнал сразу станет «открытым».",
        "en": "🎯 Market mode — once confirmed the signal is marked \"open\" right away.",
    },
    "prev.warn_limit_tpsl": {
        "uz": "📐 Limit to'lganda TP/SL kiritishingiz so'raladi.",
        "ru": "📐 После исполнения лимита попросим ввести TP/SL.",
        "en": "📐 You will be asked for TP/SL once the limit fills.",
    },
    "prev.cur_price": {
        "uz": "Joriy narx: <b>{p}</b> (entrydan {d:+.2f}%)",
        "ru": "Текущая цена: <b>{p}</b> ({d:+.2f}% от входа)",
        "en": "Current price: <b>{p}</b> ({d:+.2f}% from entry)",
    },
    "prev.pic_q": {
        "uz": "<b>Rasm qanday bo'lsin?</b>",
        "ru": "<b>Какую картинку поставить?</b>",
        "en": "<b>Which image should be used?</b>",
    },
    "prev.btn_own_pic": {
        "uz": "🖼 Yuborgan rasmim bilan",
        "ru": "🖼 С моей картинкой",
        "en": "🖼 Use my image",
    },
    "prev.btn_upload_pic": {
        "uz": "🖼 Rasm yuklash", "ru": "🖼 Загрузить картинку", "en": "🖼 Upload an image",
    },
    "prev.btn_bot_chart": {
        "uz": "📈 Bot grafikni aniqlasin",
        "ru": "📈 Пусть бот построит график",
        "en": "📈 Let the bot draw the chart",
    },
    "prev.btn_no_pic": {
        "uz": "📝 Rasmsiz davom etish",
        "ru": "📝 Продолжить без картинки",
        "en": "📝 Continue without an image",
    },
    "prev.btn_edit": {
        "uz": "✏️ Tahrirlash", "ru": "✏️ Изменить", "en": "✏️ Edit",
    },
    "prev.btn_cancel": {
        "uz": "🗑 Bekor", "ru": "🗑 Отмена", "en": "🗑 Cancel",
    },
    "prev.confirm_note": {
        "uz": "✅ Tasdiqlasangiz guruhga shu ko'rinishda yuboriladi.",
        "ru": "✅ После подтверждения в группу уйдёт именно в таком виде.",
        "en": "✅ Once confirmed, it goes to the group exactly like this.",
    },
    "prev.btn_confirm": {
        "uz": "✅ Tasdiqlash va yuborish",
        "ru": "✅ Подтвердить и отправить",
        "en": "✅ Confirm and send",
    },

    # --- Darajalarni tekshirish xatolari (parsing.validate) ---
    "err.positive": {
        "uz": "Narxlar musbat bo'lishi kerak.",
        "ru": "Цены должны быть положительными.",
        "en": "Prices must be positive.",
    },
    "err.sl_long": {
        "uz": "LONG uchun SL ({sl}) entry ({e}) dan past bo'lishi kerak.",
        "ru": "Для LONG стоп ({sl}) должен быть ниже входа ({e}).",
        "en": "For LONG the SL ({sl}) must be below the entry ({e}).",
    },
    "err.tp_long": {
        "uz": "LONG uchun barcha TP entry ({e}) dan yuqori bo'lishi kerak.",
        "ru": "Для LONG все TP должны быть выше входа ({e}).",
        "en": "For LONG every TP must be above the entry ({e}).",
    },
    "err.sl_short": {
        "uz": "SHORT uchun SL ({sl}) entry ({e}) dan yuqori bo'lishi kerak.",
        "ru": "Для SHORT стоп ({sl}) должен быть выше входа ({e}).",
        "en": "For SHORT the SL ({sl}) must be above the entry ({e}).",
    },
    "err.tp_short": {
        "uz": "SHORT uchun barcha TP entry ({e}) dan past bo'lishi kerak.",
        "ru": "Для SHORT все TP должны быть ниже входа ({e}).",
        "en": "For SHORT every TP must be below the entry ({e}).",
    },

    # --- Boshqaruv ekrani (ochiq signal) ---
    "man.entry": {"uz": "Kirish", "ru": "Вход", "en": "Entry"},
    # --- Qo'shimcha kirish / o'rtachalash (190) ---
    "man.entry_avg": {"uz": "O'rtacha kirish", "ru": "Средний вход", "en": "Average entry"},
    "man.entry_first": {"uz": "Birinchi kirish: {p}", "ru": "Первый вход: {p}", "en": "First entry: {p}"},
    "size.usage": {"uz": "Foydalanish: <code>/hajm 979 20000</code> — signal raqami va pozitsiya summasi.",
                   "ru": "Использование: <code>/size 979 20000</code> — номер сигнала и сумма позиции.",
                   "en": "Usage: <code>/size 979 20000</code> — signal number and position size."},
    "size.has": {"uz": "Bu signalda summa allaqachon kiritilgan: <b>{amt:,.2f}$</b>.",
                 "ru": "У этого сигнала сумма уже указана: <b>{amt:,.2f}$</b>.",
                 "en": "This signal already has a size: <b>{amt:,.2f}$</b>."},
    "size.bad_status": {"uz": "Bekor qilingan signalga summa kiritib bo'lmaydi.",
                        "ru": "Для отменённого сигнала сумму указать нельзя.",
                        "en": "A cancelled signal can't have a size."},
    "size.no_dep": {"uz": "Avval depozitni kiriting (💰 Depozit).",
                    "ru": "Сначала укажите депозит (💰 Депозит).",
                    "en": "Set your deposit first (💰 Deposit)."},
    "size.over": {"uz": "Summa depozitdan katta bo'lishi mumkin emas (<b>{dep:,.2f}$</b>).",
                  "ru": "Сумма не может превышать депозит (<b>{dep:,.2f}$</b>).",
                  "en": "Size can't exceed the deposit (<b>{dep:,.2f}$</b>)."},
    "size.saved": {"uz": "✅ #{sid} {sym}: summa <b>{amt:,.2f}$</b> saqlandi.\nDepozit: <b>{dep:,.2f}$</b>",
                   "ru": "✅ #{sid} {sym}: сумма <b>{amt:,.2f}$</b> сохранена.\nДепозит: <b>{dep:,.2f}$</b>",
                   "en": "✅ #{sid} {sym}: size <b>{amt:,.2f}$</b> saved.\nDeposit: <b>{dep:,.2f}$</b>"},
    "menu.settings": {"uz": "⚙️ Sozlamalar", "ru": "⚙️ Настройки", "en": "⚙️ Settings"},
    "menu.settings_h": {"uz": "⚙️ Sozlamalar", "ru": "⚙️ Настройки", "en": "⚙️ Settings"},
    "menu.app": {"uz": "📱 Ilovani ochish", "ru": "📱 Открыть приложение", "en": "📱 Open app"},
    "app.ns_ok": {"uz": "✅ #{sid} {sym} signali berildi", "ru": "✅ Сигнал #{sid} {sym} создан",
                  "en": "✅ Signal #{sid} {sym} created"},
    "app.ns_sym": {"uz": "Juftlikni yozing (masalan BTC)", "ru": "Укажите пару (например BTC)",
                   "en": "Enter a pair (e.g. BTC)"},
    "app.ns_nosym": {"uz": "{s} birjada topilmadi", "ru": "{s} не найдена на бирже",
                     "en": "{s} not found on the exchange"},
    "app.ns_lev": {"uz": "Leverajni tanlang", "ru": "Выберите плечо", "en": "Choose leverage"},
    "app.ns_tp_nosl": {"uz": "TP qo'yilsa, SL ham kerak (yoki ikkalasini ham bo'sh qoldiring)", "ru": "Если указан TP, нужен и SL (или оставьте оба пустыми)", "en": "A TP needs an SL too (or leave both empty)"},
    "app.ns_entry": {"uz": "Kirish narxini yozing", "ru": "Укажите цену входа", "en": "Enter the entry price"},
    "app.dep_ok": {"uz": "✅ Spot depozit: {v:,.2f}$", "ru": "✅ Спот депозит: {v:,.2f}$",
                   "en": "✅ Spot deposit: {v:,.2f}$"},
    "app.tpsl_ok": {"uz": "✅ TP/SL qo'yildi", "ru": "✅ TP/SL установлены", "en": "✅ TP/SL placed"},
    "app.limx_ok": {"uz": "Qo'shimcha limitlar bekor qilindi", "ru": "Доп. лимиты отменены",
                    "en": "Extra limits cancelled"},
    "app.size_over": {"uz": "Bo'sh depozit: {free:,.2f}$ — summa undan oshmasin",
                      "ru": "Свободно: {free:,.2f}$ — сумма не должна превышать",
                      "en": "Free deposit: {free:,.2f}$ — size can't exceed it"},
    "app.be_ok": {"uz": "✅ Stop kirish narxiga ko'chirildi", "ru": "✅ Стоп перенесён в безубыток",
                  "en": "✅ Stop moved to breakeven"},
    "app.partial_ok": {"uz": "✂️ {pct}% yopildi @ {p}", "ru": "✂️ Закрыто {pct}% @ {p}",
                       "en": "✂️ Closed {pct}% @ {p}"},
    "man.btn_size": {"uz": "💰 Hajmni kiritish", "ru": "💰 Указать сумму", "en": "💰 Set position size"},
    "man.btn_add": {"uz": "➕ Qo'shib olish", "ru": "➕ Докупить", "en": "➕ Add to position"},
    "man.btn_addlim": {"uz": "📌 Qo'shimcha limit", "ru": "📌 Доп. лимит", "en": "📌 Add limit"},
    "man.adds_pending": {"uz": "📌 Kutilayotgan qo'shimcha limitlar: {lst}",
                         "ru": "📌 Ожидающие доп. лимиты: {lst}",
                         "en": "📌 Pending add limits: {lst}"},
    "man.btn_addlim_x": {"uz": "❌ Qo'shimcha limitlarni bekor qilish", "ru": "❌ Отменить доп. лимиты",
                         "en": "❌ Cancel add limits"},
    "man.btn_add_custom": {"uz": "✍️ O'zim yozaman", "ru": "✍️ Ввести вручную", "en": "✍️ Type it"},
    "man.add_size_usd": {
        "uz": "Hajmni tanlang (boshlang'ich pozitsiya: {u0:,.0f}$, bo'sh depozit: {free:,.2f}$):",
        "ru": "Выберите объём (начальная позиция: {u0:,.0f}$, свободно: {free:,.2f}$):",
        "en": "Choose the size (initial position: {u0:,.0f}$, free deposit: {free:,.2f}$):",
    },
    "man.add_size_x": {
        "uz": "Hajmni tanlang — boshlang'ich pozitsiyaga nisbatan (1x = xuddi shuncha):",
        "ru": "Выберите объём — относительно начальной позиции (1x = столько же):",
        "en": "Choose the size — relative to the initial position (1x = the same):",
    },
    "man.add_not_allowed": {
        "uz": "Qo'shimcha kirish faqat to'liq ochiq pozitsiyaga mumkin (TP/SL qo'yilgan, hech qismi yopilmagan).",
        "ru": "Докупить можно только в полностью открытую позицию (TP/SL заданы, ничего не закрыто).",
        "en": "You can only add to a fully open position (TP/SL set, nothing closed yet).",
    },
    "man.add_money_owner": {
        "uz": "Bu pozitsiya depozitdan — qo'shimcha kirishni faqat guruh egasi qila oladi.",
        "ru": "Эта позиция из депозита — докупать может только владелец группы.",
        "en": "This position uses the deposit — only the group owner can add to it.",
    },
    "man.add_no_price": {"uz": "Joriy narx olinmadi, birozdan keyin urinib ko'ring.",
                         "ru": "Не удалось получить цену, попробуйте чуть позже.",
                         "en": "Couldn't get the price, try again shortly."},
    "man.add_head": {
        "uz": ("➕ <b>#{sid} {sym}</b> — hozirgi narxda qo'shib olish\n"
               "Joriy narx: <b>{p}</b>\nHozirgi kirish: <b>{avg}</b> ({pnl:+.2f}%)"),
        "ru": ("➕ <b>#{sid} {sym}</b> — докупить по текущей цене\n"
               "Текущая цена: <b>{p}</b>\nТекущий вход: <b>{avg}</b> ({pnl:+.2f}%)"),
        "en": ("➕ <b>#{sid} {sym}</b> — add at the current price\n"
               "Current price: <b>{p}</b>\nCurrent entry: <b>{avg}</b> ({pnl:+.2f}%)"),
    },
    "man.add_over": {"uz": "Bo'sh depozitdan oshib ketdi. Bo'sh: {free:,.2f}$",
                     "ru": "Больше свободного депозита. Свободно: {free:,.2f}$",
                     "en": "More than the free deposit. Free: {free:,.2f}$"},
    "man.add_past_sl": {"uz": "Narx stopdan o'tib ketgan — qo'shimcha kirish qilib bo'lmaydi.",
                        "ru": "Цена за стопом — докупить нельзя.",
                        "en": "The price is beyond the stop — can't add."},
    "man.add_done": {
        "uz": "✅ {p} narxda qo'shildi. O'rtacha kirish endi: <b>{avg}</b>",
        "ru": "✅ Докуплено по {p}. Средний вход теперь: <b>{avg}</b>",
        "en": "✅ Added at {p}. Average entry is now: <b>{avg}</b>",
    },
    "man.add_tourney": {"uz": "🏆 Turnir summasi ham +{amt:,.2f}$ oshirildi.",
                        "ru": "🏆 Турнирная сумма тоже увеличена на {amt:,.2f}$.",
                        "en": "🏆 The tournament amount was also increased by {amt:,.2f}$."},
    "man.ask_addlim_long": {
        "uz": ("📌 <b>#{sid} {sym}</b> — qo'shimcha buy limit\nJoriy narx: {p} · stop: {sl}\n\n"
               "Limit narx(lar)ini yozing — joriy narxdan <b>past</b>, stopdan <b>yuqori</b>. "
               "Bir nechta bo'lsa bo'sh joy bilan (ko'pi bilan 5), masalan: <code>62000 61000</code>"),
        "ru": ("📌 <b>#{sid} {sym}</b> — доп. лимит на покупку\nТекущая цена: {p} · стоп: {sl}\n\n"
               "Напишите цену(ы) — <b>ниже</b> текущей и <b>выше</b> стопа. "
               "Несколько — через пробел (до 5), например: <code>62000 61000</code>"),
        "en": ("📌 <b>#{sid} {sym}</b> — extra buy limit\nCurrent price: {p} · stop: {sl}\n\n"
               "Send the price(s) — <b>below</b> the current price and <b>above</b> the stop. "
               "Several — separated by spaces (up to 5), e.g. <code>62000 61000</code>"),
    },
    "man.ask_addlim_short": {
        "uz": ("📌 <b>#{sid} {sym}</b> — qo'shimcha sell limit\nJoriy narx: {p} · stop: {sl}\n\n"
               "Limit narx(lar)ini yozing — joriy narxdan <b>yuqori</b>, stopdan <b>past</b>. "
               "Bir nechta bo'lsa bo'sh joy bilan (ko'pi bilan 5), masalan: <code>65000 66000</code>"),
        "ru": ("📌 <b>#{sid} {sym}</b> — доп. лимит на продажу\nТекущая цена: {p} · стоп: {sl}\n\n"
               "Напишите цену(ы) — <b>выше</b> текущей и <b>ниже</b> стопа. "
               "Несколько — через пробел (до 5), например: <code>65000 66000</code>"),
        "en": ("📌 <b>#{sid} {sym}</b> — extra sell limit\nCurrent price: {p} · stop: {sl}\n\n"
               "Send the price(s) — <b>above</b> the current price and <b>below</b> the stop. "
               "Several — separated by spaces (up to 5), e.g. <code>65000 66000</code>"),
    },
    "man.addlim_bad": {
        "uz": "Tushunmadim. Narx(lar)ni bo'sh joy bilan yozing (ko'pi bilan 5), masalan: <code>62000 61000</code>",
        "ru": "Не понял. Напишите цену(ы) через пробел (до 5), например: <code>62000 61000</code>",
        "en": "Didn't get it. Send price(s) separated by spaces (up to 5), e.g. <code>62000 61000</code>",
    },
    "man.addlim_range_long": {
        "uz": "❌ {bad} — mos emas: limit joriy narxdan ({p}) past va stopdan ({sl}) yuqori bo'lishi kerak. Qayta yozing:",
        "ru": "❌ {bad} — не подходит: лимит должен быть ниже текущей цены ({p}) и выше стопа ({sl}). Напишите снова:",
        "en": "❌ {bad} — doesn't fit: the limit must be below the current price ({p}) and above the stop ({sl}). Try again:",
    },
    "man.addlim_range_short": {
        "uz": "❌ {bad} — mos emas: limit joriy narxdan ({p}) yuqori va stopdan ({sl}) past bo'lishi kerak. Qayta yozing:",
        "ru": "❌ {bad} — не подходит: лимит должен быть выше текущей цены ({p}) и ниже стопа ({sl}). Напишите снова:",
        "en": "❌ {bad} — doesn't fit: the limit must be above the current price ({p}) and below the stop ({sl}). Try again:",
    },
    "man.addlim_size": {"uz": "📌 Limitlar: {lst}\nHar biri uchun hajm:",
                        "ru": "📌 Лимиты: {lst}\nОбъём для каждого:",
                        "en": "📌 Limits: {lst}\nSize for each:"},
    "man.addlim_done": {
        "uz": "✅ Qo'shimcha limitlar qo'yildi: {lst}. To'lganda o'rtacha kirish avtomatik qayta hisoblanadi.",
        "ru": "✅ Доп. лимиты выставлены: {lst}. При исполнении средний вход пересчитается автоматически.",
        "en": "✅ Add limits placed: {lst}. When they fill, the average entry is recalculated automatically.",
    },
    "man.ask_add_usd": {"uz": "Summani $ da yozing (masalan <code>100</code>):",
                        "ru": "Напишите сумму в $ (например <code>100</code>):",
                        "en": "Send the amount in $ (e.g. <code>100</code>):"},
    "man.ask_add_x": {"uz": "Boshlang'ich pozitsiyaga nisbatan yozing (masalan <code>1.5</code>):",
                      "ru": "Напишите относительно начальной позиции (например <code>1.5</code>):",
                      "en": "Send it relative to the initial position (e.g. <code>1.5</code>):"},
    "ev.add_mkt": {
        "uz": "➕ <b>#{sid} {sym}</b> — qo'shimcha kirish {p} · o'rtacha kirish endi <b>{avg}</b>",
        "ru": "➕ <b>#{sid} {sym}</b> — докупка по {p} · средний вход теперь <b>{avg}</b>",
        "en": "➕ <b>#{sid} {sym}</b> — added at {p} · average entry is now <b>{avg}</b>",
    },
    "ev.add_lim": {"uz": "📌 <b>#{sid} {sym}</b> — qo'shimcha limitlar: {lst}",
                   "ru": "📌 <b>#{sid} {sym}</b> — доп. лимиты: {lst}",
                   "en": "📌 <b>#{sid} {sym}</b> — add limits: {lst}"},
    "ev.add_fill": {
        "uz": "✅ <b>#{sid} {sym}</b> — qo'shimcha limit {p} to'ldi · o'rtacha kirish endi <b>{avg}</b>",
        "ru": "✅ <b>#{sid} {sym}</b> — доп. лимит {p} исполнен · средний вход теперь <b>{avg}</b>",
        "en": "✅ <b>#{sid} {sym}</b> — add limit {p} filled · average entry is now <b>{avg}</b>",
    },
    "ev.add_lim_mv": {"uz": "↕️ <b>#{sid} {sym}</b> — qo'shimcha limit {a} → {b}",
                      "ru": "↕️ <b>#{sid} {sym}</b> — доп. лимит {a} → {b}",
                      "en": "↕️ <b>#{sid} {sym}</b> — add limit {a} → {b}"},
    "app.limmv_ok": {"uz": "Limit ko'chirildi: {a} → {b}", "ru": "Лимит перенесён: {a} → {b}", "en": "Limit moved: {a} → {b}"},
    "ev.add_lim_x": {"uz": "❌ <b>#{sid} {sym}</b> — qo'shimcha limitlar bekor qilindi",
                     "ru": "❌ <b>#{sid} {sym}</b> — доп. лимиты отменены",
                     "en": "❌ <b>#{sid} {sym}</b> — add limits cancelled"},
    "man.stop": {"uz": "Stop", "ru": "Стоп", "en": "Stop"},
    "man.targets": {"uz": "Maqsadlar", "ru": "Цели", "en": "Targets"},
    "man.closed_share": {
        "uz": "Yopilgan ulush: <b>{pct:.0f}%</b> (to'plangan {run:+.2f}%)",
        "ru": "Закрытая доля: <b>{pct:.0f}%</b> (накоплено {run:+.2f}%)",
        "en": "Closed share: <b>{pct:.0f}%</b> (accrued {run:+.2f}%)",
    },
    "man.live": {
        "uz": "Joriy narx: <b>{p}</b> → <b>{live:+.2f}%</b>",
        "ru": "Текущая цена: <b>{p}</b> → <b>{live:+.2f}%</b>",
        "en": "Current price: <b>{p}</b> → <b>{live:+.2f}%</b>",
    },
    # `alloc_amount` belgilangan bo'lsa (170-band — bo'sh depozitdan
    # oshmaydigan hajm) qatorga pul ko'rinishi ham qo'shiladi. `man.live`
    # o'zgarmadi — hajm belgilanmagan signalda hamon foizsiz ko'rinadi.
    "man.live_money": {
        "uz": "Joriy narx: <b>{p}</b> → <b>{live:+.2f}%</b> (<b>{m:+,.2f}</b>)",
        "ru": "Текущая цена: <b>{p}</b> → <b>{live:+.2f}%</b> (<b>{m:+,.2f}</b>)",
        "en": "Current price: <b>{p}</b> → <b>{live:+.2f}%</b> (<b>{m:+,.2f}</b>)",
    },
    # "Nechpulga kirilgani" — boshqaruv ekraniga har doim, narx
    # olinmagan holatda ham chiqadi (narxga bog'liq emas).
    "man.invested": {
        "uz": "Kiritilgan: <b>{amt:,.2f}</b>",
        "ru": "Вложено: <b>{amt:,.2f}</b>",
        "en": "Invested: <b>{amt:,.2f}</b>",
    },
    "man.no_price": {
        "uz": "<i>Joriy narx olinmadi</i>",
        "ru": "<i>Текущая цена недоступна</i>",
        "en": "<i>Current price unavailable</i>",
    },
    "man.no_tpsl": {
        "uz": "<i>TP/SL hali kiritilmagan.</i>",
        "ru": "<i>TP/SL ещё не заданы.</i>",
        "en": "<i>TP/SL not set yet.</i>",
    },
    "man.btn_tpsl": {
        "uz": "📐 TP/SL kiriting", "ru": "📐 Задать TP/SL", "en": "📐 Set TP/SL",
    },
    "man.btn_entry": {"uz": "✏️ Entry", "ru": "✏️ Вход", "en": "✏️ Entry"},
    "man.btn_cancel": {
        "uz": "❌ Bekor qilish", "ru": "❌ Отменить", "en": "❌ Cancel",
    },
    "man.btn_close": {
        "uz": "🔒 To'liq yopish", "ru": "🔒 Закрыть полностью", "en": "🔒 Close fully",
    },
    "man.btn_be": {
        "uz": "🛡 Stop → breakeven{be}", "ru": "🛡 Стоп → безубыток{be}",
        "en": "🛡 Stop → breakeven{be}",
    },
    "man.btn_sl": {"uz": "✏️ Stop", "ru": "✏️ Стоп", "en": "✏️ Stop"},
    "man.btn_tp": {
        "uz": "🎯 Maqsadlarni o'zgartirish", "ru": "🎯 Изменить цели",
        "en": "🎯 Change targets",
    },
    "man.gone": {
        "uz": "Bu signal allaqachon yopilgan yoki topilmadi.",
        "ru": "Этот сигнал уже закрыт или не найден.",
        "en": "This signal is already closed or was not found.",
    },
    "man.no_right": {
        "uz": "Ruxsat yo'q.", "ru": "Нет доступа.", "en": "No permission.",
    },
    "man.be_already": {
        "uz": "Stop allaqachon breakeven'da.",
        "ru": "Стоп уже в безубытке.",
        "en": "The stop is already at breakeven.",
    },
    "man.be_breached": {
        "uz": ("Joriy narx ({p}) kirish narxidan {dir} — breakeven'ga ko'chirish "
               "signalni DARHOL yopadi. Shuni xohlasangiz \"To'liq yopish\"ni bosing."),
        "ru": ("Текущая цена ({p}) {dir} цены входа — перенос в безубыток ЗАКРОЕТ "
               "сигнал СРАЗУ. Если вы этого хотите, нажмите «Закрыть полностью»."),
        "en": ("The current price ({p}) is {dir} the entry — moving to breakeven "
               "will close the signal IMMEDIATELY. If that is what you want, press "
               "\"Close fully\"."),
    },
    "man.dir_below": {"uz": "past", "ru": "ниже", "en": "below"},
    "man.dir_above": {"uz": "baland", "ru": "выше", "en": "above"},
    "man.ask_sl": {
        "uz": ("✏️ #{sid} {sym} uchun <b>yangi stop</b> narxini yozing.\n"
               "Hozirgi: <code>{cur}</code>\n\nBekor qilish uchun /bekor"),
        "ru": ("✏️ Введите <b>новый стоп</b> для #{sid} {sym}.\n"
               "Сейчас: <code>{cur}</code>\n\nДля отмены — /bekor"),
        "en": ("✏️ Send the <b>new stop</b> price for #{sid} {sym}.\n"
               "Current: <code>{cur}</code>\n\nSend /bekor to cancel"),
    },
    "man.ask_entry": {
        "uz": ("✏️ #{sid} {sym} uchun <b>yangi entry (limit)</b> narxini yozing.\n"
               "Hozirgi: <code>{cur}</code>\n\nBekor qilish uchun /bekor"),
        "ru": ("✏️ Введите <b>новую цену входа (лимит)</b> для #{sid} {sym}.\n"
               "Сейчас: <code>{cur}</code>\n\nДля отмены — /bekor"),
        "en": ("✏️ Send the <b>new entry (limit)</b> price for #{sid} {sym}.\n"
               "Current: <code>{cur}</code>\n\nSend /bekor to cancel"),
    },
    "man.ask_tps": {
        "uz": ("🎯 #{sid} {sym} uchun <b>yangi maqsadlar</b>ni yozing (bo'sh joy "
               "bilan ajrating).\nHozirgi: <code>{cur}</code>\n\n"
               "Bekor qilish uchun /bekor"),
        "ru": ("🎯 Введите <b>новые цели</b> для #{sid} {sym} (через пробел).\n"
               "Сейчас: <code>{cur}</code>\n\nДля отмены — /bekor"),
        "en": ("🎯 Send the <b>new targets</b> for #{sid} {sym} (space separated).\n"
               "Current: <code>{cur}</code>\n\nSend /bekor to cancel"),
    },
    "man.entry_pending_only": {
        "uz": "Entry faqat hali tegmagan (PENDING) signalda o'zgartiriladi.",
        "ru": "Вход меняется только у сигнала, который ещё не исполнен (PENDING).",
        "en": "The entry can only be changed while the signal is still PENDING.",
    },
    "man.partial_failed": {
        "uz": "Yopib bo'lmadi (narx olinmadi yoki qism qolmagan).",
        "ru": "Не удалось закрыть (нет цены или не осталось доли).",
        "en": "Could not close (no price, or no share left).",
    },
    "man.closed_full": {
        "uz": "{icon} #{sid} {sym} to'liq yopildi: <b>{pnl:+.2f}%</b>{rtxt}",
        "ru": "{icon} #{sid} {sym} закрыт полностью: <b>{pnl:+.2f}%</b>{rtxt}",
        "en": "{icon} #{sid} {sym} fully closed: <b>{pnl:+.2f}%</b>{rtxt}",
    },
    "man.sig_closed": {
        "uz": "Signal allaqachon yopilgan.",
        "ru": "Сигнал уже закрыт.",
        "en": "The signal is already closed.",
    },
    "man.bad_number": {
        "uz": "Noto'g'ri raqam. Qayta kiriting yoki /bekor.",
        "ru": "Неверное число. Введите снова или /bekor.",
        "en": "Invalid number. Try again or /bekor.",
    },
    "man.bad_format": {
        "uz": "Noto'g'ri format. Qayta kiriting yoki /bekor.",
        "ru": "Неверный формат. Введите снова или /bekor.",
        "en": "Invalid format. Try again or /bekor.",
    },
    "man.sl_breached": {
        "uz": ("⚠️ Joriy narx (<code>{p}</code>) bu stopdan {dir} — signal KEYINGI "
               "tekshiruvda DARHOL yopiladi (stop allaqachon tegilgan hisoblanadi). "
               "Shuni xohlasangiz \"🔒 To'liq yopish\" tugmasidan foydalaning, "
               "aks holda boshqa narx kiriting yoki /bekor."),
        "ru": ("⚠️ Текущая цена (<code>{p}</code>) {dir} этого стопа — сигнал будет "
               "закрыт СРАЗУ на следующей проверке (стоп считается уже задетым). "
               "Если вы этого хотите, нажмите «🔒 Закрыть полностью», иначе введите "
               "другую цену или /bekor."),
        "en": ("⚠️ The current price (<code>{p}</code>) is {dir} this stop — the signal "
               "will be closed IMMEDIATELY on the next check (the stop counts as already "
               "hit). If that is what you want, use \"🔒 Close fully\"; otherwise send "
               "another price or /bekor."),
    },
    "man.dir_below_caps": {"uz": "PAST", "ru": "НИЖЕ", "en": "BELOW"},
    "man.dir_above_caps": {"uz": "BALAND", "ru": "ВЫШЕ", "en": "ABOVE"},
    "man.stop_set": {
        "uz": "✅ Stop <b>{p}</b> ga o'rnatildi.",
        "ru": "✅ Стоп установлен на <b>{p}</b>.",
        "en": "✅ Stop set to <b>{p}</b>.",
    },
    "man.entry_set": {
        "uz": "✅ Entry <b>{p}</b> ga o'rnatildi.",
        "ru": "✅ Вход установлен на <b>{p}</b>.",
        "en": "✅ Entry set to <b>{p}</b>.",
    },
    "man.tps_set": {
        "uz": "✅ Maqsadlar: <b>{tps}</b>",
        "ru": "✅ Цели: <b>{tps}</b>",
        "en": "✅ Targets: <b>{tps}</b>",
    },
    "man.tps_too_few": {
        "uz": ("Kamida {n} ta maqsad kerak — {n} tasi allaqachon bajarilgan. "
               "Qayta kiriting yoki /bekor."),
        "ru": ("Нужно минимум {n} целей — {n} уже исполнено. Введите снова или /bekor."),
        "en": ("At least {n} targets are required — {n} are already filled. "
               "Try again or /bekor."),
    },
    "man.entry_locked": {
        "uz": "Signal allaqachon bajarilgan yoki yopilgan — entry endi o'zgarmaydi.",
        "ru": "Сигнал уже исполнен или закрыт — вход больше не меняется.",
        "en": "The signal is already filled or closed — the entry can no longer change.",
    },
    "man.entry_far": {
        "uz": "Bu narx eski entrydan juda uzoq. Tekshiring yoki /bekor.",
        "ru": "Эта цена слишком далека от прежнего входа. Проверьте или /bekor.",
        "en": "This price is too far from the previous entry. Check it or /bekor.",
    },
    "man.entry_conflict": {
        "uz": "❌ {err}\nMavjud stop/maqsadlar bilan mos kelmayapti. Boshqa narx kiriting yoki /bekor.",
        "ru": "❌ {err}\nНе согласуется с текущим стопом/целями. Введите другую цену или /bekor.",
        "en": "❌ {err}\nDoes not fit the current stop/targets. Send another price or /bekor.",
    },

    # --- Birinchi TP/SL joylashtirish ---
    "tpsl.prompt": {
        "uz": ("📐 <b>#{sid} {sym}</b> — TP va SL kiriting:\n"
               "<code>tp 67000 68500 sl 64000</code>\n"
               "yoki qisqa: <code>67000 68500 64000</code> (oxirgisi — stop)."),
        "ru": ("📐 <b>#{sid} {sym}</b> — введите TP и SL:\n"
               "<code>tp 67000 68500 sl 64000</code>\n"
               "или коротко: <code>67000 68500 64000</code> (последнее — стоп)."),
        "en": ("📐 <b>#{sid} {sym}</b> — send the TP and SL:\n"
               "<code>tp 67000 68500 sl 64000</code>\n"
               "or short: <code>67000 68500 64000</code> (the last one is the stop)."),
    },
    "tpsl.not_needed": {
        "uz": "Bu so'rov endi kerak emas.",
        "ru": "Этот запрос больше не нужен.",
        "en": "This request is no longer needed.",
    },
    "tpsl.unreadable": {
        "uz": ("O'qiy olmadim. Namuna: <code>tp 67000 68500 sl 64000</code>\n"
               "yoki qisqa: <code>67000 68500 64000</code> (oxirgisi — stop). "
               "Yoki /bekor yozing."),
        "ru": ("Не смог прочитать. Пример: <code>tp 67000 68500 sl 64000</code>\n"
               "или коротко: <code>67000 68500 64000</code> (последнее — стоп). "
               "Или напишите /bekor."),
        "en": ("Could not read that. Example: <code>tp 67000 68500 sl 64000</code>\n"
               "or short: <code>67000 68500 64000</code> (the last one is the stop). "
               "Or send /bekor."),
    },
    "tpsl.retry": {
        "uz": "❌ {err}\nQayta kiriting yoki /bekor.",
        "ru": "❌ {err}\nВведите снова или /bekor.",
        "en": "❌ {err}\nTry again or /bekor.",
    },
    "tpsl.placed": {
        "uz": "✅ TP/SL joylashtirildi.\n\n{body}",
        "ru": "✅ TP/SL установлены.\n\n{body}",
        "en": "✅ TP/SL placed.\n\n{body}",
    },

    # --- Qo'lda yopish ---
    "close.ask_pending": {
        "uz": "#{sid} {sym} hali entryga tegmagan. Bekor qilinsinmi?",
        "ru": "#{sid} {sym} ещё не дошёл до входа. Отменить?",
        "en": "#{sid} {sym} has not reached the entry yet. Cancel it?",
    },
    "close.ask_active": {
        "uz": "#{sid} {sym} joriy narxda yopilsinmi?{est}",
        "ru": "Закрыть #{sid} {sym} по текущей цене?{est}",
        "en": "Close #{sid} {sym} at the current price?{est}",
    },
    "close.btn_yes": {
        "uz": "✅ Ha, yopish", "ru": "✅ Да, закрыть", "en": "✅ Yes, close",
    },
    "close.btn_no": {"uz": "↩️ Yo'q", "ru": "↩️ Нет", "en": "↩️ No"},
    "close.not_found": {"uz": "Topilmadi.", "ru": "Не найдено.", "en": "Not found."},
    "close.failed": {
        "uz": "Yopib bo'lmadi (narx olinmadi yoki allaqachon yopilgan).",
        "ru": "Не удалось закрыть (нет цены или уже закрыт).",
        "en": "Could not close (no price, or already closed).",
    },
    "close.cancelled_sig": {
        "uz": "🗑 #{sid} {sym} bekor qilindi (entryga tegmagan edi).",
        "ru": "🗑 #{sid} {sym} отменён (вход не был достигнут).",
        "en": "🗑 #{sid} {sym} cancelled (the entry was never reached).",
    },
    "close.done": {
        "uz": "{icon} #{sid} {sym} qo'lda yopildi @ {p}\nYakuniy: {pnl:+.2f}%{rtxt}",
        "ru": "{icon} #{sid} {sym} закрыт вручную @ {p}\nИтог: {pnl:+.2f}%{rtxt}",
        "en": "{icon} #{sid} {sym} closed manually @ {p}\nFinal: {pnl:+.2f}%{rtxt}",
    },
    "close.kept": {
        "uz": "↩️ Bekor qilindi, signal ochiq qoldi.",
        "ru": "↩️ Отменено, сигнал остался открытым.",
        "en": "↩️ Cancelled — the signal stays open.",
    },
    "prev.price_moved": {
        "uz": ("❌ Narx yangilandi (<b>{p}</b>), lekin endi darajalar mantiqan to'g'ri "
               "kelmaydi: {err}\n✏️ Tahrirlash orqali qayta kiriting."),
        "ru": ("❌ Цена обновилась (<b>{p}</b>), и уровни больше не согласуются: {err}\n"
               "✏️ Измените их через «Изменить»."),
        "en": ("❌ The price refreshed (<b>{p}</b>) and the levels no longer line up: "
               "{err}\n✏️ Use Edit to enter them again."),
    },

    # --- Ko'rik tugmalaridan keyingi qadamlar ---
    "prev.expired": {
        "uz": "Bu so'rov eskirgan.", "ru": "Этот запрос устарел.",
        "en": "This request has expired.",
    },
    "prev.cancelled": {
        "uz": "🗑 Bekor qilindi.", "ru": "🗑 Отменено.", "en": "🗑 Cancelled.",
    },
    "prev.ask_tf": {
        "uz": "📈 Yopilgandagi natija grafigi qaysi taym freymda chizilsin?",
        "ru": "📈 В каком таймфрейме рисовать график итогового результата?",
        "en": "📈 Which timeframe should the closing result chart use?",
    },
    "prev.send_photo": {
        "uz": "🖼 Grafik rasmni yuboring.\nFikringizdan qaytsangiz /bekor yozing.",
        "ru": "🖼 Пришлите картинку графика.\nПередумали — напишите /bekor.",
        "en": "🖼 Send the chart image.\nChanged your mind — send /bekor.",
    },
    "prev.drawing": {
        "uz": "📈 {tf} grafigi chizilmoqda…",
        "ru": "📈 Рисую график {tf}…",
        "en": "📈 Drawing the {tf} chart…",
    },
    "prev.draw_failed": {
        "uz": "⚠️ Grafik chizilmadi (birja javob bermadi). Signal rasmsiz yuboriladi.",
        "ru": "⚠️ График не построен (биржа не ответила). Сигнал уйдёт без картинки.",
        "en": "⚠️ The chart could not be drawn (the exchange did not answer). "
              "The signal will be sent without an image.",
    },
    "prev.ask_edit": {
        "uz": ("✏️ To'g'ri darajalarni yuboring:\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>"),
        "ru": ("✏️ Пришлите правильные уровни:\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>"),
        "en": ("✏️ Send the correct levels:\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>"),
    },

    # --- Statistika ---
    "st.title_all": {
        "uz": "Umumiy statistika", "ru": "Общая статистика", "en": "Overall stats",
    },
    "st.title_year": {
        "uz": "{y}-yil natijalari", "ru": "Итоги {y} года", "en": "{y} results",
    },
    "st.no_closed": {
        "uz": "Hali yopilgan signal yo'q.",
        "ru": "Закрытых сигналов пока нет.",
        "en": "No closed signals yet.",
    },
    "st.signals": {
        "uz": "Signallar: <b>{n}</b>  ({w}✅ / {l}❌ / {b}⚪)",
        "ru": "Сигналов: <b>{n}</b>  ({w}✅ / {l}❌ / {b}⚪)",
        "en": "Signals: <b>{n}</b>  ({w}✅ / {l}❌ / {b}⚪)",
    },
    "st.winrate": {
        "uz": "Winrate: <b>{wr:.1f}%</b>", "ru": "Винрейт: <b>{wr:.1f}%</b>",
        "en": "Win rate: <b>{wr:.1f}%</b>",
    },
    "st.total_dep": {
        "uz": "Jami natija (depozitga nisbatan): <b>{p:+.2f}%</b>",
        "ru": "Общий результат (к депозиту): <b>{p:+.2f}%</b>",
        "en": "Total result (vs deposit): <b>{p:+.2f}%</b>",
    },
    "st.total_raw": {
        "uz": "Jami foiz (pozitsiya hajmisiz): <b>{p:+.2f}%</b>",
        "ru": "Общий процент (без размера позиции): <b>{p:+.2f}%</b>",
        "en": "Total percent (position size ignored): <b>{p:+.2f}%</b>",
    },
    "st.compound": {
        "uz": "Kompaund: <b>{p:+.2f}%</b>", "ru": "Сложный процент: <b>{p:+.2f}%</b>",
        "en": "Compounded: <b>{p:+.2f}%</b>",
    },
    "st.real_money": {
        "uz": "💰 Real natija: <b>{m:+,.2f}</b>",
        "ru": "💰 Реальный результат: <b>{m:+,.2f}</b>",
        "en": "💰 Real result: <b>{m:+,.2f}</b>",
    },
    "st.avg_r": {
        "uz": "O'rtacha R: <b>{avg:+.2f}R</b>   |   Jami: <b>{tot:+.1f}R</b>",
        "ru": "Средний R: <b>{avg:+.2f}R</b>   |   Всего: <b>{tot:+.1f}R</b>",
        "en": "Average R: <b>{avg:+.2f}R</b>   |   Total: <b>{tot:+.1f}R</b>",
    },
    "st.avg_win_loss": {
        "uz": "O'rt. foyda: {w:+.2f}%   |   O'rt. zarar: {l:+.2f}%",
        "ru": "Ср. прибыль: {w:+.2f}%   |   Ср. убыток: {l:+.2f}%",
        "en": "Avg win: {w:+.2f}%   |   Avg loss: {l:+.2f}%",
    },
    "st.profit_factor": {
        "uz": "Profit factor: <b>{pf:.2f}</b>", "ru": "Профит-фактор: <b>{pf:.2f}</b>",
        "en": "Profit factor: <b>{pf:.2f}</b>",
    },
    "st.open_head": {
        "uz": "<b>Jarayondagi pozitsiyalar</b>", "ru": "<b>Позиции в работе</b>",
        "en": "<b>Positions in progress</b>",
    },
    "st.open_pending": {
        "uz": "🕐 Kutilmoqda: <b>{n}</b> ta (hali limitga yetmagan)",
        "ru": "🕐 Ожидают: <b>{n}</b> (лимит ещё не достигнут)",
        "en": "🕐 Waiting: <b>{n}</b> (the limit has not been reached)",
    },
    "st.open_noprice": {
        "uz": "⏳ Jarayonda: <b>{n}</b> ta ochiq (narx olinmadi)",
        "ru": "⏳ В работе: <b>{n}</b> открытых (цена недоступна)",
        "en": "⏳ In progress: <b>{n}</b> open (price unavailable)",
    },
    "st.open_live": {
        "uz": "⏳ Jarayonda: <b>{n}</b> ta ochiq — joriy: <b>{p:+.2f}%</b>",
        "ru": "⏳ В работе: <b>{n}</b> открытых — текущий: <b>{p:+.2f}%</b>",
        "en": "⏳ In progress: <b>{n}</b> open — current: <b>{p:+.2f}%</b>",
    },
    "st.open_no_dep": {
        "uz": "⏳ Jarayonda: <b>{n}</b> ta ochiq (joriy foiz uchun /depozit belgilang)",
        "ru": "⏳ В работе: <b>{n}</b> открытых (для текущего процента задайте /depozit)",
        "en": "⏳ In progress: <b>{n}</b> open (set /depozit to see the running percent)",
    },
    "st.no_data": {
        "uz": "Ma'lumot yo'q.", "ru": "Нет данных.", "en": "No data.",
    },
    "st.monthly_head": {
        "uz": "<b>Oylik natijalar</b>", "ru": "<b>Результаты по месяцам</b>",
        "en": "<b>Monthly results</b>",
    },
    "st.col_month": {"uz": "Oy", "ru": "Мес", "en": "Mon"},
    "st.col_pct": {"uz": "Foiz", "ru": "Проц", "en": "Pct"},
    "st.symbols_head": {
        "uz": "<b>Juftliklar — {title}</b>", "ru": "<b>Пары — {title}</b>",
        "en": "<b>Pairs — {title}</b>",
    },
    "st.all_period": {
        "uz": "Barcha davr", "ru": "Весь период", "en": "All time",
    },
    "st.running": {
        "uz": "<i>{p:+.2f}% jarayonda</i>", "ru": "<i>{p:+.2f}% в работе</i>",
        "en": "<i>{p:+.2f}% running</i>",
    },
    "st.open_word": {
        "uz": "<i>ochiq</i>", "ru": "<i>открыт</i>", "en": "<i>open</i>",
    },
    # --- Hisobot grafiklari (equity) va PDF ---
    # Bular MATPLOTLIB rasmiga chiziladi, ya'ni HTML EMAS: hech qanday
    # <b> teg bo'lmasligi kerak, aks holda rasmda xom teg ko'rinadi.
    "rep.eq_title_dep": {
        "uz": "Equity — depozit balansi va har savdo hissasi",
        "ru": "Equity — баланс депозита и вклад каждой сделки",
        "en": "Equity — deposit balance and each trade's contribution",
    },
    "rep.eq_title_raw": {
        "uz": "Equity — balans va har savdo hissasi",
        "ru": "Equity — баланс и вклад каждой сделки",
        "en": "Equity — balance and each trade's contribution",
    },
    "rep.eq_sub": {
        "uz": "{n} signal   •   {period}   •   {chg}   •   maks. DD {dd:.1f}%",
        "ru": "{n} сигн.   •   {period}   •   {chg}   •   макс. DD {dd:.1f}%",
        "en": "{n} signals   •   {period}   •   {chg}   •   max DD {dd:.1f}%",
    },
    "rep.eq_y_dep": {
        "uz": "Depozit balansi", "ru": "Баланс депозита", "en": "Deposit balance",
    },
    "rep.eq_y_raw": {
        "uz": "Balans (boshlanish = 100)", "ru": "Баланс (старт = 100)",
        "en": "Balance (start = 100)",
    },
    "rep.eq_start": {"uz": "boshlang'ich", "ru": "начало", "en": "start"},
    "rep.eq_peak": {"uz": "cho'qqi", "ru": "пик", "en": "peak"},
    "rep.eq_bar_money": {
        "uz": "Har savdo (pul)", "ru": "Каждая сделка (деньги)",
        "en": "Each trade (money)",
    },
    "rep.eq_bar_pct": {
        "uz": "Har savdo (%)", "ru": "Каждая сделка (%)", "en": "Each trade (%)",
    },
    "rep.eq_x": {
        "uz": "Savdo tartibi (eskidan → yangiga)",
        "ru": "Порядок сделок (от старых к новым)",
        "en": "Trade order (oldest → newest)",
    },
    "rep.eq_leg_line": {
        "uz": "Kumulyativ balans", "ru": "Накопленный баланс",
        "en": "Cumulative balance",
    },
    "rep.eq_leg_win": {
        "uz": "Foydali savdo", "ru": "Прибыльная сделка", "en": "Winning trade",
    },
    "rep.eq_leg_loss": {
        "uz": "Zararli savdo", "ru": "Убыточная сделка", "en": "Losing trade",
    },

    "rep.pdf_signals": {"uz": "Signallar", "ru": "Сигналы", "en": "Signals"},
    "rep.pdf_winrate": {"uz": "Winrate", "ru": "Винрейт", "en": "Win rate"},
    "rep.pdf_win_loss": {
        "uz": "Foydali / Zararli", "ru": "Прибыльные / Убыточные",
        "en": "Wins / Losses",
    },
    "rep.pdf_total_dep": {
        "uz": "Jami natija (depozitdan)", "ru": "Общий результат (к депозиту)",
        "en": "Total result (vs deposit)",
    },
    "rep.pdf_total_raw": {
        "uz": "Jami foiz (hajmsiz)", "ru": "Общий процент (без размера)",
        "en": "Total percent (size ignored)",
    },
    "rep.pdf_compound": {
        "uz": "Kompaund", "ru": "Сложный процент", "en": "Compounded",
    },
    "rep.pdf_real": {
        "uz": "Real natija", "ru": "Реальный результат", "en": "Real result",
    },
    "rep.pdf_avg_r": {"uz": "O'rtacha R", "ru": "Средний R", "en": "Average R"},
    "rep.pdf_avg_wl": {
        "uz": "O'rt. foyda / zarar", "ru": "Ср. прибыль / убыток",
        "en": "Avg win / loss",
    },
    "rep.pdf_pf": {
        "uz": "Profit factor", "ru": "Профит-фактор", "en": "Profit factor",
    },
    "rep.pdf_eq_title": {
        "uz": "Balans o'zgarishi", "ru": "Изменение баланса",
        "en": "Balance over time",
    },
    "rep.pdf_x": {
        "uz": "Savdo tartibi", "ru": "Порядок сделок", "en": "Trade order",
    },
    "rep.pdf_y_dep": {"uz": "Balans", "ru": "Баланс", "en": "Balance"},
    "rep.pdf_syms": {
        "uz": "Juftliklar kesimi", "ru": "Разрез по парам", "en": "By pair",
    },
    "rep.pdf_months": {
        "uz": "Oylik natijalar", "ru": "Результаты по месяцам",
        "en": "Monthly results",
    },
    "rep.col_pair": {"uz": "Juftlik", "ru": "Пара", "en": "Pair"},
    "rep.col_n": {"uz": "N", "ru": "N", "en": "N"},
    "rep.col_wr": {"uz": "WR", "ru": "WR", "en": "WR"},
    "rep.col_pct": {"uz": "Foiz", "ru": "Проц", "en": "Pct"},
    "rep.col_month": {"uz": "Oy", "ru": "Месяц", "en": "Month"},
    # --- PDF: barcha pozitsiyalar (192) ---
    "rep.pdf_positions": {"uz": "Barcha pozitsiyalar — {n} ta", "ru": "Все позиции — {n}",
                          "en": "All positions — {n}"},
    "rep.pdf_pos_note": {
        "uz": "* — o'rtachalangan pozitsiya (kirish = o'rtacha narx). Vaqt: {tz}. Ochiq pozitsiyalar natijasi yopilganda yoziladi.",
        "ru": "* — усреднённая позиция (вход = средняя цена). Время: {tz}. Результат открытых позиций записывается при закрытии.",
        "en": "* — averaged position (entry = average price). Time: {tz}. Open positions get a result when closed.",
    },
    "rep.c_side": {"uz": "Yo'n", "ru": "Напр", "en": "Side"},
    "rep.c_open": {"uz": "Ochilgan", "ru": "Открыта", "en": "Opened"},
    "rep.c_close": {"uz": "Yopilgan", "ru": "Закрыта", "en": "Closed"},
    "rep.c_entry": {"uz": "Kirish", "ru": "Вход", "en": "Entry"},
    "rep.c_exit": {"uz": "Chiqish", "ru": "Выход", "en": "Exit"},
    "rep.c_stop": {"uz": "Stop", "ru": "Стоп", "en": "Stop"},
    "rep.c_status": {"uz": "Holat", "ru": "Статус", "en": "Status"},
    "rep.c_res": {"uz": "Natija", "ru": "Итог", "en": "Result"},
    "rep.c_amt": {"uz": "Summa$", "ru": "Сумма$", "en": "Size$"},
    "rep.c_profit": {"uz": "Foyda$", "ru": "Прибыль$", "en": "P/L$"},
    "rep.st_open": {"uz": "OCHIQ", "ru": "ОТКР", "en": "OPEN"},
    "rep.st_pending": {"uz": "LIMIT", "ru": "ЛИМИТ", "en": "LIMIT"},

    "st.tab_all": {"uz": "Barchasi", "ru": "Всё", "en": "All"},
    "st.tab_month": {"uz": "Oy", "ru": "Месяц", "en": "Month"},
    "st.tab_year": {"uz": "Yil", "ru": "Год", "en": "Year"},
    "st.btn_pdf": {
        "uz": "📄 PDF hisobot", "ru": "📄 PDF-отчёт", "en": "📄 PDF report",
    },
    "st.pdf_making": {
        "uz": "📄 Hisobot tayyorlanmoqda…", "ru": "📄 Готовлю отчёт…",
        "en": "📄 Preparing the report…",
    },
    "st.pdf_empty": {
        "uz": "Hali yopilgan signal yo'q — hisobot bo'sh bo'lardi.",
        "ru": "Закрытых сигналов пока нет — отчёт был бы пустым.",
        "en": "No closed signals yet — the report would be empty.",
    },

    # --- Ochiq signallar ro'yxati ---
    "op.none": {
        "uz": "Ochiq signal yo'q.", "ru": "Открытых сигналов нет.",
        "en": "No open signals.",
    },
    "op.head": {
        "uz": "<b>Ochiq signallar</b>", "ru": "<b>Открытые сигналы</b>",
        "en": "<b>Open signals</b>",
    },
    "op.btn_manage": {
        "uz": "⚙️ #{sid} {sym} — boshqarish",
        "ru": "⚙️ #{sid} {sym} — управление",
        "en": "⚙️ #{sid} {sym} — manage",
    },
    "eq.too_few": {
        "uz": "Grafik uchun kamida 2 ta yopilgan signal kerak.",
        "ru": "Для графика нужно минимум 2 закрытых сигнала.",
        "en": "The chart needs at least 2 closed signals.",
    },

    # --- Depozit ---
    "dep.unset": {
        "uz": "belgilanmagan", "ru": "не задан", "en": "not set",
    },
    # Bo'sh pul — depozit ekranida ham, hajm so'raladigan ekranda ham
    # BIR XIL so'z bilan yoziladi: ikkovi bitta narsani ko'rsatadi va
    # ikki xil atama chalkashtirardi.
    "dep.free_line": {
        "uz": "Bo'sh: <b>{free:,.2f}</b>",
        "ru": "Свободно: <b>{free:,.2f}</b>",
        "en": "Available: <b>{free:,.2f}</b>",
    },
    "dep.busy_line": {
        "uz": "Ochiq pozitsiyalarda: {busy:,.2f}",
        "ru": "В открытых позициях: {busy:,.2f}",
        "en": "In open positions: {busy:,.2f}",
    },
    "dep.current": {
        "uz": "Joriy depozit ({name}): <b>{v}</b>{extra}\n\nYangilash uchun: <code>/depozit 1000</code>",
        "ru": "Текущий депозит ({name}): <b>{v}</b>{extra}\n\nИзменить: <code>/depozit 1000</code>",
        "en": "Current deposit ({name}): <b>{v}</b>{extra}\n\nTo change it: <code>/depozit 1000</code>",
    },
    "menu.open_title": {
        "uz": "Bosh menyu:", "ru": "Главное меню:", "en": "Main menu:",
    },

    "dep.help": {
        "uz": ("Joriy depozit ({name}): <b>{v}</b>{extra}\n\n"
               "Yangilash uchun: <code>/depozit 1000</code>\n\n"
               "Depozit belgilansa, har bir yangi signal tasdiqlangach \"necha pul "
               "ishlatasiz\" deb so'raladi (ixtiyoriy) — shundan real (pulga bog'liq) "
               "foyda/zarar hisoblanadi."),
        "ru": ("Текущий депозит ({name}): <b>{v}</b>{extra}\n\n"
               "Изменить: <code>/depozit 1000</code>\n\n"
               "Если депозит задан, после подтверждения каждого сигнала бот спросит "
               "«сколько денег вы вкладываете» (по желанию) — из этого считается "
               "реальная прибыль/убыток в деньгах."),
        "en": ("Current deposit ({name}): <b>{v}</b>{extra}\n\n"
               "To change it: <code>/depozit 1000</code>\n\n"
               "With a deposit set, each confirmed signal asks how much money you "
               "are putting in (optional) — the real money profit/loss is computed "
               "from that."),
    },
    "dep.bad_amount": {
        "uz": "Noto'g'ri summa. Masalan: /depozit 1000",
        "ru": "Неверная сумма. Например: /depozit 1000",
        "en": "Invalid amount. For example: /depozit 1000",
    },
    "dep.updated": {
        "uz": "✅ Depozit yangilandi: <b>{v:,.2f}</b>",
        "ru": "✅ Депозит обновлён: <b>{v:,.2f}</b>",
        "en": "✅ Deposit updated: <b>{v:,.2f}</b>",
    },

    # --- Kun yakuni (guruhga ketadi -> guruh tili) ---
    "dg.head": {
        "uz": "📊 <b>Kun yakuni — {d}</b>", "ru": "📊 <b>Итоги дня — {d}</b>",
        "en": "📊 <b>Daily wrap-up — {d}</b>",
    },
    "dg.closed": {
        "uz": "Yopilgan signallar: <b>{n}</b>  ({w}✅ / {l}❌{be})",
        "ru": "Закрытых сигналов: <b>{n}</b>  ({w}✅ / {l}❌{be})",
        "en": "Closed signals: <b>{n}</b>  ({w}✅ / {l}❌{be})",
    },
    "dg.winrate": {
        "uz": "Winrate: <b>{wr:.0f}%</b>", "ru": "Винрейт: <b>{wr:.0f}%</b>",
        "en": "Win rate: <b>{wr:.0f}%</b>",
    },
    "dg.result": {
        "uz": "{icon} Natija ({label}): <b>{p:+.2f}%</b>",
        "ru": "{icon} Результат ({label}): <b>{p:+.2f}%</b>",
        "en": "{icon} Result ({label}): <b>{p:+.2f}%</b>",
    },
    "dg.label_dep": {
        "uz": "depozitga nisbatan", "ru": "к депозиту", "en": "vs deposit",
    },
    "dg.label_sum": {
        "uz": "yig'indi", "ru": "сумма", "en": "sum",
    },
    "dg.best": {
        "uz": "Eng yaxshi: <b>{sym}</b> {p:+.2f}%",
        "ru": "Лучшая: <b>{sym}</b> {p:+.2f}%",
        "en": "Best: <b>{sym}</b> {p:+.2f}%",
    },
    "dg.worst": {
        "uz": "Eng yomon: <b>{sym}</b> {p:+.2f}%",
        "ru": "Худшая: <b>{sym}</b> {p:+.2f}%",
        "en": "Worst: <b>{sym}</b> {p:+.2f}%",
    },
    "dg.open_n": {
        "uz": "{n} ta ochiq", "ru": "{n} открытых", "en": "{n} open",
    },
    "dg.pending_n": {
        "uz": "{n} ta kutilmoqda", "ru": "{n} ожидают", "en": "{n} waiting",
    },

    # --- Yordam ---
    "help.intro": {
        "uz": "❓ <b>Yordam</b>\n\nQaysi bo'lim bo'yicha yordam kerak?",
        "ru": "❓ <b>Помощь</b>\n\nПо какому разделу нужна помощь?",
        "en": "❓ <b>Help</b>\n\nWhich section do you need help with?",
    },
    "help.btn_setup": {
        "uz": "👥 Guruh / kanal ulash", "ru": "👥 Группа / канал",
        "en": "👥 Group / channel",
    },
    "help.btn_signal": {
        "uz": "📈 Signal kiritish", "ru": "📈 Как отправить сигнал",
        "en": "📈 Sending a signal",
    },
    "help.btn_mode": {
        "uz": "⏳ Limit / Market", "ru": "⏳ Лимит / Маркет",
        "en": "⏳ Limit / Market",
    },
    "help.btn_errors": {
        "uz": "🔧 Xatolar", "ru": "🔧 Ошибки", "en": "🔧 Common errors",
    },
    "help.btn_images": {
        "uz": "🖼 Rasmli yo'riqnoma", "ru": "🖼 Инструкция в картинках",
        "en": "🖼 Illustrated guide",
    },
    # 689: murojaat (qo'llab-quvvatlash) — foydalanuvchi yozadi, admin reply bilan javob beradi
    "sup.btn": {"uz": "✉️ Murojaat", "ru": "✉️ Написать в поддержку", "en": "✉️ Contact support"},
    "sup.ask": {
        "uz": "✉️ Murojaatingizni bitta xabarda yozing (matn, rasm yoki fayl). Javob shu yerga keladi.\nBekor qilish: /cancel",
        "ru": "✉️ Напишите обращение одним сообщением (текст, фото или файл). Ответ придёт сюда.\nОтмена: /cancel",
        "en": "✉️ Write your request in one message (text, photo or file). The reply will come here.\nCancel: /cancel",
    },
    "sup.ok": {
        "uz": "✅ Murojaatingiz qabul qilindi — javob shu yerga keladi.",
        "ru": "✅ Обращение принято — ответ придёт сюда.",
        "en": "✅ Your request has been received — the reply will come here.",
    },
    "sup.reply": {"uz": "💬 Qo'llab-quvvatlash javobi:", "ru": "💬 Ответ поддержки:", "en": "💬 Support reply:"},
    "sup.cancel": {"uz": "Murojaat bekor qilindi.", "ru": "Обращение отменено.", "en": "Request cancelled."},
    "help.btn_guide": {
        "uz": "📘 To'liq qo'llanma (maqola)", "ru": "📘 Полное руководство (статья)",
        "en": "📘 Full guide (article)",
    },
    "help.btn_back": {
        "uz": "◀️ Yordam", "ru": "◀️ Помощь", "en": "◀️ Help",
    },
    "help.images_note": {
        "uz": "🖼 Yo'riqnoma rasmlari. Batafsil matn uchun bo'limni tanlang.",
        "ru": "🖼 Картинки инструкции. Для подробного текста выберите раздел.",
        "en": "🖼 Guide images. Pick a section for the full text.",
    },
    # ⚠️ Guruh VA kanal ikkalasi ham shu bo'limda: kanal boshqacha ulanadi
    # (kanalda buyruq yozib bo'lmaydi) va egalik qoidasi ham o'zgardi —
    # bitta admin bitta guruh VA bitta kanal boshqaradi.
    "help.setup": {
        "uz": ("👥 <b>Guruh yoki kanalni ulash</b>\n\n"
               "<b>Guruh:</b>\n"
               "<b>1.</b> Botni guruhingizga qo'shing.\n"
               "<b>2.</b> Botga <b>admin</b> huquqini bering.\n"
               "<b>3.</b> Guruh ichida <code>/setup</code> yozing.\n\n"
               "<b>Kanal:</b>\n"
               "<b>1.</b> Botni kanalga <b>admin</b> qilib qo'shing "
               "(xabar yuborish huquqi bilan).\n"
               "<b>2.</b> Bot shaxsiy chatingizga \"Ulash\" tugmasini yuboradi — "
               "bosing. Kanalda <code>/setup</code> yozish shart emas.\n\n"
               "⚠️ Diqqat qiling:\n"
               "• <code>/setup</code> ni <b>guruh ichida</b> yozing, shaxsiy chatda emas.\n"
               "• Faqat <b>admin</b> ulay oladi.\n"
               "• Bir admin — bitta guruh <b>va</b> bitta kanal.\n"
               "• Admin huquqisiz bot post yubora olmaydi."),
        "ru": ("👥 <b>Подключение группы или канала</b>\n\n"
               "<b>Группа:</b>\n"
               "<b>1.</b> Добавьте бота в свою группу.\n"
               "<b>2.</b> Дайте боту права <b>администратора</b>.\n"
               "<b>3.</b> Напишите <code>/setup</code> внутри группы.\n\n"
               "<b>Канал:</b>\n"
               "<b>1.</b> Добавьте бота в канал <b>администратором</b> "
               "(с правом отправки сообщений).\n"
               "<b>2.</b> Бот пришлёт вам в личный чат кнопку «Подключить» — "
               "нажмите её. Писать <code>/setup</code> в канале не нужно.\n\n"
               "⚠️ Обратите внимание:\n"
               "• <code>/setup</code> пишите <b>в группе</b>, не в личном чате.\n"
               "• Подключить может только <b>админ</b>.\n"
               "• Один админ — одна группа <b>и</b> один канал.\n"
               "• Без прав администратора бот не сможет публиковать посты."),
        "en": ("👥 <b>Connecting a group or channel</b>\n\n"
               "<b>Group:</b>\n"
               "<b>1.</b> Add the bot to your group.\n"
               "<b>2.</b> Give the bot <b>admin</b> rights there.\n"
               "<b>3.</b> Type <code>/setup</code> inside the group.\n\n"
               "<b>Channel:</b>\n"
               "<b>1.</b> Add the bot to the channel as an <b>admin</b> "
               "(with the post messages right).\n"
               "<b>2.</b> The bot sends a \"Connect\" button to your private chat — "
               "tap it. No <code>/setup</code> needed in the channel.\n\n"
               "⚠️ Note:\n"
               "• Type <code>/setup</code> <b>in the group</b>, not in the private chat.\n"
               "• Only an <b>admin</b> can connect it.\n"
               "• One admin — one group <b>and</b> one channel.\n"
               "• Without admin rights the bot cannot post."),
    },
    "help.signal": {
        "uz": ("📈 <b>Signal kiritish</b>\n\n"
               "Signal <b>botning shaxsiy chatiga</b> yoziladi — guruhga emas! "
               "Tasdiqlaganingizdan keyin bot uni guruh yoki kanalga o'zi chiqaradi.\n\n"
               "<b>Yo'l 1 — sehrgar:</b> <code>/new</code> yozing, bot har bir darajani "
               "navbat bilan so'raydi.\n\n"
               "<b>Yo'l 2 — bitta xabar:</b>\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>\n\n"
               "Bular ham ishlaydi:\n"
               "<code>ADAUSDT long kirish 0.85 maqsad 0.92 0.98 stop 0.80</code>\n"
               "<code>eth long 3200 3400 3550 3100</code>\n"
               "  ↳ kalit so'zsiz: birinchi raqam — kirish, oxirgisi — stop, "
               "o'rtadagilari TP.\n\n"
               "<b>Rasm bilan:</b> darajalar rasm ostidagi <b>izohdan</b> (caption) "
               "o'qiladi — rasmning o'zi guruhga signal bilan birga ketadi.\n\n"
               "✅ Hech narsa tasdiqsiz saqlanmaydi — bot avval o'qiganini ko'rsatadi."),
        "ru": ("📈 <b>Как отправить сигнал</b>\n\n"
               "Сигнал пишется <b>в личный чат бота</b>, а не в группу! "
               "После вашего подтверждения бот сам опубликует его в группе или канале.\n\n"
               "<b>Способ 1 — мастер:</b> напишите <code>/new</code>, бот спросит "
               "каждый уровень по очереди.\n\n"
               "<b>Способ 2 — одним сообщением:</b>\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>\n\n"
               "Это тоже работает:\n"
               "<code>ADAUSDT long вход 0.85 цель 0.92 0.98 стоп 0.80</code>\n"
               "<code>eth long 3200 3400 3550 3100</code>\n"
               "  ↳ без ключевых слов: первое число — вход, последнее — стоп, "
               "остальные — TP.\n\n"
               "<b>С картинкой:</b> уровни читаются из <b>подписи</b> под картинкой, "
               "а сама картинка уходит в группу вместе с сигналом.\n\n"
               "✅ Ничего не сохраняется без подтверждения — бот сначала покажет, "
               "что он понял."),
        "en": ("📈 <b>Sending a signal</b>\n\n"
               "A signal goes into the <b>bot's private chat</b>, not the group. "
               "After you confirm it, the bot posts it to the group or channel itself.\n\n"
               "<b>Way 1 — the wizard:</b> type <code>/new</code> and the bot asks "
               "for each level in turn.\n\n"
               "<b>Way 2 — one message:</b>\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>\n\n"
               "These work too:\n"
               "<code>ADAUSDT long entry 0.85 target 0.92 0.98 stop 0.80</code>\n"
               "<code>eth long 3200 3400 3550 3100</code>\n"
               "  ↳ with no keywords: the first number is the entry, the last one "
               "the stop, the rest are TPs.\n\n"
               "<b>With an image:</b> the levels are read from the <b>caption</b> "
               "under it — the image itself goes to the group with the signal.\n\n"
               "✅ Nothing is saved without confirmation — the bot shows what it "
               "understood first."),
    },
    "help.mode": {
        "uz": ("⏳ <b>Limit va Market farqi</b>\n\n"
               "<b>Standart holat — kutish (limit).</b> Signal darhol ochilmaydi: "
               "narx kirish darajasiga <b>tegguncha kutadi</b>. Bu vaqtda "
               "🕐 belgisi bilan turadi.\n\n"
               "<b>Darhol ochish uchun</b> matnga <code>market</code> yoki "
               "<code>bozor</code> so'zini qo'shing:\n"
               "<code>BTCUSDT LONG market entry 65000 tp 67000 sl 64000</code>\n\n"
               "Sehrgarda esa <b>🎯 Oddiy (darhol)</b> tugmasini tanlaysiz.\n\n"
               "💡 Pozitsiyaga allaqachon kirgan bo'lsangiz — <code>market</code> "
               "yozishni unutmang, aks holda bot narxni kutib turaveradi."),
        "ru": ("⏳ <b>Разница между лимитом и маркетом</b>\n\n"
               "<b>По умолчанию — ожидание (лимит).</b> Сигнал не открывается сразу: "
               "он <b>ждёт</b>, пока цена дойдёт до уровня входа. В это время он "
               "помечен значком 🕐.\n\n"
               "<b>Чтобы открыть сразу</b>, добавьте в текст слово <code>market</code> "
               "или <code>рынок</code>:\n"
               "<code>BTCUSDT LONG market entry 65000 tp 67000 sl 64000</code>\n\n"
               "В мастере для этого есть кнопка <b>🎯 Обычный (сразу)</b>.\n\n"
               "💡 Если вы уже в позиции — не забудьте про <code>market</code>, иначе "
               "бот так и будет ждать цену."),
        "en": ("⏳ <b>Limit vs Market</b>\n\n"
               "<b>The default is waiting (limit).</b> The signal does not open right "
               "away: it <b>waits</b> until the price reaches the entry level. Until "
               "then it is marked 🕐.\n\n"
               "<b>To open immediately</b>, add the word <code>market</code> to the "
               "text:\n"
               "<code>BTCUSDT LONG market entry 65000 tp 67000 sl 64000</code>\n\n"
               "In the wizard, pick <b>🎯 Market (now)</b>.\n\n"
               "💡 If you are already in the position, don't forget "
               "<code>market</code> — otherwise the bot keeps waiting for the price."),
    },
    "help.errors": {
        "uz": ("🔧 <b>Ko'p uchraydigan xatolar</b>\n\n"
               "<b>Bot javob bermayapti?</b>\n"
               "Signalni guruhga yozgan bo'lishingiz mumkin. Signal faqat "
               "<b>shaxsiy chatda</b> qabul qilinadi.\n\n"
               "<b>TP noto'g'ri o'qildi?</b>\n"
               "<code>tp 172 168</code> — bu <b>ikkita</b> TP (172 va 168) deb o'qiladi. "
               "Minglik uchun <code>tp 172168</code> yoki <code>TP1 172 168</code> yozing.\n\n"
               "<b>\"SL entry dan past bo'lishi kerak\"?</b>\n"
               "LONG uchun: stop <b>past</b>, TP <b>yuqori</b>. SHORT uchun teskarisi. "
               "Odatda bu LONG/SHORT adashtirilganini bildiradi.\n\n"
               "<b>Bot guruh yoki kanalga yozmayapti?</b>\n"
               "Botda admin huquqi yo'qligidan. Guruh yoki kanal sozlamalaridan bering."),
        "ru": ("🔧 <b>Частые ошибки</b>\n\n"
               "<b>Бот не отвечает?</b>\n"
               "Возможно, вы написали сигнал в группу. Сигнал принимается только "
               "<b>в личном чате</b>.\n\n"
               "<b>TP прочитан неправильно?</b>\n"
               "<code>tp 172 168</code> читается как <b>два</b> TP (172 и 168). Для "
               "тысяч пишите <code>tp 172168</code> или <code>TP1 172 168</code>.\n\n"
               "<b>«Стоп должен быть ниже входа»?</b>\n"
               "Для LONG: стоп <b>ниже</b>, TP <b>выше</b>. Для SHORT — наоборот. "
               "Обычно это значит, что перепутаны LONG и SHORT.\n\n"
               "<b>Бот не пишет в группу или канал?</b>\n"
               "У него нет прав администратора. Выдайте их в настройках группы или канала."),
        "en": ("🔧 <b>Common errors</b>\n\n"
               "<b>The bot is not answering?</b>\n"
               "You may have written the signal in the group. Signals are only "
               "accepted <b>in the private chat</b>.\n\n"
               "<b>A TP was read wrong?</b>\n"
               "<code>tp 172 168</code> reads as <b>two</b> TPs (172 and 168). For "
               "thousands write <code>tp 172168</code> or <code>TP1 172 168</code>.\n\n"
               "<b>\"The SL must be below the entry\"?</b>\n"
               "For LONG: the stop is <b>below</b> and the TPs <b>above</b>. For SHORT "
               "it is the other way round. Usually this means LONG and SHORT got "
               "mixed up.\n\n"
               "<b>The bot is not posting to the group or channel?</b>\n"
               "It has no admin rights. Grant them in the group or channel settings."),
    },

    # --- Kirish, obuna va workspace tanlash ---
    "acc.personal_other": {
        "uz": "🔒 Bu boshqa foydalanuvchining shaxsiy jurnali.",
        "ru": "🔒 Это личный журнал другого пользователя.",
        "en": "🔒 This is another user's personal journal.",
    },
    "acc.not_subscriber": {
        "uz": ("🔒 Bu ma'lumotlar faqat shu guruh obunachilariga ochiq.\n"
               "Obunani faollashtirgach, bot avtomatik ishlay boshlaydi."),
        "ru": ("🔒 Эти данные доступны только подписчикам этой группы.\n"
               "После активации подписки бот заработает автоматически."),
        "en": ("🔒 This data is only open to subscribers of this group.\n"
               "Once the subscription is active, the bot starts working automatically."),
    },
    "acc.btn_subscribe": {
        "uz": "💳 Obuna bo'lish", "ru": "💳 Оформить подписку", "en": "💳 Subscribe",
    },
    "sub.prompt": {
        "uz": ("👋 Botdan foydalanish uchun quyidagi kanal(lar)ga obuna bo'ling, "
               "so'ng <b>“✅ Obuna bo'ldim”</b> tugmasini bosing."),
        "ru": ("👋 Чтобы пользоваться ботом, подпишитесь на канал(ы) ниже, "
               "затем нажмите <b>«✅ Я подписался»</b>."),
        "en": ("👋 To use the bot, subscribe to the channel(s) below, then press "
               "<b>\"✅ I subscribed\"</b>."),
    },
    "sub.btn_check": {
        "uz": "✅ Obuna bo'ldim, tekshirish", "ru": "✅ Я подписался, проверить",
        "en": "✅ I subscribed, check",
    },
    "sub.first": {
        "uz": "Avval kanalga obuna bo'ling", "ru": "Сначала подпишитесь на канал",
        "en": "Subscribe to the channel first",
    },
    "sub.not_yet": {
        "uz": "Hali obuna bo'lmagansiz.", "ru": "Вы ещё не подписались.",
        "en": "You have not subscribed yet.",
    },
    "sub.thanks": {"uz": "Rahmat! ✅", "ru": "Спасибо! ✅", "en": "Thank you! ✅"},
    "sub.ok": {
        "uz": "✅ Obuna tasdiqlandi. Botdan foydalanishingiz mumkin.",
        "ru": "✅ Подписка подтверждена. Можете пользоваться ботом.",
        "en": "✅ Subscription confirmed. You can use the bot now.",
    },
    "ws.personal_name": {
        "uz": "Shaxsiy jurnal", "ru": "Личный журнал", "en": "Personal journal",
    },
    "ws.btn_personal": {
        "uz": "🧑 Shaxsiy jurnal", "ru": "🧑 Личный журнал", "en": "🧑 Personal journal",
    },
    "ws.btn_join": {
        "uz": "➕ Boshqa guruhga a'zo bo'lish", "ru": "➕ Присоединиться к другой группе",
        "en": "➕ Join another group",
    },
    "ws.pick": {
        "uz": "Qaysi joy uchun?", "ru": "Для какого места?", "en": "Which workspace?",
    },
    "ws.picked": {
        "uz": "✅ Tanlandi: {name}", "ru": "✅ Выбрано: {name}", "en": "✅ Selected: {name}",
    },
    "ws.no_groups": {
        "uz": "Hozircha hech qanday guruh ro'yxatdan o'tmagan.",
        "ru": "Пока ни одна группа не зарегистрирована.",
        "en": "No group has been registered yet.",
    },
    "ws.which_group": {
        "uz": "Qaysi guruh a'zosisiz? Tanlang:",
        "ru": "В какой группе вы состоите? Выберите:",
        "en": "Which group are you in? Pick one:",
    },
    "ws.group_not_found": {
        "uz": "Bu guruh topilmadi.", "ru": "Эта группа не найдена.",
        "en": "This group was not found.",
    },
    "ws.not_member": {
        "uz": "🔒 Siz \"{name}\" guruhi a'zosi emassiz (yoki bot tekshira olmadi).",
        "ru": "🔒 Вы не состоите в группе «{name}» (или бот не смог проверить).",
        "en": "🔒 You are not a member of \"{name}\" (or the bot could not check).",
    },
    "ws.joined": {
        "uz": "✅ \"{name}\" ulandi — endi statistikasini ko'ra olasiz.",
        "ru": "✅ «{name}» подключена — теперь вам видна её статистика.",
        "en": "✅ \"{name}\" connected — you can see its stats now.",
    },
    "ws.not_registered": {
        "uz": "Bu guruh hali ro'yxatdan o'tmagan. Guruh admini /setup buyrug'ini yozsin.",
        "ru": "Эта группа ещё не зарегистрирована. Пусть админ группы напишет /setup.",
        "en": "This group is not registered yet. A group admin should type /setup.",
    },

    # --- Onboarding ---
    "onb.welcome": {
        "uz": ("👋 Xush kelibsiz! Botni qanday ishlatmoqchisiz?\n\n"
               "🧑 <b>Shaxsiy jurnal</b> — o'z savdo signallaringizni yozib, "
               "statistikangizni kuzatib borasiz. Faqat sizga ko'rinadi, hech kimga "
               "post bo'lmaydi.\n\n"
               "🏘 <b>Guruh</b> — sizda o'z yopiq Telegram guruhingiz bo'lsa (yoki "
               "allaqachon biror guruhga a'zo bo'lsangiz), shu bot orqali "
               "statistikani ko'rishingiz mumkin.\n\n"
               "📢 <b>Kanal</b> — signallaringiz kanalga chiqadi, natijalar esa "
               "signal postiga javob bo'lib yoziladi. Obunachilar hammasini "
               "ko'rib turadi."),
        "ru": ("👋 Добро пожаловать! Как вы хотите пользоваться ботом?\n\n"
               "🧑 <b>Личный журнал</b> — записываете свои сигналы и следите за своей "
               "статистикой. Виден только вам, никуда не публикуется.\n\n"
               "🏘 <b>Группа</b> — если у вас есть своя закрытая группа в Telegram "
               "(или вы уже состоите в какой-то), через этого бота можно смотреть "
               "её статистику.\n\n"
               "📢 <b>Канал</b> — сигналы публикуются в канале, а результаты "
               "пишутся ответом на пост сигнала. Подписчики видят всё."),
        "en": ("👋 Welcome! How do you want to use the bot?\n\n"
               "🧑 <b>Personal journal</b> — record your own trade signals and follow "
               "your stats. Visible only to you, nothing is posted anywhere.\n\n"
               "🏘 <b>Group</b> — if you have your own private Telegram group (or are "
               "already a member of one), you can follow its stats through this bot.\n\n"
               "📢 <b>Channel</b> — signals are posted to the channel and results "
               "are written as replies to the signal post. Subscribers see "
               "everything."),
    },
    "onb.btn_personal": {
        "uz": "🧑 Shaxsiy jurnal ochish", "ru": "🧑 Завести личный журнал",
        "en": "🧑 Start a personal journal",
    },
    "onb.btn_group": {
        "uz": "🏘 Menda yopiq guruh bor", "ru": "🏘 У меня есть закрытая группа",
        "en": "🏘 I have a private group",
    },
    "onb.btn_channel": {
        "uz": "📢 Menda kanal bor", "ru": "📢 У меня есть канал",
        "en": "📢 I have a channel",
    },
    "onb.btn_add_channel": {
        "uz": "➕ Botni kanalga qo'shish", "ru": "➕ Добавить бота в канал",
        "en": "➕ Add the bot to a channel",
    },
    "onb.btn_add_group": {
        "uz": "➕ Botni guruhga qo'shish", "ru": "➕ Добавить бота в группу",
        "en": "➕ Add the bot to a group",
    },
    "onb.channel_steps": {
        "uz": ("📢 Kanalingizni ulash uchun:\n\n"
               "1. Pastdagi tugma orqali {mention} kanalingizga qo'shing "
               "(yoki kanal sozlamalarida — Administratorlar → Admin "
               "qo'shish).\n"
               "2. Botga <b>xabar yuborish</b> huquqini bering — signallar "
               "shu huquq bilan chiqadi.\n\n"
               "Shundan so'ng bot SHU YERGA, shaxsiy chatingizga "
               "\"Ulash\" tugmasini yuboradi. Kanalda <code>/setup</code> "
               "yozish SHART EMAS: kanal postlari kim yozganini "
               "ko'rsatmaydi, shuning uchun tasdiqlash shu yerda "
               "so'raladi."),
        "ru": ("📢 Чтобы подключить свой канал:\n\n"
               "1. Добавьте {mention} в канал кнопкой ниже (или в "
               "настройках канала — Администраторы → Добавить админа).\n"
               "2. Дайте боту право <b>отправлять сообщения</b> — с ним "
               "и публикуются сигналы.\n\n"
               "После этого бот пришлёт СЮДА, в личный чат, кнопку "
               "«Подключить». Писать <code>/setup</code> в канале НЕ "
               "НУЖНО: посты канала не показывают автора, поэтому "
               "подтверждение спрашивается здесь."),
        "en": ("📢 To connect your channel:\n\n"
               "1. Add {mention} to the channel with the button below (or "
               "in the channel settings — Administrators → Add admin).\n"
               "2. Give the bot the <b>post messages</b> right — signals go "
               "out with it.\n\n"
               "The bot will then send a \"Connect\" button HERE, in your "
               "private chat. You do NOT need to type <code>/setup</code> "
               "in the channel: channel posts do not show an author, so the "
               "confirmation is asked here."),
    },
    "onb.btn_member": {
        "uz": "👥 Men guruh a'zosiman", "ru": "👥 Я участник группы",
        "en": "👥 I am a group member",
    },
    "onb.btn_owner": {
        "uz": "👑 Men guruh egasiman", "ru": "👑 Я владелец группы",
        "en": "👑 I own the group",
    },
    "onb.personal_ok": {
        "uz": "✅ Shaxsiy jurnal ochildi.", "ru": "✅ Личный журнал создан.",
        "en": "✅ Personal journal created.",
    },
    "onb.who": {
        "uz": "🏘 Shu guruh bilan bog'liq siz kimsiz?",
        "ru": "🏘 Кто вы в этой группе?",
        "en": "🏘 Who are you in that group?",
    },
    "onb.owner_steps": {
        "uz": ("👑 Guruhingizni ulash uchun:\n\n"
               "1. {mention} o'z guruhingizga qo'shing.\n"
               "2. Botga guruhda <b>admin</b> huquqini bering (xabar yuborish uchun "
               "kerak).\n"
               "3. Guruh ichida <code>/setup</code> buyrug'ini yozing.\n\n"
               "Shundan so'ng guruhingiz mustaqil workspace sifatida ishlay boshlaydi "
               "va botga shaxsiy yozganingizda avtomatik o'shani boshqarasiz."),
        "ru": ("👑 Чтобы подключить свою группу:\n\n"
               "1. Добавьте {mention} в свою группу.\n"
               "2. Дайте боту права <b>администратора</b> (нужны для отправки "
               "сообщений).\n"
               "3. Напишите в группе команду <code>/setup</code>.\n\n"
               "После этого ваша группа станет отдельным рабочим пространством, и в "
               "личном чате с ботом вы будете управлять именно ею."),
        "en": ("👑 To connect your group:\n\n"
               "1. Add {mention} to your group.\n"
               "2. Give the bot <b>admin</b> rights there (needed to post).\n"
               "3. Type <code>/setup</code> inside the group.\n\n"
               "After that your group becomes its own workspace, and writing to the "
               "bot privately manages exactly that group."),
    },

    # --- Taklif (referal) ---
    "dip.ref_got": {
        "uz": "🎉 Siz orqali yangi odam qo'shildi: <b>+{n} DIP</b>\nDIP balansingiz: <b>{bal} DIP</b>",
        "ru": "🎉 По вашей ссылке пришёл новый человек: <b>+{n} DIP</b>\nВаш баланс DIP: <b>{bal} DIP</b>",
        "en": "🎉 Someone joined through you: <b>+{n} DIP</b>\nYour DIP balance: <b>{bal} DIP</b>",
    },
    "dip.line": {
        "uz": "💎 DIP balansingiz: <b>{bal} DIP</b> (har bir taklif uchun +{n} DIP)",
        "ru": "💎 Ваш баланс DIP: <b>{bal} DIP</b> (+{n} DIP за каждое приглашение)",
        "en": "💎 Your DIP balance: <b>{bal} DIP</b> (+{n} DIP per invite)",
    },
    "dip.out_low": {
        "uz": "Tokenlarni chiqarish {min} DIP dan boshlab ochiladi. Hozir: {bal} DIP",
        "ru": "Вывод токенов доступен от {min} DIP. Сейчас: {bal} DIP",
        "en": "Token withdrawal unlocks at {min} DIP. Now: {bal} DIP",
    },
    "dip.out_pending": {
        "uz": "Oldingi chiqarish so'rovingiz hali ko'rib chiqilmoqda",
        "ru": "Ваша предыдущая заявка на вывод ещё рассматривается",
        "en": "Your previous withdrawal request is still being reviewed",
    },
    "dip.df_done": {
        "uz": "✅ {n} DIP Dip Funded hisobingizga o'tkazildi. Dip Funded'dagi DIP balansingiz: <b>{bal} DIP</b>",
        "ru": "✅ {n} DIP переведены на ваш счёт Dip Funded. Баланс DIP в Dip Funded: <b>{bal} DIP</b>",
        "en": "✅ {n} DIP moved to your Dip Funded account. Your Dip Funded DIP balance: <b>{bal} DIP</b>",
    },
    "dip.dfto_done": {
        "uz": "✅ {n} DIP Dip Funded'dagi <b>{name}</b> ({id}) hisobiga o'tkazildi.",
        "ru": "✅ {n} DIP переведены на счёт Dip Funded <b>{name}</b> ({id}).",
        "en": "✅ {n} DIP sent to <b>{name}</b> ({id}) on Dip Funded.",
    },
    "dip.no_user": {
        "uz": "Dip Funded'da bunday ID yoki username topilmadi. DIP balansingizda qoldi.",
        "ru": "В Dip Funded нет такого ID или username. DIP остались на балансе.",
        "en": "No such Dip Funded ID or username. Your DIP stays on your balance.",
    },
    "dip.df_nolink": {
        "uz": "Dip Funded'da Telegram ulanmagan. dipfunded.com kabinetida Telegram'ni ulang, so'ng qayta urining: {url}",
        "ru": "Telegram не привязан к Dip Funded. Привяжите его в кабинете dipfunded.com и повторите: {url}",
        "en": "Telegram isn't linked on Dip Funded. Link it in your dipfunded.com dashboard and try again: {url}",
    },
    "dip.df_later": {
        "uz": "Dip Funded hozir javob bermayapti. So'rovingiz saqlandi — admin o'tkazib beradi.",
        "ru": "Dip Funded сейчас не отвечает. Заявка сохранена — админ проведёт её.",
        "en": "Dip Funded isn't responding right now. Your request is saved — the admin will complete it.",
    },
    "dip.bad_addr": {
        "uz": "Hamyon manzili noto'g'ri. Faqat BEP20 (BNB Smart Chain) — 0x bilan boshlanadigan 42 belgili manzil.",
        "ru": "Неверный адрес кошелька. Только BEP20 (BNB Smart Chain) — адрес из 42 символов, начинается с 0x.",
        "en": "Invalid wallet address. BEP20 (BNB Smart Chain) only — a 42-character address starting with 0x.",
    },
    "dip.usdt_sent": {
        "uz": "✅ So'rov yuborildi: {usdt} USDT ({net}). Komissiya: {fee} DIP. Admin to'lagach xabar keladi.",
        "ru": "✅ Заявка отправлена: {usdt} USDT ({net}). Комиссия: {fee} DIP. После выплаты придёт сообщение.",
        "en": "✅ Request sent: {usdt} USDT ({net}). Fee: {fee} DIP. You'll be notified once paid.",
    },
    "dip.usdt_done": {
        "uz": "✅ <b>{usdt} USDT</b> hamyoningizga yuborildi ({net}):\n<code>{addr}</code>",
        "ru": "✅ <b>{usdt} USDT</b> отправлены на ваш кошелёк ({net}):\n<code>{addr}</code>",
        "en": "✅ <b>{usdt} USDT</b> sent to your wallet ({net}):\n<code>{addr}</code>",
    },
    "earn.gone": {"uz": "Bu vazifa endi mavjud emas", "ru": "Это задание больше недоступно", "en": "This task is no longer available"},
    "earn.cant_check": {"uz": "Obunani hozir tekshirib bo'lmadi, keyinroq urinib ko'ring", "ru": "Не удалось проверить подписку, попробуйте позже", "en": "Couldn't check the subscription, try again later"},
    "earn.not_sub": {"uz": "Avval obuna bo'ling, keyin «Tekshirish»ni bosing", "ru": "Сначала подпишитесь, затем нажмите «Проверить»", "en": "Subscribe first, then tap “Check”"},
    "earn.already": {"uz": "Bu vazifa uchun DIP allaqachon olingan", "ru": "DIP за это задание уже получены", "en": "You already got DIP for this task"},
    # 593: Binance UZ — UID orqali, admin tasdiqlaydi
    "bn.need": {"uz": "Binance Uzbekistan'da ro'yxatdan o'ting, so'ng profilingizdagi UID raqamini yuboring", "ru": "Зарегистрируйтесь в Binance Uzbekistan и отправьте UID из профиля", "en": "Sign up on Binance Uzbekistan, then send the UID from your profile"},
    "bn.bad": {"uz": "UID noto'g'ri — faqat raqamlar (6–12 ta)", "ru": "Неверный UID — только цифры (6–12)", "en": "Invalid UID — digits only (6–12)"},
    "bn.used": {"uz": "Bu UID boshqa foydalanuvchi tomonidan yuborilgan", "ru": "Этот UID уже отправлен другим пользователем", "en": "This UID was already submitted by another user"},
    "ugc.bad_url": {"uz": "Havola noto'g'ri — Instagram yoki TikTok video havolasini yuboring", "ru": "Неверная ссылка — отправьте ссылку на видео Instagram или TikTok", "en": "Invalid link — send an Instagram or TikTok video link"},
    "ugc.need_pay": {"uz": "To'lov uchun karta raqami yoki USDT (BEP20) manzilini kiriting", "ru": "Укажите номер карты или адрес USDT (BEP20) для выплаты", "en": "Enter a card number or USDT (BEP20) address for the payout"},
    "ugc.dup": {"uz": "Bu video allaqachon yuborilgan", "ru": "Это видео уже отправлено", "en": "This video was already submitted"},
    "ugc.many": {"uz": "Ko'rib chiqilayotgan videolar ko'p — natijasini kuting", "ru": "Слишком много видео на проверке — дождитесь результата", "en": "Too many videos under review — wait for the result"},
    "ugc.sent": {"uz": "Video qabul qilindi — admin ko'rishlar sonini tekshiradi", "ru": "Видео принято — админ проверит просмотры", "en": "Video received — an admin will check the views"},
    "ugc.re_wait": {"uz": "Qayta tekshirish kuniga 1 marta mumkin", "ru": "Повторная проверка — раз в сутки", "en": "Re-check is available once a day"},
    "ugc.ok": {"uz": "🎬 Videongiz {tier} ko'rishdan o'tdi! +${n}. To'lov rekvizitingizga yuboriladi.", "ru": "🎬 Ваше видео набрало {tier} просмотров! +${n}. Выплата придёт на ваши реквизиты.", "en": "🎬 Your video passed {tier} views! +${n}. The payout will be sent to your details."},
    "ugc.same": {"uz": "🎬 Video tekshirildi: yangi bosqichga hali yetmagan. Ko'rishlar oshgach qayta yuboring.", "ru": "🎬 Видео проверено: следующий порог ещё не достигнут. Отправьте снова, когда просмотров станет больше.", "en": "🎬 Video checked: the next tier isn't reached yet. Re-submit when views grow."},
    "ugc.no": {"uz": "🎬 Video rad etildi: shartlarga mos emas (Trade Controller ko'rsatilmagan, havola yo'q yoki ko'rishlar soxta).", "ru": "🎬 Видео отклонено: не соответствует условиям (нет Trade Controller, нет ссылки или накрученные просмотры).", "en": "🎬 Video rejected: it doesn't meet the rules (no Trade Controller, no link, or fake views)."},
    "ugc.paid": {"uz": "💸 Kontent mukofoti ${n} yuborildi. Rahmat!", "ru": "💸 Награда за контент ${n} отправлена. Спасибо!", "en": "💸 Content reward ${n} sent. Thank you!"},
    "bn.pend": {"uz": "UID tekshirilmoqda — tasdiqlangach {n} DIP beriladi", "ru": "UID проверяется — после подтверждения начислим {n} DIP", "en": "UID is being checked — {n} DIP after approval"},
    "bn.ok": {"uz": "✅ Binance UZ: UID tasdiqlandi. +{n} DIP! Balans: {bal} DIP", "ru": "✅ Binance UZ: UID подтверждён. +{n} DIP! Баланс: {bal} DIP", "en": "✅ Binance UZ: UID approved. +{n} DIP! Balance: {bal} DIP"},
    "bn.no": {"uz": "Binance UZ: UID tasdiqlanmadi — ro'yxatdan bizning havola orqali o'tilmagan. Havola orqali ro'yxatdan o'tib, yangi UID yuboring", "ru": "Binance UZ: UID не подтверждён — регистрация не по нашей ссылке. Зарегистрируйтесь по ссылке и отправьте новый UID", "en": "Binance UZ: UID not approved — the sign-up wasn't via our link. Sign up via the link and send a new UID"},
    "earn.got": {"uz": "✅ +{n} DIP! Balans: {bal} DIP", "ru": "✅ +{n} DIP! Баланс: {bal} DIP", "en": "✅ +{n} DIP! Balance: {bal} DIP"},
    "earn.bad_target": {"uz": "Manzilni @username yoki t.me/... ko'rinishida yozing", "ru": "Укажите адрес как @username или t.me/...", "en": "Enter the address as @username or t.me/..."},
    "earn.applied": {"uz": "✅ Ariza yuborildi. Admin siz bilan bog'lanadi (narx {price} USDT, {days} kun).", "ru": "✅ Заявка отправлена. Админ свяжется с вами (цена {price} USDT, {days} дн.).", "en": "✅ Application sent. The admin will contact you (price {price} USDT, {days} days)."},
    "earn.app_ok": {"uz": "✅ {target} DIP Earn bo'limiga {days} kunga joylashtirildi!", "ru": "✅ {target} размещён в разделе DIP Earn на {days} дн.!", "en": "✅ {target} is now listed in DIP Earn for {days} days!"},
    "earn.app_no": {"uz": "❌ DIP Earn'ga joylashtirish arizangiz rad etildi.", "ru": "❌ Заявка на размещение в DIP Earn отклонена.", "en": "❌ Your DIP Earn listing application was rejected."},
    "earn.revoked": {"uz": "⚠️ Siz <b>{title}</b> dan chiqib ketdingiz — vazifa uchun berilgan <b>{n} DIP</b> qaytarib olindi.",
                     "ru": "⚠️ Вы отписались от <b>{title}</b> — <b>{n} DIP</b> за задание списаны.",
                     "en": "⚠️ You left <b>{title}</b> — the <b>{n} DIP</b> for this task were taken back."},
    "earn.p_remind": {"uz": "⏳ <b>{title}</b> ning DIP Earn'dagi joylashuvi <b>{date}</b> da tugaydi.\nUzaytirish: {price} USDT / oy — quyidagi tugmani bosing, admin bog'lanadi.",
                      "ru": "⏳ Размещение <b>{title}</b> в DIP Earn заканчивается <b>{date}</b>.\nПродление: {price} USDT / мес — нажмите кнопку, админ свяжется.",
                      "en": "⏳ <b>{title}</b>'s DIP Earn listing ends on <b>{date}</b>.\nRenewal: {price} USDT / month — tap the button and the admin will contact you."},
    "earn.p_extend": {"uz": "🔁 Uzaytirish", "ru": "🔁 Продлить", "en": "🔁 Renew"},
    "earn.p_ext_sent": {"uz": "So'rov yuborildi — admin siz bilan bog'lanadi", "ru": "Запрос отправлен — админ свяжется с вами", "en": "Request sent — the admin will contact you"},
    "earn.p_extended": {"uz": "✅ <b>{title}</b> joylashuvi <b>{date}</b> gacha uzaytirildi.", "ru": "✅ Размещение <b>{title}</b> продлено до <b>{date}</b>.", "en": "✅ <b>{title}</b>'s listing is renewed until <b>{date}</b>."},
    "earn.p_report": {"uz": "📊 <b>{title}</b> — DIP Earn haftalik hisoboti\nOxirgi 7 kunda qo'shilganlar: <b>{week}</b>\nJami (tekshirilgan, chiqib ketmaganlar): <b>{total}</b>\nJoylashuv: {till} gacha",
                      "ru": "📊 <b>{title}</b> — недельный отчёт DIP Earn\nЗа 7 дней: <b>{week}</b>\nВсего (проверенные, не отписались): <b>{total}</b>\nРазмещение до {till}",
                      "en": "📊 <b>{title}</b> — DIP Earn weekly report\nLast 7 days: <b>{week}</b>\nTotal (verified, still subscribed): <b>{total}</b>\nListed until {till}"},
    "share.caption": {"uz": "📊 <b>{sym}</b> {side} — ochiq pozitsiya, unrealized <b>{pnl}%</b>\n{ws} · Trade Controller orqali kuzatilmoqda\n\nSignallar natijasi avtomatik kuzatiladi — qo'shiling 👇",
                      "ru": "📊 <b>{sym}</b> {side} — открытая позиция, нереализ. <b>{pnl}%</b>\n{ws} · отслеживается в Trade Controller\n\nРезультаты сигналов отслеживаются автоматически — присоединяйтесь 👇",
                      "en": "📊 <b>{sym}</b> {side} — open position, unrealized <b>{pnl}%</b>\n{ws} · tracked by Trade Controller\n\nSignal results are tracked automatically — join 👇"},
    "share.caption_closed": {"uz": "✅ <b>{sym}</b> {side} — yopilgan savdo, natija <b>{pnl}%</b>\n{ws} · Trade Controller orqali kuzatildi\n\nSignallar natijasi avtomatik kuzatiladi — qo'shiling 👇",
                             "ru": "✅ <b>{sym}</b> {side} — сделка закрыта, итог <b>{pnl}%</b>\n{ws} · отслежено в Trade Controller\n\nРезультаты сигналов отслеживаются автоматически — присоединяйтесь 👇",
                             "en": "✅ <b>{sym}</b> {side} — closed trade, result <b>{pnl}%</b>\n{ws} · tracked by Trade Controller\n\nSignal results are tracked automatically — join 👇"},
    "nws.open_btn": {"uz": "📰 News Trade'da ochish", "ru": "📰 Открыть в News Trade", "en": "📰 Open in News Trade"},
    "nws.share_btn": {"uz": "Do'stlarga yuborish", "ru": "Отправить друзьям", "en": "Send to friends"},
    "nws.share_text": {"uz": "📰 Bu yangilikni ko'ring: {post}\n\n🤖 Trade Controller — signallar va yangiliklar boti 👇",
                       "ru": "📰 Посмотрите эту новость: {post}\n\n🤖 Trade Controller — бот сигналов и новостей 👇",
                       "en": "📰 Check out this news: {post}\n\n🤖 Trade Controller — signals & news bot 👇"},
    "nws.share_hint": {"uz": "👆 Shu xabarni do'stlaringizga <b>uzating</b> (forward) yoki «Do'stlarga yuborish»ni bosing. Ostidagi tugma — <b>sizning taklif havolangiz</b>: kim u orqali kirsa, sizga <b>+{n} DIP</b>.",
                       "ru": "👆 <b>Перешлите</b> это сообщение друзьям или нажмите «Отправить друзьям». Кнопка под ним — <b>ваша пригласительная ссылка</b>: за каждого пришедшего — <b>+{n} DIP</b>.",
                       "en": "👆 <b>Forward</b> this message to friends or tap “Send to friends”. The button below is <b>your invite link</b>: <b>+{n} DIP</b> for everyone who joins."},
    "share.btn": {"uz": "🚀 Botni ochish", "ru": "🚀 Открыть бота", "en": "🚀 Open the bot"},
    "dip.out_done": {
        "uz": "✅ {n} DIP chiqarish so'rovingiz bajarildi.",
        "ru": "✅ Ваша заявка на вывод {n} DIP выполнена.",
        "en": "✅ Your request to withdraw {n} DIP is complete.",
    },
    "dip.out_rejected": {
        "uz": "❌ {n} DIP chiqarish so'rovingiz rad etildi. DIP balansingizga qaytarildi.",
        "ru": "❌ Заявка на вывод {n} DIP отклонена. DIP возвращены на баланс.",
        "en": "❌ Your request to withdraw {n} DIP was rejected. The DIP was returned to your balance.",
    },
    "ref.share_caption": {
        "uz": ("🚀 <b>Trade Controller</b> — signallaringiz natijasini avtomatik kuzatadigan bot\n\n"
               "✅ TP va stop avtomatik kuzatiladi\n📊 Natija % va $ da, statistika va hisobotlar\n"
               "🏆 Top reyting, turnirlar va Dip Funded\n💎 Taklif uchun DIP token — Dip Funded tokeni\n📱 Qulay ilova\n\n"
               "Men foydalanyapman — siz ham sinab ko'ring 👇"),
        "ru": ("🚀 <b>Trade Controller</b> — бот, который автоматически ведёт результаты ваших сигналов\n\n"
               "✅ TP и стоп отслеживаются автоматически\n📊 Результат в % и $, статистика и отчёты\n"
               "🏆 Топ-рейтинг, турниры и Dip Funded\n💎 DIP токены за приглашения — токен Dip Funded\n📱 Удобное приложение\n\n"
               "Я пользуюсь — попробуйте и вы 👇"),
        "en": ("🚀 <b>Trade Controller</b> — the bot that tracks your signal results automatically\n\n"
               "✅ TP and stop tracked automatically\n📊 Results in % and $, stats and reports\n"
               "🏆 Top ranking, tournaments and Dip Funded\n💎 DIP tokens for invites — the Dip Funded token\n📱 Handy app\n\n"
               "I use it — give it a try 👇"),
    },
    "ref.share_btn": {"uz": "🚀 Botni ochish", "ru": "🚀 Открыть бота", "en": "🚀 Open the bot"},
    "ref.head": {
        "uz": "🎁 Do'stlaringizni taklif qiling!",
        "ru": "🎁 Приглашайте друзей!",
        "en": "🎁 Invite your friends!",
    },
    "ref.code_line": {
        "uz": "Taklif kodingiz: <code>{code}</code>",
        "ru": "Ваш код приглашения: <code>{code}</code>",
        "en": "Your invite code: <code>{code}</code>",
    },
    "ref.link_line": {
        "uz": "Sizning shaxsiy havolangiz:\n{link}",
        "ru": "Ваша личная ссылка:\n{link}",
        "en": "Your personal link:\n{link}",
    },
    "ref.no_link": {
        "uz": "(havola olinmadi, birozdan so'ng qayta urining)",
        "ru": "(ссылку получить не удалось, попробуйте позже)",
        "en": "(the link could not be built, try again shortly)",
    },
    "ref.count": {
        "uz": "Siz orqali botga kelganlar: <b>{n}</b>",
        "ru": "Пришли по вашей ссылке: <b>{n}</b>",
        "en": "Joined through you: <b>{n}</b>",
    },
    "ref.unlock_hint": {
        "uz": ("✨ Yana <b>{left}</b> ta odam taklif qilsangiz, o'zingizga chiroyli "
               "kod tanlay olasiz (masalan <code>WHALES</code>)."),
        "ru": ("✨ Пригласите ещё <b>{left}</b> человек — и сможете выбрать себе "
               "красивый код (например <code>WHALES</code>)."),
        "en": ("✨ Invite <b>{left}</b> more people and you can pick your own "
               "nice code (for example <code>WHALES</code>)."),
    },
    "ref.btn_pick": {
        "uz": "✏️ O'z kodimni tanlash", "ru": "✏️ Выбрать свой код",
        "en": "✏️ Pick my own code",
    },
    "ref.locked": {
        "uz": "Bu imkoniyat hali ochilmagan.", "ru": "Эта возможность пока закрыта.",
        "en": "This is not unlocked yet.",
    },
    "ref.ask_code": {
        "uz": ("✏️ Yangi kodingizni yozing.\n\n"
               "• {mn}–{mx} ta belgi\n"
               "• Lotin harflari va raqamlar (masalan <code>WHALES</code>)\n"
               "• Faqat raqamdan iborat bo'lmasin\n\n"
               "⚠️ Kodni o'zgartirsangiz, ESKI kod bilan tarqatilgan havolalar "
               "ishlamay qoladi.\n\nBekor qilish: /bekor"),
        "ru": ("✏️ Напишите свой новый код.\n\n"
               "• от {mn} до {mx} символов\n"
               "• латинские буквы и цифры (например <code>WHALES</code>)\n"
               "• не только из цифр\n\n"
               "⚠️ Если сменить код, СТАРЫЕ разосланные ссылки перестанут "
               "работать.\n\nОтмена: /bekor"),
        "en": ("✏️ Send your new code.\n\n"
               "• {mn}–{mx} characters\n"
               "• Latin letters and digits (for example <code>WHALES</code>)\n"
               "• not digits only\n\n"
               "⚠️ If you change the code, links already shared with the OLD one "
               "stop working.\n\nCancel: /bekor"),
    },
    "ref.err_charset": {
        "uz": "Faqat lotin harflari va raqamlar bo'lishi mumkin (bo'sh joysiz).",
        "ru": "Только латинские буквы и цифры (без пробелов).",
        "en": "Latin letters and digits only (no spaces).",
    },
    "ref.err_len": {
        "uz": "Uzunligi {mn} dan {mx} tagacha bo'lsin.",
        "ru": "Длина должна быть от {mn} до {mx} символов.",
        "en": "The length must be between {mn} and {mx}.",
    },
    "ref.err_digits": {
        "uz": "Faqat raqamdan iborat bo'lmasin — kamida bitta harf qo'shing.",
        "ru": "Код не может состоять только из цифр — добавьте хотя бы одну букву.",
        "en": "It cannot be digits only — add at least one letter.",
    },
    "ref.err_banned": {
        "uz": "Bu so'z band. Boshqasini tanlang.",
        "ru": "Это слово занято. Выберите другое.",
        "en": "That word is reserved. Pick another one.",
    },
    "ref.retry": {
        "uz": "❌ {err}\n\nQayta yozing yoki /bekor.",
        "ru": "❌ {err}\n\nНапишите ещё раз или /bekor.",
        "en": "❌ {err}\n\nSend it again or /bekor.",
    },
    "ref.save_failed": {
        "uz": "Saqlab bo'lmadi, birozdan so'ng qayta urining.",
        "ru": "Не удалось сохранить, попробуйте чуть позже.",
        "en": "Could not save it, try again shortly.",
    },
    "ref.taken": {
        "uz": "❌ Bu kod band. Boshqasini yozing yoki /bekor.",
        "ru": "❌ Этот код занят. Напишите другой или /bekor.",
        "en": "❌ That code is taken. Send another one or /bekor.",
    },
    "ref.changed": {
        "uz": "✅ Kodingiz o'zgartirildi: <code>{code}</code>\n\nYangi havolangiz:\n<code>{link}</code>",
        "ru": "✅ Код изменён: <code>{code}</code>\n\nВаша новая ссылка:\n<code>{link}</code>",
        "en": "✅ Your code is now: <code>{code}</code>\n\nYour new link:\n<code>{link}</code>",
    },
    "cmd.cancelled": {
        "uz": "❌ Bekor qilindi.", "ru": "❌ Отменено.", "en": "❌ Cancelled.",
    },

    # --- /setup (guruhni ro'yxatdan o'tkazish) ---
    "su.group_only": {
        "uz": "Bu buyruq faqat guruh ichida ishlaydi.",
        "ru": "Эта команда работает только внутри группы.",
        "en": "This command only works inside a group.",
    },
    "su.check_failed": {
        "uz": "Guruh a'zoligini tekshirib bo'lmadi.",
        "ru": "Не удалось проверить членство в группе.",
        "en": "Could not check the group membership.",
    },
    "su.admin_only": {
        "uz": "Faqat guruh admini /setup qila oladi.",
        "ru": "Команду /setup может выполнить только админ группы.",
        "en": "Only a group admin can run /setup.",
    },
    "su.already": {
        "uz": "Bu guruh allaqachon ro'yxatdan o'tgan: {name}",
        "ru": "Эта группа уже зарегистрирована: {name}",
        "en": "This group is already registered: {name}",
    },
    "su.have_other": {
        "uz": ("Sizda allaqachon boshqa guruh bor: \"{name}\". "
               "Har bir admin faqat bitta guruhni boshqara oladi."),
        "ru": ("У вас уже есть другая группа: «{name}». "
               "Один админ может вести только одну группу."),
        "en": ("You already have another group: \"{name}\". "
               "Each admin can run only one group."),
    },
    "su.done": {
        "uz": ("✅ \"{name}\" workspace sifatida ro'yxatdan o'tdi!\n"
               "Endi botga shaxsiy xabar yozib (/start) signal kirita olasiz."),
        "ru": ("✅ «{name}» зарегистрирована как рабочее пространство!\n"
               "Теперь можно писать сигналы боту в личном чате (/start)."),
        "en": ("✅ \"{name}\" is registered as a workspace!\n"
               "You can now send signals to the bot in private (/start)."),
    },
    "su.group_ws_only": {
        "uz": "Bu buyruq faqat guruh workspace uchun ishlaydi.",
        "ru": "Эта команда работает только для группового рабочего пространства.",
        "en": "This command only works for a group workspace.",
    },
    "su.not_registered": {
        "uz": "Bu guruh hali ro'yxatdan o'tmagan — /setup yozing.",
        "ru": "Эта группа ещё не зарегистрирована — напишите /setup.",
        "en": "This group is not registered yet — type /setup.",
    },
    # --- Kanal ulash ---
    # Kanal GURUHDAN farqli ulanadi: kanal postlari ANONIM (`from_user`
    # yo'q), ya'ni kanal ichida `/setup` yozilsa buni kim yozganini bilib
    # bo'lmaydi. Shuning uchun bot admin qilingan payt (Telegram bizga kim
    # qo'shganini aytadi) shaxsiy chatga tasdiqlash tugmasi yuboriladi.
    "ch.offer": {
        "uz": ("📢 Siz botni <b>{name}</b> kanaliga admin qilib qo'shdingiz.\n\n"
               "Shu kanalni workspace sifatida ulaymizmi? Ulangach signallar "
               "shu kanalga chiqadi va natijalar signal postiga javob "
               "sifatida yoziladi."),
        "ru": ("📢 Вы добавили бота администратором в канал <b>{name}</b>.\n\n"
               "Подключить этот канал как рабочее пространство? После этого "
               "сигналы будут публиковаться в нём, а результаты — ответом на "
               "пост сигнала."),
        "en": ("📢 You added the bot as an admin to the channel <b>{name}</b>.\n\n"
               "Connect this channel as a workspace? Signals will then be "
               "posted there, and results written as replies to the signal "
               "post."),
    },
    "ch.offer_yes": {
        "uz": "✅ Ha, ulash", "ru": "✅ Да, подключить", "en": "✅ Yes, connect",
    },
    "ch.offer_no": {
        "uz": "❌ Kerak emas", "ru": "❌ Не нужно", "en": "❌ No thanks",
    },
    "ch.cancelled": {
        "uz": ("Bekor qilindi. Fikringiz o'zgarsa, botni kanalda qaytadan "
               "admin qiling — taklif yana keladi."),
        "ru": ("Отменено. Если передумаете — снова назначьте бота "
               "администратором канала, предложение придёт заново."),
        "en": ("Cancelled. If you change your mind, make the bot a channel "
               "admin again — the offer will come back."),
    },
    "ch.have_other": {
        "uz": ("Sizda allaqachon ulangan kanal bor: \"{name}\". "
               "Har bir admin bitta guruh va bitta kanalni boshqara oladi."),
        "ru": ("У вас уже подключён канал: «{name}». Один админ может вести "
               "одну группу и один канал."),
        "en": ("You already have a connected channel: \"{name}\". Each admin "
               "can run one group and one channel."),
    },
    "ch.gone": {
        "uz": ("Kanalga kirib bo'lmadi. Bot hali ham kanal admini ekanini "
               "tekshiring."),
        "ru": ("Не удалось получить доступ к каналу. Проверьте, что бот "
               "всё ещё администратор канала."),
        "en": ("Could not reach the channel. Check that the bot is still a "
               "channel admin."),
    },
    "ch.admin_only": {
        "uz": "Faqat kanal admini uni ulay oladi.",
        "ru": "Подключить канал может только его администратор.",
        "en": "Only a channel admin can connect it.",
    },
    "ch.done": {
        "uz": ("✅ <b>{name}</b> kanali workspace sifatida ulandi!\n"
               "Endi botga shaxsiy xabar yozib (/start) signal kirita olasiz."),
        "ru": ("✅ Канал <b>{name}</b> подключён как рабочее пространство!\n"
               "Теперь можно писать сигналы боту в личном чате (/start)."),
        "en": ("✅ The channel <b>{name}</b> is connected as a workspace!\n"
               "You can now send signals to the bot in private (/start)."),
    },
    "ch.steps": {
        "uz": ("\n\n📢 <b>Kanal</b> ham xuddi shunday ulanadi, faqat "
               "<code>/setup</code> yozish shart emas: {mention} kanalga "
               "<b>admin</b> qilib qo'shsangiz, bot o'zi shu yerda "
               "tasdiqlash tugmasini yuboradi."),
        "ru": ("\n\n📢 <b>Канал</b> подключается так же, только "
               "<code>/setup</code> писать не нужно: добавьте {mention} "
               "в канал <b>администратором</b>, и бот сам пришлёт сюда "
               "кнопку подтверждения."),
        "en": ("\n\n📢 A <b>channel</b> connects the same way, without "
               "<code>/setup</code>: add {mention} to the channel as an "
               "<b>admin</b> and the bot will send you a confirm button "
               "right here."),
    },

    "su.group_admin_only": {
        "uz": "Faqat guruh admini o'zgartira oladi.",
        "ru": "Изменить может только админ группы.",
        "en": "Only a group admin can change this.",
    },

    # --- Ochiq sahifa (/sahifa) ---
    "ws.btn_add_group": {
        "uz": "➕ O'z guruhimni ulash", "ru": "➕ Подключить свою группу",
        "en": "➕ Connect my own group",
    },
    "ws.btn_add_channel": {
        "uz": "📢 Kanalimni ulash", "ru": "📢 Подключить свой канал",
        "en": "📢 Connect my channel",
    },

    # --- Ochiq sahifadagi bo'limlar (yopiq guruhlar / ommaviy kanallar) ---
    # Kanal sahifasidagi katta tugma. `w.join_channel` dan alohida: u
    # bosh ro'yxatdagi kartochka ostida turadi va u yerda qisqa bo'lishi
    # kerak, bu esa sarlavha ostidagi asosiy tugma — `w.join_btn` bilan
    # bir xil shaklda ("→" bilan) bo'lgani tabiiy ko'rinadi.

    "web.off": {
        "uz": ("🌐 Ochiq sahifa hali yoqilmagan.\n\n"
               "Yoqish uchun: <code>/public on</code> yozing — so'rov moderatorga "
               "boradi. Tasdiqlangach guruhingiz uchun jonli havola paydo bo'ladi: "
               "unda statistika, equity grafigi va savdolar tarixi ko'rinadi."),
        "ru": ("🌐 Публичная страница ещё не включена.\n\n"
               "Чтобы включить, напишите <code>/public on</code> — запрос уйдёт "
               "модератору. После одобрения у группы появится живая ссылка со "
               "статистикой, графиком эквити и историей сделок."),
        "en": ("🌐 The public page is not enabled yet.\n\n"
               "To enable it, type <code>/public on</code> — the request goes to a "
               "moderator. Once approved your group gets a live link with the stats, "
               "the equity chart and the trade history."),
    },
    "web.link": {
        "uz": ("🌐 <b>{name}</b> — ochiq natijalar sahifasi:\n\n<code>{url}</code>\n\n"
               "Bu havolani guruhga pin qilib qo'ysangiz yoki reklamada ulashsangiz "
               "bo'ladi. Sahifa bazadan jonli o'qiladi — har yangi natija o'zi "
               "qo'shiladi, qo'lda yangilash shart emas."),
        "ru": ("🌐 <b>{name}</b> — публичная страница результатов:\n\n"
               "<code>{url}</code>\n\n"
               "Ссылку можно закрепить в группе или использовать в рекламе. Страница "
               "читает данные вживую — каждый новый результат добавляется сам, "
               "обновлять вручную не нужно."),
        "en": ("🌐 <b>{name}</b> — public results page:\n\n<code>{url}</code>\n\n"
               "You can pin this link in the group or share it in ads. The page reads "
               "live from the database — every new result is added by itself, no "
               "manual refresh needed."),
    },
    "web.btn_open": {
        "uz": "🌐 Sahifani ochish", "ru": "🌐 Открыть страницу", "en": "🌐 Open the page",
    },

    # --- /public (reytingda ko'rinish) ---
    "pub.state_off": {"uz": "o'chirilgan 🔒", "ru": "выключено 🔒", "en": "off 🔒"},
    "pub.state_on": {"uz": "yoqilgan ✅", "ru": "включено ✅", "en": "on ✅"},
    "pub.state_wait": {
        "uz": "tasdiqlanishi kutilmoqda ⏳", "ru": "ожидает одобрения ⏳",
        "en": "waiting for approval ⏳",
    },
    "pub.current": {
        "uz": ("\"{name}\" guruhingizning <code>/top</code> reytingida ko'rinishi: "
               "<b>{state}</b>\n\nYoqish: <code>/public on</code>\n"
               "O'chirish: <code>/public off</code>"),
        "ru": ("Показ группы «{name}» в рейтинге <code>/top</code>: <b>{state}</b>\n\n"
               "Включить: <code>/public on</code>\nВыключить: <code>/public off</code>"),
        "en": ("Your group \"{name}\" in the <code>/top</code> ranking: "
               "<b>{state}</b>\n\nEnable: <code>/public on</code>\n"
               "Disable: <code>/public off</code>"),
    },
    "pub.usage": {
        "uz": "Foydalanish: /public on  yoki  /public off",
        "ru": "Использование: /public on  или  /public off",
        "en": "Usage: /public on  or  /public off",
    },
    "pub.off_done": {
        "uz": "🔒 Guruhingiz reytingdan olib tashlandi.",
        "ru": "🔒 Группа убрана из рейтинга.",
        "en": "🔒 Your group was removed from the ranking.",
    },
    "pub.on_done": {
        "uz": "✅ Guruhingiz endi /top reytingida ko'rinadi.",
        "ru": "✅ Ваша группа теперь видна в рейтинге /top.",
        "en": "✅ Your group now shows in the /top ranking.",
    },
    "pub.ch_min": {
        "uz": ("🚫 Kanal reytingga faqat kamida <b>{min}</b> ta obunachi bo'lganda "
               "chiqadi. Hozir: <b>{n}</b>."),
        "ru": ("🚫 Канал попадает в рейтинг только при наличии минимум <b>{min}</b> "
               "подписчиков. Сейчас: <b>{n}</b>."),
        "en": ("🚫 A channel can join the ranking only with at least <b>{min}</b> "
               "subscribers. Now: <b>{n}</b>."),
    },
    "pub.ch_hidden": {
        "uz": ("⚠️ Reytingda ko'rinmayapti: kanalda kamida {min} ta obunachi "
               "bo'lishi kerak (hozir {n}). Yetganda o'zi qaytadi."),
        "ru": ("⚠️ Не отображается в рейтинге: нужно минимум {min} подписчиков "
               "(сейчас {n}). Вернётся автоматически."),
        "en": ("⚠️ Hidden from the ranking: a channel needs at least {min} "
               "subscribers (now {n}). It returns automatically."),
    },
    "pub.requested": {
        "uz": ("⏳ So'rov yuborildi. Guruhingiz moderator tasdig'idan keyin "
               "<code>/top</code> reytingida ko'rinadi."),
        "ru": ("⏳ Запрос отправлен. Группа появится в рейтинге <code>/top</code> "
               "после одобрения модератором."),
        "en": ("⏳ Request sent. Your group appears in the <code>/top</code> ranking "
               "once a moderator approves it."),
    },
    "pub.approved_dm": {
        "uz": "✅ Guruhingiz <code>/top</code> reytingida ko'rina boshladi.",
        "ru": "✅ Ваша группа появилась в рейтинге <code>/top</code>.",
        "en": "✅ Your group is now visible in the <code>/top</code> ranking.",
    },
    # --- Turnir (185) ---
    "tr.rules": {
        "uz": ("🏆 <b>Turnir #{id}</b>\n\n"
               "Har bir qatnashchiga alohida turnir depoziti: <b>{dep:,.0f}$</b>\n"
               "Tugaydi: <b>{ends}</b>\n\n"
               "<b>Qoidalar:</b>\n"
               "• Qo'shilgandan keyin shaxsiy jurnalingizda ochgan har bir signal turnirga kiradi.\n"
               "• Har savdoda turnir depozitidan qancha ishlatishni belgilaysiz — bo'sh summadan oshmaydi.\n"
               "• Summa signal ochilgach {min} daqiqa ichida (limit hali to'lmagan bo'lsa — to'lguncha) "
               "kiritiladi va keyin o'zgarmaydi.\n"
               "• Turnir tugaganda ochiq pozitsiyalar joriy narxda hisoblanadi.\n"
               "• Reyting ochiq sahifada — u yerda ismingiz (@username) ko'rinadi."),
        "ru": ("🏆 <b>Турнир #{id}</b>\n\n"
               "Отдельный турнирный депозит каждому участнику: <b>{dep:,.0f}$</b>\n"
               "Окончание: <b>{ends}</b>\n\n"
               "<b>Правила:</b>\n"
               "• Каждый сигнал, открытый в личном журнале после вступления, идёт в турнир.\n"
               "• В каждой сделке вы указываете сумму из турнирного депозита — не больше свободной.\n"
               "• Сумму можно указать в течение {min} мин после открытия сигнала (для лимитки — "
               "пока она не исполнилась), потом она не меняется.\n"
               "• По окончании открытые позиции считаются по текущей цене.\n"
               "• Рейтинг на открытой странице — там видно ваше имя (@username)."),
        "en": ("🏆 <b>Tournament #{id}</b>\n\n"
               "Separate tournament deposit for each player: <b>{dep:,.0f}$</b>\n"
               "Ends: <b>{ends}</b>\n\n"
               "<b>Rules:</b>\n"
               "• Every signal you open in your personal journal after joining counts.\n"
               "• For each trade you set an amount from the tournament deposit — no more than what's free.\n"
               "• The amount is set within {min} min after the signal opens (for a limit order — "
               "until it fills) and can't be changed later.\n"
               "• When the tournament ends, open positions are valued at the current price.\n"
               "• The ranking is on the public page — your name (@username) is shown there."),
    },
    "tr.btn_join": {"uz": "✅ Qatnashaman", "ru": "✅ Участвую", "en": "✅ Join"},
    "tr.joined": {
        "uz": ("✅ Siz turnirdasiz! Endi shaxsiy jurnalingizga signal kiriting — "
               "har birida turnir summasi so'raladi."),
        "ru": ("✅ Вы в турнире! Теперь вносите сигналы в личный журнал — "
               "для каждого бот спросит турнирную сумму."),
        "en": ("✅ You're in! Now add signals to your personal journal — "
               "the bot will ask for a tournament amount for each."),
    },
    "tr.need_personal": {
        "uz": "Turnirda faqat shaxsiy jurnal orqali qatnashiladi. Menyudan «🔄» bilan shaxsiy jurnalingizga o'ting.",
        "ru": "В турнире участвуют только через личный журнал. Переключитесь на него кнопкой «🔄» в меню.",
        "en": "Tournaments are played from your personal journal. Switch to it with «🔄» in the menu.",
    },
    "tr.me": {
        "uz": ("🏆 <b>Turnir #{id}</b> — tugaydi {ends}\n\n"
               "O'rningiz: <b>{rank}</b> / {n}\n"
               "Natija: <b>{eq:,.2f}$</b> ({ret:+.2f}%)\n"
               "Savdolar: {trades} · foydali: {wins}\n"
               "Bo'sh turnir depoziti: <b>{free:,.2f}$</b>\n\n"
               "Reyting har 5 daqiqada yangilanadi."),
        "ru": ("🏆 <b>Турнир #{id}</b> — до {ends}\n\n"
               "Ваше место: <b>{rank}</b> / {n}\n"
               "Результат: <b>{eq:,.2f}$</b> ({ret:+.2f}%)\n"
               "Сделок: {trades} · прибыльных: {wins}\n"
               "Свободный турнирный депозит: <b>{free:,.2f}$</b>\n\n"
               "Рейтинг обновляется каждые 5 минут."),
        "en": ("🏆 <b>Tournament #{id}</b> — ends {ends}\n\n"
               "Your place: <b>{rank}</b> / {n}\n"
               "Result: <b>{eq:,.2f}$</b> ({ret:+.2f}%)\n"
               "Trades: {trades} · winning: {wins}\n"
               "Free tournament deposit: <b>{free:,.2f}$</b>\n\n"
               "The ranking updates every 5 minutes."),
    },
    "tr.btn_page": {"uz": "🌐 Reyting sahifasi", "ru": "🌐 Страница рейтинга", "en": "🌐 Ranking page"},
    "tr.amt_head": {
        "uz": ("🏆 <b>Turnir</b> — #{sid} {sym} uchun turnir depozitidan qancha ishlatasiz?\n"
               "Balans: <b>{bal:,.2f}$</b> · bo'sh: <b>{free:,.2f}$</b>\n\n"
               "Tugmani bosing yoki summani yozing (masalan <code>100</code>).\n"
               "⏱ Savdo ochilgach {min} daqiqa ichida — keyin o'zgartirib bo'lmaydi."),
        "ru": ("🏆 <b>Турнир</b> — сколько из турнирного депозита на #{sid} {sym}?\n"
               "Баланс: <b>{bal:,.2f}$</b> · свободно: <b>{free:,.2f}$</b>\n\n"
               "Нажмите кнопку или напишите сумму (например <code>100</code>).\n"
               "⏱ В течение {min} мин после открытия сделки — потом изменить нельзя."),
        "en": ("🏆 <b>Tournament</b> — how much of the tournament deposit for #{sid} {sym}?\n"
               "Balance: <b>{bal:,.2f}$</b> · free: <b>{free:,.2f}$</b>\n\n"
               "Tap a button or type an amount (e.g. <code>100</code>).\n"
               "⏱ Within {min} min after the trade opens — it can't be changed later."),
    },
    "tr.btn_skip": {"uz": "➖ Turnirga hisoblanmasin", "ru": "➖ Не учитывать в турнире",
                    "en": "➖ Don't count in tournament"},
    "tr.amt_saved": {
        "uz": "✅ Turnir: #{sid} uchun <b>{amt:,.2f}$</b> belgilandi.",
        "ru": "✅ Турнир: для #{sid} указано <b>{amt:,.2f}$</b>.",
        "en": "✅ Tournament: <b>{amt:,.2f}$</b> set for #{sid}.",
    },
    "tr.skipped": {"uz": "➖ #{sid} turnir natijasiga ta'sir qilmaydi.",
                   "ru": "➖ #{sid} не влияет на результат турнира.",
                   "en": "➖ #{sid} won't affect your tournament result."},
    "tr.err_closed": {"uz": "Turnir yakunlangan yoki bu savdo turnirga kirmaydi.",
                      "ru": "Турнир завершён или эта сделка не в турнире.",
                      "en": "The tournament is over or this trade isn't in it."},
    "tr.err_already": {"uz": "Bu savdoning turnir summasi allaqachon belgilangan.",
                       "ru": "Турнирная сумма этой сделки уже указана.",
                       "en": "This trade's tournament amount is already set."},
    "tr.err_late": {"uz": "⏱ Kech: summa faqat savdo ochilgach {min} daqiqa ichida kiritiladi.",
                    "ru": "⏱ Поздно: сумму можно указать только в течение {min} мин после открытия.",
                    "en": "⏱ Too late: the amount can only be set within {min} min after opening."},
    "tr.err_amount": {"uz": "Summa musbat son bo'lishi kerak.", "ru": "Сумма должна быть положительной.",
                      "en": "The amount must be a positive number."},
    "tr.err_over": {"uz": "Bo'sh turnir depozitidan oshib ketdi. Bo'sh: {free:,.2f}$",
                    "ru": "Больше свободного турнирного депозита. Свободно: {free:,.2f}$",
                    "en": "More than the free tournament deposit. Free: {free:,.2f}$"},
    "tr.final_dm": {
        "uz": ("🏁 <b>Turnir #{id} yakunlandi!</b>\n\n"
               "Sizning o'rningiz: <b>{rank}</b> / {n}\n"
               "Yakuniy natija: <b>{eq:,.2f}$</b> ({ret:+.2f}%)"),
        "ru": ("🏁 <b>Турнир #{id} завершён!</b>\n\n"
               "Ваше место: <b>{rank}</b> / {n}\n"
               "Итог: <b>{eq:,.2f}$</b> ({ret:+.2f}%)"),
        "en": ("🏁 <b>Tournament #{id} is over!</b>\n\n"
               "Your place: <b>{rank}</b> / {n}\n"
               "Final result: <b>{eq:,.2f}$</b> ({ret:+.2f}%)"),
    },
    "adm.btn_tourney": {"uz": "🏆 Turnir", "ru": "🏆 Турнир", "en": "🏆 Tournament"},
    "adm.t_none": {"uz": "🏆 <b>Turnir</b>\n\nHozir faol turnir yo'q.",
                   "ru": "🏆 <b>Турнир</b>\n\nСейчас активного турнира нет.",
                   "en": "🏆 <b>Tournament</b>\n\nNo active tournament right now."},
    "adm.t_last": {"uz": "Oxirgi: #{id} — {n} qatnashchi, g'olib {who} ({ret:+.2f}%)",
                   "ru": "Последний: #{id} — {n} участн., победитель {who} ({ret:+.2f}%)",
                   "en": "Last: #{id} — {n} players, winner {who} ({ret:+.2f}%)"},
    "adm.t_btn_new": {"uz": "▶️ Yangi turnir boshlash", "ru": "▶️ Начать новый турнир",
                      "en": "▶️ Start a new tournament"},
    "adm.t_ask": {
        "uz": ("Turnir depozitini ($) va muddatini (kun) bitta xabarda yozing.\n"
               "Masalan: <code>1000 30</code> — har bir qatnashchiga 1000$, 30 kun."),
        "ru": ("Напишите в одном сообщении турнирный депозит ($) и длительность (дней).\n"
               "Например: <code>1000 30</code> — каждому по 1000$, 30 дней."),
        "en": ("Send the tournament deposit ($) and duration (days) in one message.\n"
               "E.g. <code>1000 30</code> — 1000$ per player, 30 days."),
    },
    "adm.t_bad": {"uz": "Tushunmadim. Masalan: <code>1000 30</code> (depozit 10–1 000 000, muddat 1–365 kun).",
                  "ru": "Не понял. Например: <code>1000 30</code> (депозит 10–1 000 000, 1–365 дней).",
                  "en": "Didn't get it. E.g. <code>1000 30</code> (deposit 10–1,000,000, 1–365 days)."},
    "adm.t_confirm": {
        "uz": ("🏆 <b>Yangi turnir</b>\nDepozit: <b>{dep:,.0f}$</b> har bir qatnashchiga\n"
               "Muddat: <b>{days}</b> kun (tugaydi {ends})\n\n"
               "Boshlaysizmi? Boshlangach shaxsiy jurnallarda «🏆 Turnir» tugmasi chiqadi."),
        "ru": ("🏆 <b>Новый турнир</b>\nДепозит: <b>{dep:,.0f}$</b> каждому участнику\n"
               "Длительность: <b>{days}</b> дн. (до {ends})\n\n"
               "Начать? После старта в личных журналах появится кнопка «🏆 Турнир»."),
        "en": ("🏆 <b>New tournament</b>\nDeposit: <b>{dep:,.0f}$</b> per player\n"
               "Duration: <b>{days}</b> days (ends {ends})\n\n"
               "Start? After that, personal journals get a «🏆 Tournament» button."),
    },
    "adm.t_btn_go": {"uz": "✅ Boshlash", "ru": "✅ Начать", "en": "✅ Start"},
    "adm.t_btn_cancel": {"uz": "❌ Bekor qilish", "ru": "❌ Отмена", "en": "❌ Cancel"},
    "adm.t_started": {
        "uz": "✅ Turnir #{id} boshlandi! E'lon qilish uchun «📣 Xabar yuborish»dan foydalaning.",
        "ru": "✅ Турнир #{id} начался! Для анонса используйте «📣 Рассылку».",
        "en": "✅ Tournament #{id} started! Use «📣 Broadcast» to announce it.",
    },
    "adm.t_exists": {"uz": "Faol turnir allaqachon bor.", "ru": "Активный турнир уже есть.",
                     "en": "There is already an active tournament."},
    "adm.t_active": {
        "uz": ("🏆 <b>Turnir #{id}</b> — faol\nDepozit: {dep:,.0f}$ · qatnashchilar: {n}\n"
               "Boshlangan: {start} · tugaydi: {ends}\n\n{top}"),
        "ru": ("🏆 <b>Турнир #{id}</b> — активен\nДепозит: {dep:,.0f}$ · участников: {n}\n"
               "Начало: {start} · конец: {ends}\n\n{top}"),
        "en": ("🏆 <b>Tournament #{id}</b> — active\nDeposit: {dep:,.0f}$ · players: {n}\n"
               "Started: {start} · ends: {ends}\n\n{top}"),
    },
    "adm.t_top_empty": {"uz": "Hali qatnashchi yo'q.", "ru": "Участников пока нет.",
                        "en": "No players yet."},
    "adm.t_btn_refresh": {"uz": "🔄 Yangilash", "ru": "🔄 Обновить", "en": "🔄 Refresh"},
    "adm.t_btn_end": {"uz": "⏹ Hozir yakunlash", "ru": "⏹ Завершить сейчас", "en": "⏹ End now"},
    "adm.t_end_ask": {
        "uz": "Turnir #{id} ni hozir yakunlaysizmi? Ochiq pozitsiyalar joriy narxda hisoblanadi.",
        "ru": "Завершить турнир #{id} сейчас? Открытые позиции будут посчитаны по текущей цене.",
        "en": "End tournament #{id} now? Open positions will be valued at the current price.",
    },
    "adm.t_btn_end_ok": {"uz": "✅ Ha, yakunlash", "ru": "✅ Да, завершить", "en": "✅ Yes, end it"},
    "adm.t_ended": {"uz": "🏁 Turnir #{id} yakunlandi. G'olib: {who} ({ret:+.2f}%)",
                    "ru": "🏁 Турнир #{id} завершён. Победитель: {who} ({ret:+.2f}%)",
                    "en": "🏁 Tournament #{id} is over. Winner: {who} ({ret:+.2f}%)"},
    "adm.t_ended_empty": {"uz": "🏁 Turnir #{id} yakunlandi (qatnashchi bo'lmadi).",
                          "ru": "🏁 Турнир #{id} завершён (участников не было).",
                          "en": "🏁 Tournament #{id} is over (no players)."},
    "df.tour_title": {"uz": "Dip Funded turniri — $100\u00a0000 sovrin",
                      "ru": "Турнир Dip Funded — призы $100\u00a0000",
                      "en": "Dip Funded tournament — $100,000 in prizes"},
    "df.tour_live": {"uz": "Davom etmoqda · {end} gacha", "ru": "Идёт · до {end}",
                     "en": "Live · until {end}"},
    "df.tour_soon": {"uz": "Start: {start}", "ru": "Старт: {start}", "en": "Starts: {start}"},
    "df.tour_place": {"uz": "{n}-o'rin", "ru": "{n}-е место", "en": "#{n}"},
    "df.tour_btn": {"uz": "Qatnashish", "ru": "Участвовать", "en": "Join"},
    "df.tour_board": {"uz": "Reyting", "ru": "Рейтинг", "en": "Leaderboard"},

    # --- Menyudagi reyting tugmalari (183) ---
    "menu.top_off": {"uz": "🏆 Topga chiqarish", "ru": "🏆 Вывести в топ", "en": "🏆 Add to top"},
    "menu.top_on": {"uz": "🏆 Topda ✅", "ru": "🏆 В топе ✅", "en": "🏆 In top ✅"},
    "menu.top_wait": {"uz": "🏆 Top: kutilmoqda ⏳", "ru": "🏆 Топ: ожидает ⏳",
                      "en": "🏆 Top: pending ⏳"},
    "menu.join_set": {"uz": "🔗 Qo'shilish havolasini qo'yish", "ru": "🔗 Поставить ссылку для вступления",
                      "en": "🔗 Set join link"},
    "menu.join_ok": {"uz": "🔗 Qo'shilish: ulangan ✅", "ru": "🔗 Вступление: подключено ✅",
                     "en": "🔗 Join: connected ✅"},
    "top.status": {
        "uz": "🏆 \"{name}\" — <code>/top</code> reytingida: <b>{state}</b>",
        "ru": "🏆 «{name}» — в рейтинге <code>/top</code>: <b>{state}</b>",
        "en": "🏆 “{name}” — in the <code>/top</code> ranking: <b>{state}</b>",
    },
    "top.join_public": {
        "uz": "🌐 Ochiq (@{u}) — qo'shilish tugmasi avtomatik, sozlash shart emas.",
        "ru": "🌐 Открытая (@{u}) — кнопка вступления автоматическая, настраивать не нужно.",
        "en": "🌐 Public (@{u}) — the join button is automatic, nothing to set up.",
    },
    "top.join_pm": {
        "uz": "🔗 Qo'shilish tugmasi: @{bot} (Pay Members to'lov boti)",
        "ru": "🔗 Кнопка вступления: @{bot} (платёжный бот Pay Members)",
        "en": "🔗 Join button: @{bot} (Pay Members payment bot)",
    },
    "top.join_none": {
        "uz": ("🔒 Yopiq guruhingizga hali qo'shilish tugmasi yo'q — reytingdagi "
               "odamlar qanday kirishni bilmaydi. Uni Pay Members to'lov boti "
               "orqali ulang."),
        "ru": ("🔒 У вашей закрытой группы пока нет кнопки вступления — люди из "
               "рейтинга не узнают, как попасть. Подключите её через платёжного "
               "бота Pay Members."),
        "en": ("🔒 Your private group has no join button yet — people from the "
               "ranking won't know how to get in. Connect it via a Pay Members "
               "payment bot."),
    },
    "top.btn_off": {"uz": "🔒 Topdan olib tashlash", "ru": "🔒 Убрать из топа",
                    "en": "🔒 Remove from top"},
    "top.btn_join_off": {"uz": "❌ Qo'shilish tugmasini olib tashlash",
                         "ru": "❌ Убрать кнопку вступления",
                         "en": "❌ Remove the join button"},
    "pub.rejected_dm": {
        "uz": ("🚫 Guruhingiz <code>/top</code> reytingiga qo'shilmadi. "
               "Guruh nomi yoki havolasini to'g'rilab, qayta urinib ko'ring."),
        "ru": ("🚫 Группа не добавлена в рейтинг <code>/top</code>. Исправьте название "
               "или ссылку группы и попробуйте снова."),
        "en": ("🚫 Your group was not added to the <code>/top</code> ranking. Fix the "
               "group name or link and try again."),
    },
    "top.empty": {
        "uz": ("Hali hech qanday ochiq guruh reytingda yo'q.\n\n"
               "Guruh admini bo'lsangiz, guruhingizni ko'rsatish uchun "
               "<code>/public on</code> yozing."),
        "ru": ("В рейтинге пока нет ни одной публичной группы.\n\n"
               "Если вы админ группы, напишите <code>/public on</code>, чтобы "
               "показать её."),
        "en": ("No public group is in the ranking yet.\n\n"
               "If you are a group admin, type <code>/public on</code> to show yours."),
    },

    # --- /havola ("Qo'shilish" tugmasi — faqat Pay Members boti, 182) ---
    "inv.linked": {
        "uz": ("✅ \"{name}\" uchun «Qo'shilish» tugmasi ulandi: @{bot}\n\n"
               "Ochiq sahifada va <code>/top</code> reytingida tugma shu to'lov "
               "botiga olib boradi — u obunani sotadi va guruhga qo'shadi.\n\n"
               "O'chirish: <code>/havola off</code>"),
        "ru": ("✅ Кнопка «Вступить» для «{name}» подключена: @{bot}\n\n"
               "На открытой странице и в рейтинге <code>/top</code> кнопка ведёт "
               "в этого платёжного бота — он продаёт подписку и добавляет в группу.\n\n"
               "Убрать: <code>/havola off</code>"),
        "en": ("✅ The “Join” button for “{name}” is connected: @{bot}\n\n"
               "On the public page and in the <code>/top</code> ranking the button "
               "leads to this payment bot — it sells the subscription and adds "
               "people to the group.\n\nRemove it: <code>/havola off</code>"),
    },
    "inv.need_pm": {
        "uz": ("🔒 \"{name}\" — yopiq guruh. Unga «Qo'shilish» tugmasi faqat "
               "<b>Pay Members</b> orqali yaratilgan to'lov boti bilan qo'yiladi.\n\n"
               "Guruhni Trade Controller'ga ulash bepul — bu faqat qo'shilish "
               "tugmasi uchun.\n\n"
               "1. {url} saytida to'lov botingizni yarating va shu guruhni ulang\n"
               "2. Bot faollashgach, bu yerda qayta <code>/havola</code> yozing"),
        "ru": ("🔒 «{name}» — закрытая группа. Кнопку «Вступить» можно поставить "
               "только с платёжным ботом, созданным через <b>Pay Members</b>.\n\n"
               "Подключить группу к Trade Controller — бесплатно, это условие "
               "только для кнопки вступления.\n\n"
               "1. Создайте платёжного бота на {url} и подключите эту группу\n"
               "2. Когда бот активен, снова напишите здесь <code>/havola</code>"),
        "en": ("🔒 “{name}” is a private group. A “Join” button can only point to "
               "a payment bot created with <b>Pay Members</b>.\n\n"
               "Connecting the group to Trade Controller is free — this applies "
               "only to the join button.\n\n"
               "1. Create your payment bot at {url} and connect this group\n"
               "2. Once the bot is active, type <code>/havola</code> here again"),
    },
    "inv.public": {
        "uz": ("🌐 \"{name}\" ochiq (@{u}) — «Qo'shilish» tugmasi uning ommaviy "
               "manziliga avtomatik chiqadi, hech narsa sozlash shart emas."),
        "ru": ("🌐 «{name}» открытая (@{u}) — кнопка «Вступить» автоматически "
               "ведёт на её публичный адрес, настраивать ничего не нужно."),
        "en": ("🌐 “{name}” is public (@{u}) — the “Join” button automatically "
               "points to its public address, nothing to set up."),
    },
    "inv.unavailable": {
        "uz": "⚠️ Pay Members bilan hozir bog'lanib bo'lmadi. Birozdan keyin qayta urinib ko'ring.",
        "ru": "⚠️ Сейчас не удалось связаться с Pay Members. Попробуйте чуть позже.",
        "en": "⚠️ Couldn't reach Pay Members right now. Please try again a bit later.",
    },
    "inv.revoked": {
        "uz": ("ℹ️ \"{name}\" uchun Pay Members boti (@{bot}) endi faol emas — "
               "«Qo'shilish» tugmasi olib tashlandi. Bot qayta faollashgach "
               "<code>/havola</code> yozing."),
        "ru": ("ℹ️ Бот Pay Members (@{bot}) для «{name}» больше не активен — "
               "кнопка «Вступить» убрана. Когда бот снова заработает, напишите "
               "<code>/havola</code>."),
        "en": ("ℹ️ The Pay Members bot (@{bot}) for “{name}” is no longer active — "
               "the “Join” button was removed. Once the bot is active again, "
               "type <code>/havola</code>."),
    },
    "inv.off_done": {
        "uz": "🔒 «Qo'shilish» tugmasi o'chirildi.", "ru": "🔒 Кнопка «Вступить» убрана.",
        "en": "🔒 The “Join” button was removed.",
    },

    # --- /hisobot (kunlik yakun sozlamasi) ---
    "dg.owner_only": {
        "uz": "Bu sozlamani faqat egasi o'zgartira oladi.",
        "ru": "Эту настройку может менять только владелец.",
        "en": "Only the owner can change this setting.",
    },
    "dg.state_on": {
        "uz": "yoqilgan, har kuni <b>{h:02d}:00</b>",
        "ru": "включён, каждый день в <b>{h:02d}:00</b>",
        "en": "on, every day at <b>{h:02d}:00</b>",
    },
    "dg.state_off": {"uz": "o'chirilgan", "ru": "выключен", "en": "off"},
    "dg.where_group": {"uz": "guruhga", "ru": "в группу", "en": "to the group"},
    "dg.where_here": {"uz": "shu yerga", "ru": "сюда", "en": "here"},
    "dg.settings": {
        "uz": ("📊 Kunlik hisobot: {state}\n\n"
               "Yoqish: <code>/hisobot 21</code> (mahalliy vaqt, 0–23)\n"
               "O'chirish: <code>/hisobot off</code>\n\n"
               "Belgilangan soatda {where} kun yakuni chiqadi: nechta signal "
               "yopildi, winrate, umumiy natija, eng yaxshi juftlik."),
        "ru": ("📊 Ежедневный отчёт: {state}\n\n"
               "Включить: <code>/hisobot 21</code> (местное время, 0–23)\n"
               "Выключить: <code>/hisobot off</code>\n\n"
               "В указанный час {where} придут итоги дня: сколько сигналов "
               "закрыто, винрейт, общий результат, лучшая пара."),
        "en": ("📊 Daily report: {state}\n\n"
               "Enable: <code>/hisobot 21</code> (local time, 0–23)\n"
               "Disable: <code>/hisobot off</code>\n\n"
               "At that hour the wrap-up goes {where}: how many signals closed, "
               "the win rate, the overall result and the best pair."),
    },
    "dg.turned_off": {
        "uz": "📊 Kunlik hisobot o'chirildi.", "ru": "📊 Ежедневный отчёт выключен.",
        "en": "📊 The daily report is off.",
    },
    "dg.bad_hour": {
        "uz": "Soat 0 dan 23 gacha bo'lishi kerak. Masalan: /hisobot 21",
        "ru": "Час должен быть от 0 до 23. Например: /hisobot 21",
        "en": "The hour must be between 0 and 23. For example: /hisobot 21",
    },
    "dg.turned_on": {
        "uz": ("✅ Kunlik hisobot yoqildi — har kuni <b>{h:02d}:00</b> da ({tz}) "
               "{where} chiqadi.\n\n"
               "<i>Bugun yopilgan signal bo'lmasa post yuborilmaydi.</i>"),
        "ru": ("✅ Ежедневный отчёт включён — каждый день в <b>{h:02d}:00</b> ({tz}) "
               "{where}.\n\n"
               "<i>Если за день не закрыт ни один сигнал, пост не отправляется.</i>"),
        "en": ("✅ Daily report enabled — every day at <b>{h:02d}:00</b> ({tz}) it goes "
               "{where}.\n\n"
               "<i>If no signal closed that day, nothing is posted.</i>"),
    },

    # --- Pozitsiya hajmi (alloc) ---
    # ── Pozitsiya hajmi: depozit chegarasi ────────────────────────────
    # Hajm so'raladigan ekran. Ilgari bu matnlar `alloc_prompt()` ichida
    # qatorga qadalgan va faqat o'zbekcha edi — funksiyada `lang`
    # parametri yo'qligi uchun `test_lang_mix` auditi ham uni ko'rmasdi
    # (167-banddagi equity/PDF bilan bir xil tuzoq).
    # ── Signalni ikkinchi workspace'ga nusxalash ──────────────────────
    "man.btn_copy_ch": {
        "uz": "📢 Kanalga ham qo'shish",
        "ru": "📢 Добавить и в канал",
        "en": "📢 Add to the channel too",
    },
    "man.btn_copy_gr": {
        "uz": "👥 Guruhga ham qo'shish",
        "ru": "👥 Добавить и в группу",
        "en": "👥 Add to the group too",
    },
    "cp.done": {
        "uz": ("✅ <b>#{sid}</b> «{name}» natijasiga ham qo'shildi "
               "(u yerda <code>#{new}</code>).\n\n"
               "Ikkovi bir vaqtda va bir xil natija bilan yopiladi."),
        "ru": ("✅ <b>#{sid}</b> добавлен и в результаты «{name}» "
               "(там <code>#{new}</code>).\n\n"
               "Оба закроются одновременно и с одинаковым результатом."),
        "en": ("✅ <b>#{sid}</b> was added to “{name}” as well "
               "(<code>#{new}</code> there).\n\n"
               "Both close at the same time with the same result."),
    },
    "app.cp_done": {
        "uz": "✅ «{name}» natijasiga ham qo'shildi (#{new}). Ikkovi bir xil natija bilan yopiladi.",
        "ru": "✅ Добавлено и в «{name}» (#{new}). Оба закроются с одинаковым результатом.",
        "en": "✅ Added to “{name}” too (#{new}). Both close with the same result.",
    },
    "app.cp_fail": {
        "uz": "✅ «{name}» natijasiga qo'shildi (#{new}), lekin u yerga post yuborilmadi — bot yoza olmadi.",
        "ru": "✅ Добавлено в «{name}» (#{new}), но пост туда не ушёл — бот не смог написать.",
        "en": "✅ Added to “{name}” (#{new}), but the post failed — the bot could not write there.",
    },
    "cp.already": {
        "uz": "Bu signal «{name}» ga allaqachon qo'shilgan.",
        "ru": "Этот сигнал уже добавлен в «{name}».",
        "en": "This signal is already in “{name}”.",
    },
    "cp.closed": {
        "uz": "Faqat OCHIQ signalni qo'shish mumkin — bu allaqachon yopilgan.",
        "ru": "Добавить можно только ОТКРЫТЫЙ сигнал — этот уже закрыт.",
        "en": "Only an OPEN signal can be added — this one is already closed.",
    },
    "cp.posted_fail": {
        "uz": ("✅ Natijaga qo'shildi, lekin «{name}» ga xabar yuborilmadi "
               "(bot u yerda yoza olmadi). Natija baribir sanaladi."),
        "ru": ("✅ Добавлено в результаты, но сообщение в «{name}» не ушло "
               "(бот не смог там написать). Результат всё равно считается."),
        "en": ("✅ Added to the results, but the post to “{name}” failed "
               "(the bot could not write there). The result still counts."),
    },
    "al.head": {
        "uz": "💰 <b>#{sid} {sym}</b> — pozitsiya hajmi",
        "ru": "💰 <b>#{sid} {sym}</b> — размер позиции",
        "en": "💰 <b>#{sid} {sym}</b> — position size",
    },
    "al.deposit_line": {
        "uz": "Depozit: <b>{dep:,.2f}</b>",
        "ru": "Депозит: <b>{dep:,.2f}</b>",
        "en": "Deposit: <b>{dep:,.2f}</b>",
    },
    "al.dist_line": {
        "uz": " · Stopgacha: <b>{dist:.2f}%</b>",
        "ru": " · До стопа: <b>{dist:.2f}%</b>",
        "en": " · To stop: <b>{dist:.2f}%</b>",
    },
    "al.pick_risk": {
        "uz": "Xavf darajasini tanlang — hajm o'zi hisoblanadi:",
        "ru": "Выберите уровень риска — размер посчитается сам:",
        "en": "Pick a risk level — the size is calculated for you:",
    },
    "al.capped": {
        "uz": "<i>Hajm bo'sh depozitdan oshmaydi (spot, leverage yo'q) — cheklandi.</i>",
        "ru": "<i>Размер не превышает свободный депозит (спот, без плеча) — ограничено.</i>",
        "en": "<i>Size cannot exceed the available deposit (spot, no leverage) — capped.</i>",
    },
    "al.or_type": {
        "uz": "Yoki summani o'zingiz yozing (masalan <code>100</code>).",
        "ru": "Или впишите сумму сами (например <code>100</code>).",
        "en": "Or type the amount yourself (for example <code>100</code>).",
    },
    "al.btn_skip": {
        "uz": "⏭ O'tkazib yuborish",
        "ru": "⏭ Пропустить",
        "en": "⏭ Skip",
    },
    # Kiritilgan summa bo'sh depozitdan oshib ketgan holat.
    "al.over": {
        "uz": ("⚠️ <b>Depozit yetmaydi</b>\n\n"
               "Siz kiritdingiz: <b>{amt:,.2f}</b>\n"
               "Bo'sh depozit: <b>{free:,.2f}</b>\n\n"
               "Umumiy depozit: {dep:,.2f}\n"
               "Ochiq pozitsiyalarda: {busy:,.2f}\n\n"
               "Yetishmayapti: <b>{need:,.2f}</b>"),
        "ru": ("⚠️ <b>Депозита не хватает</b>\n\n"
               "Вы ввели: <b>{amt:,.2f}</b>\n"
               "Свободный депозит: <b>{free:,.2f}</b>\n\n"
               "Общий депозит: {dep:,.2f}\n"
               "В открытых позициях: {busy:,.2f}\n\n"
               "Не хватает: <b>{need:,.2f}</b>"),
        "en": ("⚠️ <b>Not enough deposit</b>\n\n"
               "You entered: <b>{amt:,.2f}</b>\n"
               "Available deposit: <b>{free:,.2f}</b>\n\n"
               "Total deposit: {dep:,.2f}\n"
               "In open positions: {busy:,.2f}\n\n"
               "Short by: <b>{need:,.2f}</b>"),
    },
    # Tugmada YETISHMAGAN qism turadi, kiritilgan summa emas: depozit
    # aynan pozitsiya sig'adigan darajaga ko'tariladi va ortiqcha pul
    # bo'sh qolib ketmaydi. `need` bosilgan PAYTDA qayta hisoblanadi —
    # tugma ko'rsatilgandan keyin boshqa pozitsiya ochilgan bo'lishi
    # mumkin, shuning uchun yorliqdagi son taxminiy ko'rsatkich.
    "al.btn_topup": {
        "uz": "➕ Umumiy depozitga {need:,.0f} qo'shish",
        "ru": "➕ Добавить {need:,.0f} к общему депозиту",
        "en": "➕ Add {need:,.0f} to the total deposit",
    },
    "al.btn_other": {
        "uz": "✏️ Boshqa summani kiritish",
        "ru": "✏️ Ввести другую сумму",
        "en": "✏️ Enter a different amount",
    },
    "al.topped": {
        "uz": ("✅ Depozitga <b>{need:,.2f}</b> qo'shildi: "
               "<b>{old:,.2f}</b> → <b>{dep:,.2f}</b>\n"
               "Pozitsiya hajmi: <b>{amt:,.2f}</b>"),
        "ru": ("✅ К депозиту добавлено <b>{need:,.2f}</b>: "
               "<b>{old:,.2f}</b> → <b>{dep:,.2f}</b>\n"
               "Размер позиции: <b>{amt:,.2f}</b>"),
        "en": ("✅ Added <b>{need:,.2f}</b> to the deposit: "
               "<b>{old:,.2f}</b> → <b>{dep:,.2f}</b>\n"
               "Position size: <b>{amt:,.2f}</b>"),
    },
    "al.ask_again": {
        "uz": "Yangi summani yozing. Bo'sh depozit: <b>{free:,.2f}</b>",
        "ru": "Впишите новую сумму. Свободный депозит: <b>{free:,.2f}</b>",
        "en": "Type a new amount. Available deposit: <b>{free:,.2f}</b>",
    },
    "al.expired": {
        "uz": "Bu signal endi mavjud emas yoki hajmi allaqachon belgilangan.",
        "ru": "Этого сигнала уже нет или размер уже задан.",
        "en": "This signal no longer exists or its size is already set.",
    },
    "al.no_deposit": {
        "uz": "Depozit belgilanmagan.", "ru": "Депозит не задан.",
        "en": "No deposit is set.",
    },
    "al.set": {
        "uz": ("✅ #{sid} {sym} — hajm: <b>{amt:,.2f}</b>\n"
               "Stop tegsa yo'qotish: <b>{risk:,.2f}</b> (depozitning {pct:.2f}%)"),
        "ru": ("✅ #{sid} {sym} — объём: <b>{amt:,.2f}</b>\n"
               "Потеря при стопе: <b>{risk:,.2f}</b> ({pct:.2f}% депозита)"),
        "en": ("✅ #{sid} {sym} — size: <b>{amt:,.2f}</b>\n"
               "Loss if the stop hits: <b>{risk:,.2f}</b> ({pct:.2f}% of the deposit)"),
    },
    "al.skipped": {
        "uz": "⏭ O'tkazib yuborildi.", "ru": "⏭ Пропущено.", "en": "⏭ Skipped.",
    },
    "al.bad_amount": {
        "uz": "Noto'g'ri summa. Qayta kiriting yoki ⏭ tugmasini bosing.",
        "ru": "Неверная сумма. Введите снова или нажмите ⏭.",
        "en": "Invalid amount. Enter it again or press ⏭.",
    },

    # --- Jurnalga kiritish (post ostidagi tugmadan) ---
    "jr.not_found": {
        "uz": "❌ <code>{sym}</code> topilmadi. /new yozib qo'lda kiriting.",
        "ru": "❌ <code>{sym}</code> не найден. Введите вручную через /new.",
        "en": "❌ <code>{sym}</code> not found. Use /new to enter it manually.",
    },
    "jr.ask_levels": {
        "uz": ("✅ <b>{sym}</b> — endi yo'nalish va narxlarni yozing (tiker yozish "
               "shart emas), masalan:\n\n"
               "<code>LONG entry 65000 tp 67000 68500 sl 64000</code>\n\n"
               "Yoki qisqa: <code>long 65000 67000 68500 64000</code>\n\n"
               "Bekor qilish uchun /bekor yozing."),
        "ru": ("✅ <b>{sym}</b> — теперь напишите направление и цены (тикер писать не "
               "нужно), например:\n\n"
               "<code>LONG entry 65000 tp 67000 68500 sl 64000</code>\n\n"
               "Или коротко: <code>long 65000 67000 68500 64000</code>\n\n"
               "Для отмены напишите /bekor."),
        "en": ("✅ <b>{sym}</b> — now send the direction and the prices (no ticker "
               "needed), for example:\n\n"
               "<code>LONG entry 65000 tp 67000 68500 sl 64000</code>\n\n"
               "Or short: <code>long 65000 67000 68500 64000</code>\n\n"
               "Send /bekor to cancel."),
    },
    "jr.unreadable": {
        "uz": ("O'qiy olmadim. Namuna: <code>LONG entry 65000 tp 67000 68500 "
               "sl 64000</code>\n\nYoki /bekor yozing."),
        "ru": ("Не смог прочитать. Пример: <code>LONG entry 65000 tp 67000 68500 "
               "sl 64000</code>\n\nИли напишите /bekor."),
        "en": ("Could not read that. Example: <code>LONG entry 65000 tp 67000 68500 "
               "sl 64000</code>\n\nOr send /bekor."),
    },
    "ed.unreadable": {
        "uz": "O'qiy olmadim. Yana urinib ko'ring yoki /bekor yozing.",
        "ru": "Не смог прочитать. Попробуйте ещё раз или напишите /bekor.",
        "en": "Could not read that. Try again or send /bekor.",
    },

    # --- Rasm ostidagi signal ---
    "ph.need_caption": {
        "uz": ("Rasm ostiga signalni yozib yuboring, masalan:\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>"),
        "ru": ("Напишите сигнал в подписи к картинке, например:\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>"),
        "en": ("Put the signal in the image caption, for example:\n"
               "<code>BTCUSDT LONG entry 65000 tp 67000 68500 sl 64000</code>"),
    },

    # --- Umumiy ---
    "cmd.cancel_usage": {
        "uz": "Foydalanish: /cancel 12", "ru": "Использование: /cancel 12",
        "en": "Usage: /cancel 12",
    },
    "cmd.cancel_done": {
        "uz": "✅ Bekor qilindi.", "ru": "✅ Отменено.", "en": "✅ Cancelled.",
    },
    "cmd.cancel_gone": {
        "uz": "Topilmadi yoki allaqachon yopilgan.",
        "ru": "Не найдено или уже закрыто.",
        "en": "Not found, or already closed.",
    },
    "err.generic": {
        "uz": ("⚠️ Xatolik yuz berdi (masalan, narx serveriga vaqtincha ulanib "
               "bo'lmadi). Birozdan so'ng qayta urinib ko'ring."),
        "ru": ("⚠️ Произошла ошибка (например, временно нет связи с сервером цен). "
               "Попробуйте чуть позже."),
        "en": ("⚠️ Something went wrong (for example the price server was briefly "
               "unreachable). Please try again shortly."),
    },

    # --- Bosqich (milestone) va noaniq sham (guruhga/egasiga) ---
    "ms.step": {
        "uz": "{mark} <b>#{sid} {sym}</b> — joriy natija: <b>{pnl:+.2f}%</b>",
        "ru": "{mark} <b>#{sid} {sym}</b> — текущий результат: <b>{pnl:+.2f}%</b>",
        "en": "{mark} <b>#{sid} {sym}</b> — running result: <b>{pnl:+.2f}%</b>",
    },
    "ev.ambiguous": {
        "uz": ("⚠️ #{sid} — TP va SL bitta 1m shamda tegdi. Konservativ hisob "
               "ishlatildi (SL). Qo'lda tekshiring."),
        "ru": ("⚠️ #{sid} — TP и SL задеты в одной 1m свече. Взят консервативный "
               "вариант (SL). Проверьте вручную."),
        "en": ("⚠️ #{sid} — TP and SL were both hit in the same 1m candle. The "
               "conservative result (SL) was used. Please check manually."),
    },

    "al.saved_dep": {
        "uz": "✅ Belgilandi: <b>{amt:,.2f}</b> (depozit: {dep:,.2f})",
        "ru": "✅ Записано: <b>{amt:,.2f}</b> (депозит: {dep:,.2f})",
        "en": "✅ Saved: <b>{amt:,.2f}</b> (deposit: {dep:,.2f})",
    },
    "top.footer": {
        "uz": ("Guruhingizni shu reytingda ko'rsatish uchun admin "
               "<code>/public on</code> yozsin.\nGuruh nomini bosilganda o'z "
               "guruhingizga yo'naltirish uchun: <code>/havola</code> (yopiq guruh — "
               "faqat Pay Members to'lov boti orqali)"),
        "ru": ("Чтобы группа попала в этот рейтинг, админ должен написать "
               "<code>/public on</code>.\nЧтобы клик по названию вёл в вашу "
               "группу: <code>/havola</code> (закрытая группа — только через "
               "платёжного бота Pay Members)"),
        "en": ("To show your group in this ranking, its admin should type "
               "<code>/public on</code>.\nTo make the group name link to your "
               "group: <code>/havola</code> (private group — only via a "
               "Pay Members payment bot)"),
    },
    "top.trades": {
        "uz": "{n} savdo", "ru": "{n} сделок", "en": "{n} trades",
    },
    "top.head": {
        "uz": "🏆 <b>Eng yaxshi guruhlar — {month} {y}</b>",
        "ru": "🏆 <b>Лучшие группы — {month} {y}</b>",
        "en": "🏆 <b>Top groups — {month} {y}</b>",
    },

    # --- Ochiq veb sahifa (web.py) ---
    # Sarlavha ATAYLAB "guruhlar" demaydi: pastda ikkita bo'lim bor
    # (yopiq guruhlar / ommaviy kanallar) va kanallar bo'limi ochilganda
    # "guruhlar" sarlavhasi yolg'on bo'lib qolardi.
    "w.tile_closed": {
        "uz": "Yopilgan signallar", "ru": "Закрытых сигналов", "en": "Closed signals",
    },
    "w.tile_winrate": {"uz": "Winrate", "ru": "Винрейт", "en": "Win rate"},
    "w.tile_net_dep": {
        "uz": "Jami natija (depozitga nisbatan)", "ru": "Общий результат (к депозиту)",
        "en": "Total result (vs deposit)",
    },
    "w.tile_net": {
        "uz": "Jami natija", "ru": "Общий результат", "en": "Total result",
    },
    "w.tile_avg_r": {
        "uz": "O'rtacha R", "ru": "Средний R", "en": "Average R",
    },
    # "Oxirgi savdolar" oy kesimida — tab yorliqlari.

    # --- Admin panel (faqat super-adminlar ko'radi) ---
    "adm.home": {
        "uz": "🛠 <b>Admin panel</b>", "ru": "🛠 <b>Админ-панель</b>",
        "en": "🛠 <b>Admin panel</b>",
    },
    "adm.back": {
        "uz": "◀️ Admin panel", "ru": "◀️ Админ-панель", "en": "◀️ Admin panel",
    },
    "adm.btn_stats": {"uz": "📊 Statistika", "ru": "📊 Статистика", "en": "📊 Stats"},
    "adm.btn_refs": {"uz": "🎁 Referrallar", "ru": "🎁 Рефералы", "en": "🎁 Referrals"},
    "adm.btn_groups": {"uz": "👥 Guruhlar", "ru": "👥 Группы", "en": "👥 Groups"},
    "adm.btn_users": {
        "uz": "🙍 Foydalanuvchilar", "ru": "🙍 Пользователи", "en": "🙍 Users",
    },
    "adm.btn_channels": {
        "uz": "🔐 Majburiy obuna", "ru": "🔐 Обязательная подписка",
        "en": "🔐 Required subscription",
    },
    "adm.btn_pending": {
        "uz": "🛡 Tasdiqlar", "ru": "🛡 Заявки", "en": "🛡 Approvals",
    },
    "adm.btn_hashtags": {
        "uz": "📰 MarketTwits hashtaglar", "ru": "📰 Хэштеги MarketTwits",
        "en": "📰 MarketTwits hashtags",
    },
    "adm.btn_broadcast": {
        "uz": "📣 Broadcast", "ru": "📣 Рассылка", "en": "📣 Broadcast",
    },
    "adm.btn_pdf_groups": {
        "uz": "📄 Guruhlar PDF", "ru": "📄 PDF по группам", "en": "📄 Groups PDF",
    },
    "adm.btn_pdf_users": {
        "uz": "📄 Userlar PDF", "ru": "📄 PDF по юзерам", "en": "📄 Users PDF",
    },
    "adm.not_found": {"uz": "Topilmadi.", "ru": "Не найдено.", "en": "Not found."},

    # guruh holati
    "adm.h_no_group": {
        "uz": "guruh biriktirilmagan", "ru": "группа не привязана",
        "en": "no group attached",
    },
    "adm.h_unreachable": {
        "uz": "bog'lanib bo'lmadi ({err})", "ru": "не удалось связаться ({err})",
        "en": "could not reach it ({err})",
    },
    "adm.h_kicked": {
        "uz": "bot guruhdan chiqarilgan", "ru": "бот удалён из группы",
        "en": "the bot was removed from the group",
    },
    "adm.h_not_admin": {
        "uz": "bot admin emas — post/reply ishlamaydi",
        "ru": "бот не админ — посты и ответы не работают",
        "en": "the bot is not an admin — posting and replies do not work",
    },
    "adm.h_ok_n": {
        "uz": "admin • {n} a'zo", "ru": "админ • {n} участн.", "en": "admin • {n} members",
    },
    "adm.h_ok": {"uz": "admin", "ru": "админ", "en": "admin"},

    # guruhlar ro'yxati / kartasi
    "adm.groups_none": {
        "uz": "👥 Hali birorta guruh ulanmagan.", "ru": "👥 Пока не подключена ни одна группа.",
        "en": "👥 No group is connected yet.",
    },
    "adm.groups_head": {
        "uz": "👥 <b>Ulangan guruhlar</b>", "ru": "👥 <b>Подключённые группы</b>",
        "en": "👥 <b>Connected groups</b>",
    },
    # ── Signal kanallari alohida (203) ──
    "adm.btn_sig_channels": {"uz": "📢 Kanallar", "ru": "📢 Каналы", "en": "📢 Channels"},
    "adm.btn_pdf_channels": {"uz": "📄 Kanallar PDF", "ru": "📄 PDF по каналам",
                             "en": "📄 Channels PDF"},
    "adm.channels_none": {
        "uz": "📢 Hali birorta kanal ulanmagan.", "ru": "📢 Пока не подключён ни один канал.",
        "en": "📢 No channel is connected yet.",
    },
    "adm.channels_head": {
        "uz": "📢 <b>Ulangan kanallar</b>", "ru": "📢 <b>Подключённые каналы</b>",
        "en": "📢 <b>Connected channels</b>",
    },
    "adm.kind_count": {
        "uz": " — faol {n}, arxivda {a}", "ru": " — активных {n}, в архиве {a}",
        "en": " — {n} active, {a} archived",
    },
    "adm.back_channels": {"uz": "◀️ Kanallar", "ru": "◀️ Каналы", "en": "◀️ Channels"},
    "adm.checking_channels": {
        "uz": "📢 Kanallar holati tekshirilmoqda…", "ru": "📢 Проверяю состояние каналов…",
        "en": "📢 Checking the channels…",
    },
    "adm.pdfc_title": {
        "uz": "Ulangan kanallar", "ru": "Подключённые каналы", "en": "Connected channels",
    },
    "adm.pdfc_sub": {
        "uz": "Jami {n} ta kanal · {bad} tasida muammo",
        "ru": "Всего каналов: {n} · с проблемами: {bad}",
        "en": "{n} channels in total · {bad} with problems",
    },
    "adm.pdfc_col_channel": {"uz": "Kanal", "ru": "Канал", "en": "Channel"},
    "adm.groups_row": {
        "uz": "{n_sig} signal, {n_view} kuzatuvchi",
        "ru": "{n_sig} сигналов, {n_view} наблюдателей",
        "en": "{n_sig} signals, {n_view} watchers",
    },
    "adm.groups_legend": {
        "uz": "✅ ishlayapti · ⚠️ admin emas · 🚫 chiqarilgan · 📦 arxivlangan",
        "ru": "✅ работает · ⚠️ не админ · 🚫 удалён · 📦 в архиве",
        "en": "✅ working · ⚠️ not admin · 🚫 removed · 📦 archived",
    },
    "adm.pub_ranked": {
        "uz": "✅ reytingda", "ru": "✅ в рейтинге", "en": "✅ in the ranking",
    },
    "adm.pub_waiting": {
        "uz": "⏳ tasdiq kutmoqda", "ru": "⏳ ждёт одобрения", "en": "⏳ awaiting approval",
    },
    "adm.pub_hidden": {"uz": "🔒 yashirin", "ru": "🔒 скрыта", "en": "🔒 hidden"},
    "adm.card_state": {"uz": "Holat", "ru": "Состояние", "en": "State"},
    "adm.card_owner": {"uz": "Egasi", "ru": "Владелец", "en": "Owner"},
    "adm.card_signals": {"uz": "Signallar", "ru": "Сигналов", "en": "Signals"},
    "adm.card_closed_n": {"uz": "yopilgan {n}", "ru": "закрыто {n}", "en": "{n} closed"},
    "adm.card_viewers": {"uz": "Kuzatuvchilar", "ru": "Наблюдатели", "en": "Watchers"},
    "adm.card_deposit": {"uz": "Depozit", "ru": "Депозит", "en": "Deposit"},
    "adm.card_ranking": {"uz": "Reyting", "ru": "Рейтинг", "en": "Ranking"},
    "adm.card_created": {"uz": "Ochilgan", "ru": "Создана", "en": "Created"},
    "adm.card_archived": {
        "uz": "📦 <b>Arxivlangan</b> — reytingda va tanlovda ko'rinmaydi.",
        "ru": "📦 <b>В архиве</b> — не видна в рейтинге и в выборе.",
        "en": "📦 <b>Archived</b> — hidden from the ranking and the switcher.",
    },
    "adm.btn_unarchive": {
        "uz": "♻️ Arxivdan chiqarish", "ru": "♻️ Вернуть из архива",
        "en": "♻️ Unarchive",
    },
    "adm.btn_archive": {
        "uz": "📦 Arxivlash", "ru": "📦 В архив", "en": "📦 Archive",
    },
    "adm.btn_recheck": {
        "uz": "🔄 Holatni tekshirish", "ru": "🔄 Проверить состояние",
        "en": "🔄 Re-check the state",
    },
    "adm.back_groups": {
        "uz": "◀️ Guruhlar", "ru": "◀️ Группы", "en": "◀️ Groups",
    },
    "adm.checking_groups": {
        "uz": "👥 Guruhlar holati tekshirilmoqda…", "ru": "👥 Проверяю состояние групп…",
        "en": "👥 Checking the groups…",
    },

    # foydalanuvchilar
    "adm.users_head": {
        "uz": "🙍 <b>Foydalanuvchilar</b> — jami {n} ta",
        "ru": "🙍 <b>Пользователи</b> — всего {n}",
        "en": "🙍 <b>Users</b> — {n} in total",
    },
    "adm.users_legend": {
        "uz": ("🧑 shaxsiy jurnal · 👑 guruh egasi · 👥 guruhga ulangan · "
               "🎁 taklif qilgan · 🚫 botni bloklagan"),
        "ru": ("🧑 личный журнал · 👑 владелец группы · 👥 подключён к группе · "
               "🎁 приглашал · 🚫 заблокировал бота"),
        "en": ("🧑 personal journal · 👑 group owner · 👥 joined a group · "
               "🎁 invited others · 🚫 blocked the bot"),
    },
    "adm.back_users": {
        "uz": "◀️ Foydalanuvchilar", "ru": "◀️ Пользователи", "en": "◀️ Users",
    },
    "adm.u_personal": {
        "uz": "Shaxsiy jurnal", "ru": "Личный журнал", "en": "Personal journal",
    },
    "adm.u_yes": {"uz": "bor 🧑", "ru": "есть 🧑", "en": "yes 🧑"},
    "adm.u_no": {"uz": "yo'q", "ru": "нет", "en": "no"},
    "adm.u_owns": {
        "uz": "Egalik qiladigan guruhlar 👑:", "ru": "Группы во владении 👑:",
        "en": "Groups they own 👑:",
    },
    "adm.u_owns_no": {
        "uz": "Guruh egasi: yo'q", "ru": "Владелец группы: нет", "en": "Group owner: no",
    },
    "adm.u_joined": {
        "uz": "Ulangan yopiq guruhlar 👥:", "ru": "Подключённые закрытые группы 👥:",
        "en": "Private groups joined 👥:",
    },
    "adm.u_joined_no": {
        "uz": "Ulangan yopiq guruhlar: yo'q",
        "ru": "Подключённые закрытые группы: нет",
        "en": "Private groups joined: none",
    },
    "adm.u_not_member": {
        "uz": " 🚫 a'zo emas", "ru": " 🚫 не участник", "en": " 🚫 not a member",
    },
    "adm.u_uncheckable": {
        "uz": " ❔ tekshirib bo'lmadi", "ru": " ❔ проверить не удалось",
        "en": " ❔ could not check",
    },
    "adm.u_invited": {
        "uz": "Taklif qilgan: <b>{n}</b> ta", "ru": "Пригласил: <b>{n}</b>",
        "en": "Invited: <b>{n}</b>",
    },
    "adm.u_invited_by": {
        "uz": "Kim taklif qilgan: <code>{id}</code>",
        "ru": "Кто пригласил: <code>{id}</code>",
        "en": "Invited by: <code>{id}</code>",
    },
    "adm.u_first": {"uz": "Birinchi", "ru": "Первый раз", "en": "First seen"},
    "adm.u_last": {"uz": "Oxirgi faollik", "ru": "Последняя активность", "en": "Last seen"},
    "adm.btn_live_check": {
        "uz": "🔍 A'zolikni jonli tekshirish", "ru": "🔍 Проверить членство вживую",
        "en": "🔍 Check membership live",
    },
    "adm.checking_member": {
        "uz": "🔍 A'zolik tekshirilmoqda…", "ru": "🔍 Проверяю членство…",
        "en": "🔍 Checking membership…",
    },

    # statistika
    "adm.stats": {
        "uz": ("📊 <b>Statistika</b>\n\n<b>Foydalanuvchilar</b>\n"
               "Jami: <b>{u_total}</b>\n"
               "Yangi: {new1} (24s)  •  {new7} (7 kun)\n"
               "Faol: {act1} (24s)  •  {act7} (7 kun)\n\n"
               "<b>Workspace'lar</b>\n"
               "Guruhlar: <b>{groups}</b>  •  Kanallar: <b>{channels}</b>  •  Shaxsiy: <b>{personals}</b>\n"
               "Guruh kuzatuvchilari: {viewers}\n"
               "Reytingda: {pub_ok} ta (so'rov: {pub_req})\n\n"
               "<b>Signallar</b>\nJami: <b>{s_all}</b>\n"
               "Ochiq: {s_open}  •  Yopilgan: {s_closed}"),
        "ru": ("📊 <b>Статистика</b>\n\n<b>Пользователи</b>\n"
               "Всего: <b>{u_total}</b>\n"
               "Новых: {new1} (24ч)  •  {new7} (7 дней)\n"
               "Активных: {act1} (24ч)  •  {act7} (7 дней)\n\n"
               "<b>Рабочие пространства</b>\n"
               "Групп: <b>{groups}</b>  •  Каналов: <b>{channels}</b>  •  Личных: <b>{personals}</b>\n"
               "Наблюдателей групп: {viewers}\n"
               "В рейтинге: {pub_ok} (заявок: {pub_req})\n\n"
               "<b>Сигналы</b>\nВсего: <b>{s_all}</b>\n"
               "Открытых: {s_open}  •  Закрытых: {s_closed}"),
        "en": ("📊 <b>Stats</b>\n\n<b>Users</b>\n"
               "Total: <b>{u_total}</b>\n"
               "New: {new1} (24h)  •  {new7} (7 days)\n"
               "Active: {act1} (24h)  •  {act7} (7 days)\n\n"
               "<b>Workspaces</b>\n"
               "Groups: <b>{groups}</b>  •  Channels: <b>{channels}</b>  •  Personal: <b>{personals}</b>\n"
               "Group watchers: {viewers}\n"
               "In the ranking: {pub_ok} (requests: {pub_req})\n\n"
               "<b>Signals</b>\nTotal: <b>{s_all}</b>\n"
               "Open: {s_open}  •  Closed: {s_closed}"),
    },
    "adm.refs_head": {
        "uz": "🎁 <b>Referrallar</b>", "ru": "🎁 <b>Рефералы</b>", "en": "🎁 <b>Referrals</b>",
    },
    "adm.refs_total": {
        "uz": "Jami taklif qilinganlar: <b>{n}</b>", "ru": "Всего приглашено: <b>{n}</b>",
        "en": "Invited in total: <b>{n}</b>",
    },
    "adm.refs_none": {
        "uz": "Hali hech kim taklif qilmagan.", "ru": "Пока никто никого не пригласил.",
        "en": "Nobody has invited anyone yet.",
    },
    "adm.refs_top": {
        "uz": "<b>Eng faol takliflovchilar:</b>", "ru": "<b>Самые активные пригласившие:</b>",
        "en": "<b>Most active inviters:</b>",
    },
    "adm.refs_n": {"uz": "{n} ta", "ru": "{n}", "en": "{n}"},

    # majburiy obuna
    "adm.ch_head": {
        "uz": "📢 <b>Majburiy obuna kanallari</b>",
        "ru": "📢 <b>Каналы обязательной подписки</b>",
        "en": "📢 <b>Required subscription channels</b>",
    },
    "adm.ch_note": {
        "uz": ("Botga /start bosgan har bir foydalanuvchi shu kanallarga obuna "
               "bo'lishi shart (adminlar bundan mustasno)."),
        "ru": ("Каждый, кто нажал /start, должен быть подписан на эти каналы "
               "(кроме админов)."),
        "en": ("Everyone who presses /start must be subscribed to these channels "
               "(admins excepted)."),
    },
    "adm.ch_none": {
        "uz": "Hozircha kanal yo'q — majburiy obuna <b>o'chirilgan</b>.",
        "ru": "Каналов пока нет — обязательная подписка <b>выключена</b>.",
        "en": "No channels yet — the required subscription is <b>off</b>.",
    },
    "adm.ch_add_btn": {
        "uz": "➕ Kanal qo'shish", "ru": "➕ Добавить канал", "en": "➕ Add a channel",
    },
    "adm.ch_add": {
        "uz": ("➕ <b>Kanal qo'shish</b>\n\n"
               "Kanal <code>@usernameni</code> yuboring, yoki o'sha kanaldan "
               "istalgan postni shu yerga <b>forward</b> qiling.\n\n"
               "⚠️ Bot o'sha kanalda <b>admin</b> bo'lishi shart — aks holda "
               "obunani tekshirib bo'lmaydi."),
        "ru": ("➕ <b>Добавление канала</b>\n\n"
               "Пришлите <code>@username</code> канала или <b>перешлите</b> сюда "
               "любой пост из него.\n\n"
               "⚠️ Бот должен быть <b>админом</b> в этом канале — иначе подписку "
               "не проверить."),
        "en": ("➕ <b>Add a channel</b>\n\n"
               "Send the channel's <code>@username</code>, or <b>forward</b> any "
               "post from it here.\n\n"
               "⚠️ The bot must be an <b>admin</b> in that channel — otherwise the "
               "subscription cannot be checked."),
    },

    # hashtaglar
    "adm.mth_head": {
        "uz": "📰 <b>MarketTwits — qo'shimcha #hashtaglar</b>",
        "ru": "📰 <b>MarketTwits — дополнительные #хэштеги</b>",
        "en": "📰 <b>MarketTwits — extra #hashtags</b>",
    },
    "adm.mth_note": {
        "uz": ("Bu hashtaglardan biri postda bo'lsa — tiker topilmasa ham "
               "(matn-only) kanalga postlanadi."),
        "ru": ("Если в посте есть один из этих хэштегов — он уйдёт в канал даже "
               "без тикера (только текстом)."),
        "en": ("If a post carries one of these hashtags, it goes to the channel "
               "even with no ticker (text only)."),
    },
    "adm.mth_none": {
        "uz": ("Hozircha yo'q — faqat RESOLVE bo'ladigan tikerli postlar "
               "(masalan #BTC, #AAPL) o'tadi."),
        "ru": ("Пока пусто — проходят только посты с распознаваемым тикером "
               "(например #BTC, #AAPL)."),
        "en": ("Empty for now — only posts with a resolvable ticker (for example "
               "#BTC, #AAPL) pass."),
    },
    "adm.mth_add_btn": {
        "uz": "➕ Hashtag qo'shish", "ru": "➕ Добавить хэштег", "en": "➕ Add a hashtag",
    },
    "adm.mth_add": {
        "uz": ("➕ <b>Hashtag qo'shish</b>\n\n"
               "Bitta yoki bir nechta so'z yuboring (# bilan yoki #siz, "
               "bo'shliq/vergul bilan ajratib) — masalan:\n"
               "<code>geopolitika, hisobot, ETF</code>"),
        "ru": ("➕ <b>Добавление хэштега</b>\n\n"
               "Пришлите одно или несколько слов (с # или без, через пробел или "
               "запятую) — например:\n<code>геополитика, отчёт, ETF</code>"),
        "en": ("➕ <b>Add a hashtag</b>\n\n"
               "Send one or several words (with or without #, separated by spaces "
               "or commas) — for example:\n<code>geopolitics, earnings, ETF</code>"),
    },
    "adm.mth_empty": {
        "uz": "Hashtag topilmadi. Masalan: geopolitika, hisobot",
        "ru": "Хэштег не найден. Например: геополитика, отчёт",
        "en": "No hashtag found. For example: geopolitics, earnings",
    },
    "adm.mth_added": {
        "uz": "✅ Qo'shildi: {tags}", "ru": "✅ Добавлено: {tags}", "en": "✅ Added: {tags}",
    },

    # tasdiqlar
    "adm.pend_none": {
        "uz": "🛡 Tasdiq kutayotgan guruh yo'q. ✅",
        "ru": "🛡 Групп, ждущих одобрения, нет. ✅",
        "en": "🛡 No group is waiting for approval. ✅",
    },
    "adm.pend_n": {
        "uz": "🛡 Tasdiq kutmoqda: <b>{n}</b> ta",
        "ru": "🛡 Ждут одобрения: <b>{n}</b>",
        "en": "🛡 Waiting for approval: <b>{n}</b>",
    },

    # --- Broadcast, PDF, kanal qo'shish ---
    "adm.bc_prompt": {
        "uz": ("📣 <b>Broadcast</b>\n\nXabar <b>{n}</b> ta foydalanuvchiga "
               "yuboriladi.\n\nYubormoqchi bo'lgan xabaringizni shu yerga yuboring "
               "— matn, rasm, video, nima bo'lsa ham. Qanday yuborsangiz, xuddi "
               "shundayligicha yetkaziladi.\n\nBekor qilish uchun /bekor yozing."),
        "ru": ("📣 <b>Рассылка</b>\n\nСообщение уйдёт <b>{n}</b> "
               "пользователям.\n\nПришлите сюда то, что хотите разослать — текст, "
               "картинку, видео, что угодно. Доставится ровно в том же виде.\n\n"
               "Для отмены напишите /bekor."),
        "en": ("📣 <b>Broadcast</b>\n\nThe message goes to <b>{n}</b> users.\n\n"
               "Send here whatever you want to broadcast — text, an image, a video, "
               "anything. It is delivered exactly as you sent it.\n\n"
               "Send /bekor to cancel."),
    },
    "adm.bc_breakdown": {
        "uz": ("👥 Jami foydalanuvchilar: <b>{total}</b>\n"
               "✉️ Yozish mumkin: <b>{ok}</b>\n"
               "🚫 Botni bloklagan: {blocked}\n"
               "👀 Botga /start bosmagan (faqat guruhda ko'rilgan): {nodm}\n"
               "<i>Telegram bot /start bosmagan odamga birinchi bo'lib yoza olmaydi.</i>"),
        "ru": ("👥 Всего пользователей: <b>{total}</b>\n"
               "✉️ Можно написать: <b>{ok}</b>\n"
               "🚫 Заблокировали бота: {blocked}\n"
               "👀 Не нажимали /start (видны только в группе): {nodm}\n"
               "<i>Telegram не позволяет боту писать первым тем, кто не нажал /start.</i>"),
        "en": ("👥 Total users: <b>{total}</b>\n"
               "✉️ Reachable: <b>{ok}</b>\n"
               "🚫 Blocked the bot: {blocked}\n"
               "👀 Never pressed /start (seen in groups only): {nodm}\n"
               "<i>Telegram does not let a bot message someone who never pressed /start.</i>"),
    },
    "w.tile_liqs": {"uz": "Likvidatsiya", "ru": "Ликвидации", "en": "Liquidations"},
    "st.liqs": {"uz": "💥 Likvidatsiya: <b>{n}</b> ta ({pct:.0f}% savdolar)",
                "ru": "💥 Ликвидаций: <b>{n}</b> ({pct:.0f}% сделок)",
                "en": "💥 Liquidations: <b>{n}</b> ({pct:.0f}% of trades)"},
    "st.kind_spot": {"uz": "📊 <b>Spot</b>", "ru": "📊 <b>Спот</b>", "en": "📊 <b>Spot</b>"},
    "st.kind_fut": {"uz": "⚡ <b>Futures</b> (foizlar leveraj bilan)", "ru": "⚡ <b>Фьючерсы</b> (проценты с плечом)",
                    "en": "⚡ <b>Futures</b> (percentages with leverage)"},
    "top.fut_head": {"uz": "⚡ <b>Futures top</b> (leveraj bilan)", "ru": "⚡ <b>Фьючерсный топ</b> (с плечом)",
                     "en": "⚡ <b>Futures top</b> (with leverage)"},
    "dep.pick": {"uz": "💰 <b>Depozit</b> — {name}\nQaysi depozit?",
                 "ru": "💰 <b>Депозит</b> — {name}\nКакой депозит?",
                 "en": "💰 <b>Deposit</b> — {name}\nWhich deposit?"},
    "dep.btn_spot": {"uz": "📊 Spot", "ru": "📊 Спот", "en": "📊 Spot"},
    "dep.btn_fut": {"uz": "⚡ Futures", "ru": "⚡ Фьючерсы", "en": "⚡ Futures"},
    "fdep.block": {
        "uz": "⚡ <b>Futures depoziti</b> (spotdan alohida): <b>{v:,.2f}</b>\nO'zgartirish: <code>/fdepozit 1000</code>",
        "ru": "⚡ <b>Фьючерсный депозит</b> (отдельно от спота): <b>{v:,.2f}</b>\nИзменить: <code>/fdepozit 1000</code>",
        "en": "⚡ <b>Futures deposit</b> (separate from spot): <b>{v:,.2f}</b>\nChange: <code>/fdepozit 1000</code>",
    },
    "fdep.block_unset": {
        "uz": "⚡ <b>Futures depoziti</b> (spotdan alohida): belgilanmagan.\nO'rnatish: <code>/fdepozit 1000</code>",
        "ru": "⚡ <b>Фьючерсный депозит</b> (отдельно от спота): не задан.\nЗадать: <code>/fdepozit 1000</code>",
        "en": "⚡ <b>Futures deposit</b> (separate from spot): not set.\nSet: <code>/fdepozit 1000</code>",
    },
    "fdep.updated": {
        "uz": "✅ Futures depoziti: <b>{v:,.2f}</b>. Futures signallar hajmi (marja) shundan olinadi.",
        "ru": "✅ Фьючерсный депозит: <b>{v:,.2f}</b>. Объём (маржа) фьючерсных сигналов берётся из него.",
        "en": "✅ Futures deposit: <b>{v:,.2f}</b>. Futures signal size (margin) is taken from it.",
    },
    "ev.liq": {
        "uz": "💥 <b>#{sid} {sym}</b> — likvidatsiya @ <b>{p}</b> ({lev}x)\nYakuniy: <b>{pnl:+.2f}%</b>",
        "ru": "💥 <b>#{sid} {sym}</b> — ликвидация @ <b>{p}</b> ({lev}x)\nИтог: <b>{pnl:+.2f}%</b>",
        "en": "💥 <b>#{sid} {sym}</b> — liquidated @ <b>{p}</b> ({lev}x)\nFinal: <b>{pnl:+.2f}%</b>",
    },
    "sig.liq": {"uz": "Likvidatsiya", "ru": "Ликвидация", "en": "Liquidation"},
    "err.sl_liq": {
        "uz": "Stop likvidatsiya narxidan ({liq}) narida — {lev}x leverajda pozitsiya stopga yetmasdan likvidatsiya bo'ladi. Stopni yaqinroq qo'ying yoki leverajni kamaytiring.",
        "ru": "Стоп дальше цены ликвидации ({liq}) — при {lev}x позиция ликвидируется раньше стопа. Поставьте стоп ближе или уменьшите плечо.",
        "en": "Stop is beyond the liquidation price ({liq}) — at {lev}x the position is liquidated before the stop. Move the stop closer or lower the leverage.",
    },
    "wiz.step_kind": {
        "uz": "<b>{sym}</b> — savdo turi?", "ru": "<b>{sym}</b> — тип сделки?",
        "en": "<b>{sym}</b> — trade type?",
    },
    "wiz.kind_spot": {"uz": "📊 Spot", "ru": "📊 Спот", "en": "📊 Spot"},
    "wiz.kind_fut": {"uz": "⚡ Futures", "ru": "⚡ Фьючерс", "en": "⚡ Futures"},
    "wiz.kind_picked": {"uz": "✅ Tur: {label}", "ru": "✅ Тип: {label}", "en": "✅ Type: {label}"},
    "wiz.step_lev": {
        "uz": "⚡ <b>Leveraj</b>ni tanlang:",
        "ru": "⚡ Выберите <b>плечо</b>:",
        "en": "⚡ Pick the <b>leverage</b>:",
    },
    "wiz.lev_manual": {"uz": "✍️ Qo'lda kiritish", "ru": "✍️ Ввести вручную", "en": "✍️ Enter manually"},
    "wiz.lev_type": {"uz": "Leverajni son bilan yozing (2–{max}), masalan <code>15</code>:",
                     "ru": "Напишите плечо числом (2–{max}), например <code>15</code>:",
                     "en": "Type the leverage as a number (2–{max}), e.g. <code>15</code>:"},
    "wiz.bad_lev": {"uz": "Leveraj 2 dan {max} gacha butun son bo'lsin.",
                    "ru": "Плечо — целое число от 2 до {max}.",
                    "en": "Leverage must be a whole number from 2 to {max}."},
    "sig.promo": {"uz": "Trade Controller orqali", "ru": "через Trade Controller",
                  "en": "from Trade Controller"},
    "adm.bc_album": {
        "uz": "🖼 Albom: <b>{k}</b> ta rasm/video — hammasi bitta post bo'lib boradi.",
        "ru": "🖼 Альбом: <b>{k}</b> фото/видео — уйдут одним постом.",
        "en": "🖼 Album: <b>{k}</b> photos/videos — sent as one post.",
    },
    "adm.bc_confirm": {
        "uz": ("⬆️ Shu xabar <b>{n}</b> ta foydalanuvchiga yuboriladi.\n"
               "Taxminiy vaqt: ~{sec} soniya.\nOchiq ilovalarda ham chiqadi (web, kompyuter, mobil).\n\nTasdiqlaysizmi?"),
        "ru": ("⬆️ Это сообщение уйдёт <b>{n}</b> пользователям.\n"
               "Примерное время: ~{sec} секунд.\nПоявится и в приложениях (веб, компьютер, мобильное).\n\nПодтверждаете?"),
        "en": ("⬆️ This message goes to <b>{n}</b> users.\n"
               "Estimated time: ~{sec} seconds.\nIt also appears in the apps (web, desktop, mobile).\n\nConfirm?"),
    },
    "adm.bc_yes": {
        "uz": "✅ Ha, yuborilsin", "ru": "✅ Да, отправить", "en": "✅ Yes, send it",
    },
    "adm.bc_no": {
        "uz": "❌ Bekor qilish", "ru": "❌ Отменить", "en": "❌ Cancel",
    },
    "adm.bc_lost": {
        "uz": "Yuboriladigan xabar topilmadi — qaytadan boshlang.",
        "ru": "Сообщение для рассылки не найдено — начните заново.",
        "en": "The message to broadcast was not found — start again.",
    },
    "adm.bc_started": {
        "uz": "📣 Yuborish boshlandi — tugagach hisobot keladi.",
        "ru": "📣 Рассылка началась — по завершении придёт отчёт.",
        "en": "📣 The broadcast started — a report arrives when it finishes.",
    },
    "adm.bc_done": {
        "uz": ("📣 <b>Broadcast tugadi</b>\n\n✅ Yuborildi: <b>{sent}</b>\n"
               "🚫 Bloklaganlar: {blocked}\n"
               "📭 Botni ishga tushirmagan (faqat guruhda): {unreach}\n"
               "⚠️ Boshqa xato: {failed}\n\nJami: {total}"),
        "ru": ("📣 <b>Рассылка завершена</b>\n\n✅ Отправлено: <b>{sent}</b>\n"
               "🚫 Заблокировали: {blocked}\n"
               "📭 Не запускали бота (только в группе): {unreach}\n"
               "⚠️ Другие ошибки: {failed}\n\nВсего: {total}"),
        "en": ("📣 <b>Broadcast finished</b>\n\n✅ Sent: <b>{sent}</b>\n"
               "🚫 Blocked the bot: {blocked}\n"
               "📭 Never started the bot (group only): {unreach}\n"
               "⚠️ Other errors: {failed}\n\nTotal: {total}"),
    },
    "adm.pdf_making": {
        "uz": "📄 Tayyorlanmoqda…", "ru": "📄 Готовлю…", "en": "📄 Preparing…",
    },

    # --- Kanal qo'shish, /tuzat, /qaytar, /pending ---
    "adm.ch_unknown": {
        "uz": "Kanalni aniqlab bo'lmadi. @username yuboring yoki kanaldan post forward qiling.",
        "ru": "Не удалось определить канал. Пришлите @username или перешлите пост из канала.",
        "en": "Could not identify the channel. Send its @username or forward a post from it.",
    },
    "adm.ch_notfound": {
        "uz": ("❌ Kanal topilmadi. @username to'g'riligini va botning o'sha kanalda "
               "admin ekanini tekshiring."),
        "ru": ("❌ Канал не найден. Проверьте @username и то, что бот админ в этом "
               "канале."),
        "en": ("❌ Channel not found. Check the @username and that the bot is an admin "
               "there."),
    },
    "adm.ch_warn_notadmin": {
        "uz": ("\n\n⚠️ <b>Diqqat:</b> bot bu kanalda admin emas — obuna tekshiruvi "
               "ishlamaydi. Botni kanalga admin qilib qo'shing."),
        "ru": ("\n\n⚠️ <b>Внимание:</b> бот не админ в этом канале — проверка "
               "подписки работать не будет. Сделайте бота админом."),
        "en": ("\n\n⚠️ <b>Note:</b> the bot is not an admin in this channel — the "
               "subscription check will not work. Make the bot an admin there."),
    },
    "adm.ch_warn_unknown": {
        "uz": ("\n\n⚠️ <b>Diqqat:</b> botning kanaldagi holatini tekshirib bo'lmadi. "
               "Bot kanalda admin ekaniga ishonch hosil qiling."),
        "ru": ("\n\n⚠️ <b>Внимание:</b> не удалось проверить статус бота в канале. "
               "Убедитесь, что бот там админ."),
        "en": ("\n\n⚠️ <b>Note:</b> the bot's status in the channel could not be "
               "checked. Make sure it is an admin there."),
    },
    "adm.ch_added": {
        "uz": "✅ Qo'shildi: <b>{name}</b>", "ru": "✅ Добавлен: <b>{name}</b>",
        "en": "✅ Added: <b>{name}</b>",
    },
    "adm.fix_head": {
        "uz": "🛠 <b>Signallarni tuzatish</b> — {name}",
        "ru": "🛠 <b>Правка сигналов</b> — {name}",
        "en": "🛠 <b>Fixing signals</b> — {name}",
    },
    "adm.fix_last_n": {
        "uz": "Oxirgi {n} ta", "ru": "Последние {n}", "en": "Last {n}",
    },
    "adm.fix_off_n": {
        "uz": " · {n} tasi hisobdan chiqarilgan", "ru": " · {n} исключено из статистики",
        "en": " · {n} excluded from the stats",
    },
    "adm.fix_note": {
        "uz": ("Tugmani bosing — signal statistikadan olib tashlanadi. Qayta bossangiz "
               "qaytariladi. Hech narsa o'chirilmaydi."),
        "ru": ("Нажмите кнопку — сигнал уйдёт из статистики. Нажмёте ещё раз — "
               "вернётся. Ничего не удаляется."),
        "en": ("Press a button — the signal leaves the stats. Press again and it comes "
               "back. Nothing is deleted."),
    },
    "adm.fix_none": {
        "uz": "Signal topilmadi{what}.", "ru": "Сигналы не найдены{what}.",
        "en": "No signal found{what}.",
    },
    "adm.fix_by": {
        "uz": " <code>{sym}</code> bo'yicha", "ru": " по <code>{sym}</code>",
        "en": " for <code>{sym}</code>",
    },
    "adm.fix_btn_off": {
        "uz": "🚫 chiqarish", "ru": "🚫 исключить", "en": "🚫 exclude",
    },
    "adm.fix_btn_on": {
        "uz": "↩️ qaytarish", "ru": "↩️ вернуть", "en": "↩️ restore",
    },
    "adm.fix_done_off": {
        "uz": "Hisobdan chiqarildi.", "ru": "Исключено из статистики.",
        "en": "Excluded from the stats.",
    },
    "adm.fix_done_on": {
        "uz": "Qaytarildi.", "ru": "Возвращено.", "en": "Restored.",
    },
    "adm.ws_not_found": {
        "uz": "Workspace topilmadi.", "ru": "Рабочее пространство не найдено.",
        "en": "Workspace not found.",
    },
    "adm.reopen_usage": {
        "uz": "Foydalanish: /qaytar <signal ID>", "ru": "Использование: /qaytar <ID сигнала>",
        "en": "Usage: /qaytar <signal ID>",
    },
    "adm.reopen_nan": {
        "uz": "Signal ID raqam bo'lishi kerak.", "ru": "ID сигнала должен быть числом.",
        "en": "The signal ID must be a number.",
    },
    "adm.reopen_gone": {
        "uz": ("#{sid} topilmadi yoki allaqachon ochiq (faqat YOPILGAN signalni "
               "qaytarish mumkin)."),
        "ru": ("#{sid} не найден или уже открыт (вернуть можно только ЗАКРЫТЫЙ "
               "сигнал)."),
        "en": ("#{sid} was not found, or it is already open (only a CLOSED signal can "
               "be reopened)."),
    },
    "adm.reopen_done": {
        "uz": ("↩️ <b>#{sid} {sym}</b> — ACTIVE holatiga qaytarildi.\nStop xavfsiz "
               "boshlang'ich qiymatga tushirildi, TP/SL kuzatuvi hozirdan davom etadi."),
        "ru": ("↩️ <b>#{sid} {sym}</b> — возвращён в ACTIVE.\nСтоп сброшен к "
               "безопасному начальному значению, отслеживание TP/SL продолжается."),
        "en": ("↩️ <b>#{sid} {sym}</b> — reopened as ACTIVE.\nThe stop was reset to its "
               "safe initial value; TP/SL tracking continues from now."),
    },

    # --- /karta, /charttest, /refhavola, Telethon login (hammasi admin) ---
    "adm.card_usage": {
        "uz": "Foydalanish: <code>/karta 142</code> — signal raqami.",
        "ru": "Использование: <code>/karta 142</code> — номер сигнала.",
        "en": "Usage: <code>/karta 142</code> — the signal number.",
    },
    "adm.card_no_sig": {
        "uz": "#{sid} topilmadi.", "ru": "#{sid} не найден.", "en": "#{sid} not found.",
    },
    "adm.card_not_yours": {
        "uz": "Bu signal sizniki emas.", "ru": "Этот сигнал не ваш.",
        "en": "This signal is not yours.",
    },
    "adm.card_open": {
        "uz": "#{sid} hali yopilmagan — karta yopilgandan keyin tayyor bo'ladi.",
        "ru": "#{sid} ещё не закрыт — карточка появится после закрытия.",
        "en": "#{sid} is not closed yet — the card is ready once it closes.",
    },
    "adm.card_drawing": {
        "uz": "🎨 Karta chizilyapti…", "ru": "🎨 Рисую карточку…",
        "en": "🎨 Drawing the card…",
    },
    "adm.card_failed": {
        "uz": "Kartani yasab bo'lmadi.", "ru": "Не удалось собрать карточку.",
        "en": "The card could not be built.",
    },
    "adm.card_caption": {
        "uz": "#{sid} {sym} — ulashish uchun", "ru": "#{sid} {sym} — чтобы поделиться",
        "en": "#{sid} {sym} — for sharing",
    },
    "adm.ct_no_channel": {
        "uz": "NEWS_CHANNEL_ID sozlanmagan.", "ru": "NEWS_CHANNEL_ID не задан.",
        "en": "NEWS_CHANNEL_ID is not set.",
    },
    "adm.ct_usage": {
        "uz": "Foydalanish: /charttest TLM", "ru": "Использование: /charttest TLM",
        "en": "Usage: /charttest TLM",
    },
    "adm.ct_no_symbol": {
        "uz": "Tiker topilmadi (kripto/aksiya/forex — hech birida): {sym}",
        "ru": "Тикер не найден (ни в крипто, ни в акциях, ни в форекс): {sym}",
        "en": "Ticker not found (neither crypto, stocks nor forex): {sym}",
    },
    "adm.ct_drawing": {
        "uz": "⏳ {sym} ({market}) — grafik chizilyapti...",
        "ru": "⏳ {sym} ({market}) — рисую график...",
        "en": "⏳ {sym} ({market}) — drawing the chart...",
    },
    "adm.ct_failed": {
        "uz": ("Grafik chizib bo'lmadi — bu tikerda so'nggi shamlar topilmadi "
               "(bozor yopiq bo'lishi ham mumkin)."),
        "ru": ("Не удалось построить график — свежих свечей по тикеру нет "
               "(рынок может быть закрыт)."),
        "en": ("The chart could not be drawn — no recent candles for this ticker "
               "(the market may be closed)."),
    },
    "adm.rl_current": {
        "uz": ("Joriy MEXC referal havola: {cur}\n\n"
               "Belgilash: <code>/refhavola https://www.mexc.com/register?inviteCode=XXX</code>\n"
               "Agar havolada <code>{{symbol}}</code> bo'lsa, u postdagi juftlik bilan "
               "(masalan BTC_USDT) almashtiriladi.\nO'chirish: <code>/refhavola off</code>"),
        "ru": ("Текущая реферальная ссылка MEXC: {cur}\n\n"
               "Задать: <code>/refhavola https://www.mexc.com/register?inviteCode=XXX</code>\n"
               "Если в ссылке есть <code>{{symbol}}</code>, он заменяется парой из поста "
               "(например BTC_USDT).\nУбрать: <code>/refhavola off</code>"),
        "en": ("Current MEXC referral link: {cur}\n\n"
               "Set it: <code>/refhavola https://www.mexc.com/register?inviteCode=XXX</code>\n"
               "If the link contains <code>{{symbol}}</code>, it is replaced with the pair "
               "from the post (for example BTC_USDT).\nRemove it: <code>/refhavola off</code>"),
    },
    "adm.rl_unset": {
        "uz": "(belgilanmagan)", "ru": "(не задана)", "en": "(not set)",
    },
    "adm.rl_off": {
        "uz": "🔒 Referal havola o'chirildi.", "ru": "🔒 Реферальная ссылка убрана.",
        "en": "🔒 The referral link was removed.",
    },
    "adm.rl_saved": {
        "uz": "✅ Saqlandi:\n{url}", "ru": "✅ Сохранено:\n{url}", "en": "✅ Saved:\n{url}",
    },
    "adm.tg_no_keys": {
        "uz": "TELETHON_API_ID/TELETHON_API_HASH sozlanmagan (Railway o'zgaruvchisi).",
        "ru": "TELETHON_API_ID/TELETHON_API_HASH не заданы (переменные Railway).",
        "en": "TELETHON_API_ID/TELETHON_API_HASH are not set (Railway variables).",
    },
    "adm.tg_login_usage": {
        "uz": "Foydalanish: /tg_login +998901234567",
        "ru": "Использование: /tg_login +998901234567",
        "en": "Usage: /tg_login +998901234567",
    },
    "adm.tg_code_err": {
        "uz": "Kod so'rashda xato — loglarni tekshiring.",
        "ru": "Ошибка при запросе кода — проверьте логи.",
        "en": "Error requesting the code — check the logs.",
    },
    "adm.tg_code_sent": {
        "uz": "Kod yuborildi, Telegram ilovangizni tekshiring. Keyin: /tg_code 12345",
        "ru": "Код отправлен, проверьте приложение Telegram. Затем: /tg_code 12345",
        "en": "The code was sent, check your Telegram app. Then: /tg_code 12345",
    },
    "adm.tg_code_usage": {
        "uz": "Foydalanish: /tg_code 12345", "ru": "Использование: /tg_code 12345",
        "en": "Usage: /tg_code 12345",
    },
    "adm.tg_code_bad": {
        "uz": "Kod xato yoki muddati tugagan — /tg_login bilan qayta boshlang.",
        "ru": "Код неверный или истёк — начните заново с /tg_login.",
        "en": "The code is wrong or expired — start again with /tg_login.",
    },
    "adm.tg_need_pw": {
        "uz": "Akkauntda 2FA parol bor. Yuboring: /tg_password <parol>",
        "ru": "На аккаунте включён 2FA. Пришлите: /tg_password <пароль>",
        "en": "The account has 2FA. Send: /tg_password <password>",
    },
    "adm.tg_pw_usage": {
        "uz": "Foydalanish: /tg_password <parol>", "ru": "Использование: /tg_password <пароль>",
        "en": "Usage: /tg_password <password>",
    },
    "adm.tg_pw_bad": {
        "uz": "Parol xato — qayta urinib ko'ring.", "ru": "Неверный пароль — попробуйте снова.",
        "en": "Wrong password — try again.",
    },
    "adm.tg_ok": {
        "uz": "✅ Login muvaffaqiyatli! MarketTwits endi tinglanmoqda.",
        "ru": "✅ Вход выполнен! MarketTwits теперь прослушивается.",
        "en": "✅ Logged in! MarketTwits is now being listened to.",
    },

    "adm.pub_approved": {
        "uz": "✅ <b>{name}</b> tasdiqlandi — reytingda ko'rinadi.",
        "ru": "✅ <b>{name}</b> одобрена — попадёт в рейтинг.",
        "en": "✅ <b>{name}</b> approved — it shows in the ranking.",
    },
    "adm.pub_rejected": {
        "uz": "🚫 <b>{name}</b> rad etildi — reytingga chiqmaydi.",
        "ru": "🚫 <b>{name}</b> отклонена — в рейтинг не попадёт.",
        "en": "🚫 <b>{name}</b> rejected — it stays out of the ranking.",
    },
    "adm.ct_network": {
        "uz": ("⏱ Tarmoq vaqtincha javob bermadi (Telegram/Railway orasida uzilish). "
               "Qayta urinib ko'ring: /charttest {sym}"),
        "ru": ("⏱ Сеть временно не ответила (обрыв между Telegram и Railway). "
               "Попробуйте снова: /charttest {sym}"),
        "en": ("⏱ The network did not answer (a hiccup between Telegram and Railway). "
               "Try again: /charttest {sym}"),
    },
    "adm.ct_post_failed": {
        "uz": "Kanalga postlab bo'lmadi (bot admin emasmi?).",
        "ru": "Не удалось опубликовать в канал (бот не админ?).",
        "en": "Could not post to the channel (is the bot an admin?).",
    },
    "adm.tgt_usage": {
        "uz": ("Foydalanish: /tg_test <matn>\nMatnda tanish #hashtag bo'lsin, masalan:\n"
               "/tg_test #BTC ETF arizasi tasdiqlandi"),
        "ru": ("Использование: /tg_test <текст>\nВ тексте должен быть знакомый "
               "#хэштег, например:\n/tg_test #BTC заявка на ETF одобрена"),
        "en": ("Usage: /tg_test <text>\nThe text must contain a known #hashtag, for "
               "example:\n/tg_test #BTC the ETF filing was approved"),
    },
    "adm.tgt_running": {
        "uz": "Tekshirilmoqda…", "ru": "Проверяю…", "en": "Checking…",
    },
    "adm.tgt_done": {
        "uz": ("Tayyor. Matndagi #hashtaglardan biri tanish tikerga to'g'ri kelsa — "
               "kanalga postlangan bo'lishi kerak; hech biri topilmasa — hech narsa "
               "chiqmaydi (bu normal, filtr shunday ishlaydi)."),
        "ru": ("Готово. Если один из #хэштегов совпал с известным тикером — пост "
               "должен уйти в канал; если ни один не совпал — ничего не выйдет "
               "(это нормально, так работает фильтр)."),
        "en": ("Done. If one of the #hashtags matched a known ticker, a post should "
               "have gone to the channel; if none matched, nothing is posted (that is "
               "normal — this is how the filter works)."),
    },

    # --- Admin PDF hisobotlari ---
    "adm.pdfg_title": {
        "uz": "Ulangan guruhlar", "ru": "Подключённые группы", "en": "Connected groups",
    },
    "adm.pdfg_sub": {
        "uz": "Jami {n} ta guruh · {bad} tasida muammo",
        "ru": "Всего групп: {n} · с проблемами: {bad}",
        "en": "{n} groups in total · {bad} with problems",
    },
    "adm.pdfg_col_group": {"uz": "Guruh", "ru": "Группа", "en": "Group"},
    "adm.pdfg_col_sig": {"uz": "Signal", "ru": "Сигн.", "en": "Signals"},
    "adm.pdfg_col_closed": {"uz": "Yopilgan", "ru": "Закрыто", "en": "Closed"},
    "adm.pdfg_col_view": {"uz": "Kuzatuv", "ru": "Набл.", "en": "Watch"},
    "adm.pdfg_col_state": {"uz": "Holat", "ru": "Состояние", "en": "State"},
    "adm.st_ok": {"uz": "ishlayapti", "ru": "работает", "en": "working"},
    "adm.st_notadmin": {"uz": "admin emas", "ru": "не админ", "en": "not admin"},
    "adm.st_kicked": {"uz": "chiqarilgan", "ru": "удалён", "en": "removed"},
    "adm.st_none": {"uz": "biriktirilmagan", "ru": "не привязана", "en": "not attached"},
    "adm.st_archived": {"uz": " (arxiv)", "ru": " (архив)", "en": " (archived)"},
    "adm.pdfu_title": {
        "uz": "Foydalanuvchilar", "ru": "Пользователи", "en": "Users",
    },
    "adm.pdfu_sub": {"uz": "Jami {n} ta", "ru": "Всего: {n}", "en": "{n} in total"},
    "adm.pdfu_col_user": {"uz": "Foydalanuvchi", "ru": "Пользователь", "en": "User"},
    "adm.pdfu_col_role": {"uz": "Rol", "ru": "Роль", "en": "Role"},
    "adm.pdfu_col_inv": {"uz": "Taklif", "ru": "Пригл.", "en": "Invited"},
    "adm.pdfu_col_last": {"uz": "Oxirgi", "ru": "Последний", "en": "Last"},
    "adm.role_personal": {"uz": "shaxsiy", "ru": "личный", "en": "personal"},
    "adm.role_owner": {"uz": "egasi×{n}", "ru": "владелец×{n}", "en": "owner×{n}"},
    "adm.role_member": {"uz": "a'zo×{n}", "ru": "участник×{n}", "en": "member×{n}"},

    # --- Ulashish kartasi (card.py) — GURUHGA ketadi, ws_lang bilan ---
    "card.open": {"uz": "OCHIQ POZITSIYA", "ru": "ОТКРЫТАЯ ПОЗИЦИЯ", "en": "OPEN POSITION"},
    "card.upnl": {"uz": "UNREALIZED PNL · ROI", "ru": "НЕРЕАЛИЗ. PNL · ROI", "en": "UNREALIZED PNL · ROI"},
    "card.pnl": {"uz": "YAKUNIY PNL · ROI", "ru": "ИТОГОВЫЙ PNL · ROI", "en": "REALIZED PNL · ROI"},
    "card.mark": {"uz": "Joriy narx", "ru": "Текущая цена", "en": "Mark price"},
    "card.closed": {
        "uz": "YOPILGAN SAVDO", "ru": "СДЕЛКА ЗАКРЫТА", "en": "CLOSED TRADE",
    },
    "card.entry": {
        "uz": "Kirish narxi", "ru": "Цена входа", "en": "Entry price",
    },
    "card.exit": {
        "uz": "Chiqish narxi", "ru": "Цена выхода", "en": "Exit price",
    },
    "card.ref_code": {
        "uz": "Taklif kodi", "ru": "Код приглашения", "en": "Invite code",
    },

    # ⚠️ O'rin nomi `tl`, `lang` EMAS: `i18n.t(key, lang, **kwargs)` ning
    # o'z parametri ham `lang` — bir xil nom bo'lsa "multiple values for
    # argument 'lang'" xatosi chiqadi.
    "prev.confirm_note_lang": {
        "uz": ("✅ Tasdiqlasangiz guruhga shu ko'rinishda, <b>{tl}</b> tilida "
               "yuboriladi."),
        "ru": ("✅ После подтверждения в группу уйдёт в таком же виде, на "
               "<b>{tl}</b> языке."),
        "en": ("✅ Once confirmed, it goes to the group in this same layout, in "
               "<b>{tl}</b>."),
    },
    "lang.name_uz": {"uz": "o'zbek", "ru": "узбекском", "en": "Uzbek"},
    "lang.name_ru": {"uz": "rus", "ru": "русском", "en": "Russian"},
    "lang.name_en": {"uz": "ingliz", "ru": "английском", "en": "English"},

    # --- Asosiy menyu ---
    "menu.title": {
        "uz": "Trade Controller — {name} 👇",
        "ru": "Trade Controller — {name} 👇",
        "en": "Trade Controller — {name} 👇",
    },
    # A'zolarga signal huquqi — 179-band. Tugma FAQAT yopiq guruh
    # egasiga ko'rinadi (kanalga, shaxsiy jurnalga tegishli emas).
    "menu.member_signals": {
        "uz": "👥 A'zolar signal bersinmi?",
        "ru": "👥 Могут ли участники давать сигналы?",
        "en": "👥 Can members submit signals?",
    },
    "msig.current": {
        "uz": ("«{name}» guruhida oddiy a'zolar ham signal kirita "
               "oladimi?\n\nHozirgi holat: <b>{state}</b>"),
        "ru": ("Могут ли обычные участники группы «{name}» тоже "
               "добавлять сигналы?\n\nТекущее состояние: <b>{state}</b>"),
        "en": ("Can regular members of “{name}” submit signals too?\n\n"
               "Current state: <b>{state}</b>"),
    },
    "msig.on": {
        "uz": "✅ Yoqilgan — a'zolar ham signal beradi",
        "ru": "✅ Включено — участники тоже дают сигналы",
        "en": "✅ On — members can submit too",
    },
    "msig.off": {
        "uz": "🔒 O'chirilgan — faqat siz signal berasiz",
        "ru": "🔒 Выключено — сигналы даёте только вы",
        "en": "🔒 Off — only you submit signals",
    },
    "msig.btn_on": {
        "uz": "✅ Ha, yoqish",
        "ru": "✅ Да, включить",
        "en": "✅ Yes, turn on",
    },
    "msig.btn_off": {
        "uz": "❌ Yo'q, o'zim beraman",
        "ru": "❌ Нет, буду сам",
        "en": "❌ No, I'll do it myself",
    },
    "msig.enabled": {
        "uz": "✅ Endi guruh a'zolari ham signal kiritishi mumkin.",
        "ru": "✅ Теперь участники группы тоже могут добавлять сигналы.",
        "en": "✅ Group members can now submit signals too.",
    },
    "msig.disabled": {
        "uz": "🔒 Endi faqat siz signal kiritasiz.",
        "ru": "🔒 Теперь сигналы добавляете только вы.",
        "en": "🔒 Now only you can submit signals.",
    },
    "menu.new_signal": {
        "uz": "➕ Yangi signal",
        "ru": "➕ Новый сигнал",
        "en": "➕ New signal",
    },
    "menu.deposit": {
        "uz": "💰 Depozit",
        "ru": "💰 Депозит",
        "en": "💰 Deposit",
    },
    "menu.stats": {
        "uz": "📊 Statistika",
        "ru": "📊 Статистика",
        "en": "📊 Statistics",
    },
    "menu.symbols": {
        "uz": "📉 Juftliklar",
        "ru": "📉 Пары",
        "en": "📉 Pairs",
    },
    "menu.open": {
        "uz": "🔓 Ochiq signallar",
        "ru": "🔓 Открытые сигналы",
        "en": "🔓 Open signals",
    },
    "menu.news": {
        "uz": "📰 News Trade AI",
        "ru": "📰 News Trade AI",
        "en": "📰 News Trade AI",
    },
    "menu.help": {
        "uz": "❓ Yordam",
        "ru": "❓ Помощь",
        "en": "❓ Help",
    },
    "menu.switch": {
        "uz": "🔁 Boshqa joyga o'tish",
        "ru": "🔁 Сменить рабочее место",
        "en": "🔁 Switch workspace",
    },
    "menu.back": {"uz": "◀️ Ortga", "ru": "◀️ Назад", "en": "◀️ Back"},
    "menu.home": {
        "uz": "🏠 Bosh menyu",
        "ru": "🏠 Главное меню",
        "en": "🏠 Main menu",
    },
    "menu.lang": {
        "uz": "🌐 Til",
        "ru": "🌐 Язык",
        "en": "🌐 Language",
    },
    # ── Guruh/kanalni botdan uzish (202) ──
    "dt.btn_group": {"uz": "🔌 Guruhni botdan uzish", "ru": "🔌 Отключить группу от бота",
                     "en": "🔌 Disconnect group from the bot"},
    "dt.btn_channel": {"uz": "🔌 Kanalni botdan uzish", "ru": "🔌 Отключить канал от бота",
                       "en": "🔌 Disconnect channel from the bot"},
    "dt.btn_yes": {"uz": "✅ Ha, uzish", "ru": "✅ Да, отключить", "en": "✅ Yes, disconnect"},
    "dt.confirm_group": {
        "uz": ("🔌 <b>{name}</b> guruhini botdan uzasizmi?\n\n"
               "• Bot guruhdan chiqadi, guruhga signal va natija xabarlari ketmaydi\n"
               "• Guruh /top reytingidan, ommaviy sahifadan va a'zolar ro'yxatidan olinadi\n"
               "• Shundan keyin boshqa guruh ulay olasiz\n\n"
               "📁 Signallar tarixi va statistika O'CHMAYDI — shu guruhga botni qayta "
               "qo'shib /setup qilsangiz, hammasi qaytadi."),
        "ru": ("🔌 Отключить группу <b>{name}</b> от бота?\n\n"
               "• Бот выйдет из группы, сигналы и результаты туда больше не пойдут\n"
               "• Группа исчезнет из /top, публичной страницы и списка участников\n"
               "• После этого можно подключить другую группу\n\n"
               "📁 История сигналов и статистика НЕ удаляются — добавьте бота в эту "
               "группу снова и сделайте /setup, всё вернётся."),
        "en": ("🔌 Disconnect the group <b>{name}</b> from the bot?\n\n"
               "• The bot leaves the group; no more signals or results are posted there\n"
               "• The group is removed from /top, the public page and the members list\n"
               "• You can connect another group afterwards\n\n"
               "📁 Signal history and stats are NOT deleted — add the bot back to this "
               "group and run /setup to restore everything."),
    },
    "dt.confirm_channel": {
        "uz": ("🔌 <b>{name}</b> kanalini botdan uzasizmi?\n\n"
               "• Bot kanaldan chiqadi, kanalga signal va natija xabarlari ketmaydi\n"
               "• Kanal /top reytingidan va ommaviy sahifadan olinadi\n"
               "• Shundan keyin boshqa kanal ulay olasiz\n\n"
               "📁 Signallar tarixi va statistika O'CHMAYDI — botni shu kanalga qayta "
               "admin qilsangiz, hammasi qaytadi."),
        "ru": ("🔌 Отключить канал <b>{name}</b> от бота?\n\n"
               "• Бот выйдет из канала, сигналы и результаты туда больше не пойдут\n"
               "• Канал исчезнет из /top и публичной страницы\n"
               "• После этого можно подключить другой канал\n\n"
               "📁 История сигналов и статистика НЕ удаляются — снова сделайте бота "
               "админом этого канала, и всё вернётся."),
        "en": ("🔌 Disconnect the channel <b>{name}</b> from the bot?\n\n"
               "• The bot leaves the channel; no more signals or results are posted there\n"
               "• The channel is removed from /top and the public page\n"
               "• You can connect another channel afterwards\n\n"
               "📁 Signal history and stats are NOT deleted — make the bot an admin of "
               "this channel again to restore everything."),
    },
    "dt.done": {
        "uz": "✅ <b>{name}</b> botdan uzildi. Tarix saqlab qolindi.",
        "ru": "✅ <b>{name}</b> отключён от бота. История сохранена.",
        "en": "✅ <b>{name}</b> has been disconnected. History is kept.",
    },
    "dt.not_left": {
        "uz": "ℹ️ Bot chatdan o'zi chiqa olmadi (ehtimol allaqachon chiqarilgan) — kerak bo'lsa uni qo'lda olib tashlang.",
        "ru": "ℹ️ Бот не смог выйти из чата сам (возможно, его уже удалили) — при необходимости удалите его вручную.",
        "en": "ℹ️ The bot couldn't leave the chat itself (maybe it was already removed) — remove it manually if needed.",
    },
    "dt.already": {
        "uz": "Bu guruh/kanal allaqachon botdan uzilgan.",
        "ru": "Эта группа/канал уже отключены от бота.",
        "en": "This group/channel is already disconnected.",
    },
    "adm.unarch_conflict": {
        "uz": "Qaytarib bo'lmadi: bu chat boshqa joyga ulangan yoki egasida shu turdagi faol guruh/kanal bor.",
        "ru": "Не удалось вернуть: этот чат подключён в другом месте или у владельца уже есть активная группа/канал этого типа.",
        "en": "Can't restore: the chat is connected elsewhere or the owner already has an active group/channel of this type.",
    },
    # ── Eski (o'tgan sanali) signal — /eski (197) ──
    "bf.usage": {
        "uz": ("📜 <b>Eski signal qo'shish</b> (joriy guruh/kanal/jurnalga)\n\n"
               "<code>/eski JUFTLIK KIRISH STOP TP1 [TP2 ...] SANA VAQT</code>\n"
               "Masalan: <code>/eski TRBUSDT 13.8 12.32 29.01 73.10 2026-08-12 08:29</code>\n\n"
               "Vaqt — Toshkent vaqti; kirish shu vaqtdagi bozor narxida deb olinadi. "
               "Yo'nalish TP'dan aniqlanadi (xohlasangiz LONG/SHORT yozing). "
               "Depozitdan summa: <code>20000$</code> qo'shing. "
               "Bot haqiqiy narx tarixini qayta ko'rib chiqadi — kanalga eski "
               "xabarlar ketmaydi, tugagach sizga yozadi."),
        "ru": ("📜 <b>Добавить старый сигнал</b> (в текущую группу/канал/журнал)\n\n"
               "<code>/eski ПАРА ВХОД СТОП TP1 [TP2 ...] ДАТА ВРЕМЯ</code>\n"
               "Например: <code>/eski TRBUSDT 13.8 12.32 29.01 73.10 2026-08-12 08:29</code>\n\n"
               "Время — ташкентское; вход по рыночной цене в это время. "
               "Направление определяется по TP (можно указать LONG/SHORT). "
               "Сумма из депозита: добавьте <code>20000$</code>. "
               "Бот заново пройдёт реальную историю цены — старые сообщения в канал "
               "не отправляются, по завершении бот напишет вам."),
        "en": ("📜 <b>Add a past signal</b> (to the current group/channel/journal)\n\n"
               "<code>/eski PAIR ENTRY STOP TP1 [TP2 ...] DATE TIME</code>\n"
               "Example: <code>/eski TRBUSDT 13.8 12.32 29.01 73.10 2026-08-12 08:29</code>\n\n"
               "Time is Tashkent time; entry is taken at market at that moment. "
               "Direction is inferred from TP (or write LONG/SHORT). "
               "Amount from the deposit: add <code>20000$</code>. "
               "The bot replays the real price history — no old messages are posted "
               "to the channel; it will message you when done."),
    },
    "bf.bad_date": {
        "uz": "❌ Sana/vaqt noto'g'ri. Masalan: <code>2026-08-12 08:29</code> yoki <code>12.08.2026 08:29</code> — o'tmishda, 180 kundan eski emas.",
        "ru": "❌ Неверная дата/время. Например: <code>2026-08-12 08:29</code> или <code>12.08.2026 08:29</code> — в прошлом, не старше 180 дней.",
        "en": "❌ Invalid date/time. E.g. <code>2026-08-12 08:29</code> or <code>12.08.2026 08:29</code> — in the past, not older than 180 days.",
    },
    "bf.bad_levels": {
        "uz": "❌ Narxlar mos emas: LONG'da STOP < KIRISH < TP, SHORT'da aksincha.",
        "ru": "❌ Цены не сходятся: для LONG СТОП < ВХОД < TP, для SHORT наоборот.",
        "en": "❌ Levels don't fit: for LONG STOP < ENTRY < TP, for SHORT the reverse.",
    },
    "bf.no_deposit": {
        "uz": "❌ Summa ajratish uchun avval depozitni belgilang (menyu → Depozit).",
        "ru": "❌ Чтобы выделить сумму, сначала задайте депозит (меню → Депозит).",
        "en": "❌ Set the deposit first to allocate an amount (menu → Deposit).",
    },
    "bf.amount": {
        "uz": "\n💰 Ajratilgan summa: <b>{amt:,.0f}$</b>.",
        "ru": "\n💰 Выделенная сумма: <b>{amt:,.0f}$</b>.",
        "en": "\n💰 Allocated amount: <b>{amt:,.0f}$</b>.",
    },
    "bf.not_found": {
        "uz": "❌ <b>{sym}</b> juftligi topilmadi.",
        "ru": "❌ Пара <b>{sym}</b> не найдена.",
        "en": "❌ Pair <b>{sym}</b> not found.",
    },
    "bf.added": {
        "uz": ("✅ Eski signal <b>#{sid}</b> qo'shildi: <b>{sym} {side}</b>, kirish {entry}, "
               "{when}.\n\n⏳ Narx tarixi qayta ko'rib chiqilmoqda (~{mins} daqiqa). "
               "Tugagach natijani yozaman."),
        "ru": ("✅ Старый сигнал <b>#{sid}</b> добавлен: <b>{sym} {side}</b>, вход {entry}, "
               "{when}.\n\n⏳ История цены пересматривается (~{mins} мин). "
               "По завершении напишу результат."),
        "en": ("✅ Past signal <b>#{sid}</b> added: <b>{sym} {side}</b>, entry {entry}, "
               "{when}.\n\n⏳ Replaying price history (~{mins} min). "
               "I'll message you the result when done."),
    },
    "bf.done_open": {
        "uz": ("📜 Eski signal <b>#{sid} {sym}</b> tarixi ko'rib chiqildi — pozitsiya "
               "hali OCHIQ, joriy natija <b>{pnl:+.2f}%</b>. Endi oddiy signal kabi kuzatiladi."),
        "ru": ("📜 История старого сигнала <b>#{sid} {sym}</b> пройдена — позиция "
               "ещё ОТКРЫТА, текущий результат <b>{pnl:+.2f}%</b>. Дальше отслеживается как обычно."),
        "en": ("📜 Past signal <b>#{sid} {sym}</b> history replayed — position is "
               "still OPEN, current result <b>{pnl:+.2f}%</b>. Tracked normally from now on."),
    },
    "bf.closed": {
        "uz": "📜 Eski signal tarixida (kanalga yuborilmadi):",
        "ru": "📜 В истории старого сигнала (в канал не отправлено):",
        "en": "📜 In the past signal's history (not posted to the channel):",
    },
}


# --- Dip Funded (dipfunded.com) hisoblari — `dipfunded.py`, bot.py "Dip Funded" bo'limi ---
STRINGS.update({
    "menu.dipfunded": {"uz": "💼 Dip Funded", "ru": "💼 Dip Funded", "en": "💼 Dip Funded"},
    "df.title": {"uz": "💼 <b>Dip Funded — hisoblaringiz</b>",
                 "ru": "💼 <b>Dip Funded — ваши счета</b>",
                 "en": "💼 <b>Dip Funded — your accounts</b>"},
    "df.no_accounts": {"uz": "Hali challenge hisobingiz yo'q. Uni dipfunded.com saytida sotib olishingiz mumkin.",
                       "ru": "У вас пока нет челлендж-счетов. Купить его можно на dipfunded.com.",
                       "en": "You have no challenge accounts yet. You can buy one at dipfunded.com."},
    "df.st_active": {"uz": "Faol · {n}-bosqich", "ru": "Активен · этап {n}", "en": "Active · phase {n}"},
    "df.st_funded": {"uz": "Dip Trader (funded)", "ru": "Dip Trader (funded)", "en": "Dip Trader (funded)"},
    "df.st_passed": {"uz": "Bosqich o'tildi", "ru": "Этап пройден", "en": "Phase passed"},
    "df.st_failed": {"uz": "Yopilgan", "ru": "Закрыт", "en": "Closed"},
    "df.equity_short": {"uz": "Equity ${eq} ({pct}%)", "ru": "Equity ${eq} ({pct}%)", "en": "Equity ${eq} ({pct}%)"},
    "df.equity": {"uz": "💰 Equity: <b>${eq}</b> (natija {pnl}$)",
                  "ru": "💰 Equity: <b>${eq}</b> (результат {pnl}$)",
                  "en": "💰 Equity: <b>${eq}</b> (P&L {pnl}$)"},
    "df.balance": {"uz": "🏦 Balans: ${bal} · bo'sh: ${free}",
                   "ru": "🏦 Баланс: ${bal} · свободно: ${free}",
                   "en": "🏦 Balance: ${bal} · free: ${free}"},
    "df.daily": {"uz": "📉 Kunlik limitgacha: ${left} ({used}% ishlatilgan)",
                 "ru": "📉 До дневного лимита: ${left} (использовано {used}%)",
                 "en": "📉 To daily limit: ${left} ({used}% used)"},
    "df.maxdd": {"uz": "🛑 Maks. zarargacha: ${left} ({used}% ishlatilgan)",
                 "ru": "🛑 До макс. просадки: ${left} (использовано {used}%)",
                 "en": "🛑 To max loss: ${left} ({used}% used)"},
    "df.target": {"uz": "🎯 Maqsad ${amt}: {pct}%", "ru": "🎯 Цель ${amt}: {pct}%", "en": "🎯 Target ${amt}: {pct}%"},
    "df.days": {"uz": "📅 Savdo kunlari: {done} / {min}", "ru": "📅 Торговые дни: {done} / {min}",
                "en": "📅 Trading days: {done} / {min}"},
    "df.positions": {"uz": "📦 <b>Pozitsiyalar ({n})</b>", "ru": "📦 <b>Позиции ({n})</b>",
                     "en": "📦 <b>Positions ({n})</b>"},
    "df.none": {"uz": "— yo'q", "ru": "— нет", "en": "— none"},
    "df.orders": {"uz": "⏳ <b>Limit buyurtmalar ({n})</b>", "ru": "⏳ <b>Лимитные ордера ({n})</b>",
                  "en": "⏳ <b>Limit orders ({n})</b>"},
    "df.btn_cancel_order": {"uz": "❌ #{id} {sym} bekor qilish", "ru": "❌ Отменить #{id} {sym}",
                            "en": "❌ Cancel #{id} {sym}"},
    "df.btn_refresh": {"uz": "🔄 Yangilash", "ru": "🔄 Обновить", "en": "🔄 Refresh"},
    "df.btn_terminal": {"uz": "🖥 Terminal", "ru": "🖥 Терминал", "en": "🖥 Terminal"},
    "df.btn_accounts": {"uz": "◀️ Hisoblar", "ru": "◀️ Счета", "en": "◀️ Accounts"},
    "df.btn_site": {"uz": "🌐 dipfunded.com", "ru": "🌐 dipfunded.com", "en": "🌐 dipfunded.com"},
    "df.btn_link": {"uz": "🔗 Telegram'ni ulash", "ru": "🔗 Подключить Telegram", "en": "🔗 Connect Telegram"},
    "df.btn_check": {"uz": "🔄 Tekshirish", "ru": "🔄 Проверить", "en": "🔄 Check"},
    "df.btn_retry": {"uz": "🔄 Qayta urinish", "ru": "🔄 Повторить", "en": "🔄 Try again"},
    "df.btn_confirm": {"uz": "✅ Tasdiqlash", "ru": "✅ Подтвердить", "en": "✅ Confirm"},
    "df.btn_edit": {"uz": "✏️ O'zgartirish", "ru": "✏️ Изменить", "en": "✏️ Edit"},
    "df.btn_yes_sell": {"uz": "✅ Ha, sotish", "ru": "✅ Да, продать", "en": "✅ Yes, sell"},
    "df.not_linked": {
        "uz": ("🔗 <b>Telegram'ingiz Dip Funded'ga ulanmagan.</b>\n\n"
               "1) Pastdagi «Telegram'ni ulash» tugmasini bosing va dipfunded.com'ga kiring.\n"
               "2) Dip Funded boti ochiladi — <b>Start</b> bosing.\n"
               "3) Shu yerga qaytib «🔄 Tekshirish»ni bosing.\n\n"
               "Muhim: ulashda AYNAN shu Telegram akkauntidan foydalaning."),
        "ru": ("🔗 <b>Ваш Telegram не подключён к Dip Funded.</b>\n\n"
               "1) Нажмите «Подключить Telegram» и войдите на dipfunded.com.\n"
               "2) Откроется бот Dip Funded — нажмите <b>Start</b>.\n"
               "3) Вернитесь сюда и нажмите «🔄 Проверить».\n\n"
               "Важно: подключайте ИМЕННО этот аккаунт Telegram."),
        "en": ("🔗 <b>Your Telegram is not connected to Dip Funded.</b>\n\n"
               "1) Tap «Connect Telegram» and log in at dipfunded.com.\n"
               "2) The Dip Funded bot opens — tap <b>Start</b>.\n"
               "3) Come back here and tap «🔄 Check».\n\n"
               "Important: connect THIS Telegram account."),
    },
    "df.profile": {"uz": "📝 Dip Funded'da profilingiz to'liq emas. Saytda profilni to'ldiring, keyin «🔄 Tekshirish»ni bosing.",
                   "ru": "📝 Профиль на Dip Funded не заполнен. Заполните его на сайте и нажмите «🔄 Проверить».",
                   "en": "📝 Your Dip Funded profile is incomplete. Complete it on the site, then tap «🔄 Check»."},
    "df.unavailable": {"uz": "⚠️ Dip Funded hozir javob bermayapti. Birozdan keyin qayta urinib ko'ring.",
                       "ru": "⚠️ Dip Funded сейчас не отвечает. Попробуйте чуть позже.",
                       "en": "⚠️ Dip Funded is not responding right now. Please try again shortly."},
    "df.err_generic": {"uz": "Amal bajarilmadi.", "ru": "Действие не выполнено.", "en": "The action failed."},
    "df.tour_name": {"uz": "🏆 Turnir hisobi ${size}", "ru": "🏆 Турнирный счёт ${size}", "en": "🏆 Tournament account ${size}"},
    "ntf.filled": {"uz": "✅ <b>{src}</b>: limit order bajarildi\n{side} {sym} · {qty} @ {price}",
                   "ru": "✅ <b>{src}</b>: лимитный ордер исполнен\n{side} {sym} · {qty} @ {price}",
                   "en": "✅ <b>{src}</b>: limit order filled\n{side} {sym} · {qty} @ {price}"},
    "ntf.closed_tp": {"uz": "🎯 <b>{src}</b>: TP ishladi — {sym} {side} yopildi\nNatija ≈ {pnl} · narx {price}",
                      "ru": "🎯 <b>{src}</b>: сработал TP — {sym} {side} закрыта\nРезультат ≈ {pnl} · цена {price}",
                      "en": "🎯 <b>{src}</b>: TP hit — {sym} {side} closed\nResult ≈ {pnl} · price {price}"},
    "ntf.closed_sl": {"uz": "🛑 <b>{src}</b>: SL ishladi — {sym} {side} yopildi\nNatija ≈ {pnl} · narx {price}",
                      "ru": "🛑 <b>{src}</b>: сработал SL — {sym} {side} закрыта\nРезультат ≈ {pnl} · цена {price}",
                      "en": "🛑 <b>{src}</b>: SL hit — {sym} {side} closed\nResult ≈ {pnl} · price {price}"},
    "ntf.closed": {"uz": "🔒 <b>{src}</b>: {sym} {side} pozitsiyasi yopildi\nNatija ≈ {pnl} · narx {price}",
                   "ru": "🔒 <b>{src}</b>: позиция {sym} {side} закрыта\nРезультат ≈ {pnl} · цена {price}",
                   "en": "🔒 <b>{src}</b>: {sym} {side} position closed\nResult ≈ {pnl} · price {price}"},
    "ntf.opened": {"uz": "📈 <b>{src}</b>: yangi pozitsiya — {sym} {side}\n{qty} @ {price}",
                   "ru": "📈 <b>{src}</b>: новая позиция — {sym} {side}\n{qty} @ {price}",
                   "en": "📈 <b>{src}</b>: new position — {sym} {side}\n{qty} @ {price}"},
    "ntf.part": {"uz": "✂️ <b>{src}</b>: {sym} {side} qisman yopildi — {qty} (qoldi {left})",
                 "ru": "✂️ <b>{src}</b>: {sym} {side} частично закрыта — {qty} (осталось {left})",
                 "en": "✂️ <b>{src}</b>: {sym} {side} partly closed — {qty} ({left} left)"},
    "ntf.grew": {"uz": "➕ <b>{src}</b>: {sym} {side} pozitsiyasiga +{qty} qo'shildi (jami {left})",
                 "ru": "➕ <b>{src}</b>: к позиции {sym} {side} добавлено +{qty} (всего {left})",
                 "en": "➕ <b>{src}</b>: {sym} {side} position increased by {qty} (total {left})"},
    "ntf.risk_daily": {"uz": "⚠️ <b>{src}</b>: kunlik zarar limitining {used}% ishlatildi — qoldi {left}",
                       "ru": "⚠️ <b>{src}</b>: использовано {used}% дневного лимита убытка — осталось {left}",
                       "en": "⚠️ <b>{src}</b>: {used}% of the daily loss limit used — {left} left"},
    "ntf.risk_max": {"uz": "🚨 <b>{src}</b>: maksimal zarar limitining {used}% ishlatildi — qoldi {left}",
                     "ru": "🚨 <b>{src}</b>: использовано {used}% максимального лимита убытка — осталось {left}",
                     "en": "🚨 <b>{src}</b>: {used}% of the max loss limit used — {left} left"},
    "ntf.alert_up": {"uz": "🔔 <b>{sym}</b> narxi {price} dan yuqoriga chiqdi\nHozir: {cur}",
                     "ru": "🔔 <b>{sym}</b>: цена поднялась выше {price}\nСейчас: {cur}",
                     "en": "🔔 <b>{sym}</b> rose above {price}\nNow: {cur}"},
    "ntf.alert_dn": {"uz": "🔔 <b>{sym}</b> narxi {price} dan pastga tushdi\nHozir: {cur}",
                     "ru": "🔔 <b>{sym}</b>: цена опустилась ниже {price}\nСейчас: {cur}",
                     "en": "🔔 <b>{sym}</b> fell below {price}\nNow: {cur}"},
    "ntf.btn": {"uz": "📱 Ilovada ochish", "ru": "📱 Открыть в приложении", "en": "📱 Open in app"},
    "sig.open_cex": {"uz": "🏦 Birjamda ochish", "ru": "🏦 Открыть на бирже", "en": "🏦 Open on my exchange"},
    "sig.open_bot": {"uz": "🤖 Botni ishga tushirish", "ru": "🤖 Запустить бота", "en": "🤖 Start the bot"},
    "sig.chat_trade": {"uz": "⚡ Chatda savdo", "ru": "⚡ Сделка в чате", "en": "⚡ Trade in chat"},
    "wg.btn": {"uz": "🧩 Chat vidjetlari", "ru": "🧩 Виджеты в чате", "en": "🧩 Chat widgets"},
    "wg.pos": {"uz": "📊 Ochiq pozitsiyalar (jonli)", "ru": "📊 Открытые позиции (онлайн)", "en": "📊 Open positions (live)"},
    "wg.df": {"uz": "Dip Funded hisobi (jonli)", "ru": "Счёт Dip Funded (онлайн)", "en": "Dip Funded account (live)"},
    "wg.dip": {"uz": "💎 DIP balans va vazifalar", "ru": "💎 Баланс DIP и задания", "en": "💎 DIP balance and tasks"},
    "wg.tour": {"uz": "🏆 Turnir", "ru": "🏆 Турнир", "en": "🏆 Tournament"},
    "wg.ref": {"uz": "🎁 Takliflar", "ru": "🎁 Приглашения", "en": "🎁 Invites"},
    "wg.menu": {"uz": "🧩 <b>Chat vidjetlari</b>\n\nIlovani ochmasdan — shu chatning o'zida jonli kartalar: ochiq pozitsiyalar (grafik, SL/TP surish, BE, 50%, yopish), Dip Funded hisobi, DIP vazifalari, turnir reytingi va takliflaringiz. Karta ekranda turganda o'zi yangilanib turadi.\n\nSignal postidagi «⚡ Chatda savdo» tugmasi esa signalni birjangizda shu yerda ochadi.",
                "ru": "🧩 <b>Виджеты в чате</b>\n\nБез открытия приложения — живые карточки прямо в этом чате: открытые позиции (BE, 50%, закрыть), счёт Dip Funded, задания DIP. Пока карточка на экране, она обновляется сама.\n\nКнопка «⚡ Сделка в чате» под сигналом открывает его на вашей бирже прямо здесь.",
                "en": "🧩 <b>Chat widgets</b>\n\nLive cards right in this chat, no app needed: open positions (BE, 50%, close), your Dip Funded account, DIP tasks. A card refreshes itself while it is on screen.\n\nThe «⚡ Trade in chat» button under a signal opens it on your exchange right here."},
    "desk.ok": {"uz": "✅ Kompyuter ilovasiga kirdingiz. Ilovaga qayting — u o'zi ochiladi.\n\nBarcha kompyuterlardan chiqish: /desklogout",
                "ru": "✅ Вход в приложение для компьютера выполнен. Вернитесь в приложение — оно откроется само.\n\nВыйти на всех компьютерах: /desklogout",
                "en": "✅ Signed in to the desktop app. Go back to the app — it will open by itself.\n\nLog out of all computers: /desklogout"},
    "oai.stopped": {"uz": "🔕 Avto tahlil signallari o'chirildi ({n} ta coin). Qayta yoqish — ilovada grafikdagi Avto tahlil panelidan.",
                    "ru": "🔕 Сигналы автоанализа отключены ({n} монет). Включить снова — в приложении, панель «Автоанализ» на графике.",
                    "en": "🔕 Auto analysis signals turned off ({n} coins). To turn them back on — the Auto analysis panel on the chart in the app."},
    "desk.revoked": {"uz": "🚪 Barcha kompyuterlardagi kirishlar bekor qilindi (1 daqiqa ichida). Qayta kirish uchun ilovada «Telegram orqali kirish»ni bosing.",
                     "ru": "🚪 Входы на всех компьютерах отменены (в течение минуты). Чтобы войти снова — нажмите «Войти через Telegram» в приложении.",
                     "en": "🚪 Sign-ins on all computers revoked (within a minute). To sign in again press “Sign in with Telegram” in the app."},
    "desk.ask": {"uz": "🖥 <b>Kompyuter ilovasiga kirish so'raldi</b>\n\nIlovadagi kod: <b>{code}</b>\n\nAgar hozir o'zingiz kompyuterda «Telegram orqali kirish»ni bosgan bo'lsangiz va kod mos kelsa — tasdiqlang.\n\n⚠️ Bu havolani sizga <b>boshqa odam yuborgan</b> bo'lsa — BOSMANG: u sizning akkauntingizga (birjalar, balans, savdo) kirib oladi.",
                 "ru": "🖥 <b>Запрос на вход в приложение для компьютера</b>\n\nКод в приложении: <b>{code}</b>\n\nЕсли вы сами только что нажали «Войти через Telegram» на компьютере и код совпадает — подтвердите.\n\n⚠️ Если эту ссылку вам <b>прислал кто-то другой</b> — НЕ НАЖИМАЙТЕ: он получит доступ к вашему аккаунту (биржи, баланс, торговля).",
                 "en": "🖥 <b>Desktop app sign-in request</b>\n\nCode in the app: <b>{code}</b>\n\nIf you just pressed “Sign in with Telegram” on your computer and the code matches — confirm.\n\n⚠️ If <b>someone else sent you</b> this link — DO NOT PRESS: they would get access to your account (exchanges, balance, trading)."},
    "desk.yes": {"uz": "✅ Ha, bu men — kirish", "ru": "✅ Да, это я — войти", "en": "✅ Yes, it's me — sign in"},
    "desk.nobtn": {"uz": "❌ Men emasman", "ru": "❌ Это не я", "en": "❌ Not me"},
    "desk.no": {"uz": "❌ Kirish rad etildi. Hech narsa o'zgarmadi.", "ru": "❌ Вход отклонён. Ничего не изменилось.", "en": "❌ Sign-in declined. Nothing changed."},
    "desk.bad": {"uz": "Kirish havolasi eskirgan. Ilovada «Telegram orqali kirish»ni qayta bosing.",
                 "ru": "Ссылка для входа устарела. Нажмите «Войти через Telegram» в приложении ещё раз.",
                 "en": "The sign-in link has expired. Press “Sign in with Telegram” in the app again."},
    "wg.off": {"uz": "Chat ichidagi widjetlar hozircha Telegram tomonidan yoqilmagan — shu ma'lumot ilovada:", "ru": "Виджеты в чате пока не включены Telegram — эти данные есть в приложении:", "en": "In-chat widgets aren't enabled by Telegram yet — this is available in the app:"},
    "wg.open_app": {"uz": "📱 Ilovada ochish", "ru": "📱 Открыть в приложении", "en": "📱 Open in the app"},
    "wg.fail": {"uz": "Widjetni yuborib bo'lmadi — Telegram ilovangizni yangilang yoki keyinroq urinib ko'ring.",
                "ru": "Не удалось отправить виджет — обновите Telegram или попробуйте позже.",
                "en": "Could not send the widget — update Telegram or try again later."},
    "dw.need": {"uz": "Xarid topilmadi. Delta Wear buyurtma raqami va buyurtmadagi telefon raqamni kiriting.",
                "ru": "Покупка не найдена. Введите номер заказа Delta Wear и телефон из заказа.",
                "en": "No purchase found. Enter your Delta Wear order number and the phone used in the order."},
    "dw.not_found": {"uz": "Tasdiqlangan buyurtma topilmadi — raqam va telefonni tekshiring. Buyurtma to'lov tasdiqlangach hisoblanadi.",
                     "ru": "Подтверждённый заказ не найден — проверьте номер и телефон. Заказ засчитывается после подтверждения оплаты.",
                     "en": "No confirmed order found — check the number and phone. An order counts once its payment is confirmed."},
    "dw.claimed": {"uz": "Bu buyurtma uchun DIP allaqachon olingan.", "ru": "DIP за этот заказ уже получен.",
                   "en": "DIP for this order has already been claimed."},
    "dw.unav": {"uz": "Delta Wear bilan aloqa yo'q — birozdan keyin urinib ko'ring.",
                "ru": "Нет связи с Delta Wear — попробуйте чуть позже.",
                "en": "Can't reach Delta Wear — please try again shortly."},
    "df.app_open": {"uz": "💼 <b>Dip Funded</b> endi ilova ichida — birjalar qatorida: hisoblar, savdo, grafik va statistika.",
                    "ru": "💼 <b>Dip Funded</b> теперь в приложении — рядом с биржами: счета, торговля, график и статистика.",
                    "en": "💼 <b>Dip Funded</b> now lives in the app, next to exchanges: accounts, trading, chart and stats."},
    "df.app_btn": {"uz": "📱 Dip Funded'ni ochish", "ru": "📱 Открыть Dip Funded", "en": "📱 Open Dip Funded"},
    "df.private_only": {"uz": "Dip Funded hisoblari faqat bot bilan shaxsiy chatda ochiladi.",
                        "ru": "Счета Dip Funded открываются только в личном чате с ботом.",
                        "en": "Dip Funded accounts open only in a private chat with the bot."},
    "df.sell_confirm": {"uz": "<b>{sym}</b> pozitsiyasining {pct}% qismi bozor narxida sotilsinmi?",
                        "ru": "Продать {pct}% позиции <b>{sym}</b> по рыночной цене?",
                        "en": "Sell {pct}% of the <b>{sym}</b> position at market price?"},
    "df.buy_bad": {"uz": "Tushunmadim. Namuna: <code>BTC 500</code> yoki <code>ETH 300 limit 2800 sl 2600</code>",
                   "ru": "Не понял. Пример: <code>BTC 500</code> или <code>ETH 300 limit 2800 sl 2600</code>",
                   "en": "Couldn't read that. Example: <code>BTC 500</code> or <code>ETH 300 limit 2800 sl 2600</code>"},
    "df.confirm_market": {"uz": "🟢 <b>{sym}</b> — ${amt} bozor narxida sotib olinsinmi?",
                          "ru": "🟢 Купить <b>{sym}</b> на ${amt} по рынку?",
                          "en": "🟢 Buy <b>{sym}</b> for ${amt} at market?"},
    "df.confirm_limit": {"uz": "⏳ <b>{sym}</b> — ${amt}, buy limit {limit} qo'yilsinmi?",
                         "ru": "⏳ Выставить buy limit <b>{sym}</b> на ${amt} по {limit}?",
                         "en": "⏳ Place a <b>{sym}</b> buy limit for ${amt} at {limit}?"},
    "df.expired": {"uz": "Bu so'rov eskirgan — qaytadan kiriting.", "ru": "Запрос устарел — введите заново.",
                   "en": "This request has expired — please enter it again."},
    "df.prot_bad": {"uz": "Tushunmadim. Namuna: <code>sl 58000 tp 70000</code> yoki <code>sl -</code>",
                    "ru": "Не понял. Пример: <code>sl 58000 tp 70000</code> или <code>sl -</code>",
                    "en": "Couldn't read that. Example: <code>sl 58000 tp 70000</code> or <code>sl -</code>"},
})

STRINGS.update({
    "df.btn_settings": {"uz": "⚙️ Sozlamalar", "ru": "⚙️ Настройки", "en": "⚙️ Settings"},
    "df.btn_prot": {"uz": "🛡 {sym} SL/TP", "ru": "🛡 {sym} SL/TP", "en": "🛡 {sym} SL/TP"},
    "df.btn_edit_order": {"uz": "✏️ #{id}", "ru": "✏️ #{id}", "en": "✏️ #{id}"},
    "df.btn_new_trade": {"uz": "➕ Yangi savdo", "ru": "➕ Новая сделка", "en": "➕ New trade"},
    "df.btn_stats": {"uz": "📊 Statistika", "ru": "📊 Статистика", "en": "📊 Statistics"},
    "df.btn_journal": {"uz": "📒 Jurnal", "ru": "📒 Журнал", "en": "📒 Journal"},
    "df.fmt_post": {"uz": "Post", "ru": "Пост", "en": "Post"},
    "df.fmt_story": {"uz": "Story", "ru": "Сторис", "en": "Story"},
    "df.btn_equity": {"uz": "📈 Equity grafigi", "ru": "📈 График equity", "en": "📈 Equity chart"},
    "df.st_title": {"uz": "📊 <b>Statistika — {name}</b> · #{id}", "ru": "📊 <b>Статистика — {name}</b> · #{id}",
                    "en": "📊 <b>Statistics — {name}</b> · #{id}"},
    "df.st_empty": {"uz": "Hali yopilgan savdo yo'q.", "ru": "Закрытых сделок пока нет.",
                    "en": "No closed trades yet."},
    "df.st_trades": {"uz": "Savdolar: <b>{n}</b> (✅ {w} / ❌ {l}) · Winrate: <b>{wr}%</b>",
                     "ru": "Сделки: <b>{n}</b> (✅ {w} / ❌ {l}) · Winrate: <b>{wr}%</b>",
                     "en": "Trades: <b>{n}</b> (✅ {w} / ❌ {l}) · Win rate: <b>{wr}%</b>"},
    "df.st_pnl": {"uz": "💰 Natija: <b>{pnl}$</b> (boshlang'ich hisobga nisbatan {pct}%)",
                  "ru": "💰 Результат: <b>{pnl}$</b> ({pct}% от начального счёта)",
                  "en": "💰 P&L: <b>{pnl}$</b> ({pct}% of the starting balance)"},
    "df.st_avg": {"uz": "O'rt. foyda: {w}$ · O'rt. zarar: {l}$", "ru": "Ср. прибыль: {w}$ · Ср. убыток: {l}$",
                  "en": "Avg win: {w}$ · Avg loss: {l}$"},
    "df.st_pf": {"uz": "Profit factor: <b>{pf}</b>", "ru": "Profit factor: <b>{pf}</b>", "en": "Profit factor: <b>{pf}</b>"},
    "df.st_best": {"uz": "🏅 Eng yaxshi: {sym} {pnl}$ ({pct}%)", "ru": "🏅 Лучшая: {sym} {pnl}$ ({pct}%)",
                   "en": "🏅 Best: {sym} {pnl}$ ({pct}%)"},
    "df.st_worst": {"uz": "🔻 Eng yomon: {sym} {pnl}$ ({pct}%)", "ru": "🔻 Худшая: {sym} {pnl}$ ({pct}%)",
                    "en": "🔻 Worst: {sym} {pnl}$ ({pct}%)"},
    "df.st_fees": {"uz": "Komissiyalar: ${v}", "ru": "Комиссии: ${v}", "en": "Fees: ${v}"},
    "df.st_pairs": {"uz": "<b>Juftliklar</b> (savdo · winrate · natija):",
                    "ru": "<b>Пары</b> (сделки · winrate · результат):",
                    "en": "<b>Pairs</b> (trades · win rate · P&L):"},
    "df.j_title": {"uz": "📒 <b>Jurnal — {name}</b> · #{id}", "ru": "📒 <b>Журнал — {name}</b> · #{id}",
                   "en": "📒 <b>Journal — {name}</b> · #{id}"},
    "df.j_hint": {"uz": "{a}–{b} / {n}. 🖼 — natija kartasi. 🛑 stop · 🎯 take · ✋ qo'lda · ⛔ limit buzilishi",
                  "ru": "{a}–{b} / {n}. 🖼 — карточка результата. 🛑 стоп · 🎯 тейк · ✋ вручную · ⛔ нарушение лимита",
                  "en": "{a}–{b} / {n}. 🖼 — result card. 🛑 stop · 🎯 take · ✋ manual · ⛔ limit breach"},
    "df.eq_x": {"uz": "Savdo tartibi", "ru": "Порядок сделок", "en": "Trade #"},
    "df.eq_sub": {"uz": "Balans: ${bal} ({pct}%)", "ru": "Баланс: ${bal} ({pct}%)", "en": "Balance: ${bal} ({pct}%)"},
    "df.btn_skip": {"uz": "⏭ O'tkazib yuborish", "ru": "⏭ Пропустить", "en": "⏭ Skip"},
    "df.btn_cancel_wiz": {"uz": "✖️ Bekor qilish", "ru": "✖️ Отмена", "en": "✖️ Cancel"},
    "df.btn_market": {"uz": "🟢 Bozor narxida", "ru": "🟢 По рынку", "en": "🟢 Market"},
    "df.btn_limit": {"uz": "⏳ Buy limit", "ru": "⏳ Buy limit", "en": "⏳ Buy limit"},
    "df.w_sym": {
        "uz": ("➕ <b>Yangi savdo — 1-qadam</b>\n\nJuftlikni tanlang yoki yozing (masalan <code>BTC</code>).\n\n"
               "Bir qatorda ham bo'ladi: <code>BTC 500 limit 58000 sl -3% tp 6%</code>"),
        "ru": ("➕ <b>Новая сделка — шаг 1</b>\n\nВыберите или напишите пару (например <code>BTC</code>).\n\n"
               "Можно одной строкой: <code>BTC 500 limit 58000 sl -3% tp 6%</code>"),
        "en": ("➕ <b>New trade — step 1</b>\n\nPick or type a pair (e.g. <code>BTC</code>).\n\n"
               "One line works too: <code>BTC 500 limit 58000 sl -3% tp 6%</code>"),
    },
    "df.w_head": {"uz": "➕ <b>{sym}</b> · joriy narx {px}", "ru": "➕ <b>{sym}</b> · текущая цена {px}",
                  "en": "➕ <b>{sym}</b> · current price {px}"},
    "df.w_type": {"uz": "Qanday kirasiz?", "ru": "Как входим?", "en": "How do you want to enter?"},
    "df.w_limit": {"uz": "Buy limit narxini yozing (joriy narxdan past, {px} dan kichik):",
                   "ru": "Напишите цену buy limit (ниже текущей, меньше {px}):",
                   "en": "Send the buy limit price (below the current {px}):"},
    "df.w_amt": {"uz": "Summa (USDT) — tanlang yoki yozing. Bo'sh: ${free}",
                 "ru": "Сумма (USDT) — выберите или напишите. Свободно: ${free}",
                 "en": "Amount (USDT) — pick or type. Free: ${free}"},
    "df.w_sl": {"uz": "🛑 Stop loss: narx yoki foiz (<code>-3%</code>). Kirish: {entry}",
                "ru": "🛑 Стоп-лосс: цена или процент (<code>-3%</code>). Вход: {entry}",
                "en": "🛑 Stop loss: price or percent (<code>-3%</code>). Entry: {entry}"},
    "df.w_tp": {"uz": "🎯 Take profit: narx yoki foiz (<code>6%</code>). Kirish: {entry}",
                "ru": "🎯 Тейк-профит: цена или процент (<code>6%</code>). Вход: {entry}",
                "en": "🎯 Take profit: price or percent (<code>6%</code>). Entry: {entry}"},
    "df.w_bad_sym": {"uz": "Bunday juftlik Dip Funded'da yo'q. Ro'yxatdan tanlang yoki qayta yozing.",
                     "ru": "Такой пары нет на Dip Funded. Выберите из списка или напишите снова.",
                     "en": "That pair isn't available on Dip Funded. Pick one from the list or type again."},
    "df.w_bad_num": {"uz": "Raqamni tushunmadim, qayta yozing.", "ru": "Не понял число, напишите ещё раз.",
                     "en": "Couldn't read the number, try again."},
    "df.w_limit_high": {"uz": "Buy limit joriy narxdan ({px}) past bo'lishi kerak.",
                        "ru": "Buy limit должен быть ниже текущей цены ({px}).",
                        "en": "A buy limit must be below the current price ({px})."},
    "df.w_min": {"uz": "Minimal summa — 10 USDT.", "ru": "Минимальная сумма — 10 USDT.", "en": "The minimum is 10 USDT."},
    "df.w_over": {"uz": "Bo'sh mablag'dan ko'p. Bo'sh: ${free}", "ru": "Больше свободных средств. Свободно: ${free}",
                  "en": "More than the free balance. Free: ${free}"},
    "df.w_sl_high": {"uz": "Stop kirish narxidan ({entry}) past bo'lishi kerak.",
                     "ru": "Стоп должен быть ниже цены входа ({entry}).",
                     "en": "The stop must be below the entry ({entry})."},
    "df.w_tp_low": {"uz": "Take profit kirish narxidan ({entry}) yuqori bo'lishi kerak.",
                    "ru": "Тейк-профит должен быть выше цены входа ({entry}).",
                    "en": "The take profit must be above the entry ({entry})."},
    "df.set_title": {
        "uz": ("⚙️ <b>Dip Funded sozlamalari</b>\n\n⭐ Asosiy hisob: <b>{main}</b>\n"
               "   «💼 Dip Funded» darhol shu hisobni ochadi.\n"
               "💵 Standart summa: <b>{amt}</b>\n   Yangi savdoda birinchi tugma bo'lib chiqadi.\n"
               "✂️ Tez sotish: <b>{sell}</b>"),
        "ru": ("⚙️ <b>Настройки Dip Funded</b>\n\n⭐ Основной счёт: <b>{main}</b>\n"
               "   «💼 Dip Funded» сразу открывает этот счёт.\n"
               "💵 Сумма по умолчанию: <b>{amt}</b>\n   Первая кнопка в новой сделке.\n"
               "✂️ Быстрая продажа: <b>{sell}</b>"),
        "en": ("⚙️ <b>Dip Funded settings</b>\n\n⭐ Main account: <b>{main}</b>\n"
               "   «💼 Dip Funded» opens this account directly.\n"
               "💵 Default amount: <b>{amt}</b>\n   Shown first in a new trade.\n"
               "✂️ Quick sell: <b>{sell}</b>"),
    },
    "df.btn_main_clear": {"uz": "⭐ Asosiy hisobni olib tashlash", "ru": "⭐ Убрать основной счёт",
                          "en": "⭐ Clear main account"},
    "df.btn_set_amt": {"uz": "💵 Standart summani belgilash", "ru": "💵 Задать сумму по умолчанию",
                       "en": "💵 Set default amount"},
    "df.btn_amt_clear": {"uz": "🗑 Olib tashlash", "ru": "🗑 Убрать", "en": "🗑 Clear"},
    "df.set_amt_prompt": {"uz": "Standart summani yozing (USDT, kamida 10):",
                          "ru": "Напишите сумму по умолчанию (USDT, от 10):",
                          "en": "Send the default amount (USDT, at least 10):"},
    "df.mod_prompt": {
        "uz": ("✏️ <b>#{id}</b> limit buyurtmasini o'zgartirish:\n<code>limit 2750 sl 2600 tp 3300</code>\n"
               "Faqat keraklisini yozing. Olib tashlash: <code>sl -</code>. Foiz ham bo'ladi: <code>sl -3%</code>"),
        "ru": ("✏️ Изменить лимитный ордер <b>#{id}</b>:\n<code>limit 2750 sl 2600 tp 3300</code>\n"
               "Только нужное. Убрать: <code>sl -</code>. Можно в процентах: <code>sl -3%</code>"),
        "en": ("✏️ Edit limit order <b>#{id}</b>:\n<code>limit 2750 sl 2600 tp 3300</code>\n"
               "Only what you need. Remove: <code>sl -</code>. Percent works: <code>sl -3%</code>"),
    },
    "df.mod_bad": {"uz": "Tushunmadim. Namuna: <code>limit 2750 sl 2600</code>",
                   "ru": "Не понял. Пример: <code>limit 2750 sl 2600</code>",
                   "en": "Couldn't read that. Example: <code>limit 2750 sl 2600</code>"},
    "df.prot_prompt": {
        "uz": ("🛡 <b>{sym}</b> uchun SL/TP yozing:\n<code>sl 58000 tp 70000</code>\n"
               "Foizda (joriy narxga nisbatan): <code>sl -3% tp 6%</code>\nOlib tashlash: <code>tp -</code>"),
        "ru": ("🛡 Напишите SL/TP для <b>{sym}</b>:\n<code>sl 58000 tp 70000</code>\n"
               "В процентах (от текущей цены): <code>sl -3% tp 6%</code>\nУбрать: <code>tp -</code>"),
        "en": ("🛡 Send SL/TP for <b>{sym}</b>:\n<code>sl 58000 tp 70000</code>\n"
               "In percent (of the current price): <code>sl -3% tp 6%</code>\nRemove: <code>tp -</code>"),
    },
})


# --- Telegram "Menu" (/) ro'yxati — set_my_commands, har til uchun alohida ---
BOT_COMMANDS: list[tuple[str, dict[str, str]]] = [
    ("start", {"uz": "Bosh menyu", "ru": "Главное меню", "en": "Main menu"}),
    ("dipfunded", {"uz": "Dip Funded hisoblari", "ru": "Счета Dip Funded", "en": "Dip Funded accounts"}),
    ("new", {"uz": "Yangi signal (sehrgar)", "ru": "Новый сигнал (мастер)", "en": "New signal (wizard)"}),
    ("stats", {"uz": "Statistika", "ru": "Статистика", "en": "Statistics"}),
    ("symbols", {"uz": "Juftliklar", "ru": "Пары", "en": "Pairs"}),
    ("open", {"uz": "Ochiq signallar", "ru": "Открытые сигналы", "en": "Open signals"}),
    ("equity", {"uz": "Equity grafigi", "ru": "График equity", "en": "Equity chart"}),
    ("pdf", {"uz": "Statistikani PDF hisobot sifatida olish", "ru": "Статистика в виде PDF-отчёта",
             "en": "Statistics as a PDF report"}),
    ("yordam", {"uz": "Yo'riqnoma: guruh ulash, signal kiritish",
                "ru": "Инструкция: подключение группы, ввод сигнала",
                "en": "Guide: connecting a group, entering signals"}),
    ("support", {"uz": "Murojaat — qo'llab-quvvatlashga yozish", "ru": "Написать в поддержку", "en": "Contact support"}),
    ("month", {"uz": "Oylik natijalar", "ru": "Результаты за месяц", "en": "Monthly results"}),
    ("year", {"uz": "Yillik natijalar", "ru": "Результаты за год", "en": "Yearly results"}),
    ("depozit", {"uz": "Depozitni ko'rish/belgilash", "ru": "Посмотреть/задать депозит",
                 "en": "View/set the deposit"}),
    ("cancel", {"uz": "Signalni bekor qilish (masalan: /cancel 12)",
                "ru": "Отменить сигнал (например: /cancel 12)", "en": "Cancel a signal (e.g. /cancel 12)"}),
    ("setup", {"uz": "Guruhni ro'yxatdan o'tkazish (faqat guruhda)",
               "ru": "Зарегистрировать группу (только в группе)", "en": "Register a group (in the group only)"}),
    ("top", {"uz": "Eng yaxshi guruhlar reytingi", "ru": "Рейтинг лучших групп", "en": "Top groups ranking"}),
    ("public", {"uz": "Guruhni /top reytingida ko'rsatish (admin)", "ru": "Показать группу в /top (админ)",
                "en": "Show the group in /top (admin)"}),
    ("havola", {"uz": "Guruhga qo'shilish tugmasi (admin)", "ru": "Кнопка вступления в группу (админ)",
                "en": "Group join button (admin)"}),
    ("taklif", {"uz": "Do'stlaringizni taklif qilish havolasi", "ru": "Ссылка для приглашения друзей",
                "en": "Invite friends link"}),
    ("sahifa", {"uz": "Guruhning ochiq natijalar sahifasi", "ru": "Публичная страница результатов группы",
                "en": "The group's public results page"}),
    ("hisobot", {"uz": "Avtomatik kunlik hisobot (guruh admini)", "ru": "Автоматический дневной отчёт (админ группы)",
                 "en": "Automatic daily report (group admin)"}),
    ("bekor", {"uz": "Joriy amalni bekor qilish", "ru": "Отменить текущее действие", "en": "Cancel the current action"}),
    ("til", {"uz": "Til / Язык / Language", "ru": "Til / Язык / Language", "en": "Til / Язык / Language"}),
]


def t(key: str, lang: str | None = None, **kwargs) -> str:
    """Tarjima. Kalit yoki tarjima topilmasa — o'zbekchaga, u ham
    bo'lmasa kalitning o'ziga qaytadi (ekran hech qachon bo'sh
    qolmasin). `kwargs` berilsa `str.format` bilan qo'yiladi."""
    lang = normalize(lang)
    row = STRINGS.get(key)
    if not row:
        return key
    text = row.get(lang) or row.get(DEFAULT_LANG) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            # Tarjimada noto'g'ri/yetishmaydigan o'rin qolsa ham xabar
            # YUBORILISHI kerak — xom matn bo'sh ekrandan yaxshiroq.
            return text
    return text


def missing() -> dict[str, list[str]]:
    """Qaysi kalitda qaysi til yozilmaganini qaytaradi — tarjimani
    to'ldirib borishda (va sinovda) tekshirish uchun."""
    out: dict[str, list[str]] = {}
    for key, row in STRINGS.items():
        gaps = [lg for lg in LANGS if not row.get(lg)]
        if gaps:
            out[key] = gaps
    return out
