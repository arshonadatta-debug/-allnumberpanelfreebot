#!/usr/bin/env python3
import os, json, asyncio, logging, re, random, string
import requests
from datetime import datetime, timezone
from functools import wraps
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatMember
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters,
)

WAITING_RANGE       = "waiting_range"
WAITING_ADD_CHANNEL = "waiting_add_channel"
WAITING_ADD_GROUP   = "waiting_add_group"

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════
#              ⚙️  CONFIGURATION
# ═══════════════════════════════════════════
TELEGRAM_BOT_TOKEN = "8758721249:AAFwraTzAB7RvefFszMyjIkJocL0HnlnBL4"
MAUTH_API_KEY      = "M36GKDKL7WL"
ADMIN_ID           = 5974974851
# ═══════════════════════════════════════════

BASE_URL          = "https://api.2oo9.cloud/MXS47FLFX0U/tnevs/@public/api"
HEADERS           = {"mauthapi": MAUTH_API_KEY, "Content-Type": "application/json"}
STATE_FILE        = "bot_state.json"
OTP_POLL_INTERVAL = 5

SERVICE_MAP = {
    "whatsapp":  ("WhatsApp",  "🟢"),
    "telegram":  ("Telegram",  "🔵"),
    "instagram": ("Instagram", "🟣"),
    "facebook":  ("Facebook",  "🔵"),
    "discord":   ("Discord",   "🟣"),
    "google":    ("Google",    "🔴"),
    "gmail":     ("Gmail",     "🔴"),
    "signal":    ("Signal",    "🟦"),
    "tiktok":    ("TikTok",    "⬛"),
    "twitter":   ("X/Twitter", "⬛"),
    "snapchat":  ("Snapchat",  "🟡"),
    "apple":     ("Apple",     "⚪"),
    "icloud":    ("iCloud",    "⚪"),
    "microsoft": ("Microsoft", "🟥"),
    "outlook":   ("Outlook",   "🟦"),
    "yahoo":     ("Yahoo",     "🟣"),
    "linkedin":  ("LinkedIn",  "🔵"),
    "amazon":    ("Amazon",    "🟠"),
    "netflix":   ("Netflix",   "🔴"),
    "uber":      ("Uber",      "⬛"),
    "paypal":    ("PayPal",    "🔵"),
    "line":      ("Line",      "🟢"),
    "viber":     ("Viber",     "🟣"),
    "wechat":    ("WeChat",    "🟢"),
    "pinterest": ("Pinterest", "🔴"),
    "twitch":    ("Twitch",    "🟣"),
    "spotify":   ("Spotify",   "🟢"),
    "reddit":    ("Reddit",    "🟠"),
    "steam":     ("Steam",     "⬛"),
    "ebay":      ("eBay",      "🟠"),
}

COUNTRY_FLAGS = {
    "benin":"🇧🇯","ethiopia":"🇪🇹","madagascar":"🇲🇬","montenegro":"🇲🇪",
    "central african republic":"🇨🇫","ivory coast":"🇨🇮","côte d'ivoire":"🇨🇮",
    "mali":"🇲🇱","sierra leone":"🇸🇱","nigeria":"🇳🇬","ghana":"🇬🇭",
    "kenya":"🇰🇪","tanzania":"🇹🇿","uganda":"🇺🇬","cameroon":"🇨🇲",
    "senegal":"🇸🇳","zambia":"🇿🇲","zimbabwe":"🇿🇼","mozambique":"🇲🇿",
    "rwanda":"🇷🇼","somalia":"🇸🇴","sudan":"🇸🇩","togo":"🇹🇬",
    "guinea":"🇬🇳","burkina faso":"🇧🇫","niger":"🇳🇪","chad":"🇹🇩",
    "congo":"🇨🇬","angola":"🇦🇴","malawi":"🇲🇼","gabon":"🇬🇦",
    "liberia":"🇱🇷","gambia":"🇬🇲","mauritania":"🇲🇷","djibouti":"🇩🇯",
    "united kingdom":"🇬🇧","united states":"🇺🇸","india":"🇮🇳",
    "indonesia":"🇮🇩","pakistan":"🇵🇰","bangladesh":"🇧🇩",
    "philippines":"🇵🇭","vietnam":"🇻🇳","egypt":"🇪🇬","turkey":"🇹🇷",
    "brazil":"🇧🇷","russia":"🇷🇺","germany":"🇩🇪","france":"🇫🇷",
    "canada":"🇨🇦","australia":"🇦🇺","mexico":"🇲🇽","colombia":"🇨🇴",
    "argentina":"🇦🇷","south africa":"🇿🇦","morocco":"🇲🇦",
    "myanmar":"🇲🇲","thailand":"🇹🇭","malaysia":"🇲🇾","nepal":"🇳🇵",
    "sri lanka":"🇱🇰","cambodia":"🇰🇭","laos":"🇱🇦","haiti":"🇭🇹",
    "eritrea":"🇪🇷","burundi":"🇧🇮","comoros":"🇰🇲",
    "guinea-bissau":"🇬🇼","lesotho":"🇱🇸","eswatini":"🇸🇿",
    "namibia":"🇳🇦","botswana":"🇧🇼",
}


def get_flag(country: str) -> str:
    return COUNTRY_FLAGS.get(country.lower().strip(), "🌍")


def detect_service(text: str) -> tuple[str, str]:
    tl = text.lower()
    for key, (name, icon) in SERVICE_MAP.items():
        if key in tl:
            return name, icon
    return "Unknown", "📧"


def extract_otp(text: str) -> str:
    matches = re.findall(r'\b\d{4,8}\b', text)
    return matches[0] if matches else "N/A"


def mask_number(number: str) -> str:
    digits = re.sub(r'\D', '', number)
    if len(digits) < 8:
        return number
    keep_start = 5
    keep_end   = 2
    stars  = '*' * (len(digits) - keep_start - keep_end)
    masked = digits[:keep_start] + stars + digits[-keep_end:]
    if number.startswith('+'):
        return '+' + masked
    return masked


def rand_id(n=10) -> str:
    return ''.join(random.choices(string.ascii_letters + string.digits, k=n))


def rid_from_range(r: str) -> str:
    return r.replace("XXX","").replace("xxx","").strip()


def time_ago(ts_ms: int) -> str:
    diff = int((datetime.now(timezone.utc).timestamp() * 1000 - ts_ms) / 1000)
    if diff < 60:   return f"{diff}S"
    if diff < 3600: return f"{diff//60}M"
    return f"{diff//3600}H"


# ── State ──────────────────────────────────
def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "group_chat_id":    None,
        "group_invite_link": None,
        "seen_otp_ids":     [],
        "banned_users":     [],
        "force_channels":   [],
        "force_groups":     [],
        "today_otps":       {},
        "otp_log_date":     "",
        "support_link":     None,
        "all_users":        [],
        "user_numbers":     {},
        "user_otps":        {},
        "today_otp_total":  0,
    }


