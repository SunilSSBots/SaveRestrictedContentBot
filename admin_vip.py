#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from asyncio import (
    Future,
    Lock,
    sleep,
)
from base64 import urlsafe_b64encode
from datetime import datetime
from functools import partial
from hashlib import sha256
from html import escape
from re import sub as re_sub
from time import time
from uuid import uuid4

from cryptography.fernet import Fernet
from psutil import cpu_percent, disk_usage, virtual_memory
from pyrogram import Client
from pyrogram.enums import ChatType
from pyrogram.errors import (
    BadRequest,
    FloodWait,
    InputUserDeactivated,
    PasswordHashInvalid,
    PhoneCodeExpired,
    PhoneCodeInvalid,
    PhoneNumberInvalid,
    SessionPasswordNeeded,
    UserIsBlocked,
    UserIsBot,
)
from pyrogram.filters import command, private, regex, text, user as f_user
from pyrogram.handlers import CallbackQueryHandler, MessageHandler

import config as bot_state
from config import (
    DATABASE_URL,
    DOWNLOAD_DIR,
    Interval,
    LOGGER,
    OWNER_ID,
    API_ID,
    API_HASH,
    bot,
    bot_cache,
    botStartTime,
    config_dict,
    download_dict,
    download_dict_lock,
    status_reply_dict_lock,
    user_data,
)
from database import DbManger
from helpers import (
    BotCommands,
    BotTheme,
    ButtonMaker,
    CustomFilters,
    MirrorStatus,
    auto_delete_message,
    deleteMessage,
    editMessage,
    enforce_force_sub,
    getAllDownload,
    getDownloadByGid,
    get_readable_file_size,
    get_readable_time,
    new_task,
    new_thread,
    normalize_tg_username_or_url,
    send_log_channel_msg,
    sendCustomMsg,
    sendMessage,
    sendStatusMessage,
    setInterval,
    turn_page,
    update_all_messages,
    update_user_ldata,
)

# ============================================================================
# 1. VIP / PREMIUM PLAN & DAILY QUOTA ENGINE
# ============================================================================

FREE_MAX_LEECH_SIZE = 2 * 1024 * 1024 * 1024  # 2 GB
PAID_MAX_LEECH_SIZE = 4 * 1024 * 1024 * 1024  # 4 GB
DEFAULT_FREE_DAILY_TASKS = 10


def _today_str() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d")


async def resolve_owner_url() -> str:
    custom = str(config_dict.get("OWNER_USERNAME", "") or "").strip()
    if custom:
        return normalize_tg_username_or_url(custom)
    cached = bot_cache.get("owner_tg_url")
    if cached:
        return cached
    if OWNER_ID:
        try:
            owner_user = await bot.get_users(int(OWNER_ID))
            if owner_user and getattr(owner_user, "username", None):
                url = f"https://t.me/{owner_user.username}"
                bot_cache["owner_tg_url"] = url
                return url
        except Exception:
            pass
    return "https://t.me/Sunil_Sharma_2_0_Bot"


def get_owner_contact_url() -> str:
    custom = str(config_dict.get("OWNER_USERNAME", "") or "").strip()
    if custom:
        return normalize_tg_username_or_url(custom)
    return bot_cache.get("owner_tg_url") or "https://t.me/Sunil_Sharma_2_0_Bot"


def is_premium_mode() -> bool:
    val = config_dict.get("PREMIUM_MODE", True)
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() not in ("false", "0", "no", "off")


def get_free_daily_limit() -> int:
    try:
        val = int(config_dict.get("FREE_DAILY_LIMIT", DEFAULT_FREE_DAILY_TASKS))
        return val if val > 0 else DEFAULT_FREE_DAILY_TASKS
    except Exception:
        return DEFAULT_FREE_DAILY_TASKS


def is_owner_or_sudo(user_id: int) -> bool:
    if not user_id:
        return False
    if user_id == OWNER_ID:
        return True
    u_dict = user_data.get(user_id, {})
    return bool(u_dict.get("is_sudo"))


def is_premium_user(user_id: int) -> bool:
    if not user_id:
        return False
    if not is_premium_mode():
        return True
    if is_owner_or_sudo(user_id):
        return True
    u_dict = user_data.get(user_id, {})
    if not u_dict.get("is_premium"):
        return False
    expiry = u_dict.get("premium_expiry", 0)
    if expiry and float(expiry) > 0:
        if time() > float(expiry):
            u_dict["is_premium"] = False
            u_dict["premium_expiry"] = 0
            return False
    return True


def get_premium_Remaining_str(user_id: int) -> str:
    if is_owner_or_sudo(user_id):
        return "♾️ Lifetime (Owner / Admin)"
    if not is_premium_mode():
        return "♾️ Free Mode Active (All Unlocked)"
    u_dict = user_data.get(user_id, {})
    if not is_premium_user(user_id):
        return "Expired / Free Plan"
    expiry = u_dict.get("premium_expiry", 0)
    if not expiry or float(expiry) <= 0:
        return "♾️ Lifetime VIP"
    rem = float(expiry) - time()
    if rem <= 0:
        return "Expired"
    return get_readable_time(int(rem))


def get_daily_completed_tasks(user_id: int) -> int:
    u_dict = user_data.get(user_id, {})
    today = _today_str()
    if u_dict.get("daily_tasks_date") != today:
        return 0
    return int(u_dict.get("daily_tasks_count", 0))


async def increment_daily_task_count(user_id: int):
    if not user_id or is_owner_or_sudo(user_id) or is_premium_user(user_id):
        return
    today = _today_str()
    u_dict = user_data.setdefault(user_id, {})
    if u_dict.get("daily_tasks_date") != today:
        u_dict["daily_tasks_date"] = today
        u_dict["daily_tasks_count"] = 1
    else:
        u_dict["daily_tasks_count"] = int(u_dict.get("daily_tasks_count", 0)) + 1
    if DATABASE_URL:
        await DbManger().update_user_data(user_id)


def get_user_plan_details(user_id: int) -> dict:
    vip = is_premium_user(user_id)
    free_limit = get_free_daily_limit()
    completed = get_daily_completed_tasks(user_id)
    remaining = max(0, free_limit - completed)
    if is_owner_or_sudo(user_id):
        return {
            "is_vip": True,
            "plan": "👑 𝐎ᴡɴᴇʀ / 𝐀ᴅᴍɪɴ (𝐔ɴʟɪᴍɪᴛᴇᴅ)",
            "tasks_text": "♾️ Unlimited Tasks / Day",
            "max_size": "4 GB (Telegram) & Personal GDrive",
            "expire_text": "♾️ Lifetime",
        }
    if not is_premium_mode():
        return {
            "is_vip": True,
            "plan": "🌟 𝐔ɴʟɪᴍɪᴛᴇᴅ 𝐀ᴄᴄᴇss (𝐅ʀᴇᴇ 𝐌ᴏᴅᴇ)",
            "tasks_text": "♾️ Unlimited Tasks / Day",
            "max_size": "4 GB (Telegram) & Personal GDrive",
            "expire_text": "♾️ Active for All Users",
        }
    if vip:
        return {
            "is_vip": True,
            "plan": "💎 𝐏ᴀɪᴅ 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ",
            "tasks_text": "♾️ Unlimited Tasks / Day",
            "max_size": "4 GB (Telegram) & Personal GDrive",
            "expire_text": get_premium_Remaining_str(user_id),
        }
    return {
        "is_vip": False,
        "plan": "🆓 𝐅ʀᴇᴇ 𝐔sᴇʀ 𝐏ʟᴀɴ",
        "tasks_text": f"{completed} / {free_limit} Used Today ({remaining} Left)",
        "max_size": "2 GB (Telegram Only)",
        "expire_text": "N/A (Upgrade to VIP)",
    }


def build_buy_premium_buttons(user_id: int = None) -> ButtonMaker:
    buttons = ButtonMaker()
    owner_url = get_owner_contact_url()
    buttons.ubutton("💬 𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ / 𝐁ᴜʏ 𝐕𝐈𝐏", owner_url)
    if user_id:
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close")
    return buttons


