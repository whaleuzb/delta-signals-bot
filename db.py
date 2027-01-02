"""PostgreSQL qatlami — schema va so'rovlar.

Multi-tenant: har bir signal bitta workspace'ga tegishli.
  - type='group'    — Telegram guruhi, /setup orqali ro'yxatdan o'tgan.
                       group_chat_id/group_topic_id'ga signal e'lon qilinadi,
                       shu guruh a'zolari statistikani ko'ra oladi.
  - type='personal' — shaxsiy jurnal, hech qayerga e'lon qilinmaydi,
                       faqat owner_id o'zi ko'ra oladi.
"""
import contextvars
import json
import logging
import secrets
from datetime import datetime, timezone
from decimal import Decimal

import asyncpg
import config

log = logging.getLogger("db")


def _d(x):
    """asyncpg NUMERIC ustunga float qabul qilmaydi — Decimal ga o'giramiz."""
    if x is None:
        return None
    return Decimal(str(x))

_pool: asyncpg.Pool | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
    id              SERIAL PRIMARY KEY,
    type            TEXT        NOT NULL,   -- 'group' | 'personal'
    owner_id        BIGINT      NOT NULL,   -- shu workspace admini (yagona)
    group_chat_id   BIGINT,                 -- faqat type='group'
    group_topic_id  BIGINT,                 -- ixtiyoriy, forum mavzusi
    name            TEXT        NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (group_chat_id)
    -- Egalik cheklovi `is_channel` ustuni bilan birga MIGRATE blokida
    -- (idx_ws_owner_kind): bitta odam — bitta shaxsiy, bitta guruh VA
    -- bitta kanal.
);

CREATE TABLE IF NOT EXISTS signals (
    id              SERIAL PRIMARY KEY,
    symbol          TEXT        NOT NULL,
    side            TEXT        NOT NULL DEFAULT 'LONG',
    entry           NUMERIC     NOT NULL,
    sl              NUMERIC     NOT NULL,          -- joriy stop (BE ga ko'chishi mumkin)
    sl_initial      NUMERIC     NOT NULL,          -- R hisobi uchun asl stop
    tps             NUMERIC[]   NOT NULL,
    tp_hit          INT         NOT NULL DEFAULT 0,
    filled_pct      NUMERIC     NOT NULL DEFAULT 0,   -- pozitsiyaning sotilgan ulushi (0..1)
    realized_pct    NUMERIC     NOT NULL DEFAULT 0,   -- to'plangan foiz
    status          TEXT        NOT NULL DEFAULT 'PENDING',
    -- PENDING | ACTIVE | TP | SL | BREAKEVEN | EXPIRED | CANCELLED
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    opened_at       TIMESTAMPTZ,
    closed_at       TIMESTAMPTZ,
    exit_price      NUMERIC,
    pnl_pct         NUMERIC,
    r_multiple      NUMERIC,
    last_checked_ms BIGINT,
    ambiguous       BOOLEAN     NOT NULL DEFAULT FALSE,  -- TP va SL bitta shamda
    chart_file_id   TEXT,
    group_msg_id    BIGINT,
    author_id       BIGINT,
    note            TEXT
);
CREATE INDEX IF NOT EXISTS idx_signals_status ON signals(status);
CREATE INDEX IF NOT EXISTS idx_signals_closed ON signals(closed_at);

-- Guruh a'zosi (egasi emas) DM'da shu guruhni oddiy ko'ruvchi sifatida tanlagan
-- bo'lsa shu yerda saqlanadi — faqat DM'da qaysi workspace'ni ko'rsatishni
-- ESLAB QOLISH uchun (marshrutlash), haqiqiy ruxsat emas: har safar can_view()
-- baribir guruh a'zoligini jonli tekshiradi, shuning uchun a'zolikdan chiqib
-- ketsa bu yozuv bo'lsa ham ko'rish avtomatik yopiladi.
CREATE TABLE IF NOT EXISTS group_viewers (
    user_id      BIGINT      NOT NULL,
    workspace_id INT         NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, workspace_id)
);