def save_state(s: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(s, f)


state = load_state()


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get_today_otp_count() -> int:
    d = today_str()
    if state.get("otp_log_date") != d:
        state["today_otp_total"] = 0
        state["otp_log_date"] = d
    return state.get("today_otp_total", 0)


# ── API helpers ────────────────────────────
def api_get(ep: str) -> dict:
    try:
        r = requests.get(f"{BASE_URL}{ep}", headers=HEADERS, timeout=10)
        return r.json()
    except Exception as e:
        return {"meta": {"code": 500}, "message": str(e), "data": None}


def api_post(ep: str, payload: dict) -> dict:
    try:
        r = requests.post(f"{BASE_URL}{ep}", headers=HEADERS, json=payload, timeout=10)
        return r.json()
    except Exception as e:
        return {"meta": {"code": 500}, "message": str(e), "data": None}


# ── Get 2 numbers from a range ─────────────
def get_two_numbers(rid: str) -> tuple[str, list[str]]:
    resp1 = api_post("/getnum", {"rid": rid})
    resp2 = api_post("/getnum", {"rid": rid})
    lines = []
    fetched_numbers = []
    for i, resp in enumerate([resp1, resp2], 1):
        meta = resp.get("meta", {})
        d    = resp.get("data")
        if meta.get("code") == 200 and d:
            full_num = d.get('full_number', '')
            if full_num:
                fetched_numbers.append(full_num)
            lines.append(
                f"*#{i}*\n"
                f"📞 `{full_num or 'N/A'}`\n"
                f"🔢 National: `{d.get('national_number', 'N/A')}`\n"
                f"🌍 {get_flag(d.get('country',''))} {d.get('country','N/A')}\n"
                f"📶 {d.get('operator','N/A')}"
            )
        elif meta.get("code") == 2946:
            lines.append(f"*#{i}* ❌ Out of stock.")
        else:
            lines.append(f"*#{i}* ❌ {resp.get('message','Unknown error')}")
    return "\n\n".join(lines), fetched_numbers


def save_user_numbers(user_id: int, numbers: list[str]):
    key = str(user_id)
    user_nums = state.setdefault("user_numbers", {})
    existing  = user_nums.get(key, [])
    for n in numbers:
        if n and n not in existing:
            existing.append(n)
    user_nums[key] = existing[-100:]
    save_state(state)


def save_user_otp(user_id: int, otp_entry: dict):
    key = str(user_id)
    user_otps = state.setdefault("user_otps", {})
    existing  = user_otps.get(key, [])
    existing.append(otp_entry)
    user_otps[key] = existing[-50:]
    save_state(state)


# ── Message tracking helpers ───────────────
def track_msg(context: ContextTypes.DEFAULT_TYPE, msg_id: int):
    """Track bot message ID so it can be deleted later."""
    msgs = context.user_data.setdefault("bot_msgs", [])
    if msg_id not in msgs:
        msgs.append(msg_id)
    context.user_data["bot_msgs"] = msgs[-20:]  # keep last 20


async def delete_old_msgs(bot, chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Delete all tracked bot messages for this user."""
    msg_ids = context.user_data.get("bot_msgs", [])
    for mid in msg_ids:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=mid)
        except Exception:
            pass
    context.user_data["bot_msgs"] = []


# ── Main menu helper ───────────────────────
def build_main_text(user) -> str:
    user_id      = user.id
    is_admin     = user_id == ADMIN_ID
    today        = get_today_otp_count()
    my_otp_count = len(state.get("user_otps", {}).get(str(user_id), []))
    admin_badge  = "\n👑 *Admin*" if is_admin else ""
    return (
        f"👋 *Welcome, {user.first_name}!*{admin_badge}\n\n"
        f"💵 Balance: `0.00 BDT`\n"
        f"📊 Today's OTP: `{today}`\n"
        f"🔑 My OTPs: `{my_otp_count}`\n\n"
        "Choose an option below:"
    )


# ── Number keyboard with OTP Group button ──
def number_result_kb(rid: str, rng: str) -> InlineKeyboardMarkup:
    """Keyboard shown after user gets numbers — includes OTP Group if set."""
    group_link = state.get("group_invite_link")
    rows = [
        [InlineKeyboardButton("🔄 আবার নিন",    callback_data=f"fb_getnum:{rid}:{rng}")],
        [InlineKeyboardButton("🔙 Range বদলান", callback_data="fb_home")],
    ]
    if group_link:
        rows.append([InlineKeyboardButton("📢 OTP Group দেখুন", url=group_link)])
    rows.append([InlineKeyboardButton("🏠 Home", callback_data="back_main")])
    return InlineKeyboardMarkup(rows)


# ── Membership check ───────────────────────
async def check_force_join(bot, user_id: int) -> list[dict]:
    not_joined = []
    all_required = state.get("force_channels", []) + state.get("force_groups", [])
    for chat in all_required:
        try:
            member = await bot.get_chat_member(chat_id=chat["id"], user_id=user_id)
            if member.status in (ChatMember.LEFT, ChatMember.BANNED):
                not_joined.append(chat)
        except Exception:
            not_joined.append(chat)
    return not_joined


def force_join_keyboard(not_joined: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for chat in not_joined:
        icon = "📢" if chat.get("type") == "channel" else "👥"
        rows.append([InlineKeyboardButton(
            f"{icon} {chat.get('title', 'Join করুন')}", url=chat.get("link", "#")
        )])
    rows.append([InlineKeyboardButton("✅ আমি Join করেছি", callback_data="check_join")])
    return InlineKeyboardMarkup(rows)


# ── Guards ─────────────────────────────────
def admin_only(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *a, **kw):
        user = update.effective_user
        if not user or user.id != ADMIN_ID:
            txt = "⛔ *Access Denied!*\nশুধু admin এই command ব্যবহার করতে পারবেন।"
            if update.message:
                await update.message.reply_text(txt, parse_mode="Markdown")
            elif update.callback_query:
                await update.callback_query.answer("⛔ Admin only!", show_alert=True)
            return
        return await func(update, context, *a, **kw)
    return wrapper


def build_force_join_text(not_joined: list[dict]) -> str:
    names = "\n".join(
        f"  {'📢' if c.get('type')=='channel' else '👥'} *{c.get('title','?')}*"
        for c in not_joined
    )
    return (
        "🔒 *Bot ব্যবহার করতে নিচের channel/group-এ join করুন!*\n\n"
        f"{names}\n\n"
        "✅ Join করার পর *'আমি Join করেছি'* বোতামে চাপুন।"
    )


async def gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    if not user:
        return False
    if user.id == ADMIN_ID:
        return True
    if user.id in state.get("banned_users", []):
        msg = "🚫 *আপনি ban হয়েছেন।*\nএই bot ব্যবহার করার অধিকার নেই।"
        if update.message:
            await update.message.reply_text(msg, parse_mode="Markdown")
        elif update.callback_query:
            await update.callback_query.answer("🚫 আপনি ban হয়েছেন!", show_alert=True)
        return False
    not_joined = await check_force_join(context.bot, user.id)
    if not_joined:
        msg = build_force_join_text(not_joined)
        kb  = force_join_keyboard(not_joined)
        if update.message:
            sent = await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=kb)
            track_msg(context, sent.message_id)
        elif update.callback_query:
            await update.callback_query.edit_message_text(msg, parse_mode="Markdown", reply_markup=kb)
        return False
    return True


# ── Keyboards ──────────────────────────────
def main_kb(user_id: int) -> InlineKeyboardMarkup:
    is_admin = user_id == ADMIN_ID
    rows = [
        [
            InlineKeyboardButton("📱 Get Number", callback_data="fb_home"),
            InlineKeyboardButton("💵 Withdraw",   callback_data="withdraw"),
        ],
        [
            InlineKeyboardButton("👤 Profile",  callback_data="profile"),
            InlineKeyboardButton("🆘 Support",  callback_data="support"),
        ],
        [
            InlineKeyboardButton("📡 Live Console", callback_data="console"),
            InlineKeyboardButton("🌐 Live Access",  callback_data="liveaccess"),
        ],
        [
            InlineKeyboardButton("🔑 My OTPs",   callback_data="otps"),
            InlineKeyboardButton("❓ Help",       callback_data="help"),
        ],
        [
            InlineKeyboardButton("🔄 Restart",   callback_data="restart_clean"),
        ],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")])
    return InlineKeyboardMarkup(rows)


def admin_panel_kb() -> InlineKeyboardMarkup:
    group_id      = state.get("group_chat_id")
    support       = state.get("support_link")
    group_label   = "✅ OTP Group সেট"  if group_id else "📌 OTP Group সেট করুন"
    support_label = "✅ Support ID সেট" if support  else "🆘 Support ID সেট করুন"
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(group_label,          callback_data="admin_group_info"),
            InlineKeyboardButton(support_label,        callback_data="admin_support_info"),
        ],
        [
            InlineKeyboardButton("➕ Channel Add",     callback_data="admin_add_channel_start"),
            InlineKeyboardButton("➕ Group Add",       callback_data="admin_add_group_start"),
        ],
        [
            InlineKeyboardButton("📋 Force-Join List", callback_data="admin_fj_list"),
            InlineKeyboardButton("🚫 Ban User",        callback_data="admin_ban_info"),
        ],
        [
            InlineKeyboardButton("✅ Unban User",       callback_data="admin_unban_info"),
            InlineKeyboardButton("📊 Bot Stats",       callback_data="admin_stats"),
        ],
        [
            InlineKeyboardButton("🔄 OTP Refresh",     callback_data="admin_otp_refresh"),
        ],
        [
            InlineKeyboardButton("🔙 Back",            callback_data="back_main"),
        ],
    ])


# ── Handlers ───────────────────────────────
def register_user(user_id: int):
    if user_id not in state.get("all_users", []):
        state.setdefault("all_users", []).append(user_id)
        save_state(state)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await gate(update, context):
        return
    user    = update.effective_user
    chat_id = update.effective_chat.id
    register_user(user.id)

    # Delete old tracked bot messages + the /start command itself
    await delete_old_msgs(context.bot, chat_id, context)
    try:
        await update.message.delete()
    except Exception:
        pass

    sent = await context.bot.send_message(
        chat_id=chat_id,
        text=build_main_text(user),
        parse_mode="Markdown",
        reply_markup=main_kb(user.id),
    )
    track_msg(context, sent.message_id)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not await gate(update, context):
        return
    is_admin = user.id == ADMIN_ID
    text = (
        "📖 *Help Menu*\n\n"
        "*/start* — Main menu\n"
        "*/otps* — আপনার OTP দেখুন\n"
        "*/console* — Global live feed\n"
    )
    if is_admin:
        text += (
            "\n*🔐 Admin Commands:*\n"
            "*/getnum <rid>* — range থেকে ২টি নম্বর নিন\n"
            "*/setgroup* — OTP group set (group-এ run করুন)\n"
            "*/removegroup* — OTP group সরান\n"
            "*/addchannel <id> <link> <title>* — Force-join channel add\n"
            "*/addgroup <id> <link> <title>* — Force-join group add\n"
            "*/removechannel <id>* — Channel remove\n"
            "*/removegroup_fj <id>* — Group remove\n"
            "*/ban <user_id>* — User ban\n"
            "*/unban <user_id>* — User unban\n"
            "*/banned* — Ban list দেখুন\n"
            "*/broadcast <message>* — সব user-এ message পাঠান\n"
            "*/setgrouplink <link>* — OTP group invite link সেট\n"
        )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back_main")]])
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)
    else:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=main_kb(user.id))


# ── Admin: OTP Group ───────────────────────
@admin_only
async def setgroup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type in ("group", "supergroup"):
        state["group_chat_id"] = chat.id
        # Try to auto-generate invite link
        invite_link = state.get("group_invite_link")
        try:
            link_obj   = await context.bot.export_chat_invite_link(chat.id)
            invite_link = link_obj
            state["group_invite_link"] = invite_link
        except Exception:
            pass
        save_state(state)
        link_line = f"\n🔗 Invite: {invite_link}" if invite_link else "\n⚠️ Invite link এর জন্য `/setgrouplink <link>` পাঠান।"
        await update.message.reply_text(
            f"✅ *OTP Group সেট!*\n\n📌 *{chat.title}*\nID: `{chat.id}`{link_line}",
            parse_mode="Markdown",
        )
    else:
        await update.message.reply_text(
            "⚠️ এই command group-এ run করুন।\n"
            "Group-এ bot add করে admin করুন, তারপর `/setgroup` পাঠান।",
            parse_mode="Markdown",
        )


@admin_only
async def setgrouplink_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Manually set the OTP group invite link."""
    args = context.args
    if not args:
        current = state.get("group_invite_link", "সেট নেই")
        await update.message.reply_text(
            f"🔗 *OTP Group Invite Link*\n\nবর্তমান: `{current}`\n\n"
            f"Usage: `/setgrouplink https://t.me/+xxxxx`",
            parse_mode="Markdown",
        )
        return
    link = args[0].strip()
    state["group_invite_link"] = link
    save_state(state)
    await update.message.reply_text(
        f"✅ OTP Group link সেট হয়েছে:\n{link}",
        parse_mode="Markdown",
    )


@admin_only
async def removegroup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if state.get("group_chat_id"):
        state["group_chat_id"]    = None
        state["group_invite_link"] = None
        state["seen_otp_ids"]     = []
        save_state(state)
        await update.message.reply_text("✅ OTP Group সরিয়ে দেওয়া হয়েছে।")
    else:
        await update.message.reply_text("⚠️ কোনো OTP group set নেই।")


# ── Admin: Force-join management ───────────
@admin_only
async def addchannel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) < 3:
        await update.message.reply_text(
            "Usage: `/addchannel <chat_id> <link> <title>`\n"
            "যেমন: `/addchannel -1001234567890 https://t.me/mychan My Channel`",
            parse_mode="Markdown",
        )
        return
    try:
        chat_id = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ chat_id সঠিক number হতে হবে।")
        return
    link  = args[1]
    title = " ".join(args[2:])
    channels = state.get("force_channels", [])
    if any(c["id"] == chat_id for c in channels):
        await update.message.reply_text("⚠️ এই channel আগেই আছে।")
        return
    channels.append({"id": chat_id, "link": link, "title": title, "type": "channel"})
    state["force_channels"] = channels
    save_state(state)
    await update.message.reply_text(f"✅ Channel যোগ হয়েছে: *{title}*", parse_mode="Markdown")


@admin_only
async def addgroup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) < 3:
        await update.message.reply_text(
            "Usage: `/addgroup <chat_id> <link> <title>`",
            parse_mode="Markdown",
        )
        return
    try:
        chat_id = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ chat_id সঠিক number হতে হবে।")
        return
    link  = args[1]
    title = " ".join(args[2:])
    groups = state.get("force_groups", [])
    if any(g["id"] == chat_id for g in groups):
        await update.message.reply_text("⚠️ এই group আগেই আছে।")
        return
    groups.append({"id": chat_id, "link": link, "title": title, "type": "group"})
    state["force_groups"] = groups
    save_state(state)
    await update.message.reply_text(f"✅ Group যোগ হয়েছে: *{title}*", parse_mode="Markdown")