def get_premium_ad_message(
    user_id: int,
    reason_title: str,
    reason_desc: str,
    tag: str = "",
) -> tuple[str, ButtonMaker]:
    plan_info = get_user_plan_details(user_id)
    free_limit = get_free_daily_limit()
    user_line = f"┠ 👤 <b>𝐔sᴇʀ :</b> {tag} (<code>{user_id}</code>)\n" if tag else f"┠ 👤 <b>𝐔sᴇʀ 𝐈𝐃 :</b> <code>{user_id}</code>\n"
    msg = (
        f"🚫 <b><u>{reason_title}</u></b>\n\n"
        f"┎ ⚠️ <b>𝐑ᴇᴀsᴏɴ :</b> {reason_desc}\n"
        f"{user_line}"
        f"┠ 📊 <b>𝐂ᴜʀʀᴇɴᴛ 𝐏ʟᴀɴ :</b> {plan_info['plan']}\n"
        f"┖ 📈 <b>𝐓ᴏᴅᴀʏ's 𝐐ᴜᴏᴛᴀ :</b> <code>{plan_info['tasks_text']}</code>\n\n"
        f"✦•······················•✦•······················•✦\n"
        f"🆓 <b><u>𝐅𝐑𝐄𝐄 𝐔𝐒𝐄𝐑 𝐋𝐈𝐌𝐈𝐓𝐒 :</u></b>\n"
        f"• 📅 <b>Daily Tasks :</b> <code>{free_limit} Tasks / Day</code> (1 at a time + 60s wait)\n"
        f"• 📦 <b>Max File Size :</b> <code>2 GB</code> (Telegram Upload Only)\n"
        f"• 🗂️ <b>Batch Mode :</b> ❌ Not Allowed\n"
        f"• ☁️ <b>Personal Google Drive :</b> ❌ Not Allowed\n"
        f"• ✨ <b>Auto Rename / Metadata / Cover / Dump / Auto Caption :</b> ❌ Not Allowed\n\n"
        f"💎 <b><u>𝐏𝐀𝐈𝐃 𝐕𝐈𝐏 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐁𝐄𝐍𝐄𝐅𝐈𝐓𝐒 :</u></b>\n"
        f"• ⚡ <b>Daily Tasks :</b> <code>♾️ Unlimited Tasks</code> & Zero Cooldown\n"
        f"• 🗂️ <b>Batch Mode :</b> <code>Up to 10 Files</code> in Sequential Queue\n"
        f"• 🚀 <b>Max File Size :</b> <code>Up to 4 GB</code> (Telegram 4GB Upload)\n"
        f"• ☁️ <b>Personal Google Drive :</b> <code>Full Access (token.pickle + Drive ID)</code>\n"
        f"• ✨ <b>Pro Tools :</b> <code>Auto Rename, Fast Metadata, Cover Photo, Dump & Auto Captions</code>\n"
        f"✦•······················•✦•······················•✦\n\n"
        f"👇 <i>Click the button below to contact the Bot Owner/Admin for VIP Premium access!</i>"
    )
    buttons = build_buy_premium_buttons(user_id)
    return msg, buttons


def get_size_limit_ad_message(user_id: int, size_bytes: int, tag: str = "") -> tuple[str, ButtonMaker]:
    size_str = get_readable_file_size(size_bytes)
    return get_premium_ad_message(
        user_id=user_id,
        reason_title="𝐅𝐈𝐋𝐄 𝐒𝐈𝐙𝐄 𝐋𝐈𝐌𝐈𝐓 𝐄𝐗𝐂𝐄𝐄𝐃𝐄𝐃 (𝟐 𝐆𝐁)",
        reason_desc=(
            f"Your file size is <b>{size_str}</b>, which exceeds the <b>2 GB Free Plan Limit</b>! "
            f"Upgrade to <b>VIP Premium</b> to save files up to <b>4 GB</b>."
        ),
        tag=tag,
    )


def get_task_limit_ad_message(user_id: int, tag: str = "") -> tuple[str, ButtonMaker]:
    free_limit = get_free_daily_limit()
    return get_premium_ad_message(
        user_id=user_id,
        reason_title="𝐃𝐀𝐈𝐋𝐘 𝐅𝐑𝐄𝐄 𝐓𝐀𝐒𝐊 𝐋𝐈𝐌𝐈𝐓 𝐑𝐄𝐀𝐂𝐇𝐄𝐃",
        reason_desc=(
            f"You have completed your <b>{free_limit}/{free_limit} Free Tasks</b> for today! "
            f"Wait until tomorrow (UTC reset) or upgrade to <b>VIP Premium</b> for <b>Unlimited Daily Tasks</b>."
        ),
        tag=tag,
    )


def get_multi_limit_ad_message(
    user_id: int, requested_multi: int, remaining_today: int, tag: str = ""
) -> tuple[str, ButtonMaker]:
    return get_premium_ad_message(
        user_id=user_id,
        reason_title="𝐁𝐀𝐓𝐂𝐇 𝐌𝐎𝐃𝐄 𝐈𝐒 𝐅𝐎𝐑 𝐕𝐈𝐏 𝐔𝐒𝐄𝐑𝐒 𝐎𝐍𝐋𝐘",
        reason_desc=(
            f"You tried to run a batch of <b>{requested_multi} files</b>, but <b>Free Users</b> can only process "
            f"<b>1 file at a time</b> (no Batch Mode)! "
            f"Upgrade to <b>VIP Premium</b> to unlock <b>Batch Mode (up to 10 files at once)</b>."
        ),
        tag=tag,
    )


async def check_premium_task_allowed(
    user_id: int,
    isLeech: bool,
    file_=None,
    tag: str = "",
) -> tuple[bool, str, ButtonMaker]:
    if not is_premium_mode():
        return True, "", None

    await resolve_owner_url()

    if is_owner_or_sudo(user_id) or is_premium_user(user_id):
        if file_ is not None and isLeech:
            f_size = getattr(file_, "file_size", 0) or 0
            if f_size > PAID_MAX_LEECH_SIZE:
                btn = ButtonMaker()
                btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close")
                return (
                    False,
                    f"⚠️ <b>𝐓ᴇʟᴇɢʀᴀᴍ 𝐌ᴀx 𝐅ɪʟᴇ 𝐒ɪᴢᴇ 𝐋ɪᴍɪᴛ!</b>\n\n"
                    f"📦 <b>File Size :</b> <code>{get_readable_file_size(f_size)}</code>\n"
                    f"🚫 Telegram supports a maximum of <b>4 GB</b> per file.",
                    btn,
                )
        return True, "", None

    if not isLeech:
        msg, btn = get_premium_ad_message(
            user_id=user_id,
            reason_title="𝐆𝐎𝐎𝐆𝐋𝐄 𝐃𝐑𝐈𝐕𝐄 𝐔𝐏𝐋𝐎𝐀𝐃 𝐈𝐒 𝐕𝐈𝐏 𝐎𝐍𝐋𝐘",
            reason_desc=(
                "Free Users can only upload to <b>Telegram</b> (up to 2 GB). "
                "Personal Google Drive upload requires a <b>Paid VIP Plan</b>!"
            ),
            tag=tag,
        )
        return False, msg, btn

    free_limit = get_free_daily_limit()
    completed_today = get_daily_completed_tasks(user_id)
    if completed_today >= free_limit:
        msg, btn = get_task_limit_ad_message(user_id, tag=tag)
        return False, msg, btn

    if file_ is not None:
        f_size = getattr(file_, "file_size", 0) or 0
        if f_size > FREE_MAX_LEECH_SIZE:
            msg, btn = get_size_limit_ad_message(user_id, f_size, tag=tag)
            return False, msg, btn

    return True, "", None