-- /start ref_<uid> deep-link orqali kim kimni taklif qilganini saqlaydi. Bitta
-- odam faqat bitta marta "taklif qilingan" bo'la oladi (birinchi havola g'olib).
-- Botga murojaat qilgan har bir odam (admin panelidagi statistika uchun).
-- Har update'da upsert qilinadi — last_seen shundan yangilanadi.
CREATE TABLE IF NOT EXISTS users (
    user_id    BIGINT      PRIMARY KEY,
    username   TEXT,
    first_name TEXT,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Majburiy obuna kanallari (/admin → Kanallar). Bo'sh bo'lsa tekshiruv umuman
-- ishlamaydi — ya'ni standart holat "majburiy obuna yo'q".
CREATE TABLE IF NOT EXISTS required_channels (
    chat_id  BIGINT      PRIMARY KEY,
    title    TEXT,
    username TEXT,                      -- '@kanal' bo'lsa havola shundan quriladi
    added_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS referrals (
    referrer_id BIGINT      NOT NULL,
    referred_id BIGINT      NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

# signals.workspace_id — ALTER orqali qo'shiladi (yangi ustun eski jadvalga ham,
# yangi jadvalga ham bir xil yo'l bilan qo'shilishi uchun; CREATE TABLE IF NOT
# EXISTS eski (allaqachon mavjud) jadvalni o'zgartira olmaydi). Boshida NULL
# qabul qiladi — mavjud yozuvlar workspace'ga bog'langach, bir martalik
# migratsiya skripti uni NOT NULL qiladi.
MIGRATE = """
ALTER TABLE signals ADD COLUMN IF NOT EXISTS workspace_id INT REFERENCES workspaces(id);
CREATE INDEX IF NOT EXISTS idx_signals_workspace ON signals(workspace_id);

-- Real (kapitalga bog'liq) PnL: workspace o'z umumiy depozitini belgilaydi,
-- har bir signalga necha pul ishlatilgani alohida yoziladi. Ikkalasi ham
-- ixtiyoriy (NULL) — depozit belgilanmagan workspace'larda eski, sof foizli
-- statistika ishlayveradi, hech narsa buzilmaydi.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS deposit NUMERIC;
ALTER TABLE signals ADD COLUMN IF NOT EXISTS alloc_amount NUMERIC;
ALTER TABLE signals ADD COLUMN IF NOT EXISTS deposit_snapshot NUMERIC;

-- 'crypto' (MEXC, exchange.py) | 'forex' (Twelve Data, forex.py) — tracker.py
-- shunga qarab qaysi narx manbasidan shamlarni olishni tanlaydi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS market TEXT NOT NULL DEFAULT 'crypto';

-- 'limit' (standart) — narx kirish darajasiga tegmaguncha PENDING qoladi (tracker.py
-- buni o'zi tekshiradi). 'market' — signal DARHOL ACTIVE holatda yaratiladi (status/
-- opened_at pastda create_signal() ichida to'g'ridan-to'g'ri o'rnatiladi) — tracker.py
-- ga tegilmaydi, u faqat SL/TP'ni kuzatishda davom etadi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS entry_mode TEXT NOT NULL DEFAULT 'limit';

-- Guruh admini o'zi yoqsagina /top reytingida ko'rinadi (standart — YASHIRIN).
-- Shaxsiy workspace'lar reytingga umuman kirmaydi (faqat type='group' hisobga olinadi).
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS public BOOLEAN NOT NULL DEFAULT FALSE;

-- Guruh admini belgilaydi (/havola) — /top reytingida guruh nomi shu havolaga
-- link qilib ko'rsatiladi ("qo'shilmoqchi bo'lganlar shu yerga bossin").
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS invite_link TEXT;
-- Kanal workspace'i. `type` ATAYLAB 'group' bo'lib qoladi: post qilish,
-- a'zolik tekshiruvi, natijani signal postiga javob qilib yozish — kanalda
-- ham guruhdek ishlaydi, ya'ni alohida tur ~10 joyda shart tarmoqlashini
-- talab qilardi va hech narsa bermasdi. Bu ustun FAQAT ikki narsa uchun:
-- (1) egalik qoidasi (bitta odam bitta guruh VA bitta kanal), (2) ro'yxatda
-- to'g'ri belgi (👑 / 📢).
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS is_channel BOOLEAN NOT NULL DEFAULT FALSE;
-- Ommaviy @nik (kanal/guruh ochiq bo'lsa). Ochiq sahifadagi "Obuna
-- bo'lish" tugmasi shundan yasaladi — taklif havolasi (invite_link)
-- yopiq guruhlar uchun, bu esa ommaviy kanallar uchun.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS username TEXT;
-- ⚠️ `username` va `is_channel` `refresh_logo()` ichida to'ldiriladi, u esa
-- FAQAT logotipi eskirgan workspace'lar uchun chaqiriladi (24 soatlik TTL).
-- Natijada logotipi yangi bo'lgan workspace bu ikki ustunni UMUMAN
-- olmasdi — ustunlar qo'shilgunga qadar mavjud bo'lgan kanallar
-- "guruh" bo'lib, @nicksiz qolib ketardi va sahifada obuna tugmasi
-- chiqmasdi. `meta_at` aynan shu holatni ajratadi: NULL = hali hech
-- qachon olinmagan (username'ning NULL bo'lishi esa "olindi, lekin
-- kanal yopiq" degani ham bo'lishi mumkin — ikkovini farqlash kerak).
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS meta_at TIMESTAMPTZ;

-- Bitta savdo IKKI joyda e'lon qilingan bo'lishi mumkin: yopiq guruhda
-- va ommaviy kanalda. `signals.workspace_id` bitta — demak natija ham
-- faqat bitta joyda sanaladi. `copied_from` shu holat uchun: signal
-- ikkinchi workspace'ga NUSXALANADI (alohida qator), lekin qaysi
-- signaldan kelgani yozib qo'yiladi.
--
-- Nusxa MUSTAQIL qator: o'z workspace'ining depoziti, o'z hajmi, o'z
-- guruh xabari bor. `tracker` ikkovini alohida kuzatadi, lekin juftlik
-- (tanga, entry, stop, maqsadlar) bir xil bo'lgani uchun ikkovi ayni
-- paytda va ayni natija bilan yopiladi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS copied_from INT;
-- Bir signalni bitta workspace'ga IKKI MARTA nusxalab bo'lmaydi —
-- aks holda tugma ikki marta bosilsa natija ikki marta sanalardi.
CREATE UNIQUE INDEX IF NOT EXISTS uq_signal_copy
    ON signals(workspace_id, copied_from) WHERE copied_from IS NOT NULL;
-- Eski cheklov `UNIQUE (owner_id, type)` edi va kanal ham type='group'
-- bo'lgani uchun u "guruhi bor odam kanal ulay olmaydi" degan ma'noni
-- berardi (foydalanuvchi aynan shunga urildi). Endi `is_channel` ham
-- kalitga kiradi: bitta odam bitta guruh VA bitta kanal boshqaradi.
ALTER TABLE workspaces DROP CONSTRAINT IF EXISTS workspaces_owner_id_type_key;
-- Egalik cheklovi (idx_ws_owner_kind_live) — `archived` ustunidan keyin, pastda.

-- Ochiq pozitsiya +5%/-5% qadamlarda joriy foizni bosib o'tganda bildirishnoma
-- yuborilishi uchun oxirgi xabar qilingan bosqich (ishorali, 5 ga karrali:
-- 0, 5, 10, -5, -10, ...). milestone_job() shu ustunni yangilaydi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS milestone_pct INT NOT NULL DEFAULT 0;

-- /top global reyting moderatsiyasi: guruh egasining `public=TRUE` xohishi
-- yetarli emas, super-admin ham tasdiqlashi kerak (ikkalasi ham TRUE bo'lsagina
-- reytingda ko'rinadi). Sabab: reytingdagi guruh nomi va /havola havolasi
-- BARCHA bot foydalanuvchilariga ko'rinadi — moderatsiyasiz bu fishing uchun
-- ishlatilishi mumkin edi.
-- DO bloki ataylab: ustun BIRINCHI marta yaratilgandagina eski `public=TRUE`
-- guruhlar avtomatik tasdiqlangan deb belgilanadi (ular allaqachon reytingda
-- edi — migratsiya ularni jimgina yo'qotmasligi kerak). MIGRATE har ishga
-- tushishda qayta bajariladi, shuning uchun oddiy UPDATE bo'lsa RAD ETILGAN
-- guruhlarni har restartda qayta tasdiqlab yuborardi.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name = 'workspaces' AND column_name = 'public_approved') THEN
        ALTER TABLE workspaces ADD COLUMN public_approved BOOLEAN NOT NULL DEFAULT FALSE;
        UPDATE workspaces SET public_approved = TRUE WHERE public = TRUE;
    END IF;
END $$;

-- Arxivlangan workspace: /top reytingida ko'rinmaydi va egasi uni tanlay
-- olmaydi. Ataylab O'CHIRISH emas — signal tarixi saqlanib qoladi va admin
-- xohlasa qaytara oladi (bot guruhdan chiqarib yuborilgan holatlar uchun).
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS archived BOOLEAN NOT NULL DEFAULT FALSE;
-- 202: egasi guruhini botdan UZISHI (tarix saqlanadi). Uzilganda chat ID shu
-- ustunga ko'chadi va `group_chat_id` bo'shaydi — o'sha guruh qayta ulansa
-- (shu egasi tomonidan) eski workspace tiklanadi, statistika qaytadi.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS detached_chat_id BIGINT;
-- Egalik cheklovi faqat FAOL workspace'larga: uzgach ega boshqa guruh ulay
-- oladi (eski, umumiy indeks bunga yo'l qo'ymasdi).
DROP INDEX IF EXISTS idx_ws_owner_kind;
CREATE UNIQUE INDEX IF NOT EXISTS idx_ws_owner_kind_live
    ON workspaces(owner_id, type, is_channel) WHERE NOT archived;

-- Botni bloklagan foydalanuvchi. Broadcast Forbidden xatosini olganda TRUE
-- qilinadi va keyingi yuborishlarda o'tkazib yuboriladi (bekorga so'rov
-- yubormaslik uchun). Odam qaytib kelsa upsert_user() uni FALSE ga qaytaradi.
ALTER TABLE users ADD COLUMN IF NOT EXISTS blocked BOOLEAN NOT NULL DEFAULT FALSE;
-- Botga SHAXSIY yozish mumkinmi (201). Odam faqat guruhda ko'rinsa (botga
-- /start bosmagan) Telegram "Chat not found" qaytaradi — broadcast'da xato
-- bo'lib sanalardi. TRUE — shaxsiy chatda ko'rilgan; FALSE — faqat guruhda
-- ko'rilgan yoki broadcast "Chat not found" bergan; NULL — eski yozuv, noma'lum
-- (keyingi broadcast bir marta urinadi va aniqlaydi).
ALTER TABLE users ADD COLUMN IF NOT EXISTS dm_ok BOOLEAN;

-- Hisobdan chiqarilgan signal. Xato kiritilgan (yoki takroriy) signalni
-- O'CHIRMAY statistikadan olib tashlash uchun. Ataylab o'chirish emas:
-- o'chirilgan qatorni qaytarib bo'lmaydi va guruhdagi eski xabar bilan
-- bog'liqlik yo'qoladi; bayroqni esa istalgan payt qaytarish mumkin.
-- BARCHA statistika so'rovlari "AND NOT excluded" bilan filtrlanadi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS excluded BOOLEAN NOT NULL DEFAULT FALSE;

-- Signal e'lon qilinayotganda tanlangan grafik timeframe'i ('1m'|'5m'|'15m'|
-- '1h'|'4h'|'1d'). Signal YOPILGANDA natija grafigi ham AYNAN shu timeframe'da
-- chiziladi — savdo qaysi masshtabda rejalashtirilgan bo'lsa, natija ham
-- shunda ko'rinsin. NULL — eski signallar (grafik standart tf bilan chiziladi).
-- KUZATUVGA ta'sir qilmaydi: tracker.py doim 1m shamlarda ishlaydi, aks holda
-- TP/SL teginishi yirik sham ichida yashirinib qolardi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS chart_tf TEXT;

-- Avtomatik kunlik hisobot: guruh egasi belgilagan mahalliy soat (0-23).
-- NULL — o'chirilgan (standart holat, hech kimga bexosdan post ketmaydi).
-- digest_last — oxirgi yuborilgan KUN; bir kunda ikki marta yubormaslik uchun
-- (job har 15 daqiqada aylanadi, restart ham bo'lishi mumkin).
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS digest_hour INT;
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS digest_last DATE;

-- Guruh logotipi (Telegram guruh rasmi) BAZADA saqlanadi, file_id emas.
-- Sabab: veb servis alohida jarayon va unda BOT_TOKEN yo'q — file_id bilan
-- rasmni yuklab ololmaydi. Bayt ko'rinishida saqlansa, veb uni to'g'ridan
-- to'g'ri beradi. Rasm 256x256 PNG — bir necha o'n kilobayt.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS logo BYTEA;
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS logo_at TIMESTAMPTZ;

-- News Trade AI: bozorni qimirlatadigan yangiliklarni avtomatik topib,
-- alohida kanalga grafik bilan joylash. Workspace'ga bog'liq emas —
-- required_channels kabi GLOBAL jadval.
--   source       — 'sec' | 'unlock' | 'listing' (keyingi bosqichlar)
--   external_key — bir xil hodisani ikki marta post qilmaslik uchun
--                  (masalan SEC accession number)
--   posted       — hali qayta ishlanmagan (grafik+AI+post) qatorlar UCHUN
--                  ishlatiladi: SEC/unlock skaner o'zi topib-postlab
--                  TRUE bilan yozadi, lekin kelajakda webhook (masalan
--                  listing) FALSE bilan yozib qo'yishi mumkin — shunda
--                  news_scan_job navbatdagi ishlanmagan qatorni topadi.
CREATE TABLE IF NOT EXISTS news_events (
    id             SERIAL      PRIMARY KEY,
    source         TEXT        NOT NULL,
    external_key   TEXT        NOT NULL UNIQUE,
    symbol         TEXT,
    market         TEXT,
    headline_en    TEXT        NOT NULL,
    translation_uz TEXT,
    insight_uz     TEXT,
    event_at       TIMESTAMPTZ NOT NULL,
    posted         BOOLEAN     NOT NULL DEFAULT FALSE,
    message_id     BIGINT,
    outcome_pct    NUMERIC,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_news_events_source ON news_events(source);
CREATE INDEX IF NOT EXISTS idx_news_events_pending ON news_events(posted) WHERE NOT posted;

-- Jonli yangilanishni (bot.py'dagi news_live_job) BAZADAN qayta tiklash
-- uchun — Railway deploy konteynerni qayta ishga tushirsa ham, yangi
-- konteyner shu ustunlardan foydalanib DAVOM ETADI (avvalgi versiyada
-- bularning barchasi FAQAT xotirada — `_live_update()` fon vazifasining
-- lokal o'zgaruvchilarida — saqlanardi, shuning uchun deployda yo'qolardi).
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS caption TEXT;
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS render_tf TEXT;
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS render_before_ms BIGINT;
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS render_label TEXT;
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS render_marker_color TEXT;
-- Hajm portlashi (surge) uchun HAQIQIY Volume/Volume Delta profili
-- (exchange.volume_delta_profile(), MEXC savdolaridan) — POST vaqtida
-- BIR MARTA hisoblanadi va shu yerda saqlanadi, `news_live_job` har
-- jonli tikda uni QAYTA SO'RAMASDAN qayta ishlatadi (faqat shamlar/narx
-- yangilanadi) — MEXC tezlik chegarasiga xavf tug'dirmasligi uchun.
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS profile_data JSONB;

-- AQSH makroiqtisodiy taqvim: kunlik ro'yxat va hodisadan oldingi eslatma
-- IKKI MARTA yuborilmasligi uchun dedup. GLOBAL jadval (workspace'siz),
-- news_events kabi.
--   kind      — 'digest' (kunlik ro'yxat) | 'reminder' (hodisadan oldin)
--   event_key — digest: 'YYYY-MM-DD'; reminder: hodisa nomi+vaqti
CREATE TABLE IF NOT EXISTS econ_calendar_state (
    id         SERIAL      PRIMARY KEY,
    kind       TEXT        NOT NULL,
    event_key  TEXT        NOT NULL,
    sent_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (kind, event_key)
);

-- Hajm portlashini kuzatish uchun tarix: har bir juftlikning 24 soatlik
-- savdo hajmi davriy yozib boriladi (bot.py'dagi volume_snapshot_job).
-- Bugungi hajmni O'TGAN kunlar bilan solishtirish uchun kerak — bitta
-- so'nggi qiymatning o'zi "portladimi yo'qmi"ni bilib bo'lmaydi.
-- PRIMARY KEY yo'q: sof vaqt qatori (append-only), eskilari
-- volume_snapshot_job ichida davriy tozalanadi.
CREATE TABLE IF NOT EXISTS volume_snapshots (
    symbol      TEXT        NOT NULL,
    volume      NUMERIC     NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_volume_snapshots_symbol_time
    ON volume_snapshots(symbol, recorded_at);

-- Bot bo'yicha GLOBAL sozlamalar (bitta qiymat, kalit-qiymat), masalan
-- MEXC referal havolasi — admin buyruq bilan qayta deploy qilmasdan
-- o'zgartira olishi uchun (Railway o'zgaruvchisidan farqli).
CREATE TABLE IF NOT EXISTS bot_settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- MarketTwits (tgsource.py) uchun admin-boshqariladigan qo'shimcha
-- #hashtag ro'yxati — tikerga bog'liq bo'lmagan, lekin muhim deb
-- topilgan mavzular (masalan #geopolitika) ham shu orqali o'tkaziladi
-- (tiker topilmasa TEXT-ONLY post qilinadi). Admin panelda (/admin ->
-- MarketTwits) qo'shiladi/o'chiriladi, qayta deploy shart emas.
CREATE TABLE IF NOT EXISTS market_hashtags (
    hashtag  TEXT PRIMARY KEY,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Limit signalda TP/SL ni ENTRYDAN KEYIN (limit to'lgach) so'rash imkoniyati
-- uchun: sehrgarda foydalanuvchi avval FAQAT entryni kiritadi, `sl`/
-- `sl_initial` signal ACTIVE bo'lgunicha NULL qoladi (`tps` esa bo'sh
-- massiv — NOT NULL bilan mos, o'zgartirish shart emas). tracker.py
-- `sl IS NULL` bo'lsa SL/TP tekshiruvini UMUMAN o'tkazmaydi (bot.py
-- foydalanuvchidan javob kutadi) — shu sabab "hali limitga kelmagan"
-- paytda TP allaqachon "tegilgan" ko'rinishi MUMKIN EMAS: TP/SL hali
-- mavjud ham emas.
ALTER TABLE signals ALTER COLUMN sl DROP NOT NULL;
ALTER TABLE signals ALTER COLUMN sl_initial DROP NOT NULL;

-- MACD kesishmasi xabarlari uchun takrorlanishni bloklash. Skaner har
-- necha daqiqada QAYTA ishga tushadi va AYNAN O'SHA yopilgan sham hamon
-- "kesishma" bo'lib turadi — kalitsiz har skanerda bir xil xabar qayta
-- yuborilardi. Kalit `symbol+timeframe+candle_open_ms`: bitta juftlikning
-- bitta timeframe'idagi bitta shami FAQAT BIR MARTA postlanadi.
-- `direction` faqat ma'lumot uchun (statistika/tekshiruv), kalitga
-- kirmaydi — bitta shamda ikkala yo'nalish bo'lishi mumkin emas.
CREATE TABLE IF NOT EXISTS macd_alerts (
    symbol         TEXT        NOT NULL,
    timeframe      TEXT        NOT NULL,
    candle_open_ms BIGINT      NOT NULL,
    direction      TEXT        NOT NULL,
    posted_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, timeframe, candle_open_ms)
);
CREATE INDEX IF NOT EXISTS idx_macd_alerts_posted ON macd_alerts(posted_at);

-- Ko'p tillilik (o'zbek/rus/ingliz). IKKI xil til ATAYLAB ajratilgan:
--   users.lang      — odamning SHAXSIY menyusi tili;
--   workspaces.lang — GURUHGA ketadigan xabarlar tili (guruh posti
--                     hammaga BITTA ketadi, uni har kimga o'z tilida
--                     yuborib bo'lmaydi — tilni guruh tanlaydi).
-- NULL = hali tanlanmagan -> i18n.normalize() o'zbekchaga tushiradi,
-- shu sabab eski qatorlar hech narsa yo'qotmaydi.
ALTER TABLE users      ADD COLUMN IF NOT EXISTS lang TEXT;
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS lang TEXT;

-- SHAXSIY jurnalning tili egasining tiliga tenglashtiriladi (bir martalik,
-- faqat HALI BO'SH bo'lganlar). Shaxsiy jurnalda "guruh" — egasining O'ZI:
-- menyu `users.lang` dan, jurnalga tushadigan kartalar esa `workspaces.lang`
-- dan o'qiladi. Ular ajralib qolgani uchun odam bitta chatda ikki tilni
-- ko'rardi. GURUH workspace'lariga tegilmaydi — u yerda til guruhning umumiy
-- sozlamasi. Idempotent: NULL bo'lmaganini o'zgartirmaydi.
UPDATE workspaces w SET lang = u.lang
  FROM users u
 WHERE w.type = 'personal' AND w.owner_id = u.user_id
   AND w.lang IS NULL AND u.lang IS NOT NULL;

-- QISQA taklif kodi (masalan A7K3QM). Havolada `?start=ref_<uid>` ham
-- ishlayveradi (eski havolalar buzilmasin), lekin ULASHISH KARTASIDA
-- 10 xonali Telegram id'ni ko'rsatib bo'lmaydi — u na o'qiladi, na
-- yodda qoladi. Kod TALAB QILINGANDA yaratiladi (`ensure_ref_code`),
-- ya'ni bu migratsiya hech kimga kod tarqatmaydi.
-- Optimistik qulf: signal qatorini KUZATUV ham, ODAM ham (stop ko'chirish,
-- qisman yopish, TP/SL kiritish) o'zgartiradi. Kuzatuv qatorni o'qib,
-- birjaga chiqib, keyin natijani yozadi — shu oraliqda odam biror amal
-- qilsa, kuzatuvning eskirgan nusxasi uni USTIDAN yozib yuborardi
-- (25% kesish izsiz yo'qolardi). `rev` har o'zgarishda oshadi; kuzatuv
-- esa faqat o'zi o'qigan `rev` hamon o'sha bo'lsagina yozadi.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS rev INT NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS ref_code TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_ref_code ON users(ref_code)
    WHERE ref_code IS NOT NULL;

-- Yopiq guruh egasi yoqib/o'chira oladigan sozlama: oddiy a'zolar ham
-- signal kirita oladimi (standart — FALSE, faqat egasi/admin). Faqat
-- `type='group'` uchun ma'noli — shaxsiy jurnalda "a'zo" tushunchasi
-- yo'q, kanalda esa obunachilar signal BERMAYDI, faqat o'qiydi.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS allow_member_signals
    BOOLEAN NOT NULL DEFAULT FALSE;

-- Yopiq guruh/kanalning Pay Members'dagi to'lov boti (username, @siz).
-- "Qo'shilish" tugmasi FAQAT shu botga olib boradi (182-band). Faqat
-- Pay Members API tasdiqlagandan keyin yoziladi va `pm_job` uni davriy
-- qayta tekshiradi. Eski `invite_link` ustuni endi o'qilmaydi — egasi
-- ixtiyoriy havola qo'ya olmaydi; ustun tarix uchun bazada qoldi.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS pm_bot TEXT;

-- Foydalanuvchilar o'rtasidagi turnirlar (185-band, `tournament.py`).
-- Bir vaqtda faqat BITTA faol turnir (qisman unikal indeks). `deposit` —
-- admin belgilagan, har bir qatnashchiga beriladigan alohida (virtual)
-- turnir depoziti; shaxsiy jurnal depozitiga tegmaydi.
CREATE TABLE IF NOT EXISTS tournaments (
    id          SERIAL PRIMARY KEY,
    deposit     NUMERIC     NOT NULL,
    status      TEXT        NOT NULL DEFAULT 'ACTIVE',   -- ACTIVE | FINISHED
    started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    ends_at     TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    created_by  BIGINT
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_tournament_active
    ON tournaments ((status)) WHERE status = 'ACTIVE';
-- Qatnashchi. equity/trades/wins/rank — `tournament.refresh()` har bir
-- necha daqiqada jonli narx bilan yozadi (veb faqat O'QIYDI, narx so'ramaydi);
-- turnir yakunlangach shu qiymatlar YAKUNIY bo'lib qotadi.
CREATE TABLE IF NOT EXISTS tournament_players (
    tournament_id INT         NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    user_id       BIGINT      NOT NULL,
    workspace_id  INT         NOT NULL,          -- qatnashchining shaxsiy jurnali
    joined_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    equity        NUMERIC,
    trades        INT         NOT NULL DEFAULT 0,
    wins          INT         NOT NULL DEFAULT 0,
    rank          INT,
    updated_at    TIMESTAMPTZ,
    PRIMARY KEY (tournament_id, user_id)
);
-- Turnirga kirgan savdo (shaxsiy jurnal signali). `amount` — turnir
-- depozitidan ajratilgan hajm; NULL — hali belgilanmagan (natijaga ta'sir
-- qilmaydi). Faqat qisqa oynada belgilanadi (`tournament.can_set_amount`).
CREATE TABLE IF NOT EXISTS tournament_trades (
    signal_id     INT         PRIMARY KEY REFERENCES signals(id) ON DELETE CASCADE,
    tournament_id INT         NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    user_id       BIGINT      NOT NULL,
    amount        NUMERIC,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_ttrades_player ON tournament_trades(tournament_id, user_id);
-- Ochiq savdoning jonli holati (186) — `tournament.refresh()` reyting bilan
-- BIR VAQTDA yozadi, shunda vebdagi "Ochiq pozitsiyalar" va reyting bir
-- xil narxdan hisoblangan bo'ladi (veb o'zi narx so'ramaydi).
ALTER TABLE tournament_trades ADD COLUMN IF NOT EXISTS live_pct NUMERIC;
ALTER TABLE tournament_trades ADD COLUMN IF NOT EXISTS live_price NUMERIC;

-- Ochiq pozitsiyaga qo'shimcha kirish (190, o'rtachalash / DCA).
-- `signals.entry` qo'shimcha kirishdan keyin O'RTACHA narxga aylanadi
-- (miqdor bo'yicha: jami hajm / jami miqdor) — shu sabab barcha foiz, TP/SL,
-- statistika va depozit hisobi O'ZGARISHSIZ ishlayveradi. `entry_first` —
-- birinchi kirish narxi; `units` — joriy jami hajm, `units_first` —
-- boshlang'ich hajm (birlik: depozit rejimida $, aks holda boshlang'ich=1).
ALTER TABLE signals ADD COLUMN IF NOT EXISTS entry_first NUMERIC;
ALTER TABLE signals ADD COLUMN IF NOT EXISTS units NUMERIC;
ALTER TABLE signals ADD COLUMN IF NOT EXISTS units_first NUMERIC;
CREATE TABLE IF NOT EXISTS signal_adds (
    id         SERIAL PRIMARY KEY,
    signal_id  INT         NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
    kind       TEXT        NOT NULL,                   -- MARKET | LIMIT
    price      NUMERIC     NOT NULL,
    units      NUMERIC     NOT NULL,
    usd        BOOLEAN     NOT NULL DEFAULT FALSE,     -- birlik $ (depozitdan)
    status     TEXT        NOT NULL DEFAULT 'PENDING', -- PENDING | FILLED | CANCELLED
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    filled_at  TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_sadds_sig ON signal_adds(signal_id, status);
-- Turnir savdosiga qo'shimcha kirish shu ulushda turnir summasini ham
-- oshiradi; `amount_first` — boshlang'ich summa (nisbat shundan).
ALTER TABLE tournament_trades ADD COLUMN IF NOT EXISTS amount_first NUMERIC;
-- Eski (o'tgan sanali) signal (197): tarix jimgina qayta ko'rib chiqilmoqda —
-- hodisa/bosqich xabarlari guruhga ketmaydi; hozirgi vaqtga yetgach FALSE.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS backfill BOOLEAN NOT NULL DEFAULT FALSE;
-- 208: kanal obunachilari soni (reyting darvozasi uchun) va o'lchangan vaqt.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS member_count INT;
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS member_count_at TIMESTAMPTZ;
-- 209: natija (yopilish) xabarining id'si — kanal sahifasidagi yopilgan
-- savdo kartasi shu postga olib boradi (yo'q bo'lsa signal postiga).
ALTER TABLE signals ADD COLUMN IF NOT EXISTS result_msg_id BIGINT;
-- 210: eski savdo uchun natija posti qidirildi (topilgan-topilmaganidan qat'i nazar).
ALTER TABLE signals ADD COLUMN IF NOT EXISTS result_msg_tried BOOLEAN NOT NULL DEFAULT FALSE;
-- 225: Futures — leveraj (NULL = spot). `pnl_pct` doim 1x (spot) foizda
-- saqlanadi; ko'rsatishda va futures reytingida `pnl_pct * leverage`.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS leverage SMALLINT;
-- 226: futures depoziti — spot depozitidan ALOHIDA (foydalanuvchi so'rovi).
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS fut_deposit NUMERIC;
-- 228: futures savdo likvidatsiya bilan yopilgan.
ALTER TABLE signals ADD COLUMN IF NOT EXISTS liquidated BOOLEAN NOT NULL DEFAULT FALSE;
-- 238: Mini App amallari navbati. Veb servis yozadi, bot bajaradi (guruhga
-- xabar, depozit, natija kartasi — botdagi bilan AYNI kod).
CREATE TABLE IF NOT EXISTS app_actions (
    id         BIGSERIAL PRIMARY KEY,
    uid        BIGINT NOT NULL,
    sig_id     INTEGER NOT NULL,
    action     TEXT NOT NULL,
    arg        NUMERIC,
    status     TEXT NOT NULL DEFAULT 'new',
    result     TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS app_actions_new ON app_actions (id) WHERE status = 'new';
-- 248: murakkab amallar argumentlari (TP ro'yxati, limit narxlari) — JSON.
ALTER TABLE app_actions ADD COLUMN IF NOT EXISTS args TEXT;
-- 251: qo'lda (super-admin) biriktirilgan to'lov boti — Pay Members API
-- tekshiruvi (`pm_job`) uni o'chirib yubormasin.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS pm_manual BOOLEAN NOT NULL DEFAULT FALSE;
-- 261: DIP (Dip Funded'dagi DIP bilan bir xil qiymat: 1 DIP = $1). Hozircha
-- Trade Controller'da yig'iladi; balans = harakatlar yig'indisi. Taklif uchun
-- bitta taklif qilingan odamga bitta yozuv (ref_user UNIQUE) — qayta yozilmaydi.
CREATE TABLE IF NOT EXISTS dip_ledger (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL,
    amount     NUMERIC NOT NULL,
    reason     TEXT NOT NULL,
    ref_user   BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS dip_ledger_ref ON dip_ledger (ref_user) WHERE reason = 'referral';
CREATE INDEX IF NOT EXISTS dip_ledger_user ON dip_ledger (user_id);
-- 263: DIP chiqarish so'rovlari. So'rov paytida butun balans ledger'dan
-- ayriladi (reason='withdraw'); admin rad etsa qaytariladi ('withdraw_refund').
-- Bitta odamda bir vaqtda faqat bitta kutilayotgan so'rov.
CREATE TABLE IF NOT EXISTS dip_withdrawals (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL,
    amount     NUMERIC NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    done_at    TIMESTAMPTZ
);
CREATE UNIQUE INDEX IF NOT EXISTS dip_wd_pending ON dip_withdrawals (user_id) WHERE status = 'pending';
-- 264: qayerga: 'df' (Dip Funded DIP balansi) yoki 'usdt' (hamyon, komissiya bilan).
ALTER TABLE dip_withdrawals ADD COLUMN IF NOT EXISTS dest TEXT NOT NULL DEFAULT 'manual';
ALTER TABLE dip_withdrawals ADD COLUMN IF NOT EXISTS network TEXT;
ALTER TABLE dip_withdrawals ADD COLUMN IF NOT EXISTS address TEXT;
ALTER TABLE dip_withdrawals ADD COLUMN IF NOT EXISTS fee NUMERIC NOT NULL DEFAULT 0;
-- 271: DIP reytingidagi odamlarning Telegram avatari (bayt bazada — veb
-- servisda BOT_TOKEN yo'q). `key` — tasodifiy, URL'da user_id oshkor bo'lmasin.
-- 282: DIP Earn — vazifalar (kanal/guruhga obuna, bot, havola) va bajarilganlar.
-- `chat_id` bo'lsa obuna bot orqali tekshiriladi (bot o'sha kanalda admin bo'lishi kerak).
CREATE TABLE IF NOT EXISTS dip_tasks (
    id         BIGSERIAL PRIMARY KEY,
    kind       TEXT NOT NULL DEFAULT 'channel',
    title      TEXT NOT NULL,
    url        TEXT NOT NULL,
    chat_id    BIGINT,
    reward     NUMERIC NOT NULL DEFAULT 10,
    active     BOOLEAN NOT NULL DEFAULT TRUE,
    app_id     BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS dip_task_done (
    task_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    reward  NUMERIC NOT NULL,
    at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (task_id, user_id)
);
-- 285: joylashtirish muddati (1 oy) — o'tgach vazifa Earn'da ko'rinmaydi.
ALTER TABLE dip_tasks ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;
-- 294: vazifa avatari (kanal/guruh/bot rasmi yoki sayt belgisi) va izohi.
ALTER TABLE dip_tasks ADD COLUMN IF NOT EXISTS logo BYTEA;
ALTER TABLE dip_tasks ADD COLUMN IF NOT EXISTS logo_at TIMESTAMPTZ;
ALTER TABLE dip_tasks ADD COLUMN IF NOT EXISTS note TEXT;
-- 300: Earn — obunani 3 va 7 kundan keyin qayta tekshirish (chiqib ketganlardan DIP qaytariladi).
ALTER TABLE dip_task_done ADD COLUMN IF NOT EXISTS checks INT NOT NULL DEFAULT 0;
ALTER TABLE dip_task_done ADD COLUMN IF NOT EXISTS revoked_at TIMESTAMPTZ;
-- 300: hamkorlarga eslatma va haftalik hisobot.
ALTER TABLE dip_tasks ADD COLUMN IF NOT EXISTS remind_sent BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE dip_tasks ADD COLUMN IF NOT EXISTS report_at TIMESTAMPTZ;
-- 300: signal tarixi (terminal "Tarix" yorlig'i) — guruhga ketgan hodisalar matni.
CREATE TABLE IF NOT EXISTS signal_events (
    id        BIGSERIAL PRIMARY KEY,
    signal_id BIGINT NOT NULL,
    at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    text      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS signal_events_sig ON signal_events (signal_id, at);
-- 320: qisman sotishlar (TP tegishi, qo'lda qisman yopish) — grafik belgilari uchun vaqt va narx.
CREATE TABLE IF NOT EXISTS signal_fills (
    id        BIGSERIAL PRIMARY KEY,
    signal_id BIGINT NOT NULL,
    at        TIMESTAMPTZ NOT NULL,
    price     NUMERIC NOT NULL,
    share     NUMERIC,
    kind      TEXT NOT NULL            -- tp | manual
);
CREATE INDEX IF NOT EXISTS signal_fills_sig ON signal_fills (signal_id, at);
-- 300: ulashish rasmlari (Telegram InlineQueryResultPhoto faqat URL qabul qiladi).
-- 315: News Trade postini ulashish (Mini App shareMessage) — post rasmi va matni.
CREATE TABLE IF NOT EXISTS news_share (
    msg_id  BIGINT PRIMARY KEY,
    file_id TEXT,
    body    TEXT NOT NULL,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS share_images (
    key  TEXT PRIMARY KEY,
    img  BYTEA NOT NULL,
    at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 282: Earn'ga joylashtirish arizalari (narx `config.DIP_PLACE_PRICE` USDT).
CREATE TABLE IF NOT EXISTS dip_apps (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL,
    kind       TEXT NOT NULL,
    target     TEXT NOT NULL,
    note       TEXT,
    status     TEXT NOT NULL DEFAULT 'new',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 324: birja API kalitlari (faqat o'qish). key/secret/pass — AES-GCM (cex.seal).
CREATE TABLE IF NOT EXISTS cex_keys (
    user_id    BIGINT NOT NULL,
    exchange   TEXT NOT NULL,
    key_enc    TEXT NOT NULL,
    secret_enc TEXT NOT NULL,
    pass_enc   TEXT,
    key_mask   TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, exchange)
);
-- 328: birja hisobi balans tarixi (har soat + Binance'dan 30 kunlik o'tmish).
CREATE TABLE IF NOT EXISTS cex_hist (
    user_id  BIGINT NOT NULL,
    exchange TEXT NOT NULL,
    at       TIMESTAMPTZ NOT NULL,
    total    DOUBLE PRECISION NOT NULL,
    spot     DOUBLE PRECISION,
    fut      DOUBLE PRECISION,
    PRIMARY KEY (user_id, exchange, at)
);
-- 330: ilovadan birjaga yuborilgan savdo amallari jurnali (kalitsiz).
CREATE TABLE IF NOT EXISTS cex_orders (
    id       BIGSERIAL PRIMARY KEY,
    user_id  BIGINT NOT NULL,
    exchange TEXT NOT NULL,
    op       TEXT NOT NULL,
    args     JSONB,
    ok       BOOLEAN NOT NULL,
    result   JSONB,
    at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS cex_orders_user ON cex_orders (user_id, at DESC);
-- 334: birja savdo tarixi (statistika uchun). kind: 'inc' (futures income: REALIZED_PNL,
-- COMMISSION, FUNDING_FEE ...) yoki 'spot' (spot savdo fill'i).
CREATE TABLE IF NOT EXISTS cex_hist_tr (
    user_id  BIGINT NOT NULL,
    exchange TEXT NOT NULL,
    key      TEXT NOT NULL,
    kind     TEXT NOT NULL,
    typ      TEXT,
    sym      TEXT,
    t        TIMESTAMPTZ NOT NULL,
    amt      DOUBLE PRECISION,
    qty      DOUBLE PRECISION,
    quote    DOUBLE PRECISION,
    fee      DOUBLE PRECISION,
    fee_a    TEXT,
    ref      TEXT,
    PRIMARY KEY (user_id, exchange, key)
);
CREATE INDEX IF NOT EXISTS cex_hist_tr_t ON cex_hist_tr (user_id, exchange, t);
-- 334: sinxronizatsiya holati (JSON): fut_from, fut_last, cutoff, async {id,status,from,to,err}, spot {sym: last_id}
CREATE TABLE IF NOT EXISTS cex_sync (
    user_id  BIGINT NOT NULL,
    exchange TEXT NOT NULL,
    state    JSONB NOT NULL DEFAULT '{}'::jsonb,
    at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, exchange)
);
CREATE TABLE IF NOT EXISTS user_avatars (
    user_id BIGINT PRIMARY KEY,
    key     TEXT NOT NULL UNIQUE,
    img     BYTEA,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 483: «barcha qurilmalardan chiqish» — shu vaqtdan oldin berilgan kompyuter sessiyalari bekor
CREATE TABLE IF NOT EXISTS desk_revoke (
    user_id BIGINT PRIMARY KEY,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 470: own=true — foydalanuvchi o'zi yuklagan rasm (Telegram avatari ustidan yozilmaydi)
ALTER TABLE user_avatars ADD COLUMN IF NOT EXISTS own BOOLEAN NOT NULL DEFAULT FALSE;
-- 418: narx alertlari (grafikdagi 🔔 chiziq) — narx `price` ni kesib o'tsa Telegram xabar, keyin fired_at
CREATE TABLE IF NOT EXISTS price_alerts (
    id       BIGSERIAL PRIMARY KEY,
    user_id  BIGINT NOT NULL,
    sym      TEXT NOT NULL,
    mkt      TEXT NOT NULL DEFAULT 'crypto',
    price    DOUBLE PRECISION NOT NULL,
    ref      DOUBLE PRECISION,
    note     TEXT,
    at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    fired_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS price_alerts_user ON price_alerts (user_id, sym);
CREATE INDEX IF NOT EXISTS price_alerts_live ON price_alerts (sym) WHERE fired_at IS NULL;
-- 420: grafik sozlamalari serverda (qurilmalar orasida): chizmalar 'dr:<TANGA>', shablonlar 'tpl'/'tpd', indikatorlar 'inds'
-- 437: ulashilgan grafik (chizmalar + indikatorlar) / signal tahlili ('sig<id>') / shablon havolasi
CREATE TABLE IF NOT EXISTS chart_share (
    key     TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    kind    TEXT NOT NULL DEFAULT 'ch',
    sym     TEXT,
    tf      TEXT,
    data    JSONB NOT NULL,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chart_share_user ON chart_share (user_id, at DESC);
CREATE TABLE IF NOT EXISTS user_chart (
    user_id BIGINT NOT NULL,
    k       TEXT NOT NULL,
    v       JSONB,
    at      BIGINT NOT NULL,
    PRIMARY KEY (user_id, k)
);
-- 459: simulyator (paper trading) — virtual hisob, pozitsiyalar, limit orderlar, tarix
CREATE TABLE IF NOT EXISTS paper_acc (
    user_id BIGINT PRIMARY KEY,
    balance DOUBLE PRECISION NOT NULL,
    start   DOUBLE PRECISION NOT NULL,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS paper_pos (
    id      BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    sym     TEXT NOT NULL,
    side    TEXT NOT NULL,
    qty     DOUBLE PRECISION NOT NULL,
    entry   DOUBLE PRECISION NOT NULL,
    lev     INTEGER NOT NULL,
    margin  DOUBLE PRECISION NOT NULL,
    tp      DOUBLE PRECISION,
    sl      DOUBLE PRECISION,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS paper_pos_u ON paper_pos (user_id);
CREATE TABLE IF NOT EXISTS paper_ord (
    id      BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    sym     TEXT NOT NULL,
    side    TEXT NOT NULL,
    price   DOUBLE PRECISION NOT NULL,
    lev     INTEGER NOT NULL,
    margin  DOUBLE PRECISION NOT NULL,
    tp      DOUBLE PRECISION,
    sl      DOUBLE PRECISION,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS paper_ord_u ON paper_ord (user_id);
CREATE TABLE IF NOT EXISTS paper_hist (
    id      BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    sym     TEXT NOT NULL,
    side    TEXT NOT NULL,
    qty     DOUBLE PRECISION NOT NULL,
    entry   DOUBLE PRECISION NOT NULL,
    exit    DOUBLE PRECISION NOT NULL,
    lev     INTEGER NOT NULL,
    pnl     DOUBLE PRECISION NOT NULL,
    reason  TEXT NOT NULL,
    opened  TIMESTAMPTZ,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS paper_hist_u ON paper_hist (user_id, at DESC);
-- 683: tashqi kirish usullari — (provayder, uning ID'si) -> hisob. provider: 'google' | 'tg' (Telegram'siz hisobga ulangan Telegram).
-- Telegram'siz hisoblar ID'si 8·10^15 dan (Telegram foydalanuvchi/guruh ID'lari bilan to'qnashmaydi, JS'da aniq: < 2^53)
CREATE TABLE IF NOT EXISTS auth_ids (
    provider TEXT NOT NULL,
    sub      TEXT NOT NULL,
    user_id  BIGINT NOT NULL,
    email    TEXT,
    at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, sub)
);
CREATE INDEX IF NOT EXISTS auth_ids_u ON auth_ids (user_id);
CREATE SEQUENCE IF NOT EXISTS ext_uid_seq START 8000000000000001;
-- 684: passkey (WebAuthn) — kalit ID (base64url) -> hisob, ochiq kalit (SPKI DER), algoritm
CREATE TABLE IF NOT EXISTS passkeys (
    cred_id  TEXT PRIMARY KEY,
    user_id  BIGINT NOT NULL,
    pub      BYTEA NOT NULL,
    alg      INT NOT NULL,
    sign_cnt BIGINT NOT NULL DEFAULT 0,
    at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    used_at  TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS passkeys_u ON passkeys (user_id);
-- 452: kompyuter ilovasiga kirish — ilova tok yaratadi, bot /start desk_<tok> da user_id yozadi, ilova so'rab sessiya oladi
CREATE TABLE IF NOT EXISTS desk_login (
    tok     TEXT PRIMARY KEY,
    user_id BIGINT,
    name    TEXT,
    uname   TEXT,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 519: DOM Levels tarixi — order book'ning 15 daqiqalik o'rtachasi (faqat katta binlar, siqilgan JSON), 30 kun
CREATE TABLE IF NOT EXISTS dom_hist (
    sym  TEXT NOT NULL,
    ts   BIGINT NOT NULL,
    st   DOUBLE PRECISION NOT NULL,
    d    BYTEA NOT NULL,
    PRIMARY KEY (sym, ts)
);
-- 529: Pro tarif — to'langan muddat (until); Dip Funded faol hisobi bo'lsa Pro avtomatik (bu jadvalga yozilmaydi)
CREATE TABLE IF NOT EXISTS user_pro (
    user_id BIGINT PRIMARY KEY,
    until   TIMESTAMPTZ NOT NULL,
    src     TEXT NOT NULL DEFAULT 'paid',
    note    TEXT,
    at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 533: avto tahlil signallari obunasi (Pro) — coin bo'yicha, 15m/1h/4h; last — oxirgi yuborilgan signal shami (TF bo'yicha JSON)
CREATE TABLE IF NOT EXISTS oai_subs (
    user_id BIGINT NOT NULL,
    sym     TEXT NOT NULL,
    last    TEXT NOT NULL DEFAULT '{}',
    at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, sym)
);
-- 552: signal grafigi baytlari — rich postda Telegram rasm file_id'sini qaytarmaydi, nusxa/repost uchun kerak
CREATE TABLE IF NOT EXISTS signal_chart (
    sig_id BIGINT PRIMARY KEY,
    png    BYTEA NOT NULL,
    at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 548: avto tahlil setup'lari natijasi (statistika va og'irliklarni moslash uchun)
CREATE TABLE IF NOT EXISTS oai_track (
    id     BIGSERIAL PRIMARY KEY,
    sym    TEXT NOT NULL,
    tf     TEXT NOT NULL,
    side   TEXT NOT NULL,
    lo     DOUBLE PRECISION NOT NULL,
    hi     DOUBLE PRECISION NOT NULL,
    e      DOUBLE PRECISION NOT NULL,
    sl     DOUBLE PRECISION NOT NULL,
    tp1    DOUBLE PRECISION NOT NULL,
    kinds  TEXT NOT NULL DEFAULT '',
    ctx    TEXT NOT NULL DEFAULT '',
    score  REAL NOT NULL DEFAULT 0,
    t0     BIGINT NOT NULL,
    st     TEXT NOT NULL DEFAULT 'open',
    t1     BIGINT,
    r      REAL
);
CREATE INDEX IF NOT EXISTS oai_track_open ON oai_track (st, sym, tf);
CREATE INDEX IF NOT EXISTS oai_track_t0 ON oai_track (t0);
-- 538: USDT hisob-fakturalari — noyob summa (narx + 0.0001..0.0999), tx hash tekshiruvdan keyin yoziladi
CREATE TABLE IF NOT EXISTS usdt_invoices (
    id       SERIAL PRIMARY KEY,
    user_id  BIGINT NOT NULL,
    plan     TEXT NOT NULL,
    net      TEXT NOT NULL,
    amount   NUMERIC(18,4) NOT NULL,
    created  TIMESTAMPTZ NOT NULL DEFAULT now(),
    tx       TEXT,
    paid_at  TIMESTAMPTZ
);
-- 540: Dip Funded kabi — hisob holati, 60 daqiqalik taymer, mijoz kiritgan TxID; BSC skaneri o'qigan o'tkazmalar
ALTER TABLE usdt_invoices ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'pending';
ALTER TABLE usdt_invoices ADD COLUMN IF NOT EXISTS claim_tx TEXT;
ALTER TABLE usdt_invoices ADD COLUMN IF NOT EXISTS expires TIMESTAMPTZ;
CREATE TABLE IF NOT EXISTS chain_payments (
    ref        TEXT PRIMARY KEY,
    tx         TEXT NOT NULL,
    sender     TEXT NOT NULL,
    amount     NUMERIC(30,8) NOT NULL,
    block      BIGINT NOT NULL,
    aml        TEXT NOT NULL,
    aml_detail TEXT,
    status     TEXT NOT NULL,
    invoice_id INTEGER,
    at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chain_payments_tx ON chain_payments (tx);
-- 532: Pro to'lovlari (Telegram Stars) — charge_id bir marta hisoblanadi
CREATE TABLE IF NOT EXISTS pro_payments (
    charge_id TEXT PRIMARY KEY,
    user_id   BIGINT NOT NULL,
    plan      TEXT NOT NULL,
    stars     INTEGER NOT NULL,
    at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 527: devor xabarlari — foydalanuvchi coin bo'yicha obuna (min_usd 0 = avto), har foydalanuvchiga ≤5 coin
CREATE TABLE IF NOT EXISTS wall_alerts (
    user_id BIGINT NOT NULL,
    sym     TEXT NOT NULL,
    min_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, sym)
);
-- 521: w — nechta 15 daqiqalik yozuv birlashtirilgan (7 kundan eskilari 4 soatlik qilib siqiladi, 1 yil saqlanadi)
ALTER TABLE dom_hist ADD COLUMN IF NOT EXISTS w SMALLINT NOT NULL DEFAULT 1;
-- 603: G'oyalar (TradingView Ideas kabi) — foydalanuvchi grafikdan joylaydi; grafikda nuqta bo'lib chiqadi
CREATE TABLE IF NOT EXISTS ideas (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT      NOT NULL,
    sym        TEXT        NOT NULL,
    mk         TEXT        NOT NULL DEFAULT 'spot',
    ex         TEXT,
    tf         TEXT,
    side       TEXT        NOT NULL DEFAULT 'neutral',
    price      NUMERIC,
    title      TEXT        NOT NULL,
    body       TEXT        NOT NULL DEFAULT '',
    img        BYTEA,
    likes      INT         NOT NULL DEFAULT 0,
    hidden     BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_ideas_sym ON ideas(sym, created_at);
CREATE TABLE IF NOT EXISTS idea_likes (
    idea_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    PRIMARY KEY (idea_id, user_id)
);
CREATE TABLE IF NOT EXISTS idea_comments (
    id         BIGSERIAL PRIMARY KEY,
    idea_id    BIGINT      NOT NULL,
    user_id    BIGINT      NOT NULL,
    body       TEXT        NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_idea_cmt ON idea_comments(idea_id, id);

-- 615: Kontent mukofoti — Instagram/TikTok video, ko'rishlar bosqichi uchun $ (admin qo'lda tekshiradi).
-- tier — tasdiqlangan ko'rishlar bosqichi, earned — jami hisoblangan $, paid — to'langani.
CREATE TABLE IF NOT EXISTS ugc_videos (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT      NOT NULL,
    platform   TEXT        NOT NULL,
    url        TEXT        NOT NULL UNIQUE,
    pay_to     TEXT,
    status     TEXT        NOT NULL DEFAULT 'pending',
    tier       INT         NOT NULL DEFAULT 0,
    earned     NUMERIC     NOT NULL DEFAULT 0,
    paid       NUMERIC     NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    checked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_ugc_user ON ugc_videos(user_id, id);

-- 731: ommaviy xabarlar ilovalarda ham (web app, kompyuter, mobil). tx/btn — JSON {til: matn} ('*' — bitta matn hammaga)
CREATE TABLE IF NOT EXISTS app_msgs (
    id         BIGSERIAL PRIMARY KEY,
    key        TEXT        NOT NULL UNIQUE,
    tx         TEXT        NOT NULL,
    btn        TEXT        NOT NULL DEFAULT '{}',
    url        TEXT        NOT NULL DEFAULT '',
    img        TEXT        NOT NULL DEFAULT '',
    img_b      BYTEA,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    until      TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS app_msg_seen (
    user_id BIGINT NOT NULL,
    msg_id  BIGINT NOT NULL REFERENCES app_msgs(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, msg_id)
);
"""


async def init() -> asyncpg.Pool:
    global _pool
    _pool = await asyncpg.create_pool(config.DATABASE_URL, min_size=1, max_size=5)
    async with _pool.acquire() as c:
        await c.execute(SCHEMA)
        await c.execute(MIGRATE)
    return _pool


def pool() -> asyncpg.Pool:
    assert _pool is not None, "db.init() chaqirilmagan"
    return _pool


# ─────────────────────────── Workspace'lar ───────────────────────────

async def create_group_workspace(owner_id: int, chat_id: int, name: str,
                                  topic_id: int | None = None,
                                  is_channel: bool = False) -> int:
    """Shu ega shu chatni avval botdan uzgan bo'lsa (202) — eski workspace
    tiklanadi (signallar, statistika, depozit qaytadi); aks holda yangisi."""
    async with pool().acquire() as c:
        wid = await c.fetchval(
            "UPDATE workspaces SET group_chat_id=$2, detached_chat_id=NULL, archived=FALSE, "
            "name=$3, group_topic_id=$4 WHERE id = (SELECT id FROM workspaces "
            "WHERE owner_id=$1 AND detached_chat_id=$2 AND type='group' AND archived "
            "ORDER BY id DESC LIMIT 1) RETURNING id",
            owner_id, chat_id, name, topic_id)
        if wid:
            return wid
        return await c.fetchval(
            "INSERT INTO workspaces (type, owner_id, group_chat_id, group_topic_id, "
            "name, is_channel) VALUES ('group', $1, $2, $3, $4, $5) RETURNING id",
            owner_id, chat_id, topic_id, name, is_channel,
        )


async def get_or_create_personal_workspace(owner_id: int, name: str) -> asyncpg.Record:
    async with pool().acquire() as c:
        row = await c.fetchrow(
            "SELECT * FROM workspaces WHERE type='personal' AND owner_id=$1", owner_id)
        if row:
            return row
        # Til ham darhol yoziladi: jurnal kartalari (`ws_lang`) egasining
        # menyusi (`users.lang`) bilan bir xil tilda bo'lishi kerak.
        wid = await c.fetchval(
            "INSERT INTO workspaces (type, owner_id, name, lang) "
            "VALUES ('personal', $1, $2, (SELECT lang FROM users WHERE user_id=$1)) "
            "RETURNING id", owner_id, name,
        )
        return await c.fetchrow("SELECT * FROM workspaces WHERE id=$1", wid)


async def get_personal_workspace(owner_id: int) -> asyncpg.Record | None:
    """Faqat tekshiradi, yaratmaydi — birinchi murojaatda onboarding ko'rsatish uchun."""
    async with pool().acquire() as c:
        return await c.fetchrow(
            "SELECT * FROM workspaces WHERE type='personal' AND owner_id=$1", owner_id)


async def get_workspace(workspace_id: int) -> asyncpg.Record | None:
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM workspaces WHERE id=$1", workspace_id)


async def get_workspace_by_group(chat_id: int) -> asyncpg.Record | None:
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM workspaces WHERE group_chat_id=$1", chat_id)


async def get_group_workspace_by_owner(owner_id: int,
                                       is_channel: bool | None = None):
    """Egasi bo'lgan guruh yoki kanal workspace'i.

    `is_channel` berilsa faqat o'sha turi qidiriladi — egalik qoidasi shu
    bilan tekshiriladi: bitta odam bitta GURUH va bitta KANAL boshqara
    oladi (ilgari umuman bittasi edi). `None` bo'lsa birinchi topilgani,
    guruhga ustunlik berib."""
    q = "SELECT * FROM workspaces WHERE type='group' AND owner_id=$1 AND NOT archived"
    args = [owner_id]
    if is_channel is not None:
        q += " AND is_channel=$2"
        args.append(is_channel)
    q += " ORDER BY is_channel, id"
    async with pool().acquire() as c:
        return await c.fetchrow(q, *args)


async def set_workspace_meta(workspace_id: int, is_channel: bool,
                             username: str | None) -> None:
    """Telegram'dan olingan ikki maydon: chat KANALmi va ommaviy @nigi.

    Ikkalasi ham `get_chat` javobidan keladi, shuning uchun bitta
    funksiya.

    `meta_at` HAR DOIM yangilanadi — qiymatlar o'zgarmagan bo'lsa ham.
    Bu "ma'lumot olindi" belgisi: usiz `username IS NULL` ikki xil
    ma'noni bildirardi — "hali so'ralmagan" va "so'ralgan, lekin kanal
    yopiq". Kuniga 25 qatorlik yozuv — arzon."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE workspaces SET is_channel=$2, username=$3, meta_at=now() "
            "WHERE id=$1", workspace_id, is_channel, username)


async def mark_meta_attempt(workspace_id: int) -> None:
    """`get_chat` YIQILGANDA ham urinishni belgilaydi.

    ⚠️ Usiz `meta_at` abadiy NULL qolardi, `logo_targets()` esa
    `meta_at NULLS FIRST` bilan saralaydi — ya'ni bot kirolmaydigan
    chat (o'chirilgan kanal, chiqarib yuborilgan guruh) HAR SIKLDA
    ro'yxatning boshida turib, 25 talik navbatni band qilardi va
    haqiqiy workspace'lar hech qachon navbatga yetmasdi.

    `is_channel`/`username` GA TEGILMAYDI: ma'lumot olinmadi, eski
    qiymat yolg'onga almashtirilmasligi kerak. Faqat "urinib ko'rildi"
    belgisi qo'yiladi — keyingi urinish odatdagi 24 soatlik logotip
    sikli bilan keladi."""
    async with pool().acquire() as c:
        # 551: logo_at ham — aks holda (logo_at NULL yoki eski) bot har qayta ishga tushganda (logo_job first=90 s)
        # kira olmaydigan chatlarga qayta-qayta get_chat yuborardi («Chat not found» to'lqini). Logotip baytiga tegilmaydi.
        await c.execute(
            "UPDATE workspaces SET meta_at=now(), logo_at=now() WHERE id=$1", workspace_id)


async def get_owned_group_workspaces(owner_id: int) -> list[asyncpg.Record]:
    """Egasi bo'lgan HAMMA guruh/kanal workspace'lari — avval guruh,
    keyin kanal. Bitta odamda ikkalasi ham bo'lishi mumkin bo'lgach
    kerak bo'ldi (ro'yxat va "nechta workspace bor" hisobi uchun)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT * FROM workspaces WHERE type='group' AND owner_id=$1 "
            "AND NOT archived ORDER BY is_channel, id", owner_id)


async def list_group_workspaces() -> list[asyncpg.Record]:
    """Barcha ro'yxatdan o'tgan guruh workspace'lari — "men a'zoman" tanlovi uchun."""
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM workspaces WHERE type='group' AND NOT archived ORDER BY name")


async def add_group_viewer(user_id: int, workspace_id: int) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO group_viewers (user_id, workspace_id) VALUES ($1,$2) "
            "ON CONFLICT DO NOTHING", user_id, workspace_id)


async def get_group_viewer_workspaces(user_id: int) -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT w.* FROM group_viewers v JOIN workspaces w ON w.id = v.workspace_id "
            "WHERE v.user_id=$1 AND NOT w.archived ORDER BY w.name", user_id)