@admin_only
async def removechannel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Usage: `/removechannel <chat_id>`", parse_mode="Markdown")
        return
    try:
        chat_id = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ chat_id number হতে হবে।")
        return
    channels = [c for c in state.get("force_channels", []) if c["id"] != chat_id]
    state["force_channels"] = channels
    save_state(state)
    await update.message.reply_text(f"✅ Channel `{chat_id}` সরানো হয়েছে।", parse_mode="Markdown")


@admin_only
async def removegroup_fj_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Usage: `/removegroup_fj <chat_id>`", parse_mode="Markdown")
        return
    try:
        chat_id = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ chat_id number হতে হবে।")
        return
    groups = [g for g in state.get("force_groups", []) if g["id"] != chat_id]
    state["force_groups"] = groups
    save_state(state)
    await update.message.reply_text(f"✅ Group `{chat_id}` সরানো হয়েছে।", parse_mode="Markdown")


# ── Admin: Ban/Unban ───────────────────────
@admin_only
async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Usage: `/ban <user_id>`", parse_mode="Markdown")
        return
    try:
        uid = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ user_id number হতে হবে।")
        return
    if uid == ADMIN_ID:
        await update.message.reply_text("❌ Admin-কে ban করা যাবে না।")
        return
    banned = state.get("banned_users", [])
    if uid in banned:
        await update.message.reply_text(f"⚠️ `{uid}` আগেই ban আছে।", parse_mode="Markdown")
        return
    banned.append(uid)
    state["banned_users"] = banned
    save_state(state)
    await update.message.reply_text(f"🚫 User `{uid}` ban করা হয়েছে।", parse_mode="Markdown")


