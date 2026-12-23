"""708: yillik sarxisob — yil statistikasi, treyder turi, Stories rasmi (1080x1920) va ochiq havola sahifasi.

Hisob sof funksiyalarda (bazasiz) — test qilinadi. Yil 12 ta oylik sham ko'rinishida: har sham — shu oydagi jamlanma natija
(ochilish/yopilish/eng yuqori/eng past). Ochiq nusxada (`public`) $ faqat egasi ruxsat bersa bo'ladi: shamlar 0..1 ga keltiriladi.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import os
import re
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont

LIME, RED, INK, MUT = "#C2F23A", "#FF5C5C", "#F5F5F7", "#9DA197"
W, H = 1080, 1920
_FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fonts")
with open(os.path.join(os.path.dirname(_FD), "recap3d", "recap3d.js"), "rb") as _fh:
    JSV = hashlib.sha1(_fh.read()).hexdigest()[:8]           # rolik kodi o'zgarsa brauzer keshi yangilanadi
LI = {"uz": 0, "ru": 1, "en": 2}
MON = [["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"],
       ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"],
       ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]]

WD = [["Du", "Se", "Cho", "Pa", "Ju", "Sha", "Ya"], ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"], ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]]
WDL = [["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"],
       ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"],
       ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]]
PART = [["Tun", "Tong", "Kunduz", "Kechqurun"], ["Ночь", "Утро", "День", "Вечер"], ["Night", "Morning", "Daytime", "Evening"]]     # 0–6, 6–12, 12–18, 18–24
LOCAL = timedelta(hours=5)                                  # hafta kuni va kun vaqti Toshkent bo'yicha (foydalanuvchi zonasi saqlanmaydi)
# 7 bo'lim nomi
CH = {"in": ("Boshlanish", "Старт", "The Start"), "run": ("12 sham", "12 свечей", "12 Candles"), "res": ("Yakun", "Итог", "The Result"),
      "top": ("Sevimli tanga", "Любимая монета", "Main Coin"), "hit": ("Eng katta zarba", "Главный удар", "The Big Hit"),
      "rit": ("Ritm", "Ритм", "The Rhythm"), "typ": ("Siz kimsiz", "Кто вы", "Who You Are")}

# tur -> (nom, bir jumla, keyingi yil uchun maslahat), har biri uz/ru/en
TYPES = {
    "observer": (("Kuzatuvchi", "Наблюдатель", "The Observer"),
                 ("Bu yil bozorni o'rgandingiz. Keyingi yil — birinchi savdolar yili.",
                  "В этом году вы изучали рынок. Следующий — год первых сделок.",
                  "You spent this year studying the market. Next year is for the first trades."),
                 ("Simulyatorda boshlang yoki birjangizni ulang — keyingi sarxisob raqamlar bilan bo'ladi.",
                  "Начните с симулятора или подключите биржу — следующий итог будет с цифрами.",
                  "Start with paper trading or connect your exchange, and next year's recap will have numbers.")),
    "rookie": (("Yangi treyder", "Новичок", "The Rookie"),
               ("Birinchi savdolar ortda qoldi. Eng qiyini — boshlash edi.",
                "Первые сделки позади. Самым трудным было начать.",
                "The first trades are behind you. Starting was the hard part."),
               ("Har savdoga sabab yozib boring: 30 ta savdodan keyin o'z uslubingiz ko'rinadi.",
                "Записывайте причину каждой сделки: после 30 сделок станет виден ваш стиль.",
                "Write down the reason for each trade. After 30 of them your style will show.")),
    "sniper": (("Snayper", "Снайпер", "The Sniper"),
               ("Kam savdo qildingiz va ko'pincha nishonga urdingiz.",
                "Вы торговали редко и чаще всего попадали в цель.",
                "You traded rarely and mostly hit the target."),
               ("Sabringiz — ustunligingiz. Savdo sonini zerikkanda oshirmang.",
                "Терпение — ваше преимущество. Не увеличивайте число сделок от скуки.",
                "Patience is your edge. Don't add trades out of boredom.")),
    "machine": (("Mashina", "Машина", "The Machine"),
                ("Ko'p savdo, barqaror aniqlik. Tizim ishlayapti.",
                 "Много сделок, стабильная точность. Система работает.",
                 "Plenty of trades, steady accuracy. The system works."),
                ("Komissiyani kuzating: ko'p savdoda u eng katta xarajatga aylanadi.",
                 "Следите за комиссией: при частой торговле это главный расход.",
                 "Watch the fees: at this pace they become your biggest cost.")),
    "hunter": (("Trend ovchisi", "Охотник за трендом", "The Trend Hunter"),
               ("Ko'p xato qildingiz, lekin bitta yaxshi savdo bir nechta zararni qopladi.",
                "Ошибались часто, но одна хорошая сделка перекрывала несколько убытков.",
                "You were often wrong, but one good trade paid for several losses."),
               ("Zararni qisqa ushlash odatini saqlang — foydangiz shundan.",
                "Сохраните привычку резать убытки быстро — прибыль держится на ней.",
                "Keep cutting losses short. That is where your profit comes from.")),
    "marathon": (("Marafonchi", "Марафонец", "The Marathoner"),
                 ("Oylarning aksari foydada yopildi. Bu omad emas, odat.",
                  "Большинство месяцев закрыто в плюс. Это не удача, а привычка.",
                  "Most of your months closed green. That is habit, not luck."),
                 ("Hajmni sekin oshiring: foizda ishlagan tizim katta summada ham sinovdan o'tsin.",
                  "Увеличивайте объём постепенно: пусть система проверится и на больших суммах.",
                  "Scale up slowly and let the system prove itself at a larger size.")),
    "strategist": (("Strateg", "Стратег", "The Strategist"),
                   ("Yil foydada yopildi. Reja hissiyotdan ustun keldi.",
                    "Год закрыт в плюс. План оказался сильнее эмоций.",
                    "The year closed in profit. The plan beat the emotions."),
                   ("Eng yaxshi oyingizda nima qilganingizni qayta ko'rib chiqing va takrorlang.",
                    "Разберите, что вы делали в лучший месяц, и повторите это.",
                    "Look back at what you did in your best month and repeat it.")),
    "comeback": (("Qaytish ustasi", "Мастер камбэка", "The Comeback"),
                 ("Yil og'ir boshlandi, lekin oxirgi oylarda natija o'zgardi.",
                  "Год начался тяжело, но в последние месяцы результат развернулся.",
                  "The year started rough, but the last months turned around."),
                 ("Yil oxirida nimani o'zgartirganingizni yozib qo'ying — bu sizning yangi tizimingiz.",
                  "Запишите, что вы изменили в конце года, — это ваша новая система.",
                  "Write down what you changed late in the year. That is your new system.")),
    "believer": (("Umidvor", "Оптимист", "The Believer"),
                 ("Ko'p savdo foydada, lekin zararli savdolar uzoq ushlab turildi.",
                  "Большинство сделок в плюс, но убыточные держались слишком долго.",
                  "Most trades won, but the losing ones were held too long."),
                 ("Bitta qoida yilni o'zgartiradi: stopni kirishdan oldin qo'ying va surmang.",
                  "Одно правило изменит год: ставьте стоп до входа и не двигайте его.",
                  "One rule changes the year: set the stop before you enter and leave it there.")),
    "adrenaline": (("Adrenalin", "Адреналин", "The Adrenaline"),
                   ("Bozor sizsiz bir kun ham turmadi. Tezlik bor, endi tanlov kerak.",
                    "Рынок не прожил без вас и дня. Скорость есть, теперь нужен отбор.",
                    "The market never went a day without you. You have speed; now add selection."),
                   ("Kunlik savdo soniga chegara qo'ying: eng yaxshi 3 ta g'oya yetarli.",
                    "Ограничьте число сделок в день: трёх лучших идей достаточно.",
                    "Cap your daily trades. Your three best ideas are enough.")),
    "resilient": (("Chidamli", "Стойкий", "The Resilient"),
                  ("Yil oson bo'lmadi, lekin siz o'yindasiz. Ko'pchilik shu yerda to'xtaydi.",
                   "Год был непростым, но вы в игре. Многие останавливаются именно здесь.",
                   "It was not an easy year, but you are still in. Many stop right here."),
                  ("Keyingi yilda bitta savdoga hisobning 1% idan ko'p tavakkal qilmang.",
                   "В новом году рискуйте не более чем 1% счёта на сделку.",
                   "Next year, risk no more than 1% of the account per trade.")),
}

# 712: guruh va kanal — o'z nomlari va matnlari. tur -> ((guruh nomi uz/ru/en), (kanal nomi …), (jumla …), (maslahat …))
WT = {
    "observer": (("Sokin guruh", "Тихая группа", "The Quiet Group"), ("Sokin kanal", "Тихий канал", "The Quiet Channel"),
                 ("Bu yil yopilgan signal bo'lmadi. Keyingi yil — birinchi natijalar yili.", "В этом году закрытых сигналов не было. Следующий — год первых результатов.", "No closed signals this year. Next year is for the first results."),
                 ("Bitta signal bilan boshlang: natijasi sahifada o'zi hisoblanadi.", "Начните с одного сигнала: результат посчитается сам.", "Start with one signal. The result is tracked for you.")),
    "rookie": (("Yangi guruh", "Новая группа", "The New Group"), ("Yangi kanal", "Новый канал", "The New Channel"),
               ("Birinchi signallar yopildi. Tarix endi yozilyapti.", "Первые сигналы закрыты. История только начинается.", "The first signals are closed. The track record starts here."),
               ("Har signalga stop qo'ying — obunachilar avval shunga qaraydi.", "Ставьте стоп в каждом сигнале — на это смотрят в первую очередь.", "Put a stop in every signal. It is the first thing members look at.")),
    "sniper": (("Snayperlar", "Снайперы", "The Snipers"), ("Snayper kanal", "Канал-снайпер", "The Sniper Channel"),
               ("Signal kam, lekin ko'pi nishonga urdi.", "Сигналов немного, но большинство попало в цель.", "Few signals, and most of them hit the target."),
               ("Sifatni saqlang: signal so'rashsa ham shoshilmang.", "Держите качество: не торопитесь, даже если просят сигнал.", "Keep the bar high, even when people ask for more signals.")),
    "machine": (("Signal zavodi", "Фабрика сигналов", "Signal Factory"), ("Signal zavodi", "Фабрика сигналов", "Signal Factory"),
                ("Ko'p signal, barqaror aniqlik. Tizim ishlayapti.", "Много сигналов и стабильная точность. Система работает.", "Plenty of signals with steady accuracy. The system works."),
                ("Eng kuchli juftliklarni ajratib ko'rsating — kuzatish osonlashadi.", "Выделяйте самые сильные пары — так проще следить.", "Highlight your strongest pairs so members can keep up.")),
    "hunter": (("Trend ovchilari", "Охотники за трендом", "The Trend Hunters"), ("Trend kanali", "Канал трендов", "The Trend Channel"),
               ("Xato signal ko'p, lekin yaxshilari ularni qoplab ketdi.", "Ошибок хватало, но удачные сигналы их перекрыли.", "Many misses, but the good calls paid for them."),
               ("Buni oldindan tushuntiring: ketma-ket stoplar — tizimning bir qismi.", "Объясняйте заранее: серия стопов — часть системы.", "Explain it upfront: a run of stops is part of this system.")),
    "marathon": (("Barqaror guruh", "Стабильная группа", "The Steady Group"), ("Barqaror kanal", "Стабильный канал", "The Steady Channel"),
                 ("Oylarning aksari foydada. Bu omad emas, tizim.", "Большинство месяцев в плюсе. Это не удача, а система.", "Most months were green. That is a system, not luck."),
                 ("Oylik natijani muntazam e'lon qiling — ishonch shundan keladi.", "Регулярно публикуйте итоги месяца — так растёт доверие.", "Publish monthly results. That is how trust grows.")),
    "strategist": (("Strateglar", "Стратеги", "The Strategists"), ("Strateg kanal", "Канал-стратег", "The Strategist Channel"),
                   ("Yil foydada. Reja hissiyotdan ustun keldi.", "Год в плюсе. План оказался сильнее эмоций.", "The year is in profit. The plan beat the emotions."),
                   ("Eng yaxshi oy signallarini tahlil qilib, a'zolar bilan bo'lishing.", "Разберите сигналы лучшего месяца вместе с участниками.", "Review your best month's signals together with members.")),
    "comeback": (("Qaytish yili", "Год камбэка", "The Comeback"), ("Qaytish yili", "Год камбэка", "The Comeback"),
                 ("Yil og'ir boshlandi, oxirgi oylar natijani o'zgartirdi.", "Год начался тяжело, последние месяцы изменили результат.", "A rough start, then the last months changed the picture."),
                 ("Nimani o'zgartirganingizni yozib, qoidaga aylantiring.", "Запишите, что изменили, и сделайте это правилом.", "Write down what you changed and make it a rule.")),
    "believer": (("Umidvorlar", "Оптимисты", "The Believers"), ("Umidvor kanal", "Канал-оптимист", "The Believer Channel"),
                 ("Ko'p signal foydada, lekin zararlilari uzoq ushlab turildi.", "Большинство сигналов в плюс, но убыточные держались долго.", "Most signals won, but the losing ones ran too long."),
                 ("Stopni surmaslikni guruh qoidasiga aylantiring.", "Сделайте правилом: стоп не двигаем.", "Make it a house rule: the stop does not move.")),
    "adrenaline": (("Adrenalin", "Адреналин", "The Adrenaline"), ("Tezkor kanal", "Скоростной канал", "The Fast Channel"),
                   ("Signal ko'p, sur'at baland. Endi tanlov kerak.", "Сигналов много, темп высокий. Теперь нужен отбор.", "Lots of signals at high speed. Now it needs selection."),
                   ("Kuniga eng yaxshi 2–3 ta g'oyani qoldiring.", "Оставляйте 2–3 лучшие идеи в день.", "Keep only the two or three best ideas a day.")),
    "resilient": (("Chidamlilar", "Стойкие", "The Resilient"), ("Chidamli kanal", "Стойкий канал", "The Resilient Channel"),
                  ("Yil oson bo'lmadi, lekin natijalar ochiq turibdi. Bu hurmatga loyiq.", "Год был непростым, но результаты открыты. Это достойно уважения.", "Not an easy year, but the results are public. That deserves respect."),
                  ("Bitta signalda hisobning 1% idan ko'p tavakkal qilmaslikni yozib boring.", "Указывайте риск: не более 1% счёта на сигнал.", "State the risk: no more than 1% of the account per signal.")),
}


def ttype(s: dict, i: int) -> tuple:
    """(nom, jumla, maslahat) — shaxsiy yoki guruh/kanal matni."""
    k = s.get("kind", "me")
    t = TYPES[s["type"]] if k == "me" else (WT[s["type"]][k == "channel"], *WT[s["type"]][2:])
    return t[0][i], t[1][i], t[2][i]


TX = {
    "yours": ("{y}-yilingiz", "Ваш {y} год", "Your {y}"),
    "plus": ("Yil foydada", "Год в плюсе", "The year is in profit"),
    "minus": ("Yil zararda", "Год в минусе", "The year is at a loss"),
    "zero": ("Bozorni kuzatish yili", "Год наблюдения за рынком", "A year of watching the market"),
    "net": ("Komissiyadan keyingi natija", "Результат после комиссий", "Result after fees"),
    "best_ws": ("Eng yaxshi signal", "Лучший сигнал", "Best signal"), "worst_ws": ("Eng og'ir signal", "Худший сигнал", "Worst signal"),
    "share_ws": ("Signallar ulushi", "Доля сигналов", "Share of signals"), "pw_ws": ("Haftasiga signal", "Сигналов в неделю", "Signals a week"),
    "n_ws": ("Signal", "Сигналов", "Signals"), "days_ws": ("Faol kun", "Активных дней", "Active days"), "mem_group": ("A'zolar", "Участников", "Members"),
    "mem_channel": ("Obunachilar", "Подписчиков", "Subscribers"), "avg_r": ("O'rtacha R", "Средний R", "Average R"),
    "who_group": ("Qanday guruh", "Какая группа", "What Kind of Group"), "who_channel": ("Qanday kanal", "Какой канал", "What Kind of Channel"),
    "yr_group": ("Guruhning {y}-yili", "{y} год группы", "The group's {y}"), "yr_channel": ("Kanalning {y}-yili", "{y} год канала", "The channel's {y}"),
    "cta_group": ("Guruhga qo'shiling", "Вступайте в группу", "Join the group"), "cta_channel": ("Kanalga obuna bo'ling", "Подпишитесь на канал", "Follow the channel"),
    "tt_group": ("Guruh turi", "Тип группы", "Group type"), "tt_channel": ("Kanal turi", "Тип канала", "Channel type"),
    "n": ("Savdo", "Сделок", "Trades"), "wr": ("Aniqlik", "Точность", "Win rate"),
    "sym": ("Sevimli juftlik", "Любимая пара", "Favourite pair"), "bm": ("Eng yaxshi oy", "Лучший месяц", "Best month"),
    "streak": ("Ketma-ket g'alaba", "Побед подряд", "Wins in a row"), "days": ("Savdo kuni", "Торговых дней", "Trading days"),
    "best": ("Eng yaxshi savdo", "Лучшая сделка", "Best trade"), "worst": ("Eng og'ir savdo", "Худшая сделка", "Worst trade"),
    "since": ("Biz bilan", "С нами", "With us"), "dn": ("{n} kun", "{n} дн.", "{n} days"),
    "wm": ("Eng og'ir oy", "Худший месяц", "Worst month"), "gm": ("Foydali oylar", "Прибыльных месяцев", "Green months"),
    "pf": ("Foyda omili", "Профит-фактор", "Profit factor"), "share": ("Savdolar ulushi", "Доля сделок", "Share of trades"),
    "coins": ("Turli juftliklar", "Разных пар", "Different pairs"), "wd": ("Eng faol kun", "Самый активный день", "Busiest day"),
    "part": ("Kun vaqti", "Время дня", "Time of day"), "pw": ("Haftasiga savdo", "Сделок в неделю", "Trades a week"),
    "xavg": ("O'rtacha foydadan", "Больше средней прибыли", "Versus average win"),
    "snd": ("Tovush", "Звук", "Sound"),
    "more": ("Ulashish va saqlash", "Поделиться и сохранить", "Share and save"),
    "how_c": ("Havola nusxalanadi. Instagram'da rasmni Stories'ga qo'ying → stiker → «Havola» → joylang.",
              "Ссылка копируется. В Instagram добавьте картинку в Stories → стикер → «Ссылка» → вставьте.",
              "The link is copied. In Instagram, add the image to your story → sticker → Link → paste."),
    "tap": ("Davom etish uchun bosing", "Нажмите, чтобы продолжить", "Tap to continue"),
    "keep": ("4K video bir necha daqiqa tayyorlanishi mumkin. Bu sahifani yopmang, ekran o'chmasin.",
             "4K-видео может готовиться несколько минут. Не закрывайте страницу и не гасите экран.",
             "A 4K video can take a few minutes. Keep this page open and the screen on."),
    "vid": ("Video tayyorlanmoqda", "Готовим видео", "Making the video"), "nov": ("Bu qurilmada video tayyorlab bo'lmadi — rasm ulashiladi",
            "На этом устройстве не удалось собрать видео — отправим картинку", "Video isn't supported on this device, sharing the image instead"),
    "n3d": ("3D ko'rinish bu qurilmada ishlamadi", "3D не поддерживается на этом устройстве", "3D isn't supported on this device"),
    "tt": ("Treyder turi", "Тип трейдера", "Trader type"),
    "adv": ("Keyingi yil uchun", "На следующий год", "For next year"),
    "src": ("Manba", "Источник", "Source"), "from": ("{d} dan", "с {d}", "since {d}"),
    "live": ("Yil hali tugamadi — raqamlar 31-dekabrgacha yangilanadi", "Год ещё не закончился — цифры обновляются до 31 декабря",
             "The year isn't over yet. Numbers update until December 31"),
    "ig": ("Instagram Stories'ga ulashish", "Поделиться в Instagram Stories", "Share to Instagram Stories"),
    "fl": ("Asl sifatda fayl qilib olish", "Скачать файлом в исходном качестве", "Get the original file"),
    "up": ("Yuborilyapti", "Отправляем", "Uploading"),
    "cut": ("Internet uzildi — qayta bosing, qolgan joyidan davom etadi", "Связь прервалась — нажмите ещё раз, продолжим с того же места",
            "The connection dropped. Tap again to continue where it stopped"),
    "nosnd": ("Tovush qo'shilmadi — internetni tekshirib, videoni qayta tayyorlang", "Звук не добавился — проверьте интернет и подготовьте видео заново",
              "The sound wasn't added. Check your connection and make the video again"),
    "sent": ("Fayl bot chatiga yuborildi", "Файл отправлен в чат бота", "The file is in your bot chat"),
    "mk": ("Stories videosini tayyorlash", "Подготовить видео для Stories", "Make the Stories video"),
    "sum_pct": ("Savdolar foizi yig'indisi", "Сумма процентов по сделкам", "Sum of trade percentages"),
    "save": ("Rasmni saqlash", "Сохранить картинку", "Save image"), "copy": ("Havolani nusxalash", "Скопировать ссылку", "Copy link"),
    "copied": ("Havola nusxalandi", "Ссылка скопирована", "Link copied"),
    "how": ("Havola nusxalanadi. Instagram'da videoni Stories'ga qo'ying → stiker → «Havola» → joylang.",
            "Ссылка копируется. В Instagram добавьте видео в Stories → стикер → «Ссылка» → вставьте.",
            "The link is copied. In Instagram, add the video to your story → sticker → Link → paste."),
    "money": ("Summani ($) ko'rsatish", "Показывать сумму ($)", "Show the amount ($)"),
    "cta": ("O'z sarxisobingizni ko'ring", "Посмотреть свои итоги", "See your own recap"),
    "off": ("Sarxisob 15-dekabrdan 31-yanvargacha ochiq", "Итоги доступны с 15 декабря по 31 января", "The recap is open from December 15 to January 31"),
    "err": ("Yuklanmadi. Qayta urinib ko'ring.", "Не загрузилось. Попробуйте ещё раз.", "Couldn't load. Please try again."),
    "journal": ("Jurnal", "Журнал", "Journal"), "paper": ("Simulyator", "Симулятор", "Paper trading"),
    "trader": ("Treyder", "Трейдер", "Trader"),
}


def tx(k: str, lang: str, **kw) -> str:
    return TX[k][LI.get(lang, 0)].format(**kw) if kw else TX[k][LI.get(lang, 0)]


def season(now: datetime) -> int | None:
    """Qaysi yil sarxisobi ochiq: 15-dekabr – 31-yanvar, aks holda None."""
    if now.month == 12 and now.day >= 15:
        return now.year
    return now.year - 1 if now.month == 1 else None


def cards_only(now: datetime) -> bool:
    """713: 3-yanvar 00:00 (Toshkent) dan animatsiya va video yo'q — faqat kartalar (egasi qarori)."""
    return now.month == 1 and now + LOCAL >= datetime(now.year, 1, 3, tzinfo=timezone.utc)