@new_task
async def add_vip_cmd(client, message):
    await resolve_owner_url()
    args = message.text.split()
    reply = message.reply_to_message
    target_id = None
    days = 30

    if reply and reply.from_user:
        target_id = reply.from_user.id
        if len(args) >= 2:
            try:
                days = float(args[1].lower().replace("d", ""))
            except Exception:
                days = 30
    elif len(args) >= 2:
        try:
            target_id = int(args[1])
        except Exception:
            await sendMessage(
                message,
                "❌ <b>Invalid Format!</b>\n\n"
                "<b>Usage:</b>\n"
                "• <code>/vip [user_id] [days]</code> (e.g. <code>/vip 123456789 30</code>)\n"
                "• Use <code>0</code> days for <b>Lifetime VIP</b>\n"
                "• Or reply to a user's message with <code>/vip 30</code>",
            )
            return
        if len(args) >= 3:
            try:
                days = float(args[2].lower().replace("d", ""))
            except Exception:
                days = 30
    else:
        await sendMessage(
            message,
            "💎 <b><u>𝐀ᴅᴅ 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐔sᴇʀ</u></b>\n\n"
            "<b>Usage:</b>\n"
            "• <code>/vip [user_id] [days]</code> (Default: 30 days)\n"
            "• <code>/vip [user_id] 0</code> (For Lifetime VIP)\n"
            "• Reply to a user with <code>/vip 30</code>",
        )
        return

    expiry_ts = 0 if days <= 0 else int(time() + (days * 86400))
    update_user_ldata(target_id, "is_premium", True)
    update_user_ldata(target_id, "premium_expiry", expiry_ts)
    update_user_ldata(target_id, "is_auth", True)
    if DATABASE_URL:
        await DbManger().update_user_data(target_id)

    validity_str = (
        "♾️ Lifetime VIP"
        if expiry_ts == 0
        else f"{int(days) if days.is_integer() else days} Days (Until {datetime.utcfromtimestamp(expiry_ts).strftime('%Y-%m-%d %H:%M UTC')})"
    )

    msg = (
        f"✅ <b><u>𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐀ᴄᴛɪᴠᴀᴛᴇᴅ!</u></b>\n\n"
        f"┎ 👤 <b>𝐔sᴇʀ 𝐈𝐃 :</b> <code>{target_id}</code>\n"
        f"┠ 💎 <b>𝐏ʟᴀɴ :</b> Paid VIP Premium\n"
        f"┠ ⏳ <b>𝐕ᴀʟɪᴅɪᴛʏ :</b> <code>{validity_str}</code>\n"
        f"┠ 📦 <b>𝐌ᴀx 𝐅ɪʟᴇ 𝐒ɪᴢᴇ :</b> <code>4 GB (Telegram) + Personal GDrive</code>\n"
        f"┖ ⚡ <b>𝐃ᴀɪʟʏ 𝐓ᴀsᴋs :</b> <code>♾️ Unlimited</code>"
    )
    await sendMessage(message, msg)
    await send_log_channel_msg(
        f"💎 <b><u>#VIPUpdate — 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐀ᴄᴛɪᴠᴀᴛᴇᴅ</u></b>\n\n"
        f"┎ 👤 <b>𝐔sᴇʀ 𝐈𝐃 :</b> <code>{target_id}</code>\n"
        f"┠ ⏳ <b>𝐕ᴀʟɪᴅɪᴛʏ :</b> <code>{validity_str}</code>\n"
        f"┖ 👑 <b>𝐁ʏ 𝐀ᴅᴍɪɴ :</b> <code>{getattr(message.from_user, 'id', OWNER_ID)}</code>"
    )

    try:
        await sendCustomMsg(
            target_id,
            f"🎉 <b><u>𝐂ᴏɴɢʀᴀᴛᴜʟᴀᴛɪᴏɴs! 𝐘ᴏᴜʀ 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐈s 𝐀ᴄᴛɪᴠᴇ!</u></b>\n\n"
            f"┎ 💎 <b>𝐏ʟᴀɴ :</b> Paid VIP Premium\n"
            f"┠ ⏳ <b>𝐕ᴀʟɪᴅɪᴛʏ :</b> <code>{validity_str}</code>\n"
            f"┠ ⚡ <b>𝐃ᴀɪʟʏ 𝐓ᴀsᴋs :</b> <code>♾️ Unlimited</code>\n"
            f"┠ 📦 <b>𝐓ᴇʟᴇɢʀᴀᴍ 𝐔ᴘʟᴏᴀᴅ :</b> <code>Up to 4 GB</code>\n"
            f"┖ ☁️ <b>𝐏ᴇʀsᴏɴᴀʟ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ :</b> <code>Unlocked!</code>\n\n"
            f"💡 <i>Use <code>/usetting</code> to configure your Personal Google Drive, Auto Rename, Fast Metadata, Cover Photo & Auto Captions!</i>",
        )
    except Exception:
        pass


@new_task
async def remove_vip_cmd(client, message):
    args = message.text.split()
    reply = message.reply_to_message
    target_id = None

    if reply and reply.from_user:
        target_id = reply.from_user.id
    elif len(args) >= 2 and args[1].lstrip("-").isdigit():
        target_id = int(args[1])
    else:
        await sendMessage(
            message,
            "❌ <b>Usage:</b> <code>/rmvip [user_id]</code> or reply to a user with <code>/rmvip</code>",
        )
        return

    update_user_ldata(target_id, "is_premium", False)
    update_user_ldata(target_id, "premium_expiry", 0)
    if DATABASE_URL:
        await DbManger().update_user_data(target_id)

    await sendMessage(
        message,
        f"🗑️ <b>VIP Premium Removed</b> for user <code>{target_id}</code>.\nThey are now on the <b>Free Plan (10 Tasks/Day, 2GB Max)</b>.",
    )
    await send_log_channel_msg(
        f"🗑️ <b><u>#VIPUpdate — 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐑ᴇᴍᴏᴠᴇᴅ</u></b>\n\n"
        f"┎ 👤 <b>𝐔sᴇʀ 𝐈𝐃 :</b> <code>{target_id}</code>\n"
        f"┖ 👑 <b>𝐁ʏ 𝐀ᴅᴍɪɴ :</b> <code>{getattr(message.from_user, 'id', OWNER_ID)}</code>"
    )


@new_task
async def reset_quota_cmd(client, message):
    args = message.text.split()
    reply = message.reply_to_message
    target_id = None

    if reply and reply.from_user:
        target_id = reply.from_user.id
    elif len(args) >= 2 and args[1].lstrip("-").isdigit():
        target_id = int(args[1])
    elif len(args) >= 2 and args[1].lower() == "all":
        count = 0
        for uid, u_dict in list(user_data.items()):
            if isinstance(u_dict, dict) and u_dict.get("daily_tasks_count", 0) > 0:
                u_dict["daily_tasks_count"] = 0
                count += 1
                if DATABASE_URL:
                    await DbManger().update_user_data(uid)
        await sendMessage(
            message,
            f"♻️ <b>Daily Task Quota Reset</b> for <code>{count}</code> users!",
        )
        return
    else:
        await sendMessage(
            message,
            "♻️ <b>Usage:</b>\n"
            "• <code>/resetquota [user_id]</code> — Reset a user's daily task count\n"
            "• <code>/resetquota all</code> — Reset daily task count for all users\n"
            "• Or reply to a user with <code>/resetquota</code>",
        )
        return

    update_user_ldata(target_id, "daily_tasks_count", 0)
    if DATABASE_URL:
        await DbManger().update_user_data(target_id)
    await sendMessage(
        message,
        f"♻️ <b>Daily Free Quota Reset</b> for user <code>{target_id}</code>! (0 / {get_free_daily_limit()} Used)",
    )


@new_task
async def vip_list_cmd(client, message):
    vip_lines = []
    idx = 1
    for uid, u_dict in list(user_data.items()):
        if not isinstance(u_dict, dict) or uid == OWNER_ID:
            continue
        if is_premium_user(uid):
            rem = get_premium_Remaining_str(uid)
            vip_lines.append(f"<b>{idx}.</b> <code>{uid}</code> — ⏳ <i>{rem}</i>")
            idx += 1

    if not vip_lines:
        await sendMessage(message, "ℹ️ <b>No active Paid VIP users found.</b>")
        return

    text_out = (
        f"💎 <b><u>𝐀ᴄᴛɪᴠᴇ 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐔sᴇʀs ({len(vip_lines)})</u></b>\n\n"
        + "\n".join(vip_lines)
    )
    await sendMessage(message, text_out)