async def is_group_viewer(user_id: int, workspace_id: int) -> bool:
    async with pool().acquire() as c:
        row = await c.fetchval(
            "SELECT 1 FROM group_viewers WHERE user_id=$1 AND workspace_id=$2",
            user_id, workspace_id)
    return row is not None


async def set_deposit(workspace_id: int, amount: float) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE workspaces SET deposit=$2 WHERE id=$1", workspace_id, _d(amount))


async def mark_liquidated(sig_id: int, value: bool = True) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET liquidated=$2 WHERE id=$1", sig_id, value)


async def set_fut_deposit(workspace_id: int, amount: float | None) -> None:
    """226: futures depoziti (None — o'chiradi)."""
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET fut_deposit=$2 WHERE id=$1",
                        workspace_id, _d(amount) if amount is not None else None)


async def apply_deposit_delta(workspace_id: int, delta: float, futures: bool = False) -> None:
    """Signal (alloc_amount bilan) yopilganda uning real puldagi natijasini
    joriy depozitga qo'shadi/ayiradi — shu tufayli depozit vaqt o'tishi bilan
    haqiqiy hisob balansini aks ettiradi. Faqat deposit allaqachon
    belgilangan workspace'larda ishlaydi (WHERE deposit IS NOT NULL) —
    depozit ishlatmaydigan workspace'larga tegilmaydi."""
    async with pool().acquire() as c:
        await c.execute(
            ("UPDATE workspaces SET fut_deposit = fut_deposit + $2 "
             "WHERE id=$1 AND fut_deposit IS NOT NULL") if futures else
            ("UPDATE workspaces SET deposit = deposit + $2 "
             "WHERE id=$1 AND deposit IS NOT NULL"), workspace_id, _d(delta))


async def set_public(workspace_id: int, public: bool) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET public=$2 WHERE id=$1", workspace_id, public)


async def set_allow_member_signals(workspace_id: int, allow: bool) -> None:
    """Guruh egasi yoqib/o'chiradigan sozlama — oddiy a'zolar signal
    kirita oladimi. `bot.can_submit_signal()` shu ustunni o'qiydi."""
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET allow_member_signals=$2 WHERE id=$1",
                        workspace_id, allow)


async def set_pm_bot(workspace_id: int, bot_username: str | None) -> None:
    """Pay Members tasdiqlagan to'lov boti (None — tugma olib tashlanadi).

    Eski `set_invite_link` bu yerda /top tasdig'ini bekor qilardi, chunki
    egasi ixtiyoriy (fishing ham bo'lishi mumkin) havola qo'yardi. Bu
    qiymatni esa ega emas, Pay Members API beradi — tasdiq saqlanadi."""
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET pm_bot=$2, pm_manual=FALSE WHERE id=$1",
                        workspace_id, bot_username)


async def set_pm_bot_manual(workspace_id: int, bot_username: str) -> None:
    """251: super-admin qo'lda biriktirgan qo'shilish boti (pm_job tegmaydi)."""
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET pm_bot=$2, pm_manual=TRUE WHERE id=$1",
                        workspace_id, bot_username)


async def find_group_by_exact_name(name: str) -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, name, owner_id, pm_bot FROM workspaces WHERE type='group' "
            "AND NOT is_channel AND NOT archived AND lower(name)=lower($1)", name)


async def pm_linked_workspaces() -> list[asyncpg.Record]:
    """`pm_job` uchun — to'lov boti ulangan barcha workspace'lar."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, owner_id, name, group_chat_id, pm_bot FROM workspaces "
            "WHERE pm_bot IS NOT NULL AND group_chat_id IS NOT NULL "
            "AND NOT archived AND NOT pm_manual ORDER BY id")


async def set_public_approved(workspace_id: int, approved: bool) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE workspaces SET public_approved=$2 WHERE id=$1", workspace_id, approved)


async def ws_review_stats(workspace_id: int) -> asyncpg.Record:
    """Moderator /top so'rovini ko'rib chiqishi uchun qisqa statistika
    (184): guruh qanchadan beri, qancha va qanday natija bilan ishlagan."""
    async with pool().acquire() as c:
        return await c.fetchrow(f"""
        SELECT COUNT(*)                                                  AS total,
               COUNT(*) FILTER (WHERE status IN {CLOSED})                AS closed,
               COUNT(*) FILTER (WHERE status IN {CLOSED} AND pnl_pct > 0) AS wins,
               COALESCE(SUM(pnl_pct) FILTER (WHERE status IN {CLOSED}), 0) AS sum_pct,
               COUNT(*) FILTER (WHERE status IN ('PENDING','ACTIVE'))   AS open,
               MIN(created_at)                                           AS first_at,
               MAX(created_at)                                           AS last_at,
               COUNT(DISTINCT author_id)                                 AS authors,
               (SELECT COUNT(*) FROM group_viewers v
                 WHERE v.workspace_id = $1)                              AS viewers
        FROM signals WHERE workspace_id = $1 AND NOT excluded
        """, workspace_id)


async def list_pending_public() -> list[asyncpg.Record]:
    """Egasi /top ga chiqishni so'ragan, lekin hali tasdiqlanmagan guruhlar."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT * FROM workspaces WHERE type='group' AND public = TRUE "
            "AND public_approved = FALSE ORDER BY id")


# ─────────────────── Foydalanuvchilar va majburiy obuna ───────────────────

async def upsert_user(user_id: int, username: str | None, first_name: str | None,
                      private: bool = True) -> None:
    """`private` — update shaxsiy chatdan keldimi (201). Faqat shunda odam
    botga yoza oladi deb belgilanadi va blokdan chiqarilgan hisoblanadi;
    guruhdagi faollik `blocked`/`dm_ok`ga tegmaydi (bloklagan odam guruhda
    yozsa, broadcast ro'yxatiga qaytib kirmasin)."""
    async with pool().acquire() as c:
        if private:
            await c.execute(
                "INSERT INTO users (user_id, username, first_name, dm_ok) VALUES ($1,$2,$3,TRUE) "
                "ON CONFLICT (user_id) DO UPDATE SET last_seen = now(), "
                "username = EXCLUDED.username, first_name = EXCLUDED.first_name, "
                "blocked = FALSE, dm_ok = TRUE",
                user_id, username, first_name)
        else:
            await c.execute(
                "INSERT INTO users (user_id, username, first_name, dm_ok) VALUES ($1,$2,$3,FALSE) "
                "ON CONFLICT (user_id) DO UPDATE SET last_seen = now(), "
                "username = EXCLUDED.username, first_name = EXCLUDED.first_name",
                user_id, username, first_name)


async def user_stats() -> asyncpg.Record:
    async with pool().acquire() as c:
        return await c.fetchrow("""
            SELECT COUNT(*)                                                  AS total,
                   COUNT(*) FILTER (WHERE first_seen >= now() - interval '1 day')  AS new_1d,
                   COUNT(*) FILTER (WHERE first_seen >= now() - interval '7 days') AS new_7d,
                   COUNT(*) FILTER (WHERE last_seen  >= now() - interval '1 day')  AS act_1d,
                   COUNT(*) FILTER (WHERE last_seen  >= now() - interval '7 days') AS act_7d
            FROM users
        """)


async def platform_stats() -> asyncpg.Record:
    """Admin paneli uchun umumiy ko'rsatkichlar (barcha workspace'lar bo'yicha)."""
    async with pool().acquire() as c:
        return await c.fetchrow(f"""
            SELECT
              (SELECT COUNT(*) FROM workspaces
                 WHERE type='group' AND NOT is_channel AND NOT archived)            AS groups,
              (SELECT COUNT(*) FROM workspaces
                 WHERE type='group' AND is_channel AND NOT archived)                AS channels,
              (SELECT COUNT(*) FROM workspaces WHERE type='personal')               AS personals,
              (SELECT COUNT(*) FROM workspaces WHERE type='group' AND public)       AS public_req,
              (SELECT COUNT(*) FROM workspaces
                 WHERE type='group' AND public AND public_approved)                 AS public_ok,
              (SELECT COUNT(*) FROM signals WHERE NOT excluded)                     AS signals_all,
              (SELECT COUNT(*) FROM signals WHERE status IN ('PENDING','ACTIVE')
                 AND NOT excluded)                                                    AS signals_open,
              (SELECT COUNT(*) FROM signals WHERE status IN {CLOSED}
                 AND NOT excluded)                                                    AS signals_closed,
              (SELECT COUNT(*) FROM group_viewers)                                  AS viewers
        """)


async def admin_list_groups() -> list[asyncpg.Record]:
    """Admin paneli: barcha guruh workspace'lari + egasi va signal soni."""
    async with pool().acquire() as c:
        return await c.fetch(f"""
            SELECT w.*, u.username AS owner_username, u.first_name AS owner_name,
                   (SELECT COUNT(*) FROM signals s WHERE s.workspace_id = w.id
                      AND NOT s.excluded)                                       AS n_signals,
                   (SELECT COUNT(*) FROM signals s WHERE s.workspace_id = w.id
                      AND s.status IN {CLOSED} AND NOT s.excluded)              AS n_closed,
                   (SELECT COUNT(*) FROM group_viewers g WHERE g.workspace_id = w.id) AS n_viewers
            FROM workspaces w
            LEFT JOIN users u ON u.user_id = w.owner_id
            WHERE w.type = 'group'
            ORDER BY w.is_channel, w.archived, w.id
        """)


async def set_archived(workspace_id: int, archived: bool) -> None:
    """Admin arxivi. Qaytarishda egasi uzgan guruhning chat ID'si ham
    tiklanadi (202). Chat boshqa workspace'ga ulangan yoki egada shu turdagi
    faol guruh bo'lsa — UniqueViolation (chaqiruvchi ushlaydi)."""
    async with pool().acquire() as c:
        if archived:
            await c.execute("UPDATE workspaces SET archived=TRUE WHERE id=$1", workspace_id)
        else:
            await c.execute(
                "UPDATE workspaces SET archived=FALSE, "
                "group_chat_id=COALESCE(group_chat_id, detached_chat_id), "
                "detached_chat_id=NULL WHERE id=$1", workspace_id)


async def detach_workspace(workspace_id: int) -> int | None:
    """Egasi guruh/kanalini botdan UZADI (202): arxivlanadi, reytingdan va
    Pay Members havolasidan chiqadi, chat ID `detached_chat_id`ga o'tadi
    (shu chat boshqa workspace'ga erkin ulanishi mumkin). Signallar tarixi
    o'zgarmaydi. Qaytaradi: uzilgan chat ID (bot undan chiqishi uchun)."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "UPDATE workspaces SET archived=TRUE, public=FALSE, public_approved=FALSE, "
            "pm_bot=NULL, detached_chat_id=COALESCE(group_chat_id, detached_chat_id), "
            "group_chat_id=NULL WHERE id=$1 AND type='group' AND NOT archived "
            "RETURNING detached_chat_id", workspace_id)


async def admin_list_users(limit: int = 50, offset: int = 0) -> list[asyncpg.Record]:
    """Har bir foydalanuvchi + roli: shaxsiy jurnali bormi, nechta guruh
    egasi, nechta yopiq guruhga ulangan (kuzatuvchi sifatida), nechta odam
    taklif qilgan."""
    async with pool().acquire() as c:
        return await c.fetch("""
            SELECT u.user_id, u.username, u.first_name, u.first_seen, u.last_seen,
                   u.blocked,
                   EXISTS(SELECT 1 FROM workspaces w
                          WHERE w.type='personal' AND w.owner_id=u.user_id)      AS has_personal,
                   (SELECT COUNT(*) FROM workspaces w
                      WHERE w.type='group' AND w.owner_id=u.user_id)             AS owned_groups,
                   (SELECT COUNT(*) FROM group_viewers g
                      WHERE g.user_id=u.user_id)                                 AS viewer_links,
                   (SELECT COUNT(*) FROM referrals r
                      WHERE r.referrer_id=u.user_id)                             AS invited
            FROM users u
            ORDER BY u.last_seen DESC
            LIMIT $1 OFFSET $2
        """, limit, offset)


async def count_users() -> int:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT COUNT(*) FROM users")


async def admin_user_detail(user_id: int) -> dict:
    """Bitta foydalanuvchi: profili, egalik qiladigan workspace'lari va
    kuzatuvchi sifatida ulangan guruhlari."""
    async with pool().acquire() as c:
        user = await c.fetchrow("SELECT * FROM users WHERE user_id=$1", user_id)
        owned = await c.fetch(
            "SELECT id, type, name, archived FROM workspaces WHERE owner_id=$1 ORDER BY type, id",
            user_id)
        viewing = await c.fetch(
            "SELECT w.id, w.name, w.group_chat_id FROM group_viewers g "
            "JOIN workspaces w ON w.id = g.workspace_id WHERE g.user_id=$1 ORDER BY w.name",
            user_id)
        invited = await c.fetchval(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id=$1", user_id)
        invited_by = await c.fetchval(
            "SELECT referrer_id FROM referrals WHERE referred_id=$1", user_id)
    return {"user": user, "owned": owned, "viewing": viewing,
            "invited": invited, "invited_by": invited_by}


async def broadcast_targets() -> list[int]:
    """Broadcast uchun user_id ro'yxati — bloklaganlar va botga shaxsiy yozib
    bo'lmaydiganlar (`dm_ok = FALSE`, 201) chiqarib tashlangan."""
    async with pool().acquire() as c:
        rows = await c.fetch(
            "SELECT user_id FROM users WHERE NOT blocked AND dm_ok IS NOT FALSE "
            "ORDER BY user_id")
    return [r["user_id"] for r in rows]


async def broadcast_breakdown() -> asyncpg.Record:
    """212: nega hammaga emas — foydalanuvchilar taqsimoti."""
    async with pool().acquire() as c:
        return await c.fetchrow(
            "SELECT COUNT(*) AS total, "
            "COUNT(*) FILTER (WHERE blocked) AS blocked, "
            "COUNT(*) FILTER (WHERE NOT blocked AND dm_ok IS FALSE) AS nodm, "
            "COUNT(*) FILTER (WHERE NOT blocked AND dm_ok IS NOT FALSE) AS ok "
            "FROM users")


async def mark_blocked(user_id: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE users SET blocked = TRUE WHERE user_id=$1", user_id)


async def mark_unreachable(user_id: int) -> None:
    """Broadcast "Chat not found" — odam botga /start bosmagan (201)."""
    async with pool().acquire() as c:
        await c.execute("UPDATE users SET dm_ok = FALSE WHERE user_id=$1", user_id)


async def list_required_channels() -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM required_channels ORDER BY added_at")


async def add_required_channel(chat_id: int, title: str | None, username: str | None) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO required_channels (chat_id, title, username) VALUES ($1,$2,$3) "
            "ON CONFLICT (chat_id) DO UPDATE SET title=EXCLUDED.title, "
            "username=EXCLUDED.username", chat_id, title, username)


async def remove_required_channel(chat_id: int) -> bool:
    async with pool().acquire() as c:
        r = await c.execute("DELETE FROM required_channels WHERE chat_id=$1", chat_id)
    return r.endswith("1")


# ─────────────────────────── Referrallar ───────────────────────────

async def add_referral(referrer_id: int, referred_id: int) -> bool:
    """Yangi taklif yozilgan bo'lsa True (261: shunda DIP beriladi)."""
    async with pool().acquire() as c:
        r = await c.execute(
            "INSERT INTO referrals (referrer_id, referred_id) VALUES ($1,$2) "
            "ON CONFLICT (referred_id) DO NOTHING", referrer_id, referred_id)
    return r.endswith(" 1")


async def dip_referral(referrer_id: int, referred_id: int, amount: float) -> bool:
    """261: taklif uchun DIP — bitta taklif qilingan odam uchun bir marta."""
    async with pool().acquire() as c:
        r = await c.execute(
            "INSERT INTO dip_ledger (user_id, amount, reason, ref_user) VALUES ($1,$2,'referral',$3) "
            "ON CONFLICT (ref_user) WHERE reason = 'referral' DO NOTHING",
            referrer_id, _d(amount), referred_id)
    return r.endswith(" 1")


async def dip_backfill(amount: float) -> int:
    """261: oldingi takliflar uchun ham DIP (bir marta — UNIQUE indeks)."""
    async with pool().acquire() as c:
        r = await c.execute(
            "INSERT INTO dip_ledger (user_id, amount, reason, ref_user) "
            "SELECT referrer_id, $1, 'referral', referred_id FROM referrals "
            "ON CONFLICT (ref_user) WHERE reason = 'referral' DO NOTHING", _d(amount))
    return int(r.split()[-1])


async def dip_balance(user_id: int) -> float:
    async with pool().acquire() as c:
        v = await c.fetchval("SELECT COALESCE(SUM(amount), 0) FROM dip_ledger WHERE user_id=$1", user_id)
    return float(v or 0)


async def dip_top(limit: int = 50, me: int | None = None) -> list[asyncpg.Record]:
    """268: DIP reytingi — YIG'ILGAN DIP bo'yicha (chiqarish/qaytarish
    hisobga olinmaydi, ya'ni chiqargan odam reytingdan tushmaydi).
    Top `limit` + (bo'lsa) so'ragan odamning o'z qatori."""
    async with pool().acquire() as c:
        return await c.fetch("""
            WITH e AS (
                SELECT user_id, SUM(amount) AS earned,
                       COUNT(*) FILTER (WHERE reason = 'referral') AS refs, MIN(created_at) AS first
                FROM dip_ledger WHERE reason NOT IN ('withdraw', 'withdraw_refund')
                GROUP BY user_id HAVING SUM(amount) > 0
            ), r AS (
                SELECT e.*, ROW_NUMBER() OVER (ORDER BY earned DESC, first, user_id) AS rank FROM e
            )
            SELECT r.user_id, r.earned, r.refs, r.rank, u.first_name, u.username,
                   CASE WHEN a.img IS NOT NULL THEN a.key END AS av
            FROM r LEFT JOIN users u ON u.user_id = r.user_id
                   LEFT JOIN user_avatars a ON a.user_id = r.user_id
            WHERE r.rank <= $1 OR r.user_id = $2
            ORDER BY r.rank
        """, limit, me or 0)