@admin_only
async def unban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Usage: `/unban <user_id>`", parse_mode="Markdown")
        return
    try:
        uid = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ user_id number হতে হবে।")
        return
    banned = state.get("banned_users", [])
    if uid not in banned:
        await update.message.reply_text(f"⚠️ `{uid}` ban list-এ নেই।", parse_mode="Markdown")
        return
    banned.remove(uid)
    state["banned_users"] = banned
    save_state(state)
    await update.message.reply_text(f"✅ User `{uid}` unban করা হয়েছে।", parse_mode="Markdown")


@admin_only
async def setsupport_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        current = state.get("support_link", "সেট নেই")
        await update.message.reply_text(
            f"🆘 *Support Link সেট করুন*\n\nবর্তমান: `{current}`\n\n"
            f"Usage: `/setsupport @username`\n"
            f"সরাতে: `/setsupport remove`",
            parse_mode="Markdown",
        )
        return
    val = args[0].strip()
    if val.lower() == "remove":
        state["support_link"] = None
        save_state(state)
        await update.message.reply_text("✅ Support link সরিয়ে দেওয়া হয়েছে।")
        return
    if val.startswith("@"):
        val = f"https://t.me/{val[1:]}"
    state["support_link"] = val
    save_state(state)
    await update.message.reply_text(
        f"✅ *Support link সেট হয়েছে!*\n\n🔗 `{val}`",
        parse_mode="Markdown",
    )


@admin_only
async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "📢 *Broadcast Usage:*\n\n`/broadcast message`",
            parse_mode="Markdown",
        )
        return
    msg_text  = " ".join(context.args)
    all_users = state.get("all_users", [])
    if not all_users:
        await update.message.reply_text("⚠️ এখনো কোনো user registered নেই।")
        return
    broadcast_msg = (
        f"📢 *Admin Broadcast*\n\n{msg_text}\n\n⚡ *Powered by Team of ARITRO*"
    )
    status = await update.message.reply_text(f"⏳ Broadcasting to {len(all_users)} users...")
    sent = failed = 0
    for uid in all_users:
        try:
            await context.bot.send_message(chat_id=uid, text=broadcast_msg, parse_mode="Markdown")
            sent += 1
        except Exception:
            failed += 1
    await status.edit_text(
        f"✅ *Broadcast Complete!*\n\n📨 Sent: `{sent}`\n❌ Failed: `{failed}`\n👥 Total: `{len(all_users)}`",
        parse_mode="Markdown",
    )


@admin_only
async def banned_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    banned = state.get("banned_users", [])
    if not banned:
        await update.message.reply_text("✅ কোনো banned user নেই।")
        return
    text = "🚫 *Banned Users:*\n\n" + "\n".join(f"• `{uid}`" for uid in banned)
    await update.message.reply_text(text, parse_mode="Markdown")


@admin_only
async def getnum_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text(
            "Usage: `/getnum <rid>`", parse_mode="Markdown"
        )
        return
    rid     = args[0].strip()
    loading = await update.message.reply_text(
        f"⏳ Range `{rid}` থেকে ২টি নম্বর নিচ্ছি...", parse_mode="Markdown"
    )
    body, fetched = get_two_numbers(rid)
    save_user_numbers(update.effective_user.id, fetched)
    await loading.edit_text(f"✅ *২টি নম্বর পাওয়া গেছে!*\n\n{body}", parse_mode="Markdown")