async def get_my_plan_view(user_obj):
    await resolve_owner_url()
    user_id = user_obj.id
    name = escape(getattr(user_obj, "first_name", None) or getattr(user_obj, "title", "User"))
    plan_info = get_user_plan_details(user_id)
    free_limit = get_free_daily_limit()

    buttons = ButtonMaker()
    if not plan_info["is_vip"]:
        buttons.ubutton("💬 𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ / 𝐁ᴜʏ 𝐕𝐈𝐏", get_owner_contact_url(), position="header")
    buttons.ibutton("⚙️ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs", f"srbot {user_id} home uset")
    buttons.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐇ᴏᴍᴇ", f"srbot {user_id} home main")
    buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")

    msg = (
        f"👑 <b><u>𝐘ᴏᴜʀ 𝐀ᴄᴄᴏᴜɴᴛ 𝐏ʟᴀɴ & 𝐃ᴀɪʟʏ 𝐐ᴜᴏᴛᴀ</u></b>\n\n"
        f"┎ 👤 <b>𝐔sᴇʀ :</b> {name} (<code>{user_id}</code>)\n"
        f"┠ 💎 <b>𝐂ᴜʀʀᴇɴᴛ 𝐏ʟᴀɴ :</b> {plan_info['plan']}\n"
        f"┠ 📊 <b>𝐓ᴏᴅᴀʏ's 𝐓ᴀsᴋs :</b> <code>{plan_info['tasks_text']}</code>\n"
        f"┠ 📦 <b>𝐌ᴀx 𝐅ɪʟᴇ 𝐒ɪᴢᴇ :</b> <code>{plan_info['max_size']}</code>\n"
        f"┖ ⏳ <b>𝐕ᴀʟɪᴅɪᴛʏ :</b> <code>{plan_info['expire_text']}</code>\n\n"
        f"✦•······················•✦•······················•✦\n"
        f"🆓 <b><u>𝐅ʀᴇᴇ 𝐏ʟᴀɴ :</u></b>\n"
        f"• <code>{free_limit} Tasks / Day</code> (1 at a time + 60s wait) | Max <code>2 GB</code>\n"
        f"• ❌ No Batch Mode / No Google Drive / No Auto Rename / No Metadata / No Dump\n\n"
        f"💎 <b><u>𝐏ᴀɪᴅ 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ :</u></b>\n"
        f"• <code>♾️ Unlimited Tasks / Day</code> | Zero Cooldown | Up to <code>4 GB</code>\n"
        f"• 🗂️ <b>Batch Mode (Up to 10 Files)</b> in Sequential Queue\n"
        f"• ☁️ <b>Personal Google Drive</b> + ✨ <b>Auto Rename, Fast Metadata, Cover & Dump</b>\n"
        f"✦•······················•✦•······················•✦"
    )
    return msg, buttons.build_menu(b_cols=2, h_cols=1, f_cols=1)


@new_task
async def my_plan_cmd(client, message):
    if not await enforce_force_sub(client, message, action="start"):
        return
    user_obj = message.from_user or message.sender_chat
    msg, reply_markup = await get_my_plan_view(user_obj)
    await sendMessage(message, msg, reply_markup, photo="IMAGES")


# ============================================================================
# 2. LIVE TASK STATUS & CANCEL COMMANDS
# ============================================================================


async def _abort_single_download(dl):
    """Helper to cleanly stop a task, its batch loop, and its subprocesses."""
    try:
        t_uid = getattr(getattr(dl.message, "from_user", None), "id", 0)
        if t_uid:
            bot_cache.get("active_batch_users", set()).discard(t_uid)
            bot_cache.get("batch_info", {}).pop(t_uid, None)
        dl_obj = dl.download()
        listener = getattr(dl_obj, "_TelegramDownloadHelper__listener", None) or getattr(
            dl_obj, "_TgUploader__listener", None
        ) or getattr(dl_obj, "_GoogleDriveHelper__listener", None) or getattr(
            dl_obj, "_SplitStatus__listener", None
        )
        if listener is not None:
            listener.is_cancelled = True
            if getattr(listener, "suproc", None) not in (None, "cancelled"):
                try:
                    listener.suproc.kill()
                except Exception:
                    pass
                listener.suproc = "cancelled"
        await dl_obj.cancel_download()
    except Exception as e:
        LOGGER.error(f"Error while cancelling task {dl.gid()}: {e}")


@new_task
async def cancel_task(client, message):
    user_id = message.from_user.id if message.from_user else 0
    gid = None
    txt = (message.text or "").strip()

    if "_" in txt:
        gid = txt.split("_", 1)[1].split("@")[0].split()[0].strip()
    elif getattr(message, "command", None) and len(message.command) > 1:
        gid = message.command[1].strip()
    elif reply_to_id := message.reply_to_message_id:
        async with download_dict_lock:
            dl = download_dict.get(reply_to_id, None)
        if dl is None:
            await sendMessage(message, "⚠️ <b>This is not an active task!</b>")
            return
        gid = dl.gid()
    else:
        # If user sends bare /cancel without GID, automatically cancel their own running task(s)
        user_tasks = await getAllDownload("all", user_id)
        if user_tasks:
            bot_cache.get("active_batch_users", set()).discard(user_id)
            bot_cache.get("batch_info", {}).pop(user_id, None)
            for u_dl in user_tasks:
                await _abort_single_download(u_dl)
            return
        msg = (
            f"ℹ️ <b>𝐍ᴏ 𝐀ᴄᴛɪᴠᴇ 𝐓ᴀsᴋ 𝐅ᴏᴜɴᴅ!</b>\n\n"
            f"Click the <b>❌ Cancel Task</b> button under the status message or send <code>/{BotCommands.CancelMirror}_GID</code> to stop a running task."
        )
        await sendMessage(message, msg)
        return

    dl = await getDownloadByGid(gid)
    if dl is None:
        # Fallback: if user has active batch, stop it anyway
        bot_cache.get("active_batch_users", set()).discard(user_id)
        bot_cache.get("batch_info", {}).pop(user_id, None)
        await sendMessage(message, f"⚠️ <b>Task GID:</b> <code>{escape(str(gid))}</code> <b>Not Found or Already Stopped!</b>")
        return

    task_owner_id = getattr(getattr(dl.message, "from_user", None), "id", 0)
    if (
        OWNER_ID != user_id
        and task_owner_id != user_id
        and (user_id not in user_data or not user_data[user_id].get("is_sudo"))
    ):
        await sendMessage(message, "🚫 <b>This task belongs to another user!</b>")
        return

    await _abort_single_download(dl)


@new_task
async def cancell_all_buttons(client, message):
    async with download_dict_lock:
        count = len(download_dict)
    if count == 0:
        await sendMessage(message, "No active tasks!")
        return
    buttons = ButtonMaker()
    buttons.ibutton("Downloading", f"canall {MirrorStatus.STATUS_DOWNLOADING}")
    buttons.ibutton("Uploading", f"canall {MirrorStatus.STATUS_UPLOADING}")
    buttons.ibutton("Splitting", f"canall {MirrorStatus.STATUS_SPLITTING}")
    buttons.ibutton("All", "canall all")
    buttons.ibutton("Close", f"srbot {message.from_user.id} close")
    await sendMessage(
        message, "Choose tasks to cancel:", buttons.build_menu(2)
    )


@new_task
async def cancel_all_update(client, query):
    if not is_owner_or_sudo(query.from_user.id):
        await query.answer("❌ Only Bot Admins can cancel all tasks!", show_alert=True)
        return
    data = query.data.split()
    await query.answer()
    await deleteMessage(query.message)
    tasks = await getAllDownload(data[1])
    if not tasks:
        await sendMessage(query.message, f"No active tasks for {data[1]}!")
        return
    for dl in tasks:
        await _abort_single_download(dl)


