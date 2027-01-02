"""Trade Controller — asosiy fayl.

Multi-tenant: bitta bot bir nechta mustaqil "workspace"ga xizmat qiladi —
har bir yopiq Telegram guruhi o'z workspace'ini (/setup orqali) ochishi,
yoki istalgan odam shaxsiy jurnal sifatida foydalanishi mumkin. Workspace'lar
bir-birining ma'lumotini ko'rmaydi (db.py'dagi workspace_id orqali ajratilgan).
"""
import asyncio
import html
import io
import json
import os
import logging
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone, time as dtime
from urllib.parse import urlencode

import asyncpg
from PIL import Image

from telegram import (
    InputMediaPhoto, Update, InlineKeyboardButton, InlineKeyboardMarkup,
    InputFile, WebAppInfo, MenuButtonWebApp, Message,
)
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut
from telegram.ext import (
    Application, ApplicationHandlerStop, ChatMemberHandler, CommandHandler,
    MessageHandler, CallbackQueryHandler, ConversationHandler, ContextTypes,
    TypeHandler, filters, PreCheckoutQueryHandler,
)

import card
import chart
import config
import cryptonews
import db
import econcalendar
import exchange
import i18n
import indicators
import liquidations
import listings
import news
import newsai
import parsing
import paymembers
import resultlink
import dipfunded
import dfapp
import widgets
import deltawear
import tournament
import stats
import tgsource
import dbmove
import futures
import tracker
import translate

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s — %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
# 307: apscheduler har ishga tushishni INFO'da yozardi — `app_action_job` (2 s) tufayli
# daqiqasiga ~60 qator shovqin. Faqat ogohlantirish/xatolar qoladi.
logging.getLogger("apscheduler").setLevel(logging.WARNING)
log = logging.getLogger("bot")

# token -> {"draft": {...}, "file_id": str, "user": int, "workspace_id": int}
PENDING: dict[str, dict] = {}
# Tasdiqlanmagan qoralamalar chegarasi (xotira o'sib ketmasligi uchun).
MAX_PENDING = 500
# admin id -> token (tahrir kutilmoqda)
AWAITING_EDIT: dict[int, str] = {}
# admin id -> signal_id (yangi yaratilgan signalga pul miqdori kutilmoqda)
AWAITING_ALLOC: dict[int, int] = {}
# admin id -> token ("🖼 Rasm yuklash" bosilgan, endi rasm kutilmoqda)
AWAITING_SIGNAL_PHOTO: dict[int, str] = {}
# super-admin id -> True (majburiy obuna uchun kanal kutilmoqda)
AWAITING_CHANNEL: dict[int, bool] = {}
# 293: admin panel — Earn vazifasi qo'shish (havola kutilmoqda).
AWAITING_EARN: dict[int, dict] = {}
# super-admin id -> True (MarketTwits qo'shimcha #hashtag kutilmoqda)
AWAITING_HASHTAG: dict[int, bool] = {}
# Broadcast: admin xabar yuborishini kutamiz -> keyin tasdiqlashni
AWAITING_BROADCAST: dict[int, bool] = {}
# Turnir (185): odam -> signal_id (turnir summasi kutilmoqda); odam ->
# signal_id (turnir summasidan KEYIN so'raladigan shaxsiy depozit hajmi —
# ikki matnli so'rov bir vaqtda turmasin); admin -> True (depozit va muddat).
AWAITING_TALLOC: dict[int, int] = {}
DEFER_PERSONAL_ALLOC: dict[int, int] = {}
AWAITING_TOURNEY: dict[int, bool] = {}
AWAITING_PAY: dict[int, dict] = {}       # 700: admin to'lovlar — foydalanuvchi ID'sini kutish
# Qo'shimcha kirish (190): odam -> signal_id (limit narx(lar)i kutilmoqda);
# odam -> (signal_id, narxlar) (narxlar qabul qilindi, hajm kutilmoqda);
# odam -> (signal_id, "maddgo"|"mlimgo") (hajm QO'LDA yozilmoqda).
AWAITING_ADDLIM: dict[int, int] = {}
PENDING_ADDLIM: dict[int, tuple[int, list[float]]] = {}
AWAITING_ADDSIZE: dict[int, tuple[int, str]] = {}
PENDING_BROADCAST: dict[int, tuple[int, list[int]]] = {}   # admin -> (chat_id, [message_id...])
# 214: albom (media group) qismlari alohida update bo'lib keladi — tarqatish
# uchun ular shu yerda yig'iladi: admin -> {"gid", "chat", "ids"}.
BC_ALBUM: dict[int, dict] = {}
BC_ALBUM_WAIT = 1.5
# News Trade AI/surge post ostidagi "📝 Jurnalga kiritish" tugmasi orqali
# kelgan foydalanuvchi: uid -> (symbol, shaxsiy_workspace_id). Tiker
# allaqachon ma'lum, shuning uchun endi faqat yo'nalish/kirish/TP/SL kutiladi.
AWAITING_JOURNAL_SYMBOL: dict[int, tuple[str, int]] = {}

# O'z taklif kodini yozishi kutilayotgan odamlar.
AWAITING_REF_CODE: dict[int, bool] = {}


def is_admin(uid: int) -> bool:
    """Super-admin — barcha workspace'larga kirish (qo'llab-quvvatlash uchun)."""
    return uid in config.ADMIN_IDS


def can_manage(uid: int, ws) -> bool:
    """Shu workspace uchun signal kirita/yopa oladimi (workspace admini yoki super-admin)."""
    return is_admin(uid) or ws["owner_id"] == uid


def not_subscriber_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(
        i18n.t("acc.btn_subscribe", lang), url="https://t.me/mamurjonpaybot")]])


async def can_submit_signal(bot, uid: int, ws) -> bool:
    """Kim signal KIRITA oladi: workspace admini/egasi HAR DOIM, oddiy
    guruh a'zosi esa FAQAT egasi ruxsat bergan bo'lsa
    (`allow_member_signals`) VA hozir ham guruhning haqiqiy a'zosi
    bo'lsa (`can_view` bilan bir xil jonli tekshiruv — usiz kanaldan
    chiqib ketgan odam ham signal berishda davom etardi, majburiy
    obunadagi 178-band bilan bir xil xato).

    ⚠️ Bu funksiya FAQAT signal YOZISH (kiritish) huquqi. Mavjud signalni
    boshqarish — `can_manage_signal()` (181-band: a'zo faqat O'ZI bergan
    signalni)."""
    if can_manage(uid, ws):
        return True
    if ws["type"] != "group" or ws["is_channel"] or not ws["allow_member_signals"]:
        return False
    return await can_view(bot, uid, ws)


async def can_manage_signal(bot, uid: int, ws, sig) -> bool:
    """Mavjud signalni boshqarish (stop/TP/kirish o'zgartirish, qisman va
    to'liq yopish, bekor qilish, TP/SL qo'shish).

    Egasi/admin — guruhdagi HAR QANDAY signalni. Oddiy a'zo — FAQAT O'ZI
    bergan signalni (`author_id`) va faqat hozir ham signal bera olsa
    (`can_submit_signal`: sozlama yoqilgan + hali guruhda). Ya'ni egasi
    funksiyani o'chirsa yoki a'zo guruhdan chiqsa, uning ochiq signallari
    boshqaruvi ham DARHOL egasiga qaytadi. Bir a'zo boshqa a'zoning yoki
    eganing signaliga tegolmaydi.

    Depozit va pul summalari bu huquqqa KIRMAYDI — ular egasiniki
    (`manage_view(full=False)`, `on_alloc_*` hamon `can_manage`)."""
    if can_manage(uid, ws):
        return True
    if not sig["author_id"] or sig["author_id"] != uid:
        return False
    return await can_submit_signal(bot, uid, ws)


def author_html(uid: int, username: str | None, first_name: str | None) -> str:
    """Signal muallifi: `@username` bo'lsa shu (bosilsa profil ochiladi),
    bo'lmasa ismi profilga havola sifatida."""
    if username:
        return "@" + username
    name = html.escape(first_name or str(uid), quote=False)
    return f'<a href="tg://user?id={uid}">{name}</a>'


def shows_author(ws, author_id) -> bool:
    """Muallif qatori qachon chiqadi: faqat guruhda (kanal va shaxsiy
    jurnalda signal doim egasiniki) va a'zolar signal berishi yoqilgan
    bo'lsa — yoki signalni egasidan boshqa odam bergan bo'lsa (funksiya
    keyin o'chirilgan bo'lsa ham eski a'zo signallari belgili qoladi).
    Funksiyani yoqmagan guruhlarda postlar avvalgidek o'zgarmaydi."""
    if not author_id or ws["type"] != "group" or ws["is_channel"]:
        return False
    return bool(ws["allow_member_signals"]) or author_id != ws["owner_id"]


def author_line(ws, uid: int, username: str | None, first_name: str | None,
                lang: str | None) -> str:
    """Signal matni oxiriga qo'shiladigan qator (kerak bo'lmasa bo'sh)."""
    if not shows_author(ws, uid):
        return ""
    return "\n\n" + i18n.t("sig.author", lang, who=author_html(uid, username, first_name))


async def user_author_line(ws, uid: int, lang: str | None) -> str:
    """`author_line` — ism bazadagi `users`dan (u har bir update'da
    yangilanadi, `gate`ga qarang)."""
    if not shows_author(ws, uid):
        return ""
    u = None
    try:
        u = await db.get_user(uid)
    except Exception:
        log.warning("Muallif o'qilmadi (uid=%s)", uid, exc_info=True)
    return author_line(ws, uid, u["username"] if u else None,
                       u["first_name"] if u else None, lang)


async def sig_author_line(ws, sig, lang: str | None) -> str:
    """`author_line` — mavjud signal uchun."""
    return await user_author_line(ws, sig["author_id"], lang)


async def can_view(bot, uid: int, ws) -> bool:
    """Guruh workspace — whale-payment-bot muddati tugagan obunachilarni guruhdan
    avtomatik chiqarib turadi, shuning uchun "hozir guruh a'zosimi" tekshiruvi
    "hozir obunachimi" degani bilan bir xil. Shaxsiy workspace — faqat egasi."""
    if can_manage(uid, ws):
        return True
    if ws["type"] == "personal":
        return False
    if not ws["group_chat_id"]:
        return False
    try:
        member = await bot.get_chat_member(ws["group_chat_id"], uid)
        return member.status not in ("left", "kicked")
    except Exception:
        log.exception("Obuna tekshiruvida xato (uid=%s ws=%s)", uid, ws["id"])
        return False


# ─────────────────────── Majburiy obuna (kanallar) ───────────────────────

async def missing_subscriptions(bot, uid: int) -> list:
    """Foydalanuvchi obuna BO'LMAGAN majburiy kanallar ro'yxati.

    ⚠️ ATAYLAB KESHLANMAYDI — HAR safar Telegram'dan JONLI so'raladi.
    Ilgari "to'liq obuna" holati 5 daqiqa keshlanardi (foydalanuvchi
    tajribasi/API yuki uchun); amalda bu KATTA teshik bo'lib chiqdi:
    foydalanuvchi `/start` bosib kanalga obuna bo'ladi, gate() ni bir
    marta o'tadi, so'ng DARHOL kanaldan chiqadi — va keyingi 5 daqiqa
    davomida bot unga baribir ishlayveradi (foydalanuvchi: "botga start
    bosib kanalga obuna bo'lyabtida bot ishlashi bilan darrov kanaldan
    chiqib ketishyabti"). Majburiy obunaning butun ma'nosi — foydalanuvchi
    HAR DOIM obunachi bo'lib turishi — shu teshik bilan yo'qqa chiqardi.

    Xato holatida hamon OCHIQ qoladi (kanal o'chirilgan, bot u yerda
    admin emas va h.k.): aks holda bitta noto'g'ri sozlama butun botni
    hamma uchun qulflab qo'yardi. Obuna talabini majburlash
    foydalanuvchini yo'qotishdan ko'ra muhimroq emas."""
    if is_admin(uid):
        return []
    channels = await db.list_required_channels()
    if not channels:
        return []

    missing = []
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch["chat_id"], uid)
            if member.status in ("left", "kicked"):
                missing.append(ch)
        except Exception:
            # Tekshirib bo'lmadi — bu foydalanuvchining aybi emas, o'tkazamiz.
            log.warning("Obuna tekshirilmadi (kanal=%s uid=%s) — o'tkazib yuborildi",
                         ch["chat_id"], uid)
    return missing


def _channel_url(ch) -> str | None:
    if ch["username"]:
        return f"https://t.me/{ch['username'].lstrip('@')}"
    return None


async def send_subscribe_prompt(update: Update, missing: list) -> None:
    lang = await user_lang(update.effective_user.id)
    rows = []
    for ch in missing:
        url = _channel_url(ch)
        label = f"📢 {ch['title'] or ch['username'] or ch['chat_id']}"
        if url:
            rows.append([InlineKeyboardButton(label, url=url)])
    rows.append([InlineKeyboardButton(i18n.t("sub.btn_check", lang),
                                       callback_data="subcheck")])
    txt = i18n.t("sub.prompt", lang)
    msg = update.effective_message
    if msg:
        await msg.reply_text(txt, parse_mode=ParseMode.HTML,
                             reply_markup=InlineKeyboardMarkup(rows))


# 532: Pro tarifini Telegram Stars bilan to'lash — hisob-faktura web'da (createInvoiceLink, payload "pro:<tarif>:<uid>").
def _pro_payload(p: str):
    try:
        k, code, uid = p.split(":")
        if k == "pro" and code in config.PRO_PLANS:
            return code, int(uid)
    except (ValueError, AttributeError):
        pass
    return None


async def on_pro_precheckout(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.pre_checkout_query
    pl = _pro_payload(q.invoice_payload)
    ok = bool(pl) and q.currency == "XTR" and q.total_amount == config.plan_stars(pl[0])
    await q.answer(ok=ok, error_message=None if ok else "Tarif topilmadi / Тариф не найден")
    raise ApplicationHandlerStop


async def on_pro_paid(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    sp = update.message.successful_payment
    pl = _pro_payload(sp.invoice_payload)
    uid = update.effective_user.id
    if not pl:
        raise ApplicationHandlerStop
    code, puid = pl
    name, days, _usd = config.PRO_PLANS[code]
    until = await db.pro_pay(sp.telegram_payment_charge_id, puid or uid, code, sp.total_amount, days)
    lang = i18n.normalize(await db.get_user_lang(uid))
    if until:
        txt = {"uz": f"✅ {name} faollashtirildi. Muddati: {until:%d.%m.%Y}" if code != "life" else f"✅ {name} — umrbod faollashtirildi",
               "ru": f"✅ {name} активирован до {until:%d.%m.%Y}" if code != "life" else f"✅ {name} — активирован навсегда",
               "en": f"✅ {name} activated until {until:%d.%m.%Y}" if code != "life" else f"✅ {name} — lifetime activated"}
        await update.message.reply_text(txt.get(lang, txt["en"]))
    log.info("Pro to'lovi: uid=%s tarif=%s stars=%s yangi=%s", puid, code, sp.total_amount, bool(until))
    raise ApplicationHandlerStop


async def gate(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Har bir update'dan OLDIN ishlaydi (group=-1): foydalanuvchini yozib
    qo'yadi va majburiy obunani tekshiradi. Faqat SHAXSIY chat gate qilinadi —
    guruh ichidagi oqimlar (/setup, signal postlari) to'sib qo'yilmaydi."""
    # Kanal posti ANONIM keladi (`effective_user` yo'q). Uni to'xtatmasak
    # kanalda yozilgan har qanday buyruq (masalan `/setup`) quyidagi
    # CommandHandler'larga yetib borardi va ular `update.effective_user.id`
    # da AttributeError bilan yiqilardi. Kanalda bot hech narsani
    # "eshitmaydi" — u yerga faqat POST QILADI (kanal ulash `my_chat_member`
    # orqali, `on_my_chat_member` ga qarang).
    if update.channel_post or update.edited_channel_post:
        raise ApplicationHandlerStop

    user = update.effective_user
    if not user or user.is_bot:
        return
    chat = update.effective_chat
    try:
        await db.upsert_user(user.id, user.username, user.first_name,
                             private=bool(chat and chat.type == "private"))
    except Exception:
        log.exception("Foydalanuvchini yozib bo'lmadi (uid=%s)", user.id)

    if not chat or chat.type != "private" or is_admin(user.id):
        return
    q = update.callback_query
    if q and q.data == "subcheck":
        return                      # tekshirish tugmasi doim o'tishi kerak

    missing = await missing_subscriptions(ctx.bot, user.id)
    if missing:
        if q:
            await q.answer(i18n.t("sub.first", await user_lang(user.id)), show_alert=True)
        await send_subscribe_prompt(update, missing)
        raise ApplicationHandlerStop


async def on_subcheck(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    lang = await user_lang(q.from_user.id)
    missing = await missing_subscriptions(ctx.bot, q.from_user.id)
    if missing:
        await q.answer(i18n.t("sub.not_yet", lang), show_alert=True)
        return
    await q.answer(i18n.t("sub.thanks", lang))
    await q.edit_message_text(i18n.t("sub.ok", lang))
    await show_menu(update, ctx)


def access_denied(ws, lang: str | None = None) -> tuple[str, InlineKeyboardMarkup | None]:
    if ws["type"] == "personal":
        return i18n.t("acc.personal_other", lang), None
    return i18n.t("acc.not_subscriber", lang), not_subscriber_kb(lang)


# ─────────────────────────── Workspace aniqlash ───────────────────────────

async def resolve_workspace(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Joriy update qaysi workspace'ga tegishli ekanini aniqlaydi.
    Guruh ichida — o'sha guruhning workspace'i (agar /setup qilingan bo'lsa, aks
    holda None). Shaxsiy chatda — avval tanlab keshlangan workspace; agar bo'lmasa,
    foydalanuvchining barcha variantlari (o'z guruhi, shaxsiy jurnal, a'zo sifatida
    ulangan guruhlar) yig'iladi: aynan bitta bo'lsa avtomatik shu; ikki yoki undan
    ko'p bo'lsa — None (switcher); birortasi ham yo'q bo'lsa — None (onboarding)."""
    chat = update.effective_chat
    uid = update.effective_user.id

    if chat.type in ("group", "supergroup"):
        return await db.get_workspace_by_group(chat.id)

    cached_id = ctx.user_data.get("workspace_id")
    if cached_id:
        ws = await db.get_workspace(cached_id)
        if ws and not ws["archived"]:
            return ws
        # Egasi uzgan/arxivlangan guruh (202) — tanlov eskirgan.
        ctx.user_data.pop("workspace_id", None)

    owned = await db.get_owned_group_workspaces(uid)
    personal = await db.get_personal_workspace(uid)
    viewer_links = await db.get_group_viewer_workspaces(uid)

    candidates = list(owned) + ([personal] if personal else []) + list(viewer_links)
    if len(candidates) == 1:
        ws = candidates[0]
        ctx.user_data["workspace_id"] = ws["id"]
        return ws

    return None  # 0 ta — onboarding; 2+ ta — switcher (tanlash kerak)


async def send_workspace_switcher(update: Update, ctx: ContextTypes.DEFAULT_TYPE,
                                  back: bool = False) -> None:
    uid = update.effective_user.id
    lang = await user_lang(uid)
    owned = await db.get_owned_group_workspaces(uid)
    personal = await db.get_or_create_personal_workspace(
        uid, i18n.t("ws.personal_name", lang))
    viewer_links = await db.get_group_viewer_workspaces(uid)
    rows = []
    for ows in owned:
        icon = "📢" if ows["is_channel"] else "👑"
        rows.append([InlineKeyboardButton(
            f"{icon} {ows['name']}", callback_data=f"ws:{ows['id']}")])
    for vws in viewer_links:
        rows.append([InlineKeyboardButton(
            f"👥 {vws['name']}", callback_data=f"ws:{vws['id']}")])
    rows.append([InlineKeyboardButton(i18n.t("ws.btn_personal", lang),
                                       callback_data=f"ws:{personal['id']}")])
    rows.append([InlineKeyboardButton(i18n.t("ws.btn_join", lang),
                                       callback_data="joingroup")])
    # O'Z guruhi/kanalini ulash yo'li shu yerda ham kerak: onboarding FAQAT
    # hech qanday workspace'i yo'q odamga ko'rsatiladi, ya'ni guruhi bor
    # odam keyin kanal ham ulamoqchi bo'lsa boshqa kirish nuqtasi qolmasdi
    # (foydalanuvchi skrinshot bilan aynan shuni so'radi).
    # Har turi uchun ALOHIDA tugma va faqat o'sha turi hali yo'q bo'lsa —
    # egalik qoidasi: bitta odam bitta guruh VA bitta kanal boshqaradi.
    if not any(not w["is_channel"] for w in owned):
        rows.append([InlineKeyboardButton(i18n.t("ws.btn_add_group", lang),
                                           callback_data="onboard:group_owner")])
    if not any(w["is_channel"] for w in owned):
        rows.append([InlineKeyboardButton(i18n.t("ws.btn_add_channel", lang),
                                           callback_data="onboard:channel")])
    # Dip Funded — joyga bog'liq emas (odamning o'z hisoblari), shuning uchun
    # joy tanlanmasdan ham ko'rinsin: /start ko'pincha aynan shu ekranni ochadi.
    if dipfunded.enabled() and update.effective_chat.type == "private":
        rows.append([InlineKeyboardButton(df_btn_text(lang), callback_data="df:home")])
    if back:
        rows.append(back_row(lang))
    kb = InlineKeyboardMarkup(rows)
    if update.callback_query:
        await _edit_or_reply(update.callback_query, i18n.t("ws.pick", lang), kb, html_mode=False)
    else:
        await update.effective_message.reply_text(i18n.t("ws.pick", lang), reply_markup=kb)


def df_btn_text(lang) -> str:
    """730: «Dip Funded» menyu tugmasi — aksiya davomida sovg'alar bilan (muddati tugasa o'zi qaytadi)."""
    if datetime.now(timezone.utc) < DFNY_END:
        return "🎁 Dip Funded — " + {"ru": "5 подарков", "en": "5 gifts"}.get(lang, "5 ta sovg'a")
    return i18n.t("menu.dipfunded", lang)


def onboard_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("onb.btn_personal", lang),
                              callback_data="onboard:personal")],
        [InlineKeyboardButton(i18n.t("onb.btn_group", lang),
                              callback_data="onboard:group")],
        [InlineKeyboardButton(i18n.t("onb.btn_channel", lang),
                              callback_data="onboard:channel")],
    ] + ([[InlineKeyboardButton(df_btn_text(lang), callback_data="df:home")]]
         if dipfunded.enabled() else []))


def add_to_chat_url(bot_username: str | None, kind: str) -> str:
    """Telegram'ning "botni chatga qo'shish" havolasi.

    `?startchannel` / `?startgroup` — Telegram'ning O'Z chat tanlash
    oynasini ochadi, ya'ni odam qo'lda "Administratorlar -> Admin
    qo'shish" ichiga kirib o'tirmaydi. Kanal uchun kerakli huquqlar
    darhol so'raladi (`admin=...`): signal POST QILISH va keyin uni
    TAHRIRLASH (natija/holat yangilanishi) uchun.

    Guruhda huquqlar ro'yxati berilmaydi — u yerdagi admin huquqlari
    boshqacha nomlanadi va ortiqcha so'rov qo'shilsa havola ishlamay
    qolishi mumkin; guruh oqimi baribir `/setup` bilan yakunlanadi."""
    name = bot_username or "bot"
    if kind == "channel":
        return f"https://t.me/{name}?startchannel&admin=post_messages+edit_messages"
    return f"https://t.me/{name}?startgroup=true"


def group_role_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("onb.btn_member", lang),
                              callback_data="onboard:group_member")],
        [InlineKeyboardButton(i18n.t("onb.btn_owner", lang),
                              callback_data="onboard:group_owner")],
        [InlineKeyboardButton(i18n.t("menu.back", lang), callback_data="onboard:home")],
    ])


async def send_onboarding(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    lang = await user_lang(update.effective_user.id)
    await update.effective_message.reply_text(
        i18n.t("onb.welcome", lang), parse_mode=ParseMode.HTML,
        reply_markup=onboard_kb(lang))


def onboard_back_cb(ctx) -> str:
    """Onboarding ekranlaridagi "◀️ Ortga" qayerga (194): joyi bor odam
    joy almashtirish ro'yxatidan kelgan, yangi odam — boshlang'ich ekrandan."""
    return "switch" if ctx.user_data.get("workspace_id") else "onboard:home"


async def send_group_picker(q, back_cb: str = "onboard:home") -> None:
    """q — CallbackQuery; joriy xabarni tahrirlab guruhlar ro'yxatini ko'rsatadi."""
    lang = await user_lang(q.from_user.id)
    back = [InlineKeyboardButton(i18n.t("menu.back", lang), callback_data=back_cb)]
    groups = await db.list_group_workspaces()
    if not groups:
        await q.edit_message_text(i18n.t("ws.no_groups", lang),
                                   reply_markup=InlineKeyboardMarkup([back]))
        return
    rows = [[InlineKeyboardButton(f"👥 {g['name']}", callback_data=f"viewjoin:{g['id']}")]
            for g in groups]
    rows.append(back)
    await q.edit_message_text(i18n.t("ws.which_group", lang),
                               reply_markup=InlineKeyboardMarkup(rows))


async def on_onboard(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    choice = q.data.split(":", 1)[1]
    uid = q.from_user.id
    lang = await user_lang(uid)

    if choice == "personal":
        ws = await db.get_or_create_personal_workspace(
            uid, i18n.t("ws.personal_name", lang))
        ctx.user_data["workspace_id"] = ws["id"]
        await q.edit_message_text(i18n.t("onb.personal_ok", lang))
        await q.message.reply_text(
            i18n.t("menu.open_title", lang),
            reply_markup=main_menu_kb(uid, ws, q.message.chat.type == "private", lang))
        return

    if choice == "home":
        await q.edit_message_text(i18n.t("onb.welcome", lang), parse_mode=ParseMode.HTML,
                                  reply_markup=onboard_kb(lang))
        return

    if choice == "group":
        await q.edit_message_text(i18n.t("onb.who", lang),
                                   reply_markup=group_role_kb(lang))
        return

    if choice == "group_member":
        await send_group_picker(q, "onboard:group")
        return

    # Joy almashtirish ro'yxatidan kelgan bo'lsa — o'sha yerga, aks holda
    # boshlang'ich ekranga (194).
    back = [InlineKeyboardButton(i18n.t("menu.back", lang), callback_data=onboard_back_cb(ctx))]

    bot_username = ctx.bot.username
    mention = f"@{bot_username}" if bot_username else "@bot"

    if choice == "channel":
        await q.edit_message_text(
            i18n.t("onb.channel_steps", lang, mention=mention),
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
                i18n.t("onb.btn_add_channel", lang),
                url=add_to_chat_url(bot_username, "channel"))], back]))
        return

    # choice == "group_owner"
    # Kanal ham shu ekranda eslatiladi — foydalanuvchi "guruhim bor"
    # tugmasini bosgan bo'lsa ham, aslida kanali bo'lishi mumkin.
    await q.edit_message_text(
        i18n.t("onb.owner_steps", lang, mention=mention)
        + i18n.t("ch.steps", lang, mention=mention),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
            i18n.t("onb.btn_add_group", lang),
            url=add_to_chat_url(bot_username, "group"))], back]))


async def on_join_group(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    await send_group_picker(q, onboard_back_cb(ctx))


def _picker_back_kb(lang: str | None) -> InlineKeyboardMarkup:
    """Guruh tanlashdagi rad javoblari ostida — ro'yxatga qaytish (194)."""
    return InlineKeyboardMarkup([[InlineKeyboardButton(i18n.t("menu.back", lang),
                                                       callback_data="joingroup")]])


async def on_view_join(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    wid = int(q.data.split(":", 1)[1])
    uid = q.from_user.id
    lang = await user_lang(uid)
    ws = await db.get_workspace(wid)
    if not ws or ws["type"] != "group" or not ws["group_chat_id"]:
        await q.edit_message_text(i18n.t("ws.group_not_found", lang),
                                   reply_markup=_picker_back_kb(lang))
        return
    try:
        member = await ctx.bot.get_chat_member(ws["group_chat_id"], uid)
        is_member = member.status not in ("left", "kicked")
    except Exception:
        is_member = False
    if not is_member:
        await q.edit_message_text(i18n.t("ws.not_member", lang, name=ws["name"]),
                                   reply_markup=_picker_back_kb(lang))
        return
    await db.add_group_viewer(uid, wid)
    ctx.user_data["workspace_id"] = wid
    await q.edit_message_text(i18n.t("ws.joined", lang, name=ws["name"]))
    await q.message.reply_text(
        i18n.t("menu.open_title", lang),
        reply_markup=main_menu_kb(uid, ws, q.message.chat.type == "private", lang))


async def get_ws_or_prompt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Workspace'ni aniqlaydi. Topilmasa mos xabar/tanlov/onboarding ko'rsatadi va
    None qaytaradi — chaqiruvchi shu holda darhol return qilishi kerak."""
    ws = await resolve_workspace(update, ctx)
    if ws is not None:
        return ws
    chat = update.effective_chat
    if chat.type in ("group", "supergroup"):
        await update.effective_message.reply_text(
            i18n.t("ws.not_registered", await user_lang(update.effective_user.id)))
        return None

    uid = update.effective_user.id
    owned = await db.get_owned_group_workspaces(uid)
    personal = await db.get_personal_workspace(uid)
    viewer_links = await db.get_group_viewer_workspaces(uid)
    if owned or personal or viewer_links:
        await send_workspace_switcher(update, ctx)
    else:
        await send_onboarding(update, ctx)
    return None


async def on_workspace_pick(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    wid = int(q.data.split(":", 1)[1])
    uid = q.from_user.id
    ws = await db.get_workspace(wid)
    lang = await user_lang(uid)
    allowed = ws and (is_admin(uid) or ws["owner_id"] == uid or await db.is_group_viewer(uid, wid))
    if not allowed:
        await q.edit_message_text(i18n.t("man.no_right", lang))
        return
    ctx.user_data["workspace_id"] = wid
    await q.edit_message_text(i18n.t("ws.picked", lang, name=ws["name"]))
    await q.message.reply_text(
        i18n.t("menu.open_title", lang),
        reply_markup=main_menu_kb(uid, ws, q.message.chat.type == "private", lang))


async def on_switch(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    # Joriy joy ENDI o'chirilmaydi (193): yangisi tanlanganda (`ws:`)
    # o'zi almashadi, "◀️ Ortga" esa joriy joy menyusiga qaytaradi.
    await send_workspace_switcher(update, ctx, back=bool(ctx.user_data.get("workspace_id")))


# `tracker.provider` bilan AYNAN bir xil edi — bitta joy qoldi (191).
provider_for = tracker.provider


async def safe_last_price(market: str, symbol: str, fresh: bool = False):
    """Narx manbasi javob bermasa None qaytaradi, xato ko'tarmaydi —
    aks holda birjadagi bir soniyalik uzilish /open yoki signal ko'rinishini
    butunlay yiqitardi."""
    try:
        return await provider_for(market).last_price(symbol, fresh=fresh)
    except Exception:
        log.warning("Narx olinmadi (%s %s)", market, symbol, exc_info=True)
        return None


def fmt_price(x: float) -> str:
    if x >= 1000:
        return f"{x:,.2f}".rstrip("0").rstrip(".")
    if x >= 1:
        return f"{x:.4f}".rstrip("0").rstrip(".")
    return f"{x:.8f}".rstrip("0").rstrip(".")


def lev(x) -> int:
    """225: signal/qoralamaning leveraji (spot — 1). `pnl_pct` bazada doim 1x;
    ko'rsatish va pul hisobida `pnl * lev(sig)`."""
    try:
        v = x.get("leverage")
    except Exception:
        v = None
    return int(v) if v and int(v) > 1 else 1


def wsx(ws, x):
    """226: futures signal (leveraj > 1) uchun workspace'ning FUTURES
    depoziti bilan ko'rinishi — hajm, bo'sh/band pul shu bilan hisoblanadi.
    Spot signalda ws o'zgarishsiz qaytadi."""
    if ws is None or lev(x) <= 1:
        return ws
    d = dict(ws)
    d["deposit"] = ws["fut_deposit"]
    d["_fut"] = True
    return d


def is_fut(x) -> bool:
    return lev(x) > 1


def lev_tag(x) -> str:
    n = lev(x)
    return f"⚡ {n}x " if n > 1 else ""


def draft_text(d: dict, sig_id: int | None = None, lang: str | None = None) -> str:
    """Signal kartasi. `lang` — GURUH tili (`ws_lang`), chunki bu matn
    guruhga ketadi; ko'rikda ham ayni shu matn ko'rsatiladi ("tasdiqlasangiz
    shu ko'rinishda yuboriladi" va'dasi buzilmasin)."""
    e, sl, tps = d["entry"], d.get("sl"), d.get("tps") or []
    arrow = i18n.t("side.long" if d["side"] == "LONG" else "side.short", lang)
    tag = {"forex": "💱 ", "stock": "📈 "}.get(d.get("market"), "")
    L = lev(d)
    head = f"{tag}📊 <b>#{d['symbol']}</b>  {arrow}"
    if L > 1:
        head += f"  <b>⚡ Futures {L}x</b>"
    if sig_id:
        head += f"  <code>#{sig_id}</code>"
    entry_note = i18n.t("sig.entry_now", lang) if d.get("entry_mode") == "market" else ""
    lines = [head, "",
             f"{i18n.t('sig.entry', lang)}: <b>{fmt_price(e)}</b>{entry_note}"]
    if sl is None:
        # TP/SL hali kiritilmagan — limit to'lgach so'raladi (foydalanuvchi:
        # "boshida faqat limitni kiritamiz, TP/SL limit aktivlashgandan
        # keyin so'ralsin"). R:R hali hisoblab bo'lmaydi. 582: market signal TP/SL'siz ham bo'lishi mumkin.
        lines.append(i18n.t("sig.tpsl_later" if d.get("entry_mode") == "limit" else "sig.tpsl_none", lang))
        liq = parsing.liq_price(d["side"], e, L)
        if liq is not None:
            lines.append(f"💥 {i18n.t('sig.liq', lang)}: <b>{fmt_price(liq)}</b>")
        return "\n".join(lines)
    risk = abs(e - sl) / e * 100
    reward = abs(tps[-1] - e) / e * 100 if tps else 0      # 582: faqat SL (TP'siz) signal
    rr = reward / risk if risk else 0
    for i, t in enumerate(tps, 1):
        pct = abs(t - e) / e * 100 * L
        lines.append(f"🎯 TP{i}: <b>{fmt_price(t)}</b>  <i>(+{pct:.2f}%)</i>")
    lines += [
        f"🛑 {i18n.t('sig.stop', lang)}: <b>{fmt_price(sl)}</b>  <i>(-{risk * L:.2f}%)</i>",
    ]
    liq = parsing.liq_price(d["side"], e, L)
    if liq is not None:
        lines.append(f"💥 {i18n.t('sig.liq', lang)}: <b>{fmt_price(liq)}</b>")
    if tps:
        lines += ["", f"{i18n.t('sig.rr', lang)}: <b>1:{rr:.2f}</b>"]
    return "\n".join(lines)


# ─────────────────────────── Asosiy menyu ───────────────────────────

def web_page_url(ws) -> str | None:
    """Guruhning ochiq sahifasi havolasi. Sahifa `/top` bilan AYNI darvozadan
    o'tgan guruhlardagina mavjud — aks holda None qaytariladi va tugma umuman
    ko'rsatilmaydi (bosilib 404 olishdan ko'ra shunisi to'g'ri)."""
    if not config.WEB_URL or ws["type"] != "group":
        return None
    if not (ws["public"] and ws["public_approved"] and not ws["archived"]):
        return None
    if not channel_top_ok(ws):
        return None
    return f"{config.WEB_URL}/app?g={ws['id']}"   # 252: yangi sahifa


def channel_top_ok(ws) -> bool:
    """208: kanal reytingga faqat `TOP_CHANNEL_MIN_MEMBERS` obunachidan keyin
    chiqadi — `db._top_gate()` bilan AYNI shart (Python tomonda)."""
    return (not ws.get("is_channel")
            or (ws.get("member_count") or 0) >= config.TOP_CHANNEL_MIN_MEMBERS)


async def refresh_member_count(bot, ws_id: int, chat_id) -> int | None:
    """Telegram'dan obunachilar sonini olib bazaga yozadi (208). Xatoda
    None — eski qiymat o'zgarmaydi."""
    try:
        n = await bot.get_chat_member_count(chat_id)
    except Exception as ex:
        log.warning("Obunachilar soni olinmadi (ws=%s): %s", ws_id, type(ex).__name__)
        return None
    await db.set_member_count(ws_id, n)
    return n


async def df_tour_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """216: Dip Funded turniri reytingini olib bazaga yozadi — veb (kalitsiz)
    va bot menyusi shu nusxadan o'qiydi. Xatoda eski nusxa qoladi."""
    if not dipfunded.enabled():
        return
    try:
        data = await dipfunded.fetch_tour(20)
    except Exception as ex:
        log.warning("Dip Funded turniri olinmadi: %s", ex)
        return
    await db.set_setting(dipfunded.TOUR_KEY, json.dumps(data))


_RL_TASK: asyncio.Task | None = None


async def cmd_result_search(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """236: /natijaqidir — eski yopilgan savdolarning natija postini FAQAT
    super-admin so'raganda qidiradi (210). Avtomatik sikl olib tashlandi:
    qidiruv xabarlarni xizmat chatiga forward qilib o'chiradi, admin
    chatida bu "o'z-o'zidan kelib o'chayotgan xabarlar" bo'lib ko'rinardi."""
    global _RL_TASK
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    if _RL_TASK and not _RL_TASK.done():
        await update.message.reply_text("⏳ Qidiruv allaqachon ketyapti.")
        return
    resultlink._dump_override = None if config.RESULTLINK_CHAT_ID else update.effective_chat.id
    await update.message.reply_text(
        "🔎 Eski natija postlari qidirilmoqda. Shu paytda bu chatda xabarlar "
        "qisqa paydo bo'lib o'chadi — bu qidiruv. Tugagach xabar beraman.")

    async def _go(chat_id: int) -> None:
        done = found = idle = 0
        try:
            for _ in range(2000):
                d, f = await resultlink.run(ctx.bot)
                done += d
                found += f
                if not await db.result_link_targets(1):
                    break
                idle = idle + 1 if d == 0 else 0
                if idle >= 5:
                    break
                await asyncio.sleep(5 if d == 0 else 1)
        except Exception:
            log.exception("Natija posti qidiruvida xato")
        finally:
            resultlink._dump_override = None
        left = len(await db.result_link_targets(1000))
        await ctx.bot.send_message(
            chat_id, f"✅ Qidiruv tugadi: {done} ta signal ko'rildi, {found} ta natija posti "
                     f"topildi. Qolgani: {left}.")

    _RL_TASK = asyncio.create_task(_go(update.effective_chat.id))


async def app_action_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """238: Mini App amallari navbati (veb servis yozadi). Har amal botdagi
    tugma bilan AYNI funksiya orqali bajariladi: huquq, guruhga xabar,
    depozit, natija kartasi — hammasi bir xil."""
    try:
        rows = await db.app_action_take()
    except Exception:
        log.exception("Mini App amallari olinmadi")
        return
    for a in rows:
        try:
            ok, res = await _app_exec(ctx, a)
        except Exception as ex:
            log.exception("Mini App amali xato (#%s)", a["id"])
            ok, res = False, f"{type(ex).__name__}"
        await db.app_action_done(a["id"], ok, res)


class _DM:
    """Bot so'rovlari (`message.reply_text`) uchun odamning shaxsiy chati."""
    def __init__(self, bot, uid: int):
        self._bot, self._uid = bot, uid

    async def reply_text(self, text, **kw):
        return await self._bot.send_message(self._uid, text, **kw)


async def _app_newsig(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """258: Mini App'dan yangi signal — botdagi sehrgar bilan AYNI tekshiruvlar
    (juftlik birjada, narx, `parsing.validate`, huquq) va AYNI post."""
    try:
        f = json.loads(a["args"] or "{}")
        ws = await db.get_workspace(int(f["ws"]))
    except Exception:
        return False, i18n.t("man.bad_format", lang)
    if not ws or not await can_submit_signal(ctx.bot, uid, ws):
        return False, i18n.t("man.no_right", lang)
    raw = re.sub(r"[^A-Za-z0-9/]", "", str(f.get("sym") or "")).upper()
    if not raw:
        return False, i18n.t("app.ns_sym", lang)
    sym, market = await resolve_symbol([raw, raw + config.QUOTE if not raw.endswith(config.QUOTE) else raw])
    if not sym:
        return False, i18n.t("app.ns_nosym", lang, s=html.escape(raw))
    fut = f.get("kind") == "fut"
    lev = None
    if fut:
        try:
            lev = int(f.get("lev") or 0)
        except (TypeError, ValueError):
            lev = 0
        if not 1 < lev <= 125:
            return False, i18n.t("app.ns_lev", lang)
    side = "SHORT" if f.get("side") == "SHORT" else "LONG"
    if not fut and market == "crypto":
        side = "LONG"            # 231: spot kriptoda faqat LONG
    mode = "market" if f.get("mode") == "market" else "limit"
    if mode == "market":
        entry = await safe_last_price(market, sym, fresh=True)
        if not entry:
            return False, i18n.t("man.add_no_price", lang)
    else:
        try:
            entry = float(f.get("entry"))
        except (TypeError, ValueError):
            return False, i18n.t("app.ns_entry", lang)
    # 582: TP/SL majburiy emas — ikkalasi ham bo'lmasa signal `sl=None, tps=[]` (limit sehrgaridagi kabi; kuzatuv
    # faqat likvidatsiyani tekshiradi, TP/SL keyin «TP/SL» amali bilan qo'shiladi). Faqat SL — mumkin. TP bo'lsa SL ham kerak.
    try:
        sl = float(f.get("sl")) if f.get("sl") not in (None, "", 0) else None
        tps = [float(x) for x in (f.get("tps") or []) if float(x) > 0]
    except (TypeError, ValueError):
        return False, i18n.t("man.bad_format", lang)
    if sl is not None and sl <= 0:
        sl = None
    if tps and sl is None:
        return False, i18n.t("app.ns_tp_nosl", lang)
    tps = sorted(set(tps), reverse=(side == "SHORT"))
    d = {"symbol": sym, "side": side, "entry": entry, "sl": sl, "tps": tps,
         "market": market, "entry_mode": mode, "leverage": lev}
    err = parsing.validate(d, lang) if sl is not None else (i18n.t("err.positive", lang) if entry <= 0 else None)
    if err:
        return False, err
    # 281: taymfreym ilovada tanlanadi (sehrgardagi kabi), standart 1h.
    tf = f.get("tf") if f.get("tf") in TF_CHOICES else "1h"
    # 369: "Tekshirish" — botdagi kabi: avval qoralama ko'rsatiladi, keyin "Yuborish" bilan e'lon.
    # Bu yerda faqat tekshiruvdan o'tgan, normallangan qiymatlar qaytadi — hech narsa post qilinmaydi.
    if f.get("dry"):
        price = await safe_last_price(market, sym)
        return True, json.dumps({"sym": sym, "side": side, "entry": entry, "sl": sl, "tps": tps, "lev": lev,
                                 "mode": mode, "market": market, "tf": tf, "ws": ws["name"],
                                 "price": float(price) if price else None})
    # Guruh posti uchun bot grafigi (sehrgardagi "📈 Bot grafikni aniqlasin").
    photo = None
    try:
        buf = await asyncio.wait_for(chart.setup_chart(d, ws["name"], ctx.bot.username, tf=tf), 12)
        photo = buf.getvalue() if buf else None
    except Exception:
        log.warning("Mini App signali: grafik yasalmadi", exc_info=True)
    try:
        ch = await ctx.bot.get_chat(uid)
        uname, fname = ch.username, ch.first_name
    except Exception:
        uname = fname = None
    sig_id = await publish_signal(ctx, ws, d, uid, uname, fname, chart_tf=tf, photo=photo)
    msg = i18n.t("app.ns_ok", lang, sid=sig_id, sym=sym)
    # Hajm (summa) — berilgan bo'lsa va egasi bo'lsa, bo'sh depozitdan oshmasa.
    w = wsx(ws, d)
    try:
        amount = float(f.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0
    sig_row = await db.get_signal(sig_id)
    if ws["type"] == "personal" and sig_row and await tournament.register_signal(sig_row):
        await ask_tourney_amount(_DM(ctx.bot, uid), sig_row, uid, lang)
    elif amount > 0 and w["deposit"] is not None and can_manage(uid, ws):
        _dep, _busy, free = await free_deposit(w, sig_id)
        if amount <= free + 1e-9:
            await _save_alloc(sig_row, w, amount)
        else:
            msg += "\n" + i18n.t("app.size_over", lang, free=free)
    return True, msg


async def _app_refshare(ctx, uid: int, lang) -> tuple[bool, str]:
    """259: taklif posti (rasm + matn + "Botni ochish" tugmasi) — Mini App
    `shareMessage` orqali ulashadi (Bot API `savePreparedInlineMessage`)."""
    _code, link = await referral_token(uid, ctx.bot.username)
    if not link or not config.WEB_URL:
        return False, i18n.t("ref.no_link", lang)
    from telegram import InlineQueryResultPhoto
    import uuid as _uuid
    res = InlineQueryResultPhoto(
        id=_uuid.uuid4().hex[:32], photo_url=f"{config.WEB_URL}/invite.jpg?v=2",
        thumbnail_url=f"{config.WEB_URL}/invite.jpg?v=2", photo_width=1280, photo_height=800,
        caption=i18n.t("ref.share_caption", lang), parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
            i18n.t("ref.share_btn", lang), url=link, api_kwargs={"style": "success"})]]))
    try:
        pm = await ctx.bot.save_prepared_inline_message(
            user_id=uid, result=res, allow_user_chats=True, allow_group_chats=True,
            allow_channel_chats=True)
    except Exception as e:
        log.warning("Taklif posti tayyorlanmadi: %s", e)
        return False, json.dumps({"link": link})
    return True, json.dumps({"id": pm.id, "link": link})


async def _app_ref(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """258: taklif (referal) — kod, havola, son; o'z kodini tanlash."""
    count = await db.count_referrals(uid)
    if a["action"] == "refcode":
        try:
            code = str(json.loads(a["args"] or "{}").get("code") or "").strip().lstrip("@")
        except Exception:
            code = ""
        if not can_pick_ref_code(uid, count):
            return False, i18n.t("ref.locked", lang)
        err = validate_ref_code(code, lang)
        if err:
            return False, err
        try:
            ok = await db.set_custom_ref_code(uid, code)
        except Exception:
            log.exception("Taklif kodi saqlanmadi (%s)", uid)
            return False, i18n.t("ref.save_failed", lang)
        if not ok:
            return False, i18n.t("ref.taken", lang)
    code, link = await referral_token(uid, ctx.bot.username)
    return True, json.dumps({"code": code, "link": link, "count": count,
                             "dip": await db.dip_balance(uid), "dip_per": config.DIP_PER_REF,
                             "dip_min": config.DIP_MIN_OUT, "dip_pend": await db.dip_pending(uid),
                             "dip_fee": config.DIP_USDT_FEE_PCT, "dip_df": dipfunded.enabled(),
                             "can_pick": can_pick_ref_code(uid, count),
                             "need": max(0, config.REF_CUSTOM_MIN - count),
                             "min": REF_CODE_MIN, "max": REF_CODE_MAX})


# 266: USDT faqat BEP20 (BNB Smart Chain) orqali to'lanadi.
USDT_NETS = {"BEP20": re.compile(r"^0x[0-9a-fA-F]{40}$")}


async def _dip_who(ctx, uid: int) -> str:
    try:
        ch = await ctx.bot.get_chat(uid)
        who = html.escape(ch.full_name or str(uid)) + (f" (@{ch.username})" if ch.username else "")
    except Exception:
        who = str(uid)
    return f'<a href="tg://user?id={uid}">{who}</a> · <code>{uid}</code>'


async def _dip_admins(ctx, text: str, kb=None) -> None:
    for admin in config.ADMIN_IDS:
        try:
            await ctx.bot.send_message(admin, text, parse_mode=ParseMode.HTML, reply_markup=kb,
                                       disable_web_page_preview=True)
        except Exception as e:
            log.warning("DIP xabari adminga yuborilmadi (%s): %s", admin, e)


async def _dip_df_send(ctx, wid: int, uid: int, amount: float, lang, to: str | None = None) -> tuple[bool, str]:
    """264: Dip Funded'ga o'tkazish. DF tomonda `ref`=wid bo'yicha idempotent —
    tarmoq xatosida qayta urinish ikki marta yozmaydi. Natija (ok, matn):
    ok=None — noaniq (so'rov kutilmoqda qoladi, admin qayta urinadi)."""
    try:
        r = await dipfunded.dip_credit(uid, wid, amount, to)
    except dipfunded.ApiError as e:
        if e.code != "no_user":
            log.warning("DIP Dip Funded'ga o'tmadi (#%s): %s", wid, e)
            return None, i18n.t("dip.df_later", lang)
        await db.dip_withdraw_finish(wid, False)          # 265: qabul qiluvchi yo'q — qaytaramiz
        return False, i18n.t("dip.no_user", lang)
    except dipfunded.NotLinked:
        await db.dip_withdraw_finish(wid, False)          # DF hech narsa yozmagan — qaytaramiz
        return False, i18n.t("dip.df_nolink", lang, url=dipfunded.site_url("/dashboard"))
    except Exception as e:
        log.warning("DIP Dip Funded'ga o'tmadi (#%s): %s", wid, e)
        return None, i18n.t("dip.df_later", lang)
    await db.dip_withdraw_finish(wid, True)
    if to:
        return True, i18n.t("dip.dfto_done", lang, n=f"{amount:g}", name=html.escape(str(r.get("name") or "")),
                            id=html.escape(str(r.get("id") or "")))
    return True, i18n.t("dip.df_done", lang, n=f"{amount:g}", bal=f"{float(r.get('balance') or 0):g}")


async def _app_diplook(uid: int, a) -> tuple[bool, str]:
    """265: Dip Funded'da qabul qiluvchini topish (ID yoki username) — JSON."""
    try:
        to = str(json.loads(a["args"] or "{}").get("to") or "").strip()
    except Exception:
        to = ""
    if not to or len(to) > 40 or not dipfunded.enabled():
        return False, json.dumps({"code": "no_user"})
    try:
        r = await dipfunded.dip_lookup(to)
    except dipfunded.ApiError as e:
        return False, json.dumps({"code": e.code or "err"})
    except Exception:
        return False, json.dumps({"code": "off"})
    return True, json.dumps({"name": r.get("name"), "id": r.get("id"), "to": to})


async def _app_dipout(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """263/264: DIP tokenlarni chiqarish — faqat balans `DIP_MIN_OUT` (1000)
    dan oshganda. Ikki yo'l: 'df' — Dip Funded DIP balansiga (darhol, API
    orqali, komissiyasiz); 'usdt' — hamyonga, tokenlardan `DIP_USDT_FEE_PCT`
    (10%) komissiya olib qolinadi, adminlar qo'lda to'laydi."""
    try:
        f = json.loads(a["args"] or "{}")
    except Exception:
        f = {}
    dest = f.get("dest")
    net = str(f.get("net") or "").upper()
    addr = str(f.get("addr") or "").strip()
    if dest in ("df", "dfto"):
        if not dipfunded.enabled():
            return False, i18n.t("dip.df_later", lang)
        if dest == "dfto" and not (0 < len(addr) <= 40):
            return False, i18n.t("dip.no_user", lang)
    elif dest == "usdt":
        if net not in USDT_NETS:
            return False, i18n.t("dip.bad_addr", lang)
        if not USDT_NETS[net].match(addr):
            return False, i18n.t("dip.bad_addr", lang)
    else:
        return False, "?"
    fee_pct = config.DIP_USDT_FEE_PCT if dest == "usdt" else 0
    r = await db.dip_withdraw_request(uid, config.DIP_MIN_OUT, dest,
                                      net if dest == "usdt" else None,
                                      addr if dest in ("usdt", "dfto") else None, fee_pct)
    if r == "pending":
        return False, i18n.t("dip.out_pending", lang)
    if r == "low":
        return False, i18n.t("dip.out_low", lang, min=f"{config.DIP_MIN_OUT:g}",
                             bal=f"{await db.dip_balance(uid):g}")
    wid, amount, fee = r
    who = await _dip_who(ctx, uid)
    if dest in ("df", "dfto"):
        to = addr if dest == "dfto" else None
        ok, msg = await _dip_df_send(ctx, wid, uid, amount, lang, to)
        whom = f"\nKimga: <code>{html.escape(to)}</code>" if to else ""
        if ok:
            await _dip_admins(ctx, f"💎 DIP → Dip Funded #{wid}\nKim: {who}{whom}\nSumma: <b>{amount:g} DIP</b> — avtomatik o'tkazildi ✅")
        elif ok is None:
            await _dip_admins(ctx, f"⚠️ <b>DIP → Dip Funded #{wid}</b> o'tmadi (Dip Funded javob bermadi)\n"
                                   f"Kim: {who}{whom}\nSumma: <b>{amount:g} DIP</b>", InlineKeyboardMarkup([[
                InlineKeyboardButton("🔁 Qayta o'tkazish", callback_data=f"dipw:retry:{wid}", api_kwargs={"style": "primary"}),
                InlineKeyboardButton("❌ Rad etish", callback_data=f"dipw:no:{wid}", api_kwargs={"style": "danger"})]]))
        return bool(ok), msg
    usdt = (amount - fee) / 100
    text = (f"💵 <b>DIP → USDT so'rovi #{wid}</b>\n"
            f"Kim: {who}\n"
            f"Tokenlar: <b>{amount:g} DIP</b> (komissiya {fee:g} DIP = {fee_pct:g}%)\n"
            f"To'lanadi: <b>{usdt:,.2f} USDT</b> · {net}\n"
            f"Hamyon: <code>{html.escape(addr)}</code>\n"
            f"Taklif qilganlari: {await db.count_referrals(uid)}")
    await _dip_admins(ctx, text, InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ To'landi", callback_data=f"dipw:ok:{wid}", api_kwargs={"style": "success"}),
        InlineKeyboardButton("❌ Rad etish", callback_data=f"dipw:no:{wid}", api_kwargs={"style": "danger"})]]))
    return True, i18n.t("dip.usdt_sent", lang, usdt=f"{usdt:,.2f}", net=net, fee=f"{fee:g}")


async def on_dip_withdraw(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """263/264: admin qarori — USDT to'landi / rad etish / Dip Funded'ga qayta urinish."""
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await q.answer()
        return
    _, act, wid = q.data.split(":")
    wid = int(wid)
    w = await db.dip_withdrawal(wid)
    if not w or w["status"] != "pending":
        await q.answer("Allaqachon hal qilingan", show_alert=True)
        return
    ulang = await user_lang(w["user_id"])
    amount = float(w["amount"])
    if act == "retry":
        ok, msg = await _dip_df_send(ctx, wid, w["user_id"], amount, ulang,
                                     w["address"] if w["dest"] == "dfto" else None)
        if ok is None:
            await q.answer("Dip Funded hali javob bermayapti", show_alert=True)
            return
        await q.answer("OK")
        mark = "✅ O'tkazildi" if ok else "❌ O'tmadi (Telegram ulanmagan / qabul qiluvchi yo'q) — DIP qaytarildi"
        try:
            await q.edit_message_text(q.message.text_html + f"\n\n<b>{mark}</b>", parse_mode=ParseMode.HTML)
        except Exception:
            pass
        try:
            await ctx.bot.send_message(w["user_id"], msg, parse_mode=ParseMode.HTML)
        except Exception:
            pass
        return
    r = await db.dip_withdraw_finish(wid, act == "ok")
    if not r:
        await q.answer("Allaqachon hal qilingan", show_alert=True)
        return
    await q.answer("OK")
    mark = ("✅ To'landi" if act == "ok" else "❌ Rad etildi")
    try:
        await q.edit_message_text(q.message.text_html + f"\n\n<b>{mark}</b>", parse_mode=ParseMode.HTML)
    except Exception:
        pass
    if act == "ok" and r["dest"] == "usdt":
        text = i18n.t("dip.usdt_done", ulang, usdt=f"{(amount - float(r['fee'])) / 100:,.2f}",
                      net=r["network"] or "", addr=html.escape(r["address"] or ""))
    else:
        text = i18n.t("dip.out_done" if act == "ok" else "dip.out_rejected", ulang, n=f"{amount:g}")
    try:
        await ctx.bot.send_message(r["user_id"], text, parse_mode=ParseMode.HTML)
    except Exception:
        pass


async def resolve_task_chat(bot, target: str) -> tuple[int | None, str | None, str]:
    """299: kanal/guruh (@username yoki t.me/...) → (chat_id, nomi, holat). chat_id faqat bot
    o'sha yerda ADMIN bo'lsa qaytadi — aks holda obunani tekshirib bo'lmaydi.
    holat: 'ok' | 'not_admin' | 'not_found'."""
    shown, _url = _place_target(target or "")
    if not shown.startswith("@"):
        return None, None, "not_found"
    try:
        ch = await bot.get_chat(shown)
    except Exception:
        return None, None, "not_found"
    try:
        me = await bot.get_chat_member(ch.id, bot.id)
        if me.status in ("administrator", "creator"):
            return ch.id, ch.title or shown, "ok"
    except Exception:
        pass
    return None, ch.title or shown, "not_admin"


async def verify_tasks_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """299: bot keyinroq admin qilingan kanal/guruh vazifalarini tekshiriladigan qiladi."""
    try:
        rows = await db.dip_tasks_unverified()
    except Exception:
        log.exception("Earn: tekshirilmagan vazifalar o'qilmadi")
        return
    for r in rows:
        cid, _title, st = await resolve_task_chat(ctx.bot, r["url"])
        if cid:
            await db.dip_task_set_chat(r["id"], cid)
            log.info("Earn: #%s endi tekshiriladi (bot admin)", r["id"])


async def _dw_task(uid: int, lang, t_, a) -> tuple[bool, str]:
    """354: "Delta Wear'dan kiyim xarid qiling" — xarid Delta Wear'da tekshiriladi
    (Telegram ID / do'kon botidagi telefon; bo'lmasa buyurtma raqami + telefon).
    Bitta buyurtma faqat bitta odamga (`dwclaim:<order>`), vazifa odamga bir marta."""
    try:
        f = json.loads(a["args"] or "{}")
    except ValueError:
        f = {}
    try:
        oid = int(f.get("order")) if f.get("order") else None
    except (TypeError, ValueError):
        oid = None
    phone = re.sub(r"\D", "", str(f.get("phone") or ""))[:15] or None
    try:
        orders = await deltawear.purchases(uid, oid, phone)
    except deltawear.Unavailable as e:
        log.warning("Delta Wear tekshiruvi: %s", e)
        return False, i18n.t("dw.unav", lang)
    if not orders:
        return False, ("DWNEED:" if not (oid and phone) else "") + i18n.t(
            "dw.need" if not (oid and phone) else "dw.not_found", lang)
    for o in orders:
        key = f"dwclaim:{int(o['id'])}"
        who = await db.get_setting(key)
        if who and who != str(uid):
            continue
        reward = float(t_["reward"])
        if not await db.dip_task_complete(t_["id"], uid, reward):
            return False, i18n.t("earn.already", lang)
        await db.set_setting(key, str(uid))
        log.info("Delta Wear xaridi tasdiqlandi: uid=%s buyurtma #%s", uid, o["id"])
        return True, i18n.t("earn.got", lang, n=f"{reward:g}", bal=f"{await db.dip_balance(uid):g}")
    return False, i18n.t("dw.claimed", lang)


async def ensure_dw_task(ctx) -> None:
    """354: Earn'da Delta Wear vazifasi bo'lsin (kalit bor bo'lsa) — bir marta yaratiladi."""
    if not deltawear.enabled():
        return
    try:
        if any(t_["kind"] == "dw" for t_ in await db.dip_tasks_all()):
            return
        tid = await db.dip_task_add("dw", "Delta Wear", "https://deltawear.co", None,
                                    config.DELTAWEAR_REWARD,
                                    note="Delta Wear'dan kiyim xarid qiling — xarid tasdiqlangach "
                                         f"{config.DELTAWEAR_REWARD:g} DIP")
        log.info("Earn: Delta Wear vazifasi yaratildi (#%s)", tid)
    except Exception:
        log.warning("Delta Wear vazifasi yaratilmadi", exc_info=True)


BN_REF_URL = "https://www.binanceuz.co/join?ref=MAMURJON"
BN_TASK_REWARD = 300.0
BN_TASK_NOTE = ("O'zbekistondagi yagona qonuniy birja: haqiqiy aksiyalar va kripto savdosi. "
                "Havola orqali ro'yxatdan o'ting va UID raqamingizni yuboring")


async def ensure_bn_task(ctx) -> None:
    """592: Earn'da Binance Uzbekistan (referal) vazifasi — bir marta yaratiladi, logotip bilan.
    593: foydalanuvchi UID yuboradi, admin tasdiqlaydi (Binance UZ'da referal API yo'q)."""
    try:
        old = await db.get_setting("bn_task_id")
        if old:                                         # bir marta (o'chirilsa ham qayta yaratilmaydi)
            # 619: «$100 bonus» olib tashlandi — mavjud vazifa izohi bir marta yangilanadi
            if not await db.get_setting("bn_task_note2"):
                await db.dip_task_set_note(int(old), BN_TASK_NOTE)
                await db.set_setting("bn_task_note2", "1")
            return
        tid = await db.dip_task_add("bnuid", "Binance Uzbekistan", BN_REF_URL, None, BN_TASK_REWARD, note=BN_TASK_NOTE)
        try:
            with open(os.path.join(_ANNOUNCE_DIR, "bn_logo.png"), "rb") as f:
                await db.dip_task_set_logo(tid, f.read())
        except Exception:
            log.warning("Binance vazifasi logotipi qo'yilmadi", exc_info=True)
        await db.set_setting("bn_task_id", str(tid))
        log.info("Earn: Binance Uzbekistan vazifasi yaratildi (#%s)", tid)
    except Exception:
        log.warning("Binance vazifasi yaratilmadi", exc_info=True)


async def _bn_task(ctx, uid: int, lang, t_, a) -> tuple[bool, str]:
    """593: Binance UZ — UID yuboriladi; bitta UID — bitta odam (`bnclaim:<UID>`), kutilayotgan
    so'rov `bnpend:<uid>`. Adminlarga ✅/❌ tugmali xabar, tasdiqlansa DIP beriladi."""
    try:
        f = json.loads(a["args"] or "{}")
    except ValueError:
        f = {}
    rw = f"{float(t_['reward']):g}"
    if any(r["id"] == t_["id"] and r["done"] for r in await db.dip_tasks_for(uid)):
        return False, i18n.t("earn.already", lang)
    if await db.get_setting(f"bnpend:{uid}"):
        return False, i18n.t("bn.pend", lang, n=rw)
    buid = re.sub(r"\s", "", str(f.get("buid") or ""))
    if not buid:
        return False, "BNNEED:" + i18n.t("bn.need", lang)
    if not re.fullmatch(r"\d{6,12}", buid):
        return False, "BNNEED:" + i18n.t("bn.bad", lang)
    who = await db.get_setting(f"bnclaim:{buid}")
    if who and who != str(uid):
        return False, "BNNEED:" + i18n.t("bn.used", lang)
    await db.set_setting(f"bnclaim:{buid}", str(uid))
    await db.set_setting(f"bnpend:{uid}", f"{t_['id']}:{buid}")
    u = await db.get_user(uid)
    nm = html.escape((u["first_name"] if u and u["first_name"] else None) or str(uid), quote=False)
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"bnok:{uid}"),
                                InlineKeyboardButton("❌ Rad etish", callback_data=f"bnno:{uid}")]])
    for adm in sorted(config.ADMIN_IDS):
        try:
            await ctx.bot.send_message(
                adm, f"🟡 <b>Binance UZ UID</b>\nFoydalanuvchi: <a href=\"tg://user?id={uid}\">{nm}</a> (<code>{uid}</code>)\n"
                     f"UID: <code>{buid}</code>\nMukofot: {rw} DIP\n\nReferal kabinetida shu UID borligini tekshiring.",
                parse_mode=ParseMode.HTML, reply_markup=kb)
        except Exception:
            log.warning("Binance UID adminga yuborilmadi (%s)", adm, exc_info=True)
    log.info("Binance UZ UID yuborildi: uid=%s buid=%s", uid, buid)
    return True, i18n.t("bn.pend", lang, n=rw)


async def on_bn_review(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """593: admin ✅/❌ — Binance UZ UID."""
    q = update.callback_query
    if not q or not is_admin(q.from_user.id):
        return
    ok = q.data.startswith("bnok:")
    try:
        uid = int(q.data.split(":", 1)[1])
    except ValueError:
        return
    pend = await db.get_setting(f"bnpend:{uid}")
    if not pend:
        await q.answer("Allaqachon ko'rib chiqilgan")
        try:
            await q.edit_message_reply_markup(None)
        except Exception:
            pass
        return
    tid, buid = pend.split(":", 1)
    await db.set_setting(f"bnpend:{uid}", None)
    lang = await user_lang(uid)
    t_ = await db.dip_task_get(int(tid))
    reward = float(t_["reward"]) if t_ else BN_TASK_REWARD
    if ok:
        got = await db.dip_task_complete(int(tid), uid, reward)
        msg = i18n.t("bn.ok", lang, n=f"{reward:g}", bal=f"{await db.dip_balance(uid):g}") if got else None
        st = "✅ Tasdiqlandi" + ("" if got else " (oldin olingan)")
    else:
        await db.set_setting(f"bnclaim:{buid}", None)
        msg, st = i18n.t("bn.no", lang), "❌ Rad etildi"
    if msg:
        try:
            await ctx.bot.send_message(uid, msg)
        except Exception:
            pass
    await q.answer(st)
    try:
        await q.edit_message_text(q.message.text_html + f"\n\n<b>{st}</b> — {html.escape(q.from_user.first_name or '')}",
                                  parse_mode=ParseMode.HTML)
    except Exception:
        pass
    log.info("Binance UZ UID %s: uid=%s buid=%s", "tasdiqlandi" if ok else "rad", uid, buid)


_UGC_RE = re.compile(r"^(?:https?://)?(?:(?:www|m|vm|vt)\.)?(tiktok\.com|instagram\.com)/\S+$", re.I)


def _ugc_url(raw: str) -> tuple[str | None, str | None]:
    """615: Instagram/TikTok havolasi → (platforma, toza havola) — so'rov/qism belgilarsiz."""
    u = (raw or "").strip().split()[0] if (raw or "").strip() else ""
    m = _UGC_RE.match(u)
    if not m:
        return None, None
    if not u.lower().startswith("http"):
        u = "https://" + u
    u = re.sub(r"[?#].*$", "", u).rstrip("/")
    if len(u) > 200:
        return None, None
    return ("tt" if "tiktok" in m.group(1).lower() else "ig"), u


def _ugc_k(n: int) -> str:
    return f"{n // 1_000_000}M" if n >= 1_000_000 else f"{n // 1000}K"


async def _ugc_admin(ctx, r, who: str, re_: bool) -> None:
    """615: adminlarga — havola, joriy bosqich va keyingi bosqich tugmalari."""
    pl = "TikTok" if r["platform"] == "tt" else "Instagram"
    cur = (f"{_ugc_k(r['tier'])} · ${float(r['earned']):g} (to'langan ${float(r['paid']):g})" if r["tier"] else "—")
    text = (f"🎬 <b>Kontent mukofoti #{r['id']}</b>{' — qayta tekshirish' if re_ else ''}\n"
            f"Kim: {who}\nPlatforma: {pl}\nVideo: {html.escape(r['url'])}\n"
            f"Hozirgi bosqich: {cur}\nTo'lov: <code>{html.escape(r['pay_to'] or '—')}</code>\n\n"
            "Videoni ochib ko'rishlar sonini va shartlarni (Trade Controller ko'rsatilgan, havola bor, "
            "ko'rishlar soxta emas) tekshiring. Erishilgan bosqichni tanlang — faqat farqi hisoblanadi.")
    bt = [InlineKeyboardButton(f"{_ugc_k(v)} · ${d}", callback_data=f"ugc:t:{r['id']}:{v}", api_kwargs={"style": "success"})
          for v, d in config.UGC_TIERS if v > r["tier"]]
    rows = [bt[i:i + 2] for i in range(0, len(bt), 2)]
    rows.append([InlineKeyboardButton("↩️ Bosqich o'zgarmadi" if r["tier"] else "⏳ Hali 10K yo'q",
                                      callback_data=f"ugc:same:{r['id']}:0"),
                 InlineKeyboardButton("❌ Rad etish", callback_data=f"ugc:no:{r['id']}:0", api_kwargs={"style": "danger"})])
    await _dip_admins(ctx, text, InlineKeyboardMarkup(rows))


async def _app_ugc(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """615: Kontent mukofoti — yangi video yoki ko'rishlar oshgani uchun qayta tekshirish."""
    try:
        f = json.loads(a["args"] or "{}")
    except ValueError:
        f = {}
    pay = re.sub(r"\s+", " ", str(f.get("pay") or "")).strip()[:120] or None
    if pay and len(pay) < 8:
        return False, i18n.t("ugc.need_pay", lang)
    if pay:
        await db.set_setting(f"ugcpay:{uid}", pay)
    who = await _dip_who(ctx, uid)
    vid = int(f.get("id") or 0)
    if vid:
        r = await db.ugc_get(vid)
        if not r or r["user_id"] != uid:
            return False, i18n.t("earn.gone", lang)
        if not await db.ugc_recheck(vid, uid, pay):
            return False, i18n.t("ugc.re_wait", lang)
        await _ugc_admin(ctx, await db.ugc_get(vid), who, True)
        log.info("Kontent #%s qayta tekshirishga: uid=%s", vid, uid)
        return True, i18n.t("ugc.sent", lang)
    pl, url = _ugc_url(str(f.get("url") or ""))
    if not url:
        return False, i18n.t("ugc.bad_url", lang)
    if not pay:
        return False, i18n.t("ugc.need_pay", lang)
    if await db.ugc_pending(uid) >= 5:
        return False, i18n.t("ugc.many", lang)
    vid = await db.ugc_add(uid, pl, url, pay)
    if not vid:
        return False, i18n.t("ugc.dup", lang)
    await _ugc_admin(ctx, await db.ugc_get(vid), who, False)
    log.info("Kontent #%s yuborildi: uid=%s %s", vid, uid, url)
    return True, i18n.t("ugc.sent", lang)


async def on_ugc_review(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """615: admin — bosqich / o'zgarmadi / rad / to'landi."""
    q = update.callback_query
    if not q or not is_admin(q.from_user.id):
        return
    _, act, vid, val = q.data.split(":")
    vid, val = int(vid), int(val)
    r = await db.ugc_get(vid)
    if not r:
        await q.answer("Topilmadi")
        return
    uid, lang = r["user_id"], await user_lang(r["user_id"])
    kb = None
    if act == "paid":
        n = await db.ugc_mark_paid(vid)
        if not n:
            await q.answer("To'lanadigan summa yo'q")
            try:
                await q.edit_message_reply_markup(None)
            except Exception:
                pass
            return
        st, msg = f"💸 To'landi: ${n:g}", i18n.t("ugc.paid", lang, n=f"{n:g}")
    elif act == "t":
        amt = dict(config.UGC_TIERS).get(val)
        res = await db.ugc_review(vid, "ok", val, float(amt)) if amt else None
        if not res:
            await q.answer("Allaqachon ko'rib chiqilgan")
            return
        d = res[1] - res[0]
        owe = res[1] - float(r["paid"])
        st = f"✅ {_ugc_k(val)} · +${d:g} (to'lanishi kerak: ${owe:g})"
        msg = i18n.t("ugc.ok", lang, tier=_ugc_k(val), n=f"{d:g}") if d > 0 else None
        if owe > 0:
            kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"💸 To'landi (${owe:g})", callback_data=f"ugc:paid:{vid}:0")]])
    else:
        res = await db.ugc_review(vid, "ok" if act == "same" else "no")
        if not res:
            await q.answer("Allaqachon ko'rib chiqilgan")
            return
        st = "↩️ Bosqich o'zgarmadi" if act == "same" else "❌ Rad etildi"
        msg = i18n.t("ugc.same" if act == "same" else "ugc.no", lang)
    if msg:
        try:
            await ctx.bot.send_message(uid, msg)
        except Exception:
            pass
    await q.answer(st)
    try:
        await q.edit_message_text(q.message.text_html + f"\n\n<b>{html.escape(st)}</b> — {html.escape(q.from_user.first_name or '')}",
                                  parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        pass
    log.info("Kontent #%s: %s %s", vid, act, val)


async def _app_diptask(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """282: DIP Earn vazifasi — kanal/guruh bo'lsa obuna bot orqali tekshiriladi,
    bot/havola vazifalarida tekshirib bo'lmaydi (bosilgani yetarli)."""
    try:
        tid = int(json.loads(a["args"] or "{}").get("id") or 0)
    except Exception:
        tid = 0
    t_ = await db.dip_task_get(tid) if tid else None
    if not t_ or not t_["active"] or t_["expired"]:
        return False, i18n.t("earn.gone", lang)
    if t_["kind"] == "dw":
        return await _dw_task(uid, lang, t_, a)
    if t_["kind"] == "bnuid":
        return await _bn_task(ctx, uid, lang, t_, a)
    if t_["kind"] in ("channel", "group") and not t_["chat_id"]:
        # 299: kanal/guruhda DIP faqat bot tekshira olsa beriladi — adolatli bo'lsin.
        cid, _title, _st = await resolve_task_chat(ctx.bot, t_["url"])
        if not cid:
            return False, i18n.t("earn.cant_check", lang)
        await db.dip_task_set_chat(tid, cid)
        t_ = await db.dip_task_get(tid)
    if t_["chat_id"]:
        try:
            m = await ctx.bot.get_chat_member(t_["chat_id"], uid)
            ok = m.status in ("member", "administrator", "creator", "restricted")
        except Exception as e:
            log.warning("Earn: obuna tekshirilmadi (#%s): %s", tid, e)
            return False, i18n.t("earn.cant_check", lang)
        if not ok:
            return False, i18n.t("earn.not_sub", lang)
    reward = float(t_["reward"])
    if not await db.dip_task_complete(tid, uid, reward):
        return False, i18n.t("earn.already", lang)
    return True, i18n.t("earn.got", lang, n=f"{reward:g}", bal=f"{await db.dip_balance(uid):g}")


def _place_target(raw: str) -> tuple[str, str]:
    """Ariza manzili → (ko'rinadigan, t.me havola). @kanal / t.me/kanal / bot."""
    r = raw.strip()
    m = re.match(r"^(?:https?://)?(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_+]{3,64})/?$", r)
    if m:
        u = m.group(1)
        return ("@" + u if not u.startswith("+") else r), f"https://t.me/{u}"
    if re.match(r"^@?[A-Za-z][A-Za-z0-9_]{3,31}$", r):
        u = r.lstrip("@")
        return "@" + u, f"https://t.me/{u}"
    return r, r if r.startswith("http") else ""


async def _app_dipapply(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """282: Earn'ga o'z kanali/guruhi/botini joylashtirish arizasi → adminlarga."""
    try:
        f = json.loads(a["args"] or "{}")
    except Exception:
        f = {}
    kind = f.get("kind") if f.get("kind") in ("channel", "group", "bot") else "channel"
    shown, url = _place_target(str(f.get("target") or ""))
    if not url:
        return False, i18n.t("earn.bad_target", lang)
    note = (str(f.get("note") or "").strip() or None)
    app_id = await db.dip_app_add(uid, kind, shown, note)
    who = await _dip_who(ctx, uid)
    names = {"channel": "Kanal", "group": "Guruh", "bot": "Bot"}
    text = (f"📣 <b>DIP Earn — joylashtirish arizasi #{app_id}</b>\n"
            f"Kim: {who}\nTuri: {names[kind]}\nManzil: {html.escape(shown)}\n"
            + (f"Izoh: {html.escape(note)}\n" if note else "")
            + f"Narx: <b>{config.DIP_PLACE_PRICE:g} USDT / {config.DIP_PLACE_DAYS} kun</b>\n\n"
            "To'lovni olgach, mukofotni tanlab tasdiqlang (vazifa darhol qo'shiladi). "
            "Kanal/guruh bo'lsa — bot u yerda ADMIN bo'lishi shart, aks holda tasdiqlanmaydi.")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"✅ +{n} DIP", callback_data=f"dipapp:ok:{app_id}:{n}", api_kwargs={"style": "success"})
         for n in (5, 10, 20)],
        [InlineKeyboardButton("❌ Rad etish", callback_data=f"dipapp:no:{app_id}:0", api_kwargs={"style": "danger"})]])
    await _dip_admins(ctx, text, kb)
    return True, i18n.t("earn.applied", lang, price=f"{config.DIP_PLACE_PRICE:g}", days=config.DIP_PLACE_DAYS)


async def on_dip_app(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """282: admin arizani tasdiqladi (mukofot bilan) yoki rad etdi."""
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await q.answer()
        return
    _, act, app_id, reward = q.data.split(":")
    ap = await db.dip_app_get(int(app_id))
    if act == "ok" and ap and ap["status"] == "new" and ap["kind"] in ("channel", "group"):
        # 299: tasdiqlashdan oldin bot o'sha kanal/guruhda admin bo'lishi shart.
        cid0, _t0, st0 = await resolve_task_chat(ctx.bot, ap["target"])
        if not cid0:
            await q.answer("Bot bu kanal/guruhda admin emas. Botni admin qiling va qayta bosing."
                           if st0 == "not_admin" else "Kanal/guruh topilmadi (bot kira olmaydi).", show_alert=True)
            return
    if not ap or not await db.dip_app_set(int(app_id), "ok" if act == "ok" else "rejected"):
        await q.answer("Allaqachon hal qilingan", show_alert=True)
        return
    ulang = await user_lang(ap["user_id"])
    if act != "ok":
        await q.answer("Rad etildi")
        try:
            await q.edit_message_text(q.message.text_html + "\n\n<b>❌ Rad etildi</b>", parse_mode=ParseMode.HTML)
        except Exception:
            pass
        try:
            await ctx.bot.send_message(ap["user_id"], i18n.t("earn.app_no", ulang), parse_mode=ParseMode.HTML)
        except Exception:
            pass
        return
    shown, url = _place_target(ap["target"])
    title, chat_id, note = shown, None, ""
    if ap["kind"] in ("channel", "group"):
        chat_id, t3, _st = await resolve_task_chat(ctx.bot, ap["target"])
        title = t3 or shown
    tid = await db.dip_task_add(ap["kind"], title, url, chat_id, float(reward), ap["id"], config.DIP_PLACE_DAYS)
    await refresh_task_logo(ctx.bot, {"id": tid, "url": url, "chat_id": chat_id})
    await q.answer("Qo'shildi")
    try:
        await q.edit_message_text(q.message.text_html + f"\n\n<b>✅ Vazifa #{tid} qo'shildi: +{reward} DIP, {config.DIP_PLACE_DAYS} kunga</b>"
                                  + html.escape(note), parse_mode=ParseMode.HTML)
    except Exception:
        pass
    try:
        await ctx.bot.send_message(ap["user_id"], i18n.t("earn.app_ok", ulang, target=html.escape(shown),
                                                           days=config.DIP_PLACE_DAYS),
                                   parse_mode=ParseMode.HTML)
    except Exception:
        pass


async def cmd_dip_tasks(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """282: /earn — admin uchun Earn vazifalari ro'yxati (o'chirish/yoqish)."""
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    txt, kb = await _admin_earn_view()
    await update.effective_message.reply_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb,
                                              disable_web_page_preview=True)



async def on_dip_task_toggle(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await q.answer()
        return
    _, act, tid = q.data.split(":")
    await db.dip_task_set_active(int(tid), act == "on")
    await q.answer("OK")
    txt, kb = await _admin_earn_view()
    try:
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        pass


async def _share_store(img) -> tuple[str, str]:
    """322: ulashish rasmi — progressiv JPEG (sekin tarmoqda ham butun karta darhol xira
    ko'rinib, keyin tiniqlashadi; avval yarmi kulrang qolardi) + kichik miniatyura
    (360px, `thumbnail_url` — Telegram uni bir zumda ko'rsatadi). (url, thumb_url)."""
    import secrets as _sec
    key = _sec.token_urlsafe(10)
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=86, optimize=True, progressive=True)
    th = img.copy()
    th.thumbnail((360, 360 * img.height // max(1, img.width)))
    tout = io.BytesIO()
    th.save(tout, format="JPEG", quality=80, optimize=True)
    await db.share_image_put(key, out.getvalue())
    await db.share_image_put(key + "t", tout.getvalue())
    base = f"{config.WEB_URL}/sc/{key}"
    return base + ".jpg", base + "t.jpg"


async def _card_marks(sig, closed: bool = False) -> list:
    """317/320: kartadagi belgilar: (ms, narx, xaridmi) — kirish, bajarilgan qo'shimcha
    limitlar (kirish tomoni), qisman sotishlar (chiqish tomoni), yopilganda chiqish."""
    long_ = sig["side"] == "LONG"
    out = []
    try:
        for m in await db.signal_marks(sig["id"]):
            out.append((int(m["at"].timestamp() * 1000), m["price"], long_ if m["kind"] == "add" else not long_))
    except Exception:
        log.warning("Karta belgilari o'qilmadi (#%s)", sig["id"], exc_info=True)
    ef = sig["entry_first"] if sig["entry_first"] is not None else sig["entry"]
    if sig["opened_at"]:
        out.append((int(sig["opened_at"].timestamp() * 1000), float(ef), long_))
    if closed and sig["closed_at"] and sig["exit_price"] is not None:
        out.append((int(sig["closed_at"].timestamp() * 1000), float(sig["exit_price"]), not long_))
    return out


_TF_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000}


async def _card_candles(sig, closed: bool = False) -> tuple[list, str]:
    """301/305: ulashish kartasi uchun shamlar. Ochiq — signal `chart_tf` (yo'q bo'lsa 1h)
    bo'yicha oxirgi 70 sham. Yopilgan — savdo davri sig'adigan eng kichik TF (5m dan
    boshlab, ≤50 sham), oyna yopilish vaqtida tugaydi. Xato bo'lsa — bo'sh ro'yxat."""
    tf = sig["chart_tf"] if sig["chart_tf"] in _TF_MS else "1h"
    end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    if closed and sig["closed_at"]:
        end_ms = int(sig["closed_at"].timestamp() * 1000)
        t0 = sig["opened_at"] or sig["created_at"]
        span = max(0, end_ms - int(t0.timestamp() * 1000)) if t0 else 0
        tf = next((k for k in ("5m", "15m", "1h", "4h", "1d") if span / _TF_MS[k] <= 50), "1d")
        end_ms += 2 * _TF_MS[tf]
    tf_ms = _TF_MS[tf]
    try:
        cs = await asyncio.wait_for(tracker.provider(sig["market"]).klines(
            sig["symbol"], end_ms - 70 * tf_ms, limit=80, tf=tf, end_ms=end_ms), 10)
        return [[c.open_ms, float(c.open), float(c.high), float(c.low), float(c.close)] for c in cs], tf
    except Exception:
        log.warning("Ulashish kartasi: shamlar olinmadi (#%s)", sig["id"], exc_info=True)
        return [], tf


_BOT_LOGO: dict = {"at": 0.0, "data": None}


async def _bot_logo(bot) -> bytes | None:
    """302: botning o'z profil rasmi (ulashish kartasi tepasida). Topilsa 6 soat, topilmasa
    10 daqiqa xotirada saqlanadi. Ikki yo'l: getUserProfilePhotos(bot.id), keyin getChat(bot.id).photo.
    Hech biri bo'lmasa karta o'zining "TC" belgisini chizadi."""
    import time as _t
    ttl = 6 * 3600 if _BOT_LOGO["data"] else 600
    if _t.time() - _BOT_LOGO["at"] < ttl:
        return _BOT_LOGO["data"]
    data, fid = None, None
    try:
        ph = await bot.get_user_profile_photos(bot.id, limit=1)
        if ph.total_count and ph.photos:
            sizes = ph.photos[0]
            fid = next((x for x in sizes if x.width >= 160), sizes[-1]).file_id
    except Exception as e:
        log.info("Bot logosi (profil rasmlari) olinmadi: %s", e)
    if not fid:
        try:
            ch = await bot.get_chat(bot.id)
            if ch.photo:
                fid = ch.photo.big_file_id
        except Exception as e:
            log.info("Bot logosi (getChat) olinmadi: %s", e)
    if fid:
        try:
            f = await bot.get_file(fid)
            data = bytes(await f.download_as_bytearray())
        except Exception as e:
            log.info("Bot logosi yuklab olinmadi: %s", e)
    log.info("Bot logosi: %s", f"{len(data)} bayt" if data else "topilmadi — TC belgisi")
    _BOT_LOGO.update(at=_t.time(), data=data)
    return data


async def _app_sigshare(ctx, uid: int, lang, sig) -> tuple[bool, str]:
    """300: signal natijasini ulashish — rasm (pnl kartasi, jonli narx bilan) + matn + tugma
    (taklif havolasi), referal ulashishdek `savePreparedInlineMessage` + `shareMessage`."""
    ws = await db.get_workspace(sig["workspace_id"])
    code, link = await referral_token(uid, ctx.bot.username)
    if not link or not config.WEB_URL:
        return False, i18n.t("ref.no_link", lang)
    L = lev(sig)
    price = await safe_last_price(sig["market"], sig["symbol"], fresh=True)
    if sig["status"] in ("CLOSED", "TP", "SL", "BE") or sig["exit_price"] is not None and sig["closed_at"]:
        ex, pnl = float(sig["exit_price"]), float(sig["pnl_pct"] or 0) * L
    elif price:
        filled = float(sig["filled_pct"] or 0)
        realized = float(sig["realized_pct"] or 0)
        ex = float(price)
        pnl = (realized + max(0.0, 1 - filled) * tracker.pnl_at(sig["side"], float(sig["entry"]), ex)) * L
    else:
        return False, i18n.t("man.add_no_price", lang)
    logo = None
    try:
        logo = await db.workspace_logo(ws["id"])
    except Exception:
        pass
    try:
        u = await db.get_user(sig["author_id"]) if sig["author_id"] else None
    except Exception:
        u = None
    # 301: OCHIQ pozitsiya — yangi uslubdagi karta, shamli grafik bilan (Unrealized PnL).
    candles, tf = await _card_candles(sig)
    tps = [float(x) for x in (sig["tps"] or [])]
    nxt = tps[min(int(sig["tp_hit"] or 0), len(tps) - 1)] if tps else None
    alloc = float(sig["alloc_amount"]) if sig["alloc_amount"] is not None else None
    buf = card.open_card(symbol=sig["symbol"], side=sig["side"], entry=float(sig["entry"]), price=ex,
                         pnl_pct=pnl, money=(pnl / 100 * alloc) if alloc else None, leverage=L,
                         sl=float(sig["sl"]) if sig["sl"] is not None else None, tp=nxt, candles=candles, tf=tf,
                         username=u["username"] if u else None, ws_name=ws["name"], logo=logo,
                         qr_url=link, qr_code=code, sig_id=sig["id"], when=datetime.now(stats.TZ), lang=lang,
                         bot_logo=await _bot_logo(ctx.bot),
                         liq=parsing.liq_price(sig["side"], float(sig["entry"]), L),
                         marks=await _card_marks(sig))
    img = Image.open(buf).convert("RGB")
    url, thumb = await _share_store(img)
    from telegram import InlineQueryResultPhoto
    import uuid as _uuid
    side = sig["side"] + (f" {L}x" if L > 1 else "")
    cap = i18n.t("share.caption", lang, sym=html.escape(sig["symbol"]), side=side,
                 pnl=f"{'+' if pnl >= 0 else ''}{pnl:.2f}", ws=html.escape(ws["name"]))
    res = InlineQueryResultPhoto(
        id=_uuid.uuid4().hex[:32], photo_url=url, thumbnail_url=thumb, photo_width=img.width, photo_height=img.height,
        caption=cap, parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
            i18n.t("share.btn", lang), url=link, api_kwargs={"style": "success"})]]))
    try:
        pm = await ctx.bot.save_prepared_inline_message(
            user_id=uid, result=res, allow_user_chats=True, allow_group_chats=True, allow_channel_chats=True)
    except Exception as e:
        log.warning("Natija posti tayyorlanmadi: %s", e)
        return False, json.dumps({"link": link})
    return True, json.dumps({"id": pm.id, "link": link})


async def _app_rcard(ctx, uid: int, lang, sig) -> tuple[bool, str]:
    """306: yopilgan savdo ustiga bosilganda (shaxsiy jurnalda post havolasi yo'q) —
    ilova ichida natija kartasi: rasm `share_images` da (`/sc/<key>.jpg`), ulashish
    uchun tayyor post (rasm + matn + "Botni ochish", QR — bosgan odamning taklifi)."""
    if not sig or sig["exit_price"] is None or sig["pnl_pct"] is None or not sig["closed_at"]:
        return False, i18n.t("man.gone", lang)
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not config.WEB_URL or not can_manage(uid, ws):
        return False, i18n.t("man.no_right", lang)
    buf = await build_pnl_card(sig, ws, ctx.bot.username, ref_uid=uid,
                               show_id=ws["type"] != "group", bot=ctx.bot)
    if buf is None:
        return False, i18n.t("ref.no_link", lang)
    img = Image.open(buf).convert("RGB")
    url, thumb = await _share_store(img)
    _code, link = await referral_token(uid, ctx.bot.username)
    res_d = {"img": url, "link": link}
    if link:
        from telegram import InlineQueryResultPhoto
        import uuid as _uuid
        L = lev(sig)
        pnl = float(sig["pnl_pct"]) * L
        cap = i18n.t("share.caption_closed", lang, sym=html.escape(sig["symbol"]),
                     side=sig["side"] + (f" {L}x" if L > 1 else ""),
                     pnl=f"{'+' if pnl >= 0 else ''}{pnl:.2f}", ws=html.escape(ws["name"]))
        res = InlineQueryResultPhoto(
            id=_uuid.uuid4().hex[:32], photo_url=url, thumbnail_url=thumb, photo_width=img.width,
            photo_height=img.height, caption=cap, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
                i18n.t("share.btn", lang), url=link, api_kwargs={"style": "success"})]]))
        try:
            pm = await ctx.bot.save_prepared_inline_message(
                user_id=uid, result=res, allow_user_chats=True, allow_group_chats=True,
                allow_channel_chats=True)
            res_d["id"] = pm.id
        except Exception as e:
            log.warning("Natija kartasi posti tayyorlanmadi: %s", e)
    return True, json.dumps(res_d)


_df_state_json = dfapp.state_json


async def _app_dftrade(ctx, uid: int, lang, a) -> tuple[bool, str]:
    try:
        f = json.loads(a["args"] or "{}")
    except ValueError:
        f = {}
    return await dfapp.trade(uid, lang, f)


async def _app_cxshare(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """351: birja / Dip Funded pozitsiyasi natija kartasi (rasm) — signal kartasi bilan bir xil
    (`card.open_card`), `savePreparedInlineMessage` + ilovada `shareMessage`."""
    try:
        f = json.loads(a["args"] or "{}")
        sym = str(f["sym"]).upper()
        side = "SHORT" if f.get("side") == "SHORT" else "LONG"
        entry, price = float(f["entry"]), float(f["price"])
        L = max(1, int(f.get("lev") or 1))
        pnl = float(f.get("roi") or 0)
        money = float(f["upnl"]) if f.get("upnl") is not None else None
        sl = float(f["sl"]) if f.get("sl") else None
        tp = float(f["tp"]) if f.get("tp") else None
        liq = float(f["liq"]) if f.get("liq") else None
        src = str(f.get("src") or "")[:30]
        fut = bool(f.get("fut"))
    except (KeyError, TypeError, ValueError):
        return False, json.dumps({"code": "bad"})
    code, link = await referral_token(uid, ctx.bot.username)
    if not link or not config.WEB_URL:
        return False, json.dumps({"code": "nolink"})
    end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    candles = []
    try:
        cs = await asyncio.wait_for(tracker.provider("futures" if fut else "crypto").klines(
            sym, end_ms - 70 * _TF_MS["1h"], limit=80, tf="1h", end_ms=end_ms), 10)
        candles = [[c.open_ms, float(c.open), float(c.high), float(c.low), float(c.close)] for c in cs]
    except Exception:
        log.info("Birja kartasi: shamlar olinmadi (%s)", sym)
    try:
        u = await db.get_user(uid)
    except Exception:
        u = None
    buf = card.open_card(symbol=sym, side=side, entry=entry, price=price, pnl_pct=pnl, money=money,
                         leverage=L, sl=sl, tp=tp, candles=candles, tf="1h",
                         username=u["username"] if u else None, ws_name=src, logo=None,
                         qr_url=link, qr_code=code, sig_id=None, when=datetime.now(stats.TZ), lang=lang,
                         bot_logo=await _bot_logo(ctx.bot), liq=liq, marks=[])
    img = Image.open(buf).convert("RGB")
    url, thumb = await _share_store(img)
    from telegram import InlineQueryResultPhoto
    import uuid as _uuid
    cap = i18n.t("share.caption", lang, sym=html.escape(sym), side=side + (f" {L}x" if L > 1 else ""),
                 pnl=f"{'+' if pnl >= 0 else ''}{pnl:.2f}", ws=html.escape(src))
    res = InlineQueryResultPhoto(
        id=_uuid.uuid4().hex[:32], photo_url=url, thumbnail_url=thumb, photo_width=img.width, photo_height=img.height,
        caption=cap, parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
            i18n.t("share.btn", lang), url=link, api_kwargs={"style": "success"})]]))
    try:
        pm = await ctx.bot.save_prepared_inline_message(
            user_id=uid, result=res, allow_user_chats=True, allow_group_chats=True, allow_channel_chats=True)
    except Exception as e:
        log.warning("Birja natija posti tayyorlanmadi: %s", e)
        return False, json.dumps({"link": link})
    return True, json.dumps({"id": pm.id, "link": link})


async def _app_exec(ctx, a) -> tuple[bool, str]:
    uid = a["uid"]
    lang = await user_lang(uid)
    # 254: workspace/odam darajasidagi amallar (signal emas).
    if a["action"] == "df":
        if not dipfunded.enabled():
            return False, "Dip Funded"
        text, kb = await _df_open(uid, lang)
        await ctx.bot.send_message(uid, text, parse_mode=ParseMode.HTML, reply_markup=kb)
        return True, "ok"
    if a["action"] == "newsig":
        return await _app_newsig(ctx, uid, lang, a)
    if a["action"] in ("ref", "refcode"):
        return await _app_ref(ctx, uid, lang, a)
    if a["action"] == "refshare":
        return await _app_refshare(ctx, uid, lang)
    if a["action"] == "dipout":
        return await _app_dipout(ctx, uid, lang, a)
    if a["action"] == "diplook":
        return await _app_diplook(uid, a)
    if a["action"] == "diptask":
        return await _app_diptask(ctx, uid, lang, a)
    if a["action"] == "dipapply":
        return await _app_dipapply(ctx, uid, lang, a)
    if a["action"] == "ugc":
        return await _app_ugc(ctx, uid, lang, a)
    if a["action"] == "newsshare":
        return await _app_newsshare(ctx, uid, lang, a)
    if a["action"] == "cxshare":
        return await _app_cxshare(ctx, uid, lang, a)
    if a["action"] == "dftrade":
        return await _app_dftrade(ctx, uid, lang, a)
    if a["action"] == "dfstats":
        return await dfapp.stats(uid, a["arg"])
    if a["action"] == "dfacc":
        return await dfapp.accounts(uid, lang)
    if a["action"] == "dfone":
        return await dfapp.account(uid, a["arg"], lang)
    if a["action"] in ("dep", "fdep"):
        try:
            ws = await db.get_workspace(int(json.loads(a["args"])["ws"]))
        except Exception:
            ws = None
        amount = float(a["arg"]) if a["arg"] is not None else 0
        if not ws or not can_manage(uid, ws) or amount <= 0:
            return False, i18n.t("man.no_right", lang)
        if a["action"] == "fdep":
            await db.set_fut_deposit(ws["id"], amount)
            return True, i18n.t("fdep.updated", lang, v=amount)
        await db.set_deposit(ws["id"], amount)
        return True, i18n.t("app.dep_ok", lang, v=amount)
    sig = await db.get_signal(a["sig_id"])
    if a["action"] == "rcard":           # 306: yopilgan savdo kartasi (ilova ichida)
        return await _app_rcard(ctx, uid, lang, sig)
    if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
        return False, i18n.t("man.gone", lang)
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(ctx.bot, uid, ws, sig):
        return False, i18n.t("man.no_right", lang)
    act, arg = a["action"], (float(a["arg"]) if a["arg"] is not None else None)
    if act == "share":
        return await _app_sigshare(ctx, uid, lang, sig)
    if act == "copy":                    # 360: guruh ↔ kanal — natijani ikkinchi joyda ham sanash
        try:
            target = int(json.loads(a["args"])["ws"])
        except Exception:
            return False, i18n.t("man.bad_format", lang)
        err, _s, tgt, new_id, posted = await signal_copy_do(ctx.bot, uid, sig["id"], target, lang)
        if err:
            return False, err
        return True, i18n.t("app.cp_done" if posted else "app.cp_fail", lang, name=tgt["name"], new=new_id)
    if act == "be":
        err = await act_be(ctx, ws, sig, lang)
        return (False, err) if err else (True, i18n.t("app.be_ok", lang))
    if act == "sl":
        if sig["sl"] is None or not arg or arg <= 0:
            return False, i18n.t("man.bad_number", lang)
        err = await act_sl(ctx, ws, sig, arg, lang)
        return (False, err) if err else (True, i18n.t("man.stop_set", lang, p=fmt_price(arg)))
    if act == "pc" and arg in (25, 50, 75, 100):
        ok, msg, _closed = await act_partial(ctx, ws, sig, int(arg), uid)
        return ok, msg
    if act == "close":
        return await act_close(ctx, ws, sig, uid, lang)
    # 248: qolgan boshqaruv amallari (botdagi bilan AYNI funksiyalar).
    try:
        args = json.loads(a["args"]) if a["args"] else None
    except Exception:
        args = None
    if act == "tps" and isinstance(args, list) and sig["sl"] is not None:
        err, shown = await act_tps(ctx, ws, sig, [float(x) for x in args], lang)
        return (False, err) if err else (True, i18n.t("man.tps_set", lang, tps=shown))
    if act == "entry" and arg:
        err = await act_entry(ctx, ws, sig, arg, lang)
        return (False, err) if err else (True, i18n.t("man.entry_set", lang, p=fmt_price(arg)))
    if act == "tpsl" and isinstance(args, dict):
        try:
            sl_v, tps_v = float(args["sl"]), [float(x) for x in args["tps"]]
        except Exception:
            return False, i18n.t("man.bad_format", lang)
        err, _body = await act_tpsl(ctx, ws, sig, sl_v, tps_v, lang)
        return (False, err) if err else (True, i18n.t("app.tpsl_ok", lang))
    if act in ("add", "lim") and arg and arg > 0:
        units = arg if sig["alloc_amount"] is not None else arg * tracker.first_units(sig)
        if act == "add":
            return await act_add(ctx, uid, sig, ws, units, lang)
        if sig["status"] != "ACTIVE" or float(sig["filled_pct"]) > 0 or sig["sl"] is None:
            return False, i18n.t("man.add_not_allowed", lang)
        prices = sorted({float(x) for x in (args or []) if float(x) > 0},
                        reverse=sig["side"] == "LONG")
        err = await addlim_check(sig, prices, lang)
        if err:
            return False, err
        ok, txt = await act_addlim(ctx, uid, sig, ws, prices, units, lang)
        return (True, i18n.t("man.addlim_done", lang, lst=txt)) if ok else (False, txt)
    # 289: terminal — taymfreymni almashtirish va limit chizig'ini surish.
    if act == "tf" and isinstance(args, dict) and args.get("tf") in TF_CHOICES:
        await db.set_chart_tf(sig["id"], args["tf"])
        return True, args["tf"]
    if act == "limmv" and isinstance(args, dict):
        try:
            old, new = float(args["from"]), float(args["to"])
        except Exception:
            return False, i18n.t("man.bad_format", lang)
        err = await addlim_check(sig, [new], lang)
        if err:
            return False, err
        if not await db.move_pending_add(sig["id"], old, new):
            return False, i18n.t("man.gone", lang)
        await notify_group(ctx, ws, sig, tw("ev.add_lim_mv", ws, sid=sig["id"], sym=sig["symbol"],
                                            a=fmt_price(old), b=fmt_price(new)))
        return True, i18n.t("app.limmv_ok", lang, a=fmt_price(old), b=fmt_price(new))
    if act == "limx":
        n = await db.cancel_pending_adds(sig["id"])
        if n:
            await notify_group(ctx, ws, sig, tw("ev.add_lim_x", ws, sid=sig["id"], sym=sig["symbol"]))
        return True, i18n.t("app.limx_ok", lang)
    if act == "size" and arg and arg > 0:
        if sig["alloc_amount"] is not None:
            return False, i18n.t("size.has", lang, amt=float(sig["alloc_amount"]))
        if not can_manage(uid, ws):
            return False, i18n.t("man.no_right", lang)
        w = wsx(ws, sig)
        if w["deposit"] is None:
            return False, i18n.t("size.no_dep", lang)
        dep, busy, free = await free_deposit(w, sig["id"])
        if arg > free + 1e-9:
            return False, i18n.t("app.size_over", lang, free=free)
        await _save_alloc(sig, w, arg)
        return True, i18n.t("al.saved_dep", lang, amt=arg, dep=float(w["deposit"]))
    return False, "?"


async def member_count_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Reytingga chiqishni so'ragan kanallarning obunachilar sonini
    yangilaydi (6 soatda): 100 dan tushsa reytingdan yashirinadi, yetsa
    qaytadi (208)."""
    try:
        rows = await db.member_count_targets()
    except Exception:
        log.exception("Obunachi soni siklida xato (bazadan o'qishda)")
        return
    for r in rows:
        await refresh_member_count(ctx.bot, r["id"], r["group_chat_id"])


def referral_link(token, bot_username: str | None) -> str | None:
    """Shaxsiy taklif havolasi. `token` — qisqa kod (A7K3QM) yoki oddiy uid.

    Bitta joyda turishi shart: `cmd_start` `ref_<token>` payload'ini shu
    shaklda kutadi, ya'ni havola formati o'zgarsa taklif hisobga olinmay
    qoladi."""
    return f"https://t.me/{bot_username}?start=ref_{token}" if bot_username else None


async def referral_token(uid: int, bot_username: str | None) -> tuple[str | None, str | None]:
    """(kod, havola). Kod yaratib bo'lmasa uid'ga qaytamiz — havola baribir
    ishlashi kerak, chiroyli kod esa qo'shimcha qulaylik."""
    try:
        code = await db.ensure_ref_code(uid)
    except Exception:
        log.warning("Taklif kodi yaratilmadi (%s)", uid, exc_info=True)
        code = None
    return code, referral_link(code or uid, bot_username)


# 223: premium emoji FAQAT tekshiruvdan o'tsa yoqiladi (`promo_emoji_job`):
# Telegram custom emoji'ni bot xabarida faqat Fragment username'li botlarga
# ko'rsatadi — ruxsat yo'q botda signal posti xato bilan ketmay qolmasin.
PROMO_EMOJI: str | None = None


async def promo_emoji_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Emoji id'sini aniqlaydi (env yoki to'plamning birinchisi) va
    super-admin DM'ida JIM sinov xabari bilan tekshiradi: javobda
    `custom_emoji` entity qolgan bo'lsa — yoqiladi. Sinov darhol o'chiriladi."""
    global PROMO_EMOJI
    await pemo_load()                                 # 373
    eid = config.PROMO_EMOJI_ID
    if not eid and config.PROMO_EMOJI_SET:
        try:
            st = await ctx.bot.get_sticker_set(config.PROMO_EMOJI_SET)
            eid = next((x.custom_emoji_id for x in st.stickers if x.custom_emoji_id), None)
        except Exception as ex:
            log.warning("Promo emoji to'plami o'qilmadi (%s): %s", config.PROMO_EMOJI_SET, ex)
            return
    if not eid or not config.ADMIN_IDS:
        return
    admin = min(config.ADMIN_IDS)
    try:
        m = await ctx.bot.send_message(
            admin, f'<tg-emoji emoji-id="{eid}">🤖</tg-emoji> test', parse_mode=ParseMode.HTML,
            disable_notification=True)
    except Exception as ex:
        log.warning("Promo emoji sinovi rad etildi (%s): %s — oddiy 🤖", eid, ex)
        return
    ok = any(e.type == "custom_emoji" for e in (m.entities or []))
    try:
        await ctx.bot.delete_message(admin, m.message_id)
    except Exception:
        pass
    PROMO_EMOJI = eid if ok else None
    log.info("Promo emoji %s: %s", eid, "YOQILDI" if ok else
             "Telegram ruxsat bermadi (Fragment username kerak) — oddiy 🤖")


def _promo_emoji_seen(msg, ws) -> None:
    """224: guruh/kanal postida premium emoji SAQLANDIMI — DM sinovidan
    o'tgan bo'lsa ham Telegram uni guruh/kanalda olib tashlashi mumkin
    (Fragment username'siz bot). Natija logga yoziladi."""
    if not PROMO_EMOJI:
        return
    ents = list(getattr(msg, "caption_entities", None) or []) + list(getattr(msg, "entities", None) or [])
    kept = any(e.type == "custom_emoji" for e in ents)
    log.info("Promo emoji guruhda (ws=%s, kanal=%s): %s", ws["id"], ws["is_channel"],
             "saqlandi" if kept else "Telegram olib tashladi")


async def promo_line(bot, ws, body: str, limit: int = 4096) -> str:
    """219: guruh/kanal signal posti ostida "from Trade Controller" havolasi
    — workspace EGASINING taklif havolasi (bot orqali kelganlar uning
    referali bo'ladi). Shaxsiy jurnalda yo'q. Xabar chegarasidan (caption —
    1024) oshib ketsa qo'shilmaydi: post yuborilmay qolganidan ko'ra
    havolasiz ketgani yaxshi."""
    if ws["type"] != "group":
        return ""
    try:
        _, url = await referral_token(ws["owner_id"], bot.username)
    except Exception:
        log.warning("Promo havola yasalmadi (ws=%s)", ws["id"], exc_info=True)
        return ""
    if not url:
        return ""
    # 221: matn workspace tilida (egasi tanlagan: uz/ru/en).
    label = i18n.t("sig.promo", ws_lang(ws))
    # 222: 🤖. `PROMO_EMOJI_ID` berilsa — premium (custom) emoji; Telegram
    # uni faqat Fragment'da qo'shimcha username olgan botlarga ko'rsatadi,
    # aks holda oddiy 🤖 chiqadi (xabar baribir ketadi).
    icon = (f'<tg-emoji emoji-id="{PROMO_EMOJI}">🤖</tg-emoji>'
            if PROMO_EMOJI else "🤖")
    line = f'\n\n{icon} <a href="{html.escape(url)}">{html.escape(label)}</a>'
    visible = len(re.sub(r"<[^>]+>", "", body)) + len(label) + 4
    return line if visible <= limit else ""


# ═══════════ 372: Rich xabar (Bot API 10.1+) — signal va natija postlari ═══════════
# Foydalanuvchi: "pnl natijasi va signal yuborganda pastdagi «Trade Controller orqali»
# ni shunday (matn ichidagi rangli tugma) qilaylik, yonida premium emoji ham tursin".
# Matn ichidagi tugma (`<tg-button>`) FAQAT rich xabarda bor — shuning uchun guruh/kanal
# signal posti va natija posti `sendRichMessage` bilan yuboriladi: rasm — `<img>` bloki,
# matn — paragraflar, oxirida «🤖 Trade Controller orqali» ko'k tugma (premium emoji
# ichida). PTB 21.9 bu metodni bilmaydi — `do_api_request`; yangi rasm `attach://`.
# Xavfsizlik: `RICH_POSTS=1` bo'lmasa o'chiq (avval `/richtest` bilan ko'rib olinadi);
# rich yuborilmasa — post ESKI formatda ketadi (`rich_send` None qaytaradi), 3 marta
# ketma-ket xato bo'lsa jarayon oxirigacha o'chadi. Post keyin tahrirlanmaydi (hodisalar
# — alohida javob xabarlari), shuning uchun faqat yuborish yetarli.
RICH_POSTS = os.getenv("RICH_POSTS", "0").strip() == "1"
_RICH_FAILS = 0


async def promo_button(bot, ws) -> str:
    """«🤖 Trade Controller orqali» — rich xabar uchun matn ichidagi tugma (HTML)."""
    if ws["type"] != "group":
        return ""
    try:
        _, url = await referral_token(ws["owner_id"], bot.username)
    except Exception:
        log.warning("Promo havola yasalmadi (ws=%s)", ws["id"], exc_info=True)
        return ""
    if not url:
        return ""
    label = html.escape(i18n.t("sig.promo", ws_lang(ws)))
    icon = (f'<tg-emoji emoji-id="{PROMO_EMOJI}">🤖</tg-emoji>' if PROMO_EMOJI else "🤖")
    return (f'<tg-button type="url" style="primary" url="{html.escape(url)}">'
            f'{icon} {label}</tg-button>')


def rich_html(body: str, tail: str = "") -> str | None:
    """Oddiy Telegram HTML matnini rich HTML'ga: bitta paragraf, har qator (bo'sh qator ham) — <br>.
    Blok teglar (blockquote/pre) bo'lsa — None (eski formatda yuborilsin)."""
    if re.search(r"<(blockquote|pre)\b", body):
        return None
    # 372: bo'sh qatorlar (bo'limlar orasidagi joy) oddiy postdagidek saqlansin —
    # alohida <p> paragraflar rich'da zich chiqdi; shuning uchun bitta <p>, har qator <br>.
    t = re.sub(r"\n{3,}", "\n\n", body.strip())
    if tail:
        t += "\n\n" + tail
    return "<p>" + t.replace("\n", "<br>") + "</p>"


async def rich_send(bot, chat_id, body: str, tail: str = "", photo=None, *,
                    thread_id=None, reply_markup=None, reply_to=None, force=False):
    """Rich xabar yuboradi; muvaffaqiyatli bo'lsa Message, aks holda None (chaqiruvchi
    eski usulda yuboradi). photo — file_id (str) yoki BytesIO."""
    global _RICH_FAILS
    if not force and (not RICH_POSTS or _RICH_FAILS >= 3):
        if RICH_POSTS:
            log.info("Rich xabar o'tkazildi (%s): ketma-ket xatolar %s", chat_id, _RICH_FAILS)
        return None
    try:
        h = rich_html(body, tail)
        if h is None:
            log.info("Rich xabar o'tkazildi (%s): matnda blok teg", chat_id)
            return None
        rm: dict = {"html": h, "skip_entity_detection": True}
        kw: dict = {"chat_id": chat_id}
        if photo is not None:
            if isinstance(photo, str):
                media = photo
            else:
                # 381: rasm bytes ham, BytesIO ham bo'lishi mumkin (ilovadan — bytes; .seek yo'q edi → signal
                # bazaga yozilib, guruhga chiqmay qolardi). Asl obyektga tegmaymiz — zaxira yo'l uni qayta o'qiydi.
                raw = photo if isinstance(photo, (bytes, bytearray)) else (photo.getvalue() if hasattr(photo, "getvalue") else photo.read())
                f = InputFile(io.BytesIO(raw), "rich.png", attach=True)
                kw["rich_photo"] = f
                media = f.attach_uri
            rm["html"] = '<img src="tg://photo?id=p1"/>' + h
            rm["media"] = [{"id": "p1", "media": {"type": "photo", "media": media}}]
        kw["rich_message"] = rm
        if thread_id:
            kw["message_thread_id"] = thread_id
        if reply_markup is not None:
            kw["reply_markup"] = reply_markup
        if reply_to:
            kw["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
    except Exception as ex:                       # 381: tayyorlashdagi har qanday xato — eski formatga
        log.warning("Rich xabar tayyorlanmadi (%s): %s — eski formatda", chat_id, ex)
        if force:
            raise
        return None
    try:
        r = await bot.do_api_request("sendRichMessage", api_kwargs=kw)
        _RICH_FAILS = 0
        log.info("Rich xabar yuborildi (%s)", chat_id)
        return Message.de_json(r, bot) if isinstance(r, dict) else r
    except Exception as ex:
        _RICH_FAILS += 1
        log.warning("Rich xabar yuborilmadi (%s, %s/3): %s — eski formatda", chat_id, _RICH_FAILS, ex)
        if force:
            raise
        return None


async def build_pnl_card(sig, ws, bot_username: str | None, ref_uid: int | None = None,
                         show_id: bool = True, bot=None):
    """Yopilgan savdo uchun ULASHISH kartasi (1080x1080).

    Grafik (`chart.signal_chart`) tahlil uchun — unda shamlar, darajalar,
    chiqish nuqtasi bor. Bu esa ULASHISH uchun: bitta katta foiz, juftlik va
    QR. Ikkalasi bitta albomda ketadi.

    QR — kartani ULASHAYOTGAN ODAMNING shaxsiy taklif havolasi. Avval u
    guruhning ochiq sahifasiga olib borardi, lekin kartaning butun ma'nosi
    tarqalishda: skanerlagan odam bot orqali kelsa, taklif o'sha odamga
    yoziladi. `ref_uid` berilmasa — signal muallifi, u ham bo'lmasa
    (eski signallar) workspace egasi.
    """
    if sig["exit_price"] is None or sig["pnl_pct"] is None or not sig["closed_at"]:
        return None

    code, qr_url = await referral_token(
        ref_uid or sig["author_id"] or ws["owner_id"], bot_username)
    if not qr_url:
        return None

    logo = None
    try:
        logo = await db.workspace_logo(ws["id"])
    except Exception:
        log.warning("Karta: logotip o'qilmadi (#%s)", ws["id"], exc_info=True)

    username = None
    if sig["author_id"]:
        try:
            u = await db.get_user(sig["author_id"])
            username = u["username"] if u else None
        except Exception:
            log.warning("Karta: muallif o'qilmadi (#%s)", sig["id"], exc_info=True)

    # 305: yangi uslubdagi karta (ochiq pozitsiya kartasi bilan bir xil), shamli grafik bilan.
    candles, tf = await _card_candles(sig, closed=True)
    L = lev(sig)
    pnl = float(sig["pnl_pct"]) * L
    alloc = float(sig["alloc_amount"]) if sig["alloc_amount"] is not None else None
    tps = [float(x) for x in (sig["tps"] or [])]
    tp = tps[min(max(int(sig["tp_hit"] or 0) - 1, 0), len(tps) - 1)] if tps else None
    return card.open_card(
        symbol=sig["symbol"], side=sig["side"], entry=float(sig["entry"]),
        price=float(sig["exit_price"]), pnl_pct=pnl, money=(pnl / 100 * alloc) if alloc else None,
        leverage=L, sl=float(sig["sl"]) if sig["sl"] is not None else None, tp=tp,
        candles=candles, tf=tf, username=username, ws_name=ws["name"], logo=logo,
        qr_url=qr_url, qr_code=code, sig_id=sig["id"] if show_id else None,
        when=sig["closed_at"].astimezone(stats.TZ), lang=ws_lang(ws),
        bot_logo=(await _bot_logo(bot)) if bot else None, closed=True,
        r_multiple=float(sig["r_multiple"]) if sig["r_multiple"] is not None else None,
        liq=parsing.liq_price(sig["side"], float(sig["entry"]), L),
        marks=await _card_marks(sig, closed=True))


async def send_close_result(ctx, ws, sig, txt: str, ref_uid: int | None = None) -> None:
    """Yopilgan signal natijasi: matn + tahliliy grafik + ulashish kartasi.

    Signal UCH xil yo'l bilan yopiladi — avtomatik (TP/SL, `poll_job`),
    qo'lda to'liq ("🔒 To'liq yopish") va qisman yopish oxirida qolgan
    qismning tugashi. Avval har bir yo'l xabarni O'ZICHA yuborardi va
    ular vaqt o'tib bir-biridan uzilib qolgan edi: grafik faqat ikkitasida,
    ulashish kartasi esa FAQAT avtomatik yo'lda ishlardi (foydalanuvchi:
    "vaqtidan oldin yopilgan signalda natija kartasi kelmayabti").
    Shu sabab uchala yo'l endi SHU funksiyani chaqiradi.

    305: albom yo'q — bitta rasm (yangi karta, bo'lmasa grafik), u ham bo'lmasa oddiy matn.
        try:
        await db.add_signal_event(sig["id"], txt)      # 300: terminal "Tarix"
    except Exception:
        log.warning("Signal hodisasi yozilmadi (#%s)", sig["id"])
"""
    sid = sig["id"]
    photo = share = None
    show_id = ws["type"] != "group"      # 220: guruh/kanalda raqam yo'q
    txt = pub(ws, txt)
    # 305: ALBOM o'rniga BITTA rasm — yangi uslubdagi natija kartasi (shamli grafik,
    # kirish/chiqish, TP/SL, QR hammasi ichida). Karta chiqmasa — eski tahliliy grafik.
    try:
        share = await build_pnl_card(sig, ws, ctx.bot.username, ref_uid=ref_uid,
                                     show_id=show_id, bot=ctx.bot)
    except Exception:
        log.warning("Ulashish kartasi yasalmadi (#%s)", sid, exc_info=True)
    if share is None:
        try:
            photo = await chart.signal_chart(sig, ws["name"], ctx.bot.username, show_id=show_id)
        except Exception:
            log.warning("Grafik yasalmadi (#%s)", sid, exc_info=True)
    single = share or photo

    if ws["type"] == "group" and ws["group_chat_id"]:
        chat_id, thread_id = ws["group_chat_id"], ws["group_topic_id"]
    elif ws["type"] == "personal":
        chat_id, thread_id = ws["owner_id"], None
    else:
        return

    kw = {"reply_to_message_id": sig["group_msg_id"],
          "allow_sending_without_reply": True}
    if thread_id is not None:
        kw["message_thread_id"] = thread_id

    msg = None
    if ws["type"] == "group" and RICH_POSTS:          # 372: natija — rich, «Trade Controller orqali» tugmasi
        msg = await rich_send(ctx.bot, chat_id, txt, await promo_button(ctx.bot, ws), single,
                              thread_id=thread_id, reply_to=sig["group_msg_id"])
    if msg is None and ws["type"] == "group":         # 372: eski formatda ham havola
        txt += await promo_line(ctx.bot, ws, txt, 1024 if single else 4096)
    try:
        if msg is not None:
            pass
        elif single:
            single.seek(0)
            msg = await ctx.bot.send_photo(chat_id, InputFile(single, "natija.png"),
                                            caption=txt, parse_mode=ParseMode.HTML, **kw)
        else:
            msg = await ctx.bot.send_message(chat_id, txt, parse_mode=ParseMode.HTML, **kw)
    except Exception:
        log.exception("Natija xabari yuborilmadi (#%s)", sid)
    # 209: kanal sahifasidagi yopilgan savdo kartasi shu postga olib boradi.
    if msg is not None and ws["type"] == "group":
        try:
            await db.set_result_msg(sid, msg.message_id)
        except Exception:
            log.warning("Natija xabari id'si saqlanmadi (#%s)", sid, exc_info=True)


# 237: rangli tugmalar (Bot API `style`: primary=ko'k, success=yashil,
# danger=qizil; Telegram 2026-fevraldan keyingi ilovalarda ko'rinadi,
# eskilarida oddiy tugma). PTB 21.9 bu maydonni bilmaydi — `api_kwargs`.
MENU_STYLE = {
    "newsig": "success", "m:open": "success", "df:home": "success",
    "m:deposit": "primary", "m:stats": "primary", "tr:menu": "primary",
    "m:equity": "primary",
}


def styled(b: InlineKeyboardButton, style: str | None) -> InlineKeyboardButton:
    if not style:
        return b
    return InlineKeyboardButton(b.text, callback_data=b.callback_data, url=b.url,
                                web_app=b.web_app, api_kwargs={"style": style})


def _style_rows(rows: list) -> list:
    return [[styled(b, "primary" if b.web_app else MENU_STYLE.get(b.callback_data))
             for b in row] for row in rows]


def main_menu_kb(uid: int, ws, private: bool = True,
                  lang: str | None = None) -> InlineKeyboardMarkup:
    """`lang` — odamning SHAXSIY tili (`users.lang`).

    247: menyu qisqartirildi — Mini App'ga ko'chganlari (Equity, Turnir)
    olib tashlandi, kam ishlatiladigan sozlamalar "⚙️ Sozlamalar" ichida
    (`settings_kb`)."""
    rows = []
    manage = can_manage(uid, ws)
    if manage:
        # "Depozit" — moliyaviy sozlama, faqat egaga (170).
        rows.append([InlineKeyboardButton(i18n.t("menu.new_signal", lang), callback_data="newsig"),
                     InlineKeyboardButton(i18n.t("menu.deposit", lang), callback_data="m:deposit")])
    elif ws["type"] == "group" and not ws["is_channel"] and ws["allow_member_signals"]:
        # Egasi ruxsat bergan bo'lsa — a'zo faqat "Yangi signal"ni ko'radi.
        rows.append([InlineKeyboardButton(i18n.t("menu.new_signal", lang), callback_data="newsig")])
    # Mini App (238/244) — faqat shaxsiy chatda (web_app guruhda rad etiladi).
    if private and config.WEB_URL:
        rows.append([InlineKeyboardButton(
            i18n.t("menu.app", lang), web_app=WebAppInfo(url=f"{config.WEB_URL}/app"),
            api_kwargs={"style": "primary"})])
    # 248: egasi uchun ochiq signallar boshqaruvi to'liq Mini App'da —
    # shaxsiy chatda "Ochiq signallar" tugmasi kerak emas. Guruh chatida va
    # o'z signalini boshqaradigan a'zo (Mini App faqat egaga) uchun qoladi.
    in_app = private and manage and bool(config.WEB_URL)
    top = [InlineKeyboardButton(i18n.t("menu.stats", lang), callback_data="m:stats")]
    switch_btn = InlineKeyboardButton(i18n.t("menu.switch", lang), callback_data="switch")
    if not in_app:
        top.append(InlineKeyboardButton(i18n.t("menu.open", lang), callback_data="m:open"))
    # 249: "Boshqa joyga o'tish" — asosiy tugmalar orasida (foydalanuvchi so'rovi).
    if len(top) < 2:
        top.append(switch_btn)
        rows.append(top)
    else:
        rows.append(top)
        rows.append([switch_btn])
    extra = []
    # Dip Funded hisoblari — faqat shaxsiy chatda (hisob va pul guruhda ko'rinmasin).
    if private and dipfunded.enabled():
        # 255: hisoblar Mini App ichida ochiladi (ilovasiz bo'lsa — eski bot menyusi).
        if config.WEB_URL:
            extra.append(InlineKeyboardButton(
                df_btn_text(lang), web_app=WebAppInfo(url=f"{config.WEB_URL}/app?df=1")))
        else:
            extra.append(InlineKeyboardButton(df_btn_text(lang), callback_data="df:home"))
    if private:                       # 363: chat ichidagi widjetlar
        rows.append([InlineKeyboardButton(i18n.t("wg.btn", lang), callback_data="wg:menu")])
    if config.NEWS_CHANNEL_ID:
        extra.append(InlineKeyboardButton(i18n.t("menu.news", lang),
                                          url=f"https://t.me/{NEWS_CHANNEL_USERNAME}"))
    if extra:
        rows.append(extra)
    rows.append([InlineKeyboardButton(i18n.t("menu.settings", lang), callback_data="m:settings"),
                 InlineKeyboardButton(i18n.t("menu.help", lang), callback_data="help:home")])
    return InlineKeyboardMarkup(_style_rows(rows))


def settings_kb(uid: int, ws, lang: str | None = None) -> InlineKeyboardMarkup:
    """247: "⚙️ Sozlamalar" — bosh menyudan olingan, kam ishlatiladigan
    tugmalar (huquq shartlari avvalgidek)."""
    rows = []
    if can_manage(uid, ws) and ws["type"] == "group":
        # A'zolarga signal huquqi — faqat guruhda (kanalda obunachi signal bermaydi).
        if not ws["is_channel"]:
            rows.append([InlineKeyboardButton(i18n.t("menu.member_signals", lang),
                                              callback_data="m:membersig")])
        # /top reytingi va qo'shilish havolasi (182/183).
        rows.append(top_menu_row(ws, lang))
    rows.append([InlineKeyboardButton(i18n.t("menu.lang", lang), callback_data="lang:menu")])
    if can_manage(uid, ws) and ws["type"] == "group":
        # Guruh/kanalni botdan uzish (202) — tasdiq ekrani bilan.
        rows.append([InlineKeyboardButton(
            i18n.t("dt.btn_channel" if ws["is_channel"] else "dt.btn_group", lang),
            callback_data=f"wsdet:{ws['id']}")])
    rows.append(back_row(lang))
    return InlineKeyboardMarkup(rows)


def top_menu_row(ws, lang: str | None = None) -> list:
    """Menyudagi reyting qatori. Tugmalarda workspace id bor — egada
    guruh VA kanal bo'lishi mumkin, tugma aynan qaysi biriga tegishli
    ekani faol tanlovga bog'liq bo'lmasin (eski xabardagi tugma ham)."""
    wid = ws["id"]
    if not ws["public"]:
        key = "menu.top_off"
    elif ws["public_approved"]:
        key = "menu.top_on"
    else:
        key = "menu.top_wait"
    row = [InlineKeyboardButton(i18n.t(key, lang), callback_data=f"top:st:{wid}")]
    if ws["public"] and not ws["username"]:
        row.append(InlineKeyboardButton(
            i18n.t("menu.join_ok" if ws["pm_bot"] else "menu.join_set", lang),
            callback_data=f"jl:set:{wid}"))
    return row


def member_signals_kb(ws, lang: str | None = None) -> InlineKeyboardMarkup:
    """A'zolar signal huquqi ekranidagi ikkita tugma — foydalanuvchining
    o'z so'zlari bilan: "Ha yoqish" / "Yo'q o'zim beraman". Joriy
    holatning tugmasi ham chiqadi (bosilsa hech narsa o'zgarmaydi,
    faqat tasdiqlanadi) — shunda odam "hozir qaysi holatdaman"ni
    tugmalarning o'zidan ham ko'radi, matnni qayta o'qimasa ham."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("msig.btn_on", lang), callback_data="membersig:on"),
         InlineKeyboardButton(i18n.t("msig.btn_off", lang), callback_data="membersig:off")],
        back_row(lang),
    ])


async def on_membersig_toggle(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = q.from_user.id
    lang = await user_lang(uid)
    if not can_manage(uid, ws) or ws["type"] != "group" or ws["is_channel"]:
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return
    allow = q.data.split(":", 1)[1] == "on"
    await db.set_allow_member_signals(ws["id"], allow)
    log.info("A'zolar signal huquqi: ws#%s -> %s (egasi=%s)", ws["id"], allow, uid)
    await q.edit_message_text(
        i18n.t("msig.enabled" if allow else "msig.disabled", lang),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


def menu_back_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    """Yagona "🏠 Bosh menyu" tugmasi — odamning tilida."""
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(i18n.t("menu.home", lang), callback_data="menu")]])


def back_row(lang: str | None = None) -> list:
    """"◀️ Ortga" — bosh menyu bo'limlarida (194). `menu:back` shu xabarning
    O'ZINI bosh menyuga qaytaradi (yangi xabar yubormaydi)."""
    return [InlineKeyboardButton(i18n.t("menu.back", lang), callback_data="menu:back")]


def back_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([back_row(lang)])


async def _edit_or_reply(q, text: str, kb, html_mode: bool = True) -> None:
    """Bo'lim shu xabarning o'rnida ochiladi — "◀️ Ortga" orqaga qaytarsa
    chat to'lib ketmaydi. Tahrirlab bo'lmasa (rasm, eski xabar) — yangi
    xabar."""
    pm = ParseMode.HTML if html_mode else None
    if getattr(q.message, "text", None):
        try:
            await q.edit_message_text(text, parse_mode=pm, reply_markup=kb,
                                      disable_web_page_preview=True)
            return
        except BadRequest as e:
            if "not modified" in str(e).lower():
                return
            log.debug("Bo'lim tahrirlanmadi, yangi xabar: %s", e)
    await q.message.reply_text(text, parse_mode=pm, reply_markup=kb,
                               disable_web_page_preview=True)


# ─────────────────────────── Til (i18n) ───────────────────────────
# Til deyarli HAR BIR xabarda kerak — har safar bazaga so'rov yuborish
# ortiqcha yuk bo'lardi. Shu sabab kichik kesh: odam tilini o'zgartirsa
# `set_user_lang` orqali darhol yangilanadi, boshqa hech qachon
# eskirmaydi (til faqat shu bot orqali o'zgaradi).
_LANG_CACHE: dict[int, str] = {}


async def user_lang(uid: int) -> str:
    """Odamning shaxsiy menyu tili. Tanlanmagan bo'lsa — o'zbekcha."""
    cached = _LANG_CACHE.get(uid)
    if cached:
        return cached
    try:
        lang = i18n.normalize(await db.get_user_lang(uid))
    except Exception:
        log.warning("Til o'qilmadi (%s)", uid, exc_info=True)
        return i18n.DEFAULT_LANG
    _LANG_CACHE[uid] = lang
    return lang


async def has_chosen_lang(uid: int) -> bool:
    """Odam tilni ATAYLAB tanlaganmi (NULL — hali tanlamagan)."""
    if uid in _LANG_CACHE:
        return True
    try:
        return await db.get_user_lang(uid) is not None
    except Exception:
        return True     # baza xato bersa til so'rab bezovta qilmaymiz


def ws_lang(ws) -> str:
    """GURUHGA ketadigan xabar tili.

    Odamning shaxsiy tili (`user_lang`) bu yerda ISHLAMAYDI: guruh posti
    hammaga BITTA ketadi, uni har bir a'zoga o'z tilida yozib bo'lmaydi.
    Shaxsiy jurnalda esa "guruh" egasining o'zi — shuning uchun u yerda
    ham shu ustun ishlatiladi (egasi `/til` bilan o'zgartiradi)."""
    try:
        return i18n.normalize(ws["lang"] if ws is not None else None)
    except (KeyError, TypeError):
        # Eski chaqiruvchida `lang` ustuni bo'lmagan qator kelib qolsa ham
        # xabar YUBORILISHI kerak — o'zbekchaga tushamiz.
        return i18n.DEFAULT_LANG


_ID_PATTERNS = (
    (re.compile(r"\s*<code>#\d+</code>"), ""),
    (re.compile(r"<b>#\d+</b>\s*"), ""),
    (re.compile(r"(?<![&\w])#\d+\s+"), ""),
    (re.compile(r"\s?(?<![&\w])#\d+\b"), ""),
)


def pub(ws, text: str) -> str:
    """220: guruh/kanalga ketadigan matndan ichki signal raqami (#112)
    olib tashlanadi — raqam faqat bot ichida (shaxsiy chat, boshqaruv,
    admin) kerak. `&#39;` kabi HTML belgilariga tegilmaydi."""
    if not text or ws["type"] != "group":
        return text
    for rx, rep in _ID_PATTERNS:
        text = rx.sub(rep, text)
    return premoji(text)


# ═══════════ 373: guruh/kanal postlaridagi emojilar → premium (custom) emoji ═══════════
# Foydalanuvchi: "postdagi hamma emojilarni premiumga o'tqiza olamizmi?" Xarita
# (oddiy emoji → custom_emoji_id) super-admin `/emoji <premium emojilar>` bilan beradi:
# xabardagi har bir custom_emoji entity'ning matni — uning oddiy (zaxira) emojisi.
# `bot_settings["premium_emoji"]` (JSON) da saqlanadi. `pub()` — guruhga ketadigan HAR
# BIR matn (signal, nusxa, natija, hodisalar) shu yerdan o'tadi, shuning uchun almashtirish
# shu yerda. Faqat `PROMO_EMOJI` sinovi o'tgan bo'lsa (bot custom emoji ishlata oladi).
PEMO: dict[str, str] = {}
_PEMO_RX = None


def _pemo_key(e: str) -> str:
    return e.replace("\ufe0f", "")


def _pemo_set(m: dict) -> None:
    global PEMO, _PEMO_RX
    PEMO = {_pemo_key(k): v for k, v in (m or {}).items() if k and v}
    keys = sorted(PEMO, key=len, reverse=True)
    _PEMO_RX = re.compile("(" + "|".join(re.escape(k) + "\ufe0f?" for k in keys) + ")") if keys else None


def premoji(text: str) -> str:
    """Matndagi xaritadagi emojilarni `<tg-emoji>` bilan o'raydi (mavjud tg-emoji va
    teglar ichiga tegmaydi)."""
    if not text or not _PEMO_RX or not PROMO_EMOJI:
        return text
    parts = re.split(r"(<tg-emoji\b.*?</tg-emoji>|<[^>]+>)", text, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = _PEMO_RX.sub(
            lambda m: f'<tg-emoji emoji-id="{PEMO[_pemo_key(m.group(1))]}">{m.group(1)}</tg-emoji>', parts[i])
    return "".join(parts)


async def pemo_load() -> None:
    try:
        _pemo_set(json.loads(await db.get_setting("premium_emoji") or "{}"))
    except Exception:
        log.warning("Premium emoji xaritasi o'qilmadi", exc_info=True)


async def cmd_emoji(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/emoji <premium emojilar> — xaritaga qo'shadi; /emoji clear — tozalaydi;
    /emoji — joriy ro'yxat va yo'riqnoma. FAQAT super-admin."""
    msg = update.effective_message
    if not msg or not is_admin(update.effective_user.id):
        return
    ents = [e for e in (msg.entities or []) if e.type == "custom_emoji" and e.custom_emoji_id]
    if ctx.args and ctx.args[0].lower() in ("clear", "tozalash") and not ents:
        await db.set_setting("premium_emoji", None)
        _pemo_set({})
        await msg.reply_text("🧹 Premium emoji ro'yxati tozalandi — postlarda oddiy emojilar.")
        return
    if ents:
        m = dict(PEMO)
        for e in ents:
            base = _pemo_key(msg.parse_entity(e))
            if base:
                m[base] = e.custom_emoji_id
        await db.set_setting("premium_emoji", json.dumps(m, ensure_ascii=False))
        _pemo_set(m)
    if not PEMO:
        await msg.reply_text(
            "Premium emoji ro'yxati bo'sh.\n\n/emoji dan keyin bo'sh joy qo'yib, postlarda ishlatiladigan "
            "emojilarning premium variantlarini yozing (masalan 📊 🟢 🔴 🎯 🛑 💥 ⚡ ✅ ❌ 📈 📉 💰).\n"
            "Har biri qaysi oddiy emoji o'rnida turishini bot o'zi aniqlaydi. Tozalash: /emoji clear")
        return
    rows = " ".join(f'{k}→<tg-emoji emoji-id="{v}">{k}</tg-emoji>' for k, v in PEMO.items())
    note = "" if PROMO_EMOJI else "\n\n⚠️ Bot hozir custom emoji ishlata olmayapti (promo sinovi o'tmagan) — postlarda oddiy qoladi."
    await msg.reply_text(
        f"{'✅ Saqlandi. ' if ents else ''}Postlarda almashtiriladi ({len(PEMO)} ta):\n\n{rows}\n\n"
        f"Qo'shish/almashtirish: /emoji + premium emojilar. Tozalash: /emoji clear{note}",
        parse_mode=ParseMode.HTML)


def tw(key: str, ws, **kwargs) -> str:
    """Guruh tilidagi tarjima — `t(key, ws_lang(ws))` ning qisqartmasi."""
    return i18n.t(key, ws_lang(ws), **kwargs)


def lang_kb(prefix: str = "lang:set", back_lang: str | None = None) -> InlineKeyboardMarkup:
    """`back_lang` berilsa — ostida "◀️ Ortga" (menyudan ochilganda, 193)."""
    rows = [[InlineKeyboardButton(title, callback_data=f"{prefix}:{code}")]
            for code, title in i18n.LANGS.items()]
    if back_lang is not None:
        rows.append(back_row(back_lang))
    return InlineKeyboardMarkup(rows)


async def on_lang_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    lang = await user_lang(q.from_user.id)
    await q.edit_message_text(i18n.t("lang.choose", lang), reply_markup=lang_kb(back_lang=lang))


async def on_lang_set(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    code = i18n.normalize(q.data.rsplit(":", 1)[1])
    uid = q.from_user.id
    await db.set_user_lang(uid, code)
    _LANG_CACHE[uid] = code
    # Shaxsiy jurnal — bu odamning O'ZI uchun: uning "guruh" tili ham
    # shu tanlovga ergashadi, aks holda menyu bir tilda, jurnalga
    # tushadigan signal kartalari boshqa tilda chiqardi (foydalanuvchi:
    # "til aralash bo'lib ketyabti"). GURUH workspace'lariga tegilmaydi —
    # u yerda til guruhning umumiy sozlamasi (`/til` guruh ichida).
    try:
        await db.set_personal_workspace_lang(uid, code)
    except Exception:
        log.warning("Shaxsiy jurnal tili yangilanmadi (%s)", uid, exc_info=True)
    await q.answer(i18n.t("lang.saved", code))
    await q.edit_message_text(i18n.t("lang.saved", code))

    # Til tanlangach DARHOL bosh menyuga o'tkazamiz. `/start`dagi AYNAN
    # o'sha oqim (`get_ws_or_prompt`) ishlatiladi. Avval bu yerda
    # `resolve_workspace()` chaqirilardi va u YANGI odamda `None`
    # qaytarib, ekranda faqat "Til o'zgartirildi" qolib ketardi —
    # tugmasiz, boshi berk ko'cha (foydalanuvchi: "Til o'zgartirildi
    # yozuvidan keyin xechnarsa chiqmayabti"). `get_ws_or_prompt` esa
    # workspace bo'lmasa onboarding/tanlov ekranini O'ZI ko'rsatadi.
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, uid, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await q.message.reply_text(text, reply_markup=kb)
        return
    await q.message.reply_text(
        i18n.t("menu.title", code, name=ws["name"]),
        reply_markup=main_menu_kb(uid, ws, q.message.chat.type == "private", code))


async def cmd_til(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Shaxsiy chatda — O'Z tilini, guruhda — GURUH xabarlari tilini tanlaydi.

    Ikkisi ataylab alohida: odam bot bilan ruscha yozishib, guruhiga esa
    o'zbekcha post chiqarishni xohlashi mumkin."""
    chat = update.effective_chat
    if chat.type in ("group", "supergroup"):
        ws = await db.get_workspace_by_group(chat.id)
        if not ws:
            await update.message.reply_text(
                i18n.t("su.not_registered", await user_lang(update.effective_user.id)))
            return
        if not can_manage(update.effective_user.id, ws):
            await update.message.reply_text(
                i18n.t("su.group_admin_only", await user_lang(update.effective_user.id)))
            return
        await update.message.reply_text(
            i18n.t("lang.choose_group", ws_lang(ws)), reply_markup=lang_kb("lang:ws"))
        return
    uid = update.effective_user.id
    lang = await user_lang(uid)
    await update.message.reply_text(i18n.t("lang.choose", lang), reply_markup=lang_kb())

    # Guruh/kanal xabarlari tili SHAXSIY chatdan ham tanlanadi. Guruhda
    # `/til` yozish mumkin, KANALDA esa emas (kanal postlari anonim) —
    # ya'ni bu bo'lmasa kanal ulagan odam post tilini umuman o'zgartira
    # olmasdi. Guruh egasi uchun ham qulay: guruhga o'tish shart emas.
    ws = await resolve_workspace(update, ctx)
    if ws and ws["type"] == "group" and can_manage(uid, ws):
        await update.message.reply_text(
            i18n.t("lang.choose_group", ws_lang(ws)),
            reply_markup=lang_kb(f"lang:ws:{ws['id']}"))


async def on_lang_ws_set(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Guruh/kanal xabarlari tilini saqlaydi.

    Ikki shakl: `lang:ws:<kod>` — guruh ICHIDA yuborilgan klaviaturadan
    (workspace chat bo'yicha topiladi); `lang:ws:<wid>:<kod>` — shaxsiy
    chatdagi klaviaturadan (u yerda chat workspace'ga tegishli emas,
    shuning uchun ID callback ichida keladi)."""
    q = update.callback_query
    parts = q.data.split(":")
    code = i18n.normalize(parts[-1])
    if len(parts) == 4:
        ws = await db.get_workspace(int(parts[2]))
    else:
        ws = await db.get_workspace_by_group(q.message.chat.id)
    if not ws or not can_manage(q.from_user.id, ws):
        await q.answer("Ruxsat yo'q.", show_alert=True)
        return
    await db.set_workspace_lang(ws["id"], code)
    await q.answer(i18n.t("lang.group_saved", code))
    await q.edit_message_text(i18n.t("lang.group_saved", code))


# ─────────────────────────── Yordam / yo'riqnoma ───────────────────────────
# Matn ataylab bot ICHIDA to'liq saqlanadi — foydalanuvchi havolani ochmasdan
# ham javobini topishi kerak (ko'pchilik aynan qotib qolgan payt yordam
# qidiradi va tashqi sahifaga o'tishga xohishi bo'lmaydi).

# Yordam mavzulari — matnlar i18n.STRINGS da ("help.setup" va h.k.).
HELP_KEYS = ("setup", "signal", "mode", "errors")


# Mavzuga mos rasm. Telegraph rasm yuklashni qabul qilmagani uchun (upload
# xizmati anonim yuklashni cheklagan) rasmlar botning O'ZI orqali yuboriladi —
# tashqi hosting kerak emas va rasm foydalanuvchi chatida saqlanib qoladi.
#
# ⚠️ Rasmlar HAR TILDA alohida (`guide_images/<til>/`). Ilgari ular faqat
# o'zbekcha edi va rus/ingliz foydalanuvchi ham o'zbekcha rasm ko'rardi —
# bu 158-banddagi "til aralashuvi" muammosining rasmdagi ko'rinishi edi.
# Rasmlar `make_help_images.py` bilan KODDAN yasaladi, shuning uchun
# mahsulot o'zgarganda ular ham qayta yasaladi va eskirib qolmaydi.
HELP_IMAGES = {
    "setup": "01-ulash",
    "signal": "02-signal",
    "errors": "03-xatolar",
    "after": "04-keyin",
}
# Telegram bir marta yuklangan faylni file_id bilan qayta ishlatadi — har
# safar qaytadan yuklamaslik uchun keshlaymiz. Kalit TIL bilan birga:
# har tilda alohida fayl, ya'ni alohida file_id.
_photo_ids: dict[tuple[str, str], str] = {}


def help_image_path(key: str, lang: str | None = None) -> str | None:
    """Mavzu + til uchun rasm yo'li. Til uchun rasm bo'lmasa o'zbekchaga
    qaytadi — yangi til qo'shilib, rasmlar hali yasalmagan bo'lsa bo'sh
    ekran o'rniga hech bo'lmasa BIR rasm ko'rinsin."""
    name = HELP_IMAGES.get(key)
    if not name:
        return None
    # Yo'l MODUL joylashuviga nisbatan: joriy papkaga tayanish bot boshqa
    # ish papkasidan ishga tushirilsa (yoki sinovda) rasmni topa olmasdi.
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guide_images")
    for code in (i18n.normalize(lang), "uz"):
        path = os.path.join(base, code, f"{name}.png")
        if os.path.exists(path):
            return path
    return None


async def send_help_photo(bot, chat_id: int, key: str, caption: str | None = None,
                          lang: str | None = None) -> bool:
    """Mavzuga mos rasmni yuboradi. Rasm topilmasa/yuborilmasa False —
    chaqiruvchi yordam matnini baribir ko'rsatadi."""
    code = i18n.normalize(lang)
    cached = _photo_ids.get((code, key))
    try:
        if cached:
            await bot.send_photo(chat_id, cached, caption=caption,
                                  parse_mode=ParseMode.HTML if caption else None)
            return True
        path = help_image_path(key, code)
        if not path:
            log.warning("Yordam rasmi topilmadi: %s/%s", code, key)
            return False
        with open(path, "rb") as f:
            msg = await bot.send_photo(
                chat_id, InputFile(f, os.path.basename(path)), caption=caption,
                parse_mode=ParseMode.HTML if caption else None)
        if msg.photo:
            _photo_ids[(code, key)] = msg.photo[-1].file_id
        return True
    except Exception:
        log.exception("Yordam rasmi yuborilmadi (%s/%s)", code, key)
        return False


def help_menu_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(i18n.t("help.btn_setup", lang), callback_data="help:setup"),
         InlineKeyboardButton(i18n.t("help.btn_signal", lang), callback_data="help:signal")],
        [InlineKeyboardButton(i18n.t("help.btn_mode", lang), callback_data="help:mode"),
         InlineKeyboardButton(i18n.t("help.btn_errors", lang), callback_data="help:errors")],
        [InlineKeyboardButton(i18n.t("help.btn_images", lang), callback_data="help:rasm")],
    ]
    if config.guide_url(lang):
        rows.append([InlineKeyboardButton(i18n.t("help.btn_guide", lang),
                                           url=config.guide_url(lang))])
    rows.append([InlineKeyboardButton(i18n.t("sup.btn", lang), callback_data="sup:ask")])   # 689
    rows.append(back_row(lang))
    return InlineKeyboardMarkup(rows)


# ===== 689: murojaat (qo'llab-quvvatlash) =====
# Foydalanuvchi: /support, /start support (saytdan, maxfiylik sahifasidagi havola) yoki /help → «Murojaat» — bot keyingi
# shaxsiy xabarni (matn/rasm/fayl, 15 daqiqa ichida) barcha adminlarga yuboradi: sarlavha (ism, @username, ID) + xabar nusxasi.
# Admin shu xabarlardan biriga reply qilsa — javob foydalanuvchiga ketadi. Handler majburiy obuna tekshiruvidan (gate) oldin
# ishlaydi (obuna bo'lmagan ham yoza oladi); murojaat/javob bo'lmagan xabarlarga tegmaydi.
SUP_WAIT = 900
_SUP_MAP: dict = {}       # adminga yuborilgan xabar (chat_id, message_id) -> foydalanuvchi ID


def _sup_uid(msg) -> int | None:
    r = msg.reply_to_message if msg else None
    if not r:
        return None
    uid = _SUP_MAP.get((r.chat_id, r.message_id))
    if uid:
        return uid
    m = re.search(r"#u(\d{4,20})", (r.text or r.caption or ""))
    return int(m.group(1)) if m else None


async def sup_ask(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ctx.user_data["sup"] = time.time()
    lang = await user_lang(update.effective_user.id)
    await ctx.bot.send_message(update.effective_user.id, i18n.t("sup.ask", lang))


async def on_sup_btn(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await sup_ask(update, ctx)


async def sup_capture(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    msg, u = update.effective_message, update.effective_user
    if not msg or not u:
        return
    txt = (msg.text or "").strip()
    cmd = txt.split()[0].split("@")[0].lower() if txt.startswith("/") else ""
    if cmd == "/support" or (cmd == "/start" and txt.split()[1:2] == ["support"]):
        await sup_ask(update, ctx)
        raise ApplicationHandlerStop
    if u.id in config.ADMIN_IDS and msg.reply_to_message and not cmd:
        uid = _sup_uid(msg)
        if uid:
            lang = await user_lang(uid)
            try:
                await ctx.bot.send_message(uid, i18n.t("sup.reply", lang))
                await ctx.bot.copy_message(uid, msg.chat_id, msg.message_id)
                await msg.reply_text("✅ Yuborildi")
            except Exception as e:
                await msg.reply_text(f"❌ Yuborilmadi: {type(e).__name__}")
            raise ApplicationHandlerStop
    t0 = ctx.user_data.get("sup")
    if not t0:
        return
    if cmd:
        ctx.user_data.pop("sup", None)
        if cmd == "/cancel" and len(txt.split()) == 1:          # «/cancel 12» — signalni bekor qilish, unga tegmaymiz
            lang = await user_lang(u.id)
            await msg.reply_text(i18n.t("sup.cancel", lang))
            raise ApplicationHandlerStop
        return
    ctx.user_data.pop("sup", None)
    if time.time() - t0 > SUP_WAIT:
        return
    head = (f"📩 <b>Murojaat</b>\n👤 {html.escape(u.full_name or '')}"
            + (f" @{html.escape(u.username)}" if u.username else "") + f"\n#u{u.id}\n<i>Javob berish: shu xabarga reply qiling</i>")
    sent = 0
    for aid in config.ADMIN_IDS:
        try:
            h = await ctx.bot.send_message(aid, head, parse_mode=ParseMode.HTML)
            c = await ctx.bot.copy_message(aid, msg.chat_id, msg.message_id, reply_to_message_id=h.message_id)
            _SUP_MAP[(aid, h.message_id)] = u.id
            _SUP_MAP[(aid, c.message_id)] = u.id
            sent += 1
        except Exception:
            log.warning("Murojaat adminga yuborilmadi (%s)", aid, exc_info=True)
    if len(_SUP_MAP) > 5000:
        for k in list(_SUP_MAP)[:2500]:
            _SUP_MAP.pop(k, None)
    lang = await user_lang(u.id)
    await msg.reply_text(i18n.t("sup.ok", lang) if sent else "⚠️ Hozir yuborib bo'lmadi — keyinroq urinib ko'ring.")
    raise ApplicationHandlerStop


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    lang = await user_lang(update.effective_user.id)
    await update.effective_message.reply_text(
        i18n.t("help.intro", lang), parse_mode=ParseMode.HTML,
        reply_markup=help_menu_kb(lang))


async def on_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    topic = q.data.split(":", 1)[1]
    chat_id = q.message.chat_id
    lang = await user_lang(q.from_user.id)

    if topic == "home":
        await q.edit_message_text(i18n.t("help.intro", lang), parse_mode=ParseMode.HTML,
                                   reply_markup=help_menu_kb(lang))
        return

    if topic == "rasm":
        # Hamma rasm ketma-ket — yangi boshlovchi bittada ko'rib chiqadi.
        for key in ("setup", "signal", "errors", "after"):
            await send_help_photo(ctx.bot, chat_id, key, lang=lang)
        await ctx.bot.send_message(chat_id, i18n.t("help.images_note", lang),
                                    reply_markup=help_menu_kb(lang))
        return

    if topic not in HELP_KEYS:
        return
    txt = i18n.t(f"help.{topic}", lang)
    kb = [[InlineKeyboardButton(i18n.t("help.btn_back", lang), callback_data="help:home")]]
    if config.guide_url(lang):
        kb.insert(0, [InlineKeyboardButton(i18n.t("help.btn_guide", lang),
                                            url=config.guide_url(lang))])
    # Rasm bo'lsa — avval rasm, keyin matn: rasm ko'zga birinchi tashlanadi.
    await send_help_photo(ctx.bot, chat_id, topic, lang=lang)
    await ctx.bot.send_message(chat_id, txt, parse_mode=ParseMode.HTML,
                                reply_markup=InlineKeyboardMarkup(kb))


async def open_signals_view(ws, uid: int, lang: str | None = None,
                             bot=None) -> tuple[str, InlineKeyboardMarkup | None]:
    rows = await db.live_signals(ws["id"])
    if not rows:
        return i18n.t("op.none", lang), None
    lines = [i18n.t("op.head", lang), ""]
    kb_rows = []
    manage = can_manage(uid, ws)
    # A'zo (181) — faqat O'Z signallari yonida boshqaruv tugmasi. Jonli
    # a'zolik tekshiruvi bir marta, butun ro'yxat uchun.
    own = (not manage and bot is not None
           and any(s["author_id"] == uid for s in rows)
           and await can_submit_signal(bot, uid, ws))
    authors: dict[int, str] = {}   # a'zo signallari yonidagi muallif (181)
    for s in rows:
        price = await safe_last_price(s["market"], s["symbol"])
        cur = ""
        p = None
        if price:
            p = tracker.pnl_at(s["side"], float(s["entry"]), price) * lev(s)
            cur = f"  ({lev_tag(s)}{p:+.2f}%)"
        if s["status"] != "ACTIVE":
            mark = "🕐"  # hali entry/limitga tegmagan (kutilmoqda)
        elif p is None:
            mark = "▶️"  # narx olinmadi — yo'nalishni bilib bo'lmadi
        else:
            mark = "📈" if p >= 0 else "📉"  # joriy foyda/zararga qarab
        who = ""
        a = s["author_id"]
        if shows_author(ws, a) and a != ws["owner_id"]:
            if a not in authors:
                u = None
                try:
                    u = await db.get_user(a)
                except Exception:
                    log.warning("Muallif o'qilmadi (uid=%s)", a, exc_info=True)
                authors[a] = author_html(a, u["username"] if u else None,
                                         u["first_name"] if u else None)
            who = f" · 👤 {authors[a]}"
        lines.append(
            f"{mark} <code>#{s['id']}</code> {s['symbol']} {s['side']} "
            f"@ {fmt_price(float(s['entry']))} — TP{s['tp_hit']}/{len(s['tps'])}{cur}{who}"
        )
        if manage or (own and s["author_id"] == uid):
            kb_rows.append([InlineKeyboardButton(
                i18n.t("op.btn_manage", lang, sid=s["id"], sym=s["symbol"]),
                callback_data=f"mng:{s['id']}")])
    kb = InlineKeyboardMarkup(kb_rows) if kb_rows else None
    return "\n".join(lines), kb


# ─────────────── Ochiq pozitsiyani boshqarish ───────────────
# admin id -> signal_id (yangi stop / yangi maqsadlar kutilmoqda)
AWAITING_SL: dict[int, int] = {}
AWAITING_TPS: dict[int, int] = {}
AWAITING_ENTRY: dict[int, int] = {}
# admin id -> signal_id — Limit rejimida entry to'ldi, lekin TP/SL HALI
# UMUMAN kiritilmagan (`AWAITING_TPS`dan farqli — u ALLAQACHON mavjud
# TP'larni o'zgartirish uchun, bu esa BIRINCHI marta joylashtirish uchun).
AWAITING_TPSL: dict[int, int] = {}


async def copy_target(sig) -> "asyncpg.Record | None":
    """Bu signalni yana QAYSI workspace'ga qo'shish mumkin.

    Egada bitta guruh VA bitta kanal bo'lishi mumkin (1789740 dagi
    qoida). Savdo ikkalasida ham e'lon qilingan bo'lsa, natija ham
    ikkalasida sanalishi kerak — lekin `signals.workspace_id` bitta.
    Shu sabab ikkinchi joyga NUSXA yaratiladi.

    `None` qaytadi: ikkinchi workspace yo'q, signal yopilgan, yoki
    allaqachon nusxalangan."""
    if sig["status"] not in ("PENDING", "ACTIVE") or sig["copied_from"] is not None:
        return None     # 360: nusxaning o'zi yana nusxalanmaydi (aslini ikkinchi marta qo'shib qo'yardi)
    # Bu funksiya BOSHQARUV EKRANI chizilayotganda chaqiriladi. Uchta
    # so'rov qiladi va ularning biri yiqilsa butun ekran ochilmay
    # qolardi — holbuki bu ekranning ASOSIY vazifasi (stop ko'chirish,
    # yopish) bazadagi bu qo'shimcha ma'lumotga bog'liq emas. Shuning
    # uchun xato yutiladi: tugma ko'rinmaydi, ekran esa ishlaydi.
    try:
        src = await db.get_workspace(sig["workspace_id"])
        if not src or src["type"] != "group":
            return None
        others = [w for w in await db.get_owned_group_workspaces(src["owner_id"])
                  if w["id"] != src["id"]]
        if not others:
            return None
        done = await db.signal_copies(sig["id"])
    except Exception:
        log.warning("Nusxa manzilini aniqlab bo'lmadi (#%s)", sig["id"], exc_info=True)
        return None
    for w in others:
        if w["id"] not in done:
            return w
    return None


async def _size_row(sig, full: bool, lang) -> list | None:
    """234: hajm (summa) kiritilmagan ochiq signalga "💰 Hajm" tugmasi.
    Masalan limit yaratilgan zahoti to'lib, summa TP/SL so'roviga
    yutilib ketgan bo'lsa (#979) — keyin ham kiritish mumkin bo'lsin."""
    if not full or sig["alloc_amount"] is not None or sig["status"] not in ("PENDING", "ACTIVE"):
        return None
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or wsx(ws, sig)["deposit"] is None:
        return None
    return [InlineKeyboardButton(i18n.t("man.btn_size", lang), callback_data=f"msize:{sig['id']}",
                                 api_kwargs={"style": "primary"})]


async def manage_view(sig, lang: str | None = None,
                      full: bool = True) -> tuple[str, InlineKeyboardMarkup]:
    """`full=False` — signal muallifi bo'lgan oddiy a'zo uchun (181):
    narx boshqaruvi to'liq, lekin egasining puli (kiritilgan summa, jonli
    foyda/zarar summasi) va "kanalga ham qo'shish" tugmasi ko'rsatilmaydi."""
    entry = float(sig["entry"])
    sid = sig["id"]
    # PENDING — signal hali entryga TEGMAGAN (limit hali bajarilmagan).
    # Shu holatda "bekor qilish" (endi urinib ko'rmaymiz) va "entry
    # o'zgartirish" (narx noto'g'ri kiritilgan yoki bozor siljigan bo'lsa)
    # mantiqiy — ACTIVE bo'lgandan keyin esa entry ALLAQACHON bajarilgan
    # hisoblanadi, uni "o'zgartirish" ma'nosiz.
    pending = sig["status"] == "PENDING"
    if sig["sl"] is None:
        # Limit to'ldi (yoki hali kutilmoqda), lekin TP/SL HALI
        # kiritilmagan (limit-keyin-TP/SL oqimi) — pastdagi boshqaruv
        # (stop/maqsad o'zgartirish, qisman yopish) TP/SL borligini
        # kutadi, shuning uchun bu yerda mavjud emas. Foydalanuvchini
        # to'g'ridan-to'g'ri TP/SL kiritishga yo'naltiramiz.
        rows = [[InlineKeyboardButton(i18n.t("man.btn_tpsl", lang),
                                       callback_data=f"tpsl:{sid}",
                                       api_kwargs={"style": "success"})]]
        if (sr := await _size_row(sig, full, lang)):
            rows.append(sr)
        if pending:
            rows.append([
                InlineKeyboardButton(i18n.t("man.btn_entry", lang), callback_data=f"mentry:{sid}"),
                InlineKeyboardButton(i18n.t("man.btn_cancel", lang), callback_data=f"close:{sid}"),
            ])
        rows.append([InlineKeyboardButton(i18n.t("menu.back", lang), callback_data="m:open"),
                     InlineKeyboardButton(i18n.t("menu.home", lang), callback_data="menu")])
        return (f"⚙️ <b>#{sid} {sig['symbol']} {sig['side']}</b>\n"
                f"{i18n.t('man.entry', lang)}: <b>{fmt_price(entry)}</b>\n\n"
                + i18n.t("man.no_tpsl", lang)), InlineKeyboardMarkup(rows)
    filled = float(sig["filled_pct"])
    realized = float(sig["realized_pct"])
    price = await safe_last_price(sig["market"], sig["symbol"])

    entry_lbl = i18n.t("man.entry_avg" if sig["entry_first"] is not None else "man.entry", lang)
    lines = [f"⚙️ <b>#{sig['id']} {sig['symbol']} {sig['side']}</b>",
             f"{entry_lbl}: <b>{fmt_price(entry)}</b> · "
             f"{i18n.t('man.stop', lang)}: <b>{fmt_price(float(sig['sl']))}</b>"]
    if sig["entry_first"] is not None:
        lines.append(i18n.t("man.entry_first", lang, p=fmt_price(float(sig["entry_first"]))))
    tps = [float(t) for t in sig["tps"]]
    lines.append(i18n.t("man.targets", lang) + ": " + " · ".join(
        f"{'✅' if i < sig['tp_hit'] else '◻️'}{fmt_price(t)}"
        for i, t in enumerate(tps)))
    # Foydalanuvchi: "ochiq signallarni kuzatishda nechpulga kirilgani
    # va hozir qancha summa ziyonda yoki foydada ekanligi yetishmayabti".
    # `alloc_amount` — 170-banddagi hajm (bo'sh depozitdan oshmaydigan).
    # Narxga bog'liq EMAS, shuning uchun quyidagi `if price` shartidan
    # OLDIN, har doim ko'rsatiladi (hajm belgilangan bo'lsa).
    alloc = (float(sig["alloc_amount"])
             if full and sig["alloc_amount"] is not None else None)
    if alloc is not None:
        lines.append(i18n.t("man.invested", lang, amt=alloc))
    if filled > 0:
        lines.append(i18n.t("man.closed_share", lang, pct=filled * 100, run=realized * lev(sig)))
    if price:
        # `live` — TO'LIQ pozitsiyaga nisbatan joriy foiz (yopilgan +
        # ochiq ulush birgalikda) — pastdagi `man.live(_money)` bilan
        # bir xil hisob, faqat endi shu foizning PUL qiymati ham
        # qo'shiladi: `live% * hajm`. Bu — signal RASMAN yopilganda
        # sanaladigan pul bilan bir xil formula (bot.py:1609,
        # `pnl/100*alloc_amount`), faqat hali yopilmagan holat uchun.
        live = (realized + max(0.0, 1.0 - filled) * tracker.pnl_at(
            sig["side"], entry, price)) * lev(sig)
        if alloc is not None:
            lines.append(i18n.t("man.live_money", lang, p=fmt_price(price),
                                live=live, m=live / 100 * alloc))
        else:
            lines.append(i18n.t("man.live", lang, p=fmt_price(price), live=live))
    else:
        lines.append(i18n.t("man.no_price", lang))

    be = " ✓" if sig["sl"] is not None and abs(float(sig["sl"]) - entry) < 1e-12 else ""   # 707: SL'siz signal
    rows = [
        [InlineKeyboardButton(i18n.t("man.btn_be", lang, be=be), callback_data=f"mbe:{sid}"),
         InlineKeyboardButton(i18n.t("man.btn_sl", lang), callback_data=f"msl:{sid}")],
        [InlineKeyboardButton(i18n.t("man.btn_tp", lang), callback_data=f"mtp:{sid}")],
    ]
    if pending:
        rows.append([InlineKeyboardButton(i18n.t("man.btn_entry", lang),
                                          callback_data=f"mentry:{sid}")])
    if (sr := await _size_row(sig, full, lang)):
        rows.append(sr)
    # Qo'shimcha kirish (190) — faqat to'liq ochiq pozitsiyada.
    pend_adds = await db.signal_adds(sid, "PENDING")
    if sig["status"] == "ACTIVE" and filled == 0:
        rows.append([
            InlineKeyboardButton(i18n.t("man.btn_add", lang), callback_data=f"madd:{sid}"),
            InlineKeyboardButton(i18n.t("man.btn_addlim", lang), callback_data=f"mlim:{sid}")])
    if pend_adds:
        lines.append(i18n.t("man.adds_pending", lang, lst=", ".join(
            fmt_price(float(a["price"])) for a in pend_adds)))
        rows.append([InlineKeyboardButton(i18n.t("man.btn_addlim_x", lang),
                                          callback_data=f"mlimx:{sid}")])
    if sig["status"] == "ACTIVE" and filled < 0.999:
        rows.append([
            InlineKeyboardButton("✂️ 25%", callback_data=f"mpc:{sid}:25"),
            InlineKeyboardButton("✂️ 50%", callback_data=f"mpc:{sid}:50"),
            InlineKeyboardButton("✂️ 75%", callback_data=f"mpc:{sid}:75"),
        ])
    # PENDING'da "yopish" tushunchasi yo'q (pozitsiya hali OCHILMAGAN) —
    # xuddi shu tugma (close:) close_now()da PENDING uchun ALLAQACHON
    # bekor qilish sifatida ishlaydi, faqat matni aniqroq qilib ko'rsatiladi.
    # Savdo ikkinchi joyda (kanal/guruh) ham e'lon qilingan bo'lsa —
    # natijani u yerda ham sanash. Tugma faqat qo'shish MUMKIN bo'lganda
    # chiqadi: ikkinchi workspace bor va hali nusxalanmagan.
    tgt = await copy_target(sig) if full else None
    if tgt:
        rows.append([InlineKeyboardButton(
            i18n.t("man.btn_copy_ch" if tgt["is_channel"] else "man.btn_copy_gr", lang),
            callback_data=f"sigcopy:{sid}:{tgt['id']}")])

    rows.append([InlineKeyboardButton(
        i18n.t("man.btn_cancel" if pending else "man.btn_close", lang),
        callback_data=f"close:{sid}", api_kwargs={"style": "danger"})])
    rows.append([InlineKeyboardButton(i18n.t("menu.back", lang), callback_data="m:open"),
                 InlineKeyboardButton(i18n.t("menu.home", lang), callback_data="menu")])
    return "\n".join(lines), InlineKeyboardMarkup(rows)


async def _manage_guard(q, bot):
    """Signalni oladi va huquqni tekshiradi. Mos bo'lmasa (None, None)."""
    lang = await user_lang(q.from_user.id)
    sig = await db.get_signal(int(q.data.split(":")[1]))
    if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
        await q.edit_message_text(i18n.t("man.gone", lang), reply_markup=menu_back_kb(lang))
        return None, None
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(bot, q.from_user.id, ws, sig):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return None, None
    return sig, ws


# ─────────────── Qo'shimcha kirish / o'rtachalash (190) ───────────────

async def _add_size_kb(sig, ws, action: str, levels: int, lang) -> tuple[str, list]:
    """Hajm tanlovi. Depozit rejimida ($, `alloc_amount` bor) — boshlang'ich
    pozitsiyaning 0.5x/1x/2x i dollarda, bo'sh depozitdan oshmaydigani;
    aks holda nisbat (0.5x/1x/2x). `levels` — nechta limit (har biriga
    shu hajm), bo'sh pul shunga bo'lib tekshiriladi."""
    sid = sig["id"]
    u0 = tracker.first_units(sig)
    usd = sig["alloc_amount"] is not None
    free = None
    ws = wsx(ws, sig)
    if usd and ws["deposit"] is not None:
        _, _, free = await free_deposit(ws)
    btns = []
    for k in (0.5, 1, 2):
        units = u0 * k
        if free is not None and units * levels > free + 1e-9:
            continue
        label = f"{k:g}x → {units:,.0f}$" if usd else f"{k:g}x"
        btns.append(InlineKeyboardButton(label, callback_data=f"{action}:{sid}:{units:.4f}"))
    rows = [btns] if btns else []
    rows.append([InlineKeyboardButton(i18n.t("man.btn_add_custom", lang),
                                      callback_data=f"{action}c:{sid}")])
    rows.append(list(manage_back_kb(sid, lang).inline_keyboard[0]))
    note = (i18n.t("man.add_size_usd", lang, u0=u0, free=free if free is not None else 0)
            if usd else i18n.t("man.add_size_x", lang))
    return note, rows


async def _add_guard(q, bot):
    """`_manage_guard` + qo'shimcha kirish shartlari. Depozit rejimida ($)
    faqat egasi/admin: bu egasining puli (180 dagi qoida)."""
    sig, ws = await _manage_guard(q, bot)
    if not sig:
        return None, None
    lang = await user_lang(q.from_user.id)
    if sig["status"] != "ACTIVE" or float(sig["filled_pct"]) > 0 or sig["sl"] is None:
        await q.answer(i18n.t("man.add_not_allowed", lang), show_alert=True)
        return None, None
    if sig["alloc_amount"] is not None and not can_manage(q.from_user.id, ws):
        await q.answer(i18n.t("man.add_money_owner", lang), show_alert=True)
        return None, None
    return sig, ws


def _add_side_ok(sig, price: float) -> bool:
    """Narx stopning to'g'ri tomonidami (LONG: stopdan yuqori)."""
    sl = float(sig["sl"])
    return price > sl if sig["side"] == "LONG" else price < sl


async def on_size_btn(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """234: "💰 Hajm" — kiritilmay qolgan pozitsiya summasini so'raydi."""
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    sig = await db.get_signal(int(q.data.split(":")[1]))
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not (sig and ws and sig["alloc_amount"] is None
            and sig["status"] in ("PENDING", "ACTIVE") and can_manage(uid, ws)):
        return
    ws = wsx(ws, sig)
    if ws["deposit"] is None:
        return
    AWAITING_TPSL.pop(uid, None)
    await ask_personal_alloc(q.message, ws, sig["id"], dict(sig), uid)


async def on_add_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"➕ Hozirgi narxda qo'shish" — joriy narx, o'rtacha va hajm tanlovi."""
    q = update.callback_query
    await q.answer()
    sig, ws = await _add_guard(q, ctx.bot)
    if not sig:
        return
    lang = await user_lang(q.from_user.id)
    price = await safe_last_price(sig["market"], sig["symbol"], fresh=True)
    if not price:
        await q.answer(i18n.t("man.add_no_price", lang), show_alert=True)
        return
    entry = float(sig["entry"])
    note, rows = await _add_size_kb(sig, ws, "maddgo", 1, lang)
    await q.edit_message_text(
        i18n.t("man.add_head", lang, sid=sig["id"], sym=sig["symbol"], p=fmt_price(price),
               avg=fmt_price(entry), pnl=tracker.pnl_at(sig["side"], entry, price) * lev(sig))
        + "\n\n" + note,
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows))


async def act_add(ctx, uid: int, sig, ws, units: float, lang) -> tuple[bool, str]:
    """248: hozirgi narxda qo'shish (bot va Mini App). (ok, matn)."""
    if sig["status"] != "ACTIVE" or float(sig["filled_pct"]) > 0 or sig["sl"] is None:
        return False, i18n.t("man.add_not_allowed", lang)
    usd = sig["alloc_amount"] is not None
    if usd and not can_manage(uid, ws):
        return False, i18n.t("man.add_money_owner", lang)
    if units <= 0:
        return False, i18n.t("man.bad_number", lang)
    ws = wsx(ws, sig)
    if usd and ws["deposit"] is not None:
        _, _, free = await free_deposit(ws)
        if units > free + 1e-9:
            return False, i18n.t("man.add_over", lang, free=free)
    price = await safe_last_price(sig["market"], sig["symbol"], fresh=True)
    if not price:
        return False, i18n.t("man.add_no_price", lang)
    if not _add_side_ok(sig, price):
        return False, i18n.t("man.add_past_sl", lang)
    res = await db.add_market(sig["id"], price, units, usd)
    if not res:
        return False, i18n.t("man.add_not_allowed", lang)
    t_add = await tournament.scale_for_add(sig["id"], res["ratio"])
    await notify_group(ctx, ws, sig, tw("ev.add_mkt", ws, sid=sig["id"], sym=sig["symbol"],
                                        p=fmt_price(price), avg=fmt_price(res["entry"])))
    txt = i18n.t("man.add_done", lang, p=fmt_price(price), avg=fmt_price(res["entry"]))
    if t_add:
        txt += "\n" + i18n.t("man.add_tourney", lang, amt=t_add)
    return True, txt


async def _do_market_add(message, ctx, uid: int, sig_id: int, units: float) -> None:
    """Hozirgi (yangi olingan) narxda qo'shish, guruhga xabar, turnir."""
    lang = await user_lang(uid)
    sig = await db.get_signal(sig_id)
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not sig or not ws or not await can_manage_signal(ctx.bot, uid, ws, sig):
        await message.reply_text(i18n.t("man.no_right", lang))
        return
    ok, txt = await act_add(ctx, uid, sig, ws, units, lang)
    if not ok:
        await message.reply_text(txt)
        return
    text, kb = await manage_view(await db.get_signal(sig_id), lang,
                                 full=can_manage(uid, ws))
    await message.reply_text(txt + "\n\n" + text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def on_add_go(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, _ = await _add_guard(q, ctx.bot)
    if not sig:
        return
    try:
        await q.edit_message_reply_markup(None)
    except Exception:
        pass
    await _do_market_add(q.message, ctx, q.from_user.id, sig["id"], float(q.data.split(":")[2]))


async def on_addlim_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"📌 Qo'shimcha limit" — narx(lar)ni so'raydi."""
    q = update.callback_query
    await q.answer()
    sig, _ = await _add_guard(q, ctx.bot)
    if not sig:
        return
    lang = await user_lang(q.from_user.id)
    price = await safe_last_price(sig["market"], sig["symbol"])
    AWAITING_ADDLIM[q.from_user.id] = sig["id"]
    key = "man.ask_addlim_long" if sig["side"] == "LONG" else "man.ask_addlim_short"
    await q.edit_message_text(
        i18n.t(key, lang, sid=sig["id"], sym=sig["symbol"],
               p=fmt_price(price) if price else "—", sl=fmt_price(float(sig["sl"]))),
        parse_mode=ParseMode.HTML, reply_markup=manage_back_kb(sig["id"], lang))


async def _do_place_limits(message, ctx, uid: int, sig_id: int, units: float) -> None:
    lang = await user_lang(uid)
    pend = PENDING_ADDLIM.pop(uid, None)
    sig = await db.get_signal(sig_id)
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not pend or pend[0] != sig_id or not sig or not ws:
        await message.reply_text(i18n.t("man.gone", lang), reply_markup=menu_back_kb(lang))
        return
    if not await can_manage_signal(ctx.bot, uid, ws, sig) or sig["status"] != "ACTIVE" \
            or float(sig["filled_pct"]) > 0:
        await message.reply_text(i18n.t("man.add_not_allowed", lang))
        return
    ok, lst = await act_addlim(ctx, uid, sig, ws, pend[1], units, lang)
    if not ok:
        PENDING_ADDLIM[uid] = pend
        await message.reply_text(lst)
        return
    text, kb = await manage_view(await db.get_signal(sig_id), lang, full=can_manage(uid, ws))
    await message.reply_text(i18n.t("man.addlim_done", lang, lst=lst) + "\n\n" + text,
                             parse_mode=ParseMode.HTML, reply_markup=kb)


async def act_addlim(ctx, uid: int, sig, ws, prices: list, units: float, lang) -> tuple[bool, str]:
    """248: qo'shimcha limit(lar) (bot va Mini App). Muvaffaqiyatda — narxlar
    ro'yxati matni, aks holda xato matni."""
    usd = sig["alloc_amount"] is not None
    if usd and not can_manage(uid, ws):
        return False, i18n.t("man.add_money_owner", lang)
    if units <= 0 or not prices:
        return False, i18n.t("man.bad_number", lang)
    ws = wsx(ws, sig)
    if usd and ws["deposit"] is not None:
        _, _, free = await free_deposit(ws)
        if units * len(prices) > free + 1e-9:
            return False, i18n.t("man.add_over", lang, free=free)
    await db.place_add_limits(sig["id"], prices, units, usd)
    lst = ", ".join(fmt_price(p) for p in prices)
    await notify_group(ctx, ws, sig, tw("ev.add_lim", ws, sid=sig["id"], sym=sig["symbol"], lst=lst))
    return True, lst


async def addlim_check(sig, prices: list, lang) -> str | None:
    """Limit narxlari to'g'rimi: stopdan to'g'ri tomonda va joriy narxdan
    "orqada" (LONG — pastda). Xato bo'lsa — HTML matn."""
    price = await safe_last_price(sig["market"], sig["symbol"], fresh=True)
    if not prices or len(prices) > 5:
        return i18n.t("man.addlim_bad", lang)
    long_ = sig["side"] == "LONG"
    bad = [p for p in prices
           if not (_add_side_ok(sig, p) and (price is None or (p < price if long_ else p > price)))]
    if bad:
        return i18n.t("man.addlim_range_long" if long_ else "man.addlim_range_short",
                      lang, bad=", ".join(fmt_price(p) for p in bad),
                      p=fmt_price(price) if price else "—", sl=fmt_price(float(sig["sl"])))
    return None


async def on_addlim_go(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, _ = await _add_guard(q, ctx.bot)
    if not sig:
        return
    try:
        await q.edit_message_reply_markup(None)
    except Exception:
        pass
    await _do_place_limits(q.message, ctx, q.from_user.id, sig["id"], float(q.data.split(":")[2]))


async def on_add_custom(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"✍️ O'zim yozaman" — hajm matn bilan ($ yoki nisbat)."""
    q = update.callback_query
    await q.answer()
    sig, _ = await _add_guard(q, ctx.bot)
    if not sig:
        return
    lang = await user_lang(q.from_user.id)
    action = q.data.split(":")[0][:-1]          # "maddgoc" -> "maddgo"
    AWAITING_ADDSIZE[q.from_user.id] = (sig["id"], action)
    await q.edit_message_text(i18n.t(
        "man.ask_add_usd" if sig["alloc_amount"] is not None else "man.ask_add_x", lang),
        parse_mode=ParseMode.HTML, reply_markup=manage_back_kb(sig["id"], lang))


async def on_addlim_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, ws = await _manage_guard(q, ctx.bot)
    if not sig:
        return
    n = await db.cancel_pending_adds(sig["id"])
    if n:
        await notify_group(ctx, ws, sig, tw("ev.add_lim_x", ws, sid=sig["id"], sym=sig["symbol"]))
    await _show_manage(q, sig["id"])


def _parse_prices(text: str) -> list[float]:
    out = []
    for tok in re.split(r"[\s;]+", text.replace(", ", " ").strip()):
        if not tok:
            continue
        p = _parse_price(tok)
        if p is None or p <= 0:
            return []
        out.append(p)
    return out


async def handle_add_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> bool:
    """Qo'shimcha kirish uchun matnli javoblar (190). Ishlangan bo'lsa True."""
    uid = update.effective_user.id
    msg = update.effective_message
    text = (msg.text or "").strip()

    if uid in AWAITING_ADDSIZE:
        sid, action = AWAITING_ADDSIZE.pop(uid)
        lang = await user_lang(uid)
        sig = await db.get_signal(sid)
        v = _parse_price(text)
        if not sig or v is None or v <= 0:
            if sig:
                AWAITING_ADDSIZE[uid] = (sid, action)
            await msg.reply_text(i18n.t("man.bad_number", lang))
            return True
        units = v if sig["alloc_amount"] is not None else v * tracker.first_units(sig)
        if action == "maddgo":
            await _do_market_add(msg, ctx, uid, sid, units)
        else:
            await _do_place_limits(msg, ctx, uid, sid, units)
        return True

    sid = AWAITING_ADDLIM.pop(uid, None)
    if not sid:
        return False
    lang = await user_lang(uid)
    sig = await db.get_signal(sid)
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not sig or not ws or sig["status"] != "ACTIVE" or float(sig["filled_pct"]) > 0:
        await msg.reply_text(i18n.t("man.add_not_allowed", lang), reply_markup=menu_back_kb(lang))
        return True
    prices = _parse_prices(text)
    price = await safe_last_price(sig["market"], sig["symbol"], fresh=True)
    if not prices or len(prices) > 5:
        AWAITING_ADDLIM[uid] = sid
        await msg.reply_text(i18n.t("man.addlim_bad", lang), parse_mode=ParseMode.HTML)
        return True
    sl = float(sig["sl"])
    long_ = sig["side"] == "LONG"
    bad = [p for p in prices
           if not (_add_side_ok(sig, p) and (price is None or (p < price if long_ else p > price)))]
    if bad:
        AWAITING_ADDLIM[uid] = sid
        await msg.reply_text(i18n.t("man.addlim_range_long" if long_ else "man.addlim_range_short",
                                    lang, bad=", ".join(fmt_price(p) for p in bad),
                                    p=fmt_price(price) if price else "—", sl=fmt_price(sl)),
                             parse_mode=ParseMode.HTML)
        return True
    prices = sorted(set(prices), reverse=long_)
    PENDING_ADDLIM[uid] = (sid, prices)
    note, rows = await _add_size_kb(sig, ws, "mlimgo", len(prices), lang)
    await msg.reply_text(
        i18n.t("man.addlim_size", lang, lst=", ".join(fmt_price(p) for p in prices)) + "\n\n" + note,
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows))
    return True


async def notify_group(ctx, ws, sig, text: str) -> None:
    """O'zgarishni guruhga — asl signal postiga javob qilib yozadi."""
    try:
        await db.add_signal_event(sig["id"], text)     # 300: terminal "Tarix"
    except Exception:
        log.warning("Signal hodisasi yozilmadi (#%s)", sig["id"])
    if ws["type"] == "group" and ws["group_chat_id"]:
        try:
            await ctx.bot.send_message(
                ws["group_chat_id"], pub(ws, text), parse_mode=ParseMode.HTML,
                reply_to_message_id=sig["group_msg_id"],
                allow_sending_without_reply=True,
                message_thread_id=ws["group_topic_id"])
        except Exception:
            log.exception("Guruhga o'zgarish xabari yuborilmadi")


async def _show_manage(q, sig_id: int) -> None:
    sig = await db.get_signal(sig_id)
    if not sig:
        return
    ws = await db.get_workspace(sig["workspace_id"])
    full = bool(ws) and can_manage(q.from_user.id, ws)
    text, kb = await manage_view(sig, await user_lang(q.from_user.id), full=full)
    try:
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except Exception:
        await q.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


def manage_back_kb(sid: int, lang: str | None) -> InlineKeyboardMarkup:
    """Boshqaruvdagi matn so'rovlari ostida (193): signal boshqaruviga qaytish."""
    return InlineKeyboardMarkup([[InlineKeyboardButton(
        i18n.t("menu.back", lang), callback_data=f"mng:{sid}")]])


def clear_manage_waits(uid: int) -> None:
    """Boshqaruvdagi barcha matn kutishlarini bekor qiladi — "◀️ Ortga"
    bosilgach keyingi yozilgan raqam eski so'rovga (masalan yangi stop
    deb) tushib qolmasin."""
    for d in (AWAITING_SL, AWAITING_TPS, AWAITING_ENTRY, AWAITING_TPSL,
              AWAITING_ADDLIM, PENDING_ADDLIM, AWAITING_ADDSIZE,
              AWAITING_DF, DF_PENDING):
        d.pop(uid, None)


async def on_manage(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    clear_manage_waits(q.from_user.id)
    sig, _ = await _manage_guard(q, ctx.bot)
    if sig:
        await _show_manage(q, sig["id"])


async def on_manage_be(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Stopni kirish narxiga ko'chirish — eng ko'p ishlatiladigan amal,
    shuning uchun alohida tugma."""
    q = update.callback_query
    await q.answer()
    sig, ws = await _manage_guard(q, ctx.bot)
    if not sig:
        return
    lang = await user_lang(q.from_user.id)
    err = await act_be(ctx, ws, sig, lang)
    if err:
        await q.answer(err, show_alert=True)
        return
    await _show_manage(q, sig["id"])


async def act_be(ctx, ws, sig, lang) -> str | None:
    """238: stopni kirishga ko'chirish (bot tugmasi va Mini App uchun umumiy).
    Xato bo'lsa — odamga ko'rsatiladigan matn, muvaffaqiyatda None."""
    if sig["sl"] is None:
        return i18n.t("man.no_tpsl", lang)
    entry = float(sig["entry"])
    if abs(float(sig["sl"]) - entry) < 1e-12:
        return i18n.t("man.be_already", lang)
    # "✏️ Stop" oqimidagi bilan bir xil ogohlantirish — narx allaqachon
    # kirish narxidan "narigi tomonda" bo'lsa, breakeven'ga ko'chirish
    # signalni DARHOL yopib yuboradi.
    try:
        live_price = await tracker.provider(sig["market"]).last_price(
            sig["symbol"], fresh=True)
    except Exception:
        live_price = None
    if live_price:
        breached = (live_price <= entry) if sig["side"] == "LONG" else (live_price >= entry)
        if breached:
            return i18n.t("man.be_breached", lang, p=fmt_price(live_price),
                          dir=i18n.t("man.dir_below" if sig["side"] == "LONG"
                                     else "man.dir_above", lang))
    await db.set_stop(sig["id"], entry)
    await notify_group(ctx, ws, sig, tw("ev.be_moved", ws, sid=sig["id"],
                                        sym=sig["symbol"], p=fmt_price(entry)))
    return None


async def on_manage_sl(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, _ = await _manage_guard(q, ctx.bot)
    if not sig:
        return
    AWAITING_SL[q.from_user.id] = sig["id"]
    lang = await user_lang(q.from_user.id)
    await q.edit_message_text(
        i18n.t("man.ask_sl", lang, sid=sig["id"],
               sym=sig["symbol"], cur=fmt_price(float(sig["sl"]))),
        parse_mode=ParseMode.HTML, reply_markup=manage_back_kb(sig["id"], lang))


async def on_manage_entry(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, _ = await _manage_guard(q, ctx.bot)
    if not sig:
        return
    lang = await user_lang(q.from_user.id)
    if sig["status"] != "PENDING":
        await q.answer(i18n.t("man.entry_pending_only", lang), show_alert=True)
        return
    AWAITING_ENTRY[q.from_user.id] = sig["id"]
    await q.edit_message_text(
        i18n.t("man.ask_entry", lang, sid=sig["id"], sym=sig["symbol"],
               cur=fmt_price(float(sig["entry"]))),
        parse_mode=ParseMode.HTML, reply_markup=manage_back_kb(sig["id"], lang))


async def on_manage_tp(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, _ = await _manage_guard(q, ctx.bot)
    if not sig:
        return
    AWAITING_TPS[q.from_user.id] = sig["id"]
    cur = " ".join(fmt_price(float(t)) for t in sig["tps"])
    lang = await user_lang(q.from_user.id)
    await q.edit_message_text(
        i18n.t("man.ask_tps", lang, sid=sig["id"], sym=sig["symbol"], cur=cur),
        parse_mode=ParseMode.HTML, reply_markup=manage_back_kb(sig["id"], lang))


async def on_manage_partial(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig, ws = await _manage_guard(q, ctx.bot)
    if not sig:
        return
    pct = int(q.data.split(":")[2])
    ok, msg, closed = await act_partial(ctx, ws, sig, pct, q.from_user.id)
    if not ok:
        await q.answer(msg, show_alert=True)
        return
    if closed:
        plang = await user_lang(q.from_user.id)
        await q.edit_message_text(msg, parse_mode=ParseMode.HTML,
                                  reply_markup=menu_back_kb(plang))
        return
    await _show_manage(q, sig["id"])


async def act_partial(ctx, ws, sig, pct: int, uid: int) -> tuple[bool, str, bool]:
    """238: qisman yopish (bot va Mini App uchun umumiy).
    Qaytaradi: (muvaffaqiyat, odamga matn, to'liq yopildimi)."""
    plang = await user_lang(uid)
    if sig["status"] != "ACTIVE" or sig["sl"] is None:
        return False, i18n.t("man.partial_failed", plang), False
    ev = await tracker.partial_close(sig["id"], pct / 100)
    if not ev:
        return False, i18n.t("man.partial_failed", plang), False

    if ev["closes"]:
        # Depozit avtomatik yopilishdagidek yangilanadi, aks holda u jimgina
        # haqiqatdan uzoqlashib ketardi.
        if sig["alloc_amount"] is not None and ev["pnl"] is not None:
            await db.apply_deposit_delta(
                ws["id"], ev["pnl"] * lev(sig) / 100 * float(sig["alloc_amount"]), is_fut(sig))
        icon = "✅" if (ev["pnl"] or 0) >= 0 else "❌"
        rtxt = f" ({ev['r']:+.2f}R)" if ev["r"] is not None else ""
        # Qisman yopish OXIRGI qismni ham yopdi — bu ham TO'LIQ yopilish,
        # shuning uchun natija boshqa ikki yo'l bilan AYNI ko'rinishda
        # (grafik + ulashish kartasi) ketadi.
        sig2 = await db.get_signal(sig["id"])
        if sig2:
            await send_close_result(
                ctx, ws, sig2,
                tw("ev.partial_rest", ws, icon=icon, sid=sig["id"],
                   sym=sig["symbol"], p=fmt_price(ev["price"]),
                   pnl=ev["pnl"] * lev(sig), rtxt=rtxt),
                ref_uid=uid)
        return True, i18n.t("man.closed_full", plang, icon=icon, sid=sig["id"],
                            sym=sig["symbol"], pnl=ev["pnl"] * lev(sig), rtxt=rtxt), True

    await notify_group(ctx, ws, sig, tw(
        "ev.partial", ws, sid=sig["id"], sym=sig["symbol"], pct=pct,
        p=fmt_price(ev["price"]), run=ev["running"] * lev(sig), rest=(1 - ev["filled"]) * 100))
    return True, i18n.t("app.partial_ok", plang, pct=pct, p=fmt_price(ev["price"])), False


async def act_sl(ctx, ws, sig, price: float, lang) -> str | None:
    """238: yangi stop (bot matni va Mini App uchun umumiy). Xato — HTML matn."""
    # 225: futures — yangi stop likvidatsiyadan narida bo'lmasin.
    liq = parsing.liq_price(sig["side"], float(sig["entry"]), sig["leverage"])
    if liq is not None and ((sig["side"] == "LONG" and price <= liq)
                            or (sig["side"] == "SHORT" and price >= liq)):
        return html.escape(i18n.t("err.sl_liq", lang, liq=fmt_price(liq), lev=sig["leverage"]))
    # Bu yerda MASOFA chegarasi ATAYLAB YO'Q (avval entrydan ±50%
    # tashqarisi rad etilardi). Foydalanuvchi: "har bir odamni riski
    # o'ziga bog'liq". Xavfli holat — stopni narxning NARIGI tomoniga
    # qo'yib signalni bexosdan darhol yopish — pastdagi "breached"
    # ogohlantirishi bilan baribir tutiladi; uzoqdagi, lekin TO'G'RI
    # tomondagi stop esa hech kimga zarar qilmaydi (u shunchaki
    # tegmaydi).
    # Foydalanuvchi: "stopni ko'tarsam, narx hali yetmagan bo'lsa ham
    # erta yopib yuboryapti". Sabab — agar yangi stop JORIY narxning
    # NARIGI tomonida bo'lsa (LONG: narx allaqachon stopdan PAST;
    # SHORT: allaqachon BALAND), signal KEYINGI tekshiruvda (odatda
    # sekundlar ichida) DARHOL yopiladi — bu texnik jihatdan to'g'ri
    # (stop haqiqatan ham allaqachon "tegilgan"), lekin foydalanuvchiga
    # "narx hali yetmagan" bo'lib tuyuladi, chunki ular buni CHART
    # dagi narx bilan emas, o'z fikridagi narx bilan solishtirishgan.
    # Shu sabab oldindan ANIQ ogohlantiramiz, jimgina qabul qilmaymiz.
    try:
        live_price = await tracker.provider(sig["market"]).last_price(
            sig["symbol"], fresh=True)
    except Exception:
        live_price = None
    if live_price:
        side = sig["side"]
        breached = (live_price <= price) if side == "LONG" else (live_price >= price)
        if breached:
            return i18n.t("man.sl_breached", lang, p=fmt_price(live_price),
                          dir=i18n.t("man.dir_below_caps" if side == "LONG"
                                     else "man.dir_above_caps", lang))
    await db.set_stop(sig["id"], price)
    await notify_group(ctx, ws, sig, tw("ev.stop_moved", ws, sid=sig["id"],
                                        sym=sig["symbol"], p=fmt_price(price)))
    return None


async def act_tps(ctx, ws, sig, tps: list, lang) -> tuple[str | None, str]:
    """248: maqsadlarni o'zgartirish (bot matni va Mini App)."""
    tps = [float(x) for x in tps if x and float(x) > 0]
    if not tps:
        return i18n.t("man.bad_format", lang), ""
    # Allaqachon bajarilgan maqsadlardan kam qoldirib bo'lmaydi — tp_hit
    # indeksi ro'yxatdan chiqib ketib, kuzatuv chalkashib qolardi.
    if len(tps) < sig["tp_hit"]:
        return i18n.t("man.tps_too_few", lang, n=sig["tp_hit"]), ""
    tps = sorted(set(tps), reverse=(sig["side"] == "SHORT"))
    await db.set_tps(sig["id"], tps)
    shown = " · ".join(fmt_price(t) for t in tps)
    await notify_group(ctx, ws, sig, tw("ev.tps_changed", ws, sid=sig["id"],
                                        sym=sig["symbol"], tps=f"<b>{shown}</b>"))
    return None, shown


async def act_entry(ctx, ws, sig, price: float, lang) -> str | None:
    """248: kirish narxini o'zgartirish — faqat PENDING (bot va Mini App)."""
    if sig["status"] != "PENDING":
        return i18n.t("man.entry_locked", lang)
    old_entry = float(sig["entry"])
    # Eski entrydan juda uzoq qiymat deyarli doim xato yozuv — bejiz
    # noto'g'ri narxda signal "aktivlashtirib" yuborilmasligi uchun.
    if not (old_entry * 0.5 <= price <= old_entry * 1.5):
        return i18n.t("man.entry_far", lang)
    if sig["sl"] is not None:
        err = parsing.validate({
            "entry": price, "sl": float(sig["sl"]),
            "tps": [float(t) for t in sig["tps"]], "side": sig["side"],
            "leverage": sig["leverage"],
        }, lang)
        if err:
            return i18n.t("man.entry_conflict", lang, err=err)
    await db.set_entry(sig["id"], price)
    await notify_group(ctx, ws, sig, tw("ev.entry_changed", ws, sid=sig["id"],
                                        sym=sig["symbol"], p=fmt_price(price)))
    return None


async def handle_manage_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> bool:
    """Yangi stop / yangi maqsadlar matni. Ishlov berilgan bo'lsa True."""
    uid = update.effective_user.id
    msg = update.effective_message
    text = (msg.text or "").strip()
    lang = await user_lang(uid)

    sig_id = AWAITING_SL.pop(uid, None)
    if sig_id:
        sig = await db.get_signal(sig_id)
        if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
            await msg.reply_text(i18n.t("man.sig_closed", lang), reply_markup=menu_back_kb(lang))
            return True
        price = _parse_price(text)
        if price is None or price <= 0:
            AWAITING_SL[uid] = sig_id
            await msg.reply_text(i18n.t("man.bad_number", lang))
            return True
        ws = await db.get_workspace(sig["workspace_id"])
        if not ws or not await can_manage_signal(ctx.bot, uid, ws, sig):
            return True
        err = await act_sl(ctx, ws, sig, price, lang)
        if err:
            AWAITING_SL[uid] = sig_id
            await msg.reply_text(err, parse_mode=ParseMode.HTML)
            return True
        await msg.reply_text(i18n.t("man.stop_set", lang, p=fmt_price(price)),
                              parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return True

    sig_id = AWAITING_TPS.pop(uid, None)
    if sig_id:
        sig = await db.get_signal(sig_id)
        if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
            await msg.reply_text(i18n.t("man.sig_closed", lang), reply_markup=menu_back_kb(lang))
            return True
        tps = [x for x in (_parse_price(x) for x in text.split()) if x and x > 0]
        if not tps:
            AWAITING_TPS[uid] = sig_id
            await msg.reply_text(i18n.t("man.bad_format", lang))
            return True
        ws = await db.get_workspace(sig["workspace_id"])
        if not ws or not await can_manage_signal(ctx.bot, uid, ws, sig):
            return True
        err, shown = await act_tps(ctx, ws, sig, tps, lang)
        if err:
            AWAITING_TPS[uid] = sig_id
            await msg.reply_text(err)
            return True
        await msg.reply_text(i18n.t("man.tps_set", lang, tps=shown),
                              parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return True

    sig_id = AWAITING_ENTRY.pop(uid, None)
    if sig_id:
        sig = await db.get_signal(sig_id)
        if not sig or sig["status"] != "PENDING":
            await msg.reply_text(i18n.t("man.entry_locked", lang),
                                  reply_markup=menu_back_kb(lang))
            return True
        price = _parse_price(text)
        if price is None or price <= 0:
            AWAITING_ENTRY[uid] = sig_id
            await msg.reply_text(i18n.t("man.bad_number", lang))
            return True
        ws = await db.get_workspace(sig["workspace_id"])
        if not ws or not await can_manage_signal(ctx.bot, uid, ws, sig):
            return True
        err = await act_entry(ctx, ws, sig, price, lang)
        if err:
            AWAITING_ENTRY[uid] = sig_id
            await msg.reply_text(err)
            return True
        await msg.reply_text(i18n.t("man.entry_set", lang, p=fmt_price(price)),
                              parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return True

    return False


def _tpsl_prompt(sig_id: int, symbol: str, lang: str | None = None) -> str:
    return i18n.t("tpsl.prompt", lang, sid=sig_id, sym=symbol)


async def handle_tpsl_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> bool:
    """Limit to'lib, TP/SL HALI kiritilmagan signal uchun birinchi marta
    TP/SL javobi. Ishlov berilgan bo'lsa True (`AWAITING_TPS`dan farqli —
    u ALLAQACHON mavjud TP'larni o'zgartiradi, bu esa birinchi joylashtirish)."""
    uid = update.effective_user.id
    msg = update.effective_message
    text = (msg.text or "").strip()

    sig_id = AWAITING_TPSL.pop(uid, None)
    if not sig_id:
        return False

    lang = await user_lang(uid)
    sig = await db.get_signal(sig_id)
    if not sig or sig["status"] != "ACTIVE" or sig["sl"] is not None:
        # Signal allaqachon yopilgan, yoki (masalan boshqa yo'l bilan)
        # TP/SL allaqachon o'rnatilgan bo'lsa — bu javob endi ma'nosiz.
        await msg.reply_text(i18n.t("tpsl.not_needed", lang), reply_markup=menu_back_kb(lang))
        return True

    parsed = parsing.parse_tp_sl(text)
    if parsed is None:
        AWAITING_TPSL[uid] = sig_id
        await msg.reply_text(i18n.t("tpsl.unreadable", lang), parse_mode=ParseMode.HTML)
        return True

    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(ctx.bot, uid, ws, sig):
        return True
    err, body = await act_tpsl(ctx, ws, sig, parsed["sl"], parsed["tps"], lang)
    if err:
        AWAITING_TPSL[uid] = sig_id
        await msg.reply_text(i18n.t("tpsl.retry", lang, err=err))
        return True
    await msg.reply_text(i18n.t("tpsl.placed", lang, body=body),
                         parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
    return True


async def act_tpsl(ctx, ws, sig, sl: float, tps: list, lang) -> tuple[str | None, str]:
    """248: limit to'lgandan keyin birinchi TP/SL (bot matni va Mini App).
    Qaytaradi: (xato matni yoki None, odamga karta matni)."""
    if sig["status"] != "ACTIVE" or sig["sl"] is not None:
        return i18n.t("tpsl.not_needed", lang), ""
    entry = float(sig["entry"])
    side = sig["side"]
    tps = sorted(set(tps), reverse=(side == "SHORT"))
    err = parsing.validate({"entry": entry, "sl": sl, "tps": tps,
                            "side": side, "leverage": sig["leverage"]}, lang)
    if err:
        return err, ""
    await db.set_tp_sl(sig["id"], sl, tps)
    # Karta IKKI MARTA chiziladi: shaxsiy javob odamning tilida, guruh
    # posti esa guruh tilida.
    d = {"symbol": sig["symbol"], "side": side, "entry": entry,
         "sl": sl, "tps": tps, "market": sig["market"]}
    await notify_group(ctx, ws, sig, tw("ev.tpsl_placed", ws, sid=sig["id"],
                                        sym=sig["symbol"],
                                        body=draft_text(d, sig["id"], ws_lang(ws))
                                        + await sig_author_line(ws, sig, ws_lang(ws))))
    return None, draft_text(d, sig["id"], lang)


async def on_tpsl_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"📐 TP/SL kiriting" tugmasi — dastlabki DM so'rovi o'tkazib
    yuborilgan/kechiktirilgan bo'lsa, AWAITING_TPSL'ni qayta yoqadi."""
    q = update.callback_query
    await q.answer()
    sig_id = int(q.data.split(":", 1)[1])
    lang = await user_lang(q.from_user.id)
    sig = await db.get_signal(sig_id)
    if not sig or sig["status"] != "ACTIVE" or sig["sl"] is not None:
        await q.answer(i18n.t("tpsl.not_needed", lang), show_alert=True)
        return
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(ctx.bot, q.from_user.id, ws, sig):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return
    AWAITING_TPSL[q.from_user.id] = sig_id
    await q.message.reply_text(_tpsl_prompt(sig_id, sig["symbol"], lang),
                                parse_mode=ParseMode.HTML,
                                reply_markup=manage_back_kb(sig_id, lang))


async def on_close_request(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig_id = int(q.data.split(":", 1)[1])
    lang = await user_lang(q.from_user.id)
    sig = await db.get_signal(sig_id)
    if not sig or sig["status"] not in ("PENDING", "ACTIVE"):
        await q.edit_message_text(i18n.t("man.gone", lang), reply_markup=menu_back_kb(lang))
        return
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(ctx.bot, q.from_user.id, ws, sig):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return

    if sig["status"] == "PENDING":
        text = i18n.t("close.ask_pending", lang, sid=sig_id, sym=sig["symbol"])
    else:
        price = await safe_last_price(sig["market"], sig["symbol"])
        est_txt = ""
        if price:
            entry = float(sig["entry"])
            filled = float(sig["filled_pct"])
            realized = float(sig["realized_pct"])
            rest = max(0.0, 1.0 - filled)
            est = (realized + rest * tracker.pnl_at(sig["side"], entry, price)) * lev(sig)
            est_txt = f" (~{est:+.2f}%)"
        text = i18n.t("close.ask_active", lang, sid=sig_id, sym=sig["symbol"],
                      est=est_txt)

    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton(i18n.t("close.btn_yes", lang), callback_data=f"closeok:{sig_id}"),
        InlineKeyboardButton(i18n.t("close.btn_no", lang), callback_data="closeno"),
    ]])
    await q.edit_message_text(text, reply_markup=kb)


async def on_close_confirm(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    sig_id = int(q.data.split(":", 1)[1])
    lang = await user_lang(q.from_user.id)
    sig = await db.get_signal(sig_id)
    if not sig:
        await q.edit_message_text(i18n.t("close.not_found", lang), reply_markup=menu_back_kb(lang))
        return
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(ctx.bot, q.from_user.id, ws, sig):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return

    ok, msg = await act_close(ctx, ws, sig, q.from_user.id, lang)
    await q.edit_message_text(msg, reply_markup=menu_back_kb(lang))


async def act_close(ctx, ws, sig, uid: int, lang) -> tuple[bool, str]:
    """238: to'liq yopish / PENDING'ni bekor qilish (bot va Mini App)."""
    sig_id = sig["id"]
    ev = await tracker.close_now(sig_id)
    if not ev:
        return False, i18n.t("close.failed", lang)

    if ev["status"] == "CANCELLED":
        return True, i18n.t("close.cancelled_sig", lang, sid=sig_id, sym=ev["symbol"])

    pnl, r = ev["pnl"] * lev(sig), ev["r"]

    # poll_job() avtomatik yopilganda depozitni yangilaydi — qo'lda yopish ham
    # xuddi shunday qilishi SHART, aks holda depozit jimgina haqiqatdan uzoqlashadi.
    if sig["alloc_amount"] is not None:
        await db.apply_deposit_delta(ws["id"], pnl / 100 * float(sig["alloc_amount"]), is_fut(sig))

    icon = "✅" if pnl >= 0 else "❌"
    rtxt = f" ({r:+.2f}R)" if r is not None else ""
    txt = tw("ev.manual_close", ws, icon=icon, sid=sig_id, sym=ev["symbol"],
             p=fmt_price(ev["price"]), pnl=pnl, rtxt=rtxt)
    # `close_now()` natijani bazaga allaqachon yozdi — yangilangan yozuv
    # bilan grafik ham, ulashish kartasi ham avtomatik yopilishdagi kabi
    # chiqadi. Kartadagi QR — yopgan odamning taklif havolasi.
    sig2 = await db.get_signal(sig_id)
    if sig2:
        await send_close_result(ctx, ws, sig2, txt, ref_uid=uid)
    return True, i18n.t("close.done", lang, icon=icon, sid=sig_id, sym=ev["symbol"],
                        p=fmt_price(ev["price"]), pnl=pnl, rtxt=rtxt)


async def on_close_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    lang = await user_lang(q.from_user.id)
    await q.edit_message_text(i18n.t("close.kept", lang),
                               reply_markup=menu_back_kb(lang))


def _shift_month(y: int, m: int, delta: int) -> tuple[int, int]:
    idx = y * 12 + (m - 1) + delta
    return idx // 12, idx % 12 + 1


def st_kind(ctx) -> str:
    """227: odam tanlagan statistika turi — "spot" (standart) yoki "fut"."""
    return (ctx.user_data or {}).get("st_kind", "spot")


def kind_deposit(ws, kind: str):
    v = ws["fut_deposit"] if kind == "fut" else ws["deposit"]
    return float(v) if v is not None else None


def stats_nav_kb(mode: str, y: int | None = None, m: int | None = None,
                  lang: str | None = None, kind: str = "spot") -> InlineKeyboardMarkup:
    now = datetime.now(stats.TZ)
    mon = stats.months(lang)

    def tab(key: str, active: bool) -> str:
        label = i18n.t(key, lang)
        return f"• {label}" if active else label

    tabs = [
        InlineKeyboardButton(tab("st.tab_all", mode == "all"), callback_data="st:all"),
        InlineKeyboardButton(
            tab("st.tab_month", mode == "m"),
            callback_data=f"st:m:{y}:{m}" if mode == "m" else f"st:m:{now.year}:{now.month}"),
        InlineKeyboardButton(
            tab("st.tab_year", mode == "y"),
            callback_data=f"st:y:{y}" if mode == "y" else f"st:y:{now.year}"),
    ]
    rows = [tabs]

    if mode == "m":
        py, pm = _shift_month(y, m, -1)
        nav = [InlineKeyboardButton(f"◀ {mon[pm - 1][:3]}", callback_data=f"st:m:{py}:{pm}")]
        ny, nm = _shift_month(y, m, 1)
        if (ny, nm) <= (now.year, now.month):
            nav.append(InlineKeyboardButton(f"{mon[nm - 1][:3]} ▶", callback_data=f"st:m:{ny}:{nm}"))
        rows.append(nav)
    elif mode == "y":
        nav = [InlineKeyboardButton(f"◀ {y - 1}", callback_data=f"st:y:{y - 1}")]
        if y < now.year:
            nav.append(InlineKeyboardButton(f"{y + 1} ▶", callback_data=f"st:y:{y + 1}"))
        rows.append(nav)

    # 227: Spot ⇄ Futures — statistika alohida.
    rows.append([
        InlineKeyboardButton(("• " if kind == "spot" else "") + "📊 Spot", callback_data="stk:spot"),
        InlineKeyboardButton(("• " if kind == "fut" else "") + "⚡ Futures", callback_data="stk:fut")])
    # 260: Juftliklar — Statistika ichida (Sozlamalardan ko'chdi).
    rows.append([InlineKeyboardButton(i18n.t("menu.symbols", lang), callback_data="m:symbols"),
                 InlineKeyboardButton(i18n.t("st.btn_pdf", lang), callback_data="pdfrep")])
    rows.append(back_row(lang))
    return InlineKeyboardMarkup(rows)


async def send_pdf_report(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """PDF — har doim BUTUN davr bo'yicha (davr tugmalari faqat ekrandagi
    matnga tegishli; hisobot to'liq tarixni beradi)."""
    msg = update.effective_message
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    if not await can_view(ctx.bot, uid, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await msg.reply_text(text, reply_markup=kb)
        return

    lang = await user_lang(uid)
    note = await msg.reply_text(i18n.t("st.pdf_making", lang))
    kind = st_kind(ctx)
    deposit = kind_deposit(ws, kind)
    try:
        with db.stats_kind(kind):
            buf = await stats.pdf_report(ws["id"], ws["name"] + (" — Futures" if kind == "fut" else ""),
                                         deposit, can_manage(uid, ws), lang=lang)
    finally:
        try:
            await note.delete()
        except Exception:
            pass
    if buf is None:
        await msg.reply_text(i18n.t("st.pdf_empty", lang), reply_markup=menu_back_kb(lang))
        return
    fname = f"hisobot-{datetime.now(stats.TZ):%Y-%m-%d}.pdf"
    await msg.reply_document(InputFile(buf, fname), reply_markup=menu_back_kb(lang))


async def cmd_pdf(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await send_pdf_report(update, ctx)


async def on_pdf_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await send_pdf_report(update, ctx)


async def stats_view_text(ws, uid: int, mode: str, y: int | None = None,
                           m: int | None = None, lang: str | None = None,
                           kind: str = "spot") -> str:
    """227: `kind` — "spot" yoki "fut" (futures: o'z depoziti, foiz leveraj bilan)."""
    with db.stats_kind(kind):
        txt = await _stats_view_text(ws, uid, mode, y, m, lang, kind_deposit(ws, kind))
    head = i18n.t("st.kind_fut" if kind == "fut" else "st.kind_spot", lang)
    return f"{head}\n{txt}"


async def _stats_view_text(ws, uid: int, mode: str, y, m, lang, deposit) -> str:
    show_money = can_manage(uid, ws)
    if mode == "m":
        a, b = stats.month_bounds(y, m)
        return await stats.summary(ws["id"], a, b,
                                    f"{stats.months(lang)[m - 1]} {y}",
                                    deposit=deposit, show_money=show_money, lang=lang)
    if mode == "y":
        a, b = stats.year_bounds(y)
        return await stats.summary(ws["id"], a, b, i18n.t("st.title_year", lang, y=y),
                                    deposit=deposit, show_money=show_money, lang=lang)
    return await stats.summary(ws["id"], deposit=deposit, show_money=show_money,
                                lang=lang)


async def on_stats_nav(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, q.from_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await q.edit_message_text(text, reply_markup=kb)
        return
    lang = await user_lang(q.from_user.id)
    parts = q.data.split(":")  # st:all | st:m:Y:M | st:y:Y
    mode = parts[1]
    y = int(parts[2]) if mode in ("m", "y") else None
    m = int(parts[3]) if mode == "m" else None
    kind = st_kind(ctx)
    text = await stats_view_text(ws, q.from_user.id, mode, y, m, lang, kind)
    await q.edit_message_text(text, parse_mode=ParseMode.HTML,
                               reply_markup=stats_nav_kb(mode, y, m, lang, kind))


async def on_stats_kind(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """227: "📊 Spot" / "⚡ Futures" — statistika turini almashtiradi."""
    q = update.callback_query
    await q.answer()
    ctx.user_data["st_kind"] = kind = "fut" if q.data.endswith(":fut") else "spot"
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, q.from_user.id, ws):
        text, kb = access_denied(ws, await user_lang(q.from_user.id))
        await q.edit_message_text(text, reply_markup=kb)
        return
    lang = await user_lang(q.from_user.id)
    text = await stats_view_text(ws, q.from_user.id, "all", lang=lang, kind=kind)
    await q.edit_message_text(text, parse_mode=ParseMode.HTML,
                               reply_markup=stats_nav_kb("all", lang=lang, kind=kind))


def symbols_nav_kb(y: int | None, m: int | None,
                    lang: str | None = None) -> InlineKeyboardMarkup:
    now = datetime.now(stats.TZ)
    mon = stats.months(lang)
    if y is None:  # "Barchasi" ko'rinishidan — orqaga joriy oyga
        py, pm = now.year, now.month
        ny, nm = None, None
    else:
        py, pm = _shift_month(y, m, -1)
        ny_, nm_ = _shift_month(y, m, 1)
        ny, nm = (ny_, nm_) if (ny_, nm_) <= (now.year, now.month) else (None, None)

    row = [InlineKeyboardButton(f"◀ {mon[pm - 1][:3]}", callback_data=f"sym:{py}:{pm}")]
    if y is not None:
        row.append(InlineKeyboardButton(i18n.t("st.tab_all", lang), callback_data="sym:all"))
    if ny is not None:
        row.append(InlineKeyboardButton(f"{mon[nm - 1][:3]} ▶", callback_data=f"sym:{ny}:{nm}"))
    return InlineKeyboardMarkup([row, back_row(lang)])


async def symbols_view_text(ws_id: int, y: int | None, m: int | None,
                             lang: str | None = None, kind: str = "spot") -> str:
    with db.stats_kind(kind):
        return await _symbols_view_text(ws_id, y, m, lang)


async def _symbols_view_text(ws_id: int, y: int | None, m: int | None,
                              lang: str | None = None) -> str:
    if y is None:
        return await stats.symbols_table(ws_id, lang=lang)
    a, b = stats.month_bounds(y, m)
    return await stats.symbols_table(ws_id, a, b,
                                      title=f"{stats.months(lang)[m - 1]} {y}", lang=lang)


async def on_symbols_nav(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, q.from_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await q.edit_message_text(text, reply_markup=kb)
        return
    parts = q.data.split(":")
    y, m = (None, None) if parts[1] == "all" else (int(parts[1]), int(parts[2]))
    lang = await user_lang(q.from_user.id)
    text = await symbols_view_text(ws["id"], y, m, lang, st_kind(ctx))
    await q.edit_message_text(text, parse_mode=ParseMode.HTML,
                               reply_markup=symbols_nav_kb(y, m, lang))


async def send_web_link(target, ws, lang: str | None = None) -> None:
    """Ochiq sahifa havolasi — ulashish uchun. Havola ALOHIDA qatorda va
    <code> ichida: shunda uzun manzil ko'chirishga qulay bo'ladi va Telegram
    uni oldindan ko'rish rasmiga aylantirib yubormaydi."""
    url = web_page_url(ws)
    if not url:
        await target.reply_text(i18n.t("web.off", lang), parse_mode=ParseMode.HTML,
                                 reply_markup=menu_back_kb(lang))
        return
    await target.reply_text(
        i18n.t("web.link", lang, name=html.escape(ws["name"]), url=html.escape(url)),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            # Mini App tugmasi faqat shaxsiy chatda ishlaydi; guruhda oddiy
            # URL tugmasi (main_menu_kb dagi bilan bir xil sabab).
            [InlineKeyboardButton(i18n.t("web.btn_open", lang),
                                  web_app=WebAppInfo(url=url))
             if target.chat.type == "private"
             else InlineKeyboardButton(i18n.t("web.btn_open", lang), url=url)],
            [InlineKeyboardButton(i18n.t("menu.home", lang), callback_data="menu")],
        ]))


async def cmd_page(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/sahifa — guruhning ochiq natijalar havolasi."""
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, update.effective_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    await send_web_link(update.message, ws,
                         await user_lang(update.effective_user.id))


async def on_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, q.from_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await q.message.reply_text(text, reply_markup=kb)
        return
    action = q.data.split(":", 1)[1]
    lang = await user_lang(q.from_user.id)

    if action == "settings":
        await q.edit_message_text(i18n.t("menu.settings_h", lang),
                                  reply_markup=settings_kb(q.from_user.id, ws, lang))
    elif action == "weblink":
        await send_web_link(q.message, ws, lang)
    elif action == "stats":
        # Statistika ochiq signallar uchun jonli narx so'raydi — sekin bo'lishi
        # mumkin, shuning uchun "yozmoqda" belgisi ko'rsatiladi.
        async with busy(ctx.bot, q.message.chat_id):
            text = await stats_view_text(ws, q.from_user.id, "all", lang=lang, kind=st_kind(ctx))
        await _edit_or_reply(q, text, stats_nav_kb("all", lang=lang, kind=st_kind(ctx)))
    elif action == "symbols":
        async with busy(ctx.bot, q.message.chat_id):
            text = await symbols_view_text(ws["id"], None, None, lang, st_kind(ctx))
        await _edit_or_reply(q, text, symbols_nav_kb(None, None, lang))
    elif action == "open":
        async with busy(ctx.bot, q.message.chat_id):
            text, kb = await open_signals_view(ws, q.from_user.id, lang, ctx.bot)
        rows = (list(kb.inline_keyboard) if kb else []) + [back_row(lang)]
        await _edit_or_reply(q, text, InlineKeyboardMarkup(rows))
    elif action == "deposit":
        # 230: avval tanlov — Spot / Futures / Dip Funded.
        if not can_manage(q.from_user.id, ws):
            return
        rows = [[InlineKeyboardButton(i18n.t("dep.btn_spot", lang), callback_data="m:dep_spot"),
                 InlineKeyboardButton(i18n.t("dep.btn_fut", lang), callback_data="m:dep_fut")]]
        if dipfunded.enabled() and q.message.chat.type == "private":
            rows.append([InlineKeyboardButton(df_btn_text(lang), callback_data="df:home")])
        rows.append(back_row(lang))
        await _edit_or_reply(q, i18n.t("dep.pick", lang, name=html.escape(ws["name"])),
                             InlineKeyboardMarkup(rows))
    elif action == "dep_spot":
        # Spot depozit — avvalgi ekranning AYNAN o'zi.
        if not can_manage(q.from_user.id, ws):
            return
        cur = ws["deposit"]
        txt = f"{float(cur):,.2f}" if cur is not None else i18n.t("dep.unset", lang)
        await _edit_or_reply(
            q, i18n.t("dep.current", lang, name=html.escape(ws["name"]), v=txt,
                      extra=await deposit_extra(ws, lang)), _dep_back_kb(lang))
    elif action == "dep_fut":
        if not can_manage(q.from_user.id, ws):
            return
        await _edit_or_reply(q, await fut_deposit_block(ws, lang), _dep_back_kb(lang))
    elif action == "equity":
        deposit = kind_deposit(ws, st_kind(ctx))
        with db.stats_kind(st_kind(ctx)):
            buf = await stats.equity_chart(ws["id"], deposit, lang=lang)
        if buf is None:
            await _edit_or_reply(q, i18n.t("eq.too_few", lang), back_kb(lang), html_mode=False)
        else:
            # Rasm matnli xabar o'rniga qo'yilmaydi — yangi xabar; "Ortga"
            # undan bosh menyuni yangi xabar qilib ochadi.
            await q.message.reply_photo(InputFile(buf, "equity.png"), reply_markup=back_kb(lang))
    elif action == "membersig":
        # Faqat GURUH egasi — tugmaning o'zi ham shu shartda ko'rinadi
        # (main_menu_kb), lekin callback_data qo'lda ham yuborilishi
        # mumkin (masalan eski xabar), shuning uchun bu yerda ham
        # tekshiriladi.
        if not can_manage(q.from_user.id, ws) or ws["type"] != "group" or ws["is_channel"]:
            return
        await _edit_or_reply(
            q, i18n.t("msig.current", lang, name=html.escape(ws["name"]),
                      state=i18n.t("msig.on" if ws["allow_member_signals"] else "msig.off", lang)),
            member_signals_kb(ws, lang))


async def show_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if q:
        await q.answer()
        # Bosh menyuga / ortga qaytildi (193) — tugallanmagan matn so'rovlari
        # bekor: keyingi yozilgan narsa eski so'rovga tushib qolmasin.
        clear_manage_waits(q.from_user.id)
        AWAITING_REF_CODE.pop(q.from_user.id, None)
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    if not await can_view(ctx.bot, uid, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.effective_message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(uid)
    kb = main_menu_kb(uid, ws, update.effective_chat.type == "private", lang)
    # "◀️ Ortga" (194) — bo'lim xabarining o'zi bosh menyuga aylanadi.
    if q and q.data == "menu:back":
        await _edit_or_reply(q, i18n.t("menu.open_title", lang), kb, html_mode=False)
        return
    await update.effective_message.reply_text(i18n.t("menu.open_title", lang), reply_markup=kb)


# ─────────────────────────── Guruhni ro'yxatdan o'tkazish ───────────────────────────

async def refresh_logo(bot, ws_id: int, chat_id: int) -> bool:
    """Guruh AVATARINI olib, bazaga 256x256 PNG qilib yozadi.

    Nega file_id emas, BAYT? Veb servis alohida jarayon va unda BOT_TOKEN
    yo'q — file_id bilan rasmni yuklab ololmaydi. Bayt bazada tursa, veb uni
    to'g'ridan to'g'ri beradi va Telegram'ga umuman murojaat qilmaydi.

    Rasm yo'q bo'lsa (guruhda avatar qo'yilmagan) — bazadagi eskisi tozalanadi
    va veb harf-avatarga qaytadi."""
    try:
        chat = await bot.get_chat(chat_id)
    except Exception as e:
        # 551: bot chiqarilgan / chat o'chirilgan — kutilgan holat, traceback'siz bir qator
        gone = isinstance(e, (BadRequest, Forbidden)) and any(
            x in str(e).lower() for x in ("chat not found", "kicked", "not a member", "forbidden"))
        log.warning("Logotip: #%s guruh ma'lumoti olinmadi%s", ws_id, f" ({e})" if gone else "", exc_info=not gone)
        # Urinish belgilanadi, aks holda bu qator `meta_at IS NULL`
        # bilan har siklda navbat boshida turib qolardi (izohi
        # `db.mark_meta_attempt` da).
        await db.mark_meta_attempt(ws_id)
        return False

    # `is_channel` va ommaviy `username` shu yerda O'ZINI TUZATADI. Ustun bu funksiya paydo
    # bo'lishidan oldin ulangan workspace'lar uchun DEFAULT FALSE bilan
    # qo'shilgan, ya'ni eski kanallar "guruh" bo'lib qolgan bo'lishi
    # mumkin. `get_chat` baribir chaqirilyapti — javobdagi chat turi
    # to'g'ri qiymatni bepul beradi (sutkada bir marta, `logo_job`).
    await db.set_workspace_meta(ws_id, getattr(chat, "type", "") == "channel",
                                getattr(chat, "username", None))

    photo = getattr(chat, "photo", None)
    if not photo:
        await db.set_workspace_logo(ws_id, None)
        return False
    try:
        f = await bot.get_file(photo.big_file_id)
        raw = bytes(await f.download_as_bytearray())
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        # Kvadratga qirqib, keyin kichraytiramiz: Telegram avatari kvadrat
        # bo'lsa ham, kelajakda boshqacha bo'lib qolsa sahifa buzilmasin.
        side = min(img.size)
        left, top = (img.width - side) // 2, (img.height - side) // 2
        img = img.crop((left, top, left + side, top + side)).resize((256, 256))
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        await db.set_workspace_logo(ws_id, buf.getvalue())
        return True
    except Exception:
        log.warning("Logotip: #%s rasmi yuklanmadi", ws_id, exc_info=True)
        return False


def _img128(raw: bytes) -> bytes | None:
    try:
        img = Image.open(io.BytesIO(raw))
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (18, 18, 20, 255))
        bg.alpha_composite(img)
        img = bg.convert("RGB")
        side = min(img.size)
        l, t = (img.width - side) // 2, (img.height - side) // 2
        img = img.crop((l, t, l + side, t + side)).resize((128, 128))
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception:
        return None


async def _site_icon(url: str) -> bytes | None:
    """294: sayt belgisi — apple-touch-icon / icon / og:image, bo'lmasa /favicon.ico."""
    import httpx
    from urllib.parse import urljoin, urlparse
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True,
                                     headers={"User-Agent": "Mozilla/5.0 (TradeController)"}) as c:
            cands = []
            try:
                r = await c.get(url)
                h = r.text[:200000]
                for rel in ("apple-touch-icon", "icon", "shortcut icon"):
                    for m in re.finditer(r"<link[^>]+>", h, re.I):
                        tag = m.group(0)
                        if re.search(r'rel=["\']?[^"\'>]*' + re.escape(rel), tag, re.I):
                            hm = re.search(r'href=["\']([^"\']+)', tag, re.I)
                            if hm:
                                cands.append(urljoin(str(r.url), hm.group(1)))
                og = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', h, re.I)
                if og:
                    cands.append(urljoin(str(r.url), og.group(1)))
            except Exception:
                pass
            u = urlparse(url)
            cands.append(f"{u.scheme or 'https'}://{u.netloc}/favicon.ico")
            for cu in cands:
                if cu.lower().endswith(".svg"):
                    continue
                try:
                    r2 = await c.get(cu)
                    if r2.status_code == 200 and r2.content:
                        out = _img128(r2.content)
                        if out:
                            return out
                except Exception:
                    continue
    except Exception:
        pass
    return None


async def refresh_task_logo(bot, r) -> None:
    """294: Earn vazifasi avatari — kanal/guruh/bot rasmi (Telegram) yoki sayt belgisi."""
    data = None
    url = r["url"] or ""
    m = re.match(r"^https?://(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,})/?$", url)
    target = r["chat_id"] or (("@" + m.group(1)) if m else None)
    try:
        if target:
            ch = await bot.get_chat(target)
            if ch.photo:
                f = await bot.get_file(ch.photo.small_file_id)
                data = _img128(bytes(await f.download_as_bytearray()))
        elif url.startswith("http"):
            data = await _site_icon(url)
    except Exception as e:
        log.info("Vazifa #%s avatari olinmadi: %s", r["id"], e)
    await db.dip_task_set_logo(r["id"], data)


async def dip_task_logo_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        rows = await db.dip_task_logo_targets()
    except Exception:
        log.exception("Vazifa avatarlari siklida xato")
        return
    for r in rows:
        await refresh_task_logo(ctx.bot, r)


async def earn_recheck_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """300: Earn — obuna 3 va 7 kundan keyin qayta tekshiriladi; chiqib ketgan bo'lsa DIP qaytariladi.
    Telegram xatosi bo'lsa (bot adminlikdan olingan va h.k.) — hech narsa qilinmaydi, keyin qayta."""
    try:
        rows = await db.earn_recheck_targets()
    except Exception:
        log.exception("Earn qayta tekshiruvi: o'qilmadi")
        return
    for r in rows:
        try:
            m = await ctx.bot.get_chat_member(r["chat_id"], r["user_id"])
        except Exception as e:
            log.info("Earn qayta tekshiruv (#%s %s): %s", r["task_id"], r["user_id"], e)
            continue
        if m.status in ("member", "administrator", "creator", "restricted"):
            await db.earn_mark_checked(r["task_id"], r["user_id"])
            continue
        amt = await db.earn_revoke(r["task_id"], r["user_id"])
        if amt:
            try:
                ul = await user_lang(r["user_id"])
                await ctx.bot.send_message(r["user_id"], i18n.t("earn.revoked", ul, n=f"{amt:g}",
                                                                 title=html.escape(r["title"])), parse_mode=ParseMode.HTML)
            except Exception:
                pass


async def partner_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """300: hamkorlarga (Earn arizasi orqali joylashganlar) — muddat tugashidan 3 kun oldin
    eslatma ("Uzaytirish" tugmasi) va haftalik hisobot."""
    try:
        for r in await db.partner_remind_targets():
            ul = await user_lang(r["user_id"])
            try:
                await ctx.bot.send_message(
                    r["user_id"], i18n.t("earn.p_remind", ul, title=html.escape(r["title"]),
                                         date=f"{r['expires_at'].astimezone(stats.TZ):%d.%m.%Y}",
                                         price=f"{config.DIP_PLACE_PRICE:g}"),
                    parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
                        i18n.t("earn.p_extend", ul), callback_data=f"dipext:{r['id']}", api_kwargs={"style": "success"})]]))
            except Exception:
                pass
            await db.dip_task_mark(r["id"], remind=True)
        for r in await db.partner_report_targets():
            ul = await user_lang(r["user_id"])
            till = f"{r['expires_at'].astimezone(stats.TZ):%d.%m.%Y}" if r["expires_at"] else "∞"
            try:
                await ctx.bot.send_message(r["user_id"], i18n.t("earn.p_report", ul, title=html.escape(r["title"]),
                                                                week=r["week"], total=r["total"], till=till),
                                           parse_mode=ParseMode.HTML)
            except Exception:
                pass
            await db.dip_task_mark(r["id"], report=True)
    except Exception:
        log.exception("Hamkor eslatma/hisobot siklida xato")


async def on_dip_extend(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """300: hamkor "Uzaytirish" bosdi → adminlarga so'rov; admin "+30 kun" → muddat uzayadi."""
    q = update.callback_query
    parts = q.data.split(":")
    if parts[0] == "dipext":
        t_ = await db.dip_task_get(int(parts[1]))
        if not t_:
            await q.answer()
            return
        ul = await user_lang(q.from_user.id)
        await q.answer(i18n.t("earn.p_ext_sent", ul), show_alert=True)
        who = await _dip_who(ctx, q.from_user.id)
        await _dip_admins(ctx, f"🔁 <b>Earn uzaytirish so'rovi</b>\nVazifa #{t_['id']}: {html.escape(t_['title'])}\n"
                               f"Kim: {who}\nNarx: {config.DIP_PLACE_PRICE:g} USDT / {config.DIP_PLACE_DAYS} kun",
                          InlineKeyboardMarkup([[InlineKeyboardButton(
                              f"✅ +{config.DIP_PLACE_DAYS} kun", callback_data=f"dipextok:{t_['id']}:{q.from_user.id}",
                              api_kwargs={"style": "success"})]]))
        return
    if not is_admin(q.from_user.id):
        await q.answer()
        return
    tid, puid = int(parts[1]), int(parts[2])
    await db.dip_task_extend(tid, config.DIP_PLACE_DAYS)
    t_ = await db.dip_task_get(tid)
    await q.answer("OK")
    try:
        await q.edit_message_text(q.message.text_html + f"\n\n<b>✅ Uzaytirildi: {t_['expires_at'].astimezone(stats.TZ):%d.%m.%Y} gacha</b>",
                                  parse_mode=ParseMode.HTML)
    except Exception:
        pass
    try:
        ul = await user_lang(puid)
        await ctx.bot.send_message(puid, i18n.t("earn.p_extended", ul, title=html.escape(t_["title"]),
                                                date=f"{t_['expires_at'].astimezone(stats.TZ):%d.%m.%Y}"),
                                   parse_mode=ParseMode.HTML)
    except Exception:
        pass


async def backup_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """300: kunlik zaxira — DIP va taklif jadvallari JSON (gzip) adminlarga hujjat sifatida."""
    import gzip
    try:
        data = await db.backup_rows()
    except Exception:
        log.exception("Zaxira: o'qilmadi")
        return
    raw = gzip.compress(json.dumps(data, default=str, ensure_ascii=False).encode())
    name = f"tc-dip-backup-{datetime.now(stats.TZ):%Y%m%d-%H%M}.json.gz"
    cap = (f"📦 Kunlik zaxira (DIP, takliflar, foydalanuvchilar)\n"
           + " · ".join(f"{k}: {len(v)}" for k, v in data.items()))
    for admin in config.ADMIN_IDS:
        try:
            await ctx.bot.send_document(admin, InputFile(io.BytesIO(raw), filename=name), caption=cap,
                                        disable_notification=True)
        except Exception as e:
            log.warning("Zaxira adminga yuborilmadi (%s): %s", admin, e)


async def _admin_diplog_view() -> tuple[str, InlineKeyboardMarkup]:
    tot, rows = await db.dip_journal(30)
    R = {"referral": "taklif", "task": "Earn", "task_revoke": "Earn qaytarildi", "withdraw": "chiqarish",
         "withdraw_refund": "chiqarish qaytdi", "test": "test"}
    lines = ["<b>💎 DIP jurnali</b>", "",
             f"Berilgan: <b>{float(tot['given']):g}</b> · Chiqarilgan: <b>{float(tot['out']):g}</b> · "
             f"Qaytarilgan: <b>{float(tot['revoked']):g}</b>",
             f"Jami balanslar: <b>{float(tot['balance']):g} DIP</b> (≈ ${float(tot['balance']) / 100:,.2f}) · "
             f"{tot['holders']} kishi", "", "<b>Oxirgi 30 harakat:</b>"]
    for r in rows:
        who = ("@" + r["username"]) if r["username"] else (r["first_name"] or str(r["user_id"]))
        a = float(r["amount"])
        lines.append(f"{r['created_at'].astimezone(stats.TZ):%d.%m %H:%M} · {html.escape(who)} · "
                     f"<b>{'+' if a >= 0 else ''}{a:g}</b> · {R.get(r['reason'], r['reason'])}")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📦 Zaxirani hozir yuborish", callback_data="adm:backup")],
                               [InlineKeyboardButton("⬅️ Orqaga", callback_data="adm:home")]])
    return "\n".join(lines), kb


def desk_code(tok: str) -> str:
    """482: kirish tokenidan 4 xonali kod — ilova va bot bir xil ko'rsatadi (odam solishtiradi)."""
    import hashlib as _hl
    return f"{int(_hl.sha256(tok.encode()).hexdigest()[:8], 16) % 10000:04d}"


async def usdt_review(iid: int, ok: bool) -> str:
    """549/700: tekshiruvdagi USDT hisobini tasdiqlash (Pro beriladi) yoki rad etish — buyruq va admin panel uchun umumiy."""
    async with db.pool().acquire() as c:
        inv = await c.fetchrow("SELECT * FROM usdt_invoices WHERE id=$1", iid)
    if not inv:
        return "Hisob topilmadi"
    if inv["paid_at"] is not None:
        return "Bu hisob allaqachon to'langan"
    import usdtpay
    from decimal import Decimal
    if ok:
        done = await usdtpay.complete(inv, f"admin:{iid}", Decimal(str(inv["amount"])))
        async with db.pool().acquire() as c:
            await c.execute("UPDATE chain_payments SET status='matched' WHERE invoice_id=$1 AND status='review'", iid)
        return f"✅ #{iid} tasdiqlandi — Pro berildi (user {inv['user_id']})" if done else "Allaqachon hisoblangan"
    await db.usdt_invoice_update(iid, status="cancelled")
    async with db.pool().acquire() as c:
        await c.execute("UPDATE chain_payments SET status='unmatched', invoice_id=NULL WHERE invoice_id=$1 AND status='review'", iid)
    return f"❌ #{iid} rad etildi"


async def cmd_usdtrev(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """549: admin — qo'lda ko'rib chiqiladigan USDT to'lovi: /usdtok <hisob_id> — Pro beriladi; /usdtno <hisob_id> — rad."""
    u = update.effective_user
    if not u or u.id not in config.ADMIN_IDS or update.effective_chat.type != "private":
        return
    ok_cmd = (update.effective_message.text or "").split()[0].lower().startswith("/usdtok")
    try:
        iid = int(ctx.args[0])
    except (IndexError, ValueError):
        await update.effective_message.reply_text("Foydalanish: /usdtok <hisob_id> yoki /usdtno <hisob_id>")
        return
    msg = await usdt_review(iid, ok_cmd)
    await update.effective_message.reply_text(msg)
    await _pay_audit(ctx.bot, u, msg)


# ───────────── 700: admin «To'lovlar» — Dip Funded kabi: USDT tekshiruvi, bog'lanmaganlarni biriktirish, qo'lda tarif ─────────────
_PAY_SRC = {"usdt": "USDT", "manual": "qo'lda", "admin": "admin", "bpay": "Binance Pay"}


def _pay_src(charge: str) -> str:
    return _PAY_SRC.get(charge.split(":", 1)[0], "Stars")         # Telegram Stars charge_id prefikssiz


async def _admin_pay_view() -> tuple[str, InlineKeyboardMarkup]:
    d = await db.pay_admin_view()
    L = ["<b>💳 To'lovlar</b>"]
    rows = []
    L.append(f"\n<b>Tekshiruvda ({len(d['rev'])})</b>")
    for r in d["rev"]:
        nm = config.PRO_PLANS.get(r["plan"], (r["plan"],))[0]
        L.append(f"#{r['id']} · user <code>{r['user_id']}</code> · {nm} · {float(r['amount']):g} USDT {r['net']}"
                 + (f"\nTxID: <code>{html.escape(r['claim_tx'])}</code>" if r["claim_tx"] else ""))
        rows.append([InlineKeyboardButton(f"✅ #{r['id']}", callback_data=f"adm:payok:{r['id']}"),
                     InlineKeyboardButton(f"❌ #{r['id']}", callback_data=f"adm:payno:{r['id']}")])
    if not d["rev"]:
        L.append("—")
    L.append(f"\n<b>Bog'lanmagan USDT ({len(d['un'])})</b>")
    for r in d["un"]:
        key = r["tx"][2:18] + ":" + r["ref"].rsplit(":", 1)[-1]
        L.append(f"{float(r['amount']):g} USDT · {r['at']:%d.%m %H:%M} · AML {html.escape(r['aml'])}\n"
                 f"<a href=\"https://bscscan.com/tx/{r['tx']}\">{r['tx'][:12]}…</a> · <code>{html.escape(r['sender'][:12])}…</code>")
        rows.append([InlineKeyboardButton(f"🔗 {float(r['amount']):g} USDT — biriktirish", callback_data=f"adm:pl:{key}")])
    if not d["un"]:
        L.append("—")
    L.append("\n<b>Oxirgi to'lovlar</b>")
    for r in d["last"]:
        nm = config.PRO_PLANS.get(r["plan"], (r["plan"],))[0]
        L.append(f"{r['at']:%d.%m %H:%M} · <code>{r['user_id']}</code> · {nm} · {_pay_src(r['charge_id'])}")
    if not d["last"]:
        L.append("—")
    rows.append([InlineKeyboardButton("🎁 Qo'lda tarif berish", callback_data="adm:grant")])
    rows.append([InlineKeyboardButton("🔄 Yangilash", callback_data="adm:pay"),
                 InlineKeyboardButton("⬅️ Orqaga", callback_data="adm:home")])
    return "\n".join(L), InlineKeyboardMarkup(rows)


async def _pay_audit(bot, actor, what: str) -> None:
    """700: har qo'lda to'lov amali boshqa adminlarga ham yoziladi (Dip Funded `a_manual` kabi)."""
    who = html.escape(actor.full_name or str(actor.id))
    for a in config.ADMIN_IDS:
        if a == actor.id:
            continue
        try:
            await bot.send_message(a, f"🛠 Qo'lda amal ({who}): {html.escape(what)}", parse_mode=ParseMode.HTML)
        except Exception:
            pass


async def _pay_plan_kb(mode: str, uid: int) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(f"{v[0]} · {v[1] if k != 'life' else '∞'} kun · ${v[2]:g}", callback_data=f"adm:gp:{mode}:{uid}:{k}")]
            for k, v in config.PRO_PLANS.items()]
    rows.append([InlineKeyboardButton("❌ Bekor", callback_data="adm:pay")])
    return InlineKeyboardMarkup(rows)


async def _pay_user_line(uid: int) -> str:
    n = await db.user_name(uid)
    pr = await db.pro_get(uid)
    who = html.escape(((n["first_name"] or "") + (f" @{n['username']}" if n["username"] else "")).strip()) if n else "bazada yo'q"
    cur = f"Pro: {pr['until']:%d.%m.%Y} gacha ({pr['src']})" if pr and pr["until"] else "Pro: yo'q"
    return f"user <code>{uid}</code> — {who}\n{cur}"


async def handle_pay_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE, st: dict) -> None:
    """700: admin foydalanuvchi ID'sini yubordi — tarif tanlash."""
    t = (update.effective_message.text or "").strip()
    if not t.lstrip("-").isdigit():
        AWAITING_PAY[update.effective_user.id] = st
        await update.effective_message.reply_text("Faqat raqamli foydalanuvchi ID'sini yuboring (bekor qilish: /admin).")
        return
    uid = int(t)
    if st.get("stage") == "link":
        ctx.user_data["pay_link"] = st["key"]
    await update.effective_message.reply_text(
        await _pay_user_line(uid) + "\n\nTarifni tanlang:", parse_mode=ParseMode.HTML,
        reply_markup=await _pay_plan_kb("l" if st.get("stage") == "link" else "g", uid))


async def _admin_pay_action(q, ctx, action: str) -> None:
    """700: adm:pay* tugmalari."""
    back = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ To'lovlar", callback_data="adm:pay")]])
    a = q.from_user
    if action == "pay":
        AWAITING_PAY.pop(a.id, None)
        txt, kb = await _admin_pay_view()
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
    elif action.startswith(("payok:", "payno:")):
        ok, iid = action.startswith("payok:"), int(action.split(":")[1])
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(("✅ Ha, Pro berilsin" if ok else "❌ Ha, rad etilsin"),
                                                         callback_data=f"adm:{'payy' if ok else 'payn'}:{iid}")],
                                   [InlineKeyboardButton("⬅️ Yo'q", callback_data="adm:pay")]])
        await q.edit_message_text(f"#{iid} hisobni {'tasdiqlaysizmi' if ok else 'rad etasizmi'}?", reply_markup=kb)
    elif action.startswith(("payy:", "payn:")):
        msg = await usdt_review(int(action.split(":")[1]), action.startswith("payy:"))
        await q.edit_message_text(msg, reply_markup=back)
        await _pay_audit(ctx.bot, a, msg)
    elif action.startswith("pl:"):
        key = action[3:]
        r = await db.chain_by_key(key)
        if not r:
            await q.edit_message_text("O'tkazma topilmadi yoki allaqachon biriktirilgan.", reply_markup=back)
            return
        AWAITING_PAY[a.id] = {"stage": "link", "key": key}
        await q.edit_message_text(f"🔗 {float(r['amount']):g} USDT ({r['tx'][:14]}…)\n\nQaysi foydalanuvchiga biriktiramiz? "
                                  "Foydalanuvchi ID'sini yuboring.", reply_markup=back)
    elif action == "grant":
        AWAITING_PAY[a.id] = {"stage": "grant"}
        await q.edit_message_text("🎁 Qo'lda tarif berish\n\nFoydalanuvchi ID'sini yuboring.", reply_markup=back)
    elif action.startswith("gp:"):
        _, mode, uid, plan = action.split(":")
        nm, days, usd = config.PRO_PLANS[plan]
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"adm:gc:{mode}:{uid}:{plan}")],
                                   [InlineKeyboardButton("⬅️ Bekor", callback_data="adm:pay")]])
        what = "USDT o'tkazmasini biriktirib" if mode == "l" else "qo'lda (to'lovsiz)"
        await q.edit_message_text(await _pay_user_line(int(uid)) + f"\n\n<b>{nm}</b> ({'umrbod' if plan == 'life' else f'{days} kun'}) "
                                  f"{what} berilsinmi?", parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action.startswith("gc:"):
        _, mode, uid, plan = action.split(":")
        uid = int(uid)
        nm, days, _usd = config.PRO_PLANS[plan]
        if mode == "l":
            key = ctx.user_data.pop("pay_link", None)
            r = await db.chain_by_key(key) if key else None
            if not r:
                await q.edit_message_text("O'tkazma topilmadi yoki allaqachon biriktirilgan.", reply_markup=back)
                return
            import usdtpay
            from decimal import Decimal
            inv = await db.usdt_invoice_manual(uid, plan, r["amount"])
            await db.chain_set(r["ref"], "matched", inv["id"])
            done = await usdtpay.complete(inv, r["ref"], Decimal(str(r["amount"])))
            msg = (f"🔗 {float(r['amount']):g} USDT → user {uid}, {nm} (#{inv['id']})" if done else "Allaqachon hisoblangan")
        else:
            import time as _t
            until = await db.pro_pay(f"manual:{a.id}:{uid}:{int(_t.time())}", uid, plan, 0, days, "manual")
            msg = f"🎁 user {uid} — {nm} qo'lda berildi" + (f", {until:%d.%m.%Y} gacha" if until and plan != "life" else "")
            if until:
                import notify
                lang = i18n.normalize(await db.get_user_lang(uid))
                life = plan == "life"
                txt = {"uz": f"🎁 Sizga {nm} " + ("umrbod berildi" if life else f"berildi: {until:%d.%m.%Y} gacha"),
                       "ru": f"🎁 Вам выдан {nm} " + ("навсегда" if life else f"до {until:%d.%m.%Y}"),
                       "en": f"🎁 You've been given {nm} " + ("for life" if life else f"until {until:%d.%m.%Y}")}
                try:
                    await notify.send(uid, txt.get(lang, txt["en"]), lang, "/app")
                except Exception:
                    pass
        await q.edit_message_text(msg, reply_markup=back)
        await _pay_audit(ctx.bot, a, msg)


async def cmd_desklogout(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """483: /desklogout — barcha kompyuter ilovasi sessiyalarini bekor qilish (veb 30 s ichida qabul qiladi)."""
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    await db.desk_revoke(uid)
    await update.effective_message.reply_text(i18n.t("desk.revoked", await user_lang(uid)))


async def cmd_aistop(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """664: /aistop — barcha avto tahlil signallari obunalarini o'chirish (har signal oxirida ko'rsatiladi)."""
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    n = await db.oai_sub_del_all(uid)
    await update.effective_message.reply_text(i18n.t("oai.stopped", await user_lang(uid), n=n))


async def on_desk_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """482: kompyuter ilovasiga kirishni tasdiqlash / rad etish."""
    q = update.callback_query
    u = q.from_user
    lang = await user_lang(u.id)
    await q.answer()
    if q.message and q.message.chat.type != "private":
        return
    ok = False
    if q.data.startswith("dk:y:"):
        try:
            ok = await db.desk_confirm(q.data[5:], u.id, u.full_name or "", u.username or "")
        except Exception:
            log.exception("Kompyuter ilovasiga kirish")
        txt = i18n.t("desk.ok" if ok else "desk.bad", lang)
    else:
        txt = i18n.t("desk.no", lang)
    try:
        await q.edit_message_text(txt)
    except Exception:
        pass


async def dip_avatar_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """271: DIP reytingidagilarning Telegram avatari — 128px JPEG bazaga
    (veb `/av/<key>.jpg` beradi). Har siklda ko'pi bilan 15 kishi, sutkada
    bir marta yangilanadi. Rasm yo'q / yashirilgan bo'lsa — harf-avatar."""
    try:
        uids = await db.avatar_targets()
    except Exception:
        log.exception("Avatar siklida xato (bazadan o'qishda)")
        return
    for uid in uids:
        data = None
        try:
            ph = await ctx.bot.get_user_profile_photos(uid, limit=1)
            if ph.total_count and ph.photos:
                sizes = ph.photos[0]
                pick = next((x for x in sizes if x.width >= 160), sizes[-1])
                f = await ctx.bot.get_file(pick.file_id)
                img = Image.open(io.BytesIO(bytes(await f.download_as_bytearray()))).convert("RGB")
                side = min(img.size)
                l, t = (img.width - side) // 2, (img.height - side) // 2
                img = img.crop((l, t, l + side, t + side)).resize((128, 128))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=85)
                data = buf.getvalue()
        except Exception as e:
            log.info("Avatar olinmadi (%s): %s", uid, e)
        await db.set_user_avatar(uid, data)


async def logo_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Logotiplarni sutkada bir marta yangilaydi — guruh avatarini o'zgartirsa
    sahifada ham o'zgarsin. Bir siklda ko'pi bilan 25 ta guruh."""
    try:
        rows = await db.logo_targets(24)
    except Exception:
        log.exception("Logotip siklida xato (bazadan o'qishda)")
        return
    for r in rows:
        await refresh_logo(ctx.bot, r["id"], r["group_chat_id"])


async def cmd_setup(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if chat.type not in ("group", "supergroup"):
        await update.message.reply_text(i18n.t("su.group_only", lang))
        return

    try:
        member = await ctx.bot.get_chat_member(chat.id, uid)
    except Exception:
        await update.message.reply_text(i18n.t("su.check_failed", lang))
        return
    if member.status not in ("creator", "administrator") and not is_admin(uid):
        await update.message.reply_text(i18n.t("su.admin_only", lang))
        return

    existing = await db.get_workspace_by_group(chat.id)
    if existing:
        await update.message.reply_text(i18n.t("su.already", lang, name=existing["name"]))
        return

    if not is_admin(uid):
        # Faqat GURUH tekshiriladi: bitta odam bitta guruh VA bitta kanal
        # boshqara oladi, ya'ni kanali borligi guruh ulashga to'sqinlik
        # qilmaydi (va aksincha).
        owned = await db.get_group_workspace_by_owner(uid, is_channel=False)
        if owned:
            await update.message.reply_text(i18n.t("su.have_other", lang,
                                                    name=owned["name"]))
            return

    topic_id = update.message.message_thread_id
    name = chat.title or "Guruh"
    wid = await db.create_group_workspace(uid, chat.id, name, topic_id)
    log.info("Yangi workspace: #%s %s (owner=%s chat=%s topic=%s)",
              wid, name, uid, chat.id, topic_id)
    await update.message.reply_text(i18n.t("su.done", lang, name=name))
    # Guruh avatari darhol olinadi — ochiq sahifada logotip bo'lib turadi.
    await refresh_logo(ctx.bot, wid, chat.id)


# ───────────────────────── Kanal ulash ─────────────────────────
#
# Kanal GURUHDAN boshqacha ulanadi va buning sababi Telegram'ning o'zida:
# kanal postlari ANONIM keladi (`from_user` yo'q, faqat `sender_chat`),
# ya'ni kanal ichida `/setup` yozilsa ham uni KIM yozganini bilib
# bo'lmaydi — egasini aniqlash imkoni yo'q. Guruhda esa har bir xabarda
# muallif bor, shuning uchun u yerda `/setup` ishlaydi va o'zgarmaydi.
#
# Yechim: bot kanalga admin qilib qo'shilganda Telegram `my_chat_member`
# yangilanishini yuboradi va unda QO'SHGAN ODAM ko'rsatilgan bo'ladi.
# O'sha odamga shaxsiy chatda tasdiqlash tugmasi yuboriladi — shu bilan
# "kim egasi" savoli aniq hal bo'ladi.
#
# Bazada kanal ALOHIDA tur EMAS: `workspaces.type` baribir 'group',
# `group_chat_id` esa kanal ID'si. Post qilish, a'zolik tekshiruvi
# (`get_chat_member`), logotip olish — hammasi kanalda ham xuddi guruhdek
# ishlaydi, shuning uchun yangi tur qo'shish ~10 joyni tarmoqlantirardi
# va foyda bermasdi.

def channel_offer_kb(lang: str, chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(i18n.t("ch.offer_yes", lang),
                             callback_data=f"chsetup:{chat_id}"),
        InlineKeyboardButton(i18n.t("ch.offer_no", lang),
                             callback_data="chsetup_no"),
    ]])


async def on_my_chat_member(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Botning o'z a'zolik holati o'zgarganda — kanalga admin qilinganini
    ushlaydi va egasiga tasdiqlash taklifini yuboradi."""
    cm = update.my_chat_member
    if not cm or cm.chat.type != "channel":
        return                       # guruhlar eski yo'l bilan: /setup
    if cm.new_chat_member.status != "administrator":
        return                       # qo'shildi, lekin admin emas — post qila olmaydi
    user = cm.from_user
    if not user or user.is_bot:
        return
    if await db.get_workspace_by_group(cm.chat.id):
        # Allaqachon ulangan. Bu yerga admin huquqlari TAHRIRLANGANDA ham
        # kelinadi (masalan yangi huquq qo'shilganda), shuning uchun
        # jimgina chiqiladi — aks holda har tahrirda takroriy xabar ketardi.
        return

    lang = await user_lang(user.id)
    name = cm.chat.title or "Kanal"
    if not is_admin(user.id):
        owned = await db.get_group_workspace_by_owner(user.id, is_channel=True)
        if owned:
            try:
                await ctx.bot.send_message(
                    user.id, i18n.t("ch.have_other", lang, name=owned["name"]))
            except Exception:
                log.info("Kanal taklifi yuborilmadi (uid=%s)", user.id)
            return

    log.info("Bot kanalga admin qilindi: %s (%s), qo'shgan uid=%s",
             name, cm.chat.id, user.id)
    try:
        await ctx.bot.send_message(
            user.id, i18n.t("ch.offer", lang, name=html.escape(name, quote=False)),
            parse_mode=ParseMode.HTML,
            reply_markup=channel_offer_kb(lang, cm.chat.id))
    except Exception:
        # Odam botni hali /start qilmagan bo'lsa shaxsiy xabar ketmaydi —
        # bu xato emas, shunchaki taklifni ko'rsata olmadik.
        log.info("Kanal taklifi yuborilmadi (uid=%s, kanal=%s)", user.id, cm.chat.id)


async def on_channel_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    lang = await user_lang(q.from_user.id)
    await q.edit_message_text(i18n.t("ch.cancelled", lang), reply_markup=menu_back_kb(lang))


async def on_channel_connect(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    lang = await user_lang(uid)
    await q.answer()
    chat_id = int(q.data.split(":", 1)[1])

    # Taklif yuborilgandan keyin holat o'zgargan bo'lishi mumkin (bot
    # o'chirilgan, kanal boshqasi tomonidan ulangan) — HAMMASI qaytadan
    # tekshiriladi, tugmaning o'ziga ishonilmaydi.
    existing = await db.get_workspace_by_group(chat_id)
    if existing:
        await q.edit_message_text(i18n.t("su.already", lang, name=existing["name"]), reply_markup=menu_back_kb(lang))
        return
    if not is_admin(uid):
        owned = await db.get_group_workspace_by_owner(uid, is_channel=True)
        if owned:
            await q.edit_message_text(i18n.t("ch.have_other", lang, name=owned["name"]), reply_markup=menu_back_kb(lang))
            return
    try:
        chat = await ctx.bot.get_chat(chat_id)
        member = await ctx.bot.get_chat_member(chat_id, uid)
    except Exception:
        log.warning("Kanalni ulab bo'lmadi (%s)", chat_id, exc_info=True)
        await q.edit_message_text(i18n.t("ch.gone", lang), reply_markup=menu_back_kb(lang))
        return
    if member.status not in ("creator", "administrator") and not is_admin(uid):
        await q.edit_message_text(i18n.t("ch.admin_only", lang), reply_markup=menu_back_kb(lang))
        return

    name = chat.title or "Kanal"
    wid = await db.create_group_workspace(uid, chat_id, name, is_channel=True)
    log.info("Yangi workspace (kanal): #%s %s (owner=%s chat=%s)",
             wid, name, uid, chat_id)
    await q.edit_message_text(
        i18n.t("ch.done", lang, name=html.escape(name, quote=False)),
        parse_mode=ParseMode.HTML)
    await refresh_logo(ctx.bot, wid, chat_id)

# ─────────────────────────── Signal kiritish — sehrgar (wizard) ───────────────────────────

# Rasm bosqichi ATAYLAB yo'q: rasm tanlovi (yuklash / bot grafigi / rasmsiz)
# barcha darajalar kiritilgandan KEYIN, show_preview() da so'raladi — shunda
# foydalanuvchi avval signalni ko'radi, keyin rasmni tanlaydi.
WIZ_SYMBOL, WIZ_MODE, WIZ_SIDE, WIZ_ENTRY, WIZ_TP, WIZ_SL, WIZ_KIND, WIZ_LEV = range(8)
LEV_CHOICES = (5, 10, 20, 25, 30, 40, 50, 90, 100)


# Klaviaturalar endi FUNKSIYA: matni tilga bog'liq, shuning uchun ular
# modul yuklanganda bir marta emas, har chaqiruvda quriladi.
def wiz_steps(wiz: dict | None) -> list[str]:
    """232: sehrgar qadamlari — tanlangan yo'lga qarab (spot kripto: 6,
    futures: 8, forex/aksiya: 6). 233: Spot/Futures hali tanlanmagan bo'lsa
    (boshidagi qadamlar) — futures deb, ya'ni jami /8."""
    wiz = wiz or {}
    crypto = wiz.get("market", "crypto") == "crypto"
    fut = (bool(wiz.get("leverage")) or wiz.get("_fut_pending")
           or (crypto and "_kind" not in wiz))
    st = ["symbol"] + (["kind"] if crypto else []) + (["lev"] if fut else []) + ["mode"]
    if not crypto or fut:
        st.append("side")
    st.append("entry")
    if wiz.get("entry_mode") != "limit":
        st += ["tp", "sl"]
    return st


_STEP_RE = re.compile(r"\b\d/\d — ")


def wt(key: str, lang, wiz, names: list[str], **kw) -> str:
    """Sehrgar matni, qadam raqamlari `wiz_steps` bo'yicha: matndagi har bir
    "N/6 — " navbatdagi `names` qadami bilan almashtiriladi; matnda raqam
    bo'lmasa boshiga qo'shiladi."""
    steps = wiz_steps(wiz)
    tags = [f"{steps.index(n) + 1}/{len(steps)} — " if n in steps else "" for n in names]
    text = i18n.t(key, lang, **kw)
    it = iter(tags)
    if _STEP_RE.search(text):
        return _STEP_RE.sub(lambda m: next(it, ""), text)
    return (tags[0] if tags else "") + text


def wiz_cancel_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(i18n.t("wiz.cancel_btn", lang),
                               callback_data="wiz_cancel")]])


def wiz_mode_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("wiz.mode_market", lang), callback_data="wiz_mode:market"),
         InlineKeyboardButton(i18n.t("wiz.mode_limit", lang), callback_data="wiz_mode:limit")],
        [InlineKeyboardButton(i18n.t("wiz.cancel_btn", lang), callback_data="wiz_cancel")],
    ])


def _parse_price(raw: str) -> float | None:
    try:
        return float(raw.strip().replace(" ", "").replace(",", ""))
    except (ValueError, AttributeError):
        return None


async def wizard_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    if q:
        await q.answer()
    target = q.message if q else update.effective_message
    uid = (q.from_user if q else update.effective_user).id
    lang = await user_lang(uid)
    if update.effective_chat.type != "private":
        await target.reply_text(i18n.t("wiz.dm_only", lang))
        return ConversationHandler.END

    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return ConversationHandler.END
    if not await can_submit_signal(ctx.bot, uid, ws):
        await target.reply_text(i18n.t("wiz.no_right", lang))
        return ConversationHandler.END

    ctx.user_data["wiz"] = {"workspace_id": ws["id"], "file_id": None}
    await target.reply_text(wt("wiz.step_symbol", lang, None, ["symbol"]),
                            reply_markup=wiz_cancel_kb(lang))
    return WIZ_SYMBOL


async def _wiz_or_end(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Sehrgar holati yo'qolgan bo'lsa (masalan /bekor bosilgan, yoki bot qayta
    ishga tushgan) — KeyError o'rniga tushunarli xabar va toza tugatish."""
    wiz = ctx.user_data.get("wiz")
    if wiz is None:
        lang = await user_lang(update.effective_user.id)
        await update.effective_message.reply_text(
            i18n.t("wiz.lost", lang), reply_markup=menu_back_kb(lang))
    return wiz


async def wizard_symbol(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    raw = (msg.text or "").strip()
    # Butun matn ham, undan ajratilgan nomzodlar ham sinaladi: odam "btc",
    # "BTC/USDT" yoki "menga btc kerak" deb yozishi mumkin.
    cands = [raw] + [c for c in parsing.symbol_candidates(raw) if c != raw]
    # Juftlik tekshiruvi tarmoqqa chiqadi (birja ro'yxati, aksiya narxi) va
    # ba'zan 5-7 soniya davom etadi — jimlik "bot ishlamayapti" degan
    # taassurot qoldirardi.
    async with busy(ctx.bot, msg.chat_id, i18n.t("wiz.checking", lang)):
        sym, market = await resolve_symbol(cands)
    if not sym:
        await msg.reply_text(
            i18n.t("wiz.symbol_not_found", lang, raw=html.escape(raw)),
            parse_mode=ParseMode.HTML, reply_markup=wiz_cancel_kb(lang))
        return WIZ_SYMBOL
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    wiz["symbol"] = sym
    wiz["market"] = market
    # 225: kripto juftlikda — Spot yoki Futures (leveraj bilan).
    if market == "crypto":
        await msg.reply_text(wt("wiz.step_kind", lang, wiz, ["kind"], sym=sym),
                             parse_mode=ParseMode.HTML, reply_markup=wiz_kind_kb(lang))
        return WIZ_KIND
    await msg.reply_text(wt("wiz.step_mode", lang, wiz, ["mode"], sym=sym),
                         parse_mode=ParseMode.HTML, reply_markup=wiz_mode_kb(lang))
    return WIZ_MODE


def wiz_kind_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("wiz.kind_spot", lang), callback_data="wiz_kind:spot"),
         InlineKeyboardButton(i18n.t("wiz.kind_fut", lang), callback_data="wiz_kind:fut")],
        [InlineKeyboardButton(i18n.t("wiz.cancel_btn", lang), callback_data="wiz_cancel")],
    ])


def wiz_lev_kb(lang: str) -> InlineKeyboardMarkup:
    row = [InlineKeyboardButton(f"{n}x", callback_data=f"wiz_lev:{n}") for n in LEV_CHOICES]
    return InlineKeyboardMarkup([row[0:3], row[3:6], row[6:9],
                                 [InlineKeyboardButton(i18n.t("wiz.lev_manual", lang),
                                                       callback_data="wiz_lev:manual")],
                                 [InlineKeyboardButton(i18n.t("wiz.cancel_btn", lang),
                                                       callback_data="wiz_cancel")]])


async def wizard_kind(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lang = await user_lang(q.from_user.id)
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    if q.data.endswith(":fut"):
        wiz["_fut_pending"] = True
        wiz["_kind"] = "fut"
        await q.edit_message_text(wt("wiz.step_lev", lang, wiz, ["lev"]), parse_mode=ParseMode.HTML,
                                  reply_markup=wiz_lev_kb(lang))
        return WIZ_LEV
    wiz["leverage"] = None
    wiz.pop("_fut_pending", None)
    wiz["_kind"] = "spot"
    await q.edit_message_text(wt("wiz.kind_picked", lang, wiz, ["kind"], label=i18n.t("wiz.kind_spot", lang)))
    await q.message.reply_text(wt("wiz.step_mode", lang, wiz, ["mode"], sym=wiz["symbol"]),
                               parse_mode=ParseMode.HTML, reply_markup=wiz_mode_kb(lang))
    return WIZ_MODE


async def wizard_lev(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Leveraj: tugma (x3…x100) yoki istalgan butun son 2–125."""
    q = update.callback_query
    if q:
        await q.answer()
        lang = await user_lang(q.from_user.id)
        raw = q.data.split(":", 1)[1]
    else:
        lang = await user_lang(update.effective_user.id)
        raw = (update.effective_message.text or "").strip().lower().lstrip("x").rstrip("x")
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    if raw == "manual":
        await q.edit_message_text(wt("wiz.lev_type", lang, wiz, ["lev"], max=parsing.MAX_LEVERAGE),
                                  parse_mode=ParseMode.HTML, reply_markup=wiz_cancel_kb(lang))
        return WIZ_LEV
    if not raw.isdigit() or not 2 <= int(raw) <= parsing.MAX_LEVERAGE:
        await update.effective_message.reply_text(
            i18n.t("wiz.bad_lev", lang, max=parsing.MAX_LEVERAGE), reply_markup=wiz_lev_kb(lang))
        return WIZ_LEV
    wiz["leverage"] = int(raw)
    label = f"{i18n.t('wiz.kind_fut', lang)} {wiz['leverage']}x"
    if q:
        await q.edit_message_text(wt("wiz.kind_picked", lang, wiz, ["lev"], label=label))
        target = q.message
    else:
        target = update.effective_message
    await target.reply_text(wt("wiz.step_mode", lang, wiz, ["mode"], sym=wiz["symbol"]),
                            parse_mode=ParseMode.HTML, reply_markup=wiz_mode_kb(lang))
    return WIZ_MODE


async def wizard_mode(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lang = await user_lang(q.from_user.id)
    mode = q.data.split(":", 1)[1]
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    wiz["entry_mode"] = mode
    label = i18n.t("wiz.mode_market" if mode == "market" else "wiz.mode_limit", lang)
    await q.edit_message_text(wt("wiz.mode_picked", lang, wiz, ["mode"], label=label))
    # 231: spot kriptoda yo'nalish so'ralmaydi — doim LONG (spotda short yo'q).
    if wiz.get("market") == "crypto" and not wiz.get("leverage"):
        wiz["side"] = "LONG"
        return await _wiz_after_side(q.message, wiz, lang)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("side.long", lang), callback_data="wiz_side:LONG"),
         InlineKeyboardButton(i18n.t("side.short", lang), callback_data="wiz_side:SHORT")],
        [InlineKeyboardButton(i18n.t("wiz.cancel_btn", lang), callback_data="wiz_cancel")],
    ])
    await q.message.reply_text(wt("wiz.step_side", lang, wiz, ["side"]), reply_markup=kb)
    return WIZ_SIDE


async def wizard_side(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lang = await user_lang(q.from_user.id)
    side = q.data.split(":", 1)[1]
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    wiz["side"] = side
    await q.edit_message_text(wt("wiz.side_picked", lang, wiz, ["side"], side=side))
    return await _wiz_after_side(q.message, wiz, lang)


async def _wiz_after_side(message, wiz, lang) -> int:
    """Yo'nalish ma'lum — kirish narxi bosqichi (market: avtomatik)."""
    if wiz.get("entry_mode") == "market":
        # Oddiy (darhol) rejimida entry QO'LDA SO'RALMAYDI — turli admin
        # "joriy narx"ni turlicha taxmin qilib yozishi (kechikish, xatolik)
        # bir xil vaqtda ochilgan signalga guruhlar o'rtasida turlicha %
        # hisoblanishiga olib kelardi. Bot o'zi jonli narxni (keshsiz,
        # `fresh=True`) shu zahoti olib, to'g'ridan-to'g'ri entry sifatida
        # ishlatadi.
        price = await safe_last_price(wiz["market"], wiz["symbol"], fresh=True)
        if price:
            wiz["entry"] = price
            await message.reply_text(
                wt("wiz.entry_auto", lang, wiz, ["entry", "tp"], p=fmt_price(price)),
                parse_mode=ParseMode.HTML, reply_markup=wiz_cancel_kb(lang))
            return WIZ_TP
        # Narx olinmadi (tarmoq xatosi) — xavfsiz qaytish: eski yo'l bilan
        # qo'lda so'raladi, sehrgar to'xtab qolmaydi.
        await message.reply_text(wt("wiz.entry_auto_failed", lang, wiz, ["entry"]),
                                   reply_markup=wiz_cancel_kb(lang))
        return WIZ_ENTRY

    await message.reply_text(wt("wiz.step_entry", lang, wiz, ["entry"]),
                               reply_markup=wiz_cancel_kb(lang))
    return WIZ_ENTRY


async def wizard_entry(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    entry = _parse_price(msg.text or "")
    if entry is None or entry <= 0:
        await msg.reply_text(i18n.t("wiz.bad_number", lang),
                             reply_markup=wiz_cancel_kb(lang))
        return WIZ_ENTRY
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    wiz["entry"] = entry

    if wiz.get("entry_mode") == "limit":
        # Foydalanuvchi so'roviga ko'ra ("boshida faqat limitni kiritamiz,
        # TP/SL limit aktivlashgandan keyin so'ralsin"): Limit rejimida TP/SL
        # HOZIR SO'RALMAYDI — signal `sl=None, tps=[]` bilan yaratiladi
        # (`db.create_signal`/`tracker.process` buni qo'llab-quvvatlaydi —
        # kuzatuv entry to'lgunicha, KEYIN esa TP/SL kiritilgunicha kutadi).
        # Bu #126/#127'dagi "hali limitga kelmagandi ham TP bilan yopildi"
        # muammosining tub yechimi: TP/SL entry to'lganidan KEYIN, HAQIQIY
        # tasdiqlangan narx asosida kiritiladi — hech qachon oldindan
        # taxmin qilinmaydi.
        wiz2 = ctx.user_data.pop("wiz")
        draft = {"symbol": wiz2["symbol"], "side": wiz2["side"], "entry": wiz2["entry"],
                 "sl": None, "tps": [], "market": wiz2.get("market", "crypto"),
                 "entry_mode": "limit", "leverage": wiz2.get("leverage")}
        await show_preview(msg, ctx, draft, wiz2.get("file_id"), "wizard", wiz2["workspace_id"])
        return ConversationHandler.END

    await msg.reply_text(wt("wiz.step_tp", lang, wiz, ["tp"]), reply_markup=wiz_cancel_kb(lang))
    return WIZ_TP


async def wizard_tp(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    tps = [x for x in (_parse_price(x) for x in (msg.text or "").split()) if x and x > 0]
    if not tps:
        await msg.reply_text(i18n.t("wiz.bad_format", lang),
                             reply_markup=wiz_cancel_kb(lang))
        return WIZ_TP
    wiz = await _wiz_or_end(update, ctx)
    if wiz is None:
        return ConversationHandler.END
    side = wiz["side"]
    wiz["tps"] = sorted(set(tps), reverse=(side == "SHORT"))
    await msg.reply_text(wt("wiz.step_sl", lang, wiz, ["sl"]), reply_markup=wiz_cancel_kb(lang))
    return WIZ_SL


async def wizard_sl(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    sl = _parse_price(msg.text or "")
    if sl is None or sl <= 0:
        await msg.reply_text(i18n.t("wiz.bad_number", lang),
                             reply_markup=wiz_cancel_kb(lang))
        return WIZ_SL
    if await _wiz_or_end(update, ctx) is None:
        return ConversationHandler.END
    wiz = ctx.user_data.pop("wiz")
    draft = {"symbol": wiz["symbol"], "side": wiz["side"], "entry": wiz["entry"],
             "sl": sl, "tps": wiz["tps"], "market": wiz.get("market", "crypto"),
             "entry_mode": wiz.get("entry_mode", "limit"), "leverage": wiz.get("leverage")}
    await show_preview(msg, ctx, draft, wiz.get("file_id"), "wizard", wiz["workspace_id"])
    return ConversationHandler.END


async def wizard_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    ctx.user_data.pop("wiz", None)
    lang = await user_lang((q.from_user if q else update.effective_user).id)
    txt, kb = i18n.t("wiz.cancelled", lang), menu_back_kb(lang)
    if q:
        await q.answer()
        await q.edit_message_text(txt, reply_markup=kb)
    else:
        await update.effective_message.reply_text(txt, reply_markup=kb)
    return ConversationHandler.END
# ─────────────────────────── Signal kiritish — tezkor usul ───────────────────────────

async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    uid = update.effective_user.id
    lang = await user_lang(uid)
    # Kanaldan forward qilingan post rasm bo'lishi mumkin — signal deb
    # o'qilmasin, kanal qo'shish oqimiga yo'naltiramiz.
    if AWAITING_CHANNEL.pop(uid, None) and is_admin(uid):
        await handle_channel_add(update, ctx)
        return
    if AWAITING_BROADCAST.pop(uid, None) and is_admin(uid):
        await handle_broadcast_input(update, ctx)
        return

    # "🖼 Rasm yuklash" bosilgandan keyingi rasm — yangi signal deb o'qilmaydi,
    # tayyor qoralamaga biriktiriladi va yakuniy ko'rishga o'tiladi.
    token = AWAITING_SIGNAL_PHOTO.pop(uid, None)
    if token:
        item = PENDING.get(token)
        if not item:
            await msg.reply_text(i18n.t("prev.expired", lang),
                                  reply_markup=menu_back_kb(lang))
            return
        item["file_id"] = msg.photo[-1].file_id
        item["gen"] = None
        item["want_bot_chart"] = False
        await msg.reply_text(i18n.t("prev.ask_tf", lang), reply_markup=tf_kb(token))
        return

    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_submit_signal(ctx.bot, update.effective_user.id, ws):
        return

    caption = msg.caption or ""
    file_id = msg.photo[-1].file_id
    draft = parsing.parse(caption)

    # RASMNI AVTOMATIK O'QISH (Claude vision) OLIB TASHLANDI — har bir rasm
    # pullik model chaqiruvi edi va foydalanuvchi buni ortiqcha xarajat deb
    # topdi. Rasm hamon signalga BIRIKTIRILADI (guruhga u bilan ketadi),
    # lekin darajalar endi FAQAT rasm ostidagi yozuvdan o'qiladi.
    if draft is None:
        await msg.reply_text(
            i18n.t("ph.need_caption", lang),
            parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang),
        )
        return

    await show_preview(msg, ctx, draft, file_id, "caption", ws["id"])


async def _save_alloc(sig, ws, amount: float) -> None:
    """Hajmni saqlaydi. 234: signal allaqachon yopilgan bo'lsa (summa
    kech kiritildi) — yopilishda qo'shilmagan natija puli depozitga shu
    yerda qo'shiladi (hisobdan chiqarilgan signal bundan mustasno)."""
    await db.set_signal_allocation(sig["id"], amount, float(ws["deposit"]))
    if (sig["status"] in ("TP", "SL", "BREAKEVEN") and sig["pnl_pct"] is not None
            and not sig["excluded"]):
        await db.apply_deposit_delta(
            ws["id"], float(sig["pnl_pct"]) * lev(sig) / 100 * amount, is_fut(sig))


async def cmd_size(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """234: /hajm <signal_id> <summa> — summasi kiritilmay qolgan signalga
    (ochiq yoki yopilgan) hajm yozadi. Faqat summa hali YO'Q bo'lsa —
    mavjud summani o'zgartirib natijani "chiroyli" qilib bo'lmasin."""
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if len(ctx.args) != 2 or not ctx.args[0].lstrip("#").isdigit():
        await update.message.reply_text(i18n.t("size.usage", lang), parse_mode=ParseMode.HTML)
        return
    amount = _parse_price(ctx.args[1])
    if amount is None or amount <= 0:
        await update.message.reply_text(i18n.t("al.bad_amount", lang))
        return
    sig = await db.get_signal(int(ctx.args[0].lstrip("#")))
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not (sig and ws and can_manage(uid, ws)):
        await update.message.reply_text(i18n.t("man.no_right", lang))
        return
    if sig["alloc_amount"] is not None:
        await update.message.reply_text(i18n.t("size.has", lang, amt=float(sig["alloc_amount"])),
                                        parse_mode=ParseMode.HTML)
        return
    if sig["status"] not in ("PENDING", "ACTIVE", "TP", "SL", "BREAKEVEN"):
        await update.message.reply_text(i18n.t("size.bad_status", lang))
        return
    ws = wsx(ws, sig)
    if ws["deposit"] is None:
        await update.message.reply_text(i18n.t("size.no_dep", lang))
        return
    if sig["status"] in ("PENDING", "ACTIVE"):
        over = await alloc_over(ws, sig["id"], amount, lang)
        if over:
            AWAITING_ALLOC[uid] = sig["id"]
            await update.message.reply_text(over[0], parse_mode=ParseMode.HTML,
                                            reply_markup=over[1])
            return
    elif amount > float(ws["deposit"]):
        await update.message.reply_text(i18n.t("size.over", lang, dep=float(ws["deposit"])),
                                        parse_mode=ParseMode.HTML)
        return
    AWAITING_ALLOC.pop(uid, None)
    await _save_alloc(sig, ws, amount)
    ws2 = wsx(await db.get_workspace(ws["id"]), sig)
    await update.message.reply_text(
        i18n.t("size.saved", lang, sid=sig["id"], sym=sig["symbol"], amt=amount,
               dep=float(ws2["deposit"])),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


async def _alloc_text(msg, uid: int, text: str) -> bool:
    """Hajm (pozitsiya summasi) matn bilan kiritildi (170). Ishlov berilgan
    bo'lsa True."""
    alloc_sig_id = AWAITING_ALLOC.get(uid)
    if not alloc_sig_id:
        return False
    amount = _parse_price(text)
    if amount is None or amount <= 0:
        await msg.reply_text(i18n.t("al.bad_amount", await user_lang(uid)))
        return True
    sig = await db.get_signal(alloc_sig_id)
    ws = wsx(await db.get_workspace(sig["workspace_id"]), sig) if sig else None
    # Huquq bu yerda HAM tekshiriladi: so'rov yuborilganidan keyin odam
    # adminlikdan olingan bo'lishi mumkin, tugmalar esa allaqachon
    # `can_manage` bilan himoyalangan — matn yo'li ulardan qolishmasin.
    if not (sig and ws and ws["deposit"] is not None and can_manage(uid, ws)):
        AWAITING_ALLOC.pop(uid, None)
        return True
    alang = await user_lang(uid)

    # Bo'sh depozitdan oshsa — saqlamaymiz, ikkita tanlov beramiz.
    # `AWAITING_ALLOC` ATAYLAB o'chirilmaydi: odam tugma bosmasdan
    # to'g'ridan-to'g'ri boshqa summa yozsa ham ishlashi kerak.
    over = await alloc_over(ws, alloc_sig_id, amount, alang)
    if over:
        await msg.reply_text(over[0], parse_mode=ParseMode.HTML,
                             reply_markup=over[1])
        return True

    AWAITING_ALLOC.pop(uid, None)
    await _save_alloc(sig, ws, amount)
    await msg.reply_text(
        i18n.t("al.saved_dep", alang, amt=amount, dep=float(ws["deposit"])),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(alang))
    return True


async def on_text_signal(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Rasmsiz matnli signal yoki tahrir javobi."""
    uid = update.effective_user.id
    msg = update.effective_message
    text = msg.text or ""

    if AWAITING_CHANNEL.pop(uid, None) and is_admin(uid):
        await handle_channel_add(update, ctx)
        return

    if AWAITING_HASHTAG.pop(uid, None) and is_admin(uid):
        await handle_hashtag_add(update, ctx)
        return

    st_pay = AWAITING_PAY.pop(uid, None)
    if st_pay and is_admin(uid):
        await handle_pay_input(update, ctx, st_pay)                     # 700
        return

    st_earn = AWAITING_EARN.pop(uid, None)
    if st_earn and is_admin(uid):
        await handle_earn_input(update, ctx, st_earn)
        return

    if AWAITING_BROADCAST.pop(uid, None) and is_admin(uid):
        await handle_broadcast_input(update, ctx)
        return

    if AWAITING_TOURNEY.pop(uid, None) and is_admin(uid):
        await handle_tourney_setup(update, ctx)
        return

    if await handle_ref_code_input(update, ctx):
        return

    # Dip Funded: xarid matni yoki SL/TP.
    if await handle_df_input(update, ctx):
        return

    # News Trade AI/surge posti ostidagi "📝 Jurnalga kiritish" tugmasidan
    # kelgan — tiker allaqachon ma'lum, xabarga QO'SHIB parsing.parse()ga
    # beriladi (parse() tikersiz ishlamaydi, shuning uchun bu yerda oddiy
    # matn birlashtiriladi — parsing.py'ga tegilmaydi).
    pending_journal = AWAITING_JOURNAL_SYMBOL.get(uid)
    if pending_journal:
        symbol, journal_ws_id = pending_journal
        AWAITING_JOURNAL_SYMBOL.pop(uid, None)
        draft = parsing.parse(f"{symbol} {text}")
        if draft is None:
            AWAITING_JOURNAL_SYMBOL[uid] = pending_journal
            await msg.reply_text(i18n.t("jr.unreadable", await user_lang(uid)),
                                  parse_mode=ParseMode.HTML)
            return
        ws = await db.get_workspace(journal_ws_id)
        if not ws:
            return
        await show_preview(msg, ctx, draft, None, "jurnal", ws["id"])
        return

    # 234: hajm so'rovi va TP/SL so'rovi BIR VAQTDA ochiq bo'lishi mumkin
    # (limit yaratilgan zahoti to'lsa — #979). Bitta son TP/SL bo'la olmaydi
    # (kamida TP va SL kerak), demak u hajm javobi — avval o'shanga.
    if (AWAITING_ALLOC.get(uid) and len(text.split()) == 1
            and _parse_price(text) is not None):
        if await _alloc_text(msg, uid, text):
            return

    # Limit to'lib, TP/SL HALI kiritilmagan signal uchun birinchi javob.
    if await handle_tpsl_input(update, ctx):
        return

    # Qo'shimcha kirish (190): limit narxlari / qo'lda hajm.
    if await handle_add_input(update, ctx):
        return

    # Ochiq pozitsiyani boshqarish: yangi stop / yangi maqsadlar.
    if await handle_manage_input(update, ctx):
        return

    tsig = AWAITING_TALLOC.get(uid)
    if tsig:
        amount = _parse_price(text)
        tlang = await user_lang(uid)
        if amount is None or amount <= 0:
            await msg.reply_text(i18n.t("tr.err_amount", tlang))
            return
        await apply_tourney_amount(msg, uid, tsig, amount, tlang)
        return

    if await _alloc_text(msg, uid, text):
        return

    token = AWAITING_EDIT.get(uid)
    if token and token in PENDING:
        AWAITING_EDIT.pop(uid, None)
        draft = parsing.parse(text)
        if draft is None:
            AWAITING_EDIT[uid] = token
            await msg.reply_text(i18n.t("ed.unreadable", await user_lang(uid)))
            return
        item = PENDING[token]
        ws = await db.get_workspace(item["workspace_id"])
        if not ws or not await can_submit_signal(ctx.bot, uid, ws):
            PENDING.pop(token, None)
            return
        item["draft"] = draft
        await show_preview(msg, ctx, draft, item["file_id"], "tahrir", ws["id"], token)
        return

    draft = parsing.parse(text)
    if not draft:
        return  # oddiy suhbat — signalga o'xshamaydi, e'tiborsiz qoldiramiz

    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_submit_signal(ctx.bot, uid, ws):
        return
    await show_preview(msg, ctx, draft, None, "matn", ws["id"])


async def on_group_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Debug: guruh/mavzu ID'larini aniqlash uchun loglaydi (masalan mavjud
    workspace'ga mavzu qo'shish kerak bo'lganda)."""
    chat = update.effective_chat
    msg = update.effective_message
    # DEBUG darajasida (191): INFO'da har bir guruhdagi HAR BIR xabar logga
    # tushib, loglarni to'ldirardi.
    log.debug("DEBUG guruh xabari: chat_id=%s title=%r type=%s thread_id=%s",
              chat.id, chat.title, chat.type, msg.message_thread_id)


async def resolve_symbol(cands: list[str]) -> tuple[str | None, str]:
    """Juftlik nomzodlarini birjada birma-bir tekshiradi.

    Matndan qaysi so'z juftlik ekanini aniq bilib bo'lmaydi ("Yangi signal:
    btc long..." — qaysi biri?), shuning uchun tanlovni BIRJAGA qoldiramiz:
    ro'yxatda topilgani — o'sha. Hammasi MEXC'dan: kripto, metall, aksiya tokeni
    (308 dan beri Twelve Data — forex/aksiya — yo'q).

    Qimmat emas: ikkala manba ham juftliklar ro'yxatini 1 soatga keshlaydi,
    ya'ni bu oddiy to'plamda qidiruv, tarmoq so'rovi emas."""
    for raw in cands:
        try:
            sym = await exchange.resolve(raw)
        except Exception:
            log.warning("Kripto juftliklar ro'yxati olinmadi", exc_info=True)
            break
        if sym:
            return sym, "crypto"
    # Oltin/kumush — MEXC tokeni (GOLD(XAUT), SILVER(XAG)) (189).
    # 308: Twelve Data (forex/aksiya) olib tashlandi — hamma narx MEXC'dan.
    for raw in cands[:2]:
        try:
            sym = await exchange.resolve_metal(raw)
        except Exception:
            log.warning("MEXC metall tokenlari tekshirilmadi", exc_info=True)
            break
        if sym:
            return sym, "crypto"
    # Aksiya — avval MEXC'dagi tokenlashgan ko'rinishi (188): `MRNA` ->
    # `MRNAONUSDT`. Kuzatuv birjadan (bozor `crypto`), Twelve Data
    # limitlariga bog'liq emas. Keshdagi ro'yxatda qidiruv, lekin baribir
    # faqat dastlabki ikkita nomzod — erkin matndagi tasodifiy so'z (masalan
    # "AI") biror token bilan to'qnashmasin.
    for raw in cands[:2]:
        try:
            sym = await exchange.resolve_stock_token(raw)
        except Exception:
            log.warning("MEXC aksiya tokenlari tekshirilmadi", exc_info=True)
            break
        if sym:
            return sym, "crypto"
    # MEXC'da bor, lekin umumiy ro'yxatdan tushib qolgan juftlik (masalan
    # RealStocks tokenlari — MRNAONUSDT, 187). ENG OXIRIDA va faqat dastlabki
    # ikkita nomzod: bu tarmoq so'rovi, va avvalgi manbalar (forex, aksiya)
    # topgan natijalar o'zgarmasligi kerak.
    for raw in cands[:2]:
        try:
            sym = await exchange.resolve(raw, probe=True)
        except Exception:
            log.warning("MEXC alohida tekshiruvi o'tmadi", exc_info=True)
            break
        if sym:
            return sym, "crypto"
    # MEXC fyuchers (198) — spot'da umuman yo'q juftliklar (masalan TRBUSDT).
    # ENG OXIRIDA: spot bor bo'lsa u ustun (narx deyarli bir xil, spot
    # kuzatuvi sinalgan). Kontraktlar ro'yxati keshda — tarmoq so'rovi soatda bir.
    for raw in cands[:2]:
        try:
            sym = await futures.resolve(raw)
        except Exception:
            log.warning("MEXC fyuchers ro'yxati olinmadi", exc_info=True)
            break
        if sym:
            return sym, "futures"
    return None, "crypto"


async def show_preview(msg, ctx, draft: dict, file_id, source: str, workspace_id: int,
                        token: str | None = None) -> None:
    # Ikki xil til. `lang` — odamning shaxsiy tili: SHAXSIY CHATDA
    # KO'RINADIGAN HAMMA NARSA shu tilda, kartaning o'zi ham. `glang` —
    # guruh tili: u faqat GURUHGA HAQIQATAN ketadigan post uchun saqlanadi
    # (`on_go` shu bilan qayta chizadi).
    #
    # Avval karta ko'rikda ham guruh tilida chizilardi — natijada odam
    # tili guruhnikidan farq qilsa, BITTA ekranda ikki til aralashib
    # ketardi ("Kirish: …" ustida "Which image should be used?").
    # Foydalanuvchi: "til aralash bo'lib ketyabti".
    lang = await user_lang(msg.from_user.id)
    ws = await db.get_workspace(workspace_id)
    glang = ws_lang(ws)
    cands = draft.get("symbols") or [draft["symbol"]]
    async with busy(ctx.bot, msg.chat_id, i18n.t("prev.checking", lang)):
        sym, market = await resolve_symbol(cands)
    if not sym:
        shown = html.escape(", ".join(cands[:3]))
        await msg.reply_text(
            i18n.t("prev.not_found", lang, sym=shown),
            parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang),
        )
        return
    draft["symbol"] = sym
    draft["market"] = market
    draft.setdefault("entry_mode", "limit")
    # 225: leveraj faqat kripto juftlikda (forex/aksiya — spot hisob).
    if market != "crypto":
        draft["leverage"] = None

    # TP/SL hali kiritilmagan (limit-keyin-so'ralsin oqimi) — `validate()`
    # ularni MAJBURIY deb kutadi (solishtiruv None bilan xato beradi),
    # bu yerda hali tekshirishning o'zi ma'nosiz: TP/SL foydalanuvchi
    # limit to'lgach kiritganida (`handle_tpsl_input()`) tekshiriladi.
    if draft.get("sl") is not None:
        err = parsing.validate(draft, lang)
        if err:
            await msg.reply_text(f"❌ {err}", parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
            return

    warn = []
    # SPOT cheklovi faqat KRIPTOGA tegishli: forex va aksiyalarda short
    # oddiy hol (CFD/margin), shuning uchun ogohlantirish ko'rsatilmaydi.
    if draft["side"] == "SHORT" and not config.ALLOW_SHORT and market == "crypto":
        warn.append(i18n.t("prev.warn_short_spot", lang))
    if draft.get("entry_mode") == "market":
        warn.append(i18n.t("prev.warn_market", lang))
    if draft.get("entry_mode") == "limit" and draft.get("sl") is None:
        warn.append(i18n.t("prev.warn_limit_tpsl", lang))
    price = await safe_last_price(market, sym)
    if price:
        d = (price - draft["entry"]) / draft["entry"] * 100
        warn.append(i18n.t("prev.cur_price", lang, p=fmt_price(price), d=d))

    token = token or secrets.token_urlsafe(8)
    # Tasdiqlanmagan qoralamalar cheksiz to'planmasin: tasdiqlamay tashlab
    # ketilgan yozuv PENDING'da abadiy qolardi. Eng eskisini chiqarib
    # yuboramiz (dict Python'da qo'shilish tartibini saqlaydi).
    while len(PENDING) >= MAX_PENDING:
        PENDING.pop(next(iter(PENDING)), None)
    PENDING[token] = {"draft": draft, "file_id": file_id, "user": msg.from_user.id,
                       "workspace_id": workspace_id, "warn": warn,
                       "chart_tf": None, "ready_file_id": None, "want_bot_chart": False,
                       "lang": lang, "glang": glang}

    body = draft_text(draft, lang=lang)
    if warn:
        body += "\n\n" + "\n".join(warn)
    body += "\n\n" + i18n.t("prev.pic_q", lang)

    await msg.reply_text(body, parse_mode=ParseMode.HTML,
                          reply_markup=preview_kb(token, file_id, lang))


def preview_kb(token: str, file_id, lang: str | None = None) -> InlineKeyboardMarkup:
    """Uchta tanlov. Rasm HECH QACHON majburiy emas — uchinchi tugma har doim bor.

    "📈 Bot grafikni aniqlasin" TP/SL hali kiritilmagan (limit-keyin-
    so'ralsin oqimi) qoralamalarda ham ishlaydi — `chart._render()` endi
    `sl=None`/`tps=[]` bilan xavfsiz (faqat entry chizig'i bilan, stop/
    maqsad chiziqlarisiz chiziladi)."""
    first = i18n.t("prev.btn_own_pic" if file_id else "prev.btn_upload_pic", lang)
    rows = [
        [InlineKeyboardButton(first, callback_data=f"pic:{token}")],
        [InlineKeyboardButton(i18n.t("prev.btn_bot_chart", lang), callback_data=f"okc:{token}")],
        [InlineKeyboardButton(i18n.t("prev.btn_no_pic", lang), callback_data=f"nopic:{token}")],
        [InlineKeyboardButton(i18n.t("prev.btn_edit", lang), callback_data=f"ed:{token}"),
         InlineKeyboardButton(i18n.t("prev.btn_cancel", lang), callback_data=f"no:{token}")],
    ]
    return InlineKeyboardMarkup(rows)


async def send_final_preview(target, ctx, token: str) -> None:
    """Yakuniy tekshiruv: signal guruhga QANDAY chiqishini AYNAN shu ko'rinishda
    avval foydalanuvchining o'ziga yuboradi. Tasdiqlansagina guruhga ketadi.

    Rasm Telegram'ga shu yerda bir marta yuklanadi va qaytgan file_id saqlanadi —
    guruhga o'sha file_id yuboriladi. Ya'ni guruh AYNAN ko'rilgan rasmni oladi
    va fayl ikki marta yuklanmaydi."""
    item = PENDING.get(token)
    if not item:
        return
    d = item["draft"]
    lang = item.get("lang")
    glang = item.get("glang")
    caption = draft_text(d, lang=lang)
    # Guruhda muallif qatori chiqadigan bo'lsa (181) — ko'rikda ham,
    # "shu ko'rinishda yuboriladi" va'dasi buzilmasin.
    pws = await db.get_workspace(item["workspace_id"])
    if pws:
        caption += await user_author_line(pws, item["user"], lang)
        caption += await promo_line(ctx.bot, pws, caption, 900)
    if item["warn"]:
        caption += "\n\n" + "\n".join(item["warn"])
    # Guruh tili boshqacha bo'lsa — buni OCHIQ aytamiz. Ko'rik odamning
    # tilida, guruh posti esa guruh tilida chiqadi; joylashuv bir xil,
    # faqat yozuvlar boshqa tilda bo'ladi.
    if glang and i18n.normalize(glang) != i18n.normalize(lang):
        caption += "\n\n" + i18n.t(
            "prev.confirm_note_lang", lang,
            tl=i18n.t(f"lang.name_{i18n.normalize(glang)}", lang))
    else:
        caption += "\n\n" + i18n.t("prev.confirm_note", lang)
    # Telegram rasm sarlavhasi 1024 belgi bilan cheklangan. Uzun bo'lsa
    # send_photo YIQILADI va rasm butunlay yo'qolardi (bot grafigi ham) —
    # shuning uchun oldindan qisqartiramiz.
    if len(caption) > 1024:
        caption = caption[:1000].rsplit("\n", 1)[0] + "\n…"

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("prev.btn_confirm", lang), callback_data=f"go:{token}")],
        [InlineKeyboardButton(i18n.t("prev.btn_edit", lang), callback_data=f"ed:{token}"),
         InlineKeyboardButton(i18n.t("prev.btn_cancel", lang), callback_data=f"no:{token}")],
    ])

    photo = item.get("gen") or item.get("file_id")
    if photo is None:
        await target.reply_text(caption, parse_mode=ParseMode.HTML, reply_markup=kb)
        return
    try:
        if item.get("gen"):
            sent = await target.reply_photo(
                InputFile(io.BytesIO(item["gen"]), "signal.png"), caption=caption,
                parse_mode=ParseMode.HTML, reply_markup=kb)
        else:
            sent = await target.reply_photo(
                item["file_id"], caption=caption, parse_mode=ParseMode.HTML,
                reply_markup=kb)
        item["ready_file_id"] = sent.photo[-1].file_id
        # Baytlar endi kerak emas — Telegram'da file_id bor. Qoralama tasdiqsiz
        # tashlab ketilsa ham yuzlab kilobayt osilib qolmaydi.
        item["gen"] = None
    except Exception:
        log.exception("Ko'rish uchun rasm yuborilmadi")
        await target.reply_text(caption, parse_mode=ParseMode.HTML, reply_markup=kb)


# Tanlov uchun timeframe'lar. chart.TF_MINUTES dagilarning ichidan eng ko'p
# ishlatiladiganlari — ro'yxat uzun bo'lsa tugmalar o'qilmay qoladi.
TF_CHOICES = ["1m", "5m", "15m", "1h", "4h", "1d", "1w"]   # 392: 1w


def tf_kb(token: str) -> InlineKeyboardMarkup:
    rows, cur = [], []
    for tf in TF_CHOICES:
        cur.append(InlineKeyboardButton(tf, callback_data=f"tf:{token}:{tf}"))
        if len(cur) == 3:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    rows.append([InlineKeyboardButton("↩️ Orqaga", callback_data=f"bk:{token}")])
    return InlineKeyboardMarkup(rows)


@asynccontextmanager
async def busy(bot, chat_id: int, note: str | None = None, after: float = 1.2):
    """Uzoq ish paytida foydalanuvchi bot qotib qolgan deb o'ylamasin.

    Ikki bosqichli, ataylab:
      1. DARHOL "yozmoqda…" belgisi chiqadi (Telegram uni ~5 soniya ushlaydi,
         shuning uchun har 4 soniyada yangilanadi). Ish tez tugasa chatda
         hech qanday ortiqcha xabar qolmaydi.
      2. Ish `after` soniyadan cho'zilsa — matnli xabar ham yuboriladi
         ("⏳ ..."), va ish tugagach O'CHIRILADI. Shu sabab tez javoblarda
         chat toza qoladi, sekinlarida esa nima bo'layotgani ko'rinadi.

    Xabar yuborish yoki o'chirish yiqilsa jimgina o'tkazib yuboriladi: bu
    faqat ko'rsatkich, asosiy ishga xalaqit bermasligi kerak."""
    holder: dict = {}

    async def ticker():
        # Sikl QISQA qadam bilan aylanadi, lekin tarmoqqa kamdan-kam chiqadi:
        # "yozmoqda" belgisi 4 soniyada bir marta yangilanadi, kutish xabari
        # esa aynan `after` soniyada yuboriladi. Avval qadam ham 4 soniya edi
        # va, masalan, 2.5 soniyalik ishda xabar umuman chiqmasdi.
        started = time.monotonic()
        next_action = 0.0
        try:
            while True:
                elapsed = time.monotonic() - started
                if elapsed >= next_action:
                    try:
                        await bot.send_chat_action(chat_id, ChatAction.TYPING)
                    except Exception:
                        pass
                    next_action = elapsed + 4
                if note and "msg" not in holder and elapsed >= after:
                    try:
                        holder["msg"] = await bot.send_message(chat_id, note)
                    except Exception:
                        holder["msg"] = None
                await asyncio.sleep(0.25)
        except asyncio.CancelledError:
            pass

    task = asyncio.create_task(ticker())
    try:
        yield
    finally:
        task.cancel()
        msg = holder.get("msg")
        if msg is not None:
            try:
                await msg.delete()
            except Exception:
                pass


async def _clear_kb(q) -> None:
    """Tugmalarni olib tashlaydi. Telefonda tugma ikki marta bosilishi juda
    tez-tez uchraydi: ikkinchi bosishda Telegram "message is not modified"
    xatosini beradi va foydalanuvchi bekorga qo'rqinchli xato xabarini
    ko'rardi. Bu yerda u jimgina yutiladi."""
    try:
        await q.edit_message_reply_markup(reply_markup=None)
    except Exception:
        pass


async def _edit(q, text: str, reply_markup=None, parse_mode=None) -> None:
    """Tugma bosilgan xabarni tahrirlaydi.

    Signal ko'rigi RASM bo'lib yuboriladi (send_final_preview) — rasmli
    xabarda `edit_message_text` Telegram tomonidan RAD ETILADI ("there is no
    text in the message to edit") va foydalanuvchi "Ishlov berishda xato"
    ko'radi. Aynan shu sabab "Tahrirlash" va "Bekor qilish" tugmalari
    ishlamay qolgandi. Rasm bo'lsa izoh (caption) tahrirlanadi, matn bo'lsa —
    matn. Ikkalasi ham bo'lmasa, oxirgi chora sifatida yangi xabar yoziladi."""
    try:
        if q.message is not None and q.message.photo:
            await q.edit_message_caption(caption=text, reply_markup=reply_markup,
                                          parse_mode=parse_mode)
        else:
            await q.edit_message_text(text, reply_markup=reply_markup,
                                       parse_mode=parse_mode)
    except BadRequest:
        log.warning("Xabarni tahrirlab bo'lmadi, yangisini yozamiz", exc_info=True)
        if q.message is not None:
            await q.message.reply_text(text, reply_markup=reply_markup,
                                        parse_mode=parse_mode)


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    action, _, rest = q.data.partition(":")
    # "tf:<token>:<15m>" — timeframe tanlangan holat, qolganlarida faqat token.
    chart_tf = None
    if action == "tf":
        token, _, chart_tf = rest.partition(":")
    else:
        token = rest
    item = PENDING.get(token)
    # Ko'rik yaratilganda tanlangan til ustun (item["lang"]); ko'rik
    # eskirgan bo'lsa uni bazadan so'raymiz.
    lang = (item or {}).get("lang") or await user_lang(q.from_user.id)
    if not item:
        await _edit(q, i18n.t("prev.expired", lang), reply_markup=menu_back_kb(lang))
        return
    if q.from_user.id != item["user"]:
        return

    if action == "no":
        PENDING.pop(token, None)
        await _edit(q, i18n.t("prev.cancelled", lang), reply_markup=menu_back_kb(lang))
        return

    if action == "okc":
        # Grafik qaysi masshtabda chizilishini so'raymiz. Tanlangan timeframe
        # signalga saqlanadi va YOPILGANDAGI natija grafigi ham aynan shunda
        # chiziladi — signal qaysi masshtabda rejalashtirilgan bo'lsa, natija
        # ham shunda ko'rinsin.
        item["want_bot_chart"] = True
        await q.edit_message_reply_markup(reply_markup=tf_kb(token))
        return

    if action == "bk":
        await q.edit_message_reply_markup(
            reply_markup=preview_kb(token, item["file_id"], lang))
        return

    if action == "pic":
        # Rasm allaqachon biriktirilgan bo'lsa qayta so'ramaymiz — LEKIN
        # taym freym baribir so'raladi: signal YOPILGANDA natija grafigi
        # (chart.signal_chart()) doim BOT tomonidan avtomatik chiziladi,
        # foydalanuvchi ochilishda o'z rasmini tanlagan bo'lsa ham. Bu
        # taym freym so'ralmasa `chart_tf` NULL qolib, yopilish grafigi
        # standart 15m'da chiqib, tez/keskin savdolarda (masalan portlash-
        # qulash) chalkash ko'rinishi mumkin edi (foydalanuvchi ARIAUSDT
        # misolida ko'rsatdi).
        if item["file_id"]:
            item["want_bot_chart"] = False
            await _edit(q, i18n.t("prev.ask_tf", lang), reply_markup=tf_kb(token))
        else:
            AWAITING_SIGNAL_PHOTO[q.from_user.id] = token
            await _clear_kb(q)
            await q.message.reply_text(i18n.t("prev.send_photo", lang))
        return

    if action == "nopic":
        # "pic" (yuqorida) bilan bir xil sabab — yopilish grafigi baribir
        # avtomatik chiziladi, shuning uchun taym freym baribir kerak.
        item["gen"] = None
        item["want_bot_chart"] = False
        await _edit(q, i18n.t("prev.ask_tf", lang), reply_markup=tf_kb(token))
        return

    if action == "tf":
        item["chart_tf"] = chart_tf
        await _clear_kb(q)
        # `want_bot_chart` — faqat "📈 Bot grafikni aniqlasin" yo'lida True:
        # o'sha holatda OCHILISH posti uchun ham bot grafigi chiziladi.
        # "pic"/"nopic"/rasm-yuklash yo'llarida foydalanuvchi ochilishda
        # o'z rasmini yoki rasmsiz variantni tanlagan — bu yerda faqat
        # `chart_tf` saqlanadi (YOPILGANDAGI natija grafigi uchun kerak,
        # u har doim avtomatik chiziladi), OCHILISH posti uchun qayta
        # bot grafigi CHIZILMAYDI.
        if item.get("want_bot_chart"):
            note = await q.message.reply_text(i18n.t("prev.drawing", lang, tf=chart_tf))
            ws_row = await db.get_workspace(item["workspace_id"])
            try:
                buf = await chart.setup_chart(item["draft"], ws_row["name"] if ws_row else "",
                                               ctx.bot.username, tf=chart_tf)
            except Exception:
                log.warning("Signal grafigi yasalmadi", exc_info=True)
                buf = None
            item["gen"] = buf.getvalue() if buf else None
            try:
                await note.delete()
            except Exception:
                pass
            if not item["gen"]:
                await q.message.reply_text(i18n.t("prev.draw_failed", lang))
        await send_final_preview(q.message, ctx, token)
        return

    if action == "ed":
        AWAITING_EDIT[q.from_user.id] = token
        await _edit(q, i18n.t("prev.ask_edit", lang), parse_mode=ParseMode.HTML)
        # Eski ko'rikning tugmalari olib tashlanadi: tahrirdan keyin YANGI
        # ko'rik yuboriladi, eskisidan "Tasdiqlash" bosilsa foydalanuvchi
        # ekranda ko'rib turgan narsa bilan yuboriladigan signal mos
        # kelmasligi mumkin edi.
        await _clear_kb(q)
        return

    # --- tasdiqlash --- (bazaga YOZISHDAN oldingi SO'NGGI, eng
    # ishonchli tekshiruv — a'zo ruxsatini sehrgar boshida ko'rgan
    # bo'lsa ham, shu oraliqda EGASI o'chirib qo'ygan yoki A'ZO
    # guruhdan chiqib ketgan bo'lishi mumkin.)
    ws = await db.get_workspace(item["workspace_id"])
    if not ws or not await can_submit_signal(ctx.bot, q.from_user.id, ws):
        await _edit(q, i18n.t("man.no_right", lang))
        return

    d = item["draft"]
    entry_mode = d.get("entry_mode", "limit")

    if entry_mode == "market":
        # Entry sehrgarda ANCHA OLDIN (yo'nalish tanlangandan keyin) yoki
        # matn kiritilganda ushlangan bo'lishi mumkin — keyin TP/SL
        # kiritish, ko'rib chiqish, tasdiqlash bosqichlari VAQT OLADI. Shu
        # oraliqda (ayniqsa uchuvchan kichik tangalarda) haqiqiy narx
        # sezilarli o'zgarib ketishi mumkin — natijada TP "hali limitga
        # kelmasdan" darrov "tegib qolgandek" ko'rinardi, aslida saqlangan
        # entry ESKIRGAN edi. Shu sabab TASDIQLASH lahzasida (signal DB'ga
        # yozilishidan OLDIN) narx QAYTA, eng so'nggi (keshsiz) holda
        # olinadi — kechikish endi faqat tarmoq javobi bilan chegaralanadi.
        fresh_price = await safe_last_price(d.get("market", "crypto"), d["symbol"], fresh=True)
        if fresh_price:
            refreshed = dict(d, entry=fresh_price)
            err = parsing.validate(refreshed, lang)
            if err:
                # Narx shu qadar siljiganki, avval tanlangan TP/SL endi
                # mantiqsiz (masalan TP allaqachon o'tib ketgan) — signalni
                # SHUNDAY yaratish o'rniga (darrov "yopilgan" holatda
                # tug'iladi) to'xtatib, foydalanuvchiga aniq xabar beramiz.
                await _edit(
                    q, i18n.t("prev.price_moved", lang,
                              p=fmt_price(fresh_price), err=err),
                    parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
                return
            d = refreshed
            item["draft"] = d
        # Narx olinmasa (tarmoq xatosi) — xavfsiz DAVOM ETAMIZ, eski (ko'rib
        # chiqilgan) narx bilan — signal umuman yaratilmay qolishidan yaxshi.

    # Guruhga yuboriladigan rasm — foydalanuvchi KO'RGANINING AYNI o'zi.
    # send_final_preview() uni Telegram'ga yuklab, file_id'ni saqlab qo'ygan.
    post_file_id = item.get("ready_file_id") or item.get("file_id")
    sig_id = await publish_signal(ctx, ws, d, q.from_user.id, q.from_user.username,
                                  q.from_user.first_name, post_file_id=post_file_id,
                                  chart_tf=item.get("chart_tf"))
    PENDING.pop(token, None)
    await _clear_kb(q)
    await q.message.reply_text(
        i18n.t("sig.accepted", lang, sid=sig_id),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))

    # 221: darhol (market) kirishda alohida "pozitsiya ochildi" xabari
    # YUBORILMAYDI — signal postining o'zida "darhol kirilgan" deb turibdi,
    # ikkinchi xabar takror edi (foydalanuvchi so'rovi). Limit signallarda
    # ochilish xabari avvalgidek kuzatuvdan (poll_job, OPEN hodisasi) keladi.

    # Summa FAQAT egasidan so'raladi: depozit egasiniki. Signalni guruh
    # a'zosi bergan bo'lsa (179), unga depozit, band va bo'sh summa
    # ko'rsatilmaydi va u egasining pulidan ulush ajrata olmaydi.
    # Turnir (185): shaxsiy jurnalda faol turnir qatnashchisi — avval turnir
    # summasi so'raladi, shaxsiy depozit hajmi esa undan KEYIN (ikkita
    # matnli so'rov bir vaqtda turmasin — raqam qaysi biriga ekani noaniq).
    ws = wsx(ws, d)     # 226: futures — futures depozitidan hajm
    if ws["type"] == "personal":
        sig_row = await db.get_signal(sig_id)
        if sig_row and await tournament.register_signal(sig_row):
            if ws["deposit"] is not None and can_manage(q.from_user.id, ws):
                DEFER_PERSONAL_ALLOC[q.from_user.id] = sig_id
            await ask_tourney_amount(q.message, sig_row, q.from_user.id,
                                     await user_lang(q.from_user.id))
            return

    if ws["deposit"] is not None and can_manage(q.from_user.id, ws):
        await ask_personal_alloc(q.message, ws, sig_id, d, q.from_user.id)


def _open_on_cex_kb(sig_id: int, d: dict, lang):
    """353: guruh postida "🏦 Birjamda ochish" — Mini App to'g'ridan-to'g'ri (startapp=sg_<id>):
    o'quvchi signalni o'z birjasi (Binance) yoki Dip Funded hisobida bir bosishda ochadi.
    Main Mini App yoqilmagan bo'lsa yoki kripto bo'lmasa — tugmasiz. Post keyin tahrirlanmaydi."""
    if not BOT_USERNAME:
        return None
    if not MAIN_APP or d.get("market", "crypto") not in ("crypto", "futures"):
        # 594: tugmasiz qolardi — endi botni ishga tushirish tugmasi (bosgan odam broadcast ro'yxatiga kiradi)
        return InlineKeyboardMarkup([[InlineKeyboardButton(
            i18n.t("sig.open_bot", lang), url=f"https://t.me/{BOT_USERNAME}?start=grp")]])
    return InlineKeyboardMarkup([[InlineKeyboardButton(
        i18n.t("sig.open_cex", lang), url=f"https://t.me/{BOT_USERNAME}?startapp=sg_{sig_id}",
        api_kwargs={"style": "success"}),
        # 363: shu signal uchun bot chatida tezkor savdo widjeti
        InlineKeyboardButton(i18n.t("sig.chat_trade", lang), url=f"https://t.me/{BOT_USERNAME}?start=tw_{sig_id}")]])


def _msg_photo_id(m) -> str | None:
    """489: yuborilgan xabardagi eng katta rasmning file_id'si — oddiy photo yoki rich xabar
    (rich javobidagi media PTB'da `api_kwargs` ichida qoladi, shuning uchun rekursiv qidiriladi)."""
    try:
        if getattr(m, "photo", None):
            return m.photo[-1].file_id
        best = [0, None]

        def walk(x):
            if isinstance(x, dict):
                if x.get("file_id") and x.get("width"):
                    sz = int(x.get("width") or 0) * int(x.get("height") or 0)
                    if sz >= best[0]:
                        best[0], best[1] = sz, x["file_id"]
                for v in x.values():
                    walk(v)
            elif isinstance(x, (list, tuple)):
                for v in x:
                    walk(v)
        walk(getattr(m, "api_kwargs", None) or {})
        return best[1]
    except Exception:
        return None


async def post_group_signal(bot, ws, sig_id: int, d: dict, uid: int, username, first_name,
                            post_file_id: str | None = None, photo=None) -> int | None:
    """383: signal kartasini guruh/kanalga yuboradi (rich yoki oddiy) va group_msg_id'ni saqlaydi —
    `publish_signal` va `/repost` uchun bitta joy. Qaytaradi: xabar id yoki None."""
    group_msg_id = None
    body = draft_text(d, sig_id, ws_lang(ws)) + author_line(
        ws, uid, username, first_name, ws_lang(ws))
    body = pub(ws, body)
    rich = await rich_send(bot, ws["group_chat_id"], body, await promo_button(bot, ws),
                           post_file_id or photo, thread_id=ws["group_topic_id"],
                           reply_markup=_open_on_cex_kb(sig_id, d, ws_lang(ws))) if RICH_POSTS else None
    body += await promo_line(bot, ws, body, 1024 if (post_file_id or photo) else 4096)
    try:
        kb = _open_on_cex_kb(sig_id, d, ws_lang(ws))
        if rich is not None:                      # 372: rich xabar ketdi
            sent = rich
        elif post_file_id or photo:
            sent = await bot.send_photo(
                ws["group_chat_id"], post_file_id or InputFile(photo, "signal.png"), caption=body,
                parse_mode=ParseMode.HTML, message_thread_id=ws["group_topic_id"], reply_markup=kb)
        else:
            sent = await bot.send_message(
                ws["group_chat_id"], body, parse_mode=ParseMode.HTML,
                message_thread_id=ws["group_topic_id"],
                disable_web_page_preview=True, reply_markup=kb)
        group_msg_id = sent.message_id
        await db.set_group_msg(sig_id, group_msg_id)
        if photo is not None and not post_file_id:   # 489: grafik bytes'da keldi — file_id'ni saqlaymiz
            fid = _msg_photo_id(sent)
            if fid:
                await db.set_chart_file(sig_id, fid)
            else:
                # 552: rich xabar javobida file_id yo'q — baytlarni saqlaymiz (kanalga nusxa / repost rasm bilan ketsin)
                try:
                    raw = photo if isinstance(photo, (bytes, bytearray)) else (photo.getvalue() if hasattr(photo, "getvalue") else None)
                    if raw:
                        await db.chart_png_put(sig_id, raw)
                except Exception:
                    log.warning("Signal #%s: grafik baytlari saqlanmadi", sig_id, exc_info=True)
        _promo_emoji_seen(sent, ws)
    except Exception:
        log.exception("Guruhga yuborib bo'lmadi")
    if widgets.GROUPS and group_msg_id:          # 364-2/365: jonli signal kartasi (o'zi tekshiradi)
        try:
            await widgets.send_group_sig(bot, ws, await db.get_signal(sig_id), ws_lang(ws))
        except Exception:
            log.warning("Guruh widjeti xato", exc_info=True)
    return group_msg_id


async def publish_signal(ctx, ws, d: dict, uid: int, username: str | None,
                         first_name: str | None, post_file_id: str | None = None,
                         chart_tf: str | None = None, photo: bytes | None = None) -> int:
    """258: signalni bazaga yozadi va guruhga (yoki shaxsiy jurnalga) post
    qiladi — bot sehrgari va Mini App uchun BITTA joy. Qaytaradi: sig_id."""
    entry_mode = d.get("entry_mode", "limit")
    sig_id = await db.create_signal(ws["id"], {
        "symbol": d["symbol"], "side": d["side"], "entry": d["entry"],
        "sl": d["sl"], "tps": d["tps"], "chart_file_id": post_file_id,
        "author_id": uid, "note": d.get("reasoning"),
        "market": d.get("market", "crypto"), "entry_mode": entry_mode,
        "chart_tf": chart_tf, "leverage": d.get("leverage"),
    })

    group_msg_id = None
    if ws["type"] == "group" and ws["group_chat_id"]:
        group_msg_id = await post_group_signal(ctx.bot, ws, sig_id, d, uid, username, first_name,
                                               post_file_id=post_file_id, photo=photo)

    elif ws["type"] == "personal":
        # Shaxsiy jurnalda signal kartasi AVVAL umuman yuborilmasdi — faqat
        # "qabul qilindi" tasdig'i chiqardi. Natijada keyingi xabarlar (TP,
        # stop, ±5%) javob beradigan asosiy xabar ham bo'lmasdi. Endi karta
        # egasining shaxsiy chatiga yuboriladi va uning id'si saqlanadi —
        # guruhdagi bilan bir xil tartib.
        body = draft_text(d, sig_id, ws_lang(ws))
        try:
            if post_file_id or photo:
                sent = await ctx.bot.send_photo(ws["owner_id"], post_file_id or InputFile(photo, "signal.png"),
                                                 caption=body, parse_mode=ParseMode.HTML)
            else:
                sent = await ctx.bot.send_message(ws["owner_id"], body,
                                                   parse_mode=ParseMode.HTML)
            group_msg_id = sent.message_id
            await db.set_group_msg(sig_id, group_msg_id)
            if photo is not None and not post_file_id and (fid := _msg_photo_id(sent)):
                await db.set_chart_file(sig_id, fid)   # 489
        except Exception:
            log.exception("Shaxsiy jurnalga yuborib bo'lmadi")

    return sig_id


async def ask_personal_alloc(message, ws, sig_id: int, d, uid: int) -> None:
    """Shaxsiy/guruh depozitidan hajm so'rovi (170)."""
    AWAITING_ALLOC[uid] = sig_id
    dep, busy, free = await free_deposit(ws, sig_id)
    text, kb2 = alloc_prompt(sig_id, d, dep, free, busy, await user_lang(uid))
    await message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb2)


# ─────────────── Turnir (185) ───────────────

def _tdate(dt) -> str:
    return f"{dt.astimezone(stats.TZ):%d.%m.%Y %H:%M}"


async def ask_tourney_amount(message, sig, uid: int, lang: str | None) -> None:
    """Turnir depozitidan hajm so'rovi: tayyor ulushlar (balansning 10/25/50%,
    bo'sh summadan oshmaydi) yoki qo'lda yozilgan summa."""
    tr = await tournament.trade(sig["id"])
    if not tr:
        return
    bal, _, free = await tournament.balance(tr["tournament_id"], uid)
    btns = []
    for p in (10, 25, 50):
        amt = round(min(bal * p / 100, free), 2)
        if amt > 0:
            btns.append(InlineKeyboardButton(f"{p}% → {amt:,.0f}$",
                                             callback_data=f"tr:amt:{sig['id']}:{amt:.2f}"))
    rows = [btns] if btns else []
    rows.append([InlineKeyboardButton(i18n.t("tr.btn_skip", lang),
                                      callback_data=f"tr:skip:{sig['id']}")])
    AWAITING_TALLOC[uid] = sig["id"]
    await message.reply_text(
        i18n.t("tr.amt_head", lang, sid=sig["id"], sym=html.escape(sig["symbol"]),
               bal=bal, free=free, min=tournament.AMOUNT_WINDOW // 60),
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows))


async def _after_tourney_amount(message, uid: int) -> None:
    """Turnir summasi hal bo'lgach — kechiktirilgan shaxsiy hajm so'rovi."""
    sid = DEFER_PERSONAL_ALLOC.pop(uid, None)
    if not sid:
        return
    sig = await db.get_signal(sid)
    ws = wsx(await db.get_workspace(sig["workspace_id"]), sig) if sig else None
    if not (sig and ws and ws["deposit"] is not None and sig["status"] in ("PENDING", "ACTIVE")):
        return
    d = {"symbol": sig["symbol"], "entry": float(sig["entry"]),
         "sl": float(sig["sl"]) if sig["sl"] is not None else None,
         "leverage": sig["leverage"]}
    await ask_personal_alloc(message, ws, sid, d, uid)


async def apply_tourney_amount(message, uid: int, sig_id: int, amount: float,
                               lang: str | None) -> bool:
    """Summani saqlaydi va javob beradi. Muvaffaqiyatli bo'lsa True."""
    ok, why = await tournament.set_amount(sig_id, uid, amount)
    if ok:
        AWAITING_TALLOC.pop(uid, None)
        await message.reply_text(i18n.t("tr.amt_saved", lang, sid=sig_id, amt=amount),
                                 parse_mode=ParseMode.HTML)
        await _after_tourney_amount(message, uid)
        return True
    free = 0.0
    tr = await tournament.trade(sig_id)
    if tr:
        _, _, free = await tournament.balance(tr["tournament_id"], uid)
    if why in ("tr.err_late", "tr.err_closed", "tr.err_already"):
        # Bu savdo uchun endi hech narsa qilib bo'lmaydi — kutish holati
        # yopiladi va navbatdagi (shaxsiy) so'rovga o'tiladi.
        AWAITING_TALLOC.pop(uid, None)
    await message.reply_text(i18n.t(why, lang, min=tournament.AMOUNT_WINDOW // 60, free=free))
    if why in ("tr.err_late", "tr.err_closed", "tr.err_already"):
        await _after_tourney_amount(message, uid)
    return False


async def _tourney_me_text(t, p, uid: int, lang: str | None) -> str:
    n = await tournament.player_count(t["id"])
    _, _, free = await tournament.balance(t["id"], uid)
    dep = float(t["deposit"])
    eq = float(p["equity"]) if p["equity"] is not None else dep
    return i18n.t("tr.me", lang, id=t["id"], ends=_tdate(t["ends_at"]),
                  rank=p["rank"] or "—", n=n, eq=eq, ret=(eq / dep - 1) * 100,
                  trades=p["trades"], wins=p["wins"], free=free)


async def _df_tour_text(lang: str | None) -> str:
    """215/216: Dip Funded turniri — sovrinlar va reyting (top 10)."""
    d = await dipfunded.cached_tour()
    fmt = lambda x: x.astimezone(stats.TZ).strftime("%d.%m %H:%M")
    when = (i18n.t("df.tour_live", lang, end=fmt(d["ends"])) if d["state"] == "live"
            else i18n.t("df.tour_soon", lang, start=fmt(d["starts"])))
    prizes = "\n".join(f"{m} {i18n.t('df.tour_place', lang, n=i)} — <b>${int(p):,}</b>"
                       for i, (m, p) in enumerate(zip("🥇🥈🥉", d["prizes"] or dipfunded.TOUR_PRIZES), 1))
    txt = (f"🏆 <b>{html.escape(i18n.t('df.tour_title', lang))}</b>\n<i>{html.escape(when)}</i>\n\n"
           f"{prizes}")
    if d.get("board"):
        lines = [f"{r['rank'] or '—'}. {html.escape(r['name'])} — <b>{float(r['pct']):+.2f}%</b>"
                 for r in d["board"][:10]]
        txt += (f"\n\n📊 <b>{html.escape(i18n.t('df.tour_board', lang))}</b> · {int(d['count'])}\n"
                + "\n".join(lines))
    return txt


def _df_tour_row(lang: str | None) -> list:
    return [InlineKeyboardButton("🏆 " + i18n.t("df.tour_btn", lang) + " — Dip Funded",
                                 url=dipfunded.tour_url())]


def _tourney_page_kb(lang: str | None) -> list:
    if not config.WEB_URL:
        return []
    return [[InlineKeyboardButton(i18n.t("tr.btn_page", lang), url=f"{config.WEB_URL}/t")]]


# ─────────────────────────── Dip Funded (dipfunded.com) ───────────────────────────
# Challenge hisoblarini shu botdan boshqarish (`dipfunded.py`). FAQAT shaxsiy
# chatda: hisob raqamlari va pul guruhda ko'rinmasin. Foydalanuvchi Telegram
# id'si bilan Dip Funded'da topiladi — Telegram'ini o'sha saytda ulagan
# bo'lishi shart, boshqa ulash qadami yo'q.

AWAITING_DF: dict[int, tuple] = {}   # uid -> ("w", aid) sehrgar | ("prot", aid, sym) | ("mod", aid, oid) | ("samt",)
DF_PENDING: dict[int, dict] = {}     # uid -> yangi savdo qoralamasi (sehrgar)
DF_PRICES: dict[int, dict] = {}      # uid -> oxirgi ko'rilgan narxlar (sehrgar tekshiruvlari uchun)
DF_STATUS = {"active": "🟢", "funded": "🏆", "passed": "✅", "failed": "⛔"}
DF_SYM = r"[A-Z0-9]{1,12}"
DF_PCT = r"(25|33|50|66|75|100)"
# Pozitsiyani tez sotish tugmalari — sozlamada tanlanadi.
DF_SELL_PRESETS = [(50, 100), (25, 50, 100), (33, 66, 100), (25, 50, 75, 100)]
DF_JOURNAL_PAGE = 8
DF_KIND = {"stop_loss": "🛑", "take_profit": "🎯", "liquidation": "⛔", "manual": "✋"}


def _df_money(v) -> str:
    return f"{float(v):,.2f}"


def _df_px(v) -> str:
    v = float(v)
    if v >= 1000:
        return f"{v:,.2f}"
    if v >= 1:
        return f"{v:,.4f}".rstrip("0").rstrip(".")
    return f"{v:.8f}".rstrip("0").rstrip(".")


def _df_time(raw: str) -> str:
    """Dip Funded vaqti UTC ('%Y-%m-%d %H:%M:%S') -> mahalliy 'dd.mm HH:MM'."""
    try:
        dt = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return str(raw or "")
    return dt.astimezone(stats.TZ).strftime("%d.%m %H:%M")


_df_status = dfapp.df_status
_df_name = dfapp.df_name
DF_LIVE = dfapp.DF_LIVE
_DF_TOUR = dfapp._DF_TOUR
_df_tour_acc = dfapp.df_tour_acc


# ── Sozlamalar (bot_settings jadvalida, kalit "dfset:<uid>") ──

async def df_settings(uid: int) -> dict:
    try:
        raw = await db.get_setting(f"dfset:{uid}")
        data = json.loads(raw) if raw else {}
    except Exception:
        log.warning("Dip Funded sozlamasi o'qilmadi (%s)", uid, exc_info=True)
        data = {}
    sell = data.get("sell", 0)
    return {"main": data.get("main"), "amount": data.get("amount"),
            "sell": sell if isinstance(sell, int) and 0 <= sell < len(DF_SELL_PRESETS) else 0,
            "ctheme": data.get("ctheme") if data.get("ctheme") in DF_THEMES else "classic",
            "cfmt": data.get("cfmt") if data.get("cfmt") in DF_FMTS else "post"}


async def df_save_settings(uid: int, **changes) -> dict:
    cur = await df_settings(uid)
    cur.update(changes)
    await db.set_setting(f"dfset:{uid}", json.dumps(cur))
    return cur


def df_not_linked_view(code: str, lang: str):
    if code == "profile":
        text = i18n.t("df.profile", lang)
        url = dipfunded.site_url("/account/")
    else:
        text = i18n.t("df.not_linked", lang)
        url = dipfunded.site_url("/account/telegram/link")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("df.btn_link", lang), url=url)],
        [InlineKeyboardButton(i18n.t("df.btn_check", lang), callback_data="df:l")],
        back_row(lang)])
    return text, kb


def df_accounts_view(data: dict, lang: str, main: int | None = None):
    accs = data.get("accounts") or []
    blocks = [i18n.t("df.title", lang)]
    rows = []
    if not accs:
        blocks.append(i18n.t("df.no_accounts", lang))
    for a in accs:
        star = " ⭐" if a["id"] == main else ""
        line = f"{DF_STATUS.get(a['status'], '•')} <b>{html.escape(_df_name(a))}</b> · #{a['id']}{star}"
        line += "\n   " + _df_status(a, lang)
        if "equity" in a:
            line += "\n   " + i18n.t("df.equity_short", lang, eq=_df_money(a["equity"]),
                                     pct=f"{a.get('pnl_pct', 0):+.2f}")
        blocks.append(line)
        rows.append([InlineKeyboardButton(f"#{a['id']} · {_df_name(a)}{star}",
                                          callback_data=f"df:a:{a['id']}")])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_settings", lang), callback_data="df:set"),
                 InlineKeyboardButton(i18n.t("df.btn_site", lang),
                                      url=dipfunded.site_url("/account/"))])
    rows.append(back_row(lang))
    return "\n\n".join(blocks), InlineKeyboardMarkup(rows)


def df_account_view(data: dict, lang: str, notice: str | None = None, sell: int = 0):
    acc, st = data["account"], data["state"]
    aid = acc["id"]
    lines = []
    if notice:
        lines += [f"✅ {html.escape(notice)}", ""]
    lines.append(f"{DF_STATUS.get(acc['status'], '•')} <b>{html.escape(_df_name(acc))}</b> · #{aid}")
    lines.append(_df_status(acc, lang))
    lines.append("")
    lines.append(i18n.t("df.equity", lang, eq=_df_money(st["equity"]), pnl=f"{st['pnl']:+,.2f}"))
    lines.append(i18n.t("df.balance", lang, bal=_df_money(st["balance"]),
                        free=_df_money(st["available"])))
    if acc["tradable"]:
        lines.append(i18n.t("df.daily", lang, left=_df_money(st["daily"]["left"]),
                            used=f"{st['daily']['used_pct']:.0f}"))
        lines.append(i18n.t("df.maxdd", lang, left=_df_money(st["max"]["left"]),
                            used=f"{st['max']['used_pct']:.0f}"))
        if st["target"].get("progress") is not None:
            lines.append(i18n.t("df.target", lang, amt=_df_money(st["target"]["amount"]),
                                pct=f"{st['target']['progress']:.0f}"))
        lines.append(i18n.t("df.days", lang, done=st["days"]["done"], min=st["days"]["min"]))
    rows = []
    positions, orders = st.get("positions") or [], st.get("orders") or []
    lines.append("")
    lines.append(i18n.t("df.positions", lang, n=len(positions)))
    if not positions:
        lines.append(i18n.t("df.none", lang))
    pcts = DF_SELL_PRESETS[sell if 0 <= sell < len(DF_SELL_PRESETS) else 0]
    for p in positions:
        sym = p["symbol"]
        mark = "📈" if p["upnl"] >= 0 else "📉"
        prot = []
        if p.get("sl") is not None:
            prot.append(f"SL {_df_px(p['sl'])}")
        if p.get("tp") is not None:
            prot.append(f"TP {_df_px(p['tp'])}")
        lines.append(f"<b>{html.escape(sym)}</b> · ${_df_money(p['value'])} · "
                     f"{_df_px(p['avg_price'])} → {_df_px(p['price'])}")
        lines.append(f"   {mark} {p['upnl']:+,.2f}$ ({p['upnl_pct']:+.2f}%)"
                     + (" · " + " · ".join(prot) if prot else ""))
        if acc["tradable"]:
            btns = [InlineKeyboardButton(f"{'🔒' if pc == 100 else '✂️'} {sym} {pc}%",
                                         callback_data=f"df:s:{aid}:{sym}:{pc}") for pc in pcts]
            rows.append(btns)
            rows.append([InlineKeyboardButton(i18n.t("df.btn_prot", lang, sym=sym),
                                              callback_data=f"df:p:{aid}:{sym}")])
    if orders:
        lines.append("")
        lines.append(i18n.t("df.orders", lang, n=len(orders)))
    for o in orders:
        prot = []
        if o.get("sl") is not None:
            prot.append(f"SL {_df_px(o['sl'])}")
        if o.get("tp") is not None:
            prot.append(f"TP {_df_px(o['tp'])}")
        lines.append(f"#{o['id']} <b>{html.escape(o['symbol'])}</b> ≤ {_df_px(o['limit'])} · "
                     f"${_df_money(o['amount'])}" + (" · " + " · ".join(prot) if prot else ""))
        rows.append([
            InlineKeyboardButton(i18n.t("df.btn_edit_order", lang, id=o["id"]),
                                 callback_data=f"df:m:{aid}:{o['id']}"),
            InlineKeyboardButton(i18n.t("df.btn_cancel_order", lang, id=o["id"], sym=o["symbol"]),
                                 callback_data=f"df:x:{aid}:{o['id']}")])
    if acc["tradable"]:
        rows.append([InlineKeyboardButton(i18n.t("df.btn_new_trade", lang), callback_data=f"df:b:{aid}")])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_stats", lang), callback_data=f"df:st:{aid}"),
                 InlineKeyboardButton(i18n.t("df.btn_journal", lang), callback_data=f"df:j:{aid}:0")])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_refresh", lang), callback_data=f"df:a:{aid}"),
                 InlineKeyboardButton(i18n.t("df.btn_terminal", lang),
                                      url=dipfunded.site_url(f"/account/trade/{aid}"))])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_accounts", lang), callback_data="df:l")])
    text = "\n".join(lines)
    if len(text) > 3900:
        text = text[:3900] + "\n…"
    return text, InlineKeyboardMarkup(rows)


def _df_back_kb(lang: str, aid: int | None) -> InlineKeyboardMarkup:
    cb = f"df:a:{aid}" if aid else "df:l"
    return InlineKeyboardMarkup([[InlineKeyboardButton(i18n.t("menu.back", lang), callback_data=cb)]])


def df_error_view(exc: Exception, lang: str, aid: int | None):
    if isinstance(exc, dipfunded.NotLinked):
        return df_not_linked_view(exc.code, lang)
    if isinstance(exc, dipfunded.ApiError):
        text = "⚠️ " + html.escape(exc.text or i18n.t("df.err_generic", lang))
        return text, _df_back_kb(lang, aid)
    log.warning("Dip Funded javob bermadi: %s", exc)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("df.btn_retry", lang),
                              callback_data=f"df:a:{aid}" if aid else "df:l")],
        back_row(lang)])
    return i18n.t("df.unavailable", lang), kb


# ── Statistika, jurnal, karta ──

def df_stats_view(data: dict, lang: str):
    acc, sm = data["account"], data["summary"]
    aid = acc["id"]
    lines = [i18n.t("df.st_title", lang, name=html.escape(_df_name(acc)), id=aid), ""]
    if not sm["trades"]:
        lines.append(i18n.t("df.st_empty", lang))
    else:
        lines.append(i18n.t("df.st_trades", lang, n=sm["trades"], w=sm["wins"], l=sm["losses"],
                            wr=f"{sm['winrate']:.1f}"))
        lines.append(i18n.t("df.st_pnl", lang, pnl=f"{sm['pnl']:+,.2f}", pct=f"{sm['pnl_pct']:+.2f}"))
        lines.append(i18n.t("df.st_avg", lang, w=f"{sm['avg_win']:+,.2f}", l=f"{sm['avg_loss']:+,.2f}"))
        pf = sm.get("profit_factor")
        lines.append(i18n.t("df.st_pf", lang, pf=f"{pf:.2f}" if pf is not None else "∞"))
        for key, t in (("df.st_best", sm.get("best")), ("df.st_worst", sm.get("worst"))):
            if t:
                lines.append(i18n.t(key, lang, sym=html.escape(t["symbol"]), pnl=f"{t['pnl']:+,.2f}",
                                    pct=f"{t['pnl_pct']:+.2f}"))
        lines.append(i18n.t("df.st_fees", lang, v=_df_money(sm["fees"])))
        if data.get("by_symbol"):
            lines += ["", i18n.t("df.st_pairs", lang)]
            for b in data["by_symbol"][:8]:
                wr = b["wins"] / b["n"] * 100 if b["n"] else 0
                lines.append(f"• <b>{html.escape(b['symbol'])}</b> — {b['n']} · {wr:.0f}% · {b['pnl']:+,.2f}$")
    rows = []
    if sm["trades"]:
        rows.append([InlineKeyboardButton(i18n.t("df.btn_equity", lang), callback_data=f"df:eq:{aid}"),
                     InlineKeyboardButton(i18n.t("df.btn_journal", lang), callback_data=f"df:j:{aid}:0")])
    rows.append([InlineKeyboardButton(i18n.t("menu.back", lang), callback_data=f"df:a:{aid}")])
    return "\n".join(lines), InlineKeyboardMarkup(rows)


def df_journal_view(data: dict, lang: str, offset: int):
    acc = data["account"]
    aid = acc["id"]
    total = data.get("total", 0)
    lines = [i18n.t("df.j_title", lang, name=html.escape(_df_name(acc)), id=aid), ""]
    rows, cards = [], []
    if not data["trades"]:
        lines.append(i18n.t("df.st_empty", lang))
    for t in data["trades"]:
        mark = "✅" if t["pnl"] > 0 else "❌"
        lines.append(f"{mark} <b>{html.escape(t['symbol'])}</b> {DF_KIND.get(t['kind'], '')} · "
                     f"{_df_px(t['entry'])} → {_df_px(t['exit'])}")
        lines.append(f"   {t['pnl']:+,.2f}$ ({t['pnl_pct']:+.2f}%) · {_df_time(t['time'])} · #{t['id']}")
        cards.append(InlineKeyboardButton(f"🖼 #{t['id']}", callback_data=f"df:c:{aid}:{t['id']}"))
    for i in range(0, len(cards), 4):
        rows.append(cards[i:i + 4])
    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton("◀️", callback_data=f"df:j:{aid}:{max(0, offset - DF_JOURNAL_PAGE)}"))
    if offset + DF_JOURNAL_PAGE < total:
        nav.append(InlineKeyboardButton("▶️", callback_data=f"df:j:{aid}:{offset + DF_JOURNAL_PAGE}"))
    if nav:
        rows.append(nav)
    if total:
        lines += ["", i18n.t("df.j_hint", lang, a=offset + 1, b=min(offset + DF_JOURNAL_PAGE, total), n=total)]
    rows.append([InlineKeyboardButton(i18n.t("menu.back", lang), callback_data=f"df:a:{aid}")])
    return "\n".join(lines), InlineKeyboardMarkup(rows)


def df_equity_png(data: dict, lang: str) -> io.BytesIO | None:
    """Balans egri chizig'i (yuqorida) va har bir savdo natijasi (pastda) —
    `stats.equity_chart` bilan bir xil uslub: ikki panel, twinx YO'Q."""
    curve = data.get("curve") or []
    if not curve:
        return None
    from lazymp import plt  # Agg + parse_math=False — boshqa grafiklar bilan bir xil sozlama
    start = float(data["starting"])
    bal = [start] + [float(c[1]) for c in curve]
    deltas = [bal[i + 1] - bal[i] for i in range(len(curve))]
    xs = list(range(len(bal)))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 1.3]}, facecolor=stats.BG)
    for ax in (ax1, ax2):
        ax.set_facecolor(stats.BG)
        ax.grid(color=stats.GRID, linewidth=0.6)
        ax.tick_params(colors=stats.TXT, labelsize=9)
        for sp in ax.spines.values():
            sp.set_color(stats.GRID)
    color = stats.GREEN if bal[-1] >= start else stats.RED
    ax1.plot(xs, bal, color=color, linewidth=2)
    ax1.fill_between(xs, start, bal, color=color, alpha=0.12)
    ax1.axhline(start, color=stats.TXT, linestyle="--", linewidth=0.8)
    ax2.bar(range(1, len(bal)), deltas, width=0.6 if len(deltas) > 3 else 0.3,
            color=[stats.GREEN if d >= 0 else stats.RED for d in deltas])
    from matplotlib.ticker import MaxNLocator
    ax2.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax2.axhline(0, color=stats.TXT, linewidth=0.6)
    ax2.set_xlabel(i18n.t("df.eq_x", lang), color=stats.TXT)
    acc = data["account"]
    pct = (bal[-1] - start) / start * 100 if start else 0
    fig.suptitle(f"Dip Funded · {_df_name(acc)} · #{acc['id']}", color="#E6E8EB", fontsize=13)
    fig.text(0.5, 0.905, i18n.t("df.eq_sub", lang, bal=_df_money(bal[-1]), pct=f"{pct:+.2f}"),
             ha="center", color=stats.TXT, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, facecolor=stats.BG)
    plt.close(fig)
    buf.seek(0)
    return buf


DF_THEMES = ("classic", "sherdor", "emerald", "moon", "blueeye")
DF_FMTS = ("post", "story")


def df_card_kb(lang: str, aid: int, tid: int, theme: str, fmt: str) -> InlineKeyboardMarkup:
    """Karta ostida — saytdagi kabi mavzu va format tanlash."""
    names = {"classic": "Classic", "sherdor": "Sherdor", "emerald": "Emerald",
             "moon": "Moon", "blueeye": "Blue Eye"}
    btns = [InlineKeyboardButton(("✅ " if th == theme else "") + names[th],
                                 callback_data=f"df:ct:{aid}:{tid}:{th}:{fmt}") for th in DF_THEMES]
    return InlineKeyboardMarkup([
        btns[:3], btns[3:],
        [InlineKeyboardButton(("✅ " if f == fmt else "") + i18n.t(f"df.fmt_{f}", lang),
                              callback_data=f"df:ct:{aid}:{tid}:{theme}:{f}") for f in DF_FMTS],
        [InlineKeyboardButton(i18n.t("df.btn_journal", lang), callback_data=f"df:j:{aid}:0")],
    ])


# ── Yangi savdo sehrgari: juftlik → turi → (limit narxi) → summa → SL → TP → tasdiq ──

def _df_wiz_kb(lang: str, aid: int, extra: list | None = None, skip: bool = False):
    rows = list(extra or [])
    if skip:
        rows.append([InlineKeyboardButton(i18n.t("df.btn_skip", lang), callback_data=f"df:wk:{aid}")])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_cancel_wiz", lang), callback_data=f"df:a:{aid}")])
    return InlineKeyboardMarkup(rows)


def _df_entry(d: dict) -> float | None:
    return d.get("limit") or d.get("price")


async def df_wiz_step(uid: int, lang: str):
    """Qoralamaning joriy qadami uchun (matn, tugmalar)."""
    d = DF_PENDING[uid]
    aid, step = d["acc"], d["step"]
    if step == "sym":
        prices = DF_PRICES.get(uid) or {}
        syms = list(prices)[:12]
        btns = [InlineKeyboardButton(s, callback_data=f"df:wy:{aid}:{s}") for s in syms]
        extra = [btns[i:i + 4] for i in range(0, len(btns), 4)]
        AWAITING_DF[uid] = ("w", aid)
        return i18n.t("df.w_sym", lang), _df_wiz_kb(lang, aid, extra)
    head = i18n.t("df.w_head", lang, sym=html.escape(d["symbol"]), px=_df_px(d["price"]))
    if step == "type":
        AWAITING_DF.pop(uid, None)
        extra = [[InlineKeyboardButton(i18n.t("df.btn_market", lang), callback_data=f"df:wt:{aid}:m"),
                  InlineKeyboardButton(i18n.t("df.btn_limit", lang), callback_data=f"df:wt:{aid}:l")]]
        return head + "\n\n" + i18n.t("df.w_type", lang), _df_wiz_kb(lang, aid, extra)
    AWAITING_DF[uid] = ("w", aid)
    if step == "limit":
        return head + "\n\n" + i18n.t("df.w_limit", lang, px=_df_px(d["price"])), _df_wiz_kb(lang, aid)
    if step == "amt":
        free = d.get("free") or 0
        s = await df_settings(uid)
        opts = []
        if s.get("amount"):
            opts.append(float(s["amount"]))
        for frac in (0.1, 0.25, 0.5):
            v = int(free * frac)
            if v >= 10 and v not in opts:
                opts.append(v)
        btns = [InlineKeyboardButton(f"${v:,.0f}", callback_data=f"df:wa:{aid}:{int(v)}")
                for v in opts if v <= free]
        extra = [btns] if btns else []
        return (head + "\n\n" + i18n.t("df.w_amt", lang, free=_df_money(free)),
                _df_wiz_kb(lang, aid, extra))
    entry = _df_entry(d)
    if step == "sl":
        return (head + "\n\n" + i18n.t("df.w_sl", lang, entry=_df_px(entry)),
                _df_wiz_kb(lang, aid, skip=True))
    if step == "tp":
        return (head + "\n\n" + i18n.t("df.w_tp", lang, entry=_df_px(entry)),
                _df_wiz_kb(lang, aid, skip=True))
    AWAITING_DF.pop(uid, None)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("df.btn_confirm", lang), callback_data=f"df:B:{aid}")],
        [InlineKeyboardButton(i18n.t("df.btn_edit", lang), callback_data=f"df:b:{aid}"),
         InlineKeyboardButton(i18n.t("df.btn_cancel_wiz", lang), callback_data=f"df:a:{aid}")]])
    return df_buy_summary(d, lang), kb


def _df_next(d: dict) -> None:
    order = ["sym", "type", "limit", "amt", "sl", "tp", "confirm"]
    i = order.index(d["step"]) + 1
    if order[i] == "limit" and d.get("type") != "l":
        i += 1
    d["step"] = order[i]


def df_wiz_apply(uid: int, text: str, lang: str) -> str | None:
    """Matnli qadam. Xato bo'lsa — xato matni (qadam o'zgarmaydi)."""
    d = DF_PENDING[uid]
    step = d["step"]
    prices = DF_PRICES.get(uid) or {}
    if step == "sym":
        # Tajribali odam bitta qatorda yozsa ("BTC 500 limit 58000 sl -3%") — darhol xulosaga.
        sym = dipfunded.symbol(text.split()[0]) if text.split() else None
        if not sym or sym not in prices:
            return i18n.t("df.w_bad_sym", lang)
        d.update(symbol=sym, price=prices[sym])
        if len(text.split()) > 1:
            full = _df_parse_line(text, prices[sym])
            if full is None:
                return i18n.t("df.buy_bad", lang)
            d.update(full, type="l" if full.get("limit") else "m", step="confirm")
            err = _df_check(d, lang)
            if err:
                d["step"] = "sym"
                return err
            return None
        d["step"] = "type"
        return None
    if step == "limit":
        v = dipfunded.level(text, "limit")
        if v is None:
            return i18n.t("df.w_bad_num", lang)
        if v >= d["price"]:
            return i18n.t("df.w_limit_high", lang, px=_df_px(d["price"]))
        d["limit"] = v
    elif step == "amt":
        v = dipfunded.level(text.lstrip("$"), "amt")
        if v is None:
            return i18n.t("df.w_bad_num", lang)
        if v < 10:
            return i18n.t("df.w_min", lang)
        if d.get("free") is not None and v > d["free"]:
            return i18n.t("df.w_over", lang, free=_df_money(d["free"]))
        d["amount"] = v
    elif step in ("sl", "tp"):
        entry = _df_entry(d)
        v = dipfunded.level(text, step, entry)
        if v is None:
            return i18n.t("df.w_bad_num", lang)
        if step == "sl" and v >= entry:
            return i18n.t("df.w_sl_high", lang, entry=_df_px(entry))
        if step == "tp" and v <= entry:
            return i18n.t("df.w_tp_low", lang, entry=_df_px(entry))
        d[step] = v
    else:
        return None
    _df_next(d)
    return None


def _df_parse_line(text: str, price: float) -> dict | None:
    """"BTC 500 limit 58000 sl -3% tp 5%" — foizlar kirish narxiga nisbatan."""
    tokens = text.split()
    if len(tokens) < 2:
        return None
    amount = dipfunded.level(tokens[1].lstrip("$"), "amt")
    if amount is None:
        return None
    rest = " ".join(tokens[2:])
    out = {"amount": amount}
    if rest:
        lv = dipfunded.parse_protect(rest, ref=price, allow_limit=True)
        if lv is None or any(v is None for v in lv.values()):
            return None
        out.update(lv)
    return out


def _df_check(d: dict, lang: str) -> str | None:
    entry = _df_entry(d)
    if d.get("limit") and d["limit"] >= d["price"]:
        return i18n.t("df.w_limit_high", lang, px=_df_px(d["price"]))
    if d["amount"] < 10:
        return i18n.t("df.w_min", lang)
    if d.get("free") is not None and d["amount"] > d["free"]:
        return i18n.t("df.w_over", lang, free=_df_money(d["free"]))
    if d.get("sl") and d["sl"] >= entry:
        return i18n.t("df.w_sl_high", lang, entry=_df_px(entry))
    if d.get("tp") and d["tp"] <= entry:
        return i18n.t("df.w_tp_low", lang, entry=_df_px(entry))
    return None


def df_buy_summary(p: dict, lang: str) -> str:
    key = "df.confirm_limit" if p.get("limit") else "df.confirm_market"
    text = i18n.t(key, lang, sym=html.escape(p["symbol"]), amt=_df_money(p["amount"]),
                  limit=_df_px(p["limit"]) if p.get("limit") else "")
    entry = _df_entry(p)
    extra = []
    if p.get("sl"):
        pct = (p["sl"] / entry - 1) * 100 if entry else 0
        extra.append(f"SL {_df_px(p['sl'])} ({pct:+.2f}%)")
    if p.get("tp"):
        pct = (p["tp"] / entry - 1) * 100 if entry else 0
        extra.append(f"TP {_df_px(p['tp'])} ({pct:+.2f}%)")
    if extra:
        text += "\n" + " · ".join(extra)
    return text


# ── Sozlamalar ekrani ──

async def df_settings_view(uid: int, lang: str, accounts: list | None):
    s = await df_settings(uid)
    main_name = "—"
    rows = []
    for a in accounts or []:
        if a["id"] == s["main"]:
            main_name = f"#{a['id']} · {_df_name(a)}"
    text = i18n.t("df.set_title", lang, main=html.escape(main_name),
                  amt=f"${float(s['amount']):,.0f}" if s.get("amount") else "—",
                  sell=" / ".join(f"{p}%" for p in DF_SELL_PRESETS[s["sell"]]))
    for a in accounts or []:
        if a["status"] in ("active", "funded"):
            mark = "⭐ " if a["id"] == s["main"] else ""
            rows.append([InlineKeyboardButton(f"{mark}#{a['id']} · {_df_name(a)}",
                                              callback_data=f"df:sm:{a['id']}")])
    if s["main"]:
        rows.append([InlineKeyboardButton(i18n.t("df.btn_main_clear", lang), callback_data="df:sm:0")])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_set_amt", lang), callback_data="df:sa")])
    rows.append([InlineKeyboardButton(
        ("✅ " if i == s["sell"] else "") + "/".join(str(p) for p in pre) + "%",
        callback_data=f"df:sp:{i}") for i, pre in enumerate(DF_SELL_PRESETS)])
    rows.append([InlineKeyboardButton(i18n.t("df.btn_accounts", lang), callback_data="df:l")])
    return text, InlineKeyboardMarkup(rows)


# ── Kirish nuqtalari ──

async def _df_open(uid: int, lang: str):
    """346: "💼 Dip Funded" va /dipfunded — eski chat menyusi o'rniga ilova (Dip Funded
    birjalar qatorida: hisob almashtirish, savdo, grafik, statistika)."""
    if config.WEB_URL:
        rows = [[InlineKeyboardButton(i18n.t("df.app_btn", lang), web_app=WebAppInfo(url=f"{config.WEB_URL}/app?df=1"),
                                      api_kwargs={"style": "success"})]]
        if datetime.now(timezone.utc) < DFNY_END:                # 730: aksiya — to'liq matn va sovg'a tugmasi
            with open(os.path.join(DFNY_DIR, f"{i18n.normalize(lang)}.txt"), encoding="utf-8") as f:
                promo = html.escape(f.read().strip(), quote=False)
            rows.insert(0, [InlineKeyboardButton(DFNY_BTN[i18n.normalize(lang)], url=DFNY_URL, api_kwargs={"style": "danger"})])
            return i18n.t("df.app_open", lang) + "\n\n" + promo, InlineKeyboardMarkup(rows)
        return i18n.t("df.app_open", lang), InlineKeyboardMarkup(rows)
    s = await df_settings(uid)
    if s["main"]:
        try:
            data = await dipfunded.account(uid, int(s["main"]))
            DF_PRICES[uid] = data.get("prices") or {}
            return df_account_view(data, lang, sell=s["sell"])
        except dipfunded.ApiError:
            await df_save_settings(uid, main=None)  # hisob endi yo'q — ro'yxatga
    return df_accounts_view(await dipfunded.accounts(uid), lang, s["main"])


async def cmd_dipfunded(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if update.effective_chat.type != "private" or not dipfunded.enabled():
        return
    AWAITING_DF.pop(uid, None)
    try:
        text, kb = await _df_open(uid, lang)
    except (dipfunded.NotLinked, dipfunded.ApiError, dipfunded.Unavailable) as e:
        text, kb = df_error_view(e, lang, None)
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb,
                                              disable_web_page_preview=True)


async def on_df(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    lang = await user_lang(uid)
    if q.message is None or q.message.chat.type != "private":
        await q.answer(i18n.t("df.private_only", lang), show_alert=True)
        return
    if not dipfunded.enabled():
        await q.answer()
        return
    await q.answer()
    parts = q.data.split(":")
    act = parts[1]
    aid = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() and act not in ("sp",) else None
    if act not in ("wy", "wt", "wa", "wk"):
        AWAITING_DF.pop(uid, None)
    try:
        s = await df_settings(uid)
        if act == "home":
            text, kb = await _df_open(uid, lang)
        elif act == "l":
            text, kb = df_accounts_view(await dipfunded.accounts(uid), lang, s["main"])
        elif act == "a":
            data = await dipfunded.account(uid, aid)
            DF_PRICES[uid] = data.get("prices") or {}
            text, kb = df_account_view(data, lang, sell=s["sell"])
        elif act == "s":
            sym, pct = parts[3], parts[4]
            text = i18n.t("df.sell_confirm", lang, sym=html.escape(sym), pct=pct)
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(i18n.t("df.btn_yes_sell", lang),
                                      callback_data=f"df:S:{aid}:{sym}:{pct}")],
                [InlineKeyboardButton(i18n.t("menu.back", lang), callback_data=f"df:a:{aid}")]])
        elif act == "S":
            sym, pct = parts[3], int(parts[4])
            data = await dipfunded.sell(uid, aid, sym, 1.0 if pct >= 100 else pct / 100)
            log.info("Dip Funded: %s #%s %s %s%% sotdi", uid, aid, sym, pct)
            text, kb = df_account_view(data, lang, data.get("message"), s["sell"])
        elif act == "x":
            data = await dipfunded.cancel(uid, aid, int(parts[3]))
            text, kb = df_account_view(data, lang, data.get("message"), s["sell"])
        elif act == "m":
            AWAITING_DF[uid] = ("mod", aid, int(parts[3]))
            text, kb = i18n.t("df.mod_prompt", lang, id=parts[3]), _df_back_kb(lang, aid)
        elif act == "p":
            sym = parts[3]
            AWAITING_DF[uid] = ("prot", aid, sym)
            text = i18n.t("df.prot_prompt", lang, sym=html.escape(sym))
            kb = _df_back_kb(lang, aid)
        elif act == "b":
            data = await dipfunded.account(uid, aid)
            DF_PRICES[uid] = data.get("prices") or {}
            DF_PENDING[uid] = {"acc": aid, "step": "sym", "free": data["state"]["available"]}
            text, kb = await df_wiz_step(uid, lang)
        elif act in ("wy", "wt", "wa", "wk"):
            d = DF_PENDING.get(uid)
            if not d or d["acc"] != aid:
                text, kb = i18n.t("df.expired", lang), _df_back_kb(lang, aid)
            else:
                err = None
                if act == "wy" and d["step"] == "sym":
                    err = df_wiz_apply(uid, parts[3], lang)
                elif act == "wt" and d["step"] == "type":
                    d["type"] = parts[3]
                    _df_next(d)
                elif act == "wa" and d["step"] == "amt":
                    err = df_wiz_apply(uid, parts[3], lang)
                elif act == "wk" and d["step"] in ("sl", "tp"):
                    d.pop(d["step"], None)
                    _df_next(d)
                text, kb = await df_wiz_step(uid, lang)
                if err:
                    text = "⚠️ " + err + "\n\n" + text
        elif act == "B":
            pend = DF_PENDING.pop(uid, None)
            if not pend or pend["acc"] != aid or pend.get("step") != "confirm":
                text, kb = i18n.t("df.expired", lang), _df_back_kb(lang, aid)
            else:
                data = await dipfunded.buy(uid, aid, pend["symbol"], pend["amount"],
                                           limit=pend.get("limit"), sl=pend.get("sl"),
                                           tp=pend.get("tp"))
                log.info("Dip Funded: %s #%s %s $%s xarid (limit=%s)", uid, aid,
                         pend["symbol"], pend["amount"], pend.get("limit"))
                text, kb = df_account_view(data, lang, data.get("message"), s["sell"])
        elif act == "st":
            text, kb = df_stats_view(await dipfunded.stats(uid, aid, limit=1), lang)
        elif act == "j":
            offset = int(parts[3])
            data = await dipfunded.stats(uid, aid, limit=DF_JOURNAL_PAGE, offset=offset)
            text, kb = df_journal_view(data, lang, offset)
        elif act == "eq":
            buf = df_equity_png(await dipfunded.stats(uid, aid, limit=1), lang)
            if buf is None:
                await q.message.reply_text(i18n.t("df.st_empty", lang))
            else:
                await q.message.reply_photo(buf, reply_markup=_df_back_kb(lang, aid))
            return
        elif act in ("c", "ct"):
            # PnL kartasi — saytdagi bilan aynan bir xil: Dip Funded serveri chizadi.
            tid = int(parts[3])
            if act == "ct":
                theme, fmt = parts[4], parts[5]
                await df_save_settings(uid, ctheme=theme, cfmt=fmt)
            else:
                theme, fmt = s["ctheme"], s["cfmt"]
            async with busy(ctx.bot, q.message.chat.id):
                png = await dipfunded.card(uid, aid, tid, theme, fmt)
            kb = df_card_kb(lang, aid, tid, theme, fmt)
            if act == "ct" and getattr(q.message, "photo", None):
                # ⚠️ XOM bayt, oldindan o'ralgan InputFile EMAS (155-band).
                await q.edit_message_media(InputMediaPhoto(png, filename="pnl.png"), reply_markup=kb)
            else:
                await q.message.reply_photo(png, filename="pnl.png", reply_markup=kb)
            return
        elif act == "set":
            try:
                accs = (await dipfunded.accounts(uid)).get("accounts")
            except dipfunded.Unavailable:
                accs = None
            text, kb = await df_settings_view(uid, lang, accs)
        elif act == "sm":
            await df_save_settings(uid, main=int(parts[2]) or None)
            text, kb = await df_settings_view(uid, lang, (await dipfunded.accounts(uid)).get("accounts"))
        elif act == "sp":
            await df_save_settings(uid, sell=int(parts[2]))
            text, kb = await df_settings_view(uid, lang, (await dipfunded.accounts(uid)).get("accounts"))
        elif act == "sa":
            AWAITING_DF[uid] = ("samt",)
            text = i18n.t("df.set_amt_prompt", lang)
            kb = InlineKeyboardMarkup([[InlineKeyboardButton(i18n.t("df.btn_amt_clear", lang),
                                                             callback_data="df:sc")],
                                       [InlineKeyboardButton(i18n.t("menu.back", lang), callback_data="df:set")]])
        elif act == "sc":
            await df_save_settings(uid, amount=None)
            text, kb = await df_settings_view(uid, lang, (await dipfunded.accounts(uid)).get("accounts"))
        else:
            return
    except (dipfunded.NotLinked, dipfunded.ApiError, dipfunded.Unavailable) as e:
        text, kb = df_error_view(e, lang, aid)
    await _edit_or_reply(q, text, kb)


async def handle_df_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> bool:
    """Dip Funded matnli qadamlari. Qayta ishlansa — True."""
    uid = update.effective_user.id
    wait = AWAITING_DF.get(uid)
    if not wait or update.effective_chat.type != "private":
        return False
    msg = update.effective_message
    text = (msg.text or "").strip()
    lang = await user_lang(uid)
    kind = wait[0]

    async def reply(t, kb):
        await msg.reply_text(t, parse_mode=ParseMode.HTML, reply_markup=kb,
                             disable_web_page_preview=True)

    if kind == "samt":
        v = dipfunded.level(text.lstrip("$"), "amt")
        if v is None or v < 10:
            await reply(i18n.t("df.w_min", lang), None)
            return True
        AWAITING_DF.pop(uid, None)
        await df_save_settings(uid, amount=v)
        try:
            accs = (await dipfunded.accounts(uid)).get("accounts")
        except (dipfunded.NotLinked, dipfunded.ApiError, dipfunded.Unavailable):
            accs = None
        await reply(*(await df_settings_view(uid, lang, accs)))
        return True

    aid = wait[1]
    if kind == "w":
        d = DF_PENDING.get(uid)
        if not d or d["acc"] != aid:
            AWAITING_DF.pop(uid, None)
            return False
        err = df_wiz_apply(uid, text, lang)
        t, kb = await df_wiz_step(uid, lang)
        await reply(("⚠️ " + err + "\n\n" + t) if err else t, kb)
        return True

    prices = DF_PRICES.get(uid) or {}
    if kind == "prot":
        sym = wait[2]
        p = dipfunded.parse_protect(text, ref=prices.get(sym))
        bad = "df.prot_bad"
    else:
        p = dipfunded.parse_protect(text, allow_limit=True)
        bad = "df.mod_bad"
    if p is None:
        await reply(i18n.t(bad, lang), _df_back_kb(lang, aid))
        return True
    AWAITING_DF.pop(uid, None)
    s = await df_settings(uid)
    try:
        if kind == "prot":
            data = await dipfunded.protect(uid, aid, wait[2], p)
        else:
            data = await dipfunded.modify(uid, aid, wait[2], p)
        t, kb = df_account_view(data, lang, data.get("message"), s["sell"])
    except (dipfunded.NotLinked, dipfunded.ApiError, dipfunded.Unavailable) as e:
        t, kb = df_error_view(e, lang, aid)
    await reply(t, kb)
    return True


async def on_tourney(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Shaxsiy jurnaldagi "🏆 Turnir" tugmasi va turnir summasi tugmalari."""
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    lang = await user_lang(uid)
    parts = q.data.split(":")
    action = parts[1]

    if action in ("amt", "skip"):
        sig_id = int(parts[2])
        if action == "skip":
            if AWAITING_TALLOC.get(uid) == sig_id:
                AWAITING_TALLOC.pop(uid, None)
            try:
                await q.edit_message_reply_markup(None)
            except Exception:
                pass
            await q.message.reply_text(i18n.t("tr.skipped", lang, sid=sig_id))
            await _after_tourney_amount(q.message, uid)
            return
        if await apply_tourney_amount(q.message, uid, sig_id, float(parts[3]), lang):
            try:
                await q.edit_message_reply_markup(None)
            except Exception:
                pass
        return

    t = await tournament.load_active()
    if not t:
        # 215: o'z turnirimiz yo'q — Dip Funded turniri va "Qatnashish".
        await _edit_or_reply(q, await _df_tour_text(lang),
                             InlineKeyboardMarkup([_df_tour_row(lang), back_row(lang)]))
        return
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if ws["type"] != "personal" or ws["owner_id"] != uid:
        await _edit_or_reply(q, i18n.t("tr.need_personal", lang), back_kb(lang),
                             html_mode=False)
        return
    if action == "join":
        await tournament.join(t["id"], uid, ws["id"])
    p = await tournament.player(t["id"], uid)
    if p is None:
        # 215: tepada Dip Funded turniri, ostida o'z turnirimiz.
        kb = [_df_tour_row(lang),
              [InlineKeyboardButton(i18n.t("tr.btn_join", lang), callback_data="tr:join")]]
        kb += _tourney_page_kb(lang)
        kb.append(back_row(lang))
        await _edit_or_reply(
            q, await _df_tour_text(lang) + "\n\n━━━━━━━━━━\n\n"
            + i18n.t("tr.rules", lang, id=t["id"], dep=float(t["deposit"]),
                     ends=_tdate(t["ends_at"]), min=tournament.AMOUNT_WINDOW // 60),
            InlineKeyboardMarkup(kb))
        return
    txt = await _tourney_me_text(t, p, uid, lang)
    if action == "join":
        txt = i18n.t("tr.joined", lang) + "\n\n" + txt
    kb = [_df_tour_row(lang)] + _tourney_page_kb(lang)
    kb.append(back_row(lang))
    await _edit_or_reply(q, txt, InlineKeyboardMarkup(kb))


async def finish_tourney(bot, tid: int) -> None:
    """Yakunlash + qatnashchilarga va adminlarga xabar."""
    res = await tournament.finish(tid, safe_last_price)
    if res is None:
        return
    t = await tournament.get(tid)
    dep = float(t["deposit"])
    for a in res:
        plang = await user_lang(a["user_id"])
        try:
            await bot.send_message(
                a["user_id"],
                i18n.t("tr.final_dm", plang, id=tid, rank=a["rank"], n=len(res),
                       eq=a["equity"], ret=(a["equity"] / dep - 1) * 100),
                parse_mode=ParseMode.HTML)
        except Exception:
            log.warning("Turnir yakuni yuborilmadi (uid=%s)", a["user_id"])
    top = await tournament.standings(tid, limit=1)
    for admin_id in config.ADMIN_IDS:
        alang = await user_lang(admin_id)
        if top:
            w = top[0]
            txt = i18n.t("adm.t_ended", alang, id=tid, who=html.escape(tournament.display_name(w)),
                         ret=(float(w["equity"]) / dep - 1) * 100)
        else:
            txt = i18n.t("adm.t_ended_empty", alang, id=tid)
        try:
            await bot.send_message(admin_id, txt, parse_mode=ParseMode.HTML)
        except Exception:
            pass


async def tournament_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Har 5 daqiqada: faol turnir reytingini jonli narxda yangilaydi,
    muddati tugagan bo'lsa yakunlaydi."""
    try:
        t = await tournament.load_active()
        if not t:
            return
        if datetime.now(timezone.utc) >= t["ends_at"]:
            await finish_tourney(ctx.bot, t["id"])
        else:
            await tournament.refresh(t["id"], safe_last_price)
    except Exception:
        log.exception("tournament_job xatosi")


async def _admin_tourney_view(lang: str | None) -> tuple[str, InlineKeyboardMarkup]:
    t = await tournament.load_active()
    back = [InlineKeyboardButton(i18n.t("adm.back", lang), callback_data="adm:home")]
    if not t:
        txt = i18n.t("adm.t_none", lang)
        last = (await tournament.past(1) or [None])[0]
        if last:
            top = await tournament.standings(last["id"], limit=1)
            if top:
                dep = float(last["deposit"])
                txt += "\n\n" + i18n.t(
                    "adm.t_last", lang, id=last["id"], n=last["n_players"],
                    who=html.escape(tournament.display_name(top[0])),
                    ret=(float(top[0]["equity"]) / dep - 1) * 100)
        return txt, InlineKeyboardMarkup([
            [InlineKeyboardButton(i18n.t("adm.t_btn_new", lang), callback_data="adm:tour:new")],
            back])
    dep = float(t["deposit"])
    rows = await tournament.standings(t["id"], limit=10)
    if rows:
        top = "\n".join(
            f"{r['rank'] or '—'}. {html.escape(tournament.display_name(r))} — "
            f"{float(r['equity'] or dep):,.2f}$ ({(float(r['equity'] or dep) / dep - 1) * 100:+.2f}%)"
            f" · {r['trades']}" for r in rows)
    else:
        top = i18n.t("adm.t_top_empty", lang)
    txt = i18n.t("adm.t_active", lang, id=t["id"], dep=dep,
                 n=await tournament.player_count(t["id"]),
                 start=_tdate(t["started_at"]), ends=_tdate(t["ends_at"]), top=top)
    return txt, InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("adm.t_btn_refresh", lang), callback_data="adm:tour"),
         InlineKeyboardButton(i18n.t("adm.t_btn_end", lang), callback_data="adm:tour:end")],
        back])


def _parse_tourney_setup(text: str) -> tuple[float, int] | None:
    nums = re.findall(r"\d+(?:[.,]\d+)?", text.replace(" 000", "000"))
    if len(nums) != 2:
        return None
    dep, days = float(nums[0].replace(",", ".")), float(nums[1].replace(",", "."))
    if not (10 <= dep <= 1_000_000) or not (1 <= days <= 365) or days != int(days):
        return None
    return dep, int(days)


async def handle_tourney_setup(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    parsed = _parse_tourney_setup(msg.text or "")
    if not parsed:
        AWAITING_TOURNEY[update.effective_user.id] = True
        await msg.reply_text(i18n.t("adm.t_bad", lang), parse_mode=ParseMode.HTML)
        return
    dep, days = parsed
    ends = datetime.now(timezone.utc) + timedelta(days=days)
    await msg.reply_text(
        i18n.t("adm.t_confirm", lang, dep=dep, days=days, ends=_tdate(ends)),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(i18n.t("adm.t_btn_go", lang),
                                 callback_data=f"adm:tour:go:{dep:.0f}:{days}"),
            InlineKeyboardButton(i18n.t("adm.t_btn_cancel", lang), callback_data="adm:tour")]]))


# ─────────────── Risk kalkulyatori ───────────────
RISK_CHOICES = (1, 2, 3)


def risk_amount(deposit: float, entry: float, sl: float, risk_pct: float,
                cap: float | None = None) -> float | None:
    """Depozitning `risk_pct` foizini yo'qotish uchun kerak bo'ladigan hajm.

    Stopgacha masofa: d = |entry - sl| / entry. Stop tegsa pozitsiyaning aynan
    shu ulushi yo'qoladi, ya'ni kerakli hajm = (depozit * risk%) / d.

    Xavf HAR DOIM umumiy depozitdan hisoblanadi ("depozitimning 1% ini
    yo'qotaman" degani shu), lekin chiqqan hajm `cap` dan oshmaydi.
    `cap` — BO'SH depozit: spotda leverage yo'q, ustiga pulning bir
    qismi allaqachon ochiq pozitsiyalarda band bo'lishi mumkin.
    Berilmasa — depozitning o'zi (eski xatti-harakat)."""
    if entry <= 0:
        return None
    d = abs(entry - sl) / entry
    if d <= 0:
        return None
    return min(deposit * (risk_pct / 100) / d, deposit if cap is None else cap)


def alloc_prompt(sig_id: int, d: dict, deposit: float, free: float,
                 busy: float, lang: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    """Pozitsiya hajmini so'rash — risk bo'yicha tayyor variantlar bilan.
    Avval faqat "necha pul ishlatasiz?" deb so'rardi va hisobni odam o'zi
    qilishi kerak edi.

    `free` — bo'sh depozit (umumiy minus ochiq pozitsiyalarda band
    turgani). Tayyor tugmalar aynan shundan cheklanadi, aks holda bot
    o'zi taklif qilgan hajm o'zining chegarasidan oshib ketardi.

    `d["sl"]` NULL bo'lishi mumkin (limit-keyin-TP/SL oqimi — stop hali
    kiritilmagan) — bunday holda risk% ga asoslangan tugmalar hisoblab
    bo'lmaydi (stopgacha masofa hali noma'lum), shuning uchun faqat
    "summani o'zingiz yozing" varianti ko'rsatiladi."""
    entry = float(d["entry"])
    sl = float(d["sl"]) if d.get("sl") is not None else None
    # 226: futures — hajm MARJA; stopgacha zarar marjaning dist*x qismi.
    L = lev(d)
    dist = abs(entry - sl) / entry * 100 * L if (sl is not None and entry > 0) else 0

    line = i18n.t("al.deposit_line", lang, dep=deposit)
    if sl is not None:
        line += i18n.t("al.dist_line", lang, dist=dist)
    # Bo'sh pul HAR DOIM ko'rsatiladi: odam summani yozishdan oldin
    # qanchasi ishlatilishi mumkinligini bilishi kerak (band pul
    # bo'lmasa ham). Band pul qatori esa faqat kerak bo'lganda.
    t = [i18n.t("al.head", lang, sid=sig_id, sym=html.escape(str(d["symbol"]))),
         line, free_lines(free, busy, lang)]

    rows, capped = [], False
    if sl is not None and dist > 0:
        btns = []
        for rp in RISK_CHOICES:
            amt = risk_amount(deposit, entry, sl, rp, cap=free)
            if amt is not None and L > 1:
                amt = amt / L
            if amt is None or amt <= 0:
                continue
            if amt >= free - 1e-9:
                capped = True
            btns.append(InlineKeyboardButton(
                f"{rp}% → {amt:,.0f}", callback_data=f"alloc:{sig_id}:{amt:.2f}"))
        if btns:
            t += ["", i18n.t("al.pick_risk", lang)]
            rows.append(btns)
    if capped:
        t.append(i18n.t("al.capped", lang))
    t += ["", i18n.t("al.or_type", lang)]
    rows.append([InlineKeyboardButton(i18n.t("al.btn_skip", lang),
                                       callback_data=f"allocskip:{sig_id}")])
    return "\n".join(t), InlineKeyboardMarkup(rows)


async def free_deposit(ws, exclude_sig_id: int | None = None) -> tuple[float, float, float]:
    """(umumiy depozit, ochiqlarda band, bo'sh) — uchalasi ham xabarda kerak."""
    dep = float(ws["deposit"])
    busy = await db.open_allocated(ws["id"], exclude_sig_id, bool(ws.get("_fut")))
    return dep, busy, max(0.0, dep - busy)


def free_lines(free: float, busy: float, lang: str | None) -> str:
    """"Bo'sh: X" (+ band pul bo'lsa "Ochiq pozitsiyalarda: Y") qatorlari.

    Depozit ekrani ham, hajm so'raladigan ekran ham SHU funksiyani
    ishlatadi — foydalanuvchi ikkala joyda bir xil so'zni va bir xil
    sonni ko'radi. Band pul nol bo'lsa ikkinchi qator chiqmaydi:
    "ochiq pozitsiyalarda 0.00" hech narsa qo'shmaydi."""
    out = i18n.t("dep.free_line", lang, free=free)
    if busy > 0:
        out += "\n" + i18n.t("dep.busy_line", lang, busy=busy)
    return out


async def deposit_extra(ws, lang: str | None) -> str:
    """Depozit ekraniga qo'shiladigan blok (`{extra}` o'rniga).
    Depozit belgilanmagan bo'lsa — bo'sh satr."""
    if ws["deposit"] is None:
        return ""
    _dep, busy, free = await free_deposit(ws)
    return "\n" + free_lines(free, busy, lang)


def alloc_over_kb(sig_id: int, amount: float, need: float,
                  lang: str | None) -> InlineKeyboardMarkup:
    """Depozit yetmaganda chiqadigan ikkita tugma.

    `callback_data` da KIRITILGAN summa yuriladi (yetishmagan qism
    emas): tugma bosilgan paytda bo'sh depozit boshqacha bo'lishi
    mumkin, shuning uchun yetishmagan qism o'sha yerda qaytadan
    hisoblanadi. Yorliqdagi `need` esa hozirgi holatni ko'rsatadi."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("al.btn_topup", lang, need=need),
                              callback_data=f"alloctop:{sig_id}:{amount:.2f}")],
        [InlineKeyboardButton(i18n.t("al.btn_other", lang),
                              callback_data=f"allocagain:{sig_id}")],
    ])


async def alloc_over(ws, sig_id: int, amount: float, lang: str | None):
    """Hajm bo'sh depozitdan oshsa — (matn, tugmalar), aks holda None.

    ⚠️ Ilgari BUNDAY TEKSHIRUV UMUMAN YO'Q edi: 500$ depozit bilan
    1000$ lik pozitsiya bemalol yozilib ketardi va u depozitning 200% i
    sifatida hisoblanardi — barcha foizlar shu yerda buzilardi."""
    dep, busy, free = await free_deposit(ws, sig_id)
    if amount <= free + 1e-9:
        return None
    return (i18n.t("al.over", lang, amt=amount, free=free, dep=dep,
                   busy=busy, need=amount - free),
            alloc_over_kb(sig_id, amount, amount - free, lang))


async def on_alloc_pick(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Risk tugmasi bosildi — hajm allaqachon hisoblangan, shuni saqlaymiz."""
    q = update.callback_query
    await q.answer()
    _, sid_s, amt_s = q.data.split(":", 2)
    sig_id, amount = int(sid_s), float(amt_s)
    sig = await db.get_signal(sig_id)
    ws = wsx(await db.get_workspace(sig["workspace_id"]), sig) if sig else None
    lang = await user_lang(q.from_user.id)
    if not sig or not ws or not can_manage(q.from_user.id, ws):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return
    if ws["deposit"] is None:
        await q.answer(i18n.t("al.no_deposit", lang), show_alert=True)
        return
    # Tugma ko'rsatilgandan keyin boshqa pozitsiya ochilgan bo'lishi
    # mumkin — hajm o'sha paytda hisoblangan, hozir esa sig'masligi
    # mumkin. Shuning uchun bosilganda QAYTA tekshiriladi.
    over = await alloc_over(ws, sig_id, amount, lang)
    if over:
        await q.edit_message_text(over[0], parse_mode=ParseMode.HTML,
                                  reply_markup=over[1])
        return

    AWAITING_ALLOC.pop(q.from_user.id, None)
    dep = float(ws["deposit"])
    await db.set_signal_allocation(sig_id, amount, dep)
    entry = float(sig["entry"])
    sl = float(sig["sl_initial"]) if sig["sl_initial"] is not None else None   # 582: SL'siz signal
    risk_money = amount * abs(entry - sl) / entry * lev(sig) if sl else 0.0
    await q.edit_message_text(
        i18n.t("al.set", lang, sid=sig_id, sym=html.escape(sig["symbol"]),
               amt=amount, risk=risk_money, pct=risk_money / dep * 100),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


async def _alloc_ctx(q):
    """Tugma bosilganda kerak bo'ladigan uchlik: (signal, workspace, til).
    Huquq yo'q yoki signal yo'q bo'lsa — (None, None, til)."""
    sig_id = int(q.data.split(":")[1])
    sig = await db.get_signal(sig_id)
    ws = wsx(await db.get_workspace(sig["workspace_id"]), sig) if sig else None
    lang = await user_lang(q.from_user.id)
    if not sig or not ws or not can_manage(q.from_user.id, ws) \
            or ws["deposit"] is None:
        return None, None, lang
    return sig, ws, lang


async def on_alloc_topup(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"Umumiy depozitga qo'shish" — depozitga faqat YETISHMAGAN qism
    qo'shiladi, so'ng hajm saqlanadi.

    Ya'ni 500 lik depozitga 1000 lik pozitsiya uchun 500 qo'shiladi va
    depozit AYNAN 1000 bo'ladi. Kiritilgan summani butunlay qo'shish
    (500 + 1000 = 1500) ham mumkin edi, lekin unda 500 pul bo'sh
    turib qolardi va statistikadagi "depozitga nisbatan" foizi
    haqiqatdan pastroq chiqardi.

    Yetishmagan qism AYNAN SHU YERDA qayta hisoblanadi: tugma
    ko'rsatilgandan keyin boshqa pozitsiya ochilib, bo'sh pul yanada
    kamaygan bo'lishi mumkin."""
    q = update.callback_query
    await q.answer()
    sig, ws, lang = await _alloc_ctx(q)
    if not sig:
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return
    amount = float(q.data.split(":")[2])
    was, _busy, free = await free_deposit(ws, sig["id"])
    need = max(0.0, amount - free)
    if need > 0:
        await db.apply_deposit_delta(ws["id"], need, bool(ws.get("_fut")))
    dep = was + need
    AWAITING_ALLOC.pop(q.from_user.id, None)
    await db.set_signal_allocation(sig["id"], amount, dep)
    await q.edit_message_text(
        i18n.t("al.topped", lang, need=need, old=was, dep=dep, amt=amount),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


async def on_alloc_again(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"Boshqa summani kiritish" — yozish rejimini qayta yoqadi va
    bo'sh depozit qancha ekanini eslatadi."""
    q = update.callback_query
    await q.answer()
    sig, ws, lang = await _alloc_ctx(q)
    if not sig:
        await q.answer(i18n.t("al.expired", lang), show_alert=True)
        return
    AWAITING_ALLOC[q.from_user.id] = sig["id"]
    _dep, _busy, free = await free_deposit(ws, sig["id"])
    await q.edit_message_text(
        i18n.t("al.ask_again", lang, free=free), parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
            i18n.t("al.btn_skip", lang), callback_data=f"allocskip:{sig['id']}")]]))


async def signal_copy_do(bot, uid: int, sig_id: int, target_id: int, lang):
    """Signalni egasining ikkinchi workspace'iga (guruh ↔ kanal) nusxalash — bot tugmasi
    (`sigcopy:`) va ilova (`copy` amali, 360) uchun umumiy.
    Natija: (xato_matni | None, sig, tgt, new_id, posted)."""
    sig = await db.get_signal(sig_id)
    src = await db.get_workspace(sig["workspace_id"]) if sig else None
    tgt = await db.get_workspace(target_id)
    # Huquq MANBA workspace bo'yicha tekshiriladi, ustiga manzil ham
    # AYNI o'sha egaga tegishli bo'lishi shart — aks holda o'z signalini
    # birovning kanaliga yozib qo'yish mumkin bo'lardi.
    if not sig or not src or not tgt or not can_manage(uid, src) \
            or tgt["owner_id"] != src["owner_id"]:
        return i18n.t("man.no_right", lang), None, None, None, False
    if sig["status"] not in ("PENDING", "ACTIVE"):
        return i18n.t("cp.closed", lang), None, None, None, False
    if sig["copied_from"] is not None:      # 360: nusxadan nusxa yo'q
        return i18n.t("cp.already", lang, name=tgt["name"]), None, None, None, False

    new_id = await db.copy_signal(sig_id, target_id)
    if new_id is None:
        return i18n.t("cp.already", lang, name=tgt["name"]), None, None, None, False
    log.info("Signal nusxalandi: #%s -> ws#%s (#%s)", sig_id, target_id, new_id)

    # Kartochka manzil chatiga — O'SHA workspace tilida.
    posted = True
    if tgt["group_chat_id"]:
        d = {"symbol": sig["symbol"], "side": sig["side"],
             "entry": float(sig["entry"]),
             "sl": float(sig["sl"]) if sig["sl"] is not None else None,
             "tps": [float(t) for t in sig["tps"]],
             "market": sig["market"], "entry_mode": sig["entry_mode"]}
        body = draft_text(d, new_id, ws_lang(tgt))
        body = pub(tgt, body)
        # 552: grafik — file_id yoki (rich postdan keyin) saqlangan baytlar
        pic = sig["chart_file_id"]
        if not pic:
            try:
                pic = await db.chart_png_get(sig_id)
            except Exception:
                pic = None
        if not pic:                                   # eski signal (grafik saqlanmagan) — repost kabi chiziladi
            try:
                buf = await asyncio.wait_for(chart.setup_chart(dict(d, leverage=sig["leverage"]), tgt["name"], bot.username,
                                                               tf=sig["chart_tf"] or "1h"), 15)
                pic = buf.getvalue() if buf else None
            except Exception:
                log.warning("Nusxa: grafik yasalmadi (#%s)", sig_id, exc_info=True)
        rich = await rich_send(bot, tgt["group_chat_id"], body, await promo_button(bot, tgt),
                               pic, thread_id=tgt["group_topic_id"]) if RICH_POSTS else None
        body += await promo_line(bot, tgt, body, 1024 if pic else 4096)
        try:
            if rich is not None:                      # 372
                sent = rich
            elif pic:
                sent = await bot.send_photo(
                    tgt["group_chat_id"], pic if isinstance(pic, str) else InputFile(io.BytesIO(pic), "signal.png"), caption=body,
                    parse_mode=ParseMode.HTML,
                    message_thread_id=tgt["group_topic_id"])
            else:
                sent = await bot.send_message(
                    tgt["group_chat_id"], body, parse_mode=ParseMode.HTML,
                    message_thread_id=tgt["group_topic_id"],
                    disable_web_page_preview=True)
            await db.set_group_msg(new_id, sent.message_id)
            if pic is not None:                       # 552: nusxaning o'ziga ham grafik (repost uchun)
                try:
                    fid = pic if isinstance(pic, str) else _msg_photo_id(sent)
                    if fid:
                        await db.set_chart_file(new_id, fid)
                    elif not isinstance(pic, str):
                        await db.chart_png_put(new_id, pic)
                except Exception:
                    log.warning("Nusxa #%s grafigi saqlanmadi", new_id, exc_info=True)
        except Exception:
            # Xabar ketmasa ham NUSXA QOLADI: foydalanuvchi savdoni
            # o'sha kanalda ALLAQACHON qo'lda e'lon qilgan bo'lishi
            # mumkin — asosiy maqsad natijani sanash edi.
            log.exception("Nusxa kartochkasi yuborilmadi (ws#%s)", target_id)
            posted = False
    return None, sig, tgt, new_id, posted


async def on_signal_copy(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"Kanalga ham qo'shish" — ochiq signalni ikkinchi workspace'ga
    nusxalaydi, kartochkasini o'sha chatga yuboradi va (depozit
    belgilangan bo'lsa) hajmni alohida so'raydi.

    Hajm ATAYLAB ko'chirilmaydi: nusxa boshqa workspace'da va uning
    depoziti boshqa — u yerda 500 dan 100 ishlatilgan bo'lsa, bu yerda
    ham 100 bo'lishi shart emas."""
    q = update.callback_query
    await q.answer()
    _, sid_s, tid_s = q.data.split(":", 2)
    sig_id, target_id = int(sid_s), int(tid_s)
    lang = await user_lang(q.from_user.id)

    err, sig, tgt, new_id, posted = await signal_copy_do(ctx.bot, q.from_user.id, sig_id, target_id, lang)
    if err:
        await q.answer(err, show_alert=True)
        return
    name = html.escape(tgt["name"], quote=False)

    await q.edit_message_text(
        i18n.t("cp.done", lang, sid=sig_id, name=name, new=new_id) if posted
        else i18n.t("cp.posted_fail", lang, name=name),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))

    # Hajm — manzil workspace'ining o'z depoziti bo'yicha (futures — futures depoziti).
    tgt = wsx(tgt, sig)
    if tgt["deposit"] is not None:
        AWAITING_ALLOC[q.from_user.id] = new_id
        dep, busy, free = await free_deposit(tgt, new_id)
        text, kb = alloc_prompt(new_id, {"symbol": sig["symbol"],
                                         "entry": float(sig["entry"]),
                                         "sl": float(sig["sl"]) if sig["sl"] is not None else None,
                                         "leverage": sig["leverage"]},
                                dep, free, busy, lang)
        await q.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def on_alloc_skip(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    AWAITING_ALLOC.pop(q.from_user.id, None)
    lang = await user_lang(q.from_user.id)
    await q.edit_message_text(i18n.t("al.skipped", lang),
                               reply_markup=menu_back_kb(lang))


# ─────────────────────────── Kuzatuv sikli ───────────────────────────

# Hodisa turi -> tarjima kaliti. Matnlar `i18n.STRINGS`da, chunki bu
# xabarlar GURUHGA ketadi va guruh tilida (`workspaces.lang`) yoziladi.
EVENT_KEY = {"OPEN": "ev.open", "BE": "ev.be", "EXPIRED": "ev.expired"}


async def poll_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        events = await tracker.run_once()
    except Exception:
        log.exception("Kuzatuv siklida xato")
        return

    ws_cache: dict[int, object] = {}

    async def get_ws(wid: int):
        if wid not in ws_cache:
            ws_cache[wid] = await db.get_workspace(wid)
        return ws_cache[wid]

    for e in events:
        sid, sym = e["signal_id"], e["symbol"]
        ws = await get_ws(e["workspace_id"])

        # Xabar GURUH tilida yoziladi (`ws_lang`) — u hammaga bitta ketadi.
        if not ws:
            continue
        lang = ws_lang(ws)

        # 225: futures — foizlar leveraj bilan ko'rsatiladi.
        _s0 = await db.get_signal(sid)
        L = lev(_s0) if _s0 else 1
        if e["type"] == "STOP":
            pnl = (e["final_pnl"] or 0) * L
            if e.get("liq"):
                txt = i18n.t("ev.liq", lang, sid=sid, sym=sym, p=fmt_price(e["price"]),
                             lev=L, pnl=pnl)
            elif e["was_be"]:
                txt = i18n.t("ev.stop_be", lang, sid=sid, sym=sym, pnl=pnl)
            elif pnl >= 0:
                txt = i18n.t("ev.stop_win", lang, sid=sid, sym=sym, pnl=pnl, r=e["r"] or 0)
            else:
                txt = i18n.t("ev.stop_loss", lang, sid=sid, sym=sym,
                             p=fmt_price(e["price"]), pnl=pnl, r=e["r"] or 0)
        elif e["type"] == "TP":
            txt = i18n.t("ev.tp", lang, sid=sid, sym=sym, n=e["n"],
                         p=fmt_price(e["price"]), share=e["share"], run=e["running"] * L)
            if e.get("closes") and e.get("final_pnl") is not None:
                txt += i18n.t("ev.tp_closes", lang, pnl=e["final_pnl"] * L, r=e["r"] or 0)
        elif e["type"] == "OPEN":
            txt = i18n.t("ev.open", lang, sid=sid, sym=sym, p=fmt_price(e["price"]))
        elif e["type"] == "ADD":
            txt = i18n.t("ev.add_fill", lang, sid=sid, sym=sym, p=fmt_price(e["price"]),
                         avg=fmt_price(e["avg"]))
            # Turnir savdosi bo'lsa — turnir summasi ham shu ulushda (190).
            try:
                await tournament.scale_for_add(sid, e["ratio"])
            except Exception:
                log.exception("Turnir summasi oshirilmadi (#%s)", sid)
        else:
            key = EVENT_KEY.get(e["type"])
            txt = i18n.t(key, lang, sid=sid, sym=sym) if key else ""
        if not txt:
            continue
        try:
            await db.add_signal_event(sid, txt)        # 300: terminal "Tarix"
        except Exception:
            log.warning("Signal hodisasi yozilmadi (#%s)", sid)

        sig = await db.get_signal(sid)

        closed_pnl = None
        if e["type"] == "STOP":
            closed_pnl = e.get("final_pnl")
        elif e["type"] == "TP" and e.get("closes"):
            closed_pnl = e.get("final_pnl")
        if closed_pnl is not None and sig and sig["alloc_amount"] is not None:
            money_delta = float(closed_pnl) * lev(sig) / 100 * float(sig["alloc_amount"])
            await db.apply_deposit_delta(ws["id"], money_delta, is_fut(sig))

        # Eski signal (197): tarix qayta ko'rib chiqilmoqda — guruhga eski
        # hodisa xabari ketmaydi; yopilgan bo'lsa natija qo'shgan odamga DM.
        if sig and sig["backfill"]:
            if closed_pnl is not None and sig["author_id"]:
                try:
                    alang = await user_lang(sig["author_id"])
                    await ctx.bot.send_message(
                        sig["author_id"], i18n.t("bf.closed", alang) + "\n" + txt,
                        parse_mode=ParseMode.HTML)
                except Exception:
                    log.warning("Eski signal natijasi yuborilmadi (#%s)", sid)
            continue

        # Signal shu hodisada yopilgan bo'lsa (STOP yoki yakuniy TP) — matn,
        # grafik va ulashish kartasi bitta yo'l orqali yuboriladi
        # (`send_close_result`), qo'lda yopish bilan AYNI.
        if closed_pnl is not None and sig:
            await send_close_result(ctx, ws, sig, txt)
        else:
            kw = {"reply_to_message_id": sig["group_msg_id"] if sig else None,
                  "allow_sending_without_reply": True}
            if ws["type"] == "group" and ws["group_chat_id"]:
                kw["message_thread_id"] = ws["group_topic_id"]
                target = ws["group_chat_id"]
            elif ws["type"] == "personal":
                target = ws["owner_id"]
            else:
                target = None
            if target is not None:
                try:
                    await ctx.bot.send_message(target, pub(ws, txt),
                                                parse_mode=ParseMode.HTML, **kw)
                except Exception:
                    log.exception("Xabar yuborilmadi")

        if sig and sig["ambiguous"] and e["type"] == "STOP":
            try:
                await ctx.bot.send_message(
                    ws["owner_id"],
                    i18n.t("ev.ambiguous", await user_lang(ws["owner_id"]), sid=sid),
                )
            except Exception:
                pass

        # Limit to'ldi, lekin TP/SL HALI kiritilmagan (foydalanuvchi "avval
        # faqat limit, TP/SL keyin" so'ragan oqim) — signal yaratgan odamga
        # DM orqali so'rov yuboriladi (signal boshqaruvi shu botda doim
        # shaxsiy chatda, guruhda emas). AWAITING_TPSL shu odamga o'rnatiladi
        # — u DIREKT javob yozishi mumkin, yoki keyinroq tugmani bossa ham
        # bo'ladi (agar bu xabarni o'tkazib yuborgan/kechiktirgan bo'lsa).
        if e["type"] == "OPEN" and e.get("needs_tpsl") and sig and sig["author_id"]:
            author_id = sig["author_id"]
            AWAITING_TPSL[author_id] = sid
            alang = await user_lang(author_id)
            kb = InlineKeyboardMarkup([[InlineKeyboardButton(
                i18n.t("man.btn_tpsl", alang), callback_data=f"tpsl:{sid}")]])
            try:
                await ctx.bot.send_message(author_id, _tpsl_prompt(sid, sym, alang),
                                            parse_mode=ParseMode.HTML, reply_markup=kb)
            except Exception:
                log.exception("TP/SL so'rovi yuborilmadi (#%s)", sid)

    await _finish_backfills(ctx)


async def _finish_backfills(ctx) -> None:
    """Eski signallar (197): tarix hozirgi vaqtga yetgan yoki signal yopilgan
    bo'lsa — oddiy signalga aylantiriladi. Bosqich joriy foizga qo'yiladi,
    shunda eski foyda uchun bosqich xabari kanalga ketmaydi."""
    try:
        rows = await db.backfill_signals()
    except Exception:
        log.exception("Eski signallar o'qilmadi")
        return
    now_ms = int(time.time() * 1000)
    for s in rows:
        live = s["status"] in ("PENDING", "ACTIVE")
        if live and (s["last_checked_ms"] or 0) < now_ms - 10 * 60_000:
            continue   # hali tarix ko'rib chiqilmoqda
        pnl = None
        if live:
            price = await safe_last_price(s["market"], s["symbol"])
            if price:
                pnl = tracker.pnl_at(s["side"], float(s["entry"]), price)
        await db.end_backfill(s["id"], milestone_band(pnl) if pnl is not None else 0)
        log.info("Eski signal #%s: tarix ko'rib chiqildi (%s)", s["id"], s["status"])
        if live and pnl is not None and s["author_id"]:
            try:
                await ctx.bot.send_message(
                    s["author_id"],
                    i18n.t("bf.done_open", await user_lang(s["author_id"]),
                           sid=s["id"], sym=s["symbol"], pnl=pnl),
                    parse_mode=ParseMode.HTML)
            except Exception:
                log.warning("Eski signal yakuni yuborilmadi (#%s)", s["id"])


# ─────────────── Avtomatik kunlik hisobot ───────────────

async def build_digest(ws) -> str | None:
    """Bugun YOPILGAN signallar bo'yicha qisqa yakun. Yopilgani bo'lmasa None —
    guruhga bo'sh post ketmasin (bu spam bo'lib qolardi).

    228: spot va futures ALOHIDA bo'limlarda (futures — foiz leveraj bilan,
    futures depozitiga nisbatan, likvidatsiyalar soni bilan)."""
    now = datetime.now(stats.TZ)
    since = now.replace(hour=0, minute=0, second=0, microsecond=0)
    lang = ws_lang(ws)
    spot = await _digest_part(ws, "spot", since, lang)
    fut = await _digest_part(ws, "fut", since, lang)
    if spot is None and fut is None:
        return None
    t = [i18n.t("dg.head", lang, d=f"{now:%d.%m.%Y}")]
    if spot:
        t += [""] + ([i18n.t("st.kind_spot", lang)] if fut else []) + spot
    if fut:
        t += ["", i18n.t("st.kind_fut", lang)] + fut

    live = await db.live_signals(ws["id"])
    if live:
        act = sum(1 for s in live if s["status"] == "ACTIVE")
        pend = len(live) - act
        parts = ([i18n.t("dg.open_n", lang, n=act)] if act else []) + \
                ([i18n.t("dg.pending_n", lang, n=pend)] if pend else [])
        t += ["", "⏳ " + ", ".join(parts)]
    return "\n".join(t)


async def _digest_part(ws, kind: str, since, lang) -> list[str] | None:
    """Bitta tur (spot/futures) bo'yicha kun yakuni qatorlari; savdo bo'lmasa None."""
    with db.stats_kind(kind):
        rows = await db.equity_series(ws["id"], since, None)
        syms = await db.top_symbols(ws["id"], since, None) if rows else []
        s = await db.period_stats(ws["id"], since, None) if rows else None
    pnls = [float(r["pnl_pct"]) for r in rows if r["pnl_pct"] is not None]
    if not pnls:
        return None
    wins = sum(1 for p in pnls if p > 0)
    losses = sum(1 for p in pnls if p < 0)
    be = len(pnls) - wins - losses
    deposit = kind_deposit(ws, kind)
    # /stats bilan AYNI hisob: depozit belgilangan bo'lsa har savdo o'z
    # pozitsiya hajmiga qarab tortiladi, aks holda sof foizlar yig'indisi.
    weighted = None
    if deposit:
        weighted = [float(r["pnl_pct"]) * float(r["alloc_amount"]) / float(deposit)
                    for r in rows
                    if r["pnl_pct"] is not None and r["alloc_amount"] is not None]
    total = sum(weighted) if weighted else sum(pnls)
    label = i18n.t("dg.label_dep" if weighted else "dg.label_sum", lang)
    icon = "🟢" if total > 0 else ("🔴" if total < 0 else "⚪")
    t = [i18n.t("dg.closed", lang, n=len(pnls), w=wins, l=losses,
                be=(f" / {be}⚪" if be else "")),
         i18n.t("dg.winrate", lang, wr=wins / len(pnls) * 100),
         i18n.t("dg.result", lang, icon=icon, label=label, p=total)]
    if s is not None and s["liqs"]:
        t.append(i18n.t("st.liqs", lang, n=s["liqs"], pct=s["liqs"] / s["total"] * 100))
    if syms:
        best = syms[0]
        if float(best["sum_pct"]) > 0:
            t.append(i18n.t("dg.best", lang, sym=html.escape(best["symbol"]),
                            p=float(best["sum_pct"])))
        worst = syms[-1]
        if float(worst["sum_pct"]) < 0 and worst["symbol"] != best["symbol"]:
            t.append(i18n.t("dg.worst", lang, sym=html.escape(worst["symbol"]),
                            p=float(worst["sum_pct"])))
    return t


async def digest_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Har 15 daqiqada aylanadi va belgilangan soat kelgan guruhlarga kun
    yakunini yuboradi. `digest_last` kuniga bir marta yuborilishini
    kafolatlaydi — bot qayta ishga tushsa ham takrorlanmaydi."""
    try:
        rows = await db.digest_workspaces()
    except Exception:
        log.exception("Kunlik hisobot: bazadan o'qishda xato")
        return
    now = datetime.now(stats.TZ)
    today = now.date()
    for ws in rows:
        if ws["digest_hour"] != now.hour or ws["digest_last"] == today:
            continue
        # Kunni AVVAL belgilaymiz: matn tayyorlash yoki yuborish yiqilsa ham
        # keyingi aylanishda qayta urinib guruhni bezovta qilmasin.
        await db.mark_digest_sent(ws["id"], today)
        try:
            text = await build_digest(ws)
            if not text:
                continue
            await ctx.bot.send_message(
                ws["group_chat_id"] if ws["type"] == "group" else ws["owner_id"],
                pub(ws, text), parse_mode=ParseMode.HTML,
                message_thread_id=ws["group_topic_id"] if ws["type"] == "group" else None)
        except Exception:
            log.exception("Kunlik hisobot yuborilmadi (ws=%s)", ws["id"])


async def cmd_digest(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/hisobot 21 — har kuni 21:00 da guruhga kun yakuni. /hisobot off — o'chirish."""
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    lang = await user_lang(update.effective_user.id)
    if not can_manage(update.effective_user.id, ws):
        await update.message.reply_text(i18n.t("dg.owner_only", lang))
        return
    where = i18n.t("dg.where_group" if ws["type"] == "group" else "dg.where_here", lang)

    if not ctx.args:
        cur = ws["digest_hour"]
        state = (i18n.t("dg.state_on", lang, h=cur) if cur is not None
                 else i18n.t("dg.state_off", lang))
        await update.message.reply_text(
            i18n.t("dg.settings", lang, state=state, where=where),
            parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return

    arg = ctx.args[0].lower()
    if arg in ("off", "o'chir", "ochir"):
        await db.set_digest_hour(ws["id"], None)
        await update.message.reply_text(i18n.t("dg.turned_off", lang),
                                         reply_markup=menu_back_kb(lang))
        return
    try:
        hour = int(arg)
    except ValueError:
        hour = -1
    if not 0 <= hour <= 23:
        await update.message.reply_text(i18n.t("dg.bad_hour", lang))
        return
    await db.set_digest_hour(ws["id"], hour)
    await update.message.reply_text(
        i18n.t("dg.turned_on", lang, h=hour, tz=config.TZ, where=where),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


MILESTONE_STEP = 5


def milestone_band(pnl: float) -> int:
    """pnl foizini MILESTONE_STEP'ga karrali bosqichga aylantiradi:
    +12.3% -> 10, -7.1% -> -5. |pnl| < STEP bo'lsa 0."""
    mag = int(abs(pnl) // MILESTONE_STEP) * MILESTONE_STEP
    return mag if pnl >= 0 else -mag


def milestone_should_notify(last: int, band: int) -> bool:
    """Faqat NOLDAN UZOQROQ yangi bosqichga birinchi marta yetganda xabar
    beriladi ("храповик"/ratchet).

    Avval bosqich har o'zgarganda xabar ketardi va narx chegara atrofida
    tebranganda (+5.35% → +4.98% → +5.01%) bir xil bosqich uchun cheksiz
    takroriy xabar yuborilardi — jonli guruhda bu spam bo'lib chiqdi.

    Endi: +5 e'lon qilingach, yana +5 e'lon qilinmaydi; faqat +10 (yoki
    zararga o'tsa -5) yangi xabar beradi. Ishora almashsa hisob qaytadan
    boshlanadi — bu haqiqiy katta o'zgarish (kamida 2 bosqichlik yurish),
    shuning uchun xabar berishga arziydi."""
    if band > 0:
        return band > max(last, 0)
    if band < 0:
        return band < min(last, 0)
    return False  # 0 — bosqich yo'q, xabar ham yo'q


async def milestone_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Ochiq (ACTIVE) pozitsiyalar joriy foizi har ±5% bosqichni bosib
    o'tganda (foydada ham, zararda ham) bildirishnoma yuboradi — pozitsiyani
    kuzatib borishga yordam beradi. TP/SL kuzatuvidan (poll_job) mustaqil —
    faqat joriy narxdan hisoblanadi, signal holatini o'zgartirmaydi."""
    try:
        rows = await db.live_signals()
    except Exception:
        log.exception("Milestone siklida xato (bazadan o'qishda)")
        return

    # Eski signal (197) tarixi hali ko'rib chiqilayotgan bo'lsa — bosqich yo'q.
    active = [s for s in rows if s["status"] == "ACTIVE" and not s["backfill"]]
    if not active:
        return

    price_cache: dict[tuple[str, str], float | None] = {}
    ws_cache: dict[int, object] = {}

    async def get_price(market: str, symbol: str):
        key = (market, symbol)
        if key not in price_cache:
            try:
                price_cache[key] = await provider_for(market).last_price(symbol)
            except Exception:
                price_cache[key] = None
        return price_cache[key]

    async def get_ws(wid: int):
        if wid not in ws_cache:
            ws_cache[wid] = await db.get_workspace(wid)
        return ws_cache[wid]

    for s in active:
        price = await get_price(s["market"], s["symbol"])
        if price is None:
            continue
        pnl = tracker.pnl_at(s["side"], float(s["entry"]), price)
        band = milestone_band(pnl)
        if not milestone_should_notify(s["milestone_pct"], band):
            continue
        # 225: bosqich chegarasi spot (1x) foizda qoladi — x100 da har 0.05%
        # tebranishda xabar ketmasin; KO'RSATISH esa leveraj bilan.
        L = lev(s)
        # Faqat XABAR YUBORILGANDA saqlanadi. Avval bosqich har o'zgarganda
        # (0 ga tushganda ham) yozilardi — aynan shu tebranish spamiga
        # sabab bo'lgan edi.
        await db.set_milestone(s["id"], band)

        ws = await get_ws(s["workspace_id"])
        if not ws:
            continue

        mark = "📈" if band > 0 else "📉"
        # Bosqich xabari GURUHGA ketadi — guruh tilida (shaxsiy jurnalda
        # ham xuddi shu ustun, egasi o'zi tanlagan).
        txt = tw("ms.step", ws, mark=mark, sid=s["id"], sym=s["symbol"],
                 pnl=pnl * L, band=band * L)

        if ws["type"] == "group" and ws["group_chat_id"]:
            try:
                await ctx.bot.send_message(
                    ws["group_chat_id"], pub(ws, txt), parse_mode=ParseMode.HTML,
                    reply_to_message_id=s["group_msg_id"], allow_sending_without_reply=True,
                    message_thread_id=ws["group_topic_id"])
            except Exception:
                log.exception("Milestone xabari yuborilmadi")
        elif ws["type"] == "personal":
            try:
                await ctx.bot.send_message(ws["owner_id"], txt, parse_mode=ParseMode.HTML,
                                            reply_to_message_id=s["group_msg_id"],
                                            allow_sending_without_reply=True)
            except Exception:
                log.exception("Milestone shaxsiy xabar yuborilmadi")


# ─────────────────────────── Komandalar ───────────────────────────

async def _news_share(update: Update, ctx: ContextTypes.DEFAULT_TYPE, raw: str) -> None:
    """311: News Trade posti — bosgan odamning taklif havolasi bilan ulashish uchun nusxa
    (rasm + matn + "🚀 Botni ochish" — UNING havolasi) va bir bosishda ulashish tugmasi."""
    uid = update.effective_user.id
    lang = await user_lang(uid)
    try:
        mid = int(raw)
    except ValueError:
        return
    _code, link = await referral_token(uid, ctx.bot.username)
    post_url = f"https://t.me/{NEWS_CHANNEL_USERNAME}/{mid}"
    rows = []
    if link:
        rows.append([InlineKeyboardButton(i18n.t("share.btn", lang), url=link,
                                          api_kwargs={"style": "success"})])
        share = "https://t.me/share/url?" + urlencode(
            {"url": link, "text": i18n.t("nws.share_text", lang, post=post_url)})
        rows.append([InlineKeyboardButton("↗️ " + i18n.t("nws.share_btn", lang), url=share)])
    kb = InlineKeyboardMarkup(rows) if rows else None
    sent = None
    if config.NEWS_CHANNEL_ID:
        try:
            sent = await ctx.bot.copy_message(uid, config.NEWS_CHANNEL_ID, mid, reply_markup=kb)
        except Exception as e:
            log.info("News posti nusxalanmadi (%s): %s", mid, e)
    if sent is None:
        await update.effective_message.reply_text(
            i18n.t("nws.share_text", lang, post=post_url) + (f"\n{link}" if link else ""),
            reply_markup=kb, disable_web_page_preview=False)
        return
    await update.effective_message.reply_text(
        i18n.t("nws.share_hint", lang, n=f"{config.DIP_PER_REF:g}"), parse_mode=ParseMode.HTML)


async def on_widget_update(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """363: `widget_query` (Bot API 10.4) — PTB 21 bu maydonni `api_kwargs`ga qo'yadi."""
    ak = update.api_kwargs or {}
    if "widget_query" in ak or "shared_widget_query" in ak:
        await widgets.handle(update, ctx)
        raise ApplicationHandlerStop


def widgets_kb(lang) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(i18n.t("wg.pos", lang), callback_data="wg:pos")]]
    if dipfunded.enabled():
        rows.append([InlineKeyboardButton(i18n.t("wg.df", lang), callback_data="wg:df")])
    rows.append([InlineKeyboardButton(i18n.t("wg.dip", lang), callback_data="wg:dip")])
    rows.append([InlineKeyboardButton(i18n.t("wg.tour", lang), callback_data="wg:tour"),
                 InlineKeyboardButton(i18n.t("wg.ref", lang), callback_data="wg:ref")])
    return InlineKeyboardMarkup(rows)


async def cmd_widgets(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_chat.type != "private":
        return
    lang = await user_lang(update.effective_user.id)
    await update.effective_message.reply_text(i18n.t("wg.menu", lang), parse_mode=ParseMode.HTML,
                                              reply_markup=widgets_kb(lang))


_WG_TAB = {"pos": "signals", "df": "wallet", "dip": "dip", "tour": "tour", "ref": "dip"}


async def _widget_fallback(bot, uid: int, lang, param: str, err: Exception) -> bool:
    """595: Telegram 2026-12-06 dan beri `sendWidget`ni rad etadi (`Input_media_widget_not_allowed`).
    Shunday bo'lsa — xato o'rniga ilovaning tegishli bo'limini ochadigan tugmali xabar."""
    if "widget_not_allowed" not in str(err).lower() or not BOT_USERNAME:
        return False
    await bot.send_message(uid, i18n.t("wg.off", lang), reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
        i18n.t("wg.open_app", lang), url=f"https://t.me/{BOT_USERNAME}?startapp={param}",
        api_kwargs={"style": "success"})]]))
    return True


async def on_widgets_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    lang = await user_lang(uid)
    kind = q.data.split(":", 1)[1]
    if kind == "menu":
        await q.message.reply_text(i18n.t("wg.menu", lang), parse_mode=ParseMode.HTML,
                                   reply_markup=widgets_kb(lang))
        return
    f = {"pos": widgets.send_pos, "df": widgets.send_df, "dip": widgets.send_dip,
         "tour": widgets.send_tour, "ref": widgets.send_ref}.get(kind)
    if not f:
        return
    try:
        await f(ctx.bot, uid, lang)
    except Exception as e:
        if await _widget_fallback(ctx.bot, uid, lang, _WG_TAB.get(kind, "home"), e):
            return
        log.exception("Widjet yuborilmadi (%s)", kind)
        await q.message.reply_text(i18n.t("wg.fail", lang))


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    if ctx.args and ctx.args[0].startswith("tw_") and ctx.args[0][3:].isdigit() \
            and update.effective_chat.type == "private":     # 363: "⚡ Chatda savdo" widjeti
        lang = await user_lang(uid)
        try:
            if await widgets.send_trade(ctx.bot, uid, int(ctx.args[0][3:]), lang):
                return
        except Exception as e:
            if await _widget_fallback(ctx.bot, uid, lang, "sg_" + ctx.args[0][3:], e):
                return
            log.exception("Savdo widjeti yuborilmadi")
            await update.effective_message.reply_text(i18n.t("wg.fail", lang))
            return
    if ctx.args and ctx.args[0].startswith("desk_") and update.effective_chat.type == "private":   # 452: kompyuter ilovasiga kirish
        # 482: darhol kiritmaymiz — firibgar o'z kompyuteridagi kirish havolasini boshqaga yuborib akkauntni egallamasin.
        # Avval ogohlantirish + ilovadagi kod, odam «Ha, bu men» ni bosgandagina kirish tasdiqlanadi.
        lang = await user_lang(uid)
        tok = ctx.args[0][5:]
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,40}", tok):
            await update.effective_message.reply_text(i18n.t("desk.bad", lang))
            return
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(i18n.t("desk.yes", lang), callback_data=f"dk:y:{tok}")],
                                   [InlineKeyboardButton(i18n.t("desk.nobtn", lang), callback_data="dk:n")]])
        await update.effective_message.reply_text(i18n.t("desk.ask", lang, code=desk_code(tok)), reply_markup=kb, parse_mode="HTML")
        return
    if ctx.args and ctx.args[0].startswith("nws_"):
        await _news_share(update, ctx, ctx.args[0][4:])
        return
    if ctx.args and ctx.args[0].startswith("ref_"):
        token = ctx.args[0][4:]
        # Ikki shakl ham qabul qilinadi: qisqa kod (A7K3QM) va ESKI, oddiy
        # uid — allaqachon tarqatilgan havolalar ishlab turishi kerak.
        try:
            referrer_id = int(token) if token.isdigit() else await db.user_by_ref_code(token)
        except Exception:
            log.warning("Taklif kodi o'qilmadi: %r", token, exc_info=True)
            referrer_id = None
        if referrer_id and referrer_id != uid:
            if await db.add_referral(referrer_id, uid) and config.DIP_PER_REF > 0:
                # 261: taklif qilganga DIP va xabar.
                try:
                    if await db.dip_referral(referrer_id, uid, config.DIP_PER_REF):
                        rlang = await user_lang(referrer_id)
                        await ctx.bot.send_message(referrer_id, i18n.t(
                            "dip.ref_got", rlang, n=f"{config.DIP_PER_REF:g}",
                            bal=f"{await db.dip_balance(referrer_id):g}"), parse_mode=ParseMode.HTML)
                except Exception:
                    log.warning("Taklif DIP'i/xabari (%s)", referrer_id, exc_info=True)

    # News Trade AI/surge posti ostidagi "📝 Jurnalga kiritish" tugmasi —
    # tiker allaqachon ma'lum (postdan), shuning uchun bu yerda tikerni
    # QAYTA SO'RAMAYMIZ: darhol tasdiqlab, keyingi xabarda faqat
    # yo'nalish/kirish/TP/SL kutiladi (on_text_signal shu holatni tekshiradi).
    if ctx.args and ctx.args[0].startswith("journal_"):
        raw = ctx.args[0][len("journal_"):]
        jlang = await user_lang(uid)
        sym, market = await resolve_symbol([raw])
        if not sym:
            await update.message.reply_text(
                i18n.t("jr.not_found", jlang, sym=html.escape(raw)),
                parse_mode=ParseMode.HTML)
            return
        personal = await db.get_or_create_personal_workspace(
            uid, i18n.t("ws.personal_name", jlang))
        AWAITING_JOURNAL_SYMBOL[uid] = (sym, personal["id"])
        await update.message.reply_text(
            i18n.t("jr.ask_levels", jlang, sym=html.escape(sym)),
            parse_mode=ParseMode.HTML)
        return

    # Birinchi marta kelgan odamdan tilni SO'RAYMIZ (uchala tilda yozilgan
    # savol bilan — qaysi tilni tushunishini hali bilmaymiz). Tanlagach
    # `on_lang_set` darhol menyuni ko'rsatadi. Guruhda so'ralmaydi: u
    # yerda til guruh sozlamasi.
    if update.effective_chat.type == "private" and not await has_chosen_lang(uid):
        await update.message.reply_text(
            i18n.t("lang.choose_first"), reply_markup=lang_kb())
        return

    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, uid, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(uid)
    await update.message.reply_text(
        i18n.t("menu.title", lang, name=ws["name"]),
        reply_markup=main_menu_kb(uid, ws, update.effective_chat.type == "private", lang))


async def cmd_bekor(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    AWAITING_EDIT.pop(update.effective_user.id, None)
    AWAITING_ALLOC.pop(update.effective_user.id, None)
    AWAITING_SIGNAL_PHOTO.pop(update.effective_user.id, None)
    AWAITING_SL.pop(update.effective_user.id, None)
    AWAITING_ENTRY.pop(update.effective_user.id, None)
    AWAITING_TPS.pop(update.effective_user.id, None)
    AWAITING_TPSL.pop(update.effective_user.id, None)
    AWAITING_BROADCAST.pop(update.effective_user.id, None)
    PENDING_BROADCAST.pop(update.effective_user.id, None)
    BC_ALBUM.pop(update.effective_user.id, None)
    AWAITING_TALLOC.pop(update.effective_user.id, None)
    DEFER_PERSONAL_ALLOC.pop(update.effective_user.id, None)
    AWAITING_TOURNEY.pop(update.effective_user.id, None)
    AWAITING_ADDLIM.pop(update.effective_user.id, None)
    PENDING_ADDLIM.pop(update.effective_user.id, None)
    AWAITING_ADDSIZE.pop(update.effective_user.id, None)
    AWAITING_JOURNAL_SYMBOL.pop(update.effective_user.id, None)
    AWAITING_REF_CODE.pop(update.effective_user.id, None)
    AWAITING_DF.pop(update.effective_user.id, None)
    DF_PENDING.pop(update.effective_user.id, None)
    ctx.user_data.pop("wiz", None)
    lang = await user_lang(update.effective_user.id)
    await update.message.reply_text(i18n.t("cmd.cancelled", lang),
                                     reply_markup=menu_back_kb(lang))


FIX_LIMIT = 30


def _fix_row(s) -> str:
    """Tuzatish ro'yxatidagi bitta qator."""
    mark = "🚫" if s["excluded"] else ("⏳" if s["status"] in ("PENDING", "ACTIVE") else "")
    pnl = f"{float(s['pnl_pct']):+.2f}%" if s["pnl_pct"] is not None else s["status"].lower()
    when = f"{s['closed_at'].astimezone(stats.TZ):%d.%m}" if s["closed_at"] else \
           f"{s['created_at'].astimezone(stats.TZ):%d.%m}"
    return f"{mark}#{s['id']} {s['symbol']} {pnl} · {when}"


async def _fix_view(ws, symbol: str | None, lang: str | None = None):
    """Matn + tugmalar. Har bir signal uchun bitta tugma: bosilsa hisobdan
    chiqariladi yoki qaytariladi."""
    rows = await db.admin_list_signals(ws["id"], symbol, FIX_LIMIT)
    if not rows:
        what = i18n.t("adm.fix_by", lang, sym=html.escape(symbol)) if symbol else ""
        return i18n.t("adm.fix_none", lang, what=what), menu_back_kb(lang)

    n_off = sum(1 for s in rows if s["excluded"])
    head = (i18n.t("adm.fix_head", lang, name=html.escape(ws["name"])) + "\n"
            + i18n.t("adm.fix_last_n", lang, n=len(rows))
            + (f", <code>{html.escape(symbol)}</code>" if symbol else "")
            + (i18n.t("adm.fix_off_n", lang, n=n_off) if n_off else "") + "\n\n"
            + i18n.t("adm.fix_note", lang))

    kb = []
    for s in rows:
        icon = i18n.t("adm.fix_btn_on" if s["excluded"] else "adm.fix_btn_off", lang)
        kb.append([InlineKeyboardButton(f"{_fix_row(s)}  →  {icon}",
                                         callback_data=f"fix:{s['id']}:{symbol or '-'}")])
    kb.append([InlineKeyboardButton(i18n.t("menu.home", lang), callback_data="menu")])
    return head, InlineKeyboardMarkup(kb)


async def cmd_tuzat(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Xato kiritilgan signalni statistikadan olib tashlash (faqat super-admin).

    Raqamlarni QO'LDA tahrirlash ataylab qilinmadi — u statistikani hech kim
    tekshira olmaydigan qo'lyozmaga aylantirardi. Buning o'rniga noto'g'ri
    signalning o'zi hisobdan chiqariladi: qolgan hamma raqam haqiqiy savdo
    ma'lumotidan hisoblanaveradi."""
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    symbol = None
    if ctx.args:
        raw = ctx.args[0]
        found, _ = await resolve_symbol([raw])
        symbol = found or raw.upper()
    text, kb = await _fix_view(ws, symbol, await user_lang(uid))
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def on_fix(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    lang = await user_lang(uid)
    if not is_admin(uid):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return
    _, sid_s, sym = q.data.split(":", 2)
    sig = await db.get_signal(int(sid_s))
    if not sig:
        await q.answer(i18n.t("adm.not_found", lang), show_alert=True)
        return
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws:
        await q.answer(i18n.t("adm.ws_not_found", lang), show_alert=True)
        return

    new_state = not sig["excluded"]
    await db.set_signal_excluded(sig["id"], new_state)

    # Depozit ham to'g'rilanadi: yopilganda unga qo'shilgan pul hisobdan
    # chiqarilganda qaytarib olinadi (aks holda depozit jimgina noto'g'ri
    # bo'lib qolardi), qaytarilganda esa yana qo'shiladi.
    if sig["status"] in ("TP", "SL", "BREAKEVEN") and sig["alloc_amount"] is not None \
            and sig["pnl_pct"] is not None:
        money = float(sig["pnl_pct"]) * lev(sig) / 100 * float(sig["alloc_amount"])
        await db.apply_deposit_delta(ws["id"], -money if new_state else money, is_fut(sig))

    await q.answer(i18n.t("adm.fix_done_off" if new_state else "adm.fix_done_on", lang))
    text, kb = await _fix_view(ws, None if sym == "-" else sym, lang)
    try:
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except Exception:
        pass  # matn o'zgarmasa Telegram xato beradi — muhim emas


async def cmd_qaytar(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Xato sabab (masalan #121'dagi kabi, jonli narxni tekshirmasdan
    qo'lda kiritilgan allaqachon "tegilgan" stop) bir zumda yopilib qolgan
    signalni ACTIVE holatiga qaytaradi (faqat super-admin).
    `tracker.reopen_signal()`ga qarang — raqamlar qo'lda kiritilmaydi,
    hammasi saqlangan tp_hit/tps'dan qat'iy qayta hisoblanadi."""
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    lang = await user_lang(uid)
    if not ctx.args:
        await update.message.reply_text(i18n.t("adm.reopen_usage", lang))
        return
    try:
        sig_id = int(ctx.args[0])
    except ValueError:
        await update.message.reply_text(i18n.t("adm.reopen_nan", lang))
        return
    ev = await tracker.reopen_signal(sig_id)
    if not ev:
        await update.message.reply_text(i18n.t("adm.reopen_gone", lang, sid=sig_id))
        return
    # Depozit ham to'g'rilanadi — `cmd_tuzat`dagi bilan bir xil mantiq:
    # yopilganda unga qo'shilgan/ayirilgan pul endi qaytarib olinadi.
    if ev["alloc_amount"] is not None and ev["prev_pnl"] is not None:
        money = ev["prev_pnl"] * lev(ev) / 100 * ev["alloc_amount"]
        await db.apply_deposit_delta(ev["workspace_id"], -money, is_fut(ev))
    await update.message.reply_text(
        i18n.t("adm.reopen_done", lang, sid=sig_id, sym=html.escape(ev["symbol"])),
        parse_mode=ParseMode.HTML)


def _parse_backfill_time(date_s: str, time_s: str) -> datetime | None:
    """'2026-08-12' / '12.08.2026' + '08:29' (Toshkent vaqti) -> UTC.
    O'tmishda (kamida 10 daqiqa oldin) va 180 kundan eski bo'lmasligi kerak."""
    for fmt in ("%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M"):
        try:
            local = datetime.strptime(f"{date_s} {time_s}", fmt).replace(tzinfo=stats.TZ)
            break
        except ValueError:
            continue
    else:
        return None
    at = local.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if not (now - timedelta(days=180) <= at <= now - timedelta(minutes=10)):
        return None
    return at


async def cmd_eski(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Eski (o'tgan sanada kirilgan) signalni joriy workspace'ga qo'shish (197).
    Faqat egasi/super-admin. Kuzatuv haqiqiy 1m tarixni o'sha vaqtdan qayta
    ko'rib chiqadi (bo'laklab), guruhga eski xabar yubormaydi."""
    uid = update.effective_user.id
    lang = await user_lang(uid)
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not can_manage(uid, ws):
        await update.message.reply_text(i18n.t("man.no_right", lang))
        return
    args = list(ctx.args or [])
    side = None
    amount = None
    for a in list(args):
        if a.upper() in ("LONG", "SHORT"):
            side = a.upper()
            args.remove(a)
        elif "$" in a:
            # Depozitdan ajratilgan summa: `20000$` yoki `$20000`.
            amount = _parse_price(a.replace("$", ""))
            if amount is None or amount <= 0:
                await update.message.reply_text(i18n.t("bf.usage", lang),
                                                parse_mode=ParseMode.HTML)
                return
            args.remove(a)
    if amount is not None and ws["deposit"] is None:
        await update.message.reply_text(i18n.t("bf.no_deposit", lang))
        return
    if len(args) < 6:
        await update.message.reply_text(i18n.t("bf.usage", lang), parse_mode=ParseMode.HTML)
        return
    raw_sym, date_s, time_s = args[0], args[-2], args[-1]
    nums = [_parse_price(x) for x in args[1:-2]]
    if any(n is None or n <= 0 for n in nums) or len(nums) < 3:
        await update.message.reply_text(i18n.t("bf.usage", lang), parse_mode=ParseMode.HTML)
        return
    entry, sl, tps = nums[0], nums[1], nums[2:]
    side = side or ("LONG" if tps[0] > entry else "SHORT")
    ok = (sl < entry and all(t > entry for t in tps)) if side == "LONG" else \
         (sl > entry and all(t < entry for t in tps))
    if not ok:
        await update.message.reply_text(i18n.t("bf.bad_levels", lang))
        return
    at = _parse_backfill_time(date_s, time_s)
    if at is None:
        await update.message.reply_text(i18n.t("bf.bad_date", lang), parse_mode=ParseMode.HTML)
        return
    sym, market = await resolve_symbol([raw_sym])
    if not sym:
        await update.message.reply_text(
            i18n.t("bf.not_found", lang, sym=html.escape(raw_sym)), parse_mode=ParseMode.HTML)
        return
    tps = sorted(tps, reverse=(side == "SHORT"))
    sid = await db.create_backfill_signal(ws["id"], {
        "symbol": sym, "side": side, "entry": entry, "sl": sl, "tps": tps,
        "author_id": uid, "market": market}, at)
    if amount is not None:
        await db.set_signal_allocation(sid, amount, float(ws["deposit"]))
    minutes = (datetime.now(timezone.utc) - at).total_seconds() / 60
    eta = max(1, round(minutes / 500 * config.POLL_SECONDS / 60))
    log.info("Eski signal #%s qo'shildi: ws#%s %s %s %s @ %s (uid=%s)",
             sid, ws["id"], sym, side, entry, at.isoformat(), uid)
    await update.message.reply_text(
        i18n.t("bf.added", lang, sid=sid, sym=html.escape(sym), side=side,
               entry=fmt_price(entry),
               when=at.astimezone(stats.TZ).strftime("%d.%m.%Y %H:%M"), mins=eta)
        + (i18n.t("bf.amount", lang, amt=amount) if amount is not None else ""),
        parse_mode=ParseMode.HTML)


async def cmd_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, update.effective_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(update.effective_user.id)
    async with busy(ctx.bot, update.effective_chat.id):
        text = await stats_view_text(ws, update.effective_user.id, "all", lang=lang,
                                     kind=st_kind(ctx))
    await update.message.reply_text(text, parse_mode=ParseMode.HTML,
                                     reply_markup=stats_nav_kb("all", lang=lang, kind=st_kind(ctx)))


async def cmd_month(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    if not await can_view(ctx.bot, uid, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(uid)
    now = datetime.now(stats.TZ)
    deposit = float(ws["deposit"]) if ws["deposit"] is not None else None
    show_money = can_manage(uid, ws)
    a, b = stats.month_bounds(now.year, now.month)
    title = f"{stats.months(lang)[now.month - 1]} {now.year}"
    cur = await stats.summary(ws["id"], a, b, title,
                               deposit=deposit, show_money=show_money, lang=lang)
    text = cur + "\n\n" + await stats.monthly_table(ws["id"], lang=lang)
    fut = await _fut_report(ws, a, b, title, show_money, lang, with_table=True)
    if fut:
        text = i18n.t("st.kind_spot", lang) + "\n" + text + "\n\n" + fut
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def _fut_report(ws, a, b, title, show_money, lang, with_table=False) -> str | None:
    """228: oylik/yillik hisobotning futures qismi (savdo bo'lmasa None)."""
    with db.stats_kind("fut"):
        if (await db.period_stats(ws["id"], a, b))["total"] == 0:
            return None
        txt = await stats.summary(ws["id"], a, b, title, deposit=kind_deposit(ws, "fut"),
                                  show_money=show_money, lang=lang)
        if with_table:
            txt += "\n\n" + await stats.monthly_table(ws["id"], lang=lang)
    return i18n.t("st.kind_fut", lang) + "\n" + txt


async def cmd_year(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    if not await can_view(ctx.bot, uid, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(uid)
    y = datetime.now(stats.TZ).year
    deposit = float(ws["deposit"]) if ws["deposit"] is not None else None
    show_money = can_manage(uid, ws)
    a, b = stats.year_bounds(y)
    title = i18n.t("st.title_year", lang, y=y)
    text = await stats.summary(ws["id"], a, b, title,
                               deposit=deposit, show_money=show_money, lang=lang)
    fut = await _fut_report(ws, a, b, title, show_money, lang)
    if fut:
        text = i18n.t("st.kind_spot", lang) + "\n" + text + "\n\n" + fut
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_symbols(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, update.effective_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(update.effective_user.id)
    text = await symbols_view_text(ws["id"], None, None, lang, st_kind(ctx))
    await update.message.reply_text(text, parse_mode=ParseMode.HTML,
                                     reply_markup=symbols_nav_kb(None, None, lang))


async def cmd_equity(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, update.effective_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    deposit = kind_deposit(ws, st_kind(ctx))
    lang = await user_lang(update.effective_user.id)
    with db.stats_kind(st_kind(ctx)):
        buf = await stats.equity_chart(ws["id"], deposit, lang=lang)
    if buf is None:
        await update.message.reply_text(i18n.t("eq.too_few", lang),
                                         reply_markup=menu_back_kb(lang))
        return
    async with busy(ctx.bot, update.effective_chat.id):
        await update.message.reply_photo(InputFile(buf, "equity.png"),
                                          reply_markup=menu_back_kb(lang))


async def cmd_open(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    if not await can_view(ctx.bot, update.effective_user.id, ws):
        text, kb = access_denied(ws, await user_lang(update.effective_user.id))
        await update.message.reply_text(text, reply_markup=kb)
        return
    lang = await user_lang(update.effective_user.id)
    async with busy(ctx.bot, update.effective_chat.id):
        text, kb = await open_signals_view(ws, update.effective_user.id, lang, ctx.bot)
    rows = ((list(kb.inline_keyboard) if kb else [])
            + list(menu_back_kb(lang).inline_keyboard))
    await update.message.reply_text(text, parse_mode=ParseMode.HTML,
                                     reply_markup=InlineKeyboardMarkup(rows))


async def cmd_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    lang = await user_lang(update.effective_user.id)
    if not ctx.args:
        await update.message.reply_text(i18n.t("cmd.cancel_usage", lang))
        return
    sig = await db.get_signal(int(ctx.args[0]))
    if not sig:
        await update.message.reply_text(i18n.t("close.not_found", lang),
                                         reply_markup=menu_back_kb(lang))
        return
    ws = await db.get_workspace(sig["workspace_id"])
    if not ws or not await can_manage_signal(ctx.bot, update.effective_user.id, ws, sig):
        return
    ok = await db.cancel_signal(sig["id"])
    await update.message.reply_text(
        i18n.t("cmd.cancel_done" if ok else "cmd.cancel_gone", lang),
        reply_markup=menu_back_kb(lang))


async def cmd_deposit(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if not can_manage(uid, ws):
        await update.message.reply_text(i18n.t("man.no_right", lang))
        return

    if not ctx.args:
        cur = ws["deposit"]
        txt = f"{float(cur):,.2f}" if cur is not None else i18n.t("dep.unset", lang)
        await update.message.reply_text(
            i18n.t("dep.help", lang, name=html.escape(ws["name"]), v=txt,
                   extra=await deposit_extra(ws, lang)),
            parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return

    amount = _parse_price(ctx.args[0])
    if amount is None or amount <= 0:
        await update.message.reply_text(i18n.t("dep.bad_amount", lang))
        return
    await db.set_deposit(ws["id"], amount)
    await update.message.reply_text(i18n.t("dep.updated", lang, v=amount),
                                     parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


def _dep_back_kb(lang) -> InlineKeyboardMarkup:
    """Depozit bo'limidan — tanlov ekraniga qaytish (230)."""
    return InlineKeyboardMarkup([[InlineKeyboardButton(i18n.t("menu.back", lang),
                                                       callback_data="m:deposit")]])


async def fut_deposit_block(ws, lang: str | None) -> str:
    """226: futures depoziti — spotdan ALOHIDA. Bo'sh/band pul ham alohida."""
    fws = wsx(ws, {"leverage": 2})
    if fws["deposit"] is None:
        return i18n.t("fdep.block_unset", lang)
    _dep, busy, free = await free_deposit(fws)
    return (i18n.t("fdep.block", lang, v=float(fws["deposit"]))
            + "\n" + free_lines(free, busy, lang))


async def cmd_fdeposit(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """226: /fdeposit <summa> — futures depozitini o'rnatadi."""
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if not can_manage(uid, ws):
        await update.message.reply_text(i18n.t("man.no_right", lang))
        return
    if not ctx.args:
        await update.message.reply_text(await fut_deposit_block(ws, lang),
                                        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return
    amount = _parse_price(ctx.args[0])
    if amount is None or amount <= 0:
        await update.message.reply_text(i18n.t("dep.bad_amount", lang))
        return
    await db.set_fut_deposit(ws["id"], amount)
    await update.message.reply_text(i18n.t("fdep.updated", lang, v=amount),
                                    parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


async def cmd_public(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if not can_manage(uid, ws):
        await update.message.reply_text(i18n.t("man.no_right", lang))
        return
    if ws["type"] != "group":
        await update.message.reply_text(i18n.t("su.group_ws_only", lang))
        return

    if not ctx.args:
        if not ws["public"]:
            cur = i18n.t("pub.state_off", lang)
        elif ws["public_approved"]:
            cur = i18n.t("pub.state_on", lang)
        else:
            cur = i18n.t("pub.state_wait", lang)
        await update.message.reply_text(
            i18n.t("pub.current", lang, name=html.escape(ws["name"]), state=cur),
            parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
        return

    arg = ctx.args[0].lower()
    if arg not in ("on", "off"):
        await update.message.reply_text(i18n.t("pub.usage", lang))
        return

    if arg == "off":
        await db.set_public(ws["id"], False)
        await update.message.reply_text(i18n.t("pub.off_done", lang),
                                         reply_markup=menu_back_kb(lang))
        return

    await update.message.reply_text(
        await public_enable(ctx, ws, lang),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


async def public_enable(ctx, ws, lang: str | None) -> str:
    """Reytingga chiqarish — /public on va "🏆 Topga chiqarish" tugmasi
    uchun BITTA joy. Avval tasdiqlangan bo'lsa darhol ko'rinadi, aks
    holda moderatorga so'rov ketadi."""
    if ws["is_channel"]:
        # 208: qat'iy qoida — kamida N obunachi. Son shu yerning o'zida
        # yangilanadi; Telegram javob bermasa bazadagi oxirgi qiymat.
        n = await refresh_member_count(ctx.bot, ws["id"], ws["group_chat_id"])
        if n is None:
            n = ws.get("member_count") or 0
        if n < config.TOP_CHANNEL_MIN_MEMBERS:
            return i18n.t("pub.ch_min", lang, n=n, min=config.TOP_CHANNEL_MIN_MEMBERS)
    await db.set_public(ws["id"], True)
    if ws["public_approved"]:
        return i18n.t("pub.on_done", lang)
    await request_public_approval(ctx, ws["id"])
    return i18n.t("pub.requested", lang)


def top_status_view(ws, lang: str | None) -> tuple[str, InlineKeyboardMarkup]:
    """"🏆 Topda" tugmasi bosilganda — joriy holat va boshqaruv."""
    wid = ws["id"]
    state = i18n.t("pub.state_on" if ws["public_approved"] else "pub.state_wait", lang)
    lines = [i18n.t("top.status", lang, name=html.escape(ws["name"]), state=state)]
    if not channel_top_ok(ws):
        lines.append(i18n.t("pub.ch_hidden", lang, n=ws.get("member_count") or 0,
                            min=config.TOP_CHANNEL_MIN_MEMBERS))
    rows = []
    if ws["username"]:
        lines.append(i18n.t("top.join_public", lang, u=ws["username"]))
    elif ws["pm_bot"]:
        lines.append(i18n.t("top.join_pm", lang, bot=ws["pm_bot"]))
        rows.append([InlineKeyboardButton(i18n.t("top.btn_join_off", lang),
                                          callback_data=f"jl:off:{wid}")])
    else:
        lines.append(i18n.t("top.join_none", lang))
        rows.append([InlineKeyboardButton(i18n.t("menu.join_set", lang),
                                          callback_data=f"jl:set:{wid}")])
    rows.append([InlineKeyboardButton(i18n.t("top.btn_off", lang),
                                      callback_data=f"top:off:{wid}")])
    rows.append(back_row(lang))
    return "\n\n".join(lines), InlineKeyboardMarkup(rows)


async def _owned_ws_from_cb(q) -> "tuple[asyncpg.Record | None, str | None]":
    """`top:…:<wid>` / `jl:…:<wid>` — workspace'ni oladi va egaligini
    tekshiradi. Mos bo'lmasa alert chiqarib (None, lang) qaytaradi."""
    lang = await user_lang(q.from_user.id)
    try:
        wid = int(q.data.rsplit(":", 1)[1])
    except ValueError:
        return None, lang
    ws = await db.get_workspace(wid)
    if not ws or ws["type"] != "group" or not can_manage(q.from_user.id, ws):
        await q.answer(i18n.t("man.no_right", lang), show_alert=True)
        return None, lang
    return ws, lang


async def on_detach(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"🔌 Guruhni botdan uzish" (202): avval nima bo'lishini tushuntiruvchi
    tasdiq ekrani, `wsdetok:` bosilgandagina uziladi."""
    q = update.callback_query
    await q.answer()
    ws, lang = await _owned_ws_from_cb(q)
    if not ws:
        return
    if ws["archived"]:
        await _edit_or_reply(q, i18n.t("dt.already", lang), back_kb(lang), html_mode=False)
        return
    ok = "wsdetok:" + str(ws["id"])
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("dt.btn_yes", lang), callback_data=ok)],
        back_row(lang)])
    await _edit_or_reply(
        q, i18n.t("dt.confirm_channel" if ws["is_channel"] else "dt.confirm_group", lang,
                  name=html.escape(ws["name"])), kb)


async def on_detach_ok(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    ws, lang = await _owned_ws_from_cb(q)
    if not ws:
        return
    chat_id = await db.detach_workspace(ws["id"])
    if chat_id is None:      # allaqachon uzilgan (ikki marta bosildi)
        await _edit_or_reply(q, i18n.t("dt.already", lang), menu_back_kb(lang), html_mode=False)
        return
    log.info("Workspace #%s (%s) egasi tomonidan uzildi (uid=%s, chat=%s)",
             ws["id"], ws["name"], q.from_user.id, chat_id)
    left = True
    try:
        await ctx.bot.leave_chat(chat_id)
    except Exception:
        left = False         # bot allaqachon chiqarilgan bo'lishi mumkin
        log.info("Bot #%s chatidan chiqa olmadi (%s)", ws["id"], chat_id)
    if ctx.user_data.get("workspace_id") == ws["id"]:
        ctx.user_data.pop("workspace_id", None)
    await _edit_or_reply(
        q, i18n.t("dt.done", lang, name=html.escape(ws["name"]))
        + ("" if left else "\n\n" + i18n.t("dt.not_left", lang)),
        menu_back_kb(lang))


async def on_top_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"🏆 Topga chiqarish" (183). Reytingda bo'lmasa — bitta bosishda
    chiqaradi (so'rov moderatorga). Reytingda bo'lsa — holat ekrani."""
    q = update.callback_query
    await q.answer()
    ws, lang = await _owned_ws_from_cb(q)
    if not ws:
        return
    action = q.data.split(":")[1]
    if action == "off":
        await db.set_public(ws["id"], False)
        await q.edit_message_text(i18n.t("pub.off_done", lang),
                                  reply_markup=menu_back_kb(lang))
        return
    if not ws["public"]:
        txt = await public_enable(ctx, ws, lang)
        ws = await db.get_workspace(ws["id"])
        rows = [[InlineKeyboardButton(i18n.t("menu.join_set", lang),
                                      callback_data=f"jl:set:{ws['id']}")]] \
            if not ws["username"] and not ws["pm_bot"] else []
        if rows:
            txt += "\n\n" + i18n.t("top.join_none", lang)
        rows.append(back_row(lang))
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML,
                                  reply_markup=InlineKeyboardMarkup(rows))
        return
    text, kb = top_status_view(ws, lang)
    await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb,
                              disable_web_page_preview=True)


async def on_join_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """"🔗 Qo'shilish havolasini qo'yish" — /havola bilan AYNI mantiq
    (faqat Pay Members boti, 182)."""
    q = update.callback_query
    await q.answer()
    ws, lang = await _owned_ws_from_cb(q)
    if not ws:
        return
    off = q.data.split(":")[1] == "off"
    txt = await join_link_apply(ws, off, lang)
    await q.edit_message_text(txt, parse_mode=ParseMode.HTML,
                              reply_markup=menu_back_kb(lang),
                              disable_web_page_preview=True)


# ── /top moderatsiyasi (reytingdagi guruh nomi va havolasi hammaga ko'rinadi) ──

async def _person_line(bot, uid: int) -> list[str]:
    """Moderator uchun bitta odam haqida: bot bazasidagi va Telegram'dagi
    ma'lumot. Har bir manba alohida — biri yiqilsa qolgani ko'rinadi."""
    e = html.escape
    out = []
    u = None
    try:
        u = await db.get_user(uid)
    except Exception:
        log.warning("Moderatsiya: foydalanuvchi o'qilmadi (%s)", uid, exc_info=True)
    full = None
    try:
        full = await bot.get_chat(uid)
    except Exception:
        pass
    username = (full.username if full else None) or (u["username"] if u else None)
    name = " ".join(x for x in ((full.first_name if full else None) or
                                (u["first_name"] if u else None),
                                full.last_name if full else None) if x)
    who = f"@{username}" if username else "—"
    out.append(f"{e(who)} · {e(name or '—')} · ID <code>{uid}</code> · "
               f'<a href="tg://user?id={uid}">profil</a>')
    if full is not None and getattr(full, "bio", None):
        out.append(f"   Bio: <i>{e(full.bio[:200])}</i>")
    if u:
        out.append(f"   Botda: {u['first_seen']:%d.%m.%Y} dan · oxirgi faollik "
                   f"{u['last_seen']:%d.%m.%Y %H:%M}"
                   + (" · 🚫 botni bloklagan" if u["blocked"] else ""))
    else:
        out.append("   Botda: yozuv yo'q (botni hech ishga tushirmagan)")
    return out


async def public_review_text(bot, ws) -> str:
    """/top so'rovi uchun moderator kartochkasi (184).

    Foydalanuvchi: "topga chiqishni xohlayotgan guruh ma'lumotlari
    ko'proq kerak — guruhga qo'shilish imkoniyati va uni yaratgan user
    ma'lumotlari batafsilroq." Shu sabab: guruhning o'zi (tur, a'zolar,
    tavsif, bot holati), faoliyati (signal statistikasi), qo'shilish
    yo'li va Telegram'dagi HAQIQIY yaratuvchi hamda botdagi egasi —
    ular bir odammi yoki yo'qligi aniq yoziladi. Har bir Telegram so'rovi
    alohida himoyalangan: biri yiqilsa, qolgan ma'lumot baribir chiqadi."""
    e = html.escape
    cid = ws["group_chat_id"]
    kind = "kanal" if ws["is_channel"] else "guruh"
    access = f"ochiq (@{ws['username']})" if ws["username"] else "yopiq"
    t = ["🛡 <b>/top reytingiga so'rov</b>", "",
         f"{'📢' if ws['is_channel'] else '👥'} <b>{e(ws['name'])}</b> — {access} {kind}",
         f"   Chat ID: <code>{cid}</code> · botga ulangan: {ws['created_at']:%d.%m.%Y}"]
    icon, health = await group_health(bot, ws)
    t.append(f"   Bot holati: {icon} {health}")
    chat = None
    try:
        chat = await bot.get_chat(cid)
    except Exception:
        pass
    if chat is not None and getattr(chat, "description", None):
        t.append(f"   Tavsif: <i>{e(chat.description[:300])}</i>")

    try:
        st = await db.ws_review_stats(ws["id"])
        wr = st["wins"] / st["closed"] * 100 if st["closed"] else 0
        t += ["", f"📊 Signallar: jami <b>{st['total']}</b> · yopilgan {st['closed']} · "
                  f"WR {wr:.0f}% · natija <b>{float(st['sum_pct']):+.2f}%</b> · "
                  f"ochiq {st['open']}"]
        if st["first_at"]:
            t.append(f"   Birinchi: {st['first_at']:%d.%m.%Y} · oxirgi: "
                     f"{st['last_at']:%d.%m.%Y} · signal bergan odamlar: {st['authors']}")
        t.append(f"   Botdagi kuzatuvchilar: {st['viewers']}")
    except Exception:
        log.warning("Moderatsiya: statistika o'qilmadi (ws=%s)", ws["id"], exc_info=True)

    url = paymembers.join_url(ws)
    t += ["", "🔗 Hammaga ko'rinadigan qo'shilish tugmasi: "
              + (f"<code>{e(url)}</code>" + (" (Pay Members to'lov boti)" if ws["pm_bot"] and not ws["username"] else "")
                 if url else "yo'q")]

    creator_id = None
    try:
        for m in await bot.get_chat_administrators(cid):
            if m.status == "creator":
                creator_id = m.user.id
                break
    except Exception:
        pass
    owner_id = ws["owner_id"]
    t += ["", "🙍 <b>Botdagi egasi</b> (so'rovni yuborgan):"] + await _person_line(bot, owner_id)
    try:
        om = await bot.get_chat_member(cid, owner_id)
        t.append(f"   Guruhdagi roli: {om.status}")
    except Exception:
        pass
    if creator_id is None:
        t.append("👑 Telegram'dagi yaratuvchi: aniqlab bo'lmadi (bot admin emas "
                 "yoki yaratuvchi yashirin)")
    elif creator_id == owner_id:
        t.append("👑 Telegram'dagi yaratuvchi: ✅ shu odamning o'zi")
    else:
        t += ["", "👑 <b>Telegram'dagi yaratuvchi</b> — ⚠️ BOSHQA odam:"] \
            + await _person_line(bot, creator_id)

    t += ["", "Tasdiqlansa, bu nom va havola BARCHA bot foydalanuvchilariga ko'rinadi."]
    return "\n".join(t)


async def request_public_approval(ctx: ContextTypes.DEFAULT_TYPE, wid: int) -> None:
    """Super-adminlarga tasdiq so'rovini yuboradi."""
    ws = await db.get_workspace(wid)
    if not ws:
        return
    txt = await public_review_text(ctx.bot, ws)
    if len(txt) > 4000:
        txt = txt[:3990].rsplit("\n", 1)[0] + "\n…"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🚪 Guruhga kirib ko'rish", callback_data=f"pubjoin:{wid}"),
         InlineKeyboardButton("👤 Egasi — batafsil", callback_data=f"pubusr:{wid}")],
        [InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"pubok:{wid}"),
         InlineKeyboardButton("🚫 Rad etish", callback_data=f"pubno:{wid}")],
    ])
    for admin_id in config.ADMIN_IDS:
        try:
            await ctx.bot.send_message(admin_id, txt, parse_mode=ParseMode.HTML,
                                        reply_markup=kb, disable_web_page_preview=True)
        except Exception:
            log.exception("Tasdiq so'rovi yuborilmadi (admin=%s)", admin_id)


async def on_public_review_extra(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Moderatsiya kartochkasidagi ikki qo'shimcha tugma (faqat super-admin).
    Ikkalasi ham YANGI xabar yuboradi — asl so'rov (tasdiqlash tugmalari
    bilan) joyida qoladi.

    `pubjoin` — moderatorning o'ziga guruhni ko'rib chiqish uchun kirish:
    ochiq bo'lsa ommaviy manzil, yopiq bo'lsa bot BIR MARTALIK (1 kishi,
    24 soat) taklif havolasi yaratadi. Havola faqat so'ralganda yaratiladi
    — har bir so'rovda guruhda keraksiz havolalar to'planib qolmasin.
    `pubusr` — egasining admin paneldagi to'liq kartochkasi."""
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        return
    action, _, raw = q.data.partition(":")
    ws = await db.get_workspace(int(raw))
    if not ws:
        await q.message.reply_text("Guruh topilmadi.")
        return
    if action == "pubusr":
        txt, kb = await _admin_user_card(ctx.bot, ws["owner_id"],
                                         lang=await user_lang(q.from_user.id))
        await q.message.reply_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
        return
    if ws["username"]:
        await q.message.reply_text(f"🚪 Ochiq: https://t.me/{ws['username']}")
        return
    try:
        link = await ctx.bot.create_chat_invite_link(
            ws["group_chat_id"], name="Trade Controller moderatsiya",
            member_limit=1, expire_date=datetime.now(timezone.utc) + timedelta(hours=24))
    except Exception as ex:
        log.warning("Moderator havolasi yaratilmadi (ws=%s): %s", ws["id"], ex)
        await q.message.reply_text(
            "⚠️ Bot taklif havolasi yarata olmadi — unda «foydalanuvchi qo'shish» "
            "huquqi yo'q yoki guruhdan chiqarilgan. Egasidan havola so'rang.")
        return
    await q.message.reply_text(
        f"🚪 <b>{html.escape(ws['name'])}</b> — bir martalik kirish havolasi "
        f"(1 kishi, 24 soat):\n{link.invite_link}",
        parse_mode=ParseMode.HTML, disable_web_page_preview=True)


async def on_public_decision(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        return
    lang = await user_lang(q.from_user.id)
    action, _, raw = q.data.partition(":")
    ws = await db.get_workspace(int(raw))
    if not ws:
        await q.edit_message_text(i18n.t("adm.ws_not_found", lang))
        return

    approved = action == "pubok"
    await db.set_public_approved(ws["id"], approved)
    if not approved:
        await db.set_public(ws["id"], False)

    name = html.escape(ws["name"])
    await q.edit_message_text(
        i18n.t("adm.pub_approved" if approved else "adm.pub_rejected", lang, name=name),
        parse_mode=ParseMode.HTML)

    try:
        olang = await user_lang(ws["owner_id"])
        dm = i18n.t("pub.approved_dm" if approved else "pub.rejected_dm", olang)
        kb = None
        # Yopiq va qo'shilish tugmasi hali yo'q — shu yerning o'zida taklif
        # qilamiz (183): reytingda turib, bosib bo'lmaydigan nom foydasiz.
        if approved and not ws["username"] and not ws["pm_bot"]:
            dm += "\n\n" + i18n.t("top.join_none", olang)
            kb = InlineKeyboardMarkup([[InlineKeyboardButton(
                i18n.t("menu.join_set", olang), callback_data=f"jl:set:{ws['id']}")]])
        await ctx.bot.send_message(ws["owner_id"], dm, parse_mode=ParseMode.HTML,
                                   reply_markup=kb)
    except Exception:
        log.exception("Egaga qaror yuborilmadi (ws=%s)", ws["id"])


async def cmd_pending(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Super-admin: tasdiq kutayotgan guruhlar ro'yxati."""
    if not is_admin(update.effective_user.id):
        return
    lang = await user_lang(update.effective_user.id)
    rows = await db.list_pending_public()
    if not rows:
        await update.message.reply_text(i18n.t("adm.pend_none", lang),
                                         reply_markup=menu_back_kb(lang))
        return
    await update.message.reply_text(i18n.t("adm.pend_n", lang, n=len(rows)),
                                     parse_mode=ParseMode.HTML)
    for ws in rows:
        await request_public_approval(ctx, ws["id"])


# ─────────────────────────── Admin panel ───────────────────────────

def admin_back_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    """"◀️ Admin panel" tugmasi — admin tilida."""
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(i18n.t("adm.back", lang), callback_data="adm:home")]])


def admin_home_kb(lang: str | None = None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("adm.btn_stats", lang), callback_data="adm:stats"),
         InlineKeyboardButton(i18n.t("adm.btn_refs", lang), callback_data="adm:refs")],
        # Guruhlar va signal kanallari ALOHIDA (203) — avval bitta aralash ro'yxat edi.
        [InlineKeyboardButton(i18n.t("adm.btn_groups", lang), callback_data="adm:groups:g"),
         InlineKeyboardButton(i18n.t("adm.btn_sig_channels", lang), callback_data="adm:groups:c")],
        [InlineKeyboardButton(i18n.t("adm.btn_users", lang), callback_data="adm:users:0"),
         InlineKeyboardButton(i18n.t("adm.btn_channels", lang), callback_data="adm:ch")],
        [InlineKeyboardButton(i18n.t("adm.btn_pending", lang), callback_data="adm:pend"),
         InlineKeyboardButton(i18n.t("adm.btn_hashtags", lang), callback_data="adm:mth")],
        [InlineKeyboardButton(i18n.t("adm.btn_tourney", lang), callback_data="adm:tour"),
         InlineKeyboardButton(i18n.t("adm.btn_broadcast", lang), callback_data="adm:bc")],
        [InlineKeyboardButton(i18n.t("adm.btn_pdf_groups", lang), callback_data="adm:pdfg"),
         InlineKeyboardButton(i18n.t("adm.btn_pdf_channels", lang), callback_data="adm:pdfc")],
        [InlineKeyboardButton(i18n.t("adm.btn_pdf_users", lang), callback_data="adm:pdfu"),
         InlineKeyboardButton("📣 Earn vazifalari", callback_data="adm:earn")],
        [InlineKeyboardButton("💳 To'lovlar", callback_data="adm:pay"),
         InlineKeyboardButton("💎 DIP jurnali", callback_data="adm:diplog")],
    ])


def _who(username, first_name, uid) -> str:
    """Foydalanuvchini ko'rsatish uchun eng ma'lumotli nom."""
    if username:
        return f"@{username}"
    return first_name or str(uid)


async def group_health(bot, ws, lang: str | None = None) -> tuple[str, str]:
    """Bot guruhda hali bormi va admin'mi — "bloklash holati" shu yerda
    ko'rinadi. Har bir chaqiruv Telegram'ga so'rov yuboradi, shuning uchun
    faqat admin so'raganda (ro'yxat/karta ochilganda) bajariladi."""
    cid = ws["group_chat_id"]
    if not cid:
        return "⚪", i18n.t("adm.h_no_group", lang)
    try:
        me = await bot.get_chat_member(cid, bot.id)
    except Exception as e:
        return "🚫", i18n.t("adm.h_unreachable", lang, err=type(e).__name__)
    if me.status in ("left", "kicked"):
        return "🚫", i18n.t("adm.h_kicked", lang)
    if me.status != "administrator":
        return "⚠️", i18n.t("adm.h_not_admin", lang)
    try:
        n = await bot.get_chat_member_count(cid)
        return "✅", i18n.t("adm.h_ok_n", lang, n=n)
    except Exception:
        return "✅", i18n.t("adm.h_ok", lang)


def _kind_rows(rows, kind: str):
    """`kind`: 'g' — guruhlar, 'c' — signal kanallari (203)."""
    return [r for r in rows if bool(r["is_channel"]) == (kind == "c")]


async def _admin_groups_view(bot, lang: str | None = None,
                             kind: str = "g") -> tuple[str, InlineKeyboardMarkup]:
    rows = _kind_rows(await db.admin_list_groups(), kind)
    ch = kind == "c"
    if not rows:
        return i18n.t("adm.channels_none" if ch else "adm.groups_none", lang), admin_back_kb(lang)

    active = sum(1 for r in rows if not r["archived"])
    lines = [i18n.t("adm.channels_head" if ch else "adm.groups_head", lang)
             + i18n.t("adm.kind_count", lang, n=active, a=len(rows) - active), ""]
    kb = []
    for ws in rows:
        icon, _ = await group_health(bot, ws, lang)
        arch = " 📦" if ws["archived"] else ""
        name = html.escape(ws["name"])[:28]
        lines.append(f"{icon}{arch} <b>{name}</b> — "
                     + i18n.t("adm.groups_row", lang, n_sig=ws["n_signals"],
                              n_view=ws["n_viewers"]))
        kb.append([InlineKeyboardButton(f"{icon} {ws['name']}"[:40],
                                         callback_data=f"adm:grp:{ws['id']}")])
    lines += ["", i18n.t("adm.groups_legend", lang)]
    kb.append([InlineKeyboardButton(i18n.t("adm.back", lang), callback_data="adm:home")])
    return "\n".join(lines), InlineKeyboardMarkup(kb)


async def _admin_group_card(bot, wid: int,
                             lang: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    rows = await db.admin_list_groups()
    ws = next((r for r in rows if r["id"] == wid), None)
    if not ws:
        return i18n.t("adm.not_found", lang), admin_back_kb(lang)
    icon, health = await group_health(bot, ws, lang)
    kind = "c" if ws["is_channel"] else "g"
    owner = _who(ws["owner_username"], ws["owner_name"], ws["owner_id"])
    dep = f"{float(ws['deposit']):,.2f}" if ws["deposit"] is not None else "—"
    pub = i18n.t("adm.pub_ranked" if ws["public"] and ws["public_approved"]
                 else "adm.pub_waiting" if ws["public"] else "adm.pub_hidden", lang)
    txt = (
        f"{icon} {'📢' if kind == 'c' else '👥'} <b>{html.escape(ws['name'])}</b>\n\n"
        f"{i18n.t('adm.card_state', lang)}: <b>{health}</b>\n"
        f"{i18n.t('adm.card_owner', lang)}: {html.escape(owner)} "
        f"(<code>{ws['owner_id']}</code>)\n"
        f"Chat ID: <code>{ws['group_chat_id'] or ws['detached_chat_id']}</code>\n"
        f"{i18n.t('adm.card_signals', lang)}: <b>{ws['n_signals']}</b> "
        f"({i18n.t('adm.card_closed_n', lang, n=ws['n_closed'])})\n"
        f"{i18n.t('adm.card_viewers', lang)}: {ws['n_viewers']}\n"
        f"{i18n.t('adm.card_deposit', lang)}: {dep}\n"
        f"{i18n.t('adm.card_ranking', lang)}: {pub}\n"
        f"{i18n.t('adm.card_created', lang)}: {ws['created_at']:%d.%m.%Y}"
        + ("\n\n" + i18n.t("adm.card_archived", lang) if ws["archived"] else "")
    )
    act = ((i18n.t("adm.btn_unarchive", lang), f"adm:unarch:{wid}") if ws["archived"]
           else (i18n.t("adm.btn_archive", lang), f"adm:arch:{wid}"))
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(i18n.t("adm.btn_recheck", lang),
                              callback_data=f"adm:grp:{wid}")],
        [InlineKeyboardButton(act[0], callback_data=act[1])],
        [InlineKeyboardButton(i18n.t("adm.back_channels" if kind == "c" else "adm.back_groups", lang),
                              callback_data=f"adm:groups:{kind}")],
    ])
    return txt, kb


async def _admin_users_view(offset: int,
                             lang: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    PER = 8
    total = await db.count_users()
    rows = await db.admin_list_users(PER, offset)
    lines = [i18n.t("adm.users_head", lang, n=total), ""]
    kb = []
    for u in rows:
        badges = []
        if u["has_personal"]:
            badges.append("🧑")
        if u["owned_groups"]:
            badges.append(f"👑{u['owned_groups']}")
        if u["viewer_links"]:
            badges.append(f"👥{u['viewer_links']}")
        if u["invited"]:
            badges.append(f"🎁{u['invited']}")
        if u["blocked"]:
            badges.append("🚫")
        who = _who(u["username"], u["first_name"], u["user_id"])
        lines.append(f"{' '.join(badges) or '·'} {html.escape(who)}")
        kb.append([InlineKeyboardButton(f"{who}"[:40],
                                         callback_data=f"adm:usr:{u['user_id']}")])
    lines += ["", i18n.t("adm.users_legend", lang)]

    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton("◀️", callback_data=f"adm:users:{max(0, offset - PER)}"))
    if offset + PER < total:
        nav.append(InlineKeyboardButton("▶️", callback_data=f"adm:users:{offset + PER}"))
    if nav:
        kb.append(nav)
    kb.append([InlineKeyboardButton(i18n.t("adm.back", lang), callback_data="adm:home")])
    return "\n".join(lines), InlineKeyboardMarkup(kb)


async def _admin_user_card(bot, uid: int, live: bool = False,
                            lang: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    d = await db.admin_user_detail(uid)
    u = d["user"]
    if not u:
        return i18n.t("adm.not_found", lang), admin_back_kb(lang)
    who = _who(u["username"], u["first_name"], uid)
    t = [f"🙍 <b>{html.escape(who)}</b>", f"ID: <code>{uid}</code>", ""]

    personal = [w for w in d["owned"] if w["type"] == "personal"]
    groups = [w for w in d["owned"] if w["type"] == "group"]
    yes_no = i18n.t("adm.u_yes" if personal else "adm.u_no", lang)
    t.append(f"{i18n.t('adm.u_personal', lang)}: {yes_no}")
    if groups:
        t.append(i18n.t("adm.u_owns", lang))
        for w in groups:
            t.append(f"  • {html.escape(w['name'])}" + (" 📦" if w["archived"] else ""))
    else:
        t.append(i18n.t("adm.u_owns_no", lang))

    if d["viewing"]:
        t.append("")
        t.append(i18n.t("adm.u_joined", lang))
        for w in d["viewing"]:
            mark = ""
            if live:
                # Jonli a'zolik tekshiruvi — group_viewers faqat "ulangan"ligini
                # bildiradi, hozir haqiqatan a'zomi yo'qmi Telegram aytadi.
                try:
                    m = await bot.get_chat_member(w["group_chat_id"], uid)
                    mark = (" ✅" if m.status not in ("left", "kicked")
                            else i18n.t("adm.u_not_member", lang))
                except Exception:
                    mark = i18n.t("adm.u_uncheckable", lang)
            t.append(f"  • {html.escape(w['name'])}{mark}")
    else:
        t.append("")
        t.append(i18n.t("adm.u_joined_no", lang))

    t += ["", i18n.t("adm.u_invited", lang, n=d["invited"])]
    if d["invited_by"]:
        t.append(i18n.t("adm.u_invited_by", lang, id=d["invited_by"]))
    t += [f"{i18n.t('adm.u_first', lang)}: {u['first_seen']:%d.%m.%Y}",
          f"{i18n.t('adm.u_last', lang)}: {u['last_seen']:%d.%m.%Y %H:%M}"]

    kb = [[InlineKeyboardButton(i18n.t("adm.btn_live_check", lang),
                                 callback_data=f"adm:usrchk:{uid}")]] if d["viewing"] else []
    kb.append([InlineKeyboardButton(i18n.t("adm.back_users", lang),
                                     callback_data="adm:users:0")])
    return "\n".join(t), InlineKeyboardMarkup(kb)


async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        return
    lang = await user_lang(update.effective_user.id)
    await update.message.reply_text(i18n.t("adm.home", lang), parse_mode=ParseMode.HTML,
                                     reply_markup=admin_home_kb(lang))


async def _admin_stats_text(lang: str | None = None) -> str:
    u = await db.user_stats()
    p = await db.platform_stats()
    return i18n.t(
        "adm.stats", lang, u_total=u["total"], new1=u["new_1d"], new7=u["new_7d"],
        act1=u["act_1d"], act7=u["act_7d"], groups=p["groups"], channels=p["channels"],
        personals=p["personals"], viewers=p["viewers"], pub_ok=p["public_ok"],
        pub_req=p["public_req"], s_all=p["signals_all"], s_open=p["signals_open"],
        s_closed=p["signals_closed"])


async def _admin_refs_text(lang: str | None = None) -> str:
    total, top = await db.referral_stats()
    lines = [i18n.t("adm.refs_head", lang), "",
             i18n.t("adm.refs_total", lang, n=total), ""]
    if not top:
        lines.append(i18n.t("adm.refs_none", lang))
    else:
        lines.append(i18n.t("adm.refs_top", lang))
        for i, r in enumerate(top, 1):
            who = r["username"] and f"@{r['username']}" or (r["first_name"] or str(r["referrer_id"]))
            lines.append(f"{i}. {html.escape(str(who))} — <b>"
                         + i18n.t("adm.refs_n", lang, n=r["n"]) + "</b>")
    return "\n".join(lines)


async def _admin_channels_view(lang: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    chans = await db.list_required_channels()
    if chans:
        lines = [i18n.t("adm.ch_head", lang), "", i18n.t("adm.ch_note", lang), ""]
        for ch in chans:
            name = ch["title"] or ch["username"] or str(ch["chat_id"])
            lines.append(f"• {html.escape(str(name))}")
    else:
        lines = [i18n.t("adm.ch_head", lang), "", i18n.t("adm.ch_none", lang)]
    rows = [[InlineKeyboardButton(
        f"❌ {(ch['title'] or ch['username'] or ch['chat_id'])}"[:40],
        callback_data=f"adm:chdel:{ch['chat_id']}")] for ch in chans]
    rows.append([InlineKeyboardButton(i18n.t("adm.ch_add_btn", lang),
                                       callback_data="adm:chadd")])
    rows.append([InlineKeyboardButton(i18n.t("adm.back", lang), callback_data="adm:home")])
    return "\n".join(lines), InlineKeyboardMarkup(rows)


async def _admin_hashtags_view(lang: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    """MarketTwits'da tikersiz ham "muhim" deb hisoblanadigan qo'shimcha
    #hashtag ro'yxati (masalan #geopolitika) — `_markettwits_symbol()`
    hech qanday tiker topmasa, shu ro'yxat orqali TEXT-ONLY post qilinadi
    (grafiksiz, chunki tiker yo'q)."""
    tags = await db.list_market_hashtags()
    if tags:
        lines = [i18n.t("adm.mth_head", lang), "", i18n.t("adm.mth_note", lang), ""]
        for t in tags:
            lines.append(f"• #{html.escape(t)}")
    else:
        lines = [i18n.t("adm.mth_head", lang), "", i18n.t("adm.mth_none", lang)]
    rows = [[InlineKeyboardButton(f"❌ #{t}"[:40], callback_data=f"adm:mthdel:{t}")]
            for t in tags]
    rows.append([InlineKeyboardButton(i18n.t("adm.mth_add_btn", lang),
                                       callback_data="adm:mthadd")])
    rows.append([InlineKeyboardButton(i18n.t("adm.back", lang), callback_data="adm:home")])
    return "\n".join(lines), InlineKeyboardMarkup(rows)


async def handle_hashtag_add(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin yuborgan matndagi HAR BIR so'zni (bo'shliq/vergul bilan
    ajratilgan, boshidagi # ixtiyoriy) alohida hashtag sifatida qo'shadi —
    bir martada bir nechtasini qo'shish uchun."""
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    raw = (msg.text or "").strip()
    tags = [t.lstrip("#").strip() for t in re.split(r"[,\s]+", raw) if t.strip("#, ")]
    if not tags:
        await msg.reply_text(i18n.t("adm.mth_empty", lang),
                             reply_markup=admin_back_kb(lang))
        return
    for t in tags:
        await db.add_market_hashtag(t.lower())
    txt, kb = await _admin_hashtags_view(lang)
    added = i18n.t("adm.mth_added", lang, tags=", ".join("#" + t for t in tags))
    await msg.reply_text(f"{added}\n\n{txt}",
                         parse_mode=ParseMode.HTML, reply_markup=kb)


async def _admin_earn_view() -> tuple[str, InlineKeyboardMarkup]:
    """293: admin panel — DIP Earn vazifalari: ro'yxat, o'chirish/yoqish, qo'shish."""
    rows = await db.dip_tasks_all()
    now = datetime.now(timezone.utc)
    lines = ["<b>📣 DIP Earn vazifalari</b>", ""]
    kb = []
    if not rows:
        lines.append("Hozircha vazifa yo'q.")
    for r in rows:
        exp = r["expires_at"]
        mark = "⌛️" if (exp is not None and exp <= now) else ("🟢" if r["active"] else "⚪️")
        till = f" · {exp.astimezone(stats.TZ):%d.%m.%Y} gacha" if exp is not None else " · muddatsiz"
        chk = "tekshiriladi" if r["chat_id"] else "tekshirilmaydi"
        lines.append(f"{mark} #{r['id']} {html.escape(r['title'])} — +{float(r['reward']):g} DIP · "
                     f"{r['n']} kishi · {chk}{till}")
        if r["note"]:
            lines.append(f"   <i>{html.escape(r['note'][:80])}</i>")
        kb.append([InlineKeyboardButton(("⏸ O'chirish #" if r["active"] else "▶️ Yoqish #") + str(r["id"]),
                                        callback_data=f"dipt:{'off' if r['active'] else 'on'}:{r['id']}"),
                   InlineKeyboardButton(f"✍️ Izoh #{r['id']}", callback_data=f"adm:earnn:{r['id']}")])
    kb.append([InlineKeyboardButton("➕ Vazifa qo'shish", callback_data="adm:earnadd",
                                    api_kwargs={"style": "success"})])
    kb.append([InlineKeyboardButton("⬅️ Orqaga", callback_data="adm:home")])
    return "\n".join(lines), InlineKeyboardMarkup(kb)


async def handle_earn_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE, st: dict) -> None:
    """293: admin havolani yubordi — kanal/guruh bo'lsa nomi va botning adminligi aniqlanadi."""
    uid = update.effective_user.id
    raw = (update.effective_message.text or "").strip()
    if st.get("stage") == "note":
        st["note"] = raw[:300] or None
        st["stage"] = "reward"
        await update.effective_message.reply_text("Mukofotni tanlang:", reply_markup=_earn_reward_kb())
        return
    if st.get("stage") == "editnote":
        await db.dip_task_set_note(st["id"], None if raw in ("-", "—") else raw[:300])
        txt, kb = await _admin_earn_view()
        await update.effective_message.reply_text("✅ Izoh saqlandi.\n\n" + txt, parse_mode=ParseMode.HTML,
                                                  reply_markup=kb, disable_web_page_preview=True)
        return
    shown, url = _place_target(raw)
    if not url:
        AWAITING_EARN[uid] = st
        await update.effective_message.reply_text("Havolani @username yoki t.me/... ko'rinishida yuboring.")
        return
    title, chat_id, note = shown, None, ""
    if st["kind"] in ("channel", "group"):
        # 299: kanal/guruh — bot admin bo'lishi SHART (obuna tekshirilmasa DIP adolatsiz).
        chat_id, t2, stt = await resolve_task_chat(ctx.bot, raw)
        if not chat_id:
            AWAITING_EARN[uid] = st
            msg = ("❌ Bot bu kanal/guruhda admin emas. Botni admin qiling va havolani qayta yuboring."
                   if stt == "not_admin" else
                   "❌ Kanal/guruh topilmadi. Ochiq @username yoki t.me/... havolasini yuboring "
                   "(yopiq kanal bo'lsa — avval botni admin qiling).")
            await update.effective_message.reply_text(msg)
            return
        title = t2 or shown
        note = "✅ Bot u yerda admin — obuna tekshiriladi."
    st.update(title=title, url=url, chat_id=chat_id, stage="note")
    ctx.user_data["earn_new"] = st
    AWAITING_EARN[uid] = st
    await update.effective_message.reply_text(
        f"<b>{html.escape(title)}</b>\n{html.escape(url)}\n{note}\n\n"
        "✍️ Vazifa izohini yozing — foydalanuvchi nima qilishi kerak "
        "(masalan: «Kanalga obuna bo'ling va xabarlarni kuzating»).",
        parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⏭ Izohsiz", callback_data="adm:earnskip")],
                                           [InlineKeyboardButton("❌ Bekor", callback_data="adm:earn")]]))


def _earn_reward_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"+{n} DIP", callback_data=f"adm:earnr:{n}") for n in (5, 10, 20, 50)],
                                 [InlineKeyboardButton("❌ Bekor", callback_data="adm:earn")]])


async def on_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await q.answer()
        return
    await q.answer()
    action = q.data.split(":", 1)[1]
    lang = await user_lang(q.from_user.id)
    back = admin_back_kb(lang)

    if action == "home":
        await q.edit_message_text(i18n.t("adm.home", lang), parse_mode=ParseMode.HTML,
                                   reply_markup=admin_home_kb(lang))
    elif action in ("pay", "grant") or action.startswith(("payok:", "payno:", "payy:", "payn:", "pl:", "gp:", "gc:")):
        await _admin_pay_action(q, ctx, action)                         # 700
    elif action == "diplog":
        txt, kb = await _admin_diplog_view()
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action == "backup":
        await backup_job(ctx)
    elif action == "earn":
        AWAITING_EARN.pop(q.from_user.id, None)
        txt, kb = await _admin_earn_view()
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
    elif action == "earnadd":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 Kanal", callback_data="adm:earnk:channel"),
             InlineKeyboardButton("👥 Guruh", callback_data="adm:earnk:group")],
            [InlineKeyboardButton("🤖 Bot", callback_data="adm:earnk:bot"),
             InlineKeyboardButton("🔗 Havola", callback_data="adm:earnk:link")],
            [InlineKeyboardButton("⬅️ Orqaga", callback_data="adm:earn")]])
        await q.edit_message_text("<b>➕ Yangi Earn vazifasi</b>\n\nTurini tanlang:", parse_mode=ParseMode.HTML,
                                  reply_markup=kb)
    elif action.startswith("earnk:"):
        kind = action.split(":", 1)[1]
        AWAITING_EARN[q.from_user.id] = {"kind": kind}
        hint = ("Kanal/guruh: @username yoki t.me/... yuboring.\nObuna tekshirilishi uchun botni u yerda admin qiling."
                if kind in ("channel", "group") else "Havolani yuboring (t.me/... yoki https://...).")
        await q.edit_message_text(f"<b>➕ Yangi Earn vazifasi</b>\n\n{hint}", parse_mode=ParseMode.HTML,
                                  reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Bekor", callback_data="adm:earn")]]))
    elif action == "earnskip":
        AWAITING_EARN.pop(q.from_user.id, None)
        st = ctx.user_data.get("earn_new")
        if st:
            st["note"] = None
        await q.edit_message_text("Mukofotni tanlang:", reply_markup=_earn_reward_kb())
    elif action.startswith("earnn:"):
        tid = int(action.split(":", 1)[1])
        AWAITING_EARN[q.from_user.id] = {"stage": "editnote", "id": tid}
        await q.edit_message_text(f"✍️ #{tid} vazifa uchun yangi izohni yozing (o'chirish uchun «-»).",
                                  reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Bekor", callback_data="adm:earn")]]))
    elif action.startswith("earnr:"):
        st = ctx.user_data.get("earn_new")
        if not st:
            txt, kb = await _admin_earn_view()
            await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
            return
        st["reward"] = float(action.split(":", 1)[1])
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("7 kun", callback_data="adm:earnd:7"),
                                    InlineKeyboardButton("30 kun", callback_data="adm:earnd:30"),
                                    InlineKeyboardButton("90 kun", callback_data="adm:earnd:90")],
                                   [InlineKeyboardButton("♾ Muddatsiz", callback_data="adm:earnd:0")],
                                   [InlineKeyboardButton("❌ Bekor", callback_data="adm:earn")]])
        await q.edit_message_text(f"<b>{html.escape(st['title'])}</b> — +{st['reward']:g} DIP\n\nMuddatni tanlang:",
                                  parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action.startswith("earnd:"):
        st = ctx.user_data.pop("earn_new", None)
        if st and st.get("reward"):
            days = int(action.split(":", 1)[1]) or None
            tid = await db.dip_task_add(st["kind"], st["title"], st["url"], st.get("chat_id"), st["reward"], None, days,
                                        st.get("note"))
            await refresh_task_logo(ctx.bot, {"id": tid, "url": st["url"], "chat_id": st.get("chat_id")})
            log.info("Admin Earn vazifasi qo'shdi: #%s %s", tid, st["title"])
        txt, kb = await _admin_earn_view()
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
    elif action == "stats":
        await q.edit_message_text(await _admin_stats_text(lang),
                                   parse_mode=ParseMode.HTML, reply_markup=back)
    elif action == "refs":
        await q.edit_message_text(await _admin_refs_text(lang),
                                   parse_mode=ParseMode.HTML, reply_markup=back)
    elif action == "ch":
        txt, kb = await _admin_channels_view(lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action == "chadd":
        AWAITING_CHANNEL[q.from_user.id] = True
        await q.edit_message_text(i18n.t("adm.ch_add", lang),
                                   parse_mode=ParseMode.HTML, reply_markup=back)
    elif action.startswith("chdel:"):
        await db.remove_required_channel(int(action.split(":", 1)[1]))
        txt, kb = await _admin_channels_view(lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action == "mth":
        txt, kb = await _admin_hashtags_view(lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action == "mthadd":
        AWAITING_HASHTAG[q.from_user.id] = True
        await q.edit_message_text(i18n.t("adm.mth_add", lang),
                                   parse_mode=ParseMode.HTML, reply_markup=back)
    elif action.startswith("mthdel:"):
        await db.remove_market_hashtag(action.split(":", 1)[1])
        txt, kb = await _admin_hashtags_view(lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action == "pend":
        rows = await db.list_pending_public()
        if not rows:
            await q.edit_message_text(i18n.t("adm.pend_none", lang), reply_markup=back)
            return
        await q.edit_message_text(i18n.t("adm.pend_n", lang, n=len(rows)),
                                   parse_mode=ParseMode.HTML, reply_markup=back)
        for ws in rows:
            await request_public_approval(ctx, ws["id"])

    # ── Guruhlar ──
    elif action == "groups" or action.startswith("groups:"):
        kind = "c" if action == "groups:c" else "g"
        await q.edit_message_text(i18n.t("adm.checking_channels" if kind == "c"
                                         else "adm.checking_groups", lang))
        txt, kb = await _admin_groups_view(ctx.bot, lang, kind)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action.startswith("grp:"):
        txt, kb = await _admin_group_card(ctx.bot, int(action.split(":", 1)[1]), lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action.startswith(("arch:", "unarch:")):
        wid = int(action.split(":", 1)[1])
        try:
            await db.set_archived(wid, action.startswith("arch:"))
        except asyncpg.UniqueViolationError:
            # Egasi uzgan guruh (202) boshqa workspace'ga ulangan yoki egada
            # shu turdagi faol guruh bor — qaytarib bo'lmaydi.
            await q.answer(i18n.t("adm.unarch_conflict", lang), show_alert=True)
            return
        txt, kb = await _admin_group_card(ctx.bot, wid, lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)

    # ── Foydalanuvchilar ──
    elif action.startswith("users:"):
        txt, kb = await _admin_users_view(int(action.split(":", 1)[1]), lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action.startswith("usr:"):
        txt, kb = await _admin_user_card(ctx.bot, int(action.split(":", 1)[1]), lang=lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action.startswith("usrchk:"):
        await q.edit_message_text(i18n.t("adm.checking_member", lang))
        txt, kb = await _admin_user_card(ctx.bot, int(action.split(":", 1)[1]),
                                          live=True, lang=lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)

    # ── Broadcast ──
    elif action == "bc":
        await _admin_broadcast_prompt(q, lang)
    elif action == "dfny":                                   # 729
        await q.edit_message_text(await _dfny_go(ctx, q.from_user.id))
    elif action.startswith("rpdf:"):                         # 728: yuborishning o'zi web xizmatida (webapp.recap_pdf_loop)
        k = f"recappdf:{int(action[5:])}"
        first = await db.get_setting(k) == "1"               # ikkinchi bosish qayta boshlamaydi
        if first:
            await db.set_setting(k, "go")
        await q.edit_message_text("Yuborish boshlandi. Tugagach hisobot keladi." if first else "Bu sarxisob allaqachon yuborilgan yoki yuborilyapti.")
    elif action == "bcgo":
        pend = PENDING_BROADCAST.pop(q.from_user.id, None)
        AWAITING_BROADCAST.pop(q.from_user.id, None)
        if not pend:
            await q.edit_message_text(i18n.t("adm.bc_lost", lang), reply_markup=back)
            return
        from_chat, msg_ids = pend
        await _bc_app_save(ctx.bot, q.from_user.id, f"bc:{from_chat}:{msg_ids[0]}")      # 731
        ctx.job_queue.run_once(
            run_broadcast, when=0,
            data={"admin": q.from_user.id, "from_chat": from_chat, "msg_ids": msg_ids})
        await q.edit_message_text(i18n.t("adm.bc_started", lang), reply_markup=back)

    # ── Turnir (185) ──
    elif action == "tour":
        AWAITING_TOURNEY.pop(q.from_user.id, None)
        txt, kb = await _admin_tourney_view(lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
    elif action == "tour:new":
        if tournament.ACTIVE:
            await q.edit_message_text(i18n.t("adm.t_exists", lang), reply_markup=back)
            return
        AWAITING_TOURNEY[q.from_user.id] = True
        await q.edit_message_text(i18n.t("adm.t_ask", lang), parse_mode=ParseMode.HTML,
                                  reply_markup=back)
    elif action.startswith("tour:go:"):
        _, _, dep, days = action.split(":")
        t = await tournament.start(float(dep), int(days), q.from_user.id)
        if not t:
            await q.edit_message_text(i18n.t("adm.t_exists", lang), reply_markup=back)
            return
        await q.edit_message_text(i18n.t("adm.t_started", lang, id=t["id"]), reply_markup=back)
    elif action == "tour:end":
        t = tournament.ACTIVE
        if not t:
            txt, kb = await _admin_tourney_view(lang)
            await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)
            return
        await q.edit_message_text(
            i18n.t("adm.t_end_ask", lang, id=t["id"]),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(i18n.t("adm.t_btn_end_ok", lang),
                                     callback_data=f"adm:tour:endok:{t['id']}"),
                InlineKeyboardButton(i18n.t("adm.t_btn_cancel", lang), callback_data="adm:tour")]]))
    elif action.startswith("tour:endok:"):
        await finish_tourney(ctx.bot, int(action.rsplit(":", 1)[1]))
        txt, kb = await _admin_tourney_view(lang)
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=kb)

    # ── PDF eksport ──
    elif action in ("pdfg", "pdfc", "pdfu"):
        await q.message.reply_text(i18n.t("adm.pdf_making", lang))
        if action in ("pdfg", "pdfc"):
            buf, fname = await _admin_groups_pdf(ctx.bot, lang, "c" if action == "pdfc" else "g")
        else:
            buf, fname = await _admin_users_pdf(lang)
        await q.message.reply_document(InputFile(buf, fname), reply_markup=back)


async def _admin_groups_pdf(bot, lang: str | None = None,
                            kind: str = "g") -> tuple[io.BytesIO, str]:
    rows = _kind_rows(await db.admin_list_groups(), kind)
    ch = kind == "c"
    header = (f"{i18n.t('adm.pdfc_col_channel' if ch else 'adm.pdfg_col_group', lang):<26}"
              f"{i18n.t('adm.pdfg_col_sig', lang):>8}"
              f"{i18n.t('adm.pdfg_col_closed', lang):>10}"
              f"{i18n.t('adm.pdfg_col_view', lang):>9}  "
              f"{i18n.t('adm.pdfg_col_state', lang):<16}")
    lines = []
    n_bad = 0
    state_key = {"✅": "adm.st_ok", "⚠️": "adm.st_notadmin",
                 "🚫": "adm.st_kicked", "⚪": "adm.st_none"}
    for ws in rows:
        # Har guruh uchun BIR marta so'raladi — natija ham qatorga, ham
        # sarlavhadagi hisobga ishlatiladi (ikki marta chaqirilsa Telegram
        # so'rovlari bekorga ikki barobar bo'lardi).
        icon, health = await group_health(bot, ws, lang)
        if icon == "🚫":
            n_bad += 1
        key = state_key.get(icon)
        state = i18n.t(key, lang) if key else health
        if ws["archived"]:
            state += i18n.t("adm.st_archived", lang)
        col = stats.P_GREEN if icon == "✅" and not ws["archived"] else (
            stats.P_RED if icon == "🚫" else stats.P_TXT)
        lines.append((
            f"{ws['name'][:26]:<26}{ws['n_signals']:>8}{ws['n_closed']:>10}"
            f"{ws['n_viewers']:>9}  {state:<16}", col))
    buf = stats.pdf_table_report(
        i18n.t("adm.pdfc_title" if ch else "adm.pdfg_title", lang),
        i18n.t("adm.pdfc_sub" if ch else "adm.pdfg_sub", lang, n=len(rows), bad=n_bad),
        header, lines)
    return buf, f"{'kanallar' if ch else 'guruhlar'}-{datetime.now(stats.TZ):%Y-%m-%d}.pdf"


async def _admin_users_pdf(lang: str | None = None) -> tuple[io.BytesIO, str]:
    total = await db.count_users()
    rows = await db.admin_list_users(limit=10000, offset=0)
    header = (f"{i18n.t('adm.pdfu_col_user', lang):<24}{'ID':>12}  "
              f"{i18n.t('adm.pdfu_col_role', lang):<20}"
              f"{i18n.t('adm.pdfu_col_inv', lang):>7}  "
              f"{i18n.t('adm.pdfu_col_last', lang):<10}")
    lines = []
    for u in rows:
        roles = []
        if u["has_personal"]:
            roles.append(i18n.t("adm.role_personal", lang))
        if u["owned_groups"]:
            roles.append(i18n.t("adm.role_owner", lang, n=u["owned_groups"]))
        if u["viewer_links"]:
            roles.append(i18n.t("adm.role_member", lang, n=u["viewer_links"]))
        who = _who(u["username"], u["first_name"], u["user_id"])
        lines.append((
            f"{who[:24]:<24}{u['user_id']:>12}  {', '.join(roles)[:20]:<20}"
            f"{u['invited']:>7}  {u['last_seen']:%d.%m.%y}", stats.P_TXT))
    buf = stats.pdf_table_report(
        i18n.t("adm.pdfu_title", lang), i18n.t("adm.pdfu_sub", lang, n=total),
        header, lines)
    return buf, f"userlar-{datetime.now(stats.TZ):%Y-%m-%d}.pdf"


# ─────────────────────────── Broadcast ───────────────────────────
# Telegram bir botdan turli odamlarga ~30 xabar/sekund ruxsat beradi. Undan
# tez yuborilsa flood-limit tushadi va bot vaqtincha jazolanadi — shuning
# uchun ataylab sekinroq (20/sek) yuboriladi.
BROADCAST_PER_SEC = 20
_BC_DELAY = 1.0 / BROADCAST_PER_SEC


async def _bc_breakdown(lang: str | None) -> str:
    """212: jami foydalanuvchilardan nechtasiga yozib bo'lmasligi va nega."""
    b = await db.broadcast_breakdown()
    return i18n.t("adm.bc_breakdown", lang, total=b["total"], ok=b["ok"],
                  blocked=b["blocked"], nodm=b["nodm"])


async def _admin_broadcast_prompt(q, lang: str | None = None) -> None:
    AWAITING_BROADCAST[q.from_user.id] = True
    PENDING_BROADCAST.pop(q.from_user.id, None)
    n = len(await db.broadcast_targets())
    await q.edit_message_text(
        i18n.t("adm.bc_prompt", lang, n=n) + "\n\n" + await _bc_breakdown(lang),
        parse_mode=ParseMode.HTML, reply_markup=admin_back_kb(lang))


BC_APP: dict[int, dict] = {}          # 731: admin -> tarqatiladigan xabarning ilova ko'rinishi (matn, rasm, havola)


def _bc_app_take(uid: int, msg) -> None:
    """Xabardan ilova uchun matn, birinchi rasm va birinchi https havola (albomda qismlar qo'shilib boradi)."""
    a = BC_APP.setdefault(uid, {"t": "", "ph": None, "u": ""})
    a["t"] = a["t"] or (msg.text or msg.caption or "").strip()
    if msg.photo and not a["ph"]:
        a["ph"] = next((p for p in reversed(msg.photo) if p.width <= 1280), msg.photo[0]).file_id
    for e, s in {**(msg.parse_entities() or {}), **(msg.parse_caption_entities() or {})}.items():
        u = e.url if e.type == "text_link" else s if e.type == "url" else ""
        if u.startswith("https://") and not a["u"]:
            a["u"] = u


async def _bc_app_save(bot, uid: int, key: str) -> None:
    a = BC_APP.pop(uid, None)
    if not a or not a["t"]:                    # matnsiz video/ovoz — ilovada ko'rsatadigan narsa yo'q
        return
    try:
        img = bytes(await (await bot.get_file(a["ph"])).download_as_bytearray()) if a["ph"] else None
        await db.app_msg_add(key, {"*": a["t"]}, datetime.now(timezone.utc) + timedelta(days=3), url=a["u"], img_b=img)
    except Exception:
        log.exception("Ommaviy xabar ilovalarga yozilmadi")


async def handle_broadcast_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin yuborgan xabarni eslab qolib, tasdiqlashni so'raydi.

    Xabar NUSXALANADI (copy_message) — shuning uchun matn ham, rasm ham,
    formatlash ham o'zgarmasdan boradi va "forwarded from" yozuvi chiqmaydi.
    Tasdiqlash bosqichi ataylab: hammaga yuborilgan xabarni qaytarib
    bo'lmaydi.

    ALBOM (214): qismlar alohida keladi — birinchisi yig'ishni boshlaydi,
    qolganlari `bc_capture` orqali qo'shiladi, oxirgisidan `BC_ALBUM_WAIT`
    soniya o'tgach tasdiqlash so'raladi."""
    msg = update.effective_message
    uid = update.effective_user.id
    BC_APP.pop(uid, None)
    _bc_app_take(uid, msg)
    if msg.media_group_id:
        BC_ALBUM[uid] = {"gid": msg.media_group_id, "chat": msg.chat_id,
                         "ids": [msg.message_id]}
        _bc_album_timer(ctx, uid)
        return
    PENDING_BROADCAST[uid] = (msg.chat_id, [msg.message_id])
    await _bc_ask_confirm(ctx.bot, uid, msg.message_id)


def _bc_album_timer(ctx, uid: int) -> None:
    name = f"bcalbum:{uid}"
    for j in ctx.job_queue.get_jobs_by_name(name):
        j.schedule_removal()
    ctx.job_queue.run_once(_bc_album_ready, BC_ALBUM_WAIT, data=uid, name=name)


async def _bc_album_ready(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    uid = ctx.job.data
    alb = BC_ALBUM.pop(uid, None)
    if not alb:
        return
    ids = sorted(alb["ids"])
    PENDING_BROADCAST[uid] = (alb["chat"], ids)
    await _bc_ask_confirm(ctx.bot, uid, ids[0], parts=len(ids))


async def _bc_ask_confirm(bot, uid: int, reply_to: int, parts: int = 1) -> None:
    lang = await user_lang(uid)
    n = len(await db.broadcast_targets())
    txt = i18n.t("adm.bc_confirm", lang, n=n, sec=max(1, round(n * _BC_DELAY)))
    if parts > 1:
        txt = i18n.t("adm.bc_album", lang, k=parts) + "\n" + txt
    await bot.send_message(
        uid, txt + "\n\n" + await _bc_breakdown(lang),
        parse_mode=ParseMode.HTML, reply_to_message_id=reply_to,
        allow_sending_without_reply=True,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(i18n.t("adm.bc_yes", lang), callback_data="adm:bcgo")],
            [InlineKeyboardButton(i18n.t("adm.bc_no", lang), callback_data="adm:home")],
        ]))


async def bc_capture(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """214: hamma narsadan OLDIN (group=-2) — tarqatish uchun yuborilgan
    xabarni ushlaydi: albom qismlari, video/hujjat/GIF/ovoz (avval faqat
    matn va rasm qabul qilinardi). Boshqa holatda hech narsa qilmaydi."""
    msg = update.effective_message
    user = update.effective_user
    if not msg or not user or not is_admin(user.id):
        return
    uid = user.id
    alb = BC_ALBUM.get(uid)
    if alb and msg.media_group_id and msg.media_group_id == alb["gid"]:
        alb["ids"].append(msg.message_id)
        _bc_app_take(uid, msg)
        _bc_album_timer(ctx, uid)
        raise ApplicationHandlerStop
    if AWAITING_BROADCAST.pop(uid, None):
        await handle_broadcast_input(update, ctx)
        raise ApplicationHandlerStop


async def run_broadcast(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Job sifatida ishlaydi — yuborish uzoq davom etsa ham bot javob
    berishda davom etadi."""
    d = ctx.job.data
    admin_id, from_chat = d["admin"], d["from_chat"]
    msg_ids = d.get("msg_ids") or [d["msg_id"]]
    targets = await db.broadcast_targets()
    sent = blocked = unreach = failed = 0

    async def send(uid: int) -> None:
        if d.get("dfny"):          # 729: matn va tugma odamning o'z tilida; rasm — bir marta yuklangan file_id
            await _dfny_send(ctx.bot, uid, await user_lang(uid), d["dfny"])
            return
        # Albom (214) — `copy_messages` qismlarni BITTA albom qilib nusxalaydi.
        if len(msg_ids) > 1:
            await ctx.bot.copy_messages(uid, from_chat, msg_ids)
            if d.get("after"):     # 356: albom ostidagi tugmali xabar (albomga tugma qo'yib bo'lmaydi)
                await ctx.bot.copy_message(uid, from_chat, d["after"], reply_markup=d.get("markup"))
        else:
            # 253: copy_message tugmani o'zi ko'chirmaydi — alohida beriladi.
            await ctx.bot.copy_message(uid, from_chat, msg_ids[0],
                                       reply_markup=d.get("markup"))

    for uid in targets:
        try:
            await send(uid)
            sent += 1
        except Forbidden:
            # Bot bloklangan yoki chat o'chirilgan — belgilab qo'yamiz, keyingi
            # broadcast'da bekorga urinilmaydi.
            blocked += 1
            await db.mark_blocked(uid)
        except BadRequest as e:
            if "chat not found" in str(e).lower():
                # Botga /start bosmagan (faqat guruhda ko'rilgan) — Telegram
                # bunday odamga bot yozishiga ruxsat bermaydi (201).
                unreach += 1
                await db.mark_unreachable(uid)
            else:
                failed += 1
                log.warning("Broadcast xatosi (uid=%s): %s", uid, e)
        except RetryAfter as e:
            # Flood-limit: kutamiz va SHU odamga qayta urinamiz (tashlab
            # ketmaymiz — aks holda xabar unga yetmay qolardi).
            log.warning("Broadcast flood-limit: %s s", e.retry_after)
            await asyncio.sleep(e.retry_after + 1)
            try:
                await send(uid)
                sent += 1
            except Exception:
                failed += 1
        except Exception:
            failed += 1
            log.exception("Broadcast xatosi (uid=%s)", uid)
        await asyncio.sleep(_BC_DELAY)

    try:
        alang = await user_lang(admin_id)
        await ctx.bot.send_message(
            admin_id,
            i18n.t("adm.bc_done", alang, sent=sent, blocked=blocked, unreach=unreach,
                   failed=failed, total=len(targets)),
            parse_mode=ParseMode.HTML, reply_markup=admin_back_kb(alang))
    except Exception:
        log.exception("Broadcast hisoboti yuborilmadi")


async def handle_channel_add(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin @username yuborgan yoki kanaldan post forward qilgan holat."""
    msg = update.effective_message
    target = None
    origin = getattr(msg, "forward_origin", None)
    origin_chat = getattr(origin, "chat", None) if origin else None
    if origin_chat is not None:
        target = origin_chat.id
    else:
        raw = (msg.text or msg.caption or "").strip().split()
        if raw:
            target = raw[0]

    lang = await user_lang(update.effective_user.id)
    if not target:
        await msg.reply_text(i18n.t("adm.ch_unknown", lang),
                             reply_markup=admin_back_kb(lang))
        return

    try:
        chat = await ctx.bot.get_chat(target)
    except Exception:
        await msg.reply_text(i18n.t("adm.ch_notfound", lang),
                             reply_markup=admin_back_kb(lang))
        return

    # Bot kanalda admin bo'lmasa obunani tekshirib bo'lmaydi va tekshiruv
    # (ataylab) OCHIQ qoladi — ya'ni talab jimgina ishlamaydi. Admin buni
    # bilishi shart, shuning uchun ochiq ogohlantiramiz.
    warn = ""
    try:
        me = await ctx.bot.get_me()
        m = await ctx.bot.get_chat_member(chat.id, me.id)
        if m.status not in ("administrator", "creator"):
            warn = i18n.t("adm.ch_warn_notadmin", lang)
    except Exception:
        warn = i18n.t("adm.ch_warn_unknown", lang)

    await db.add_required_channel(chat.id, chat.title, chat.username)
    await msg.reply_text(
        i18n.t("adm.ch_added", lang,
               name=html.escape(chat.title or str(chat.id))) + warn,
        parse_mode=ParseMode.HTML, reply_markup=admin_back_kb(lang))


async def cmd_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/havola — "Qo'shilish" tugmasini ulash (182-band).

    Egasi endi ixtiyoriy havola KIRITMAYDI: yopiq guruh/kanalga tugma
    faqat Pay Members orqali yaratilgan, shu chatni boshqaradigan to'lov
    botiga qo'yiladi. Buyruq Pay Members API'dan shu botni so'raydi va
    topilsa ulaydi. Ochiq (@nikli) guruh/kanal uchun hech narsa kerak
    emas — tugma ommaviy manzilga avtomatik chiqadi. Guruhni botga
    ulashning o'zi (/setup) avvalgidek bepul va shartsiz."""
    ws = await get_ws_or_prompt(update, ctx)
    if not ws:
        return
    uid = update.effective_user.id
    lang = await user_lang(uid)
    if not can_manage(uid, ws):
        await update.message.reply_text(i18n.t("man.no_right", lang))
        return
    if ws["type"] != "group":
        await update.message.reply_text(i18n.t("su.group_ws_only", lang))
        return

    off = bool(ctx.args) and ctx.args[0].strip().lower() == "off"
    await update.message.reply_text(await join_link_apply(ws, off, lang),
                                     parse_mode=ParseMode.HTML,
                                     reply_markup=menu_back_kb(lang),
                                     disable_web_page_preview=True)


async def join_link_apply(ws, off: bool, lang: str | None) -> str:
    """Qo'shilish tugmasini ulash/o'chirish — /havola va menyudagi
    "🔗" tugmasi uchun BITTA joy. Javob matnini qaytaradi."""
    name = html.escape(ws["name"])
    if off:
        await db.set_pm_bot(ws["id"], None)
        return i18n.t("inv.off_done", lang)
    if ws["username"]:
        return i18n.t("inv.public", lang, name=name, u=ws["username"])
    try:
        bot_name = await paymembers.bot_for_chat(ws["group_chat_id"])
    except paymembers.Unavailable as e:
        log.warning("Pay Members tekshiruvi o'tmadi (ws=%s): %s", ws["id"], e)
        return i18n.t("inv.unavailable", lang)
    await db.set_pm_bot(ws["id"], bot_name)
    if bot_name:
        return i18n.t("inv.linked", lang, name=name, bot=bot_name)
    return i18n.t("inv.need_pm", lang, name=name, url=config.PAYMEMBERS_URL)


async def pm_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Ulangan to'lov botlarini davriy qayta tekshiradi (har 6 soatda).

    Pay Members'da ega loyihasini o'chirsa, to'xtatilsa (suspended) yoki
    guruhni boshqa botga o'tkazsa — tugma ham shunga moslashadi. Platforma
    javob bermasa (`Unavailable`) sikl TO'XTAYDI va hech narsa
    o'zgartirilmaydi: vaqtinchalik uzilish tufayli barcha tugmalar o'chib
    ketmasin."""
    if not config.PAYMEMBERS_API_KEY:
        return
    try:
        rows = await db.pm_linked_workspaces()
    except Exception:
        log.exception("pm_job: bazadan o'qib bo'lmadi")
        return
    for r in rows:
        try:
            bot_name = await paymembers.bot_for_chat(r["group_chat_id"])
        except paymembers.Unavailable as e:
            log.warning("pm_job: Pay Members javob bermadi, sikl to'xtatildi: %s", e)
            return
        if bot_name == r["pm_bot"]:
            continue
        await db.set_pm_bot(r["id"], bot_name)
        if bot_name is None:
            olang = await user_lang(r["owner_id"])
            try:
                await ctx.bot.send_message(
                    r["owner_id"],
                    i18n.t("inv.revoked", olang, name=html.escape(r["name"]),
                           bot=r["pm_bot"]),
                    parse_mode=ParseMode.HTML)
            except Exception:
                log.warning("pm_job: egaga xabar yuborilmadi (ws=%s)", r["id"])


async def cmd_top(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    lang = await user_lang(update.effective_user.id)
    now = datetime.now(stats.TZ)
    a, b = stats.month_bounds(now.year, now.month)
    rows = await db.top_workspaces(a, b, limit=10)
    if not rows:
        await update.message.reply_text(i18n.t("top.empty", lang),
                                         parse_mode=ParseMode.HTML,
                                         reply_markup=menu_back_kb(lang))
        return

    medals = ["🥇", "🥈", "🥉"]
    lines = [i18n.t("top.head", lang, month=stats.months(lang)[now.month - 1],
                    y=now.year), ""]
    for i, r in enumerate(rows):
        medal = medals[i] if i < 3 else f"{i + 1}."
        wr = r["wins"] / r["total"] * 100 if r["total"] else 0
        name = html.escape(r["name"])
        url = paymembers.join_url(r)
        if url:
            name_txt = f'<a href="{html.escape(url, quote=True)}">{name}</a>'
        else:
            name_txt = name
        lines.append(
            f"{medal} <b>{name_txt}</b> — <b>{float(r['sum_pct']):+.2f}%</b> "
            f"({i18n.t('top.trades', lang, n=r['total'])}, {wr:.0f}% WR)")
    # 225: futures — alohida reyting (natija leveraj bilan).
    frows = await db.top_workspaces(a, b, limit=10, futures=True)
    if frows:
        lines += ["", i18n.t("top.fut_head", lang)]
        for i, r in enumerate(frows):
            medal = medals[i] if i < 3 else f"{i + 1}."
            wr = r["wins"] / r["total"] * 100 if r["total"] else 0
            url = paymembers.join_url(r)
            name = html.escape(r["name"])
            name_txt = f'<a href="{html.escape(url, quote=True)}">{name}</a>' if url else name
            lines.append(f"{medal} <b>{name_txt}</b> — <b>{float(r['sum_pct']):+.2f}%</b> "
                         f"({i18n.t('top.trades', lang, n=r['total'])}, {wr:.0f}% WR)")
    lines += ["", i18n.t("top.footer", lang)]
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML,
                                     reply_markup=menu_back_kb(lang))


async def cmd_invite(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    lang = await user_lang(uid)
    bot_username = ctx.bot.username
    count = await db.count_referrals(uid)
    code, link = await referral_token(uid, bot_username)
    link_txt = f"<code>{link}</code>" if link else i18n.t("ref.no_link", lang)
    code_txt = (i18n.t("ref.code_line", lang, code=code) + "\n\n") if code else ""

    rows = []
    if can_pick_ref_code(uid, count):
        rows.append([InlineKeyboardButton(i18n.t("ref.btn_pick", lang),
                                          callback_data="refcode")])
        extra = ""
    else:
        # Chegara ochiq aytiladi: bu maqsad, ya'ni odamni taklif qilishga
        # undaydigan narsa. Yashirin bo'lsa hech kim unga intilmaydi.
        left = config.REF_CUSTOM_MIN - count
        extra = "\n\n" + i18n.t("ref.unlock_hint", lang, left=left)
    rows.append([InlineKeyboardButton(i18n.t("menu.home", lang), callback_data="menu")])

    await update.message.reply_text(
        i18n.t("ref.head", lang) + "\n\n"
        + code_txt
        + i18n.t("ref.link_line", lang, link=link_txt) + "\n\n"
        + i18n.t("ref.count", lang, n=count) + "\n"
        + i18n.t("dip.line", lang, bal=f"{await db.dip_balance(uid):g}", n=f"{config.DIP_PER_REF:g}") + extra,
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(rows))


# Kod uzunligi: 3 dan qisqasi deyarli barcha ma'noli so'zlarni band qilib
# yuborardi, 12 dan uzuni esa kartada sig'maydi va qo'lda terilmaydi.
REF_CODE_MIN, REF_CODE_MAX = 3, 12
REF_CODE_RE = re.compile(r"^[A-Za-z0-9]+$")

# Bot ichida ma'no anglatuvchi so'zlar — ular kod bo'lib ketsa, xabarlarda
# chalkashlik tug'ilardi.
REF_CODE_BANNED = {"REF", "START", "ADMIN", "BOT", "NULL", "NONE", "TEST"}


def can_pick_ref_code(uid: int, referrals: int) -> bool:
    """O'z kodini tanlash huquqi. Super-adminlarda chegara yo'q."""
    return is_admin(uid) or referrals >= config.REF_CUSTOM_MIN


def validate_ref_code(code: str, lang: str | None = None) -> str | None:
    """Xato matni yoki None (hammasi joyida)."""
    if not REF_CODE_RE.match(code):
        return i18n.t("ref.err_charset", lang)
    if not (REF_CODE_MIN <= len(code) <= REF_CODE_MAX):
        return i18n.t("ref.err_len", lang, mn=REF_CODE_MIN, mx=REF_CODE_MAX)
    # FAQAT RAQAMDAN iborat kod MUMKIN EMAS: `cmd_start` `ref_<raqam>`ni
    # ESKI shakl (Telegram id) deb o'qiydi, ya'ni bunday kod hech qachon
    # egasiga bog'lanmasdi va taklif boshqa odamga yozilib ketishi mumkin edi.
    if code.isdigit():
        return i18n.t("ref.err_digits", lang)
    if code.upper() in REF_CODE_BANNED:
        return i18n.t("ref.err_banned", lang)
    return None


async def on_ref_code_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    lang = await user_lang(uid)
    count = await db.count_referrals(uid)
    if not can_pick_ref_code(uid, count):
        await q.answer(i18n.t("ref.locked", lang), show_alert=True)
        return
    await q.answer()
    AWAITING_REF_CODE[uid] = True
    await q.message.reply_text(
        i18n.t("ref.ask_code", lang, mn=REF_CODE_MIN, mx=REF_CODE_MAX),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))


async def handle_ref_code_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> bool:
    """O'z taklif kodi matni. Ishlov berilgan bo'lsa True."""
    uid = update.effective_user.id
    if not AWAITING_REF_CODE.pop(uid, None):
        return False
    msg = update.effective_message
    code = (msg.text or "").strip().lstrip("@")
    lang = await user_lang(uid)

    count = await db.count_referrals(uid)
    if not can_pick_ref_code(uid, count):
        await msg.reply_text(i18n.t("ref.locked", lang), reply_markup=menu_back_kb(lang))
        return True

    err = validate_ref_code(code, lang)
    if err:
        AWAITING_REF_CODE[uid] = True
        await msg.reply_text(i18n.t("ref.retry", lang, err=err))
        return True

    try:
        ok = await db.set_custom_ref_code(uid, code)
    except Exception:
        log.exception("Taklif kodi saqlanmadi (%s)", uid)
        await msg.reply_text(i18n.t("ref.save_failed", lang),
                             reply_markup=menu_back_kb(lang))
        return True

    if not ok:
        AWAITING_REF_CODE[uid] = True
        await msg.reply_text(i18n.t("ref.taken", lang))
        return True

    link = referral_link(code, ctx.bot.username)
    await msg.reply_text(
        i18n.t("ref.changed", lang, code=html.escape(code), link=link),
        parse_mode=ParseMode.HTML, reply_markup=menu_back_kb(lang))
    return True


# ─────────────────────────── News Trade AI ───────────────────────────
# Bozorni qimirlatadigan yangilikni avtomatik topib (news.py), tahlil qilib
# (newsai.py — tarjima/xulosa/filtr/tiker-taxmin), grafik chizib (chart.py)
# alohida kanalga joylaydi. `config.NEWS_CHANNEL_ID` bo'sh bo'lsa butun
# funksiya jimgina o'chiq — job hech narsa qilmaydi.

# Tiker taxmin qilinganda qaysi bozor turida qidirilishi — mavjud resolve()
# funksiyalari orqali TASDIQLANADI (modelning o'zi noto'g'ri taxmin qilishi
# mumkin, shu sabab bu yerda ikkinchi bosqich — tasdiqlash — bor
# bor). Kripto birinchi — News Trade AI'ning asosiy auditoriyasi shu.
NEWS_MARKETS = (("crypto", exchange),)      # 308: Twelve Data (aksiya/forex) olib tashlandi

# Kanalning ochiq (public) username'i — "Do'stlarga yuborish" tugmasi va
# bosh menyudagi "News Trade AI" havolasi shundan foydalanadi. `NEWS_CHANNEL_ID`
# (Railway o'zgaruvchisi) faqat RAQAMLI chat id — postlash uchun yetarli,
# lekin `t.me/...` ochiq havola qurish uchun username kerak (u o'zgarmasa
# kerak, shuning uchun qattiq yozilgan — `mexc_ref_url`dan farqli, bu
# botning o'z identifikatori, tashqi referal havolasi emas).
NEWS_CHANNEL_USERNAME = "newstradeuz"


BOT_USERNAME: str | None = None      # 311: post_init o'rnatadi
MAIN_APP = False                     # 315: BotFather'da "Main Mini App" yoqilganmi (getMe)
_NEWS_LIVE: dict[int, tuple[str | None, str]] = {}   # 315: jonli post — eng so'nggi rasm/matn


def _share_button(message_id: int) -> InlineKeyboardButton:
    """315: "Do'stlarga yuborish" — PnL kartasini ulashgandek: Mini App to'g'ridan-to'g'ri
    ochiladi (`t.me/<bot>?startapp=nws_<id>`, bot chati EMAS), u darhol `shareMessage`
    bilan postning o'zini (rasm + matn + "News Trade'da ochish") chat tanlash oynasiga
    beradi. Taklif havolasi yo'q. Kanal tugmasida `switch_inline_query`/`web_app` ishlamaydi —
    shuning uchun faqat shu yo'l. Botda Main Mini App yoqilmagan bo'lsa — eski usul
    (`t.me/share/url` — post havolasi)."""
    if BOT_USERNAME and MAIN_APP:
        return InlineKeyboardButton("↗️ Do'stlarga yuborish",
                                    url=f"https://t.me/{BOT_USERNAME}?startapp=nws_{int(message_id)}")
    post_url = f"https://t.me/{NEWS_CHANNEL_USERNAME}/{message_id}"
    share_url = "https://t.me/share/url?" + urlencode({"url": post_url})
    return InlineKeyboardButton("↗️ Do'stlarga yuborish", url=share_url)


async def _news_share_save(message_id: int, m) -> None:
    """315: post rasmi (file_id) va matni — ulashish uchun (bazada + jonli xotirada)."""
    if m is None or isinstance(m, bool):
        return
    fid = m.photo[-1].file_id if getattr(m, "photo", None) else None
    body = (m.caption_html if fid else m.text_html) or ""
    _NEWS_LIVE[message_id] = (fid, body)
    try:
        await db.news_share_put(message_id, fid, body)
    except Exception:
        log.warning("News ulashish ma'lumoti saqlanmadi (msg=%s)", message_id, exc_info=True)


async def _app_newsshare(ctx, uid: int, lang, a) -> tuple[bool, str]:
    """315: Mini App (`startapp=nws_<id>`) — postni rasm/matn/tugma bilan ulashishga
    tayyorlaydi (`savePreparedInlineMessage`), ilova `shareMessage` chaqiradi."""
    from telegram import InlineQueryResultCachedPhoto, InlineQueryResultArticle, InputTextMessageContent
    import uuid as _uuid
    try:
        mid = int(json.loads(a["args"] or "{}").get("m") or 0)
    except (ValueError, TypeError):
        mid = 0
    if mid <= 0:
        return False, json.dumps({"code": "bad"})
    hit = _NEWS_LIVE.get(mid)
    if hit is None:
        row = await db.news_share_get(mid)
        hit = (row["file_id"], row["body"]) if row else None
    if hit and hit[1]:
        # Eski postlarda "📰 MarketTwits" sarlavhasi bor — ulashishda olib tashlanadi.
        hit = (hit[0], re.sub(r"^📰 <b>MarketTwits</b>\s*", "", hit[1]))
    post_url = f"https://t.me/{NEWS_CHANNEL_USERNAME}/{mid}"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(i18n.t("nws.open_btn", lang), url=post_url,
                                                     api_kwargs={"style": "success"})]])
    rid = _uuid.uuid4().hex[:32]
    if hit and hit[0]:
        res = InlineQueryResultCachedPhoto(id=rid, photo_file_id=hit[0], caption=hit[1][:1024] or None,
                                           parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        body = (hit[1] if hit else "") or f'📰 <a href="{post_url}">News Trade</a>'
        # 323: matnli post ham, ma'lumoti topilmagan post ham — kanal postining katta
        # ko'rinishi (link preview) bilan, faqat "News Trade" yozuvi qolib ketmasin.
        from telegram import LinkPreviewOptions
        res = InlineQueryResultArticle(id=rid, title="News Trade", reply_markup=kb,
                                       input_message_content=InputTextMessageContent(
                                           body[:4096], parse_mode=ParseMode.HTML,
                                           link_preview_options=None if (hit and hit[1]) else
                                           LinkPreviewOptions(url=post_url, prefer_large_media=True,
                                                              show_above_text=True)))
    try:
        pm = await ctx.bot.save_prepared_inline_message(
            user_id=uid, result=res, allow_user_chats=True, allow_group_chats=True,
            allow_channel_chats=True)
    except Exception as e:
        log.warning("News posti ulashishga tayyorlanmadi (%s): %s", mid, e)
        return False, json.dumps({"url": post_url})
    return True, json.dumps({"id": pm.id, "url": post_url})


async def _add_share_button(bot_, chat_id, message_id: int,
                            buttons: InlineKeyboardMarkup | None, sent=None) -> InlineKeyboardMarkup:
    """Postni yuborgandan KEYIN chaqiriladi — havola `message_id`ga
    bog'liq, u esa faqat `send_photo`/`send_message` qaytargandan so'ng
    ma'lum bo'ladi (tugmani boshidanoq qo'shib bo'lmaydi). Shuning uchun
    avval ODDIY tugmalar bilan postlanadi, so'ng shu funksiya "Do'stlarga
    yuborish"ni qo'shib, xabarni DARHOL tahrirlaydi — foydalanuvchi buni
    sezmaydi (bir necha soniya ham o'tmaydi)."""
    rows = list(buttons.inline_keyboard) if buttons else []
    rows.append([_share_button(message_id)])
    full = InlineKeyboardMarkup(rows)
    # 323: ulashish uchun post ma'lumoti TAHRIRDAN OLDIN yuborilgan xabarning o'zidan —
    # kanal band bo'lganda tahrir TimedOut bo'lib (tugma baribir qo'shilardi), matn
    # saqlanmay, ulashishda faqat "News Trade" havolasi chiqardi.
    if sent is not None:
        await _news_share_save(message_id, sent)
    try:
        try:
            m = await bot_.edit_message_reply_markup(chat_id, message_id, reply_markup=full)
        except (TimedOut, NetworkError):
            await asyncio.sleep(2)
            try:
                m = await bot_.edit_message_reply_markup(chat_id, message_id, reply_markup=full)
            except BadRequest as e:
                if "not modified" not in str(e).lower():     # birinchi urinish o'tgan bo'lsa
                    raise
                m = None
        if m is not None:
            await _news_share_save(message_id, m)
    except Exception:
        log.warning("Do'stlarga yuborish tugmasi qo'shilmadi (msg=%s)", message_id,
                    exc_info=True)
        return buttons if buttons else InlineKeyboardMarkup([])
    return full


async def cmd_ref_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/refhavola — FAQAT super-admin. News Trade AI/surge postlaridagi
    "💹 Savdo qilish" tugmasi uchun MEXC referal havolasini belgilaydi.
    Belgilanmagan bo'lsa tugma umuman ko'rsatilmaydi (referalsiz oddiy
    havola bexosdan postlanib qolmasin)."""
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    lang = await user_lang(update.effective_user.id)
    if not ctx.args:
        cur = await db.get_setting("mexc_ref_url")
        shown = html.escape(cur) if cur else i18n.t("adm.rl_unset", lang)
        await update.message.reply_text(i18n.t("adm.rl_current", lang, cur=shown),
                                         parse_mode=ParseMode.HTML)
        return
    arg = ctx.args[0]
    if arg.lower() == "off":
        await db.set_setting("mexc_ref_url", None)
        await update.message.reply_text(i18n.t("adm.rl_off", lang))
        return
    await db.set_setting("mexc_ref_url", arg)
    await update.message.reply_text(i18n.t("adm.rl_saved", lang, url=html.escape(arg)),
                                    parse_mode=ParseMode.HTML)


async def _resolve_news_symbol(hint: str | None) -> tuple[str | None, str | None]:
    if not hint:
        return None, None
    for market, provider in NEWS_MARKETS:
        try:
            resolved = await provider.resolve(hint)
        except Exception:
            resolved = None
        if resolved:
            return resolved, market
    return None, None


async def _signal_buttons(symbol: str, market: str,
                          bot_username: str | None) -> InlineKeyboardMarkup | None:
    """News Trade AI / surge posti ostidagi tugmalar:
      1. "💹 Savdo qilish" — MEXC referal havolasi (`/refhavola` bilan
         admin belgilaydi; belgilanmagan bo'lsa tugma UMUMAN chiqmaydi —
         referalsiz oddiy havola postlanmaydi). Havolada `{symbol}` bo'lsa
         "BAZA_QUOTE" shaklidagi juftlik bilan almashtiriladi (masalan
         BTC_USDT), bo'lmasa havola o'zgarishsiz ishlatiladi.
      2. "📝 Jurnalga kiritish" — `/start journal_<SYMBOL>` deep-link.
         Bosilganda foydalanuvchi botning shaxsiy chatiga o'tadi va
         tikerni QAYTA YOZMASDAN faqat yo'nalish/narxlarni kiritadi."""
    rows = []
    if market == "crypto":
        ref = await db.get_setting("mexc_ref_url")
        if ref:
            base = symbol[:-len(config.QUOTE)] if symbol.endswith(config.QUOTE) else symbol
            pair = f"{base}_{config.QUOTE}"
            url = ref.replace("{symbol}", pair) if "{symbol}" in ref else ref
            rows.append([InlineKeyboardButton("💹 Savdo qilish", url=url,
                                              api_kwargs={"style": "success"})])
    if bot_username:
        rows.append([InlineKeyboardButton(
            "📝 Jurnalga kiritish", url=f"https://t.me/{bot_username}?start=journal_{symbol}",
            api_kwargs={"style": "primary"})])
    return InlineKeyboardMarkup(rows) if rows else None


async def _process_news_event(ctx: ContextTypes.DEFAULT_TYPE, item: dict) -> None:
    """Bitta topilgan hodisani AI tahlildan o'tkazadi va (loyiqligicha)
    kanalga postlaydi. Har doim bazaga yozadi (post qilinmasa ham) — aks
    holda keyingi skaner siklida xuddi shu hodisa qayta topilib, Claude
    qayta chaqirilardi (bekorga xarajat)."""
    analysis = await newsai.analyze(item["headline_en"], item.get("body_en", ""))
    if analysis is None or not analysis.get("is_market_moving"):
        await db.insert_news_event(
            source=item["source"], external_key=item["external_key"],
            symbol=None, market=None, headline_en=item["headline_en"],
            translation_uz=None, insight_uz=None, event_at=item["event_at"],
            posted=True)
        return

    symbol, market = await _resolve_news_symbol(analysis.get("symbol_hint"))

    eid = await db.insert_news_event(
        source=item["source"], external_key=item["external_key"],
        symbol=symbol, market=market, headline_en=item["headline_en"],
        translation_uz=analysis.get("translation_uz"),
        insight_uz=analysis.get("insight_uz"), event_at=item["event_at"],
        posted=False)
    if eid is None:
        return   # boshqa parallel chaqiruv bu hodisani bizdan oldin yozgan

    caption = (f"📰 <b>{html.escape(analysis.get('insight_uz') or '')}</b>\n\n"
               f"{html.escape(analysis.get('translation_uz') or '')}\n\n"
               f"🔗 <a href=\"{html.escape(item.get('source_url', ''))}\">Asl manba</a>")

    photo, live_pct = None, None
    if symbol:
        try:
            rendered = await _news_render(symbol, market, item["event_at"])
        except Exception:
            log.warning("Yangilik grafigi yasalmadi (%s)", symbol, exc_info=True)
            rendered = None
        if rendered:
            photo, live_pct = rendered

    buttons = await _signal_buttons(symbol, market, ctx.bot.username) if symbol else None
    try:
        if photo:
            sent = await ctx.bot.send_photo(
                config.NEWS_CHANNEL_ID, InputFile(photo, "news.png"),
                caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
        else:
            sent = await ctx.bot.send_message(
                config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                disable_web_page_preview=True, reply_markup=buttons)
    except Exception:
        log.exception("Yangilik kanalga postlanmadi (%s)", item["external_key"])
        return
    # Faqat grafikli xabar jonli yangilanadi (`render_tf` to'ldirilgan bo'lsa
    # `news_live_job` uni "aktiv" deb topadi) — matn-only xabarda yangilanadigan
    # narsa yo'q (tiker topilmagan, ya'ni narx ham kuzatib bo'lmaydi).
    await db.set_news_message(
        eid, sent.message_id, caption,
        render_tf="1m" if (photo and symbol) else None,
        render_label="News" if (photo and symbol) else None)
    await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


async def _news_candles(symbol: str, market: str, event_at: datetime,
                        end_ms: int | None = None, tf: str = "1m",
                        before_ms: int | None = None
                        ) -> tuple[list, int, float] | None:
    """`_news_render()`/hajm portlashi (surge) profilli grafigi uchun
    UMUMIY — shamlarni olib, `news_idx`/`live_pct`ni hisoblaydi, LEKIN
    rasm CHIZMAYDI (chaqiruvchi o'zi `chart.news_chart()` yoki
    `chart.surge_profile_chart()`ni tanlaydi). Sham topilmasa `None`.

    `end_ms=None` — hozirgacha (jonli yangilanishda har safar o'sib
    boradigan oyna)."""
    if before_ms is None:
        before_ms = 60 * chart.TF_MINUTES[tf] * 60_000   # hodisadan OLDIN 60 sham
    event_ms = int(event_at.timestamp() * 1000)
    start_ms = chart.align(event_ms - before_ms, tf)
    if end_ms is None:
        end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    # `limit` butun [start_ms, end_ms] oynasini qamrab olishi SHART — MEXC
    # startTime+endTime ikkalasi berilganda ham natijani `limit`ga qarab
    # START tomondan kesadi (oxirigacha YETMASDAN). Qattiq "200" liq_before_ms
    # kabi keng (4 soat = 240x1m) oynalarda buzilardi: 200 < 240 bo'lgani
    # uchun qaytgan shamlar doim start_ms'dan boshlab, event_at'gacha ham
    # YETMAY qolardi — natija HAR safar bir xil (eskirgan) chiqib, Telegram
    # "message is not modified" deb rad etardi (jonli yangilanish "muzlab
    # qolgan" ko'rinardi). Live oyna (NEWS_LIVE_MINUTES) davomida yana
    # o'sishi mumkinligi uchun ozgina zaxira ham qo'shiladi.
    needed = (end_ms - start_ms) // (chart.TF_MINUTES[tf] * 60_000) \
        + config.NEWS_LIVE_MINUTES // chart.TF_MINUTES[tf] + 10
    limit = min(chart.MAX_CANDLES, max(200, needed))
    candles = await tracker.provider(market).klines(symbol, start_ms, limit=limit,
                                                     tf=tf, end_ms=end_ms)
    if not candles or len(candles) < 3:
        return None
    # `event_ms` va `start_ms` har chaqiriqda BIR XIL bo'lgani uchun
    # (`event_at` o'zgarmaydi), news_idx — demak "kirish" narxi — butun jonli
    # oyna davomida barqaror qoladi: foiz doim aynan shu ONdan hisoblanadi.
    #
    # MUHIM: avval `close_ms`ga ENG YAQIN shamni izlardik — lekin HALI
    # TUGAMAGAN (joriy) sham uchun `close_ms` davr OXIRINI bildiradi (masalan
    # "1d"da BUGUNGI kun oxiri, hali kelmagan — kelajakdagi vaqt), `event_ms`
    # esa deyarli doim HOZIR. Kunning ilk soatlarida "bugun oxiri"gacha bo'lgan
    # masofa "kecha oxiri"gacha bo'lgan masofadan KATTA chiqib, `news_idx`
    # NOTO'G'RI — bir sham OLDINGI (kechagi) sham deb tanlanardi (foydalanuvchi:
    # "bu kechagi kunni xisoblayabtiyu?" — portlash belgisi TACUSDT'ning eng
    # oxirgi emas, undan OLDINGI shamida chiqqan edi). Endi TO'G'RI: `event_ms`
    # qaysi shamning [open_ms, close_ms) oynasiga tushishini qidiramiz — joriy
    # (hali tugamagan) sham uchun ham bu TO'G'RI ishlaydi, chunki `open_ms` allaqachon
    # o'tgan, `close_ms` esa hali kelmagan bo'lsa ham `event_ms` shu oraliqda.
    news_idx = next((i for i, c in enumerate(candles) if c.open_ms <= event_ms < c.close_ms), None)
    if news_idx is None:
        news_idx = min(range(len(candles)), key=lambda i: abs(candles[i].close_ms - event_ms))
    anchor_price = candles[news_idx].close
    live_price = candles[-1].close
    live_pct = (live_price - anchor_price) / anchor_price * 100
    return candles, news_idx, live_pct


async def _news_render(symbol: str, market: str, event_at: datetime,
                       end_ms: int | None = None, tf: str = "1m",
                       before_ms: int | None = None,
                       label: str = "News",
                       marker_color: str | None = None) -> tuple[io.BytesIO, float] | None:
    """`_news_candles()`ning oddiy shamli grafik (`chart.news_chart()`)
    chizuvchi qatlami — News Trade AI (SEC), listing, likvidatsiya kabi
    barcha standart post turlari shuni ishlatadi. `tf`/`before_ms`/`label` —
    standart qiymatlarda ishlatadi (1m, 60 daqiqa oldin, "News");
    `marker_color` — likvidatsiya uchun long/short ustunligiga qarab
    RED/GREEN. Hajm portlashi (surge) esa PROFILLI grafik uchun
    `_news_candles()`ni TO'G'RIDAN-TO'G'RI chaqiradi (bu funksiyani
    chetlab o'tadi) — pastdagi `_process_surge_candidate()`ga qarang."""
    result = await _news_candles(symbol, market, event_at, end_ms=end_ms, tf=tf,
                                 before_ms=before_ms)
    if result is None:
        return None
    candles, news_idx, live_pct = result
    return chart.news_chart(candles, news_idx, symbol, live_pct, label=label,
                            marker_color=marker_color, tf=tf), live_pct


# `asyncio.create_task()` event loop'da faqat KUCHSIZ (weak) referens
# saqlaydi — qaytgan Task obyekti hech qayerda ushlab turilmasa, Python
# uni ISHLASH DAVOMIDA, hech qanday xatosiz, kutilmagan payt yig'ib
# tashlashi (garbage collect) mumkin. Aynan shu sabab jonli yangilanish
# "bitta xabar keldi-yu, keyin umuman yangilanmadi" holatiga tushgan —
# Railway qayta deploy qilinishi emas (bu ham bo'lishi mumkin, lekin
# alohida muammo). Rasmiy tavsiya: qaytgan Task'ni biror joyda kuchli
# referens sifatida saqlash. `_background_tasks` shu maqsadda — vazifa
# tugagach `add_done_callback` orqali o'zi to'plamdan chiqib ketadi.
_background_tasks: set[asyncio.Task] = set()


def _spawn_background(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task


# Butun kanal uchun UMUMIY tezlik cheklovi: bir nechta hodisa parallel
# jonli yangilansa ham, tahrirlashlar orasida kamida NEWS_MIN_EDIT_GAP
# oraliq saqlanadi — aks holda Telegram "flood control" bilan bloklab
# qo'yishi mumkin. Bitta hodisa yolg'iz bo'lsa amalda NEWS_REFRESH_SECONDS
# bilan yangilanadi (foydalanuvchi so'ragan 3-4s), bir nechtasi bo'lsa
# avtomatik ravishda ular orasida almashib-sekinlashadi.
_news_edit_lock = asyncio.Lock()
_news_last_edit = 0.0


async def _paced_media_edit(bot_, chat_id, message_id: int, photo: io.BytesIO,
                            reply_markup: InlineKeyboardMarkup | None = None,
                            caption: str | None = None) -> bool:
    global _news_last_edit
    async with _news_edit_lock:
        wait = _news_last_edit + config.NEWS_MIN_EDIT_GAP - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            # MUHIM: bu yerga tayyor InputFile emas, XOM BytesIO uzatiladi.
            # InputMediaPhoto o'zi ichida parse_file_input(..., attach=True)
            # chaqirib, faylni "attach://" havolasi bilan to'g'ri bog'laydi —
            # lekin FAQAT o'zi bytes/file obyektini o'rasa. Agar oldindan
            # InputFile() bilan o'ralgan bo'lsa, parse_file_input uni
            # o'zgarishsiz qaytaradi va `attach=True` HECH QACHON qo'llanmaydi
            # — natijada Telegram "Can't parse inputmedia: media not found"
            # deb rad etadi (send_photo'da muammo yo'q, chunki u butunlay
            # boshqa yo'l bilan yuklaydi).
            # MUHIM #2: `reply_markup` bermasak, Telegram edit_message_media
            # tugmalarni O'CHIRIB TASHLAYDI (editMessageCaption'dan farqli,
            # bu metodda mavjud klaviatura avtomatik saqlanmaydi) — shuning
            # uchun postdagi tugmalar har safar qayta uzatiladi.
            # MUHIM #3: xuddi shu sabab — `caption` ham `InputMediaPhoto`ning
            # O'ZIGA berilishi kerak, aks holda tagidagi matn (izoh)
            # HAR TAHRIRLASHDA O'CHIRILADI (edit_message_media butun media
            # obyektini — rasm+izoh — YANGISI bilan ALMASHTIRADI, eskisidan
            # HECH NARSA "meros" qilib olinmaydi).
            m = await bot_.edit_message_media(
                chat_id=chat_id, message_id=message_id,
                media=InputMediaPhoto(photo, filename="news.png",
                                      caption=caption, parse_mode=ParseMode.HTML),
                reply_markup=reply_markup)
            ok = True
            # 315: ulashishda eng so'nggi rasm (faqat xotirada — har 4 s bazaga yozilmasin)
            if m is not None and not isinstance(m, bool) and getattr(m, "photo", None):
                _NEWS_LIVE[message_id] = (m.photo[-1].file_id, m.caption_html or caption or "")
        except RetryAfter as e:
            log.info("News jonli yangilanish RetryAfter=%s", e.retry_after)
            await asyncio.sleep(e.retry_after)
            ok = False
        except BadRequest as e:
            # Narx (demak grafik) oxirgi tekshiruvdan beri o'zgarmagan
            # bo'lsa, yangi rasm avvalgisi bilan BAYT-BAYT bir xil chiqadi
            # — Telegram bunday "hech narsa o'zgarmagan" tahrirlashni
            # RAD ETADI. Bu xato emas, ko'rsatilgan tarkib ALLAQACHON
            # yangi — shuning uchun ogohlantirish/traceback bilan
            # loglarni to'ldirmasdan jimgina o'tkazib yuboriladi.
            if "message is not modified" in str(e).lower():
                ok = True
            else:
                log.warning("News xabari tahrirlanmadi (chat=%s msg=%s)",
                           chat_id, message_id, exc_info=True)
                ok = False
        except Exception:
            log.warning("News xabari tahrirlanmadi (chat=%s msg=%s)",
                       chat_id, message_id, exc_info=True)
            ok = False
        _news_last_edit = time.monotonic()
        return ok


# Avvalgi versiya: HAR HODISAGA bitta fon vazifasi (`_live_update`,
# `asyncio.sleep()` sikli bilan) — foydalanuvchi "deploy vaqtida jonli
# yangilanish to'xtab qolyapti, bot ham ishlamayabti" deb xabar berdi.
# Sabab: Railway deploy qilinganda konteyner qayta ishga tushadi — barcha
# XOTIRADAGI fon vazifalari (shu jumladan bu davomida yasalgan
# `_background_tasks`dagi kuchli referenslar ham) YO'QOLADI, chunki
# butun jarayon o'zi qayta boshlanadi.
#
# Yechim: `poll_job`/`tracker.run_once()` signal-kuzatuvi qanday ishlasa
# xuddi shunday — HECH QANDAY holat xotirada saqlanmaydi, hammasi
# `news_events` jadvalida (`caption`/`render_*` ustunlari). Bitta umumiy
# `job_queue` vazifasi (`news_live_job`) har safar bazadan "hali jonli
# oynasi tugamagan" hodisalarni qayta o'qib yangilaydi — konteyner qayta
# ishga tushsa ham, yangi konteyner shunchaki keyingi tikda xuddi shu
# so'rovni bazadan qayta qiladi va DAVOM ETADI (hech narsa yo'qolmaydi).

_NL = {"at": 0.0}   # 674: news_live_job sekin aylanishi haqida oxirgi log vaqti


class _SkipNewsLive(logging.Filter):
    """674: apscheduler «news_live_job … skipped: maximum number of running instances» — zararsiz (oldingi aylanish
    tugamagan, navbatdagisi o'tkazib yuboriladi), lekin har 4 s da WARNING logni to'ldirardi. Boshqa ishlar ogohlantirishi qoladi."""

    def filter(self, r: logging.LogRecord) -> bool:
        m = r.getMessage()
        return not ("news_live_job" in m and "maximum number of running instances" in m)


async def news_live_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    now = datetime.now(timezone.utc)
    try:
        rows = await db.active_live_events(config.NEWS_LIVE_MINUTES)
    except Exception:
        log.exception("Jonli hodisalar ro'yxati olinmadi")
        return
    t0 = time.monotonic()
    try:
        await _news_live_rows(ctx, rows, now)
    finally:
        el = time.monotonic() - t0
        if el > 15 and time.monotonic() - _NL["at"] > 600:      # 674: haqiqiy yukni ko'rish uchun (10 daqiqada bir)
            _NL["at"] = time.monotonic()
            log.info("Jonli yangiliklar: %d ta post %.0f s da yangilandi (oraliq %d s)", len(rows), el,
                     config.NEWS_REFRESH_SECONDS)


async def _news_live_rows(ctx: ContextTypes.DEFAULT_TYPE, rows, now) -> None:

    for row in rows:
        deadline = row["event_at"] + timedelta(minutes=config.NEWS_LIVE_MINUTES)
        # Hajm portlashi (surge) uchun bir marta (post vaqtida) hisoblangan
        # Volume/Volume Delta profili bo'lsa — QAYTA SO'RALMAYDI (MEXC
        # tezlik chegarasiga xavf), bazadan o'qilib qayta ishlatiladi,
        # faqat shamlar/narx yangilanadi.
        profile = None
        if row["profile_data"]:
            try:
                profile = json.loads(row["profile_data"])
            except (TypeError, ValueError):
                log.warning("profile_data o'qib bo'lmadi (%s)", row["symbol"], exc_info=True)
                profile = None

        try:
            if profile:
                result = await _news_candles(
                    row["symbol"], row["market"], row["event_at"],
                    tf=row["render_tf"] or "1d", before_ms=row["render_before_ms"])
                if result is None:
                    continue
                candles, news_idx, live_pct = result
                photo = chart.surge_profile_chart(
                    candles, news_idx, row["symbol"], live_pct,
                    profile["vol_bins"], profile["delta_bins"],
                    profile["bin_lo"], profile["bin_size"],
                    label=row["render_label"] or "Portlash", tf=row["render_tf"])
            else:
                rendered = await _news_render(
                    row["symbol"], row["market"], row["event_at"],
                    tf=row["render_tf"] or "1m", before_ms=row["render_before_ms"],
                    label=row["render_label"] or "News",
                    marker_color=row["render_marker_color"])
                if rendered is None:
                    continue
                photo, live_pct = rendered
        except Exception:
            log.warning("Jonli grafik yasalmadi (%s)", row["symbol"], exc_info=True)
            continue

        buttons = await _signal_buttons(row["symbol"], row["market"], ctx.bot.username)
        kb_rows = list(buttons.inline_keyboard) if buttons else []
        kb_rows.append([_share_button(row["message_id"])])
        buttons = InlineKeyboardMarkup(kb_rows)

        await _paced_media_edit(ctx.bot, config.NEWS_CHANNEL_ID, row["message_id"],
                                photo, buttons, row["caption"])

        if now >= deadline:
            await db.finalize_news_outcome(row["id"], live_pct)


async def news_scan_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    since = datetime.now(timezone.utc) - timedelta(hours=24)

    # Har bir manba ALOHIDA try/except ichida — bittasi vaqtincha ishlamay
    # qolsa (masalan SEC EDGAR javob bermasa) ikkinchisi (Upbit) baribir
    # ishlashda davom etadi, va aksincha.
    items: list[dict] = []
    try:
        items += await news.sec_scan(since)
    except Exception:
        log.exception("SEC skaneri xato")
    try:
        items += await listings.upbit_scan(since)
    except Exception:
        log.exception("Upbit skaneri xato")

    for item in items:
        if await db.news_event_exists(item["external_key"]):
            continue
        try:
            await _process_news_event(ctx, item)
        except Exception:
            log.exception("Yangilik ishlanmadi (%s)", item.get("external_key"))


# ─────────────────────────── Yirik birjalarning yangi listinglari ───────────────────────────
# `listings.exchange_listing_scan()` orqali (cryptocurrencyalerting.com'ning
# haqiqiy JSON API'si, foydalanuvchi topib berdi — avval faqat Binance uchun
# tasdiqlangan, keyin "coinbase va kreken ham shu sayt orqali olish imkoni
# bormi?" so'ralgach, saytning bir xil naqshiga tayanib Coinbase/Kraken ham
# qo'shildi — bular HALI production'da alohida tasdiqlanmagan). AI
# ISHLATILMAYDI — MarketTwits qanday AI'siz bo'lsa xuddi shunday: ma'lumot
# allaqachon tuzilgan (tiker/nom/vaqt), "muhimmi-yo'qmi" filtri kerak emas
# (yangi listing o'zi allaqachon signal), tarjima ham shart emas (shablon
# matn yetarli). Shu sabab `_process_news_event()`dan MUSTAQIL, alohida
# ishlanadi.

EXCHANGE_LISTING_SCANNERS = {
    "Binance": listings.binance_scan,
}


async def _process_exchange_listing(bot_, item: dict) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    external_key = item["external_key"]
    if await db.news_event_exists(external_key):
        return

    exchange_name, code, name = item["exchange"], item["code"], item["name"]
    symbol, market = await _resolve_news_symbol(code)

    headline = f"{name} ({code}) {exchange_name}'da yangi ro'yxatga olindi"
    eid = await db.insert_news_event(
        source=f"{exchange_name.lower()}_listing", external_key=external_key,
        symbol=symbol, market=market, headline_en=headline,
        translation_uz=None, insight_uz=None,
        event_at=item["event_at"], posted=False)
    if eid is None:
        return   # boshqa parallel chaqiruv bu hodisani bizdan oldin yozgan

    title = symbol or code
    caption = (f"🆕 <b>{html.escape(title, quote=False)}</b>\n\n"
              f"{html.escape(name, quote=False)} ({html.escape(code, quote=False)}) "
              f"{html.escape(exchange_name, quote=False)}'da yangi ro'yxatga olindi.")

    # Yangi listing ko'pincha bizning kuzatuvimizdagi birjada (MEXC)
    # HALI yo'q — shunda symbol=None, matn-only post (grafiksiz).
    photo = None
    if symbol:
        try:
            rendered = await _news_render(symbol, market, item["event_at"])
        except Exception:
            log.warning("%s listing grafigi yasalmadi (%s)", exchange_name, symbol, exc_info=True)
            rendered = None
        if rendered:
            photo, _ = rendered

    buttons = await _signal_buttons(symbol, market, bot_.username) if symbol else None
    try:
        if photo:
            sent = await bot_.send_photo(
                config.NEWS_CHANNEL_ID, InputFile(photo, "news.png"),
                caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
        else:
            sent = await bot_.send_message(
                config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                disable_web_page_preview=True, reply_markup=buttons)
    except Exception:
        log.exception("%s listing postlanmadi (%s)", exchange_name, external_key)
        return
    # Faqat grafikli xabar jonli yangilanadi (`render_tf` to'ldirilgan bo'lsa
    # `news_live_job` uni "aktiv" deb topadi va o'zi davriy yangilab turadi —
    # bu yerda alohida fon vazifasi YARATILMAYDI, restart-chidamli DB-asosli
    # mexanizm, `_process_news_event()` bilan bir xil andoza).
    await db.set_news_message(
        eid, sent.message_id, caption,
        render_tf="1m" if (photo and symbol) else None,
        render_label="Listing" if (photo and symbol) else None)
    await _add_share_button(bot_, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


async def binance_listing_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    # Har bir birja ALOHIDA try/except ichida — Coinbase/Kraken
    # endpoint'lari (hali tasdiqlanmagan taxmin) ishlamasa ham, Binance
    # (tasdiqlangan) baribir ishlashda davom etadi.
    items: list[dict] = []
    for exchange_name, scanner in EXCHANGE_LISTING_SCANNERS.items():
        try:
            items += await scanner(since)
        except Exception:
            log.exception("%s listing skaneri xato", exchange_name)
    for item in items:
        try:
            await _process_exchange_listing(ctx.bot, item)
        except Exception:
            log.exception("Listing ishlanmadi (%s)", item.get("external_key"))


# ─────────────────────────── MarketTwits (Telegram userbot) ───────────────────────────
# `tgsource.py` orqali — SEC/Upbit kabi PULL emas, real-vaqtli PUSH manba
# (Telethon userbot yangi xabarni darhol yetkazadi).
#
# AI ISHLATILMAYDI (Anthropic kredit tugagach, foydalanuvchi so'ragan
# arzon/bepul muqobil): filtr o'rniga MarketTwits o'zi deyarli har bir
# postga qo'yadigan #HASHTAG'lardan foydalaniladi — har bir hashtag
# `_resolve_news_symbol()` bilan (xuddi shu funksiya, avval AI symbol_hint
# uchun ishlatilgan) sinaladi; birinchi RESOLVE bo'ladigan tiker "bu post
# savdo-tegishli" mezoni sifatida ishlatiladi. Tikersiz hashtag (masalan
# #geopolitika) ham `db.market_hashtags` orqali admin panelda qo'shilsa —
# grafiksiz, matn-only post qilinadi (chunki chizadigan tiker yo'q).
# Tarjima — AI'siz, `translate.py` (MyMemory, bepul/kalitsiz) orqali.
# Faqat matnda KIRILL harflar bo'lsa tarjima qilinadi (kanal aralash —
# ba'zan inglizcha/o'zbekcha postlar ham bo'ladi, ularni "ru->uz" juftligi
# orqali qayta tarjima qilish natijani buzardi). Bu SEC/Upbit quvuridan
# (`_process_news_event`, AI tahlilga bog'liq) butunlay MUSTAQIL — ular
# hali ham AI kerak, faqat MarketTwits AI'siz.
_HASHTAG_RE = re.compile(r"#(\w+)")
_CYRILLIC_RE = re.compile(r"[а-яА-ЯёЁ]")


async def _markettwits_symbol(text: str) -> tuple[str | None, str | None]:
    """Faqat BIRINCHI hashtag tekshiriladi — MarketTwits doim asosiy
    tikerni birinchi qo'yadi, keyingilari mavzu-teglar (masalan
    "#hisobot", "#geopolitika"). Avval HAMMA hashtagni ketma-ket sinash
    xato chiqargan edi: birinchi tiker (masalan "#BE" — Bloom Energy)
    vaqtinchalik xato (Twelve Data tezlik chegarasi) sabab RESOLVE
    bo'lmay qolsa, ikkinchi, ALOQASIZ hashtag ("#cot") tasodifan boshqa
    (kripto) tikerga to'g'ri kelib, NOTO'G'RI grafik chizilardi
    (foydalanuvchi production'da tasdiqladi: "COTUSDT" chiqqan, aslida
    Bloom Energy haqida edi). Endi mos kelmasa — post umuman
    qilinmaydi, noto'g'ri grafik chizilishidan ko'ra shu yaxshiroq."""
    tags = _HASHTAG_RE.findall(text)
    if not tags:
        return None, None
    return await _resolve_news_symbol(tags[0])


async def _markettwits_matches_topic(text: str) -> bool:
    """Tikerga bog'liq bo'lmagan, lekin admin panelda "muhim" deb
    belgilangan #hashtaglardan biri postda bormi (masalan #geopolitika)."""
    tags = {t.lower() for t in _HASHTAG_RE.findall(text)}
    if not tags:
        return False
    curated = await db.list_market_hashtags()
    return any(c.lower() in tags for c in curated)


async def _send_news_post(bot_, caption: str, photo, buttons, key: str):
    """News kanaliga post — vaqtinchalik xatoda QAYTA URINADI.

    Sabab production'dan (10:42): MarketTwits bir vaqtda 7 ta xabar
    yuborgan, ustiga `news_live_job` har 4 soniyada tahrirlaydi —
    Telegram tezlik chegarasiga urilgan (`RetryAfter=6`) va bitta post
    `TimedOut` bilan yiqilgan. Bitta urinish yetarli emas ekan.

    `None` qaytarsa — post CHIQMADI, chaqiruvchi hodisa qatorini
    o'chirishi kerak (aks holda xabar boshqa hech qachon urinilmaydi)."""
    for attempt in range(3):
        try:
            if photo:
                photo.seek(0)
                return await bot_.send_photo(
                    config.NEWS_CHANNEL_ID, InputFile(photo, "news.png"),
                    caption=caption, parse_mode=ParseMode.HTML,
                    reply_markup=buttons)
            return await bot_.send_message(
                config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                disable_web_page_preview=True, reply_markup=buttons)
        except RetryAfter as exc:
            wait = float(getattr(exc, "retry_after", 5)) + 1
        except (TimedOut, NetworkError):
            wait = 3 * (attempt + 1)
        except Exception:
            # Doimiy xato (noto'g'ri HTML, huquq yo'q) — qayta urinish
            # yordam bermaydi.
            log.exception("News posti yuborilmadi (%s)", key)
            return None
        if attempt == 2:
            log.error("News posti 3 urinishdan keyin ham yuborilmadi (%s)", key)
            return None
        log.info("News posti qayta urinadi (%s), %.0fs kutamiz", key, wait)
        await asyncio.sleep(wait)
    return None


async def _process_markettwits_message(bot_, channel: str, msg_id: int,
                                       text: str, event_at: datetime) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    if event_at.tzinfo is None:
        event_at = event_at.replace(tzinfo=timezone.utc)
    external_key = f"markettwits:{channel}:{msg_id}"
    if await db.news_event_exists(external_key):
        return

    if "🇷🇺" in text:
        log.info("MarketTwits: 🇷🇺 bayroq — o'tkazib yuborildi (%s)", external_key)
        # Foydalanuvchi: "Rossiya bayrog'i bor xabarlar kelmasin" — Rossiya
        # iqtisodiyoti bilan bog'liq postlar butunlay o'tkazib yuboriladi
        # (tiker/hashtag mos kelsa ham — masalan "#T" MOEX'dagi rus
        # kompaniyasi bo'lsa ham, tasodifan AT&T (NYSE: T)ga o'xshab
        # RESOLVE bo'lib qolgan holatlar shu bilan ham oldi olinadi).
        await db.insert_news_event(
            source="markettwits", external_key=external_key, symbol=None, market=None,
            headline_en=text[:2000], translation_uz=None, insight_uz=None,
            event_at=event_at, posted=True)
        return

    symbol, market = await _markettwits_symbol(text)
    if not symbol and not await _markettwits_matches_topic(text):
        log.info("MarketTwits: tanish tiker/hashtag yo'q — o'tkazib "
                 "yuborildi (%s)", external_key)
        # Tanish (RESOLVE bo'ladigan) hashtag YO'Q va admin belgilagan
        # qo'shimcha #hashtaglardan biri ham YO'Q — bu bizning AI'siz
        # filtr: faqat shu ikkisidan biriga mos postlar o'tadi.
        await db.insert_news_event(
            source="markettwits", external_key=external_key, symbol=None, market=None,
            headline_en=text[:2000], translation_uz=None, insight_uz=None,
            event_at=event_at, posted=True)
        return

    # Hashtaglar matndan ajratib olinadi — ikki sabab: (1) TARJIMA
    # QILINMAYDI, birga tarjima qilinsa (masalan "#новости" so'z bilan
    # aralashib) natija chalkash chiqardi (foydalanuvchi tasdiqladi:
    # "#xabar berish" kabi noto'g'ri chiqqan); (2) captionga UMUMAN
    # QAYTARILMAYDI — sarlavhada aktiv nomi (masalan "BTCUSDT") allaqachon
    # ko'rinadi, hashtaglar shunchaki ortiqcha/qatorni to'ldirar edi
    # (foydalanuvchi: "hashtaglar ham bor ko'payib ketyabti").
    body = _HASHTAG_RE.sub("", text).strip()
    display_body = body
    source_url = f"https://t.me/{channel}/{msg_id}"
    if _CYRILLIC_RE.search(body):
        display_body = await translate.to_uz(body)
        # ⚠️ Tarjima bo'lmasa ASL (RUSCHA) matnga QAYTILMAYDI — kanalga
        # faqat o'zbekcha matn chiqadi (foydalanuvchi talabi).
        #
        # Lekin postni BUTUNLAY tashlab yuborish ham noto'g'ri bo'lib
        # chiqdi: tarjimon tez-tez yiqilgani sabab kanal butunlay jim
        # qoldi (foydalanuvchi: "News trade ai kanaliga umuman xabar
        # kelmayabti"). Shuning uchun o'rta yo'l — matnsiz, TO'LIQ
        # O'ZBEKCHA qisqa post va asl xabarga havola. Grafik va tugmalar
        # o'z joyida qoladi, ya'ni post baribir foydali: qaysi aktivda
        # yangilik borligi ko'rinadi, matnni xohlagan havoladan o'qiydi.
        if not display_body:
            log.warning("MarketTwits posti tarjima qilinmadi — havola "
                        "bilan postlanadi (%s)", external_key)
            display_body = None

    eid = await db.insert_news_event(
        source="markettwits", external_key=external_key, symbol=symbol, market=market,
        headline_en=text[:2000],
        translation_uz=(display_body[:2000]
                        if display_body and display_body != body else None),
        insight_uz=None, event_at=event_at, posted=False)
    if eid is None:
        return   # boshqa parallel chaqiruv bu hodisani bizdan oldin yozgan

    # Tiker yo'q bo'lsa sarlavha QO'YILMAYDI — manba nomi ("MarketTwits")
    # postda ko'rinmasin, faqat xabarning o'zi (foydalanuvchi talabi).
    title = symbol
    head = f"📰 <b>{html.escape(title, quote=False)}</b>\n\n" if title else ""
    # `quote=False` — Telegram HTML rejimida bu oddiy matn (atribut emas),
    # standart `html.escape()` esa '/" belgilarni ham `&#x27;`/`&quot;`ga
    # aylantirardi — Telegram buni ORQAGA parafrazamaydi (xuddi `&#10;`
    # xatosi kabi, foydalanuvchi production'da tasdiqladi), xom holda
    # ko'rinib qolardi.
    if display_body:
        caption = head + html.escape(display_body[:1000], quote=False)
    else:
        # Tarjima bo'lmagan holat — matn YO'Q, faqat o'zbekcha izoh va
        # asl xabarga havola (yuqoridagi izohga qarang).
        caption = (head + ("" if head else "📰 ") + "Yangi bozor xabari chiqdi.\n"
                   f"🔗 <a href=\"{html.escape(source_url)}\">Asl xabarni o'qish</a>")

    # Tiker topilmasa (faqat mavzu-hashtag orqali o'tgan bo'lsa) chizadigan
    # narsa yo'q — matn-only post, jonli yangilanishsiz (narx kuzatilmaydi).
    photo, live_pct = None, None
    if symbol:
        try:
            rendered = await _news_render(symbol, market, event_at)
        except Exception:
            log.warning("MarketTwits grafigi yasalmadi (%s)", symbol, exc_info=True)
            rendered = None
        if rendered:
            photo, live_pct = rendered

    buttons = await _signal_buttons(symbol, market, bot_.username) if symbol else None
    sent = await _send_news_post(bot_, caption, photo, buttons, external_key)
    if sent is None:
        # Hodisa qatori O'CHIRILADI. `news_event_exists()` `posted` ga
        # qaramaydi, ya'ni qator qolsa bu xabar "ko'rib chiqilgan"
        # hisoblanib boshqa hech qachon postlanmasdi — MarketTwits
        # tinglovchisi esa eski xabarni qayta yubormaydi.
        await db.delete_news_event(eid)
        return
    log.info("News Trade: post yuborildi (%s, tiker=%s, tarjima=%s, grafik=%s)",
             external_key, symbol or "-", "bor" if display_body else "YO'Q",
             "bor" if photo else "yo'q")
    await db.set_news_message(
        eid, sent.message_id, caption,
        render_tf="1m" if (photo and symbol) else None,
        render_label="News" if (photo and symbol) else None)
    await _add_share_button(bot_, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


_markettwits_started = False


async def _start_markettwits_listener(bot_) -> None:
    """Login qilingan bo'lsa (`/tg_login` orqali) tinglovchini fon
    vazifasi sifatida ishga tushiradi. Idempotent — ikki marta
    chaqirilsa (masalan `/tg_code` muvaffaqiyatli bo'lgach QAYTA
    chaqirilganda) ikkinchi marta hech narsa qilmaydi."""
    global _markettwits_started
    if _markettwits_started or not tgsource.enabled():
        return
    if not await tgsource.is_authorized():
        return
    _markettwits_started = True
    _spawn_background(tgsource.start_listener(
        lambda ch, mid, text, dt: _process_markettwits_message(bot_, ch, mid, text, dt)))


# ─────────────────────────── Iqtisodiy taqvim ───────────────────────────
# Har kuni `ECON_DIGEST_HOUR`da AQSH makro yangiliklari ro'yxati, har bir
# hodisadan `ECON_REMIND_MINUTES` oldin eslatma. Xuddi News Trade AI kabi
# NEWS_CHANNEL_ID kanaliga postlanadi.

# Manba (Forex Factory) kuniga bir necha marta so'raladigan darajada
# tez-tez o'zgarmaydi (haftalik jadval), shuning uchun natija bir muddat
# keshlanadi — bu ham manbaning o'zi qo'ygan tezlik chegarasini
# hurmat qiladi (5 daqiqada 2 so'rov), ham har 60 soniyalik `econ_job`
# tsiklida bekorga tarmoqqa chiqmaydi.
_econ_cache: list[dict] = []
_econ_cache_at = 0.0
_econ_cache_ok = True
ECON_CACHE_TTL = 1800          # 30 daqiqa — MUVAFFAQIYATLI yangilanishdan keyin
# Manba vaqti-vaqti bilan 429 (tezlik chegarasi) qaytarishi mumkin (Railway'ning
# umumiy IP hududi sababli, boshqa bepul manbalarda ham ko'rilgan — CLAUDE.md
# #107ga qarang). Bunday holatda TO'LIQ 30 daqiqa kutish xavfli: aynan
# "actual" natija chiqqan payt shu muvaffaqiyatsiz tsiklga to'g'ri kelib
# qolsa, keyingi tekshiruv yarim soatgacha kechikardi. Shu sabab
# muvaffaqiyatsizlikdan keyin ANCHA qisqaroq (5 daqiqa) kutib qayta uriniladi.
ECON_CACHE_RETRY_TTL = 300     # 5 daqiqa — MUVAFFAQIYATSIZLIKDAN keyin


async def _econ_events_cached() -> list[dict]:
    global _econ_cache, _econ_cache_at, _econ_cache_ok
    ttl = ECON_CACHE_TTL if _econ_cache_ok else ECON_CACHE_RETRY_TTL
    if time.monotonic() - _econ_cache_at > ttl:
        fresh = await econcalendar.fetch_week()
        _econ_cache_ok = bool(fresh)
        if fresh:
            _econ_cache = fresh
        # Bo'sh javob ESKI keshni O'CHIRMAYDI — manba vaqtincha ishlamay
        # qolsa ham eslatmalar butunlay yo'qolib qolmasin.
        _econ_cache_at = time.monotonic()
    return _econ_cache


def _flag_country(code: str) -> str:
    return "🇺🇸" if code == "USD" else code


def _econ_digest_text(events: list[dict], now_local: datetime) -> str:
    off_h = int(now_local.utcoffset().total_seconds() // 3600)
    head = (f"📅 <b>Iqtisodiy taqvim {now_local:%d.%m.%Y}</b>\n"
            f"Hozirgi vaqt: {now_local:%H:%M} (GMT{off_h:+d})\n")
    if not events:
        return head + "\nBugun AQSH bo'yicha muhim iqtisodiy yangilik yo'q."
    lines = [head]
    for e in sorted(events, key=lambda e: e["when"]):
        t = e["when"].astimezone(stats.TZ)
        # Sarlavha manbadan INGLIZCHA keladi — kanalga faqat o'zbekcha
        # chiqishi kerak (foydalanuvchi talabi), shuning uchun o'giriladi.
        # `quote=False` — o'zbekcha sarlavhalarda apostrof ko'p, standart
        # `html.escape()` esa uni `&#x27;`ga aylantiradi va Telegram buni
        # ORQAGA o'girmaydi (xom holda ko'rinib qoladi) — MarketTwits
        # captionidagi bilan AYNI sabab.
        lines.append(f"\n{t:%H:%M}: {_flag_country('USD')} "
                     f"{html.escape(econcalendar.title_uz(e['title']), quote=False)}")
    return "".join(lines)


def _econ_remind_text(group: list[dict]) -> str:
    lines = [f"⏰ <b>Diqqat, {config.ECON_REMIND_MINUTES} daqiqa keyin:</b>"]
    for e in group:
        lines.append(f"{_flag_country('USD')} "
                     f"{html.escape(econcalendar.title_uz(e['title']), quote=False)}")
    return "\n".join(lines)


async def econ_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    events = await _econ_events_cached()
    now = datetime.now(timezone.utc)
    now_local = now.astimezone(stats.TZ)

    # 1) Kunlik ro'yxat — soat ECON_DIGEST_HOUR bo'lgan har bir tekshiruvda
    # urinadi, lekin `econ_mark_sent` bir kunda faqat BIRINCHISIGA ruxsat
    # beradi (digest_job'dagi digest_hour/digest_last andozasi bilan bir xil).
    today_key = now_local.strftime("%Y-%m-%d")
    if now_local.hour == config.ECON_DIGEST_HOUR and not await db.econ_sent("digest", today_key):
        # Kunni AVVAL belgilaymiz — yuborish yiqilsa ham keyingi tsiklda
        # qayta urinib kanalni ikki marta bezovta qilmasin.
        await db.econ_mark_sent("digest", today_key)
        todays = [e for e in events if e["when"].astimezone(stats.TZ).date() == now_local.date()]
        try:
            await ctx.bot.send_message(
                config.NEWS_CHANNEL_ID, _econ_digest_text(todays, now_local),
                parse_mode=ParseMode.HTML)
        except Exception:
            log.exception("Iqtisodiy taqvim digest yuborilmadi")

    # 2) Eslatmalar — bir xil vaqtdagi hodisalar BITTA xabarda birlashadi
    # (masalan ikkita PMI bir vaqtda chiqsa, ikkita alohida xabar emas).
    due: dict[datetime, list[dict]] = {}
    for e in events:
        delta = (e["when"] - now).total_seconds()
        if 0 <= delta <= config.ECON_REMIND_MINUTES * 60:
            due.setdefault(e["when"], []).append(e)

    for when, group in due.items():
        key = when.isoformat()
        if await db.econ_sent("reminder", key):
            continue
        await db.econ_mark_sent("reminder", key)
        try:
            await ctx.bot.send_message(
                config.NEWS_CHANNEL_ID, _econ_remind_text(group),
                parse_mode=ParseMode.HTML)
        except Exception:
            log.exception("Iqtisodiy taqvim eslatmasi yuborilmadi")

    # 3) Natijalar — hodisa allaqachon chiqqan (`actual` to'ldirilgan) bo'lsa,
    # Claude orqali batafsil o'zbekcha xabar yasab, BTC grafigi bilan
    # postlanadi (keyin `news_live_job` uni avtomatik jonli yangilaydi —
    # xuddi SEC/surge hodisalari kabi, alohida infratuzilma shart emas).
    # Bir xil vaqtda chiqqan ko'rsatkichlar (masalan oylik+yillik PCE)
    # BITTA xabarda birlashadi.
    result_due: dict[datetime, list[dict]] = {}
    for e in events:
        if not e.get("actual"):
            continue
        age = (now - e["when"]).total_seconds()
        if 0 <= age <= config.ECON_RESULT_LOOKBACK_MINUTES * 60:
            result_due.setdefault(e["when"], []).append(e)

    for when, group in result_due.items():
        key = when.isoformat()
        if await db.econ_sent("result", key):
            continue
        # Bu guruh QAYTA baholanmasligi uchun AVVAL belgilaymiz — Claude
        # chaqiruvi/post muvaffaqiyatsiz bo'lsa ham, keyingi tsiklda
        # bekorga qayta urinilmaydi (natija o'zgarmaydi).
        await db.econ_mark_sent("result", key)
        try:
            analysis = await newsai.econ_result(group)
        except Exception:
            log.exception("Iqtisodiy natija tahlili xato")
            continue
        if not analysis or not analysis.get("is_market_moving") or not analysis.get("message_uz"):
            # Nima uchun postlanmagani keyinchalik loglardan aniq bo'lishi
            # uchun (masalan foydalanuvchi "natija kelmadi" deb so'rasa) —
            # Claude ATAYLAB "kam ta'sirli" deb topgan bo'lishi mumkin,
            # bu XATO emas.
            log.info("Iqtisodiy natija postlanmadi (kam ta'sirli yoki tahlil "
                    "muvaffaqiyatsiz): %s", ", ".join(e["title"] for e in group))
            continue

        external_key = f"econ:{key}"
        eid = await db.insert_news_event(
            source="econ", external_key=external_key, symbol="BTCUSDT",
            market="crypto", headline_en="; ".join(e["title"] for e in group),
            translation_uz=analysis["message_uz"], insight_uz=None,
            event_at=when, posted=False)
        if eid is None:
            continue

        caption = html.escape(analysis["message_uz"])
        try:
            rendered = await _news_render("BTCUSDT", "crypto", when, label="BTC")
        except Exception:
            log.warning("Iqtisodiy natija grafigi yasalmadi", exc_info=True)
            rendered = None
        photo = rendered[0] if rendered else None

        buttons = await _signal_buttons("BTCUSDT", "crypto", ctx.bot.username)
        try:
            if photo:
                sent = await ctx.bot.send_photo(
                    config.NEWS_CHANNEL_ID, InputFile(photo, "econ.png"),
                    caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
            else:
                sent = await ctx.bot.send_message(
                    config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                    reply_markup=buttons)
        except Exception:
            log.exception("Iqtisodiy natija kanalga postlanmadi (%s)", external_key)
            continue
        await db.set_news_message(
            eid, sent.message_id, caption,
            render_tf="1m" if photo else None,
            render_label="BTC" if photo else None)
        await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


# ─────────────────────────── Hajm portlashi (surge) ───────────────────────────
# Uzoq muddat pasaygan, keyin savdo hajmi keskin oshgan tangalarni topib,
# CryptoPanic'dan sababini qidiradi va NEWS_CHANNEL_ID kanaliga postlaydi.
# Ikki alohida job: `volume_snapshot_job` faqat bazaga hajm yozib boradi
# (tarix to'planishi uchun — bot yangi ishga tushgan bo'lsa dastlabki
# kun-ikki kunda hech narsa aniqlanmaydi, bu KUTILGAN holat), `surge_scan_job`
# esa shu tarixdan nomzod qidiradi.

async def volume_snapshot_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    try:
        volumes = await exchange.volume_ticker_24hr()
    except Exception:
        log.exception("Hajm suratini olishda xato")
        return
    try:
        await db.insert_volume_snapshots(list(volumes.items()))
    except Exception:
        log.exception("Hajm surati bazaga yozilmadi")
        return
    try:
        n = await db.compact_volume_snapshots(config.SURGE_BASELINE_EXCLUDE_HOURS)
        if n > 1000:
            log.info("Hajm tarixi ixchamlandi: %s ta ortiqcha qator o'chirildi", n)
    except Exception:
        log.warning("Hajm tarixi ixchamlanmadi", exc_info=True)


async def housekeeping_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Kunlik baza tozalash (195) — `db.housekeeping` izohiga qarang."""
    try:
        n = await db.housekeeping(drop_volume=not config.SURGE_ENABLED)
        if n:
            log.info("Tozalash: %s ta eski hajm profili bo'shatildi", n)
    except Exception:
        log.warning("Kunlik tozalash bajarilmadi", exc_info=True)


async def _process_surge_candidate(ctx: ContextTypes.DEFAULT_TYPE, symbol: str,
                                   latest_vol: float, avg_vol: float) -> None:
    """Bitta nomzodni tekshiradi: uzoq muddatli pasayish TASDIQLANMASA
    (masalan bu shunchaki davom etayotgan o'sish, pasayish emas) —
    hech narsa qilinmaydi, dedup yozuvi ham qo'yilmaydi (keyingi
    siklda, yangi hajm ma'lumoti bilan qayta tekshirilishi mumkin)."""
    now = datetime.now(timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    start_ms = now_ms - config.SURGE_DECLINE_DAYS * 86_400_000
    daily = await exchange.klines(symbol, start_ms, limit=config.SURGE_DECLINE_DAYS + 5, tf="1d")
    if len(daily) < 5:
        return   # yetarli tarix yo'q (yangi listing va h.k.) — baholab bo'lmaydi
    decline_pct = (daily[-1].close - daily[0].close) / daily[0].close * 100
    if decline_pct > -config.SURGE_DECLINE_PCT:
        return   # uzoq muddatli pasayish tasdiqlanmadi

    # Dedup — kuniga bitta tanga uchun bitta post (`news_events.external_key`
    # UNIQUE cheklovi orqali, xuddi SEC hodisalaridagi kabi).
    ratio = latest_vol / avg_vol if avg_vol else 0.0
    external_key = f"surge:{symbol}:{now:%Y-%m-%d}"
    headline = (f"{symbol}: {config.SURGE_DECLINE_DAYS} kunlik pasayishdan "
               f"keyin hajm {ratio:.1f}x oshdi")
    eid = await db.insert_news_event(
        source="surge", external_key=external_key, symbol=symbol, market="crypto",
        headline_en=headline, translation_uz=None, insight_uz=None,
        event_at=now, posted=False)
    if eid is None:
        return   # bugun bu tanga uchun allaqachon post qilingan

    ticker = symbol[:-len(config.QUOTE)] if symbol.endswith(config.QUOTE) else symbol
    try:
        news_items = await cryptonews.search(ticker)
    except Exception:
        log.warning("CryptoPanic qidiruvi xato (%s)", ticker, exc_info=True)
        news_items = []

    lines = [f"🚀 <b>{html.escape(symbol)}</b> — savdo hajmi keskin oshdi",
            f"\n{config.SURGE_DECLINE_DAYS} kunlik narx: <b>{decline_pct:+.1f}%</b>",
            f"\nHajm: o'rtachadan <b>{ratio:.1f}x</b> ko'p"]
    # CryptoPanic sarlavhalari INGLIZCHA keladi. Kanalga faqat o'zbekcha
    # matn chiqishi kerak (foydalanuvchi: "News trade kanalida xabar faqat
    # uzbek tilida kelishi kerak"), shuning uchun har biri tarjima
    # qilinadi; tarjima bo'lmagani UMUMAN qo'shilmaydi — inglizcha holda
    # qoldirilmaydi.
    headlines = []
    for item in news_items[:3]:
        title_en = (item["title"] or "").strip()
        if not title_en:
            continue
        title_uz = await translate.to_uz(title_en, source="en")
        if not title_uz:
            log.info("Yangilik sarlavhasi tarjima qilinmadi, tashlab ketildi: %r",
                     title_en[:80])
            continue
        headlines.append((title_uz, item["url"] or ""))

    if headlines:
        lines.append("\n\n📰 Bog'liq yangiliklar:")
        for title_uz, url in headlines:
            # `quote=False` — o'zbekcha matnda apostrof bor, Telegram
            # `&#x27;`ni orqaga o'girmaydi. URL esa ATRIBUT ichida,
            # u yerda qo'shtirnoq ekranlanishi SHART (standart holat).
            t = html.escape(title_uz, quote=False)
            u = html.escape(url)
            lines.append(f"\n• <a href=\"{u}\">{t}</a>" if u else f"\n• {t}")
    else:
        lines.append("\n\n<i>Aniq sabab topilmadi — bozor spekulyatsiyasi bo'lishi mumkin.</i>")
    caption = "".join(lines)

    # Grafik: kunlik shamlar, `SURGE_DECLINE_DAYS` (matn ham shu son bilan
    # "N kunlik pasayish" deydi — grafik oynasi endi shu bilan MOS) davri
    # to'liq ko'rinadi, oxirgi sham "Portlash" nuqtasi bilan belgilanadi.
    # Foydalanuvchi so'rovi (Hyblock Capital veb-sahifasi uslubi) bilan
    # endi HAQIQIY MEXC savdolaridan Volume/Volume Delta panellari ham
    # qo'shiladi — faqat BIR MARTA (post vaqtida) hisoblanadi va bazaga
    # saqlanadi (`db.set_news_profile`), jonli yangilanish uni QAYTA
    # SO'RAMASDAN qayta ishlatadi (`news_live_job`ga qarang) — MEXC
    # tezlik chegarasiga xavf tug'dirmasligi uchun.
    photo, live_pct = None, None
    profile_bins: tuple[list[float], list[float], float, float] | None = None
    surge_before_ms = config.SURGE_DECLINE_DAYS * 86_400_000
    try:
        result = await _news_candles(symbol, "crypto", now, tf="1d", before_ms=surge_before_ms)
    except Exception:
        log.warning("Hajm portlashi grafigi yasalmadi (%s)", symbol, exc_info=True)
        result = None
    if result:
        candles, news_idx, live_pct = result
        p_lo = min(c.low for c in candles)
        p_hi = max(c.high for c in candles)
        delta_result = None
        try:
            delta_result = await exchange.volume_delta_profile(
                symbol, now_ms - chart.DELTA_WINDOW_MS, now_ms, p_lo, p_hi,
                n_bins=chart.DELTA_BINS)
        except Exception:
            log.warning("Portlash uchun volume delta profili olinmadi (%s)", symbol, exc_info=True)
        if delta_result:
            vol_bins, delta_bins = delta_result
            bin_size = (p_hi - p_lo) / chart.DELTA_BINS
            profile_bins = (vol_bins, delta_bins, p_lo, bin_size)
            photo = chart.surge_profile_chart(candles, news_idx, symbol, live_pct,
                                              vol_bins, delta_bins, p_lo, bin_size,
                                              label="Portlash", tf="1d")
        else:
            photo = chart.news_chart(candles, news_idx, symbol, live_pct,
                                     label="Portlash", tf="1d")

    buttons = await _signal_buttons(symbol, "crypto", ctx.bot.username)
    try:
        if photo:
            sent = await ctx.bot.send_photo(
                config.NEWS_CHANNEL_ID, InputFile(photo, "surge.png"),
                caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
        else:
            sent = await ctx.bot.send_message(
                config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                disable_web_page_preview=True, reply_markup=buttons)
    except Exception:
        log.exception("Hajm portlashi postlanmadi (%s)", symbol)
        return
    await db.set_news_message(
        eid, sent.message_id, caption,
        render_tf="1d" if photo else None,
        render_before_ms=surge_before_ms if photo else None,
        render_label="Portlash" if photo else None)
    if profile_bins:
        await db.set_news_profile(eid, *profile_bins)
    await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


# ─────────────────────────── MACD kesishmasi ───────────────────────────
# Foydalanuvchi so'rovi (Bulltard.com kanali namunasi: "$CATI/USDT (1d)
# MACD Bearish crossover, Last price: 0.05176" + sham grafigi va MACD
# paneli): top hajmli juftliklarda MACD(12,26,9) chizig'i signal
# chizig'ini kesib o'tsa — grafik bilan alohida xabar.
#
# TEZLIK CHEGARASI bo'yicha asosiy qaror: 4h shami har 4 soatda, 1d shami
# kuniga bir marta YOPILADI. Yopilmagan sham bo'yicha qayta-qayta
# skanerlash 250 ta juftlikka yuzlab keraksiz so'rov degani. Shu sabab
# job tez-tez uyg'onadi, lekin har timeframe uchun OXIRGI SKANERLANGAN
# sham chegarasi (`bot_settings`da) saqlanadi — yangi sham yopilmagan
# bo'lsa job HECH QANDAY so'rov yubormasdan darhol qaytadi.

def _last_closed_open_ms(tf: str, now_ms: int) -> int:
    """Shu paytda TO'LIQ YOPILGAN oxirgi shamning ochilish vaqti.
    Hali shakllanayotgan (joriy) sham ATAYLAB hisobga olinmaydi — uning
    low/high/close'i hali yakuniy emas, MACD ham o'zgarib turadi (bu
    signal #134'dagi bilan bir xil tamoyil)."""
    step = chart.TF_MINUTES[tf] * 60_000
    return (now_ms // step) * step - step


async def _macd_symbols() -> list[str]:
    """Skanerlanadigan juftliklar — 24 soatlik hajmi bo'yicha yuqoridan
    `MACD_MAX_SYMBOLS` tagacha, `MACD_MIN_VOLUME_USD` chegarasidan
    yuqorilari. Hajm surati BITTA so'rovda olinadi."""
    vols = await exchange.volume_ticker_24hr()
    rows = [(s, v) for s, v in vols.items()
            if s.endswith(config.QUOTE) and v >= config.MACD_MIN_VOLUME_USD]
    rows.sort(key=lambda r: r[1], reverse=True)
    # Diagnostika: birinchi ishga tushirishda kutilganidan (200) ANCHA kam
    # (12 ta) juftlik chiqdi — manba ma'lumoti qanaqaligini ko'rish uchun.
    top = ", ".join(f"{s}={v/1e6:.1f}M" for s, v in rows[:5])
    log.info("MACD juftliklari: ticker %d ta qaytardi, %.0fM$ chegarasidan "
              "%d tasi o'tdi (eng yiriklari: %s)",
              len(vols), config.MACD_MIN_VOLUME_USD / 1e6, len(rows), top or "—")
    return [s for s, _ in rows[:config.MACD_MAX_SYMBOLS]]


async def _macd_check_symbol(symbol: str, tf: str, expected_open_ms: int):
    """Bitta juftlik/timeframe — kesishma bo'lsa ma'lumot qaytaradi.

    `expected_open_ms` — kutilayotgan OXIRGI YOPILGAN sham. Birjadan
    kelgan oxirgi sham undan boshqa bo'lsa (masalan hali yopilmagan
    sham qaytgan, yoki juftlikda savdo bo'lmagan) — bu juftlik jimgina
    o'tkazib yuboriladi."""
    step = chart.TF_MINUTES[tf] * 60_000
    start_ms = expected_open_ms - step * (config.MACD_CANDLES - 1)
    candles = await exchange.klines(symbol, start_ms, limit=config.MACD_CANDLES,
                                     tf=tf, end_ms=expected_open_ms + step - 1)
    # Hali yopilmagan shamlar tashlab yuboriladi (#134 tamoyili).
    candles = [c for c in candles if c.open_ms <= expected_open_ms]
    if len(candles) < 40 or candles[-1].open_ms != expected_open_ms:
        return None

    closes = [c.close for c in candles]
    line, sig, hist = indicators.macd(closes)
    direction = indicators.crossover(line, sig, -1)
    if not direction:
        return None
    strong = indicators.is_strong(line, sig, hist, direction, -1)
    if config.MACD_ONLY_STRONG and not strong:
        return None
    return {"symbol": symbol, "tf": tf, "direction": direction, "strong": strong,
            "candles": candles, "line": line, "sig": sig, "hist": hist,
            "open_ms": expected_open_ms, "price": candles[-1].close}


async def _post_macd_alert(ctx: ContextTypes.DEFAULT_TYPE, hit: dict) -> None:
    symbol, tf = hit["symbol"], hit["tf"]
    # Dedup ATOMAR: xabar yuborishdan OLDIN band qilinadi — aks holda
    # deploy paytida ikkita jarayon ustma-ust kelsa bir xil xabar ikki
    # marta ketishi mumkin edi.
    if not await db.claim_macd_alert(symbol, tf, hit["open_ms"], hit["direction"]):
        return

    # To'rt ko'rinish — kuchli (super) kesishmalar ALOHIDA ajralib tursin
    # (foydalanuvchi namunasi: "Super bearish crossover 💀" / "Super
    # bullish crossover 🔥", oddiylari esa belgisiz). Oddiy kesishmalarda
    # 🟢/🔴 qoladi — yo'nalish bir qarashda ko'rinishi uchun.
    bullish = hit["direction"] == "bullish"
    if hit["strong"]:
        arrow = "🔥" if bullish else "💀"
        kind = "Super bullish" if bullish else "Super bearish"
    else:
        arrow = "🟢" if bullish else "🔴"
        kind = "Bullish" if bullish else "Bearish"
    caption = (f"{arrow} <b>{html.escape(symbol)}</b> ({tf}) — MACD {kind} crossover\n"
               f"Joriy narx: <b>{fmt_price(hit['price'])}</b>")

    photo = None
    try:
        photo = chart.macd_chart(hit["candles"], symbol, tf, hit["direction"],
                                 hit["line"], hit["sig"], hit["hist"], hit["strong"])
    except Exception:
        log.warning("MACD grafigi yasalmadi (%s %s)", symbol, tf, exc_info=True)

    buttons = await _signal_buttons(symbol, "crypto", ctx.bot.username)

    async def _send():
        if photo:
            photo.seek(0)
            return await ctx.bot.send_photo(
                config.NEWS_CHANNEL_ID, InputFile(photo, "macd.png"),
                caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
        return await ctx.bot.send_message(
            config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
            disable_web_page_preview=True, reply_markup=buttons)

    # Bitta skanerda o'nlab kesishma topilishi mumkin (ayniqsa keskin
    # bozorda yoki bot birinchi marta ishga tushganda) — Telegram esa
    # bitta kanalga daqiqasiga ~20 ta xabarni o'tkazadi. Flood-limitga
    # urilganda xabarni TASHLAB YUBORISH mumkin emas: dedup yozuvi
    # ALLAQACHON band qilingan, ya'ni bu kesishma boshqa hech qachon
    # qayta postlanmasdi. Shu sabab `broadcast`dagi bilan bir xil
    # yondashuv — kutamiz va qayta urinamiz.
    try:
        sent = await _send()
    except RetryAfter as e:
        log.warning("MACD flood-limit: %s s kutilmoqda (%s %s)",
                     e.retry_after, symbol, tf)
        await asyncio.sleep(e.retry_after + 1)
        try:
            sent = await _send()
        except Exception:
            log.exception("MACD xabari qayta urinishda ham postlanmadi (%s %s)",
                          symbol, tf)
            return
    except Exception:
        log.exception("MACD xabari postlanmadi (%s %s)", symbol, tf)
        return
    await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


async def macd_scan_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID or not config.MACD_TIMEFRAMES:
        return
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    # Qaysi timeframe'larda YANGI sham yopilgan — faqat o'shalar ishlanadi.
    todo: list[tuple[str, int]] = []
    for tf in config.MACD_TIMEFRAMES:
        if tf not in chart.TF_MINUTES:
            log.warning("MACD: noma'lum timeframe o'tkazib yuborildi: %s", tf)
            continue
        open_ms = _last_closed_open_ms(tf, now_ms)
        try:
            seen = await db.get_setting(f"macd_last_scan_{tf}")
        except Exception:
            log.exception("MACD: oxirgi skaner belgisi o'qilmadi (%s)", tf)
            continue
        if seen and int(seen) >= open_ms:
            continue          # bu sham allaqachon skanerlangan
        todo.append((tf, open_ms))
    if not todo:
        return

    try:
        symbols = await _macd_symbols()
    except Exception:
        log.exception("MACD: juftliklar ro'yxati olinmadi")
        return
    if not symbols:
        return

    sem = asyncio.Semaphore(max(1, config.MACD_CONCURRENCY))

    for tf, open_ms in todo:
        async def one(sym: str, _tf=tf, _open=open_ms):
            async with sem:
                try:
                    return await _macd_check_symbol(sym, _tf, _open)
                except Exception:
                    log.debug("MACD tekshiruvi xato (%s %s)", sym, _tf, exc_info=True)
                    return None

        results = await asyncio.gather(*[one(s) for s in symbols])
        hits = [h for h in results if h]
        log.info("MACD skaner: %s — %d juftlikdan %d ta kesishma (sham=%s)",
                  tf, len(symbols), len(hits), open_ms)

        for i, hit in enumerate(hits):
            # Telegram bitta kanalga daqiqasiga ~20 xabar o'tkazadi —
            # xabarlar orasida kichik oraliq flood-limitga UMUMAN
            # urilmaslikni ta'minlaydi (urilib qolsa `_post_macd_alert`
            # ichida kutib qayta urinish ham bor, bu esa oldini oladi).
            if i:
                await asyncio.sleep(config.MACD_POST_DELAY)
            try:
                await _post_macd_alert(ctx, hit)
            except Exception:
                log.exception("MACD xabari ishlanmadi (%s %s)", hit["symbol"], tf)

        # Belgi FAQAT muvaffaqiyatli o'tgandan keyin yoziladi — xato
        # bo'lsa keyingi chaqiruvda qaytadan urinadi.
        try:
            await db.set_setting(f"macd_last_scan_{tf}", str(open_ms))
        except Exception:
            log.exception("MACD: oxirgi skaner belgisi yozilmadi (%s)", tf)

    try:
        await db.purge_old_macd_alerts()
    except Exception:
        log.warning("MACD: eski yozuvlar tozalanmadi", exc_info=True)


async def surge_scan_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    try:
        candidates = await db.volume_surge_candidates(
            config.SURGE_VOLUME_MULTIPLIER, config.SURGE_BASELINE_EXCLUDE_HOURS,
            min_volume_usd=config.SURGE_MIN_VOLUME_USD)
    except Exception:
        log.exception("Hajm portlashi nomzodlarini olishda xato")
        return

    for row in candidates:
        try:
            await _process_surge_candidate(
                ctx, row["symbol"], float(row["latest_volume"]), float(row["avg_volume"]))
        except Exception:
            log.exception("Hajm portlashi ishlanmadi (%s)", row["symbol"])


# ─────────────────────────── Kit (whale) faolligi ───────────────────────────
# Foydalanuvchi so'rovi (namuna: "KERNEL/USDT ... Big Whales Buy Activity ...
# 1.12M KERNEL have been bought ... Order Size: 46.5K USDT (5.13%) ...
# Duration: 8 minutes ... 24h Vol: 906.29K USDT"): FAQAT portlash
# nomzodlarida (butun bozorni HAR individual savdo darajasida kuzatish
# MEXC'ga yuzlab alohida so'rov talab qiladi — tezlik chegarasiga zarba
# beradi; portlash nomzodlari esa odatda bir vaqtda bitta-ikkita bo'ladi,
# shu bois xavfsiz) — so'nggi `WHALE_WINDOW_MINUTES` ichidagi xarid YOKI
# sotuv hajmi 24 soatlik hajmning `WHALE_MIN_PCT` foizidan oshsa,
# ALOHIDA (grafiksiz, matn) xabar. `db.active_live_events()` (`news_
# live_job` ham ishlatadigan, `source`ga qaramaydigan so'rov) orqali
# "hozir jonli kuzatilayotgan portlash hodisalari" ro'yxati olinadi —
# yangi so'rov shart emas.

async def whale_scan_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID:
        return
    try:
        rows = await db.active_live_events(config.NEWS_LIVE_MINUTES)
    except Exception:
        log.exception("Kit faolligi uchun aktiv hodisalar olinmadi")
        return
    surge_rows = {r["symbol"]: r for r in rows if r["source"] == "surge" and r["symbol"]}
    if not surge_rows:
        return

    now = datetime.now(timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    window_ms = config.WHALE_WINDOW_MINUTES * 60_000

    for symbol, surge_row in surge_rows.items():
        try:
            vol24h = await db.latest_volume_snapshot(symbol)
        except Exception:
            log.warning("Kit faolligi uchun 24s hajm olinmadi (%s)", symbol, exc_info=True)
            continue
        if not vol24h:
            continue
        try:
            trades = await exchange._agg_trades(symbol, now_ms - window_ms, now_ms)
        except Exception:
            log.warning("Kit faolligi uchun savdolar olinmadi (%s)", symbol, exc_info=True)
            continue
        if not trades:
            continue

        buys, sells = [], []
        for t in trades:
            try:
                price = float(t["p"]); qty = float(t["q"]); ts = int(t["T"])
                is_sell = bool(t["m"])
            except (KeyError, TypeError, ValueError):
                continue
            (sells if is_sell else buys).append((ts, price, qty))

        threshold_usd = vol24h * config.WHALE_MIN_PCT / 100
        for side_label, side_trades, emoji, verb_head, verb in (
            ("buy", buys, "✳", "Yirik xaridorlar faolligi", "sotib olindi"),
            ("sell", sells, "🔻", "Yirik sotuvchilar faolligi", "sotildi"),
        ):
            if not side_trades:
                continue
            usd = sum(p * q for _, p, q in side_trades)
            if usd < threshold_usd:
                continue

            today_key = now.strftime("%Y-%m-%d")
            external_key = f"whale:{symbol}:{today_key}:{side_label}"
            eid = await db.insert_news_event(
                source="whale", external_key=external_key, symbol=symbol, market="crypto",
                headline_en=f"{symbol}: whale {side_label} {usd:.0f} USDT",
                translation_uz=None, insight_uz=None, event_at=now, posted=True)
            if eid is None:
                continue   # shu tanga/tomon uchun bugun allaqachon xabar berilgan

            base_qty = sum(q for _, _, q in side_trades)
            first_ts, first_price, _ = min(side_trades, key=lambda x: x[0])
            last_ts, last_price, _ = max(side_trades, key=lambda x: x[0])
            duration_min = max(1, round((last_ts - first_ts) / 60_000))
            price_chg = (last_price - first_price) / first_price * 100 if first_price else 0.0
            ticker = symbol[:-len(config.QUOTE)] if symbol.endswith(config.QUOTE) else symbol

            caption = (
                f"<b>{html.escape(symbol)}</b> [MEXC]\n"
                f"{emoji} {html.escape(verb_head)}\n"
                f"{_fmt_usd_k(base_qty)} {html.escape(ticker)} {verb}\n"
                f"💰Narx: {_fmt_price(last_price)} USDT ({price_chg:+.2f}%)\n"
                f"🚨Hajm: {_fmt_usd_k(usd)} USDT ({usd / vol24h * 100:.2f}%)\n"
                f"⏳Davomiyligi: {duration_min} daqiqa\n"
                f"📊24 soatlik hajm: {_fmt_usd_k(vol24h)} USDT"
            )

            # Grafik: foydalanuvchi so'rovi — "Portlash habaridagi grafik bilan
            # bir xil bo'lsin, Volume+Delta". Shu tanga PORTLASH sifatida
            # ALLAQACHON kuzatilayotgani uchun (`surge_row`), o'sha hodisa
            # UCHUN ALLAQACHON hisoblangan Volume/Volume Delta profili
            # (`db.set_news_profile`, 48 soatlik haqiqiy MEXC savdolaridan)
            # bo'lsa — QAYTA SO'RALMAYDI, to'g'ridan-to'g'ri qayta ishlatiladi
            # (MEXC'ga qo'shimcha yuk yo'q, ikkala xabar aynan BIR XIL
            # ma'lumotni ko'rsatadi). Profil yo'q bo'lsa (masalan portlash
            # chizilganda xato bo'lgan) — oddiy (profilsiz) grafikka xavfsiz
            # qaytadi, xuddi `news_live_job()`ning surge yo'lidagi kabi.
            profile = None
            if surge_row["profile_data"]:
                try:
                    profile = json.loads(surge_row["profile_data"])
                except (TypeError, ValueError):
                    log.warning("Kit faolligi: profile_data o'qib bo'lmadi (%s)", symbol,
                               exc_info=True)
                    profile = None

            whale_before_ms = config.SURGE_DECLINE_DAYS * 86_400_000
            marker_color = chart.GREEN if side_label == "buy" else chart.RED
            chart_label = "Xarid" if side_label == "buy" else "Sotuv"
            photo = None
            profile_bins = None
            try:
                result = await _news_candles(symbol, "crypto", now, tf="1d",
                                             before_ms=whale_before_ms)
            except Exception:
                log.warning("Kit faolligi grafigi yasalmadi (%s)", symbol, exc_info=True)
                result = None
            if result:
                candles, news_idx, live_pct = result
                if profile:
                    profile_bins = (profile["vol_bins"], profile["delta_bins"],
                                    profile["bin_lo"], profile["bin_size"])
                    photo = chart.surge_profile_chart(
                        candles, news_idx, symbol, live_pct, *profile_bins,
                        label=chart_label, tf="1d")
                else:
                    photo = chart.news_chart(candles, news_idx, symbol, live_pct,
                                             label=chart_label, marker_color=marker_color, tf="1d")

            buttons = await _signal_buttons(symbol, "crypto", ctx.bot.username)
            try:
                if photo:
                    sent = await ctx.bot.send_photo(
                        config.NEWS_CHANNEL_ID, InputFile(photo, "whale.png"),
                        caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
                else:
                    sent = await ctx.bot.send_message(
                        config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                        reply_markup=buttons)
            except Exception:
                log.exception("Kit faolligi postlanmadi (%s)", external_key)
                continue
            await db.set_news_message(
                eid, sent.message_id, caption,
                render_tf="1d" if photo else None,
                render_before_ms=whale_before_ms if photo else None,
                render_label=chart_label if photo else None,
                render_marker_color=(None if profile_bins else marker_color) if photo else None)
            if profile_bins:
                await db.set_news_profile(eid, *profile_bins)
            await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


# ─────────────────────────── Yirik likvidatsiyalar ───────────────────────────
# Coinalyze orqali (liquidations.py) — fyuchers birjalaridagi kaskadli
# majburiy yopilishlarni kuzatadi. `COINALYZE_API_KEY` bo'sh bo'lsa
# `liquidations.enabled()` False qaytaradi, job hech narsa qilmaydi.

def _eu_decimal(s: str) -> str:
    """AQSH uslubi ("1,234.56") -> Yevropa/rus uslubi ("1.234,56") —
    foydalanuvchi so'ragan aynan shu ko'rinish uchun."""
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _fmt_usd_k(value_usd: float) -> str:
    """533890 -> "533,89K" (mingda), 1123640 -> "1,12M" (millionda) — 1
    million va undan katta bo'lsa "K" o'rniga "M" ishlatiladi, aks holda
    "1.123,64K" kabi chalkash (million miqdorini ming deb o'qitadigan)
    ko'rinish chiqardi."""
    if value_usd >= 1_000_000:
        return _eu_decimal(f"{value_usd / 1_000_000:,.2f}") + "M"
    return _eu_decimal(f"{value_usd / 1000:,.2f}") + "K"


def _fmt_price(price: float) -> str:
    """Narxni moslashuvchan aniqlik bilan chiqaradi — arzon tangalarda
    (masalan $0,0045581) ko'proq, qimmatlarida kamroq kasr xonasi,
    ortiqcha nollar kesib tashlanadi."""
    s = f"{price:,.8f}"
    int_part, frac = s.split(".")
    frac = frac.rstrip("0")
    s = int_part if not frac else f"{int_part}.{frac}"
    return _eu_decimal(s)


async def _process_liquidation_spike(ctx: ContextTypes.DEFAULT_TYPE,
                                     spike: liquidations.Spike) -> None:
    now = datetime.now(timezone.utc)
    # "BTCUSDT_PERP.A" -> "BTC" — Coinalyze belgisidan baza aktivni ajratish.
    base = spike.symbol.split(config.QUOTE)[0].split("_")[0].split(".")[0]
    symbol = await exchange.resolve(base)
    if not symbol:
        return   # kuzatilayotgan instrument MEXC'da yo'q — chizib bo'lmaydi

    # Dedup — bitta 5-daqiqalik ustun uchun bitta post (`news_events.
    # external_key` UNIQUE orqali, boshqa manbalar kabi). Skan joyi ham
    # har 5 daqiqada ishlaydi (`liquidation_scan_job`), shuning uchun
    # bucket granularligi = skan granularligi.
    bucket = now.minute - (now.minute % 5)
    external_key = f"liq:{spike.symbol}:{now:%Y-%m-%d %H}:{bucket:02d}"

    # Long ko'p yopilsa narx PASAYGANDA (longlar majburan sotilgan), short
    # ko'p yopilsa narx KO'TARILGANDA (shortlar majburan sotib olingan)
    # likvidatsiya bo'ladi — shuning uchun DOMINANT tomon ko'rsatiladi.
    if spike.long_usd >= spike.short_usd:
        side_label, side_usd, emoji, marker_color = "Long", spike.long_usd, "🔴", chart.RED
    else:
        side_label, side_usd, emoji, marker_color = "Short", spike.short_usd, "🟢", chart.GREEN

    headline = f"{base}: {side_label} likvidatsiya ${side_usd:,.0f}"
    eid = await db.insert_news_event(
        source="liquidation", external_key=external_key, symbol=symbol, market="crypto",
        headline_en=headline, translation_uz=None, insight_uz=None,
        event_at=now, posted=False)
    if eid is None:
        return   # shu 5 daqiqalik ustun uchun allaqachon postlangan

    price = await exchange.last_price(symbol, fresh=True)
    price_part = f" narx: ${_fmt_price(price)}" if price else ""
    caption = (f"{emoji} #{html.escape(base)} Likvidlanish {side_label}: "
              f"${_fmt_usd_k(side_usd)}{price_part} Binance")

    photo, live_pct = None, None
    liq_before_ms = 4 * 3_600_000   # 4 soat, 1m shamlarda
    try:
        rendered = await _news_render(symbol, "crypto", now, tf="1m",
                                      before_ms=liq_before_ms, label="Likvidatsiya",
                                      marker_color=marker_color)
    except Exception:
        log.warning("Likvidatsiya grafigi yasalmadi (%s)", symbol, exc_info=True)
        rendered = None
    if rendered:
        photo, live_pct = rendered

    buttons = await _signal_buttons(symbol, "crypto", ctx.bot.username)
    try:
        if photo:
            sent = await ctx.bot.send_photo(
                config.NEWS_CHANNEL_ID, InputFile(photo, "liq.png"),
                caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
        else:
            sent = await ctx.bot.send_message(
                config.NEWS_CHANNEL_ID, caption, parse_mode=ParseMode.HTML,
                disable_web_page_preview=True, reply_markup=buttons)
    except Exception:
        log.exception("Likvidatsiya postlanmadi (%s)", symbol)
        return
    await db.set_news_message(
        eid, sent.message_id, caption,
        render_tf="1m" if photo else None,
        render_before_ms=liq_before_ms if photo else None,
        render_label="Likvidatsiya" if photo else None,
        render_marker_color=marker_color if photo else None)
    await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


async def liquidation_scan_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.NEWS_CHANNEL_ID or not liquidations.enabled():
        return
    try:
        spikes = await liquidations.liquidation_candidates()
    except Exception:
        log.exception("Likvidatsiya nomzodlarini olishda xato")
        return

    for spike in spikes:
        try:
            await _process_liquidation_spike(ctx, spike)
        except Exception:
            log.exception("Likvidatsiya hodisasi ishlanmadi (%s)", spike.symbol)


async def cmd_karta(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/karta 142 — yopilgan signalning ulashish kartasini QAYTA yasaydi.

    Karta signal yopilganda o'zi keladi; bu buyruq eski savdolarni ham
    ulashish uchun (va yangi ko'rinishni sinab ko'rish uchun) kerak."""
    msg = update.effective_message
    lang = await user_lang(update.effective_user.id)
    if not ctx.args or not ctx.args[0].lstrip("#").isdigit():
        await msg.reply_text(i18n.t("adm.card_usage", lang), parse_mode=ParseMode.HTML)
        return
    sid = int(ctx.args[0].lstrip("#"))
    sig = await db.get_signal(sid)
    if not sig:
        await msg.reply_text(i18n.t("adm.card_no_sig", lang, sid=sid))
        return

    ws = await db.get_workspace(sig["workspace_id"])
    # Karta savdo tafsilotlarini (kirish/chiqish narxi) ko'rsatadi — shuning
    # uchun uni FAQAT o'sha joyni boshqara oladigan odam yasay oladi.
    if not ws or not can_manage(update.effective_user.id, ws):
        await msg.reply_text(i18n.t("adm.card_not_yours", lang))
        return
    if sig["exit_price"] is None or sig["pnl_pct"] is None:
        await msg.reply_text(i18n.t("adm.card_open", lang, sid=sid))
        return

    async with busy(ctx.bot, msg.chat_id, i18n.t("adm.card_drawing", lang)):
        try:
            # QR — buyruqni bergan odamning O'Z taklif havolasi: kartani
            # aynan u ulashadi, demak taklif ham unga yozilishi kerak.
            img = await build_pnl_card(sig, ws, ctx.bot.username,
                                       ref_uid=update.effective_user.id, bot=ctx.bot)
        except Exception:
            log.exception("Karta yasalmadi (#%s)", sid)
            img = None
    if not img:
        await msg.reply_text(i18n.t("adm.card_failed", lang))
        return
    await msg.reply_photo(
        InputFile(img, "natija.png"),
        caption=i18n.t("adm.card_caption", lang, sid=sid,
                       sym=html.escape(sig["symbol"])))


async def cmd_delsig(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """382: /delsig 785 786 — takror/xato signalni izsiz olib tashlash: bekor (CANCELLED), statistikadan
    chiqariladi (excluded), guruhdagi posti o'chiriladi, guruhga "yopildi" xabari KETMAYDI.
    /delsig (raqamsiz) — oxirgi 3 kundagi takrorlangan ochiq signallarni topib ko'rsatadi.
    Faqat workspace egasi yoki super-admin."""
    uid = update.effective_user.id
    msg = update.effective_message
    if not ctx.args:
        rows = await db.dup_open_signals(None if is_admin(uid) else uid)
        if not rows:
            await msg.reply_text("Takrorlangan ochiq signal topilmadi.\nO'chirish: /delsig <raqam> [raqam ...]")
            return
        out = ["Takrorlangan ochiq signallar (birinchisi qoladi, qolganlarini o'chirish buyrug'i):", ""]
        for r in rows:
            ids = list(r["ids"])
            out.append(f"• {r['name']} — {r['symbol']} {r['side']} @ {fmt_price(float(r['entry']))}: "
                       + ", ".join(f"#{i}" for i in ids))
            out.append("   /delsig " + " ".join(str(i) for i in ids[1:]))
        await msg.reply_text("\n".join(out))
        return
    done, bad = [], []
    for a in ctx.args[:20]:
        try:
            sid = int(a.lstrip("#"))
        except ValueError:
            bad.append(a)
            continue
        sig = await db.get_signal(sid)
        ws = await db.get_workspace(sig["workspace_id"]) if sig else None
        if not sig or not ws or not can_manage(uid, ws):
            bad.append(f"#{sid}")
            continue
        await db.cancel_signal(sid, "CANCELLED")
        await db.set_signal_excluded(sid, True)
        if ws["type"] == "group" and ws["group_chat_id"]:
            for mid in {sig["group_msg_id"], sig.get("result_msg_id")}:
                if mid:
                    try:
                        await ctx.bot.delete_message(ws["group_chat_id"], mid)
                    except Exception as ex:
                        log.info("delsig: post o'chmadi (#%s, %s): %s", sid, mid, ex)
        log.info("delsig: #%s olib tashlandi (uid=%s)", sid, uid)
        done.append(f"#{sid}")
    txt = ("✅ Olib tashlandi: " + ", ".join(done)) if done else "Hech narsa o'chirilmadi."
    if bad:
        txt += "\n⚠️ Topilmadi yoki huquq yo'q: " + ", ".join(bad)
    await msg.reply_text(txt)


_SITEPOST_TEXT = (
    "🚀 <b>Trade Controller endi kompyuteringizda!</b>\n\n"
    "Professional savdo terminali — Windows va macOS uchun <b>bepul</b> ilova:\n\n"
    "📊 Grafik, Volume Profile va 75+ chizma asbobi\n"
    "🌍 Tokyo / London / New York sessiyalari\n"
    "💱 Binance, Bybit, Bitget, MEXC va boshqa birjalarda savdo\n"
    "🏆 Dip Funded prop-hisoblari\n"
    "🧪 Simulyator — virtual pul bilan mashq\n"
    "👥 Telegram guruhlarni boshqarish\n"
    "📒 Bepul savdo kundaligi\n\n"
    "🌐 tradecontroller.app"
)


async def cmd_sitepost(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """487p: sayt/kompyuter ilovasi e'loni — rasm (landing/og.jpg) + matn + 3 tugma. Faqat super-admin.
    `/sitepost` — avval faqat sizga namuna; `/sitepost go` — News Trade kanaliga (NEWS_CHANNEL_ID)."""
    uid = update.effective_user.id
    msg = update.effective_message
    if not is_admin(uid):
        return
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("💻 Yuklab olish (Windows / macOS)", url="https://tradecontroller.app/#desktop")],
        [InlineKeyboardButton("🌐 Saytga o'tish", url="https://tradecontroller.app/"),
         InlineKeyboardButton("📱 Telegram Mini App", url=f"https://t.me/{BOT_USERNAME or ctx.bot.username}?startapp")],
    ])
    go = bool(ctx.args) and ctx.args[0].lower() == "go"
    if go and not config.NEWS_CHANNEL_ID:
        await msg.reply_text("NEWS_CHANNEL_ID sozlanmagan.")
        return
    target = config.NEWS_CHANNEL_ID if go else msg.chat_id
    img = os.path.join(os.path.dirname(os.path.abspath(__file__)), "landing", "og.jpg")
    try:
        with open(img, "rb") as fh:
            sent = await ctx.bot.send_photo(target, InputFile(fh, "trade-controller.jpg"), caption=_SITEPOST_TEXT,
                                            parse_mode=ParseMode.HTML, reply_markup=kb)
    except Exception as e:  # noqa: BLE001
        log.warning("sitepost yuborilmadi", exc_info=True)
        await msg.reply_text(f"Yuborilmadi: {e}")
        return
    if go:
        await msg.reply_text(f"✅ Kanalga yuborildi (#{sent.message_id}).")
    else:
        await msg.reply_text("Bu namuna. Kanalga yuborish uchun: /sitepost go")


async def cmd_repost(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """383: /repost 1126 — bazada bor, lekin guruhga chiqmay qolgan ochiq signalni guruhga yuboradi
    (yangi signaldagi AYNI post: grafik, muallif, «Trade Controller orqali», tugmalar). Posti bor bo'lsa —
    faqat `/repost 1126 force` bilan. Faqat workspace egasi yoki super-admin."""
    uid = update.effective_user.id
    msg = update.effective_message
    if not ctx.args:
        await msg.reply_text("Foydalanish: /repost <signal raqami>")
        return
    try:
        sid = int(ctx.args[0].lstrip("#"))
    except ValueError:
        await msg.reply_text("Foydalanish: /repost <signal raqami>")
        return
    force = len(ctx.args) > 1 and ctx.args[1].lower() == "force"
    sig = await db.get_signal(sid)
    ws = await db.get_workspace(sig["workspace_id"]) if sig else None
    if not sig or not ws or not can_manage(uid, ws):
        await msg.reply_text(f"#{sid} topilmadi yoki huquq yo'q.")
        return
    if ws["type"] != "group" or not ws["group_chat_id"]:
        await msg.reply_text(f"#{sid} guruh/kanalga tegishli emas.")
        return
    if sig["status"] not in ("PENDING", "ACTIVE") or sig["excluded"]:
        await msg.reply_text(f"#{sid} ochiq emas (holati: {sig['status']}{', olib tashlangan' if sig['excluded'] else ''}).")
        return
    if sig["group_msg_id"] and not force:
        await msg.reply_text(f"#{sid} ning guruhda posti allaqachon bor. Baribir qayta yuborish: /repost {sid} force")
        return
    d = {"symbol": sig["symbol"], "side": sig["side"], "entry": float(sig["entry"]),
         "sl": float(sig["sl"]) if sig["sl"] is not None else None,
         "tps": [float(t) for t in sig["tps"]], "market": sig["market"],
         "entry_mode": sig["entry_mode"], "leverage": sig["leverage"]}
    photo = None
    if not sig["chart_file_id"]:
        try:
            photo = await db.chart_png_get(sid)          # 552: rich postdan saqlangan asl grafik
        except Exception:
            photo = None
    if not sig["chart_file_id"] and not photo:
        try:
            buf = await asyncio.wait_for(chart.setup_chart(d, ws["name"], ctx.bot.username,
                                                           tf=sig["chart_tf"] or "1h"), 15)
            photo = buf.getvalue() if buf else None
        except Exception:
            log.warning("repost: grafik yasalmadi (#%s)", sid, exc_info=True)
    author = sig["author_id"] or uid
    try:
        ch = await ctx.bot.get_chat(author)
        uname, fname = ch.username, ch.first_name
    except Exception:
        uname = fname = None
    mid = await post_group_signal(ctx.bot, ws, sid, d, author, uname, fname,
                                  post_file_id=sig["chart_file_id"], photo=photo)
    log.info("repost: #%s -> ws#%s msg=%s (uid=%s)", sid, ws["id"], mid, uid)
    await msg.reply_text(f"✅ #{sid} «{ws['name']}» ga yuborildi." if mid else
                         f"❌ #{sid} yuborilmadi — botning guruhdagi huquqlarini tekshiring.")


async def cmd_richtest(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """372: /richtest — FAQAT super-admin. Namunaviy signal postini rich xabar sifatida
    (rasm + matn + «🤖 Trade Controller orqali» tugmasi) O'ZIGA yuboradi; xato bo'lsa
    Telegram javobini ko'rsatadi. Guruhlarda yoqish — Railway'da `RICH_POSTS=1`."""
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    d = {"symbol": "BTCUSDT", "side": "LONG", "entry": 104200.0, "sl": 101500.0,
         "tps": [106800.0, 109500.0], "market": "crypto", "entry_mode": "market", "leverage": 10}
    ws = {"type": "group", "owner_id": uid, "id": 0, "lang": "uz", "name": "Test"}
    body = premoji(draft_text(d, None, "uz"))
    img = Image.new("RGB", (1200, 630), (11, 11, 12))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    try:
        await rich_send(ctx.bot, uid, body, await promo_button(ctx.bot, ws), buf, force=True,
                        reply_markup=_open_on_cex_kb(0, d, "uz"))
        await update.message.reply_text(
            f"✅ Rich xabar yuborildi (premium emoji: {'bor' if PROMO_EMOJI else 'yo‘q — oddiy 🤖'}). "
            f"Guruhlarda hozir: {'YOQIQ' if RICH_POSTS else 'o‘chiq (RICH_POSTS=1 kerak)'}.")
    except Exception as ex:
        await update.message.reply_text(f"❌ Rich xabar rad etildi: {ex}")


async def cmd_charttest(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/charttest TLM (yoki TSLA, EURUSD) — FAQAT super-admin. News Trade AI
    jonli grafik mexanizmini (post + har necha soniyada qayta chizish)
    haqiqiy tiker bilan sinaydi — surge (hajm/pasayish) yoki SEC mantig'i
    ISHTIROKISIZ. Tiker `NEWS_MARKETS` bo'yicha kripto/aksiya/forex
    orasida avtomatik topiladi (xuddi haqiqiy yangilik pipeline'idagi
    kabi `_resolve_news_symbol` orqali) — faqat kriptoga cheklanmagan.
    Doimiy diagnostika vositasi sifatida qoldirildi, foydalanuvchilar
    ro'yxatiga (set_my_commands) ataylab qo'shilmagan."""
    uid = update.effective_user.id
    if not is_admin(uid):
        return
    lang = await user_lang(uid)
    if not ctx.args:
        await update.message.reply_text(i18n.t("adm.ct_usage", lang))
        return
    if not config.NEWS_CHANNEL_ID:
        await update.message.reply_text(i18n.t("adm.ct_no_channel", lang))
        return

    raw = ctx.args[0]
    symbol, market = await _resolve_news_symbol(raw)
    if not symbol:
        await update.message.reply_text(
            i18n.t("adm.ct_no_symbol", lang, sym=html.escape(raw)))
        return

    # Kripto 24/7 savdo qiladi — oxirgi 60 daqiqa yetarli. Aksiya/forex
    # bozori yopiq bo'lishi mumkin (kecha/dam olish kuni) — 1m sham
    # oxirgi 60 daqiqada umuman bo'lmasligi mumkin, shuning uchun
    # surge_scan_job'dagi kabi kengroq oyna (1h, 4 kun) ishlatiladi —
    # bu oxirgi savdo sessiyasini deyarli har doim qamrab oladi.
    tf, before_ms = ("1m", 60 * 60_000) if market == "crypto" else ("1h", 4 * 86_400_000)

    now = datetime.now(timezone.utc)
    await update.message.reply_text(
        i18n.t("adm.ct_drawing", lang, sym=symbol, market=market))
    try:
        rendered = await _news_render(symbol, market, now, tf=tf,
                                      before_ms=before_ms, label="Sinov")
    except Exception:
        log.exception("charttest render xato (%s)", symbol)
        rendered = None
    if rendered is None:
        await update.message.reply_text(i18n.t("adm.ct_failed", lang))
        return
    photo, live_pct = rendered

    external_key = f"test:{symbol}:{now.isoformat()}"
    eid = await db.insert_news_event(
        source="test", external_key=external_key, symbol=symbol, market=market,
        headline_en=f"Manual chart test: {symbol}", translation_uz=None,
        insight_uz=None, event_at=now, posted=False)

    caption = f"🧪 <b>Sinov</b> — {html.escape(symbol)}\nHar {config.NEWS_REFRESH_SECONDS}s yangilanadi."
    buttons = await _signal_buttons(symbol, market, ctx.bot.username)
    try:
        sent = await ctx.bot.send_photo(
            config.NEWS_CHANNEL_ID, InputFile(photo, "test.png"),
            caption=caption, parse_mode=ParseMode.HTML, reply_markup=buttons)
    except (TimedOut, NetworkError):
        log.exception("charttest post qilinmadi — tarmoq (%s)", symbol)
        await update.message.reply_text(i18n.t("adm.ct_network", lang, sym=raw))
        return
    except Exception:
        log.exception("charttest post qilinmadi (%s)", symbol)
        await update.message.reply_text(i18n.t("adm.ct_post_failed", lang))
        return
    if eid is not None:
        await db.set_news_message(
            eid, sent.message_id, caption,
            render_tf=tf, render_before_ms=before_ms, render_label="Sinov")
        await _add_share_button(ctx.bot, config.NEWS_CHANNEL_ID, sent.message_id, buttons, sent=sent)


# ─────────────────────────── Telethon login (admin) ───────────────────────────
# MarketTwits kabi begona kanallarni tinglash uchun userbot bir martalik
# telefon-kod bilan login qilinishi kerak — buni admin shu uchta buyruq
# bilan, TO'G'RIDAN-TO'G'RI shu botga yozib amalga oshiradi (kod
# rivojlantirish muhitida emas, jonli serverda ishlaydi — tgsource.py
# yuqoridagi izohiga qarang).

async def cmd_tg_login(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        return
    lang = await user_lang(update.effective_user.id)
    if not tgsource.enabled():
        await update.message.reply_text(i18n.t("adm.tg_no_keys", lang))
        return
    if not ctx.args:
        await update.message.reply_text(i18n.t("adm.tg_login_usage", lang))
        return
    phone = ctx.args[0]
    try:
        await tgsource.login_send_code(phone)
    except Exception:
        log.exception("Telethon kod so'ralmadi")
        await update.message.reply_text(i18n.t("adm.tg_code_err", lang))
        return
    await update.message.reply_text(i18n.t("adm.tg_code_sent", lang))


async def cmd_tg_code(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        return
    lang = await user_lang(update.effective_user.id)
    if not ctx.args:
        await update.message.reply_text(i18n.t("adm.tg_code_usage", lang))
        return
    try:
        result = await tgsource.login_submit_code(ctx.args[0])
    except Exception:
        log.exception("Telethon kod tasdiqlanmadi")
        await update.message.reply_text(i18n.t("adm.tg_code_bad", lang))
        return
    if result == "need_password":
        await update.message.reply_text(i18n.t("adm.tg_need_pw", lang))
        return
    await _start_markettwits_listener(ctx.bot)
    await update.message.reply_text(i18n.t("adm.tg_ok", lang))


async def cmd_tg_password(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        return
    lang = await user_lang(update.effective_user.id)
    if not ctx.args:
        await update.message.reply_text(i18n.t("adm.tg_pw_usage", lang))
        return
    password = " ".join(ctx.args)
    try:
        await tgsource.login_submit_password(password)
    except Exception:
        log.exception("Telethon parol tasdiqlanmadi")
        await update.message.reply_text(i18n.t("adm.tg_pw_bad", lang))
        return
    await _start_markettwits_listener(ctx.bot)
    await update.message.reply_text(i18n.t("adm.tg_ok", lang))


async def cmd_tg_test(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Haqiqiy kanal postini kutmasdan, xohlagan matnni to'g'ridan-to'g'ri
    MarketTwits quvuridan (hashtag -> tiker -> grafik -> post) o'tkazib
    ko'radi — /tg_login/koda muvaffaqiyatli kirilganini kutmasdan ham
    ishlaydi (bu buyruq listener'ga bog'liq emas). Matnda RESOLVE
    bo'ladigan #hashtag bo'lishi shart (masalan #BTC, #SUI, #AAPL)."""
    if not is_admin(update.effective_user.id):
        return
    lang = await user_lang(update.effective_user.id)
    text = " ".join(ctx.args) if ctx.args else ""
    if not text:
        await update.message.reply_text(i18n.t("adm.tgt_usage", lang))
        return
    await update.message.reply_text(i18n.t("adm.tgt_running", lang))
    fake_msg_id = int(datetime.now(timezone.utc).timestamp())
    await _process_markettwits_message(
        ctx.bot, "sinov", fake_msg_id, text, datetime.now(timezone.utc))
    await update.message.reply_text(i18n.t("adm.tgt_done", lang))


# ─────────────────────────── Ishga tushirish ───────────────────────────

# Bir martalik tuzatishlar — `bot_settings`da o'z belgisini qo'yadi, qayta
# ishlamaydi (konteyner qayta tushsa ham). Foydalanuvchi so'rovi: "#121'dagi
# kabi (allaqachon 'tegilgan' stop) xato bilan yopilgan signallar Madrimov
# guruhining ommaviy statistikasini buzgan — buni 1 marta 0'ga qaytarib
# ber, keyingi safar o'zim /tuzat orqali qilaman". Bitta workspace aniq
# TOPILMASA (0 yoki bir nechta mos keladigan nom) — HECH NARSA qilinmaydi,
# faqat aniq loglanadi (noto'g'ri workspace'ga tegib ketmaslik uchun).
async def _run_one_time_fixes() -> None:
    flag = "onetime_reset_madrimov_stats"
    if await db.get_setting(flag):
        return
    try:
        matches = await db.find_workspaces_by_name("madrimov")
        if len(matches) != 1:
            log.warning(
                "Bir martalik tuzatish: 'madrimov' bo'yicha %d ta workspace topildi "
                "(aniq 1 ta kutilgan edi) — HECH NARSA qilinmadi: %s",
                len(matches), [(m["id"], m["name"]) for m in matches])
        else:
            ws = matches[0]
            result = await db.reset_workspace_stats(ws["id"])
            log.info(
                "Bir martalik tuzatish: '%s' (id=%s) statistikasi 0'ga qaytarildi — "
                "%d ta signal hisobdan chiqarildi, depozit %+.2f o'zgardi",
                ws["name"], ws["id"], result["excluded_count"], result["deposit_delta"])
    except Exception:
        log.exception("Bir martalik tuzatish xato bilan tugadi")
    await db.set_setting(flag, "done")


async def _fix_size_979(bot) -> None:
    """234: #979 EPICUSDT summasi TP/SL so'roviga yutilib ketgan edi —
    egasi aytgan 30 000$ bir marta yoziladi va natija puli depozitga
    qo'shiladi (`_save_alloc`). Faqat signal aynan EPICUSDT, summasiz va
    yopilgan bo'lsa; bayroq bilan ikkinchi marta ishlamaydi."""
    flag = "onetime_size_979"
    if await db.get_setting(flag):
        return
    note = "o'zgarish yo'q"
    try:
        sig = await db.get_signal(979)
        ws = await db.get_workspace(sig["workspace_id"]) if sig else None
        if (sig and ws and sig["symbol"] == "EPICUSDT" and sig["alloc_amount"] is None
                and wsx(ws, sig)["deposit"] is not None):
            w = wsx(ws, sig)
            before = float(w["deposit"])
            await _save_alloc(sig, w, 30000.0)
            after = float(wsx(await db.get_workspace(ws["id"]), sig)["deposit"])
            note = (f"#979 EPICUSDT: summa 30,000$ yozildi ({ws['name']}), "
                    f"natija {sig['status']} {float(sig['pnl_pct'] or 0):+.2f}%, "
                    f"depozit {before:,.2f}$ → {after:,.2f}$")
        else:
            note = "#979: shart mos kelmadi — hech narsa qilinmadi"
        log.warning("Bir martalik tuzatish: %s", note)
    except Exception as e:
        log.exception("#979 summa tuzatish xato")
        note = f"#979 xato: {type(e).__name__}: {e}"
    await db.set_setting(flag, "done")
    for admin in config.ADMIN_IDS:
        try:
            await bot.send_message(admin, "🛠 " + note)
        except Exception:
            pass


async def _fix_whales_join(bot) -> None:
    """251: egasining so'rovi — "Whales Uzb" yopiq guruhiga qo'shilish tugmasi
    @mamurjonpaybot (egasining o'z to'lov boti) orqali. Qo'lda biriktiriladi
    (`pm_manual`), Pay Members tekshiruvi uni o'chirmaydi. Faqat nomi aynan
    shu, egasi super-admin bo'lgan bitta guruh bo'lsa; bir marta."""
    flag = "onetime_whales_join"
    if await db.get_setting(flag):
        return
    try:
        rows = [r for r in await db.find_group_by_exact_name("Whales Uzb")
                if r["owner_id"] in config.ADMIN_IDS]
        if len(rows) == 1:
            await db.set_pm_bot_manual(rows[0]["id"], "mamurjonpaybot")
            note = f"Whales Uzb (id={rows[0]['id']}): qo'shilish tugmasi → @mamurjonpaybot"
        else:
            note = f"Whales Uzb: {len(rows)} ta mos guruh — hech narsa qilinmadi"
        log.warning("Bir martalik tuzatish: %s", note)
    except Exception as e:
        log.exception("Whales Uzb qo'shilish tuzatishi xato")
        note = f"Whales Uzb xato: {type(e).__name__}"
    await db.set_setting(flag, "done")
    for admin in config.ADMIN_IDS:
        try:
            await bot.send_message(admin, "🛠 " + note)
        except Exception:
            pass


# 211: bir martalik yangilanish e'loni — rasm + matn BARCHA foydalanuvchilarga
# (oddiy broadcast yo'li bilan). Bayroq YUBORISHDAN OLDIN qo'yiladi: qayta
# ishga tushishda ikkinchi marta ketgandan ko'ra yetmay qolgani yaxshi.
ANNOUNCE_KEY = "announce_2026_12_web"   # 617: web versiya, video mukofoti, g'oyalar...
ANNOUNCE_FILE = "2026-12-web"    # announce/<nom>.png va .txt
ANNOUNCE_BTN = ("📈 Ilovani ochish", "?tab=dip&seg=earn")   # 344: tugma matni + ilova manzili qo'shimchasi
ANNOUNCE_START = "earn"   # 442: kanaldagi tugma — t.me/<bot>?startapp=<shu>
_ANNOUNCE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "announce")


# 591: avval faqat adminga ko'rinish (preview); egasi tasdiqlagach False (617: «ha yubor»)
ANNOUNCE_HOLD = False
ANNOUNCE_PREV_KEY = "announce_2026_12_web_prev2"   # 617: matn va rasmlar o'zgardi — ko'rinish qayta


def _ann_album(name: str | None = None) -> list[str]:
    """442: `announce/<ANNOUNCE_FILE>/` papkasida rasmlar bo'lsa — albom (2–10 ta, nom tartibida)."""
    d = os.path.join(_ANNOUNCE_DIR, name or ANNOUNCE_FILE)
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith((".jpg", ".jpeg", ".png"))][:10]


async def _ann_send(bot, chat_id, caption: str, kb, name: str | None = None) -> tuple[list[int], int | None]:
    """E'lonni yuborish: albom bo'lsa — rasmlar + ostida tugmali matn (albomga tugma qo'yib bo'lmaydi);
    aks holda bitta rasm + izoh + tugma. Qaytaradi: (xabar id'lari, tugmali xabar id yoki None)."""
    caption = premoji(html.escape(caption, quote=False))   # 591: premium emoji (xaritada bo'lsa)
    album = _ann_album(name)
    if len(album) >= 2:
        from telegram import InputMediaPhoto
        files = [open(p, "rb") for p in album]
        try:
            msgs = await bot.send_media_group(chat_id, [InputMediaPhoto(f) for f in files])
        finally:
            for f in files:
                f.close()
        btn = await bot.send_message(chat_id, caption, reply_markup=kb, disable_web_page_preview=True,
                                     parse_mode=ParseMode.HTML)
        return [m.message_id for m in msgs], btn.message_id
    name = name or ANNOUNCE_FILE
    mp4 = os.path.join(_ANNOUNCE_DIR, name + ".mp4")
    if os.path.exists(mp4):      # 591: harakatli (animatsiya) e'lon — ovozsiz mp4
        with open(mp4, "rb") as f:
            msg = await bot.send_animation(chat_id, f, caption=caption[:1024], reply_markup=kb, parse_mode=ParseMode.HTML,
                                           width=1080, height=1350, duration=8)
        return [msg.message_id], None
    with open(os.path.join(_ANNOUNCE_DIR, name + ".png"), "rb") as f:
        msg = await bot.send_photo(chat_id, f, caption=caption, reply_markup=kb, parse_mode=ParseMode.HTML)
    return [msg.message_id], None


async def announce_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if ANNOUNCE_HOLD or not config.ADMIN_IDS or await db.get_setting(ANNOUNCE_KEY):
        return
    await db.set_setting(ANNOUNCE_KEY, "started")
    admin = min(config.ADMIN_IDS)
    try:
        with open(os.path.join(_ANNOUNCE_DIR, ANNOUNCE_FILE + ".txt"), encoding="utf-8") as f:
            caption = f.read().strip()
        ids, btn = await _ann_send(ctx.bot, admin, caption, _announce_kb())
    except Exception:
        log.exception("E'lon tayyorlanmadi — broadcast boshlanmadi")
        return
    log.info("E'lon broadcast boshlandi (admin=%s, msg=%s, tugma=%s)", admin, ids, btn)
    data = {"admin": admin, "from_chat": admin, "markup": _announce_kb()}
    if btn:
        data.update(msg_ids=ids, after=btn)
    else:
        data["msg_id"] = ids[0]
    ctx.job_queue.run_once(run_broadcast, 3, data=data)


# 345: o'sha e'lon "Mamurjon mt" kanaliga ham (bir marta). Kanalda web_app tugma
# ishlamaydi — `t.me/<bot>?startapp=wallet` (ilova Birja bo'limida ochiladi).
ANNOUNCE_CH_KEY = "announce_2026_12_web_ch"
ANNOUNCE_CH_CHAT = "@tradecontroller"


async def _ann_channel():
    """591: e'lon kanali — «Trade Controller» (nomi bo'yicha, bot ulangan kanal)."""
    async with db.pool().acquire() as c:
        return await c.fetchrow(
            "SELECT id, name, group_chat_id FROM workspaces WHERE is_channel AND group_chat_id IS NOT NULL "
            "AND regexp_replace(lower(name), '[^a-z]', '', 'g') LIKE 'tradecontroller%' ORDER BY id LIMIT 1")


async def announce_preview_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """591: ANNOUNCE_HOLD paytida — post faqat adminlarga (bir marta), kanal va qabul qiluvchilar soni bilan."""
    if not ANNOUNCE_HOLD or not config.ADMIN_IDS or await db.get_setting(ANNOUNCE_PREV_KEY):
        return
    await db.set_setting(ANNOUNCE_PREV_KEY, "sent")
    try:
        with open(os.path.join(_ANNOUNCE_DIR, ANNOUNCE_FILE + ".txt"), encoding="utf-8") as f:
            caption = f.read().strip()
        ch = await _ann_channel()
        n = len(await db.broadcast_targets())
        info = ("👀 E'lon ko'rinishi (hali hech kimga yuborilmadi).\n"
                f"Foydalanuvchilar: {n}\n"
                + (f"Kanal: {ch['name']} (ws={ch['id']}, chat={ch['group_chat_id']})" if ch
                   else "Kanal: «Trade Controller» topilmadi — bot kanalga ulanmagan"))
        for adm in sorted(config.ADMIN_IDS):
            await _ann_send(ctx.bot, adm, caption, _announce_kb())
            await ctx.bot.send_message(adm, info)
    except Exception:
        log.exception("E'lon ko'rinishi yuborilmadi")


async def announce_channel_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if ANNOUNCE_HOLD or await db.get_setting(ANNOUNCE_CH_KEY):
        return
    # 617: kanal — @tradecontroller («Trade Controller | Announcements»), faqat ingliz tilida
    # (`<ANNOUNCE_FILE>-en` albomi va matni). Bot u yerda admin bo'lishi shart.
    row = await _ann_channel()
    chat = row["group_chat_id"] if row else ANNOUNCE_CH_CHAT
    en = ANNOUNCE_FILE + "-en"
    name = en if os.path.exists(os.path.join(_ANNOUNCE_DIR, en + ".txt")) else ANNOUNCE_FILE
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(
        "📈 Open the app" if name == en else ANNOUNCE_BTN[0], url=f"https://t.me/{BOT_USERNAME}?startapp={ANNOUNCE_START}",
        api_kwargs={"style": "success"})]]) if BOT_USERNAME else None
    try:
        with open(os.path.join(_ANNOUNCE_DIR, name + ".txt"), encoding="utf-8") as f:
            caption = f.read().strip()
        await _ann_send(ctx.bot, chat, caption, kb, name)
        await db.set_setting(ANNOUNCE_CH_KEY, "sent")      # muvaffaqiyatdan keyin — xato bo'lsa keyingi ishga tushishda qayta urinadi
        log.info("E'lon kanalga yuborildi (%s, %s)", chat, name)
    except Exception:
        log.exception("E'lon kanalga yuborilmadi (%s) — bot kanalda adminmi?", chat)


# 356: rejalashtirilgan reklama posti — albom (3 rasm + izoh) va ostida tugmali xabar:
# "Mamurjon mt" kanali, News Trade kanali (NEWS_CHANNEL_ID) va botdagi hamma foydalanuvchilar.
PROMO_KEY = "promo_2026_11_mt_group"
PROMO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "announce", "promo-2026-11-mt")
PROMO_AT = datetime(2026, 11, 11, 4, 0, tzinfo=timezone.utc)    # 09:00 Toshkent (UTC+5)
PROMO_LATE = timedelta(hours=6)       # shundan kech bo'lsa — yuborilmaydi (eskirgan reklama)


def _promo_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("📖 Batafsil", url="https://mamurjon.com/#plans",
                                                       api_kwargs={"style": "success"})]])


async def _promo_send(bot, chat_id, caption: str) -> tuple[list[int], int]:
    from telegram import InputMediaPhoto
    files = [open(os.path.join(PROMO_DIR, f"{i}.jpg"), "rb") for i in (1, 2, 3)]
    try:
        msgs = await bot.send_media_group(chat_id, [InputMediaPhoto(f) for f in files])
    finally:
        for f in files:
            f.close()
    # Albomga tugma qo'yib bo'lmaydi — to'liq matn albom ostidagi postda, "Batafsil" tugmasi bilan.
    btn = await bot.send_message(chat_id, caption, parse_mode=ParseMode.HTML, reply_markup=_promo_kb(),
                                 disable_web_page_preview=True)
    return [m.message_id for m in msgs], btn.message_id


async def promo_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    now = datetime.now(timezone.utc)
    if now < PROMO_AT or now > PROMO_AT + PROMO_LATE or not config.ADMIN_IDS:
        return
    if await db.get_setting(PROMO_KEY):
        return
    await db.set_setting(PROMO_KEY, "started")       # avval bayroq — qayta ishga tushishda ikki marta ketmasin
    try:
        with open(os.path.join(PROMO_DIR, "caption.txt"), encoding="utf-8") as f:
            caption = f.read().strip()
    except Exception:
        log.exception("Reklama posti: izoh o'qilmadi")
        return
    admin = min(config.ADMIN_IDS)
    # kanallar
    chans = []
    try:
        async with db.pool().acquire() as c:
            row = await c.fetchrow(
                "SELECT group_chat_id FROM workspaces WHERE is_channel AND group_chat_id IS NOT NULL "
                "AND (lower(name) LIKE 'mamurjon mt%' OR id=290) ORDER BY (id=290) DESC, id LIMIT 1")
        if row:
            chans.append(("Mamurjon mt", row["group_chat_id"]))
    except Exception:
        log.exception("Reklama posti: Mamurjon mt kanali topilmadi")
    if config.NEWS_CHANNEL_ID:
        chans.append(("News Trade", config.NEWS_CHANNEL_ID))
    for name, cid in chans:
        try:
            await _promo_send(ctx.bot, cid, caption)
            log.info("Reklama posti kanalga yuborildi: %s", name)
        except Exception:
            log.exception("Reklama posti kanalga yuborilmadi: %s", name)
    # bot foydalanuvchilari — admin'ga yuborilgan nusxa hammaga ko'chiriladi
    try:
        ids, btn = await _promo_send(ctx.bot, admin, caption)
    except Exception:
        log.exception("Reklama posti adminga yuborilmadi — broadcast boshlanmadi")
        return
    log.info("Reklama posti broadcast boshlandi (albom %s, tugma %s)", ids, btn)
    ctx.job_queue.run_once(run_broadcast, 3, data={
        "admin": admin, "from_chat": admin, "msg_ids": ids, "after": btn, "markup": _promo_kb()})


# 729: Dip Funded Yangi yil aksiyasi (rasm va matnlar delta-prop `NEW_YEAR_GIFTS` dan aynan). Avval faqat adminga ko'rinish,
# hammaga — «Hammaga yuborish» tugmasidan keyin (`adm:dfny`). `dfny_2027` — ko'rinish, `dfny_2027:go` — boshlandi.
DFNY_KEY = "dfny_2027"
DFNY_DIR = os.path.join(_ANNOUNCE_DIR, "2027-01-dipfunded")
DFNY_END = datetime(2027, 1, 7, 19, 0, tzinfo=timezone.utc)      # 8-yanvar 00:00 Toshkent (delta-prop `NY_WINDOW`)
DFNY_URL = "https://dipfunded.com/gifts"
DFNY_BTN = {"uz": "🎁 Sovg'ani ochish", "ru": "🎁 Открыть подарок", "en": "🎁 Open your gift"}


async def _dfny_send(bot, chat_id: int, lang: str, photo) -> str:
    """Bitta post: rasm + matn + tugma. Qaytadi — rasmning file_id'si."""
    with open(os.path.join(DFNY_DIR, f"{lang}.txt"), encoding="utf-8") as f:
        cap = premoji(html.escape(f.read().strip(), quote=False))
    m = await bot.send_photo(chat_id, photo, caption=cap, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup([[
        InlineKeyboardButton(DFNY_BTN[lang], url=DFNY_URL, api_kwargs={"style": "success"})]]))
    return m.photo[-1].file_id


async def _dfny_app() -> None:
    """731: shu post ilovalarda ham (kaliti bitta — qayta yozilmaydi)."""
    tx = {}
    for lang in DFNY_BTN:
        with open(os.path.join(DFNY_DIR, f"{lang}.txt"), encoding="utf-8") as f:
            tx[lang] = f.read().strip()
    await db.app_msg_add(DFNY_KEY, tx, DFNY_END, DFNY_BTN, DFNY_URL, "/l/ad_ny_{lang}.webp")


async def dfny_preview_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if datetime.now(timezone.utc) < DFNY_END and await db.get_setting(DFNY_KEY + ":go"):       # 731 dan oldin yuborilgan bo'lsa ham ilovaga tushsin
        await _dfny_app()
    if datetime.now(timezone.utc) >= DFNY_END or not config.ADMIN_IDS or not await db.setting_claim(DFNY_KEY):
        return
    admin = min(config.ADMIN_IDS)
    try:
        with open(os.path.join(DFNY_DIR, "post.jpg"), "rb") as f:
            fid = await _dfny_send(ctx.bot, admin, "uz", f)
        for lang in ("ru", "en"):
            await _dfny_send(ctx.bot, admin, lang, fid)
        await db.set_setting(DFNY_KEY, "prev:" + fid)
        await ctx.bot.send_message(admin, "👀 Dip Funded Yangi yil posti — hali hech kimga yuborilmadi. Har kimga o'z tilida bittasi boradi.\n"
                                   f"Qabul qiluvchilar: {len(await db.broadcast_targets())} tagacha.",
                                   reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Hammaga yuborish", callback_data="adm:dfny")]]))
    except Exception:
        log.exception("Dip Funded posti ko'rinishi yuborilmadi")


async def _dfny_go(ctx, admin: int) -> str:
    """Tugma bosildi: bir marta boshlanadi (bayroq yuborishdan oldin), aksiya tugagan bo'lsa — yo'q."""
    v = await db.get_setting(DFNY_KEY) or ""
    if datetime.now(timezone.utc) >= DFNY_END:
        return "Aksiya tugagan — yuborilmadi."
    if not v.startswith("prev:") or not await db.setting_claim(DFNY_KEY + ":go"):      # ikki marta bosilsa ham bitta yuborish
        return "Bu post allaqachon yuborilgan yoki yuborilyapti."
    await _dfny_app()
    ctx.job_queue.run_once(run_broadcast, 1, data={"admin": admin, "from_chat": admin, "msg_ids": [0], "dfny": v[5:]})
    return "Yuborish boshlandi. Tugagach hisobot keladi."


def _announce_kb():
    """253: e'lon ostidagi tugma — Mini App (shaxsiy chatda web_app ishlaydi)."""
    if not config.WEB_URL:
        return None
    return InlineKeyboardMarkup([[InlineKeyboardButton(
        ANNOUNCE_BTN[0], web_app=WebAppInfo(url=f"{config.WEB_URL}/app{ANNOUNCE_BTN[1]}"),
        api_kwargs={"style": "success"})]])


async def migrate_td_signals(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """308: Twelve Data olib tashlandi. Hali ochiq forex/aksiya signallari MEXC'dagi
    ekvivalentiga o'tkaziladi: metall (XAUUSD -> GOLD/XAUT, XAG -> SILVER) va aksiya
    tokeni (AAPL -> AAPLONUSDT). Haqiqiy forex juftligi (EURUSD) MEXC'da yo'q — uni
    tasodifiy tokenga bog'lamaslik uchun `resolve(probe=True)` ATAYLAB ishlatilmaydi.
    O'tkazilmaganlar kuzatilmaydi (tracker `_offline`) — adminlarga ro'yxat yuboriladi."""
    try:
        rows = await db.td_open_signals()
    except Exception:
        log.exception("Eski forex/aksiya signallari o'qilmadi")
        return
    if not rows:
        return
    moved, left = [], []
    for r in rows:
        sym = None
        try:
            sym = await exchange.resolve_metal(r["symbol"])
            if not sym and r["market"] == "stock":
                sym = await exchange.resolve_stock_token(r["symbol"])
        except Exception:
            log.warning("MEXC ekvivalenti tekshirilmadi (#%s)", r["id"], exc_info=True)
        if sym:
            await db.move_signal_to_mexc(r["id"], sym)
            moved.append(f"#{r['id']} {r['symbol']} → {sym}")
        else:
            left.append(f"#{r['id']} {r['symbol']} ({r['market']})")
    log.info("Twelve Data signallari: o'tkazildi %d, qoldi %d", len(moved), len(left))
    txt = "🔁 <b>Twelve Data o'chirildi</b> — ochiq forex/aksiya signallari:\n"
    if moved:
        txt += "\n✅ MEXC'ga o'tkazildi:\n" + "\n".join(html.escape(x) for x in moved)
    if left:
        txt += ("\n\n⚠️ MEXC'da ekvivalenti yo'q — endi kuzatilmaydi, qo'lda yoping:\n"
                + "\n".join(html.escape(x) for x in left))
    for a in config.ADMIN_IDS:
        try:
            await ctx.bot.send_message(a, txt, parse_mode=ParseMode.HTML)
        except Exception:
            log.warning("Admin %s ga xabar ketmadi", a)


async def post_init(app: Application) -> None:
    global BOT_USERNAME, MAIN_APP
    try:
        me = await app.bot.get_me()
        BOT_USERNAME = me.username
        MAIN_APP = bool(getattr(me, "has_main_web_app", None) or (me.api_kwargs or {}).get("has_main_web_app"))
        log.info("Bot: @%s, Main Mini App: %s", BOT_USERNAME, MAIN_APP)
    except Exception:
        log.warning("Bot nomi olinmadi — News ulashish tugmasi eski usulda", exc_info=True)
    # Bir martalik baza ko'chirish (196): `MOVE_DB_TO` bo'lsa — hech qanday
    # job/handler ishlamasdan OLDIN eski bazadan yangisiga ko'chiriladi va
    # muvaffaqiyatli bo'lsa jarayon yangi baza bilan davom etadi.
    move = None
    target = os.getenv("MOVE_DB_TO", "").strip()
    if target and target != config.DATABASE_URL:
        try:
            move = await dbmove.run(config.DATABASE_URL, target)
        except Exception as e:     # hech qachon botni yiqitmasin
            log.exception("Baza ko'chirish kutilmagan xato")
            move = ("failed", f"{type(e).__name__}: {e}")
        log.warning("Baza ko'chirish: %s — %s", *move)
        if move[0] in ("moved", "already"):
            config.DATABASE_URL = target
    # Eski bazadagi kod sxemasida yo'q jadvallarni arxivlash (196) — eski
    # servis o'chirilishidan oldin bir marta. Bo'sh yoki joriy baza bo'lsa jim.
    legacy = os.getenv("COPY_LEGACY_FROM", "").strip()
    if legacy and legacy != config.DATABASE_URL:
        try:
            note = await dbmove.copy_legacy(legacy, config.DATABASE_URL)
        except Exception as e:
            log.exception("Eski jadvallar arxivlanmadi")
            note = f"xato: {type(e).__name__}: {e}"
        log.warning("Eski jadvallar: %s", note)
        move = ("legacy", note)
    await db.init()
    log.info("Baza tayyor. Super-adminlar: %s", config.ADMIN_IDS)
    if move and move[0] != "already":
        for admin in config.ADMIN_IDS:
            try:
                await app.bot.send_message(
                    admin, f"🗄 Baza ko'chirish: {move[0]}\n{move[1]}"[:4000])
            except Exception:
                log.warning("Ko'chirish natijasi adminga yuborilmadi (%s)", admin)
    await tournament.load_active()
    await _run_one_time_fixes()
    await _fix_size_979(app.bot)
    await _fix_whales_join(app.bot)
    try:
        n = await db.dip_backfill(config.DIP_PER_REF)
        if n:
            log.warning("DIP: oldingi %s ta taklif uchun DIP yozildi", n)
    except Exception:
        log.exception("DIP backfill")
    # Uchala tilda: Telegram foydalanuvchi ilovasining tiliga qarab
    # ro'yxatni o'zi tanlaydi; boshqa tillarda — o'zbekcha (standart).
    for code in (None, "ru", "en"):
        cmds = [(c, d[code or "uz"]) for c, d in i18n.BOT_COMMANDS
                if c != "dipfunded" or dipfunded.enabled()]
        try:
            await app.bot.set_my_commands(cmds, language_code=code)
        except Exception:
            log.warning("Buyruqlar ro'yxati o'rnatilmadi (%s)", code, exc_info=True)
    # Avvalgi ishga tushirishda /tg_login bilan allaqachon login qilingan
    # bo'lsa (sessiya Postgres'da saqlangan) — qayta login talab qilinmasdan
    # darhol tinglashni boshlaydi.
    # 245: chat pastidagi menyu tugmasi ("Web") — BotFather'da eski manzil
    # (ochiq sahifa) turardi. Har ishga tushishda yagona Mini App'ga (/app)
    # o'rnatiladi (barcha chatlar uchun standart).
    if config.WEB_URL:
        try:
            await app.bot.set_chat_menu_button(menu_button=MenuButtonWebApp(
                "Ilova", WebAppInfo(url=f"{config.WEB_URL}/app")))
        except Exception:
            log.warning("Menyu tugmasi o'rnatilmadi", exc_info=True)
    await _start_markettwits_listener(app.bot)


async def post_shutdown(app: Application) -> None:
    await tgsource.close()
    await exchange.close()
    await futures.close()


async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    # Allaqachon ochiq bo'limning tugmasini qayta bosish (masalan
    # statistikadagi "Barchasi") — Telegram "message is not modified" deydi.
    # Bu xato emas: ekran allaqachon to'g'ri, odamga xato xabari kerak emas.
    if isinstance(ctx.error, BadRequest) and "not modified" in str(ctx.error).lower():
        return
    log.exception("Ishlov berishda xato", exc_info=ctx.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                i18n.t("err.generic", await user_lang(update.effective_user.id)))
        except Exception:
            pass


def main() -> None:
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN o'rnatilmagan — bot ishga tusha olmaydi.")
    app = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # group=-1 — hamma narsadan OLDIN: foydalanuvchini yozadi va majburiy
    # obunani tekshiradi (obuna bo'lmasa ApplicationHandlerStop bilan to'xtatadi).
    # 214: tarqatish uchun yuborilgan xabar (albom, video, hujjat...) — gate'dan
    # ham oldin; faqat admin "xabar kutilmoqda" holatida bo'lsa ishlaydi.
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND,
                                   bc_capture), group=-2)
    app.add_handler(PreCheckoutQueryHandler(on_pro_precheckout), group=-3)   # 532: Pro to'lovi (Stars)
    # 689: murojaat — majburiy obuna tekshiruvidan oldin (o'z guruhi; to'lov xabarlariga tegmaydi)
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.SUCCESSFUL_PAYMENT, sup_capture), group=-4)
    app.add_handler(CallbackQueryHandler(on_sup_btn, pattern=r"^sup:ask$"), group=-4)
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, on_pro_paid), group=-3)
    app.add_handler(TypeHandler(Update, on_widget_update), group=-2)     # 363: widjet so'rovlari
    app.add_handler(TypeHandler(Update, gate), group=-1)
    app.add_handler(CallbackQueryHandler(on_subcheck, pattern=r"^subcheck$"))
    # Kanal ulash: bot kanalga admin qilinganda Telegram shu yangilanishni
    # yuboradi (kanalda `/setup` yozib bo'lmaydi — `on_my_chat_member`
    # izohiga qarang).
    app.add_handler(ChatMemberHandler(on_my_chat_member,
                                      ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(on_channel_connect, pattern=r"^chsetup:"))
    app.add_handler(CallbackQueryHandler(on_channel_cancel, pattern=r"^chsetup_no$"))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("earn", cmd_dip_tasks))
    app.add_handler(CallbackQueryHandler(on_admin, pattern=r"^adm:"))
    app.add_handler(CallbackQueryHandler(on_bn_review, pattern=r"^bn(ok|no):\d+$"))
    app.add_handler(CallbackQueryHandler(on_ugc_review, pattern=r"^ugc:(t|no|same|paid):\d+:\d+$"))
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler(["widgets", "vidjet"], cmd_widgets))
    app.add_handler(CallbackQueryHandler(on_widgets_cb, pattern=r"^wg:"))
    app.add_handler(CallbackQueryHandler(on_desk_cb, pattern=r"^dk:"))
    app.add_handler(CommandHandler("desklogout", cmd_desklogout))
    app.add_handler(CommandHandler(["aistop", "aioff"], cmd_aistop))
    app.add_handler(CommandHandler(["usdtok", "usdtno"], cmd_usdtrev))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("menu", cmd_start))
    app.add_handler(CommandHandler("setup", cmd_setup))
    app.add_handler(CommandHandler("bekor", cmd_bekor))
    app.add_handler(CommandHandler("til", cmd_til))
    app.add_handler(CommandHandler("dipfunded", cmd_dipfunded))
    # `lang:set:<kod>` AVVAL kelishi kerak — `lang:menu` bilan bir xil
    # prefiksda, aniqrog'i birinchi tekshirilsin.
    app.add_handler(CallbackQueryHandler(on_lang_set, pattern=r"^lang:set:"))
    app.add_handler(CallbackQueryHandler(on_lang_ws_set, pattern=r"^lang:ws:"))
    app.add_handler(CallbackQueryHandler(on_lang_menu, pattern=r"^lang:menu$"))
    app.add_handler(CommandHandler("stats", cmd_stats))
    # Faqat super-admin uchun — set_my_commands ro'yxatiga ataylab qo'shilmadi
    # (oddiy foydalanuvchi menyusida ko'rinmasin).
    app.add_handler(CommandHandler("tuzat", cmd_tuzat))
    app.add_handler(CommandHandler("qaytar", cmd_qaytar))
    app.add_handler(CommandHandler("eski", cmd_eski))
    app.add_handler(CommandHandler("karta", cmd_karta))
    app.add_handler(CommandHandler("charttest", cmd_charttest))
    app.add_handler(CommandHandler("richtest", cmd_richtest))
    app.add_handler(CommandHandler("delsig", cmd_delsig))
    app.add_handler(CommandHandler("repost", cmd_repost))
    app.add_handler(CommandHandler("sitepost", cmd_sitepost))  # 487p
    app.add_handler(CommandHandler("emoji", cmd_emoji))
    app.add_handler(CommandHandler("tg_login", cmd_tg_login))
    app.add_handler(CommandHandler("tg_code", cmd_tg_code))
    app.add_handler(CommandHandler("tg_password", cmd_tg_password))
    app.add_handler(CommandHandler("tg_test", cmd_tg_test))
    app.add_handler(CommandHandler("refhavola", cmd_ref_link))
    app.add_handler(CommandHandler("hisobot", cmd_digest))
    app.add_handler(CommandHandler("sahifa", cmd_page))
    app.add_handler(CallbackQueryHandler(on_fix, pattern=r"^fix:"))
    app.add_handler(CommandHandler("month", cmd_month))
    app.add_handler(CommandHandler("year", cmd_year))
    app.add_handler(CommandHandler("symbols", cmd_symbols))
    app.add_handler(CommandHandler("equity", cmd_equity))
    app.add_handler(CommandHandler("open", cmd_open))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CommandHandler("depozit", cmd_deposit))
    app.add_handler(CommandHandler(["fdepozit", "fdeposit"], cmd_fdeposit))
    app.add_handler(CommandHandler(["hajm", "size"], cmd_size))
    app.add_handler(CommandHandler("natijaqidir", cmd_result_search))
    app.add_handler(CommandHandler("public", cmd_public))
    app.add_handler(CommandHandler("havola", cmd_link))
    app.add_handler(CommandHandler("tasdiq", cmd_pending))
    app.add_handler(CommandHandler("pdf", cmd_pdf))
    app.add_handler(CommandHandler("yordam", cmd_help))
    app.add_handler(CommandHandler("top", cmd_top))
    app.add_handler(CommandHandler("taklif", cmd_invite))
    app.add_handler(CallbackQueryHandler(on_ref_code_start, pattern=r"^refcode$"))
    app.add_handler(CallbackQueryHandler(on_dip_withdraw, pattern=r"^dipw:(ok|no|retry):\d+$"))
    app.add_handler(CallbackQueryHandler(on_dip_app, pattern=r"^dipapp:(ok|no):\d+:\d+$"))
    app.add_handler(CallbackQueryHandler(on_dip_task_toggle, pattern=r"^dipt:(on|off):\d+$"))
    app.add_handler(CallbackQueryHandler(on_dip_extend, pattern=r"^(dipext:\d+|dipextok:\d+:\d+)$"))
    app.add_handler(CallbackQueryHandler(on_button, pattern=r"^(okc|nopic|pic|go|no|ed|tf|bk):"))
    app.add_handler(CallbackQueryHandler(on_signal_copy, pattern=r"^sigcopy:"))
    app.add_handler(CallbackQueryHandler(on_alloc_skip, pattern=r"^allocskip:"))
    app.add_handler(CallbackQueryHandler(on_alloc_topup, pattern=r"^alloctop:"))
    app.add_handler(CallbackQueryHandler(on_alloc_again, pattern=r"^allocagain:"))
    # `^alloc:` OXIRIDA: ikkinchi nuqta talab qilingani uchun u
    # "alloctop:"/"allocagain:" ga mos kelmaydi, lekin tartib baribir
    # aniq bo'lgani ma'qul.
    app.add_handler(CallbackQueryHandler(on_alloc_pick, pattern=r"^alloc:"))
    app.add_handler(CallbackQueryHandler(on_tpsl_button, pattern=r"^tpsl:"))
    app.add_handler(CallbackQueryHandler(on_menu, pattern=r"^m:"))
    app.add_handler(CallbackQueryHandler(on_membersig_toggle, pattern=r"^membersig:"))
    app.add_handler(CallbackQueryHandler(show_menu, pattern=r"^menu(:back)?$"))
    app.add_handler(CallbackQueryHandler(
        on_df, pattern=(r"^df:(home|l|set|sa|sc|st:\d+|eq:\d+|j:\d+:\d+|c:\d+:\d+|a:\d+|b:\d+|B:\d+"
                        r"|x:\d+:\d+|m:\d+:\d+|sm:\d+|sp:\d|wa:\d+:\d+|wk:\d+|wt:\d+:[ml]"
                        r"|ct:\d+:\d+:(classic|sherdor|emerald|moon|blueeye):(post|story)|wy:\d+:" + DF_SYM + r"|p:\d+:" + DF_SYM
                        + r"|[sS]:\d+:" + DF_SYM + r":" + DF_PCT + r")$")))
    app.add_handler(CallbackQueryHandler(on_switch, pattern=r"^switch$"))
    app.add_handler(CallbackQueryHandler(on_workspace_pick, pattern=r"^ws:"))
    app.add_handler(CallbackQueryHandler(on_onboard, pattern=r"^onboard:"))
    app.add_handler(CallbackQueryHandler(on_join_group, pattern=r"^joingroup$"))
    app.add_handler(CallbackQueryHandler(on_view_join, pattern=r"^viewjoin:"))
    app.add_handler(CallbackQueryHandler(on_public_decision, pattern=r"^(pubok|pubno):"))
    app.add_handler(CallbackQueryHandler(on_public_review_extra, pattern=r"^(pubjoin|pubusr):\d+$"))
    app.add_handler(CallbackQueryHandler(on_top_button, pattern=r"^top:(st|off):-?\d+$"))
    app.add_handler(CallbackQueryHandler(on_detach, pattern=r"^wsdet:\d+$"))
    app.add_handler(CallbackQueryHandler(on_detach_ok, pattern=r"^wsdetok:\d+$"))
    app.add_handler(CallbackQueryHandler(
        on_tourney, pattern=r"^tr:(menu|join|skip:\d+|amt:\d+:\d+(\.\d+)?)$"))
    app.add_handler(CallbackQueryHandler(on_join_button, pattern=r"^jl:(set|off):-?\d+$"))
    app.add_handler(CallbackQueryHandler(on_close_request, pattern=r"^close:"))
    app.add_handler(CallbackQueryHandler(on_manage, pattern=r"^mng:"))
    app.add_handler(CallbackQueryHandler(on_manage_be, pattern=r"^mbe:"))
    app.add_handler(CallbackQueryHandler(on_manage_sl, pattern=r"^msl:"))
    app.add_handler(CallbackQueryHandler(on_manage_entry, pattern=r"^mentry:"))
    app.add_handler(CallbackQueryHandler(on_manage_tp, pattern=r"^mtp:"))
    app.add_handler(CallbackQueryHandler(on_manage_partial, pattern=r"^mpc:"))
    app.add_handler(CallbackQueryHandler(on_size_btn, pattern=r"^msize:\d+$"))
    app.add_handler(CallbackQueryHandler(on_add_menu, pattern=r"^madd:\d+$"))
    app.add_handler(CallbackQueryHandler(on_add_go, pattern=r"^maddgo:\d+:[\d.]+$"))
    app.add_handler(CallbackQueryHandler(on_addlim_menu, pattern=r"^mlim:\d+$"))
    app.add_handler(CallbackQueryHandler(on_addlim_go, pattern=r"^mlimgo:\d+:[\d.]+$"))
    app.add_handler(CallbackQueryHandler(on_add_custom, pattern=r"^(maddgoc|mlimgoc):\d+$"))
    app.add_handler(CallbackQueryHandler(on_addlim_cancel, pattern=r"^mlimx:\d+$"))
    app.add_handler(CallbackQueryHandler(on_close_confirm, pattern=r"^closeok:"))
    app.add_handler(CallbackQueryHandler(on_close_cancel, pattern=r"^closeno$"))
    app.add_handler(CallbackQueryHandler(on_symbols_nav, pattern=r"^sym:"))
    app.add_handler(CallbackQueryHandler(on_stats_nav, pattern=r"^st:"))
    app.add_handler(CallbackQueryHandler(on_stats_kind, pattern=r"^stk:(spot|fut)$"))
    app.add_handler(CallbackQueryHandler(on_pdf_button, pattern=r"^pdfrep$"))
    app.add_handler(CallbackQueryHandler(on_help, pattern=r"^help:"))

    app.add_handler(ConversationHandler(
        entry_points=[
            CallbackQueryHandler(wizard_start, pattern=r"^newsig$"),
            CommandHandler("new", wizard_start),
        ],
        states={
            WIZ_SYMBOL: [MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, wizard_symbol)],
            WIZ_MODE: [CallbackQueryHandler(wizard_mode, pattern=r"^wiz_mode:")],
            WIZ_KIND: [CallbackQueryHandler(wizard_kind, pattern=r"^wiz_kind:")],
            WIZ_LEV: [CallbackQueryHandler(wizard_lev, pattern=r"^wiz_lev:"),
                      MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
                                     wizard_lev)],
            WIZ_SIDE: [CallbackQueryHandler(wizard_side, pattern=r"^wiz_side:")],
            WIZ_ENTRY: [MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, wizard_entry)],
            WIZ_TP: [MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, wizard_tp)],
            WIZ_SL: [MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, wizard_sl)],
        },
        fallbacks=[
            CallbackQueryHandler(wizard_cancel, pattern=r"^wiz_cancel$"),
            # /bekor MAJBURIY fallback: aks holda u faqat user_data ni tozalab,
            # suhbatni OCHIQ qoldirardi — va allow_reentry yo'qligi sababli
            # "Yangi signal" tugmasi 15 daqiqa davomida umuman ishlamasdi.
            CommandHandler("bekor", wizard_cancel),
        ],
        # Sehrgar yarim yo'lda tashlab ketilgan bo'lsa ham "Yangi signal"
        # bosilishi uni QAYTADAN boshlaydi (avval jimgina hech narsa bo'lmasdi).
        allow_reentry=True,
        conversation_timeout=900,
    ))

    app.add_handler(MessageHandler(filters.PHOTO & filters.ChatType.PRIVATE, on_photo))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, on_text_signal))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS, on_group_message))
    app.add_error_handler(on_error)

    app.job_queue.run_repeating(poll_job, interval=config.POLL_SECONDS, first=10)
    if widgets.GROUPS:
        app.job_queue.run_repeating(widgets.group_sig_job, interval=widgets.GW_EVERY, first=45)   # 364-2/366
    app.job_queue.run_repeating(milestone_job, interval=config.POLL_SECONDS, first=25)
    # Kunlik hisobot: soatni o'tkazib yubormaslik uchun 15 daqiqada bir
    # aylanadi, lekin har guruhga kuniga faqat BIR marta yuboriladi.
    app.job_queue.run_repeating(digest_job, interval=900, first=60)
    # Logotip: sutkada bir marta yetarli — guruh avatari kamdan-kam o'zgaradi.
    app.job_queue.run_repeating(logo_job, interval=86400, first=90)
    app.job_queue.run_repeating(dip_avatar_job, interval=900, first=120)
    app.job_queue.run_repeating(dip_task_logo_job, interval=1800, first=45)
    app.job_queue.run_repeating(verify_tasks_job, interval=600, first=30)
    app.job_queue.run_repeating(earn_recheck_job, interval=3600, first=300)
    app.job_queue.run_repeating(partner_job, interval=6 * 3600, first=600)
    app.job_queue.run_daily(backup_job, time=dtime(hour=3, minute=17, tzinfo=stats.TZ))
    app.job_queue.run_repeating(app_action_job, interval=2, first=15)
    app.job_queue.run_once(migrate_td_signals, when=40)      # 308
    app.job_queue.run_repeating(member_count_job, interval=6 * 3600, first=200)
    app.job_queue.run_repeating(df_tour_job, interval=120, first=20)
    app.job_queue.run_once(announce_job, 60)
    app.job_queue.run_once(announce_channel_job, 90)
    app.job_queue.run_once(announce_preview_job, 75)
    app.job_queue.run_once(dfny_preview_job, 50)
    app.job_queue.run_once(ensure_dw_task, 30)
    app.job_queue.run_once(ensure_bn_task, 35)
    app.job_queue.run_repeating(promo_job, interval=60, first=45)
    app.job_queue.run_once(promo_emoji_job, 15)
    app.job_queue.run_repeating(housekeeping_job, interval=86400, first=240)
    # Pay Members to'lov botlari hali faolmi (182-band).
    app.job_queue.run_repeating(pm_job, interval=6 * 3600, first=300)
    # Turnir reytingi va muddati (185).
    app.job_queue.run_repeating(tournament_job, interval=300, first=120)
    # News Trade AI: NEWS_CHANNEL_ID bo'sh bo'lsa job o'zi hech narsa qilmaydi.
    app.job_queue.run_repeating(news_scan_job, interval=90, first=45)
    app.job_queue.run_repeating(binance_listing_job, interval=90, first=60)
    # Jonli yangilanish — bazadan qayta o'qib yangilaydi (Railway deploy
    # qilsa ham davom etadi, `news_live_job` yuqoridagi izohiga qarang).
    logging.getLogger("apscheduler.scheduler").addFilter(_SkipNewsLive())     # 674
    app.job_queue.run_repeating(news_live_job, interval=config.NEWS_REFRESH_SECONDS, first=15)
    # Iqtisodiy taqvim: 15 daqiqalik eslatma oynasini o'tkazib yubormaslik
    # uchun 60 soniyada bir tekshiradi (digest kunda bir marta, eslatma
    # dedup orqali — tez-tez tekshirish takror yuborishga olib kelmaydi).
    app.job_queue.run_repeating(econ_job, interval=60, first=20)
    # Hajm portlashi: hajm suratini SURGE_SNAPSHOT_HOURS soatda bir (bazaga
    # tarix yig'ish), nomzodlarni esa SURGE_SCAN_SECONDS'da bir tekshiradi.
    # Kit (whale) faolligi faqat portlash nomzodlarida — u ham shu bayroqqa
    # bog'liq. 199: standart O'CHIQ (`config.SURGE_ENABLED`).
    if config.SURGE_ENABLED:
        app.job_queue.run_repeating(volume_snapshot_job,
                                    interval=config.SURGE_SNAPSHOT_HOURS * 3600, first=30)
        app.job_queue.run_repeating(surge_scan_job,
                                    interval=config.SURGE_SCAN_SECONDS, first=120)
        app.job_queue.run_repeating(whale_scan_job,
                                    interval=config.WHALE_SCAN_SECONDS, first=100)
    # MACD kesishmasi — job tez-tez uyg'onadi, lekin YANGI sham yopilmagan
    # bo'lsa hech qanday so'rov yubormaydi (macd_scan_job izohiga qarang).
    app.job_queue.run_repeating(macd_scan_job,
                                interval=config.MACD_SCAN_SECONDS, first=150)
    # Yirik likvidatsiyalar: Coinalyze 5 daqiqalik ustunlarga mos interval
    # (COINALYZE_API_KEY bo'sh bo'lsa job o'zi hech narsa qilmaydi).
    app.job_queue.run_repeating(liquidation_scan_job, interval=300, first=150)

    # MUHIM: drop_pending_updates=False — restart paytida kelgan xabarlar yo'qolmasin
    app.run_polling(drop_pending_updates=False,
                    allowed_updates=list(Update.ALL_TYPES) + ["widget_query", "shared_widget_query"])


if __name__ == "__main__":
    main()