# ── My OTPs ────────────────────────────────
async def otps_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await gate(update, context):
        return
    user    = update.effective_user
    user_id = user.id
    msg_obj = update.message or (update.callback_query.message if update.callback_query else None)

    my_otps = state.get("user_otps", {}).get(str(user_id), [])

    back_kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Refresh", callback_data="otps")],
        [InlineKeyboardButton("🔙 Back",    callback_data="back_main")],
    ])

    if not my_otps:
        text = (
            "🔑 *My OTPs*\n\n"
            "এখনো কোনো OTP আসেনি।\n\n"
            "_আপনি যে number নেবেন, সেই number-এ OTP এলে এখানে দেখাবে।_\n\n"
            "⚡ *Powered by Team of ARITRO*"
        )
        if update.callback_query:
            await update.callback_query.edit_message_text(text, parse_mode="Markdown", reply_markup=back_kb)
        else:
            await msg_obj.reply_text(text, parse_mode="Markdown", reply_markup=back_kb)
        return

    lines = [f"🔑 *My OTPs* — মোট *{len(my_otps)}টি*\n"]
    for entry in reversed(my_otps[-5:]):
        masked  = entry.get("masked", "?")
        svc     = entry.get("service", "Unknown")
        icon    = entry.get("icon", "📧")
        code    = entry.get("code", "N/A")
        msg_txt = entry.get("message", "")
        dt      = entry.get("time_str", "")
        lines.append(
            f"{'─'*25}\n"
            f"📞 `{masked}`\n"
            f"{icon} *{svc}*\n"
            f"🔐 OTP: `{code}`\n"
            f"💬 _{msg_txt[:80]}{'...' if len(msg_txt)>80 else ''}_\n"
            f"🕐 {dt}"
        )
    lines.append(f"\n⚡ *Powered by Team of ARITRO*")
    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n_...more_"

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown", reply_markup=back_kb)
    else:
        await msg_obj.reply_text(text, parse_mode="Markdown", reply_markup=back_kb)


# ── Console ────────────────────────────────
async def console_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await gate(update, context):
        return
    msg_obj = update.message or (update.callback_query.message if update.callback_query else None)
    loading = await msg_obj.reply_text("⏳ Loading console...")
    resp = api_get("/console")
    meta = resp.get("meta", {})
    data = resp.get("data")
    if meta.get("code") != 200 or not data:
        await loading.edit_text(f"❌ {resp.get('message','Error')}")
        return
    hits = data.get("hits", [])
    if not hits:
        await loading.edit_text("📭 No hits in last 15 minutes.")
        return
    lines = ["📡 *Live Console (last 15 min):*\n"]
    for h in hits[:15]:
        rng  = h.get("range", "?")
        msg  = h.get("message", "?")
        ts   = h.get("time", 0)
        svc, icon = detect_service(msg)
        code = extract_otp(msg)
        dt   = datetime.fromtimestamp(ts/1000, tz=timezone.utc).strftime("%H:%M:%S")
        lines.append(f"{icon} *{svc}* | `{rng}` | {dt}\n🔐 OTP: `{code}`\n")
    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n_...more_"
    user_id = update.effective_user.id
    await loading.edit_text(text, parse_mode="Markdown", reply_markup=main_kb(user_id))


# ── Live Access ────────────────────────────
async def liveaccess_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await gate(update, context):
        return
    msg_obj = update.message or (update.callback_query.message if update.callback_query else None)
    loading = await msg_obj.reply_text("⏳ Loading services...")
    resp = api_get("/liveaccess")
    meta = resp.get("meta", {})
    data = resp.get("data")
    if meta.get("code") != 200 or not data:
        await loading.edit_text(f"❌ {resp.get('message','Error')}")
        return
    services = data.get("services", [])
    if not services:
        await loading.edit_text("📭 No active services now.")
        return
    lines = ["🌐 *Active Services:*\n"]
    for svc in services[:20]:
        sid        = svc.get("sid", "?")
        ranges     = svc.get("ranges", [])
        ranges_str = ", ".join(ranges[:5])
        if len(ranges) > 5:
            ranges_str += f" +{len(ranges)-5} more"
        ts         = svc.get("last_at", 0)
        ago        = time_ago(ts)
        _, icon    = detect_service(sid)
        lines.append(f"{icon} *{sid}*\n   📡 `{ranges_str}` | ⏱ {ago} ago\n")
    if len(services) > 20:
        lines.append(f"_...and {len(services)-20} more services_")
    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n_...more_"
    user_id = update.effective_user.id
    await loading.edit_text(text, parse_mode="Markdown", reply_markup=main_kb(user_id))


# ── Get Number — range picker ──────────────
async def show_fb_home(query, user_id: int):
    await query.edit_message_text("⏳ Loading ranges...")
    resp     = api_get("/liveaccess")
    data     = resp.get("data") or {}
    services = data.get("services", [])
    fb_svcs  = [s for s in services if "facebook" in s.get("sid","").lower()]
    if not fb_svcs:
        await query.edit_message_text(
            "📭 No Facebook ranges active right now.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 Refresh", callback_data="fb_home")],
                [InlineKeyboardButton("🏠 Home",    callback_data="back_main")],
            ])
        )
        return
    all_ranges = []
    for s in fb_svcs:
        for r in s.get("ranges", []):
            if r not in all_ranges:
                all_ranges.append(r)
    buttons = []
    for i in range(0, len(all_ranges), 2):
        row = []
        for rng in all_ranges[i:i+2]:
            row.append(InlineKeyboardButton(f"🌍 {rng}", callback_data=f"fb_range:{rng}"))
        buttons.append(row)
    buttons.append([InlineKeyboardButton("✏️ নিজে Range লিখুন", callback_data="enter_range")])
    buttons.append([
        InlineKeyboardButton("🔄 Refresh", callback_data="fb_home"),
        InlineKeyboardButton("🏠 Home",    callback_data="back_main"),
    ])
    svc_names = ", ".join(set(s.get("sid","") for s in fb_svcs))
    await query.edit_message_text(
        f"📘 *{svc_names}*\n\n📡 একটি range বেছে নিন — ২টি নম্বর পাবেন:\n_অথবা নিজে range টাইপ করুন।_",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def show_fb_range(query, rng: str, user_id: int):
    rid = rid_from_range(rng)
    await query.edit_message_text(f"⏳ `{rng}` লোড হচ্ছে...", parse_mode="Markdown")
    hits_resp  = api_get("/console")
    hits_data  = hits_resp.get("data") or {}
    range_hits = [h for h in hits_data.get("hits",[]) if h.get("range","") == rng]
    lines = [f"📘 *Facebook — Range `{rng}` 🔥*\n"]
    if range_hits:
        for h in range_hits[:8]:
            msg  = h.get("message","?")
            ts   = h.get("time",0)
            ago  = time_ago(ts)
            code = extract_otp(msg)
            lines.append(f"🌍 OTP: `{code}` | {ago}")
    else:
        lines.append("_No recent hits for this range_")
    text = "\n".join(lines)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📱 Get 2 Numbers", callback_data=f"fb_getnum:{rid}:{rng}")],
        [
            InlineKeyboardButton("🔄 Refresh",      callback_data=f"fb_range:{rng}"),
            InlineKeyboardButton("🔙 Change Range", callback_data="fb_home"),
        ],
        [InlineKeyboardButton("🏠 Home", callback_data="back_main")],
    ])
    await query.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)