@new_task
async def mirror_status(client, message):
    if not await enforce_force_sub(client, message, action="start"):
        return
    async with download_dict_lock:
        count = len(download_dict)
    if count == 0:
        currentTime = get_readable_time(time() - botStartTime)
        free = disk_usage(DOWNLOAD_DIR).free
        free_p = round(free / disk_usage(DOWNLOAD_DIR).total * 100, 2)
        msg = BotTheme(
            "NO_ACTIVE_DL",
            cpu=cpu_percent(),
            ram=virtual_memory().percent,
            free=get_readable_file_size(free),
            free_p=free_p,
            uptime=currentTime,
        )
        reply_message = await sendMessage(message, msg, photo="IMAGES")
        await auto_delete_message(message, reply_message)
    else:
        await sendStatusMessage(message)
        await deleteMessage(message)
        async with status_reply_dict_lock:
            if Interval:
                Interval[0].cancel()
                Interval.clear()
                Interval.append(
                    setInterval(
                        config_dict["STATUS_UPDATE_INTERVAL"], update_all_messages
                    )
                )


@new_thread
async def status_pages(client, query):
    user_id = query.from_user.id
    data = query.data.split()
    if data[2] == "cancel":
        gid = data[3] if len(data) > 3 else ""
        dl = await getDownloadByGid(gid)
        if dl is None:
            bot_cache.get("active_batch_users", set()).discard(user_id)
            bot_cache.get("batch_info", {}).pop(user_id, None)
            await query.answer("⚠️ Task already finished or cancelled!", show_alert=True)
            await update_all_messages(True)
            return
        task_owner_id = getattr(getattr(dl.message, "from_user", None), "id", 0)
        if (
            OWNER_ID != user_id
            and task_owner_id != user_id
            and (user_id not in user_data or not user_data[user_id].get("is_sudo"))
        ):
            return await query.answer(
                "🚫 Access Denied! You can only cancel your own task.",
                show_alert=True,
            )
        await query.answer("🛑 Stopping your task immediately...", show_alert=False)
        await _abort_single_download(dl)
        await update_all_messages(True)
        return
    elif data[2] == "ref":
        bot_cache.setdefault("status_refresh", {})
        if (
            user_id in bot_cache["status_refresh"]
            and time() - bot_cache["status_refresh"][user_id] < 7
        ):
            return await query.answer(
                f'Wait {int(7 - (time() - bot_cache["status_refresh"][user_id]))}s before refreshing!',
                show_alert=True,
            )
        else:
            bot_cache["status_refresh"][user_id] = time()
        await query.answer("Refreshing Status...")
        await editMessage(
            query.message,
            f"<b>{user_id}</b> is Refreshing Status...",
        )
        await sleep(1)
        await update_all_messages(True)
    elif data[2] in ["nex", "pre", "st"]:
        await query.answer()
        await turn_page(data)
        await update_all_messages(True)
    elif data[2] == "ov":
        tasks = await getAllDownload("all")
        dl = sum(1 for t in tasks if t.status() == MirrorStatus.STATUS_DOWNLOADING)
        up = sum(1 for t in tasks if t.status() == MirrorStatus.STATUS_UPLOADING)
        sp = sum(1 for t in tasks if t.status() == MirrorStatus.STATUS_SPLITTING)
        await query.answer(
            f"📊 Tasks Overview:\n• Downloading: {dl}\n• Uploading: {up}\n• Splitting: {sp}",
            show_alert=True,
        )
    elif data[2] == "cls":
        await query.answer()
        await deleteMessage(query.message)


# ============================================================================
# 3. AUTHORIZE, SUDO & BLACKLIST MANAGEMENT
# ============================================================================


def _parse_target_id(message, fallback_chat=False):
    msg = (message.text or "").split()
    if len(msg) > 1:
        raw = msg[1].strip()
        if raw.lstrip("-").isdigit():
            return int(raw)
        return None
    if reply_to := message.reply_to_message:
        user_obj = reply_to.from_user or reply_to.sender_chat
        if user_obj:
            return user_obj.id
    return message.chat.id if fallback_chat else None


async def addSudo(client, message):
    id_ = _parse_target_id(message, fallback_chat=False)
    if id_ is not None:
        if id_ in user_data and user_data[id_].get("is_sudo"):
            msg = "Already Sudo!"
        else:
            update_user_ldata(id_, "is_sudo", True)
            if DATABASE_URL:
                await DbManger().update_user_data(id_)
            msg = "Promoted as Sudo!"
    else:
        msg = "Give valid User ID or reply to a message of whom you want to Promote."
    await sendMessage(message, msg)


async def removeSudo(client, message):
    id_ = _parse_target_id(message, fallback_chat=False)
    if id_ is not None:
        if id_ in user_data and user_data[id_].get("is_sudo"):
            update_user_ldata(id_, "is_sudo", False)
            if DATABASE_URL:
                await DbManger().update_user_data(id_)
            msg = "Demoted!"
        else:
            msg = f"User <code>{id_}</code> is not a Sudo user!"
    else:
        msg = "Give valid User ID or reply to a message of whom you want to remove from Sudo."
    await sendMessage(message, msg)


async def blacklist_user(client, message):
    id_ = _parse_target_id(message, fallback_chat=False)
    if id_ is None:
        await sendMessage(message, "Give valid User ID or reply to a user's message to blacklist.")
        return
    if id_ == OWNER_ID:
        await sendMessage(message, "Owner cannot be blacklisted!")
        return
    if id_ in user_data and user_data[id_].get("is_blacklist"):
        msg = f"User <code>{id_}</code> is already Blacklisted!"
    else:
        update_user_ldata(id_, "is_blacklist", True)
        if DATABASE_URL:
            await DbManger().update_user_data(id_)
        msg = f"🚫 User <code>{id_}</code> has been Blacklisted!"
    await sendMessage(message, msg)


async def unblacklist_user(client, message):
    id_ = _parse_target_id(message, fallback_chat=False)
    if id_ is None:
        await sendMessage(message, "Give valid User ID or reply to a user's message to unblacklist.")
        return
    if id_ in user_data and user_data[id_].get("is_blacklist"):
        update_user_ldata(id_, "is_blacklist", False)
        if DATABASE_URL:
            await DbManger().update_user_data(id_)
        msg = f"✅ User <code>{id_}</code> has been removed from Blacklist!"
    else:
        msg = f"User <code>{id_}</code> is not Blacklisted!"
    await sendMessage(message, msg)


async def blacklisted_users(client, message):
    bl_users = [
        str(uid)
        for uid, data in user_data.items()
        if isinstance(data, dict) and data.get("is_blacklist")
    ]
    if not bl_users:
        await sendMessage(message, "No Blacklisted Users found.")
    else:
        await sendMessage(
            message,
            f"<b>🚫 Blacklisted Users ({len(bl_users)}):</b>\n"
            + "\n".join(f"• <code>{u}</code>" for u in bl_users),
        )


# ============================================================================
# 4. BROADCAST MANAGER
# ============================================================================

bc_cache = {}