async def avatar_targets(top: int = 50, limit: int = 15) -> list[int]:
    """271: DIP reytingi (top `top`) dagi, avatari yo'q yoki 24 soatdan eski odamlar."""
    async with pool().acquire() as c:
        rows = await c.fetch("""
            WITH e AS (
                SELECT user_id, SUM(amount) AS earned, MIN(created_at) AS first FROM dip_ledger
                WHERE reason NOT IN ('withdraw', 'withdraw_refund')
                GROUP BY user_id HAVING SUM(amount) > 0
                ORDER BY earned DESC, first, user_id LIMIT $1
            )
            SELECT e.user_id FROM e LEFT JOIN user_avatars a ON a.user_id = e.user_id
            WHERE a.user_id IS NULL OR a.at < now() - interval '24 hours'
            ORDER BY a.at NULLS FIRST LIMIT $2
        """, top, limit)
    return [r["user_id"] for r in rows]


async def set_user_avatar(user_id: int, img: bytes | None, own: bool = False) -> None:
    """Telegram avatari (own=False) foydalanuvchi o'zi yuklagan rasmni (own=True) almashtirmaydi.
    Rasm o'zgarsa kalit ham yangilanadi — brauzer keshi eski rasmni ko'rsatmaydi."""
    import secrets
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO user_avatars (user_id, key, img, own) VALUES ($1,$2,$3,$4) "
            "ON CONFLICT (user_id) DO UPDATE SET img=EXCLUDED.img, at=now(), own=EXCLUDED.own, "
            "key=CASE WHEN user_avatars.img IS DISTINCT FROM EXCLUDED.img THEN EXCLUDED.key ELSE user_avatars.key END "
            "WHERE NOT user_avatars.own OR EXCLUDED.own",
            user_id, secrets.token_urlsafe(9), img, own)


async def user_avatar_info(user_id: int):
    """470: {key, has (rasm bor), own, age_h} yoki None."""
    async with pool().acquire() as c:
        return await c.fetchrow(
            "SELECT key, img IS NOT NULL AS has, own, EXTRACT(EPOCH FROM now()-at)/3600 AS age_h "
            "FROM user_avatars WHERE user_id=$1", user_id)


async def clear_own_avatar(user_id: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE user_avatars SET own=FALSE, img=NULL, at=now()-interval '2 days' WHERE user_id=$1", user_id)


async def user_avatar(key: str) -> bytes | None:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT img FROM user_avatars WHERE key=$1", key)


async def dip_tasks_for(user_id: int | None) -> list[asyncpg.Record]:
    """282: faol vazifalar + shu odam bajarganmi."""
    async with pool().acquire() as c:
        return await c.fetch("""
            SELECT t.id, t.kind, t.title, t.url, t.reward, (t.chat_id IS NOT NULL) AS verified,
                   t.note, (t.logo IS NOT NULL) AS has_logo,
                   (d.user_id IS NOT NULL) AS done,
                   (SELECT COUNT(*) FROM dip_task_done x WHERE x.task_id = t.id) AS n
            FROM dip_tasks t LEFT JOIN dip_task_done d ON d.task_id = t.id AND d.user_id = $1
            WHERE t.active AND (t.expires_at IS NULL OR t.expires_at > now()) ORDER BY t.id DESC
        """, user_id or 0)


async def dip_task_get(task_id: int):
    async with pool().acquire() as c:
        return await c.fetchrow(
            "SELECT *, (expires_at IS NOT NULL AND expires_at <= now()) AS expired FROM dip_tasks WHERE id=$1", task_id)


async def dip_task_complete(task_id: int, user_id: int, reward: float) -> bool:
    """282: bir marta — bajarildi yozuvi + DIP ledger (reason='task')."""
    async with pool().acquire() as c:
        async with c.transaction():
            r = await c.execute(
                "INSERT INTO dip_task_done (task_id, user_id, reward) VALUES ($1,$2,$3) "
                "ON CONFLICT DO NOTHING", task_id, user_id, _d(reward))
            if not r.endswith(" 1"):
                return False
            await c.execute("INSERT INTO dip_ledger (user_id, amount, reason) VALUES ($1,$2,'task')",
                            user_id, _d(reward))
    return True


async def dip_task_add(kind: str, title: str, url: str, chat_id: int | None, reward: float,
                       app_id: int | None = None, days: int | None = None, note: str | None = None) -> int:
    """285: `days` — joylashtirish muddati (None — muddatsiz)."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO dip_tasks (kind, title, url, chat_id, reward, app_id, expires_at, note) "
            "VALUES ($1,$2,$3,$4,$5,$6, CASE WHEN $7::int IS NULL THEN NULL ELSE now() + make_interval(days => $7::int) END, $8) "
            "RETURNING id", kind, title, url, chat_id, _d(reward), app_id, days, note)


async def dip_task_logo(task_id: int) -> bytes | None:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT logo FROM dip_tasks WHERE id=$1", task_id)


async def dip_task_set_logo(task_id: int, data: bytes | None) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE dip_tasks SET logo=$2, logo_at=now() WHERE id=$1", task_id, data)


async def dip_task_set_chat(task_id: int, chat_id: int | None) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE dip_tasks SET chat_id=$2 WHERE id=$1", task_id, chat_id)


async def dip_tasks_unverified() -> list[asyncpg.Record]:
    """299: kanal/guruh vazifalari, obunasi hali tekshirilmaydigan (bot admin emas edi)."""
    async with pool().acquire() as c:
        return await c.fetch("SELECT id, kind, url, title FROM dip_tasks WHERE kind IN ('channel','group') "
                             "AND chat_id IS NULL AND active")


async def dip_task_set_note(task_id: int, note: str | None) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE dip_tasks SET note=$2 WHERE id=$1", task_id, note)


async def dip_task_logo_targets(limit: int = 10) -> list[asyncpg.Record]:
    """294: avatari yo'q yoki 24 soatdan eski faol vazifalar."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, kind, url, chat_id FROM dip_tasks WHERE active AND "
            "(logo_at IS NULL OR logo_at < now() - interval '24 hours') ORDER BY logo_at NULLS FIRST LIMIT $1", limit)


async def dip_tasks_all() -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT t.*, (SELECT COUNT(*) FROM dip_task_done d WHERE d.task_id=t.id) AS n "
            "FROM dip_tasks t ORDER BY t.active DESC, t.id DESC LIMIT 30")


async def dip_task_set_active(task_id: int, active: bool) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE dip_tasks SET active=$2 WHERE id=$1", task_id, active)


async def dip_app_add(user_id: int, kind: str, target: str, note: str | None) -> int:
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO dip_apps (user_id, kind, target, note) VALUES ($1,$2,$3,$4) RETURNING id",
            user_id, kind, target, note)


async def dip_app_get(app_id: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM dip_apps WHERE id=$1", app_id)


async def dip_app_set(app_id: int, status: str) -> bool:
    """Faqat yangi arizani o'zgartiradi (ikki marta bosish himoyasi)."""
    async with pool().acquire() as c:
        r = await c.execute("UPDATE dip_apps SET status=$2 WHERE id=$1 AND status='new'", app_id, status)
    return r.endswith(" 1")


async def audience_stats() -> dict:
    """282: Earn arizasi uchun — botning jonli auditoriyasi."""
    async with pool().acquire() as c:
        r = await c.fetchrow("""
            SELECT COUNT(*) AS users,
                   COUNT(*) FILTER (WHERE last_seen > now() - interval '30 days') AS m30,
                   COUNT(*) FILTER (WHERE last_seen > now() - interval '7 days')  AS d7,
                   COUNT(*) FILTER (WHERE last_seen > now() - interval '1 day')   AS d1
            FROM users
        """)
        groups = await c.fetchval("SELECT COUNT(*) FROM workspaces WHERE type='group' AND NOT archived")
        dip = await c.fetchval("SELECT COUNT(DISTINCT user_id) FROM dip_ledger WHERE amount > 0")
    return {"users": r["users"], "m30": r["m30"], "d7": r["d7"], "d1": r["d1"],
            "groups": groups or 0, "dip": dip or 0}


# ─── 300: signal tarixi, Earn qayta tekshiruvi, hamkor hisobotlari, ulashish rasmlari, zaxira ───

async def add_signal_event(sig_id: int, text: str) -> None:
    import re as _re
    plain = _re.sub(r"<[^>]+>", "", text or "").strip()
    if not plain:
        return
    async with pool().acquire() as c:
        await c.execute("INSERT INTO signal_events (signal_id, text) VALUES ($1,$2)", sig_id, plain[:600])


async def signal_events(sig_id: int) -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch("SELECT at, text FROM signal_events WHERE signal_id=$1 ORDER BY at, id", sig_id)


async def earn_recheck_targets(limit: int = 200) -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch("""
            SELECT d.task_id, d.user_id, d.reward, d.checks, t.chat_id, t.title
            FROM dip_task_done d JOIN dip_tasks t ON t.id = d.task_id
            WHERE t.chat_id IS NOT NULL AND d.revoked_at IS NULL AND (
                  (d.checks = 0 AND d.at < now() - interval '3 days') OR
                  (d.checks = 1 AND d.at < now() - interval '7 days'))
            ORDER BY d.at LIMIT $1""", limit)


async def earn_mark_checked(task_id: int, user_id: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE dip_task_done SET checks = checks + 1 WHERE task_id=$1 AND user_id=$2",
                        task_id, user_id)


async def earn_revoke(task_id: int, user_id: int) -> float | None:
    """Obunadan chiqqan — DIP qaytariladi (bir marta). Qaytarilgan miqdor yoki None."""
    async with pool().acquire() as c:
        async with c.transaction():
            r = await c.fetchval(
                "UPDATE dip_task_done SET revoked_at=now() WHERE task_id=$1 AND user_id=$2 AND revoked_at IS NULL "
                "RETURNING reward", task_id, user_id)
            if r is None:
                return None
            await c.execute("INSERT INTO dip_ledger (user_id, amount, reason) VALUES ($1,$2,'task_revoke')",
                            user_id, -r)
    return float(r)


async def partner_remind_targets() -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch("""
            SELECT t.id, t.title, t.expires_at, a.user_id FROM dip_tasks t JOIN dip_apps a ON a.id = t.app_id
            WHERE t.active AND NOT t.remind_sent AND t.expires_at IS NOT NULL
              AND t.expires_at > now() AND t.expires_at < now() + interval '3 days'""")


async def partner_report_targets() -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch("""
            SELECT t.id, t.title, t.expires_at, a.user_id,
                   (SELECT COUNT(*) FROM dip_task_done d WHERE d.task_id=t.id AND d.revoked_at IS NULL) AS total,
                   (SELECT COUNT(*) FROM dip_task_done d WHERE d.task_id=t.id AND d.revoked_at IS NULL
                      AND d.at > now() - interval '7 days') AS week
            FROM dip_tasks t JOIN dip_apps a ON a.id = t.app_id
            WHERE t.active AND (t.expires_at IS NULL OR t.expires_at > now())
              AND COALESCE(t.report_at, t.created_at) < now() - interval '7 days'""")


async def dip_task_mark(task_id: int, *, remind: bool | None = None, report: bool = False) -> None:
    async with pool().acquire() as c:
        if remind is not None:
            await c.execute("UPDATE dip_tasks SET remind_sent=$2 WHERE id=$1", task_id, remind)
        if report:
            await c.execute("UPDATE dip_tasks SET report_at=now() WHERE id=$1", task_id)


async def dip_task_extend(task_id: int, days: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE dip_tasks SET expires_at = GREATEST(COALESCE(expires_at, now()), now()) "
                        "+ make_interval(days => $2::int), remind_sent=FALSE, active=TRUE WHERE id=$1", task_id, days)


async def share_image_put(key: str, img: bytes) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO share_images (key, img) VALUES ($1,$2) ON CONFLICT (key) DO UPDATE "
                        "SET img=EXCLUDED.img, at=now()", key, img)


async def add_fill(sig_id: int, at, price: float, share: float | None, kind: str) -> None:
    """320: qisman sotish belgisi (grafik)."""
    async with pool().acquire() as c:
        await c.execute("INSERT INTO signal_fills (signal_id, at, price, share, kind) VALUES ($1,$2,$3,$4,$5)",
                        sig_id, at, price, share, kind)


async def signal_marks(sig_id: int) -> list[dict]:
    """320: grafik belgilari — bajarilgan qo'shimcha limitlar (kirish tomoni) va
    qisman sotishlar (chiqish tomoni): [{"at": datetime, "price": float, "kind": "add"|"fill"}]."""
    async with pool().acquire() as c:
        adds = await c.fetch("SELECT filled_at AS at, price FROM signal_adds WHERE signal_id=$1 "
                             "AND status='FILLED' AND filled_at IS NOT NULL", sig_id)
        fills = await c.fetch("SELECT at, price FROM signal_fills WHERE signal_id=$1", sig_id)
    return ([{"at": r["at"], "price": float(r["price"]), "kind": "add"} for r in adds] +
            [{"at": r["at"], "price": float(r["price"]), "kind": "fill"} for r in fills])


async def news_share_put(msg_id: int, file_id: str | None, body: str) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO news_share (msg_id, file_id, body) VALUES ($1,$2,$3) "
                        "ON CONFLICT (msg_id) DO UPDATE SET file_id=EXCLUDED.file_id, body=EXCLUDED.body, at=now()",
                        msg_id, file_id, body)
        await c.execute("DELETE FROM news_share WHERE at < now() - interval '60 days'")