# ── Button handler ─────────────────────────
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    data    = query.data
    user    = update.effective_user
    user_id = user.id
    chat_id = update.effective_chat.id

    if data == "check_join":
        await query.answer("⏳ চেক করা হচ্ছে...")
        not_joined = await check_force_join(context.bot, user_id)
        if not_joined:
            await query.edit_message_text(
                build_force_join_text(not_joined),
                parse_mode="Markdown",
                reply_markup=force_join_keyboard(not_joined),
            )
        else:
            register_user(user_id)
            # Delete the force-join message, send fresh main menu
            try:
                await query.message.delete()
            except Exception:
                pass
            await delete_old_msgs(context.bot, chat_id, context)
            sent = await context.bot.send_message(
                chat_id=chat_id,
                text=build_main_text(user),
                parse_mode="Markdown",
                reply_markup=main_kb(user_id),
            )
            track_msg(context, sent.message_id)
        return

    await query.answer()

    if not await gate(update, context):
        return

    # ── Restart: delete old messages, send fresh ──
    if data in ("back_main", "restart_clean"):
        try:
            await query.message.delete()
        except Exception:
            pass
        await delete_old_msgs(context.bot, chat_id, context)
        sent = await context.bot.send_message(
            chat_id=chat_id,
            text=build_main_text(user),
            parse_mode="Markdown",
            reply_markup=main_kb(user_id),
        )
        track_msg(context, sent.message_id)
        return

    elif data == "otps":
        await otps_cmd(update, context)
    elif data == "console":
        await console_cmd(update, context)
    elif data == "liveaccess":
        await liveaccess_cmd(update, context)
    elif data == "help":
        await help_cmd(update, context)
    elif data == "fb_home":
        context.user_data[WAITING_RANGE] = True
        await query.edit_message_text(
            "📱 *Get Number*\n\nRange ID টাইপ করুন (যেমন: 26134):",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Live Ranges", callback_data="fb_list")],
                [InlineKeyboardButton("❌ Cancel",       callback_data="back_main")],
            ]),
        )
    elif data == "fb_list":
        await show_fb_home(query, user_id)
    elif data == "enter_range":
        context.user_data[WAITING_RANGE] = True
        await query.edit_message_text(
            "✏️ *Range টাইপ করুন এবং পাঠান*\n\n"
            "যেমন: `88017` বা `26134`\n\n"
            "_যেকোনো range দিলেই ২টি নম্বর পাবেন।_",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ বাতিল", callback_data="fb_home")],
            ]),
        )
    elif data.startswith("fb_range:"):
        rng = data.split(":",1)[1]
        await show_fb_range(query, rng, user_id)
    elif data.startswith("fb_getnum:"):
        parts = data.split(":")
        rid   = parts[1]
        rng   = parts[2] if len(parts) > 2 else rid
        await query.edit_message_text(
            f"⏳ Range `{rng}` থেকে ২টি নম্বর নিচ্ছি...", parse_mode="Markdown"
        )
        body, fetched = get_two_numbers(rid)
        save_user_numbers(user_id, fetched)
        group_link = state.get("group_invite_link")
        group_note = f"\n\n📢 OTP এলে নিচের বোতামে group দেখুন।" if group_link else ""
        text = f"✅ *Range `{rng}` থেকে ২টি নম্বর:*\n\n{body}{group_note}"
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=number_result_kb(rid, rng),
        )
    elif data == "withdraw":
        await query.edit_message_text(
            "💵 *Withdraw*\n\n_Coming soon..._",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back_main")]]),
        )
    elif data == "profile":
        today        = get_today_otp_count()
        badge        = "👑 Admin" if user_id == ADMIN_ID else "👤 User"
        my_otp_count = len(state.get("user_otps", {}).get(str(user_id), []))
        await query.edit_message_text(
            f"👤 *Profile*\n\n"
            f"🏷 Name: {user.first_name}\n"
            f"🆔 ID: `{user_id}`\n"
            f"🎖 Role: {badge}\n"
            f"📊 Today's OTP: `{today}`\n"
            f"🔑 My OTPs: `{my_otp_count}`\n"
            f"💵 Balance: `0.00 BDT`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back_main")]]),
        )
    elif data == "support":
        support_link = state.get("support_link") or f"tg://user?id={ADMIN_ID}"
        await query.edit_message_text(
            "🆘 *Support*\n\n"
            "কোনো সমস্যা হলে সরাসরি Support-এর সাথে যোগাযোগ করুন।\n\n"
            "⏱ সাধারণত ২৪ ঘণ্টার মধ্যে reply পাবেন।",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💬 Support-এ Message করুন", url=support_link)],
                [InlineKeyboardButton("🔙 Back", callback_data="back_main")],
            ]),
        )

    # ── Admin Panel ─────────────────────────
    elif data == "admin_panel":
        if user_id != ADMIN_ID:
            await query.answer("⛔ Admin only!", show_alert=True)
            return
        await query.edit_message_text(
            "⚙️ *Admin Panel*\n\nকী করতে চান?",
            parse_mode="Markdown",
            reply_markup=admin_panel_kb(),
        )
    elif data == "admin_group_info":
        if user_id != ADMIN_ID:
            return
        g    = state.get("group_chat_id")
        link = state.get("group_invite_link")
        if g:
            text = (
                f"📌 OTP Group ID: `{g}`\n"
                f"🔗 Link: {link or 'সেট নেই — `/setgrouplink` পাঠান'}\n\n"
                f"বন্ধ করতে: `/removegroup`"
            )
        else:
            text = "❌ কোনো OTP group set নেই।\nGroup-এ `/setgroup` পাঠান।"
        await query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )

    elif data == "admin_add_channel_start":
        if user_id != ADMIN_ID:
            return
        context.user_data[WAITING_ADD_CHANNEL] = True
        context.user_data[WAITING_ADD_GROUP]   = False
        await query.edit_message_text(
            "➕ *Channel Add করুন*\n\n"
            "এই format-এ message পাঠান:\n\n"
            "`<chat_id> <link> <title>`\n\n"
            "*উদাহরণ:*\n"
            "`-1001234567890 https://t.me/mychan My Channel`\n\n"
            "📌 Chat ID পেতে @username_to_id_bot ব্যবহার করুন\n"
            "বাতিল: /cancel",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ বাতিল", callback_data="admin_panel")]]),
        )
    elif data == "admin_add_group_start":
        if user_id != ADMIN_ID:
            return
        context.user_data[WAITING_ADD_GROUP]   = True
        context.user_data[WAITING_ADD_CHANNEL] = False
        await query.edit_message_text(
            "➕ *Group Add করুন*\n\n"
            "এই format-এ message পাঠান:\n\n"
            "`<chat_id> <link> <title>`\n\n"
            "*উদাহরণ:*\n"
            "`-1001234567890 https://t.me/mygroup My Group`\n\n"
            "📌 Chat ID পেতে @username_to_id_bot ব্যবহার করুন\n"
            "বাতিল: /cancel",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ বাতিল", callback_data="admin_panel")]]),
        )
    elif data == "admin_fj_list":
        if user_id != ADMIN_ID:
            return
        chans  = state.get("force_channels",[])
        groups = state.get("force_groups",[])
        lines  = ["📋 *Force-Join List:*\n"]
        if chans:
            lines.append("*Channels:*")
            for c in chans:
                lines.append(f"📢 {c['title']} | `{c['id']}`\nRemove: `/removechannel {c['id']}`")
        if groups:
            lines.append("\n*Groups:*")
            for g in groups:
                lines.append(f"👥 {g['title']} | `{g['id']}`\nRemove: `/removegroup_fj {g['id']}`")
        if not chans and not groups:
            lines.append("_কোনো force-join channel/group নেই।_")
        await query.edit_message_text(
            "\n".join(lines), parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )
    elif data == "admin_support_info":
        if user_id != ADMIN_ID:
            return
        current = state.get("support_link") or f"tg://user?id={ADMIN_ID} (default)"
        await query.edit_message_text(
            f"🆘 *Support Link*\n\nবর্তমান: `{current}`\n\n"
            f"`/setsupport @username`\nসরাতে: `/setsupport remove`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )
    elif data == "admin_ban_info":
        if user_id != ADMIN_ID:
            return
        await query.edit_message_text(
            "🚫 *User Ban করতে:*\n\n`/ban <user_id>`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )
    elif data == "admin_unban_info":
        if user_id != ADMIN_ID:
            return
        await query.edit_message_text(
            "✅ *User Unban করতে:*\n\n`/unban <user_id>`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )
    elif data == "admin_stats":
        if user_id != ADMIN_ID:
            return
        banned_count = len(state.get("banned_users",[]))
        fj_count     = len(state.get("force_channels",[])) + len(state.get("force_groups",[]))
        seen_count   = len(state.get("seen_otp_ids",[]))
        total_users  = len(state.get("all_users",[]))
        await query.edit_message_text(
            f"📊 *Bot Stats*\n\n"
            f"👥 Total users: `{total_users}`\n"
            f"🚫 Banned: `{banned_count}`\n"
            f"🔒 Force-join chats: `{fj_count}`\n"
            f"🔑 OTPs seen: `{seen_count}`\n"
            f"📊 Today's OTPs: `{get_today_otp_count()}`\n"
            f"📌 OTP group: `{state.get('group_chat_id','Not set')}`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )
    elif data == "admin_otp_refresh":
        if user_id != ADMIN_ID:
            await query.answer("⛔ Admin only!", show_alert=True)
            return
        state["user_otps"] = {}
        save_state(state)
        await query.answer("✅ সব user-এর OTP reset হয়েছে!", show_alert=True)
        await query.edit_message_text(
            "✅ *OTP Refresh সম্পন্ন!*\n\nসব user-এর My OTPs এখন 0।",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]),
        )


async def text_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await gate(update, context):
        return
    user    = update.effective_user
    user_id = user.id
    text_in = update.message.text.strip()

    # ── Admin: Handle channel add input ─────
    if user_id == ADMIN_ID and context.user_data.get(WAITING_ADD_CHANNEL):
        context.user_data[WAITING_ADD_CHANNEL] = False
        parts = text_in.split(None, 2)
        if len(parts) < 3:
            await update.message.reply_text(
                "❌ Format ভুল। পাঠান: `<chat_id> <link> <title>`",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]),
            )
            return
        try:
            chat_id = int(parts[0])
        except ValueError:
            await update.message.reply_text("❌ chat_id number হতে হবে।", parse_mode="Markdown")
            return
        link  = parts[1]
        title = parts[2]
        channels = state.get("force_channels", [])
        if any(c["id"] == chat_id for c in channels):
            await update.message.reply_text("⚠️ এই channel আগেই আছে।",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]))
            return
        channels.append({"id": chat_id, "link": link, "title": title, "type": "channel"})
        state["force_channels"] = channels
        save_state(state)
        await update.message.reply_text(
            f"✅ *Channel যোগ হয়েছে!*\n\n📢 *{title}*\n🆔 `{chat_id}`\n🔗 {link}",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]),
        )
        return

    # ── Admin: Handle group add input ────────
    if user_id == ADMIN_ID and context.user_data.get(WAITING_ADD_GROUP):
        context.user_data[WAITING_ADD_GROUP] = False
        parts = text_in.split(None, 2)
        if len(parts) < 3:
            await update.message.reply_text(
                "❌ Format ভুল। পাঠান: `<chat_id> <link> <title>`",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]),
            )
            return
        try:
            chat_id = int(parts[0])
        except ValueError:
            await update.message.reply_text("❌ chat_id number হতে হবে।", parse_mode="Markdown")
            return
        link  = parts[1]
        title = parts[2]
        groups = state.get("force_groups", [])
        if any(g["id"] == chat_id for g in groups):
            await update.message.reply_text("⚠️ এই group আগেই আছে।",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]))
            return
        groups.append({"id": chat_id, "link": link, "title": title, "type": "group"})
        state["force_groups"] = groups
        save_state(state)
        await update.message.reply_text(
            f"✅ *Group যোগ হয়েছে!*\n\n👥 *{title}*\n🆔 `{chat_id}`\n🔗 {link}",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]),
        )
        return

    # ── Range input ──────────────────────────
    if not context.user_data.get(WAITING_RANGE):
        await update.message.reply_text("❓ `/help` দিয়ে সাহায্য দেখুন।", parse_mode="Markdown")
        return
    context.user_data[WAITING_RANGE] = False
    rid = rid_from_range(text_in)
    if not rid:
        await update.message.reply_text("❌ Range খালি। আবার চেষ্টা করুন।")
        return
    loading = await update.message.reply_text(
        f"⏳ Range `{rid}` থেকে ২টি নম্বর নিচ্ছি...", parse_mode="Markdown"
    )
    body, fetched = get_two_numbers(rid)
    save_user_numbers(user_id, fetched)
    group_link = state.get("group_invite_link")
    group_note = "\n\n📢 OTP এলে নিচের বোতামে group দেখুন।" if group_link else ""
    text = f"✅ *Range `{rid}` থেকে ২টি নম্বর:*\n\n{body}{group_note}"
    await loading.edit_text(
        text,
        parse_mode="Markdown",
        reply_markup=number_result_kb(rid, rid),
    )