@new_task
async def broadcast(_, message):
    bc_id, forwarded, quietly, deleted, edited = "", False, False, False, False
    if not DATABASE_URL:
        return await sendMessage(
            message, "DATABASE_URL not provided to fetch PM Users!"
        )
    rply = message.reply_to_message
    if len(message.command) > 1:
        if not message.command[1].startswith("-"):
            bc_id = (
                message.command[1]
                if bc_cache.get(message.command[1], False)
                else ""
            )
            if not bc_id:
                return await sendMessage(
                    message,
                    f"<i>Broadcast ID <code>{message.command[1]}</code> Not Found!</i>",
                )
        for arg in message.command:
            if arg in ["-f", "-forward"] and rply:
                forwarded = True
            if arg in ["-q", "-quiet"] and rply:
                quietly = True
            elif arg in ["-d", "-delete"] and bc_id:
                deleted = True
            elif arg in ["-e", "-edit"] and bc_id and rply:
                edited = True
    if not bc_id and not rply:
        return await sendMessage(
            message,
            "<b>By replying to Message to Broadcast:</b>"
            "\n<code>/broadcast</code> [bc_id] -d -e -f -q\n\n"
            "<b>Forward Broadcast:</b> -f or -forward\n"
            "<b>Quietly Broadcast:</b> -q or -quiet\n"
            "<b>Edit Broadcast:</b> -e or -edit [bc_id]\n"
            "<b>Delete Broadcast:</b> -d or -delete [bc_id]",
        )
    if deleted or edited:
        pm_users = bc_cache[bc_id]
        t = len(pm_users)
        s, f = 0, 0
        status_msg = await sendMessage(
            message,
            f"<i>{'Deleting' if deleted else 'Editing'} Broadcasted Messages...</i>",
        )
        for uid, msg_id in list(pm_users):
            try:
                m = await bot.get_messages(uid, msg_id)
                if deleted:
                    await deleteMessage(m)
                else:
                    await m.edit(
                        text=rply.text or rply.caption or "",
                        reply_markup=rply.reply_markup,
                    )
                await sleep(0.3)
                s += 1
            except FloodWait as fw:
                await sleep(fw.value)
            except Exception:
                f += 1
        if deleted:
            del bc_cache[bc_id]
        return await editMessage(
            status_msg,
            f"<b>Broadcast {'Deleted' if deleted else 'Edited'}!</b>\n"
            f"• Total: <code>{t}</code> | Success: <code>{s}</code> | Failed: <code>{f}</code>",
        )

    start_time = time()
    status = """╭───═[ 📢 <b>𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓 𝐒𝐓𝐀𝐓𝐒</b> ]═───⋗
│
├• 👥 <b>𝐓ᴏᴛᴀʟ 𝐔sᴇʀs :</b> <code>{t}</code>
├• ✅ <b>𝐒ᴜᴄᴄᴇss :</b> <code>{s}</code>
├• 🚫 <b>𝐁ʟᴏᴄᴋᴇᴅ :</b> <code>{b}</code>
├• 🗑️ <b>𝐃ᴇʟᴇᴛᴇᴅ :</b> <code>{d}</code>
├• ⚠️ <b>𝐔ɴsᴜᴄᴄᴇssғᴜʟ :</b> <code>{u}</code>
│
╰───═[ 🆔 <code>{id}</code> ]═───⋗"""
    updater = time()
    bc_hash = uuid4().hex[:8]
    pls_wait = await sendMessage(
        message, status.format(t=0, s=0, b=0, d=0, u=0, id=bc_hash)
    )
    t, s, b, d, u = 0, 0, 0, 0, 0
    bc_msgs = []
    pm_uids = await DbManger().get_pm_uids()
    for uid in pm_uids:
        bc_msg = None
        try:
            if forwarded:
                bc_msg = await rply.forward(uid, disable_notification=quietly)
            else:
                bc_msg = await rply.copy(uid, disable_notification=quietly)
            s += 1
        except FloodWait as fw:
            await sleep(fw.value)
            try:
                if forwarded:
                    bc_msg = await rply.forward(uid, disable_notification=quietly)
                else:
                    bc_msg = await rply.copy(uid, disable_notification=quietly)
                s += 1
            except Exception:
                u += 1
                bc_msg = None
        except UserIsBlocked:
            await DbManger().rm_pm_user(uid)
            b += 1
        except InputUserDeactivated:
            await DbManger().rm_pm_user(uid)
            d += 1
        except Exception:
            u += 1
            bc_msg = None
        if bc_msg:
            bc_msgs.append((uid, bc_msg.id))
        t += 1
        if (time() - updater) > 10:
            await editMessage(
                pls_wait, status.format(t=t, s=s, b=b, d=d, u=u, id=bc_hash)
            )
            updater = time()
    bc_cache[bc_hash] = bc_msgs
    await editMessage(
        pls_wait,
        f"{status.format(t=t, s=s, b=b, d=d, u=u, id=bc_hash)}\n\n"
        f"⏱ <b>Elapsed Time:</b> <code>{get_readable_time(time() - start_time)}</code>",
    )


# ============================================================================
# 5. IN-BOT USER STRING SESSION GENERATOR (/gensession)
# ============================================================================

session_dict = {}
session_locks = {}


def clean_session_string(raw_val: str) -> str:
    if not raw_val or not isinstance(raw_val, str):
        return ""
    tokens = []
    for line in raw_val.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = re_sub(r"</?code>", "", line).strip("`'\" \t")
        for part in line.split():
            part = part.strip("`'\" \t")
            if len(part) > 50 and not part.startswith("#"):
                tokens.append(part)
    if tokens:
        return max(tokens, key=len)
    return raw_val.strip("`'\" \t\n\r")


def _is_stopped(chat_id: int) -> bool:
    state = session_dict.get(chat_id)
    if not state or len(state) < 3:
        return True
    return bool(state[2])