async def news_share_get(msg_id: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT file_id, body FROM news_share WHERE msg_id=$1", msg_id)


async def share_image_get(key: str) -> bytes | None:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT img FROM share_images WHERE key=$1", key)


async def dip_journal(limit: int = 30) -> tuple[dict, list[asyncpg.Record]]:
    async with pool().acquire() as c:
        tot = await c.fetchrow("""
            SELECT COALESCE(SUM(amount) FILTER (WHERE amount > 0 AND reason NOT IN ('withdraw_refund')), 0) AS given,
                   COALESCE(-SUM(amount) FILTER (WHERE reason = 'withdraw'), 0)
                     - COALESCE(SUM(amount) FILTER (WHERE reason = 'withdraw_refund'), 0) AS out,
                   COALESCE(-SUM(amount) FILTER (WHERE reason = 'task_revoke'), 0) AS revoked,
                   COALESCE(SUM(amount), 0) AS balance, COUNT(DISTINCT user_id) AS holders
            FROM dip_ledger""")
        rows = await c.fetch("""
            SELECT l.user_id, l.amount, l.reason, l.created_at, u.username, u.first_name
            FROM dip_ledger l LEFT JOIN users u ON u.user_id = l.user_id
            ORDER BY l.id DESC LIMIT $1""", limit)
    return dict(tot), rows


async def backup_rows() -> dict:
    """300: DIP va taklif jadvallari zaxirasi (rasmlarsiz)."""
    q = {
        "dip_ledger": "SELECT * FROM dip_ledger ORDER BY id",
        "dip_withdrawals": "SELECT * FROM dip_withdrawals ORDER BY id",
        "dip_tasks": "SELECT id, kind, title, url, chat_id, reward, active, app_id, created_at, expires_at, note FROM dip_tasks ORDER BY id",
        "dip_task_done": "SELECT * FROM dip_task_done",
        "dip_apps": "SELECT * FROM dip_apps ORDER BY id",
        "referrals": "SELECT * FROM referrals",
        "users": "SELECT user_id, username, first_name, first_seen, last_seen FROM users",
    }
    out = {}
    async with pool().acquire() as c:
        for k, sql in q.items():
            out[k] = [dict(r) for r in await c.fetch(sql)]
    return out


async def dip_pending(user_id: int) -> float:
    """263: kutilayotgan chiqarish so'rovi summasi (yo'q bo'lsa 0)."""
    async with pool().acquire() as c:
        v = await c.fetchval("SELECT amount FROM dip_withdrawals WHERE user_id=$1 AND status='pending'", user_id)
    return float(v or 0)


async def dip_withdraw_request(user_id: int, min_amount: float, dest: str = "manual",
                               network: str | None = None, address: str | None = None,
                               fee_pct: float = 0):
    """263/264: butun balansni chiqarishga so'rov. Natija: (id, summa, komissiya)
    yoki "pending" (oldingi so'rov kutilmoqda) yoki "low" (balans yetmaydi)."""
    async with pool().acquire() as c:
        async with c.transaction():
            await c.execute("SELECT pg_advisory_xact_lock(7262, ($1::bigint % 2000000000)::int)", user_id)
            if await c.fetchval("SELECT 1 FROM dip_withdrawals WHERE user_id=$1 AND status='pending'", user_id):
                return "pending"
            bal = await c.fetchval("SELECT COALESCE(SUM(amount), 0) FROM dip_ledger WHERE user_id=$1", user_id)
            if float(bal or 0) < min_amount:
                return "low"
            fee = (bal * _d(fee_pct) / 100).quantize(_d("0.01"))
            wid = await c.fetchval(
                "INSERT INTO dip_withdrawals (user_id, amount, dest, network, address, fee) "
                "VALUES ($1,$2,$3,$4,$5,$6) RETURNING id", user_id, bal, dest, network, address, fee)
            await c.execute(
                "INSERT INTO dip_ledger (user_id, amount, reason) VALUES ($1,$2,'withdraw')", user_id, -bal)
    return wid, float(bal), float(fee)


async def dip_withdrawal(wid: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM dip_withdrawals WHERE id=$1", wid)


async def dip_withdraw_finish(wid: int, ok: bool):
    """263: admin qarori. Kutilayotgan bo'lsa yozuvni qaytaradi, aks holda None.
    Rad etilsa DIP balansga qaytariladi."""
    async with pool().acquire() as c:
        async with c.transaction():
            r = await c.fetchrow(
                "UPDATE dip_withdrawals SET status=$2, done_at=now() WHERE id=$1 AND status='pending' "
                "RETURNING id, user_id, amount, dest, network, address, fee", wid, "done" if ok else "rejected")
            if r and not ok:
                await c.execute(
                    "INSERT INTO dip_ledger (user_id, amount, reason) VALUES ($1,$2,'withdraw_refund')",
                    r["user_id"], r["amount"])
    return r


async def referral_stats(limit: int = 10) -> tuple[int, list[asyncpg.Record]]:
    """(jami referral soni, eng ko'p taklif qilganlar) — ism/username bilan."""
    async with pool().acquire() as c:
        total = await c.fetchval("SELECT COUNT(*) FROM referrals")
        top = await c.fetch("""
            SELECT r.referrer_id, COUNT(*) AS n,
                   u.username, u.first_name
            FROM referrals r
            LEFT JOIN users u ON u.user_id = r.referrer_id
            GROUP BY r.referrer_id, u.username, u.first_name
            ORDER BY n DESC, r.referrer_id
            LIMIT $1
        """, limit)
    return total, top


# Chalkashadigan belgilar (0/O, 1/I/L) ATAYLAB yo'q: kod og'zaki
# aytiladi va qo'lda teriladi.
REF_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
REF_LEN = 6


async def ensure_ref_code(user_id: int) -> str:
    """Odamning qisqa taklif kodi — bo'lmasa yaratadi.

    Kod TALAB QILINGANDA yaratiladi: kartani ulashgan yoki `/taklif`
    bergan odamgagina kerak, hammaga oldindan tarqatishning ma'nosi yo'q.
    To'qnashuv ehtimoli juda kichik (31^6 ≈ 887 mln), lekin unikal indeks
    bor — shuning uchun bir necha marta urinib ko'riladi.
    """
    async with pool().acquire() as c:
        cur = await c.fetchval("SELECT ref_code FROM users WHERE user_id=$1", user_id)
        if cur:
            return cur
        for _ in range(8):
            code = "".join(secrets.choice(REF_ALPHABET) for _ in range(REF_LEN))
            try:
                got = await c.fetchval(
                    "INSERT INTO users (user_id, ref_code) VALUES ($1,$2) "
                    "ON CONFLICT (user_id) DO UPDATE SET "
                    "ref_code = COALESCE(users.ref_code, EXCLUDED.ref_code) "
                    "RETURNING ref_code", user_id, code)
            except asyncpg.UniqueViolationError:
                continue          # kod band — boshqasini sinaymiz
            if got:
                return got
    raise RuntimeError("Taklif kodi yaratilmadi")


async def set_custom_ref_code(user_id: int, code: str) -> bool:
    """O'ZI TANLAGAN kodni saqlaydi. Band bo'lsa `False` (o'zinikidan boshqa).

    Katta-kichik harf farq qilmaydi: `user_by_ref_code()` ham `upper()`
    bilan qidiradi, ya'ni "abc" va "ABC" bitta kod hisoblanadi va ular
    ikki xil odamga tegib ketmasligi kerak."""
    async with pool().acquire() as c:
        owner = await c.fetchval(
            "SELECT user_id FROM users WHERE upper(ref_code)=upper($1)", code)
        if owner is not None and owner != user_id:
            return False
        try:
            await c.execute(
                "INSERT INTO users (user_id, ref_code) VALUES ($1,$2) "
                "ON CONFLICT (user_id) DO UPDATE SET ref_code = EXCLUDED.ref_code",
                user_id, code)
        except asyncpg.UniqueViolationError:
            # Ikki odam bir vaqtda bir xil kodni olsa — tekshiruv bilan
            # yozuv orasida boshqasi ulgurgan. Indeks oxirgi himoya.
            return False
    return True


async def user_by_ref_code(code: str) -> int | None:
    """Kod bo'yicha taklif qiluvchining id'si. Katta-kichik harf farq qilmaydi
    — odam kodni qo'lda terganda buni o'ylab o'tirmasligi kerak."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "SELECT user_id FROM users WHERE upper(ref_code)=upper($1)", code)


async def count_referrals(referrer_id: int) -> int:
    async with pool().acquire() as c:
        return await c.fetchval(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id=$1", referrer_id)


# ─────────────────────────── Signallar ───────────────────────────

async def create_signal(workspace_id: int, d: dict) -> int:
    """entry_mode='market' bo'lsa signal PENDING emas, DARHOL ACTIVE holatda
    yaratiladi (opened_at=hozir) — tracker.py buni kutmaydi, faqat SL/TP
    kuzatuvini davom ettiradi (BUZILMASIN #14-15 uchun tracker.py o'zgarmagan)."""
    entry_mode = d.get("entry_mode", "limit")
    is_market = entry_mode == "market"
    status = "ACTIVE" if is_market else "PENDING"
    opened_at = datetime.now(timezone.utc) if is_market else None
    q = """
    INSERT INTO signals (workspace_id, symbol, side, entry, sl, sl_initial, tps,
                         chart_file_id, author_id, note, market, entry_mode,
                         status, opened_at, chart_tf, leverage)
    VALUES ($1,$2,$3,$4,$5,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15) RETURNING id
    """
    async with pool().acquire() as c:
        return await c.fetchval(
            q, workspace_id, d["symbol"], d["side"], _d(d["entry"]), _d(d["sl"]),
            [_d(t) for t in d["tps"]],
            d.get("chart_file_id"), d.get("author_id"), d.get("note"),
            d.get("market", "crypto"), entry_mode, status, opened_at,
            d.get("chart_tf"), d.get("leverage") or None,
        )


async def create_backfill_signal(workspace_id: int, d: dict, opened_at: datetime) -> int:
    """O'tgan sanada bozor narxida kirilgan signal (197). `created_at` va
    `opened_at` — o'sha vaqt; `last_checked_ms` bo'sh, shuning uchun kuzatuv
    tarixni `opened_at`dan boshlab (1m shamlar) qayta ko'rib chiqadi."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO signals (workspace_id, symbol, side, entry, sl, sl_initial, tps, "
            "author_id, market, entry_mode, status, created_at, opened_at, backfill) "
            "VALUES ($1,$2,$3,$4,$5,$5,$6,$7,$8,'market','ACTIVE',$9,$9,TRUE) RETURNING id",
            workspace_id, d["symbol"], d["side"], _d(d["entry"]), _d(d["sl"]),
            [_d(t) for t in d["tps"]], d.get("author_id"), d.get("market", "crypto"),
            opened_at)


async def backfill_signals() -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM signals WHERE backfill ORDER BY id")


async def end_backfill(sig_id: int, milestone: int = 0) -> None:
    """Qayta ko'rib chiqish tugadi: endi oddiy signal. `milestone` — joriy
    bosqich, shunda bosqich xabari darhol (eski foyda uchun) chiqmaydi."""
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET backfill=FALSE, milestone_pct=$2 WHERE id=$1",
                        sig_id, milestone)


async def copy_signal(sig_id: int, target_ws_id: int) -> int | None:
    """OCHIQ signalni boshqa workspace'ga nusxalaydi (guruh -> kanal).

    Jonli holat AYNAN ko'chiriladi — `status`, `opened_at`, `tp_hit`,
    `filled_pct`, `realized_pct`, `last_checked_ms`. `last_checked_ms`
    ayniqsa muhim: usiz `tracker` nusxani ochilish vaqtidan boshlab
    QAYTA tekshirar va allaqachon o'tib ketgan shamlarni "yangi
    hodisa" deb hisoblab yuborishi mumkin edi.

    KO'CHIRILMAYDIGANLAR: `group_msg_id` (nusxa o'z chatiga o'z xabarini
    yozadi) va `alloc_amount`/`deposit_snapshot` (nusxa boshqa
    workspace'da, uning depoziti boshqa — hajm alohida so'raladi).

    Allaqachon nusxalangan bo'lsa `None` (unikal indeks himoyasi)."""
    q = """
    INSERT INTO signals (workspace_id, copied_from, symbol, side, entry, sl,
                         sl_initial, tps, tp_hit, filled_pct, realized_pct,
                         status, created_at, opened_at, last_checked_ms,
                         ambiguous, chart_file_id, author_id, note, market,
                         entry_mode, chart_tf, leverage)
    SELECT $2, $1, symbol, side, entry, sl, sl_initial, tps, tp_hit,
           filled_pct, realized_pct, status, created_at, opened_at,
           last_checked_ms, ambiguous, chart_file_id, author_id, note,
           market, entry_mode, chart_tf, leverage
    FROM signals WHERE id = $1 AND status IN ('PENDING','ACTIVE')
    ON CONFLICT DO NOTHING
    RETURNING id
    """
    async with pool().acquire() as c:
        return await c.fetchval(q, sig_id, target_ws_id)


async def signal_copies(sig_id: int) -> set[int]:
    """Bu signal qaysi workspace'larga nusxalangan — tugmani ikkinchi
    marta ko'rsatmaslik uchun."""
    async with pool().acquire() as c:
        rows = await c.fetch(
            "SELECT workspace_id FROM signals WHERE copied_from=$1", sig_id)
    return {r["workspace_id"] for r in rows}


async def set_tp_sl(sig_id: int, sl: float, tps: list[float]) -> None:
    """Kirish (limit) allaqachon to'lgan, lekin TP/SL hali kiritilmagan
    signalga TP/SL'ni BIRINCHI marta joylashtiradi (`sl` shu vaqtgacha
    NULL edi — `tracker.py` shu sabab kuzatuvni to'xtatib turgan)."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE signals SET sl=$2, sl_initial=$2, tps=$3, rev=rev+1 WHERE id=$1",
            sig_id, _d(sl), [_d(t) for t in tps],
        )


async def set_result_msg(sig_id: int, msg_id: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET result_msg_id=$2 WHERE id=$1", sig_id, msg_id)


async def set_result_found(sig_id: int, msg_id: int | None) -> None:
    """210: eski savdo natija posti qidiruvi tugadi (msg_id None — topilmadi)."""
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET result_msg_tried=TRUE, "
                        "result_msg_id=COALESCE($2, result_msg_id) WHERE id=$1",
                        sig_id, msg_id)


async def result_link_targets(limit: int = 4) -> list[asyncpg.Record]:
    """210: natija posti noma'lum eski yopilgan savdolar — faqat ochiq
    sahifasi bor workspace'larda. `hi` — closed_at'dan kamida 1 soat keyin
    yuborilgani aniq ma'lum post id'si (yuqori chegara); u yo'q savdo
    hozircha olinmaydi."""
    q = f"""
    SELECT * FROM (
      SELECT s.id, s.symbol, s.closed_at, s.group_msg_id, w.group_chat_id,
             LEAST(
               (SELECT MIN(o.group_msg_id) FROM signals o
                 WHERE o.workspace_id = s.workspace_id AND o.group_msg_id IS NOT NULL
                   AND o.created_at > s.closed_at + interval '1 hour'),
               (SELECT MIN(o.result_msg_id) FROM signals o
                 WHERE o.workspace_id = s.workspace_id AND o.result_msg_id IS NOT NULL
                   AND o.closed_at > s.closed_at + interval '1 hour')) AS hi
      FROM signals s JOIN workspaces w ON w.id = s.workspace_id
      WHERE s.result_msg_id IS NULL AND NOT s.result_msg_tried
        AND s.status IN {CLOSED} AND s.closed_at IS NOT NULL
        AND s.group_msg_id IS NOT NULL AND NOT s.excluded
        AND w.type = 'group' AND w.group_chat_id IS NOT NULL
        AND w.public AND w.public_approved AND NOT w.archived
    ) t
    WHERE hi IS NOT NULL AND hi > group_msg_id
    ORDER BY closed_at DESC
    LIMIT $1
    """
    async with pool().acquire() as c:
        return await c.fetch(q, limit)


async def set_group_msg(sig_id: int, msg_id: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET group_msg_id=$2 WHERE id=$1", sig_id, msg_id)


async def set_chart_file(sig_id: int, file_id: str) -> None:
    """489: ilova/kompyuterdan (bytes) yuborilgan grafikning Telegram file_id'si — keyingi
    nusxalash («Kanalga ham qo'shish»), repost va h.k. grafikni qayta ishlata olsin."""
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET chart_file_id=$2 WHERE id=$1 AND chart_file_id IS NULL", sig_id, file_id)


async def set_signal_allocation(sig_id: int, alloc_amount: float, deposit_snapshot: float) -> None:
    """Signal tasdiqlangach, unga necha pul ishlatilganini yozadi. deposit_snapshot —
    o'sha paytdagi umumiy depozit (keyinchalik depozit o'zgarsa ham bu signal real
    hisobi o'zgarmasin uchun)."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE signals SET alloc_amount=$2, deposit_snapshot=$3 WHERE id=$1",
            sig_id, _d(alloc_amount), _d(deposit_snapshot))


async def pending_add_usd(workspace_id: int, futures: bool = False) -> float:
    """Kutayotgan qo'shimcha limitlarga ($ rejimida) ATALGAN pul (190)."""
    async with pool().acquire() as c:
        v = await c.fetchval(
            "SELECT COALESCE(SUM(a.units), 0) FROM signal_adds a "
            "JOIN signals s ON s.id = a.signal_id WHERE s.workspace_id=$1 "
            "AND a.status='PENDING' AND a.usd AND s.status IN ('PENDING','ACTIVE') "
            "AND (COALESCE(s.leverage, 1) > 1) = $2",
            workspace_id, futures)
    return float(v)


async def add_market(sig_id: int, price: float, units: float, usd: bool) -> dict | None:
    """Hozirgi narxda qo'shimcha kirish (190). Qatorni QULFLAB o'qiydi va
    o'rtacha narxni shu yerning o'zida qayta hisoblaydi; `rev` oshadi —
    kuzatuv shu orada eski nusxani yozib yubormasin (`save_progress`).
    Pozitsiya ochiq va TO'LIQ (hech qismi yopilmagan) bo'lmasa None."""
    import tracker   # aylanma importdan qochish uchun
    async with pool().acquire() as c:
        async with c.transaction():
            sig = await c.fetchrow("SELECT * FROM signals WHERE id=$1 FOR UPDATE", sig_id)
            if not sig or sig["status"] != "ACTIVE" or float(sig["filled_pct"]) > 0:
                return None
            U = tracker.base_units(sig)
            entry = float(sig["entry"])
            new = tracker.avg_entry(entry, U, price, units)
            await c.execute(
                "UPDATE signals SET entry=$2, units=$3, units_first=COALESCE(units_first,$4), "
                "entry_first=COALESCE(entry_first,entry), "
                "alloc_amount=CASE WHEN $5 AND alloc_amount IS NOT NULL "
                "THEN alloc_amount + $6 ELSE alloc_amount END, rev=rev+1 WHERE id=$1",
                sig_id, _d(new), _d(U + units), _d(U), usd, _d(units))
            await c.execute(
                "INSERT INTO signal_adds (signal_id, kind, price, units, usd, status, filled_at) "
                "VALUES ($1,'MARKET',$2,$3,$4,'FILLED',now())",
                sig_id, _d(price), _d(units), usd)
    first = float(sig["units_first"]) if sig["units_first"] is not None else U
    return {"entry": new, "entry_prev": entry, "ratio": units / first}


async def place_add_limits(sig_id: int, prices: list[float], units: float, usd: bool) -> None:
    async with pool().acquire() as c:
        for p in prices:
            await c.execute(
                "INSERT INTO signal_adds (signal_id, kind, price, units, usd) "
                "VALUES ($1,'LIMIT',$2,$3,$4)", sig_id, _d(p), _d(units), usd)


async def signal_adds(sig_id: int, status: str | None = None) -> list[asyncpg.Record]:
    async with pool().acquire() as c:
        if status:
            return await c.fetch("SELECT * FROM signal_adds WHERE signal_id=$1 AND status=$2 "
                                 "ORDER BY id", sig_id, status)
        return await c.fetch("SELECT * FROM signal_adds WHERE signal_id=$1 ORDER BY id", sig_id)


async def move_pending_add(sig_id: int, old: float, new: float) -> bool:
    """289: terminalda limit chizig'i surildi — shu narxdagi kutilayotgan limit yangi narxga."""
    async with pool().acquire() as c:
        r = await c.execute(
            "UPDATE signal_adds SET price=$3 WHERE id = (SELECT id FROM signal_adds WHERE signal_id=$1 "
            "AND status='PENDING' AND kind='LIMIT' ORDER BY abs(price - $2) LIMIT 1) "
            "AND abs(price - $2) <= greatest(abs($2) * 0.000001, 1e-12)", sig_id, _d(old), _d(new))
    return r.endswith(" 1")


async def set_chart_tf(sig_id: int, tf: str) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET chart_tf=$2 WHERE id=$1", sig_id, tf)


async def cancel_pending_adds(sig_id: int) -> int:
    async with pool().acquire() as c:
        r = await c.execute("UPDATE signal_adds SET status='CANCELLED' "
                            "WHERE signal_id=$1 AND status='PENDING'", sig_id)
    return int(r.split()[-1])


async def open_allocated(workspace_id: int,
                         exclude_sig_id: int | None = None, futures: bool = False) -> float:
    """Hozir OCHIQ pozitsiyalarda band turgan pul.

    `deposit` — umumiy balans, uning bir qismi allaqachon ochiq
    savdolarda ishlayotgan bo'lishi mumkin. Yangi pozitsiya faqat
    QOLGANIDAN ochilishi kerak — aks holda bitta 500$ lik depozitdan
    bir vaqtning o'zida ikkita 500$ lik pozitsiya "ochilib" ketardi va
    barcha foizlar yolg'on chiqardi.

    PENDING ham hisobga olinadi: pozitsiya hali ochilmagan bo'lsa ham,
    o'sha pul unga ATALGAN va boshqa savdoga ikkinchi marta
    ishlatilmasligi kerak.

    `exclude_sig_id` — hajmi AYNAN HOZIR belgilanayotgan signal: agar
    unga ilgari hajm qo'yilgan bo'lsa, o'zining eski qiymati o'zini
    bloklab qo'ymasin."""
    async with pool().acquire() as c:
        row = await c.fetchrow(
            "SELECT COALESCE(SUM(alloc_amount), 0) AS s FROM signals "
            "WHERE workspace_id=$1 AND status IN ('PENDING','ACTIVE') "
            "AND NOT excluded AND alloc_amount IS NOT NULL "
            "AND ($2::bigint IS NULL OR id <> $2) "
            "AND (COALESCE(leverage, 1) > 1) = $3",
            workspace_id, exclude_sig_id, futures)
    # Kutayotgan qo'shimcha limitlar ($) ham band (190): to'lganda aynan
    # shu pul ishlatiladi, u boshqa savdoga ikkinchi marta berilmasin.
    return float(row["s"] or 0) + await pending_add_usd(workspace_id, futures)


async def td_open_signals() -> list[asyncpg.Record]:
    """308: Twelve Data olib tashlandi — hali ochiq eski forex/aksiya signallari."""
    async with pool().acquire() as c:
        return await c.fetch("SELECT id, symbol, market, workspace_id FROM signals "
                             "WHERE status IN ('PENDING','ACTIVE') AND market IN ('forex','stock') "
                             "ORDER BY id")


async def move_signal_to_mexc(sig_id: int, symbol: str) -> None:
    """308: eski forex/aksiya signalini MEXC'dagi ekvivalentiga o'tkazadi (bozor `crypto`).
    `last_checked_ms` saqlanadi — kuzatuv shu joydan MEXC shamlari bilan davom etadi."""
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET symbol=$2, market='crypto' WHERE id=$1 "
                        "AND market IN ('forex','stock')", sig_id, symbol)


async def live_signals(workspace_id: int | None = None) -> list[asyncpg.Record]:
    """workspace_id berilmasa — BARCHA workspace'lardagi ochiq signallar (kuzatuv
    sikli uchun; u har birini o'z workspace_id'si bilan qaytaradi)."""
    async with pool().acquire() as c:
        if workspace_id is None:
            return await c.fetch(
                "SELECT * FROM signals WHERE status IN ('PENDING','ACTIVE') "
                "AND NOT excluded ORDER BY id")
        return await c.fetch(
            "SELECT * FROM signals WHERE workspace_id=$1 "
            "AND status IN ('PENDING','ACTIVE') AND NOT excluded ORDER BY id", workspace_id)


async def get_signal(sig_id: int) -> asyncpg.Record | None:
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM signals WHERE id=$1", sig_id)


async def admin_list_signals(workspace_id: int, symbol: str | None = None,
                              limit: int = 30) -> list[asyncpg.Record]:
    """Tuzatish oynasi uchun signallar ro'yxati — hisobdan chiqarilganlari ham
    ko'rinadi (qaytarish uchun ular ham kerak). Eng yangisi birinchi."""
    q = "SELECT * FROM signals WHERE workspace_id=$1"
    params: list = [workspace_id]
    if symbol:
        params.append(symbol)
        q += f" AND symbol = ${len(params)}"
    params.append(limit)
    q += f" ORDER BY id DESC LIMIT ${len(params)}"
    async with pool().acquire() as c:
        return await c.fetch(q, *params)


def _top_gate(alias: str = "") -> str:
    """Ommaviy reyting darvozasi (208): KANAL kamida
    `config.TOP_CHANNEL_MIN_MEMBERS` obunachiga ega bo'lishi shart. Son hali
    o'lchanmagan (NULL) kanal ham o'tmaydi. Guruhlarga taalluqli emas."""
    a = f"{alias}." if alias else ""
    return (f"(NOT {a}is_channel OR COALESCE({a}member_count, 0) >= "
            f"{int(config.TOP_CHANNEL_MIN_MEMBERS)})")


async def set_member_count(workspace_id: int, n: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET member_count=$2, member_count_at=now() "
                        "WHERE id=$1", workspace_id, n)


async def member_count_targets() -> list[asyncpg.Record]:
    """Obunachi soni yangilanadigan kanallar: reytingga chiqishni so'ragan
    (`public`), arxivlanmagan."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, group_chat_id FROM workspaces WHERE type='group' "
            "AND is_channel AND public AND NOT archived AND group_chat_id IS NOT NULL "
            "ORDER BY member_count_at NULLS FIRST")


async def public_workspace(workspace_id: int) -> asyncpg.Record | None:
    """Ochiq veb sahifada ko'rsatish MUMKIN bo'lgan workspace.

    Shartlar `/top` reytingi bilan AYNAN bir xil: egasi o'zi yoqqan (`public`)
    VA super-admin tasdiqlagan (`public_approved`) VA arxivlanmagan. Shu sabab
    veb yangi ruxsat darvozasi ochmaydi — allaqachon ommaviy bo'lgan narsanigina
    ko'rsatadi."""
    async with pool().acquire() as c:
        return await c.fetchrow(
            "SELECT * FROM workspaces WHERE id=$1 AND type='group' "
            "AND public = TRUE AND public_approved = TRUE AND NOT archived "
            f"AND {_top_gate()}",
            workspace_id)


async def public_workspaces() -> list[asyncpg.Record]:
    """Ochiq sahifa bosh ro'yxati.

    `sum_weighted` — depozitga tortilgan natija (guruh sahifasidagi AYNI usul):
    har savdo o'z pozitsiya hajmiga qarab hisoblanadi. `n_alloc` — hajmi
    belgilangan savdolar soni; nol bo'lsa chaqiruvchi `sum_pct` (sof foizlar
    yig'indisi) ga qaytadi. Ikkala raqam ham qaytariladi — tanlov bitta joyda,
    Python tomonida qilinadi va ikki sahifada ikki xil son chiqmaydi."""
    q = f"""
    SELECT w.id, w.name, w.invite_link, w.deposit, w.is_channel, w.username,
           (w.logo IS NOT NULL)                              AS has_logo,
           COUNT(s.id)                                       AS total,
           COUNT(s.id) FILTER (WHERE s.pnl_pct > 0)          AS wins,
           COALESCE(SUM(s.pnl_pct), 0)                       AS sum_pct,
           COALESCE(SUM(s.pnl_pct * s.alloc_amount / NULLIF(w.deposit, 0))
                    FILTER (WHERE s.alloc_amount IS NOT NULL), 0) AS sum_weighted,
           COUNT(s.id) FILTER (WHERE s.alloc_amount IS NOT NULL)  AS n_alloc,
           MAX(s.closed_at)                                  AS last_closed,
           (SELECT COUNT(*) FROM signals o
             WHERE o.workspace_id = w.id AND NOT o.excluded
               AND o.status IN ('PENDING','ACTIVE'))          AS n_open
    FROM workspaces w
    LEFT JOIN signals s ON s.workspace_id = w.id
         AND s.status IN {CLOSED} AND NOT s.excluded
         AND COALESCE(s.leverage, 1) = 1          -- 225: spot reyting — futuressiz
    WHERE w.type='group' AND w.public = TRUE AND w.public_approved = TRUE
      AND NOT w.archived AND {_top_gate('w')}
    GROUP BY w.id, w.name, w.invite_link, w.deposit, w.logo, w.is_channel, w.username
    ORDER BY last_closed DESC NULLS LAST
    """
    async with pool().acquire() as c:
        return await c.fetch(q)


async def public_futures_workspaces() -> list[asyncpg.Record]:
    """225: Futures reytingi — faqat futures signallar, natija LEVERAJ bilan
    (`pnl_pct * leverage`). Futures savdosi bo'lmagan guruh chiqmaydi."""
    q = f"""
    SELECT w.id, w.name, w.invite_link, w.is_channel, w.username,
           (w.logo IS NOT NULL)                              AS has_logo,
           COUNT(s.id)                                       AS total,
           COUNT(s.id) FILTER (WHERE s.pnl_pct > 0)          AS wins,
           COALESCE(SUM(s.pnl_pct * s.leverage), 0)          AS sum_pct,
           MAX(s.closed_at)                                  AS last_closed,
           ROUND(AVG(s.leverage))                            AS avg_lev,
           (SELECT COUNT(*) FROM signals o
             WHERE o.workspace_id = w.id AND NOT o.excluded AND o.leverage > 1
               AND o.status IN ('PENDING','ACTIVE'))          AS n_open
    FROM workspaces w
    JOIN signals s ON s.workspace_id = w.id
         AND s.status IN {CLOSED} AND NOT s.excluded AND s.leverage > 1
    WHERE w.type='group' AND w.public = TRUE AND w.public_approved = TRUE
      AND NOT w.archived AND {_top_gate('w')}
    GROUP BY w.id, w.name, w.invite_link, w.logo, w.is_channel, w.username
    ORDER BY sum_pct DESC
    """
    async with pool().acquire() as c:
        return await c.fetch(q)


async def set_workspace_logo(workspace_id: int, data: bytes | None) -> None:
    """Guruh logotipini saqlaydi (None — o'chiradi)."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE workspaces SET logo=$2, logo_at=now() WHERE id=$1",
            workspace_id, data)


async def workspace_logo(workspace_id: int) -> bytes | None:
    """Guruh logotipi — DARVOZASIZ.

    `public_logo()` dan farqi: u ochiq veb sahifa uchun va guruh ommaga
    ochilganini talab qiladi. Bu esa ichki foydalanish uchun (ulashish
    kartasi) — karta faqat o'sha guruhning o'z xabariga qo'shiladi, ya'ni
    rasmni allaqachon ko'radigan odamlarga boradi."""
    async with pool().acquire() as c:
        return await c.fetchval("SELECT logo FROM workspaces WHERE id=$1", workspace_id)


async def get_user(user_id: int) -> asyncpg.Record | None:
    """Foydalanuvchi qatori (username/first_name uchun)."""
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM users WHERE user_id=$1", user_id)


async def public_logo(workspace_id: int) -> bytes | None:
    """Ochiq sahifa uchun logotip. Darvoza `public_workspace()` bilan bir xil —
    yopiq guruhning rasmi id taxmin qilib olinmasin."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "SELECT logo FROM workspaces WHERE id=$1 AND type='group' "
            "AND public = TRUE AND public_approved = TRUE AND NOT archived "
            f"AND {_top_gate()}",
            workspace_id)


async def logo_targets(max_age_hours: int = 24) -> list[asyncpg.Record]:
    """Logotipi yo'q yoki eskirgan guruhlar — yangilash sikli uchun.

    `meta_at IS NULL` ham tanlanadi: o'sha sikl `is_channel`/`username`
    ni ham oladi, lekin ilgari shart FAQAT logotip yoshiga qarardi.
    Logotipi yangi bo'lgan workspace shu sababli @nicksiz qolib
    ketardi va ochiq sahifada obuna tugmasi chiqmasdi. Bu shart bir
    martalik: meta olingach `meta_at` to'ladi va qator qaytib
    tanlanmaydi (yopiq kanalda `username` NULL qolsa ham)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, group_chat_id FROM workspaces "
            "WHERE type='group' AND group_chat_id IS NOT NULL AND NOT archived "
            "AND (logo_at IS NULL OR meta_at IS NULL "
            "     OR logo_at < now() - ($1 || ' hours')::interval) "
            "ORDER BY meta_at NULLS FIRST, logo_at NULLS FIRST LIMIT 25",
            str(max_age_hours))


async def public_signal(sig_id: int) -> asyncpg.Record | None:
    """Ochiq sahifada ko'rsatish mumkin bo'lgan YOPILGAN signal.

    Signalning o'zi emas, uning WORKSPACE'i darvozadan o'tishi kerak —
    `public_workspace()` bilan bir xil shart. Bu yo'l orqali yopiq guruhning
    signalini id bilan taxmin qilib ko'rish mumkin emas."""
    q = f"""
    SELECT s.* FROM signals s
    JOIN workspaces w ON w.id = s.workspace_id
    WHERE s.id = $1 AND NOT s.excluded AND s.status IN {CLOSED}
      AND w.type = 'group' AND w.public = TRUE AND w.public_approved = TRUE
      AND NOT w.archived AND {_top_gate('w')}
    """
    async with pool().acquire() as c:
        return await c.fetchrow(q, sig_id)


async def closed_for_months(workspace_id: int, limit: int = 600) -> list[asyncpg.Record]:
    """Oy kesimidagi "Oxirgi savdolar" uchun — yopilgan savdolar,
    YANGISIDAN eskisiga.

    Oyga BO'LISH ataylab SQL'da emas, Python'da qilinadi: sahifadagi
    sana `closed_at.astimezone(stats.TZ)` bilan chiqariladi, `TZ` esa
    sozlamadan keladi. SQL'da `date_trunc` ishlatilsa oyning birinchi
    kunidagi savdo kartochkada bir oyda, tabda esa boshqa oyda
    ko'rinib qolishi mumkin edi.

    `limit` — sahifa hajmini cheklaydi (har kartochkada mini grafik
    bor). Eng yangi savdolar olinadi, ya'ni ko'rsatiladigan oxirgi
    oylar to'liq bo'ladi."""
    q = f"""
    SELECT id, symbol, side, entry, exit_price, pnl_pct, r_multiple,
           status, opened_at, closed_at, group_msg_id, result_msg_id, leverage
    FROM signals
    WHERE workspace_id=$1 AND status IN {CLOSED} AND NOT excluded
          AND closed_at IS NOT NULL
    ORDER BY closed_at DESC LIMIT $2
    """
    async with pool().acquire() as c:
        return await c.fetch(q, workspace_id, limit)


async def set_digest_hour(workspace_id: int, hour: int | None) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET digest_hour=$2 WHERE id=$1",
                        workspace_id, hour)


async def digest_workspaces() -> list[asyncpg.Record]:
    """Kunlik hisobot yoqilgan, arxivlanmagan workspace'lar.

    Guruh ham, shaxsiy jurnal ham bo'lishi mumkin: guruhda hisobot guruh
    chatiga, shaxsiyda esa egasining shaxsiy chatiga boradi."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT * FROM workspaces WHERE digest_hour IS NOT NULL AND NOT archived "
            "AND (type='personal' OR (type='group' AND group_chat_id IS NOT NULL))")


async def mark_digest_sent(workspace_id: int, day) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET digest_last=$2 WHERE id=$1",
                        workspace_id, day)


async def set_stop(sig_id: int, sl: float) -> None:
    """Ochiq signalning JORIY stopini ko'chiradi. `sl_initial` ATAYLAB
    tegilmaydi — R hisobi asl risk bo'yicha qolishi kerak, aks holda stopni
    ko'chirish statistikani chiroyliroq ko'rsatib yuborardi."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE signals SET sl=$2, rev=rev+1 "
            "WHERE id=$1 AND status IN ('PENDING','ACTIVE')",
            sig_id, _d(sl))


async def set_tps(sig_id: int, tps: list[float]) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE signals SET tps=$2, rev=rev+1 "
            "WHERE id=$1 AND status IN ('PENDING','ACTIVE')",
            sig_id, [_d(t) for t in tps])


async def set_entry(sig_id: int, entry: float) -> None:
    """Hali TEGMAGAN (PENDING) signalning limit narxini o'zgartiradi.
    Faqat PENDING'da ma'noli — ACTIVE bo'lgach entry ALLAQACHON bajarilgan
    hisoblanadi (`process()` uni endi tekshirmaydi)."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE signals SET entry=$2, rev=rev+1 WHERE id=$1 AND status='PENDING'",
            sig_id, _d(entry))


async def dup_open_signals(owner_id: int | None, days: int = 3) -> list:
    """382: takrorlangan ochiq signallar — bir workspace'da bir xil juftlik/yo'nalish/kirish narxi,
    oxirgi `days` kunda. owner_id None — hamma (super-admin)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT s.workspace_id, w.name, s.symbol, s.side, s.entry, "
            "       array_agg(s.id ORDER BY s.id) AS ids "
            "FROM signals s JOIN workspaces w ON w.id=s.workspace_id "
            "WHERE s.status IN ('PENDING','ACTIVE') AND NOT s.excluded "
            "  AND s.created_at > now() - make_interval(days => $2) "
            "  AND ($1::bigint IS NULL OR w.owner_id=$1) "
            "GROUP BY s.workspace_id, w.name, s.symbol, s.side, s.entry HAVING COUNT(*) > 1 "
            "ORDER BY MAX(s.id) DESC LIMIT 20", owner_id, days)


async def set_signal_excluded(sig_id: int, excluded: bool) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE signals SET excluded=$2 WHERE id=$1", sig_id, excluded)