async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data[WAITING_RANGE]       = False
    context.user_data[WAITING_ADD_CHANNEL] = False
    context.user_data[WAITING_ADD_GROUP]   = False
    await update.message.reply_text(
        "❌ বাতিল।",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_panel")]]),
    )


async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❓ `/help` দিয়ে সাহায্য দেখুন।", parse_mode="Markdown")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    err     = context.error
    err_str = str(err)
    ignore  = [
        "Message is not modified", "Query is too old", "Message can't be deleted",
        "Have no rights", "Chat not found", "Forbidden: bot was blocked",
        "Forbidden: user is deactivated",
    ]
    for ig in ignore:
        if ig.lower() in err_str.lower():
            return
    logger.error(f"Update error: {err_str}", exc_info=context.error)


# ── OTP Poller ─────────────────────────────
async def otp_poller_loop(bot):
    await asyncio.sleep(10)
    logger.info("OTP poller started.")
    fail_count = 0
    while True:
        try:
            group_id = state.get("group_chat_id")
            resp     = api_get("/success-otp")
            meta     = resp.get("meta", {})
            data     = resp.get("data")
            if meta.get("code") == 200 and data:
                fail_count = 0
                otps     = data.get("otps", [])
                seen     = set(state.get("seen_otp_ids", []))
                new_otps = [o for o in otps if o.get("otp_id") not in seen]
                # number → list of user_ids  (normalize to digits-only for matching)
                number_to_users: dict[str, list[int]] = {}
                for uid_str, nums in state.get("user_numbers", {}).items():
                    for n in nums:
                        key = re.sub(r'\D', '', n)  # digits only
                        number_to_users.setdefault(key, []).append(int(uid_str))
                for otp in new_otps:
                    otp_id  = otp.get("otp_id", "")
                    raw_num = otp.get("number", "?")
                    masked  = mask_number(raw_num)
                    msg     = otp.get("message", "?")
                    ts      = otp.get("time", 0)
                    svc, icon = detect_service(msg)
                    code    = extract_otp(msg)
                    dt      = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
                    rid_key = rand_id(11)
                    seen.add(otp_id)
                    d = today_str()
                    if state.get("otp_log_date") != d:
                        state["today_otp_total"] = 0
                        state["otp_log_date"]    = d
                    state["today_otp_total"] = state.get("today_otp_total", 0) + 1

                    # ── Send to OTP group ───────────────────────
                    if group_id:
                        group_text = (
                            f"✅ *New OTP Received* ✅\n\n"
                            f"📞 Number: `{masked}`\n"
                            f"{icon} Service: *{svc}*\n"
                            f"🔐 OTP: `{code}`\n"
                            f"💬 SMS: {msg}\n"
                            f"🕐 {dt}\n\n"
                            f"`{rid_key}`\n\n"
                            f"⚡ *Powered by Team of ARITRO*"
                        )
                        try:
                            await bot.send_message(
                                chat_id=group_id,
                                text=group_text,
                                parse_mode="Markdown",
                            )
                            logger.info(f"OTP → group {group_id} | {svc} | {masked}")
                        except Exception as send_err:
                            logger.error(f"Group send error: {send_err}")

                    # ── Send to user inbox (direct message) ─────
                    raw_num_digits = re.sub(r'\D', '', raw_num)
                    owners = number_to_users.get(raw_num_digits, [])
                    if owners:
                        user_text = (
                            f"🔔 *আপনার Number-এ OTP এসেছে!*\n\n"
                            f"📞 Number: `{masked}`\n"
                            f"{icon} Service: *{svc}*\n"
                            f"🔐 *OTP: `{code}`*\n"
                            f"💬 SMS: {msg}\n"
                            f"🕐 {dt}\n\n"
                            f"⚡ *Powered by Team of ARITRO*"
                        )
                        otp_entry = {
                            "masked":   masked,
                            "service":  svc,
                            "icon":     icon,
                            "code":     code,
                            "message":  msg,
                            "time_str": dt,
                        }
                        for owner_id in owners:
                            try:
                                await bot.send_message(
                                    chat_id=owner_id,
                                    text=user_text,
                                    parse_mode="Markdown",
                                )
                                save_user_otp(owner_id, otp_entry)
                                logger.info(f"OTP → user {owner_id} | {svc} | {masked}")
                            except Exception as ue:
                                logger.error(f"User OTP send error ({owner_id}): {ue}")

                if new_otps:
                    state["seen_otp_ids"] = list(seen)[-500:]
                    save_state(state)
            else:
                fail_count += 1
        except Exception as e:
            fail_count += 1
            logger.error(f"Poller error (fail #{fail_count}): {e}")

        sleep_time = min(OTP_POLL_INTERVAL * (2 ** min(fail_count, 3)), 60)
        await asyncio.sleep(sleep_time)