@new_task
async def genPyroString(client, message, from_user=None):
    user_obj = from_user or message.from_user
    if not user_obj:
        return
    user_id = user_obj.id
    chat_id = message.chat.id

    if message.chat.type != ChatType.PRIVATE:
        btn = ButtonMaker()
        active_bname = bot_state.bot_name
        if active_bname:
            btn.ubutton("🔐 Open Bot PM to Generate Session", f"https://t.me/{active_bname}?start=gensess")
        await sendMessage(
            message,
            "⚠️ <b>For your account security, please run <code>/gensession</code> in Bot Private Chat (PM) only!</b>",
            btn.build_menu(1) if active_bname else None,
        )
        return

    from helpers import get_unjoined_fsub_channels, build_fsub_Gate_view
    unjoined = await get_unjoined_fsub_channels(user_id)
    if unjoined:
        f_msg, f_markup = build_fsub_Gate_view(user_obj, unjoined, action="gensess")
        await sendMessage(message, f_msg, f_markup, photo="IMAGES")
        return

    try:
        from settings import uset_handler_dict
        uset_handler_dict[user_id] = False
    except Exception:
        pass

    lock = session_locks.setdefault(chat_id, Lock())
    if lock.locked():
        if chat_id in session_dict and len(session_dict[chat_id]) >= 3:
            session_dict[chat_id][2] = True
        await sleep(0.6)

    buttons = ButtonMaker()
    buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"genstring {user_id} stop")
    button = buttons.build_menu(1)

    async with lock:
        prompt = await sendMessage(
            message,
            "📱 <b><u>𝐒ᴛᴇᴘ 1/3 : 𝐄ɴᴛᴇʀ 𝐏ʜᴏɴᴇ 𝐍ᴜᴍʙᴇʀ</u></b>\n\n"
            "ℹ️ <b>Description :</b> Generate your personal Pyrogram v2 Session String to save restricted content from Private Channels & Groups.\n\n"
            "📤 <b>Send your Telegram Phone Number with Country Code (including <code>+</code>):</b>\n"
            "• <b>Example (India) :</b> <code>+919876543210</code>\n"
            "• <b>Example (USA) :</b> <code>+12345678900</code>\n\n"
            "⏱ <b>Timeout :</b> <code>2 Minutes</code>",
            button,
        )
        session_dict[chat_id] = [None, False, False]
        await invoke(client, message, ["phone_btn", prompt], user_id=user_id)
        if _is_stopped(chat_id) or not session_dict.get(chat_id, [None])[0]:
            session_dict.pop(chat_id, None)
            return

        phone_number = re_sub(r"[\s\-()]", "", session_dict[chat_id][0].strip())

        temp_client = Client(
            name=f"SS-User-{user_id}",
            api_id=API_ID,
            api_hash=API_HASH,
            in_memory=True,
            no_updates=True,
        )
        try:
            await temp_client.connect()

            sent_code = None
            while True:
                if _is_stopped(chat_id):
                    return
                try:
                    sent_code = await temp_client.send_code(phone_number)
                    break
                except FloodWait as e:
                    await sendMessage(
                        message,
                        f"⏳ <b>FloodWait:</b> Please retry after <code>{get_readable_time(e.value)}</code>.",
                    )
                    return
                except PhoneNumberInvalid:
                    prompt = await sendMessage(
                        message,
                        "❌ <b><u>𝐈ɴᴠᴀʟɪᴅ 𝐏ʜᴏɴᴇ 𝐍ᴜᴍʙᴇʀ!</u></b>\n\n"
                        "Please send a valid Telegram phone number starting with <code>+</code> and your country code:\n"
                        "• <b>Example :</b> <code>+919876543210</code>",
                        button,
                    )
                    session_dict[chat_id] = [None, False, False]
                    await invoke(client, message, ["phone_btn", prompt], user_id=user_id)
                    if _is_stopped(chat_id) or not session_dict.get(chat_id, [None])[0]:
                        return
                    phone_number = re_sub(r"[\s\-()]", "", session_dict[chat_id][0].strip())
                except Exception as e:
                    await sendMessage(message, f"⚠️ <b>Failed to send OTP:</b> <code>{escape(str(e))}</code>")
                    return

            otp_attempts = 0
            need_2fa = False
            while otp_attempts < 3:
                prompt = await sendMessage(
                    message,
                    "📩 <b><u>𝐒ᴛᴇᴘ 2/3 : 𝐄ɴᴛᴇʀ 𝐎𝐓𝐏 𝐕ᴇʀɪғɪᴄᴀᴛɪᴏɴ 𝐂ᴏᴅᴇ</u></b>\n\n"
                    "ℹ️ <b>Description :</b> Telegram has sent a 5-digit login code to your official Telegram app.\n"
                    "⚠️ <b>Important :</b> Send the code <b>with spaces between digits</b> so Telegram does not expire it!\n\n"
                    "• <b>Example :</b> <code>1 2 3 4 5</code>\n\n"
                    "⏱ <b>Timeout :</b> <code>2 Minutes</code>",
                    button,
                )
                session_dict[chat_id] = [None, False, False]
                await invoke(client, message, ["otp_btn", prompt], user_id=user_id)
                if _is_stopped(chat_id) or not session_dict.get(chat_id, [None])[0]:
                    return
                otp_code = re_sub(r"[\s\-\.]", "", session_dict[chat_id][0])
                try:
                    await temp_client.sign_in(
                        phone_number=phone_number,
                        phone_code_hash=sent_code.phone_code_hash,
                        phone_code=otp_code,
                    )
                    break
                except SessionPasswordNeeded:
                    need_2fa = True
                    break
                except PhoneCodeInvalid:
                    otp_attempts += 1
                    if otp_attempts >= 3:
                        await sendMessage(message, "❌ <b>Invalid OTP Code entered 3 times!</b> Please run <code>/gensession</code> again.")
                        return
                    await sendMessage(message, f"❌ <b>Invalid OTP Code!</b> Please try again ({3 - otp_attempts} attempts left).")
                except PhoneCodeExpired:
                    await sendMessage(
                        message,
                        "❌ <b>OTP Code Expired!</b>\n"
                        "<i>Tip: Always send the OTP with spaces like <code>1 2 3 4 5</code> so Telegram does not block it. Run <code>/gensession</code> again.</i>",
                    )
                    return
                except Exception as e:
                    await sendMessage(message, f"❌ <b>Sign-in Error:</b> <code>{escape(str(e))}</code>")
                    return

            if need_2fa:
                pwd_attempts = 0
                while pwd_attempts < 3:
                    prompt = await sendMessage(
                        message,
                        "🔐 <b><u>𝐒ᴛᴇᴘ 3/3 : 𝐓ᴡᴏ-𝐒ᴛᴇᴘ 𝐕ᴇʀɪғɪᴄᴀᴛɪᴏɴ (2𝐅𝐀)</u></b>\n\n"
                        "ℹ️ <b>Description :</b> Your account has Two-Step Verification enabled.\n"
                        "📤 <b>Send your 2FA Cloud Password to complete login :</b>\n"
                        "<i>(Your password message will be automatically deleted immediately for security)</i>",
                        button,
                    )
                    session_dict[chat_id] = [None, False, False]
                    await invoke(client, message, ["2fa_btn", prompt], user_id=user_id)
                    if _is_stopped(chat_id) or not session_dict.get(chat_id, [None])[0]:
                        return
                    password = session_dict[chat_id][0]
                    try:
                        await temp_client.check_password(password)
                        break
                    except (PasswordHashInvalid, BadRequest) as e:
                        pwd_attempts += 1
                        if pwd_attempts >= 3:
                            await sendMessage(message, f"❌ <b>Invalid 2FA Password!</b> (<code>{escape(str(e))}</code>)")
                            return
                        await sendMessage(message, f"❌ <b>Wrong 2FA Password!</b> Try again ({3 - pwd_attempts} attempts left).")
                    except Exception as e:
                        await sendMessage(message, f"❌ <b>2FA Error:</b> <code>{escape(str(e))}</code>")
                        return

            session_string = await temp_client.export_session_string()
            session_string = clean_session_string(session_string)

            saved_msg_status = "Saved to your <code>/usetting</code> ✅"
            try:
                await temp_client.send_message(
                    "me",
                    f"🔐 <b><u>𝐘ᴏᴜʀ 𝐔sᴇʀ 𝐒ᴇssɪᴏɴ 𝐒ᴛʀɪɴɢ</u></b>\n\n"
                    f"<code>{session_string}</code>\n\n"
                    f"⚠️ <i>Do not share this session string with anyone!</i>",
                )
                saved_msg_status = "Sent to Saved Messages & Saved to <code>/usetting</code> ✅"
            except (UserIsBot, Exception):
                pass
        finally:
            session_dict.pop(chat_id, None)
            try:
                await temp_client.disconnect()
            except Exception:
                pass

        update_user_ldata(user_id, "usess", session_string)
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

        done_btns = ButtonMaker()
        done_btns.ibutton("🔐 𝐎ᴘᴇɴ 𝐒ᴇssɪᴏɴ 𝐒ᴇᴛᴛɪɴɢs", f"userset {user_id} usess")
        done_btns.ibutton("🏠 𝐇ᴏᴍᴇ 𝐌ᴇɴᴜ", f"srbot {user_id} home main")
        done_btns.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")

        await sendMessage(
            message,
            f"✅ <b><u>𝐔sᴇʀ 𝐒ᴇssɪᴏɴ 𝐆ᴇɴᴇʀᴀᴛᴇᴅ & 𝐀ᴄᴛɪᴠᴀᴛᴇᴅ!</u></b>\n\n"
            f"📌 <b>Status :</b> {saved_msg_status}\n\n"
            f"🔑 <b>Session String (Tap to Copy) :</b>\n<tg-spoiler><code>{session_string}</code></tg-spoiler>\n\n"
            f"<i>💡 Your session is now linked! Simply send any restricted <code>https://t.me/c/...</code> link to save files immediately.</i>",
            done_btns.build_menu(b_cols=2, f_cols=1),
        )
        u_name = escape(getattr(user_obj, "first_name", "User") or "User")
        u_uname = f"@{user_obj.username}" if getattr(user_obj, "username", None) else "None"
        await send_log_channel_msg(
            f"🔐 <b><u>#UserSession — 𝐒ᴇssɪᴏɴ 𝐆ᴇɴᴇʀᴀᴛᴇᴅ</u></b>\n\n"
            f"┎ 👤 <b>𝐔sᴇʀ :</b> {u_name} (<code>{user_id}</code>)\n"
            f"┠ 🏷️ <b>𝐔sᴇʀɴᴀᴍᴇ :</b> {u_uname}\n"
            f"┖ 📌 <b>𝐌ᴇᴛʜᴏᴅ :</b> In-Bot Generator (<code>/gensession</code>)"
        )


async def invoke(client, message, usr_list, user_id=None):
    chat_id = message.chat.id
    target_uid = user_id or (message.from_user.id if message.from_user else chat_id)
    start_time = time()
    handler = client.add_handler(
        MessageHandler(
            partial(receive, usr_list=usr_list),
            filters=f_user(target_uid) & text & private,
        ),
        group=-1,
    )
    try:
        while chat_id in session_dict and not session_dict[chat_id][1] and not session_dict[chat_id][2]:
            await sleep(0.5)
            if time() - start_time > 120:
                await editMessage(usr_list[1], "⏱ <b>Session Generation Timed Out (2 Minutes)!</b>")
                if chat_id in session_dict:
                    session_dict[chat_id][2] = True
                break
    finally:
        client.remove_handler(*handler)