async def find_workspaces_by_name(fragment: str) -> list[asyncpg.Record]:
    """Nomi bo'yicha (katta-kichik harfga qaramasdan) qidirish — bir
    martalik admin tuzatishlarida workspace'ni ANIQ topish uchun (masalan
    guruh nomi qo'lda kiritilganda)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, name FROM workspaces WHERE name ILIKE $1", f"%{fragment}%")


async def reset_workspace_stats(workspace_id: int) -> dict:
    """Workspace'ning BARCHA yopiq (hozircha hisobga olinayotgan) signallarini
    hisobdan chiqaradi (`excluded=TRUE`) — ommaviy statistika (jami, g'alaba,
    foiz yig'indisi) 0'ga tushadi, xuddi `cmd_tuzat`dagi bitta-bitta
    chiqarish bilan BIR XIL natija, faqat bir martada BARCHASI uchun.
    Depozit ham har bir signalning haqiqiy hissasi bo'yicha TESKARI
    tuzatiladi — natijada depozit hech qanday signal yopilmagandagi
    boshlang'ich holatiga qaytadi. HECH NARSA O'CHIRILMAYDI — `excluded`
    faqat bayroq, keyin istalgan payt `/tuzat` bilan qaytarish mumkin."""
    async with pool().acquire() as c:
        async with c.transaction():
            rows = await c.fetch(
                f"SELECT id, pnl_pct, alloc_amount FROM signals "
                f"WHERE workspace_id=$1 AND status IN {CLOSED} AND NOT excluded",
                workspace_id)
            await c.execute(
                f"UPDATE signals SET excluded=TRUE WHERE workspace_id=$1 "
                f"AND status IN {CLOSED} AND NOT excluded", workspace_id)
            total_money = sum(
                (float(r["pnl_pct"]) / 100 * float(r["alloc_amount"]))
                for r in rows if r["pnl_pct"] is not None and r["alloc_amount"] is not None)
            if total_money:
                await c.execute(
                    "UPDATE workspaces SET deposit = deposit - $2 "
                    "WHERE id=$1 AND deposit IS NOT NULL", workspace_id, _d(total_money))
    return {"excluded_count": len(rows), "deposit_delta": -total_money}


async def save_progress(sig_id: int, f: dict) -> bool:
    """Kuzatuv/qo'lda yopish natijasini yozadi. Yozilgan bo'lsa `True`.

    OPTIMISTIK QULF (`rev`). Bu qatorni ikki manba o'zgartiradi: kuzatuv
    sikli (TP/SL tegishi) va ODAM (stop ko'chirish, "✂️ 25%", TP/SL
    kiritish). Kuzatuv qatorni o'qib, birjaga chiqib, KEYIN yozadi —
    shu oraliqda odam biror amal qilsa, eski nusxa uning ustidan yozilib,
    amal IZSIZ yo'qolardi (foydalanuvchi buni "25% cut umuman ishlamagan"
    va "stop breakeven'ga ko'chmadi" deb ko'rgan).

    Endi yozuv faqat `rev` o'zgarmagan bo'lsagina o'tadi. O'tmasa —
    `last_checked_ms` HAM yangilanmaydi, ya'ni o'sha shamlar keyingi
    siklda YANGI holat bilan qaytadan ko'riladi va hech narsa yo'qolmaydi.
    """
    q = """
    UPDATE signals SET
        sl=$2, tp_hit=$3, filled_pct=$4, realized_pct=$5, status=$6,
        opened_at=COALESCE(opened_at,$7), closed_at=$8, exit_price=$9,
        pnl_pct=$10, r_multiple=$11, last_checked_ms=$12, ambiguous=$13,
        rev = rev + 1
    WHERE id=$1 AND ($14::int IS NULL OR rev = $14)
    """
    avg = f.get("avg")
    async with pool().acquire() as c:
        async with c.transaction():
            res = await c.execute(
                q, sig_id, _d(f["sl"]), f["tp_hit"], _d(f["filled_pct"]), _d(f["realized_pct"]),
                f["status"], f.get("opened_at"), f.get("closed_at"), _d(f.get("exit_price")),
                _d(f.get("pnl_pct")), _d(f.get("r_multiple")), f["last_checked_ms"],
                f["ambiguous"], f.get("rev_prev"),
            )
            ok = not res.endswith(" 0")
            # Qo'shimcha limitlar (190) — faqat asosiy yozuv o'tgan bo'lsa,
            # aks holda keyingi sikl ularni qaytadan ko'radi.
            if ok and avg:
                await c.execute(
                    "UPDATE signals SET entry=$2, units=$3, units_first=COALESCE(units_first,$4), "
                    "entry_first=COALESCE(entry_first,$5), "
                    "alloc_amount=CASE WHEN alloc_amount IS NULL THEN NULL "
                    "ELSE alloc_amount + $6 END WHERE id=$1",
                    sig_id, _d(avg["entry"]), _d(avg["units"]), _d(avg["units_first"]),
                    _d(avg["entry_first"]), _d(avg["alloc_delta"]))
                await c.execute(
                    "UPDATE signal_adds SET status='FILLED', filled_at=now() "
                    "WHERE id = ANY($1::int[]) AND status='PENDING'", avg["filled_ids"])
            if ok and f.get("cancel_adds"):
                await c.execute(
                    "UPDATE signal_adds SET status='CANCELLED' "
                    "WHERE signal_id=$1 AND status='PENDING'", sig_id)
    if not ok:
        # Bu holat jimgina o'tib ketmasligi kerak — aks holda kelajakda
        # yana "amalim yo'qoldi" degan shikoyat kelsa sababini topib bo'lmaydi.
        log.info("Signal #%s: qator kuzatuv ishlayotganda o'zgargan (rev=%s) — "
                 "kuzatuv yozuvi O'TKAZIB YUBORILDI, keyingi siklda qayta ko'riladi",
                 sig_id, f.get("rev_prev"))
    return ok


async def set_milestone(sig_id: int, milestone: int) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE signals SET milestone_pct=$2 WHERE id=$1", sig_id, milestone)


async def cancel_signal(sig_id: int, status: str = "CANCELLED") -> bool:
    async with pool().acquire() as c:
        r = await c.execute(
            "UPDATE signals SET status=$2, closed_at=now(), rev=rev+1 "
            "WHERE id=$1 AND status IN ('PENDING','ACTIVE')",
            sig_id, status,
        )
    return r.endswith("1")


CLOSED = "('TP','SL','BREAKEVEN')"


# 227: statistika turi — "spot" (standart), "fut" yoki "all". Har bir
# so'rov (asyncio task) o'z qiymatiga ega: bot futures statistikasini
# `with stats_kind("fut"):` ichida quradi, boshqa so'rovlarga tegmaydi.
STATS_KIND = contextvars.ContextVar("stats_kind", default="spot")


class stats_kind:
    def __init__(self, kind: str):
        self.kind = kind

    def __enter__(self):
        self.tok = STATS_KIND.set(self.kind)

    def __exit__(self, *a):
        STATS_KIND.reset(self.tok)


def _kind_where() -> str:
    k = STATS_KIND.get()
    if k == "spot":
        return " AND COALESCE(leverage, 1) = 1"
    if k == "fut":
        return " AND COALESCE(leverage, 1) > 1"
    return ""


async def period_stats(workspace_id: int, since=None, until=None) -> asyncpg.Record:
    q = f"""
    SELECT
        COUNT(*)                                            AS total,
        COUNT(*) FILTER (WHERE pnl_pct > 0)                  AS wins,
        COUNT(*) FILTER (WHERE pnl_pct < 0)                  AS losses,
        COUNT(*) FILTER (WHERE pnl_pct = 0)                  AS be,
        COALESCE(SUM(pnl_pct * COALESCE(leverage, 1)), 0)                            AS sum_pct,
        COALESCE(AVG(pnl_pct * COALESCE(leverage, 1)) FILTER (WHERE pnl_pct > 0), 0) AS avg_win,
        COALESCE(AVG(pnl_pct * COALESCE(leverage, 1)) FILTER (WHERE pnl_pct < 0), 0) AS avg_loss,
        COALESCE(AVG(r_multiple), 0)                         AS avg_r,
        COALESCE(SUM(r_multiple), 0)                         AS sum_r,
        COUNT(*) FILTER (WHERE liquidated)                   AS liqs,
        SUM(pnl_pct * COALESCE(leverage, 1) / 100 * alloc_amount) FILTER (WHERE alloc_amount IS NOT NULL)
                                                              AS real_pnl_money
    FROM signals
    WHERE workspace_id = $1 AND status IN {CLOSED} AND NOT excluded{_kind_where()}
      AND ($2::timestamptz IS NULL OR closed_at >= $2)
      AND ($3::timestamptz IS NULL OR closed_at <  $3)
    """
    async with pool().acquire() as c:
        return await c.fetchrow(q, workspace_id, since, until)


async def monthly_breakdown(workspace_id: int, limit: int = 12) -> list[asyncpg.Record]:
    q = f"""
    SELECT date_trunc('month', closed_at AT TIME ZONE '{config.TZ}') AS month,
           COUNT(*) AS total,
           COUNT(*) FILTER (WHERE pnl_pct > 0) AS wins,
           ROUND(COALESCE(SUM(pnl_pct * COALESCE(leverage, 1)),0), 2) AS sum_pct,
           ROUND(COALESCE(AVG(r_multiple),0), 2) AS avg_r
    FROM signals WHERE workspace_id=$1 AND status IN {CLOSED} AND NOT excluded{_kind_where()}
    GROUP BY 1 ORDER BY 1 DESC LIMIT $2
    """
    async with pool().acquire() as c:
        return await c.fetch(q, workspace_id, limit)


async def report_positions(workspace_id: int) -> list[asyncpg.Record]:
    """PDF hisobotdagi "Barcha pozitsiyalar" (192): yopilgan va hali ochiq
    (kutilayotgan limit ham) savdolar, ochilish vaqti bo'yicha. Bekor
    qilingan/muddati o'tganlar pozitsiya emas — kirmaydi; admin hisobdan
    chiqarganlari (`excluded`) ham kirmaydi (statistika bilan bir xil)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, symbol, side, entry, entry_first, exit_price, sl, tps, tp_hit, "
            "status, created_at, opened_at, closed_at, pnl_pct * COALESCE(leverage, 1) AS pnl_pct, r_multiple, alloc_amount, leverage "
            f"FROM signals WHERE workspace_id=$1 AND NOT excluded{_kind_where()} "
            "AND status IN ('TP','SL','BREAKEVEN','ACTIVE','PENDING') "
            "ORDER BY COALESCE(opened_at, created_at), id", workspace_id)


async def equity_series(workspace_id: int, since=None, until=None) -> list[asyncpg.Record]:
    """since/until berilmasa — butun davr (equity_chart() shunday chaqiradi,
    grafik har doim to'liq tarixni ko'rsatadi). summary() esa davrga mos
    kesib beradi — shu tufayli Kompaund ham tanlangan davrga mos keladi.
    alloc_amount ham qaytariladi — real (pul bilan tortilgan) kompaund uchun."""
    q = f"""
    SELECT closed_at, pnl_pct * COALESCE(leverage, 1) AS pnl_pct, alloc_amount FROM signals
    WHERE workspace_id=$1 AND status IN {CLOSED} AND NOT excluded{_kind_where()}
      AND ($2::timestamptz IS NULL OR closed_at >= $2)
      AND ($3::timestamptz IS NULL OR closed_at <  $3)
    ORDER BY closed_at
    """
    async with pool().acquire() as c:
        return await c.fetch(q, workspace_id, since, until)


async def top_symbols(workspace_id: int, since=None, until=None,
                       limit: int | None = None) -> list[asyncpg.Record]:
    """Juftlik bo'yicha yopilgan (TP/SL/BREAKEVEN) signallar kesimi.
    since/until berilsa — faqat shu oraliqda YOPILGAN signallar (closed_at bo'yicha).
    Hali ochiq (PENDING/ACTIVE) signal hech qaysi oraliqqa tushmaydi — u yopilgan
    paytidagi oyga avtomatik o'tadi."""
    where = f"workspace_id = $1 AND status IN {CLOSED} AND NOT excluded{_kind_where()}"
    params = [workspace_id]
    if since is not None:
        params.append(since)
        where += f" AND closed_at >= ${len(params)}"
    if until is not None:
        params.append(until)
        where += f" AND closed_at < ${len(params)}"
    limit_sql = ""
    if limit:
        params.append(limit)
        limit_sql = f"LIMIT ${len(params)}"
    q = f"""
    SELECT symbol, COUNT(*) AS closed,
           COUNT(*) FILTER (WHERE pnl_pct > 0) AS wins,
           ROUND(COALESCE(SUM(pnl_pct * COALESCE(leverage, 1)),0), 2) AS sum_pct
    FROM signals WHERE {where}
    GROUP BY symbol ORDER BY sum_pct DESC {limit_sql}
    """
    async with pool().acquire() as c:
        return await c.fetch(q, *params)


async def top_workspaces(since, until, limit: int = 10,
                         futures: bool = False) -> list[asyncpg.Record]:
    """/top reytingi uchun — faqat public=TRUE guruh workspace'lari, shu davrda
    yopilgan signallar bo'yicha. Shaxsiy workspace'lar reytingga kirmaydi."""
    q = f"""
    SELECT w.id, w.name, w.username, w.pm_bot, COUNT(*) AS total,
           COUNT(*) FILTER (WHERE s.pnl_pct > 0) AS wins,
           COALESCE(SUM(s.pnl_pct * COALESCE(s.leverage, 1)), 0) AS sum_pct
    FROM signals s
    JOIN workspaces w ON w.id = s.workspace_id
    WHERE w.type = 'group' AND w.public = TRUE AND w.public_approved = TRUE
      AND NOT w.archived AND {_top_gate('w')}
      AND s.status IN {CLOSED} AND NOT s.excluded
      AND (COALESCE(s.leverage, 1) > 1) = $4
      AND s.closed_at >= $1 AND s.closed_at < $2
    GROUP BY w.id, w.name, w.username, w.pm_bot
    ORDER BY sum_pct DESC
    LIMIT $3
    """
    async with pool().acquire() as c:
        return await c.fetch(q, since, until, limit, futures)


async def open_signals_summary(workspace_id: int) -> dict[str, dict]:
    """Har bir juftlik bo'yicha ochiq signallar: 'pending' (hali entry/limitga
    bormagan, kutilmoqda) soni va 'active' (allaqachon ochilgan, ishlayotgan)
    ro'yxati — side/entry/market bilan, chaqiruvchi shundan joriy (live) foizni
    hisoblay olishi uchun."""
    async with pool().acquire() as c:
        rows = await c.fetch(
            "SELECT symbol, status, side, entry, market FROM signals "
            "WHERE workspace_id=$1 AND status IN ('PENDING','ACTIVE') AND NOT excluded",
            workspace_id,
        )
    out: dict[str, dict] = {}
    for r in rows:
        d = out.setdefault(r["symbol"], {"pending": 0, "active": []})
        if r["status"] == "PENDING":
            d["pending"] += 1
        else:
            d["active"].append({"side": r["side"], "entry": float(r["entry"]), "market": r["market"]})
    return out


# ─────────────────────────── News Trade AI ───────────────────────────

async def news_event_exists(external_key: str) -> bool:
    async with pool().acquire() as c:
        return bool(await c.fetchval(
            "SELECT 1 FROM news_events WHERE external_key=$1", external_key))


async def delete_news_event(event_id: int) -> None:
    """Post YUBORILMAGANDA qatorni o'chiradi.

    `news_event_exists()` `posted` ga qaramaydi — qator qolsa xabar
    "ko'rib chiqilgan" hisoblanib, BOSHQA HECH QACHON postlanmasdi."""
    async with pool().acquire() as c:
        await c.execute("DELETE FROM news_events WHERE id=$1", event_id)


async def insert_news_event(*, source: str, external_key: str, symbol: str | None,
                             market: str | None, headline_en: str,
                             translation_uz: str | None, insight_uz: str | None,
                             event_at, posted: bool = True) -> int | None:
    """Yangi hodisani yozadi. `external_key` UNIQUE — bir xil hodisa ikkinchi
    marta topilsa (skaner qayta ishga tushganda) `None` qaytaradi, chaqiruvchi
    buni qayta post qilmaslik belgisi sifatida o'qiydi."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO news_events (source, external_key, symbol, market, "
            "headline_en, translation_uz, insight_uz, event_at, posted) "
            "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) "
            "ON CONFLICT (external_key) DO NOTHING RETURNING id",
            source, external_key, symbol, market, headline_en,
            translation_uz, insight_uz, event_at, posted)


async def set_news_message(event_id: int, message_id: int, caption: str, *,
                            render_tf: str | None = None,
                            render_before_ms: int | None = None,
                            render_label: str | None = None,
                            render_marker_color: str | None = None) -> None:
    """`render_*` faqat grafikli (jonli yangilanadigan) postlar uchun
    to'ldiriladi — `render_tf` bo'sh bo'lsa `news_live_job` bu qatorni
    "aktiv" deb hisoblamaydi (`active_live_events()`ga qarang)."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE news_events SET posted=TRUE, message_id=$2, caption=$3, "
            "render_tf=$4, render_before_ms=$5, render_label=$6, render_marker_color=$7 "
            "WHERE id=$1",
            event_id, message_id, caption, render_tf, render_before_ms,
            render_label, render_marker_color)


async def set_news_profile(event_id: int, vol_bins: list[float], delta_bins: list[float],
                           bin_lo: float, bin_size: float) -> None:
    """Hajm portlashi (surge) uchun HAQIQIY MEXC savdolaridan hisoblangan
    Volume/Volume Delta profilini saqlaydi — BIR MARTA, post vaqtida.
    `news_live_job` buni har jonli tikda O'QIYDI (qayta hisoblamaydi) —
    MEXC tezlik chegarasiga xavf tug'dirmasligi uchun (CLAUDE.md #108)."""
    payload = json.dumps({"vol_bins": vol_bins, "delta_bins": delta_bins,
                          "bin_lo": bin_lo, "bin_size": bin_size})
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE news_events SET profile_data=$2::jsonb WHERE id=$1",
            event_id, payload)


async def active_live_events(cutoff_minutes: float) -> list[asyncpg.Record]:
    """`news_live_job` (bot.py) uchun — hali jonli oynasi (`event_at` +
    `cutoff_minutes`) tugamagan hodisalar. `render_tf IS NOT NULL` —
    faqat grafikli postlar (matn-only'lar `set_news_message`da
    `render_tf=None` bilan yozilgan, ular hech qachon jonli yangilanmaydi).
    Chegaraga +1 daqiqa zaxira qo'shilgan — aynan tugash payti atrofida
    kamida BITTA yakuniy tahrirlash/finalize tiki o'tkazib yuborilmasin."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT * FROM news_events WHERE message_id IS NOT NULL "
            "AND render_tf IS NOT NULL AND caption IS NOT NULL AND outcome_pct IS NULL "
            "AND event_at > now() - (($1 + 1) * interval '1 minute') "
            "ORDER BY event_at",
            cutoff_minutes)


async def finalize_news_outcome(event_id: int, pct: float) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE news_events SET outcome_pct=$2 WHERE id=$1", event_id, _d(pct))


# ─────────────────── Iqtisodiy taqvim (digest/eslatma dedup) ───────────────────

async def econ_sent(kind: str, event_key: str) -> bool:
    async with pool().acquire() as c:
        return bool(await c.fetchval(
            "SELECT 1 FROM econ_calendar_state WHERE kind=$1 AND event_key=$2",
            kind, event_key))


async def econ_mark_sent(kind: str, event_key: str) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO econ_calendar_state (kind, event_key) VALUES ($1,$2) "
            "ON CONFLICT (kind, event_key) DO NOTHING", kind, event_key)


# ───────────────── Til (i18n) ─────────────────

async def get_user_lang(user_id: int) -> str | None:
    """Odamning shaxsiy menyu tili. NULL — hali tanlamagan (chaqiruvchi
    shunda til tanlashni taklif qiladi)."""
    async with pool().acquire() as c:
        return await c.fetchval("SELECT lang FROM users WHERE user_id=$1", user_id)


async def set_user_lang(user_id: int, lang: str) -> None:
    """`users` qatori hali bo'lmasligi mumkin (odam /start bosgan, lekin
    `touch_user` hali ishlamagan holat) — shu sabab UPSERT."""
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO users (user_id, lang) VALUES ($1,$2) "
            "ON CONFLICT (user_id) DO UPDATE SET lang=EXCLUDED.lang",
            user_id, lang)


async def set_workspace_lang(workspace_id: int, lang: str) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE workspaces SET lang=$2 WHERE id=$1",
                        workspace_id, lang)


async def set_personal_workspace_lang(owner_id: int, lang: str) -> None:
    """Shaxsiy jurnalning tilini egasining tiliga tenglashtiradi.

    Shaxsiy jurnalda "guruh" — egasining O'ZI: jurnalga tushadigan signal
    kartalari va natija xabarlari `workspaces.lang` dan o'qiladi, menyu esa
    `users.lang` dan. Ular ajralib qolsa, bitta odam bitta chatda ikki
    tilni ko'rardi. Guruh workspace'lariga TEGILMAYDI — u yerda til
    guruhning umumiy sozlamasi (`/til` guruh ichida)."""
    async with pool().acquire() as c:
        await c.execute(
            "UPDATE workspaces SET lang=$2 WHERE type='personal' AND owner_id=$1",
            owner_id, lang)


# ───────────────── MACD kesishmasi (dedup) ─────────────────

async def claim_macd_alert(symbol: str, timeframe: str, candle_open_ms: int,
                            direction: str) -> bool:
    """Shu (symbol, timeframe, sham) uchun xabar BIRINCHI marta
    yuborilyaptimi — shuni ATOMAR aniqlaydi va darhol "band" qilib qo'yadi.

    `INSERT ... ON CONFLICT DO NOTHING` ataylab: "avval tekshirib, keyin
    yozish" ikki bosqichli bo'lgani uchun ikkita skaner bir vaqtda ishga
    tushsa (masalan deploy paytida eski va yangi jarayon ustma-ust kelsa)
    bir xil xabar IKKI MARTA ketishi mumkin edi. Bu yerda esa qaysi biri
    yozuvni birinchi kiritsa — o'shanda True, ikkinchisida False."""
    async with pool().acquire() as c:
        r = await c.execute(
            "INSERT INTO macd_alerts (symbol, timeframe, candle_open_ms, direction) "
            "VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING",
            symbol, timeframe, candle_open_ms, direction)
    return r.endswith("1")


async def purge_old_macd_alerts(days: int = 30) -> None:
    """Eski dedup yozuvlarini tozalash — jadval cheksiz o'smasligi uchun.
    `volume_snapshots`dagi bilan bir xil yondashuv (alohida job kerak
    emas, skanerning o'zi davriy chaqiradi)."""
    async with pool().acquire() as c:
        await c.execute(
            f"DELETE FROM macd_alerts WHERE posted_at < now() - interval '{int(days)} days'")


# ───────────────── Hajm portlashi (volume surge) ─────────────────

async def insert_volume_snapshots(rows: list[tuple[str, float]]) -> None:
    """`rows`: [(symbol, volume), ...] — bitta chaqiriqda barcha juftliklar.
    Shu yerda ESKI yozuvlar ham tozalanadi (14 kundan katta) — alohida
    tozalash job'i kerak emas, bu funksiya baribir har safar chaqiriladi."""
    if not rows:
        return
    async with pool().acquire() as c:
        async with c.transaction():
            await c.executemany(
                "INSERT INTO volume_snapshots (symbol, volume) VALUES ($1,$2)",
                [(sym, _d(vol)) for sym, vol in rows])
            await c.execute(
                "DELETE FROM volume_snapshots WHERE recorded_at < now() - interval '14 days'")


_volume_compacted = False


async def compact_volume_snapshots(exclude_hours: float) -> int:
    """`volume_snapshots` ixchamlash (195). Suratlar har 15 daqiqada BARCHA
    juftliklar (~2500) uchun yoziladi — 14 kunda ~3.4 mln qator va jadval
    Postgres xotirasining asosiy qismini egallardi. Bazaviy o'rtacha faqat
    `exclude_hours`dan ESKI yozuvlardan olinadi va u yerda 15 daqiqalik
    aniqlik kerak emas: soatiga BITTA (birinchi) yozuv qoldiriladi —
    o'rtacha amalda o'zgarmaydi, jadval ~4 barobar kichrayadi.

    Jarayon boshida bir marta butun tarix (va keyin VACUUM + vaqt indeksi),
    keyin har safar faqat yangi eskirgan 3 soatlik oyna. Qaytaradi:
    o'chirilgan qatorlar soni."""
    global _volume_compacted
    full = not _volume_compacted
    upto = 15 * 24 if full else exclude_hours + 3
    async with pool().acquire() as c:
        r = await c.execute(
            """DELETE FROM volume_snapshots WHERE ctid IN (
                   SELECT ctid FROM (
                       SELECT ctid, row_number() OVER (
                           PARTITION BY symbol, date_trunc('hour', recorded_at)
                           ORDER BY recorded_at) AS rn
                       FROM volume_snapshots
                       WHERE recorded_at <  now() - make_interval(secs => $1)
                         AND recorded_at >= now() - make_interval(secs => $2)
                   ) t WHERE rn > 1)""",
            float(exclude_hours) * 3600, float(upto) * 3600)
        n = int(r.split()[-1])
        if full:
            # Katta o'chirishdan keyin joy qayta ishlatilsin; vaqt indeksi
            # "oxirgi surat" so'rovini butun jadvalni o'qishdan qutqaradi.
            # MIGRATE'da emas: web ham MIGRATE'ni ishlatadi — katta jadvalda
            # ikki jarayon bir vaqtda indeks qurmasin.
            # Ko'p o'chirilgan bo'lsa (birinchi marta — millionlab qator)
            # VACUUM FULL: fayl haqiqatan kichrayadi (oddiy VACUUM faqat
            # joyni qayta ishlatishga beradi). Faqat shu jadvalni bir necha
            # soniya qulflaydi; keyingi deploylarda o'chiriladigan narsa oz —
            # oddiy ANALYZE yetadi.
            await c.execute("VACUUM (FULL, ANALYZE) volume_snapshots" if n > 100_000
                            else "ANALYZE volume_snapshots")
            await c.execute("CREATE INDEX IF NOT EXISTS idx_volume_snapshots_time "
                            "ON volume_snapshots(recorded_at)")
            _volume_compacted = True
    return n


async def housekeeping(drop_volume: bool = False) -> int:
    """Kunlik tozalash (195), bot jarayonidan chaqiriladi.
    - `drop_volume` (199): hajm portlashi o'chiq — `volume_snapshots` kerak
      emas, bo'shatiladi (qayta yoqilsa 1–2 kunda o'zi qayta yig'iladi).
    - `news_events.profile_data` (hajm profili, katta JSON) faqat jonli oyna
      (~20 daqiqa) va shu vaqtdagi kit xabari uchun kerak — 3 kundan eski
      qatorlarda bo'shatiladi (xabarning o'zi, natija va dedup qoladi).
    - `news_events(event_at)` indeksi: `news_live_job` har 4 soniyada
      so'nggi hodisalarni so'raydi — indekssiz butun jadval o'qilardi.
    Qaytaradi: bo'shatilgan profillar soni."""
    async with pool().acquire() as c:
        await c.execute("CREATE INDEX IF NOT EXISTS idx_news_events_event_at "
                        "ON news_events(event_at)")
        r = await c.execute(
            "UPDATE news_events SET profile_data=NULL "
            "WHERE profile_data IS NOT NULL AND event_at < now() - interval '3 days'")
        # 307: Mini App amallari navbati — bajarilganlari 14 kundan keyin kerak emas
        # (har bosish bitta qator; jadval cheksiz o'sardi).
        await c.execute("DELETE FROM app_actions WHERE status <> 'new' "
                        "AND created_at < now() - interval '14 days'")
        # 441: o'sib boradigan yordamchi jadvallar — eski qatorlar (ilgari share_images har rasm yozilganda tozalanardi)
        out = []
        for name, sql in (
            ("share_images", "DELETE FROM share_images WHERE at < now() - interval '30 days'"),
            ("news_share", "DELETE FROM news_share WHERE at < now() - interval '60 days'"),
            ("chart_share", "DELETE FROM chart_share WHERE (kind='ch' AND at < now() - interval '90 days') "
                            "OR (kind='tpl' AND at < now() - interval '365 days') OR (kind='sig' AND at < now() - interval '180 days')"),
            ("price_alerts", "DELETE FROM price_alerts WHERE fired_at < now() - interval '7 days'"),
            ("cex_orders", "DELETE FROM cex_orders WHERE at < now() - interval '180 days'"),
            ("user_chart", "DELETE FROM user_chart WHERE v IS NULL AND at < (extract(epoch from now()) * 1000)::bigint - 2592000000::bigint"),
        ):
            try:
                n = int((await c.execute(sql)).split()[-1])
                if n:
                    out.append(f"{name}={n}")
            except Exception:
                log.warning("Tozalash xato (%s)", name, exc_info=True)
        if out:
            log.info("Kunlik tozalash: %s", " ".join(out))
        if drop_volume and await c.fetchval("SELECT EXISTS (SELECT 1 FROM volume_snapshots)"):
            await c.execute("TRUNCATE volume_snapshots")
            log.info("Hajm portlashi o'chiq — volume_snapshots bo'shatildi")
    return int(r.split()[-1])