def bounds(y: int) -> tuple[datetime, datetime]:
    return datetime(y, 1, 1, tzinfo=timezone.utc), datetime(y + 1, 1, 1, tzinfo=timezone.utc)


def build(ev: list, costs: list, y: int, now: datetime) -> dict:
    """ev: [{sym, t(ms), pnl}], costs: [(t(ms), summa)] — komissiya/funding. Yil statistikasi."""
    a, b = (int(x.timestamp() * 1000) for x in bounds(y))
    ev = sorted((e for e in ev if a <= e["t"] < b), key=lambda e: e["t"])
    costs = [c for c in costs if a <= c[0] < b]
    d = lambda t: datetime.fromtimestamp(t / 1000, timezone.utc)
    flow = sorted([(e["t"], e["pnl"]) for e in ev] + costs)
    cum, months = 0.0, [None] * 12
    for t, v in flow:
        m = d(t).month - 1
        c = months[m] or [cum, cum, cum, cum]            # [ochilish, eng yuqori, eng past, yopilish]
        cum += v
        months[m] = [c[0], max(c[1], cum), min(c[2], cum), cum]
    wins, loss = [e["pnl"] for e in ev if e["pnl"] > 0], [e["pnl"] for e in ev if e["pnl"] < 0]
    syms, run, streak = {}, 0, 0
    for e in ev:
        syms[e["sym"]] = syms.get(e["sym"], 0) + 1
        run = run + 1 if e["pnl"] > 0 else 0
        streak = max(streak, run)
    n = len(ev)
    delta = {i: c[3] - c[0] for i, c in enumerate(months) if c}
    bm = max(delta, key=delta.get) if delta else None
    best, worst = (max(ev, key=lambda e: e["pnl"]), min(ev, key=lambda e: e["pnl"])) if n else (None, None)
    wm = min(delta, key=delta.get) if delta else None
    wd, part = [0] * 7, [0] * 4
    for e in ev:
        q = d(e["t"]) + LOCAL
        wd[q.weekday()] += 1
        part[q.hour // 6] += 1
    day = lambda e: [e["sym"], e["pnl"], d(e["t"]).day, d(e["t"]).month - 1]
    weeks = max(1.0, (min(now.timestamp() * 1000, b) - ev[0]["t"]) / 604_800_000) if n else 1.0
    s = {"y": y, "n": n, "net": round(cum, 2), "wr": len(wins) / n * 100 if n else 0.0,
         "rr": (sum(wins) / len(wins)) / (-sum(loss) / len(loss)) if wins and loss else None,
         "sym": max(syms, key=syms.get) if syms else None, "streak": streak, "days": len({d(e["t"]).date() for e in ev}),
         "bm": bm if bm is not None and delta[bm] > 0 else None, "months": months, "per_week": n / weeks,
         "wm": wm if wm is not None and delta[wm] < 0 else None, "gm": [sum(v > 0 for v in delta.values()), len(delta)],
         "pf": sum(wins) / -sum(loss) if wins and loss else None, "avg_win": sum(wins) / len(wins) if wins else None,
         "top": sorted(syms.items(), key=lambda x: -x[1])[:3], "coins": len(syms), "wd": wd, "part": part,
         "best": day(best) if best and best["pnl"] > 0 else None,
         "worst": day(worst) if worst and worst["pnl"] < 0 else None, "first": ev[0]["t"] if n else None}
    s["type"] = trader_type(s)
    return s


def trader_type(s: dict) -> str:
    """Natija va uslubga qarab bitta tur. Tartib muhim: aniqroq belgi birinchi."""
    if not s["n"]:
        return "observer"
    if s["n"] < 5:
        return "rookie"
    ms = [c[3] - c[0] for c in s["months"] if c]
    rr = s["rr"]
    if s["net"] > 0:
        if len(ms) >= 4 and sum(m > 0 for m in ms) / len(ms) >= 0.75:
            return "marathon"
        if s["wr"] >= 55:
            return "machine" if s["per_week"] >= 5 else "sniper"
        if s["wr"] < 50 and rr is not None and rr >= 1.5:
            return "hunter"
        return "strategist"
    if len(ms) >= 4 and sum(ms[-2:]) > 0 and sum(ms[:-2]) < 0:
        return "comeback"
    if s["per_week"] >= 20:
        return "adrenaline"
    if s["wr"] >= 50 and rr is not None and rr < 1:
        return "believer"
    return "resilient"


def public(s: dict, name: str, lang: str, money: bool) -> dict:
    """Ochiq havola uchun nusxa. $ faqat `money` bo'lsa (jurnal foizi — doim). Shamlar nisbiy (0..1)."""
    lo = min([0.0] + [c[2] for c in s["months"] if c])
    hi = max([0.0] + [c[1] for c in s["months"] if c])
    k = (hi - lo) or 1.0
    show = money or s["unit"] == "%"
    trade = lambda e: [e[0], e[1] if show else None, e[2], e[3]] if e else None
    return {"y": s["y"], "name": clean(name) or tx("trader", lang), "lang": lang, "type": s["type"], "n": s["n"], "wr": round(s["wr"]),
            "sym": s["sym"], "bm": s["bm"], "streak": s["streak"], "days": s["days"], "joined": s.get("joined"),
            "kind": s.get("kind", "me"), "ex": s.get("ex"), "mem": s.get("mem"), "join": s.get("join"), "avg_r": s.get("avg_r"),
            "up": s["net"] > 0, "unit": s["unit"], "net": s["net"] if show else None, "paper": s["src"] == "paper",
            "wm": s["wm"], "gm": s["gm"], "pf": round(s["pf"], 2) if s["pf"] else None, "top": s["top"], "coins": s["coins"], "wd": s["wd"], "part": s["part"],
            "pw": round(s["per_week"], 1), "best": trade(s["best"]), "worst": trade(s["worst"]),
            # ustunlar nisbati va «o'rtacha foydadan necha barobar» — $ ni oshkor qilmaydi
            "bw": round(min(1.0, s["best"][1] / -s["worst"][1]), 3) if s["best"] and s["worst"] else 1.0,
            "wb": round(min(1.0, -s["worst"][1] / s["best"][1]), 3) if s["best"] and s["worst"] else 1.0,
            "xavg": round(s["best"][1] / s["avg_win"], 1) if s["best"] else None,
            "c": [[round((v - lo) / k, 4) for v in c] if c else None for c in s["months"]], "z": round(-lo / k, 4)}


def view(p: dict) -> dict:
    """Ochiq nusxa + 3D rolik (static/recap3d) uchun matnlar. `ch`: har bo'lim — nom va kataklar [yozuv, qiymat, son?, birlik?]."""
    lang, i = p["lang"], LI.get(p["lang"], 0)
    ws = p.get("kind", "me") != "me"
    c = lambda k, v, num=None, suf="": [tx(k + "_ws" if ws and k + "_ws" in TX else k, lang), v, num, suf]
    mon = lambda m: MON[i][m] if m is not None else None
    def tr(k, e):
        return c(k, f"{pair(e[0])} · " + (amount(e[1], p["unit"]) if e[1] is not None else f"{e[2]} {MON[i][e[3]]}")) if e else None
    cells = {"in": [c("n", None, p["n"]), c("days", None, p["days"])] if p["n"] else [c("since", tx("dn", lang, n=p["joined"]))] if p.get("joined") else []}
    if p["n"]:
        cells.update({
            "run": [c("bm", mon(p["bm"])), c("wm", mon(p["wm"])), c("gm", f"{p['gm'][0]} / {p['gm'][1]}")],
            "res": [c("wr", None, p["wr"], "%"), c("pf", f"{p['pf']:.2f}" if p["pf"] else None)],
            "top": [c("sym", pair(p["sym"])), c("share", None, round(p["top"][0][1] / p["n"] * 100), "%"), c("coins", None, p["coins"])],
            "hit": [tr("best", p["best"]), tr("worst", p["worst"]), c("xavg", f"×{p['xavg']:g}" if p["xavg"] else None), c("streak", None, p["streak"])],
            "rit": [c("wd", WDL[i][p["wd"].index(max(p["wd"]))]), c("part", PART[i][p["part"].index(max(p["part"]))]), c("pw", f"{p['pw']:g}")]})
    kd = p.get("kind", "me")
    if kd != "me":                                           # 712: guruh/kanal — signal tilida, a'zolar soni va o'rtacha R bilan
        cells["in"] = ([c("n_ws", None, p["n"]), c("days_ws", None, p["days"])] if p["n"] else []) + ([c("mem_" + kd, None, p["mem"])] if p.get("mem") else [])
        if p["n"] and p.get("avg_r") is not None:
            cells["res"].append(c("avg_r", f"{p['avg_r']:+.2f}R".replace("-", "−")))
    names = {**{k: v[i] for k, v in CH.items()}, **({} if kd == "me" else {"typ": tx("who_" + kd, lang)})}
    ks = list(CH) if p["n"] else ["in", "typ"]
    t = ttype(p, i)
    return {**p, "x": {"ch": [[k, names[k], [q for q in cells.get(k, []) if q and (q[1] or q[2] is not None)]] for k in ks], "mon": MON[i], "wd": WD[i],
                       "type": t[0], "desc": t[1], "hello": tx("yours" if kd == "me" else "yr_" + kd, lang, y=p["y"]) + (f" · {p['ex']}" if p.get("ex") else ""), "cta": tx("cta_" + kd if p.get("join") else "cta", lang), "tap": tx("tap", lang),
                       "url": re.sub(r"^https?://", "", p.get("join") or "")[:34], "head": tx("plus" if p["up"] else "minus", lang), "note": tx("paper", lang) if p["paper"] else tx("sum_pct", lang) if p["unit"] == "%" and p["n"] else ""}}


def payload(s: dict, lang: str, url: str, live: bool, cards: bool = False) -> dict:
    """/api/app/recap javobi: rolik nusxasi $ siz (`p`) va $ bilan (`pm`) — almashtirish serverga qaytmasdan; yil matnlari."""
    i = LI[lang]
    return {"ok": True, "url": url, "live": live, "cards": cards, "p": view(public(s, s["name"], lang, False)), "pm": view(public(s, s["name"], lang, True)),
            "src": s["src"], "srcs": s["srcs"], "key": s.get("key"), "alts": s.get("alts") or [], "first": s["first"], "costs": s["costs"], "adv": ttype(s, i)[2], "js": JSV, "tx": {k: v[i] for k, v in TX.items()}}


def clean(name: str | None) -> str:
    """Kartadagi shriftda bor belgilar (lotin, kirill) — emoji va boshqa yozuvlar bo'sh katak bo'lib chiqmasin."""
    s = "".join(ch for ch in (name or "") if ch.isalnum() and ord(ch) < 0x530 or ch in " .'-_ʻʼ’")
    return " ".join(s.split())[:24]


def amount(v: float, unit: str) -> str:
    a = f"{abs(v):,.0f}" if abs(v) >= 1000 else f"{abs(v):,.2f}"
    sg = "+" if v > 0 else "−" if v < 0 else ""
    return f"{sg}${a}" if unit == "$" else f"{sg}{a}%"


def pair(s: str | None) -> str:
    s = (s or "").upper()
    for q in ("USDT", "USDC"):
        if s.endswith(q) and len(s) > len(q):
            return s[:-len(q)]
    return s


def _f(name: str, px: int):
    return ImageFont.truetype(os.path.join(_FD, "Unbounded_800ExtraBold.ttf" if name == "h" else "Inter_600SemiBold.ttf"), px)


def _fit(d, text: str, name: str, px: int, w: int, lo: int = 28):
    f = _f(name, px)
    while px > lo and d.textlength(text, font=f) > w:
        px -= 2
        f = _f(name, px)
    return f


def _wrap(d, text: str, f, w: int) -> list:
    out, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if cur and d.textlength(t, font=f) > w:
            out.append(cur)
            cur = word
        else:
            cur = t
    return out + [cur]


def story(p: dict) -> bytes:
    """Stories rasmi. Tepa 250 va past 300 px bo'sh: Instagram boshqaruvlari va havola stikeri uchun."""
    lang, li = p["lang"], LI.get(p["lang"], 0)
    im = Image.new("RGB", (W, H), "#0B0C0A")
    d = ImageDraw.Draw(im)
    P = 84
    acc = LIME if p["up"] or not p["n"] else RED
    d.text((P, 250), p["name"], font=_fit(d, p["name"], "t", 46, 600), fill=INK, anchor="ls")
    d.text((W - P, 250), str(p["y"]), font=_f("h", 46), fill=INK, anchor="rs")
    # Tur — asosiy yozuv
    d.text((P, 344), tx("tt" if p.get("kind", "me") == "me" else "tt_" + p["kind"], lang), font=_f("t", 34), fill=MUT, anchor="ls")
    nm, ds, _ = ttype(p, li)
    f = _f("h", 124)
    ln = _wrap(d, nm, f, W - 2 * P)
    big = min(_fit(d, x, "h", 124, W - 2 * P).size for x in ln)
    f = _f("h", big)
    y = 344 + 34
    for x in ln:
        y += int(big * 1.08)
        d.text((P - 4, y), x, font=f, fill=INK if acc == RED else LIME, anchor="ls")   # zararda ham tur nomi «jazo» rangida emas
    fd = _f("t", 38)
    y += 28
    for x in _wrap(d, ds, fd, W - 2 * P):
        y += 52
        d.text((P, y), x, font=fd, fill=INK, anchor="ls")
    # Yil shamlari — qolgan balandlikni egallaydi
    x0, x1, y0, y1 = P, W - P, y + 70, 1240
    step, bw = (x1 - x0) / 12, 44
    if p["n"]:
        Y = lambda v: y1 - v * (y1 - y0)
        zy = Y(p["z"])
        for i in range(int(x0), int(x1), 18):
            d.line((i, zy, i + 8, zy), fill="#4A4D46", width=2)
        for i, c in enumerate(p["c"]):
            cx = x0 + step * (i + .5)
            d.text((cx, y1 + 46), MON[li][i], font=_f("t", 24), fill=INK if i == p["bm"] else "#6D7168", anchor="ms")
            if not c:
                continue
            o, h, l, cl = c
            col = LIME if cl >= o else RED
            d.line((cx, Y(h), cx, Y(l)), fill=col, width=5)
            a, b = Y(max(o, cl)), Y(min(o, cl))
            if b - a < 6:
                a, b = (a + b) / 2 - 3, (a + b) / 2 + 3
            d.rounded_rectangle((cx - bw / 2, a, cx + bw / 2, b), radius=6, fill=col)
        cells = [(tx("n" if p.get("kind", "me") == "me" else "n_ws", lang), str(p["n"])), (tx("wr", lang), f"{p['wr']}%"),
                 (tx("sym", lang), pair(p["sym"])), (tx("streak", lang), str(p["streak"]))]
        head = tx("plus" if p["up"] else "minus", lang) + (f"  {amount(p['net'], p['unit'])}" if p["net"] is not None else "")
        if p["paper"]:
            head += f" · {tx('paper', lang)}"
    else:
        # Savdosi yo'q: soxta grafik emas — brend belgisi (5 sham, CLAUDE.md «Logo» o'lchamlari)
        k, my = (y1 - y0) / 620, y0
        ox = W / 2 - 511.5 * k
        for bx, by in ((295, 443), (386, 385), (477, 443), (568, 385), (659, 443)):
            d.rectangle((ox + bx * k, my + (by - 300) * k, ox + (bx + 70) * k, my + (by - 300 + 194) * k), fill="#2A2D27")
        cells = [(tx("since", lang), tx("dn", lang, n=p["joined"]))] if p.get("joined") else []
        head = tx("zero", lang)
    d.text((P, 1364), head, font=_fit(d, head, "t", 42, W - 2 * P), fill=acc if p["n"] else INK, anchor="ls")
    cw = (W - 2 * P) / 2
    for i, (lb, v) in enumerate(cells):
        cx, cy = P + cw * (i % 2), 1470 + 128 * (i // 2)
        d.text((cx, cy), v, font=_fit(d, v, "h", 50, int(cw) - 30), fill=INK, anchor="ls")
        d.text((cx, cy + 42), lb, font=_f("t", 28), fill=MUT, anchor="ls")
    d.text((W / 2, 1722), "tradecontroller.app", font=_f("t", 34), fill=MUT, anchor="ms")
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=92, optimize=True)
    return out.getvalue()


def page(p: dict, key: str, ver: int, base: str, bot: str, cards: bool = False) -> str:
    """Stories havolasi ochadigan sahifa: 3D rolik (ishlamasa — rasm) va «o'zimnikini ko'rish»."""
    lang, e = p["lang"], html.escape
    title = f"{p['name']} · {ttype(p, LI.get(lang, 0))[0]} · {p['y']}"
    img = f"{base}/y/{key}.jpg?v={ver}"
    go = p.get("join") or (f"https://t.me/{bot}?startapp=recap" if bot else base + "/app")
    data = json.dumps(view(p), ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="robots" content="noindex"><meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(ttype(p, LI.get(lang, 0))[1])}"><meta property="og:image" content="{e(img)}">
<meta property="og:image:width" content="{W}"><meta property="og:image:height" content="{H}"><meta name="twitter:card" content="summary_large_image">
<style>*{{box-sizing:border-box;margin:0}}body{{background:#050506;color:#f5f5f7;font:600 16px/1.4 -apple-system,BlinkMacSystemFont,Inter,Roboto,sans-serif;min-height:100dvh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:16px}}
.v{{position:relative;height:min(calc(100dvh - 130px),calc((100vw - 32px)*16/9));aspect-ratio:9/16;border-radius:20px;overflow:hidden;background:#0b0c0a}}.v>*{{position:absolute;inset:0;width:100%;height:100%}}
.v button{{border:0;background:none;cursor:pointer;color:#f5f5f7}}.v .m{{inset:8px 8px auto auto;width:44px;height:44px}}.v .m[hidden]{{display:none}}.m[aria-pressed=true] .x,.m[aria-pressed=false] .w{{display:none}}.b{{display:block;width:100%;max-width:380px;text-align:center;background:#c2f23a;color:#0b0c0a;text-decoration:none;padding:15px 18px;border-radius:14px;font-weight:700}}
.b:focus-visible,.v button:focus-visible{{outline:3px solid #fff;outline-offset:-3px}}.s{{font-size:14px;color:#9da197}}</style></head><body>
<div class="v"><img src="{e(img)}" alt="{e(title)}"><canvas hidden></canvas><button class="n" aria-label="{e(tx('tap', lang))}"></button>
<button class="m" aria-pressed="false" aria-label="{e(tx('snd', lang))}" hidden><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9v6h4l5 4V5L8 9z"/><path class="x" d="M17 9.5l5 5M22 9.5l-5 5"/><path class="w" d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/></svg></button></div>
<a class="b" href="{e(go)}">{e(tx('cta_' + p['kind'] if p.get('join') else 'cta', lang))}</a><a class="s" href="{e(base)}/">tradecontroller.app</a>
<script type="application/json" id="d">{data}</script><script type="module">
const c=document.querySelector('canvas');try{{const m=await import('/r3/recap3d.js?v={JSV}');const p=await m.mount(c,JSON.parse(document.getElementById('d').textContent),{{calm:{str(cards).lower()}||matchMedia('(prefers-reduced-motion:reduce)').matches}});
c.hidden=false;document.querySelector('.v img').remove();document.querySelector('.n').onclick=()=>p.next();const s=document.querySelector('.m');s.hidden={str(cards).lower()};s.onclick=()=>{{const v=p.muted;s.setAttribute('aria-pressed',v);p.sound(v).catch(()=>{{p.sound(false);s.setAttribute('aria-pressed',false)}})}};p.play()}}catch(e){{c.remove()}}
</script></body></html>"""