async def post_init(application: Application):
    # Register commands so BotFather menu shows them
    from telegram import BotCommand
    await application.bot.set_my_commands([
        BotCommand("start",  "🏠 Bot শুরু করুন / Main Menu"),
        BotCommand("otps",   "🔑 My OTPs দেখুন"),
        BotCommand("help",   "❓ Help দেখুন"),
    ])
    asyncio.create_task(otp_poller_loop(application.bot))


def main():
    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )
    app.add_handler(CommandHandler("start",           start))
    app.add_handler(CommandHandler("help",            help_cmd))
    app.add_handler(CommandHandler("getnum",          getnum_cmd))
    app.add_handler(CommandHandler("otps",            otps_cmd))
    app.add_handler(CommandHandler("console",         console_cmd))
    app.add_handler(CommandHandler("liveaccess",      liveaccess_cmd))
    app.add_handler(CommandHandler("setgroup",        setgroup_cmd))
    app.add_handler(CommandHandler("setgrouplink",    setgrouplink_cmd))
    app.add_handler(CommandHandler("removegroup",     removegroup_cmd))
    app.add_handler(CommandHandler("addchannel",      addchannel_cmd))
    app.add_handler(CommandHandler("addgroup",        addgroup_cmd))
    app.add_handler(CommandHandler("removechannel",   removechannel_cmd))
    app.add_handler(CommandHandler("removegroup_fj",  removegroup_fj_cmd))
    app.add_handler(CommandHandler("ban",             ban_cmd))
    app.add_handler(CommandHandler("unban",           unban_cmd))
    app.add_handler(CommandHandler("banned",          banned_cmd))
    app.add_handler(CommandHandler("setsupport",      setsupport_cmd))
    app.add_handler(CommandHandler("broadcast",       broadcast_cmd))
    app.add_handler(CommandHandler("cancel",          cancel_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_message_handler))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_cmd))
    app.add_error_handler(error_handler)

    logger.info(f"Bot started | Admin: {ADMIN_ID}")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