async def volume_surge_candidates(multiplier: float, exclude_hours: float,
                                   min_snapshots: int = 3,
                                   min_volume_usd: float = 0,
                                   latest_hours: float = 2) -> list[asyncpg.Record]:
    """Oxirgi hajm o'zining (`exclude_hours`dan OLDINGI) o'rtacha hajmidan
    kamida `multiplier` marta katta bo'lgan juftliklar. `min_snapshots` —
    ishonchli o'rtacha uchun tarixda kamida shuncha eski yozuv bo'lishi
    kerak (aks holda bot yangi ishga tushgan bo'lishi mumkin, hali baza
    yig'ilmagan — bunday holatda hech narsa qaytmaydi, xato ham emas).
    `min_volume_usd` — oxirgi 24 soatlik hajm (USDT) shundan KICHIK
    juftliklar butunlay chetlab o'tiladi (foydalanuvchi: "kapitallashuvi
    juda past" tangalarni chiqarib tashlash uchun — nisbiy % o'sish
    qancha katta bo'lmasin, mutlaq hajm past bo'lsa baribir e'tiborga
    olinmaydi)."""
    # 195: ilgari har 5 daqiqada BUTUN jadval (millionlab qator) saralanardi.
    # Endi "oxirgi surat" faqat so'nggi `latest_hours` ichidan (vaqt
    # indeksi), bazaviy o'rtacha esa faqat hajm chegarasidan o'tgan
    # juftliklar uchun (symbol+vaqt indeksi) hisoblanadi — natija bir xil.
    # `latest_hours` ichida surat bo'lmasa (skaner to'xtab qolgan) eskirgan
    # hajm bilan "portlash" e'lon qilinmaydi.
    q = """
    WITH latest AS (
        SELECT DISTINCT ON (symbol) symbol, volume AS latest_volume
        FROM volume_snapshots
        WHERE recorded_at > now() - make_interval(secs => $5)
        ORDER BY symbol, recorded_at DESC
    ),
    big AS (
        SELECT symbol, latest_volume FROM latest WHERE latest_volume >= $4
    ),
    baseline AS (
        SELECT v.symbol, AVG(v.volume) AS avg_volume, COUNT(*) AS n
        FROM volume_snapshots v JOIN big USING (symbol)
        WHERE v.recorded_at < now() - make_interval(secs => $1)
        GROUP BY v.symbol
    )
    SELECT l.symbol, l.latest_volume, b.avg_volume
    FROM big l JOIN baseline b ON b.symbol = l.symbol
    WHERE b.n >= $2 AND b.avg_volume > 0 AND l.latest_volume > b.avg_volume * $3
    ORDER BY (l.latest_volume / b.avg_volume) DESC
    """
    async with pool().acquire() as c:
        return await c.fetch(q, float(exclude_hours) * 3600, min_snapshots, multiplier,
                             _d(min_volume_usd), float(latest_hours) * 3600)


async def latest_volume_snapshot(symbol: str) -> float | None:
    """`whale_scan_job` (bot.py) uchun — bitta juftlikning eng so'nggi
    yozilgan 24 soatlik (USDT) hajmi. Yozuv yo'q bo'lsa `None`."""
    async with pool().acquire() as c:
        v = await c.fetchval(
            "SELECT volume FROM volume_snapshots WHERE symbol=$1 "
            "ORDER BY recorded_at DESC LIMIT 1", symbol)
        return float(v) if v is not None else None


# ───────────────── Global sozlamalar (kalit-qiymat) ─────────────────

async def get_setting(key: str) -> str | None:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT value FROM bot_settings WHERE key=$1", key)


async def setting_users(prefix: str) -> list[int]:
    """352: `<prefix><uid>` ko'rinishidagi sozlamalar egalari (masalan `dfw:` — Dip Funded kuzatuvi)."""
    async with pool().acquire() as c:
        rows = await c.fetch("SELECT key FROM bot_settings WHERE key LIKE $1 AND value IS NOT NULL", prefix + "%")
    out = []
    for r in rows:
        try:
            out.append(int(r["key"][len(prefix):]))
        except ValueError:
            pass
    return out


async def set_setting(key: str, value: str | None) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO bot_settings (key, value) VALUES ($1,$2) "
            "ON CONFLICT (key) DO UPDATE SET value=$2", key, value)


async def setting_claim(key: str) -> bool:
    """728: bir martalik belgi — birinchi yozgan True oladi (ikki jarayon bir vaqtda ishlasa ham)."""
    async with pool().acquire() as c:
        return bool(await c.fetchval("INSERT INTO bot_settings (key, value) VALUES ($1, '1') ON CONFLICT (key) DO NOTHING RETURNING 1", key))


# ─────────────── 731: ilovalardagi ommaviy xabarlar ───────────────

async def app_msg_add(key: str, tx: dict, until, btn: dict | None = None, url: str = "", img: str = "", img_b: bytes | None = None) -> None:
    """Bir `key` — bitta xabar (qayta chaqirilsa o'zgarmaydi)."""
    async with pool().acquire() as c:
        await c.execute("INSERT INTO app_msgs (key, tx, btn, url, img, img_b, until) VALUES ($1,$2,$3,$4,$5,$6,$7) ON CONFLICT (key) DO NOTHING",
                        key, json.dumps(tx, ensure_ascii=False), json.dumps(btn or {}, ensure_ascii=False), url, img, img_b, until)


async def app_msg_next(uid: int):
    """Odam hali yopmagan, muddati o'tmagan eng eski xabar."""
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT id, tx, btn, url, img, img_b IS NOT NULL AS pic FROM app_msgs m WHERE until > now() AND NOT EXISTS "
                                "(SELECT 1 FROM app_msg_seen s WHERE s.user_id=$1 AND s.msg_id=m.id) ORDER BY id LIMIT 1", uid)


async def app_msg_seen(uid: int, mid: int) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO app_msg_seen (user_id, msg_id) SELECT $1, id FROM app_msgs WHERE id=$2 ON CONFLICT DO NOTHING", uid, mid)


async def app_msg_img(mid: int):
    async with pool().acquire() as c:
        return await c.fetchval("SELECT img_b FROM app_msgs WHERE id=$1", mid)


# ─────────────── MarketTwits qo'shimcha #hashtag ro'yxati ───────────────

async def list_market_hashtags() -> list[str]:
    async with pool().acquire() as c:
        rows = await c.fetch("SELECT hashtag FROM market_hashtags ORDER BY hashtag")
        return [r["hashtag"] for r in rows]


async def add_market_hashtag(tag: str) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO market_hashtags (hashtag) VALUES ($1) "
            "ON CONFLICT (hashtag) DO NOTHING", tag)


async def remove_market_hashtag(tag: str) -> None:
    async with pool().acquire() as c:
        await c.execute("DELETE FROM market_hashtags WHERE hashtag=$1", tag)


# ─────────────── Mini App amallari (238) ───────────────

async def app_action_add(uid: int, sig_id: int, action: str, arg: float | None,
                         args: str | None = None) -> int:
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO app_actions (uid, sig_id, action, arg, args) VALUES ($1,$2,$3,$4,$5) "
            "RETURNING id", uid, sig_id, action, _d(arg) if arg is not None else None, args)


async def app_action_take(limit: int = 5) -> list[asyncpg.Record]:
    """Yangi amallarni oladi va 'work' deb belgilaydi. 2 daqiqadan eski
    yangilari bajarilmaydi ('stale') — odam allaqachon kutishdan voz kechgan."""
    async with pool().acquire() as c:
        await c.execute("UPDATE app_actions SET status='stale' WHERE status='new' "
                        "AND created_at < now() - interval '2 minutes'")
        return await c.fetch(
            "UPDATE app_actions SET status='work' WHERE id IN ("
            " SELECT id FROM app_actions WHERE status='new' ORDER BY id LIMIT $1"
            " FOR UPDATE SKIP LOCKED) RETURNING *", limit)


async def app_action_done(aid: int, ok: bool, result: str) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE app_actions SET status=$2, result=$3 WHERE id=$1",
                        aid, "ok" if ok else "fail", result)


async def app_action_get(aid: int) -> asyncpg.Record | None:
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM app_actions WHERE id=$1", aid)


async def user_manage_workspaces(uid: int) -> list[asyncpg.Record]:
    """Odam egasi bo'lgan shaxsiy jurnal + guruh/kanallar (arxivsiz)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT * FROM workspaces WHERE owner_id=$1 AND NOT archived "
            "ORDER BY (type='personal') DESC, is_channel, id", uid)


# ─────────────── 324: birja API kalitlari ───────────────
async def cex_put(uid: int, ex: str, key_enc: str, secret_enc: str,
                  pass_enc: str | None, key_mask: str) -> None:
    async with pool().acquire() as c:
        await c.execute(
            "INSERT INTO cex_keys (user_id, exchange, key_enc, secret_enc, pass_enc, key_mask) "
            "VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (user_id, exchange) DO UPDATE SET "
            "key_enc=EXCLUDED.key_enc, secret_enc=EXCLUDED.secret_enc, pass_enc=EXCLUDED.pass_enc, "
            "key_mask=EXCLUDED.key_mask, created_at=now()",
            uid, ex, key_enc, secret_enc, pass_enc, key_mask)


async def cex_list(uid: int):
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM cex_keys WHERE user_id=$1 ORDER BY created_at", uid)


async def cex_del(uid: int, ex: str) -> bool:
    async with pool().acquire() as c:
        r = await c.execute("DELETE FROM cex_keys WHERE user_id=$1 AND exchange=$2", uid, ex)
        await c.execute("DELETE FROM cex_hist WHERE user_id=$1 AND exchange=$2", uid, ex)
        await c.execute("DELETE FROM cex_hist_tr WHERE user_id=$1 AND exchange=$2", uid, ex)
        await c.execute("DELETE FROM cex_sync WHERE user_id=$1 AND exchange=$2", uid, ex)
    return r.endswith(" 1")


async def cex_all():
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM cex_keys ORDER BY user_id")


async def cex_hist_add(uid: int, ex: str, at, total: float, spot, fut) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO cex_hist (user_id, exchange, at, total, spot, fut) "
                        "VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING",
                        uid, ex, at, total, spot, fut)


async def cex_hist_add_many(uid: int, ex: str, rows: list) -> int:
    """rows: [(at, total, spot, fut)] — mavjud vaqtlar o'tkazib yuboriladi."""
    if not rows:
        return 0
    async with pool().acquire() as c:
        await c.executemany("INSERT INTO cex_hist (user_id, exchange, at, total, spot, fut) "
                            "VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING",
                            [(uid, ex, *r) for r in rows])
    return len(rows)


async def cex_hist_first_at(uid: int, ex: str):
    async with pool().acquire() as c:
        return await c.fetchval("SELECT min(at) FROM cex_hist WHERE user_id=$1 AND exchange=$2", uid, ex)


async def cex_hist_last_at(uid: int, ex: str):
    async with pool().acquire() as c:
        return await c.fetchval("SELECT max(at) FROM cex_hist WHERE user_id=$1 AND exchange=$2", uid, ex)


async def cex_hist_rows(uid: int, since, ex: str | None = None):
    """`since`dan keyingi qatorlar + har hisobning `since`dan oldingi OXIRGI qatori
    (grafik boshida qiymat bo'lishi uchun)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT exchange, at, total FROM cex_hist WHERE user_id=$1 AND ($3::text IS NULL OR exchange=$3) "
            "AND exchange IN (SELECT exchange FROM cex_keys WHERE user_id=$1) AND at >= $2 "
            "UNION ALL "
            "(SELECT DISTINCT ON (exchange) exchange, at, total FROM cex_hist WHERE user_id=$1 "
            "AND ($3::text IS NULL OR exchange=$3) AND exchange IN (SELECT exchange FROM cex_keys WHERE user_id=$1) "
            "AND at < $2 ORDER BY exchange, at DESC)",
            uid, since, ex)


async def cex_order_log(uid: int, ex: str, op: str, args: dict, ok: bool, result) -> None:
    import json as _json
    async with pool().acquire() as c:
        await c.execute("INSERT INTO cex_orders (user_id, exchange, op, args, ok, result) "
                        "VALUES ($1,$2,$3,$4::jsonb,$5,$6::jsonb)",
                        uid, ex, op, _json.dumps(args)[:4000], ok, _json.dumps(result, default=str)[:4000])


# ─────────────── 334: birja savdo tarixi ───────────────
async def cex_sync_get(uid: int, ex: str) -> dict:
    import json as _json
    async with pool().acquire() as c:
        v = await c.fetchval("SELECT state FROM cex_sync WHERE user_id=$1 AND exchange=$2", uid, ex)
    if v is None:
        return {}
    return _json.loads(v) if isinstance(v, str) else dict(v)


async def cex_sync_put(uid: int, ex: str, state: dict) -> None:
    import json as _json
    async with pool().acquire() as c:
        await c.execute("INSERT INTO cex_sync (user_id, exchange, state, at) VALUES ($1,$2,$3::jsonb,now()) "
                        "ON CONFLICT (user_id, exchange) DO UPDATE SET state=EXCLUDED.state, at=now()",
                        uid, ex, _json.dumps(state))


async def cex_tr_add(uid: int, ex: str, rows: list) -> int:
    """rows: dict(key, kind, typ, sym, t(datetime), amt, qty, quote, fee, fee_a, ref)."""
    if not rows:
        return 0
    async with pool().acquire() as c:
        await c.executemany(
            "INSERT INTO cex_hist_tr (user_id, exchange, key, kind, typ, sym, t, amt, qty, quote, fee, fee_a, ref) "
            "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) ON CONFLICT DO NOTHING",
            [(uid, ex, r["key"], r["kind"], r.get("typ"), r.get("sym"), r["t"], r.get("amt"), r.get("qty"),
              r.get("quote"), r.get("fee"), r.get("fee_a"), r.get("ref")) for r in rows])
    return len(rows)


async def cex_tr_rows(uid: int, ex: str, since=None):
    async with pool().acquire() as c:
        return await c.fetch("SELECT kind, typ, sym, t, amt, qty, quote, fee, fee_a, ref FROM cex_hist_tr "
                             "WHERE user_id=$1 AND exchange=$2 AND ($3::timestamptz IS NULL OR t >= $3) ORDER BY t",
                             uid, ex, since)


async def signals_recent(uids: list) -> list:
    """715: shu odamlar jurnal/guruhlarida oxirgi 10 daqiqada kirgan, TP'ga tekkan yoki yopilgan signallar."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT s.id, w.owner_id, w.name, s.symbol, s.status, s.exit_price, s.sl, s.tps, s.liquidated, "
            "s.pnl_pct * COALESCE(s.leverage, 1) AS pnl, s.closed_at > now() - interval '10 minutes' AS closed, "
            "s.opened_at > now() - interval '10 minutes' AND s.opened_at > s.created_at + interval '2 seconds' AS opened, "
            "(SELECT count(*) FROM signal_fills f WHERE f.signal_id = s.id AND f.kind = 'tp') AS tp_fills "
            "FROM signals s JOIN workspaces w ON w.id = s.workspace_id WHERE w.owner_id = ANY($1::bigint[]) AND NOT s.backfill "
            "AND s.status <> 'CANCELLED' AND (s.closed_at > now() - interval '10 minutes' OR s.opened_at > now() - interval '10 minutes' "
            "OR s.status = 'ACTIVE' AND EXISTS (SELECT 1 FROM signal_fills f WHERE f.signal_id = s.id AND f.at > now() - interval '10 minutes'))", uids)


async def paper_users(uids: list) -> list:
    async with pool().acquire() as c:
        return [r["user_id"] for r in await c.fetch("SELECT user_id FROM paper_pos WHERE user_id = ANY($1::bigint[]) UNION "
                                                    "SELECT user_id FROM paper_ord WHERE user_id = ANY($1::bigint[])", uids)]


async def recap_signals(ws_id: int, since, until) -> list:
    """708/712: bitta jurnal/guruh/kanalda shu oraliqda yopilgan savdolar (foiz leveraj bilan)."""
    async with pool().acquire() as c:
        return await c.fetch(f"SELECT symbol, closed_at, pnl_pct * COALESCE(leverage, 1) AS pnl, r_multiple FROM signals "
                             f"WHERE workspace_id=$1 AND status IN {CLOSED} AND NOT excluded AND pnl_pct IS NOT NULL "
                             "AND closed_at >= $2 AND closed_at < $3 ORDER BY closed_at", ws_id, since, until)


async def recap_paper(uid: int, since, until) -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT sym, at, pnl FROM paper_hist WHERE user_id=$1 AND at >= $2 AND at < $3 ORDER BY at", uid, since, until)


async def cex_tr_spot_syms(uid: int, ex: str) -> list:
    async with pool().acquire() as c:
        return [r["sym"] for r in await c.fetch(
            "SELECT DISTINCT sym FROM cex_hist_tr WHERE user_id=$1 AND exchange=$2 AND kind='spot'", uid, ex)]


# ─────────────────────────── 418: narx alertlari ───────────────────────────

ALERT_MAX = 50


async def alert_list(uid: int, sym: str | None = None) -> list:
    """Faol alertlar + so'nggi 24 soatda ishlaganlar (grafikda ✓ bilan ko'rinadi)."""
    async with pool().acquire() as c:
        return await c.fetch(
            "SELECT id, sym, mkt, price, ref, note, at, fired_at FROM price_alerts WHERE user_id=$1 "
            "AND ($2::text IS NULL OR sym=$2) AND (fired_at IS NULL OR fired_at > now() - interval '1 day') "
            "ORDER BY id", uid, sym)


async def alert_add(uid: int, sym: str, mkt: str, price: float, ref: float | None, note: str | None,
                    limit: int = ALERT_MAX) -> int | None:
    async with pool().acquire() as c:
        n = await c.fetchval("SELECT count(*) FROM price_alerts WHERE user_id=$1 AND fired_at IS NULL", uid)
        if n >= limit:
            return None
        return await c.fetchval(
            "INSERT INTO price_alerts (user_id, sym, mkt, price, ref, note) VALUES ($1,$2,$3,$4,$5,$6) RETURNING id",
            uid, sym, mkt, price, ref, note)


async def alert_move(uid: int, aid: int, price: float, ref: float | None) -> bool:
    """Surilgan alert qaytadan faol bo'ladi (ishlagan bo'lsa ham)."""
    async with pool().acquire() as c:
        r = await c.execute("UPDATE price_alerts SET price=$3, ref=$4, fired_at=NULL WHERE id=$2 AND user_id=$1",
                            uid, aid, price, ref)
    return r.endswith(" 1")


async def alert_del(uid: int, aid: int) -> bool:
    async with pool().acquire() as c:
        r = await c.execute("DELETE FROM price_alerts WHERE id=$2 AND user_id=$1", uid, aid)
    return r.endswith(" 1")


async def alerts_live() -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT id, user_id, sym, mkt, price, ref, note FROM price_alerts WHERE fired_at IS NULL")


async def alert_set_ref(aid: int, ref: float) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE price_alerts SET ref=$2 WHERE id=$1 AND fired_at IS NULL", aid, ref)


async def alert_fire(aid: int) -> bool:
    """Bir marta: faqat hali ishlamagan bo'lsa True (ikki jarayon bir vaqtda yubormasin)."""
    async with pool().acquire() as c:
        r = await c.execute("UPDATE price_alerts SET fired_at=now() WHERE id=$1 AND fired_at IS NULL", aid)
    return r.endswith(" 1")


# ─────────────────────────── 420: grafik sozlamalari sinxroni ───────────────────────────

CHART_MAX_KEYS = 300


async def chart_all(uid: int) -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT k, v::text AS v, at FROM user_chart WHERE user_id=$1", uid)


async def chart_put(uid: int, items: list) -> int:
    """items: [(k, v_json_text | None, at_ms)]. Yangiroq `at` yutadi; v=None — o'chirilgan (tombstone, at saqlanadi)."""
    n = 0
    async with pool().acquire() as c:
        async with c.transaction():
            cnt = await c.fetchval("SELECT count(*) FROM user_chart WHERE user_id=$1", uid)
            for k, v, at in items:
                ex = await c.fetchval("SELECT at FROM user_chart WHERE user_id=$1 AND k=$2", uid, k)
                if ex is None and cnt >= CHART_MAX_KEYS:
                    continue
                if ex is not None and ex >= at:
                    continue
                await c.execute("INSERT INTO user_chart (user_id, k, v, at) VALUES ($1,$2,$3::jsonb,$4) "
                                "ON CONFLICT (user_id, k) DO UPDATE SET v=EXCLUDED.v, at=EXCLUDED.at", uid, k, v, at)
                if ex is None:
                    cnt += 1
                n += 1
    return n


# ─────────────────────────── 437: ulashilgan grafiklar ───────────────────────────

# ---- 459: simulyator (paper trading). Hisob-kitob webapp.api_paper'da, bu yerda faqat saqlash. ----
PAPER_START = 10000.0


async def paper_acc(uid: int):
    async with pool().acquire() as c:
        r = await c.fetchrow("SELECT balance, start FROM paper_acc WHERE user_id=$1", uid)
        if r is None:
            await c.execute("INSERT INTO paper_acc (user_id, balance, start) VALUES ($1,$2,$2) ON CONFLICT DO NOTHING", uid, PAPER_START)
            r = await c.fetchrow("SELECT balance, start FROM paper_acc WHERE user_id=$1", uid)
        return r


async def paper_rows(uid: int):
    async with pool().acquire() as c:
        pos = await c.fetch("SELECT * FROM paper_pos WHERE user_id=$1 ORDER BY id", uid)
        ords = await c.fetch("SELECT * FROM paper_ord WHERE user_id=$1 ORDER BY id", uid)
        hist = await c.fetch("SELECT * FROM paper_hist WHERE user_id=$1 ORDER BY at DESC LIMIT 200", uid)
        return pos, ords, hist


async def paper_open(uid: int, sym: str, side: str, price: float, lev: int, margin: float, tp, sl) -> bool:
    """Pozitsiya ochish (balansdan marja yechiladi). Balans yetmasa False."""
    async with pool().acquire() as c:
        async with c.transaction():
            r = await c.execute("UPDATE paper_acc SET balance=balance-$2 WHERE user_id=$1 AND balance >= $2", uid, margin)
            if not r.endswith(" 1"):
                return False
            await c.execute("INSERT INTO paper_pos (user_id, sym, side, qty, entry, lev, margin, tp, sl) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)",
                            uid, sym, side, margin * lev / price, price, lev, margin, tp, sl)
            return True


async def paper_limit(uid: int, sym: str, side: str, price: float, lev: int, margin: float, tp, sl) -> bool:
    """Limit order — marja darhol band qilinadi (bekor qilinsa qaytadi)."""
    async with pool().acquire() as c:
        async with c.transaction():
            r = await c.execute("UPDATE paper_acc SET balance=balance-$2 WHERE user_id=$1 AND balance >= $2", uid, margin)
            if not r.endswith(" 1"):
                return False
            await c.execute("INSERT INTO paper_ord (user_id, sym, side, price, lev, margin, tp, sl) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
                            uid, sym, side, price, lev, margin, tp, sl)
            return True


async def paper_fill(uid: int, oid: int) -> None:
    """Limit order bajarildi — pozitsiyaga aylanadi (marja allaqachon band)."""
    async with pool().acquire() as c:
        async with c.transaction():
            o = await c.fetchrow("DELETE FROM paper_ord WHERE id=$1 AND user_id=$2 RETURNING *", oid, uid)
            if o:
                await c.execute("INSERT INTO paper_pos (user_id, sym, side, qty, entry, lev, margin, tp, sl) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)",
                                uid, o["sym"], o["side"], o["margin"] * o["lev"] / o["price"], o["price"], o["lev"], o["margin"], o["tp"], o["sl"])


async def paper_cancel(uid: int, oid: int) -> bool:
    async with pool().acquire() as c:
        async with c.transaction():
            o = await c.fetchrow("DELETE FROM paper_ord WHERE id=$1 AND user_id=$2 RETURNING margin", oid, uid)
            if not o:
                return False
            await c.execute("UPDATE paper_acc SET balance=balance+$2 WHERE user_id=$1", uid, o["margin"])
            return True


async def paper_close(uid: int, pid: int, price: float, frac: float, reason: str) -> float | None:
    """Pozitsiyani (qisman) yopish: balansga marja ulushi + PnL (zarar marjadan oshmaydi). Natija — PnL."""
    async with pool().acquire() as c:
        async with c.transaction():
            p = await c.fetchrow("SELECT * FROM paper_pos WHERE id=$1 AND user_id=$2 FOR UPDATE", pid, uid)
            if not p:
                return None
            frac = max(0.0, min(1.0, frac))
            d = 1 if p["side"] == "long" else -1
            qty, mg = p["qty"] * frac, p["margin"] * frac
            pnl = max(-mg, qty * (price - p["entry"]) * d)
            if frac >= 0.9999:
                await c.execute("DELETE FROM paper_pos WHERE id=$1", pid)
            else:
                await c.execute("UPDATE paper_pos SET qty=qty-$2, margin=margin-$3 WHERE id=$1", pid, qty, mg)
            await c.execute("UPDATE paper_acc SET balance=balance+$2 WHERE user_id=$1", uid, mg + pnl)
            await c.execute("INSERT INTO paper_hist (user_id, sym, side, qty, entry, exit, lev, pnl, reason, opened) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)",
                            uid, p["sym"], p["side"], qty, p["entry"], price, p["lev"], pnl, reason, p["at"])
            return pnl


async def paper_tpsl(uid: int, pid: int, tp, sl) -> bool:
    async with pool().acquire() as c:
        r = await c.execute("UPDATE paper_pos SET tp=$3, sl=$4 WHERE id=$1 AND user_id=$2", pid, uid, tp, sl)
        return r.endswith(" 1")


async def paper_reset(uid: int, bal: float) -> None:
    async with pool().acquire() as c:
        async with c.transaction():
            for t in ("paper_pos", "paper_ord", "paper_hist"):
                await c.execute(f"DELETE FROM {t} WHERE user_id=$1", uid)
            await c.execute("INSERT INTO paper_acc (user_id, balance, start) VALUES ($1,$2,$2) "
                            "ON CONFLICT (user_id) DO UPDATE SET balance=$2, start=$2, at=now()", uid, bal)


async def desk_revoke(user_id: int) -> float:
    async with pool().acquire() as c:
        at = await c.fetchval("INSERT INTO desk_revoke (user_id, at) VALUES ($1, now()) ON CONFLICT (user_id) DO UPDATE SET at=now() "
                              "RETURNING EXTRACT(EPOCH FROM at)", user_id)
        return float(at)


async def desk_revokes() -> dict:
    async with pool().acquire() as c:
        rows = await c.fetch("SELECT user_id, EXTRACT(EPOCH FROM at) AS t FROM desk_revoke")
    return {r["user_id"]: float(r["t"]) for r in rows}


async def desk_new(tok: str) -> bool:
    async with pool().acquire() as c:
        await c.execute("DELETE FROM desk_login WHERE at < now() - interval '15 minutes'")
        if await c.fetchval("SELECT count(*) FROM desk_login") > 5000:
            return False
        await c.execute("INSERT INTO desk_login (tok) VALUES ($1)", tok)
        return True