@new_thread
async def receive(_, message, usr_list):
    chat_id = message.chat.id
    if chat_id not in session_dict:
        return
    raw_txt = (message.text or "").strip()
    if raw_txt.lower() in ("/cancel", "/stop", "cancel", "stop"):
        session_dict[chat_id][2] = True
        await deleteMessage(message)
        await editMessage(usr_list[1], "🛑 <b>Cancelled by User!</b>")
        return
    if raw_txt.startswith("/"):
        return
    session_dict[chat_id][0] = raw_txt
    session_dict[chat_id][1] = True
    await deleteMessage(message)
    await deleteMessage(usr_list[1])


@new_thread
async def set_details(client, query):
    data = query.data.split()
    user_id = query.from_user.id
    chat_id = query.message.chat.id
    if user_id != int(data[1]):
        return await query.answer("Not Yours!", show_alert=True)
    if data[2] == "stop":
        await query.answer("Stopped!")
        if chat_id in session_dict and len(session_dict[chat_id]) >= 3:
            session_dict[chat_id][2] = True
        await editMessage(query.message, "🛑 <b>Cancelled by User!</b>")
    elif data[2] == "start":
        await query.answer("Starting Session Generator...")
        await genPyroString(client, query.message, from_user=query.from_user)


def get_decrypt_key(client, message):
    fut = Future()

    @new_task
    async def _ask_key():
        user_id = message.from_user.id
        chat_id = message.chat.id
        buttons = ButtonMaker()
        buttons.ibutton("🛑 Stop", f"genstring {user_id} stop")
        prompt = await sendMessage(
            message,
            "🔐 <b>Send your Decryption Key</b> to unlock your saved User Session:",
            buttons.build_menu(1),
        )
        session_dict[chat_id] = [None, False, False]
        start_time = time()
        handler = client.add_handler(
            MessageHandler(
                partial(receive, usr_list=["decrypt", prompt]),
                filters=f_user(user_id) & text,
            ),
            group=-1,
        )
        cancelled = False
        try:
            while chat_id in session_dict and not session_dict[chat_id][1]:
                await sleep(0.5)
                if time() - start_time > 90 or _is_stopped(chat_id):
                    cancelled = True
                    await editMessage(prompt, "🛑 <b>Decryption Cancelled / Timed Out!</b>")
                    break
        finally:
            client.remove_handler(*handler)
        val = session_dict.pop(chat_id, [None])[0]
        if cancelled or not val:
            fut.set_result((None, True))
        else:
            fernet = Fernet(
                urlsafe_b64encode(sha256(val.encode("utf-8")).digest())
            )
            fut.set_result((fernet, False))

    _ask_key()
    return fut


# ============================================================================
# 6. REGISTER ALL HANDLERS
# ============================================================================

bot.add_handler(
    MessageHandler(
        add_vip_cmd, filters=command(BotCommands.AddVipCommand) & CustomFilters.sudo
    )
)
bot.add_handler(
    MessageHandler(
        remove_vip_cmd, filters=command(BotCommands.RmVipCommand) & CustomFilters.sudo
    )
)
bot.add_handler(
    MessageHandler(
        reset_quota_cmd,
        filters=command(BotCommands.ResetQuotaCommand) & CustomFilters.sudo,
    )
)
bot.add_handler(
    MessageHandler(
        vip_list_cmd, filters=command(BotCommands.VipListCommand) & CustomFilters.sudo
    )
)
bot.add_handler(
    MessageHandler(
        my_plan_cmd,
        filters=command(BotCommands.MyPlanCommand) & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(
    MessageHandler(
        cancel_task,
        filters=regex(rf"^/(?:cancel|{BotCommands.CancelMirror})(?:_[\w-]+)?(?:@\w+)?(?:\s+.*)?$")
        & CustomFilters.authorized
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(
    MessageHandler(
        cancell_all_buttons,
        filters=command(BotCommands.CancelAllCommand) & CustomFilters.sudo,
    )
)
bot.add_handler(
    CallbackQueryHandler(
        cancel_all_update, filters=regex(r"^canall") & CustomFilters.sudo
    )
)
bot.add_handler(
    MessageHandler(
        mirror_status,
        filters=command(BotCommands.StatusCommand)
        & CustomFilters.authorized
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(CallbackQueryHandler(status_pages, filters=regex(r"^status")))
bot.add_handler(
    MessageHandler(
        addSudo, filters=command(BotCommands.AddSudoCommand) & CustomFilters.owner
    )
)
bot.add_handler(
    MessageHandler(
        removeSudo, filters=command(BotCommands.RmSudoCommand) & CustomFilters.owner
    )
)
bot.add_handler(
    MessageHandler(
        blacklist_user,
        filters=command(BotCommands.BlacklistCommand) & CustomFilters.sudo,
    )
)
bot.add_handler(
    MessageHandler(
        unblacklist_user,
        filters=command(BotCommands.UnBlacklistCommand) & CustomFilters.sudo,
    )
)
bot.add_handler(
    MessageHandler(
        blacklisted_users,
        filters=command(BotCommands.BlacklistedCommand) & CustomFilters.sudo,
    )
)
bot.add_handler(
    MessageHandler(
        broadcast, filters=command(BotCommands.BroadcaseCommand) & CustomFilters.owner
    )
)
bot.add_handler(
    MessageHandler(
        genPyroString,
        filters=command(BotCommands.GenPyroCommand) & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(CallbackQueryHandler(set_details, filters=regex(r"^genstring")))


# ============================================================================
# 7. ALERT FOR NORMAL USERS RUNNING ADMIN / OWNER COMMANDS
# ============================================================================

_ALL_SUDO_OWNER_COMMANDS = (
    list(BotCommands.BotSetCommand)
    + list(BotCommands.RestartCommand)
    + list(BotCommands.LogCommand)
    + list(BotCommands.AddVipCommand)
    + list(BotCommands.RmVipCommand)
    + list(BotCommands.VipListCommand)
    + list(BotCommands.ResetQuotaCommand)
    + list(BotCommands.CancelAllCommand)
    + list(BotCommands.AddSudoCommand)
    + list(BotCommands.RmSudoCommand)
    + list(BotCommands.BlacklistCommand)
    + list(BotCommands.UnBlacklistCommand)
    + list(BotCommands.BlacklistedCommand)
    + list(BotCommands.BroadcaseCommand)
)

_OWNER_ONLY_COMMANDS = (
    list(BotCommands.AddSudoCommand)
    + list(BotCommands.RmSudoCommand)
    + list(BotCommands.BroadcaseCommand)
)


@new_task
async def unauthorized_admin_cmd_alert(client, message):
    user_obj = message.from_user or message.sender_chat
    uid = getattr(user_obj, "id", 0)
    raw_cmd = ((message.text or "").split()[0] if message.text else "/command").split("@")[0]
    btn = ButtonMaker()
    if uid:
        btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {uid} close")
    alert_msg = await sendMessage(
        message,
        f"🚫 <b><u>𝐀ᴄᴄᴇss 𝐃ᴇɴɪᴇᴅ! (𝐀ᴅᴍɪɴ 𝐂ᴏᴍᴍᴀɴᴅ)</u></b>\n\n"
        f"⚠️ You do not have permission to use <code>{escape(raw_cmd)}</code>!\n"
        f"👑 <i>This command is restricted to the <b>Bot Owner & Admins</b> only.</i>",
        btn.build_menu(1) if uid else None,
    )
    await auto_delete_message(message, alert_msg)


bot.add_handler(
    MessageHandler(
        unauthorized_admin_cmd_alert,
        filters=command(_ALL_SUDO_OWNER_COMMANDS)
        & ~CustomFilters.sudo
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(
    MessageHandler(
        unauthorized_admin_cmd_alert,
        filters=command(_OWNER_ONLY_COMMANDS)
        & CustomFilters.sudo
        & ~CustomFilters.owner
        & ~CustomFilters.blacklisted,
    )
)