async def desk_confirm(tok: str, uid: int, name: str, uname: str) -> bool:
    async with pool().acquire() as c:
        r = await c.execute("UPDATE desk_login SET user_id=$2, name=$3, uname=$4 WHERE tok=$1 AND user_id IS NULL "
                            "AND at > now() - interval '15 minutes'", tok, uid, name[:64], uname[:64])
        return r.endswith(" 1")


async def auth_find(provider: str, sub: str) -> int | None:
    """683: tashqi kirish usuli qaysi hisobga ulangan."""
    async with pool().acquire() as c:
        return await c.fetchval("SELECT user_id FROM auth_ids WHERE provider=$1 AND sub=$2", provider, sub)


async def auth_link(provider: str, sub: str, uid: int, email: str | None = None) -> bool:
    """683: ulash; boshqa hisobga ulangan bo'lsa — False (o'zgartirilmaydi)."""
    async with pool().acquire() as c:
        cur = await c.fetchval("INSERT INTO auth_ids (provider, sub, user_id, email) VALUES ($1,$2,$3,$4) "
                               "ON CONFLICT (provider, sub) DO UPDATE SET email=COALESCE(EXCLUDED.email, auth_ids.email) "
                               "RETURNING user_id", provider, sub, uid, (email or None) and email[:200])
        return cur == uid


async def auth_of(uid: int) -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT provider, sub, email FROM auth_ids WHERE user_id=$1", uid)


async def auth_tg_all() -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT sub, user_id FROM auth_ids WHERE provider='tg'")


async def ext_new(name: str | None) -> int:
    """683: Telegram'siz yangi hisob (bot unga yoza olmaydi — dm_ok FALSE, broadcast ro'yxatiga kirmaydi)."""
    async with pool().acquire() as c:
        uid = await c.fetchval("SELECT nextval('ext_uid_seq')")
        await c.execute("INSERT INTO users (user_id, username, first_name, dm_ok) VALUES ($1, NULL, $2, FALSE) "
                        "ON CONFLICT (user_id) DO NOTHING", uid, (name or "")[:64] or None)
        return uid


async def pk_add(cred_id: str, uid: int, pub: bytes, alg: int, cnt: int) -> bool:
    async with pool().acquire() as c:
        r = await c.execute("INSERT INTO passkeys (cred_id, user_id, pub, alg, sign_cnt) VALUES ($1,$2,$3,$4,$5) "
                            "ON CONFLICT (cred_id) DO NOTHING", cred_id, uid, pub, alg, cnt)
        return r.endswith(" 1")


async def pk_get(cred_id: str):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT cred_id, user_id, pub, alg, sign_cnt FROM passkeys WHERE cred_id=$1", cred_id)


async def pk_used(cred_id: str, cnt: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE passkeys SET sign_cnt=$2, used_at=now() WHERE cred_id=$1", cred_id, cnt)


async def pk_of(uid: int) -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT cred_id, at, used_at FROM passkeys WHERE user_id=$1 ORDER BY at", uid)


async def user_name(uid: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT first_name, username FROM users WHERE user_id=$1", uid)


async def user_first_seen(uid: int):
    async with pool().acquire() as c:
        return await c.fetchval("SELECT first_seen FROM users WHERE user_id=$1", uid)


async def desk_take(tok: str):
    """Tasdiqlangan bo'lsa qatorni o'chirib qaytaradi (bir martalik)."""
    async with pool().acquire() as c:
        return await c.fetchrow("DELETE FROM desk_login WHERE tok=$1 AND user_id IS NOT NULL "
                                "AND at > now() - interval '15 minutes' RETURNING user_id, name, uname", tok)


async def chart_share_put(key: str, uid: int, kind: str, sym: str | None, tf: str | None, data_json: str) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO chart_share (key, user_id, kind, sym, tf, data) VALUES ($1,$2,$3,$4,$5,$6::jsonb) "
                        "ON CONFLICT (key) DO UPDATE SET data=EXCLUDED.data, sym=EXCLUDED.sym, tf=EXCLUDED.tf, at=now()",
                        key, uid, kind, sym, tf, data_json)


async def chart_share_get(key: str):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT key, user_id, kind, sym, tf, data::text AS data, at FROM chart_share WHERE key=$1", key)


async def chart_share_del(key: str) -> None:
    async with pool().acquire() as c:
        await c.execute("DELETE FROM chart_share WHERE key=$1", key)


async def chart_share_count(uid: int) -> int:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT count(*) FROM chart_share WHERE user_id=$1 AND at > now() - interval '1 day'", uid)


# ─────────────────────────── 527: devor xabarlari ───────────────────────────

WALL_MAX = 5


async def wall_alert_set(uid: int, sym: str, min_usd: float) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO wall_alerts (user_id, sym, min_usd) VALUES ($1,$2,$3) "
                        "ON CONFLICT (user_id, sym) DO UPDATE SET min_usd=EXCLUDED.min_usd, at=now()", uid, sym, min_usd)
        await c.execute("DELETE FROM wall_alerts WHERE user_id=$1 AND sym NOT IN "
                        "(SELECT sym FROM wall_alerts WHERE user_id=$1 ORDER BY at DESC LIMIT $2)", uid, WALL_MAX)


async def wall_alert_del(uid: int, sym: str) -> None:
    async with pool().acquire() as c:
        await c.execute("DELETE FROM wall_alerts WHERE user_id=$1 AND sym=$2", uid, sym)


async def wall_alert_list(uid: int) -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT sym, min_usd FROM wall_alerts WHERE user_id=$1 ORDER BY at DESC", uid)


async def wall_alerts_all() -> list:
    """724: faqat bosh o'chirgichi (`wall_on:<uid>`) yoqilganlar — sukut bo'yicha o'chiq."""
    async with pool().acquire() as c:
        return await c.fetch("SELECT user_id, sym, min_usd FROM wall_alerts w WHERE EXISTS "
                             "(SELECT 1 FROM bot_settings b WHERE b.key = 'wall_on:' || w.user_id AND b.value IS NOT NULL)")


# ─────────────────────────── 529: Pro tarif ───────────────────────────

async def pro_get(uid: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT until, src FROM user_pro WHERE user_id=$1", uid)


async def pro_extend(uid: int, days: int, src: str = "paid", note: str | None = None):
    """Muddatni uzaytiradi (tugagan bo'lsa — hozirdan). Yangi tugash vaqtini qaytaradi."""
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO user_pro (user_id, until, src, note) VALUES ($1, now() + make_interval(days => $2), $3, $4) "
            "ON CONFLICT (user_id) DO UPDATE SET until = GREATEST(user_pro.until, now()) + make_interval(days => $2), "
            "src = EXCLUDED.src, note = EXCLUDED.note, at = now() RETURNING until", uid, days, src, note)


async def pro_pay(charge_id: str, uid: int, plan: str, stars: int, days: int, src: str | None = None):
    """532: to'lov bir marta: yangi charge_id bo'lsa Pro muddatini uzaytiradi va yangi tugash vaqtini qaytaradi, aks holda None."""
    async with pool().acquire() as c:
        async with c.transaction():
            ok = await c.fetchval("INSERT INTO pro_payments (charge_id, user_id, plan, stars) VALUES ($1,$2,$3,$4) "
                                  "ON CONFLICT DO NOTHING RETURNING 1", charge_id, uid, plan, stars)
            if not ok:
                return None
            return await c.fetchval(
                "INSERT INTO user_pro (user_id, until, src, note) VALUES ($1, now() + make_interval(days => $2), $4, $3) "
                "ON CONFLICT (user_id) DO UPDATE SET until = GREATEST(user_pro.until, now()) + make_interval(days => $2), "
                "src = EXCLUDED.src, note = EXCLUDED.note, at = now() RETURNING until", uid, days, plan,
                src or ("usdt" if charge_id.startswith("usdt:") else "stars"))


async def oai_sub_set(uid: int, sym: str) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO oai_subs (user_id, sym) VALUES ($1,$2) ON CONFLICT (user_id, sym) DO UPDATE SET at=now()", uid, sym)
        await c.execute("DELETE FROM oai_subs WHERE user_id=$1 AND sym NOT IN "
                        "(SELECT sym FROM oai_subs WHERE user_id=$1 ORDER BY at DESC LIMIT 10)", uid)


async def oai_sub_del_all(uid: int) -> int:
    """664: foydalanuvchining barcha avto tahlil obunalari (bot /aistop)."""
    async with pool().acquire() as c:
        r = await c.execute("DELETE FROM oai_subs WHERE user_id=$1", uid)
    try:
        return int(r.split()[-1])
    except (ValueError, IndexError):
        return 0


async def oai_sub_del(uid: int, sym: str) -> None:
    async with pool().acquire() as c:
        await c.execute("DELETE FROM oai_subs WHERE user_id=$1 AND sym=$2", uid, sym)


async def oai_subs_all() -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT user_id, sym, last FROM oai_subs")


async def oai_sub_last(uid: int, sym: str, last: str) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE oai_subs SET last=$3 WHERE user_id=$1 AND sym=$2", uid, sym, last)


async def usdt_invoice_new(uid: int, plan: str, net: str, base: float) -> dict:
    """540: BEP20 — Dip Funded kabi AYNAN narx (to'lov skaner orqali summaga qarab bog'lanadi), muddat 60 daqiqa;
    TRC20 — noyob summa (narx + 0.0001..0.0999), faqat TxID bilan tekshiriladi."""
    import random
    async with pool().acquire() as c:
        # 549: bitta mijozga bitta ochiq hisob (eski kutilayotganlari bekor) va soatiga ≤10 ta — boshqalar to'lovining
        # summaga qarab avtomatik bog'lanishini ko'p hisob ochib buzib bo'lmasin
        if await c.fetchval("SELECT count(*) FROM usdt_invoices WHERE user_id=$1 AND created > now() - interval '1 hour'", uid) >= 10:
            raise ValueError("rate")
        await c.execute("UPDATE usdt_invoices SET status='cancelled' WHERE user_id=$1 AND net=$2 AND paid_at IS NULL "
                        "AND status='pending' AND claim_tx IS NULL", uid, net)
        if net == "BEP20":
            amt = round(base, 2)
        else:
            used = {float(r["amount"]) for r in await c.fetch(
                "SELECT amount FROM usdt_invoices WHERE net=$1 AND paid_at IS NULL AND created > now() - interval '1 day'", net)}
            for _ in range(200):
                amt = round(base + random.randint(1, 999) / 10000, 4)
                if amt not in used:
                    break
        r = await c.fetchrow("INSERT INTO usdt_invoices (user_id, plan, net, amount, expires) VALUES ($1,$2,$3,$4, now() + interval '60 minutes') "
                             "RETURNING id, amount, created, expires", uid, plan, net, _d(amt))
        return {"id": r["id"], "amount": float(r["amount"]), "created": r["created"], "expires": r["expires"]}


async def usdt_invoice_get(iid: int, uid: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM usdt_invoices WHERE id=$1 AND user_id=$2", iid, uid)


async def usdt_invoice_paid(iid: int, tx: str) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE usdt_invoices SET tx=$2, paid_at=now() WHERE id=$1", iid, tx)


async def usdt_invoice_open(uid: int):
    """539: foydalanuvchining oxirgi to'lanmagan (24 soat ichidagi) USDT hisob-fakturasi."""
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM usdt_invoices WHERE user_id=$1 AND paid_at IS NULL AND status IN ('pending','review') "
                                "AND created > now() - interval '1 day' ORDER BY id DESC LIMIT 1", uid)


# ─────────────────────────── 540: BSC skaneri (Dip Funded chainpay kabi) ───────────────────────────

async def usdt_invoices_matchable():
    """Summaga qarab bog'lanadigan BEP20 hisoblari: to'lanmagan, 48 soat ichida, TxID kiritilmagan."""
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM usdt_invoices WHERE net='BEP20' AND paid_at IS NULL AND status='pending' "
                             "AND claim_tx IS NULL AND created > now() - interval '48 hours' ORDER BY id")


async def bpay_invoice_new(uid: int, plan: str, amount: float) -> dict:
    """704: Binance Pay hisobi (usdt_invoices, net='BPAY') — aynan narx, 60 daqiqa; soatiga ≤10 ta, eski kutilayotganlari bekor."""
    async with pool().acquire() as c:
        if await c.fetchval("SELECT count(*) FROM usdt_invoices WHERE user_id=$1 AND created > now() - interval '1 hour'", uid) >= 10:
            raise ValueError("rate")
        await c.execute("UPDATE usdt_invoices SET status='cancelled' WHERE user_id=$1 AND net='BPAY' AND paid_at IS NULL "
                        "AND status='pending'", uid)
        return dict(await c.fetchrow("INSERT INTO usdt_invoices (user_id, plan, net, amount, status, expires) "
                                     "VALUES ($1,$2,'BPAY',$3,'pending', now() + interval '60 minutes') RETURNING *",
                                     uid, plan, round(amount, 2)))


async def bpay_invoice_by_trade(trade: str):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM usdt_invoices WHERE net='BPAY' AND claim_tx=$1", trade)


async def usdt_invoice_by_claim(tx: str):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM usdt_invoices WHERE net='BEP20' AND paid_at IS NULL AND claim_tx=$1 "
                                "AND created > now() - interval '48 hours' ORDER BY id DESC LIMIT 1", tx)


async def usdt_invoice_update(iid: int, **kw) -> None:
    cols = ", ".join(f"{k}=${i + 2}" for i, k in enumerate(kw))
    async with pool().acquire() as c:
        await c.execute(f"UPDATE usdt_invoices SET {cols} WHERE id=$1", iid, *kw.values())


async def pay_admin_view() -> dict:
    """700: admin «To'lovlar» bo'limi — tekshiruvdagi hisoblar, bog'lanmagan o'tkazmalar (14 kun), oxirgi to'lovlar."""
    async with pool().acquire() as c:
        rev = await c.fetch("SELECT id, user_id, plan, net, amount, created, claim_tx FROM usdt_invoices "
                            "WHERE status='review' AND paid_at IS NULL ORDER BY id DESC LIMIT 8")
        un = await c.fetch("SELECT ref, tx, sender, amount, aml, at FROM chain_payments WHERE status='unmatched' "
                           "AND at > now() - interval '14 days' ORDER BY at DESC LIMIT 8")
        last = await c.fetch("SELECT charge_id, user_id, plan, stars, at FROM pro_payments ORDER BY at DESC LIMIT 10")
    return {"rev": rev, "un": un, "last": last}


async def chain_by_key(key: str):
    """700: qisqa kalit (tx boshidagi 16 belgi + ':' + logIndex) bo'yicha bog'lanmagan o'tkazma — tugma ma'lumoti 64 baytga sig'sin."""
    h, _, li = key.partition(":")
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM chain_payments WHERE status='unmatched' AND tx LIKE $1 AND ref LIKE $2",
                                "0x" + h + "%", "%:" + li)


async def usdt_invoice_manual(uid: int, plan: str, amount) -> dict:
    """700: bog'lanmagan o'tkazmani admin foydalanuvchiga biriktirganda — shu o'tkazma uchun hisob (status review)."""
    async with pool().acquire() as c:
        return dict(await c.fetchrow("INSERT INTO usdt_invoices (user_id, plan, net, amount, status) VALUES ($1,$2,'BEP20',$3,'review') "
                                     "RETURNING *", uid, plan, amount))


async def chain_seen(ref: str) -> bool:
    async with pool().acquire() as c:
        return bool(await c.fetchval("SELECT 1 FROM chain_payments WHERE ref=$1", ref))


async def chain_add(ref: str, tx: str, sender: str, amount, block: int, aml: str, detail: str, status: str, iid) -> None:
    async with pool().acquire() as c:
        await c.execute("INSERT INTO chain_payments (ref, tx, sender, amount, block, aml, aml_detail, status, invoice_id) "
                        "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) ON CONFLICT DO NOTHING",
                        ref, tx, sender, _d(amount), block, aml, (detail or "")[:300], status, iid)


async def chain_by_tx(tx: str) -> list:
    async with pool().acquire() as c:
        return await c.fetch("SELECT * FROM chain_payments WHERE tx=$1", tx)


async def chain_set(ref: str, status: str, iid) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE chain_payments SET status=$2, invoice_id=$3 WHERE ref=$1", ref, status, iid)



# ===== 548: avto tahlil setup natijalari =====
async def oai_track_add(sym: str, tf: str, s: dict, t0: int, tfms: int) -> bool:
    """Tasdiqlangan (go) setup'ni yozadi — shu zonada (±yarim kenglik) ochiq yoki oxirgi 6 shamda yozilgani bo'lsa, yozmaydi."""
    w = max((s["hi"] - s["lo"]) / 2, 1e-12)
    async with pool().acquire() as c:
        ex = await c.fetchval("SELECT 1 FROM oai_track WHERE sym=$1 AND tf=$2 AND side=$3 AND abs(lo-$4) <= $5 "
                              "AND (st='open' OR t0 >= $6) LIMIT 1", sym, tf, s["side"], s["lo"], w, t0 - 6 * tfms)
        if ex:
            return False
        await c.execute("INSERT INTO oai_track (sym, tf, side, lo, hi, e, sl, tp1, kinds, ctx, score, t0) "
                        "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
                        sym, tf, s["side"], s["lo"], s["hi"], s["e"], s["sl"], s["tp"][0], ",".join(s.get("why") or []),
                        ",".join(a[0] for a in s.get("ctx") or []), float(s["score"]), t0)
    return True


async def oai_track_open() -> list:
    async with pool().acquire() as c:
        return [dict(r) for r in await c.fetch("SELECT * FROM oai_track WHERE st='open' ORDER BY t0 LIMIT 500")]


async def oai_track_close(tid: int, st: str, r: float, t1: int) -> None:
    async with pool().acquire() as c:
        await c.execute("UPDATE oai_track SET st=$2, r=$3, t1=$4 WHERE id=$1", tid, st, r, t1)


async def oai_track_closed(since_ms: int) -> list:
    async with pool().acquire() as c:
        return [dict(r) for r in await c.fetch("SELECT sym, tf, side, kinds, ctx, st, r, score FROM oai_track WHERE st<>'open' AND t0 >= $1", since_ms)]



# ===== 552: signal grafigi baytlari =====
async def chart_png_put(sig_id: int, data: bytes) -> None:
    if not data or len(data) > 5 * 1024 * 1024:
        return
    async with pool().acquire() as c:
        await c.execute("INSERT INTO signal_chart (sig_id, png) VALUES ($1,$2) ON CONFLICT (sig_id) DO UPDATE SET png=EXCLUDED.png, at=now()",
                        sig_id, bytes(data))
        await c.execute("DELETE FROM signal_chart WHERE at < now() - interval '45 days'")


async def chart_png_get(sig_id: int) -> bytes | None:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT png FROM signal_chart WHERE sig_id=$1", sig_id)



# ─────────────────────────── 603: G'oyalar ───────────────────────────

async def ideas_for(sym: str, since_ms: int, until_ms: int, uid: int | None, mine_only: bool = False) -> list:
    """Grafik uchun: foydalanuvchi g'oyalari + ochiq (tasdiqlangan) guruh/kanal signallari shu tanga bo'yicha."""
    async with pool().acquire() as c:
        rows = await c.fetch(
            "SELECT i.id, i.side, i.price, i.title, i.tf, i.likes, i.user_id, (i.img IS NOT NULL) AS has_img, "
            "EXTRACT(EPOCH FROM i.created_at)*1000 AS t, u.first_name, u.username "
            "FROM ideas i LEFT JOIN users u ON u.user_id=i.user_id "
            "WHERE i.sym=$1 AND NOT i.hidden AND i.created_at BETWEEN to_timestamp($2/1000.0) AND to_timestamp($3/1000.0) "
            "AND ($4::bigint IS NULL OR NOT $5 OR i.user_id=$4) ORDER BY i.created_at DESC LIMIT 200",
            sym, since_ms, until_ms, uid, mine_only)
        sig = [] if mine_only else await c.fetch(
            "SELECT s.id, s.side, s.entry, s.status, s.pnl_pct, s.chart_tf, w.id AS ws, w.name, w.is_channel, "
            "(w.logo IS NOT NULL) AS has_logo, EXTRACT(EPOCH FROM COALESCE(s.opened_at, s.created_at))*1000 AS t "
            "FROM signals s JOIN workspaces w ON w.id=s.workspace_id "
            "WHERE w.public AND w.public_approved AND NOT w.archived AND NOT s.excluded "
            "AND (s.symbol=$1 || 'USDT' OR s.symbol=$1) "
            "AND COALESCE(s.opened_at, s.created_at) BETWEEN to_timestamp($2/1000.0) AND to_timestamp($3/1000.0) "
            "ORDER BY s.created_at DESC LIMIT 200", sym, since_ms, until_ms)
    return [rows, sig]


async def idea_add(user_id: int, sym: str, mk: str, ex: str | None, tf: str | None, side: str,
                   price: float | None, title: str, body: str, img: bytes | None) -> int:
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO ideas (user_id, sym, mk, ex, tf, side, price, title, body, img) "
            "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING id",
            user_id, sym, mk, ex, tf, side, price, title, body, img)


async def ideas_today(user_id: int) -> int:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT COUNT(*) FROM ideas WHERE user_id=$1 AND created_at > now() - interval '1 day'",
                                user_id)


async def idea_get(idea_id: int, uid: int | None):
    async with pool().acquire() as c:
        r = await c.fetchrow(
            "SELECT i.id, i.user_id, i.sym, i.mk, i.ex, i.tf, i.side, i.price, i.title, i.body, i.likes, i.hidden, "
            "(i.img IS NOT NULL) AS has_img, i.created_at, u.first_name, u.username, "
            "EXISTS(SELECT 1 FROM idea_likes l WHERE l.idea_id=i.id AND l.user_id=$2) AS liked "
            "FROM ideas i LEFT JOIN users u ON u.user_id=i.user_id WHERE i.id=$1", idea_id, uid)
        cm = await c.fetch(
            "SELECT m.id, m.user_id, m.body, m.created_at, u.first_name FROM idea_comments m "
            "LEFT JOIN users u ON u.user_id=m.user_id WHERE m.idea_id=$1 ORDER BY m.id LIMIT 200", idea_id)
    return r, cm


async def idea_img(idea_id: int) -> bytes | None:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT img FROM ideas WHERE id=$1 AND NOT hidden", idea_id)


async def idea_like(idea_id: int, uid: int) -> tuple[bool, int]:
    """Yoqtirish / qaytarib olish. Natija: (endi yoqtirilganmi, jami)."""
    async with pool().acquire() as c:
        async with c.transaction():
            gone = await c.fetchval("DELETE FROM idea_likes WHERE idea_id=$1 AND user_id=$2 RETURNING 1", idea_id, uid)
            if not gone:
                await c.execute("INSERT INTO idea_likes (idea_id, user_id) VALUES ($1,$2) ON CONFLICT DO NOTHING",
                                idea_id, uid)
            n = await c.fetchval("UPDATE ideas SET likes=(SELECT COUNT(*) FROM idea_likes WHERE idea_id=$1) "
                                 "WHERE id=$1 RETURNING likes", idea_id)
    return (not gone), int(n or 0)


async def idea_comment(idea_id: int, uid: int, body: str) -> int:
    async with pool().acquire() as c:
        return await c.fetchval("INSERT INTO idea_comments (idea_id, user_id, body) VALUES ($1,$2,$3) RETURNING id",
                                idea_id, uid, body)


async def idea_comments_today(uid: int) -> int:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT COUNT(*) FROM idea_comments WHERE user_id=$1 AND created_at > now() - interval '1 day'",
                                uid)


async def idea_hide(idea_id: int, uid: int, admin: bool) -> bool:
    async with pool().acquire() as c:
        r = await c.fetchval("UPDATE ideas SET hidden=TRUE WHERE id=$1 AND (user_id=$2 OR $3) RETURNING 1",
                             idea_id, uid, admin)
    return bool(r)


# 615: Kontent mukofoti (Instagram/TikTok video → ko'rishlar bosqichi uchun $)
async def ugc_for(user_id: int):
    async with pool().acquire() as c:
        return await c.fetch("SELECT id, platform, url, status, tier, earned, paid, created_at, checked_at, "
                             "checked_at < now() - interval '1 day' AS can_re "
                             "FROM ugc_videos WHERE user_id=$1 ORDER BY id DESC LIMIT 50", user_id)


async def ugc_get(vid: int):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT *, checked_at < now() - interval '1 day' AS can_re FROM ugc_videos WHERE id=$1", vid)


async def ugc_by_url(url: str):
    async with pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM ugc_videos WHERE url=$1", url)


async def ugc_pending(user_id: int) -> int:
    async with pool().acquire() as c:
        return await c.fetchval("SELECT COUNT(*) FROM ugc_videos WHERE user_id=$1 AND status='pending'", user_id)


async def ugc_add(user_id: int, platform: str, url: str, pay_to: str) -> int | None:
    async with pool().acquire() as c:
        return await c.fetchval(
            "INSERT INTO ugc_videos (user_id, platform, url, pay_to) VALUES ($1,$2,$3,$4) "
            "ON CONFLICT (url) DO NOTHING RETURNING id", user_id, platform, url, pay_to)


async def ugc_recheck(vid: int, user_id: int, pay_to: str | None) -> bool:
    """Ko'rishlar oshgan — qayta ko'rib chiqishga (kuniga 1 marta, faqat tasdiqlangan video)."""
    async with pool().acquire() as c:
        r = await c.fetchval(
            "UPDATE ugc_videos SET status='pending', checked_at=now(), pay_to=COALESCE($3, pay_to) "
            "WHERE id=$1 AND user_id=$2 AND status='ok' AND checked_at < now() - interval '1 day' RETURNING id",
            vid, user_id, pay_to)
        return bool(r)


async def ugc_review(vid: int, status: str, tier: int | None = None, amount: float | None = None):
    """Admin qarori. tier/amount berilsa — bosqich (faqat oshadi), qaytaradi: (eski earned, yangi earned)."""
    async with pool().acquire() as c:
        async with c.transaction():
            r = await c.fetchrow("SELECT * FROM ugc_videos WHERE id=$1 FOR UPDATE", vid)
            if not r or r["status"] != "pending":
                return None
            old = float(r["earned"])
            if tier is not None and amount is not None and tier > r["tier"]:
                await c.execute("UPDATE ugc_videos SET status='ok', tier=$2, earned=GREATEST(earned,$3), checked_at=now() "
                                "WHERE id=$1", vid, tier, amount)
                return old, max(old, amount)
            await c.execute("UPDATE ugc_videos SET status=$2, checked_at=now() WHERE id=$1", vid, status)
            return old, old


async def ugc_mark_paid(vid: int) -> float:
    """To'landi — qarz (earned − paid) yopiladi; qaytaradi: to'langan summa."""
    async with pool().acquire() as c:
        v = await c.fetchval("UPDATE ugc_videos u SET paid=earned FROM (SELECT id, earned - paid AS d FROM ugc_videos "
                             "WHERE id=$1 FOR UPDATE) o WHERE u.id=o.id AND o.d > 0 RETURNING o.d", vid)
        return float(v or 0)
